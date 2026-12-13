# Đo số thông báo chờ, gửi thành công, lỗi, hết hạn và bị loại trùng

Một hệ thống Slack notification cần cho người vận hành biết có bao nhiêu thông báo đang chờ, bao nhiêu đã được Slack chấp nhận, bao nhiêu lần gửi gặp lỗi, thông báo nào đã hết thời hạn và bao nhiêu event trùng đã bị chặn. Nếu chỉ theo dõi HTTP status hoặc log từng request, rất khó trả lời câu hỏi quan trọng hơn: một thông báo nghiệp vụ đã đi đến trạng thái nào và queue có đang bị ùn tắc hay không.

Trong Java/Spring, nên đo vòng đời của **logical notification** riêng với từng **send attempt**. Một notification có thể được gửi nhiều lần do retry nhưng chỉ được tính là một notification thành công khi Slack xác nhận đã nhận message. Durable queue/database giữ trạng thái chuẩn; Micrometer và Prometheus cung cấp số liệu vận hành gần thời gian thực để phát hiện xu hướng và cảnh báo.

## 1. Phân biệt notification với send attempt

Một event nghiệp vụ như **payment-failed-204** có thể tạo một notification. Worker gửi lần đầu nhưng gặp timeout, lên lịch retry, sau đó gửi lại và nhận response thành công. Trong tình huống đó:

- Có **1 logical notification**.
- Có **2 send attempts**.
- Có **1 lần retry được lên lịch**.
- Có **1 notification được Slack xác nhận**.
- Không nên ghi nhận lần timeout là một notification thất bại cuối cùng nếu job vẫn đang chờ retry.

Nếu cộng tất cả request thành số thông báo, dashboard sẽ báo sai khi retry tăng. Ngược lại, nếu chỉ đếm notification terminal, người vận hành sẽ không thấy request đang thất bại liên tục trước khi job bị dead-letter.

| Khái niệm | Đếm khi nào? | Ví dụ |
|---|---|---|
| Logical notification | Một yêu cầu thông báo hợp lệ được tạo | Một cảnh báo thanh toán |
| Send attempt | Mỗi lần worker thực sự gọi Slack | Lần đầu và lần retry |
| Retry scheduled | Một attempt lỗi tạm thời và được đặt lịch lại | HTTP 429 hoặc timeout |
| Sent/accepted | Slack xác nhận request thành công | Webhook trả **200** và **ok**; Web API trả **ok: true** |
| Terminal failure | Notification đã hết khả năng retry hoặc bị xác định lỗi không thể tự sửa | Payload sai, thiếu quyền, hết số lần thử |
| Expired | Notification hết thời hạn hữu ích và không được gửi | Cảnh báo trạng thái cũ không còn hữu ích |
| Deduplicated | Một event/request trùng bị chặn trước khi tạo thêm công việc | Cùng idempotency key đã tồn tại |

Response thành công chỉ xác nhận Slack đã chấp nhận message. Nó không chứng minh người nhận đã đọc, hiểu hoặc xử lý thông báo. Không đặt tên metric là **read_by_user** nếu ứng dụng không có tín hiệu đọc đáng tin cậy.

## 2. Xác định vòng đời và trạng thái có thể đo

Một notification queue có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa | Metric liên quan |
|---|---|---|
| **PENDING** | Đã tạo, đang chờ worker | Queue pending |
| **PROCESSING** | Worker đã claim và đang gửi | Processing/in-flight |
| **RETRY_WAIT** | Attempt trước lỗi tạm thời, chờ thời điểm thử lại | Retry backlog |
| **SENT** | Slack xác nhận đã nhận message | Sent total |
| **FAILED** | Lỗi cuối cùng, cần sửa hoặc xử lý thủ công | Terminal failure total |
| **EXPIRED** | Đã quá thời hạn hữu ích và không được gửi | Expired total |

**DEDUPLICATED** thường là kết quả của thao tác enqueue hoặc nhận event trùng, không nhất thiết là trạng thái của một notification đã được tạo. Có thể lưu một receipt/audit record nếu cần điều tra, nhưng metric dedupe nên được tăng tại nơi ứng dụng thực sự phát hiện và chặn bản trùng.

Các chuyển trạng thái cần có điều kiện nguyên tử. Ví dụ, chỉ một worker được phép chuyển **PENDING** sang **PROCESSING**; chỉ một kết quả terminal được phép chuyển **PROCESSING** sang **SENT**, **FAILED** hoặc **EXPIRED**. Điều này tránh nhiều worker cùng tăng counter cho một notification.

## 3. Nhóm metric tối thiểu

Một bộ metric cơ bản nên trả lời được năm câu hỏi chính của đề bài:

| Metric | Kiểu | Đo điều gì? |
|---|---|---|
| **slack_notifications_pending** | Gauge | Số notification đang chờ, gồm **PENDING** và **RETRY_WAIT** |
| **slack_notifications_sent_total** | Counter | Số logical notification được Slack xác nhận |
| **slack_notifications_failed_total** | Counter | Số logical notification kết thúc ở trạng thái **FAILED** |
| **slack_notifications_expired_total** | Counter | Số notification hết hạn trước khi gửi thành công |
| **slack_notifications_deduplicated_total** | Counter | Số lần enqueue/event trùng bị chặn |

Nên bổ sung các metric vận hành:

| Metric | Kiểu | Mục đích |
|---|---|---|
| **slack_notifications_processing** | Gauge | Số job worker đang xử lý |
| **slack_notification_send_attempts_total** | Counter | Số lần gọi Slack, chia theo kết quả attempt |
| **slack_notification_retries_scheduled_total** | Counter | Số lần retry được lên lịch |
| **slack_notification_queue_oldest_age_seconds** | Gauge | Tuổi của notification chờ lâu nhất |
| **slack_notification_queue_wait_seconds** | Timer/Histogram | Thời gian từ lúc enqueue tới attempt đầu hoặc kết quả gửi |
| **slack_notification_send_duration_seconds** | Timer/Histogram | Thời gian một request gửi Slack hoàn tất |
| **slack_notification_terminal_duration_seconds** | Timer/Histogram | Thời gian từ tạo notification tới trạng thái cuối |
| **slack_notification_unknown_total** | Counter | Số attempt có kết quả chưa xác định, ví dụ timeout sau khi request có thể đã tới Slack |

Counter phù hợp với tổng số sự kiện tích lũy; Gauge phù hợp với giá trị hiện tại có thể tăng hoặc giảm. Timer/Histogram giúp quan sát phân phối độ trễ và percentile. Không dùng Counter để biểu diễn số job đang chờ vì số đó phải giảm khi worker hoàn tất công việc.

## 4. Định nghĩa chính xác từng con số

Tên metric chỉ có ích khi mọi instance hiểu giống nhau về thời điểm tăng hoặc giảm.

### Pending

**pending** là số logical notification chưa ở trạng thái terminal. Có thể định nghĩa:

**pending = count(PENDING) + count(RETRY_WAIT)**

Nếu muốn biết backlog đủ điều kiện chạy ngay, đo thêm **eligible_pending** với điều kiện **available_at <= now**. Job retry chưa đến giờ vẫn chiếm backlog tổng nhưng chưa thể được worker gửi.

Không tính **PROCESSING** vào pending nếu dashboard đã có metric riêng cho in-flight. Nếu gộp, phải ghi rõ định nghĩa để tránh cộng trùng.

### Sent

Tăng **sent_total** một lần khi notification chuyển thành **SENT** sau response xác nhận:

- Incoming Webhook: HTTP status thành công và body **ok**.
- Web API: response hợp lệ với **ok: true**.

Không tăng counter khi task mới được đưa vào executor, khi SDK trả về Future hoặc khi worker bắt đầu request.

### Failed

**failed_total** chỉ tăng khi notification kết thúc ở trạng thái **FAILED**, ví dụ lỗi payload không thể tự sửa, credential bị thu hồi hoặc hết chính sách retry. Một attempt timeout rồi được lên lịch retry không phải terminal failure.

Để theo dõi từng lần lỗi, dùng **send_attempts_total** với outcome như **timeout**, **rate_limited**, **permanent_error** hoặc **success**.

### Expired

**expired_total** tăng khi notification đã quá **expires_at** và worker quyết định không gửi nữa. Ví dụ, cảnh báo “đang xử lý” của một ticket có thể không còn giá trị sau khi ticket đã đóng.

Một job đang có request in-flight khi đến **expires_at** không thể được coi là chắc chắn chưa gửi. Cần quy định rõ: expiry chỉ ngăn claim attempt mới; request đã gửi thì vẫn phải xử lý response hoặc ghi trạng thái chưa xác định.

### Deduplicated

**deduplicated_total** tăng khi hệ thống nhận một yêu cầu có idempotency key đã tồn tại và quyết định không tạo thêm notification. Đây là số lần phát hiện bản trùng, không phải số lượng notification bị xóa khỏi queue sau khi đã gửi.

Định nghĩa key theo event/business action. Với Events API có thể dùng **event_id** trong phạm vi app/installation. Với sự kiện nội bộ, dùng event ID ổn định hoặc khóa nghiệp vụ phù hợp. Không dùng timestamp đơn lẻ làm key vì nhiều event có thể phát sinh cùng giây.

## 5. Đo attempt và kết quả lỗi riêng

Mỗi lần worker gọi Slack nên ghi đúng một outcome attempt. Có thể chuẩn hóa lỗi thành một tập giá trị nhỏ:

| Outcome | Ví dụ | Ý nghĩa |
|---|---|---|
| **success** | Webhook **200 ok**, Web API **ok: true** | Slack xác nhận |
| **rate_limited** | HTTP 429 | Chờ theo **Retry-After** |
| **timeout** | Client hết thời gian chờ | Kết quả có thể chưa xác định |
| **network_error** | DNS, TLS hoặc kết nối bị ngắt | Có thể retry theo chính sách |
| **server_error** | HTTP 5xx | Lỗi tạm thời |
| **permanent_error** | Payload sai, thiếu scope, channel không hợp lệ | Cần sửa cấu hình/nội dung hoặc kết thúc |
| **unknown** | Response không phân loại được | Giữ dữ liệu chẩn đoán và xử lý thận trọng |

Nên có thêm **error_category** với cardinality thấp như **payload**, **auth**, **permission**, **destination**, **rate_limit**, **network**, **server** và **unknown**. Không đưa nguyên văn response body hoặc exception message làm metric label.

Một notification có thể có nhiều attempt lỗi và một attempt thành công. Vì vậy, dashboard nên hiển thị song song:

- Số notification terminal thành công/thất bại.
- Tổng số attempt và tỷ lệ attempt thành công.
- Số job đang retry và số lần retry trung bình.

Hai tỷ lệ này trả lời hai câu hỏi khác nhau. Tỷ lệ attempt lỗi có thể cao trong khi tỷ lệ notification cuối cùng thành công vẫn tốt, nếu retry đang phục hồi được lỗi tạm thời.

## 6. Gắn metric vào các điểm chuyển trạng thái

Hãy ghi nhận metric tại service sở hữu vòng đời notification, không rải các lệnh tăng counter tùy tiện trong controller, renderer và Slack adapter.

Một luồng gửi mẫu:

1. **Enqueue:** insert notification hoặc phát hiện idempotency key trùng.
2. **Claim:** chuyển job sang **PROCESSING**, cập nhật gauge pending/processing.
3. **Attempt start:** tăng số attempt và bắt đầu timer.
4. **Attempt result:** tăng counter outcome và ghi duration.
5. **Retry:** nếu lỗi tạm thời, chuyển **RETRY_WAIT**, tăng retry scheduled.
6. **Success:** nếu Slack xác nhận, chuyển **SENT** và tăng sent total.
7. **Permanent failure:** chuyển **FAILED** và tăng failed total.
8. **Expiry:** job chưa gửi quá hạn, chuyển **EXPIRED** và tăng expired total.

Các thao tác cập nhật trạng thái cần kiểm tra kết quả compare-and-set/transaction. Chỉ tăng terminal counter nếu transition thực sự đổi trạng thái từ non-terminal sang terminal. Nếu worker retry cập nhật cùng một record đã **SENT**, không tăng **sent_total** lần thứ hai.

## 7. Ví dụ instrument bằng Micrometer

Spring Boot Actuator thường tích hợp Micrometer và cung cấp **MeterRegistry**. Ví dụ sau minh họa cách đăng ký counter, timer và gauge. Các tag được chọn từ enum hoặc tập giá trị cố định:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicLong;

@Component
public class SlackNotificationMetrics {
    private final MeterRegistry registry;
    private final AtomicLong pending = new AtomicLong();
    private final AtomicLong processing = new AtomicLong();
    private final AtomicLong oldestPendingAgeSeconds = new AtomicLong();

    public SlackNotificationMetrics(MeterRegistry registry) {
        this.registry = registry;

        Gauge.builder(
                "slack.notifications.pending",
                pending,
                AtomicLong::get)
            .description("Logical notifications waiting to be sent")
            .register(registry);

        Gauge.builder(
                "slack.notifications.processing",
                processing,
                AtomicLong::get)
            .description("Notifications currently claimed by workers")
            .register(registry);

        Gauge.builder(
                "slack.notification.queue.oldest.age.seconds",
                oldestPendingAgeSeconds,
                AtomicLong::get)
            .description("Age in seconds of the oldest non-terminal queued notification")
            .register(registry);
    }

    public void recordDeduplicated() {
        registry.counter("slack.notifications.deduplicated").increment();
    }

    public void recordSent() {
        registry.counter("slack.notifications.sent").increment();
    }

    public void recordExpired() {
        registry.counter("slack.notifications.expired").increment();
    }

    public void recordTerminalFailure(String category) {
        registry.counter(
            "slack.notifications.failed",
            "category",
            safeCategory(category)
        ).increment();
    }

    public Timer.Sample startAttempt() {
        return Timer.start(registry);
    }

    public void recordAttempt(
            Timer.Sample sample,
            String outcome,
            String errorCategory) {

        Timer timer = Timer.builder("slack.notification.send.duration")
            .tag("outcome", safeOutcome(outcome))
            .tag("error_category", safeCategory(errorCategory))
            .register(registry);
        sample.stop(timer);

        registry.counter(
            "slack.notification.send.attempts",
            "outcome",
            safeOutcome(outcome),
            "error_category",
            safeCategory(errorCategory)
        ).increment();
    }

    public void updateQueueSnapshot(
            long pendingCount,
            long processingCount,
            long oldestAgeSeconds) {
        pending.set(Math.max(0, pendingCount));
        processing.set(Math.max(0, processingCount));
        oldestPendingAgeSeconds.set(Math.max(0, oldestAgeSeconds));
    }

    private String safeOutcome(String value) {
        if (value == null) {
            return "unknown";
        }
        return switch (value) {
            case "success", "rate_limited", "timeout", "network_error",
                 "server_error", "permanent_error", "unknown" -> value;
            default -> "unknown";
        };
    }

    private String safeCategory(String value) {
        if (value == null) {
            return "unknown";
        }
        return switch (value) {
            case "payload", "auth", "permission", "destination",
                 "rate_limit", "network", "server", "unknown" -> value;
            default -> "unknown";
        };
    }
}
~~~

Tên metric Micrometer dùng dấu chấm; Prometheus registry chuyển sang dạng tên phù hợp với quy ước Prometheus. Ví dụ trên chỉ là lớp instrument. Service xử lý queue phải gọi các phương thức sau khi transaction/state transition tương ứng đã thành công.

Không dùng **recordTerminalFailure** cho mọi exception. Chỉ gọi khi notification thực sự chuyển sang **FAILED**. Với lỗi có thể retry, chỉ ghi attempt outcome và retry scheduled.

## 8. Cập nhật gauge từ queue một cách an toàn

Gauge phản ánh giá trị hiện tại, vì vậy có thể lấy từ snapshot của database hoặc broker. Không nên chạy một truy vấn SQL nặng mỗi lần Prometheus scrape endpoint metrics.

Một cách triển khai:

- Một scheduled task chạy theo chu kỳ, ví dụ mỗi 10–30 giây.
- Truy vấn số job theo status và thời điểm **available_at**.
- Tính tuổi của job non-terminal cũ nhất.
- Cập nhật các **AtomicLong** được giữ ổn định trong metrics bean.
- Đặt timeout và theo dõi lỗi của snapshot task.

Nếu snapshot query lỗi, đừng âm thầm đặt gauge về 0 vì dashboard sẽ hiểu nhầm queue rỗng. Giữ giá trị cuối cùng và xuất thêm metric **slack.notification.queue.snapshot.success** hoặc timestamp lần refresh cuối để người vận hành biết dữ liệu đã cũ.

Ví dụ truy vấn SQL khái niệm:

~~~sql
SELECT
    SUM(CASE WHEN status IN ('PENDING', 'RETRY_WAIT') THEN 1 ELSE 0 END)
        AS pending_count,
    SUM(CASE WHEN status = 'PROCESSING' THEN 1 ELSE 0 END)
        AS processing_count,
    MIN(CASE
        WHEN status IN ('PENDING', 'RETRY_WAIT') THEN created_at
        ELSE NULL
    END) AS oldest_pending_created_at
FROM notification_outbox;
~~~

Tên bảng/cột tùy schema. Nếu có nhiều workspace hoặc queue partition, có thể nhóm theo một dimension đã được giới hạn và có ý nghĩa vận hành. Tránh tải toàn bộ payload vào bộ nhớ chỉ để đếm số job.

### Lưu ý khi chạy nhiều instance

Nếu mọi pod cùng truy vấn một queue database toàn cục và mỗi pod xuất cùng một giá trị pending, Prometheus sẽ scrape cùng một con số nhiều lần. Dùng **sum** trên các pod khi đó sẽ nhân backlog theo số replica.

Chọn một trong các cách:

- Chạy một metrics exporter/collector chuyên trách cho queue toàn cục.
- Chỉ một leader được phép công bố gauge toàn cục.
- Dùng phép tổng hợp **max** cho các bản sao cùng phản ánh một snapshot toàn cục.
- Nếu mỗi pod quản lý một partition riêng, xuất gauge riêng theo partition và cộng các partition không chồng lặp.

Phải biết gauge là global hay per-instance trước khi viết PromQL. Counter attempt thường là per-instance và có thể cộng qua các instance; gauge global được lặp trên mỗi pod thì không được cộng.

## 9. Đếm dedupe đúng tại điểm enqueue

Dedupe nên dựa trên unique constraint bền vững, không chỉ dựa vào cache trong bộ nhớ. Ví dụ:

~~~sql
CREATE UNIQUE INDEX uq_notification_event
ON notification_outbox (app_id, event_id);
~~~

Khi enqueue:

1. Tạo event ID/idempotency key ổn định.
2. Thử insert notification trong transaction.
3. Nếu insert thành công, ghi nhận notification mới.
4. Nếu vi phạm unique constraint đúng key, xác định là duplicate và không tạo job mới.
5. Tăng **deduplicated_total** một lần cho lần nhận trùng đó.

Phân biệt duplicate do Slack retry với duplicate do business producer phát cùng event hai lần nếu cần điều tra. Có thể dùng **dedupe_source** với tập giá trị nhỏ như **slack_retry**, **business_event** hoặc **consumer_redelivery**.

Không tăng dedupe counter chỉ vì hai message có text giống nhau. Hai cảnh báo khác event ID có thể có nội dung giống nhau nhưng đều hợp lệ. Dedupe dựa trên identity của event/action, không dựa trên so sánh text.

## 10. Đo expiry và xử lý job đã hết hạn

Notification thường có **expires_at** hoặc **max_age**. Worker kiểm tra expiry trước khi claim hoặc ngay trước khi bắt đầu request:

- Nếu job đã hết hạn và chưa gửi, chuyển sang **EXPIRED**.
- Nếu job vẫn hợp lệ, claim rồi gửi.
- Nếu job đã có request in-flight khi hết hạn, không thể kết luận Slack chưa nhận; xử lý response và ghi trạng thái thực tế.

Chỉ một worker được phép chuyển job sang **EXPIRED** bằng transaction/conditional update. Nếu nhiều worker cùng nhìn thấy **expires_at** đã qua, chỉ transition đầu tiên tăng counter. Các worker còn lại đọc trạng thái terminal và bỏ qua.

Có thể thêm **expired_reason** với các giá trị giới hạn như **ttl_elapsed**, **superseded** hoặc **business_cancelled**. Không dùng exception message tùy ý làm label. Metric expired tăng khi trạng thái được commit, không phải mỗi lần scheduler phát hiện job cũ.

Nếu thông báo bị thay thế bởi một trạng thái mới hơn, có thể dùng trạng thái **EXPIRED** hoặc **CANCELLED** theo mô hình nghiệp vụ. Hãy giữ metric riêng nếu cần phân biệt hết TTL với bị hủy chủ động; không gộp cả hai rồi gọi chung là timeout.

## 11. Đo retry và phân biệt lỗi tạm thời với lỗi cuối

Một notification có thể đi qua chuỗi:

~~~text
PENDING
  -> PROCESSING
  -> RETRY_WAIT (timeout)
  -> PROCESSING
  -> RETRY_WAIT (429)
  -> PROCESSING
  -> SENT
~~~

Trong chuỗi trên:

- **send_attempts_total** tăng 3 lần.
- **retries_scheduled_total** tăng 2 lần.
- **sent_total** tăng 1 lần.
- **failed_total** không tăng.
- **pending** tăng/giảm theo các trạng thái chờ và claim.

Nếu lần cuối hết số lần thử và chuyển **FAILED**, chỉ khi đó **failed_total** tăng. Có thể theo dõi **attempts_per_notification** bằng cách lưu attempt count trong record và tạo histogram khi job kết thúc.

Đối với HTTP 429, ghi outcome **rate_limited**, lưu **Retry-After** vào lịch retry và theo dõi số lần rate limit theo workspace/method bằng dimension có giới hạn. Không tạo label từ URL, channel ID tùy ý hoặc token.

## 12. Không để counter bị tăng hai lần khi worker retry cập nhật

Metrics trong JVM là trạng thái quan sát, không phải transaction store. Nếu worker commit **SENT**, process chết trước khi tăng counter, database đã đúng nhưng counter có thể thiếu một đơn vị. Ngược lại, nếu tăng counter trước commit rồi transaction rollback, counter có thể thừa.

Để tránh sai lệch ở mức logic:

- Thực hiện state transition bằng conditional update hoặc transaction.
- Chỉ phát metric sau khi biết transition đã thành công.
- Chỉ tăng terminal counter khi old state non-terminal và new state terminal.
- Với xử lý cần số liệu kiểm toán chính xác, ghi transition vào bảng event/audit cùng transaction rồi tổng hợp metric từ bảng đó.

Không cố dùng một Prometheus Counter như nguồn dữ liệu tài chính hoặc báo cáo chính xác tuyệt đối. Counter có thể reset khi process restart và có thể lệch một lượng nhỏ nếu process dừng đúng thời điểm giữa commit và instrument. Database/outbox audit là nguồn sự thật; metrics phục vụ vận hành nhanh.

Nếu cần bảo đảm cập nhật thống kê bền vững, dùng transactional outbox cho state transition và một consumer cập nhật aggregate. Consumer đó cũng cần idempotency theo transition ID để không cộng trùng khi replay.

## 13. Tránh cardinality cao và rò rỉ dữ liệu qua label

Prometheus tạo một time series cho mỗi tổ hợp metric name và label values. Nếu thêm event ID, user ID, channel ID hoặc webhook URL làm label, số series có thể tăng theo từng notification và làm hệ thống metrics quá tải.

Nên dùng các label hữu hạn:

- **result**: success, retryable_error, permanent_error, unknown.
- **error_category**: payload, auth, permission, destination, rate_limit, network, server, unknown.
- **transport**: incoming_webhook, web_api.
- **destination_type**: channel, thread, dm.
- **priority**: critical, high, normal, low.
- **environment**: dev, staging, production.

Tránh các label sau:

- Event ID, notification ID, attempt ID.
- User ID, email, channel ID tùy ý.
- Raw workspace name hoặc tenant identifier có số lượng lớn.
- Raw Slack error body hoặc exception text.
- Webhook URL, token hoặc bất kỳ secret nào.

Nếu cần điều tra một event cụ thể, dùng structured log hoặc trace với correlation ID đã làm sạch. Metrics trả lời xu hướng tổng hợp; logs/traces trả lời chi tiết từng request.

## 14. Ví dụ PromQL cho dashboard

Các truy vấn dưới đây giả định metric đã được export dưới dạng Prometheus tương ứng. Tên thực tế có thể khác theo naming convention của registry.

### Pending hiện tại

~~~promql
sum(slack_notifications_pending)
~~~

Chỉ dùng **sum** khi mỗi time series đại diện một partition/per-instance queue không chồng lặp. Nếu mọi pod cùng xuất snapshot toàn cục, dùng **max(...)** hoặc một exporter duy nhất để tránh nhân số.

### Tốc độ gửi thành công

~~~promql
sum(rate(slack_notifications_sent_total[5m]))
~~~

Đây là tốc độ logical notification được Slack xác nhận mỗi giây trong cửa sổ năm phút.

### Tốc độ terminal failure

~~~promql
sum(rate(slack_notifications_failed_total[5m]))
~~~

Nếu cần chia theo nhóm lỗi:

~~~promql
sum by (category) (
  rate(slack_notifications_failed_total[5m])
)
~~~

### Attempt error ratio

~~~promql
sum(rate(slack_notification_send_attempts_total{outcome!="success"}[5m]))
/
clamp_min(
  sum(rate(slack_notification_send_attempts_total[5m])),
  1e-9
)
~~~

Đây là tỷ lệ attempt không thành công, bao gồm cả lỗi sẽ retry. Nó không phải tỷ lệ logical notification cuối cùng thất bại.

### Notification expiry và duplicate

~~~promql
sum(increase(slack_notifications_expired_total[1h]))
~~~

~~~promql
sum(increase(slack_notifications_deduplicated_total[1h]))
~~~

### Tuổi của job chờ lâu nhất

~~~promql
max(slack_notification_queue_oldest_age_seconds)
~~~

Đặt dashboard có cả pending count và oldest age. Queue có 1.000 job vừa được tạo có thể ít đáng lo hơn queue chỉ có 10 job nhưng đã chờ vài giờ.

## 15. Thiết kế dashboard theo câu hỏi vận hành

Một dashboard hữu ích có thể chia thành bốn vùng:

| Vùng | Biểu đồ/giá trị | Câu hỏi |
|---|---|---|
| Backlog | Pending, processing, oldest age, eligible pending | Có đang ùn tắc không? |
| Delivery | Sent rate, terminal failure rate, send latency | Slack có đang nhận message ổn định không? |
| Retry/errors | Attempt outcomes, 429, timeout, error category, retries scheduled | Vì sao worker phải thử lại? |
| Data quality | Expired, deduplicated, unknown delivery | Có thông báo lỗi thời, trùng hoặc chưa xác định kết quả không? |

Nên có bộ lọc environment, transport, priority và destination type. Giữ số lượng lựa chọn có kiểm soát để dashboard dễ đọc và không tạo label cardinality không cần thiết.

Đặt bảng top error category và xu hướng theo thời gian. Nếu **pending** tăng cùng **rate_limited**, nguyên nhân có thể là tốc độ gửi vượt giới hạn Slack. Nếu **pending** tăng nhưng attempt thấp, worker có thể không claim được job. Nếu **expired** tăng, notification đang nằm trong queue lâu hơn thời gian hữu ích.

## 16. Cảnh báo dựa trên backlog và kết quả cuối

Không cảnh báo chỉ dựa vào một counter tăng. Hãy kết hợp số lượng, tuổi backlog và thời gian duy trì:

| Điều kiện ví dụ | Ý nghĩa | Phản ứng |
|---|---|---|
| Oldest pending age vượt 5 phút liên tục | Queue có job chờ lâu | Kiểm tra worker, rate limit và broker/database |
| Pending tăng liên tục trong 10 phút | Throughput thấp hơn tốc độ enqueue | Xác định bottleneck trước khi scale worker |
| Terminal failure rate vượt ngưỡng | Nhiều notification kết thúc lỗi | Phân loại auth, payload, destination và network |
| HTTP 429 tăng mạnh | Gửi vượt rate limit | Giảm concurrency và tôn trọng Retry-After |
| Expired tăng đột biến | Cảnh báo đến muộn hoặc TTL quá ngắn | Kiểm tra queue age, retry policy và expiry rule |
| Duplicate tăng đột biến | Producer/retry có thể đang lặp | Kiểm tra event ID, consumer redelivery và upstream |
| Unknown delivery tăng | Nhiều request timeout sau khi có thể đã được nhận | Đối soát trước khi redrive để tránh message trùng |

Các ngưỡng 5 phút và 10 phút chỉ là ví dụ. Chọn ngưỡng theo mức độ khẩn cấp, SLA nội bộ, tốc độ phát sinh event và thời gian người nhận còn có thể hành động.

## 17. Định nghĩa SLI/SLO cho notification

Nếu cần đo chất lượng dịch vụ, xác định SLI dựa trên logical notification và deadline nghiệp vụ. Ví dụ:

**Delivery-within-deadline ratio** = số notification được Slack xác nhận trước deadline / tổng notification đủ điều kiện gửi trong kỳ.

Không đưa notification đã deduplicated vào mẫu số nếu đó là event retry của một notification đã có. Quy định rõ cách xử lý **EXPIRED**, **CANCELLED** và **FAILED**:

- Nếu notification hết hạn do queue chậm, có thể tính là không đạt SLO.
- Nếu bị hủy chủ động vì nghiệp vụ đã thay đổi, có thể loại khỏi mẫu số theo chính sách.
- Nếu lỗi cấu hình làm không gửi được, thường vẫn tính là không đạt.
- Nếu kết quả **UNKNOWN**, cần quy tắc riêng và đối soát trước khi kết luận.

Lưu thời điểm **created_at**, **sent_at**, **expires_at** và outcome trong database để tính SLI chính xác. Prometheus counters có thể dùng để theo dõi xu hướng, còn báo cáo SLO chính thức nên truy vấn nguồn dữ liệu bền vững.

## 18. Quy trình điều tra khi metric bất thường

### Pending tăng nhưng send attempts không tăng

Kiểm tra worker có chạy không, lease có bị giữ mãi không, consumer có đọc queue không và scheduler có đang dừng. Xem **processing** và oldest age để biết job bị kẹt ở bước nào.

### Attempt tăng nhưng sent không tăng

Nhóm outcome để xem lỗi tập trung ở 429, timeout, auth, permission hay payload. Nếu 429 tăng, giảm concurrency theo workspace/method và kiểm tra retry schedule. Nếu auth hoặc permission tăng, sửa installation/scope thay vì tăng số worker.

### Failed tăng nhưng attempt error thấp

Kiểm tra job bị chuyển **FAILED** do business rule, expiry policy hoặc số lần retry tối đa. Xác nhận terminal transition chỉ được tính một lần.

### Expired tăng

So sánh queue age với TTL. Kiểm tra job có bị retry quá lâu, worker có bị thiếu capacity hoặc destination bị cấu hình sai khiến job chờ sửa. Xem xét TTL theo loại notification; cảnh báo sự cố và báo cáo định kỳ không nhất thiết có cùng thời hạn.

### Deduplicated tăng

Kiểm tra producer phát event lặp, Slack retry do endpoint phản hồi chậm, broker redelivery hoặc consumer commit offset sai thời điểm. Duplicate có thể là cơ chế bảo vệ đang hoạt động đúng; chỉ coi là lỗi khi tỷ lệ tăng bất thường hoặc cùng một business event được tạo lặp ở nguồn.

## 19. Kiểm thử metric và trạng thái

Kiểm thử service và repository bằng test database hoặc test container phù hợp; dùng Micrometer **SimpleMeterRegistry** cho unit test metric:

1. Enqueue mới làm pending tăng đúng một.
2. Enqueue cùng idempotency key không tạo job mới và dedupe tăng một.
3. Claim job làm pending giảm và processing tăng.
4. Slack response thành công làm sent tăng đúng một.
5. Attempt timeout rồi retry không làm failed terminal tăng.
6. Retry được lên lịch làm retry counter tăng và job về **RETRY_WAIT**.
7. Hết số lần thử làm failed tăng đúng một.
8. Job quá **expires_at** chuyển **EXPIRED** và expired tăng đúng một.
9. Hai worker cùng hoàn tất một job không làm sent/failed tăng hai lần.
10. Worker crash giữa commit và metric update không làm database state sai; báo cáo bền vững vẫn truy vấn được từ audit.
11. Outcome/error category ngoài allowlist được ánh xạ về **unknown**.
12. Không có event ID, user ID, channel ID hoặc secret trong metric labels.
13. Snapshot query lỗi không làm pending gauge về 0 giả.
14. Nhiều pod xuất global gauge không bị cộng nhân theo replica.
15. Histogram duration ghi nhận đúng attempt và logical delivery duration.

Ví dụ unit test cho counter:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SlackNotificationMetricsTest {
    @Test
    void recordsDeduplicationOncePerDuplicateDecision() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        SlackNotificationMetrics metrics =
            new SlackNotificationMetrics(registry);

        metrics.recordDeduplicated();

        assertEquals(
            1.0,
            registry.get("slack.notifications.deduplicated")
                .counter()
                .count()
        );
    }
}
~~~

Test này kiểm tra instrument counter. Các test state transition phải gọi service/repository thật để chứng minh một notification chỉ có một kết quả terminal dù nhiều worker cạnh tranh.

## 20. Checklist metric cho Slack notification

- [ ] Phân biệt logical notification với send attempt.
- [ ] Pending gauge tính **PENDING** và **RETRY_WAIT** theo định nghĩa đã công bố.
- [ ] Sent counter chỉ tăng sau response xác nhận của Slack.
- [ ] Failed counter chỉ tăng khi notification terminal.
- [ ] Expired counter chỉ tăng khi transition sang **EXPIRED** được commit.
- [ ] Deduplicated counter tăng tại điểm chặn idempotency key trùng.
- [ ] Attempt outcome và retry scheduled được đo riêng.
- [ ] Có oldest pending age và latency histogram.
- [ ] Error category và outcome dùng tập label hữu hạn.
- [ ] Không dùng ID, email, URL, token hoặc raw exception làm metric label.
- [ ] Gauge global không bị cộng lặp qua nhiều pod.
- [ ] Snapshot lỗi không biến gauge thành 0 giả.
- [ ] State transition được bảo vệ bằng transaction/conditional update.
- [ ] Database/audit là nguồn sự thật cho báo cáo chính xác.
- [ ] Dashboard có backlog, delivery, retry/errors, expiry và dedupe.
- [ ] Alert kết hợp queue age, tốc độ enqueue và kết quả gửi.
- [ ] Đã test duplicate, expiry, retry và worker cạnh tranh.

Đo đúng vòng đời notification giúp phân biệt queue đang chậm, Slack đang từ chối request, notification đã lỗi thời và event trùng đã được chặn. Hãy dùng durable state làm nguồn sự thật, Micrometer/Prometheus để quan sát xu hướng, và định nghĩa counter tại đúng thời điểm chuyển trạng thái. Khi tách logical notification khỏi send attempt, dashboard sẽ phản ánh cả chất lượng giao hàng lẫn sức khỏe của worker.

## Tài liệu tham khảo

- [Micrometer: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Spring Boot Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus: Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus: Naming and labels](https://prometheus.io/docs/practices/naming/)
