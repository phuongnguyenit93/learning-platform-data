# Retry có exponential backoff, jitter và giới hạn thời gian

Khi ứng dụng Java/Spring gửi thông báo qua Slack Incoming Webhooks hoặc Slack Web API, một request có thể thất bại do rate limit, lỗi dịch vụ tạm thời, mất kết nối hoặc timeout. Gửi lại ngay lập tức thường làm tình hình xấu hơn: nhiều worker cùng retry sẽ tạo thêm tải, tiếp tục bị giới hạn tốc độ và có thể gửi thông báo trùng.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, retry cần có lịch chờ tăng dần, jitter để phân tán các lần thử, giới hạn số lần thử và deadline cho toàn bộ tác vụ. Với Slack HTTP 429, phải tôn trọng `Retry-After`. Với timeout không rõ Slack đã nhận message hay chưa, cần xét khả năng duplicate trước khi gửi lại.

## 1. Vì sao cần retry có kiểm soát?

Retry giúp khôi phục những lỗi tạm thời mà không cần người vận hành gửi lại thủ công. Tuy nhiên, retry không phù hợp với mọi lỗi. Nếu token sai, scope thiếu hoặc channel không tồn tại, gửi cùng request nhiều lần sẽ không làm lỗi biến mất.

Các tình huống thường gặp:

| Tình huống | Đặc điểm | Hướng xử lý |
| --- | --- | --- |
| Slack trả HTTP `429` | Request vượt giới hạn tốc độ | Chờ ít nhất khoảng thời gian trong `Retry-After` rồi thử lại |
| Slack trả HTTP `5xx` | Lỗi phía dịch vụ hoặc thành phần trung gian | Retry có giới hạn với backoff và jitter |
| Kết nối bị reset hoặc timeout | Có thể chưa biết request đã tới Slack hay chưa | Phân loại kết quả; cân nhắc trạng thái `UNKNOWN` và nguy cơ gửi trùng |
| HTTP `400` do payload không hợp lệ | Request cần được sửa | Không retry cùng payload |
| `invalid_auth`, `token_revoked`, `missing_scope` | Credential hoặc quyền không đúng | Dừng retry tự động và sửa cấu hình |
| `channel_not_found`, `not_in_channel` | Đích gửi không hợp lệ hoặc bot chưa tham gia | Sửa route/channel membership trước khi gửi lại |

Một chính sách retry tốt trả lời được bốn câu hỏi: lỗi nào được retry, chờ bao lâu, được thử tối đa bao nhiêu lần và khi nào phải dừng vì hết thời gian xử lý.

## 2. Exponential backoff là gì?

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại. Thay vì retry liên tục sau một khoảng cố định, ứng dụng tăng dần thời gian nghỉ và áp dụng một mức trần.

Một công thức phổ biến cho thời gian chờ tối đa của lần retry thứ (n):

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

Ví dụ với `baseDelay = 1 giây`, `maxDelay = 30 giây`:

| Lần retry | Mức trần trước jitter |
| --- | ---: |
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |
| 6 trở đi | 30 giây |

Mức trần ngăn thời gian chờ tăng vô hạn. Các giá trị trên chỉ là ví dụ; cần chọn theo SLA của cảnh báo, timeout của Slack client và thời gian sự kiện còn hữu ích.

## 3. Vì sao cần jitter?

Nếu nhiều worker cùng nhận lỗi tại một thời điểm và đều dùng lịch `1, 2, 4, 8` giây, chúng sẽ retry gần như đồng thời. Khi Slack phục hồi hoặc hết cửa sổ rate limit, một đợt request mới có thể dồn tới cùng lúc. Hiện tượng này thường được gọi là *thundering herd*.

Jitter thêm yếu tố ngẫu nhiên vào thời gian chờ để phân tán các request. Một lựa chọn phổ biến là **full jitter**:

\[
delay_n = random(0, cap_n)
\]

Ví dụ nếu mức trần là 8 giây, mỗi worker chọn thời gian ngẫu nhiên từ 0 đến 8 giây. Các worker vì vậy không cùng thức dậy tại một mốc cố định.

Một số biến thể khác:

| Chiến lược | Cách chọn delay | Đặc điểm |
| --- | --- | --- |
| No jitter | `cap_n` | Dễ dự đoán nhưng dễ đồng bộ các worker |
| Full jitter | Ngẫu nhiên từ 0 tới `cap_n` | Phân tán tốt, thường phù hợp cho worker phân tán |
| Equal jitter | Một nửa `cap_n` cộng phần ngẫu nhiên còn lại | Giữ một mức chờ tối thiểu |
| Decorrelated jitter | Chọn ngẫu nhiên dựa trên delay trước và base delay | Biến thiên giữa các lần retry, cần lưu delay trước |

Với hệ thống gửi cảnh báo, full jitter là điểm bắt đầu đơn giản. Jitter không được làm request gửi sớm hơn thời điểm Slack yêu cầu trong header `Retry-After`.

## 4. Tôn trọng `Retry-After` khi Slack trả HTTP 429

Slack Web API dùng HTTP `429 Too Many Requests` khi request vượt giới hạn tốc độ và cung cấp header `Retry-After` cho biết số giây cần chờ trước khi gọi lại. Ứng dụng phải đọc header này và không retry trước thời điểm đó.

Ví dụ: nếu response có `Retry-After: 30`, worker cần chờ ít nhất 30 giây. Có thể cộng thêm một lượng jitter dương nhỏ để các worker không đồng loạt retry đúng giây thứ 30:

\[
delay = retryAfter + random(0, extraJitter)
\]

Không áp dụng `maxDelay` theo cách cắt ngắn `Retry-After`. Nếu Slack yêu cầu chờ 60 giây nhưng `maxDelay` của ứng dụng là 30 giây, vẫn phải chờ ít nhất 60 giây. Nếu thời gian đó vượt deadline của thông báo, đánh dấu hết hạn hoặc chuyển sang xử lý thủ công thay vì vi phạm `Retry-After`.

`Retry-After` là thời gian chờ tối thiểu cho request bị giới hạn. Với hệ thống có nhiều worker, nên điều phối retry theo phạm vi giới hạn phù hợp như workspace, phương thức API hoặc đích gửi, tránh để worker khác tiếp tục gửi cùng loại request trong lúc đang bị rate limit. Không giả định một lần nhận 429 chỉ ảnh hưởng duy nhất thread đã gửi request.

Khi dùng Slack Java SDK, cần xác định phiên bản SDK đang sử dụng có cung cấp HTTP status và response headers qua exception/response hay không. Nếu adapter không truy cập được `Retry-After`, hãy bổ sung lớp HTTP transport/interceptor phù hợp hoặc dùng client có thể đọc headers; không tự đoán thời gian chờ thay cho giá trị Slack trả về.

## 5. Phân loại lỗi trước khi quyết định retry

Không retry dựa trên việc “có exception” một cách chung chung. Adapter gửi Slack nên chuyển kết quả thành một nhóm lỗi có ý nghĩa cho tầng điều phối:

| Nhóm kết quả | Ví dụ | Retry? |
| --- | --- | --- |
| Thành công | Web API trả `ok: true`; Incoming Webhook trả HTTP `200` và body `ok` | Không |
| Rate limited | HTTP `429`, có `Retry-After` | Có, sau thời gian Slack chỉ định |
| Lỗi tạm thời có response | HTTP `5xx`; một số lỗi dịch vụ được xác định là tạm thời | Có giới hạn |
| Lỗi cấu hình/quyền | `invalid_auth`, `token_revoked`, `missing_scope`, `not_in_channel` | Không retry tự động cho tới khi sửa nguyên nhân |
| Lỗi payload | `invalid_payload`, tham số không hợp lệ | Không retry cùng payload |
| Kết quả chưa xác định | Timeout sau khi request có thể đã được gửi, connection reset khi đang chờ response | Retry có điều kiện vì có thể tạo duplicate |

Với Slack Web API, kiểm tra cả HTTP status lẫn trường `ok`/`error` trong response JSON. Một response API có thể truyền tải lỗi nghiệp vụ ở body; không được coi HTTP request thành công ở tầng transport là thông báo đã được Slack chấp nhận. Với Incoming Webhooks, kiểm tra hợp đồng riêng: HTTP `200` cùng body văn bản `ok`.

Lỗi kết nối xảy ra trước khi gửi request (ví dụ không mở được kết nối) có thể an toàn hơn để retry so với timeout sau khi body đã được gửi. Tuy nhiên, nhiều HTTP client không cung cấp bằng chứng đủ chính xác về thời điểm request được Slack nhận; nếu không xác định được, xử lý như `UNKNOWN`.

## 6. Giới hạn số lần thử và tổng thời gian xử lý

Backoff không thay thế deadline. Một thông báo cảnh báo có thể mất giá trị nếu được gửi sau khi sự cố đã kết thúc hoặc sau thời hạn người trực cần phản ứng.

Thiết lập ít nhất hai giới hạn:

- **`maxAttempts`:** tổng số lần gửi tối đa, bao gồm lần gửi đầu tiên. Ví dụ `maxAttempts = 5` nghĩa là một lần đầu và tối đa bốn lần retry.
- **`maxElapsedTime` hoặc deadline:** khoảng thời gian tối đa tính từ lúc thông báo được tạo tới lúc phải dừng retry. Ví dụ một cảnh báo có deadline 3 phút.

Trước khi xếp lịch retry, tính thời gian còn lại:

\[
remaining = deadline - now
\]

Chỉ lên lịch nếu `delay + requestTimeout` vẫn nằm trong thời gian còn lại. Nếu không đủ thời gian, chuyển job sang `EXPIRED`, `DEAD` hoặc hàng đợi xử lý thủ công theo chính sách. Không tiếp tục retry chỉ vì vẫn còn số lần thử.

Ví dụ cấu hình Spring:

```yaml
notification:
  retry:
    max-attempts: 5
    base-delay: 1s
    max-delay: 30s
    max-elapsed-time: 3m
    request-timeout: 10s
    retry-after-jitter: 1s
```

Các giá trị là ví dụ. Cảnh báo `CRITICAL` có thể có SLA khác với thông báo `INFO`; deadline cần phản ánh mức độ quan trọng và quy trình xử lý.

## 7. Tạo delay full jitter trong Java

Đoạn code sau tính mức trần exponential backoff với hệ số nhân 2 và chọn full jitter. `retryNumber` bắt đầu từ 1 cho lần retry đầu tiên, sau lần gửi ban đầu.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {
    private RetryDelay() {}

    public static Duration fullJitter(
        int retryNumber,
        Duration baseDelay,
        Duration maxDelay
    ) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber must be >= 1");
        }
        if (baseDelay.isNegative() || baseDelay.isZero()
            || maxDelay.compareTo(baseDelay) < 0) {
            throw new IllegalArgumentException("Invalid retry delay configuration");
        }

        long capMillis = maxDelay.toMillis();
        long upperBound = baseDelay.toMillis();

        for (int i = 1; i < retryNumber && upperBound < capMillis; i++) {
            upperBound = upperBound > capMillis / 2
                ? capMillis
                : Math.min(capMillis, upperBound * 2);
        }

        long delayMillis = ThreadLocalRandom.current().nextLong(upperBound + 1);
        return Duration.ofMillis(delayMillis);
    }
}
```

Trong ứng dụng thực tế, giới hạn `maxDelay` ở một giá trị hợp lý để phép cộng `upperBound + 1` không tràn số. Cấu hình cũng cần bảo đảm `baseDelay` và `maxDelay` có độ phân giải mili giây phù hợp. Nếu cần hỗ trợ duration rất lớn, dùng phép tính bão hòa (saturating arithmetic) và bộ sinh ngẫu nhiên phù hợp với miền giá trị đó.

## 8. Áp dụng `Retry-After` mà không retry sớm

Giá trị `Retry-After` từ Slack nên được ưu tiên hơn backoff tự tính. Hàm dưới đây nhận duration đã parse từ header và cộng jitter dương nhỏ. Khi header không có, dùng full jitter:

```java
public static Duration nextDelay(
    int retryNumber,
    Optional<Duration> retryAfter,
    Duration baseDelay,
    Duration maxDelay,
    Duration retryAfterJitter
) {
    if (retryAfter.isPresent()) {
        Duration minimum = retryAfter.get();
        if (minimum.isNegative()) {
            throw new IllegalArgumentException("Retry-After cannot be negative");
        }

        long extraMillis = retryAfterJitter.isNegative()
            ? 0
            : retryAfterJitter.toMillis();
        long jitterMillis = extraMillis == 0
            ? 0
            : ThreadLocalRandom.current().nextLong(extraMillis + 1);

        return minimum.plusMillis(jitterMillis);
    }

    return RetryDelay.fullJitter(retryNumber, baseDelay, maxDelay);
}
```

Trong code production, kiểm tra overflow khi cộng duration và parse header an toàn. Slack thường cung cấp số giây trong `Retry-After`; chỉ chuyển thành `Duration.ofSeconds(value)` sau khi xác thực giá trị. Nếu adapter nhận header không hợp lệ, ghi nhận lỗi giao thức và dùng chính sách fallback có kiểm soát thay vì tạo delay âm hoặc retry ngay lập tức.

Jitter sau `Retry-After` chỉ được cộng thêm, không trừ đi. Nếu deadline không cho phép chờ đủ thời gian và thực hiện thêm một request, không xếp lịch retry.

## 9. Retry bất đồng bộ bằng hàng đợi, không chặn thread

Không nên gọi `Thread.sleep()` trong controller hoặc giữ thread xử lý request chỉ để chờ backoff. Khi gửi thất bại, worker nên lưu thời điểm thử tiếp theo rồi nhả tài nguyên:

1. Ghi `status = RETRY_WAIT`.
2. Ghi `nextAttemptAt = now + delay`.
3. Lưu `attempts`, mã lỗi đã sanitize và deadline.
4. Trả worker về pool để xử lý job khác.
5. Scheduler/queue chỉ claim lại job khi `nextAttemptAt <= now` và job chưa hết deadline.

Ví dụ schema job:

```sql
ALTER TABLE notification_job
    ADD COLUMN next_attempt_at TIMESTAMPTZ,
    ADD COLUMN deadline_at TIMESTAMPTZ,
    ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 5,
    ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;

CREATE INDEX idx_notification_job_retry
    ON notification_job (status, next_attempt_at);
```

Worker cần kiểm tra deadline và attempt count trong cùng thao tác claim để tránh hai worker cùng quyết định job vẫn còn hạn. Nếu job hết hạn, chuyển sang trạng thái cuối phù hợp và ghi metric. Với transactional outbox, giữ event bền vững trong database để retry vẫn tiếp tục sau khi process restart.

## 10. Retry budget và ngăn retry storm

`maxAttempts` giới hạn từng job, nhưng khi Slack gặp sự cố diện rộng, hàng nghìn job có thể cùng retry đủ số lần. Retry budget giới hạn tổng lượng traffic phát sinh do retry trong một khoảng thời gian.

Một số cách áp dụng:

- Dùng token bucket cho retry của từng workspace hoặc nhóm API; mỗi lần retry tiêu thụ một token.
- Giới hạn số worker gửi Slack đồng thời và độ sâu hàng đợi.
- Khi budget cạn, hoãn job tới cửa sổ tiếp theo hoặc chuyển sang hàng đợi chờ; không xóa âm thầm các cảnh báo quan trọng.
- Tách ngân sách theo mức độ nghiêm trọng nếu nghiệp vụ yêu cầu cảnh báo critical có ưu tiên cao hơn.
- Kết hợp circuit breaker để tạm ngừng request khi Slack hoặc mạng đang lỗi liên tục; khi circuit half-open, chỉ cho một lượng nhỏ request kiểm tra.

Retry budget và circuit breaker là hai cơ chế khác nhau: budget giới hạn lượng retry, circuit breaker ngăn gọi một dependency đang có dấu hiệu lỗi. Không để cả HTTP client, Slack adapter, service và queue worker đều tự retry độc lập; nhiều tầng retry có thể nhân số request lên rất lớn. Chọn một tầng điều phối retry chính và để các tầng còn lại trả lỗi có cấu trúc.

## 11. Chú ý idempotency và nguy cơ gửi trùng

Retry an toàn hơn khi thao tác có tính idempotent. `chat.update` với cùng `channel`, `ts` và cùng snapshot nội dung thường có thể được gửi lại mà không tạo message mới. Ngược lại, `chat.postMessage` tạo message mới; nếu Slack đã đăng message nhưng response bị mất, retry có thể tạo message thứ hai.

Các nguyên tắc cần áp dụng:

- Gắn `eventId` ổn định cho mỗi sự kiện nghiệp vụ và lưu cùng lịch sử lần gửi.
- Không giả định Slack tự deduplicate `chat.postMessage` chỉ vì payload có `eventId`.
- Với timeout không rõ kết quả, dùng trạng thái `UNKNOWN` và đối soát trước khi quyết định gửi lại nếu yêu cầu nghiệp vụ cần tránh duplicate.
- Nếu chấp nhận retry `chat.postMessage`, đưa mã tham chiếu dễ nhận biết vào message để người vận hành nhận ra thông báo trùng.
- Với cập nhật trạng thái message gốc, dùng version và publisher tuần tự hóa để retry snapshot cũ không ghi đè snapshot mới.
- Không retry message đã được xác nhận thành công (`ok: true` hoặc webhook `200` + `ok`).

Transactional outbox giúp không mất ý định gửi khi process restart, nhưng không tự cung cấp exactly-once delivery giữa database và Slack. Trong trường hợp response bị mất sau khi Slack đã xử lý request, ứng dụng vẫn phải chọn giữa khả năng gửi trùng và khả năng cần đối soát thủ công.

## 12. Ví dụ chính sách retry cho Slack notification worker

Một chính sách điều phối có thể mô tả bằng code giả lập dưới đây. `SlackResult` là kiểu nội bộ do adapter tạo ra, bao gồm HTTP status, API error, Retry-After và mức độ chắc chắn của kết quả:

```java
void handleFailure(NotificationJob job, SlackResult result, Instant now) {
    if (result.isSuccess()) {
        repository.markSent(job.id(), result.channelId(), result.messageTs());
        return;
    }

    if (result.isPermanentFailure()) {
        repository.markDead(job.id(), result.safeErrorCode());
        return;
    }

    if (job.attempts() >= job.maxAttempts()) {
        repository.markDead(job.id(), "MAX_ATTEMPTS_EXCEEDED");
        return;
    }

    Duration delay = retryPolicy.nextDelay(job, result);
    Instant nextAttempt = now.plus(delay);
    Instant minimumCompletion = nextAttempt.plus(job.requestTimeout());

    if (!minimumCompletion.isBefore(job.deadlineAt())) {
        repository.markExpired(job.id(), result.safeErrorCode());
        return;
    }

    repository.scheduleRetry(
        job.id(),
        nextAttempt,
        result.safeErrorCode()
    );
}
```

Đây là ví dụ mô tả quyết định, không phải lớp hoàn chỉnh có thể biên dịch nguyên trạng. Trong môi trường nhiều worker, các thao tác `markSent`, `markDead`, `markExpired` và `scheduleRetry` phải kiểm tra lease owner/fencing token hoặc version để worker cũ không ghi đè kết quả của worker mới. Khi `result` là `UNKNOWN`, áp dụng chính sách riêng trước khi gọi `scheduleRetry`.

## 13. Kiểm thử retry policy

Không nên kiểm thử bằng cách chờ thật nhiều giây. Tách hàm tính delay và deadline khỏi HTTP client, dùng clock cố định và random source có thể kiểm soát trong test.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Lỗi tạm thời ở lần đầu | Tạo delay trong khoảng full jitter từ 0 tới base delay |
| Nhiều lần retry | Mức trần tăng theo cấp số nhân rồi dừng ở `maxDelay` |
| HTTP 429 có `Retry-After: 30` | Không xếp lịch trước 30 giây; jitter chỉ cộng thêm |
| `Retry-After` dài hơn maxDelay | Vẫn tôn trọng giá trị Slack, không cắt ngắn |
| Đã đạt `maxAttempts` | Chuyển trạng thái cuối, không tạo retry mới |
| Deadline còn ít hơn delay + request timeout | Đánh dấu hết hạn hoặc chuyển xử lý thủ công |
| `missing_scope` hoặc `invalid_auth` | Không retry cùng credential |
| HTTP 5xx | Retry có giới hạn và backoff |
| Timeout sau khi gửi request | Xử lý `UNKNOWN` và kiểm tra nguy cơ duplicate |
| Retry budget cạn | Hoãn hoặc ưu tiên theo chính sách, không tạo retry storm |
| Hai worker cùng xử lý một job | Chỉ owner hợp lệ được thay đổi trạng thái retry |

Trong integration test, mock Slack Web API/Incoming Webhook để tạo response 429, 5xx, lỗi quyền và timeout. Dùng database thật hoặc Testcontainers để kiểm tra `next_attempt_at`, deadline, claim và fencing token. Có thể dùng `Clock` giả lập để tiến thời gian mà không cần `Thread.sleep()`.

## 14. Metrics cần theo dõi

Theo dõi retry giúp nhận biết khi Slack hoặc mạng có vấn đề và đánh giá chính sách có đang tạo tải không cần thiết:

- Số lần retry theo workspace, API method, channel và mã lỗi.
- Tỷ lệ request 429 và thời gian chờ `Retry-After`.
- Số job `RETRY_WAIT`, `UNKNOWN`, `EXPIRED` và `DEAD`.
- Độ trễ từ lúc tạo notification tới lúc Slack chấp nhận.
- Số attempt trung bình và số job chạm `maxAttempts`.
- Retry budget còn lại và trạng thái circuit breaker.
- Số message duplicate được phát hiện hoặc phải đối soát.

Log nên chứa `eventId`, `attempt`, `nextAttemptAt`, `deadlineAt`, HTTP status và mã lỗi đã sanitize. Không ghi bot token, webhook URL hoặc payload nhạy cảm. Nếu tỷ lệ retry tăng đột ngột, kiểm tra Slack rate limit, network, token/scope, channel membership và hàng đợi trước khi tăng số worker.

## 15. Nguyên tắc áp dụng

- Chỉ retry lỗi tạm thời; sửa lỗi payload, quyền và route trước khi gửi lại.
- Dùng exponential backoff có mức trần để giảm áp lực lên Slack.
- Dùng jitter để phân tán request của nhiều worker.
- Với HTTP 429, tôn trọng `Retry-After` và không cắt ngắn thời gian Slack yêu cầu.
- Giới hạn cả `maxAttempts` lẫn tổng thời gian xử lý bằng deadline.
- Retry bất đồng bộ qua queue/outbox; không giữ request thread hoặc database lock trong lúc chờ.
- Có retry budget và circuit breaker để tránh retry storm.
- Xử lý timeout như kết quả có thể chưa xác định; cân nhắc duplicate của `chat.postMessage`.
- Chỉ một tầng điều phối retry chính để tránh nhân số lần gửi qua nhiều lớp.
- Theo dõi retry, backlog, deadline và lỗi cuối bằng metrics có thể hành động.

Exponential backoff giảm tần suất thử lại, jitter ngăn nhiều worker đồng bộ, còn giới hạn số lần thử và deadline bảo đảm thông báo không bị treo vô hạn. Kết hợp các cơ chế này với `Retry-After`, outbox và xử lý idempotency giúp hệ thống Java/Spring gửi cảnh báo đáng tin cậy mà không tạo thêm tải hoặc làm nhiễu channel khi Slack gặp sự cố.
