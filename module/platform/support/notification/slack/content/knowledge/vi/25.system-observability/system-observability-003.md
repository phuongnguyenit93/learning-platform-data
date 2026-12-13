# Đo thời gian trong hàng đợi, thời gian API và độ trễ toàn hành trình

## 1. Vì sao phải đo từng chặng của notification?

Một notification có thể đi qua nhiều bước trước khi Slack chấp nhận message: event được tạo, ghi vào outbox, chờ worker, được claim, chờ sender, gọi Slack API, nhận response và lưu kết quả delivery. Nếu chỉ đo tổng thời gian, đội vận hành biết thông báo chậm nhưng không biết chậm ở hàng đợi, ở worker hay ở Slack API.

Với `SUPPORT_NOTIFICATION_SLACK`, cần đo ít nhất ba khoảng thời gian riêng:

- **Queue wait:** thời gian delivery nằm chờ trước khi worker bắt đầu xử lý.
- **API duration:** thời gian từ lúc sender bắt đầu gọi Slack đến khi nhận được kết quả của lần gọi.
- **End-to-end latency:** thời gian từ lúc sự kiện nghiệp vụ xảy ra đến khi Slack xác nhận chấp nhận message.

Ba chỉ số này trả lời ba câu hỏi khác nhau. Queue wait cao thường chỉ ra worker thiếu năng lực, backlog hoặc concurrency bị giới hạn. API duration cao có thể liên quan mạng, Slack, HTTP client hoặc queue nội bộ của SDK. End-to-end latency phản ánh trải nghiệm tổng thể và là chỉ số phù hợp để đánh giá SLO của notification.

## 2. Vẽ lại hành trình của một delivery

Trước khi tạo metric, hãy thống nhất các mốc thời gian và tên gọi:

```mermaid
flowchart LR
    A[Business event] -->|occurred_at| B[Outbox / inbox persisted]
    B -->|enqueued_at| C[Waiting queue]
    C -->|claimed_at| D[Worker claimed]
    D -->|send_started_at| E[Slack API call]
    E -->|response_received_at| F[Slack acknowledgement]
    F -->|persisted_at| G[Delivery result saved]
```

| Mốc | Ý nghĩa |
|---|---|
| `event_occurred_at` | Thời điểm sự kiện nghiệp vụ thực sự xảy ra ở nguồn |
| `received_at` | Thời điểm notification service nhận event |
| `enqueued_at` | Thời điểm delivery được ghi vào hàng đợi bền vững |
| `claimed_at` | Thời điểm worker claim delivery thành công |
| `send_started_at` | Thời điểm sender bắt đầu gọi Slack |
| `response_received_at` | Thời điểm ứng dụng nhận kết quả response hoặc lỗi từ client |
| `persisted_at` | Thời điểm kết quả delivery được lưu bền vững |

Không dùng một trường `created_at` cho tất cả các ý nghĩa trên. Khi từng chặng có timestamp riêng, có thể tính latency, tìm điểm nghẽn và đối chiếu khi delivery bị retry.

## 3. Định nghĩa queue wait chính xác

Queue wait của lần xử lý đầu tiên được tính:

\[
T_{queue} = claimed\_at - enqueued\_at
\]

Khoảng này đo thời gian delivery đã sẵn sàng nhưng chưa được worker claim. Nếu muốn đo thời gian worker đã claim nhưng chưa bắt đầu gửi, đo riêng:

\[
T_{dispatch} = send\_started\_at - claimed\_at
\]

Hai khoảng này giúp phân biệt backlog trong queue với chậm trễ bên trong worker. Ví dụ, queue wait thấp nhưng dispatch wait cao có thể do worker thread pool bận, semaphore giới hạn concurrency hoặc logic chuẩn bị payload chậm.

Với retry, nên có thêm `next_attempt_at` hoặc `ready_at` cho từng attempt. Khi đó:

\[
T_{attempt\_queue} = claimed\_at - ready\_at
\]

Không gộp thời gian backoff vào queue wait nếu mục tiêu là biết worker có xử lý backlog kịp không. Đo retry delay riêng để phân biệt thời gian chờ có chủ đích với thời gian chờ do thiếu năng lực.

## 4. Định nghĩa API duration

API duration là thời gian từ lúc client bắt đầu thực hiện một lần gọi Slack đến khi client nhận được kết quả:

\[
T_{api} = response\_received\_at - send\_started\_at
\]

Với `MethodsClient` đồng bộ, khoảng này thường bao gồm chuẩn bị request trong SDK, network round trip, thời gian Slack xử lý và đọc response. Nếu đo sát quanh method call, nó không chỉ là thời gian mạng thuần túy.

Với `AsyncMethodsClient`, cần đặc biệt cẩn thận: thời gian từ lúc tạo `CompletableFuture` đến lúc future hoàn tất có thể bao gồm thời gian request nằm trong queue nội bộ của SDK trước khi HTTP request được gửi. Vì vậy nên đặt tên metric rõ nghĩa như `slack.sdk.call.duration`, hoặc instrument HTTP client riêng nếu cần đo network request duration thuần túy.

Không gọi metric bao gồm SDK queue là `slack.http.network.duration`. Tên metric phải phản ánh đúng điểm bắt đầu và điểm kết thúc thực tế.

## 5. Định nghĩa end-to-end latency

Đối với thông báo gửi ngay, end-to-end latency từ event nghiệp vụ đến acknowledgement của Slack:

\[
T_{e2e} = response\_received\_at - event\_occurred\_at
\]

Nếu nguồn nghiệp vụ và notification service không cùng đồng hồ, giá trị này có thể sai lệch do clock skew. Vì vậy, nên theo dõi thêm latency nội bộ có điểm bắt đầu nằm trong cùng hệ thống:

\[
T_{service} = response\_received\_at - received\_at
\]

Và thời gian từ lúc delivery được ghi vào outbox đến acknowledgement:

\[
T_{delivery} = response\_received\_at - enqueued\_at
\]

Khi báo cáo SLO, phải ghi rõ định nghĩa. `T_e2e` đo thời gian theo góc nhìn nghiệp vụ; `T_service` đo hiệu năng của notification service; `T_delivery` đo hành trình của delivery sau khi đã được lưu vào queue.

Slack API trả acknowledgement thành công có nghĩa Slack chấp nhận thao tác gửi. Nó không chứng minh thành viên channel đã nhận push notification hoặc đọc message. Không đặt tên end-to-end metric là `user_read_latency` nếu hệ thống không có tín hiệu read/ack riêng.

## 6. Dùng đồng hồ đúng mục đích

Có hai nhóm đồng hồ cần phân biệt:

| Loại đồng hồ | Dùng cho | Không nên dùng cho |
|---|---|---|
| Wall clock (`Instant`, UTC timestamp, DB timestamp) | Lưu mốc sự kiện, audit, đối chiếu giữa process | Đo elapsed time ngắn trong cùng process nếu đồng hồ có thể bị điều chỉnh |
| Monotonic clock (`System.nanoTime()`) | Đo duration trong cùng JVM | Lưu timestamp nghiệp vụ hoặc so sánh giữa hai JVM |

`Instant.now()` có thể thay đổi do đồng bộ thời gian hoặc điều chỉnh đồng hồ hệ điều hành. `System.nanoTime()` được thiết kế để đo khoảng thời gian trôi qua, nhưng giá trị của nó không có ý nghĩa như timestamp UTC và không thể so sánh giữa các máy.

Khuyến nghị:

- Lưu timestamp nghiệp vụ bằng UTC `Instant` hoặc `TIMESTAMPTZ`.
- Đo API duration và worker execution bằng `System.nanoTime()` hoặc Micrometer `Timer`.
- Đo queue wait qua timestamp bền vững; ưu tiên dùng cùng một clock nguồn, chẳng hạn database timestamp cho `enqueued_at` và `claimed_at`.
- Đồng bộ clock giữa các host bằng NTP hoặc cơ chế tương đương nếu cần so sánh timestamp xuyên hệ thống.
- Theo dõi clock offset và cảnh báo khi sai lệch vượt ngưỡng vận hành.

Không trừ hai giá trị `System.nanoTime()` được tạo trên hai JVM khác nhau. Không lưu `nanoTime` vào database để worker khác sử dụng.

## 7. Lưu các mốc thời gian trong delivery record

Một schema minh họa:

```sql
CREATE TABLE slack_delivery (
    delivery_id          UUID PRIMARY KEY,
    event_id             VARCHAR(160) NOT NULL,
    destination_key      VARCHAR(120) NOT NULL,
    transport            VARCHAR(24) NOT NULL,
    status               VARCHAR(32) NOT NULL,
    event_occurred_at    TIMESTAMPTZ,
    received_at          TIMESTAMPTZ NOT NULL,
    enqueued_at          TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    ready_at             TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    claimed_at           TIMESTAMPTZ,
    send_started_at      TIMESTAMPTZ,
    response_received_at TIMESTAMPTZ,
    persisted_at         TIMESTAMPTZ,
    next_attempt_at      TIMESTAMPTZ,
    attempt_count        INTEGER NOT NULL DEFAULT 0,
    slack_channel_id     VARCHAR(80),
    slack_message_ts     VARCHAR(40),
    last_error_code      VARCHAR(120)
);

CREATE INDEX ix_slack_delivery_ready
    ON slack_delivery (status, ready_at);
```

Đây là schema minh họa; điều chỉnh theo mô hình outbox/attempt hiện có. Với nhiều attempt, nên lưu timestamp của từng lần thử trong bảng `slack_delivery_attempt` thay vì ghi đè `send_started_at` và `response_received_at` của lần trước.

`event_occurred_at` có thể null nếu nguồn event không cung cấp thời gian đáng tin cậy. Không tự gán `received_at` vào `event_occurred_at` rồi báo cáo như độ trễ nghiệp vụ thật; nếu không có mốc nguồn, hãy dùng `T_service` hoặc `T_delivery`.

## 8. Ghi timestamp nhất quán khi nhiều worker cùng chạy

Khi nhiều replica cùng claim delivery, dùng database làm nguồn timestamp cho các mốc persisted/claim giúp giảm sai lệch clock giữa node.

Ví dụ PostgreSQL:

```sql
UPDATE slack_delivery
SET status = 'PROCESSING',
    claimed_at = clock_timestamp(),
    attempt_count = attempt_count + 1
WHERE delivery_id = :delivery_id
  AND status IN ('PENDING', 'RETRY_WAIT')
  AND ready_at <= clock_timestamp()
RETURNING claimed_at, enqueued_at, ready_at;
```

Trong truy vấn claim thực tế, phải kết hợp transaction và locking/lease để bảo đảm chỉ một worker claim được một delivery tại một thời điểm. Đoạn SQL chỉ minh họa cách lấy timestamp từ database; nó không thay thế cơ chế claim nguyên tử.

Ghi `send_started_at` ngay trước khi gọi Slack. Ghi `response_received_at` khi client hoàn tất hoặc trả exception. Sau đó ghi outcome vào attempt history. Không giữ transaction database mở trong suốt thời gian gọi mạng.

## 9. Đo queue wait bằng Micrometer

Micrometer `Timer` phù hợp để ghi nhận duration. Ví dụ một lớp metrics nhỏ:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordQueueWait(Duration duration, String transport) {
        Timer.builder("slack.delivery.queue.wait")
            .description("Time from delivery ready to worker claim")
            .tag("transport", transport)
            .publishPercentileHistogram()
            .register(registry)
            .record(duration);
    }

    public void recordDispatchWait(Duration duration, String workerPool) {
        Timer.builder("slack.delivery.dispatch.wait")
            .description("Time from worker claim to sender start")
            .tag("worker_pool", workerPool)
            .publishPercentileHistogram()
            .register(registry)
            .record(duration);
    }
}
```

Gọi `recordQueueWait` sau khi claim thành công, với `duration = Duration.between(readyAt, claimedAt)`. Dùng `readyAt` thay `enqueuedAt` cho metric per-attempt nếu delivery đã được lên lịch retry.

Tag `transport` chỉ nên nhận tập giá trị hữu hạn như `web_api` hoặc `incoming_webhook`. Không dùng `delivery_id`, `event_id`, channel ID hay user ID làm tag vì sẽ tạo cardinality rất lớn.

## 10. Đo API duration cho lời gọi đồng bộ

Ví dụ với `MethodsClient`:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class TimedSlackGateway {
    private final MethodsClient methods;
    private final MeterRegistry registry;

    public TimedSlackGateway(MethodsClient methods, MeterRegistry registry) {
        this.methods = methods;
        this.registry = registry;
    }

    public ChatPostMessageResponse post(String channelId, String text) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "exception";
        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text));
            outcome = response.isOk() ? "success" : "api_error";
            return response;
        } finally {
            Timer timer = Timer.builder("slack.api.call.duration")
                .description("Elapsed time for a Slack Web API SDK call")
                .tag("method", "chat.postMessage")
                .tag("transport", "web_api")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);
            sample.stop(timer);
        }
    }
}
```

`outcome` được giới hạn ở một số giá trị như `success`, `api_error`, `exception`. Không đưa raw Slack error string làm tag. Nếu cần phân tích error code, ghi code đã chuẩn hóa trong log hoặc counter có tập giá trị được kiểm soát.

Timer trên đo toàn bộ thời gian method call từ góc nhìn ứng dụng. Nó có thể bao gồm serialization, SDK overhead, connection pool wait và network round trip; không diễn giải thành thời gian xử lý thuần túy ở Slack.

## 11. Đo thời gian hoàn tất của `AsyncMethodsClient`

Với `AsyncMethodsClient`, không được dừng timer ngay sau khi nhận `CompletableFuture`. Hãy dừng khi future hoàn tất:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.CompletableFuture;

public CompletableFuture<ChatPostMessageResponse> postAsync(
        AsyncMethodsClient methods,
        MeterRegistry registry,
        String channelId,
        String text) {

    Timer.Sample sample = Timer.start(registry);
    CompletableFuture<ChatPostMessageResponse> future = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

    return future.whenComplete((response, failure) -> {
        String outcome = failure != null || response == null
            ? "exception"
            : response.isOk() ? "success" : "api_error";

        Timer timer = Timer.builder("slack.sdk.call.duration")
            .description("Elapsed time from async SDK submission until future completion")
            .tag("method", "chat.postMessage")
            .tag("transport", "web_api")
            .tag("outcome", outcome)
            .publishPercentileHistogram()
            .register(registry);
        sample.stop(timer);
    });
}
```

Với async SDK, khoảng đo này có thể bao gồm thời gian nằm trong SDK queue trước khi request được phát đi và thời gian chờ retry 429 nếu SDK tự xử lý rate limit trước khi hoàn tất future. Nếu cần phân biệt thời gian queue nội bộ SDK và thời gian HTTP, phải instrument ở tầng HTTP client hoặc dùng instrumentation/hook được SDK hỗ trợ; không suy ra hai khoảng từ một future duration.

## 12. Đo end-to-end latency

Khi delivery được Slack xác nhận, tính các duration từ timestamp đã lưu:

```java
import java.time.Duration;
import java.time.Instant;

public record DeliveryTiming(
    Duration queueWait,
    Duration dispatchWait,
    Duration apiDuration,
    Duration endToEndLatency
) {
    public static DeliveryTiming from(
            Instant eventOccurredAt,
            Instant enqueuedAt,
            Instant claimedAt,
            Instant sendStartedAt,
            Instant responseReceivedAt) {

        return new DeliveryTiming(
            Duration.between(enqueuedAt, claimedAt),
            Duration.between(claimedAt, sendStartedAt),
            Duration.between(sendStartedAt, responseReceivedAt),
            eventOccurredAt == null
                ? null
                : Duration.between(eventOccurredAt, responseReceivedAt)
        );
    }
}
```

Đoạn code giả định timestamp đã được kiểm tra và cùng quy ước UTC. Trong ứng dụng thật, cần xử lý null, giá trị âm do clock skew và mốc thời gian không hợp lệ. Nếu `eventOccurredAt` không đáng tin cậy, không ghi `endToEndLatency` như một số đo hợp lệ; dùng service latency thay thế.

Chỉ record end-to-end latency cho kết quả đã được xác minh theo transport. Nếu API trả `ok: false`, timeout hoặc trạng thái `UNKNOWN`, ghi outcome tương ứng và đo thời gian đến failure/unknown riêng. Nếu chỉ đo thành công, phải đồng thời theo dõi failure rate để tránh dashboard latency trông tốt giả tạo vì các request chậm đã timeout.

## 13. Đo độ trễ của Incoming Webhooks và Web API

Hai transport có response contract khác nhau nhưng có thể dùng cùng khái niệm duration:

| Transport | Điểm kết thúc thành công | Kết quả cần lưu |
|---|---|---|
| Web API `chat.postMessage` | Response JSON có `ok: true` và message reference hợp lệ | `channel`, `ts`, HTTP status, duration |
| Incoming Webhooks | HTTP 200 và body text `ok` | HTTP status, body outcome, duration; thường không có `ts` |

Đo timer riêng theo transport để so sánh. Không gộp webhook và Web API vào một nhóm nếu cần tìm lỗi đặc thù. Tuy nhiên, giữ cùng đơn vị (milliseconds hoặc seconds) và cùng định nghĩa start/end để dashboard có thể so sánh hợp lý.

Đối với webhook, response `ok` xác nhận Slack chấp nhận webhook request. Nó không cung cấp message timestamp như Web API. Nếu cần đo thời điểm message thực tế xuất hiện trong channel, cần thêm luồng event hoặc đối soát riêng; không giả lập `ts` từ thời điểm response.

## 14. Phân biệt latency của scheduled message

`chat.scheduleMessage` có hai khoảng thời gian khác nhau:

- **Schedule API duration:** thời gian gọi API để Slack chấp nhận tạo lịch và trả `scheduled_message_id`.
- **Scheduled posting lateness:** độ lệch giữa thời điểm message thực tế được đăng và `post_at` đã yêu cầu.

Không coi thời gian chờ đến `post_at` là queue wait của worker. Sau khi Slack nhận lịch, việc chờ đến thời điểm đăng nằm trong hệ thống scheduling của Slack.

Nếu thu thập được message `ts` sau khi Slack đăng scheduled message, có thể tính độ trễ so với `post_at`. Slack `ts` có dạng chuỗi giây Unix với phần thập phân; parse bằng `BigDecimal` hoặc kiểu decimal phù hợp, không dùng `double` vì có thể mất độ chính xác. Ghi rõ đây là độ trễ quan sát theo timestamp message, không phải thời gian API call.

## 15. Đo retry delay và tổng thời gian chờ

Retry làm cho một delivery có nhiều lần gọi Slack. Nếu chỉ lưu duration của lần cuối, hệ thống sẽ đánh giá thấp thời gian người dùng chờ.

Nên theo dõi riêng:

- `attempt_count`: tổng số lần thử.
- `retry_delay`: thời gian từ lúc attempt thất bại đến `next_attempt_at`.
- `retry_queue_wait`: thời gian từ `ready_at` của attempt tiếp theo đến lúc worker claim.
- `attempt_api_duration`: thời gian của từng lần gọi Slack.
- `delivery_total_age`: tuổi của delivery từ `enqueued_at` đến thời điểm hiện tại hoặc kết thúc.
- `end_to_end_latency`: từ event occurrence đến acknowledgement thành công cuối cùng.

Ví dụ:

| Giai đoạn | Thời lượng |
|---|---:|
| Queue wait lần đầu | 2 giây |
| API call lần đầu nhận 429 | 300 ms |
| Retry-After | 30 giây |
| Queue wait lần hai | 1 giây |
| API call lần hai thành công | 450 ms |
| Tổng từ enqueue đến thành công | Khoảng 32 giây |

Các con số chỉ minh họa. Nếu dashboard chỉ hiển thị `450 ms` của lần cuối, người vận hành có thể tưởng notification được gửi nhanh trong khi người nhận đã phải chờ hơn nửa phút.

## 16. Metric names và tag có cardinality thấp

Một bộ metric cơ bản:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| `slack.delivery.queue.wait` | Timer | Thời gian delivery sẵn sàng đến worker claim |
| `slack.delivery.ingress.lag` | Timer | Thời gian từ event occurrence đến lúc notification service nhận event |
| `slack.delivery.dispatch.wait` | Timer | Thời gian worker claim đến sender start |
| `slack.sdk.call.duration` | Timer | Thời gian từ submit SDK đến completion |
| `slack.api.http.duration` | Timer | HTTP round trip nếu được instrument trực tiếp |
| `slack.delivery.end.to.end` | Timer | Event occurrence đến Slack acknowledgement |
| `slack.delivery.retry.delay` | Timer | Thời gian backoff đã lên lịch |
| `slack.delivery.attempts` | Counter | Số lần thử theo outcome/transport |
| `slack.delivery.queue.depth` | Gauge | Số delivery đang chờ |
| `slack.delivery.queue.oldest.age` | Gauge | Tuổi của delivery chờ lâu nhất |
| `slack.delivery.failures` | Counter | Số delivery thất bại theo nhóm lỗi đã chuẩn hóa |

Tag nên có số lượng giá trị giới hạn:

- `transport`: `web_api`, `incoming_webhook`.
- `method`: `chat.postMessage`, `chat.scheduleMessage` hoặc tên method đã chuẩn hóa.
- `outcome`: `success`, `api_error`, `rate_limited`, `timeout`, `exception`.
- `environment`: `dev`, `staging`, `prod`.
- `worker_pool`: một tập tên pool cố định.

Không dùng `event_id`, `delivery_id`, `channel_id`, `user_id`, URL, exception message hoặc tenant ID không giới hạn làm metric tag. Những giá trị đó phù hợp hơn với log có kiểm soát hoặc trace attribute. Tag cardinality cao có thể làm Prometheus/TSDB tăng dung lượng và giảm hiệu năng.

## 17. Histogram, percentile và SLO

Latency thường có phân phối lệch: đa số request nhanh nhưng một số request rất chậm. Trung bình (mean) có thể che giấu tail latency. Nên theo dõi histogram và các percentile như p50, p95, p99.

Ví dụ cách đọc:

| Chỉ số | Ý nghĩa |
|---|---|
| p50 | Một nửa request nhanh hơn hoặc bằng giá trị này |
| p95 | 95% request nhanh hơn hoặc bằng giá trị này |
| p99 | 99% request nhanh hơn hoặc bằng giá trị này; hữu ích để phát hiện tail latency |
| Max | Request chậm nhất trong cửa sổ; nhạy với outlier |

Không đặt SLO chỉ dựa trên một giá trị trung bình. Ví dụ, một SLO nội bộ có thể yêu cầu 95% notification loại alert được Slack chấp nhận trong vòng 10 giây từ lúc service nhận event. Đây là mục tiêu minh họa, không phải cam kết của Slack. SLO thực tế phải dựa trên mức độ quan trọng, tải và khả năng vận hành.

Nên tách SLO theo loại notification nếu độ khẩn cấp khác nhau. Alert sự cố và báo cáo tuần không nhất thiết có cùng mục tiêu latency. Đo cả tỷ lệ thành công, tỷ lệ `UNKNOWN`, queue age và backlog để không chỉ tối ưu latency của các message thành công.

## 18. Thiết lập Timer và histogram trong Micrometer

Micrometer có thể xuất histogram cho Timer:

```java
Timer.builder("slack.delivery.end.to.end")
    .description("Time from business event occurrence to Slack acknowledgement")
    .tag("transport", "web_api")
    .tag("notification_type", "alert")
    .publishPercentileHistogram()
    .register(meterRegistry)
    .record(duration);
```

`notification_type` chỉ phù hợp làm tag nếu là enum có tập giá trị nhỏ, chẳng hạn `alert`, `task_result`, `report`, `state_change`. Không dùng tên template động hoặc tenant/customer ID làm tag.

Với Prometheus, histogram được xuất thành các bucket và có thể tính quantile ở query layer. Cấu hình bucket phù hợp với SLO mong muốn; không cần tạo quá nhiều bucket nếu không có câu hỏi vận hành cụ thể. Khi triển khai, kiểm tra metric endpoint và xác nhận timer tăng count/sum sau khi gửi thử.

## 19. Theo dõi queue depth và oldest age

Queue depth cho biết số lượng delivery đang chờ. Nhưng chỉ nhìn depth chưa đủ: 100 delivery mới có thể ít đáng lo hơn 5 delivery đã chờ quá lâu.

Nên theo dõi đồng thời:

- **Queue depth:** số delivery `PENDING` hoặc `RETRY_WAIT` đủ điều kiện gửi.
- **Oldest age:** thời gian từ `ready_at` sớm nhất đến hiện tại.
- **Enqueue rate:** tốc độ delivery được thêm vào queue.
- **Completion rate:** tốc độ worker hoàn tất delivery.
- **In-flight count:** số delivery đang `PROCESSING`.
- **Dead-letter count:** số delivery đã hết retry hoặc cần can thiệp.

Nếu enqueue rate liên tục cao hơn completion rate, backlog sẽ tăng. Nếu queue depth thấp nhưng oldest age cao, có thể một delivery bị kẹt do lease, route lỗi hoặc worker không claim được.

Gauge queue depth nên đọc từ repository/queue metrics có hiệu năng phù hợp, không chạy truy vấn count nặng mỗi lần scrape. Có thể cập nhật cache gauge định kỳ hoặc dùng broker-native metrics. Đảm bảo metric không đếm trùng delivery đang `PROCESSING` vào queue chờ.

## 20. Tracing một notification qua nhiều service

Metrics cho biết phân phối tổng thể; distributed tracing giúp tìm một delivery cụ thể đang chậm ở đâu.

Một trace có thể gồm các span:

```mermaid
flowchart TD
    A[Business event span] --> B[Persist outbox span]
    B --> C[Worker claim span]
    C --> D[Render message span]
    D --> E[Slack API client span]
    E --> F[Persist delivery result span]
```

Các thuộc tính hữu ích:

- `messaging.system = slack`.
- `slack.method = chat.postMessage`.
- `slack.transport = web_api` hoặc `incoming_webhook`.
- `notification.type = alert` hoặc loại đã chuẩn hóa.
- `delivery.attempt = 2` nếu cần theo dõi retry trong trace.
- `slack.outcome = success`, `api_error`, `rate_limited` hoặc `unknown`.

Không đưa token, webhook URL, raw message text, email hoặc dữ liệu khách hàng vào span attribute. Dùng `trace_id`/`span_id` trong log để liên kết. Không dùng trace ID làm metric tag.

Khi chuyển công việc qua queue, cần propagate trace context cùng message/outbox metadata hoặc tạo trace mới có link đến trace nguồn. Không giả định thread-local context của HTTP request tự tồn tại trong worker khác.

## 21. Correlation ID và log có cấu trúc

Một log event hữu ích có thể chứa:

```json
{
  "event": "slack_delivery_completed",
  "event_id": "evt-123",
  "delivery_id": "dly-456",
  "attempt": 2,
  "destination_key": "support-alerts",
  "transport": "web_api",
  "method": "chat.postMessage",
  "queue_wait_ms": 820,
  "api_duration_ms": 415,
  "end_to_end_ms": 4930,
  "outcome": "success",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Đây là ví dụ minh họa. `event_id` và `delivery_id` có thể xuất hiện trong log có kiểm soát để truy vết, nhưng không nên dùng làm metric label. Không log raw payload, authorization header, bot token hoặc Incoming Webhook URL.

Giữ tên field và đơn vị ổn định. Nếu `queue_wait_ms` là milliseconds thì mọi service phải dùng cùng đơn vị; tránh một service ghi milliseconds và service khác ghi seconds vào cùng field.

## 22. Phân tích một số mẫu sự cố

| Quan sát | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Queue wait tăng, API duration ổn định | Worker thiếu capacity, backlog tăng, concurrency thấp | Enqueue/completion rate, worker pool, queue depth |
| Queue wait thấp, API duration tăng | Slack/network chậm, connection pool cạn, SDK queue | HTTP client metrics, SDK behavior, 429, timeout |
| Dispatch wait tăng | Worker đã claim nhưng chưa được thread gửi xử lý | Thread pool, semaphore, CPU, payload rendering |
| API duration thấp nhưng end-to-end cao | Event đến service chậm hoặc queue wait lớn | Source event time, ingress lag, queue timestamps |
| p50 tốt nhưng p99 xấu | Một nhóm request bị retry, timeout hoặc destination đặc thù | Histogram theo transport/method/outcome, trace mẫu |
| Queue depth tăng và oldest age tăng | Hệ thống nhận nhanh hơn xử lý | Capacity, rate limit, worker throughput |
| 429 tăng cùng retry delay | Gửi vượt rate limit | `Retry-After`, per-channel throughput, concurrency |
| API success nhưng delivery persistence chậm | Database hoặc transaction bottleneck | DB pool, lock wait, commit duration |

Đừng kết luận Slack chậm chỉ từ API duration cao. Khoảng đo ở client có thể gồm local queue, connection pool và xử lý response. Dùng trace hoặc HTTP instrumentation để thu hẹp nguyên nhân.

## 23. Alerting trên latency và backlog

Alert vận hành nên kết hợp latency với dấu hiệu ảnh hưởng:

- p95 queue wait vượt ngưỡng trong nhiều cửa sổ liên tiếp.
- Oldest pending delivery vượt deadline nghiệp vụ.
- End-to-end SLO burn rate tăng.
- Queue depth tăng trong khi completion rate giảm.
- Tỷ lệ HTTP 429 hoặc timeout tăng bất thường.
- Số delivery `UNKNOWN` tăng.
- Worker không có heartbeat hoặc in-flight delivery bị giữ quá lâu.

Không alert chỉ vì một mẫu p99 tăng đột biến trong một phút nếu không có backlog hoặc SLO impact. Dùng cửa sổ thời gian, ngưỡng và thời gian duy trì phù hợp để tránh alert noise.

Mỗi alert nên có dashboard, runbook và owner. Nếu chính Slack sender đang lỗi, cần có kênh quan sát độc lập như application logs, Prometheus/Alertmanager hoặc hệ thống incident khác; không phụ thuộc duy nhất vào Slack để báo rằng Slack không gửi được.

## 24. Kiểm thử phép đo và timestamp

Kiểm thử không chỉ xác nhận metric có tồn tại; cần xác nhận điểm bắt đầu/kết thúc đúng:

1. Tạo delivery, trì hoãn worker claim 2 giây và xác nhận queue wait xấp xỉ khoảng trì hoãn.
2. Tăng thời gian chuẩn bị payload sau claim và xác nhận dispatch wait tăng, queue wait không tăng tương ứng.
3. Dùng mock Slack server trì hoãn response để xác nhận API duration tăng.
4. Với `AsyncMethodsClient`, tạo tình huống queue nội bộ và xác nhận metric SDK call duration bao gồm thời gian chờ đó.
5. Mô phỏng HTTP 429 và retry backoff; xác nhận retry delay được đo riêng.
6. Kiểm tra end-to-end latency từ mốc event hợp lệ đến Slack acknowledgement.
7. Khi event timestamp thiếu hoặc clock skew âm, không ghi duration âm như dữ liệu hợp lệ.
8. Kiểm tra retry tạo nhiều attempt nhưng chỉ một delivery logic.
9. Xác nhận queue depth và oldest age không đếm trùng trạng thái `PROCESSING`.
10. Kiểm tra metric tags không chứa event ID, delivery ID, channel ID hoặc user ID.
11. Xác nhận trace context được truyền qua outbox/worker.
12. Kiểm tra log có correlation ID nhưng không có token, webhook URL hoặc message payload nhạy cảm.

Dùng `MockWebServer`, WireMock hoặc fake gateway để kiểm soát thời gian response. Với test thời gian, dùng `Clock` có thể inject cho wall-clock logic và abstraction đo duration nếu cần test deterministic; tránh dùng `Thread.sleep` dài trong unit test.

## 25. Ví dụ cấu hình Spring Boot Actuator và Prometheus

Với Spring Boot Actuator và Micrometer Prometheus registry, có thể expose endpoint metrics cho Prometheus scrape:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
  metrics:
    tags:
      application: support-notification-slack
```

Dependency thường cần gồm Spring Boot Actuator và Micrometer Prometheus registry tương ứng với phiên bản Spring Boot. Bảo vệ endpoint `/actuator/prometheus` theo network policy hoặc authentication; không expose metrics nội bộ công khai nếu không cần.

Khi chạy, kiểm tra endpoint `/actuator/prometheus` có các metric `slack_*` sau khi sender ghi nhận dữ liệu. Tên export có thể được chuẩn hóa theo quy tắc của Prometheus. Cấu hình scrape interval và retention theo nhu cầu, tránh đặt scrape quá dày gây tải không cần thiết.

## 26. Dashboard gợi ý

Một dashboard vận hành notification nên có các hàng:

| Panel | Dữ liệu |
|---|---|
| Delivery volume | Số delivery được enqueue và hoàn tất theo phút |
| Queue health | Queue depth, oldest age, queue wait p50/p95/p99 |
| Worker health | Active workers, in-flight count, dispatch wait, heartbeat |
| Slack API | SDK/API duration p50/p95/p99 theo transport và method |
| Outcomes | Success, API rejection, 429, timeout, unknown |
| Retry | Attempts per delivery, retry delay, retry backlog |
| End-to-end | p50/p95/p99 từ event đến acknowledgement |
| Persistence | Thời gian ghi delivery result và DB errors |

Đặt dashboard theo các câu hỏi điều tra: backlog nằm ở đâu, Slack API có chậm không, retry có tăng không và người dùng đang chờ bao lâu. Mỗi panel cần ghi đơn vị và phạm vi metric.

## 27. Nguyên tắc triển khai

Định nghĩa rõ `enqueued_at`, `claimed_at`, `send_started_at` và `response_received_at`; đo queue wait, dispatch wait, API duration và end-to-end latency riêng. Dùng timestamp UTC để lưu lịch sử, monotonic clock để đo elapsed time trong một JVM và database clock cho các mốc xuyên nhiều worker khi phù hợp. Với async SDK, nhớ rằng future duration có thể bao gồm SDK queue wait.

Xuất Timer/histogram với tag cardinality thấp, theo dõi p95/p99, queue depth, oldest age, retry và outcome. Propagate trace context qua worker, dùng correlation ID trong log và bảo vệ dữ liệu nhạy cảm. SLO phải nêu rõ mốc bắt đầu/kết thúc và chỉ coi Slack acknowledgement là chấp nhận gửi, không phải người dùng đã đọc. Cuối cùng, kiểm thử phép đo bằng cách kiểm soát từng chặng và cảnh báo dựa trên backlog cùng ảnh hưởng thực tế.

## 28. Tài liệu tham khảo

- [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — đo duration, histogram và percentile.
- [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — theo dõi queue depth và giá trị thay đổi theo thời gian.
- [Spring Boot: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — tích hợp Micrometer và Actuator.
- [Spring Boot: Prometheus endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus) — xuất metrics cho Prometheus.
- [OpenTelemetry: Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — truyền trace context qua ranh giới process và queue.
- [Java `System.nanoTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()) — đo thời gian trôi qua trong JVM.
