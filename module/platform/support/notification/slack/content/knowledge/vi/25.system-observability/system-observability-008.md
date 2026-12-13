# Micrometer, tracing và log có cấu trúc trong Spring Boot

## 1. Quan sát hệ thống thông báo Slack để làm gì?

Một hệ thống gửi Slack có thể gặp nhiều trạng thái khác nhau: notification nằm trong queue quá lâu, worker không lấy được credential, rate limiter trì hoãn request, Slack trả HTTP 429, API trả ok=false, request timeout sau khi đã gửi hoặc message được Slack chấp nhận nhưng ứng dụng chưa ghi nhận kết quả. Chỉ nhìn log từng service sẽ khó xác định vấn đề bắt đầu ở đâu và ảnh hưởng tới bao nhiêu thông báo.

Observability giúp trả lời ba nhóm câu hỏi:

- **Metrics:** hệ thống đang hoạt động ở mức nào? Queue tăng hay giảm, gửi thành công bao nhiêu, có bao nhiêu lần retry và độ trễ ra sao?
- **Traces:** một notification đã đi qua những thành phần nào, mất thời gian ở đâu và request nào gây ra độ trễ?
- **Logs:** sự kiện cụ thể nào đã xảy ra, với notification/attempt nào, lỗi Slack nào và worker nào xử lý?

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi thông báo tới đúng channel hoặc thread. Metrics, tracing và structured logging cần được thiết kế quanh vòng đời notification, destination resolver, rate limiter, transport adapter và delivery tracker. Mục tiêu là điều tra nhanh nhưng không làm lộ token, webhook URL, nội dung riêng tư hoặc tạo cardinality quá cao.

## 2. Ba tín hiệu bổ sung cho nhau

Metrics, traces và logs giải quyết các câu hỏi khác nhau:

| Tín hiệu | Đơn vị quan sát | Ví dụ câu hỏi | Khi nào hữu ích |
| --- | --- | --- | --- |
| Metrics | Tổng hợp theo thời gian | Tỷ lệ 429 có tăng không? Queue có đang tích tụ? | Phát hiện xu hướng, dashboard và alert. |
| Traces | Một lần thực thi hoặc một luồng liên quan | Notification này mất 8 giây ở bước nào? | Tìm bottleneck qua nhiều service/worker. |
| Structured logs | Một sự kiện có ngữ cảnh | Slack trả missing_scope cho attempt nào? | Điều tra chi tiết và audit vận hành. |

Không nên chọn chỉ một tín hiệu. Metric có thể báo tỷ lệ lỗi tăng nhưng không nói notification cụ thể nào lỗi. Trace cho biết các span nhưng không thay thế audit record bền vững. Log chứa chi tiết nhưng nếu không có field thống nhất thì khó truy vấn và tổng hợp.

Một ví dụ: dashboard cho thấy slack.notification.send latency p95 tăng. Trace cho thấy thời gian nằm ở rate limiter chứ không phải HTTP call. Log tương ứng ghi deferred cùng retry_at và lý do rate_limited. Ba tín hiệu tạo thành một câu chuyện có thể kiểm chứng.

## 3. Các thành phần observability trong Spring Boot

Với Spring Boot 3.x, hệ sinh thái Micrometer thường gồm:

- **Micrometer Observation:** API thống nhất để instrument một hoạt động; có thể tạo metrics và tracing từ cùng observation khi các handler tương ứng được cấu hình.
- **Micrometer Metrics:** MeterRegistry, Counter, Timer, Gauge, DistributionSummary và các meter khác.
- **Micrometer Tracing:** abstraction cho span và trace context; có thể dùng bridge OpenTelemetry.
- **Spring Boot Actuator:** health, metrics và các endpoint vận hành.
- **Micrometer registry/exporter:** đẩy hoặc expose metrics cho Prometheus và hệ thống giám sát tương ứng.
- **Logging framework:** SLF4J API với Logback phổ biến trong Spring Boot; structured encoder/format giúp log có thể truy vấn bằng field.

Không cần tự viết instrumentation cho mọi method. Bắt đầu với các ranh giới nghiệp vụ quan trọng: nhận notification, enqueue, claim, resolve destination, chờ rate limit, gọi Slack, xử lý response và cập nhật delivery state.

## 4. Khai báo dependency và cấu hình cơ bản

Ví dụ Gradle cho một ứng dụng Spring Boot dùng Prometheus và OpenTelemetry tracing:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-registry-prometheus")

    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Các version nên được quản lý bởi Spring Boot dependency management/BOM của dự án; tránh tự ghim các version Micrometer hoặc OpenTelemetry không tương thích với Spring Boot đang dùng.

Cấu hình minh họa:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  tracing:
    sampling:
      probability: 0.10

logging:
  structured:
    format:
      console: ecs
~~~

Structured logging tích hợp sẵn trong Spring Boot từ dòng 3.4 trở lên. Với phiên bản cũ hơn, dùng encoder JSON tương thích với Logback, ví dụ Logstash Logback Encoder, và cấu hình field/redaction tương đương.

Sampling 0.10 chỉ là ví dụ lấy mẫu 10% trace; chọn tỷ lệ theo tải, chi phí và nhu cầu điều tra. Không bật toàn bộ Actuator endpoints ra mạng công khai. Endpoint Prometheus và các endpoint vận hành cần nằm trong mạng quản trị hoặc được bảo vệ bằng authentication/authorization.

## 5. Chọn tên metrics theo nghiệp vụ

Tên metric nên mô tả điều đang đo, dùng quy ước thống nhất và không phụ thuộc một notification cụ thể. Ví dụ:

- slack.notifications.created
- slack.notifications.enqueued
- slack.notifications.accepted
- slack.notifications.failed
- slack.notifications.deferred
- slack.notification.send
- slack.notification.queue.depth
- slack.notification.queue.age
- slack.notification.retry
- slack.notification.rate_limited

Tên chính xác có thể khác theo chuẩn của tổ chức, nhưng phải phân biệt các mốc nghiệp vụ. Đặc biệt, **Slack chấp nhận request** không có nghĩa người nhận đã đọc message. Khi chat.postMessage trả ok=true hoặc Incoming Webhook trả response thành công, metric nên diễn tả là accepted/sent theo định nghĩa nội bộ, không đặt tên gây hiểu nhầm là user_delivered hoặc read.

Với counter, hệ thống metrics thường tự tạo series _total khi export Prometheus. Hãy dùng tên nhất quán và tránh tạo hai meter khác nhau chỉ vì một bên đã thêm hậu tố _total.

## 6. Những metrics quan trọng cho Slack sender

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| slack.notifications.created | Counter | Số notification được tạo. |
| slack.notifications.enqueued | Counter | Số notification được đưa vào queue bền vững. |
| slack.notifications.accepted | Counter | Số lần Slack xác nhận chấp nhận message theo transport response. |
| slack.notifications.failed | Counter | Số lần kết thúc ở trạng thái lỗi theo phân loại nội bộ. |
| slack.notifications.deferred | Counter | Số lần trì hoãn do rate limit hoặc lịch retry. |
| slack.notification.send | Timer | Thời gian gọi transport và nhận response. |
| slack.notification.queue.age | Timer/distribution | Tuổi notification từ lúc enqueue tới lúc được claim/dispatch. |
| slack.notification.retry | Counter | Số attempt được lên lịch retry. |
| slack.notification.rate_limited | Counter | Số response HTTP 429 hoặc tín hiệu rate limit. |
| slack.notification.in_flight | Gauge | Số dispatch đang chạy tại thời điểm đo. |
| slack.notification.queue.depth | Gauge | Số công việc đang chờ theo queue được kiểm soát. |
| slack.interaction.ack | Timer | Thời gian xác minh, lưu inbox và ACK interaction. |

Có thể bổ sung metrics cho OAuth refresh, webhook failure, event callback, Socket Mode reconnect và Block Kit rendering nếu chúng là phần vận hành quan trọng. Mỗi metric cần có định nghĩa, đơn vị, owner và hành động khi vượt ngưỡng.

## 7. Giữ metric labels có cardinality thấp

Labels/tags giúp phân tích theo nhóm, nhưng mỗi tổ hợp giá trị tạo một time series. Không đưa ID thay đổi theo từng notification vào tag.

**Tags thường phù hợp:**

- transport: web_api, incoming_webhook.
- outcome: accepted, failed, deferred, unknown.
- notification_type: alert, job_result, business_update.
- severity: info, warning, error, critical.
- error_category: rate_limited, permission, authentication, timeout, invalid_request.
- method: tên method từ allowlist, ví dụ chat.postMessage.
- environment: dev, staging, production.

**Không dùng làm metric tag:**

- notification_id, event_id, attempt_id.
- team_id, channel_id, user_id nếu số lượng workspace/channel/user có thể tăng lớn.
- message_ts, thread_ts, correlation ID.
- Nội dung message, webhook URL hoặc token.
- Slack error string tùy ý chưa được phân loại.

Các ID cụ thể nên nằm trong log hoặc trace có kiểm soát, không nằm trong label của metric. Nếu cần phân tích theo workspace, dùng nhóm tenant tier hoặc một tập segment giới hạn được phê duyệt thay vì tạo series cho từng workspace.

## 8. Instrument metrics bằng Micrometer

Có thể tạo counter và timer bằng MeterRegistry. Ví dụ:

~~~java
@Component
public class SlackSendMetrics {
    private final MeterRegistry registry;

    public SlackSendMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordAccepted(String transport, String notificationType) {
        Counter.builder("slack.notifications.accepted")
            .tag("transport", transport)
            .tag("notification_type", notificationType)
            .register(registry)
            .increment();
    }

    public void recordFailure(String transport, String errorCategory) {
        Counter.builder("slack.notifications.failed")
            .tag("transport", transport)
            .tag("error_category", errorCategory)
            .register(registry)
            .increment();
    }

    public void recordSendDuration(
            String transport,
            String outcome,
            Duration duration) {
        Timer.builder("slack.notification.send")
            .tag("transport", transport)
            .tag("outcome", outcome)
            .register(registry)
            .record(duration);
    }
}
~~~

Các giá trị tag truyền vào phải đến từ enum hoặc allowlist nội bộ, không lấy trực tiếp chuỗi tùy ý từ Slack response. MeterRegistry cache meter theo tên và tags; nếu tags có giá trị vô hạn, số series sẽ tăng không kiểm soát.

Timer có thể được cấu hình histogram/percentile phù hợp với backend metrics. Percentile histogram giúp hệ thống như Prometheus tính quantile trên tập dữ liệu tổng hợp; client-side percentile có đặc điểm khác và không phải lúc nào cũng tổng hợp được giữa nhiều instance.

## 9. Theo dõi queue depth và tuổi notification

Queue depth cho biết số công việc đang chờ; queue age cho biết người nhận phải đợi bao lâu. Hai metric này bổ sung cho nhau: queue có thể nhỏ nhưng chứa một notification cũ bị kẹt, hoặc queue lớn nhưng worker vẫn xử lý nhanh.

Với queue bền vững, nên lấy số liệu từ queue/database hoặc broker thay vì chỉ đếm các object đang nằm trong bộ nhớ JVM. Ví dụ:

- queue.depth: số notification đang ở trạng thái chờ.
- queue.oldest_age: thời gian từ lúc notification cũ nhất được enqueue.
- queue.claimed: số job đang được worker giữ lease.
- queue.dead_letter: số job đã chuyển sang xử lý thủ công.
- queue.expired: số notification hết thời hạn hữu ích trước khi gửi.

Gauge chỉ phản ánh giá trị tại thời điểm scrape. Nếu dùng AtomicInteger local trong JVM, đó là số liệu của một instance, không phải tổng queue dùng chung. Với queue phân tán, lấy metric từ broker hoặc một phép đo tổng hợp có kiểm soát.

## 10. Dùng Observation để instrument luồng gửi

Micrometer Observation cho phép đặt một ranh giới quan sát quanh hoạt động nghiệp vụ. Khi metrics và tracing handler được cấu hình, cùng một observation có thể tạo timer/counter phù hợp và span.

Ví dụ:

~~~java
@Service
public class SlackNotificationDispatcher {
    private final ObservationRegistry observations;
    private final SlackTransport transport;

    public SlackNotificationDispatcher(
            ObservationRegistry observations,
            SlackTransport transport) {
        this.observations = observations;
        this.transport = transport;
    }

    public SlackSendResult send(SlackSendCommand command) {
        return Observation.createNotStarted(
                "slack.notification.send",
                observations)
            .lowCardinalityKeyValue(
                "transport",
                command.transport().metricName())
            .lowCardinalityKeyValue(
                "notification.type",
                command.type().metricName())
            .observe(() -> transport.send(command));
    }
}
~~~

metricName() ở đây là phương thức nội bộ trả về một tập giá trị giới hạn. Không truyền destination ID, notification ID hoặc message text vào low-cardinality key. Nếu cần thêm ngữ cảnh riêng cho trace, dùng high-cardinality key có kiểm soát và không chứa dữ liệu nhạy cảm.

Trong thực tế, nên đặt observation quanh các bước có ý nghĩa: notification.enqueue, notification.dispatch, slack.destination.resolve, slack.rate_limit.wait và slack.transport.request. Tránh instrument mọi getter hoặc method nhỏ vì sẽ tạo quá nhiều span mà không giúp điều tra.

## 11. Thiết kế trace cho vòng đời notification

Một trace hữu ích mô tả các bước chính:

1. Nhận yêu cầu tạo notification.
2. Lưu Outbox hoặc enqueue.
3. Worker claim notification.
4. Resolve tenant, installation và destination.
5. Kiểm tra rate limit.
6. Render text/Block Kit.
7. Gọi Slack Web API hoặc Incoming Webhook.
8. Phân loại response và cập nhật delivery state.
9. Nếu cần, lên lịch retry hoặc đối soát.

Một trace có thể có các span con như:

~~~text
notification.dispatch
  ├── destination.resolve
  ├── rate_limit.acquire
  ├── message.render
  ├── slack.web_api.chat_postMessage
  └── delivery.persist_result
~~~

Nếu notification nằm trong queue nhiều phút hoặc nhiều giờ, không giữ một span mở suốt thời gian chờ. Tạo span khi enqueue và một trace/span mới khi worker xử lý; truyền trace context hoặc liên kết producer/consumer span để truy nguyên mối quan hệ. Trace phải phản ánh thời gian thực thi, không biến một công việc chờ lâu thành một span khổng lồ.

Với retry, mỗi attempt cần có span riêng hoặc một span attempt con. Dùng notification ID trong log để tìm tất cả attempt; không bắt buộc đưa ID đó thành metric label.

## 12. Truyền trace context qua executor và queue

Trong luồng đồng bộ, Micrometer Observation/Tracing thường quản lý scope hiện tại. Khi chuyển sang Executor, scheduler hoặc message broker, ThreadLocal không tự động được bảo đảm truyền sang thread khác.

Với executor nội bộ, có thể dùng Micrometer Context Propagation:

~~~java
@Bean
ContextSnapshotFactory contextSnapshotFactory() {
    return ContextSnapshotFactory.builder().build();
}

@Bean
TaskDecorator contextPropagatingTaskDecorator(
        ContextSnapshotFactory snapshots) {
    return task -> {
        ContextSnapshot snapshot = snapshots.captureAll();
        return snapshot.wrap(task);
    };
}
~~~

Gắn TaskDecorator vào ThreadPoolTaskExecutor được cấu hình cho worker. API cụ thể có thể khác theo phiên bản Micrometer Context Propagation; kiểm tra version do Spring Boot BOM quản lý.

Với broker/outbox, ThreadLocal không đi cùng message. Nếu cần liên kết trace, lưu W3C trace context (traceparent, và tracestate khi phù hợp) trong metadata message, không lưu secret hoặc toàn bộ context object. Worker tạo consumer span từ context đó hoặc tạo span mới có link tới producer span theo mô hình tracing của hệ thống.

Không lưu trace context như một cơ chế xác thực. Người gửi không được phép sửa trace metadata để vượt qua kiểm tra tenant hoặc quyền.

## 13. Những thuộc tính nên và không nên đưa vào span

Thuộc tính span giúp lọc và hiểu đường đi của request. Nên dùng các thuộc tính ổn định, không nhạy cảm:

- messaging.system: slack hoặc tên queue nội bộ.
- slack.transport: web_api hoặc incoming_webhook.
- slack.method: method trong allowlist.
- notification.type: loại nghiệp vụ.
- notification.severity: severity đã chuẩn hóa.
- delivery.attempt: số attempt nếu cần điều tra.
- delivery.outcome: accepted, failed, deferred, unknown.
- error.category: nhóm lỗi nội bộ.

Tránh đưa vào span:

- Bot token, user token, app-level token hoặc Signing Secret.
- Incoming Webhook URL, response_url hoặc URL chứa secret.
- Nội dung message, file content hoặc payload người dùng đầy đủ.
- Email, số điện thoại, dữ liệu khách hàng hoặc thông tin nhạy cảm.
- Channel/user/workspace ID nếu chính sách dữ liệu hoặc cardinality không cho phép.

Nếu cần một destination reference để điều tra, dùng alias nội bộ đã được kiểm soát, không phải credential hay URL. Trước khi thêm attribute mới, xem xét nó có thể làm lộ dữ liệu hoặc tạo quá nhiều giá trị khác nhau không.

## 14. Structured logging: log dưới dạng field thay vì câu văn tự do

Structured log là bản ghi có các field riêng để hệ thống log có thể lọc và tổng hợp. Ví dụ:

~~~json
{
  "@timestamp": "2026-12-13T10:15:30.125Z",
  "log.level": "INFO",
  "service.name": "support-notification-slack",
  "event.name": "slack.notification.accepted",
  "notification.id": "ntf-82a1",
  "delivery.attempt": 1,
  "slack.transport": "web_api",
  "slack.method": "chat.postMessage",
  "delivery.outcome": "accepted",
  "duration_ms": 245,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Đây là ví dụ schema; ID và timestamp là dữ liệu minh họa. Một event log nên có tên event ổn định, service, môi trường, thời điểm, kết quả và các ID nội bộ cần truy nguyên.

Các field nên thống nhất giữa service và worker. Ví dụ mọi log liên quan một lần gửi đều có notification.id, delivery.attempt, installation.ref, transport và outcome khi phù hợp. Không dùng một field message để nhồi toàn bộ JSON vì hệ thống log sẽ khó truy vấn.

## 15. Kết hợp MDC với notification ID và trace ID

MDC của SLF4J lưu ngữ cảnh log theo thread, hữu ích để tự động gắn notification_id, attempt_id hoặc installation_ref vào các log trong cùng một lần xử lý.

Ví dụ:

~~~java
public void process(QueuedNotification notification) {
    try {
        MDC.put("notification_id", notification.id());
        MDC.put("delivery_attempt", Integer.toString(notification.attempt()));

        dispatcher.dispatch(notification);
    } finally {
        MDC.remove("notification_id");
        MDC.remove("delivery_attempt");
    }
}
~~~

Luôn xóa field trong finally. Thread pool tái sử dụng thread; nếu không dọn MDC, log của notification sau có thể mang nhầm ID của notification trước.

MDC không tự động truyền qua mọi executor hoặc broker. Dùng TaskDecorator/Micrometer Context Propagation hoặc truyền metadata rõ ràng để khôi phục context trong worker. Không copy toàn bộ MDC từ request vào job nếu nó có thể chứa dữ liệu nhạy cảm hoặc field không liên quan.

Khi Micrometer Tracing được cấu hình đúng, trace ID và span ID có thể được đưa vào log correlation theo cấu hình Spring Boot/logging. Hãy kiểm tra output thực tế; không giả định mọi logging backend tự thêm hai field này.

## 16. Chọn log level và nội dung theo kết quả delivery

Log level nên phản ánh mức độ cần chú ý:

| Level | Ví dụ | Cách dùng |
| --- | --- | --- |
| TRACE | Chi tiết nội bộ renderer trong môi trường phát triển. | Không bật rộng ở production; không chứa payload nhạy cảm. |
| DEBUG | Destination alias, số block được render, lựa chọn transport. | Dùng có kiểm soát và redaction. |
| INFO | Notification được enqueue, Slack chấp nhận message, job hoàn tất. | Sự kiện vận hành bình thường. |
| WARN | Rate limit, retry được lên lịch, kết quả gửi chưa xác định. | Có thể cần theo dõi nhưng chưa chắc là lỗi cuối cùng. |
| ERROR | Credential bị revoke, lỗi cấu hình không thể gửi hoặc retry đã cạn. | Cần hành động của owner. |

Không log mỗi lần polling queue thành INFO nếu poller chạy liên tục. Tránh log stack trace lặp cho một lỗi có thể retry hàng nghìn lần; ghi số lần, nhóm lỗi và sampling/dedup log khi phù hợp.

Với HTTP 429, log error_category=rate_limited, retry_after_seconds và method. Với ok=false, ghi Slack error code đã chuẩn hóa. Với timeout sau dispatch, ghi outcome unknown nếu chưa thể xác định Slack đã nhận hay chưa; không ghi failed theo phản xạ.

## 17. Liên kết logs, metrics và traces

Một quy ước field nhất quán giúp chuyển từ dashboard tới một lần gửi cụ thể:

- Dashboard cho biết metric nào vượt ngưỡng.
- Trace exemplar hoặc trace ID giúp mở một trace đại diện.
- Trace cho thấy span bị chậm hoặc lỗi.
- Log có cùng trace ID và notification ID giúp xem chi tiết request/attempt.
- Delivery record bền vững cung cấp trạng thái nghiệp vụ và lịch sử retry.

Không phụ thuộc hoàn toàn vào trace để lưu lịch sử delivery. Trace có sampling và retention riêng; một trace có thể không được lưu hoặc đã hết hạn. Delivery tracker/outbox là nguồn dữ liệu nghiệp vụ; logs và traces là tín hiệu điều tra.

Có thể dùng trace_id trong log và đường dẫn liên kết từ dashboard sang trace backend. Nếu metrics backend hỗ trợ exemplars, cấu hình để histogram/counter có thể liên kết với trace mẫu mà không đưa trace ID thành label.

## 18. Dashboard và cảnh báo vận hành

Dashboard nên chia thành các góc nhìn:

**Sức khỏe đầu vào**
- Số notification tạo mới theo loại.
- Tỷ lệ enqueue thành công.
- Số notification bị reject do validation hoặc thiếu destination.

**Queue và worker**
- Queue depth và oldest age.
- Số job claimed/in-flight.
- Worker throughput, retry backlog và dead-letter count.

**Slack transport**
- Accepted/failed theo transport.
- Send latency p50/p95/p99.
- HTTP 429 và tổng thời gian defer.
- Lỗi authentication, permission, invalid payload và timeout.

**Chất lượng delivery**
- Notification ở trạng thái UNKNOWN.
- Retry exhaustion.
- Notification hết hạn trước khi gửi.
- Chênh lệch giữa số job được tạo và số job kết thúc.

Các cảnh báo nên dựa trên SLO và hành động cụ thể. Ví dụ: oldest queue age vượt SLA; tỷ lệ 429 tăng trong một khoảng thời gian; tỷ lệ lỗi xác thực tăng; số notification UNKNOWN vượt ngưỡng; worker không có tiến triển. Tránh alert cho mọi lỗi đơn lẻ nếu không cần can thiệp.

## 19. Sampling, retention và chi phí

Trace sampling giúp cân bằng khả năng điều tra với chi phí lưu trữ. Có thể lấy mẫu tỷ lệ thấp cho luồng thành công bình thường và giữ lại nhiều hơn cho lỗi, nhưng tail-based sampling cần backend collector hỗ trợ và có cấu hình phù hợp. Đừng giả định đặt management.tracing.sampling.probability là tự động giữ toàn bộ trace lỗi.

Metrics thường được lưu lâu hơn trace chi tiết để xem xu hướng. Logs có thể có retention riêng theo loại dữ liệu và yêu cầu audit. Xác định:

- Thời gian lưu metrics, traces, application logs và audit records.
- Quyền truy cập theo vai trò và tenant.
- Chính sách xóa/ẩn dữ liệu cá nhân.
- Chi phí khi tăng histogram buckets hoặc số lượng span.
- Sampling cho request bình thường, lỗi và luồng đặc biệt.
- Cách giữ lại security/audit evidence theo chính sách.

Không tăng sampling lên 100% vô thời hạn chỉ vì đang điều tra một sự cố; đặt cửa sổ thời gian và owner cho thay đổi cấu hình.

## 20. Health checks và bảo vệ Actuator

Health endpoint giúp nền tảng biết ứng dụng có sống và có thể nhận công việc hay không. Với Slack sender, cần phân biệt:

- **Liveness:** process còn hoạt động; không nên fail chỉ vì Slack tạm thời lỗi, nếu restart không giúp khắc phục.
- **Readiness:** instance có thể nhận thêm công việc; có thể phụ thuộc queue/database/credential store theo chính sách.
- **Dependency health:** trạng thái kết nối tới database, broker, secret manager hoặc tracing exporter.

Không gọi Slack API liên tục trong health check. Một sự cố Slack không nhất thiết có nghĩa ứng dụng cần restart. Có thể dùng metric và alert riêng để báo Slack dependency degradation.

Actuator endpoints có thể tiết lộ thông tin môi trường, metric và cấu hình. Chỉ expose endpoint cần thiết, giới hạn mạng quản trị, dùng authentication/authorization và không expose env, configprops, beans hoặc heapdump công khai. Không để health details chứa secret hoặc URL nhạy cảm.

## 21. Kiểm thử observability

Observability cần được kiểm thử như một phần của hành vi ứng dụng:

- Metrics test: gửi thành công làm tăng counter đúng một lần; 429 tăng counter rate-limit; retry và failure dùng outcome riêng.
- Cardinality test: tags chỉ nhận enum/allowlist; không có notification ID hoặc channel ID trong meter tags.
- Timer test: đo đúng khoảng thời gian gửi transport, không tính thời gian chờ queue nếu metric có ý nghĩa khác.
- Observation test: hoạt động dispatch tạo observation/span với tên và thuộc tính mong đợi.
- Trace propagation test: context được truyền qua executor; trace context được mang qua queue metadata nếu thiết kế yêu cầu.
- MDC test: notification ID được gắn vào log và được xóa sau khi task kết thúc.
- Redaction test: bot token, webhook URL, Signing Secret và message payload nhạy cảm không xuất hiện trong log/trace.
- Actuator test: chỉ endpoint được phép mới truy cập được từ mạng/role phù hợp.
- Failure test: tracing exporter hoặc metrics backend tạm ngừng không làm sender ngừng gửi nếu observability được thiết kế theo kiểu best-effort.

Không dùng hệ thống observability làm dependency bắt buộc cho delivery path trừ khi có yêu cầu rõ ràng. Lỗi gửi trace không nên làm notification thất bại; log/metrics export nên có buffer và giới hạn tài nguyên.

## 22. Checklist triển khai production

- [ ] Đã định nghĩa metrics cho queue, dispatch, accepted, failure, retry và rate limit.
- [ ] Metric tags có cardinality thấp và chỉ dùng giá trị đã chuẩn hóa.
- [ ] Không có token, channel ID hoặc notification ID làm metric label.
- [ ] Có Observation/span cho các ranh giới nghiệp vụ quan trọng.
- [ ] Trace context được truyền qua executor và queue theo thiết kế.
- [ ] Không giữ span mở trong toàn bộ thời gian notification chờ dài.
- [ ] Structured logs có field thống nhất và có trace/correlation ID khi phù hợp.
- [ ] MDC được dọn trong finally và truyền qua async có kiểm soát.
- [ ] Log/trace không chứa token, webhook URL, Signing Secret hoặc nội dung nhạy cảm.
- [ ] Dashboard thể hiện queue age, latency, 429, errors và trạng thái UNKNOWN.
- [ ] Alert gắn với SLO, owner và hành động xử lý.
- [ ] Sampling và retention phù hợp với chi phí và yêu cầu audit.
- [ ] Actuator endpoints được giới hạn truy cập.
- [ ] Observability backend bị lỗi không làm sender dừng hoạt động.
- [ ] Có test metrics, tracing, context propagation, MDC và redaction.

## 23. Nguyên tắc cần ghi nhớ

Micrometer Metrics cho biết hệ thống đang hoạt động thế nào; Micrometer Observation và Tracing cho thấy một notification đi qua các bước nào; structured logs cung cấp sự kiện chi tiết có thể truy vấn. Hãy instrument những ranh giới nghiệp vụ quan trọng, đo queue age và send latency, phân biệt Slack accepted với người dùng đã đọc, và giữ tags ở cardinality thấp.

Trong Spring Boot, dùng Actuator cùng registry/exporter phù hợp, cấu hình Micrometer Tracing và structured logging theo version đang triển khai. Truyền trace context qua executor/queue một cách có chủ đích, dọn MDC sau mỗi task, không giữ span mở trong lúc chờ dài và không đưa secret hoặc payload nhạy cảm vào metrics/logs/traces. Dashboard, alert và delivery tracker cần bổ sung cho nhau để đội vận hành phát hiện sớm, lần theo nguyên nhân và khôi phục luồng thông báo mà không làm observability trở thành điểm lỗi mới.
