# Lỗi 429 kéo dài do retry lồng nhau hoặc nhiều instance dùng trạng thái riêng

## Vì sao 429 có thể tiếp tục dù đã thêm retry

Khi Slack trả HTTP 429, request đã chạm giới hạn rate limit của một phạm vi nhất định. Ứng dụng cần tôn trọng header Retry-After và trì hoãn lần gửi tiếp theo. Nếu 429 vẫn kéo dài sau khi đã thêm retry, nguyên nhân thường nằm ở cách nhiều tầng retry và limiter phối hợp với nhau.

Hai lỗi thiết kế thường gặp:

1. **Retry lồng nhau:** HTTP client, Slack SDK, resilience layer và delivery scheduler đều tự retry. Một message nghiệp vụ tạo ra nhiều HTTP request hơn dự kiến.
2. **Limiter chỉ có trạng thái cục bộ:** mỗi JVM giữ bộ đếm riêng. Khi chạy nhiều replica, tất cả pod đều tưởng mình còn quota và cùng gửi, khiến tổng tốc độ vượt giới hạn.

Hai lỗi này có thể xuất hiện đồng thời. Một pod có thể tự nhân số lần thử do retry lồng nhau, trong khi nhiều pod tiếp tục nhân tổng tốc độ do limiter không chia sẻ trạng thái.

Với SUPPORT_NOTIFICATION_SLACK, cần xác định rõ tầng nào sở hữu retry, bucket nào dùng chung, và cách mọi worker tuân thủ cùng một cooldown sau 429.

~~~mermaid
flowchart TD
    A[Business delivery] --> B[Scheduler retry]
    B --> C[Slack SDK retry]
    C --> D[HTTP client retry]
    D --> E[Slack API]
    E -->|429 Retry-After| F[Cooldown]
    F --> B
    G[Pod A local limiter] --> E
    H[Pod B local limiter] --> E
    I[Pod C local limiter] --> E
    J[Shared distributed limiter] --> D
~~~

## Nhận diện retry amplification

### Nhiều tầng retry nhân số request

Giả sử một delivery được xử lý qua ba tầng:

- Delivery scheduler cho phép tối đa 4 lần gọi gateway.
- Slack SDK có thể thử tối đa 3 lần cho một lần gọi.
- HTTP transport có thể thử tối đa 2 lần cho một request.

Nếu mọi tầng đều retry độc lập, một delivery có thể tạo tối đa:

\[
4 \times 3 \times 2 = 24
\]

HTTP request. Đây là số attempt tối đa trong ví dụ khi mỗi con số đã bao gồm lần thử đầu tiên. Nếu cấu hình dùng “số lần retry” thay vì “tổng số attempt”, phải cộng thêm lần thử ban đầu trước khi tính.

Khi 100 delivery cùng gặp lỗi, 2.400 request có thể được tạo ra từ 100 ý định gửi. Những request bổ sung lại có thể nhận 429 và kích hoạt thêm retry, tạo vòng khuếch đại.

### Cách tính retry budget đúng

Phân biệt rõ:

- **Logical delivery:** một ý định gửi thông báo cho một event/destination.
- **Gateway invocation:** một lần business service gọi adapter.
- **HTTP attempt:** một request thực tế đi qua network.
- **Retry count:** số lần thử lại sau attempt đầu tiên.

Không dùng một trường attempt_count cho cả bốn khái niệm. Nên lưu logical delivery ID, gateway invocation ID và attempt number để biết retry phát sinh ở tầng nào.

Ví dụ:

| Tầng | Cấu hình | Ý nghĩa |
|---|---:|---|
| Delivery scheduler | 4 attempts | Tối đa 4 lần xử lý delivery |
| SDK | 3 attempts | Mỗi lần gọi SDK có thể phát tối đa 3 HTTP request |
| HTTP client | 2 attempts | Mỗi lần SDK gọi transport có thể bị lặp 2 lần |
| Tổng lý thuyết | 24 HTTP attempts | 4 × 3 × 2 cho một logical delivery |

Đây là mô hình khuếch đại xấu nhất; một số thư viện không retry mọi loại lỗi hoặc không lồng retry theo cách này. Phải kiểm tra cấu hình và hành vi của đúng phiên bản Slack SDK, HTTP client và resilience library đang được pin.

### Dấu hiệu trong log và metric

Các dấu hiệu thường thấy:

- Một delivery ID có nhiều HTTP request trong vài giây.
- Attempt count của SDK khác attempt count mà scheduler ghi nhận.
- Một response 429 tạo ra nhiều retry ở các thời điểm gần nhau.
- Số HTTP request tăng nhanh nhưng số message Slack accepted không tăng.
- Nhiều pod cùng ghi nhận 429 cho cùng workspace và method.
- Retry xảy ra trước thời điểm Retry-After đã chỉ định.
- Một pod nghĩ cooldown đã kết thúc trong khi pod khác vẫn đang bị giới hạn.

Hãy đo tỷ lệ khuếch đại:

\[
A = \frac{\text{Tổng HTTP attempts}}{\text{Logical deliveries}}
\]

Nếu mỗi delivery bình thường cần một request, A gần 1. Khi có retry, A tăng. Nếu A tăng mạnh trong khi accepted throughput đứng yên, cần điều tra retry amplification trước khi tăng worker.

## Chọn một tầng duy nhất sở hữu retry

### Retry của delivery scheduler là lựa chọn phù hợp cho tác vụ bất đồng bộ

Với notification được lưu vào outbox/queue, delivery scheduler thường là nơi phù hợp để sở hữu retry vì nó có thể:

- Lưu next_attempt_at bền vững.
- Áp dụng retry budget theo loại lỗi.
- Tôn trọng Retry-After.
- Chia sẻ cooldown giữa nhiều replica.
- Ghi attempt history và trạng thái UNKNOWN.
- Đưa lỗi vĩnh viễn vào DLQ.
- Phục hồi sau restart mà không cần giữ thread đang ngủ.

Khi chọn scheduler làm retry owner, các tầng bên dưới nên thực hiện một HTTP attempt cho mỗi lần gọi gateway. Tắt hoặc giới hạn automatic retry ở SDK, HTTP client và resilience wrapper nếu chúng đang lặp cùng request.

Nếu một SDK bắt buộc có retry nội bộ hoặc có rate limiter riêng, phải hiểu chính xác hành vi đó và tránh tạo thêm một retry loop bên ngoài cho cùng lỗi. Có thể chọn SDK làm owner nếu SDK cung cấp đầy đủ khả năng bền vững và điều phối cần thiết; với queue delivery nhiều replica, scheduler thường dễ quan sát và kiểm soát hơn.

### Không retry ở mọi tầng

Một cấu hình mục tiêu:

| Thành phần | Trách nhiệm | Chính sách |
|---|---|---|
| HTTP client | Kết nối, TLS, timeout và truyền request | Một attempt; không tự retry 429 |
| Slack SDK adapter | Serialize request và parse response | Không tự tạo retry loop thứ hai |
| Delivery scheduler | Quyết định retry, delay và budget | Là retry owner duy nhất |
| Distributed limiter | Cấp permit và giữ cooldown chung | Không gửi request; chỉ điều tiết |
| Business service | Tạo logical delivery | Không retry HTTP trực tiếp |

Không nên tắt mọi retry của mọi dependency mà không kiểm tra hành vi thư viện. Mục tiêu là chỉ có một policy quyết định số lần thử và thời điểm thử lại cho một logical delivery.

### Phân biệt retry với timeout retry

HTTP client có thể tự retry khi connection reset, request body chưa được gửi hoặc connection pool lỗi. Với POST tạo message, timeout sau khi request có thể đã tới Slack là tình huống mơ hồ: Slack có thể đã tạo message nhưng ứng dụng chưa nhận response.

Vì vậy, timeout không được tự động coi là cùng loại với 429. Khi không xác định side effect, đánh dấu delivery UNKNOWN và đối soát trước khi gửi lại. Với HTTP 429, Slack đã trả lời rõ request bị rate limited; có thể lên lịch lại sau Retry-After theo policy.

## Hiểu đúng phạm vi rate limit của Slack

### Web API có giới hạn theo method và workspace

Slack Web API áp dụng rate limit theo method trong workspace; tier và điều kiện cụ thể phụ thuộc method, loại app và chính sách Slack hiện hành. Không suy ra quota của một method từ method khác và không dùng một con số request/giây chung cho toàn bộ Web API.

Khi nhận HTTP 429, Slack gửi header Retry-After để chỉ thời gian cần chờ trước khi thử lại request bị giới hạn. Đây là dữ liệu runtime có thẩm quyền hơn một quota dự đoán trong cấu hình nội bộ.

Với một method như chat.postMessage, key bucket nên phản ánh app/installation và workspace thực tế đang dùng. Ví dụ:

~~~text
slack:{app_id}:{workspace_id}:method:chat.postMessage
~~~

Không dùng tên workspace thay cho workspace ID. Không dùng channel ID làm key duy nhất cho bucket method/workspace.

### Message pacing theo channel là một tầng riêng

Slack có hướng dẫn chung cho việc đăng message vào một channel ở khoảng một message mỗi giây. Đây là baseline lập kế hoạch; burst ngắn và điều kiện thực tế có thể khác. Xác minh tài liệu Slack hiện hành và luôn xử lý 429.

Một bucket channel riêng có thể dùng key:

~~~text
slack:{app_id}:{workspace_id}:channel:{channel_id}:message-post
~~~

Channel limiter không thay thế workspace/method limiter. Một request chỉ được gửi khi cả hai tầng đều cho phép. Nếu workspace/method quota bị giới hạn, nhiều channel có thể cùng bị ảnh hưởng; nếu một channel nóng, các channel khác trong workspace vẫn có thể còn capacity ở bucket riêng.

### Không trộn các transport

Incoming Webhooks, Web API message methods, file upload methods và scheduled message methods có contract cùng giới hạn riêng. Không áp dụng nguyên xi một bucket cho mọi transport.

Với webhook, định tuyến và giới hạn theo webhook/channel cần dựa vào contract của webhook đang dùng. Với file upload, các bước cấp upload URL, truyền bytes và complete upload là các request khác nhau. Hãy đo và điều tiết theo từng method/transport, đồng thời tránh dùng webhook URL làm key log hoặc metric.

## Vì sao limiter trong từng JVM thất bại khi scale ngang

### Mỗi pod có một thế giới riêng

Giả sử hệ thống có 4 replica. Mỗi replica giữ token bucket trong memory và cho phép một message/giây/channel.

Nếu cả 4 pod cùng gửi vào một channel, tổng tốc độ có thể lên tới 4 message/giây. Mỗi pod đều tuân thủ giới hạn cục bộ của nó, nhưng toàn hệ thống lại vượt nhịp chung.

Tình huống tương tự xảy ra với cooldown. Pod A nhận 429 và chờ 30 giây; pod B chưa nhận 429 nên tiếp tục gửi; pod C restart nên mất state cooldown; pod D có một retry timer riêng. Slack vẫn nhìn thấy tổng lưu lượng từ cùng app/workspace.

### Restart làm mất state

In-memory limiter mất state khi:

- Pod restart hoặc deploy rolling update.
- Autoscaler thêm replica mới.
- Worker process crash.
- Một delivery được xử lý bởi pod khác sau khi lease hết hạn.
- Nhiều service cùng dùng một Slack installation.

Không thể dựa vào local state để giữ cooldown hoặc quota dùng chung giữa các instance.

### Minh họa nhân tốc độ theo replica

Nếu mỗi replica cho phép r request/giây và có N replica, tổng tốc độ lý thuyết có thể đạt:

\[
R_{total} = N \times r
\]

Ví dụ 6 pod, mỗi pod cho phép 0,8 request/giây tới cùng channel:

\[
R_{total} = 6 \times 0.8 = 4.8\ request/giây
\]

Tổng này cao hơn nhiều so với baseline channel khoảng một message/giây. Tăng số pod để drain backlog vì thế có thể làm tình trạng 429 nghiêm trọng hơn.

## Kiến trúc distributed limiter và cooldown dùng chung

### Dùng shared state

Có thể lưu limiter state trong Redis hoặc dùng một dispatcher trung tâm. Với Redis, các pod cùng đọc/ghi một bucket key và cùng thấy cooldown.

Tối thiểu cần quản lý:

- Workspace/method bucket.
- Channel posting bucket.
- Cooldown deadline do Retry-After cập nhật.
- Token bucket hoặc thời điểm permit tiếp theo.
- TTL cho state không còn hoạt động.
- Version hoặc metadata để quan sát policy đang áp dụng.

Key phải bao gồm đúng phạm vi app/workspace/method/channel. Nếu nhiều app cài vào cùng workspace, không gộp nhầm quota của các app. Nếu nhiều service gửi bằng cùng installation, chúng cần chia sẻ limiter state.

### Cập nhật cooldown theo phép max nguyên tử

Khi một pod nhận Retry-After, tất cả pod cần thấy thời điểm cooldown ít nhất bằng deadline mới. Nếu một pod đã ghi deadline muộn hơn, pod khác không được ghi đè bằng deadline sớm hơn.

Quy tắc:

\[
cooldown_{new} = \max(cooldown_{existing}, now + retryAfter)
\]

Thao tác phải atomic. Tránh chuỗi GET rồi SET không nguyên tử vì hai pod có thể ghi đè state của nhau.

Ví dụ Lua script rút gọn cho Redis, dùng Redis server time:

~~~lua
local t = redis.call('TIME')
local now_ms = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)
local retry_ms = tonumber(ARGV[1])
local candidate = now_ms + retry_ms
local current = tonumber(redis.call('GET', KEYS[1]) or '0')

if candidate > current then
  redis.call('SET', KEYS[1], candidate, 'PX', retry_ms)
  return candidate
end

return current
~~~

Đây là ví dụ minh họa thao tác kéo dài cooldown; triển khai thực tế cần xử lý TTL khi current lớn hơn candidate, key expiry, giới hạn retry_ms và policy key. Có thể dùng một Lua script hoàn chỉnh quản lý cả cooldown lẫn permit để mọi quyết định diễn ra nguyên tử.

Dùng Redis TIME hoặc nguồn thời gian tập trung giúp tránh việc đồng hồ từng pod lệch nhau. Nếu chỉ lưu timestamp do pod tự tính, một máy có clock chạy chậm có thể cho rằng cooldown đã hết sớm.

### Cấp permit cho nhiều bucket

Trước khi gửi message, worker cần permit từ:

1. Bucket workspace/method.
2. Bucket channel/message posting.
3. Có thể thêm bucket riêng cho transport hoặc app policy nếu kiến trúc có nhiều đường gửi.

Nếu cấp permit từng bucket bằng các lệnh riêng, có thể xảy ra trường hợp đã tiêu thụ permit channel nhưng workspace bucket từ chối. Để giảm lãng phí và race, dùng Lua script kiểm tra/cập nhật các bucket liên quan trong một thao tác nguyên tử, hoặc dùng dispatcher trung tâm tuần tự hóa việc cấp permit.

Không giữ permit trong khi worker chờ lâu. Nếu chưa tới lượt, trả delivery về scheduler với next_attempt_at thay vì chiếm worker thread.

### Khi Redis không khả dụng

Cần định nghĩa hành vi fail-safe:

- Với notification không Critical, có thể pause/defer send cho tới khi limiter state sẵn sàng.
- Với Critical, dùng một chính sách fallback đã phê duyệt, nhưng không cho mỗi pod tự mở full local quota.
- Có thể dùng dispatcher singleton hoặc một control plane có state bền vững.
- Ghi metric và cảnh báo khi distributed limiter unavailable.
- Không âm thầm chuyển sang limiter cục bộ giống production khi shared state mất.

Fail-open có thể tạo burst; fail-closed có thể làm backlog tăng. Quyết định phải dựa trên mức độ quan trọng và được thể hiện trong runbook, không phải fallback ngầm.

## Xử lý Retry-After đúng cách

### Đọc header và lưu thời điểm retry

Với HTTP 429, parse Retry-After theo contract Slack. Slack thường cung cấp số giây cần chờ. Adapter cần chuyển giá trị thành một deadline và ghi vào shared bucket.

Nếu header thiếu hoặc không hợp lệ, dùng fallback backoff bảo thủ theo policy và ghi nhận response bất thường; không retry ngay lập tức.

Không làm tròn xuống khiến retry sớm hơn. Không dùng giá trị retry do payload JSON không đáng tin cậy để thay thế header HTTP.

### Không retry trước deadline

Nếu Slack trả Retry-After là 30 giây, scheduler không được gửi lại sau 2 giây chỉ vì exponential backoff local ngắn hơn. Jitter có thể được cộng thêm sau deadline để phân tán nhiều worker; không được trừ vào thời gian Slack yêu cầu.

Một công thức:

\[
nextAttemptAt = cooldownUntil + U(0, jitterWindow)
\]

Trong đó cooldownUntil đã được tính từ Retry-After. Jitter chỉ làm lần retry muộn hơn.

### Cooldown phải áp dụng đúng bucket

Nếu 429 được trả cho method/workspace bucket, cập nhật bucket đó cho mọi delivery cùng phạm vi. Không chỉ đặt delay cho một delivery riêng lẻ. Nếu 429 xuất phát từ channel pacing, cập nhật bucket channel tương ứng theo contract và evidence thực tế.

Không đóng băng mọi workspace hoặc mọi Slack method chỉ vì một bucket bị giới hạn. Cũng không chỉ defer một channel nếu response cho thấy method/workspace bucket đang bị giới hạn chung.

## Phân loại lỗi để không biến lỗi cấu hình thành retry storm

| Kết quả | Hành động |
|---|---|
| HTTP 429 với Retry-After | Cập nhật shared cooldown, defer mọi request cùng bucket |
| HTTP 5xx | Retry có giới hạn, backoff và jitter; kiểm tra side effect nếu kết quả mơ hồ |
| Timeout hoặc connection reset | UNKNOWN nếu request có thể đã tới Slack; reconcile trước retry |
| HTTP 200, ok=false, not_in_channel | Sửa membership hoặc destination; không retry liên tục |
| HTTP 200, ok=false, channel_not_found | Sửa cấu hình channel; không retry cùng đích |
| HTTP 200, ok=false, invalid_blocks | Sửa payload; không retry nguyên payload |
| invalid_auth hoặc token_revoked | Dừng delivery cho installation, yêu cầu reauthorization |
| msg_too_long | Rút gọn nội dung hoặc chia phần theo policy; không retry y nguyên |
| Slack accepted, database save thất bại | Ghi nhận UNKNOWN/evidence persistence failure và đối soát |

HTTP 200 với ok=false không phải HTTP 429. Không cập nhật cooldown toàn workspace cho lỗi payload hoặc membership. Cũng không retry vô hạn các lỗi permanent.

## Java/Spring: retry owner và adapter một attempt

### Biểu diễn kết quả rate limit

~~~java
public record SlackRateLimitFailure(
    String appId,
    String workspaceId,
    String method,
    String channelId,
    Duration retryAfter,
    Instant retryNotBefore
) {}
~~~

Adapter nên trả lỗi có cấu trúc thay vì chỉ ném RuntimeException chứa raw response. Không đưa token, Authorization header, webhook URL hoặc capability URL vào exception message.

### HTTP adapter không tự retry

~~~java
public SlackApiResult postMessage(SlackMessage message) {
    ResponseEntity<String> response = restClient.post()
        .uri("/chat.postMessage")
        .body(message.toRequest())
        .retrieve()
        .onStatus(
            status -> status.value() == 429,
            (request, httpResponse) -> {
                Duration retryAfter = parseRetryAfter(
                    httpResponse.getHeaders().getFirst("Retry-After")
                );
                throw new SlackRateLimitedException(retryAfter);
            }
        )
        .toEntity(String.class);

    return parseSlackResponse(response);
}
~~~

Đây là skeleton dùng Spring RestClient; adapter thực tế cần cấu hình token, timeout, status handler cho 4xx/5xx và JSON parsing. Đảm bảo HTTP client bên dưới không tự retry cùng request. Nếu dùng Slack SDK, kiểm tra đúng phiên bản đang pin để xác định có automatic retry/rate-limit handling hay không.

### Scheduler là nơi lên lịch retry

~~~java
public void handleRateLimit(
        Delivery delivery,
        SlackRateLimitedException failure) {

    Instant retryAt = clock.instant().plus(failure.retryAfter());

    limiter.extendCooldown(
        delivery.appId(),
        delivery.workspaceId(),
        "chat.postMessage",
        retryAt
    );

    deliveryRepository.deferUntil(
        delivery.id(),
        retryAt,
        "SLACK_RATE_LIMITED"
    );
}
~~~

Ví dụ rút gọn này dùng Clock của ứng dụng để minh họa. Với multi-instance, nên để shared limiter tính thời điểm bằng nguồn thời gian tập trung/Redis TIME và trả về deadline đã chuẩn hóa. Mọi delivery cùng bucket phải nhìn thấy deadline chung.

### Worker không ngủ trong lúc cooldown

~~~java
public void dispatch(Delivery delivery) {
    PermitResult permit = limiter.acquire(
        delivery.appId(),
        delivery.workspaceId(),
        delivery.channelId(),
        "chat.postMessage"
    );

    if (!permit.granted()) {
        deliveryRepository.deferUntil(
            delivery.id(),
            permit.nextAllowedAt(),
            "RATE_LIMIT_WAIT"
        );
        return;
    }

    try {
        SlackApiResult result = slackGateway.postMessage(delivery.message());
        resultHandler.record(delivery, result);
    } catch (SlackRateLimitedException ex) {
        retryHandler.handleRateLimit(delivery, ex);
    }
}
~~~

Đây là skeleton, cần bổ sung claim lease, transaction boundaries và exception mapping. Không dùng Thread.sleep để chờ Retry-After; lưu next_attempt_at để worker xử lý delivery khác trong lúc chờ.

## Ví dụ cấu hình retry và limiter

Một cấu hình nội bộ có thể tách rõ retry owner và limiter backend:

~~~yaml
slack:
  delivery:
    retry-owner: SCHEDULER
    max-attempts: 5
    base-backoff: 2s
    max-backoff: 5m
    jitter: true
  limiter:
    backend: REDIS
    fail-mode: PAUSE
    channel-pacing-enabled: true
    workspace-method-limits-enabled: true
  http:
    automatic-retries: false
~~~

Đây là ví dụ cấu hình, không phải các giá trị bắt buộc. max-attempts, base-backoff và max-backoff cần dựa trên SLO, loại notification và retry budget. Nếu Slack SDK có retry tự động, property automatic-retries phải được thay bằng cấu hình thật của SDK hoặc adapter tương ứng; không giả định một property generic có thể điều khiển mọi thư viện.

Trong deployment nhiều replica, mode, rate factor và cooldown phải được chia sẻ. Không để mỗi pod có một file cấu hình limiter khác nhau.

## Chẩn đoán 429 kéo dài theo thứ tự

Khi 429 kéo dài, thực hiện theo trình tự để tìm đúng nguyên nhân:

1. **Xác định phạm vi:** workspace, app, method, channel và transport của các response 429.
2. **Đo amplification:** so sánh logical delivery với HTTP attempt, SDK invocation và scheduler attempt.
3. **Kiểm tra Retry-After:** xác minh lần retry tiếp theo không xảy ra trước deadline.
4. **Kiểm tra mọi tầng retry:** HTTP client, Slack SDK, resilience library, service và queue scheduler.
5. **Kiểm tra limiter:** local memory hay Redis/central dispatcher; tất cả replica có dùng cùng bucket key không.
6. **Kiểm tra scale:** số replica, worker concurrency và các service khác cùng dùng installation.
7. **Kiểm tra clock:** đồng hồ các pod và Redis có đồng bộ; có pod nào tự kết luận cooldown đã hết sớm không.
8. **Kiểm tra retry storm:** nhiều delivery có cùng next_attempt_at khiến chúng thức dậy đồng loạt không.
9. **Kiểm tra loại lỗi:** 429 thật hay HTTP 200 với ok=false do scope/channel/payload.
10. **Hạ tốc độ có kiểm soát:** pause retry loop dư thừa, áp dụng shared cooldown và slow start backlog.

Không tăng worker count khi chưa xác định limiter. Nếu bottleneck là Slack quota, thêm worker chỉ tăng số request đồng thời và mức độ 429.

## Metrics và logs cần có

Theo dõi các metric:

| Metric | Mục đích |
|---|---|
| slack_http_attempt_total | Tổng HTTP request thực tế gửi tới Slack |
| slack_logical_delivery_total | Số ý định gửi nghiệp vụ |
| slack_retry_total{owner,reason} | Số lần retry theo tầng sở hữu và nguyên nhân |
| slack_rate_limited_total{method,transport} | Số HTTP 429 |
| slack_retry_after_seconds | Thời gian Slack yêu cầu chờ |
| slack_shared_cooldown_seconds | Thời gian cooldown còn lại của bucket |
| slack_limiter_denied_total{scope} | Số lần channel/workspace bucket từ chối permit |
| slack_delivery_queue_age_seconds | Tuổi delivery đang chờ |
| slack_delivery_unknown_total | Số delivery chưa rõ side effect |
| slack_http_accepted_total | Số request Slack xác nhận thành công |

Không dùng workspace ID, channel ID, delivery ID hoặc message ts làm metric label nếu chúng tạo cardinality cao. Dùng logs/traces có kiểm soát để tra cứu chi tiết.

Log nên ghi:

- delivery ID và attempt ID.
- app/workspace context đã chuẩn hóa.
- method và transport.
- pod/instance ID.
- HTTP status và Slack error code đã làm sạch.
- Retry-After, cooldown deadline và next_attempt_at.
- limiter backend và bucket scope.
- số HTTP attempt cho mỗi logical delivery.

Không ghi bot token, Authorization header, webhook URL hoặc response_url.

## Kiểm thử chứng minh không còn retry lồng nhau

Dùng WireMock hoặc MockWebServer để kiểm thử mà không gửi message thật tới Slack.

| Kịch bản | Kết quả mong đợi |
|---|---|
| HTTP 429, Retry-After 30 | Scheduler defer ít nhất 30 giây; adapter không retry nội bộ |
| HTTP client có retry cấu hình vô tình bật | Test phát hiện số request lớn hơn một cho một gateway invocation |
| SDK tự retry 429 | Test contract phát hiện nhiều HTTP attempt; cấu hình lại SDK hoặc bỏ retry ở scheduler theo quyết định kiến trúc |
| 4 delivery worker cùng bucket | Tất cả dùng chung cooldown deadline |
| 4 pod cùng gửi một channel | Tổng permit không vượt shared channel pacing |
| Pod A nhận 429, pod B chưa nhận | Pod B vẫn bị shared cooldown chặn |
| Pod restart giữa cooldown | State Redis còn hiệu lực; pod mới không gửi sớm |
| Redis cooldown được gia hạn | Deadline mới là max của deadline cũ và deadline mới |
| Retry-After bị thiếu hoặc malformed | Dùng fallback bảo thủ, không retry tức thì |
| HTTP 200 với ok=false | Không cập nhật cooldown 429 |
| Timeout sau khi server nhận request | Delivery UNKNOWN; reconciliation trước retry |
| Nhiều delivery có cùng deadline | Jitter dương phân tán, không retry trước Retry-After |
| Redis không khả dụng | Fail mode đúng policy; không tự mở local full-rate limiter |
| Hai service cùng dùng một installation | Cùng bucket key và chia sẻ quota |

### Test retry amplification

Một test quan trọng là đếm số request HTTP cho một logical delivery:

1. Stub server trả HTTP 429.
2. Gọi một lần scheduler/dispatcher.
3. Xác minh adapter tạo đúng một HTTP request.
4. Xác minh delivery được lưu RETRY_WAIT với deadline.
5. Di chuyển fake Clock qua deadline và kích hoạt scheduler.
6. Xác minh có đúng một attempt mới.
7. Kiểm tra SDK/client không phát request phụ ngoài scheduler.

Không dùng Thread.sleep dài. Inject Clock và scheduler để kiểm soát thời gian.

### Test distributed limiter

Có thể dùng Redis test container hoặc Redis test instance dùng chung cho nhiều limiter client:

1. Tạo hai limiter client đại diện hai pod.
2. Cùng acquire permit cho một bucket.
3. Xác minh tổng số permit trong cửa sổ không vượt quota.
4. Cập nhật cooldown qua client A.
5. Xác minh client B bị từ chối cho tới deadline.
6. Restart một client và xác minh state vẫn tồn tại.
7. Gửi hai cập nhật cooldown cạnh tranh và xác minh deadline lớn hơn được giữ lại.

Test dùng in-memory fake không chứng minh atomicity của Redis Lua hoặc transaction. Cần integration test với Redis thật trong CI để kiểm tra race và expiry.

## Rollout sửa lỗi an toàn

Khi production đang có 429 kéo dài, thay đổi nên được triển khai từng bước:

1. Ghi nhận baseline: số pod, attempt/delivery, 429, Retry-After và queue age.
2. Xác định tầng retry đang nhân request; cấu hình chỉ một retry owner.
3. Bật shared limiter/cooldown trong môi trường staging và test nhiều client.
4. Deploy shared limiter trước khi scale worker; xác minh tất cả pod dùng cùng key schema.
5. Giảm concurrency ban đầu và bật cooldown handling.
6. Theo dõi accepted rate, 429 và amplification ratio.
7. Drain backlog chậm, có priority/fairness và reconciliation UNKNOWN.
8. Tăng concurrency chỉ khi shared limiter chứng minh ứng dụng chưa chạm quota.
9. Giữ rollback switch để pause dispatcher nếu 429 hoặc duplicate tăng trở lại.

Không thay key schema của Redis mà không có kế hoạch migration. Nếu pod cũ và mới dùng hai namespace khác nhau trong rolling deployment, chúng có thể tạo hai limiter độc lập và vượt quota. Dùng versioned key schema với rollout có phối hợp, hoặc pause sender trong lúc chuyển đổi.

## Checklist trước khi phát hành

- [ ] Chỉ có một tầng sở hữu retry cho logical delivery.
- [ ] HTTP client và Slack SDK không tạo retry loop trùng với scheduler.
- [ ] Tổng HTTP attempts được đo riêng với logical delivery count.
- [ ] Retry-After được đọc từ header HTTP và không bị rút ngắn.
- [ ] HTTP 429 được phân biệt với HTTP 200 và ok=false.
- [ ] Workspace/method limiter và channel pacing được tách đúng phạm vi.
- [ ] Tất cả replica/service dùng shared limiter state.
- [ ] Cooldown update là atomic và giữ deadline lớn nhất.
- [ ] Dùng shared time source hoặc Redis TIME để tránh clock skew.
- [ ] Pod restart không xóa cooldown.
- [ ] Redis outage có fail-mode được định nghĩa; không tự fail-open mỗi pod.
- [ ] Retry được lưu next_attempt_at; worker không sleep trong lúc chờ.
- [ ] Timeout mơ hồ chuyển UNKNOWN và reconcile trước retry.
- [ ] Có retry budget, DLQ và jitter dương sau Retry-After.
- [ ] Có metric amplification ratio, 429, cooldown, limiter deny và queue age.
- [ ] Có test nhiều limiter client dùng chung Redis.
- [ ] Có rollout/rollback plan cho shared key schema và retry owner.

## Kết luận

Lỗi 429 kéo dài thường không được giải quyết bằng cách tăng số lần retry. Retry lồng nhau giữa scheduler, Slack SDK và HTTP client có thể nhân số request trên mỗi logical delivery; limiter chỉ lưu trong JVM khiến tổng tốc độ nhân theo số replica. Hãy chọn một retry owner, để adapter thực hiện một HTTP attempt, đọc Retry-After và lưu cooldown dùng chung theo đúng workspace/method bucket; đồng thời điều tiết channel posting bằng bucket riêng. Dùng Redis hoặc dispatcher trung tâm với cập nhật atomic, shared time source và policy fail-safe. Đo riêng logical delivery với HTTP attempts, kiểm thử nhiều instance, rồi rollout bằng slow start. Cách này giúp mọi pod cùng tôn trọng một giới hạn và ngăn retry tiếp tục khuếch đại tình trạng rate limit.
