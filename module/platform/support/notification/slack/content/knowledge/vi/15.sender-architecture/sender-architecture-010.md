# Mở rộng nhiều instance mà vẫn giữ hạn mức theo workspace và channel

Khi ứng dụng Java/Spring chạy nhiều instance, mỗi instance có thể gửi thông báo Slack cùng lúc. Nếu mỗi tiến trình tự dùng một bộ đếm rate limit trong bộ nhớ, tổng lưu lượng gửi sẽ tăng theo số replica và dễ vượt giới hạn Slack. Để mở rộng sender an toàn, mọi instance cần phối hợp qua một bộ điều phối dùng chung, áp dụng hạn mức theo workspace, method và channel trước khi gửi request.

Slack áp dụng rate limit theo method và workspace; riêng `chat.postMessage` còn có giới hạn gửi theo channel. Mốc thường được tài liệu Slack nêu cho `chat.postMessage` là khoảng một message mỗi giây trên mỗi channel, với khả năng burst có kiểm soát. Đây là hướng dẫn vận hành, không phải quota cố định cho mọi method hoặc mọi workspace. Hạn mức thực tế có thể phụ thuộc method, loại ứng dụng và chính sách Slack đang áp dụng. Khi nhận HTTP 429, ứng dụng phải tôn trọng header `Retry-After`.

Thiết kế phù hợp cho nhiều instance gồm hàng đợi bền vững, router xác định workspace/channel, bộ giới hạn phân tán dùng chung và worker gửi có kiểm soát concurrency. Mỗi replica có thể xử lý công việc, nhưng quyết định cho phép gửi phải dựa trên trạng thái phối hợp mà tất cả replica cùng nhìn thấy.

```mermaid
flowchart TD
    A[Event nghiep vu] --> B[Outbox hoac message broker]
    B --> C[Recipient router]
    C --> D[Workspace + channel + method]
    D --> E[Distributed rate limiter]
    E -->|Chua den luot| F[Dat nextAttemptAt va dua lai queue]
    E -->|Duoc phep| G[Worker tren bat ky instance]
    G --> H[Slack Web API]
    H --> I{Response}
    I -->|Thanh cong| J[Luu ket qua va ACK]
    I -->|429| K[Cap nhat cooldown dung chung]
    I -->|Loi tam thoi| L[Backoff va retry]
    K --> B
    L --> B
```

## 1. Vì sao rate limiter trong bộ nhớ không đủ?

Giả sử một ứng dụng có ba replica. Mỗi replica có một `RateLimiter` cục bộ cho phép gửi một message mỗi giây tới channel `C_SUPPORT`. Nếu cả ba replica cùng nhận việc, mỗi replica có thể cho phép một request trong cùng một giây. Slack nhìn thấy ba request gần như đồng thời, dù từng tiến trình đều nghĩ mình đang tuân thủ giới hạn.

Vấn đề tương tự xuất hiện khi giới hạn theo method. Một method có thể được gọi từ nhiều service hoặc nhiều worker khác nhau; nếu mỗi nơi có bộ đếm riêng, tổng số request trong cùng workspace vượt ngưỡng đã cấu hình. Scale từ hai lên mười replica còn làm thay đổi tổng tốc độ gửi mà không cần có thay đổi nào trong mã nguồn.

| Cách quản lý | Một instance | Nhiều instance |
|---|---|---|
| `AtomicInteger`, `Semaphore` hoặc token bucket trong JVM | Kiểm soát được các thread trong tiến trình | Mỗi replica có trạng thái riêng, không biết lưu lượng của replica khác |
| Giới hạn theo số thread | Giới hạn concurrency cục bộ | Không giới hạn tổng request giữa các replica |
| Redis hoặc store dùng chung với thao tác nguyên tử | Dùng được | Các replica phối hợp trên cùng trạng thái |
| Scheduler tập trung | Điều phối một luồng gửi | Dễ kiểm soát, nhưng cần thiết kế HA và throughput phù hợp |

Rate limit và concurrency limit cũng là hai khái niệm khác nhau. Rate limit giới hạn số request trong một khoảng thời gian; concurrency limit giới hạn số request đang chạy đồng thời. Một hệ thống có thể tuân thủ một request mỗi giây nhưng vẫn có nhiều request đang mở nếu response chậm. Sender cần kiểm soát cả hai khi tải lớn.

## 2. Hiểu các phạm vi giới hạn của Slack

Không nên áp dụng một con số duy nhất cho mọi method. Các phạm vi quan trọng cần biểu diễn riêng trong kiến trúc:

| Phạm vi | Ví dụ khóa logic | Mục đích |
|---|---|---|
| Workspace + method | `workspace=prod, method=chat.postMessage` | Theo dõi quota method của workspace |
| Workspace + channel + method gửi message | `workspace=prod, channel=C123, method=chat.postMessage` | Giãn cách message gửi tới cùng channel |
| Workspace-wide message budget (nếu cần) | `workspace=prod, category=message-write` | Bảo vệ trước tổng lưu lượng message lớn |
| Cooldown sau HTTP 429 | `workspace=prod, method=chat.postMessage` | Tạm dừng các worker cùng phạm vi bị rate limit |
| Webhook đích (nếu dùng Incoming Webhooks) | `workspace=prod, channel=C123, transport=webhook` | Điều phối các lần gửi tới webhook/channel đó |

Slack Web API có rate limit theo method và workspace. `chat.postMessage` còn có giới hạn theo channel; ngoài giới hạn theo channel, workspace cũng có thể chịu giới hạn tổng. Do đó, chỉ có bucket theo channel là chưa đủ cho mọi tình huống. Ngược lại, chỉ có bucket workspace/method cũng có thể để nhiều replica gửi dồn vào cùng một channel.

Với các method khác như `conversations.history`, `users.list` hoặc `chat.getPermalink`, dùng policy theo method và workspace tương ứng. Không dùng quy tắc một message mỗi giây của `chat.postMessage` để suy ra quota của method đọc hoặc method khác. Hãy lưu tier và policy theo cấu hình có thể thay đổi, rồi đối chiếu tài liệu Slack hiện hành khi triển khai.

Một workspace có thể có nhiều token hoặc nhiều service cùng gọi Slack. Nếu cùng dùng một app/workspace và cùng method, không tạo limiter độc lập theo từng token mà bỏ qua phạm vi workspace. Bộ điều phối cần gom đúng những request cùng chịu một giới hạn. Với nhiều workspace, tách bucket theo workspace để lưu lượng của workspace A không làm cạn ngân sách workspace B.

## 3. Kiến trúc sender cho nhiều replica

Một luồng gửi có thể được chia thành các thành phần sau:

1. **Outbox hoặc broker:** lưu yêu cầu gửi bền vững trước khi worker xử lý.
2. **Recipient router:** xác định workspace, recipient key, channel ID và transport.
3. **Rate policy registry:** cung cấp chính sách theo method, workspace và channel.
4. **Distributed rate limiter:** kiểm tra và tiêu thụ quota nguyên tử trên store dùng chung.
5. **Worker pool:** chạy request được phép gửi, với concurrency hữu hạn.
6. **Slack adapter:** gọi Slack Java SDK hoặc HTTP client và chuẩn hóa response.
7. **Retry scheduler:** lên lịch lại theo `Retry-After` hoặc backoff, không giữ thread ngủ.
8. **Delivery store:** lưu trạng thái, attempt, timestamp và lỗi của từng đích nhận.

Mỗi thông báo nên được biểu diễn thành một delivery riêng. Nếu một event cần gửi tới ba channel, tạo ba delivery có cùng `eventId` nhưng có recipient/channel riêng. Như vậy, một channel bị rate limit không chặn việc ghi nhận kết quả của hai channel còn lại.

Ví dụ envelope nội bộ:

```java
public record SlackDelivery(
    String eventId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String method,
    String payloadJson,
    int attempt
) {}
```

Không đặt bot token, webhook URL hoặc `Authorization` header trong delivery message. Worker tra secret theo `workspaceKey` từ secret manager hoặc cấu hình bảo mật. Nếu payload có dữ liệu nhạy cảm, cân nhắc lưu tham chiếu tới payload đã mã hóa thay vì đưa toàn bộ nội dung vào broker.

## 4. Dùng store dùng chung cho trạng thái limiter

Một Redis dùng chung thường phù hợp cho bộ giới hạn phân tán vì có thao tác nguyên tử và TTL. Các lựa chọn khác có thể gồm database row lock, distributed coordination service hoặc một rate-limit service tập trung. Điều quan trọng là mọi replica phải cùng dùng một nguồn trạng thái có thao tác cập nhật nguyên tử.

Ví dụ quy ước key Redis:

```text
slack:{prod}:method:chat.postMessage
slack:{prod}:channel:C123:chat.postMessage
slack:{prod}:workspace:message-write
slack:{prod}:cooldown:chat.postMessage
```

`prod` là workspace key nội bộ đã được chuẩn hóa, không phải bot token. Channel ID được dùng làm khóa định tuyến. Trong Redis Cluster, phần `{prod}` là hash tag để các key liên quan cùng workspace nằm trên một hash slot khi cần kiểm tra nhiều bucket trong một Lua script. Không đưa webhook URL hoặc secret vào tên key.

Limiter có thể lưu token bucket, thời điểm refill và cooldown. Dữ liệu bucket có TTL để key không tồn tại mãi sau khi workspace ngừng hoạt động. Cooldown cần sống ít nhất tới thời điểm `Retry-After` kết thúc. Thời gian nên lấy từ Redis server hoặc một nguồn thời gian nhất quán, tránh để clock skew giữa các máy làm một replica nghĩ cooldown đã hết trong khi replica khác vẫn đang chờ.

Nếu Redis tạm thời không truy cập được, chính sách an toàn thường là tạm giữ delivery trong queue và retry limiter sau. Gửi không giới hạn khi không kiểm tra được quota có thể khiến mọi replica cùng dồn request tới Slack. Chỉ dùng fail-open nếu hệ thống đã có một bộ điều phối thay thế và đánh giá rõ rủi ro.

## 5. Kết hợp nhiều bucket cho một lần gửi

Một request `chat.postMessage` có thể phải thỏa nhiều điều kiện cùng lúc:

- Bucket method/workspace.
- Bucket channel/method.
- Bucket tổng message của workspace nếu hệ thống áp dụng thêm giới hạn bảo vệ nội bộ.
- Cooldown đang có của workspace/method.

Không nên tiêu thụ bucket thứ nhất rồi mới phát hiện bucket thứ hai không còn quota. Nếu làm như vậy, một request chưa gửi cũng có thể làm mất quota của bucket đã tiêu thụ. Hãy kiểm tra tất cả bucket và chỉ trừ token khi tất cả đều cho phép.

Với Redis, có thể thực hiện bước kiểm tra và cập nhật trong một Lua script. Script đọc trạng thái của tất cả bucket, tính lượng token sau refill, xác định thời gian chờ lớn nhất nếu có bucket chưa đủ token, rồi:

1. Nếu bất kỳ bucket nào chưa đủ quota hoặc đang cooldown, không trừ token ở bucket nào và trả về thời điểm có thể thử lại.
2. Nếu tất cả bucket đều đủ, trừ token ở tất cả bucket trong cùng thao tác nguyên tử và trả `allowed`.

Pseudo-code:

```text
now = Redis.TIME()
for each bucket:
    refill tokens using now and configured rate
    if cooldown active or tokens < cost:
        allowed = false
        retryAt = max(retryAt, bucket.nextAvailableAt)

if not allowed:
    save refilled states without consuming tokens
    return DENIED, retryAt

for each bucket:
    consume cost
    save state and TTL

return ALLOWED
```

Điểm quan trọng là script phải nguyên tử và dùng cùng một thời điểm cho mọi bucket. Nếu dùng Redis Cluster, các key được truy cập trong một script phải nằm cùng hash slot; hash tag theo workspace giúp tổ chức key. Nếu dùng database, có thể khóa các hàng bucket theo thứ tự ổn định trong một transaction để tránh deadlock và chỉ cập nhật khi mọi điều kiện đạt.

## 6. Thiết kế interface rate limiter trong Java

Để sender không phụ thuộc Redis cụ thể, định nghĩa interface theo ngữ nghĩa nghiệp vụ. Implementation có thể dùng Redis, database hoặc dịch vụ điều phối tập trung.

```java
import java.time.Instant;
import java.util.List;

public interface SlackRateLimitCoordinator {
    RateLimitDecision acquire(List<RateLimitKey> keys, int cost);

    void defer(
        List<RateLimitKey> keys,
        Instant retryAt,
        String reason
    );
}

public record RateLimitKey(
    String workspaceKey,
    String scope,
    String method,
    String channelId
) {}

public record RateLimitDecision(
    boolean allowed,
    Instant retryAt,
    String limitingScope
) {}
```

`scope` có thể là `WORKSPACE_METHOD`, `CHANNEL_METHOD` hoặc một scope bảo vệ nội bộ. Với scope không cần channel, `channelId` để null. Trong hệ thống thật, nên dùng enum thay cho chuỗi tự do và kiểm tra workspace/channel trước khi tạo key.

Sender chỉ cần hỏi coordinator trước khi gọi Slack:

```java
public class SlackDeliveryWorker {
    private final SlackRateLimitCoordinator limiter;
    private final SlackApiAdapter slackApi;
    private final DeliveryRepository deliveries;

    public void process(SlackDelivery delivery) {
        List<RateLimitKey> keys = rateKeysFor(delivery);
        RateLimitDecision decision = limiter.acquire(keys, 1);

        if (!decision.allowed()) {
            deliveries.reschedule(delivery.eventId(), decision.retryAt());
            return;
        }

        SlackApiResult result = slackApi.send(delivery);
        handleResult(delivery, keys, result);
    }

    private List<RateLimitKey> rateKeysFor(SlackDelivery delivery) {
        return List.of(
            new RateLimitKey(
                delivery.workspaceKey(), "WORKSPACE_METHOD",
                delivery.method(), null
            ),
            new RateLimitKey(
                delivery.workspaceKey(), "CHANNEL_METHOD",
                delivery.method(), delivery.channelId()
            )
        );
    }

    private void handleResult(
        SlackDelivery delivery,
        List<RateLimitKey> keys,
        SlackApiResult result
    ) {
        // Phân loại success, 429, lỗi tạm thời và lỗi cấu hình.
    }
}
```

Đây là khung kiến trúc, không phải implementation Redis hoàn chỉnh. `acquire` cần là thao tác phân tán nguyên tử. Nếu nó chỉ đọc rồi ghi bằng hai lệnh Redis riêng biệt, hai replica vẫn có thể cùng thấy quota còn rồi cùng gửi. `reschedule` cần lưu thời điểm tiếp theo vào queue bền vững, không dùng `Thread.sleep` trong worker.

## 7. Chọn thuật toán: token bucket, leaky bucket hoặc GCRA

Các thuật toán thường dùng có ưu và nhược điểm khác nhau:

| Thuật toán | Đặc điểm | Phù hợp khi |
|---|---|---|
| Fixed window | Đếm request trong từng cửa sổ thời gian | Cần triển khai đơn giản, chấp nhận burst tại ranh giới cửa sổ |
| Sliding window | Đếm lưu lượng trong cửa sổ trượt | Cần kiểm soát chặt hơn theo khoảng thời gian |
| Token bucket | Token được bổ sung theo tốc độ; bucket có capacity cho burst | Muốn giới hạn tốc độ trung bình và cho phép burst nhỏ |
| Leaky bucket | Xử lý công việc theo tốc độ ổn định | Muốn làm phẳng lưu lượng ra Slack |
| GCRA | Theo dõi thời điểm lý tưởng tiếp theo, ít trạng thái | Cần điều phối tốc độ với bộ nhớ nhỏ |

Token bucket là lựa chọn dễ giải thích cho sender: `rate` quyết định tốc độ refill, `capacity` quyết định burst tối đa, và mỗi request tiêu thụ một token hoặc cost tương ứng. Leaky bucket hoặc GCRA phù hợp khi cần khoảng cách đều giữa các message. Với `chat.postMessage`, một lịch gửi theo channel có thời điểm `nextAllowedAt` cũng có thể đủ cho quy tắc một message mỗi giây, nếu được cập nhật nguyên tử trên store dùng chung.

Không cấu hình `capacity` quá lớn chỉ để tăng throughput. Burst lớn có thể tạo một đợt request đồng thời rồi nhận 429. Hãy đặt policy bảo thủ ban đầu, theo dõi response và điều chỉnh theo hướng dẫn Slack cùng kết quả vận hành.

## 8. Giới hạn theo channel và giữ thứ tự message

Với `chat.postMessage`, các message cùng channel nên được giãn cách theo policy channel. Nếu một channel đang bị chậm, các channel khác trong cùng workspace vẫn nên tiếp tục xử lý khi workspace/method bucket còn quota. Vì vậy, queue nên hỗ trợ phân vùng hoặc lịch gửi theo channel thay vì một FIFO toàn cục duy nhất.

Một cách triển khai là partition theo `workspaceKey + channelId`. Các delivery trong cùng partition được xử lý theo thứ tự cần thiết; các partition khác có thể chạy song song. Với một channel có lưu lượng cao, scheduler chỉ lấy message đầu tiên đã đến hạn, sau đó đặt thời điểm message tiếp theo theo channel bucket. Nếu channel bị cooldown, scheduler bỏ qua partition đó tạm thời và chọn channel khác.

Không phải mọi loại thông báo đều cần strict ordering. Nếu event sau thay thế trạng thái event trước, có thể gộp hoặc coalesce delivery theo business key. Nếu cần giữ thứ tự cho incident thread, dùng sequence/version nghiệp vụ để không đăng bản cập nhật cũ sau trạng thái mới.

## 9. Xử lý HTTP 429 trên tất cả instance

Khi Slack trả HTTP 429, response có header `Retry-After` cho biết cần chờ bao lâu trước khi thử lại. Worker phải đọc giá trị này và cập nhật cooldown trong store dùng chung. Các replica khác khi kiểm tra limiter sẽ thấy cooldown và không tiếp tục gửi cùng phạm vi bị giới hạn.

Luồng xử lý:

1. Nhận HTTP 429 và đọc `Retry-After` theo đơn vị giây.
2. Tính `retryAt` dựa trên thời gian hiện tại từ nguồn thời gian nhất quán.
3. Cập nhật cooldown bằng thao tác nguyên tử; nếu đã có cooldown dài hơn, giữ thời điểm muộn hơn.
4. Đưa delivery về queue với `nextAttemptAt` tương ứng.
5. Các worker khác tiếp tục kiểm tra cooldown trước khi gửi.
6. Khi hết cooldown, limiter vẫn áp dụng bucket thông thường; không phát đồng loạt tất cả delivery đang chờ.

Không chỉ giữ `Retry-After` trong biến của worker vừa nhận 429. Nếu worker đó kết thúc hoặc replica khác tiếp tục gửi, limiter cục bộ không bảo vệ được workspace. Cũng không dùng một `Thread.sleep` bằng số giây Retry-After vì thread bị chiếm và các replica khác không biết cần chờ.

Ví dụ cập nhật cooldown trong Java:

```java
import java.time.Duration;
import java.time.Instant;

public void onRateLimited(
    String workspaceKey,
    String method,
    long retryAfterSeconds
) {
    Instant retryAt = Instant.now().plus(Duration.ofSeconds(retryAfterSeconds));
    distributedCooldownStore.extendCooldown(
        workspaceKey,
        method,
        retryAt
    );
}
```

Đây là ví dụ về ý tưởng; implementation phân tán nên dùng thời gian Redis/database hoặc một clock service nhất quán thay vì dựa hoàn toàn vào clock từng JVM. `extendCooldown` phải chỉ kéo dài thời điểm nếu giá trị mới muộn hơn, không làm cooldown ngắn đi do response đến không đúng thứ tự.

Nếu Slack hoặc transport cung cấp thêm thông tin về phạm vi rate limit, cập nhật đúng bucket tương ứng. Nếu không xác định được scope cụ thể, áp dụng cooldown bảo thủ ở workspace/method đang bị giới hạn; không tự giả định mọi channel trong workspace đều bị giới hạn giống nhau hoặc chỉ channel hiện tại bị giới hạn.

## 10. Retry theo loại lỗi, không retry đồng loạt

Không phải lỗi nào cũng nên được đưa lại queue theo cùng một cách:

| Kết quả | Hành động |
|---|---|
| `ok: true` | Lưu thành công, `channel` và `ts` nếu có; ACK delivery |
| HTTP 429 | Tôn trọng `Retry-After`, cập nhật cooldown dùng chung |
| HTTP 5xx | Retry có giới hạn với exponential backoff và jitter |
| Timeout hoặc mất kết nối | Đánh dấu kết quả chưa xác định nếu Slack có thể đã nhận request; đối soát trước khi gửi lại |
| `invalid_auth`, `token_revoked` | Dừng retry và yêu cầu sửa secret/cài đặt app |
| `missing_scope` | Dừng retry và cập nhật OAuth scope theo quy trình |
| `not_in_channel`, `channel_not_found` | Kiểm tra membership, workspace và channel mapping |
| `invalid_arguments`, `msg_too_long` | Sửa payload; không retry nguyên payload lỗi |

Backoff có jitter giúp nhiều worker không cùng thức dậy và gửi lại tại một thời điểm. Thời điểm retry cần được lưu bền vững trong queue hoặc delivery store. Đối với 429, `Retry-After` là thời gian chờ bắt buộc từ Slack; jitter chỉ có thể thêm vào sau thời điểm đó nếu chính sách muốn làm giãn tải, không được rút ngắn thời gian Slack yêu cầu.

Với timeout của `chat.postMessage`, Slack có thể đã tạo message dù ứng dụng không nhận response. Không retry mù vì sẽ có nguy cơ message trùng. Lưu event ID, trạng thái `UNKNOWN` và dữ liệu đối chiếu; nếu hệ thống không thể xác minh message đã tạo, cần có chính sách nghiệp vụ quyết định chấp nhận khả năng trùng hay yêu cầu xác nhận thủ công.

## 11. Công bằng giữa workspace và channel

Một channel có thể phát sinh hàng nghìn event trong khi các channel khác chỉ cần vài cảnh báo. Nếu worker lấy queue FIFO toàn cục, channel nóng có thể chiếm toàn bộ worker và làm channel khác chờ lâu.

Nên dùng scheduler có khả năng chọn delivery đã đến hạn từ nhiều partition. Một số chiến lược:

- Round-robin giữa workspace để một tenant không chiếm toàn bộ năng lực.
- Round-robin hoặc weighted fair queue giữa channel trong cùng workspace.
- Giới hạn số task đồng thời cho mỗi workspace và mỗi channel.
- Đặt priority cho cảnh báo critical nhưng vẫn áp dụng rate limit; priority không bỏ qua quota Slack.
- Gộp thông báo lặp hoặc tạo digest cho sự kiện ít khẩn cấp.
- Giới hạn độ sâu queue và đặt cảnh báo khi backlog vượt ngưỡng.

Không nên cho một workspace lớn dùng hết connection pool hoặc thread pool chung. Có thể đặt quota concurrency theo workspace, sau đó chia phần còn lại giữa các channel. Nếu có nhiều workspace, fairness nên được áp dụng trước khi worker gọi limiter, còn quota Slack vẫn được đánh giá độc lập cho từng workspace.

## 12. Cấu hình policy thay đổi được

Không hardcode mọi tier hoặc tốc độ vào mã sender. Đặt policy trong cấu hình có version và khả năng cập nhật có kiểm soát.

Ví dụ YAML minh họa:

```yaml
app:
  slack:
    rate-limit:
      default:
        queue-capacity: 10000
        max-concurrent-requests: 20
      methods:
        chat.postMessage:
          workspace:
            refill-per-second: 10
            burst-capacity: 10
          channel:
            min-interval: 1s
        chat.getPermalink:
          workspace:
            policy-tier: configured-from-current-slack-policy
```

Các giá trị `10` trong phần workspace chỉ minh họa cho một policy nội bộ, không phải quota Slack được bảo đảm. `min-interval: 1s` là baseline bảo thủ thường dùng cho message theo channel; vẫn cần theo dõi và điều chỉnh theo tài liệu Slack cùng response thực tế. Trong hệ thống production, có thể cấu hình riêng theo workspace/app tier và method. Không sao chép một cấu hình cho mọi method.

Khi cập nhật policy, cần có version hoặc thời điểm áp dụng để tất cả replica dùng cùng một phiên bản. Tránh tình trạng một số pod dùng capacity mới, số khác vẫn dùng capacity cũ trong thời gian dài. Có thể publish config event, dùng config store tập trung hoặc reload theo chu kỳ ngắn có giám sát.

## 13. Phối hợp với Incoming Webhooks

Incoming Webhook gắn với một channel đã cấu hình và phù hợp cho luồng gửi một chiều. Khi nhiều replica cùng gửi tới webhook đó, vẫn cần điều phối theo workspace và channel để tránh tạo burst. Dùng channel ID hoặc recipient key trong cấu hình làm định danh bucket; không dùng webhook URL làm key hiển thị hoặc log.

Vì webhook URL là secret, delivery chỉ nên chứa `workspaceKey` và `recipientKey`. Worker tra URL từ secret store khi gửi. Nếu một recipient chuyển sang channel khác, cập nhật mapping và secret reference theo quy trình triển khai. Không giả định có thể thay đổi channel bằng cách truyền trường `channel` trong payload webhook.

Nếu một hệ thống kết hợp Incoming Webhook và Web API, mỗi transport có thể có giới hạn hoặc response khác nhau. Policy registry nên nhận diện transport và method, nhưng không được để cùng một channel có hai limiter độc lập nếu cả hai luồng cùng tạo tải vào channel và cần tuân thủ một ngân sách gửi chung. Có thể áp dụng bucket channel tổng cho mọi message write, cộng với bucket riêng theo method/transport nếu cần.

## 14. Triển khai Redis limiter có tính nguyên tử

Một triển khai Redis production cần xử lý các vấn đề sau:

- **Atomicity:** kiểm tra và trừ quota trong một Lua script hoặc transaction/lock nguyên tử.
- **Clock:** dùng `TIME` từ Redis hoặc nguồn thời gian đồng bộ.
- **TTL:** xóa state không còn dùng; giữ cooldown tới khi hết hạn.
- **Key design:** phân tách workspace, method và channel; tránh chứa secret.
- **Cluster slot:** gom các key cần thao tác cùng lúc vào cùng hash slot nếu dùng Redis Cluster.
- **Policy version:** tránh các replica áp dụng khác nhau khi thay cấu hình.
- **Failure mode:** nếu Redis lỗi, giữ delivery trong queue thay vì tự động gửi không giới hạn.
- **Monitoring:** theo dõi latency của script, lỗi Redis, số lần bị limiter từ chối và số 429 từ Slack.

Với database, dùng transaction và row-level lock cho các bucket cần thiết. Khóa theo thứ tự cố định (workspace/method trước, channel sau) để giảm deadlock. Cần đặt timeout transaction ngắn và không giữ transaction mở trong lúc gọi Slack; việc gọi API chỉ diễn ra sau khi permit được cấp.

Không giữ một distributed lock trong suốt thời gian HTTP request chỉ để giới hạn tốc độ. Cách đó làm lock kéo dài, dễ nghẽn khi Slack phản hồi chậm và làm giảm throughput. Thường chỉ cần thao tác nguyên tử để cấp permit hoặc đặt `nextAllowedAt`, sau đó giải phóng ngay trước khi gửi.

## 15. Observability cho sender nhiều instance

Khi chạy nhiều replica, cần quan sát cả từng instance lẫn trạng thái tổng hợp theo workspace/channel.

Các metric hữu ích:

- Số delivery được gửi, thành công, thất bại và đang chờ theo method.
- Số lần limiter cho phép hoặc trì hoãn theo scope.
- Số HTTP 429 và thời gian `Retry-After` nhận được.
- Backlog và tuổi của delivery cũ nhất theo workspace/channel.
- Số task đang chạy và số request đồng thời.
- Latency Redis limiter và tỷ lệ lỗi Redis.
- Tỷ lệ retry, dead-letter và trạng thái `UNKNOWN`.
- Số lần policy được reload và version policy đang áp dụng.

Giữ metric label ở mức cardinality thấp như method, transport, workspace tier và error class. Không gắn event ID, message timestamp, raw channel ID hoặc webhook URL vào label metric. Có thể dùng log/trace để truy vết từng delivery; channel ID nếu cần ghi log phải tuân thủ chính sách dữ liệu của tổ chức.

Ví dụ log có cấu trúc:

```json
{
  "event": "slack_delivery_deferred",
  "workspaceKey": "production",
  "method": "chat.postMessage",
  "scope": "CHANNEL_METHOD",
  "recipientKey": "support-on-call",
  "reason": "rate_limit_budget",
  "retryAt": "2026-12-13T10:15:02Z",
  "instance": "sender-3"
}
```

Ví dụ không chứa token, webhook URL hoặc payload. Với 429, ghi nhận request ID Slack nếu có và thời gian chờ đã áp dụng để hỗ trợ điều tra.

## 16. Kiểm thử nhiều instance và race condition

Unit test một `RateLimiter` trong JVM không đủ để chứng minh hệ thống nhiều replica an toàn. Cần test nhiều client cùng truy cập store dùng chung.

Các kiểm thử quan trọng:

**Concurrent acquire:** khởi chạy nhiều thread hoặc nhiều process cùng xin permit cho một bucket. Tổng số permit được cấp trong cửa sổ phải nằm trong policy, không phụ thuộc số replica.

**Multi-bucket atomicity:** tạo tình huống workspace bucket đủ nhưng channel bucket hết. Xác nhận request bị từ chối và không tiêu thụ token workspace.

**Channel isolation:** một channel hết quota không ngăn channel khác gửi nếu workspace/method budget còn và policy cho phép.

**Workspace isolation:** hai workspace không chia sẻ token bucket hoặc cooldown.

**429 propagation:** một replica nhận 429; các replica khác nhìn thấy cooldown dùng chung và trì hoãn request cùng phạm vi.

**Cooldown extension:** hai response 429 tới không đúng thứ tự; thời điểm cooldown cuối cùng phải là thời điểm muộn hơn.

**Redis failure:** limiter không truy cập được; delivery được giữ lại hoặc retry theo chính sách, không gửi unthrottled.

**Clock and expiry:** dùng fake clock hoặc Redis time để kiểm tra refill, TTL và cooldown hết hạn chính xác.

**Fair scheduling:** tạo backlog lớn cho một channel và backlog nhỏ cho channel khác; xác nhận scheduler vẫn phục vụ channel ít tải theo chính sách fairness.

**Restart:** dừng một replica khi đang có delivery; replica khác tiếp tục xử lý từ queue và trạng thái bền vững.

## 17. Ví dụ tổng hợp: ba replica gửi cảnh báo tới nhiều channel

Giả sử ứng dụng chạy ba replica `sender-1`, `sender-2` và `sender-3` trong cùng workspace production. Một event thanh toán cần gửi tới `payments-on-call`, trong khi một event hỗ trợ cần gửi tới `support-on-call`. Hai event được lưu trong outbox và router tạo delivery với cùng workspace key nhưng channel ID khác nhau.

`sender-1` và `sender-2` cùng lấy delivery cho channel payments. Trước khi gửi, mỗi worker gọi Redis limiter. Lua script cấp permit cho một worker và trì hoãn worker còn lại theo `nextAllowedAt` của channel. Trong khi đó, `sender-3` xử lý channel support bằng bucket riêng; nó vẫn có thể được cấp permit nếu workspace/method budget còn. Như vậy, giới hạn một channel không làm nghẽn toàn bộ workspace.

Sau đó Slack trả HTTP 429 cho một request `chat.postMessage`. Worker đọc `Retry-After`, cập nhật cooldown workspace/method trong Redis và đưa delivery trở lại queue với thời điểm gửi sau. Cả ba replica đều thấy cooldown đó. Khi cooldown kết thúc, limiter vẫn cấp permit theo bucket workspace và channel; scheduler không giải phóng toàn bộ backlog cùng một lúc.

Nếu Redis tạm thời không hoạt động, worker không tự dùng bucket cục bộ rồi tiếp tục gửi như bình thường. Delivery được giữ trong queue và thử lại khi coordinator hoạt động. Nếu một request timeout sau khi Slack có thể đã tạo message, delivery chuyển `UNKNOWN` và được đối soát trước khi gửi lại để hạn chế trùng lặp.

Thiết kế này cho phép tăng số replica để tăng khả năng xử lý queue và chịu lỗi, trong khi quota vẫn được tính ở phạm vi Slack thực sự áp dụng. Workspace, method và channel có bucket phù hợp; cooldown 429 được chia sẻ; scheduler giữ fairness và worker không bị giữ trong thời gian chờ. Đây là nền tảng để sender Java/Spring mở rộng ngang mà không biến mỗi replica thành một nguồn lưu lượng độc lập vượt giới hạn Slack.
