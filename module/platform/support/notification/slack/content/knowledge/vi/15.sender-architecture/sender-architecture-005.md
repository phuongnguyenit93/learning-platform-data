# Trạng thái chờ gửi, đang gửi, thành công, thất bại và hết hạn

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring không nên gửi mọi cảnh báo ngay trong luồng nghiệp vụ rồi quên kết quả. Slack có thể chậm, giới hạn tốc độ, từ chối quyền hoặc tạm thời không khả dụng. Một bộ gửi đáng tin cậy cần lưu trạng thái của từng thông báo để biết thông báo nào đang chờ, đang được worker xử lý, đã gửi thành công, thất bại hoặc đã quá hạn.

Mô hình trạng thái giúp worker retry có kiểm soát, vận hành tra cứu được nguyên nhân và hệ thống tránh gửi cảnh báo đã hết giá trị. Trạng thái trong cơ sở dữ liệu là trạng thái của quy trình gửi do ứng dụng quản lý; nó không phải trạng thái message do Slack cung cấp.

## Năm trạng thái chính

| Trạng thái | Ý nghĩa | Có được gửi tiếp không? |
| --- | --- | --- |
| `PENDING` | Thông báo đã được lưu và đang chờ đến lượt gửi hoặc chờ thời điểm retry | Có, khi đến `next_attempt_at` và chưa hết hạn |
| `SENDING` | Một worker đã nhận quyền xử lý và đang gọi Incoming Webhook hoặc Slack Web API | Chỉ worker đang sở hữu lượt gửi được cập nhật kết quả |
| `SENT` | Slack đã xác nhận chấp nhận thông báo; ứng dụng đã lưu kết quả gửi | Không gửi lại tự động |
| `FAILED` | Lỗi không thể tự retry, hoặc đã hết số lần thử theo chính sách | Không tự gửi lại; cần sửa cấu hình hoặc thao tác replay có kiểm soát |
| `EXPIRED` | Thời hạn gửi đã qua trước khi một lần gửi mới được bắt đầu | Không gửi nữa; thông báo đã mất giá trị theo chính sách nghiệp vụ |

`PENDING`, `SENDING` là trạng thái đang hoạt động. `SENT`, `FAILED`, `EXPIRED` là trạng thái kết thúc của một bản ghi gửi. Một lỗi tạm thời không nhất thiết làm thông báo thành `FAILED`: nếu còn cơ hội retry, worker đưa bản ghi trở lại `PENDING` cùng thời điểm thử lại.

## Vòng đời và chuyển trạng thái

Luồng thường gặp:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Lưu thông báo
    PENDING --> SENDING: Worker claim
    PENDING --> EXPIRED: Quá hạn trước khi gửi
    SENDING --> SENT: Slack xác nhận thành công
    SENDING --> PENDING: Lỗi tạm thời, còn lượt thử và còn hạn
    SENDING --> FAILED: Lỗi cố định hoặc hết lượt thử
    SENDING --> EXPIRED: Lần thử kết thúc, deadline đã qua
```

Quy tắc chuyển trạng thái:

- Tạo thông báo thành công trong database thì bắt đầu ở `PENDING`.
- Worker chỉ claim bản ghi `PENDING` đã đến `next_attempt_at` và còn hạn.
- Worker chuyển sang `SENDING` trước khi gọi Slack, đồng thời ghi nhận attempt và lease.
- Nếu Slack xác nhận thành công, lưu `SENT`, thời điểm gửi và `ts` nếu API trả về.
- Nếu lỗi có thể retry, tính `next_attempt_at` rồi chuyển về `PENDING`.
- Nếu lỗi không thể retry hoặc đã dùng hết lượt thử, chuyển `FAILED` và lưu mã lỗi đã làm sạch.
- Nếu deadline đến trước khi bắt đầu một lần gửi mới, chuyển `EXPIRED`.

Nếu request đã bắt đầu trước deadline và Slack xác nhận thành công sau deadline, vẫn ghi `SENT`: thông báo thực tế đã được Slack chấp nhận. `EXPIRED` có nghĩa ứng dụng quyết định không bắt đầu thêm lần gửi nào vì thời hạn đã qua; không dùng nó để che giấu một kết quả gửi chưa xác định.

## Phân biệt lỗi tạm thời và lỗi cố định

Quyết định retry dựa trên nguyên nhân lỗi, không dựa vào việc có exception hay không:

| Lỗi hoặc tín hiệu | Phân loại | Hành động và trạng thái tiếp theo |
| --- | --- | --- |
| HTTP `429` từ Slack | Tạm thời, bị rate limit | Đọc `Retry-After`; nếu lần thử kế tiếp còn trong deadline thì đặt `PENDING` |
| HTTP `5xx` | Thường là tạm thời | Backoff có jitter; đặt `PENDING` nếu còn lượt thử |
| Timeout hoặc lỗi mạng | Tạm thời nhưng có thể không rõ kết quả | Đánh dấu kết quả chưa xác định và đối soát/chọn chính sách duplicate trước khi retry |
| `invalid_payload`, `no_text` | Lỗi dữ liệu | Sửa payload; thường chuyển `FAILED` |
| `missing_scope` | Lỗi quyền/cấu hình | Cấp scope và cài đặt lại app; không retry liên tục |
| `channel_not_found`, `not_in_channel` | Lỗi route hoặc membership | Xác minh channel ID, workspace và membership; không retry mù quáng |
| `invalid_auth`, `token_revoked` | Credential không hợp lệ | Dừng gửi cho installation đó, sửa OAuth/secret; chuyển `FAILED` hoặc giữ trạng thái chờ xử lý theo chính sách |
| Hết số lần thử | Đã cạn retry budget | Chuyển `FAILED` và phát tín hiệu vận hành |
| Deadline đã qua trước lần thử mới | Không còn giá trị gửi | Chuyển `EXPIRED` |

Với Web API, response Slack thường có `ok=false` và `error` để phân loại lỗi nghiệp vụ. Với Incoming Webhooks, kiểm tra cả HTTP status và response body, ví dụ HTTP `200` cùng body `ok` mới được xem là thành công. Lỗi mạng hoặc timeout có thể xảy ra sau khi Slack đã nhận request; không thể kết luận chắc chắn rằng message chưa được gửi.

## Dữ liệu cần lưu cho mỗi thông báo

Một bảng notification có thể chứa các trường sau:

| Trường | Ý nghĩa |
| --- | --- |
| `id` | ID nội bộ của thông báo |
| `deduplication_key` | Khóa nghiệp vụ để ngăn tạo nhiều bản ghi cho cùng một sự kiện |
| `status` | Một trong các trạng thái `PENDING`, `SENDING`, `SENT`, `FAILED`, `EXPIRED` |
| `route_key` | Đích logic đã chọn, ví dụ `production-critical` |
| `team_id`, `channel_id` | Workspace và conversation đích đã xác minh |
| `payload` | Nội dung đã chuẩn bị để gửi, không chứa credential |
| `attempt_count`, `max_attempts` | Số lần đã thử và giới hạn retry |
| `next_attempt_at` | Thời điểm sớm nhất được phép thử tiếp |
| `expires_at` | Deadline cuối cùng để bắt đầu một lần gửi mới |
| `locked_by`, `locked_until`, `attempt_id` | Thông tin lease để phối hợp nhiều worker |
| `sent_at`, `slack_message_ts` | Thời điểm gửi thành công và timestamp Slack nếu có |
| `last_error_code`, `last_error_at` | Nguyên nhân thất bại gần nhất, đã loại bỏ dữ liệu nhạy cảm |
| `created_at`, `updated_at` | Thời điểm tạo và cập nhật bản ghi |

Ví dụ DDL rút gọn cho PostgreSQL:

```sql
CREATE TABLE slack_notification (
    id UUID PRIMARY KEY,
    deduplication_key VARCHAR(200) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    route_key VARCHAR(100) NOT NULL,
    team_id VARCHAR(80),
    channel_id VARCHAR(80),
    payload JSONB NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    next_attempt_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    locked_by VARCHAR(120),
    locked_until TIMESTAMPTZ,
    attempt_id UUID,
    sent_at TIMESTAMPTZ,
    slack_message_ts VARCHAR(40),
    last_error_code VARCHAR(120),
    last_error_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK (status IN ('PENDING', 'SENDING', 'SENT', 'FAILED', 'EXPIRED'))
);
```

DDL chỉ là mẫu khởi đầu. Tùy hệ thống, có thể tách từng lần gửi thành bảng `slack_notification_attempt` để lưu attempt ID, thời gian bắt đầu/kết thúc, HTTP status, mã lỗi và độ trễ. Không lưu bot token, Incoming Webhook URL hoặc signing secret trong payload hay bảng notification.

## Lưu thông báo trước khi gửi

Nếu nghiệp vụ cập nhật database rồi mới gọi Slack ngay, có thể xảy ra tình huống dữ liệu nghiệp vụ đã commit nhưng ứng dụng chết trước khi gửi. Mẫu transactional outbox giải quyết khoảng trống đó:

1. Trong cùng transaction nghiệp vụ, lưu thay đổi nghiệp vụ và một bản ghi notification/outbox ở trạng thái `PENDING`.
2. Commit transaction.
3. Worker nền đọc các bản ghi đến hạn và claim từng bản ghi.
4. Worker gửi qua Slack rồi cập nhật trạng thái.

Nhờ đó, sự kiện cần thông báo không bị mất chỉ vì tiến trình dừng giữa transaction và thao tác gửi. Không giữ transaction database mở trong lúc chờ HTTP tới Slack; việc gọi mạng nên diễn ra sau khi worker đã claim và commit lease.

Ví dụ lưu outbox trong Spring:

```java
@Transactional
public void recordIncident(Incident incident) {
    incidentRepository.save(incident);

    SlackNotification notification = SlackNotification.pending(
        UUID.randomUUID(),
        "incident:" + incident.getId() + ":opened",
        "production-critical",
        incident.toSlackPayload(),
        clock.instant().plus(Duration.ofMinutes(30)));

    notificationRepository.save(notification);
}
```

`SlackNotification.pending(...)` là factory nội bộ. Unique `deduplication_key` giúp ngăn cùng một sự kiện nghiệp vụ tạo nhiều bản ghi do request lặp. Nếu một sự cố có nhiều bản cập nhật cần gửi, mỗi loại sự kiện/phiên bản cần khóa riêng, ví dụ `incidentId + eventType + version`.

## Claim bản ghi an toàn khi có nhiều worker

Nhiều instance ứng dụng có thể cùng chạy dispatcher. Nếu mỗi worker chỉ đọc `PENDING` rồi mới cập nhật, hai worker có thể chọn cùng một thông báo và gửi trùng. Cần thao tác claim nguyên tử bằng transaction, row lock hoặc optimistic locking.

Ví dụ PostgreSQL dùng `FOR UPDATE SKIP LOCKED` để lấy một bản ghi đến hạn:

```sql
WITH candidate AS (
    SELECT id
    FROM slack_notification
    WHERE status = 'PENDING'
      AND next_attempt_at <= now()
      AND expires_at > now()
    ORDER BY next_attempt_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification n
SET status = 'SENDING',
    attempt_count = attempt_count + 1,
    locked_by = :worker_id,
    locked_until = now() + interval '90 seconds',
    attempt_id = :attempt_id,
    updated_at = now()
FROM candidate
WHERE n.id = candidate.id
RETURNING n.*;
```

Chạy claim trong transaction ngắn và commit trước khi gọi Slack. `locked_until` phải dài hơn timeout của request gửi cộng một khoảng an toàn. Nếu tác vụ có thể kéo dài, worker cần gia hạn lease. Khi cập nhật kết quả, dùng `id` cùng `attempt_id` hoặc version để tránh worker cũ ghi đè kết quả của một attempt mới.

Trước khi claim, một tác vụ dọn dẹp có thể chuyển các bản ghi `PENDING` đã qua `expires_at` sang `EXPIRED`. Điều kiện `expires_at > now()` trong câu claim cũng bảo đảm worker không bắt đầu một lần gửi mới cho bản ghi đã hết hạn.

## Worker gửi và cập nhật trạng thái

Worker thực hiện các bước theo thứ tự:

1. Claim một notification và chuyển sang `SENDING`.
2. Kiểm tra lần cuối deadline, route, installation và payload.
3. Gọi adapter Slack đồng bộ hoặc bất đồng bộ theo kiến trúc ứng dụng.
4. Nếu thành công, cập nhật `SENT`, `sent_at` và `slack_message_ts`.
5. Nếu lỗi tạm thời, tính thời điểm retry và trả về `PENDING`.
6. Nếu lỗi cố định hoặc cạn retry budget, cập nhật `FAILED`.

Ví dụ logic rút gọn:

```java
public void deliver(ClaimedNotification item) {
    try {
        DeliveryReceipt receipt = slackSender.send(item.routeKey(), item.payload());

        notificationRepository.markSent(
            item.id(),
            item.attemptId(),
            clock.instant(),
            receipt.messageTs());
    } catch (SlackRateLimitedException e) {
        scheduleRetry(item, e.retryAfter());
    } catch (SlackTemporaryException e) {
        scheduleRetry(item, backoff.nextDelay(item.attemptCount()));
    } catch (SlackPermanentException e) {
        notificationRepository.markFailed(
            item.id(), item.attemptId(), sanitize(e.code()));
    }
}
```

`slackSender`, `backoff` và các phương thức repository là thành phần nội bộ. Trong triển khai thực tế, cần bắt cả lỗi transport, exception SDK và response `ok=false`; không để exception chưa phân loại khiến bản ghi mắc kẹt ở `SENDING`. Các cập nhật phải kiểm tra `attempt_id` hiện tại để worker đã mất lease không ghi đè trạng thái mới hơn.

## Retry và thời điểm hết hạn

Khi lỗi có thể retry, worker tính `next_attempt_at` theo exponential backoff có jitter hoặc theo `Retry-After` từ Slack. Ví dụ công thức cơ bản:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^{n-1}) + jitter
\]

Với HTTP `429`, `Retry-After` là thời gian Slack yêu cầu chờ; không retry sớm hơn thời điểm đó. Với lỗi `5xx` hoặc lỗi mạng có thể retry, dùng backoff có giới hạn và jitter để nhiều worker không cùng dồn request vào Slack sau một sự cố.

Trước khi chuyển một lỗi tạm thời về `PENDING`, kiểm tra:

- `attempt_count` còn nhỏ hơn `max_attempts`.
- `next_attempt_at` nằm trước `expires_at`.
- Route và credential vẫn hợp lệ hoặc có cơ chế chờ xử lý cấu hình phù hợp.

Nếu hết retry budget, chuyển `FAILED`. Nếu lần thử tiếp theo không thể bắt đầu trước deadline, chuyển `EXPIRED` theo chính sách nghiệp vụ. Không giữ bản ghi `PENDING` mãi mãi sau khi đã mất giá trị, vì nó làm phình hàng đợi và che khuất tình trạng thực tế.

Ví dụ: cảnh báo build thành công có thể hết hạn sau 30 phút vì thông tin không còn hữu ích; cảnh báo sự cố production có thể có TTL dài hơn hoặc được cấu hình không hết hạn. TTL phải phản ánh giá trị nghiệp vụ của thông báo, không chọn một con số chung cho mọi loại cảnh báo.

## Xử lý worker chết khi trạng thái là `SENDING`

Worker có thể dừng sau khi claim nhưng trước khi gửi, hoặc sau khi Slack đã nhận message nhưng trước khi database được cập nhật. Lease (`locked_until`) giúp phát hiện bản ghi `SENDING` bị bỏ lại, nhưng không chứng minh request Slack đã được gửi hay chưa.

Khi lease hết hạn:

- Nếu có bằng chứng request chưa bắt đầu, có thể đưa bản ghi về `PENDING` hoặc `EXPIRED` tùy deadline.
- Nếu biết Slack từ chối request trước khi tạo message, phân loại lỗi và retry theo chính sách.
- Nếu kết quả không xác định vì timeout hoặc tiến trình chết sau khi gửi, ghi nhận `OUTCOME_UNKNOWN` trong attempt/error metadata và đối soát trước khi gửi lại.

Nếu hệ thống chọn tự động đưa mọi lease hết hạn về `PENDING`, hệ thống đang chấp nhận delivery at-least-once và nguy cơ duplicate. Slack Web API và Incoming Webhooks không cung cấp idempotency key tổng quát để đảm bảo một cảnh báo chỉ xuất hiện đúng một lần. Cần nói rõ lựa chọn này với nghiệp vụ, lưu correlation ID trong message và có cơ chế phát hiện/đối soát trùng.

Không đánh dấu `SENT` chỉ vì request đã được gửi đi; phải có response thành công hoặc bằng chứng xác nhận khác. Cũng không đánh dấu `EXPIRED` cho một request đang có kết quả không xác định chỉ để đóng bản ghi. Có thể giữ `SENDING` trong giai đoạn reconciliation hoặc chuyển sang `FAILED` với mã `OUTCOME_UNKNOWN` để yêu cầu kiểm tra thủ công, tùy mô hình trạng thái của hệ thống.

## Quan sát trạng thái và vận hành

Dashboard hoặc log vận hành nên thể hiện:

- Số lượng `PENDING` và độ tuổi của bản ghi chờ lâu nhất.
- Số lượng `SENDING` cùng số lease đã quá hạn.
- Tỷ lệ `SENT`, `FAILED`, `EXPIRED` theo route key và loại cảnh báo.
- Số lần retry trung bình, lỗi `429`, `5xx`, `missing_scope`, `not_in_channel` và token bị thu hồi.
- Thời gian từ lúc tạo notification đến khi Slack xác nhận gửi.
- Số kết quả `OUTCOME_UNKNOWN` cần đối soát.

Log nên chứa notification ID, correlation ID, route key, attempt ID, trạng thái trước/sau và mã lỗi đã làm sạch. Không log bot token, Incoming Webhook URL hoặc payload có dữ liệu nhạy cảm. Metric label cần có cardinality thấp; không dùng notification ID làm label metric.

Các thao tác vận hành như retry thủ công, replay `FAILED` hoặc gia hạn TTL cần được audit. Khi replay, tạo attempt mới và ghi người thực hiện/lý do; không sửa lịch sử lần gửi cũ để giả vờ lần đầu chưa xảy ra.

## Kiểm thử state machine

Kiểm thử chuyển trạng thái bằng unit test và repository integration test. Các kịch bản quan trọng:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Tạo notification mới | Trạng thái `PENDING` và có deadline/chính sách retry |
| Worker claim bản ghi đến hạn | Chuyển `SENDING`, tăng attempt và tạo lease |
| Slack xác nhận thành công | Chuyển `SENT`, lưu `sent_at` và `ts` nếu có |
| Slack trả HTTP `429` | Trở lại `PENDING` với `next_attempt_at` theo `Retry-After` |
| Lỗi tạm thời còn retry budget | Trở lại `PENDING` với backoff và jitter |
| Lỗi payload hoặc quyền cố định | Chuyển `FAILED`, không retry liên tục |
| Hết `max_attempts` | Chuyển `FAILED` |
| Deadline qua trước lần gửi mới | Chuyển `EXPIRED`, worker không claim |
| Worker chết trước khi gọi Slack | Lease hết hạn và bản ghi được phục hồi theo chính sách |
| Worker chết sau khi Slack nhận request | Đánh dấu kết quả chưa xác định và đối soát/áp dụng chính sách duplicate |
| Hai worker cùng poll | Chỉ một worker claim được cùng bản ghi |
| Worker cũ trả response sau khi mất lease | Không ghi đè attempt mới bằng `attempt_id` cũ |
| Cùng event được ghi hai lần | Unique deduplication key ngăn tạo hai notification |

Nên dùng clock giả trong unit test để kiểm tra deadline và backoff mà không phải chờ thời gian thật. Repository test với PostgreSQL hoặc database tương thích cần xác minh `FOR UPDATE SKIP LOCKED`, claim đồng thời và transaction boundary. Integration test với Slack workspace thử nghiệm xác nhận sender trả receipt đúng và phân loại response thật.

## Nguyên tắc thiết kế

- Lưu notification trước khi gửi; dùng transactional outbox khi thông báo gắn với transaction nghiệp vụ.
- Dùng `PENDING`, `SENDING`, `SENT`, `FAILED`, `EXPIRED` với chuyển trạng thái có quy tắc.
- Chỉ claim bản ghi đến hạn và chưa hết hạn; dùng lock/lease để phối hợp nhiều worker.
- Retry lỗi tạm thời theo `Retry-After` hoặc backoff có jitter; lỗi cấu hình không retry mù quáng.
- Dùng deadline theo giá trị nghiệp vụ; thông báo hết hạn không được bắt đầu lần gửi mới.
- Lưu attempt, correlation ID, route và mã lỗi; không lưu hoặc log credential.
- Phân biệt `SENT` với request đã gửi nhưng chưa rõ kết quả; không tuyên bố exactly-once delivery.
- Audit thao tác replay và bảo đảm worker cũ không ghi đè trạng thái mới.

Quản lý vòng đời thông báo bằng trạng thái rõ ràng giúp bộ gửi Slack trong Java/Spring hoạt động ổn định khi có nhiều worker, rate limit, lỗi mạng và deadline. Khi trạng thái, retry budget, lease và thời hạn gửi được lưu nhất quán, nhóm vận hành biết thông báo nào đã đến Slack, thông báo nào cần xử lý và thông báo nào không còn nên gửi.
