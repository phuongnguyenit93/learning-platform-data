# Worker đọc outbox hoặc hàng đợi và điều phối gửi

Trong hệ thống thông báo Slack cho Java/Spring, không nên để luồng nghiệp vụ phải chờ Slack phản hồi mỗi khi phát sinh sự kiện. Một đơn hàng được xác nhận, một deployment hoàn tất hoặc một incident thay đổi trạng thái cần được ghi nhận bền vững trước; việc gửi thông báo có thể diễn ra ở worker riêng.

Worker đọc công việc từ **outbox** hoặc **message queue**, chọn đúng transport và đích nhận, dựng payload, gửi qua Incoming Webhooks hoặc Web API, sau đó cập nhật trạng thái. Nó cũng chịu trách nhiệm retry, tuân thủ rate limit, tránh xử lý trùng và đưa các lỗi không thể tự phục hồi vào luồng xử lý vận hành.

Bài học này trình bày cách thiết kế worker gửi Slack có thể mở rộng trong ứng dụng Java/Spring. Trọng tâm là ranh giới giao dịch, cơ chế claim công việc an toàn, điều phối nhiều transport và quản lý trạng thái gửi trong điều kiện lỗi mạng hoặc worker dừng đột ngột.

## 1. Vì sao cần worker gửi thông báo riêng?

Nếu gọi Slack trực tiếp trong request nghiệp vụ, thời gian phản hồi của ứng dụng phụ thuộc vào mạng và dịch vụ Slack. Khi Slack chậm hoặc rate limit, request của người dùng có thể kéo dài hoặc thất bại dù giao dịch nghiệp vụ đã hoàn tất.

Ví dụ, một giao dịch cập nhật incident có thể cần:

1. Lưu trạng thái incident vào database.
2. Ghi nhận sự kiện cần thông báo.
3. Trả kết quả cho luồng nghiệp vụ.
4. Worker đọc sự kiện và gửi thông báo Slack.
5. Worker lưu kết quả gửi hoặc lên lịch thử lại.

Worker tạo ranh giới giữa nghiệp vụ và dịch vụ thông báo. Database hoặc broker lưu công việc; worker xử lý việc giao nhận bên ngoài theo chính sách riêng.

Những lợi ích chính:

- **Giảm độ trễ của request nghiệp vụ**: luồng chính không phải chờ Slack.
- **Không mất thông báo khi ứng dụng restart**: công việc đã được lưu bền vững có thể tiếp tục sau khi ứng dụng khởi động lại.
- **Retry có kiểm soát**: lỗi tạm thời không buộc người dùng thực hiện lại giao dịch.
- **Điều tiết tải**: worker kiểm soát tốc độ gửi theo workspace và API method.
- **Quan sát được**: có thể theo dõi số job chờ, job lỗi, thời gian chờ và tỷ lệ gửi thành công.

Worker không làm Slack trở thành hệ thống giao nhận đồng bộ hoặc bảo đảm tuyệt đối một lần gửi. Nó tạo ra một quy trình có trạng thái, có thể phục hồi và truy vết.

## 2. Phân biệt outbox và message queue

**Outbox** là bảng trong database nghiệp vụ, lưu sự kiện cần được xử lý bên ngoài. **Message queue** là hệ thống truyền thông điệp giữa producer và consumer, ví dụ broker mà tổ chức đang vận hành.

Hai thành phần có thể dùng riêng hoặc kết hợp:

| Mô hình | Luồng xử lý | Khi phù hợp |
|---|---|---|
| Worker poll outbox | Nghiệp vụ ghi outbox; worker đọc trực tiếp database | Hệ thống nhỏ hoặc muốn giảm hạ tầng |
| Queue consumer | Producer publish job; worker consume từ broker | Có sẵn broker và cần mở rộng consumer |
| Transactional outbox + relay | Nghiệp vụ ghi outbox trong transaction; relay publish job ID; worker xử lý | Cần độ tin cậy giữa database và broker |
| Queue + trạng thái delivery trong DB | Queue vận chuyển job; database giữ trạng thái nghiệp vụ và kết quả gửi | Cần retry, audit và truy vấn trạng thái |

Không có transaction phân tán mặc định giữa database nghiệp vụ và Slack. Cũng không nên giả định một lần ghi database và một lần publish broker luôn cùng thành công nếu chúng nằm ngoài cùng một transaction.

### 2.1. Transactional outbox

Khi nghiệp vụ thay đổi trạng thái, ghi cả thay đổi nghiệp vụ và bản ghi outbox trong cùng một database transaction:

~~~text
Business transaction
       |
       +--> UPDATE incident
       |
       +--> INSERT notification_outbox
                    |
                    v
              COMMIT cùng nhau
~~~

Nếu transaction rollback, cả cập nhật nghiệp vụ và sự kiện thông báo đều không tồn tại. Nếu commit thành công, worker có thể đọc sự kiện sau đó.

Ví dụ:

~~~java
@Service
public class IncidentService {
    private final IncidentRepository incidents;
    private final OutboxRepository outbox;

    public IncidentService(
            IncidentRepository incidents,
            OutboxRepository outbox
    ) {
        this.incidents = incidents;
        this.outbox = outbox;
    }

    @Transactional
    public void resolveIncident(String incidentId) {
        Incident incident = incidents.findById(incidentId)
            .orElseThrow();

        incident.resolve();

        outbox.save(NotificationOutboxEvent.forIncidentResolved(
            incident.getId(),
            incident.getVersion()
        ));
    }
}
~~~

`NotificationOutboxEvent` nên lưu dữ liệu nghiệp vụ cần thiết hoặc tham chiếu ổn định để worker dựng thông báo. Không gọi Slack bên trong transaction này. Một HTTP call chậm có thể giữ lock database và làm transaction kéo dài.

### 2.2. Dùng broker sau outbox

Khi hệ thống cần broker, một relay đọc outbox chưa publish và gửi message vào queue. Message nên chứa định danh job hoặc event, ví dụ:

~~~json
{
  "eventId": "evt-01JABCDEF",
  "notificationId": "ntf-01JXYZ123",
  "eventType": "INCIDENT_RESOLVED",
  "createdAt": "2026-12-13T10:15:00Z"
}
~~~

Worker nhận ID rồi tải payload và trạng thái từ database. Cách này giúp queue message nhỏ, tránh đưa bot token, webhook URL hoặc nội dung nhạy cảm vào broker ngoài phạm vi cần thiết.

Relay có thể publish thành công nhưng crash trước khi đánh dấu outbox là đã publish. Vì vậy, cùng một job có thể xuất hiện nhiều lần trong queue. Consumer cần idempotency; không dựa vào giả định queue chỉ giao đúng một lần.

## 3. Thiết kế bản ghi công việc gửi Slack

Một job gửi nên có định danh riêng, liên kết với sự kiện nghiệp vụ và lưu đủ thông tin để worker xử lý độc lập.

Ví dụ schema tối giản:

~~~sql
CREATE TABLE slack_notification_job (
    id BIGINT PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL UNIQUE,
    event_id VARCHAR(64) NOT NULL,
    workspace_id VARCHAR(32) NOT NULL,
    destination_key VARCHAR(128) NOT NULL,
    transport VARCHAR(24) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMP NOT NULL,
    lease_owner VARCHAR(64),
    lease_until TIMESTAMP,
    last_error_code VARCHAR(64),
    last_error_at TIMESTAMP,
    slack_message_ts VARCHAR(32),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

Ý nghĩa các trường:

- **notification_id**: ID duy nhất của công việc gửi, dùng để chống tạo job trùng.
- **event_id**: liên kết với sự kiện nghiệp vụ nguồn.
- **workspace_id**: chọn đúng Slack installation và credential.
- **destination_key**: khóa cấu hình đích gửi; không nhất thiết lưu tên channel hiển thị.
- **transport**: chọn Web API hoặc Incoming Webhook.
- **payload_json**: dữ liệu cần dựng/gửi, không chứa token hoặc webhook secret.
- **status**: trạng thái hiện tại của job.
- **attempt_count**: số lần worker đã thực hiện gửi.
- **available_at**: thời điểm job đủ điều kiện được xử lý tiếp.
- **lease_owner/lease_until**: quyền xử lý tạm thời của worker.
- **last_error_code/last_error_at**: thông tin lỗi đã làm sạch.
- **slack_message_ts**: timestamp Slack trả về nếu API response cung cấp.

Nếu một sự kiện phải gửi tới nhiều channel, nên tạo một delivery job cho mỗi đích. Khi đó có thể theo dõi thành công/thất bại độc lập và tránh việc một channel lỗi làm mất trạng thái các channel khác.

Không lưu bot token hoặc Incoming Webhook URL trong payload job. Worker nên lấy credential từ secret store hoặc installation repository bằng `workspace_id` và transport đã xác thực.

## 4. Mô hình trạng thái của job

Worker cần cập nhật trạng thái rõ ràng để biết job nào có thể gửi, job nào đang được xử lý và job nào cần con người can thiệp.

Một state machine gợi ý:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: claim
    RETRY_WAIT --> PROCESSING: đến available_at
    PROCESSING --> SENT: Slack xác nhận thành công
    PROCESSING --> RETRY_WAIT: lỗi tạm thời / rate limit
    PROCESSING --> BLOCKED: lỗi quyền hoặc đích
    PROCESSING --> FAILED: lỗi vĩnh viễn / hết retry
    PROCESSING --> UNKNOWN: timeout không rõ kết quả
    UNKNOWN --> SENT: đối soát thành công
    UNKNOWN --> RETRY_WAIT: quyết định thử lại
    BLOCKED --> PENDING: cấu hình đã được sửa
~~~

| Trạng thái | Ý nghĩa | Worker được làm gì? |
|---|---|---|
| `PENDING` | Job mới, chưa gửi | Claim và xử lý |
| `PROCESSING` | Một worker đang giữ lease | Worker sở hữu lease tiếp tục xử lý |
| `RETRY_WAIT` | Đang chờ thời điểm thử lại | Chỉ claim khi đến `available_at` |
| `SENT` | Slack xác nhận gửi thành công | Không gửi lại |
| `BLOCKED` | Thiếu quyền, thiếu đích hoặc cần can thiệp | Chờ sửa cấu hình/quyền |
| `FAILED` | Lỗi vĩnh viễn hoặc vượt chính sách retry | Chuyển DLQ/luồng vận hành |
| `UNKNOWN` | Không xác định được Slack đã nhận hay chưa | Đối soát trước khi quyết định |

Các tên trạng thái là mô hình nội bộ. Có thể dùng trạng thái khác nếu vẫn thể hiện được cùng ý nghĩa và chuyển trạng thái có kiểm soát.

Phân biệt `FAILED` với `BLOCKED`: `FAILED` là job không thể tự tiếp tục theo chính sách hiện tại; `BLOCKED` có thể được mở lại sau khi quản trị viên sửa scope, membership hoặc routing. `UNKNOWN` cần thiết khi timeout khiến kết quả gửi không chắc chắn.

## 5. Claim job an toàn khi có nhiều worker

Khi chạy nhiều instance Spring Boot, nhiều worker có thể cùng đọc một bảng outbox. Nếu chỉ dùng `SELECT` rồi gửi, hai worker có thể chọn cùng một dòng và gửi trùng.

Cần một cơ chế claim nguyên tử. Với PostgreSQL, có thể dùng `FOR UPDATE SKIP LOCKED` để mỗi worker khóa các dòng khác nhau trong transaction ngắn:

~~~sql
WITH candidates AS (
    SELECT id
    FROM slack_notification_job
    WHERE status IN ('PENDING', 'RETRY_WAIT')
      AND available_at <= CURRENT_TIMESTAMP
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY available_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_notification_job job
SET status = 'PROCESSING',
    attempt_count = attempt_count + 1,
    lease_owner = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds',
    updated_at = CURRENT_TIMESTAMP
FROM candidates
WHERE job.id = candidates.id
RETURNING job.*;
~~~

Câu lệnh là ví dụ cho PostgreSQL; cú pháp interval và `RETURNING` cần điều chỉnh nếu dùng database khác.

Quy trình claim:

1. Mở transaction ngắn.
2. Chọn các job đến hạn và chưa có lease còn hiệu lực.
3. Khóa dòng và bỏ qua dòng worker khác đang khóa.
4. Gán `PROCESSING`, `lease_owner` và `lease_until`.
5. Commit transaction.
6. Gửi Slack sau khi transaction claim đã kết thúc.

**Không giữ transaction hoặc row lock trong lúc chờ HTTP response của Slack.** Mạng bên ngoài có thể chậm hoặc timeout; giữ lock lâu sẽ làm giảm throughput và gây nghẽn database.

Khi cập nhật kết quả, kiểm tra worker vẫn sở hữu lease:

~~~sql
UPDATE slack_notification_job
SET status = 'SENT',
    slack_message_ts = :message_ts,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id;
~~~

Nếu số dòng được cập nhật bằng 0, worker có thể đã mất lease hoặc job đã được worker khác xử lý. Không ghi đè kết quả mới bằng một worker cũ.

Lease nên dài hơn timeout gửi dự kiến và có thể gia hạn khi xử lý lâu. Một tác vụ phục hồi định kỳ tìm job `PROCESSING` có lease hết hạn, rồi đưa về trạng thái phù hợp sau khi xem xét khả năng request trước đã được Slack nhận hay chưa.

## 6. Cấu trúc worker trong Spring Boot

Worker có thể chạy bằng `@Scheduled` để poll database, hoặc dùng listener của broker. Với mô hình poll outbox, nên tách phần claim transaction khỏi phần gửi mạng.

Ví dụ skeleton:

~~~java
@Component
public class SlackOutboxWorker {
    private final OutboxClaimer claimer;
    private final SlackDeliveryService delivery;
    private final NotificationJobRepository jobs;
    private final RetryPolicy retryPolicy;

    public SlackOutboxWorker(
            OutboxClaimer claimer,
            SlackDeliveryService delivery,
            NotificationJobRepository jobs,
            RetryPolicy retryPolicy
    ) {
        this.claimer = claimer;
        this.delivery = delivery;
        this.jobs = jobs;
        this.retryPolicy = retryPolicy;
    }

    @Scheduled(fixedDelayString =
        "${app.slack.sender.poll-interval:1000}")
    public void poll() {
        var claimed = claimer.claimBatch(20);

        for (var job : claimed) {
            try {
                process(job);
            } catch (RuntimeException ex) {
                log.error("Could not persist delivery result for job {}",
                    job.id(), ex);
            }
        }
    }

    private void process(ClaimedNotification job) {
        SlackDeliveryResult result;
        try {
            result = delivery.send(job);
        } catch (SlackRateLimitedException ex) {
            jobs.scheduleRetry(
                job.id(),
                job.workerId(),
                ex.retryAt(),
                "rate_limited"
            );
            return;
        } catch (SlackBlockedException ex) {
            jobs.markBlocked(
                job.id(),
                job.workerId(),
                ex.safeErrorCode()
            );
            return;
        } catch (SlackPermanentException ex) {
            jobs.markFailed(
                job.id(),
                job.workerId(),
                ex.safeErrorCode()
            );
            return;
        } catch (SlackTemporaryException ex) {
            jobs.scheduleRetry(
                job.id(),
                job.workerId(),
                retryPolicy.nextAttempt(job.attemptCount()),
                ex.safeErrorCode()
            );
            return;
        } catch (SlackDeliveryOutcomeUnknownException ex) {
            jobs.markUnknown(
                job.id(),
                job.workerId(),
                ex.safeErrorCode()
            );
            return;
        }

        jobs.markSent(
            job.id(),
            job.workerId(),
            result.messageTs()
        );
    }
}
~~~

Các kiểu `OutboxClaimer`, `SlackDeliveryService`, `ClaimedNotification`, `SlackDeliveryResult` và exception trong ví dụ là thành phần do ứng dụng định nghĩa. `SlackBlockedException` đại diện lỗi cần sửa quyền hoặc đích; `SlackPermanentException` đại diện lỗi dữ liệu không thể tự sửa bằng retry; `SlackDeliveryOutcomeUnknownException` chỉ dùng khi request có thể đã tới Slack nhưng không nhận được kết quả chắc chắn. Các thao tác repository cập nhật trạng thái cần kiểm tra `workerId`/lease owner như câu SQL trước đó.

Vòng lặp cô lập lỗi theo từng job để một job không làm dừng batch. Nếu cập nhật database thất bại sau khi Slack đã xác nhận gửi, job vẫn ở trạng thái `PROCESSING` cho tới khi lease hết hạn và được đưa qua đối soát; không gửi lại chỉ vì thao tác ghi `SENT` thất bại. Chỉ đánh dấu `UNKNOWN` khi kết quả giao nhận thực sự không xác định.

Bật scheduling trong ứng dụng:

~~~java
@SpringBootApplication
@EnableScheduling
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            NotificationApplication.class,
            args
        );
    }
}
~~~

Ví dụ trên minh họa luồng điều phối, không phải implementation hoàn chỉnh của repository. Trong code thật, cần giới hạn batch, xử lý exception từng job để một job lỗi không làm dừng cả batch, cấu hình thread pool và đặt timeout HTTP.

Không chạy nhiều lần gửi đồng thời trên cùng một `MethodsClient` bằng cách chia sẻ request builder. Tạo request mới cho mỗi job và để SDK quản lý transport dùng chung theo cấu hình.

## 7. Tách logic điều phối khỏi Slack transport

Worker không nên biết chi tiết HTTP của từng cơ chế gửi. Định nghĩa một abstraction cho delivery:

~~~java
public interface SlackSender {
    SlackDeliveryResult send(ClaimedNotification job);
}
~~~

Có thể có hai implementation:

- `SlackWebApiSender`: lấy MethodsClient theo workspace/install ID, gọi `chat.postMessage` và trả message timestamp khi thành công.
- `SlackWebhookSender`: lấy webhook URL từ secret store theo destination key, gửi JSON payload và kiểm tra response `ok`.

Một registry hoặc factory chọn sender dựa trên trường `transport` của job:

~~~java
public class SlackSenderRegistry {
    private final Map<DeliveryTransport, SlackSender> senders;

    public SlackSenderRegistry(
            SlackWebApiSender webApiSender,
            SlackWebhookSender webhookSender
    ) {
        this.senders = Map.of(
            DeliveryTransport.WEB_API, webApiSender,
            DeliveryTransport.INCOMING_WEBHOOK, webhookSender
        );
    }

    public SlackSender get(DeliveryTransport transport) {
        SlackSender sender = senders.get(transport);
        if (sender == null) {
            throw new IllegalArgumentException(
                "Unsupported Slack transport"
            );
        }
        return sender;
    }
}
~~~

`SlackDeliveryService` có thể chịu trách nhiệm resolve workspace, destination key, dựng Block Kit payload, chọn sender và chuẩn hóa kết quả. Worker chỉ cần gọi delivery service rồi chuyển trạng thái job.

Không fallback từ Web API sang Incoming Webhook hoặc ngược lại chỉ vì request đầu tiên thất bại. Hai transport có credential, quyền và đích gửi khác nhau. Fallback chỉ hợp lệ khi được cấu hình và phê duyệt cho đúng sự kiện, workspace và channel.

## 8. Điều phối đích gửi và thứ tự message

Một sự kiện nghiệp vụ có thể cần gửi tới nhiều nơi, chẳng hạn channel vận hành và channel của một service. Mỗi đích nên có delivery record riêng để trạng thái và retry độc lập.

Ví dụ:

~~~text
Incident INC-2026-031
       |
       v
Notification event
       |
       +--> Job A: workspace-1 / #support-alerts
       |
       +--> Job B: workspace-1 / #payment-ops
       |
       +--> Job C: workspace-2 / #customer-ops
~~~

Khi định tuyến:

- Chọn installation theo workspace ID đã xác thực.
- Resolve destination key từ routing table do quản trị cấu hình.
- Kiểm tra transport phù hợp với destination.
- Dùng đúng channel ID cho Web API hoặc webhook key cho Incoming Webhook.
- Nếu thiếu mapping, đánh dấu `BLOCKED` và chờ sửa cấu hình.
- Không tự gửi sang channel có tên gần giống hoặc channel mặc định không liên quan.

Nếu nhiều cập nhật phải đi vào cùng một Slack thread, lưu parent timestamp cùng channel ID và workspace ID. Tất cả reply dùng cùng `thread_ts` của message gốc. Nếu nghiệp vụ yêu cầu thứ tự nghiêm ngặt, phân vùng công việc theo incident/thread hoặc dùng khóa tuần tự theo business reference; `SKIP LOCKED` tự nó không đảm bảo thứ tự toàn cục.

Đối với nhiều cảnh báo độc lập, ưu tiên throughput bằng cách xử lý song song. Đối với cùng một incident, có thể cần tuần tự hóa để thông báo “đã phục hồi” không xuất hiện trước thông báo “đang xử lý”.

## 9. Retry, rate limit và dead-letter handling

Worker phải phân loại lỗi trước khi quyết định retry.

| Kết quả Slack | Hành động worker |
|---|---|
| Web API response `ok=true` | Đánh dấu `SENT`, lưu `ts` |
| Webhook HTTP 200 và body `ok` | Đánh dấu `SENT` |
| HTTP 429 / `ratelimited` | Đọc `Retry-After`, chuyển `RETRY_WAIT` |
| HTTP 5xx hoặc lỗi mạng tạm thời | Retry có giới hạn với exponential backoff và jitter |
| `missing_scope` | `BLOCKED`, chờ cấp quyền |
| `not_in_channel` | `BLOCKED`, chờ bot được mời hoặc đổi đích có phê duyệt |
| `channel_not_found` / `is_archived` | `BLOCKED`, xác minh đích |
| `invalid_payload` / `no_text` | `FAILED`, sửa payload |
| `invalid_auth` / `token_revoked` | `BLOCKED`, sửa credential |
| Timeout không rõ Slack đã nhận chưa | `UNKNOWN`, đối soát trước khi gửi lại |

### 9.1. Exponential backoff

Với lỗi tạm thời, có thể dùng thời gian chờ tăng dần và có giới hạn:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
wait  = delay + randomJitter
~~~

Ví dụ chính sách nội bộ:

| Lần thử lại | Thời gian chờ cơ sở |
|---|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |

Các giá trị trên chỉ là ví dụ. Chọn `maxDelay`, số lần thử và tổng thời gian retry theo mức độ quan trọng của thông báo. Khi Slack trả `Retry-After`, phải ưu tiên thời gian Slack chỉ định thay vì dùng backoff ngắn hơn.

### 9.2. Rate limit theo workspace và method

Không nên để từng worker tự retry tức thì khi nhận HTTP 429. Cần một bộ điều tiết dùng chung hoặc cơ chế phân phối giới hạn theo installation/workspace và API method. Có thể lưu thời điểm `not_before` cho bucket rate limit để các worker khác cũng biết phải chờ.

Khi queue có nhiều loại message, dùng mức ưu tiên hợp lý: cảnh báo incident nghiêm trọng có thể được xử lý trước thông báo tổng hợp định kỳ, nhưng vẫn phải tuân thủ giới hạn Slack. Không bỏ qua `Retry-After` vì job có mức ưu tiên cao.

### 9.3. Dead-letter queue

Khi job vượt số lần retry hoặc lỗi không thể tự phục hồi, chuyển nó sang luồng dead-letter hoặc trạng thái `FAILED`. Lưu mã lỗi an toàn, số lần thử, thời điểm thất bại và business reference.

DLQ cần có quy trình vận hành:

- Dashboard hiển thị số job và nhóm lỗi.
- Người vận hành có thể xem nguyên nhân đã làm sạch.
- Sau khi sửa cấu hình, cho phép replay có kiểm soát.
- Replay giữ nguyên notification ID hoặc tạo một delivery attempt mới có liên kết tới job cũ.
- Không replay hàng loạt mà không kiểm tra nguy cơ gửi trùng.

## 10. Idempotency và kết quả gửi không xác định

Queue và outbox thường cung cấp giao nhận ít nhất một lần. Một job có thể được worker nhận lại nếu process crash hoặc broker redeliver.

Để chống tạo job trùng:

- Gán `notification_id` ổn định cho mỗi delivery.
- Đặt unique constraint trong database.
- Khi consumer nhận message lặp, kiểm tra trạng thái job trước khi claim.
- Chỉ worker đang sở hữu lease mới được cập nhật kết quả.
- Ack broker sau khi đã lưu trạng thái hoặc bảo đảm job được lưu bền vững.

Tuy vậy, idempotency trong database không thể tự bảo đảm Slack chỉ nhận một message. Ví dụ worker gửi thành công nhưng crash trước khi ghi `SENT`; lần chạy tiếp theo có thể gửi lại.

Với Web API, nếu method và SDK đang dùng hỗ trợ trường định danh client message như `client_msg_id`, có thể gắn ID ổn định cho lần gửi để hỗ trợ đối soát/deduplication theo hành vi Slack. Không giả định trường này tạo ra exactly-once delivery trong mọi tình huống. Với Incoming Webhooks, không có cơ chế idempotency key tổng quát trong payload.

Khi timeout xảy ra sau khi request có thể đã tới Slack:

1. Đánh dấu `UNKNOWN`.
2. Không lập tức đưa job trở lại `PENDING`.
3. Đối soát bằng message event hoặc API đọc phù hợp nếu ứng dụng có quyền và lưu được correlation marker.
4. Nếu xác định Slack đã nhận, đánh dấu `SENT`.
5. Nếu xác định chưa nhận, lên lịch retry.
6. Nếu không thể xác minh, áp dụng chính sách nghiệp vụ rõ ràng: chấp nhận nguy cơ gửi trùng hoặc yêu cầu người vận hành quyết định.

Không đưa token hoặc dữ liệu bí mật vào correlation marker. Có thể dùng incident ID hoặc notification reference không nhạy cảm trong Block Kit/text để người nhận nhận ra bản cập nhật trùng.

## 11. Ack, lease và phục hồi khi worker dừng

Với broker, chỉ ack message sau khi worker đã lưu kết quả xử lý hoặc đã ghi nhận retry/dead-letter một cách bền vững. Nếu ack trước rồi mới cập nhật database, process crash có thể làm mất công việc.

Với outbox poller, lease hết hạn giúp worker khác tiếp tục xử lý nếu instance cũ bị dừng. Tuy nhiên, hết lease không có nghĩa request Slack trước đó chắc chắn thất bại.

Một tác vụ recovery có thể tìm:

- `PROCESSING` có `lease_until` đã qua.
- `RETRY_WAIT` đã tới `available_at`.
- `UNKNOWN` quá thời gian đối soát.
- `BLOCKED` có thể được mở lại sau khi cấu hình thay đổi.

Đối với `PROCESSING` hết lease, không tự động retry mù quáng nếu worker cũ có thể đã gửi. Chuyển sang `UNKNOWN` hoặc trạng thái cần đối soát tùy khả năng biết request đã được thực hiện đến đâu.

Khi ứng dụng shutdown:

- Ngừng claim job mới.
- Cho worker đang chạy một khoảng thời gian hoàn tất có giới hạn.
- Giải phóng lease nếu biết chắc chưa gửi request.
- Để lease hết hạn nếu process dừng bất thường; recovery xử lý sau.
- Không ack job đang xử lý khi chưa ghi kết quả bền vững.

## 12. Quan sát worker trong production

Một worker gửi Slack cần metric và log đủ để phát hiện backlog, rate limit và lỗi đích.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| `slack_notification_pending` | Số job đang chờ |
| `slack_notification_processing` | Số job đang được worker giữ lease |
| `slack_notification_sent_total` | Tổng số delivery thành công |
| `slack_notification_failed_total` | Tổng số delivery thất bại |
| `slack_notification_retry_total` | Tổng số lần retry |
| `slack_notification_unknown_total` | Số delivery có kết quả chưa xác định |
| `slack_notification_oldest_pending_seconds` | Tuổi job chờ lâu nhất |
| `slack_api_latency_seconds` | Thời gian phản hồi Slack |
| `slack_rate_limited_total` | Số lần bị rate limit |

Log nên có notification ID, event ID, workspace/install ID, destination key, transport, attempt number, worker ID, API method, Slack error code và correlation ID. Không log bot token, webhook URL, Signing Secret hoặc Authorization header.

Cảnh báo vận hành nên dựa trên backlog và tuổi job, không chỉ số lượng lỗi. Một worker có thể vẫn sống nhưng không xử lý được job; readiness/liveness của JVM không thay thế metric delivery.

## 13. Kiểm thử worker và các tình huống lỗi

Nên tách unit test cho chính sách điều phối và integration test cho adapter Slack.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Outbox ghi cùng transaction | Rollback business transaction | Không có event được worker gửi |
| Hai worker claim đồng thời | Chạy claim song song trên nhiều connection | Một job chỉ được một lease sở hữu tại một thời điểm |
| Job đến hạn | Đặt `available_at` trong quá khứ | Worker claim và xử lý |
| Job chưa đến hạn | Đặt `available_at` trong tương lai | Worker bỏ qua |
| Slack trả 429 | Mock response có `Retry-After` | Job chuyển `RETRY_WAIT` đúng thời điểm |
| Slack trả 5xx | Mock server lỗi tạm thời | Retry theo backoff và giới hạn |
| Thiếu scope | Slack adapter trả `missing_scope` | Job chuyển `BLOCKED`, không retry liên tục |
| Channel không tồn tại | Adapter trả `channel_not_found` | Job chờ xác minh destination |
| Crash sau khi Slack nhận message | Mô phỏng gửi thành công nhưng không ghi `SENT` | Job vào quy trình `UNKNOWN`/đối soát |
| Queue redelivery | Gửi cùng notification ID nhiều lần | Không tạo job nghiệp vụ trùng |
| Lease hết hạn | Dừng worker sau khi claim | Recovery xử lý job hết lease an toàn |
| Một job trong batch lỗi | Mock một sender ném exception | Job khác vẫn được xử lý |

Mock Slack adapter để kiểm tra logic worker mà không gửi tin thật. Integration test nên dùng Slack workspace và channel thử nghiệm, đồng thời kiểm tra cả Web API và Incoming Webhooks nếu sản phẩm hỗ trợ cả hai.

## 14. Quy trình xử lý một notification hoàn chỉnh

Một delivery flow có thể được tổ chức như sau:

~~~text
Business service
      |
      | DB transaction
      v
Business table + Outbox row
      |
      v
Outbox poller / Queue relay
      |
      v
Slack notification worker
      |
      +--> Claim job + lease
      |
      +--> Resolve workspace / destination
      |
      +--> Build Block Kit payload
      |
      +--> Select Web API or Incoming Webhook sender
      |
      +--> Send to Slack
      |
      +--> Classify response
              |
              +--> SENT
              |
              +--> RETRY_WAIT
              |
              +--> BLOCKED / FAILED
              |
              +--> UNKNOWN
~~~

Ví dụ với incident:

1. Incident service đổi trạng thái sang `RESOLVED` và ghi outbox event trong cùng transaction.
2. Worker claim delivery job cho channel vận hành.
3. Worker resolve Slack installation và channel từ cấu hình.
4. Sender tạo Block Kit gồm incident ID, trạng thái và liên kết dashboard.
5. Slack xác nhận thành công; worker lưu message timestamp nếu API trả về.
6. Nếu Slack rate limit, worker lên lịch retry theo `Retry-After`.
7. Nếu bot thiếu quyền, job chuyển `BLOCKED` để vận hành sửa membership hoặc scope.
8. Nếu timeout không rõ kết quả, job chuyển `UNKNOWN` và được đối soát trước khi gửi lại.

## 15. Nguyên tắc thiết kế

Ghi sự kiện cần thông báo bền vững cùng transaction nghiệp vụ bằng outbox; dùng queue nếu cần tách producer và consumer hoặc mở rộng quy mô. Worker claim job bằng lease, gửi Slack ngoài transaction database, sau đó cập nhật trạng thái bằng điều kiện ownership để tránh worker cũ ghi đè.

Tách logic điều phối khỏi Web API và Incoming Webhook sender. Mỗi delivery có ID riêng, workspace, destination key, transport và trạng thái. Retry lỗi tạm thời theo backoff, tôn trọng `Retry-After`, chuyển lỗi quyền/đích sang `BLOCKED`, lỗi vĩnh viễn sang `FAILED`, và xử lý timeout chưa rõ kết quả qua `UNKNOWN`.

Thiết kế này giúp thông báo Slack không phụ thuộc thời gian phản hồi của request nghiệp vụ, có thể phục hồi khi worker hoặc broker gặp sự cố và kiểm soát tốt hơn tình trạng gửi trùng, rate limit cùng backlog.

## 16. Tài liệu tham khảo chính thức

- [Spring Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Boot Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
