# HTTP 429, Retry-After và thời điểm được gửi lại

Slack dùng HTTP `429 Too Many Requests` để báo ứng dụng đã gửi request nhanh hơn giới hạn cho phép. Response này thường đi kèm header `Retry-After`, cho biết số giây tối thiểu cần chờ trước khi thử lại. Ứng dụng Java/Spring phải đọc header, lên lịch gửi lại sau thời điểm Slack cho phép và điều tiết các request tiếp theo thuộc cùng phạm vi giới hạn.

Không retry ngay khi nhận 429. Nếu nhiều worker cùng gửi lại lập tức, chúng tiếp tục vượt giới hạn và tạo một đợt request đồng loạt. Cũng không giữ thread HTTP hoặc thread xử lý nghiệp vụ ở trạng thái sleep để chờ. Hãy ghi nhận thời điểm retry tiếp theo vào queue/scheduler và để worker khác tiếp tục công việc không bị giới hạn.

## 1. HTTP 429 có nghĩa gì?

HTTP 429 là phản hồi rate limit ở tầng HTTP. Slack đang yêu cầu client giảm tốc độ gọi một API hoặc gửi message. Đây là tín hiệu điều tiết, không nhất thiết là lỗi xác thực hay lỗi payload.

Khi gọi Slack Web API, response có thể gồm:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
```

Phần body của Web API thường có cấu trúc JSON với `ok: false` và mã lỗi như `ratelimited`. Header `Retry-After` mới là thông tin quyết định thời gian chờ. Không lấy một số cố định trong code hoặc suy ra thời điểm retry chỉ từ nội dung lỗi.

Với Incoming Webhooks, hãy kiểm tra HTTP status và response headers của request gửi webhook. Body webhook thường là text như `ok` hoặc mã lỗi, không phải response JSON chuẩn của Web API. Không giả định mọi SDK response object đều giữ lại header; nếu abstraction đang dùng chỉ cung cấp status/body, cần lấy header ở HTTP transport/interceptor hoặc lớp HTTP client để thực hiện retry đúng.

## 2. Đọc `Retry-After` và tính thời điểm được gửi lại

Slack dùng header `Retry-After` để chỉ số giây cần chờ. Ví dụ `Retry-After: 30` có nghĩa request bị giới hạn không được gửi lại trước khi đã chờ 30 giây kể từ lúc nhận response 429.

Nếu thời điểm nhận 429 là `T0`, thời điểm sớm nhất được gửi lại là:

\[
T_{retry} = T_0 + RetryAfterSeconds
\]

Ví dụ:

| Thời điểm nhận 429 | Header | Thời điểm sớm nhất |
|---|---:|---|
| 10:00:00 | `Retry-After: 5` | 10:00:05 |
| 10:00:12 | `Retry-After: 30` | 10:00:42 |
| 10:15:00 | `Retry-After: 120` | 10:17:00 |

Hãy coi giá trị Slack đưa ra là khoảng chờ tối thiểu. Có thể cộng thêm một lượng jitter dương nhỏ để phân tán các worker, nhưng không được trừ jitter làm request chạy sớm hơn thời điểm Slack cho phép.

### Quy tắc xử lý header

1. Đọc header `Retry-After` không phân biệt chữ hoa/chữ thường.
2. Parse giá trị số giây theo hợp đồng Slack.
3. Từ chối giá trị âm, rỗng hoặc không parse được; không diễn giải chúng thành chờ 0 giây.
4. Tính `retryAt` từ thời điểm nhận response cộng số giây trong header.
5. Có thể thêm jitter dương sau `retryAt`.
6. Lưu `retryAt` và đưa job vào scheduler/queue; worker chỉ được claim job khi đã đến hạn.

Slack thường cung cấp `Retry-After` cùng 429. Nếu header bị thiếu hoặc không hợp lệ do proxy, transport hoặc lỗi tích hợp, hãy dùng backoff dự phòng có giới hạn và ghi nhận bất thường. Không mặc định gửi lại ngay.

## 3. Phạm vi giới hạn: không phải mọi request đều phải dừng

Slack Web API áp dụng rate limit theo method và workspace/team. Khi một method bị 429, các method khác không nhất thiết bị giới hạn cùng lúc. Vì vậy, bộ điều tiết nên gắn với bucket phù hợp thay vì khóa toàn bộ tích hợp Slack vì một request bị giới hạn.

Một số nguyên tắc:

- **Web API:** theo dõi giới hạn theo Slack method và workspace/installation. Một lần 429 ở `conversations.history` không tự động có nghĩa `chat.postMessage` cũng đang bị giới hạn.
- **Gửi message:** `chat.postMessage` còn có giới hạn tốc độ gửi theo channel; tài liệu Slack hướng dẫn khoảng một message mỗi giây cho một channel, có thể có burst trong phạm vi cho phép và giới hạn bổ sung ở workspace. Không dùng con số này thay cho `Retry-After` khi Slack đã trả 429.
- **Incoming Webhooks:** theo dõi tốc độ gửi đến webhook/channel và xử lý 429 theo header. Nhiều webhook cùng đẩy vào một channel vẫn có thể làm channel vượt ngưỡng gửi.
- **Nhiều workspace:** không gộp mọi installation thành một bucket toàn cục; định danh workspace là một phần của khóa điều tiết.
- **Nhiều worker:** mọi instance cần chia sẻ thông tin bucket hoặc phối hợp qua queue/distributed limiter. Rate limiter chỉ nằm trong bộ nhớ một instance không ngăn các instance khác cùng vượt giới hạn.

Ví dụ khóa bucket cho Web API có thể là `workspaceId + methodName`; với gửi message, bổ sung `channelId` để quản lý tốc độ theo channel. Cấu trúc khóa cụ thể phải phản ánh phạm vi limit của method đang gọi.

## 4. Điều gì xảy ra khi nhận 429?

Khi một request bị giới hạn, không nên chỉ trì hoãn job hiện tại rồi tiếp tục để các worker khác gọi cùng method và workspace như bình thường. Nếu bucket đang bị giới hạn, những request tiếp theo trong cùng bucket cũng có nguy cơ nhận 429.

Quy trình nên là:

1. Nhận response 429 và đọc `Retry-After`.
2. Xác định bucket liên quan: workspace, method và channel nếu method có giới hạn riêng theo channel.
3. Cập nhật `blockedUntil` của bucket bằng thời điểm ít nhất là `now + Retry-After`.
4. Đưa request thất bại về queue với `nextAttemptAt` không sớm hơn `blockedUntil`.
5. Các worker trước khi gửi phải kiểm tra bucket; nếu chưa đến hạn, trì hoãn job mà không gọi Slack.
6. Khi hết thời gian chờ, giảm tốc độ và tiếp tục gửi có kiểm soát; nếu lại nhận 429, cập nhật thời điểm khóa mới.

```mermaid
flowchart TD
    A[Worker gửi request Slack] --> B{HTTP status}
    B -->|2xx và API ok| C[Đánh dấu accepted]
    B -->|429| D[Đọc Retry-After]
    D --> E[Xác định rate-limit bucket]
    E --> F[Cập nhật blockedUntil]
    F --> G[Đặt nextAttemptAt cho job]
    G --> H[Queue chờ đến hạn]
    H --> I[Kiểm tra bucket trước khi gửi]
    I -->|Còn bị khóa| H
    I -->|Đã đến hạn| A
    B -->|Lỗi khác| J[Phân loại theo loại lỗi]
```

Điều tiết theo bucket giúp các job không liên quan tiếp tục chạy. Ví dụ, một workspace bị giới hạn khi đọc lịch sử channel không nhất thiết phải dừng một method khác nếu method đó có bucket độc lập và chưa bị giới hạn.

## 5. Tính `retryAt` trong Java

Với header Slack dạng số giây, có thể parse bằng `long` và dùng `Instant` để tính thời điểm:

```java
public final class RetryAfterPolicy {
    private RetryAfterPolicy() {}

    public static Instant retryAt(
            String retryAfterHeader,
            Instant receivedAt) {

        if (retryAfterHeader == null || retryAfterHeader.isBlank()) {
            throw new IllegalArgumentException("Retry-After is missing");
        }

        final long seconds;
        try {
            seconds = Long.parseLong(retryAfterHeader.trim());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Retry-After must be a number of seconds", ex);
        }

        if (seconds < 0) {
            throw new IllegalArgumentException("Retry-After cannot be negative");
        }

        return receivedAt.plusSeconds(seconds);
    }
}
```

`receivedAt` nên được lấy ngay khi client nhận response 429, không phải thời điểm job bắt đầu gửi. `Instant` dùng UTC và tránh việc tính toán phụ thuộc múi giờ địa phương. Nếu header vượt phạm vi thời gian mà hệ thống có thể lên lịch, giữ job ở trạng thái chờ/blocked và cảnh báo vận hành; không tự rút ngắn thời gian chờ rồi gửi sớm.

Với HTTP nói chung, cú pháp `Retry-After` có thể là số giây hoặc HTTP-date. Slack rate-limit guidance mô tả giá trị giây; nếu một reverse proxy hoặc HTTP client chuẩn hóa header theo dạng khác, xử lý riêng theo hợp đồng của lớp đó và không diễn giải sai response từ Slack.

## 6. Thêm jitter mà không vi phạm thời gian chờ

Nếu nhiều worker nhận 429 cùng lúc với `Retry-After: 30`, tất cả có thể lên lịch gửi lại đúng cùng một giây. Điều này tạo một đợt request đồng bộ và có thể lập tức vượt limit lần nữa.

Có thể cộng thêm jitter dương:

\[
T_{scheduled} = T_{retry} + U(0, J_{max})
\]

Trong đó `U(0, Jmax)` là một khoảng ngẫu nhiên từ 0 đến mức jitter tối đa đã cấu hình. Jitter chỉ làm lần thử muộn hơn thời điểm tối thiểu. Với các request có SLA chặt, chọn khoảng jitter nhỏ và đo tác động đến độ trễ.

Ví dụ Java:

```java
public static Instant addPositiveJitter(
        Instant retryAt,
        Duration maxJitter,
        RandomGenerator random) {

    long maxMillis = maxJitter.toMillis();
    if (maxMillis <= 0) {
        return retryAt;
    }

    long extraMillis = random.nextLong(maxMillis + 1);
    return retryAt.plusMillis(extraMillis);
}
```

Đây là ví dụ cho Java có `RandomGenerator`; với JDK cũ hơn có thể dùng `ThreadLocalRandom`. Không dùng jitter âm hoặc chọn ngẫu nhiên quanh `Retry-After` theo cách có thể tạo thời điểm sớm hơn giá trị Slack yêu cầu.

## 7. Lên lịch retry bằng Spring thay vì `Thread.sleep`

Không nên viết:

```java
Thread.sleep(retryAfterSeconds * 1000L);
sendAgain();
```

Trong web application, cách này chiếm thread trong thời gian chờ, làm giảm khả năng xử lý request khác và có thể gây cạn thread pool nếu nhiều job cùng bị rate limit. `Thread.sleep` cũng không bền vững khi tiến trình restart.

Thay vào đó, lưu `nextAttemptAt` vào database/queue hoặc dùng scheduler có khả năng trì hoãn job. Ví dụ với Spring `TaskScheduler` cho một job nhỏ:

```java
@Service
public class SlackRetryScheduler {
    private final TaskScheduler taskScheduler;
    private final SlackDeliveryWorker worker;

    public SlackRetryScheduler(
            TaskScheduler taskScheduler,
            SlackDeliveryWorker worker) {
        this.taskScheduler = taskScheduler;
        this.worker = worker;
    }

    public void schedule(String notificationId, Instant retryAt) {
        taskScheduler.schedule(
            () -> worker.process(notificationId),
            retryAt
        );
    }
}
```

Ví dụ trên minh họa cách đặt lịch trong một tiến trình. Với thông báo quan trọng hoặc nhiều instance, nên lưu thời điểm retry vào durable queue/database thay vì chỉ giữ task trong bộ nhớ. Khi ứng dụng restart, job vẫn phải được khôi phục và không bị mất.

## 8. Ví dụ xử lý 429 ở tầng gửi Web API

Nên tách việc gọi Slack, đọc response và quyết định lịch retry. Pseudocode sau minh họa luồng xử lý; cách lấy HTTP headers phụ thuộc phiên bản Slack Java SDK và HTTP client đang cấu hình:

```java
public void handleSlackResponse(
        SlackHttpResult result,
        NotificationJob job,
        Instant receivedAt) {

    if (result.statusCode() == 429) {
        String header = result.header("Retry-After");
        Instant retryAt = RetryAfterPolicy.retryAt(header, receivedAt);

        rateLimitStore.block(
            job.workspaceId(),
            job.methodName(),
            job.channelId(),
            retryAt
        );

        deliveryQueue.reschedule(job.id(), retryAt);
        return;
    }

    if (result.statusCode() >= 500) {
        retryPolicy.scheduleTransientFailure(job, receivedAt);
        return;
    }

    // Với Web API, sau khi đọc HTTP response vẫn phải kiểm tra JSON ok/error.
    handleNonRateLimitedResult(result, job);
}
```

`SlackHttpResult`, `rateLimitStore` và `deliveryQueue` là abstraction của ứng dụng, không phải class có sẵn của Slack SDK. Mục đích là làm rõ nơi phải đọc header và nơi cập nhật trạng thái bucket. Với Web API, response HTTP 200 vẫn có thể chứa `ok: false`; hãy phân loại mã `error` trước khi đánh dấu accepted.

### SDK có thể che mất header ở abstraction cấp cao

Một số response model chỉ expose `ok`, `error` hoặc body, trong khi logic rate limit cần HTTP status và `Retry-After`. Kiểm tra đúng phiên bản SDK để biết response có lưu HTTP headers hay không. Nếu không, cấu hình HTTP client/interceptor để thu thập status và headers hoặc dùng một transport wrapper có kiểm soát. Không tự đặt một `retryAfterSeconds` mặc định trong code rồi cho rằng đó là giá trị Slack đã gửi.

## 9. Incoming Webhooks và `Retry-After`

Incoming Webhook có luồng request/response khác Web API. Java SDK có thể trả `WebhookResponse` với code, reason phrase và body text; abstraction này có thể không expose toàn bộ HTTP headers trong mọi phiên bản.

Nếu cần retry webhook sau HTTP 429:

1. Bảo đảm HTTP layer giữ được response headers, đặc biệt `Retry-After`.
2. Không chỉ kiểm tra body text; phải kiểm tra HTTP status.
3. Đặt lịch gửi lại URL đó sau thời điểm được chỉ định.
4. Điều tiết các request khác cùng webhook/channel để tránh tiếp tục vượt giới hạn.
5. Nếu transport không cung cấp header, ghi nhận thiếu metadata và dùng backoff dự phòng an toàn; không retry ngay.

Webhook URL là credential và không được ghi vào log khi lưu retry job. Hãy lưu một alias như `support-alerts-prod` hoặc webhook configuration ID nội bộ, sau đó resolve URL từ secret store khi worker thực hiện lần gửi tiếp theo.

## 10. Phối hợp nhiều worker và nhiều instance

Nếu ứng dụng chạy nhiều replica, mỗi instance có thể nhận 429 cùng lúc. Rate limiter trong bộ nhớ của một instance không đủ để phối hợp toàn hệ thống. Có thể dùng Redis, database hoặc queue có hỗ trợ delayed delivery để lưu trạng thái bucket dùng chung.

Một record rate-limit bucket có thể gồm:

| Field | Ý nghĩa |
|---|---|
| `bucket_key` | Khóa workspace + method (+ channel nếu cần) |
| `blocked_until` | Thời điểm sớm nhất bucket được gọi lại |
| `last_429_at` | Lần gần nhất nhận 429 |
| `retry_after_seconds` | Giá trị header nhận được để điều tra |
| `updated_at` | Thời điểm cập nhật trạng thái |

Khi một worker nhận 429, cập nhật `blocked_until` theo phép lấy thời điểm lớn nhất để một response cũ không vô tình rút ngắn thời gian chờ đã được đặt bởi response mới hơn. Các worker khác phải kiểm tra record này trước khi gửi. Với Redis, có thể dùng TTL hoặc sorted set để đánh thức job khi đến hạn; với database, dùng `next_attempt_at` và truy vấn job đến hạn.

Không dùng một khóa toàn cục cho mọi Slack request nếu các method có bucket độc lập. Khóa quá rộng làm giảm throughput không cần thiết; khóa quá hẹp lại khiến nhiều worker tiếp tục gọi vào cùng bucket đang bị giới hạn.

## 11. Phối hợp 429 với retry budget và các loại lỗi khác

HTTP 429 là lỗi tạm thời có chỉ dẫn chờ rõ ràng, nhưng vẫn cần giới hạn số lần thử và thời hạn hữu ích của notification. Một cảnh báo cũ có thể không còn đúng khi đến thời điểm retry.

| Kết quả | Hành động |
|---|---|
| 429 và `Retry-After` hợp lệ | Lên lịch không sớm hơn thời điểm header cho phép; cập nhật bucket |
| 429 nhưng header thiếu/sai | Ghi nhận bất thường; dùng backoff dự phòng có giới hạn, không gửi ngay |
| 5xx | Exponential backoff + jitter theo retry budget |
| `ok:false` với `missing_scope` | Dừng và sửa OAuth scope/installation; không retry |
| `ok:false` với `not_in_channel` | Dừng và sửa membership/đích; không retry |
| `ok:false` với `invalid_blocks` | Sửa payload/template; không retry nguyên trạng |
| Timeout sau khi gửi body | Đánh dấu `UNKNOWN`, đối soát hoặc retry có kiểm soát vì có thể đã tạo message |

Trước khi worker gửi lại, kiểm tra job chưa hết TTL, chưa bị hủy, chưa được gửi thành công và vẫn còn đúng ngữ cảnh nghiệp vụ. Nếu một cảnh báo “dịch vụ đang lỗi” đã được khôi phục, không gửi thông báo lỗi cũ muộn chỉ vì queue vừa hết thời gian chờ.

## 12. Theo dõi rate limit và thời điểm retry

Theo dõi rate limit giúp xác định ứng dụng đang gửi quá nhanh ở đâu và liệu thời gian chờ có được tôn trọng hay không. Các metric hữu ích:

- Số response HTTP 429 theo method, workspace và channel alias.
- Tổng thời gian bị chặn (`blocked_until - received_at`).
- Số job đang chờ retry và tuổi job lâu nhất.
- Số lần retry trung bình trên mỗi notification.
- Số lần job lại nhận 429 ngay sau khi hết thời gian chờ.
- Tỷ lệ job hết TTL hoặc retry budget trước khi được accepted.
- Thời gian từ event phát sinh đến lúc Slack chấp nhận request.

Log nên có notification ID, method, workspace alias, channel alias, status code, `Retry-After` đã parse, `retryAt` và attempt count. Không ghi token, webhook URL hoặc payload nhạy cảm. Không dùng channel ID bí mật hoặc credential làm metric label không kiểm soát.

Nếu 429 lặp lại nhiều lần, hãy xem xét giảm throughput, gom nhóm thông báo, loại bỏ message trùng, dùng queue ưu tiên và chỉ gửi khi trạng thái thay đổi. Tăng số worker không giải quyết được rate limit; nó có thể làm tình hình tệ hơn.

## 13. Kiểm thử `Retry-After`

Kiểm thử nên xác minh cả cách parse header lẫn thời điểm thực sự gọi lại:

- `Retry-After: 30` tạo thời điểm retry ít nhất 30 giây sau khi nhận response.
- Header được đọc không phân biệt chữ hoa/chữ thường.
- Header rỗng, âm hoặc không phải số không bị hiểu thành retry ngay.
- Jitter chỉ cộng thêm thời gian, không làm thời điểm sớm hơn.
- Worker không gọi Slack khi `now < blockedUntil`.
- Một 429 cập nhật bucket workspace/method phù hợp và không khóa nhầm method độc lập.
- Với `chat.postMessage`, điều tiết theo channel để không tạo burst sau khi hết thời gian chờ.
- Nhiều instance cùng đọc bucket dùng chung và không gửi đồng loạt trước hạn.
- HTTP 429 từ Web API được phân biệt với HTTP 200 và `ok:false` do lỗi khác.
- Incoming Webhook retry lấy được response headers; nếu SDK không expose, test transport wrapper.
- Job hết TTL hoặc đã bị hủy không được gửi khi đến `retryAt`.
- Không có thread bị `Thread.sleep` giữ trong suốt khoảng chờ.

Ví dụ unit test với `Clock` cố định:

```java
@Test
void schedulesNoEarlierThanRetryAfter() {
    Instant receivedAt = Instant.parse("2026-12-13T10:00:00Z");

    Instant retryAt = RetryAfterPolicy.retryAt("30", receivedAt);

    assertEquals(
        Instant.parse("2026-12-13T10:00:30Z"),
        retryAt
    );
}
```

Trong test scheduler, dùng clock giả hoặc scheduler test để tiến thời gian mà không phải chờ thực tế 30 giây. Integration test rate limit nên dùng mock HTTP response; không tạo tải lớn để cố tình làm channel production bị giới hạn.

## 14. Quy trình vận hành khi Slack trả 429

1. Xác định method, workspace/installation và channel đích của request.
2. Đọc HTTP status và `Retry-After`; ghi thời điểm nhận response.
3. Cập nhật rate-limit bucket tương ứng với `blockedUntil`.
4. Lưu job với `nextAttemptAt` và attempt count.
5. Đảm bảo mọi worker dùng chung bucket đều kiểm tra thời điểm khóa.
6. Đến hạn, kiểm tra TTL, trạng thái notification và retry budget.
7. Gửi lại với tốc độ có kiểm soát; nếu tiếp tục nhận 429, cập nhật thời gian khóa mới.
8. Nếu header thiếu/sai hoặc 429 kéo dài bất thường, cảnh báo vận hành và kiểm tra transport/proxy/rate policy.
9. Ghi metric để tìm nguyên nhân gốc như gửi trùng, burst, fan-out quá lớn hoặc thiếu batching.

## 15. Nguyên tắc cần ghi nhớ

HTTP 429 có nghĩa Slack yêu cầu ứng dụng chờ. `Retry-After` là thời gian tối thiểu trước lần thử tiếp theo; hãy tính `retryAt` từ lúc nhận response, cộng jitter dương nếu cần và không bao giờ gửi sớm hơn header. Đọc header ở tầng HTTP response, vì body hoặc SDK response model có thể không chứa thông tin thời gian chờ.

Rate limit cần được quản lý theo đúng bucket: method và workspace đối với Web API, đồng thời theo channel cho các luồng gửi message có giới hạn riêng. Khi nhận 429, cập nhật trạng thái dùng chung để các worker khác không tiếp tục gửi vào bucket đang bị khóa. Dùng queue/scheduler bền vững thay cho `Thread.sleep`, tôn trọng retry budget và TTL, rồi chỉ tiếp tục khi đã đến hạn. Cách này giúp hệ thống Java/Spring phục hồi sau rate limit mà không tạo đợt request dồn dập hoặc làm mất các thông báo quan trọng.
