# Phối hợp nhiều instance bằng trạng thái điều tiết dùng chung

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể chạy nhiều instance để tăng khả năng phục vụ và xử lý cảnh báo. Nếu mỗi instance tự giới hạn tốc độ gửi Slack bằng bộ đếm trong bộ nhớ, tổng lưu lượng từ cả cụm vẫn có thể vượt rate limit. Ví dụ, bốn instance cùng cho phép gửi một request mỗi giây sẽ có thể phát ra khoảng bốn request mỗi giây tới cùng một phạm vi giới hạn.

Để điều tiết đúng ở cấp cụm, các instance cần phối hợp qua một trạng thái dùng chung. Redis thường phù hợp cho bộ đếm, token bucket, thời điểm cooldown và lease ngắn hạn; database hoặc message broker có thể giữ hàng đợi bền vững và trạng thái gửi. Mục tiêu là mọi instance cùng nhìn thấy giới hạn hiện tại, cùng tôn trọng thời gian Slack yêu cầu chờ và không đồng loạt gửi lại khi cooldown kết thúc.

## Vì sao limiter trong bộ nhớ không đủ?

Một limiter cục bộ chỉ biết request mà chính instance đó đã gửi. Khi hệ thống scale ngang, mỗi instance có một bộ đếm riêng:

```text
                    Slack API
                       ^
             tổng request từ cụm
             /       |       \
        Instance A Instance B Instance C
           |          |          |
        local      local      local
        limiter    limiter    limiter
```

Các limiter cục bộ không chia sẻ số request, thời điểm `Retry-After` hoặc trạng thái tạm dừng. Vì vậy, một instance có thể tiếp tục gửi trong khi instance khác vừa nhận HTTP `429`.

Limiter cục bộ vẫn hữu ích để bảo vệ CPU, thread pool và giảm số request đồng thời trên từng node. Nhưng giới hạn của Slack cần được phối hợp ở phạm vi mà Slack áp dụng, thường gắn với app installation/workspace và phương thức Web API; Incoming Webhooks cũng có giới hạn riêng. Không nên giả định một bộ đếm toàn cục cho mọi workspace hoặc mọi phương thức là chính xác.

## Xác định đúng phạm vi của khóa điều tiết

Trước khi chọn thuật toán, xác định các request nào dùng chung một quota. Với Web API, nên tạo khóa từ danh tính app/installation, workspace và phương thức API. Ví dụ:

```text
slack:rate:{app-installation-id}:{team-id}:{api-method}
slack:cooldown:{app-installation-id}:{team-id}:{api-method}
```

Với Incoming Webhooks, dùng một định danh nội bộ ổn định cho cấu hình webhook hoặc đích webhook:

```text
slack:webhook-rate:{webhook-config-id}
slack:webhook-cooldown:{webhook-config-id}
```

Không đưa bot token, signing secret hoặc webhook URL vào key Redis, metric label hay log. `webhook-config-id` là ID nội bộ không bí mật liên kết tới URL trong secret store.

| Phạm vi | Thành phần khóa nên cân nhắc | Lý do |
| --- | --- | --- |
| Web API | App/installation, `team_id`, tên phương thức | Tránh limiter của workspace này ảnh hưởng workspace khác; tách phương thức có quota khác nhau |
| Incoming Webhook | ID cấu hình webhook hoặc đích webhook | Các URL webhook khác nhau có thể cần trạng thái riêng |
| Retry cooldown | Cùng khóa quota đã nhận `429` | Mọi instance gọi cùng phạm vi phải thấy thời điểm chờ |
| Local concurrency | Instance ID và worker pool | Giới hạn tài nguyên cục bộ, bổ sung cho limiter dùng chung |

Slack có thể điều chỉnh rate limit theo phương thức, workspace, loại app và chính sách nền tảng. Hãy dùng response thực tế và tài liệu API hiện hành để tinh chỉnh phạm vi khóa; không mã hóa một con số quota cố định cho mọi phương thức. Nếu một response `429` chỉ ra phạm vi chờ cụ thể, hãy cập nhật trạng thái dùng chung cho đúng phạm vi đó.

## Hai lớp kiểm soát: quota dùng chung và concurrency cục bộ

Một kiến trúc thực tế thường có hai lớp:

1. **Shared rate limiter:** điều phối tổng tốc độ giữa mọi instance, ví dụ token bucket hoặc GCRA trong Redis.
2. **Local concurrency limiter:** giới hạn số request đang chạy đồng thời trên một instance, tránh giữ quá nhiều thread và connection.

Hai lớp giải quyết hai vấn đề khác nhau. Giới hạn concurrency không thay thế quota theo thời gian; limiter theo thời gian cũng không ngăn một instance mở quá nhiều request cùng lúc. Hãy áp dụng cả hai ở tầng sender hoặc worker trước khi gọi Slack.

```text
Outbox / notification queue
            |
            v
      Worker instance
            |
            v
     Local concurrency
            |
            v
     Shared limiter (Redis)
            |
      permit granted?
        /       \
      yes        no
       |          |
       v          v
   Slack API   reschedule job
       |
       v
  response / 429
       |
       v
 update shared cooldown
```

Nếu không có permit, worker không nên chờ bằng `Thread.sleep` trong thread xử lý. Hãy đưa notification về hàng đợi với `next_attempt_at` hoặc lập lịch lại công việc. Như vậy worker có thể xử lý notification khác và cụm không bị chiếm thread trong thời gian cooldown.

## Lưu cooldown dùng chung từ HTTP `429`

Khi Slack trả HTTP `429`, response thường có header `Retry-After` cho biết số giây cần chờ trước khi gọi lại. Instance nhận response phải cập nhật thời điểm `cooldown_until` trong kho dùng chung. Tất cả instance dùng cùng quota key phải kiểm tra giá trị này trước khi gửi.

Quy tắc cập nhật an toàn là lấy thời điểm lớn hơn giữa cooldown hiện tại và thời điểm mới:

\[
cooldownUntil = \max(existingUntil, now + retryAfter)
\]

Không ghi đè cooldown dài hơn bằng một giá trị ngắn hơn từ response đến sau. Cập nhật phải atomic để hai instance cùng nhận `429` không làm mất thời gian chờ của nhau.

Ví dụ Redis Lua rút gọn lưu cooldown dưới dạng Unix epoch milliseconds:

```lua
-- KEYS[1]: cooldown key
-- ARGV[1]: proposed cooldown-until epoch milliseconds
-- ARGV[2]: TTL milliseconds, đủ dài để giữ key qua thời gian chờ
local current = redis.call('GET', KEYS[1])
local proposed = tonumber(ARGV[1])

if current then
  proposed = math.max(tonumber(current), proposed)
end

redis.call('SET', KEYS[1], tostring(proposed), 'PX', ARGV[2])
return proposed
```

Script chạy nguyên tử trên Redis. Ứng dụng tính `proposed` từ thời gian hiện tại cộng `Retry-After`, thêm một khoảng đệm nhỏ nếu cần để tránh lệch đồng hồ và độ trễ mạng. TTL phải dài ít nhất tới sau `cooldown_until`; nếu TTL ngắn hơn, key có thể biến mất trước khi thời gian chờ kết thúc.

Khi kiểm tra cooldown, dùng thời gian từ Redis (`TIME`) hoặc một nguồn clock được đồng bộ tốt. Không so sánh epoch từ các máy có clock lệch lớn nếu có thể tránh. Nếu dùng Redis server time, script có thể đọc `TIME` và trả về thời điểm hiện tại cùng cooldown để quyết định permit.

## Shared token bucket hoặc GCRA

Cooldown chỉ xử lý giai đoạn Slack yêu cầu tạm dừng sau `429`. Để điều tiết chủ động trước khi bị giới hạn, cần một thuật toán cấp permit dùng chung. Hai lựa chọn phổ biến:

- **Token bucket:** bucket có dung lượng tối đa; token được bổ sung theo tốc độ cấu hình. Mỗi request tiêu thụ một token. Cho phép burst ngắn nhưng giữ tốc độ trung bình trong giới hạn.
- **GCRA (Generic Cell Rate Algorithm):** lưu thời điểm lý thuyết sớm nhất của request tiếp theo (theoretical arrival time). Thuật toán nhỏ gọn, phù hợp để thực thi giới hạn tốc độ phân tán.

Với token bucket, trạng thái cần lưu gồm số token còn lại và thời điểm cập nhật gần nhất. Mọi phép tính đọc-sửa-ghi phải atomic. Nếu mỗi instance đọc token count rồi ghi riêng, hai instance có thể cùng tiêu thụ một token.

Ví dụ ý tưởng token bucket:

```text
elapsed = now - last_refill
tokens = min(capacity, tokens + elapsed * refill_rate)

if tokens >= 1 and now >= cooldown_until:
    tokens = tokens - 1
    grant permit
else:
    calculate next_available_at
    defer notification
```

Đây là pseudocode, không phải thao tác Redis an toàn nếu triển khai bằng nhiều lệnh độc lập. Trong production, đặt toàn bộ bước refill, kiểm tra cooldown, tiêu thụ token và tính thời điểm thử lại trong một Lua script hoặc primitive atomic tương đương. Dùng đơn vị thời gian nhất quán và làm tròn thận trọng để không cấp permit sớm hơn dự kiến.

Giá trị `capacity` và `refill_rate` nên cấu hình theo quota đã xác minh, thấp hơn ngưỡng dự kiến để tạo headroom. Không dùng một cấu hình mặc định cho mọi Slack method. Sau khi nhận `429`, shared cooldown có quyền chặn permit ngay cả khi bucket vẫn còn token.

## Ví dụ cấu trúc service trong Java/Spring

Tách interface limiter khỏi Slack sender để có thể thay Redis bằng implementation test:

```java
public interface SlackRateLimiter {
    PermitResult tryAcquire(String quotaKey);

    void deferUntil(String quotaKey, Instant cooldownUntil);
}

public record PermitResult(
    boolean granted,
    Instant nextAvailableAt
) {}
```

Sender kiểm tra permit trước khi gọi Web API:

```java
public DeliveryReceipt send(
        String teamId,
        String methodName,
        String channelId,
        String text) throws IOException, SlackApiException {

    String quotaKey = quotaKeyFactory.webApi(teamId, methodName);
    PermitResult permit = rateLimiter.tryAcquire(quotaKey);

    if (!permit.granted()) {
        throw new SlackDeferredException(permit.nextAvailableAt());
    }

    try {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text));

        if (!response.isOk()) {
            throw slackErrorMapper.map(response.getError());
        }

        return new DeliveryReceipt(response.getTs());
    } catch (SlackRateLimitedException e) {
        rateLimiter.deferUntil(quotaKey, clock.instant().plus(e.retryAfter()));
        throw new SlackDeferredException(clock.instant().plus(e.retryAfter()));
    }
}
```

Đây là khung minh họa. `methods`, `clock`, `quotaKeyFactory` và mapper là dependency được inject; exception rate limit cần được tạo từ response/exception của phiên bản Slack SDK đang dùng. Nếu SDK không cung cấp `Retry-After` qua kiểu exception, adapter HTTP phải trích xuất header trước khi chuyển thành lỗi nội bộ. Không giả định mọi `SlackApiException` đều chứa header giống nhau.

Trong thực tế, không nên tiêu thụ permit rồi bỏ qua nếu lỗi xảy ra trước khi request được gửi. Tuy nhiên, hoàn lại permit cũng phải thận trọng: chỉ hoàn khi chắc chắn request chưa rời khỏi ứng dụng. Với timeout, không biết Slack đã nhận request hay chưa; giữ nguyên token đã tiêu thụ thường an toàn hơn việc hoàn token có thể làm tăng tốc độ vượt quota.

## Lập lịch lại thay vì chờ trong thread

Khi limiter từ chối permit, `nextAvailableAt` cho biết thời điểm sớm nhất nên thử lại. Worker có thể cập nhật notification/outbox:

```java
public void defer(Notification notification, Instant nextAvailableAt) {
    notificationRepository.reschedule(
        notification.id(),
        nextAvailableAt,
        "SLACK_RATE_LIMITED");
}
```

Khi Slack trả `429`, hãy ưu tiên `Retry-After` từ response. Nếu có thêm jitter, chỉ cộng jitter sau thời điểm Slack yêu cầu, không trừ để gửi sớm. Jitter giúp các instance không cùng thức dậy và phát request đồng loạt khi cooldown kết thúc.

Một cách đơn giản là tính:

\[
nextAttempt = cooldownUntil + U(0, jitterWindow)
\]

Nếu notification có `expires_at`, kiểm tra `nextAttempt` trước deadline. Nếu không còn thời gian gửi hữu ích, chuyển trạng thái theo chính sách như `EXPIRED` thay vì giữ hàng đợi mãi mãi.

## Tránh thundering herd khi cooldown kết thúc

Nếu 100 worker cùng đợi tới một timestamp và đồng loạt thử lại, cụm có thể ngay lập tức nhận thêm `429`. Có thể giảm hiện tượng này bằng:

- Thêm jitter dương vào thời điểm retry sau `Retry-After`.
- Dùng token bucket/GCRA để phân phối permit sau cooldown.
- Giới hạn số worker lấy job cùng lúc và giới hạn concurrency theo instance.
- Chia sẻ cooldown ở đúng quota key thay vì đặt một cờ pause cho toàn bộ hệ thống.
- Ưu tiên cảnh báo theo severity hoặc tuổi thông báo để cảnh báo quan trọng không bị chôn dưới backlog.

Không xóa cooldown key ngay khi hết thời gian. Token bucket hoặc GCRA vẫn phải kiểm soát tốc độ sau đó; cooldown chỉ là một điều kiện chặn bổ sung.

## Nhiều instance và tính nguyên tử

Shared limiter chỉ đáng tin nếu cập nhật trạng thái có tính nguyên tử. Những thao tác sau phải được thực hiện như một đơn vị:

1. Đọc cooldown hiện tại.
2. Kiểm tra cooldown còn hiệu lực hay không.
3. Tính lại token bucket/GCRA state.
4. Cấp hoặc từ chối permit.
5. Ghi trạng thái mới và thời điểm tiếp theo.

Không triển khai năm bước này bằng nhiều lệnh Redis độc lập nếu không có transaction/script bảo vệ. Nếu dùng database, có thể khóa một hàng quota bằng `SELECT ... FOR UPDATE`, cập nhật state rồi commit; cách này đơn giản nhưng có thể tăng contention ở lưu lượng cao.

Redis Lua thường phù hợp cho thao tác ngắn, atomic và tần suất cao. Dùng Redis cluster cần đặt các key liên quan trong cùng hash slot nếu một script thao tác nhiều key; có thể dùng hash tag như `{team-id:method}` trong tên key. Không đưa secret vào key hoặc tag.

## Redis mất kết nối hoặc trạng thái dùng chung không khả dụng

Khi Redis lỗi, mỗi instance không còn biết cooldown và số permit của các instance khác. Nếu tất cả tự chuyển sang local limiter độc lập, tổng tốc độ có thể vượt quota ngay trong lúc Slack đang giới hạn.

Với hệ thống cảnh báo, cách xử lý an toàn thường là:

- Tạm hoãn gửi và giữ notification trong outbox/queue bền vững.
- Phát metric và cảnh báo vận hành về shared limiter unavailable.
- Thử khôi phục kết nối với backoff; không polling dồn dập vào Redis.
- Chỉ dùng local fallback nếu đã thiết kế rõ mức giảm tốc bảo thủ, giới hạn tổng node và chấp nhận rủi ro vượt quota.

Không được giả định local fallback tương đương shared limiter. Nếu chọn fail closed, cần bảo đảm queue có dung lượng, TTL và chính sách hết hạn phù hợp để thông báo không bị giữ vô hạn. Khi Redis hoạt động lại, worker tiếp tục theo shared cooldown và rate state hiện có.

## Đồng bộ cooldown và cấu hình khi nhận `429`

Một response `429` ở bất kỳ instance nào cần làm cho mọi instance liên quan thấy cooldown. Quy trình:

1. Adapter Slack trích xuất `Retry-After` từ response.
2. Tính `cooldownUntil` theo thời gian đáng tin cậy.
3. Gọi thao tác atomic `deferUntil(quotaKey, cooldownUntil)`.
4. Đưa notification hiện tại về lịch retry sau thời điểm đó.
5. Các instance khác kiểm tra shared limiter và không nhận permit trước cooldown.

Nếu một instance nhận `429` nhưng không cập nhật được Redis, không được coi cập nhật local là đủ. Hãy giữ notification hiện tại trong trạng thái deferred/unknown và kích hoạt bảo vệ cụm; những instance khác có thể chưa biết Slack đã yêu cầu dừng. Metric nên phân biệt `slack_429_received` với `shared_cooldown_update_failed`.

## Kiểm thử phối hợp nhiều instance

Unit test cho thuật toán limiter nên dùng clock giả và kiểm tra biên thời gian. Integration test với Redis thật hoặc Testcontainers xác nhận thao tác atomic. Các tình huống cần có:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hai instance cùng xin permit cho một quota key | Tổng permit không vượt tốc độ/capacity đã cấu hình |
| Instance A nhận `429` | Instance B cũng bị chặn trong shared cooldown |
| Hai `429` có thời gian chờ khác nhau | Cooldown giữ thời điểm lớn hơn, không bị rút ngắn |
| Cooldown kết thúc | Token bucket/GCRA vẫn phân phối permit theo tốc độ |
| Nhiều worker cùng thức dậy | Jitter và limiter tránh burst đồng loạt |
| Hai workspace khác nhau | Quota key tách biệt theo workspace/installation |
| Hai Web API method khác nhau | Key được phân tách theo method khi quota scope yêu cầu |
| Webhook config khác nhau | Trạng thái không vô tình chia sẻ giữa đích webhook độc lập |
| Redis không khả dụng | Sender defer/fail closed theo chính sách; không tự mở tốc độ trên mọi node |
| Timeout khi gọi Slack | Permit không được hoàn lại nếu chưa chắc request chưa gửi |
| Notification hết hạn trong cooldown | Không tạo lần gửi mới sau deadline |
| Redis key hết TTL | Key không biến mất trước `cooldown_until` |

Một bài kiểm thử đa instance nên khởi chạy hai sender độc lập cùng trỏ tới một Redis, dùng cùng quota key và ghi lại thời điểm permit. Chỉ mock `SlackRateLimiter` không đủ để chứng minh Lua script hoặc transaction database phối hợp đúng.

## Quan sát và vận hành limiter

Theo dõi các chỉ số có cardinality thấp:

- Số permit được cấp và bị từ chối theo method/installation class.
- Số HTTP `429` và thời gian `Retry-After` quan sát được.
- Số lần shared cooldown được cập nhật và số lần cập nhật thất bại.
- Thời gian cooldown còn lại, số notification đang bị defer và tuổi backlog.
- Số lỗi Redis, độ trễ script và số lần local concurrency limiter từ chối request.
- Tỷ lệ gửi thành công sau retry và tỷ lệ notification hết hạn khi đang chờ.

Log nên ghi workspace ID đã được phép, tên phương thức, route key, notification ID, thời điểm retry và mã lỗi. Không ghi bot token, webhook URL hoặc key có chứa secret. Tránh dùng channel ID, notification ID hay user ID làm metric label nếu làm cardinality tăng cao; có thể dùng nhóm route hoặc loại cảnh báo.

Khi thay đổi quota cấu hình, triển khai versioned config hoặc cập nhật có kiểm soát. Không để một instance chạy refill rate mới trong khi instance khác chạy giá trị cũ mà không có kế hoạch rollout. Nếu state format của Redis thay đổi, dùng version trong key để tránh diễn giải nhầm dữ liệu cũ.

## Nguyên tắc triển khai

- Không dựa vào local in-memory limiter để điều tiết quota Slack của cả cụm.
- Xác định quota key theo app/installation, workspace và API method; dùng webhook config ID cho Incoming Webhooks.
- Không đưa token hoặc webhook URL vào key Redis, log hay metric.
- Lưu cooldown dùng chung và cập nhật atomic theo `max(existing, now + Retry-After)`.
- Dùng token bucket hoặc GCRA trong Redis để cấp permit trước khi gọi Slack.
- Kết hợp shared rate limiter với local concurrency limit.
- Đưa notification về queue với `next_attempt_at`; tránh sleep trong request thread.
- Thêm jitter dương sau cooldown để tránh thundering herd.
- Khi Redis lỗi, không tự chuyển mọi instance sang limiter độc lập mà không có chính sách bảo thủ.
- Kiểm thử bằng nhiều instance cùng Redis, gồm `429`, cooldown, key expiry và outage.

Trạng thái điều tiết dùng chung giúp các instance Java/Spring hành xử như một bộ gửi thống nhất khi gọi Slack. Khi quota key phản ánh đúng phạm vi giới hạn, permit và cooldown được cập nhật nguyên tử, còn notification được lập lịch lại thay vì chờ trong thread, cụm có thể kiểm soát lưu lượng, tôn trọng `Retry-After` và giảm nguy cơ tạo thêm rate limit trong lúc phục hồi.
