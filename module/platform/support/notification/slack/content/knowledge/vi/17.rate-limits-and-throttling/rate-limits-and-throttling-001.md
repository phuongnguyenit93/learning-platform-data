# Hạn mức theo method, app, workspace và channel

## 1. Vì sao phải hiểu đúng phạm vi rate limit?

Một ứng dụng Java/Spring có thể gửi thông báo từ nhiều service, worker và instance cùng lúc. Một worker gửi cảnh báo lỗi, worker khác báo tác vụ hoàn tất, trong khi scheduler gửi bản tổng hợp định kỳ. Nếu mỗi thành phần tự đếm số request mà không chia sẻ thông tin, tổng lưu lượng thực tế có thể vượt giới hạn của Slack dù từng thành phần tưởng rằng mình gửi rất ít.

Slack áp dụng rate limit theo nhiều phạm vi. Với Web API, giới hạn cơ bản được tính theo **API method, app và workspace**. Riêng việc đăng message còn có quy tắc điều tiết theo **channel**. Vì vậy, chỉ giới hạn tổng số request của toàn ứng dụng là chưa đủ; cũng không thể coi mỗi bot token là một hạn mức độc lập.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng gửi cảnh báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ qua Incoming Webhooks, Slack Web API, Slack SDK và Block Kit. Hiểu đúng phạm vi giúp thiết kế bộ điều tiết chung, phân phối công việc giữa nhiều worker, tôn trọng `Retry-After` và giữ channel không bị ngập thông báo.

## 2. Rate limit theo API method

Mỗi Web API method có một tier hoặc quy tắc giới hạn riêng. Ví dụ, `chat.postMessage`, `users.info` và `conversations.history` là những phương thức khác nhau nên không dùng chung một con số giới hạn đơn giản.

Slack mô tả các tier Web API theo mức lưu lượng tối thiểu thường được cho phép, chẳng hạn Tier 1, Tier 2, Tier 3, Tier 4 và nhóm Special. Các con số trong mô tả tier có dạng mức request mỗi phút tối thiểu (`1+`, `20+`, `50+`, `100+`); dấu `+` có ý nghĩa quan trọng. Không nên hiểu các mức này là quota cứng được bảo đảm trong mọi tình huống, cũng không nên tự gán một method vào tier chỉ dựa trên tên hoặc mức độ phổ biến.

Khi thiết kế, hãy tra cứu tier và ghi chú rate limit ngay trên trang tài liệu của method đang gọi. Một số phương thức có quy tắc đặc biệt hoặc thay đổi theo loại ứng dụng, cách phân phối app và chính sách Slack hiện hành. Nếu một ứng dụng gọi nhiều method, mỗi method cần được theo dõi riêng.

Ví dụ: việc gọi `chat.postMessage` bị giới hạn không nhất thiết có nghĩa `users.info` cũng đã chạm giới hạn. Tuy nhiên, nếu ứng dụng dùng một queue chung không phân loại method, các request không liên quan có thể bị chặn theo cùng một hàng đợi và gây chậm không cần thiết.

## 3. Phạm vi app và workspace

Đối với Web API, Slack tính giới hạn theo tổ hợp app, workspace và method. Có thể hình dung khóa của một bucket cơ bản như sau:

```text
appId + teamId + apiMethod
```

Trong đó:

- `appId` xác định Slack app đang gọi API.
- `teamId` xác định workspace mà request đang tác động.
- `apiMethod` là phương thức cụ thể, ví dụ `chat.postMessage`.

Hệ quả quan trọng:

- Hai bot token thuộc cùng một Slack app và cùng workspace không mặc nhiên có hai hạn mức độc lập cho cùng method.
- Nhiều instance của cùng ứng dụng cùng dùng một app installation phải phối hợp lưu lượng.
- Cùng một app được cài ở hai workspace có các phạm vi workspace riêng; không cộng tất cả request của mọi workspace vào một bucket duy nhất rồi xem đó là giới hạn Slack.
- Hai Slack app khác nhau không nên bị coi là cùng một app bucket chỉ vì chúng gửi tới cùng một workspace.

Với Slack Enterprise Grid, không nên mặc định một hạn mức workspace là hạn mức chung cho toàn bộ organization. Hãy dùng đúng workspace context mà API request tác động và kiểm tra hướng dẫn của method/app installation tương ứng.

Token là thông tin xác thực, không phải định danh của bucket rate limit. Đổi token nhưng vẫn dùng cùng app và workspace không có nghĩa ứng dụng được thêm một quota mới. Đây là lý do bộ điều tiết cần khóa theo app/workspace/method thay vì chỉ theo token string.

## 4. Quy tắc riêng khi đăng message vào channel

`chat.postMessage` có quy tắc gửi message riêng ngoài tier Web API. Slack khuyến nghị khoảng **một message mỗi giây cho mỗi channel**. Slack có thể chấp nhận burst ngắn, nhưng burst không phải hạn mức ổn định để ứng dụng dựa vào. Ngoài giới hạn theo channel, ứng dụng còn phải tuân thủ giới hạn tổng thể áp dụng cho việc đăng message trong workspace.

Vì vậy, một hệ thống có thể gặp hai tình huống:

1. Một channel nhận quá nhiều message trong thời gian ngắn dù tổng lưu lượng toàn workspace còn thấp.
2. Nhiều channel cùng nhận message với tần suất cao, khiến tổng lưu lượng gửi message của workspace chạm giới hạn.

Một bucket channel có thể được biểu diễn bằng:

```text
appId + teamId + channelId + messageMethod
```

Đây là khóa điều tiết ở tầng ứng dụng. Nó bổ sung cho bucket method/app/workspace; không thay thế bucket đó. Một request gửi message cần được phép qua cả hai điều kiện: hạn mức method/workspace và nhịp gửi của channel đích.

Incoming Webhooks cũng chịu giới hạn gửi message tương tự theo channel. Vì webhook URL gắn với channel đã chọn, nhiều worker hoặc nhiều webhook cùng đăng vào một channel vẫn cần phối hợp để tránh vượt nhịp. Không nên cho rằng mỗi webhook URL có một quota độc lập đủ để gửi nhanh hơn vào cùng channel.

## 5. Mô hình nhiều bucket cho một request

Một request `chat.postMessage` cần được kiểm tra qua ít nhất hai lớp điều tiết:

| Bucket | Khóa tham khảo | Mục đích |
| --- | --- | --- |
| Method/workspace | `appId + teamId + chat.postMessage` | Hạn chế tổng request method trong workspace. |
| Channel posting | `appId + teamId + channelId` | Giữ nhịp message của một channel. |

Nếu ứng dụng gọi method khác như `conversations.history`, request đó dùng bucket method/workspace tương ứng. Không áp dụng giới hạn một message mỗi giây của `chat.postMessage` cho tất cả method Slack.

```mermaid
flowchart TD
    A[Notification ready] --> B[Resolve app and workspace]
    B --> C[Acquire method/workspace permit]
    C --> D{Posting a message?}
    D -->|No| G[Dispatch API request]
    D -->|Yes| E[Acquire channel pacing permit]
    E --> F{Both permits available?}
    F -->|No| H[Queue until eligible]
    H --> C
    F -->|Yes| G
    G --> I[Record response and rate-limit signal]
```

Khi có nhiều điều kiện, request chỉ được dispatch khi tất cả bucket liên quan đều cho phép. Nếu bucket method đang bị tạm dừng do 429, request cùng method/workspace cần chờ. Nếu chỉ một channel đang bị điều tiết, các channel khác có thể tiếp tục nếu bucket method/workspace còn khả năng và Slack chưa yêu cầu dừng rộng hơn.

## 6. Hiểu response HTTP 429 và `Retry-After`

Khi vượt rate limit, Slack trả HTTP `429 Too Many Requests` và header `Retry-After` cho biết số giây cần chờ trước khi gọi lại. Đây là chỉ dẫn từ Slack, phải được ưu tiên hơn khoảng chờ tự chọn của ứng dụng.

Ví dụ response minh họa:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
```

Giá trị `30` nghĩa là chờ ít nhất 30 giây trước khi retry request bị giới hạn. Ứng dụng có thể thêm jitter dương sau thời điểm này để nhiều worker không đồng loạt retry, nhưng không được gửi sớm hơn thời gian Slack yêu cầu.

Không nên:

- Bỏ qua `Retry-After` và retry ngay.
- Retry liên tục theo vòng lặp không có khoảng chờ.
- Dùng một khoảng delay cố định cho mọi method và mọi workspace.
- Đánh dấu 429 là lỗi vĩnh viễn trong khi Slack đã cung cấp thời gian có thể thử lại.
- Cho một worker chờ bằng `Thread.sleep` trong khi giữ transaction hoặc thread xử lý request quan trọng.

Thay vào đó, ghi nhận `retryAt`, giải phóng worker và đưa công việc trở lại scheduler/queue vào thời điểm phù hợp. Nếu nhiều worker cùng dùng bucket bị giới hạn, cập nhật trạng thái pause dùng chung để các worker khác cũng tôn trọng `Retry-After`.

## 7. Áp dụng `Retry-After` đúng phạm vi

Slack 429 cho biết request bị giới hạn, nhưng ứng dụng cần xác định các công việc nào nên bị tạm dừng. Đối với Web API, cách an toàn là cập nhật trạng thái rate limit cho bucket method/app/workspace liên quan. Với `chat.postMessage`, đồng thời quản lý nhịp gửi của channel bị ảnh hưởng.

Không nên dừng toàn bộ hệ thống hoặc mọi workspace chỉ vì một channel nhận 429. Cũng không nên chỉ dừng worker vừa nhận response trong khi worker khác tiếp tục gửi cùng method/workspace hoặc cùng channel.

Ví dụ chính sách:

| Tình huống | Phạm vi điều tiết nên xem xét |
| --- | --- |
| `chat.postMessage` nhận 429 khi gửi vào channel A | Pause bucket method/workspace liên quan và channel A theo chính sách bảo thủ. |
| Method đọc lịch sử nhận 429 | Pause bucket của method đọc đó trong workspace tương ứng. |
| Workspace A bị rate limit | Không tự động pause workspace B nếu không có tín hiệu giới hạn ở B. |
| Một app token khác của cùng app/workspace tiếp tục gửi cùng method | Dùng chung bucket logic, không coi token khác là quota mới. |
| Webhook vào channel A nhận 429 | Điều tiết các lần đăng tiếp theo vào channel A, kể cả từ worker khác dùng webhook cùng đích. |

Header `Retry-After` không mô tả mọi chi tiết nội bộ của hệ thống quota. Nếu không thể xác định Slack giới hạn ở bucket nhỏ hơn hay rộng hơn, hãy áp dụng cách pause bảo thủ cho phạm vi method/workspace của request và không suy diễn rằng các bucket không liên quan cũng bị chặn.

## 8. Thiết kế rate limiter ở tầng ứng dụng

Một hệ thống gửi nhiều loại thông báo nên có một `RateLimitCoordinator` tập trung thay vì mỗi service tự đếm request. Thành phần này nhận metadata của request, kiểm tra bucket liên quan, cấp permit hoặc trả về thời điểm có thể gửi.

Ví dụ kiểu dữ liệu:

```java
public record MethodRateLimitKey(
    String appId,
    String teamId,
    String method
) {}

public record ChannelRateLimitKey(
    String appId,
    String teamId,
    String channelId
) {}

public record DispatchRequest(
    String notificationId,
    String appId,
    String teamId,
    String method,
    String channelId,
    String payloadReference
) {}
```

`channelId` có thể null với method không đăng message. Không đưa token hoặc webhook URL vào rate-limit key. Với Incoming Webhooks, ứng dụng có thể dùng một transport key riêng nhưng vẫn phải điều tiết theo workspace và channel đích.

Một port nội bộ có thể là:

```java
public interface RateLimitCoordinator {
    PermitDecision acquire(DispatchRequest request, Instant now);

    void defer(MethodRateLimitKey key, Instant retryAt);

    void defer(ChannelRateLimitKey key, Instant retryAt);
}

public record PermitDecision(
    boolean allowed,
    Instant nextEligibleAt
) {}
```

Đây là hợp đồng minh họa, không phải API của Slack SDK. Implementation có thể dùng token bucket, leaky bucket, sliding window hoặc bộ lập lịch theo thời điểm. Với giới hạn theo channel, một hàng đợi tuần tự cho từng channel thường dễ hiểu và dễ bảo toàn thứ tự hơn việc cho nhiều thread cùng cạnh tranh một bộ đếm.

## 9. Token bucket và pacing theo channel

Token bucket phù hợp để mô hình hóa một hạn mức có thể tích lũy một lượng burst nhỏ. Bucket có tốc độ nạp token và dung lượng tối đa; mỗi request tiêu thụ một token. Nếu bucket chưa có token, request chờ tới khi token tiếp theo được nạp.

Tuy nhiên, không nên cấu hình bucket để tận dụng burst tối đa mà Slack chưa cam kết. Với `chat.postMessage`, có thể dùng pacing theo channel để lên lịch tối đa khoảng một message mỗi giây, đồng thời áp dụng bucket method/workspace riêng cho tổng lưu lượng. Khi Slack trả 429, thời điểm `Retry-After` phải ghi đè lịch gửi sớm hơn.

Ví dụ pseudocode cho một channel:

```text
nextAllowedAt[channel] = max(now, nextAllowedAt[channel])
dispatchAt = nextAllowedAt[channel]
nextAllowedAt[channel] = dispatchAt + channelInterval
```

`channelInterval` có thể được đặt xấp xỉ một giây cho luồng message thông thường, sau đó điều chỉnh theo chính sách và response thực tế. Đây là pacing phía ứng dụng, không phải lời khẳng định rằng Slack luôn cho phép đúng một message mỗi giây trong mọi trường hợp.

Nếu một channel có nhiều loại message, tất cả phải đi qua cùng bộ điều tiết channel. Không tạo một limiter riêng cho cảnh báo, limiter khác cho kết quả tác vụ và limiter thứ ba cho cập nhật nghiệp vụ nếu chúng cùng đăng vào một channel.

## 10. Điều tiết khi ứng dụng chạy nhiều instance

Một limiter lưu trong bộ nhớ JVM chỉ thấy request do instance đó gửi. Nếu có bốn instance và mỗi instance tự cho phép một message mỗi giây vào cùng channel, tổng cộng có thể thành bốn message mỗi giây.

Với triển khai nhiều node, cần một cơ chế phối hợp dùng chung:

- Redis với atomic operation hoặc Lua script để cấp permit và lưu `nextAllowedAt`/`retryAt`.
- Database có cập nhật nguyên tử hoặc bảng bucket nếu tải không cao và cần tính bền vững.
- Một queue partition theo `teamId + channelId` để chỉ một consumer xử lý tuần tự message của channel.
- Một scheduler trung tâm phân phối permit cho các worker.

Khóa phân tán cần có TTL hoặc cơ chế phục hồi để worker chết không giữ khóa mãi. Nếu dùng Redis, cấu hình authentication, TLS, ACL và thời hạn dữ liệu phù hợp. Không lưu Slack token hoặc webhook URL trong rate-limit record.

Slack Java SDK có `AsyncMethodsClient` và `MetricsDatastore` để hỗ trợ điều tiết Web API trong SDK. `MemoryMetricsDatastore` nằm trong JVM; nếu cần metrics dùng chung giữa nhiều node, có thể cấu hình datastore Redis theo hướng dẫn của phiên bản SDK. Tuy nhiên, datastore metrics không thay thế queue nghiệp vụ bền vững, và ứng dụng vẫn cần phối hợp giới hạn theo channel cũng như các transport webhook.

## 11. Kết hợp với `AsyncMethodsClient` và xử lý 429

`AsyncMethodsClient` có hàng chờ nội bộ và theo dõi metrics để điều tiết Web API. Theo mặc định, SDK tự retry khi Slack trả HTTP 429 dựa trên `Retry-After`. Future có thể chỉ hoàn tất sau khi request được gửi lại và nhận response cuối cùng.

Ứng dụng có thể chọn một trong hai hướng:

**Để SDK xử lý 429:** phù hợp khi chính sách retry mặc định đáp ứng yêu cầu. Application vẫn theo dõi thời gian hoàn tất, queue size và lỗi cuối cùng; không bọc thêm một vòng retry mù quáng quanh cùng request.

**Bật `rejectRateLimitedCalls`:** SDK chuyển 429 thành exceptional completion để ứng dụng tự đọc `Retry-After` và đưa notification trở lại scheduler/queue. Hàng chờ và cơ chế điều tiết nội bộ của async client vẫn tồn tại; tùy chọn này không tắt queue.

Với `MethodsClient` đồng bộ, request được gửi trực tiếp và ứng dụng phải xử lý response/exception theo chính sách riêng. Không giả định `MethodsClient` tự điều tiết giống `AsyncMethodsClient`.

Không nên đồng thời để SDK tự retry 429 và để application coi mọi future lỗi là cần retry lại toàn bộ notification. Cách làm đó có thể tạo hai tầng retry, làm tăng độ trễ và gây gửi trùng khi kết quả chưa rõ. Chọn một nơi chịu trách nhiệm chính cho việc lên lịch retry và ghi nhận attempt.

## 12. Queue nghiệp vụ, backpressure và thứ tự thông báo

Rate limiter chỉ quyết định request nào có thể được gửi ở thời điểm hiện tại. Nó không quyết định sự kiện nào đáng gửi, cũng không giữ công việc bền vững khi process dừng.

Một kiến trúc đáng tin cậy thường có:

1. **Outbox hoặc durable queue:** lưu notification cùng transaction nghiệp vụ.
2. **Dispatcher:** lấy công việc tới hạn và xác định installation, method, channel.
3. **Rate limit coordinator:** cấp permit theo method/workspace và channel.
4. **Transport adapter:** gọi Slack Web API hoặc Incoming Webhook.
5. **Delivery tracker:** lưu kết quả, `Retry-After`, lỗi và số lần thử.

Khi queue tăng, áp dụng backpressure:

- Gộp các cảnh báo trùng theo incident key.
- Bỏ hoặc gom các heartbeat/tiến độ không có thay đổi đáng kể.
- Ưu tiên cảnh báo critical và thông báo cần hành động.
- Giới hạn số message chờ theo tenant và channel.
- Đặt thời hạn hữu ích cho notification; không gửi một cảnh báo cũ khi nó đã hết giá trị.
- Giữ thứ tự các message có quan hệ, ví dụ `STARTED` trước `COMPLETED`.

Không để một channel có backlog lớn chặn toàn bộ channel khác. Có thể partition queue theo workspace/channel và dùng bộ điều phối method/workspace ở lớp trên để vẫn tuân thủ hạn mức tổng.

## 13. Ví dụ luồng điều tiết trong Java/Spring

Ví dụ dưới đây minh họa ý tưởng dispatcher kiểm tra permit trước khi gọi transport. Các repository, coordinator và transport là thành phần nội bộ của ứng dụng:

```java
public void dispatch(QueuedNotification item) {
    DispatchRequest request = new DispatchRequest(
        item.notificationId(),
        item.appId(),
        item.teamId(),
        "chat.postMessage",
        item.channelId(),
        item.payloadReference()
    );

    PermitDecision decision = rateLimits.acquire(request, clock.instant());
    if (!decision.allowed()) {
        queue.defer(item.notificationId(), decision.nextEligibleAt());
        return;
    }

    deliveryTracker.markInFlight(item.notificationId());
    slackTransport.postMessage(item)
        .whenComplete((result, error) -> {
            if (error == null && result.success()) {
                deliveryTracker.markSent(item.notificationId(), result.messageTs());
            } else if (result != null && result.isRateLimited()) {
                Instant retryAt = clock.instant().plus(result.retryAfter());
                rateLimits.defer(request.methodKey(), retryAt);
                rateLimits.defer(request.channelKey(), retryAt);
                queue.defer(item.notificationId(), retryAt);
            } else {
                deliveryTracker.recordFailure(item.notificationId(), error, result);
            }
        });
}
```

Đây là pseudocode kiến trúc: các hàm `methodKey()`, `channelKey()`, `isRateLimited()` và `retryAfter()` cần được định nghĩa trong model nội bộ. Phần xử lý `result == null` khi `error != null` cần được phân loại thêm; timeout sau dispatch có thể là kết quả chưa xác định, không được mặc định retry như lỗi chắc chắn chưa gửi.

Trong triển khai thật, việc cấp permit và đánh dấu công việc cần có thao tác nguyên tử phù hợp để hai worker không cùng nhận một notification. Không giữ database transaction mở trong khi chờ Slack response.

## 14. Rate limit cho Incoming Webhooks

Incoming Webhooks không gọi một Web API method như `chat.postMessage`, nhưng vẫn đăng message vào một channel và chịu quy tắc giới hạn gửi message tương ứng. Vì webhook URL gắn với channel, khóa pacing cần dựa trên workspace và channel đích đã cấu hình.

Một số điểm cần lưu ý:

- Nhiều webhook URL có thể cùng đăng vào một channel; cần phối hợp ở cấp channel.
- Webhook không cho phép đổi channel tùy ý bằng trường `channel` trong payload.
- Nếu webhook trả HTTP 429 và có `Retry-After`, phải chờ theo header.
- Nếu timeout sau khi POST, kết quả có thể chưa xác định giống Web API; không retry mù quáng.
- Webhook URL là secret, không dùng làm khóa metric hoặc ghi vào log.

Nếu hệ thống dùng cả webhook và Web API để đăng vào cùng một channel, hai transport vẫn phải chia sẻ channel pacing state. Nếu chúng có limiter riêng, tổng message thực tế có thể vượt nhịp mà từng limiter nghĩ rằng mình đang tuân thủ.

## 15. Phân biệt rate limit với các lỗi khác

Không phải mọi lỗi HTTP đều là rate limit. Cần phân loại để không áp dụng sai chính sách:

| Tình huống | Ý nghĩa | Xử lý |
| --- | --- | --- |
| HTTP 429 và `Retry-After` | Slack yêu cầu chờ do rate limit. | Pause bucket liên quan và lên lịch retry sau thời gian chỉ định. |
| HTTP 200, JSON `ok: false` như `missing_scope` | Request tới Slack nhưng bị từ chối do quyền hoặc dữ liệu. | Sửa scope, channel hoặc payload; không coi là 429. |
| HTTP 5xx | Lỗi máy chủ hoặc dịch vụ tạm thời. | Retry có backoff; với thao tác tạo message, cân nhắc kết quả chưa xác định. |
| Connect timeout chắc chắn trước dispatch | Request chưa được gửi tới Slack. | Có thể retry có giới hạn. |
| Read timeout sau dispatch | Không rõ Slack đã xử lý hay chưa. | Đánh dấu `UNKNOWN`, đối soát trước khi retry. |
| HTTP 400 do payload sai | Request không hợp lệ. | Sửa payload; retry nguyên request không có ích. |

Một lỗi rate limit có response rõ ràng thường cho biết request bị từ chối vì giới hạn. Timeout sau khi gửi là tình huống khác: nó không cho biết Slack đã xử lý hay chưa. Đừng đưa hai loại này vào cùng một bộ đếm retry.

## 16. Theo dõi rate limit và hiệu quả điều tiết

Một dashboard vận hành nên quan sát cả mức sử dụng và độ trễ do queue:

- Số request theo `appId`, `teamId` và method.
- Số message theo channel trong các khoảng thời gian ngắn.
- Số response 429 và tổng thời gian chờ `Retry-After`.
- Queue size theo workspace, method và channel.
- Tuổi notification chờ lâu nhất và độ trễ từ lúc tạo đến lúc gửi.
- Tỷ lệ delivery thành công, response `ok: false`, lỗi transport và kết quả `UNKNOWN`.
- Số notification bị gộp, hết hạn hoặc bỏ theo chính sách.

Metric label nên dùng ID đã được kiểm soát hoặc tên method; không đưa token, webhook URL, payload đầy đủ hoặc dữ liệu cá nhân vào label. Tránh tạo cardinality quá cao bằng cách gắn `notificationId` làm label metric; ID này phù hợp với log/trace hơn.

Các ngưỡng cảnh báo có thể gồm queue tăng liên tục, nhiều 429 trong cùng workspace, một channel có backlog lớn hoặc notification vượt thời hạn hữu ích. Cảnh báo về Slack sender nên có kênh dự phòng nếu chính Slack integration đang gặp vấn đề.

## 17. Kiểm thử giới hạn theo method, workspace và channel

Không kiểm thử rate limit bằng cách cố tình vượt ngưỡng trong channel production. Dùng unit test cho limiter và HTTP stub để mô phỏng response:

- **Method isolation:** 429 của `chat.postMessage` không tự động pause method đọc khác nếu không có tín hiệu liên quan.
- **Workspace isolation:** 429 ở workspace A không làm dừng workspace B.
- **App scope:** hai token của cùng app/workspace chia sẻ bucket logic; hai app khác nhau được phân biệt.
- **Channel pacing:** nhiều worker cùng đăng vào một channel phải được tuần tự hóa theo một bộ điều tiết chung.
- **Channel isolation:** backlog của channel A không nhất thiết chặn channel B khi method/workspace bucket vẫn còn khả năng.
- **Retry-After:** worker không gửi trước thời điểm Slack yêu cầu; jitter chỉ cộng thêm thời gian chờ.
- **Webhook coordination:** webhook và Web API cùng đăng vào một channel phải chia sẻ channel pacing.
- **Multi-node:** hai instance không thể cùng cấp permit vượt hạn mức do mỗi instance chỉ đếm local.
- **Backpressure:** queue có giới hạn và có chính sách gộp/ưu tiên khi tốc độ đầu vào vượt tốc độ gửi.
- **Unknown outcome:** timeout sau dispatch được xử lý khác HTTP 429 và không retry mù quáng.

Integration test có thể dùng workspace thử nghiệm với lưu lượng thấp để xác minh credential, channel và response. Các tình huống 429 nên mô phỏng bằng stub thay vì tạo tải lớn trên Slack thật.

## 18. Checklist thiết kế rate limit

- [ ] Mỗi Web API method có bucket riêng theo app và workspace.
- [ ] Không coi mỗi token của cùng app/workspace là một quota độc lập.
- [ ] Channel posting có pacing riêng, đặc biệt với `chat.postMessage`.
- [ ] Tổng lưu lượng workspace và lưu lượng từng channel đều được kiểm soát.
- [ ] Incoming Webhooks và Web API cùng đăng một channel chia sẻ channel limiter.
- [ ] HTTP 429 được xử lý theo `Retry-After`, có thể thêm jitter dương.
- [ ] Pause state được chia sẻ giữa worker/instance cùng phạm vi bucket.
- [ ] Queue nghiệp vụ bền vững tách biệt với queue nội bộ SDK.
- [ ] `AsyncMethodsClient` và `MethodsClient` được dùng đúng kỳ vọng về queue và retry.
- [ ] Không retry response `ok: false` như thể đó là 429.
- [ ] Timeout sau dispatch được phân loại riêng là kết quả chưa xác định.
- [ ] Có backpressure, gộp cảnh báo, ưu tiên và thời hạn notification.
- [ ] Metrics không chứa token, webhook URL hoặc payload nhạy cảm.
- [ ] Unit test bao phủ method, app, workspace, channel và nhiều node.

## 19. Nguyên tắc cần ghi nhớ

Rate limit Web API cơ bản được áp dụng theo tổ hợp app, workspace và method; riêng việc đăng message có thêm quy tắc theo channel. Vì vậy, một request đăng message cần được kiểm tra cả bucket method/workspace lẫn pacing của channel. Nhiều token của cùng app và workspace không tạo ra quota độc lập; nhiều instance phải phối hợp qua limiter hoặc queue dùng chung.

Khi nhận HTTP 429, tôn trọng `Retry-After`, pause đúng phạm vi bucket và đưa công việc trở lại queue vào thời điểm phù hợp. Dùng `AsyncMethodsClient` để tận dụng queue và retry 429 mặc định nếu phù hợp, hoặc bật `rejectRateLimitedCalls` khi ứng dụng muốn tự điều phối; tránh chồng nhiều tầng retry. Kết hợp rate limiter với Outbox, backpressure, gộp cảnh báo và metrics giúp hệ thống Java/Spring gửi message đúng nhịp, không làm channel bị quá tải và không bỏ sót cảnh báo quan trọng.

## Tài liệu tham khảo

- [Slack API — Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack API — chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack API — Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
