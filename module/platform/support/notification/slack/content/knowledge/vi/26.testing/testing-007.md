# Kiểm thử outbox, lease và nhiều worker xử lý cùng tác vụ

Khi nhiều worker cùng gửi Slack notification, hệ thống phải bảo đảm mỗi notification chỉ được một worker claim tại một thời điểm, worker chết không làm job bị kẹt mãi và worker cũ không thể ghi đè kết quả của worker đã nhận lease mới. Đây là bài toán phối hợp giữa database, queue và lời gọi HTTP tới Slack.

Với Java/Spring, một thiết kế thực tế thường dùng **transactional outbox** để ghi notification cùng transaction nghiệp vụ, **lease** để worker tạm sở hữu job, và **fencing token** để nhận biết worker nào còn quyền cập nhật. Việc gửi Slack diễn ra ngoài transaction database. Vì Slack không cung cấp cơ chế idempotency tổng quát cho mọi kiểu gửi message, delivery thường có ngữ nghĩa **at-least-once**: hệ thống có thể thử lại và đôi khi cần xử lý khả năng message trùng.

## 1. Bài toán khi nhiều worker cùng đọc một queue

Giả sử một notification đang ở trạng thái chờ. Hai worker A và B cùng poll database gần như đồng thời. Nếu cả hai chỉ chạy một câu SELECT thông thường, cả hai có thể đọc cùng một row rồi cùng gửi message. Người nhận sẽ thấy hai cảnh báo giống nhau.

Các tình huống khác cũng cần được xử lý:

- Worker claim job rồi process bị kill trước khi gửi.
- Worker gửi request nhưng timeout trước khi nhận response.
- Worker gửi Slack thành công nhưng chết trước khi cập nhật database.
- Lease của worker A hết hạn trong lúc A vẫn đang xử lý; worker B claim lại job.
- Worker A nhận response muộn sau khi B đã nhận lease mới.
- Nhiều pod khởi động hoặc scale cùng lúc và cùng poll một queue.

Không thể giải quyết các tình huống này chỉ bằng một biến boolean trong JVM. Mỗi pod có bộ nhớ riêng; quyết định claim phải được phối hợp bằng database hoặc broker có cơ chế atomic claim.

## 2. Transactional outbox bảo đảm event không bị mất giữa nghiệp vụ và gửi Slack

Một lỗi thường gặp là cập nhật dữ liệu nghiệp vụ trong database rồi gọi Slack trực tiếp trong cùng request. Nếu database commit thành công nhưng Slack lỗi, thông báo bị mất. Nếu gửi Slack thành công rồi database rollback, người nhận nhận được cảnh báo cho một thay đổi chưa được commit.

Transactional outbox giải quyết ranh giới này bằng cách ghi dữ liệu nghiệp vụ và notification outbox trong cùng một transaction:

1. Transaction nghiệp vụ cập nhật aggregate.
2. Cùng transaction đó insert một notification record vào outbox.
3. Database commit cả hai hoặc rollback cả hai.
4. Worker độc lập đọc outbox và gửi message tới Slack.
5. Worker ghi kết quả gửi và lịch retry vào database.

~~~mermaid
flowchart LR
    A["Business request"] --> B["DB transaction"]
    B --> C["Update business data"]
    B --> D["Insert notification outbox"]
    C --> E["Commit"]
    D --> E
    E --> F["Worker claims outbox row"]
    F --> G["Send to Slack"]
    G --> H["Update delivery state"]
~~~

Outbox không làm cho Slack call trở thành một phần của database transaction. Nó bảo đảm yêu cầu gửi được lưu bền vững cùng thay đổi nghiệp vụ; phần delivery vẫn cần retry, idempotency và xử lý kết quả chưa xác định.

## 3. Ghi outbox trong cùng transaction Spring

Ví dụ một service cập nhật trạng thái thanh toán và tạo notification:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentService {
    private final PaymentRepository paymentRepository;
    private final NotificationOutboxRepository outboxRepository;

    public PaymentService(
            PaymentRepository paymentRepository,
            NotificationOutboxRepository outboxRepository) {
        this.paymentRepository = paymentRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public void markFailed(String paymentId, String eventId) {
        Payment payment = paymentRepository.findByIdForUpdate(paymentId)
            .orElseThrow();

        payment.markFailed();
        paymentRepository.save(payment);

        outboxRepository.insert(
            NotificationOutbox.pending(
                "payment-failed",
                eventId,
                paymentId,
                "payments-oncall"
            )
        );
    }
}
~~~

Các repository và factory trong ví dụ là thành phần của ứng dụng. Điều quan trọng là thao tác cập nhật payment và insert outbox chạy trong cùng transaction manager và cùng database transaction. Nếu insert outbox thất bại, thay đổi payment cũng phải rollback.

Không gọi Slack Web API hoặc Incoming Webhook bên trong phương thức transactional này. HTTP request có thể mất vài giây, timeout hoặc bị rate limit; giữ transaction mở trong lúc chờ mạng sẽ khóa row lâu, làm tăng contention và giảm throughput.

## 4. Thiết kế bảng outbox và delivery attempt

Một schema có thể tách thông tin notification, lease và lịch sử attempt:

~~~sql
CREATE TABLE notification_outbox (
    id                  UUID PRIMARY KEY,
    app_id              VARCHAR(64) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    notification_type   VARCHAR(80) NOT NULL,
    destination_key     VARCHAR(100) NOT NULL,
    payload              JSONB NOT NULL,
    status               VARCHAR(24) NOT NULL,
    priority             INTEGER NOT NULL DEFAULT 0,
    available_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at           TIMESTAMPTZ,
    lease_owner          VARCHAR(120),
    lease_until          TIMESTAMPTZ,
    lease_token          BIGINT NOT NULL DEFAULT 0,
    claim_count          INTEGER NOT NULL DEFAULT 0,
    send_attempt_count   INTEGER NOT NULL DEFAULT 0,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at              TIMESTAMPTZ,
    last_error_category  VARCHAR(40),
    CONSTRAINT ck_notification_status CHECK (
        status IN (
            'PENDING', 'PROCESSING', 'RETRY_WAIT',
            'SENT', 'FAILED', 'EXPIRED'
        )
    ),
    CONSTRAINT uq_notification_event UNIQUE (app_id, event_id)
);

CREATE INDEX ix_notification_ready
    ON notification_outbox (priority DESC, available_at, created_at)
    WHERE status IN ('PENDING', 'RETRY_WAIT');

CREATE INDEX ix_notification_expired_lease
    ON notification_outbox (lease_until)
    WHERE status = 'PROCESSING';

CREATE TABLE notification_send_attempt (
    id                  UUID PRIMARY KEY,
    notification_id     UUID NOT NULL REFERENCES notification_outbox(id),
    lease_token         BIGINT NOT NULL,
    attempt_number      INTEGER NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    outcome             VARCHAR(32),
    http_status         INTEGER,
    error_category      VARCHAR(40),
    CONSTRAINT uq_notification_attempt
        UNIQUE (notification_id, attempt_number)
);
~~~

Các cột có vai trò riêng:

| Cột | Ý nghĩa |
|---|---|
| **status** | Trạng thái vòng đời notification |
| **available_at** | Thời điểm sớm nhất được phép gửi hoặc retry |
| **expires_at** | Hạn cuối mà notification còn hữu ích |
| **lease_owner** | Worker instance đang giữ quyền xử lý |
| **lease_until** | Thời điểm lease hết hạn |
| **lease_token** | Số tăng đơn điệu mỗi lần claim, dùng làm fencing token |
| **claim_count** | Số lần job được worker claim |
| **send_attempt_count** | Số lần thực sự bắt đầu gọi Slack |

Tách claim count khỏi send attempt count để worker chết sau khi claim nhưng trước khi gọi Slack không bị tính nhầm là đã gửi request. Bảng attempt lưu kết quả từng lần gọi để điều tra timeout, 429 và retry.

Unique constraint trên **(app_id, event_id)** ngăn cùng một event tạo nhiều logical notification. Với hệ thống đa workspace hoặc nhiều loại notification từ cùng event, phạm vi khóa cần phản ánh đúng business semantics, ví dụ thêm notification type hoặc destination key nếu một event hợp lệ cần tạo nhiều notification khác nhau.

## 5. Claim job bằng SELECT FOR UPDATE SKIP LOCKED

Với PostgreSQL, **FOR UPDATE SKIP LOCKED** cho phép nhiều worker cùng tìm job nhưng bỏ qua các row đã bị worker khác khóa. Việc chọn row và cập nhật lease phải nằm trong cùng transaction ngắn.

Ví dụ claim một batch:

~~~sql
WITH candidates AS (
    SELECT id
    FROM notification_outbox
    WHERE
        (
            status IN ('PENDING', 'RETRY_WAIT')
            AND available_at <= now()
            AND (lease_until IS NULL OR lease_until < now())
            AND (expires_at IS NULL OR expires_at > now())
        )
        OR
        (
            status = 'PROCESSING'
            AND lease_until < now()
            AND (expires_at IS NULL OR expires_at > now())
        )
    ORDER BY priority DESC, available_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE notification_outbox AS n
SET status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_until = now() + (:lease_seconds * interval '1 second'),
    lease_token = n.lease_token + 1,
    claim_count = n.claim_count + 1,
    updated_at = now()
FROM candidates AS c
WHERE n.id = c.id
RETURNING n.*;
~~~

Mỗi row được lock khi nằm trong candidate set. Worker khác đang chạy cùng câu query sẽ bỏ qua row đó và lấy row khác. Khi transaction commit, row đã mang lease mới và worker có thể xử lý bên ngoài transaction.

Điều kiện cho phép reclaim một row **PROCESSING** chỉ khi lease cũ đã hết hạn. Job **PENDING** hoặc **RETRY_WAIT** cũng phải đến **available_at** trước khi được claim. Câu query mẫu dùng cú pháp PostgreSQL; nếu dùng MySQL hoặc database khác, kiểm tra cú pháp locking, isolation và hành vi SKIP LOCKED tương ứng.

Không dùng một câu SELECT rồi sau đó UPDATE ở transaction khác. Khoảng thời gian giữa hai câu lệnh tạo race condition: nhiều worker có thể cùng chọn một ID trước khi bất kỳ worker nào đánh dấu nó đang xử lý.

## 6. Claim trong một transaction ngắn ở Spring

Có thể dùng **JdbcTemplate** để thực hiện native SQL claim. Phương thức claim nên ở một Spring bean riêng để transaction proxy commit trước khi dispatcher gọi Slack:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.UUID;

@Repository
public class OutboxClaimRepository {
    private final JdbcTemplate jdbcTemplate;

    public OutboxClaimRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public List<ClaimedNotification> claimBatch(
            String workerId,
            int batchSize,
            int leaseSeconds) {

        return jdbcTemplate.query(
            CLAIM_SQL,
            (rs, rowNum) -> new ClaimedNotification(
                UUID.fromString(rs.getString("id")),
                rs.getString("destination_key"),
                rs.getString("payload"),
                rs.getLong("lease_token"),
                workerId
            ),
            batchSize,
            workerId,
            leaseSeconds
        );
    }

    private static final String CLAIM_SQL = """
        WITH candidates AS (
            SELECT id
            FROM notification_outbox
            WHERE
                (
                    status IN ('PENDING', 'RETRY_WAIT')
                    AND available_at <= now()
                    AND (lease_until IS NULL OR lease_until < now())
                    AND (expires_at IS NULL OR expires_at > now())
                )
                OR
                (
                    status = 'PROCESSING'
                    AND lease_until < now()
                    AND (expires_at IS NULL OR expires_at > now())
                )
            ORDER BY priority DESC, available_at, created_at
            FOR UPDATE SKIP LOCKED
            LIMIT ?
        )
        UPDATE notification_outbox AS n
        SET status = 'PROCESSING',
            lease_owner = ?,
            lease_until = now() + (? * interval '1 second'),
            lease_token = n.lease_token + 1,
            claim_count = n.claim_count + 1,
            updated_at = now()
        FROM candidates AS c
        WHERE n.id = c.id
        RETURNING n.id, n.destination_key, n.payload, n.lease_token
        """;
}
~~~

**ClaimedNotification** là record do ứng dụng định nghĩa. Tùy driver PostgreSQL và cách bind parameter, có thể cần điều chỉnh kiểu UUID/JSONB khi map kết quả. SQL trong repository phải khớp với schema và database thực tế.

Dispatcher gọi **claimBatch** qua bean repository rồi mới gọi Slack sender. Nếu đặt claim và send trong cùng một phương thức transactional, transaction có thể vẫn mở suốt HTTP request. Tránh self-invocation giữa các method cùng bean vì lời gọi nội bộ có thể không đi qua transaction proxy.

## 7. Không giữ database lock trong lúc gửi Slack

Luồng đúng có hai phần:

~~~text
Transaction A:
  lock candidate rows
  assign lease + fencing token
  commit

Outside transaction:
  create attempt record
  call Slack

Transaction B:
  update outcome only if lease token still matches
  commit
~~~

Không giữ row lock hoặc transaction mở khi gọi Incoming Webhook hay **chat.postMessage**. Một request mạng chậm có thể kéo dài lock, chặn worker khác, giữ connection pool và làm transaction timeout.

Lease thay thế việc giữ lock lâu: database chỉ khóa row trong lúc claim; sau commit, worker có quyền xử lý tạm thời đến **lease_until**. Nếu worker chết, worker khác có thể reclaim sau khi lease hết hạn.

## 8. Lease owner, lease expiry và fencing token

Ba trường lease giải quyết ba vấn đề khác nhau:

- **lease_owner** nhận diện instance đang giữ job. Nên dùng worker ID duy nhất cho mỗi process incarnation, ví dụ hostname/pod name kết hợp UUID lúc khởi động.
- **lease_until** xác định thời điểm quyền claim hiện tại hết hạn.
- **lease_token** tăng mỗi lần claim, giúp phân biệt worker hiện tại với worker cũ dù cùng worker ID hoặc tên pod được tái sử dụng.

Ví dụ:

| Sự kiện | Owner | Lease token |
|---|---|---:|
| Worker A claim | worker-A | 41 |
| Lease A hết hạn, worker B reclaim | worker-B | 42 |
| Worker A nhận response muộn | worker-A | 41 |
| Worker A thử ghi kết quả | Bị từ chối vì token 41 đã cũ | 41 |

Fencing token phải tăng nguyên tử trong database. Không tạo token bằng timestamp local hoặc counter trong JVM vì các instance không chia sẻ trạng thái và đồng hồ có thể lệch.

## 9. Renew lease khi xử lý lâu

Nếu một job cần xử lý lâu hơn lease duration, worker phải gia hạn trước khi lease hết hạn. Ví dụ lease 60 giây và heartbeat mỗi 20 giây:

~~~sql
UPDATE notification_outbox
SET lease_until = now() + interval '60 seconds',
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token;
~~~

Nếu số row được cập nhật là 0, worker đã mất quyền sở hữu hoặc job đã chuyển trạng thái. Worker cần dừng các bước xử lý tiếp theo và không được ghi terminal result bằng lease cũ.

Heartbeat nên có timeout, metric và log reason. Nếu database không khả dụng, không được giả định lease đã gia hạn thành công. Dừng công việc có thể dừng an toàn; nếu request Slack đã được gửi, kết quả cần được ghi nhận là chưa xác định hoặc đối soát.

Với lời gọi Slack có thời gian timeout hữu hạn, chọn lease dài hơn tổng thời gian request tối đa cộng thời gian xử lý kết quả và một khoảng đệm. Nếu tác vụ có nhiều bước, renew lease giữa các bước. Không đặt lease ngắn hơn HTTP timeout rồi hy vọng worker luôn kịp heartbeat.

## 10. Fencing khi ghi kết quả gửi

Khi Slack trả kết quả, worker cập nhật notification bằng điều kiện gồm ID, trạng thái, owner và fencing token:

~~~sql
UPDATE notification_outbox
SET status = 'SENT',
    sent_at = now(),
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token;
~~~

Chỉ khi update count bằng 1, worker mới biết nó đã ghi kết quả thành công. Nếu update count bằng 0, lease đã bị thay thế hoặc trạng thái đã thay đổi; worker cũ không được ghi đè trạng thái mới.

Đối với retry:

~~~sql
UPDATE notification_outbox
SET status = 'RETRY_WAIT',
    available_at = :next_attempt_at,
    lease_owner = NULL,
    lease_until = NULL,
    last_error_category = :error_category,
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token;
~~~

Đối với lỗi cuối, cập nhật **FAILED** theo cùng điều kiện fencing. Với job đã hết hạn trước khi bắt đầu attempt mới, transition sang **EXPIRED** cũng phải dùng conditional update để chỉ một worker thắng.

### Xử lý expires_at và job hết hạn

Notification thường có **expires_at** hoặc **max_age**. Query claim phải loại các row đã hết hạn; một expiry sweeper riêng chuyển các job đang chờ sang trạng thái terminal:

- Nếu job **PENDING** hoặc **RETRY_WAIT** đã quá hạn, chuyển sang **EXPIRED** bằng conditional update.
- Nếu job vẫn còn hạn, worker mới được claim và bắt đầu attempt.
- Không reclaim một row **PROCESSING** đã hết hạn để gửi lại.
- Với row **PROCESSING** có lease hết hạn, kiểm tra attempt history: nếu chưa bắt đầu send attempt thì có thể chuyển **EXPIRED**; nếu request đã bắt đầu và chưa có kết quả xác định, giữ trạng thái chờ đối soát hoặc đánh dấu **UNKNOWN** theo mô hình dữ liệu.

Điều kiện **expires_at IS NULL OR expires_at > now()** trong query claim ngăn worker mới bắt đầu gửi notification cũ. Expiry sweeper không được đánh dấu một request đang in-flight là chắc chắn chưa gửi; phải giữ khả năng Slack đã nhận request nhưng response chưa về.

Không dùng expiry sweeper để gửi Slack hoặc thay thế claim transaction. Sweeper chỉ thực hiện transition trạng thái đã hết hạn và ghi audit. Claim/reclaim vẫn phải atomic để nhiều worker không nhận cùng row.

## 11. Giới hạn của fencing token khi gọi dịch vụ bên ngoài

Fencing token ngăn worker cũ ghi đè database sau khi lease đã được cấp lại. Nó không thể tự ngăn worker cũ gửi một HTTP request tới Slack sau khi token đã cũ, vì Slack không biết fencing token nội bộ của database.

Ví dụ worker A gửi request nhưng bị pause. Lease hết hạn; worker B reclaim và gửi lại. Sau đó A tiếp tục chạy và request của A cũng tới Slack. Cả hai message có thể được đăng, dù chỉ B có quyền ghi trạng thái cuối.

Giảm khả năng xảy ra:

- Đặt HTTP timeout ngắn và lease duration đủ dài.
- Renew lease trong tác vụ kéo dài.
- Kiểm tra lease/token còn hợp lệ ngay trước khi bắt đầu HTTP request.
- Không claim batch lớn hơn năng lực xử lý đồng thời; tránh job nằm trong bộ nhớ chờ lâu đến khi lease hết hạn.
- Dùng idempotency key và dedupe ở tầng nghiệp vụ.
- Đánh dấu timeout sau khi request có thể đã tới Slack là **UNKNOWN**, không mặc định là thất bại chắc chắn.

Ngay cả khi kiểm tra lease trước khi gửi, một khoảng race nhỏ vẫn tồn tại giữa kiểm tra và request thực tế. Vì Slack không hỗ trợ idempotency key tổng quát cho mọi message send, không nên cam kết exactly-once delivery chỉ dựa vào lease.

## 12. Ghi attempt trước khi gửi và xử lý timeout chưa xác định

Khi worker bắt đầu gọi Slack, ghi một attempt record có notification ID, attempt number và lease token. Có thể tăng **send_attempt_count** bằng update có điều kiện để attempt được gắn với lease hiện tại.

~~~sql
UPDATE notification_outbox
SET send_attempt_count = send_attempt_count + 1,
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token
RETURNING send_attempt_count;
~~~

Nếu không nhận được row, worker không còn lease hợp lệ và không nên bắt đầu request. Nếu nhận được row, dùng số trả về làm attempt number để insert record vào bảng lịch sử attempt.

Thực hiện update bộ đếm và insert **notification_send_attempt** trong cùng transaction ngắn. Nếu insert lịch sử attempt thất bại, rollback cả hai; commit xong mới gọi HTTP tới Slack.

Timeout có thể có hai khả năng: request chưa tới Slack hoặc Slack đã nhận nhưng response bị mất. Ghi outcome **UNKNOWN** hoặc **timeout_unknown**; dùng correlation/event ID trong nội dung message nếu phù hợp và có thể đối soát qua log/Slack conversation. Nếu redrive, chấp nhận rằng có khả năng xuất hiện message trùng.

Không tự động chuyển timeout thành **FAILED** ngay nếu chính sách còn retry. Cũng không đánh dấu **SENT** nếu không có response xác nhận. Trạng thái trung gian hoặc audit attempt giúp người vận hành phân biệt kết quả chưa rõ với lỗi chắc chắn.

## 13. Worker dispatcher trong Java/Spring

Dispatcher nên claim trong bean repository, gửi qua sender riêng và cập nhật kết quả bằng fencing token:

~~~java
import org.springframework.stereotype.Component;

@Component
public class NotificationDispatcher {
    private final OutboxClaimRepository claimRepository;
    private final SlackNotificationSender sender;
    private final OutboxResultRepository resultRepository;
    private final String workerId;

    public NotificationDispatcher(
            OutboxClaimRepository claimRepository,
            SlackNotificationSender sender,
            OutboxResultRepository resultRepository,
            WorkerIdentity workerIdentity) {
        this.claimRepository = claimRepository;
        this.sender = sender;
        this.resultRepository = resultRepository;
        this.workerId = workerIdentity.id();
    }

    public void dispatchBatch() {
        var jobs = claimRepository.claimBatch(workerId, 10, 90);

        for (ClaimedNotification job : jobs) {
            if (!resultRepository.beginAttempt(job)) {
                continue;
            }

            try {
                SlackSendResult result = sender.send(job);
                resultRepository.recordResult(job, result);
            } catch (Exception error) {
                resultRepository.recordTransportFailure(job, error);
            }
        }
    }
}
~~~

Các repository cập nhật trạng thái bằng câu SQL có điều kiện fencing. **SlackNotificationSender** không biết lease implementation; nó chỉ chuyển payload tới Slack và trả kết quả chuẩn hóa. **recordTransportFailure** cần phân loại timeout, network error và lỗi permanent; không đưa toàn bộ exception message vào log hoặc metric label.

Ví dụ dùng batch size 10 và lease 90 giây chỉ là cấu hình minh họa. Chọn batch size theo số worker thread thực sự có thể gửi đồng thời. Nếu mỗi worker claim 100 job nhưng chỉ xử lý 5 job một lúc, những job ở cuối batch có thể hết lease trước khi được gửi.

## 14. Kiểm soát batch size và worker concurrency

Một queue có thể có nhiều worker thread trong mỗi pod và nhiều pod trong cluster. Tổng concurrency là số worker thực sự có thể gửi đồng thời, không chỉ số replica.

Ví dụ:

| Pod | Worker thread gửi đồng thời | Tổng |
|---|---:|---:|
| pod-A | 4 | 4 |
| pod-B | 4 | 4 |
| pod-C | 4 | 4 |
| **Tổng** |  | **12** |

Nếu claim batch lớn hơn concurrency, một phần job đã có lease nhưng vẫn nằm chờ trong bộ nhớ. Điều này làm lease phải dài hơn và giảm khả năng worker khác xử lý job. Nên claim theo batch gần với số slot rảnh, hoặc claim theo từng job/nhóm nhỏ.

Với Slack rate limits, tăng concurrency không luôn làm throughput tăng. Nếu gửi quá nhanh, Slack trả HTTP 429 và worker phải chờ **Retry-After**. Hãy phối hợp giới hạn concurrency với rate limiter theo workspace/method/destination phù hợp; không dùng một worker pool không giới hạn.

## 15. Lease duration, heartbeat và clock

Lease duration cần đủ dài cho một attempt nhưng không quá dài khiến job bị kẹt lâu khi worker chết:

- Lease quá ngắn: worker còn đang gửi thì lease hết hạn, worker khác reclaim và gửi trùng.
- Lease quá dài: worker chết khiến job phải chờ lâu mới được reclaim.
- Heartbeat quá thưa: database không biết worker còn sống trước khi lease hết hạn.
- Heartbeat quá dày: tạo tải database và lock contention không cần thiết.

Dùng thời gian database như **now()** khi claim và renew để mọi instance dùng chung nguồn thời gian. Không tính lease expiry bằng đồng hồ local của pod rồi ghi timestamp không đồng nhất. Đồng bộ thời gian hệ thống vẫn cần cho log và tracing, nhưng quyền sở hữu lease nên dựa vào database clock.

Một điểm bắt đầu có thể là lease duration lớn hơn HTTP request timeout và một khoảng đệm xử lý, heartbeat ở khoảng một phần ba lease duration. Đo thời gian request thực tế và điều chỉnh theo p95/p99; không dùng con số minh họa làm mặc định cho mọi workload.

## 16. Phục hồi worker chết và lease hết hạn

Khi worker chết, row vẫn ở trạng thái **PROCESSING** nhưng lease hết hạn. Poller có thể reclaim row theo query claim. Khi reclaim:

1. Khóa row chưa có lease hợp lệ.
2. Tăng **lease_token**.
3. Gán owner mới và lease_until mới.
4. Tăng claim count.
5. Commit.
6. Worker mới bắt đầu attempt theo chính sách.

Nếu worker cũ chỉ chết trước khi gửi, lần reclaim thường an toàn. Nếu worker cũ có thể đã gửi Slack, lần reclaim có thể tạo duplicate. Hãy giữ attempt record và outcome **UNKNOWN** để đối soát khi cần.

Không xóa row **PROCESSING** chỉ vì worker không heartbeat. Reclaim bằng lease giúp bảo toàn notification và lịch sử. Có thể có một scheduled reaper để phát hiện lease quá hạn, nhưng thao tác claim vẫn phải atomic; reaper không nên tự gửi message.

## 17. Backoff, dead-letter và giới hạn retry

Retry cần được lưu trong outbox bằng **available_at**, không chỉ dùng sleep trong worker. Nếu worker ngủ trong thread sau HTTP 429, thread bị chiếm và pod restart có thể làm mất lịch retry.

Chính sách mẫu:

| Lỗi | Hành động |
|---|---|
| HTTP 429 | Lên lịch theo **Retry-After** |
| HTTP 5xx | Exponential backoff có jitter |
| Timeout/network error | Retry có giới hạn; ghi UNKNOWN nếu kết quả gửi chưa rõ |
| Invalid payload | Chuyển FAILED hoặc sửa template rồi tạo attempt mới |
| Token/permission bị thu hồi | Tạm dừng destination và yêu cầu sửa cấu hình |
| Channel archived/not found | Chặn destination cho tới khi mapping được sửa |
| Hết TTL | Chuyển EXPIRED, không gửi message cũ |

Khi vượt số lần thử hoặc hết thời hạn retry, chuyển job sang **FAILED** hoặc dead-letter theo chính sách. Lưu error category, attempt count và thông tin correlation; không lưu token hoặc webhook URL.

## 18. Dùng broker thay cho database polling

Transactional outbox cũng có thể được publish sang broker như Kafka hoặc RabbitMQ. Một relay đọc outbox rồi publish event; consumer worker nhận message và gửi Slack.

Ngay cả khi broker hỗ trợ competing consumers, cần giữ các nguyên tắc:

- Outbox record phải được ghi cùng transaction nghiệp vụ.
- Relay cần xử lý publish/mark-published theo semantics của broker.
- Consumer phải idempotent vì message có thể được redeliver.
- Consumer cần ack broker sau khi công việc đã được lưu/hoàn tất theo thiết kế.
- Retry và dead-letter cần được lưu bền vững.

Không giả định publish vào broker và cập nhật outbox là một transaction duy nhất nếu không có transaction coordinator được thiết kế rõ. Thông thường relay có thể publish thành công nhưng chết trước khi đánh dấu published; broker sẽ nhận message lần nữa. Consumer idempotency là phần bắt buộc.

## 19. Kiểm thử nhiều worker với PostgreSQL thật

Locking và **SKIP LOCKED** có khác biệt giữa các database. H2 có thể không tái hiện đúng hành vi PostgreSQL; vì vậy, integration test concurrency nên chạy với PostgreSQL Testcontainers hoặc database engine thực tế mà production dùng.

Các test quan trọng:

1. Hai worker claim đồng thời không nhận cùng notification ID.
2. Một worker claim batch, worker khác vẫn lấy được row khác thay vì chờ cùng row.
3. Worker A claim, lease hết hạn, worker B reclaim với fencing token mới.
4. Worker A cũ không thể ghi kết quả sau khi B đã reclaim.
5. Worker chết sau claim nhưng trước send; job được reclaim sau lease expiry.
6. Worker gửi thành công rồi chết trước khi update SENT; hệ thống ghi nhận khả năng duplicate khi reclaim.
7. Lease renewal chỉ thành công với owner/token hiện tại.
8. Worker không thể renew lease sau khi token đã bị thay thế.
9. Notification hết hạn không được claim để gửi.
10. Unique event ID ngăn enqueue hai logical notification giống nhau.
11. Hai worker cùng cập nhật terminal state chỉ tạo một transition thành công.
12. HTTP send xảy ra ngoài transaction claim.
13. HTTP 429 lưu **available_at** theo Retry-After và giải phóng lease.
14. Lỗi permanent không bị đưa vào retry loop.
15. Batch size không vượt số slot worker được cấu hình.

## 20. Ví dụ integration test cho claim cạnh tranh

Ví dụ sau minh họa cách tổ chức test với PostgreSQL Testcontainers. **OutboxClaimRepository** là repository ở phần trước; fixture insert một row pending trước khi hai thread cùng claim.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
class OutboxConcurrentClaimIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    OutboxClaimRepository claimRepository;

    @Autowired
    OutboxFixtureRepository fixtures;

    @Test
    void twoWorkersNeverClaimTheSameRow() throws Exception {
        var notificationId = fixtures.insertPending();
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        try {
            var first = pool.submit(() -> {
                start.await();
                return claimRepository.claimBatch("worker-A", 1, 60);
            });
            var second = pool.submit(() -> {
                start.await();
                return claimRepository.claimBatch("worker-B", 1, 60);
            });

            start.countDown();

            var firstClaims = first.get(5, TimeUnit.SECONDS);
            var secondClaims = second.get(5, TimeUnit.SECONDS);

            var allIds = java.util.stream.Stream
                .concat(firstClaims.stream(), secondClaims.stream())
                .map(ClaimedNotification::id)
                .toList();

            assertEquals(1, allIds.size());
            assertEquals(notificationId, allIds.get(0));
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

**OutboxFixtureRepository** là helper của test để insert row và **ClaimedNotification** là record ứng dụng. Trong test suite thực tế, chạy migration schema trước khi test và dọn dữ liệu giữa các test. Ví dụ này dùng JDK hỗ trợ **Stream.toList()**; thay bằng collector tương ứng nếu dự án dùng JDK cũ hơn.

Test này xác minh một row chỉ được một worker claim khi có cạnh tranh. Bổ sung test với ít nhất hai row để chứng minh worker thứ hai bỏ qua row đang khóa và lấy được row khác.

## 21. Kiểm thử fencing token và stale worker

Kịch bản:

1. Worker A claim notification với token 10.
2. Đặt lease A hết hạn trong database test.
3. Worker B reclaim cùng notification; token trở thành 11.
4. Worker A thử update SENT với token 10.
5. Update của A phải trả row count 0.
6. Worker B update SENT với token 11; update phải trả row count 1.

Có thể kiểm tra trực tiếp:

~~~java
int staleUpdate = resultRepository.markSent(
    notificationId, "worker-A", 10L
);
assertEquals(0, staleUpdate);

int currentUpdate = resultRepository.markSent(
    notificationId, "worker-B", 11L
);
assertEquals(1, currentUpdate);
~~~

Test phải dùng database thật cho phần reclaim/locking. Có thể cập nhật **lease_until** về thời điểm quá khứ trong fixture thay vì chờ hết thời gian thực. Điều đó giúp test nhanh và lặp lại ổn định.

## 22. Kiểm thử crash ở các ranh giới quan trọng

Mô phỏng process crash bằng cách dừng xử lý tại từng điểm:

| Điểm crash | Trạng thái mong đợi | Điều cần xác minh |
|---|---|---|
| Trước commit business + outbox | Không có business change hoặc outbox record | Transaction rollback cả hai |
| Sau commit, trước claim | Outbox vẫn PENDING | Worker khác có thể claim |
| Sau claim, trước send | PROCESSING với lease | Reclaim sau lease expiry |
| Sau khi Slack nhận, trước update SENT | Kết quả có thể UNKNOWN | Retry có thể tạo duplicate |
| Sau update SENT | SENT bền vững | Không gửi lại khi worker restart |
| Sau schedule retry | RETRY_WAIT và available_at | Không gửi trước thời điểm retry |

Không cần dùng Slack production để test crash. Mock sender có thể mô phỏng response thành công, timeout trước khi request rời client hoặc timeout sau khi server giả lập đã ghi nhận request. Test sau cùng giúp chứng minh vì sao timeout không luôn đồng nghĩa Slack chưa nhận message.

## 23. Kiểm thử lease renewal và lease expiry

Kiểm tra các điều kiện sau:

- Owner và token hiện tại renew thành công.
- Owner khác không thể renew.
- Token cũ không thể renew sau khi job được reclaim.
- Lease hết hạn cho phép worker mới claim.
- Lease còn hạn không cho worker khác claim.
- Worker cũ không thể ghi FAILED/SENT/RETRY_WAIT sau khi token mới được cấp.
- Worker mất database connection không được giả định heartbeat thành công.

Dùng database clock trong SQL để claim/renew. Trong integration test, đặt timestamp lease trong quá khứ hoặc tương lai trực tiếp qua fixture. Không dựa vào chờ thời gian thực vì test sẽ chậm và dễ flaky.

## 24. Kiểm thử outbox atomicity và idempotency

Kiểm thử transaction nghiệp vụ:

1. Khi insert outbox thành công, business change và notification cùng commit.
2. Khi insert outbox thất bại, business change rollback.
3. Khi business update thất bại, outbox không tồn tại.
4. Cùng **app_id/event_id** được enqueue hai lần chỉ tạo một row.
5. Một event được phép tạo hai loại notification khác nhau nếu idempotency scope bao gồm notification type.
6. Transaction retry không tạo thêm outbox row ngoài ý muốn.

Đối với consumer/relay:

- Publish thành công nhưng process chết trước mark-published có thể publish lại.
- Consumer nhận cùng message hai lần nhưng chỉ tạo một business notification.
- Ack broker chỉ xảy ra sau khi consumer đã lưu công việc bền vững theo thiết kế.
- Dead-letter record giữ event ID và error category để điều tra.

## 25. Quan sát queue và lease trong môi trường test

Ngoài kết quả assertion, ghi metric và log để phát hiện race condition:

| Metric/log | Điều cần thấy |
|---|---|
| Claim success count | Số row được claim thực sự |
| Claim conflict/empty count | Worker không có row phù hợp hoặc bị contention |
| Active lease count | Số job đang có lease |
| Lease expired total | Số job được reclaim sau khi lease hết hạn |
| Stale completion rejected total | Số lần worker cũ bị fencing từ chối |
| Lease renewal failure total | Số lần heartbeat không gia hạn được |
| Outbox oldest age | Job chờ lâu nhất |
| Send attempt outcome | success, timeout, 429, server error, permanent error |

Không dùng notification ID hoặc worker ID tùy ý làm Prometheus label. Các ID này phù hợp trong structured log/trace. Metric labels nên là các giá trị giới hạn như outcome, error category và transport.

## 26. Những lỗi thiết kế cần tránh

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| SELECT rồi UPDATE ở hai transaction | Hai worker cùng claim một row | Claim atomic trong một transaction |
| Giữ row lock khi gọi Slack | Lock lâu, connection pool cạn | Commit lease trước khi gửi |
| Không có lease expiry | Job kẹt mãi khi worker chết | Lease có thời hạn và reclaim |
| Không có fencing token | Worker cũ ghi đè kết quả mới | Conditional update với token |
| Claim batch quá lớn | Lease hết hạn trước khi worker tới lượt job | Batch gần số slot rảnh |
| Dùng clock local để quyết định lease | Instance lệch giờ có thể tranh quyền | Dùng database clock |
| Coi timeout là chắc chắn chưa gửi | Retry có thể tạo message trùng | Ghi UNKNOWN và đối soát |
| Cam kết exactly-once chỉ bằng outbox | Bỏ qua ranh giới database/Slack | Thiết kế at-least-once và idempotency |
| Retry bằng sleep trong worker | Chiếm worker thread và mất lịch khi restart | Lưu available_at bền vững |
| Không kiểm thử trên DB production tương thích | Test không tái hiện locking thực tế | Testcontainers với đúng database engine |

## 27. Checklist trước khi chạy nhiều worker

- [ ] Business change và outbox insert nằm trong cùng transaction.
- [ ] Outbox có unique idempotency key phù hợp.
- [ ] Claim sử dụng atomic locking, ví dụ **FOR UPDATE SKIP LOCKED**.
- [ ] Claim transaction commit trước khi gọi Slack.
- [ ] Lease có owner, expiry và fencing token.
- [ ] Worker ID duy nhất theo process incarnation.
- [ ] Lease renewal chỉ thành công với owner/token hiện tại.
- [ ] Mọi cập nhật kết quả dùng conditional update theo fencing token.
- [ ] HTTP timeout nhỏ hơn lease duration và có khoảng đệm phù hợp.
- [ ] Batch size không vượt năng lực xử lý đồng thời.
- [ ] Retry được lưu bằng available_at và không ngủ trong worker thread.
- [ ] Timeout được xem là kết quả chưa xác định khi Slack có thể đã nhận.
- [ ] Dashboard theo dõi expired lease, stale completion và queue age.
- [ ] Integration test chạy trên database engine production sử dụng.
- [ ] Đã test hai worker claim đồng thời, crash, reclaim và duplicate boundary.

Outbox bảo đảm yêu cầu thông báo không tách rời transaction nghiệp vụ; lease giúp worker phục hồi sau crash; fencing token ngăn worker cũ ghi đè trạng thái mới. Ba cơ chế này phối hợp để nhiều worker xử lý queue an toàn hơn. Vì lời gọi Slack nằm ngoài transaction và không có exactly-once guarantee tổng quát, hãy thiết kế theo at-least-once, giữ idempotency ở tầng ứng dụng và kiểm thử các điểm crash có thể tạo duplicate.

## Tài liệu tham khảo

- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html)
- [PostgreSQL: SELECT locking clause](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)
- [PostgreSQL: Explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [Spring Framework: Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Slack: Sending messages](https://docs.slack.dev/messaging/sending-messages/)
