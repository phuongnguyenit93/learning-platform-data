# Xây bộ gửi Spring Boot với outbox, retry, chống lặp và giới hạn tốc độ

Trong bài thực hành này, bạn sẽ xây một dịch vụ gửi thông báo Slack bằng Java/Spring Boot. Dịch vụ nhận một sự kiện nghiệp vụ, tạo delivery record trong cùng transaction với thay đổi nghiệp vụ, rồi dùng worker nền để gửi Slack Web API. Worker phải chống tạo delivery trùng, tránh hai instance cùng gửi một job, retry lỗi tạm thời theo lịch bền vững và tôn trọng HTTP 429 cùng header Retry-After.

Phạm vi module SUPPORT_NOTIFICATION_SLACK bao gồm Incoming Webhooks, Web API, Slack SDK và Block Kit; bài tập chọn Web API chat.postMessage làm transport chính vì response cung cấp ok, channel và ts, thuận tiện cho việc lưu kết quả và đối soát. Có thể mở rộng thêm Incoming Webhook sau khi hoàn tất yêu cầu cốt lõi.

## 1. Kết quả cần đạt

Khi hoàn thành, hệ thống phải thực hiện được luồng sau:

1. Nhận một business event yêu cầu gửi thông báo.
2. Tạo notification và delivery trong transaction database, với idempotency key ổn định.
3. Worker claim delivery bằng thao tác atomic để chỉ một worker sở hữu job tại một thời điểm.
4. Kiểm tra rate limit bucket trước khi gọi Slack.
5. Gửi bằng Web API và phân biệt HTTP status với trường ok trong JSON.
6. Với lỗi tạm thời, lưu next_attempt_at để retry sau; không giữ worker thread bằng sleep.
7. Với HTTP 429, đọc Retry-After, cập nhật bucket và không gửi request sớm hơn thời điểm Slack cho phép.
8. Với timeout sau khi request có thể đã được gửi, ghi trạng thái UNKNOWN để đối soát trước replay.
9. Lưu attempt history, message reference và metrics đủ để điều tra.

**Đầu ra mong đợi:** một ứng dụng Spring Boot chạy được trong local/test, có thể xử lý cùng event nhiều lần mà không tạo thêm delivery, chạy nhiều worker mà không claim trùng, mô phỏng Slack 429/5xx/timeout và chứng minh retry được lên lịch đúng.

## 2. Bối cảnh và quy tắc nghiệp vụ

Giả sử hệ thống hỗ trợ có một incident chuyển sang trạng thái OPEN. Ứng dụng cần gửi cảnh báo vào channel Slack operations của installation tương ứng. Một incident chỉ tạo một thông báo opened cho mỗi destination. Nếu event được gửi lại, delivery đã tồn tại phải được dùng lại.

Nếu cùng notification cần gửi tới hai destination hợp lệ, hệ thống tạo hai delivery riêng. Retry của một delivery giữ nguyên delivery_id và idempotency key; không tạo delivery mới.

Các quy tắc bắt buộc:

- Mỗi delivery thuộc một tenant, installation và destination cụ thể.
- Channel ID được resolve từ cấu hình đã xác minh; không nhận channel ID tùy ý từ payload công khai.
- Bot token được resolve theo installation từ secret store hoặc test secret provider.
- Không ghi token, Authorization header hoặc webhook URL vào log.
- Không gọi Slack trong transaction cập nhật incident/outbox.
- Không đánh dấu ACCEPTED chỉ vì HTTP status là 200; với Web API phải kiểm tra ok=true.
- Không retry mù một attempt timeout có thể đã tạo message.
- Không hardcode một quota Slack áp dụng cho mọi method/workspace; dùng response và policy cấu hình.

## 3. Kiến trúc cần xây

Tách luồng nhận sự kiện, lưu delivery, worker và transport:

~~~mermaid
flowchart TD
    A[Business event] --> B[Incident service]
    B --> C[(Database transaction)]
    C --> D[Incident update]
    C --> E[Slack delivery outbox]
    E --> F[Worker scheduler]
    F --> G[Atomic claim and lease]
    G --> H[Rate limiter]
    H -->|Permit| I[Slack Web API adapter]
    H -->|Blocked| J[Schedule next attempt]
    I --> K{Slack result}
    K -->|ok true| L[Store channel and ts]
    K -->|429| M[Update bucket and retry time]
    K -->|5xx or safe transient| N[Backoff and retry]
    K -->|Timeout after send| O[UNKNOWN and reconciliation]
    K -->|Permanent API error| P[FAILED or reauthorization]
    L --> Q[(Attempt history and metrics)]
    M --> Q
    N --> Q
    O --> Q
    P --> Q
~~~

Các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| IncidentService | Cập nhật nghiệp vụ và tạo delivery trong một transaction |
| DeliveryRepository | Insert idempotent, claim, gia hạn lease và cập nhật trạng thái |
| DeliveryWorker | Điều phối claim, rate limit, gửi và xử lý kết quả |
| SlackTransport | Gọi Slack Web API; không quyết định retry policy |
| SlackRateLimiter | Kiểm soát request theo bucket và thời điểm Slack cho phép |
| RetryPolicy | Phân loại lỗi, backoff, jitter, retry budget và deadline |
| AttemptRepository | Lưu từng lần gửi và kết quả |
| SlackMetrics | Ghi request, retry, 429, backlog và delivery outcome |

Không để controller gọi trực tiếp Slack. Controller chỉ tiếp nhận yêu cầu nghiệp vụ; worker chịu trách nhiệm delivery.

## 4. Chuẩn bị project Spring Boot

Tạo project Java 17 trở lên với Spring Boot phù hợp với nền tảng hiện có. Thêm các dependency cần thiết:

- Spring Web để nhận business event hoặc API kích hoạt.
- Spring JDBC hoặc Spring Data JDBC/JPA để lưu incident, outbox và attempt.
- Bean Validation để kiểm tra cấu hình và request.
- Spring Boot Actuator và Micrometer để quan sát.
- PostgreSQL driver cho database.
- Java Slack SDK artifact slack-api-client cho Web API; pin version tập trung và kiểm tra dependency tree.
- JUnit 5, Mockito và Spring Boot Test.
- Testcontainers cho PostgreSQL test; WireMock hoặc MockWebServer để giả lập Slack HTTP response.

Chỉ thêm Bolt hoặc Socket Mode nếu bài tập mở rộng sang nhận event/action từ Slack. Phần gửi notification hiện tại không cần khởi động Socket Mode.

Một cách chia package:

~~~text
src/main/java/com/example/notification/slack/
  config/
    SlackProperties.java
    SlackClientConfiguration.java
  incident/
    IncidentService.java
  delivery/
    SlackDelivery.java
    DeliveryRepository.java
    DeliveryWorker.java
    RetryPolicy.java
    DeliveryState.java
  rate/
    SlackRateLimiter.java
    RateLimitStore.java
  transport/
    SlackTransport.java
    SlackWebApiTransport.java
    SlackCallResult.java
  observability/
    SlackMetrics.java
~~~

Tên package có thể điều chỉnh theo dự án. Giữ ranh giới giữa nghiệp vụ, persistence, transport và retry để test từng phần độc lập.

## 5. Định nghĩa trạng thái delivery

Tối thiểu cần các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| PENDING | Delivery đã được ghi, chưa claim |
| IN_FLIGHT | Worker đã claim và đang xử lý |
| RETRY_WAIT | Đợi đến next_attempt_at |
| ACCEPTED | Slack xác nhận method thành công (ok=true) |
| UNKNOWN | Request có thể đã tới Slack nhưng ứng dụng mất kết quả |
| FAILED_PERMANENT | Lỗi cần sửa payload, credential, scope hoặc destination |
| EXPIRED | Quá thời hạn hữu ích của notification |
| DEAD_LETTER | Đã dừng retry và cần điều tra/replay có kiểm soát |

Các chuyển tiếp chính:

~~~text
PENDING -> IN_FLIGHT
RETRY_WAIT -> IN_FLIGHT
IN_FLIGHT -> ACCEPTED
IN_FLIGHT -> RETRY_WAIT
IN_FLIGHT -> FAILED_PERMANENT
IN_FLIGHT -> UNKNOWN
UNKNOWN -> ACCEPTED (sau khi đối soát)
UNKNOWN -> MANUAL_REVIEW hoặc RETRY_WAIT theo policy
RETRY_WAIT -> EXPIRED hoặc DEAD_LETTER
~~~

Lease hết hạn của IN_FLIGHT không chứng minh request chưa được gửi. Nếu worker có thể đã bắt đầu network call, chuyển trạng thái sang UNKNOWN để đối soát; chỉ retry trực tiếp khi có bằng chứng request chưa rời client.

## 6. Thiết kế database

Trong bài tập, dùng PostgreSQL và coi bảng delivery là transactional outbox cho một lần gửi tới một destination. Tách attempt history để giữ bằng chứng của từng lần thử.

~~~sql
CREATE TABLE incident (
    tenant_id UUID NOT NULL,
    incident_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, incident_id)
);

CREATE TABLE processed_event (
    tenant_id UUID NOT NULL,
    source_event_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, source_event_id)
);

CREATE TABLE slack_delivery (
    tenant_id UUID NOT NULL,
    delivery_id UUID NOT NULL,
    notification_id UUID NOT NULL,
    installation_id UUID NOT NULL,
    destination_key VARCHAR(120) NOT NULL,
    team_id VARCHAR(40) NOT NULL,
    channel_id VARCHAR(40) NOT NULL,
    idempotency_key VARCHAR(250) NOT NULL,
    status VARCHAR(30) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    attempt_id UUID,
    lease_owner VARCHAR(120),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ,
    useful_until TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    slack_message_ts VARCHAR(40),
    accepted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, delivery_id),
    UNIQUE (tenant_id, installation_id, destination_key, idempotency_key)
);

CREATE INDEX idx_slack_delivery_due
    ON slack_delivery (status, next_attempt_at, created_at);

CREATE TABLE slack_delivery_attempt (
    tenant_id UUID NOT NULL,
    attempt_id UUID NOT NULL,
    delivery_id UUID NOT NULL,
    worker_id VARCHAR(120) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    outcome VARCHAR(30) NOT NULL,
    http_status INTEGER,
    slack_error_code VARCHAR(120),
    retry_after_seconds INTEGER,
    channel_id VARCHAR(40),
    message_ts VARCHAR(40),
    PRIMARY KEY (tenant_id, attempt_id)
);

CREATE TABLE slack_rate_limit_bucket (
    bucket_key VARCHAR(300) PRIMARY KEY,
    blocked_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Schema là điểm bắt đầu cho bài thực hành; có thể bổ sung foreign key, check constraint, partitioning và retention policy. Bảo đảm destination_key có ý nghĩa trong installation scope. Nếu cùng tenant có nhiều workspace, không bỏ installation_id khỏi unique constraint.

Idempotency key nên được tạo từ tenant, business event ID, notification type và destination key. Ví dụ:

~~~text
tenant-42:incident-1042:opened:operations
~~~

Retry phải giữ nguyên key và delivery_id. Một notification gửi tới hai destination có hai delivery và hai key khác nhau.

## 7. Tạo delivery trong transaction nghiệp vụ

Trong IncidentService, xử lý event receipt, cập nhật incident và tạo delivery trong cùng transaction. Unique constraint bảo vệ trường hợp hai request đồng thời.

Ví dụ luồng Java:

~~~java
@Service
public class IncidentService {
    private final IncidentRepository incidents;
    private final ProcessedEventRepository events;
    private final DeliveryRepository deliveries;
    private final DestinationResolver destinations;

    @Transactional
    public void openIncident(OpenIncidentCommand command) {
        boolean firstReceipt = events.insertIfAbsent(
            command.tenantId(),
            command.eventId()
        );
        if (!firstReceipt) {
            return;
        }

        incidents.markOpen(command.tenantId(), command.incidentId());

        var destination = destinations.resolve(
            command.tenantId(),
            "operations"
        );
        String key = command.tenantId()
            + ":" + command.incidentId()
            + ":opened:" + destination.key();

        deliveries.insertIfAbsent(
            SlackDelivery.pending(
                command.tenantId(),
                command.notificationId(),
                destination,
                key,
                command.usefulUntil()
            )
        );
    }
}
~~~

Đây là skeleton; các repository và command là interface/model cần bạn triển khai. insertIfAbsent phải dựa trên unique constraint/atomic insert, không phải mẫu SELECT rồi INSERT không có bảo vệ concurrency. Nếu event receipt đã tồn tại, không cập nhật nghiệp vụ hoặc tạo side effect lần nữa.

Không thực hiện network call trong method @Transactional. Worker đọc delivery sau khi transaction commit.

## 8. Claim job nguyên tử

Triển khai claimBatch(workerId, batchSize, leaseDuration) trong một transaction ngắn. Với PostgreSQL, dùng FOR UPDATE SKIP LOCKED để nhiều worker có thể lấy các row khác nhau:

~~~sql
WITH candidates AS (
    SELECT tenant_id, delivery_id
    FROM slack_delivery
    WHERE status IN ('PENDING', 'RETRY_WAIT')
      AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
      AND (useful_until IS NULL OR useful_until > CURRENT_TIMESTAMP)
    ORDER BY COALESCE(next_attempt_at, created_at), created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_delivery d
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_token = gen_random_uuid(),
    lease_until = CURRENT_TIMESTAMP + (:lease_seconds * INTERVAL '1 second'),
    updated_at = CURRENT_TIMESTAMP
FROM candidates c
WHERE d.tenant_id = c.tenant_id
  AND d.delivery_id = c.delivery_id
RETURNING d.*;
~~~

Ví dụ nhận số giây lease để PostgreSQL tính interval rõ ràng. Commit transaction sau khi claim; gọi Slack ở transaction riêng hoặc ngoài transaction. Sau khi rate limiter cấp permit, tạo attempt_id và ghi attempt record trong transaction ngắn, đồng thời tăng attempt_count ngay trước khi gọi transport. Claim bị chặn bởi rate limit không được tính là một lần gọi Slack. Khi cập nhật kết quả, điều kiện phải bao gồm delivery_id, attempt_id, lease_token và trạng thái IN_FLIGHT, để worker cũ không ghi đè attempt mới.

Không lấy batch lớn hơn số job worker có thể bắt đầu trước khi lease hết hạn. Nếu worker crash sau khi claim, một reaper kiểm tra lease; delivery đã có khả năng gửi phải chuyển UNKNOWN, không tự động quay về PENDING.

Sau khi rate limiter cấp permit, worker tạo attempt ID rồi ghi nhận attempt trước network call. Việc gắn attempt phải xác nhận lease token vẫn thuộc worker:

~~~sql
UPDATE slack_delivery
SET attempt_id = :attempt_id,
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND delivery_id = :delivery_id
  AND status = 'IN_FLIGHT'
  AND lease_token = :lease_token;
~~~

Chỉ khi update ảnh hưởng đúng một row, worker mới insert attempt history và gọi Slack. Nếu không, worker đã mất lease và phải dừng. Cập nhật delivery và insert attempt history trong cùng transaction.

## 9. Định nghĩa transport độc lập với retry

Tạo port để worker không phụ thuộc chi tiết Java Slack SDK:

~~~java
public interface SlackTransport {
    SlackCallResult postMessage(
        SlackInstallation installation,
        String channelId,
        String text
    );
}

public enum SlackOutcome {
    ACCEPTED,
    API_REJECTED,
    RATE_LIMITED,
    RETRYABLE_HTTP_ERROR,
    PERMANENT_HTTP_ERROR,
    UNKNOWN
}

public record SlackCallResult(
    SlackOutcome outcome,
    String errorCode,
    Integer httpStatus,
    Integer retryAfterSeconds,
    String channelId,
    String messageTs
) {}
~~~

SlackWebApiTransport dùng MethodsClient hoặc API client phù hợp của Slack SDK. Sau khi gọi chat.postMessage, chỉ trả ACCEPTED khi response có isOk() == true; nếu isOk() == false, trả API_REJECTED và giữ error code. Transport exception cần phân loại theo giai đoạn: lỗi connect trước khi gửi có thể retry; read timeout sau khi gửi có thể là UNKNOWN.

Không để SlackTransport tự ngủ hoặc retry nhiều lần bên trong một lần gọi. Một lần transport call tương ứng với một attempt; worker/retry scheduler quản lý lịch thử tiếp theo.

## 10. Xây retry policy

Phân loại kết quả trước khi retry:

| Kết quả | Hành động |
|---|---|
| HTTP 2xx và Web API ok=true | Lưu ACCEPTED, channel và ts |
| HTTP 200 và ok=false | Phân loại error code; không coi là success |
| HTTP 429 | Đọc Retry-After, block bucket và schedule retry |
| HTTP 5xx | Retry có giới hạn với exponential backoff và jitter |
| Connect failure trước khi gửi | Retry có giới hạn |
| Read timeout sau khi gửi | UNKNOWN, đối soát trước replay |
| missing_scope, invalid_auth, channel_not_found, invalid_blocks | Lỗi cấu hình/quyền/payload; không retry liên tục |

Backoff gợi ý:

~~~text
backoff = min(base_delay * 2^(attempt_count - 1), max_backoff)
candidate_retry_at = now + backoff_with_jitter
retry_at = max(candidate_retry_at, now + retry_after)
~~~

Với 429, Retry-After là thời gian chờ tối thiểu. Jitter có thể đẩy thời điểm retry về sau, không được làm request chạy sớm hơn chỉ dẫn của Slack. Nếu retry_at vượt useful_until, chuyển EXPIRED thay vì gửi cảnh báo đã lỗi thời.

Giới hạn retry theo cả số lần và tổng thời gian. Khi hết budget, chuyển DEAD_LETTER hoặc FAILED_PERMANENT theo nguyên nhân. Không retry vô hạn lỗi ok=false.

## 11. Rate limiter theo installation và API method

Rate limit của Slack phụ thuộc API method và phạm vi áp dụng. Không hardcode một quota chung cho mọi method hoặc workspace. Bắt đầu với bucket key có installation và method; thêm destination/channel nếu policy của method yêu cầu:

~~~text
slack:{installation_id}:{api_method}:{destination_id}
~~~

Thiết kế SlackRateLimiter với hai thao tác:

~~~java
public interface SlackRateLimiter {
    boolean tryAcquire(String bucketKey);

    void blockUntil(String bucketKey, Instant retryAt);
}
~~~

tryAcquire phải atomic giữa các worker và cần thực hiện cả hai việc: kiểm tra blocked_until, đồng thời reserve một permit từ token bucket/sliding window theo policy cấu hình. Bảng slack_rate_limit_bucket trong schema minh họa lưu cooldown do Retry-After; trạng thái token/refill có thể lưu trong Redis hoặc bổ sung cột/bảng riêng nếu chọn database. Trong unit test một process, có thể dùng in-memory implementation. Khi chạy nhiều instance, dùng Redis script, database row lock hoặc rate limiter phân tán tương đương; không dựa vào ConcurrentHashMap cục bộ để bảo vệ quota toàn cluster.

Khi Slack trả 429:

1. Parse Retry-After thành số giây.
2. Tính retryAt từ clock hiện tại cộng thời gian chờ.
3. Cập nhật blocked_until của bucket bằng phép max để response cũ không rút ngắn thời gian block mới.
4. Schedule delivery về RETRY_WAIT với next_attempt_at không sớm hơn retryAt.
5. Các delivery khác cùng bucket không được gọi Slack trước blocked_until.
6. Delivery thuộc bucket độc lập vẫn có thể chạy nếu limiter cho phép.

Nếu header thiếu hoặc không parse được, dùng fallback backoff có giới hạn và ghi metric header bất thường. Không giả định quota cụ thể từ một ví dụ test.

## 12. Điều phối worker

Worker có thể được chạy bằng @Scheduled để poll outbox hoặc một queue listener. Trong mỗi vòng:

1. Claim một batch nhỏ.
2. Với từng delivery, kiểm tra useful deadline và installation còn active.
3. Tạo bucket key rồi gọi tryAcquire.
4. Nếu bucket bị block hoặc không cấp permit, lưu RETRY_WAIT, next_attempt_at và giải phóng lease.
5. Nếu được phép, tạo attempt_id, ghi attempt record và gọi transport đúng một lần.
6. Chuẩn hóa kết quả và cập nhật delivery bằng conditional update.
7. Ghi metric và log đã redacted.

Không giữ database transaction mở trong lúc gọi Slack. Không dùng Thread.sleep để chờ 429. Nếu dùng @Scheduled, bảo đảm nhiều application instance vẫn claim atomic qua database; scheduler đơn lẻ không thay thế distributed lock/claim.

Khi worker không còn giữ lease hoặc conditional update trả về 0 row, không ghi đè trạng thái. Ghi nhận stale completion để điều tra; nếu response cho biết Slack đã nhận message, chuyển thông tin sang reconciliation thay vì tự gửi lại.

## 13. Cấu hình Spring Boot

Bind các giá trị vận hành bằng @ConfigurationProperties, ví dụ:

~~~yaml
notifications:
  slack:
    enabled: true
    worker:
      batch-size: 10
      poll-interval: 2s
      lease-duration: 45s
      request-timeout: 8s
    retry:
      max-attempts: 6
      base-delay: 2s
      max-backoff: 5m
    rate-limit:
      fallback-delay: 30s
    destination:
      key: operations
      team-id: T_TEST
      channel-id: C_TEST
~~~

Các ID là placeholder cho workspace thử nghiệm. Bot token phải được resolve từ secret provider theo installation; không đặt token vào YAML hoặc file được commit. Kiểm tra request-timeout ngắn hơn lease duration và cấu hình retry có deadline hữu ích.

Nếu enabled=false, worker không claim delivery mới. Nếu thiếu destination hoặc credential cần thiết, fail startup hoặc giữ integration unavailable theo policy rõ ràng; không gửi vào destination mặc định không xác định.

## 14. Xử lý UNKNOWN và đối soát

Nếu read timeout xảy ra sau khi request đã được gửi, Slack có thể đã tạo message. Lưu attempt outcome UNKNOWN, không đưa delivery thẳng về PENDING.

Với Web API, khi có quyền đọc history phù hợp, có thể tìm message trong channel/thread theo:

- Workspace và channel ID đã lưu.
- Khoảng thời gian của attempt.
- Bot/app sender.
- Correlation marker ổn định trong message hoặc Block Kit context.

Nếu tìm đúng một message, lưu channel và ts, chuyển ACCEPTED. Nếu tìm nhiều message, ghi nhận duplicate. Nếu không tìm thấy nhưng quyền/history/pagination không đủ, kết quả vẫn là inconclusive; giữ UNKNOWN hoặc MANUAL_REVIEW.

Với Incoming Webhook, response thường không cung cấp channel hoặc ts, nên khả năng đối soát thấp hơn. Đây là lý do bài tập dùng Web API làm transport chính.

## 15. Kiểm thử bắt buộc

Viết test ở nhiều tầng. Unit test kiểm tra policy; integration test kiểm tra transaction, unique constraint và locking; contract test giả lập response Slack.

| Test case | Cách tạo tình huống | Kết quả bắt buộc |
|---|---|---|
| Gửi event lần đầu | event_id mới | Một incident update và một delivery |
| Gửi lại cùng event | Cùng event_id | Không tạo delivery thứ hai |
| Hai request đồng thời | Cùng event/key trên hai thread | Unique constraint chỉ cho một delivery |
| Hai destination | Cùng notification, hai destination | Hai delivery riêng |
| Hai worker claim | Hai worker poll cùng lúc | Không cùng claim một delivery |
| Web API success | HTTP 200, ok=true | ACCEPTED, lưu channel và ts |
| API rejection | HTTP 200, ok=false | Không đánh dấu accepted |
| Rate limit | HTTP 429, Retry-After: 30 | Bucket bị block và retry không sớm hơn 30 giây |
| Header thiếu | HTTP 429 không có header | Fallback delay và metric header missing |
| Server error | HTTP 503 | Retry theo backoff có giới hạn |
| Permanent error | missing_scope hoặc invalid_blocks | Không retry vô hạn |
| Connect failure | Kết nối thất bại trước khi gửi | Retry có giới hạn |
| Read timeout | Timeout sau khi gửi request | UNKNOWN, không retry mù |
| Lease hết hạn | Worker chết sau claim | Reaper chuyển IN_FLIGHT thành UNKNOWN |
| Stale completion | Worker cũ trả kết quả sau worker mới | Conditional update không cho ghi đè |
| Useful deadline | retry_at vượt deadline | EXPIRED |
| Secret redaction | Ghi log request lỗi | Không xuất hiện token hoặc webhook URL |

Ví dụ unit test cho Retry-After nên dùng clock giả:

~~~java
@Test
void retryIsNeverScheduledBeforeRetryAfter() {
    Instant now = Instant.parse("2026-12-13T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    RetryPolicy policy = new RetryPolicy(clock);

    Instant retryAt = policy.retryAt(
        2,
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

Test trên đặt jitter bằng 0 để xác nhận mốc tối thiểu. Bổ sung test jitter dương để chứng minh thời điểm có thể muộn hơn nhưng không sớm hơn header.

Đối với claim concurrency, dùng PostgreSQL Testcontainers và hai transaction thực sự. Mock repository không chứng minh unique constraint hoặc FOR UPDATE SKIP LOCKED hoạt động đúng.

## 16. Bài làm theo các chặng

**Chặng A — Persistence và idempotency**

- Tạo schema incident, processed event, delivery/outbox và attempt.
- Viết openIncident với transaction nghiệp vụ.
- Tạo idempotency key ổn định.
- Chứng minh event lặp không tạo delivery lặp.

**Chặng B — Worker và atomic claim**

- Viết claim query có lease và attempt ID.
- Chạy hai worker đồng thời.
- Viết conditional completion.
- Xử lý lease hết hạn bằng UNKNOWN.

**Chặng C — Slack Web API transport**

- Tạo SlackTransport và adapter dùng Java Slack SDK.
- Kiểm tra response.isOk() và error code.
- Lưu channel/ts khi success.
- Mock HTTP 200 ok=false, 429 và 5xx.

**Chặng D — Retry và rate limit**

- Viết RetryPolicy với max attempts, max backoff, jitter và useful deadline.
- Viết SlackRateLimiter atomic theo bucket.
- Tôn trọng Retry-After.
- Lưu next_attempt_at; không sleep trong worker.

**Chặng E — Đối soát và quan sát**

- Xử lý read timeout bằng UNKNOWN.
- Thêm reconciliation cho Web API nếu có quyền history.
- Thêm metrics, structured logs và redaction.
- Chạy toàn bộ test concurrency/crash window.

## 17. Tiêu chí nghiệm thu

Bài thực hành được xem là hoàn tất khi chứng minh được tất cả điều kiện sau:

- Một business event chỉ tạo một delivery cho cùng tenant, installation và destination.
- Cùng notification gửi tới destination khác vẫn tạo delivery riêng.
- Hai worker không thể cùng claim một delivery trong test concurrency.
- Network call nằm ngoài transaction nghiệp vụ.
- Web API chỉ được ghi ACCEPTED khi ok=true.
- HTTP 429 đọc và tôn trọng Retry-After; bucket được chia theo phạm vi phù hợp.
- Retry được lưu bền vững bằng next_attempt_at, không dùng sleep để chờ.
- Retry có max attempts, backoff, jitter và useful deadline.
- Timeout mơ hồ chuyển UNKNOWN; lease hết hạn không tự động biến thành PENDING.
- Stale worker không ghi đè kết quả attempt mới.
- Attempt history có thể giải thích từng lần gửi.
- Log/metrics không chứa token, Authorization header hoặc webhook URL.
- Test dùng PostgreSQL thật cho unique constraint/claim và mock server cho Slack response.

## 18. Tự đánh giá sau khi hoàn thành

Trả lời bằng chính thiết kế và test của bạn:

1. Vì sao unique constraint cần bao gồm installation/destination scope?
2. Điều gì xảy ra nếu event receipt được commit nhưng delivery insert không nằm trong cùng transaction?
3. Vì sao FOR UPDATE SKIP LOCKED phải được dùng trong transaction ngắn?
4. Lease và fencing token bảo vệ database state như thế nào, và chúng không thể bảo vệ điều gì ở Slack?
5. Khi nào timeout có thể retry an toàn, khi nào phải chuyển UNKNOWN?
6. Vì sao HTTP 200 với ok=false không được tính là success?
7. Tại sao Retry-After phải là thời gian chờ tối thiểu?
8. Vì sao rate limiter trong memory không đủ cho nhiều application instance?
9. Khi nào có thể dùng message history để reconciliation và khi nào kết quả vẫn inconclusive?
10. Hệ thống của bạn đang cung cấp at-most-once, at-least-once hay một quy trình có đối soát? Hãy nêu rõ rủi ro còn lại.

## 19. Mở rộng sau bài tập

Sau khi đạt các tiêu chí cốt lõi, chọn một hoặc nhiều phần mở rộng:

- Thêm Incoming Webhook adapter và lưu metadata channel/workspace cùng secret reference.
- Hỗ trợ Block Kit template có version và payload validation.
- Gửi reply theo thread_ts, đồng thời phân biệt root message và thread delivery.
- Thêm tenant fairness và concurrency limit theo installation.
- Thêm dead-letter replay có audit và kiểm tra trạng thái UNKNOWN.
- Cập nhật message incident bằng chat.update khi trạng thái thay đổi.
- Thêm Spring Boot Actuator dashboard và alert cho 429, backlog age, UNKNOWN và duplicate detected.
- Chạy integration test trên Slack workspace thử nghiệm với token được cấp từ secret store.

Không dùng workspace production để tạo lỗi giả hoặc thử retry storm. Mock server và PostgreSQL Testcontainers đủ để kiểm tra phần lớn hành vi; chỉ chạy smoke test có kiểm soát trên workspace thử nghiệm khi cần xác minh credential, scope và destination thực tế.

Khi hoàn tất bài này, bạn có một nền tảng gửi Slack có thể phục hồi sau lỗi, chống tạo delivery lặp và kiểm soát tốc độ theo phạm vi giới hạn. Điểm quan trọng nhất là lưu ý định gửi trước khi gọi Slack, claim delivery nguyên tử, giữ lịch retry bền vững và phân biệt kết quả thất bại rõ ràng với kết quả mơ hồ. Những nguyên tắc đó giúp worker hoạt động ổn định khi có nhiều instance, Slack rate-limit hoặc process restart.
