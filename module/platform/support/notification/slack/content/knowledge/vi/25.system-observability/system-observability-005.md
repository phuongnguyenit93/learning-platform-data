# Phân loại lỗi theo method, workspace và mã lỗi với cardinality được kiểm soát

Trong module `SUPPORT_NOTIFICATION_SLACK`, một ứng dụng Java/Spring có thể gửi thông báo qua nhiều Slack Web API method, nhiều workspace installation và nhiều route. Khi delivery lỗi, nhóm vận hành cần biết lỗi tập trung ở method nào, workspace nào đang bị ảnh hưởng và Slack trả mã lỗi gì. Metrics giúp nhìn xu hướng và cảnh báo nhanh; logs và traces cung cấp chi tiết để điều tra từng notification.

Thiết kế telemetry phải cân bằng hai yêu cầu: phân loại đủ hữu ích và giữ cardinality trong giới hạn. Nếu đưa mọi `team_id`, `channel_id`, `notification_id`, message text hoặc exception message vào metric labels, số chuỗi thời gian có thể tăng rất nhanh, làm tăng chi phí lưu trữ và truy vấn, thậm chí khiến hệ thống metrics quá tải. Vì vậy, hãy dùng nhãn metric có tập giá trị nhỏ, được chuẩn hóa; đưa định danh cụ thể vào log hoặc trace có kiểm soát.

## Phân biệt metrics, logs và traces

Ba loại telemetry trả lời những câu hỏi khác nhau:

| Loại | Câu hỏi chính | Dữ liệu phù hợp |
| --- | --- | --- |
| Metrics | Lỗi có tăng không? Method nào lỗi nhiều? Tỷ lệ thành công và độ trễ ra sao? | Counter, gauge, histogram với labels có cardinality giới hạn |
| Logs | Notification cụ thể nào thất bại và vì sao? | Notification reference, workspace reference, route key, error code, attempt và correlation ID đã làm sạch |
| Traces | Một lần gửi đi qua các thành phần nào và mất thời gian ở đâu? | Span theo từng operation, installation reference và trace context; không ghi credential hoặc payload nhạy cảm |

Không dùng metric làm kho lưu từng sự kiện. Ví dụ, metric `slack_delivery_failures_total` nên đếm số lần lỗi theo method và nhóm lỗi; log mới ghi notification ID cụ thể. Một metric có label `notification_id` sẽ tạo một time series mới cho hầu hết mỗi lần gửi và làm mất lợi ích tổng hợp của metrics.

## Chọn chiều phân loại có giá trị vận hành

Với Slack delivery, ba chiều chính trong đề bài là method, workspace và error code. Tuy nhiên, cần xác định cách biểu diễn từng chiều:

| Chiều | Giá trị nên dùng trong metrics | Giá trị nên để ở logs/traces |
| --- | --- | --- |
| Method | Tên method từ allowlist như `chat.postMessage`, `chat.update`, `chat.scheduleMessage`, `files.upload` hoặc `incoming_webhook` | Tên method thực tế, operation name và endpoint host đã làm sạch |
| Workspace | Nhóm bounded như `single_workspace`, `multi_workspace`, `enterprise_install`, `unknown`; hoặc một tập workspace đã được giới hạn rõ | `team_id`, `enterprise_id`, installation reference khi policy cho phép |
| Error code | Mã lỗi chuẩn hóa từ allowlist như `invalid_auth`, `missing_scope`, `not_in_channel`, `channel_not_found`, `rate_limited`, `timeout`, `network`, `server_error`, `unknown` | Mã lỗi Slack gốc đã làm sạch, exception class và HTTP status |

Nếu tổ chức chỉ có vài workspace cố định, có thể cân nhắc đưa một label workspace bounded vào metrics sau khi đánh giá số lượng và vòng đời. Với SaaS nhiều tenant hoặc workspace có thể được cài/gỡ liên tục, không nên dùng `team_id` trực tiếp làm label mặc định. Thay vào đó, dùng logs/traces để lọc workspace cụ thể; metric tổng hợp có thể phân theo installation type, tenant tier hoặc vùng vận hành có tập giá trị giới hạn.

`method` cũng cần allowlist. Không lấy URL đầy đủ, path động hoặc tên operation do client bên ngoài gửi làm label. Tất cả method không nhận diện được nên map về `unknown` hoặc `other`, đồng thời ghi tên gốc đã làm sạch trong log để điều tra.

## Cardinality là gì và vì sao tăng nhanh?

Cardinality là số tổ hợp giá trị nhãn khác nhau mà một metric có thể tạo ra. Mỗi tổ hợp label thường tạo một time series riêng. Nếu một metric có 6 method, 40 workspace, 12 error code và 5 delivery mode, số tổ hợp lý thuyết có thể lên tới:

\[
6 \times 40 \times 12 \times 5 = 14{,}400
\]

Đây là ví dụ trước khi tính thêm route, status, region hoặc instance. Nếu `workspace` tăng từ 40 lên 20.000 và `notification_id` gần như duy nhất, số time series có thể bùng nổ.

Cardinality cao gây ra:

- Tốn RAM và dung lượng lưu trữ ở metrics backend.
- Tăng chi phí ingest, index và query.
- Dashboard chậm, alert evaluation nặng.
- Khó giữ ổn định khi tenant/workspace tăng đột biến.
- Rủi ro đưa định danh hoặc dữ liệu nhạy cảm vào nơi không cần thiết.

Không phải mọi label có nhiều giá trị đều bị cấm. Cần đánh giá số giá trị tối đa, tần suất thay đổi và số metric được nhân với label đó. Một chiều có 20 giá trị có thể hợp lý; một chiều chứa hàng triệu notification ID thường không phù hợp.

## Thiết kế taxonomy cho method

Chuẩn hóa method thành enum hoặc danh sách cố định trong code. Ví dụ:

```java
public enum SlackOperation {
    CHAT_POST_MESSAGE("chat.postMessage"),
    CHAT_UPDATE("chat.update"),
    CHAT_DELETE("chat.delete"),
    CHAT_SCHEDULE_MESSAGE("chat.scheduleMessage"),
    CHAT_DELETE_SCHEDULED_MESSAGE("chat.deleteScheduledMessage"),
    SCHEDULED_MESSAGES_LIST("chat.scheduledMessages.list"),
    FILES_UPLOAD("files.upload"),
    INCOMING_WEBHOOK("incoming_webhook"),
    OTHER("other");

    private final String metricValue;

    SlackOperation(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}
```

Danh sách phải phản ánh những operation thực sự được ứng dụng sử dụng. Nếu Slack API hoặc SDK thay đổi, cập nhật taxonomy qua code review. Không tự động lấy method string từ request URL vì URL có thể chứa path động hoặc dữ liệu nhạy cảm.

Với Incoming Webhooks, không có Web API method như `chat.postMessage`; dùng giá trị operation nội bộ `incoming_webhook` để so sánh delivery mode. Không gộp mọi request vào `slack_api` nếu cần phân biệt Web API với webhook.

## Chuẩn hóa error code

Slack có thể trả mã lỗi trong JSON `error`, HTTP status hoặc exception transport. Tạo taxonomy nội bộ có số lượng hữu hạn:

| Nhóm | Error code metric gợi ý | Ví dụ nguồn |
| --- | --- | --- |
| Authentication | `invalid_auth` | Token sai, bị revoke hoặc không hợp lệ |
| Authorization | `missing_scope`, `not_in_channel` | Thiếu scope hoặc bot chưa tham gia channel |
| Routing | `channel_not_found`, `team_mismatch` | Channel ID sai hoặc không khớp installation |
| Payload | `invalid_payload`, `no_text` | Payload không hợp lệ hoặc thiếu nội dung |
| Rate limit | `rate_limited` | HTTP `429`, `Retry-After` |
| Timeout | `connect_timeout`, `response_timeout` | Thiết lập kết nối hoặc chờ response hết hạn |
| Network | `dns_failure`, `tls_failure`, `proxy_failure`, `network_error` | Lỗi trước hoặc trong quá trình truyền tải |
| Server | `server_error` | HTTP `5xx` từ Slack hoặc proxy sau khi phân loại |
| Other | `unknown` | Lỗi chưa được taxonomy nhận diện |

Không đưa raw exception message hoặc response body vào label. Một exception có thể chứa URL, header hoặc text động; nếu dùng làm label, mỗi giá trị khác nhau có thể tạo một series mới. Hãy map mã lỗi Slack và exception về taxonomy hữu hạn trước khi ghi metrics.

Ví dụ mapper:

```java
public String normalizeError(String slackError, Throwable cause, int httpStatus) {
    if (slackError != null) {
        return switch (slackError) {
            case "invalid_auth", "token_revoked" -> "invalid_auth";
            case "missing_scope" -> "missing_scope";
            case "not_in_channel" -> "not_in_channel";
            case "channel_not_found" -> "channel_not_found";
            case "invalid_payload", "no_text" -> "invalid_payload";
            default -> httpStatus == 429 ? "rate_limited" : "unknown";
        };
    }

    if (hasCause(cause, UnknownHostException.class)) return "dns_failure";
    if (hasCause(cause, SSLException.class)) return "tls_failure";
    if (hasCause(cause, HttpConnectTimeoutException.class)) return "connect_timeout";
    if (hasCause(cause, SocketTimeoutException.class)) return "response_timeout";
    if (httpStatus == 429) return "rate_limited";
    if (httpStatus >= 500) return "server_error";
    return "unknown";
}
```

`hasCause` là helper duyệt cause chain. Mã lỗi metric cần được review để giữ tập giá trị bounded. Có thể lưu Slack error gốc trong structured log sau khi làm sạch, nhưng không tự thêm mọi giá trị mới vào metric label. Nếu cần phân tích một error mới, cập nhật taxonomy có chủ đích.

## Thiết kế workspace dimension không làm nổ metrics

Workspace là chiều hữu ích để xác định phạm vi ảnh hưởng, nhưng `team_id` có thể tăng theo số tenant và thay đổi theo thời gian. Chọn một trong các chiến lược sau:

| Chiến lược | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| Không có workspace label trong metrics | SaaS hoặc số workspace lớn/không giới hạn | Metrics không drill-down theo từng workspace; dùng log/trace để điều tra |
| Workspace class | Có nhóm bounded như `internal`, `customer`, `enterprise`, `test` | Chỉ biết nhóm workspace, không biết tenant cụ thể |
| Region/tier bounded | Cần theo dõi phân vùng vận hành hoặc service tier | Cần taxonomy ổn định và giới hạn số giá trị |
| Allowlist workspace cố định | Một số workspace nội bộ cần dashboard riêng | Phải quản lý danh sách, map workspace ngoài allowlist về `other` |
| Metrics riêng theo installation | Chỉ khi số installation được giới hạn rõ và có budget | Cần theo dõi tổng series và xóa/expire khi installation bị gỡ |

Một cấu hình điển hình cho sản phẩm nhiều tenant là metric labels `method`, `workspace_class`, `error_code`, `delivery_mode`; log có thêm `team_id`, `installation_id` hoặc `tenant_ref` đã được phép. Nếu support cần tìm một workspace, truy vấn log theo `team_id` hoặc trace reference thay vì tạo metric series riêng cho mọi workspace.

Không dùng hash của `team_id` để biến cardinality cao thành thấp. Hash chỉ che giá trị, không giảm số lượng giá trị duy nhất. Nếu cần label workspace, phải giới hạn bằng allowlist hoặc phân nhóm thực sự.

## Ví dụ metrics với Micrometer trong Spring Boot

Spring Boot Actuator và Micrometer có thể tạo Counter, Timer và Gauge. Nên tạo metric có tên ổn định, dùng tag values đã chuẩn hóa:

```java
@Component
public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess(String method, String workspaceClass, Duration duration) {
        Tags tags = Tags.of(
            "method", safeMethod(method),
            "workspace_class", safeWorkspaceClass(workspaceClass),
            "result", "success");

        Counter.builder("slack.delivery.requests")
            .description("Number of Slack delivery attempts")
            .tags(tags)
            .register(registry)
            .increment();

        Timer.builder("slack.delivery.duration")
            .description("Time spent sending a Slack notification")
            .tags(tags)
            .register(registry)
            .record(duration);
    }

    public void recordFailure(
            String method,
            String workspaceClass,
            String errorCode) {
        Counter.builder("slack.delivery.errors")
            .description("Number of failed Slack delivery attempts")
            .tags(
                "method", safeMethod(method),
                "workspace_class", safeWorkspaceClass(workspaceClass),
                "error_code", safeErrorCode(errorCode))
            .register(registry)
            .increment();
    }
}
```

`safeMethod`, `safeWorkspaceClass` và `safeErrorCode` phải map input về tập giá trị cho phép, ví dụ `other` hoặc `unknown` khi không nhận diện. Không trả lại chuỗi tùy ý từ request. Tên metric theo convention của Micrometer sẽ được chuyển đổi theo backend registry; giữ naming nhất quán trong toàn service.

Trong hệ thống tải cao, nên tạo Meter/Counter/Timer một lần hoặc cache theo tổ hợp tag bounded thay vì đăng ký meter mới cho mọi lần gửi. Vì tags có cardinality được giới hạn, cache có thể an toàn hơn; vẫn phải đảm bảo các giá trị đầu vào đã normalize trước khi tra cache.

## Chặn cardinality bằng `MeterFilter`

Micrometer hỗ trợ `MeterFilter` để giới hạn hoặc từ chối meter có tag không hợp lệ. Có thể dùng filter như một lớp phòng vệ:

```java
@Bean
MeterFilter slackTagGuard() {
    Set<String> allowedMethods = Set.of(
        "chat.postMessage",
        "chat.update",
        "chat.scheduleMessage",
        "chat.deleteScheduledMessage",
        "incoming_webhook",
        "other");

    return MeterFilter.replaceTagValues(
        "slack.delivery.errors",
        "method",
        value -> allowedMethods.contains(value) ? value : "other",
        "other");
}
```

Đây là ví dụ theo API Micrometer; kiểm tra overload phù hợp với version đang dùng. Có thể tạo filter tương tự cho `workspace_class` và `error_code`. Filter chỉ là lớp phòng vệ cuối, không thay thế normalization ở code. Với meter name khác như `slack.delivery.requests` và `slack.delivery.duration`, cần áp dụng filter tương ứng hoặc dùng một convention chung cho toàn bộ meter Slack.

Không cấu hình `maximumAllowableTags` quá cao rồi xem đó là kiểm soát cardinality hoàn chỉnh. Đặt budget thực tế, theo dõi số meter và từ chối/normalize các giá trị vượt danh sách.

## Logs: lưu workspace cụ thể mà không biến thành metric label

Khi cần điều tra một workspace cụ thể, structured logs có thể chứa `team_id` hoặc installation reference theo policy. Đây là dữ liệu theo từng event nên không tạo time series riêng như metric label. Tuy nhiên, logs vẫn cần access control, retention và redaction.

Ví dụ JSON log:

```json
{
  "event": "slack_delivery_failed",
  "notification_ref": "NTF-2048",
  "team_id": "T0123456789",
  "installation_ref": "INS-73A1",
  "method": "chat.postMessage",
  "error_code": "missing_scope",
  "http_status": 200,
  "attempt": 1,
  "correlation_id": "corr-7d91"
}
```

Không ghi bot token, authorization header, webhook URL, message body đầy đủ hoặc raw response nếu có thể chứa dữ liệu nhạy cảm. `team_id` không phải credential nhưng vẫn là metadata nội bộ; chỉ giữ khi người vận hành cần và được phép. Nếu policy yêu cầu ẩn danh, dùng tenant pseudonym có thể truy ngược trong hệ thống riêng với quyền hạn chế.

Tránh đưa notification ID hoặc workspace ID vào metric labels chỉ vì chúng đã có sẵn trong log context. Hai hệ thống telemetry có mục đích và chi phí khác nhau.

## Traces và liên kết từ metric tới một lần gửi

Trace giúp theo dõi đường đi của một notification qua outbox, worker, limiter, HTTP client và Slack response. Một trace có thể có span như:

```text
notification.process
  |-- notification.claim
  |-- slack.rate_limit.acquire
  |-- slack.api.chat.postMessage
  |-- notification.persist_result
```

Span attributes có thể gồm `slack.method`, `slack.workspace_class`, `slack.error_code`, `http.response.status_code` và installation reference đã được policy duyệt. Không gắn token, webhook URL, raw message text, user email hoặc customer payload vào span attributes.

Để chuyển từ metric aggregate sang trace cụ thể, dùng exemplars nếu metrics backend hỗ trợ. Exemplar gắn một trace ID mẫu với bucket/counter observation mà không biến trace ID thành label của mọi time series. Khi backend không hỗ trợ exemplars, log correlation ID và dùng trace search theo ID trong hệ thống observability.

## Dashboard theo method, workspace class và error code

Dashboard vận hành nên có các biểu đồ tổng quan và drill-down bounded:

1. Tổng số delivery attempts và tỷ lệ success/error theo thời gian.
2. Error rate theo method để phát hiện lỗi tập trung ở `chat.postMessage`, `chat.update` hoặc webhook.
3. Error rate theo workspace class/installation type để nhận diện nhóm bị ảnh hưởng.
4. Top error codes từ taxonomy cố định.
5. Latency p50/p95/p99 theo method và delivery mode.
6. HTTP `429`, số lần retry và thời gian cooldown.
7. Backlog, tuổi notification chờ lâu nhất và số notification hết hạn.

Không tạo dashboard mặc định với một panel cho mỗi `team_id` nếu số workspace không giới hạn. Khi cần drill-down, dùng link sang log explorer với bộ lọc workspace reference có kiểm soát.

## Alerting dựa trên tỷ lệ và tác động

Không nên cảnh báo chỉ vì có một lỗi đơn lẻ `channel_not_found` ở một workspace test. Dùng tỷ lệ, số lượng tối thiểu và thời gian kéo dài để giảm false positive:

| Tín hiệu | Gợi ý điều kiện cảnh báo | Hành động |
| --- | --- | --- |
| Tỷ lệ delivery failure toàn service | Vượt ngưỡng trong cửa sổ liên tục và có đủ request | Kiểm tra Slack status, credential, proxy và rate limiter |
| `invalid_auth` tăng | Có lỗi lặp lại trên installation production | Tạm dừng route bị ảnh hưởng, kiểm tra revoke/rotation |
| `missing_scope` hoặc `not_in_channel` | Tăng theo method hoặc workspace class | Kiểm tra app scopes, reinstall và channel membership |
| `429` tăng | Tỷ lệ rate limit cao hoặc cooldown kéo dài | Kiểm tra shared limiter và phân phối retry |
| p95 latency tăng | Vượt SLO gửi trong nhiều cửa sổ | Kiểm tra network, Slack API và backlog |
| Backlog age tăng | Notification chờ quá SLA | Kiểm tra worker, Redis/database và lỗi credential |
| `unknown` error tăng | Tăng bất thường so với baseline | Lấy log/trace mẫu, cập nhật taxonomy sau điều tra |

Ngưỡng cụ thể phải dựa trên SLO và traffic thực tế. Dùng `for` duration hoặc multi-window alert để tránh phản ứng với spike ngắn. Phân biệt alert nội bộ của sender với message Slack mà sender đang cố gửi; nếu chính Slack delivery đang lỗi, cần kênh cảnh báo dự phòng ngoài Slack.

## Cardinality budget và quy tắc review

Đặt budget cho mỗi metric family trước khi thêm label. Một review đơn giản có thể hỏi:

- Label có tập giá trị hữu hạn hay có thể nhận input tùy ý?
- Giá trị tối đa dự kiến là bao nhiêu và tăng thế nào khi thêm tenant?
- Có thể thay bằng class, tier hoặc `other` không?
- Thông tin chi tiết có thể đặt ở logs/traces thay vì metrics không?
- Label có thể chứa PII, credential, URL hoặc message text không?
- Khi installation bị gỡ, series cũ được giữ bao lâu ở backend?

Ví dụ budget minh họa:

| Label | Giá trị tối đa mục tiêu | Cách kiểm soát |
| --- | ---: | --- |
| `method` | 10 | Enum/allowlist trong code |
| `workspace_class` | 5 | Enum cấu hình cố định |
| `error_code` | 20 | Taxonomy nội bộ, unknown fallback |
| `delivery_mode` | 2 | `web_api`, `incoming_webhook` |
| `result` | 3 | `success`, `failure`, `deferred` |

Budget này chỉ là ví dụ khởi đầu; cần tính tổng series cho toàn bộ metric family, số instance và histogram buckets. Histogram có thể tạo nhiều series cho mỗi tổ hợp tag; do đó cardinality của một Timer thường lớn hơn Counter có cùng labels. Đừng chỉ đếm số label names, hãy tính số giá trị và bucket thực tế.

Khi thêm dimension mới, cập nhật tài liệu taxonomy, dashboard và alert rules; chạy load test hoặc kiểm tra registry meter count. Không thêm `channel_id`, `notification_id`, `user_id`, `message_ts`, exception message hoặc URL vào metrics labels.

## Kiểm thử normalization và cardinality

Viết test cho taxonomy để đảm bảo input bất thường luôn được map về giá trị bounded:

```java
@Test
void unknownMethodMapsToOther() {
    assertThat(metricTags.safeMethod("custom/" + UUID.randomUUID()))
        .isEqualTo("other");
}

@Test
void unknownSlackErrorMapsToUnknown() {
    assertThat(metricTags.safeErrorCode("error-" + UUID.randomUUID()))
        .isEqualTo("unknown");
}
```

Ngoài unit test, dùng `SimpleMeterRegistry` để tạo nhiều input khác nhau rồi xác minh số meter/time series không tăng theo số notification hoặc workspace ID tùy ý. Ví dụ, gửi 10.000 team ID không nằm trong allowlist phải chỉ tạo cùng số tổ hợp label bounded như ban đầu.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Method thuộc allowlist | Giữ giá trị chuẩn trong metric |
| Method tùy ý từ input | Map thành `other` |
| Slack error thuộc taxonomy | Giữ mã lỗi chuẩn |
| Error message có UUID/URL | Không dùng làm label; map `unknown` hoặc nhóm lỗi |
| 10.000 workspace ID khác nhau | Không tạo 10.000 workspace label nếu dùng workspace class |
| Notification ID thay đổi mỗi lần gửi | Không ảnh hưởng số metric series |
| `team_id` trong structured log | Có thể truy vấn theo quyền; không tự động trở thành metric tag |
| Histogram theo method | Số series và bucket nằm trong budget |
| Redis/Slack outage | Metrics vẫn ghi được lỗi bằng taxonomy bounded; alert dự phòng hoạt động |
| Error code mới xuất hiện | Log mã đã làm sạch; metric dùng `unknown` cho tới khi taxonomy được review |

## Nguyên tắc triển khai

- Dùng method allowlist và taxonomy error code cố định.
- Chỉ dùng workspace label trong metrics khi tập workspace được giới hạn rõ; với SaaS, ưu tiên workspace class/tier.
- Đưa `team_id`, installation reference và notification reference vào logs/traces có access control thay vì metric labels.
- Không dùng message text, URL, token, user ID, channel ID hoặc exception message làm label.
- Tính cardinality theo tổ hợp labels và histogram buckets, không chỉ theo từng label riêng lẻ.
- Normalize input trước khi đăng ký Meter; map giá trị lạ về `other`/`unknown`.
- Dùng Micrometer Counter, Timer và `MeterFilter` để đo lường và phòng vệ.
- Liên kết metric với log/trace qua correlation ID hoặc exemplars, không tạo series riêng cho từng request.
- Thiết kế dashboard và alert theo tỷ lệ, latency, backlog và mức độ ảnh hưởng.
- Review budget mỗi khi thêm method, error code, workspace class hoặc dimension mới.

Phân loại lỗi theo method, workspace và mã lỗi giúp nhóm vận hành nhanh chóng nhận ra phạm vi và nguyên nhân của sự cố Slack delivery. Khi metrics chỉ dùng nhãn có cardinality được kiểm soát, còn định danh chi tiết nằm trong logs và traces được bảo vệ, ứng dụng Java/Spring có thể quan sát tốt cả mô hình một workspace lẫn nhiều workspace mà không làm hệ thống telemetry phình theo từng notification hoặc tenant.
