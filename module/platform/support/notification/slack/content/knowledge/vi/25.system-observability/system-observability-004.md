# Theo dõi 429, Retry-After, retry, dead-letter và mức sử dụng hạn mức

Khi Slack trả HTTP 429, ứng dụng đã chạm rate limit của API method hoặc phạm vi giới hạn tương ứng. Nếu worker tiếp tục gọi ngay, hệ thống sẽ tạo thêm request bị từ chối, làm backlog tăng và che khuất lỗi thật. Nếu retry được quản lý bằng sleep trong thread, worker còn có thể bị giữ lại trong lúc chờ. Cần quan sát rate limit như một tín hiệu vận hành, lưu thời điểm retry bền vững, tách lỗi tạm thời khỏi lỗi không thể khắc phục và theo dõi mức sử dụng quota của từng tenant/workspace.

Với SUPPORT_NOTIFICATION_SLACK trên Java/Spring, mỗi lần gửi nên tạo ra dữ liệu quan sát gồm tenant/installation, API method, destination, HTTP status, Slack error code, attempt, thời gian chờ và kết quả cuối. Khi nhận 429, đọc header Retry-After và không gọi lại trước thời điểm Slack cho phép. Khi hết retry budget hoặc lỗi không thể tự phục hồi, chuyển delivery sang dead-letter với lý do rõ ràng để người vận hành có thể điều tra và replay có kiểm soát.

## 1. Phân biệt Slack rate limit và quota nội bộ

Hai loại hạn mức này có nguồn gốc và cách xử lý khác nhau:

| Loại | Ai áp dụng? | Ví dụ | Phản ứng của ứng dụng |
|---|---|---|---|
| Slack rate limit | Slack | Method bị giới hạn số request trong một khoảng thời gian | Tôn trọng HTTP 429 và Retry-After |
| Channel/message pacing | Slack | Gửi quá nhanh vào một conversation | Điều tiết theo destination và method |
| Tenant quota | Sản phẩm của bạn | Tenant được phép tạo tối đa một lượng notification theo chính sách gói | Throttle hoặc từ chối theo hợp đồng sản phẩm |
| Worker capacity | Hạ tầng của bạn | Số delivery đồng thời hoặc độ sâu queue tối đa | Backpressure, fairness và scale worker |
| Retry budget | Hệ thống delivery | Số lần thử hoặc tổng thời gian được phép retry | Dừng retry và chuyển dead-letter/expired |

Không dùng một con số cố định cho mọi Slack API method. Rate limit có thể khác theo method, loại app, workspace và chính sách Slack tại thời điểm gọi. Hãy dựa vào response thực tế và tài liệu Slack hiện hành. Đặc biệt, HTTP 429 là phản hồi từ Slack; TENANT_QUOTA_EXCEEDED là quyết định của ứng dụng. Hai trường hợp cần error code, metric và dashboard riêng.

Một tenant vượt quota nội bộ không có nghĩa Slack đã trả 429. Ngược lại, Slack có thể rate-limit một installation dù tenant chưa chạm quota sản phẩm. Tách hai lớp giúp đội vận hành biết cần điều chỉnh cấu hình khách hàng hay điều tiết request tới Slack.

## 2. Đọc đúng response khi Slack rate-limit

Với Web API, kiểm tra cả HTTP status và nội dung response. Một số lỗi Web API có thể trả HTTP 200 nhưng JSON chứa ok: false; rate limit thường được biểu thị bằng HTTP 429. Đừng chỉ nhìn exception hoặc chỉ kiểm tra trường ok.

Khi nhận HTTP 429:

1. Ghi nhận method và installation/workspace đang gọi.
2. Đọc header Retry-After; giá trị là số giây cần chờ trước khi thử lại.
3. Tính thời điểm retry sớm nhất từ thời gian hiện tại cộng số giây đó.
4. Lưu lịch retry vào database/queue thay vì giữ worker ngủ.
5. Không phát request mới cho cùng phạm vi bị giới hạn trước thời điểm đó.
6. Vẫn cho phép worker xử lý delivery độc lập nếu chúng thuộc bucket khác và không vi phạm giới hạn tương ứng.

Ví dụ response:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"ok": false, "error": "rate_limited"}
~~~

Trong ví dụ, 30 là số giây tối thiểu cần chờ. Không diễn giải đây là 30 milliseconds, không bỏ qua header vì exponential backoff nội bộ ngắn hơn, và không retry ngay chỉ vì worker đã restart.

Nếu header vắng mặt hoặc không parse được, dùng fallback backoff có giới hạn và ghi nhận bất thường. Không tự suy ra một giá trị Retry-After chính xác khi response không cung cấp nó. Nếu API client/SDK không expose header trực tiếp, bổ sung lớp HTTP instrumentation hoặc adapter để lấy status và header từ response gốc.

### Web API và Incoming Webhook

Web API thường trả JSON với error code như rate_limited hoặc ok: false. Incoming Webhook có response contract khác; cần kiểm tra HTTP status và body theo endpoint. Hãy giữ transport-specific parser ở adapter, rồi chuẩn hóa kết quả thành một mô hình delivery nội bộ:

~~~java
public record SlackCallResult(
    int httpStatus,
    boolean accepted,
    String errorCode,
    Integer retryAfterSeconds,
    String requestId
) {}
~~~

Không giả định Incoming Webhook trả cùng JSON schema với Web API. Chuẩn hóa response ở lớp adapter để retry engine không cần biết chi tiết transport.

## 3. Xây dựng retry policy có thể quan sát

Retry policy cần kết hợp loại lỗi, số lần thử, thời hạn hữu ích, backoff và hướng dẫn từ Slack. Không phải lỗi nào cũng retry được:

| Kết quả | Retry? | Hành động |
|---|---|---|
| HTTP 429 và có Retry-After | Có, sau thời điểm được phép | Schedule lần thử tiếp theo và cập nhật rate-limit bucket |
| HTTP 429 nhưng thiếu header | Có giới hạn với fallback backoff | Ghi metric header missing/invalid |
| HTTP 5xx | Có giới hạn | Exponential backoff với jitter |
| Lỗi kết nối trước khi gửi request | Có thể retry | Xác định request chưa rời client nếu transport cung cấp đủ bằng chứng |
| Timeout sau khi gửi request | Có thể UNKNOWN | Không giả định Slack chưa tạo message; áp dụng idempotency/đối soát |
| HTTP 400, invalid_blocks, invalid_arguments | Không retry payload cũ | Sửa payload hoặc tham số |
| missing_scope, invalid_auth, token_revoked | Không retry liên tục | Cập nhật quyền hoặc credential |
| channel_not_found, not_in_channel | Không retry liên tục | Sửa destination hoặc membership |
| Tenant quota exceeded | Theo policy nội bộ | Throttle/từ chối với error code riêng |

Backoff cho lỗi tạm thời có thể dùng exponential delay với jitter:

~~~text
backoff = min(base_delay * 2^(attempt - 1), max_backoff)
retry_at = max(now + backoff_with_jitter, now + retry_after)
~~~

Với HTTP 429, Retry-After là thời gian chờ tối thiểu. Có thể cộng thêm jitter sau mốc tối thiểu để nhiều worker không đồng loạt thức dậy và gửi cùng lúc; không trừ jitter khiến request chạy sớm hơn chỉ dẫn của Slack.

Giới hạn retry theo cả số lần và thời gian hữu ích:

- max_attempts ngăn một delivery thử vô hạn.
- useful_until hoặc delivery deadline ngăn gửi cảnh báo đã cũ.
- max_backoff tránh thời gian chờ nội bộ tăng không kiểm soát.
- Retry budget theo tenant ngăn một tenant tạo retry storm.

Nếu retry_at cộng request budget vượt useful_until, không schedule lần gửi mới. Nếu lần trước bị Slack từ chối rõ ràng, đánh dấu EXPIRED hoặc trạng thái phù hợp. Nếu lần trước timeout và có thể Slack đã nhận, giữ UNKNOWN/UNKNOWN_EXPIRED để đối soát thay vì kết luận chắc chắn chưa gửi.

## 4. Lưu lịch retry bền vững thay vì sleep

Không dùng Thread.sleep(retryAfter * 1000) trong worker xử lý delivery. Cách đó giữ thread, giảm throughput và làm restart mất lịch chờ. Thay vào đó, lưu next_attempt_at cùng trạng thái RETRY_WAIT.

Ví dụ cấu trúc dữ liệu:

~~~sql
ALTER TABLE slack_notification_outbox
    ADD COLUMN next_attempt_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN last_http_status INTEGER,
    ADD COLUMN last_error_code VARCHAR(100),
    ADD COLUMN last_retry_after_seconds INTEGER,
    ADD COLUMN dead_letter_reason VARCHAR(200);
~~~

Khi Slack trả 429, cập nhật record trong transaction ngắn:

~~~sql
UPDATE slack_notification_outbox
SET status = 'RETRY_WAIT',
    attempts = attempts + 1,
    last_http_status = 429,
    last_error_code = 'rate_limited',
    last_retry_after_seconds = :retry_after,
    next_attempt_at = :retry_at
WHERE tenant_id = :tenant_id
  AND notification_id = :notification_id
  AND status = 'IN_FLIGHT';
~~~

Worker chỉ claim delivery đến hạn:

~~~sql
SELECT tenant_id, notification_id
FROM slack_notification_outbox
WHERE status IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY next_attempt_at, created_at
FOR UPDATE SKIP LOCKED;
~~~

Cú pháp lock phụ thuộc database. Cần transaction/lease phù hợp để nhiều worker không claim cùng record. Commit transaction trước network call; không giữ row lock trong lúc gọi Slack. Sau khi claim, kiểm tra installation còn active, destination còn hợp lệ, deadline chưa qua và rate-limit bucket đã mở.

Nếu lưu lịch retry vào queue có delay thay vì database, message queue cần hỗ trợ delivery bền vững và redelivery. Dù dùng cơ chế nào, nguồn sự thật về trạng thái delivery phải nhất quán để worker restart không làm mất Retry-After.

## 5. Theo dõi rate limit theo đúng phạm vi

Không nên có một biến global như slackRateLimited = true khiến toàn bộ tenant ngừng gửi khi một workspace bị 429. Phạm vi điều tiết cần phản ánh phạm vi Slack áp dụng cho method/request.

Một khóa điều phối thường có thể bắt đầu từ:

~~~text
slack-rate-limit:{installation_id}:{api_method}:{destination_id}
~~~

Điều chỉnh thành phần khóa theo method và chính sách thực tế:

- Với giới hạn theo workspace/installation và method, bucket cần có installation hoặc workspace cùng method.
- Nếu method có giới hạn riêng theo channel, thêm destination/channel key.
- Nếu có giới hạn cấp app, duy trì bucket cấp app riêng.
- Không dùng tenant_id thay thế hoàn toàn cho installation khi một tenant có nhiều workspace.
- Không đưa channel ID hoặc tenant ID có cardinality lớn thành label metric không kiểm soát; dùng key trong storage/lock, còn metric có thể tổng hợp theo nhóm.

Ví dụ, workspace A bị 429 cho chat.postMessage, trong khi workspace B vẫn gửi được. Worker nên giữ các job A trong RETRY_WAIT, tiếp tục xử lý job B nếu bucket B còn mở. Nếu mọi request đều dùng một semaphore hoặc global sleep, một workspace có vấn đề sẽ tạo noisy-neighbor effect cho toàn hệ thống.

### Fair scheduling giữa tenant

Để một tenant có backlog lớn không chiếm hết batch:

- Chọn một số lượng job tối đa mỗi tenant trong mỗi vòng poll.
- Dùng weighted fair queue hoặc round-robin theo tenant.
- Giới hạn concurrent deliveries cho mỗi installation.
- Ưu tiên job còn trong useful window và có severity phù hợp.
- Tách queue/bucket cho tenant bị throttled khỏi tenant vẫn đủ quota.
- Theo dõi tuổi job cũ nhất và tỷ lệ backlog theo tenant.

Nếu tenant quota bị vượt, trả trạng thái throttled nội bộ hoặc coalesce notification theo policy. Không biến quyết định nội bộ thành Slack 429 giả.

## 6. Đo lường mức sử dụng hạn mức

Quan sát rate limit không chỉ là đếm số response 429. Cần biết mức sử dụng request, tốc độ tăng, phạm vi bị giới hạn và backlog mà nó tạo ra.

Các metric gợi ý:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| slack_api_requests_total | Counter | Số request theo method và outcome |
| slack_api_rate_limited_total | Counter | Số lần Slack trả HTTP 429 |
| slack_retry_scheduled_total | Counter | Số delivery được schedule retry |
| slack_retry_delay_seconds | Histogram | Phân bố thời gian chờ retry |
| slack_retry_attempts | Histogram | Số attempt trước khi hoàn tất |
| slack_outbox_pending | Gauge | Số delivery đang chờ |
| slack_outbox_oldest_age_seconds | Gauge | Tuổi của delivery chờ lâu nhất |
| slack_dead_letter_total | Counter/Gauge | Số delivery chuyển dead-letter |
| slack_tenant_quota_rejected_total | Counter | Số lần quota nội bộ từ chối |
| slack_rate_limit_wait_seconds | Histogram | Thời gian worker bị trì hoãn do bucket đóng |

Label có thể gồm api_method, transport, outcome, http_status và nhóm tenant/installation nếu cardinality cho phép. Không dùng notification ID, request ID, user ID, channel ID hoặc token làm label metric; chúng tạo cardinality rất cao hoặc làm lộ dữ liệu. Dùng structured logs/traces để điều tra một delivery cụ thể.

### Tính tỷ lệ 429

Một dashboard có thể hiển thị tỷ lệ request bị rate-limit:

~~~promql
sum(rate(slack_api_rate_limited_total[5m]))
/
clamp_min(sum(rate(slack_api_requests_total[5m])), 1)
~~~

Metric phải được định nghĩa nhất quán: slack_api_requests_total tăng một lần cho mỗi request thực sự gửi tới Slack, còn slack_api_rate_limited_total tăng khi response HTTP là 429. Nếu tính theo retry attempt, ghi rõ điều đó để tránh so sánh với số notification logic.

Theo dõi cả tổng request lẫn tỷ lệ 429. Một tỷ lệ nhỏ trên volume rất lớn vẫn có thể tạo nhiều delivery delay; một tỷ lệ cao trên vài request thử nghiệm có thể chưa phải sự cố production.

## 7. Instrumentation trong Java/Spring bằng Micrometer

Micrometer có thể ghi counter, timer và gauge cho sender/worker. Giữ tag có cardinality thấp và không đưa ID cá nhân vào tag.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample startRequest() {
        return Timer.start(registry);
    }

    public void recordRequest(
        Timer.Sample sample,
        String method,
        String outcome,
        int httpStatus
    ) {
        sample.stop(registry.timer(
            "slack.api.request",
            "method", method,
            "outcome", outcome,
            "status", Integer.toString(httpStatus)
        ));

        registry.counter(
            "slack.api.requests",
            "method", method,
            "outcome", outcome
        ).increment();

        if (httpStatus == 429) {
            registry.counter(
                "slack.api.rate_limited",
                "method", method
            ).increment();
        }
    }

    public void recordRetry(String method, Duration delay, String reason) {
        registry.counter(
            "slack.retry.scheduled",
            "method", method,
            "reason", reason
        ).increment();

        registry.timer(
            "slack.retry.delay",
            "method", method,
            "reason", reason
        ).record(delay);
    }
}
~~~

Đoạn code minh họa API Micrometer phổ biến; kiểm tra phiên bản dependency và convention metric của dự án. Nếu dùng Prometheus naming convention, tên metric export có thể được chuẩn hóa thành dạng có dấu gạch dưới và hậu tố đơn vị. Không đồng thời tăng counter trong sender lẫn worker cho cùng một request, nếu không số liệu sẽ bị đếm hai lần.

Với Spring Boot Actuator, expose metrics endpoint qua mạng quản trị được bảo vệ. Không public endpoint chứa metric nội bộ, tag tenant hoặc thông tin vận hành nhạy cảm cho người dùng bên ngoài.

## 8. Structured logging và trace cho từng attempt

Mỗi lần gọi Slack nên có một log event có thể nối với notification/outbox record:

~~~json
{
  "event": "slack_delivery_attempt",
  "tenant_id": "tenant-42",
  "installation_id": "install-17",
  "notification_id": "notif-1042",
  "attempt": 3,
  "api_method": "chat.postMessage",
  "transport": "web_api",
  "http_status": 429,
  "slack_error": "rate_limited",
  "retry_after_seconds": 30,
  "retry_at": "2026-12-13T10:00:30Z",
  "outcome": "retry_scheduled"
}
~~~

Các ID trên là dữ liệu giả lập. Log thực tế không được chứa bot token, refresh token, signing secret, app token, Incoming Webhook URL, response_url hoặc payload đầy đủ. Nếu cần điều tra payload, lưu bản đã redacted trong kho có kiểm soát truy cập và chỉ log reference.

Trace nên nối:

- Event hoặc request nội bộ tạo notification.
- Transaction ghi outbox.
- Mỗi attempt gọi Slack.
- Khoảng chờ và lần retry tiếp theo.
- Kết quả cuối hoặc dead-letter.

Không giữ một trace span mở suốt thời gian chờ nhiều giờ trong queue. Tạo span riêng cho mỗi attempt và truyền trace context qua job metadata nếu tracing backend hỗ trợ.

## 9. Dead-letter: khi nào dừng retry?

Dead-letter queue (DLQ) giữ delivery đã dừng retry để điều tra hoặc xử lý thủ công. Nó không phải thùng rác và không nên chứa record thiếu thông tin chẩn đoán.

Các lý do thường chuyển dead-letter:

- Hết max_attempts sau các lỗi tạm thời.
- Hết retry deadline hoặc useful window.
- Lỗi payload/configuration không thể tự phục hồi như invalid_blocks hoặc invalid_arguments.
- Credential bị revoke hoặc thiếu scope và cần quản trị viên can thiệp.
- Destination không tồn tại hoặc bot không có quyền truy cập.
- Retry budget của tenant bị cạn theo policy.
- Lỗi dữ liệu không thể sửa tự động và cần người vận hành xem xét.

Không phải mọi record hết hạn đều nên vào cùng một DLQ. Có thể phân biệt EXPIRED, FAILED_PERMANENT, REAUTH_REQUIRED và DEAD_LETTER để dashboard không đánh đồng lỗi cấu hình với thông báo đã hết giá trị theo nghiệp vụ.

Record DLQ nên giữ:

- tenant_id, installation_id, notification_id và destination reference.
- Payload đã redacted hoặc payload reference an toàn.
- Số attempt, thời điểm tạo và thời điểm thử cuối.
- Error code cuối, HTTP status và Retry-After gần nhất.
- Lý do chuyển DLQ và template/config version.
- Correlation/trace reference.
- Người hoặc quy trình xử lý replay và thời điểm replay.

Giới hạn quyền truy cập DLQ theo tenant và vai trò vận hành. Không cho người quản trị tenant đọc payload hoặc log của tenant khác.

## 10. Replay dead-letter có kiểm soát

Replay là tạo một lần xử lý mới cho delivery đã thất bại; không phải đổi trạng thái hàng loạt rồi hy vọng worker gửi lại. Trước khi replay:

1. Xác định nguyên nhân gốc đã được sửa: scope, token, channel, template, payload hay quota.
2. Kiểm tra installation còn active và workspace mapping còn đúng.
3. Xác nhận notification vẫn còn hữu ích và chưa bị superseded/cancelled.
4. Xác nhận lần gửi trước không ở trạng thái UNKNOWN chưa được đối soát.
5. Kiểm tra idempotency key và lịch sử attempt để tránh tạo message trùng.
6. Chọn replay một record hoặc một nhóm nhỏ theo filter rõ ràng.
7. Tạo audit event gồm người thực hiện, lý do và số record.
8. Schedule theo rate limit bucket hiện tại, không đẩy toàn bộ DLQ vào Slack cùng lúc.

Nếu payload/template đã được sửa, tạo payload version mới và liên kết lần replay với delivery cũ. Giữ lịch sử lỗi ban đầu để audit. Không xóa dead-letter record trước khi replay hoàn tất và có kết quả rõ ràng.

### UNKNOWN cần được xử lý trước replay

Nếu attempt cuối timeout sau khi request có thể đã tới Slack, message có thể đã được tạo dù ứng dụng không nhận response. Replay ngay có thể tạo duplicate. Hãy đối soát bằng message reference, correlation ID hoặc quy trình vận hành phù hợp; nếu không thể xác định, ghi rõ rủi ro duplicate và yêu cầu quyết định theo policy nghiệp vụ. Với Incoming Webhook, khả năng đối soát có thể hạn chế hơn Web API.

## 11. Dashboard vận hành cần trả lời câu hỏi nào?

Một dashboard hữu ích cần cho biết rate limit đang xảy ra ở đâu, backlog đang tăng hay giảm, và delivery có thể phục hồi hay cần người can thiệp.

| Panel | Dữ liệu | Câu hỏi |
|---|---|---|
| API request rate | Request/second theo method và transport | Method nào đang có lưu lượng cao? |
| HTTP 429 rate | Số lượng và tỷ lệ 429 theo thời gian | Rate limit tăng đột biến ở đâu? |
| Retry delay | Histogram Retry-After và backoff | Worker đang phải chờ bao lâu? |
| Outbox backlog | Pending/retry-wait theo tenant hoặc installation | Job đang tích tụ ở đâu? |
| Oldest pending age | Tuổi job lâu nhất | Có nguy cơ quá deadline không? |
| Attempt distribution | Số lần thử trước khi thành công/thất bại | Retry có đang quá thường xuyên? |
| Dead-letter | Count theo reason/error code | Lỗi nào cần can thiệp? |
| Tenant quota | Mức dùng so với quota nội bộ | Tenant nào sắp chạm giới hạn sản phẩm? |
| Token/installation health | Active, reauth required, revoked | Có lỗi credential làm delivery dừng không? |
| Delivery success latency | Thời gian từ tạo notification tới accepted | Người nhận đang nhận cảnh báo trễ tới mức nào? |

Nên có bộ lọc theo method, transport, environment và tenant scope phù hợp. Với số lượng tenant lớn, dashboard tổng quan hiển thị top tenant hoặc nhóm; drill-down tenant cụ thể cần kiểm tra quyền truy cập.

## 12. Alerting: cảnh báo đúng vấn đề

Không tạo alert chỉ vì một response 429 đơn lẻ. Rate limit có thể là điều kiện bình thường khi traffic tăng. Alert nên kết hợp tỷ lệ, thời gian kéo dài, backlog và ảnh hưởng tới delivery:

- **429 tăng kéo dài:** tỷ lệ 429 vượt ngưỡng trong một cửa sổ thời gian và ảnh hưởng nhiều delivery.
- **Backlog tăng liên tục:** pending count và oldest age cùng vượt ngưỡng.
- **Deadline miss:** số notification hết hạn trước khi gửi tăng.
- **DLQ tăng đột biến:** lỗi permanent hoặc retry exhaustion vượt baseline.
- **Tenant noisy neighbor:** một tenant chiếm phần lớn worker capacity hoặc queue.
- **Credential failure:** nhiều request bị invalid_auth, token_revoked hoặc missing_scope.
- **Retry storm:** attempts/request tăng nhanh trong khi success rate giảm.

Alert nên có runbook link, method/installation scope đã redacted, error code phổ biến và hành động đầu tiên. Không đưa token hoặc URL bí mật vào alert message. Có thể tạo alert theo tenant cho đội hỗ trợ có quyền; alert tổng thể cho on-call nên tổng hợp mà không tiết lộ nội dung khách hàng.

## 13. Runbook xử lý khi 429 tăng

Khi dashboard báo 429 tăng, làm theo thứ tự:

1. Xác định method, transport và installation/workspace chịu ảnh hưởng.
2. Kiểm tra response header Retry-After và xác nhận worker đã schedule đúng.
3. Xem request rate theo method và destination; tìm burst hoặc loop retry.
4. Kiểm tra queue age, attempt distribution và useful deadline.
5. Xác nhận bucket rate limit có bị đặt quá rộng khiến tenant khác bị pause không.
6. Kiểm tra job replay hoặc deploy mới có tạo traffic bất thường không.
7. Tạm giảm producer rate hoặc concurrency của phạm vi bị ảnh hưởng nếu cần.
8. Để worker tiếp tục drain queue theo lịch retry, không xóa hàng loạt record.
9. Theo dõi 429, success rate, backlog và deadline miss sau điều chỉnh.
10. Ghi nhận nguyên nhân và cập nhật quota/backoff policy nếu có bằng chứng.

Không tăng concurrency để xử lý backlog nếu Slack đang rate-limit cùng phạm vi; điều đó có thể làm 429 nhiều hơn. Cũng không giảm Retry-After để backlog giảm nhanh. Ưu tiên fairness để tenant không bị giới hạn vẫn tiếp tục nhận thông báo.

## 14. Kiểm thử rate limit, retry và dead-letter

Các kiểm thử cần mô phỏng response và thời gian để không phụ thuộc Slack thật:

1. **429 có Retry-After:** worker schedule next_attempt_at đúng theo số giây header.
2. **429 header thiếu:** fallback backoff được áp dụng và metric ghi nhận header bất thường.
3. **Header không hợp lệ:** không crash worker, không retry ngay trong vòng lặp nóng.
4. **Backoff/jitter:** retry không sớm hơn Retry-After và không vượt max backoff.
5. **Restart worker:** lịch retry vẫn còn sau khi process restart.
6. **Bucket isolation:** 429 của workspace A không chặn workspace B.
7. **Channel pacing:** destination bị giới hạn không làm mọi channel khác dừng nếu bucket độc lập.
8. **Tenant quota:** quota nội bộ phát error code riêng, không tăng Slack 429 counter.
9. **Permanent error:** invalid_blocks hoặc missing_scope không retry vô hạn.
10. **Retry exhaustion:** hết attempts chuyển DLQ với reason và attempt history.
11. **Deadline:** retry time vượt useful_until thì record được expire hoặc chuyển trạng thái đối soát.
12. **Timeout UNKNOWN:** không replay tự động khi lần gửi trước có thể đã thành công.
13. **DLQ replay:** chỉ replay record đủ điều kiện, có audit và tôn trọng rate limit hiện tại.
14. **Metrics:** mỗi HTTP request chỉ tăng counter một lần; tag không chứa ID có cardinality cao.
15. **Redaction:** log/DLQ/alert không chứa token, webhook URL hoặc response URL.
16. **Fair scheduling:** tenant backlog lớn không chiếm toàn bộ worker slot.

Ví dụ unit test dùng clock giả:

~~~java
@Test
void schedulesRetryAfterFromSlackHeader() {
    Instant now = Instant.parse("2026-12-13T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    RetryScheduler scheduler = new RetryScheduler(clock);

    Instant retryAt = scheduler.retryAt(
        3,
        Duration.ofSeconds(5),
        30,
        Duration.ZERO
    );

    assertEquals(
        Instant.parse("2026-12-13T10:00:30Z"),
        retryAt
    );
}
~~~

Test minh họa giả định 30 giây là Retry-After và jitter bằng 0 để xác nhận thời điểm tối thiểu. Các test khác nên kiểm tra jitter chỉ đẩy thời điểm về sau, không làm request chạy sớm hơn header.

## 15. Checklist quan sát và vận hành

- Mỗi Slack request ghi nhận method, transport, status, error code và attempt.
- HTTP 429 được phát hiện từ status và header Retry-After được parse theo giây.
- Web API và Incoming Webhook có parser riêng, nhưng kết quả được chuẩn hóa.
- Retry schedule được lưu bền vững bằng next_attempt_at; worker không sleep giữ thread.
- Bucket rate limit tách đúng theo installation/workspace, method và destination khi cần.
- Một tenant bị 429 không làm tenant khác dừng gửi nếu không cùng phạm vi giới hạn.
- Tenant quota, Slack rate limit, worker capacity và retry budget có metric riêng.
- Dashboard hiển thị request rate, 429, retry delay, backlog, oldest age và dead-letter.
- Alert kết hợp rate limit với ảnh hưởng delivery, backlog và deadline.
- Dead-letter lưu reason, attempt history, error code và payload reference đã redacted.
- Replay kiểm tra nguyên nhân đã sửa, useful window, UNKNOWN state và idempotency.
- Metrics không dùng notification/user/channel/request ID làm label.
- Log, trace, dashboard và alert không làm lộ token hoặc URL bí mật.
- Có runbook và test cho 429, Retry-After, restart, tenant isolation và retry exhaustion.

Theo dõi 429 và Retry-After cho biết Slack đang yêu cầu ứng dụng giảm tốc ở phạm vi nào; retry schedule bền vững giúp worker chờ đúng lúc mà không giữ thread; dead-letter giữ lại những delivery không thể tự phục hồi; còn metric quota và backlog cho thấy tenant nào đang sử dụng tài nguyên ra sao. Khi các tín hiệu này được nối bằng notification ID và attempt history, đội vận hành có thể phân biệt rate limit bình thường, retry storm, lỗi cấu hình và quota nội bộ, rồi khôi phục delivery mà không tạo thêm request lỗi hoặc làm chậm tenant khác.
