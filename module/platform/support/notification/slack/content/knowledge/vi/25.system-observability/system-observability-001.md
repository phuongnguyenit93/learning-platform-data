# Correlation ID từ sự kiện nghiệp vụ đến từng lần gọi Slack

Khi một sự kiện nghiệp vụ tạo ra nhiều thông báo Slack, việc tìm nguyên nhân lỗi không đơn giản nếu log chỉ ghi “gửi Slack thất bại”. Một event có thể được fan-out tới nhiều channel, mỗi delivery có nhiều lần retry, và mỗi lần gọi Slack lại có một kết quả riêng. Correlation ID giúp nối các bước đó thành một luồng có thể truy vết: từ event gốc, qua hàng đợi và worker, tới từng lần gọi Web API hoặc Incoming Webhook.

Trong ứng dụng Java/Spring, hãy tạo một correlation ID ổn định cho một luồng nghiệp vụ, lưu nó cùng event và delivery, truyền nó qua message broker hoặc outbox, rồi ghi nó vào log ở mọi tầng. Mỗi delivery và mỗi attempt vẫn cần ID riêng; trace ID/span ID phục vụ quan sát thời gian thực; Slack request ID giúp đối chiếu với phía Slack. Các ID này bổ sung cho nhau, không thay thế nhau.

```mermaid
flowchart TD
    A[Business event] --> B[Create correlation_id]
    B --> C[Persist event + outbox]
    C --> D[Fan-out deliveries]
    D --> E[delivery_id A]
    D --> F[delivery_id B]
    E --> G[Worker attempt 1 / span]
    G --> H[Slack API call]
    H --> I[slack_request_id]
    G --> J[Retry attempt 2 / new span]
    J --> K[Slack API call]
    K --> L[Structured logs + trace]
    F --> M[Other recipient worker]
    M --> N[Structured logs + trace]
```

## 1. Correlation ID giải quyết vấn đề gì?

Giả sử hệ thống thanh toán phát sinh event `PaymentFailed` cho giao dịch `PAY-4821`. Notification service tạo ba delivery: channel `payments-on-call`, channel `support-on-call` và một tin nhắn riêng cho nhóm vận hành. Delivery thứ nhất thành công, delivery thứ hai nhận HTTP 429 rồi retry, delivery thứ ba thất bại do destination chưa được cấu hình.

Nếu chỉ tìm log theo tên method `chat.postMessage`, sẽ thấy nhiều request từ nhiều event khác nhau. Nếu tìm theo `delivery_id`, chỉ thấy một recipient. Correlation ID chung giúp gom cả ba delivery và các attempt của chúng để trả lời:

- Event nghiệp vụ nào đã tạo thông báo?
- Event được tiếp nhận và lưu vào outbox lúc nào?
- Những recipient nào được chọn?
- Delivery nào thành công, retry, vào DLQ hoặc chưa xác định kết quả?
- Mỗi lần gọi Slack mất bao lâu và trả lỗi gì?
- Slack có trả request ID nào để hỗ trợ điều tra?

Correlation ID là định danh truy vết của một luồng nghiệp vụ. Nó không tự bảo đảm idempotency, không xác thực người gửi và không thay thế khóa chính trong database. Những mục tiêu đó cần cơ chế riêng.

## 2. Phân biệt các loại ID

Một hệ thống notification nên dùng nhiều ID với phạm vi rõ ràng. Đặt một ID duy nhất cho mọi thứ sẽ làm mất khả năng phân biệt event, delivery và lần thử.

| ID | Phạm vi | Ổn định qua retry? | Mục đích |
|---|---|---:|---|
| `correlation_id` | Toàn bộ luồng nghiệp vụ và các delivery liên quan | Có | Tìm tất cả log/trace của cùng một luồng |
| `event_id` | Một event nghiệp vụ đã được ghi nhận | Có | Deduplicate event và liên kết nguồn phát |
| `delivery_id` | Một đích nhận cụ thể của event | Có | Theo dõi riêng từng workspace/recipient/channel |
| `attempt_id` | Một lần thực thi gửi | Không | Phân biệt từng lần retry hoặc gọi lại |
| `trace_id` | Một distributed trace | Thường giữ trong cùng trace; có thể đổi khi bắt đầu trace mới | Nối các span theo quan hệ thời gian và parent-child |
| `span_id` | Một operation trong trace | Không | Xác định một bước như resolve recipient hoặc gọi Slack |
| `slack_request_id` | Một HTTP request mà Slack xử lý | Mỗi request có thể khác | Đối chiếu request với log/hỗ trợ từ Slack |

Ví dụ một event có `correlation_id=cor-91` và `event_id=evt-4821`. Event được gửi tới hai recipient, tạo `delivery_id=del-a` và `delivery_id=del-b`. Delivery `del-a` thành công ở `attempt_id=att-a1`; delivery `del-b` có hai lần thử `att-b1`, `att-b2`. Cả ba attempt giữ cùng correlation ID và delivery ID tương ứng, nhưng mỗi attempt có ID riêng.

Không dùng `trace_id` làm correlation ID nghiệp vụ. Một luồng có thể kéo dài nhiều phút/giờ, đi qua queue, worker restart hoặc được replay sau đó. Trace có thể được tách thành nhiều trace để kiểm soát thời lượng và sampling; correlation ID vẫn liên kết các bước theo cùng event hoặc business workflow.

## 3. Tạo correlation ID ở ranh giới tiếp nhận

Tạo correlation ID một lần khi event nghiệp vụ được chấp nhận. Nếu event đến từ một service nội bộ đã có correlation ID đáng tin cậy, có thể giữ lại để nối luồng giữa các service. Nếu không có, sinh ID mới bằng UUID hoặc ULID.

Ví dụ:

```java
import java.util.UUID;

public final class CorrelationIds {
    private CorrelationIds() {}

    public static String create() {
        return "cor-" + UUID.randomUUID();
    }
}
```

Nếu nhận header `X-Correlation-ID` từ upstream, kiểm tra độ dài, tập ký tự và định dạng trước khi chấp nhận. Không cho phép chuỗi tùy ý rất dài hoặc ký tự điều khiển có thể làm hỏng log. Với request đến từ Internet, không coi correlation ID do client gửi là bằng chứng danh tính hay quyền truy cập. Có thể tạo ID nội bộ mới và lưu ID bên ngoài như một trường tham chiếu đã lọc.

Không tạo correlation ID mới ở từng tầng. Nếu ingress tạo `cor-91`, outbox publisher, worker và Slack adapter phải nhận cùng ID đó. Nếu mỗi service tự tạo một ID mới, chuỗi truy vết sẽ bị đứt.

## 4. Đặt ID vào event và delivery model

Correlation ID phải là dữ liệu tường minh của event hoặc delivery, không chỉ nằm trong MDC của thread hiện tại. MDC chỉ hỗ trợ log trong một execution context; nó không tự đi qua database, broker hoặc process restart.

Ví dụ event và delivery:

```java
public record NotificationEvent(
    String eventId,
    String correlationId,
    String tenantId,
    String eventType,
    Instant occurredAt,
    String payloadRef
) {}

public record SlackDelivery(
    String deliveryId,
    String eventId,
    String correlationId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String transport,
    int attempt
) {}
```

`tenantId`, `workspaceKey` và `recipientKey` là metadata định tuyến; không chứa token hoặc webhook URL. Payload nhạy cảm nên được lưu an toàn và tham chiếu qua `payloadRef`. `correlationId` được sao chép từ event sang mọi delivery được tạo từ event đó.

Khi một event fan-out tới nhiều channel, mỗi delivery có ID riêng nhưng dùng chung correlation ID và event ID. Không tạo một delivery duy nhất rồi thay channel liên tục, vì như vậy khó phân biệt kết quả của từng người nhận.

## 5. Truyền ID qua database outbox và message broker

Khi event đi qua outbox, lưu correlation ID cùng event và job trong cùng transaction. Khi publisher chuyển job sang broker, đưa correlation ID vào header hoặc field metadata của message. Consumer đọc lại ID và gắn vào context xử lý.

Ví dụ schema tối giản:

```sql
CREATE TABLE notification_event (
    event_id        VARCHAR(80) PRIMARY KEY,
    correlation_id  VARCHAR(80) NOT NULL,
    tenant_id       VARCHAR(80) NOT NULL,
    event_type      VARCHAR(120) NOT NULL,
    occurred_at     TIMESTAMP NOT NULL,
    payload_ref     VARCHAR(300) NOT NULL
);

CREATE TABLE slack_delivery (
    delivery_id     VARCHAR(80) PRIMARY KEY,
    event_id        VARCHAR(80) NOT NULL,
    correlation_id  VARCHAR(80) NOT NULL,
    workspace_key   VARCHAR(100) NOT NULL,
    recipient_key   VARCHAR(120) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0
);
```

Đây là schema minh họa; bổ sung foreign key, index, unique key theo quy tắc dedup và trường thời gian/trạng thái phù hợp với database thực tế. Có thể index `correlation_id` để tra toàn bộ luồng, nhưng cần cân nhắc kích thước bảng và workload. Không cần biến correlation ID thành primary key nếu event/delivery đã có ID riêng.

Với broker, có thể dùng message header như `correlation-id`, `event-id`, `delivery-id`. Tên header là quy ước nội bộ; giữ nhất quán giữa producer và consumer. Nếu broker hỗ trợ header propagation, tránh serialize lại ID theo nhiều kiểu hoặc ghi đè bằng giá trị mới.

## 6. Phân biệt correlation ID với W3C Trace Context

Correlation ID liên kết công việc theo nghiệp vụ. W3C Trace Context (`traceparent` và tùy chọn `tracestate`) truyền ngữ cảnh distributed tracing để OpenTelemetry nối span giữa service.

Ví dụ header `traceparent` có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Không tự parse hoặc tạo traceparent bằng chuỗi thủ công trong ứng dụng nghiệp vụ. Dùng OpenTelemetry propagator hoặc instrumentation của framework để inject/extract context. Lưu ý:

- `correlation_id` được giữ trong business event và delivery.
- `traceparent`/`tracestate` được truyền trong header hoặc metadata của message để tiếp tục trace.
- `trace_id` và `span_id` được lấy từ tracing SDK, không tự sinh thay thế.
- Khi queue delay dài hoặc công việc được replay, có thể bắt đầu trace mới và dùng span link tới context gốc thay vì giữ một trace kéo dài vô hạn.
- Nếu trace context không còn hoặc không hợp lệ, vẫn có thể truy vết theo correlation ID.

Không đặt correlation ID tùy ý vào `traceparent`. Hai định dạng có mục đích và cấu trúc khác nhau.

## 7. Propagate trace context qua queue bằng OpenTelemetry

Với Java, OpenTelemetry `TextMapPropagator` có thể inject context hiện tại vào carrier trước khi publish message và extract context khi consumer nhận message. Correlation ID vẫn được truyền riêng trong message metadata.

Ví dụ producer:

```java
Map<String, String> headers = new HashMap<>();
headers.put("correlation-id", delivery.correlationId());
headers.put("event-id", delivery.eventId());
headers.put("delivery-id", delivery.deliveryId());

TextMapPropagator propagator = GlobalOpenTelemetry.getPropagators()
    .getTextMapPropagator();
propagator.inject(Context.current(), headers, Map::put);

broker.publish(delivery, headers);
```

Ví dụ consumer:

```java
Context extracted = GlobalOpenTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, Map::get);

try (Scope scope = extracted.makeCurrent()) {
    String correlationId = headers.get("correlation-id");
    deliveryWorker.process(delivery, correlationId);
}
```

`broker`, `headers` và `deliveryWorker` là abstraction nội bộ. Trong production, kiểm tra header tồn tại và hợp lệ, không cho message header tùy ý ghi đè tenant/workspace context đã được xác thực. Nếu không có trace context, tạo trace mới cho worker nhưng vẫn giữ correlation ID đã lưu.

Một số broker/client có instrumentation OpenTelemetry tự động inject/extract context. Nếu đã bật instrumentation, không inject hai lần bằng hai cơ chế khác nhau. Chọn một cách propagation nhất quán và kiểm tra trace thực tế trong backend observability.

## 8. Đưa correlation ID vào MDC cho structured logging

SLF4J MDC cho phép gắn các trường vào log của thread hiện tại. Khi worker nhận delivery, đặt correlation ID, event ID và delivery ID vào MDC trong phạm vi xử lý rồi xóa/khôi phục context sau khi xong.

Ví dụ:

```java
public void process(SlackDelivery delivery) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        MDC.put("correlation_id", delivery.correlationId());
        MDC.put("event_id", delivery.eventId());
        MDC.put("delivery_id", delivery.deliveryId());

        deliveryHandler.handle(delivery);
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
```

Phải khôi phục MDC trong `finally`. Thread pool tái sử dụng thread; nếu chỉ `put` mà không xóa, log của job tiếp theo có thể mang correlation ID của job trước. Không đặt toàn bộ payload hoặc token vào MDC.

## 9. Propagate MDC qua `ThreadPoolTaskExecutor`

`MDC` dựa trên thread-local context. Khi submit một task sang thread khác, context không tự động được sao chép trong mọi executor. Với Spring `ThreadPoolTaskExecutor`, có thể dùng `TaskDecorator` để copy MDC tại thời điểm submit và khôi phục context của worker sau khi chạy.

```java
@Bean
public ThreadPoolTaskExecutor notificationExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("slack-notify-");
    executor.setTaskDecorator(task -> {
        Map<String, String> submitted = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (submitted == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submitted);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    });
    executor.initialize();
    return executor;
}
```

Đây chỉ xử lý MDC trong cùng tiến trình. Nếu task được lưu vào database/broker rồi chạy sau khi ứng dụng restart, MDC cũ không còn; worker phải khôi phục context từ correlation ID đã persist trong delivery. Với Reactor/WebFlux, dùng Reactor Context và tích hợp tracing phù hợp thay vì dựa hoàn toàn vào thread-local MDC.

## 10. Tạo span cho từng lần gọi Slack

Mỗi thao tác có ý nghĩa nên có span riêng, ví dụ `slack.resolve_destination`, `slack.rate_limit.acquire` và `slack.chat.postMessage`. Một lần retry là một lần thực thi mới, vì vậy tạo span mới cho attempt đó. Correlation ID và delivery ID vẫn giữ nguyên.

Ví dụ tạo span thủ công quanh adapter:

```java
Tracer tracer = GlobalOpenTelemetry.getTracer("support-notification-slack");

public SlackSendResult postMessage(SlackDelivery delivery, String text) {
    Span span = tracer.spanBuilder("slack.chat.postMessage").startSpan();
    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("slack.method", "chat.postMessage");
        span.setAttribute("slack.transport", "web_api");
        span.setAttribute("notification.delivery_id", delivery.deliveryId());

        return methodsClientFor(delivery).chatPostMessage(request -> request
            .channel(delivery.channelId())
            .text(text)
        ).isOk()
            ? SlackSendResult.sent()
            : SlackSendResult.failed("SLACK_API_ERROR");
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
```

Ví dụ trên rút gọn phần response handling; adapter thực tế cần giữ error code, HTTP status và request ID khi có. Không ghi bot token, webhook URL, Authorization header hoặc raw message text thành span attribute. Nếu SDK/client đã có OpenTelemetry instrumentation, tránh tạo span trùng lặp cho cùng một HTTP request; có thể tạo span nghiệp vụ bao quanh span HTTP tự động.

## 11. Ghi nhận Slack request ID

Slack có thể trả request identifier trong HTTP response header, thường là `X-Slack-Req-Id`. Đây là ID do Slack cấp cho request cụ thể và hữu ích khi điều tra lỗi hoặc trao đổi với Slack support.

Lưu request ID cùng attempt record khi adapter có thể đọc response headers. Không nhầm nó với `correlation_id`, `event_id` hoặc timestamp message (`ts`). Một lần retry sẽ có request ID khác nếu Slack nhận một request mới.

Slack Java SDK có thể trừu tượng hóa HTTP response. Cách truy cập header phụ thuộc phiên bản SDK và HTTP transport. Nếu SDK không expose header qua response model, có thể cấu hình interceptor/transport hook được hỗ trợ để capture header; không sửa SDK nội bộ hoặc tự suy ra request ID từ response body. Nếu không lấy được header, ghi rõ trường request ID không có thay vì tạo giá trị giả.

Ví dụ attempt record:

```java
public record SlackCallAttempt(
    String attemptId,
    String correlationId,
    String eventId,
    String deliveryId,
    int attemptNumber,
    String method,
    Integer httpStatus,
    String slackRequestId,
    String slackErrorCode,
    Instant startedAt,
    Instant finishedAt
) {}
```

Attempt record không chứa token hoặc nội dung message. Lưu `slackRequestId` như metadata hỗ trợ điều tra; không dùng nó làm khóa idempotency.

## 12. Một luồng correlation xuyên suốt

Ví dụ event thanh toán được tiếp nhận:

```text
correlation_id = cor-91
event_id       = evt-4821
```

Sau fan-out:

```text
delivery_id = del-payments
delivery_id = del-support
```

Delivery `del-payments` gửi thành công lần đầu. Delivery `del-support` nhận 429 rồi retry:

| Trường | Attempt 1 | Attempt 2 |
|---|---|---|
| `correlation_id` | `cor-91` | `cor-91` |
| `event_id` | `evt-4821` | `evt-4821` |
| `delivery_id` | `del-support` | `del-support` |
| `attempt_id` | `att-support-1` | `att-support-2` |
| `trace_id` | `trace-A` | `trace-B` nếu retry bắt đầu trace mới |
| `slack_request_id` | `req-slack-1` nếu có | `req-slack-2` nếu có |
| Kết quả | HTTP 429 | `ok: true` |

Khi tra cứu `cor-91`, người vận hành thấy cả hai recipient. Khi tra `del-support`, thấy hai attempt và nguyên nhân retry. Khi cần hỏi Slack về attempt đầu, dùng request ID `req-slack-1` nếu header đã được capture.

## 13. Correlation ID trong log có cấu trúc

Log nên dùng field riêng thay vì ghép ID vào message text. Ví dụ JSON log:

```json
{
  "timestamp": "2026-12-13T10:15:02.145Z",
  "level": "INFO",
  "service": "support-notification-slack",
  "event": "slack_delivery_sent",
  "correlation_id": "cor-91",
  "event_id": "evt-4821",
  "delivery_id": "del-support",
  "attempt_id": "att-support-2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "workspace_key": "production",
  "recipient_key": "support-on-call",
  "slack_method": "chat.postMessage",
  "slack_request_id": "req-slack-2",
  "result": "SUCCESS"
}
```

Các giá trị trong ví dụ chỉ minh họa. Dùng field có kiểu nhất quán giữa service, worker và adapter. `correlation_id` cần xuất hiện ở log nhận event, tạo delivery, bắt đầu attempt, kết thúc attempt và xử lý retry/DLQ.

Không ghi access token, webhook URL, Signing Secret, App-Level Token, Authorization header hoặc raw payload. Message text có thể chứa dữ liệu cá nhân hoặc nội dung riêng tư; chỉ log payload hash, event type hoặc metadata đã được cho phép. Channel ID và user ID cũng cần tuân thủ chính sách dữ liệu của tổ chức.

## 14. Tìm toàn bộ luồng trong hệ thống log và trace

Một quy trình điều tra có thể bắt đầu từ alert hoặc `delivery_id`:

1. Tìm log theo `correlation_id` để lấy toàn bộ event và delivery.
2. Lọc theo `delivery_id` để xem lịch sử một recipient.
3. Lọc theo `attempt_id` để xác định lần gọi Slack cụ thể.
4. Mở `trace_id` để xem thời gian resolve recipient, rate limiter, HTTP request và retry scheduling.
5. Dùng `slack_request_id` khi cần đối chiếu với log/Slack support.
6. Kiểm tra trạng thái delivery trong database/outbox/DLQ để xác định kết quả bền vững.

Log và trace bổ sung cho nhau. Trace cho biết quan hệ và thời gian giữa các span; log chứa ngữ cảnh chi tiết của từng sự kiện; database lưu trạng thái nghiệp vụ cuối cùng. Không dựa riêng vào trace vì sampling có thể loại bỏ một số trace hoặc retention có thể ngắn hơn lịch sử delivery.

## 15. Correlation ID không phải metric label

Không đưa `correlation_id`, `event_id`, `delivery_id`, `attempt_id`, `slack_request_id`, user ID hoặc channel ID làm label của Prometheus metric. Mỗi event có thể tạo một giá trị mới; cardinality tăng không giới hạn làm tốn bộ nhớ, CPU và dung lượng time series.

Metric nên dùng label có số lượng giá trị hữu hạn:

- `slack_method`: `chat.postMessage`, `chat.update`, `conversations.history`.
- `transport`: `web_api`, `incoming_webhook`.
- `result`: `success`, `rate_limited`, `permanent_error`, `timeout`.
- `error_class`: nhóm lỗi đã chuẩn hóa.
- `priority`: `critical`, `high`, `normal`, `low`.
- `workspace_tier`: nhóm tier nội bộ nếu có.

Ví dụ metric:

```text
slack_delivery_attempts_total{transport="web_api",method="chat.postMessage",result="success"}
slack_delivery_duration_seconds{transport="web_api",method="chat.postMessage"}
slack_delivery_retries_total{reason="rate_limited"}
```

Khi cần truy vấn một event cụ thể, dùng log/trace backend hoặc delivery database thay vì metric label. Có thể tạo exemplar từ metric tới trace nếu telemetry stack hỗ trợ, nhưng không biến correlation ID thành label time series.

## 16. Correlation ID trong retry, DLQ và replay

Retry không tạo một luồng nghiệp vụ mới. Giữ nguyên correlation ID, event ID và delivery ID; tạo attempt ID mới cho mỗi lần thực thi. Khi chuyển DLQ, lưu các ID đó cùng error code, attempt count và thời gian. Khi replay, giữ liên kết correlation ID gốc để truy vết toàn bộ lịch sử, đồng thời tạo replay ID hoặc delivery attempt mới theo mô hình dữ liệu.

Nếu replay tạo một delivery mới vì recipient hoặc payload thay đổi, không ghi đè delivery cũ. Lưu `replay_of_delivery_id` hoặc quan hệ tương đương. Correlation ID có thể tiếp tục giữ nguyên nếu replay vẫn thuộc cùng business workflow; nếu là một yêu cầu nghiệp vụ hoàn toàn mới, tạo correlation ID mới và lưu reference tới luồng gốc.

Với DLQ, log nên có `correlation_id`, `delivery_id`, `attempt_id` cuối, `dead_letter_id` và error class. Không ghi toàn bộ payload hoặc secret. Người vận hành có thể tìm correlation ID để thấy event nguồn, lịch sử retry và hành động replay.

## 17. Tích hợp với Spring và Micrometer Tracing

Spring Boot có thể tích hợp Micrometer Tracing và OpenTelemetry bridge để tạo trace/span và đưa trace context vào log. Tùy phiên bản Spring Boot, dependency và cấu hình có thể khác. Hãy dùng một tracing bridge thống nhất, tránh cấu hình đồng thời nhiều tracer độc lập.

Một số nguyên tắc triển khai:

- Tạo correlation ID nghiệp vụ trong ingress service và lưu vào event.
- Dùng Micrometer/OpenTelemetry cho trace ID/span ID; không tự đặt các giá trị này.
- Truyền W3C trace context qua broker nếu instrumentation hỗ trợ.
- Đưa correlation ID vào MDC bằng filter/interceptor hoặc explicit scope.
- Dùng `TaskDecorator` cho executor trong cùng JVM nếu cần copy MDC.
- Với job bền vững, khôi phục correlation ID từ message/database, không trông chờ MDC cũ.
- Gắn span cho từng bước có ý nghĩa, nhất là Slack API call và retry.

Nếu dùng `@Async`, xác nhận executor thực tế có `TaskDecorator` và context propagation. Nếu dùng Reactor, dùng Reactor Context và instrumentation reactive. Nếu dùng broker, kiểm tra trace có tiếp tục qua consumer hay không bằng một test end-to-end; không giả định mọi client tự động propagate.

## 18. Bảo mật và quyền riêng tư của ID

Correlation ID thường không phải secret, nhưng vẫn có thể trở thành dữ liệu liên kết các hành động hoặc khách hàng. Cần áp dụng các nguyên tắc:

- Dùng ID ngẫu nhiên, không nhúng email, tên khách hàng, channel name hoặc nội dung nghiệp vụ.
- Không dùng correlation ID để cấp quyền truy cập record hoặc cho phép người dùng xem log.
- Kiểm tra tenant authorization trước khi trả kết quả truy vấn theo correlation ID.
- Không cho caller tùy ý chọn ID để truy cập luồng của tenant khác.
- Đặt retention cho log, trace và attempt history theo chính sách.
- Hạn chế correlation ID xuất hiện trong URL công khai hoặc message Slack nếu không cần.
- Không log secret cùng correlation ID; ID không làm cho payload nhạy cảm trở nên an toàn.

Nếu correlation ID được truyền từ upstream, có thể giữ một `external_correlation_id` riêng sau khi validate, đồng thời tạo ID nội bộ cho ranh giới tin cậy. Điều này giúp tránh xung đột hoặc giả mạo ID từ caller bên ngoài.

## 19. Kiểm thử correlation xuyên suốt

Kiểm thử không chỉ xác nhận ID xuất hiện trong một log đơn lẻ; cần xác nhận nó sống qua fan-out, queue, retry và adapter.

**Ingress test:**

- Event không có correlation ID được gán ID mới.
- Event từ upstream có ID hợp lệ được giữ theo policy.
- ID quá dài hoặc chứa ký tự điều khiển bị từ chối/chuẩn hóa.
- Event và outbox lưu cùng correlation ID trong một transaction.

**Fan-out test:**

- Một event tạo nhiều delivery có cùng correlation ID và event ID.
- Mỗi delivery có delivery ID riêng.
- Workspace/recipient context không bị lẫn giữa các delivery.

**Async propagation test:**

- Queue message chứa correlation ID và trace context.
- Consumer khôi phục đúng correlation ID sau restart.
- MDC được khôi phục/xóa sau task để không rò context sang task kế tiếp.
- Trace context được extract và tạo span con/link phù hợp.

**Retry/Slack adapter test:**

- Mỗi attempt có attempt ID mới nhưng correlation/delivery ID giữ nguyên.
- HTTP 429 ghi error class và `Retry-After` cùng correlation ID.
- Response header Slack request ID được lưu nếu adapter capture được.
- Timeout tạo trạng thái `UNKNOWN` và vẫn truy vấn được theo correlation ID.
- Token, webhook URL và raw payload không xuất hiện trong log.

**Observability test:**

- Có thể tìm toàn bộ event/delivery/attempt bằng một correlation ID.
- Metric không dùng ID có cardinality cao làm label.
- Trace/log chứa các trường thống nhất và có thể nối với nhau.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Một event fan-out tới ba channel | Một correlation ID, ba delivery ID |
| Delivery retry hai lần | Một delivery ID, ba attempt ID riêng nếu có ba lần chạy |
| Worker restart rồi xử lý tiếp | Correlation ID được khôi phục từ durable message |
| Slack trả 429 | Log retry có cùng correlation ID và delivery ID |
| Slack response có request ID | Request ID được lưu ở đúng attempt |
| Hai task dùng chung thread pool | MDC của task này không rò sang task kia |
| Correlation ID không hợp lệ từ client | Không được dùng trực tiếp làm khóa truy cập |
| Metric phát sinh nhiều event | Cardinality vẫn được kiểm soát |

## 20. Ví dụ tổng hợp: truy vết một cảnh báo thanh toán

Hệ thống thanh toán phát sinh `PaymentFailed` cho giao dịch `PAY-4821`. Ingress tạo `correlation_id=cor-91`, `event_id=evt-4821`, lưu event và outbox trong cùng transaction. Publisher chuyển job sang broker kèm correlation ID và W3C trace context.

Worker đọc job, extract trace context và fan-out thành delivery `del-payments` và `del-support`. Cả hai delivery giữ `cor-91` và `evt-4821`. Worker payments gọi `chat.postMessage` thành công. Worker support gọi Slack, nhận HTTP 429, ghi attempt `att-support-1` cùng request ID Slack nếu có, rồi lên lịch retry.

Khi retry chạy, worker tạo span mới và `attempt_id=att-support-2`, nhưng vẫn giữ `correlation_id=cor-91` và `delivery_id=del-support`. Slack trả `ok: true`; delivery support được đánh dấu `SENT`. Delivery record giữ lịch sử hai attempt, còn log có thể tìm chung bằng `cor-91`.

Nếu người vận hành cần điều tra, họ tìm correlation ID để thấy event nguồn và hai recipient. Họ mở trace để xem thời gian xử lý, lọc delivery ID để xem lịch sử retry và dùng Slack request ID của attempt đầu nếu cần đối chiếu với Slack. Không cần tìm bằng nội dung message hoặc đưa ID vào metric label.

Correlation ID có giá trị khi được tạo một lần, lưu bền vững và truyền qua mọi ranh giới bất đồng bộ. Kết hợp nó với event ID, delivery ID, attempt ID, trace/span ID và Slack request ID giúp ứng dụng Java/Spring truy vết được cả luồng nghiệp vụ lẫn từng request cụ thể, kể cả khi fan-out nhiều channel, retry, worker restart hoặc replay từ DLQ.
