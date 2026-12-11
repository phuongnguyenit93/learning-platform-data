# Đánh giá chi phí quan sát, chẩn đoán và vận hành sau khi tách rời

## Mục tiêu bài học

Tách các thành phần giúp mỗi phần thay đổi và triển khai độc lập hơn, nhưng ranh giới mới cũng làm tăng số điểm cần quan sát. Một lời gọi trước đây đi qua vài method trong cùng tiến trình có thể trở thành lời gọi HTTP, message hoặc event giữa nhiều module. Khi lỗi xảy ra, nhóm cần biết yêu cầu đã đi qua những thành phần nào, thành phần nào chịu trách nhiệm, dữ liệu nào được truyền và nơi nào làm chậm hoặc thất bại.

Loose Coupling vì vậy có một chi phí vận hành cần được đánh giá. Khi tăng số adapter, service, queue hoặc process, hệ thống thường cần logging có cấu trúc, metrics, distributed tracing, correlation ID, health check, cảnh báo, runbook và quy trình triển khai/rollback rõ hơn. Nếu không đầu tư tương xứng, việc tách rời có thể làm lỗi khó tái hiện và chẩn đoán hơn, dù dependency trong source code đã giảm.

Bài học này tập trung vào việc đánh giá chi phí quan sát, chẩn đoán và vận hành sau khi tách rời các thành phần trong thiết kế phần mềm. Sau bài học, bạn có thể:

- Nhận diện chi phí vận hành phát sinh khi một luồng cộng tác đi qua nhiều ranh giới.
- Chọn logging, metrics, tracing và correlation phù hợp với loại câu hỏi cần trả lời.
- Truyền context qua HTTP, message và asynchronous workflow mà không làm lộ implementation vào domain.
- Thiết kế lỗi, timeout, retry, idempotency và dead-letter handling để có thể chẩn đoán.
- Đánh giá health check, SLI/SLO, dashboard, alert và runbook.
- So sánh lợi ích thay đổi độc lập với chi phí hạ tầng, quan sát và trực vận hành.
- Quyết định khi nào giữ modular monolith, khi nào tách process/service và khi nào cần gộp lại.

## 1. Tách rời làm thay đổi điều gì trong vận hành?

Khi các thành phần còn nằm trong cùng một tiến trình, một use case có thể gọi trực tiếp các collaborator. Stack trace thường thể hiện đường gọi, debugger có thể theo dõi state trong cùng process và lỗi thường xuất hiện trong cùng một log context.

Sau khi tách thành adapter, worker, service hoặc process độc lập, đường đi của một yêu cầu có thể trải qua nhiều ranh giới:

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> O[Order Service]
    O --> Q[Message Broker]
    Q --> P[Payment Worker]
    P --> V[Payment Provider]
    Q --> N[Notification Worker]
    N --> E[Email Provider]
```

Mỗi ranh giới có thể có network latency, timeout, queue delay, serialization, authentication, retry và lỗi riêng. Một yêu cầu có thể hoàn thành một phần: order đã lưu nhưng payment chưa được xác nhận; payment thành công nhưng notification chưa gửi; message được xử lý nhưng acknowledgement bị mất.

### 1.1. Những chi phí thường tăng

| Chi phí | Vì sao tăng sau khi tách rời? | Câu hỏi vận hành cần trả lời |
|---|---|---|
| Quan sát | Một luồng đi qua nhiều process và hạ tầng | Yêu cầu đang ở đâu và đã đi qua thành phần nào? |
| Chẩn đoán | Stack trace không còn bao phủ toàn bộ luồng | Lỗi đầu tiên xảy ra ở đâu, lỗi sau là hệ quả hay nguyên nhân? |
| Context propagation | Log và trace phải nối qua HTTP/message | Các bản ghi có thuộc cùng một yêu cầu không? |
| Hạ tầng | Có thêm broker, network endpoint, secrets và deployment unit | Thành phần nào đang thiếu tài nguyên hoặc không khả dụng? |
| Reliability | Có timeout, retry, duplicate delivery và partial failure | Hành động có thể lặp an toàn không? |
| Release | Nhiều thành phần có version và lịch triển khai riêng | Có thể rollback một phía mà không phá contract không? |
| Ownership | Nhiều nhóm có thể sở hữu các đoạn luồng khác nhau | Ai nhận cảnh báo và chịu trách nhiệm khôi phục? |
| Bảo mật | Dữ liệu và identity đi qua nhiều boundary | Log/trace có vô tình chứa secret hoặc dữ liệu nhạy cảm không? |

Chi phí không chỉ là hóa đơn cho công cụ monitoring. Nó còn gồm thời gian thiết kế instrumentation, dung lượng lưu trữ, kỹ năng trực vận hành, thời gian điều tra incident và công sức duy trì contract giữa các thành phần.

### 1.2. Không phải mọi kiểu tách đều có chi phí như nhau

Tách interface hoặc package trong một modular monolith thường không tạo thêm network hop. Tách module thành process riêng tạo thêm network, deployment, observability và failure boundary. Tách một use case thành nhiều event consumer còn thêm eventual consistency, retry, duplicate handling và vận hành broker.

Vì vậy, khi nói “tách rời”, cần xác định đang tách ở mức nào:

- **Code boundary:** package, class, interface hoặc module trong cùng process.
- **Deployment boundary:** module có thể build/release/deploy riêng nhưng có thể cùng hạ tầng runtime.
- **Process boundary:** thành phần chạy ở process hoặc container khác.
- **Network boundary:** cộng tác qua HTTP/RPC hoặc protocol mạng.
- **Asynchronous boundary:** cộng tác qua queue, event stream hoặc job scheduler.

Chi phí quan sát và vận hành tăng mạnh nhất khi xuất hiện process, network hoặc asynchronous boundary. Không nên đánh đồng việc dùng interface với việc phải triển khai microservice.

## 2. Bắt đầu từ câu hỏi vận hành, không bắt đầu từ công cụ

Observability có giá trị khi nó giúp trả lời câu hỏi cụ thể về trạng thái bên trong hệ thống thông qua dữ liệu đầu ra. Trước khi thêm log, metric hoặc trace, hãy xác định nhóm trực vận hành cần biết điều gì.

### 2.1. Các nhóm câu hỏi quan trọng

- **Availability:** Thành phần có đang phục vụ yêu cầu không?
- **Latency:** Người dùng đang chờ bao lâu? Thời gian bị tiêu tốn ở hop nào?
- **Traffic:** Có bao nhiêu request, message hoặc job đang đi qua?
- **Errors:** Lỗi xảy ra ở tỷ lệ nào, với loại lỗi nào và ảnh hưởng đến luồng nào?
- **Saturation:** Thread pool, connection pool, queue hoặc CPU có gần hết khả năng không?
- **Correctness:** Có yêu cầu nào bị xử lý hai lần, mất trạng thái hoặc không đạt kết quả cuối không?
- **Ownership:** Ai cần nhận cảnh báo và có quyền khôi phục thành phần đó?
- **Change safety:** Một phiên bản mới có làm tăng lỗi hoặc latency so với phiên bản trước không?

### 2.2. Chọn tín hiệu theo câu hỏi

| Tín hiệu | Trả lời tốt nhất | Không nên dùng thay cho |
|---|---|---|
| Logs | Sự kiện cụ thể, lỗi, context và chi tiết xử lý | Metric tổng hợp hoặc timeline toàn luồng |
| Metrics | Xu hướng, tỷ lệ, phân vị, saturation và alert | Chi tiết của một request đơn lẻ |
| Traces | Đường đi và thời gian của một request qua nhiều hop | Lưu trữ mọi business event hoặc audit record |
| Profiles | CPU, memory allocation hoặc hotspot trong process | Theo dõi dependency giữa process |
| Health checks | Khả năng sống và sẵn sàng theo tiêu chí định nghĩa | Bằng chứng rằng mọi business workflow đều đúng |
| Audit events | Ai thực hiện hành động nghiệp vụ nào và khi nào | Debug log tùy tiện hoặc metric có cardinality cao |

Một hệ thống có thể cần nhiều tín hiệu bổ trợ. Ví dụ, metric cho biết tỷ lệ thanh toán lỗi tăng; trace chỉ ra payment adapter chờ provider lâu; log có cấu trúc ghi loại lỗi và mã phản hồi đã được làm sạch; audit record giữ kết quả nghiệp vụ cần đối soát.

## 3. Logging có cấu trúc qua các ranh giới

Log hữu ích khi có thể lọc, nhóm và liên kết bằng field ổn định. Log text tự do như “payment failed” có thể đọc được nhưng khó tổng hợp nếu mỗi service ghi theo cách khác nhau.

### 3.1. Dùng field có ý nghĩa

Một log record cho xử lý payment có thể gồm:

```json
{
  "timestamp": "2026-12-11T10:15:30.120Z",
  "level": "ERROR",
  "service.name": "payment-worker",
  "event.name": "payment.authorization.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "correlation_id": "order-flow-8f21",
  "order_id": "ord-1042",
  "provider": "primary",
  "error.type": "ProviderTimeout",
  "retry.attempt": 2
}
```

Các field này giúp tìm toàn bộ log liên quan đến một trace, một đơn hàng hoặc một loại lỗi. Giá trị ví dụ chỉ minh họa cấu trúc; production cần dùng ID thật được sinh an toàn và tuân theo chính sách dữ liệu.

### 3.2. Thống nhất tên và ý nghĩa field

Nếu order service ghi `requestId`, payment worker ghi `correlation`, notification ghi `flow`, việc tìm kiếm xuyên service sẽ khó hơn. Hãy định nghĩa một schema logging chung hoặc semantic convention trong tổ chức.

Các field thường hữu ích:

- `service.name`, `service.version`, `deployment.environment`;
- `trace_id`, `span_id`, `correlation_id`;
- `event.name`, `operation.name`, `outcome`;
- `error.type`, `error.code`;
- `tenant.id` hoặc business identifier đã được phê duyệt;
- `messaging.destination`, `messaging.operation`, `retry.attempt`.

Không nhất thiết ghi tất cả field ở mọi dòng. Giữ schema nhất quán và chỉ thêm dữ liệu có ích cho câu hỏi vận hành.

### 3.3. Ghi sự kiện tại ranh giới

Các điểm có ý nghĩa thường là:

- nhận request hoặc message;
- xác thực và phân quyền;
- bắt đầu/kết thúc use case;
- gọi external provider;
- publish event;
- acknowledge hoặc reject message;
- retry hoặc chuyển sang dead-letter queue;
- thay đổi trạng thái nghiệp vụ quan trọng.

Không cần log mọi method call. Log quá dày làm tăng chi phí lưu trữ, nhiễu khi điều tra và nguy cơ lộ dữ liệu.

### 3.4. Log lỗi một lần ở nơi có đủ context

Một exception có thể được ghi lại ở adapter, application service, message listener và global handler. Nếu mỗi lớp log cùng stack trace, một lỗi tạo ra nhiều bản ghi trùng lặp.

Hãy quyết định lớp nào chịu trách nhiệm ghi log cuối cùng, và các lớp thấp hơn chỉ bổ sung context hoặc trả lỗi có cấu trúc. Ở ranh giới xử lý message, nơi quyết định retry/acknowledgement thường có đủ thông tin để ghi kết quả cuối.

### 3.5. Không log secret hoặc dữ liệu nhạy cảm

Không ghi password, access token, authorization header, private key, session cookie hoặc payload chứa dữ liệu cá nhân không cần thiết. Với dữ liệu nghiệp vụ, chỉ log identifier hoặc projection đã được phê duyệt.

Việc tách service làm dữ liệu xuất hiện ở nhiều log sink hơn. Cần xác định retention, access control, masking, redaction và quy trình xóa dữ liệu theo chính sách của hệ thống.

## 4. Metrics: đo hành vi của từng thành phần và toàn luồng

Metrics là chuỗi số liệu có timestamp và label, thích hợp để quan sát xu hướng và cảnh báo. Khi tách rời, mỗi service nên có một tập metric cơ bản và một số metric phản ánh workflow đầu-cuối.

### 4.1. RED và USE

Hai cách tiếp cận thường dùng:

- **RED:** Rate, Errors, Duration cho service xử lý request.
- **USE:** Utilization, Saturation, Errors cho resource/hạ tầng.

Ví dụ cho payment worker:

| Metric | Ý nghĩa |
|---|---|
| `payment_requests_total` | Tổng số yêu cầu payment đã nhận, phân theo kết quả/loại provider |
| `payment_request_duration_seconds` | Thời gian xử lý payment |
| `payment_failures_total` | Số lần xử lý thất bại theo nhóm lỗi |
| `queue_consumer_lag` | Độ trễ xử lý message so với tốc độ phát sinh |
| `worker_active_tasks` | Số task đang chạy |
| `worker_pool_saturation` | Mức sử dụng pool hoặc giới hạn đồng thời |

### 4.2. Đo phân vị latency

Trung bình có thể che giấu một nhóm request rất chậm. Hãy theo dõi p50, p90, p95 hoặc p99 tùy yêu cầu dịch vụ và số lượng request.

Ví dụ, p50 là 120 ms nhưng p99 là 8 giây có thể cho thấy phần lớn request nhanh trong khi một số request bị chậm do retry, provider hoặc queue backlog.

### 4.3. Đo cả kết quả nghiệp vụ

HTTP 200 không đảm bảo workflow hoàn tất. Với luồng bất đồng bộ, có thể cần đo:

- số đơn hàng đã nhận;
- số payment đã được xác nhận;
- số workflow đang chờ quá thời hạn;
- số message dead-letter;
- thời gian từ `OrderPlaced` đến `PaymentConfirmed`;
- số workflow bị hủy hoặc cần can thiệp thủ công.

Metric nghiệp vụ nên được định nghĩa cùng owner và semantics. Không dùng một metric kỹ thuật như số message acknowledged để đại diện cho số đơn hàng đã thanh toán thành công.

### 4.4. Tránh cardinality bùng nổ

Không đưa `order_id`, `user_id`, `trace_id`, email hoặc URL đầy đủ vào label của metric. Mỗi giá trị riêng tạo thêm time series, làm tăng chi phí lưu trữ và có thể khiến hệ thống metrics quá tải.

Identifier chi tiết phù hợp với log/trace có kiểm soát. Metrics nên dùng label có tập giá trị giới hạn như `provider`, `result`, `region` hoặc `operation`.

## 5. Distributed tracing: nối một luồng qua nhiều process

Trace biểu diễn một đơn vị công việc xuyên qua nhiều service hoặc component. Mỗi span ghi một hoạt động và quan hệ cha-con, giúp thấy thời gian, lỗi và đường đi.

### 5.1. Ví dụ một trace

```mermaid
flowchart TD
    A[HTTP POST /orders] --> B[OrderService.create]
    B --> C[Publish OrderPlaced]
    C --> D[PaymentWorker.consume]
    D --> E[PaymentProvider.authorize]
    D --> F[Publish PaymentAuthorized]
    F --> G[NotificationWorker.consume]
    G --> H[EmailProvider.send]
```

Trace giúp nhận ra thời gian nằm ở bước nào, ví dụ `PaymentProvider.authorize` chiếm phần lớn latency hoặc `NotificationWorker` chỉ nhận message sau một khoảng queue delay.

### 5.2. Trace context cần được truyền qua boundary

Với HTTP, tracing instrumentation thường truyền trace context qua header chuẩn như W3C Trace Context (`traceparent`, và có thể `tracestate`). Với message broker, producer cần ghi context vào message header/metadata và consumer cần tiếp tục trace từ context đó.

```text
HTTP request
  traceparent: 00-<trace-id>-<parent-span-id>-01

Message metadata
  traceparent: 00-<trace-id>-<producer-span-id>-01
```

Không tự phát minh một định dạng trace riêng nếu nền tảng đã hỗ trợ chuẩn tương thích. Nếu trace context bị mất khi publish/consume, trace sẽ bị chia thành các phần không liên kết.

### 5.3. Trace không thay thế correlation ID nghiệp vụ

Trace ID phục vụ quan sát một execution path và có thể thay đổi khi một workflow kéo dài hoặc được tiếp tục bởi job mới. Correlation ID nghiệp vụ như `order_id` hoặc `workflow_id` giúp tìm các hành động thuộc cùng một thực thể nghiệp vụ qua thời gian.

Hai loại ID có mục đích khác nhau:

- Trace ID: nối các span của một lần thực thi.
- Correlation/workflow ID: nối các hoạt động nghiệp vụ có liên quan qua nhiều lần thực thi.

Đừng dùng một ID duy nhất thay thế tất cả. Chọn identifier ổn định, không nhạy cảm và có giới hạn truy cập.

### 5.4. Không để trace trở thành business database

Trace có sampling và retention theo chính sách observability. Nó không đảm bảo mọi giao dịch đều được lưu. Các sự kiện cần audit, đối soát hoặc chứng minh trạng thái nghiệp vụ phải được lưu bằng cơ chế business/audit phù hợp.

## 6. Truyền context qua HTTP, event và queue

Tách rời làm context propagation trở thành một phần của hợp đồng cộng tác. Context có thể gồm trace context, correlation ID, tenant context, locale hoặc deadline. Chỉ truyền những gì consumer thực sự cần.

### 6.1. HTTP boundary

Một client có thể truyền trace context tự động qua instrumentation. Các header nghiệp vụ như idempotency key hoặc correlation ID cần có contract riêng và được validate.

Không chuyển toàn bộ HTTP request header vào service downstream. Một số header chứa credentials, cookie hoặc dữ liệu không liên quan. Hãy allowlist và chuyển đổi context ở adapter.

### 6.2. Message boundary

Message envelope có thể chứa:

```json
{
  "messageId": "msg-701",
  "messageType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-12-11T10:15:30Z",
  "correlationId": "order-flow-8f21",
  "causationId": "cmd-118",
  "traceparent": "00-<trace-id>-<span-id>-01",
  "payload": {
    "orderId": "ord-1042"
  }
}
```

Envelope tách metadata vận hành và quan hệ nhân quả khỏi payload nghiệp vụ. Không nên nhồi mọi field tracing vào domain event nếu chúng không thuộc semantics nghiệp vụ; adapter có thể map metadata vào broker headers.

### 6.3. Context propagation trong code

Ví dụ minh họa một abstraction cho context:

```java
public record ProcessingContext(
    String correlationId,
    Instant deadline,
    TraceContext traceContext
) {}

public interface PaymentPort {
    PaymentResult authorize(PaymentCommand command, ProcessingContext context);
}
```

Context được truyền tường minh qua boundary khi consumer cần nó. Tránh dùng `ThreadLocal` hoặc static global context như cách duy nhất để truyền dữ liệu qua asynchronous executor, vì context có thể không được truyền hoặc bị rò giữa các task nếu không được quản lý đúng.

Trong ứng dụng dùng framework tracing, ưu tiên context propagation được hỗ trợ bởi instrumentation và executor/broker integration. Nếu tự truyền, cần kiểm tra cả thread switch, async callback và message consumer.

## 7. Chẩn đoán lỗi khi có partial failure

Trong một process, một exception thường làm stack unwinding đưa lỗi về caller. Qua network hoặc queue, mỗi bên có thể đã commit một phần công việc trước khi bên kia thất bại.

Ví dụ:

1. Order service lưu đơn hàng.
2. Message `OrderPlaced` được publish.
3. Payment worker gọi provider và payment thành công.
4. Worker chết trước khi ghi acknowledgement.
5. Broker gửi lại message.
6. Payment worker nhận lại cùng message.

Nếu không có idempotency, hệ thống có thể tính phí hai lần. Log riêng lẻ có thể cho thấy hai lần xử lý hợp lệ; cần correlation ID, message ID và idempotency record để hiểu đó là một workflow bị giao lại.

### 7.1. Phân biệt lỗi gốc và lỗi hệ quả

Một database outage có thể gây timeout ở repository, retry ở service, queue backlog ở worker và timeout ở API gateway. Nhiều cảnh báo xuất hiện nhưng nguyên nhân gốc chỉ là một dependency.

Hãy điều tra theo thứ tự:

1. Xác định thời điểm và phạm vi bắt đầu lỗi.
2. Tìm service/operation đầu tiên có lỗi thực chất trong trace/log.
3. So sánh dependency health, latency và saturation cùng thời điểm.
4. Xác định các lỗi sau là retry, timeout lan truyền hay hậu quả của backlog.
5. Kiểm tra có dữ liệu hoặc side effect nào đã commit trước khi lỗi xảy ra không.

### 7.2. Lỗi cần được phân loại

Phân biệt lỗi tạm thời, lỗi vĩnh viễn, lỗi đầu vào, lỗi xác thực, lỗi business rejection và lỗi hệ thống. Không retry mọi exception.

| Nhóm lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Transient | Network reset, provider tạm unavailable | Retry có giới hạn và backoff nếu thao tác an toàn |
| Permanent | Schema không hợp lệ, thiếu trường bắt buộc | Reject/quarantine và điều tra producer |
| Business rejection | Thẻ bị từ chối, hạn mức không đủ | Trả kết quả nghiệp vụ, không retry mù quáng |
| Authorization | Token hết hạn hoặc quyền bị từ chối | Refresh/reauth theo contract hoặc fail rõ |
| Configuration | Endpoint sai, secret thiếu | Alert vận hành, tránh retry liên tục |
| Capacity | Pool đầy, queue backlog | Điều chỉnh tải/tài nguyên và kiểm tra downstream |

### 7.3. Timeout, retry và backoff

Mỗi network call nên có timeout hữu hạn. Retry cần có giới hạn, exponential backoff và jitter khi phù hợp. Nếu tất cả worker retry cùng lúc, hệ thống downstream có thể bị quá tải nặng hơn.

Không retry khi:

- lỗi là business rejection;
- request không hợp lệ;
- thao tác không idempotent và không có cơ chế chống trùng;
- deadline của workflow đã hết;
- lỗi cấu hình sẽ không tự biến mất.

### 7.4. Idempotency và deduplication

Một thao tác có thể được gửi lại do timeout hoặc mất acknowledgement. Idempotency key ổn định cho cùng một intent giúp provider/consumer nhận ra lần lặp. Với message, có thể dùng message ID hoặc business operation ID để ghi nhận đã xử lý.

Việc ghi nhận idempotency và side effect cần có transaction/consistency strategy phù hợp. Nếu đánh dấu đã xử lý trước khi side effect commit, một crash có thể làm mất công việc; nếu đánh dấu sau commit mà không có bảo vệ, message redelivery có thể lặp side effect.

### 7.5. Dead-letter queue và poison message

Message lỗi lặp lại nhiều lần có thể được chuyển sang dead-letter queue (DLQ). Cần metric, alert và runbook để xử lý DLQ. Một DLQ không tự giải quyết lỗi; nó chỉ giữ lại message để điều tra và quyết định replay, sửa dữ liệu hoặc bỏ theo chính sách.

## 8. Health check: sống, sẵn sàng và phụ thuộc

Health endpoint hỗ trợ orchestrator và vận hành, nhưng cần phân biệt:

- **Liveness:** process còn sống và không bị treo đến mức cần restart.
- **Readiness:** instance có thể nhận traffic mới theo điều kiện phục vụ đã định nghĩa.
- **Dependency health:** trạng thái của database, broker hoặc provider bên ngoài.

### 8.1. Không biến mọi dependency outage thành liveness failure

Nếu database tạm unavailable, liveness check không nên luôn báo process chết và khiến orchestrator restart liên tục. Điều này có thể tạo restart storm trong khi restart không khắc phục được dependency.

Readiness có thể báo instance không nhận thêm traffic nếu use case không thể phục vụ khi database down. Nhưng cần xem xét từng loại endpoint: health check không nên làm toàn bộ service mất readiness chỉ vì một dependency tùy chọn đang lỗi.

### 8.2. Readiness theo khả năng phục vụ thực tế

Nếu một service có endpoint đọc cache và endpoint ghi database, một dependency outage có thể ảnh hưởng khác nhau. Health check đơn giản chỉ báo một trạng thái có thể không phản ánh đầy đủ. Có thể tách dependency status trong diagnostics endpoint nội bộ, còn readiness vẫn dựa trên khả năng nhận traffic theo chính sách.

### 8.3. Không công khai thông tin nội bộ

Endpoint health công khai không nên tiết lộ hostname, connection string, secret, stack trace hoặc cấu trúc mạng. Diagnostics chi tiết cần xác thực và giới hạn quyền truy cập.

## 9. SLI, SLO và alerting

Khi một luồng được tách thành nhiều service, mỗi nhóm có thể tối ưu metric riêng nhưng người dùng quan tâm kết quả đầu-cuối. Cần kết hợp SLI/SLO của thành phần với SLI/SLO của workflow.

### 9.1. SLI và SLO

- **SLI (Service Level Indicator):** phép đo chất lượng dịch vụ, ví dụ tỷ lệ request thành công hoặc p95 latency.
- **SLO (Service Level Objective):** mục tiêu chất lượng trong một cửa sổ thời gian, ví dụ 99,9% request hợp lệ hoàn tất trong giới hạn đã thống nhất.
- **Error budget:** phần lỗi/không khả dụng được chấp nhận theo SLO trong cửa sổ đó.

SLO cần dựa trên nhu cầu người dùng và khả năng đo được, không phải chỉ dựa vào số liệu mà công cụ dễ thu thập.

### 9.2. SLO đầu-cuối cho workflow bất đồng bộ

Với luồng order-payment, có thể đo:

- tỷ lệ đơn hàng được xử lý payment trong thời gian mục tiêu;
- tỷ lệ workflow rơi vào trạng thái cần can thiệp;
- thời gian p95 từ order accepted đến payment outcome;
- số workflow pending quá ngưỡng.

HTTP response của order service có thể nhanh nhưng payment workflow vẫn bị treo trong queue. Vì vậy, metric tại gateway không đủ để đại diện cho SLO đầu-cuối.

### 9.3. Alert dựa trên triệu chứng và tác động

Alert hữu ích khi nó yêu cầu một hành động cụ thể. Ví dụ:

- tỷ lệ payment thất bại vượt ngưỡng trong cửa sổ đủ dài;
- queue lag tăng và số workflow quá hạn tăng;
- error budget burn rate cao;
- DLQ có message mới hoặc tăng bất thường;
- connection pool gần cạn và latency tăng.

Tránh alert cho mọi lỗi đơn lẻ hoặc mọi lần retry. Quá nhiều alert làm giảm khả năng phản ứng và gây alert fatigue.

### 9.4. Một alert cần có owner

Mỗi alert cần xác định team/service owner, mức độ nghiêm trọng, dashboard liên quan và bước đầu tiên trong runbook. Alert không có owner hoặc không dẫn đến hành động thường chỉ tạo tiếng ồn.

## 10. Dashboard và runbook cho luồng phân tán

Dashboard tốt hỗ trợ nhận biết phạm vi và xu hướng. Runbook hỗ trợ người trực thực hiện bước điều tra/khôi phục có kiểm soát.

### 10.1. Dashboard service

Mỗi service nên có tối thiểu:

- traffic/rate;
- error rate theo nhóm lỗi;
- latency p50/p95/p99;
- saturation của thread/connection pool;
- dependency latency và failure;
- version/deployment marker;
- queue depth/consumer lag nếu có xử lý message.

### 10.2. Dashboard workflow

Dashboard đầu-cuối có thể hiển thị:

- số workflow đang ở từng trạng thái;
- thời gian chờ giữa các bước;
- số retry và DLQ;
- tỷ lệ hoàn thành/thất bại;
- số workflow cần manual intervention;
- link truy vấn log/trace theo correlation ID.

### 10.3. Runbook nên cụ thể

Một runbook cho payment worker có thể trả lời:

1. Alert nào kích hoạt và tác động người dùng là gì?
2. Dashboard và query nào cần mở?
3. Làm sao tìm trace theo `order_id` hoặc correlation ID?
4. Làm sao xác định provider, broker hay worker là nguyên nhân?
5. Khi nào nên pause consumer, scale worker hoặc chuyển provider?
6. Có thể replay message không và điều kiện idempotency là gì?
7. Ai phê duyệt thao tác có side effect hoặc ảnh hưởng dữ liệu?
8. Điều kiện nào xác nhận hệ thống đã hồi phục?

Runbook cần được kiểm tra định kỳ. Hướng dẫn chưa từng được diễn tập có thể không còn đúng khi topology hoặc công cụ thay đổi.

## 11. Chi phí hạ tầng và dữ liệu observability

Chi phí quan sát có nhiều thành phần:

- ingest và lưu trữ log;
- metrics time series và cardinality;
- trace volume, sampling và retention;
- network egress giữa service hoặc đến telemetry backend;
- agent/collector và tài nguyên chạy chúng;
- license hoặc chi phí dịch vụ managed;
- công sức instrumentation, dashboard, alert và bảo trì;
- thời gian trực, incident response và đào tạo.

### 11.1. Sampling cho trace

Giữ mọi trace có thể tốn kém ở hệ thống có traffic lớn. Sampling giúp giảm volume, nhưng cần bảo đảm các trace lỗi/chậm quan trọng vẫn có cơ hội được giữ.

Có thể dùng head-based sampling để quyết định sớm theo tỷ lệ hoặc tail-based sampling để giữ trace dựa trên kết quả sau khi thu thập. Tail-based sampling cần thêm collector/buffering và có chi phí vận hành riêng.

Không dùng sampling để thay thế audit record. Các giao dịch cần bằng chứng đầy đủ phải được ghi bằng hệ thống lưu trữ phù hợp.

### 11.2. Retention theo mục đích

Không phải mọi telemetry cần lưu cùng thời gian. Log debug có thể có retention ngắn; metric tổng hợp có thể giữ lâu hơn để xem xu hướng; audit record có retention theo yêu cầu pháp lý/nghiệp vụ. Chính sách cần cân bằng chi phí, điều tra incident, quyền riêng tư và compliance.

### 11.3. Chi phí cardinality và payload

Metric label có cardinality cao làm tăng số time series. Log payload quá lớn làm tăng ingest/storage và khiến truy vấn chậm. Trace chứa quá nhiều attribute có thể làm backend tốn tài nguyên.

Chỉ ghi dữ liệu cần cho câu hỏi quan sát. Đưa payload lớn vào object storage hoặc audit store phù hợp nếu có nhu cầu, không nhét toàn bộ payload vào span/log.

### 11.4. Chi phí công cụ không phải toàn bộ chi phí

Một nền tảng observability đắt tiền không tự tạo ra khả năng chẩn đoán nếu service không truyền trace context, field không nhất quán hoặc không có owner. Ngược lại, một bộ tín hiệu nhỏ nhưng có mục tiêu rõ có thể đem lại hiệu quả tốt hơn một hệ thống thu thập mọi thứ.

## 12. Đánh giá lợi ích và chi phí khi tách rời

Quyết định tách nên so sánh lợi ích về thay đổi, ownership, triển khai và khả năng thay thế với chi phí mới về vận hành.

| Tiêu chí | Lợi ích có thể có | Chi phí/rủi ro phát sinh |
|---|---|---|
| Thay implementation | Adapter/provider có thể đổi độc lập | Cần theo dõi contract và compatibility |
| Release độc lập | Một thành phần có thể deploy riêng | Version skew và phối hợp rollout |
| Scale riêng | Tăng tài nguyên cho bottleneck cụ thể | Hạ tầng, capacity planning và network |
| Cô lập lỗi | Failure boundary rõ hơn | Timeout, retry, circuit breaker và partial failure |
| Ownership | Nhóm sở hữu capability rõ | On-call, escalation và phối hợp liên nhóm |
| Testability | Consumer test với fake/contract | Cần integration, contract và environment test |
| Observability | Có thể đo từng hop | Trace propagation, storage và dashboard |
| Bảo mật | Boundary có thể áp dụng policy riêng | Identity, secret, network policy và audit ở nhiều nơi |

### 12.1. Tính tổng chi phí sở hữu

Đừng chỉ so sánh chi phí server trước và sau. Tổng chi phí sở hữu có thể gồm:

\[
TCO = C_{build} + C_{runtime} + C_{observability} + C_{operations} + C_{change}
\]

Trong đó:

- `C_build`: thời gian phát triển, migration và automation;
- `C_runtime`: compute, storage, network, broker và managed service;
- `C_observability`: ingest, retention, query và telemetry pipeline;
- `C_operations`: on-call, incident, runbook, security và maintenance;
- `C_change`: effort phối hợp, versioning, compatibility và release.

Đây là khung suy nghĩ, không phải công thức kế toán cố định. Các thành phần có thể chồng lấn và cần được ước lượng theo dữ liệu thực tế của tổ chức.

### 12.2. So sánh theo lợi ích biên

Hãy hỏi: việc tách thêm một boundary có đem lại lợi ích mới đủ lớn so với chi phí vận hành bổ sung không? Nếu một module hiếm khi thay đổi độc lập, không cần scale riêng và không có ownership riêng, việc đưa nó sang process khác có thể không đáng.

Ngược lại, nếu một capability có nhu cầu scale khác biệt, có team owner riêng và cần release độc lập thường xuyên, boundary riêng có thể đem lại lợi ích đủ lớn để biện minh cho chi phí telemetry và on-call.

## 13. Modular monolith, distributed service và mức tách phù hợp

Loose Coupling không đồng nghĩa phải chia mọi module thành service. Một modular monolith có thể giữ các module tách biệt ở compile-time, enforce dependency direction và dùng interface nội bộ, trong khi vẫn hưởng lợi từ một process và một deployment unit.

### 13.1. Modular monolith

Ưu điểm vận hành:

- ít network hop và ít failure mode phân tán;
- tracing có thể theo stack/process dễ hơn;
- triển khai và rollback đơn giản hơn;
- ít hạ tầng telemetry và broker hơn;
- transaction boundary có thể đơn giản hơn nếu cùng database/process.

Chi phí còn lại:

- cần enforce module boundary trong source/build;
- scale và release thường gắn với toàn ứng dụng;
- lỗi resource hoặc process có thể ảnh hưởng nhiều module;
- ownership và thay đổi module vẫn cần governance.

### 13.2. Distributed services

Ưu điểm có thể có:

- deployment, scaling và ownership độc lập;
- failure boundary và resource isolation rõ;
- có thể chọn công nghệ hoặc runtime khác theo nhu cầu.

Chi phí bổ sung:

- network, timeout, retry và partial failure;
- tracing/log correlation xuyên process;
- contract/versioning và rollout compatibility;
- nhiều pipeline, secrets, alert, dashboard và runbook;
- khó kiểm thử end-to-end và tái hiện lỗi môi trường.

### 13.3. Chọn boundary theo nhu cầu thật

Tách process khi có lý do rõ như ownership, scaling, isolation, security hoặc release autonomy. Nếu chỉ cần thay implementation, hãy bắt đầu bằng interface/port, adapter và composition root trong cùng process.

## 14. Thiết kế hợp đồng để vận hành được

Hợp đồng giữa các thành phần cần mô tả cả hành vi bình thường và hành vi khi lỗi. Một interface chỉ có method signature có thể chưa đủ để người vận hành hiểu timeout, retry, consistency và side effect.

### 14.1. Hợp đồng cần nêu rõ

- timeout và deadline;
- nhóm lỗi có thể retry và không thể retry;
- idempotency key hoặc duplicate semantics;
- consistency và trạng thái trung gian;
- ordering nếu message có thứ tự;
- correlation/trace context cần truyền;
- metric/log event được phát ra;
- owner và cách xử lý khi dependency unavailable.

### 14.2. Trạng thái trung gian cần có ý nghĩa

Trong workflow bất đồng bộ, `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED` hoặc `MANUAL_REVIEW` cần có định nghĩa rõ. Nếu một service đánh dấu `FAILED` khi timeout nhưng provider thực tế đã xử lý thành công, retry có thể gây duplicate.

Thiết kế state machine và reconciliation process giúp vận hành xác định bước tiếp theo khi không thể biết kết quả từ một response đơn lẻ.

### 14.3. Contract versioning

Consumer và provider có thể được deploy ở thời điểm khác nhau. Thay đổi contract cần chiến lược tương thích như additive field, default rõ, versioned event hoặc dual-read/dual-write trong migration. Telemetry cần ghi service version và schema version để điều tra sự cố chỉ xảy ra khi hai phiên bản kết hợp.

## 15. Kịch bản điều tra: payment thành công nhưng order vẫn pending

Giả sử khách hàng thấy đơn hàng ở trạng thái `PAYMENT_PENDING` dù ngân hàng đã trừ tiền.

### 15.1. Tín hiệu quan sát cần có

- `order_id` hoặc workflow ID để tìm trạng thái nghiệp vụ;
- trace ID cho lần gọi cụ thể;
- message ID và causation ID;
- provider transaction reference;
- payment worker version và order service version;
- thời điểm publish, consume, provider response và acknowledge;
- retry count và DLQ status.

### 15.2. Quy trình chẩn đoán

1. Tra order record để xác định trạng thái hiện tại và thời điểm cập nhật.
2. Tìm message `OrderPlaced` theo correlation ID hoặc order ID.
3. Kiểm tra consumer có nhận message hay không và số lần delivery.
4. Tìm trace/log của provider authorization và provider transaction reference.
5. Kiểm tra payment result đã được persist hay chỉ nhận được response.
6. Kiểm tra event `PaymentAuthorized` đã publish và broker đã acknowledge chưa.
7. Kiểm tra order consumer có nhận event, có lỗi schema/version hoặc bị retry không.
8. Đối soát provider transaction trước khi replay hoặc tạo thao tác bù.

### 15.3. Cách xử lý an toàn

Không replay message hoặc gọi authorize lại chỉ dựa trên trạng thái pending. Trước tiên phải kiểm tra idempotency key và trạng thái giao dịch ở provider. Có thể cần reconciliation job hoặc thao tác cập nhật trạng thái có audit trail.

Sự cố này minh họa vì sao tách payment và order cần thêm context, state transition, idempotency, log/trace và quy trình vận hành. Interface giữa hai service chỉ là một phần của hợp đồng.

## 16. Quản lý thay đổi, triển khai và rollback

Khi thành phần được deploy độc lập, có thể tồn tại nhiều phiên bản cùng hoạt động. Observability cần giúp liên hệ lỗi với version và deployment event.

### 16.1. Gắn version vào telemetry

Ghi `service.version`, image/build identifier và environment để so sánh trước/sau release. Không dùng label có cardinality không kiểm soát như commit message dài hoặc toàn bộ command line.

### 16.2. Canary và progressive delivery

Có thể triển khai một tỷ lệ nhỏ traffic vào version mới, theo dõi error rate, latency và business outcome trước khi mở rộng. Với message consumer, rollout cần tính đến schema compatibility và khả năng xử lý message được tạo bởi producer version cũ.

### 16.3. Rollback không luôn đảo ngược được dữ liệu

Rollback binary có thể không đảo ngược schema migration, event đã publish hoặc side effect bên ngoài. Cần thiết kế expand/contract migration, backward-compatible schema và quy trình bù/reconciliation.

### 16.4. Quan sát sau deploy

Sau khi release, kiểm tra:

- error rate và latency so với baseline;
- queue lag, retry và DLQ;
- business workflow completion;
- dependency failure và saturation;
- log/trace context có còn nối được không;
- alert có kích hoạt đúng và đúng owner không.

## 17. Quy trình đánh giá chi phí quan sát và vận hành trước khi tách

### Bước 1: Xác định boundary dự kiến

Ghi rõ tách package, module, process, network service hay asynchronous consumer. Mỗi loại boundary có chi phí khác nhau.

### Bước 2: Vẽ luồng cộng tác và failure point

Liệt kê các hop, store, broker, provider và điểm commit. Xác định trường hợp một phần đã hoàn thành nhưng phần tiếp theo thất bại.

### Bước 3: Xác định câu hỏi chẩn đoán

Ví dụ: tìm một request, đo queue delay, phân biệt provider timeout với worker saturation hoặc xác định workflow nào đang pending.

### Bước 4: Thiết kế telemetry tối thiểu

Chọn log fields, metrics, trace context, business correlation ID và health checks cần thiết. Không thu thập dữ liệu không có mục tiêu.

### Bước 5: Định nghĩa lỗi và recovery

Chọn timeout, retry policy, idempotency, DLQ, compensation và reconciliation. Xác định ai xử lý tình huống không tự phục hồi.

### Bước 6: Tính chi phí vận hành

Ước lượng hạ tầng, ingest/retention, công sức dashboard/alert/runbook, on-call và coordination. Dùng traffic và incident history nếu có.

### Bước 7: So sánh với phương án ít tách hơn

Đánh giá modular monolith, adapter nội bộ hoặc async boundary trước khi tạo process mới. So sánh lợi ích độc lập thực tế với failure mode và chi phí mới.

### Bước 8: Gán ownership và diễn tập

Chỉ định owner cho service, alert, dashboard, runbook và dependency. Thực hiện game day hoặc failure exercise phù hợp trước khi dựa vào cơ chế mới trong production.

### Bước 9: Theo dõi sau triển khai

Đo incident rate, mean time to detect/restore, chi phí telemetry, effort release và số lần phải phối hợp. Điều chỉnh boundary nếu chi phí vượt lợi ích.

## 18. Những lỗi thường gặp

- **Tách service nhưng không truyền trace context:** mỗi service có log riêng, không thể nối một workflow.
- **Chỉ dựa vào trace ID:** không thể theo dõi business workflow kéo dài qua nhiều lần thực thi.
- **Log payload hoặc secret:** tăng rủi ro dữ liệu và chi phí lưu trữ.
- **Dùng identifier duy nhất làm metric label:** cardinality bùng nổ.
- **Chỉ đo HTTP status:** workflow bất đồng bộ có thể chưa hoàn tất dù API trả 202/200.
- **Retry mọi lỗi:** làm tăng tải, lặp side effect hoặc kéo dài lỗi vĩnh viễn.
- **Không có idempotency:** redelivery hoặc timeout tạo thao tác trùng.
- **Dùng liveness cho mọi dependency:** dependency outage gây restart storm.
- **Alert không có owner/runbook:** người trực thấy lỗi nhưng không biết bước tiếp theo.
- **Không đo queue lag và trạng thái trung gian:** công việc bị treo mà request metrics vẫn bình thường.
- **Coi DLQ là nơi lưu lỗi vô thời hạn:** message không được xử lý, replay hoặc đóng theo chính sách.
- **Không gắn version vào telemetry:** khó liên hệ lỗi với rollout hoặc schema mismatch.
- **Rollback mà không xét side effect/schema:** binary cũ không thể đọc dữ liệu mới hoặc đảo ngược giao dịch ngoài hệ thống.
- **Dùng công cụ observability thay cho thiết kế vận hành:** có dashboard nhưng thiếu semantics, ownership và recovery procedure.
- **Tách process chỉ để có vẻ độc lập:** lợi ích không bù chi phí network, on-call và telemetry.
- **Đo mọi thứ:** dữ liệu nhiều nhưng không trả lời câu hỏi vận hành, đồng thời làm tăng chi phí và nhiễu.

## 19. Checklist tự đánh giá

- [ ] Đã xác định loại boundary được tách và failure mode mới chưa?
- [ ] Mỗi service có owner, version và environment metadata rõ chưa?
- [ ] Log có cấu trúc và field tương quan nhất quán chưa?
- [ ] Trace context được truyền qua HTTP và message boundary chưa?
- [ ] Có business correlation/workflow ID cho luồng kéo dài không?
- [ ] Metrics bao phủ traffic, errors, latency và saturation chưa?
- [ ] Workflow metrics đo trạng thái cuối và thời gian hoàn thành chưa?
- [ ] Metric labels có cardinality được kiểm soát không?
- [ ] Timeout, retry, backoff, idempotency và DLQ có semantics rõ không?
- [ ] Health check phân biệt liveness, readiness và dependency health không?
- [ ] SLI/SLO phản ánh trải nghiệm và kết quả đầu-cuối không?
- [ ] Alert có owner, severity, dashboard và runbook không?
- [ ] Retention, sampling, redaction và access control đã được xác định chưa?
- [ ] Có cách đối soát/reconciliation cho partial failure không?
- [ ] Release/rollback có xét version skew và data migration không?
- [ ] Đã so sánh chi phí với phương án modular monolith hoặc ít boundary hơn chưa?
- [ ] Đã diễn tập tình huống lỗi và xác nhận quy trình khôi phục chưa?

## 20. Kết luận

Tách rời giúp giảm phụ thuộc triển khai và có thể tăng quyền tự chủ của từng thành phần, nhưng cũng tạo thêm boundary cần quan sát và vận hành. Khi luồng đi qua nhiều process hoặc network, nhóm cần log có cấu trúc, metrics, tracing, context propagation, xử lý partial failure, health check, SLO, alert và runbook tương xứng. Hãy đo cả kết quả nghiệp vụ, kiểm soát dữ liệu telemetry và gán owner cho recovery. Trước khi tách thêm, so sánh lợi ích về thay đổi, scale và ownership với chi phí hạ tầng, chẩn đoán và on-call. Mức tách phù hợp là mức tạo ra lợi ích độc lập có thể kiểm chứng và vẫn vận hành được với năng lực của nhóm.
