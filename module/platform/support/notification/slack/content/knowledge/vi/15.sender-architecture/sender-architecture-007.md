# Quyền sở hữu tác vụ, lease và chống nhiều worker xử lý đồng thời

Trong hệ thống thông báo Slack chạy trên nhiều instance Java/Spring, nhiều worker có thể cùng đọc một hàng đợi và cùng nhìn thấy một tác vụ đang chờ. Nếu không có cơ chế phân quyền xử lý, hai worker có thể gửi cùng một cảnh báo, cập nhật cùng một message hoặc ghi đè kết quả của nhau. Khi worker bị treo hoặc process dừng đột ngột, hệ thống cũng cần cách thu hồi quyền xử lý để worker khác tiếp tục.

Với `SUPPORT_NOTIFICATION_SLACK`, mỗi tác vụ gửi cần có một chủ sở hữu tại một thời điểm, thời hạn sở hữu (lease) và điều kiện xác minh quyền trước khi gia hạn hoặc ghi kết quả. Lease cho phép phục hồi khi worker chết; fencing token ngăn worker cũ ghi dữ liệu sau khi quyền đã chuyển sang worker mới. Các cơ chế này cần được kết hợp với xử lý idempotent và điều phối side effect Slack, vì Slack không tự hiểu lease của ứng dụng.

## 1. Vấn đề khi nhiều worker cùng xử lý

Giả sử ba replica của ứng dụng Spring Boot cùng chạy một scheduled dispatcher. Mỗi replica truy vấn các notification job có `status = 'PENDING'`. Nếu chúng đọc cùng một danh sách trước khi cập nhật trạng thái, cùng một job có thể được gửi nhiều lần.

Các lỗi thường gặp gồm:

- **Gửi trùng:** hai worker cùng gọi `chat.postMessage` cho một `eventId`, tạo hai message giống nhau trong channel.
- **Ghi đè trạng thái:** worker A xử lý chậm, worker B đã hoàn tất và ghi `SENT`, sau đó A ghi `RETRY_WAIT` dựa trên kết quả cũ.
- **Mất quyền nhưng vẫn tiếp tục:** worker bị pause lâu, lease đã hết hạn và worker khác nhận job; worker cũ hoạt động trở lại mà không biết quyền đã được chuyển.
- **Giữ lock quá lâu:** worker mở transaction và giữ row lock trong lúc chờ HTTP Slack, làm giảm throughput và gây nghẽn database.
- **Job bị kẹt:** worker chết khi đang xử lý, trạng thái vẫn là `PROCESSING` nhưng không có cơ chế để worker khác tiếp quản.

Không thể giải quyết các vấn đề này chỉ bằng `synchronized` hoặc lock trong bộ nhớ của một JVM. Những lock đó không được chia sẻ giữa các replica và biến mất khi process restart. Cần một nguồn điều phối chung, thường là database hoặc message broker có hỗ trợ visibility timeout/consumer ownership.

## 2. Các khái niệm: owner, lease và fencing token

| Khái niệm | Ý nghĩa | Dùng để làm gì |
| --- | --- | --- |
| `workerId` | Định danh instance hoặc tiến trình worker | Quan sát worker nào đang chạy |
| `leaseOwner` / `claimId` | Định danh duy nhất của một lần nhận quyền xử lý job | Xác minh đúng lần claim đang giữ quyền |
| `leaseUntil` | Thời điểm hết hạn quyền xử lý | Cho phép thu hồi job khi worker không còn gia hạn |
| `fencingToken` | Số tăng đơn điệu mỗi lần job được claim lại | Phân biệt chủ sở hữu mới với các lần claim cũ |
| `attempts` | Số lần job được nhận xử lý | Giới hạn retry và nhận diện job lỗi lặp |
| `heartbeat` | Thao tác gia hạn lease khi worker còn hoạt động | Giữ quyền trong lúc xử lý tác vụ dài |

`workerId` không nên là điều kiện duy nhất để xác minh quyền. Một process có thể xử lý nhiều job hoặc một job có thể được claim lại bởi chính process đó sau timeout. Tạo `claimId` mới cho từng lần nhận job, ví dụ UUID, và dùng nó cùng `fencingToken` trong mọi thao tác gia hạn/hoàn tất.

Lease là quyền xử lý có thời hạn, không phải lock vĩnh viễn. Worker phải chứng minh mình vẫn sở hữu lease bằng heartbeat hoặc thao tác cập nhật có điều kiện. Nếu lease hết hạn, worker khác có thể claim job. Fencing token giúp phân biệt quyền cũ và quyền mới ngay cả khi worker cũ bất ngờ hoạt động trở lại.

## 3. Mô hình trạng thái của notification job

Một state machine tối thiểu có thể gồm:

```text
PENDING -> PROCESSING -> SENT
                  |    -> RETRY_WAIT -> PROCESSING
                  |    -> DEAD
                  |    -> UNKNOWN
```

Ý nghĩa các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Job mới, chưa được worker nhận |
| `PROCESSING` | Một claim hiện đang giữ lease và xử lý job |
| `RETRY_WAIT` | Lỗi có thể thử lại; chờ tới `nextAttemptAt` |
| `SENT` | Slack đã chấp nhận request theo bằng chứng response của API |
| `UNKNOWN` | Không xác định được Slack đã xử lý request hay chưa, ví dụ timeout sau khi gửi |
| `DEAD` | Hết số lần thử hoặc gặp lỗi cần can thiệp thủ công |

Chỉ các trạng thái có thể xử lý lại (`PENDING`, `RETRY_WAIT`) hoặc `PROCESSING` với lease đã hết hạn mới đủ điều kiện claim. Không claim lại `SENT` hay `DEAD` như job bình thường. `UNKNOWN` cần chính sách riêng: đối soát, chấp nhận khả năng gửi trùng hoặc chuyển sang hàng đợi xử lý thủ công.

Một bảng job có thể lưu các trường sau:

```sql
CREATE TABLE notification_job (
    id UUID PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    channel_id VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 8,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    lease_owner UUID,
    lease_until TIMESTAMPTZ,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    worker_id VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMPTZ,
    slack_message_ts VARCHAR(40),
    last_error TEXT
);

CREATE INDEX idx_notification_job_claim
    ON notification_job (status, next_attempt_at, created_at);
```

`event_id` duy nhất giúp ngăn ứng dụng tạo nhiều job cho cùng một sự kiện nghiệp vụ. `lease_owner` là UUID của lần claim; `worker_id` chỉ phục vụ chẩn đoán. `fencing_token` tăng mỗi lần quyền sở hữu được cấp lại. Với PostgreSQL, dùng `TIMESTAMPTZ` để so sánh lease theo thời gian có timezone.

## 4. Claim job nguyên tử bằng `FOR UPDATE SKIP LOCKED`

Với nhiều worker cùng polling một database PostgreSQL, có thể claim batch bằng `FOR UPDATE SKIP LOCKED`. Câu lệnh khóa các row được chọn trong transaction ngắn; worker khác sẽ bỏ qua các row đang bị khóa và chọn job khác.

Ví dụ claim một batch:

```sql
WITH candidates AS (
    SELECT id
    FROM notification_job
    WHERE (
        status IN ('PENDING', 'RETRY_WAIT')
        AND next_attempt_at <= clock_timestamp()
    ) OR (
        status = 'PROCESSING'
        AND lease_until < clock_timestamp()
    )
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE notification_job AS job
SET status = 'PROCESSING',
    lease_owner = gen_random_uuid(),
    lease_until = clock_timestamp() + (:lease_seconds * INTERVAL '1 second'),
    fencing_token = job.fencing_token + 1,
    worker_id = :worker_id,
    attempts = job.attempts + 1,
    updated_at = clock_timestamp()
FROM candidates
WHERE job.id = candidates.id
RETURNING job.*;
```

Transaction claim cần commit ngay sau khi nhận được các row. Sau commit, worker đã có `lease_owner`, `lease_until` và `fencing_token` riêng để xử lý. Không giữ transaction hoặc row lock mở trong suốt lời gọi Slack HTTP.

Hàm `gen_random_uuid()` có sẵn trong PostgreSQL hiện đại khi extension/cấu hình phù hợp. Nếu môi trường không cung cấp hàm này, tạo UUID claim ở ứng dụng và truyền vào SQL. Với batch, mỗi job cần một claim ID riêng; không dùng một claim ID duy nhất cho mọi row trong batch.

Điều kiện claim lại job `PROCESSING` chỉ đúng khi lease đã hết hạn. Dùng đồng hồ database (`clock_timestamp()`) cho so sánh và gia hạn để tránh sai lệch clock giữa các máy worker. `CURRENT_TIMESTAMP` của PostgreSQL cố định tại thời điểm bắt đầu transaction; với transaction ngắn điều đó thường ổn, nhưng đồng hồ thực tế phù hợp hơn cho heartbeat và lease.

## 5. Vòng đời xử lý của một worker

Một worker nên xử lý job theo các bước sau:

1. Mở transaction ngắn, claim job và nhận `claimId`, `fencingToken`, `leaseUntil`.
2. Commit transaction claim để giải phóng row lock.
3. Kiểm tra payload, dựng message và thực hiện công việc ngoài transaction database.
4. Trong lúc xử lý lâu, heartbeat để gia hạn lease bằng điều kiện owner và fencing token.
5. Khi có kết quả, cập nhật trạng thái bằng câu lệnh compare-and-set chỉ khi claim vẫn hợp lệ.
6. Nếu cập nhật trả về 0 row, worker đã mất quyền; bỏ qua mọi ghi nhận trạng thái tiếp theo và không cố giành lại job bằng claim cũ.

```mermaid
sequenceDiagram
    participant W1 as Worker A
    participant DB as Shared database
    participant W2 as Worker B
    W1->>DB: Claim job, token=7, lease
    DB-->>W1: PROCESSING
    W1->>DB: Commit claim
    Note over W1: Xử lý ngoài transaction
    W1->>DB: Heartbeat token=7
    DB-->>W1: Lease renewed
    Note over W1,DB: Nếu heartbeat dừng và lease hết hạn
    W2->>DB: Claim job đã hết lease
    DB-->>W2: PROCESSING, token=8
    W1->>DB: Complete token=7
    DB-->>W1: 0 rows; ownership lost
    W2->>DB: Complete token=8
    DB-->>W2: 1 row; SENT
```

Worker A có thể vẫn đang chạy sau khi Worker B claim lại. Chính fencing token khiến thao tác hoàn tất của A không thể thay đổi bản ghi đã được giao cho B.

## 6. Gia hạn lease bằng heartbeat có điều kiện

Nếu job có thể mất nhiều thời gian hơn lease ban đầu, worker cần heartbeat định kỳ. Ví dụ lease 60 giây có thể được gia hạn mỗi 15–20 giây. Khoảng thời gian thực tế phụ thuộc thời lượng xử lý, timeout HTTP và khả năng tạm dừng của JVM.

Ví dụ SQL gia hạn:

```sql
UPDATE notification_job
SET lease_until = clock_timestamp() + INTERVAL '60 seconds',
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

Nếu câu lệnh cập nhật một row, lease đã được gia hạn. Nếu cập nhật 0 row, job không còn thuộc claim này, lease đã hết hạn hoặc trạng thái đã chuyển. Worker phải dừng xử lý có side effect nếu có thể; ít nhất không được ghi kết quả bằng claim cũ.

Không cho phép worker gia hạn lease đã hết hạn chỉ vì chưa thấy worker khác claim lại. Khi lease hết hạn, quyền cũ được xem là không còn hợp lệ; job có thể đã được claim ở một transaction khác. Việc bắt đầu lại phải thông qua quy trình claim mới và nhận fencing token mới.

Heartbeat nên chạy độc lập với luồng có thể bị chặn bởi HTTP request dài. Cấu hình timeout HTTP ngắn hơn lease hoặc gia hạn lease khi request đang diễn ra. Tránh tạo một heartbeat thread cho mỗi job mà không giới hạn; dùng scheduler/executor có kích thước phù hợp và theo dõi lỗi heartbeat.

## 7. Fencing token ngăn worker cũ ghi đè

Lease hết hạn không tự dừng thread hoặc JVM. Worker cũ có thể bị pause bởi GC, mất kết nối database hoặc bị treo trong lời gọi HTTP rồi tiếp tục sau khi worker khác đã nhận job. Nếu chỉ kiểm tra `workerId`, worker cũ có thể ghi đè trạng thái của worker mới.

Fencing token là số nguyên tăng mỗi lần claim. Ví dụ:

- Worker A claim job với token `7`.
- Lease của A hết hạn.
- Worker B claim cùng job và nhận token `8`.
- Mọi cập nhật từ A mang token `7` bị từ chối vì token hiện tại là `8`.

Khi hoàn tất job, dùng điều kiện tương tự:

```sql
UPDATE notification_job
SET status = 'SENT',
    sent_at = clock_timestamp(),
    slack_message_ts = :message_ts,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

Nếu `rowCount = 1`, claim hiện tại vẫn có quyền ghi kết quả. Nếu `rowCount = 0`, worker đã mất quyền hoặc lease hết hạn; không được đánh dấu job là `SENT` bằng một câu lệnh update không có điều kiện.

Fencing token phải được kiểm tra tại tài nguyên nhận thao tác. Database có thể kiểm tra token của chính nó. Một hệ thống bên ngoài chỉ được bảo vệ nếu nó cũng nhận và từ chối token cũ. Slack Web API không nhận fencing token tùy chỉnh cho `chat.postMessage` hoặc `chat.update`, nên token không thể tự ngăn một HTTP request cũ đã rời khỏi ứng dụng tới Slack muộn. Đây là giới hạn quan trọng cần xử lý ở kiến trúc gửi.

## 8. Tách quyền xử lý job khỏi side effect gửi Slack

Lease và fencing token bảo vệ quyền cập nhật notification job trong database. Chúng không thể thu hồi một request Slack đã được gửi đi. Ví dụ, worker A có lease token 7, gửi `chat.update` rồi bị pause; lease hết hạn, worker B nhận token 8 và cập nhật message thành `SENT`; request cũ của A có thể đến Slack sau cùng và thay nội dung mới bằng snapshot cũ.

Để hạn chế tình huống này:

- **Tuần tự hóa theo message key:** mọi thao tác với cùng `channelId + messageTs` hoặc `taskId` đi qua một dispatcher/partition duy nhất tại một thời điểm.
- **Đọc snapshot mới nhất trước khi publish:** worker không gửi payload cũ lấy từ bộ nhớ; đọc lại trạng thái hiện tại và bỏ qua event có version thấp hơn `lastPublishedVersion`.
- **Dùng message gốc ổn định:** với trạng thái tiến trình, ưu tiên `chat.update` cùng một message gốc thay vì tạo nhiều message độc lập cho mỗi lần cập nhật.
- **Giữ thứ tự outbox:** lưu `taskVersion` hoặc `eventSequence`, publish theo thứ tự và không cho phép update cũ vượt qua update mới khi retry.
- **Không giả định event ID tự deduplicate Slack:** mã event giúp ứng dụng truy vết, nhưng Slack không tự loại bỏ mọi `chat.postMessage` trùng chỉ vì payload có cùng mã.

Với `chat.postMessage`, timeout có thể khiến ứng dụng không biết Slack đã tạo message hay chưa; retry có thể tạo message trùng. Lưu event ID, trạng thái `UNKNOWN` và lịch sử attempt để đối soát. Với `chat.update`, retry cùng snapshot mới nhất thường thay thế cùng message bằng cùng nội dung, nhưng request cũ tới muộn vẫn có thể ghi đè; do đó vẫn cần publisher tuần tự hóa.

Nếu yêu cầu nghiệp vụ đòi hỏi không bao giờ có side effect từ worker hết lease, cần một thành phần gửi duy nhất kiểm soát quyền và thứ tự ở sát Slack adapter, hoặc một cơ chế downstream hỗ trợ fencing/idempotency thực sự. Chỉ lease trong database không thể cung cấp bảo đảm tuyệt đối cho hệ thống bên ngoài không tham gia giao thức.

## 9. Xử lý lỗi, retry và dead-letter

Khi worker thất bại, chỉ chủ sở hữu hiện tại mới được chuyển job sang trạng thái retry hoặc dead-letter:

```sql
UPDATE notification_job
SET status = CASE
        WHEN attempts >= max_attempts THEN 'DEAD'
        ELSE 'RETRY_WAIT'
    END,
    next_attempt_at = :next_attempt_at,
    last_error = :safe_error,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

`next_attempt_at` nên được tính theo loại lỗi:

| Lỗi | Cách xử lý |
| --- | --- |
| HTTP 429 | Tuân thủ `Retry-After`; không claim lại trước thời điểm đó |
| HTTP 5xx hoặc lỗi mạng tạm thời | Exponential backoff có giới hạn và jitter |
| `missing_scope`, `invalid_auth` | Dừng retry tự động hoặc giới hạn rất thấp; yêu cầu sửa credential/scope |
| `channel_not_found`, `not_in_channel` | Kiểm tra route và membership; không retry liên tục với cấu hình sai |
| Payload không hợp lệ | Chuyển `DEAD` hoặc trạng thái cần sửa dữ liệu |
| Timeout sau khi gửi | Đánh dấu `UNKNOWN` hoặc retry theo chính sách có xét nguy cơ duplicate |

Khi worker chết, lease hết hạn và job có thể được claim lại. Tăng `attempts` mỗi lần claim để việc worker crash liên tục cũng được tính vào giới hạn. Job hết số lần thử chuyển `DEAD` và cần dashboard hoặc quy trình replay có kiểm soát sau khi nguyên nhân được khắc phục.

Không lưu token, webhook URL hoặc toàn bộ payload nhạy cảm trong `last_error`. Ghi mã lỗi Slack, HTTP status, event ID, claim ID và fencing token để điều tra.

## 10. Tích hợp với Spring Boot worker

Một dispatcher Spring có thể dùng `@Scheduled` để polling, nhưng tất cả replica đều có thể chạy scheduler cùng lúc. Điều đó không có vấn đề nếu thao tác claim trong database là nguyên tử và worker luôn xác minh quyền bằng claim ID/token.

Khung code minh họa:

```java
@Component
public class NotificationDispatcher {
    private final NotificationJobRepository jobs;
    private final SlackNotificationAdapter slack;
    private final String workerId = UUID.randomUUID().toString();

    @Scheduled(fixedDelayString = "${notification.poll-delay:1000}")
    public void poll() {
        List<ClaimedJob> batch = jobs.claimBatch(workerId, 20, 60);

        for (ClaimedJob job : batch) {
            process(job);
        }
    }

    private void process(ClaimedJob job) {
        if (!jobs.renewLease(job)) {
            return;
        }

        try {
            SlackSendResult result = slack.send(job.toNotification());
            boolean completed = jobs.markSentIfOwned(job, result.messageTs());
            if (!completed) {
                // Claim đã hết hiệu lực; không ghi trạng thái bằng owner cũ.
                log.warn("Lost notification job ownership: {}", job.id());
            }
        } catch (RetryableSlackException ex) {
            jobs.scheduleRetryIfOwned(job, retryAt(ex), safeCode(ex));
        } catch (NonRetryableSlackException ex) {
            jobs.markDeadIfOwned(job, safeCode(ex));
        }
    }
}
```

Các repository method trong ví dụ phải thực hiện SQL claim/heartbeat/complete có điều kiện như các phần trước. `workerId` được tạo một lần cho mỗi instance, còn `ClaimedJob` cần chứa `claimId` và `fencingToken` riêng của từng lần claim. Không dùng `renewLease(job)` như một phép kiểm tra hình thức rồi gửi Slack nếu nó thất bại; khi heartbeat không thành công, worker phải dừng trước khi bắt đầu side effect.

Đoạn `process` rút gọn giả định thao tác gửi hoàn tất trong lease hiện tại. Với job dài hoặc nhiều bước, cần chạy heartbeat định kỳ trong lúc xử lý và dừng khi heartbeat không gia hạn được; một lần `renewLease` trước khi gửi không thay thế heartbeat liên tục.

Trong triển khai thực tế, không nên xử lý batch lớn tuần tự nếu lease của các job đầu có thể hết hạn trước khi đến lượt job cuối. Chọn batch size phù hợp, xử lý song song có giới hạn hoặc claim theo từng job. Nếu chạy song song, vẫn phải giữ thứ tự theo message key đối với các job cập nhật cùng một message Slack.

## 11. Thời lượng lease và chiến lược heartbeat

Lease quá ngắn khiến job thường xuyên bị thu hồi khi hệ thống tải cao; lease quá dài làm chậm phục hồi khi worker chết. Chọn thời lượng dựa trên thời gian xử lý bình thường, timeout HTTP và khoảng thời gian heartbeat.

Một điểm khởi đầu có thể là:

- HTTP timeout của Slack thấp hơn thời gian lease.
- Heartbeat chạy khoảng một phần ba thời gian lease, có jitter nhỏ.
- Lease được gia hạn khi xử lý dài và chỉ khi owner/token còn hợp lệ.
- Nếu heartbeat thất bại hoặc database không truy cập được đủ lâu, worker dừng nhận công việc mới và tránh khởi phát side effect mới.
- Graceful shutdown ngừng claim job mới, cho phép job đang xử lý hoàn tất trong giới hạn thời gian; nếu không kịp, lease để hết hạn cho worker khác tiếp quản.

Không dựa vào đồng hồ local của từng container để xác định lease. Dùng database clock trong điều kiện claim, heartbeat và complete. Đồng hồ máy chủ cần được đồng bộ ở mức hạ tầng, nhưng so sánh lease tập trung trong database giảm sai lệch giữa worker.

## 12. Kiểm thử cạnh tranh và worker chết

Kiểm thử cần chứng minh một job không được hai claim hợp lệ cùng lúc và worker cũ không thể ghi trạng thái sau khi mất lease.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai worker claim cùng lúc | Mỗi job chỉ được một worker nhận; worker còn lại skip row đang khóa |
| Worker A giữ lease, worker B polling | B không claim job trước khi lease hết hạn |
| Worker A chết khi `PROCESSING` | Sau `leaseUntil`, worker B có thể claim lại với fencing token lớn hơn |
| Worker A hoạt động lại sau khi B claim | Heartbeat/complete với token cũ cập nhật 0 row |
| Worker A gia hạn đúng owner/token trước khi hết hạn | Lease được kéo dài |
| Worker A heartbeat sau khi lease đã hết hạn | Không gia hạn được bằng claim cũ |
| Worker A gửi Slack rồi mất lease trước khi ghi DB | Không được đánh dấu kết quả bằng owner cũ; xử lý nguy cơ duplicate/UNKNOWN |
| Worker gặp 429 | Job chuyển `RETRY_WAIT` theo `Retry-After` |
| Job vượt `max_attempts` | Chuyển `DEAD`, có thông tin lỗi an toàn |
| Hai job cùng cập nhật một root message | Publisher tuần tự hóa theo message key, không gửi snapshot cũ sau snapshot mới |
| Graceful shutdown | Worker ngừng claim mới và giải phóng hoặc để lease hết hạn có kiểm soát |

Nên dùng PostgreSQL thật hoặc Testcontainers để kiểm thử `FOR UPDATE SKIP LOCKED`, transaction isolation và row count. Mock repository không thể chứng minh hành vi khóa cạnh tranh của database. Dùng barrier/latch trong integration test để ép hai worker claim đồng thời, sau đó mô phỏng worker pause quá lease và hoạt động trở lại.

## 13. Metrics và vận hành

Theo dõi quyền sở hữu và lease để phát hiện worker chậm hoặc job bị kẹt:

- Số job `PENDING`, `PROCESSING`, `RETRY_WAIT`, `UNKNOWN` và `DEAD`.
- Số lease hết hạn và số lần job được claim lại.
- Thời lượng xử lý trung bình/p95/p99 và số heartbeat thất bại.
- Số lần fencing token từ chối cập nhật từ worker cũ.
- Số job vượt `max_attempts` và tuổi job lâu nhất chưa gửi.
- Số lần Slack trả 429, 5xx, lỗi scope hoặc channel.
- Tỷ lệ duplicate được phát hiện hoặc job chuyển `UNKNOWN`.

Log cần có `jobId`, `eventId`, `workerId`, `claimId`, `fencingToken`, `attempt` và `leaseUntil`. Không log token hoặc webhook URL. Khi cảnh báo lease hết hạn tăng, kiểm tra JVM pause/GC, thời gian HTTP, database latency, heartbeat scheduler và batch size.

## 14. Nguyên tắc áp dụng

- Dùng database hoặc broker làm nguồn điều phối chung; không dùng lock trong bộ nhớ để điều phối nhiều replica.
- Claim job nguyên tử trong transaction ngắn, rồi commit trước khi gọi Slack.
- Tạo `claimId` riêng cho từng lần nhận quyền và tăng `fencingToken` mỗi lần claim.
- Gia hạn lease bằng heartbeat có điều kiện; nếu heartbeat thất bại, coi như đã mất quyền.
- Mọi thao tác complete/retry/dead-letter phải kiểm tra status, claim ID, fencing token và lease còn hạn.
- Dùng đồng hồ database để so sánh lease và giới hạn thời gian HTTP phù hợp.
- Không giữ row lock trong lúc gọi Slack.
- Hiểu rằng fencing token bảo vệ database; Slack không tự kiểm tra token này, nên side effect cần publisher tuần tự hóa và chính sách idempotency/đối soát.
- Giới hạn retry, tôn trọng `Retry-After`, chuyển lỗi không thể phục hồi vào dead-letter.
- Kiểm thử cạnh tranh bằng database thật và giám sát lease, heartbeat, reclaim cùng stale worker.

Khi mỗi lần claim có chủ sở hữu, thời hạn và fencing token rõ ràng, nhiều worker có thể chia sẻ hàng đợi mà không cùng ghi một trạng thái job. Lease cho phép phục hồi sau crash; điều kiện cập nhật bảo vệ dữ liệu khỏi worker cũ; publisher được tuần tự hóa giúp kiểm soát các side effect gửi Slack trong môi trường nhiều replica.
