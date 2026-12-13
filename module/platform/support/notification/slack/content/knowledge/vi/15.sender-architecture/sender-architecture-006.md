# Định danh thông báo, số lần thử và lịch sử kết quả

## 1. Vì sao bộ gửi cần định danh và lịch sử?

Một sự kiện nghiệp vụ có thể tạo ra nhiều thông báo Slack. Ví dụ, khi `billing-api` gặp lỗi thanh toán, hệ thống có thể gửi cảnh báo vào channel trực vận hành, gửi bản cập nhật đã làm sạch đến channel Slack Connect của khách hàng, rồi thêm các reply khi sự cố tiến triển. Nếu chỉ gọi Slack API rồi ghi một dòng log, ứng dụng khó biết thông báo nào thuộc sự kiện nào, đã gửi đến đâu, đã thử bao nhiêu lần và có thể gửi lại an toàn hay không.

Kiến trúc sender cần lưu được ba nhóm thông tin:

- **Định danh:** liên kết thông báo với sự kiện nghiệp vụ, người nhận và message Slack.
- **Số lần thử:** ghi nhận mỗi lần ứng dụng cố gắng gửi, thời điểm bắt đầu, kết quả và lý do thất bại.
- **Lịch sử kết quả:** giữ lại các lần gửi thành công, thất bại, bị giới hạn tốc độ hoặc chưa xác định kết quả để hỗ trợ vận hành và đối soát.

Mục tiêu là bảo đảm mỗi sự kiện được xử lý có kiểm soát, tránh tạo nhiều message gốc do retry, có thể truy vết kết quả và tiếp tục xử lý khi worker hoặc ứng dụng khởi động lại.

## 2. Phân biệt các loại định danh

Không nên dùng một ID duy nhất cho mọi lớp. Mỗi định danh phục vụ một phạm vi khác nhau:

| Định danh | Chủ thể | Ví dụ | Dùng để làm gì? |
|---|---|---|---|
| `event_id` | Sự kiện nghiệp vụ phát sinh trong ứng dụng | `evt-2026-004281` | Đối chiếu với incident, order hoặc tác vụ gốc |
| `notification_id` | Một thông báo logic được tạo từ sự kiện | UUID | Theo dõi nội dung và vòng đời thông báo |
| `delivery_id` | Một lần phân phối thông báo đến một đích cụ thể | UUID | Theo dõi riêng từng channel hoặc người nhận |
| `idempotency_key` | Khóa nhận diện yêu cầu phân phối tương đương | `billing:evt-...:internal-alert` | Chặn tạo delivery trùng khi cùng sự kiện được xử lý lại |
| `attempt_id` | Một lần ứng dụng thử gửi delivery | UUID | Liên kết request, response và lỗi của một lần thử |
| `attempt_number` | Số thứ tự lần thử trong một delivery | `1`, `2`, `3` | Theo dõi retry và giới hạn số lần thử |
| Slack `channel` | Conversation Slack đích | `C012ABCDEF` | Xác định nơi message được gửi |
| Slack `ts` | Một message cụ thể trong conversation | `"1733834700.000200"` | Tham chiếu message đã được Slack tạo |
| Slack `thread_ts` | Message gốc của thread | `"1733834700.000200"` | Gắn reply vào đúng thread |

`event_id` thuộc hệ thống nghiệp vụ; Slack không cấp ID này. `notification_id`, `delivery_id` và `attempt_id` do ứng dụng tạo. Slack cấp `channel` và `ts` sau khi thao tác thành công. Không dùng `event_id` thay cho `ts`, cũng không tự tạo `ts` từ đồng hồ máy.

`ts` nên được lưu dưới dạng `String` và được kết hợp với `channel_id` khi tham chiếu message. Không chuyển timestamp này sang `double` hoặc cắt phần thập phân vì có thể làm thay đổi định danh.

## 3. Một event có thể tạo nhiều delivery

Trong thực tế, một sự kiện không nhất thiết chỉ có một người nhận. Cần tách thông báo logic khỏi từng lần phân phối:

```mermaid
flowchart TD
    A[Business event: event_id] --> B[Notification: notification_id]
    B --> C[Delivery noi bo: delivery_id A]
    B --> D[Delivery doi tac: delivery_id B]
    C --> E[Attempts 1, 2, ...]
    D --> F[Attempts 1, 2, ...]
    E --> G[Slack channel noi bo]
    F --> H[Slack Connect channel]
```

Ví dụ `PAYMENT_FAILURE` có thể tạo:

- Một delivery đến channel nội bộ, chứa thông tin kỹ thuật đã được phép chia sẻ cho đội vận hành.
- Một delivery đến channel Slack Connect, chứa bản cập nhật đã làm sạch cho khách hàng.

Hai delivery có thể cùng `event_id` và `notification_id`, nhưng có `delivery_id`, `idempotency_key`, audience và trạng thái độc lập. Nếu gửi nội bộ thành công nhưng gửi cho đối tác thất bại, không cần gửi lại delivery nội bộ.

Với mỗi đích, lưu `channel_id` hoặc loại đích gửi đã được cấu hình. Không lưu bot token hoặc Incoming Webhook URL trong bản ghi delivery; secret thuộc kho quản lý credential riêng.

## 4. Thiết kế idempotency key

**Idempotency** giúp ứng dụng nhận biết một yêu cầu phân phối đã được tạo trước đó. Khi event được phát lại do broker redelivery, worker khởi động lại hoặc người dùng gửi lại request, hệ thống có thể tìm delivery hiện có thay vì tạo thêm một message logic mới.

Một idempotency key nên phản ánh phạm vi phân phối. Ví dụ:

```text
slack:{workspace_id}:{event_id}:{destination_key}:{notification_kind}:{revision}
```

Các thành phần có ý nghĩa:

- `workspace_id`: tránh trộn cùng một event giữa nhiều Slack workspace.
- `event_id`: định danh ổn định của sự kiện nghiệp vụ.
- `destination_key`: đích logic, chẳng hạn `internal-alerts` hoặc `customer-shared`.
- `notification_kind`: phân biệt cảnh báo ban đầu, cập nhật phục hồi hoặc báo cáo.
- `revision`: chỉ thay đổi khi chủ đích tạo một phiên bản thông báo mới.

Không dùng nội dung message làm idempotency key. Hai sự kiện khác nhau có thể có cùng nội dung; ngược lại, cùng một sự kiện có thể được render lại với thời gian hoặc số liệu khác nhau. Không dùng channel name làm định danh ổn định vì tên channel có thể đổi; hãy dùng khóa đích logic và channel ID đã được cấu hình.

Nếu cùng một sự kiện cần gửi một cảnh báo mới có chủ đích, hãy tạo `notification_kind` hoặc `revision` mới. Nếu không, lần phát lại cùng event phải tìm lại delivery cũ. Ranh giới này cần được xác định trong nghiệp vụ thay vì dựa vào việc so sánh chuỗi message.

Đặt unique constraint ở database cho idempotency key. Kiểm tra trước bằng `SELECT` rồi mới insert là chưa đủ khi có nhiều worker đồng thời; hai worker có thể cùng không tìm thấy bản ghi. Unique constraint là hàng rào cuối cùng để chỉ một delivery logic được tạo.

## 5. Mô hình trạng thái của delivery

Một delivery cần có trạng thái hiện tại để worker và dashboard biết bước tiếp theo. Bộ trạng thái minh họa:

| Trạng thái | Ý nghĩa | Có thể chuyển tiếp sang |
|---|---|---|
| `PENDING` | Đã tạo, đang chờ worker xử lý | `PROCESSING`, `CANCELLED` |
| `PROCESSING` | Một worker đang giữ quyền xử lý delivery | `SENT`, `RETRY_WAIT`, `FAILED`, `UNKNOWN` |
| `RETRY_WAIT` | Lỗi tạm thời; chờ đến `next_attempt_at` | `PROCESSING`, `FAILED`, `CANCELLED` |
| `SENT` | Slack xác nhận thao tác gửi thành công và ứng dụng đã lưu tham chiếu | Trạng thái kết thúc của lần phân phối này |
| `FAILED` | Lỗi không thể tự retry hoặc đã hết ngân sách thử | Có thể được xử lý thủ công bằng một delivery mới theo chính sách |
| `UNKNOWN` | Không biết Slack đã nhận thao tác hay chưa, thường do timeout hoặc mất response | `SENT`, `RETRY_WAIT`, `FAILED` sau khi đối soát |
| `CANCELLED` | Delivery bị hủy theo yêu cầu hoặc chính sách | Trạng thái kết thúc |

`SENT` có nghĩa Slack đã xác nhận tạo hoặc chia sẻ message, không có nghĩa người nhận đã đọc. Slack API response không phải bằng chứng người dùng đã xem hoặc xử lý cảnh báo.

`UNKNOWN` rất quan trọng. Nếu request timeout sau khi Slack đã xử lý `chat.postMessage` nhưng trước khi ứng dụng nhận response, ứng dụng không có `ts` để lưu và cũng không thể kết luận message chưa được tạo. Gửi lại ngay có thể tạo message trùng. Hãy giữ trạng thái chưa xác định và thực hiện đối soát theo chính sách.

## 6. Vòng đời một delivery

Luồng thông thường có các bước:

1. Nhận business event và xác định `event_id` ổn định.
2. Tạo `notification_id` và các delivery theo quy tắc định tuyến.
3. Tạo mỗi delivery bằng `idempotency_key` có unique constraint.
4. Worker claim một delivery đang `PENDING` hoặc đã đến hạn `RETRY_WAIT`.
5. Tạo attempt record trước khi gọi Slack.
6. Gửi message bằng Web API hoặc Incoming Webhooks.
7. Phân loại response, cập nhật attempt và trạng thái delivery.
8. Nếu thành công, lưu `channel_id`, `ts` và `thread_ts` nếu có.
9. Nếu lỗi tạm thời, đặt `next_attempt_at`; nếu lỗi vĩnh viễn, chuyển `FAILED`; nếu kết quả không rõ, chuyển `UNKNOWN`.

Với Incoming Webhooks, response xác nhận thông thường chỉ là `ok` và không cung cấp `channel` cùng `ts` như `chat.postMessage`. Delivery vẫn có thể được đánh dấu `SENT` nếu webhook xác nhận thành công, nhưng `slack_message_ts` có thể để trống. Nếu nghiệp vụ cần tham chiếu message, permalink hoặc tiếp tục thread dựa trên timestamp, hãy dùng Web API hoặc xây dựng một luồng nhận sự kiện/đối soát riêng.

Không giữ transaction database mở trong lúc chờ request mạng. Claim delivery và ghi attempt trong một transaction ngắn, commit, sau đó gọi Slack ngoài transaction. Khi nhận kết quả, mở transaction mới để lưu response và cập nhật trạng thái.

## 7. Thiết kế bảng lưu trữ

Một mô hình quan hệ có thể chia thành ba bảng: notification, delivery và attempt. Ví dụ SQL dưới đây dùng cú pháp gần PostgreSQL; điều chỉnh kiểu UUID, timestamp và cú pháp index theo database của dự án.

```sql
CREATE TABLE slack_notification (
    notification_id UUID PRIMARY KEY,
    event_id        VARCHAR(160) NOT NULL,
    notification_kind VARCHAR(80) NOT NULL,
    revision        INTEGER NOT NULL DEFAULT 1,
    payload_ref     VARCHAR(300),
    created_at      TIMESTAMPTZ NOT NULL,
    UNIQUE (event_id, notification_kind, revision)
);

CREATE TABLE slack_delivery (
    delivery_id       UUID PRIMARY KEY,
    notification_id   UUID NOT NULL REFERENCES slack_notification(notification_id),
    idempotency_key   VARCHAR(400) NOT NULL UNIQUE,
    workspace_id      VARCHAR(80) NOT NULL,
    destination_key   VARCHAR(120) NOT NULL,
    channel_id        VARCHAR(80),
    status            VARCHAR(24) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    max_attempts      INTEGER NOT NULL,
    next_attempt_at   TIMESTAMPTZ,
    lease_until       TIMESTAMPTZ,
    slack_message_ts  VARCHAR(40),
    slack_thread_ts   VARCHAR(40),
    last_error_code   VARCHAR(120),
    last_error_at     TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL,
    updated_at        TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_slack_delivery_due
    ON slack_delivery (status, next_attempt_at);

CREATE TABLE slack_delivery_attempt (
    attempt_id       UUID PRIMARY KEY,
    delivery_id      UUID NOT NULL REFERENCES slack_delivery(delivery_id),
    attempt_number   INTEGER NOT NULL,
    outcome          VARCHAR(32) NOT NULL,
    started_at       TIMESTAMPTZ NOT NULL,
    finished_at      TIMESTAMPTZ,
    http_status      INTEGER,
    slack_error_code VARCHAR(120),
    retry_after_seconds INTEGER,
    duration_ms      BIGINT,
    slack_message_ts VARCHAR(40),
    error_class      VARCHAR(160),
    error_summary    VARCHAR(500),
    UNIQUE (delivery_id, attempt_number)
);

CREATE INDEX idx_slack_attempt_delivery
    ON slack_delivery_attempt (delivery_id, attempt_number);
```

Các điểm thiết kế:

- `slack_notification` đại diện một thông báo logic phát sinh từ event.
- `slack_delivery` theo dõi một đích nhận, trạng thái hiện tại và tham chiếu Slack.
- `slack_delivery_attempt` lưu lịch sử từng lần thử.
- `idempotency_key` phải unique để chống tạo delivery logic trùng.
- `attempt_count` là bộ đếm tổng số lần ứng dụng đã bắt đầu thử gửi; không chỉ đếm số lần retry sau lần đầu.
- `slack_message_ts` và `slack_thread_ts` là chuỗi, không phải kiểu số dấu phẩy động.
- `error_summary` chỉ chứa thông tin đã làm sạch; không lưu token, URL webhook hoặc toàn bộ payload nhạy cảm.

Nếu hệ thống có nhiều loại transport, có thể thêm `transport_type` như `WEB_API` hoặc `INCOMING_WEBHOOK` vào delivery. Credential được tra từ cấu hình bảo mật dựa trên workspace và destination, không được sao chép vào bảng lịch sử.

## 8. Ghi lịch sử attempt trước và sau khi gửi

Attempt record cho phép trả lời các câu hỏi vận hành: lần thử bắt đầu khi nào, lỗi thuộc nhóm nào, Slack trả HTTP status gì, có `Retry-After` bao lâu và lần nào đã tạo message.

Một attempt có thể có các outcome:

| Outcome | Diễn giải |
|---|---|
| `STARTED` | Đã ghi nhận attempt và worker chuẩn bị gọi Slack |
| `SUCCEEDED` | Slack xác nhận thành công; có thể lưu `channel` và `ts` |
| `API_REJECTED` | Slack trả `ok: false`, ví dụ thiếu scope hoặc channel không hợp lệ |
| `RATE_LIMITED` | Slack trả HTTP 429; cần tuân thủ `Retry-After` |
| `TRANSPORT_ERROR` | Lỗi kết nối có bằng chứng request không được gửi hoặc bị từ chối trước khi xử lý |
| `TIMED_OUT` | Request vượt thời hạn; kết quả có thể chưa xác định |
| `UNKNOWN` | Không thể kết luận Slack đã xử lý request hay chưa |

Ghi attempt `STARTED` trước khi gọi Slack để khi process bị dừng đột ngột, hệ thống vẫn biết đã có một lần thử được khởi tạo. Sau khi có kết quả, cập nhật outcome, `finished_at`, thời lượng và mã lỗi. Có thể giữ bản ghi attempt như lịch sử bất biến về mặt nghiệp vụ: chỉ trường kết quả của attempt đang mở được cập nhật một lần, không sửa lại các attempt đã hoàn tất để che dấu diễn biến.

Với yêu cầu audit nghiêm ngặt, có thể tách event log append-only khỏi bảng attempt vận hành. Bảng delivery giữ trạng thái hiện tại; event log ghi các chuyển trạng thái theo thứ tự để tái dựng lịch sử.

## 9. Claim delivery an toàn khi có nhiều worker

Nếu nhiều worker cùng đọc các delivery đang chờ, cần cơ chế claim để chỉ một worker xử lý một delivery tại một thời điểm. Có thể dùng transaction, row lock và lease.

Với PostgreSQL, một mẫu claim thường dùng `FOR UPDATE SKIP LOCKED`:

```sql
BEGIN;

SELECT delivery_id
FROM slack_delivery
WHERE status IN ('PENDING', 'RETRY_WAIT')
  AND (next_attempt_at IS NULL OR next_attempt_at <= NOW())
  AND (lease_until IS NULL OR lease_until < NOW())
ORDER BY created_at
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- Trong cùng transaction:
-- 1. Đặt status = 'PROCESSING'.
-- 2. Đặt lease_until = NOW() + INTERVAL '60 seconds'.
-- 3. Tăng attempt_count.
-- 4. Tạo attempt record với outcome = 'STARTED'.

COMMIT;
```

Đây là ví dụ khái niệm; câu lệnh update thực tế phải dùng `delivery_id` vừa chọn và kiểm tra số dòng được cập nhật. Không giữ row lock trong khi gọi Slack. Lease cho phép worker khác tiếp quản khi process chết, nhưng hết lease không chứng minh Slack chưa nhận request. Trước khi gửi lại delivery có attempt `STARTED` chưa hoàn tất, hãy đánh dấu attempt cũ là `UNKNOWN` và áp dụng quy trình đối soát. Lease nên dài hơn thời gian xử lý dự kiến hoặc được gia hạn khi request còn chạy.

Nếu database không hỗ trợ `SKIP LOCKED`, có thể dùng optimistic locking với cột `version`, compare-and-set update hoặc cơ chế claim riêng. Dù dùng cách nào, việc claim phải nguyên tử và chỉ một worker được nhận quyền gửi delivery tại một thời điểm.

## 10. Java model cho delivery và attempt

Một số kiểu Java minh họa:

```java
import java.util.UUID;

public enum DeliveryStatus {
    PENDING,
    PROCESSING,
    RETRY_WAIT,
    SENT,
    FAILED,
    UNKNOWN,
    CANCELLED
}

public enum AttemptOutcome {
    STARTED,
    SUCCEEDED,
    API_REJECTED,
    RATE_LIMITED,
    TRANSPORT_ERROR,
    TIMED_OUT,
    UNKNOWN
}

public record DeliveryClaim(
    UUID deliveryId,
    UUID attemptId,
    int attemptNumber,
    String workspaceId,
    String destinationKey,
    String channelId,
    String text,
    String rootTs
) {}

public record SlackSendResult(
    boolean ok,
    String channelId,
    String messageTs,
    String errorCode,
    Integer httpStatus,
    Integer retryAfterSeconds
) {}
```

`DeliveryClaim` chứa dữ liệu cần cho lần gửi. Nếu message được render từ payload lưu riêng, có thể chỉ truyền `payloadRef` và nạp nội dung đã được kiểm soát trước khi gọi Slack. Không đặt bot token hoặc webhook URL trong record này.

## 11. Tách claim, gửi và ghi kết quả

Một sender service nên tách ba giai đoạn để transaction database không bị giữ trong thời gian gọi mạng:

```java
public void dispatch(UUID deliveryId) {
    DeliveryClaim claim = deliveryRepository.claim(deliveryId);
    if (claim == null) {
        return; // Delivery đã được worker khác claim hoặc chưa đến hạn.
    }

    SlackSendResult result;
    try {
        result = slackGateway.send(claim);
    } catch (SocketTimeoutException timeout) {
        deliveryRepository.recordUnknown(
            claim.attemptId(), "request_timeout"
        );
        return;
    } catch (IOException networkError) {
        deliveryRepository.recordTransportOutcome(
            claim.attemptId(),
            classifyTransportOutcome(networkError),
            safeErrorCode(networkError)
        );
        return;
    }

    if (result.ok()) {
        deliveryRepository.recordSuccess(
            claim.attemptId(),
            result.channelId(),
            result.messageTs()
        );
    } else {
        deliveryRepository.recordApiFailure(
            claim.attemptId(),
            result.errorCode(),
            result.httpStatus(),
            result.retryAfterSeconds()
        );
    }
}
```

Đây là cấu trúc minh họa; tên repository, gateway, `classifyTransportOutcome` và exception cần điều chỉnh theo HTTP client hoặc Slack SDK đang dùng. Các phương thức `claim`, `recordSuccess` và `record...Failure` nên chạy trong transaction ngắn riêng biệt. Bộ phân loại cần trả về `UNKNOWN` nếu không thể xác định request đã đến Slack hay chưa; chỉ ghi `TRANSPORT_ERROR` khi có bằng chứng request chưa được Slack xử lý. Không truyền exception message thô vào `safeErrorCode` nếu nó có thể chứa header hoặc secret.

Nếu Slack SDK trả response object với `isOk() == false`, xử lý đó là API failure và đọc `getError()`. Nếu SDK ném `SlackApiException` hoặc `IOException`, hãy phân tích response/status có sẵn trước khi phân loại. Không gom mọi exception thành một lỗi retry được.

## 12. Chính sách retry và giới hạn số lần thử

Retry là một lần thử mới sau lần gửi đầu tiên thất bại hoặc chưa có kết quả. `max_attempts` nên được hiểu là tổng số lần gửi tối đa, bao gồm lần đầu.

Ví dụ `max_attempts = 5` có nghĩa:

- Attempt 1: lần gửi đầu tiên.
- Attempt 2 đến 5: tối đa bốn lần thử lại.
- Khi attempt 5 thất bại theo loại lỗi có thể retry, delivery chuyển `FAILED` hoặc trạng thái cần can thiệp theo chính sách; không tự tạo attempt 6.

Một lịch backoff minh họa:

| Lần thử tiếp theo | Thời gian chờ cơ sở |
|---|---:|
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |

Thời gian thực tế nên thêm jitter và có giới hạn trên. Công thức cơ bản:

\[
delay_n = \min(cap, base \times 2^{n-1}) + jitter
\]

Khi Slack trả HTTP 429, `Retry-After` là thời gian tối thiểu cần chờ. Không retry sớm hơn giá trị này; có thể thêm jitter nhỏ sau thời điểm Slack cho phép để phân tán tải. Với lỗi xác thực, thiếu scope, channel không hợp lệ hoặc request sai schema, retry không giải quyết được nguyên nhân và cần chuyển sang `FAILED` hoặc trạng thái chờ sửa cấu hình.

Phân loại gợi ý:

| Tình huống | Hành động |
|---|---|
| HTTP 429 / rate limited | `RETRY_WAIT`, dùng `Retry-After` |
| Một số HTTP 5xx hoặc lỗi kết nối tạm thời | Retry có giới hạn và backoff |
| `missing_scope` | `FAILED` hoặc chờ quản trị viên cấp quyền; không retry liên tục |
| `invalid_auth` / `token_revoked` | Dừng gửi cho credential đó và cảnh báo quản trị |
| `not_in_channel` | Chờ sửa membership hoặc route; không retry theo vòng lặp |
| `channel_not_found` / `is_archived` | Kiểm tra đích gửi và cập nhật mapping được phê duyệt |
| JSON không hợp lệ hoặc nội dung vượt giới hạn | Sửa payload; không retry cùng payload |
| Timeout không rõ kết quả | `UNKNOWN`, đối soát trước khi gửi lại |

## 13. Vì sao không thể bảo đảm exactly-once với một lời gọi Slack?

Database và Slack là hai hệ thống độc lập. Không có một transaction phân tán chung bảo đảm commit đồng thời cả hai. Có thể xảy ra tình huống:

1. Ứng dụng gửi `chat.postMessage`.
2. Slack tạo message thành công.
3. Response bị mất trên đường truyền hoặc process chết trước khi lưu `ts` vào database.
4. Database vẫn cho thấy attempt chưa có kết quả cuối cùng.

Khi khởi động lại, ứng dụng không thể chỉ dựa vào database để biết message đã xuất hiện trên Slack hay chưa. Nếu gửi lại, có thể tạo duplicate. Nếu không gửi lại, có thể bỏ sót cảnh báo nếu Slack thực sự chưa nhận request.

Vì vậy, nên mô tả bảo đảm thực tế là **at-least-once có kiểm soát và đối soát**, kết hợp idempotency ở tầng ứng dụng. Không tuyên bố exactly-once chỉ vì đã có unique constraint trên `idempotency_key`: unique constraint ngăn tạo delivery logic trùng, nhưng không ngăn Slack nhận hai HTTP request giống nhau sau một timeout không rõ kết quả.

Để giảm khả năng duplicate:

- Lưu attempt `STARTED` trước khi gọi Slack.
- Dùng `event_id` và idempotency key ổn định.
- Lưu `channel` và `ts` ngay khi nhận response thành công.
- Đặt `UNKNOWN` khi không thể kết luận kết quả.
- Có quy trình đối soát hoặc can thiệp thủ công cho delivery `UNKNOWN`.
- Không retry ngay các request có khả năng Slack đã xử lý.

## 14. Đối soát delivery ở trạng thái `UNKNOWN`

`UNKNOWN` không nên là trạng thái treo vô thời hạn. Hệ thống cần quy trình xác định bước tiếp theo. Một số nguồn đối soát có thể gồm:

- Event hoặc callback từ Slack nếu app đã đăng ký và có quyền nhận loại sự kiện tương ứng.
- Tra cứu message trong phạm vi conversation đã biết bằng Slack Web API, nếu use case và OAuth scope cho phép.
- Dashboard hoặc quy trình kiểm tra thủ công của người vận hành.
- Dữ liệu từ transport hoặc gateway nếu có bằng chứng request chưa rời khỏi ứng dụng.

Không thêm history scope chỉ để giải quyết mọi timeout nếu ứng dụng không có yêu cầu đọc conversation. Có thể đưa delivery `UNKNOWN` vào hàng đợi đối soát riêng và yêu cầu người vận hành xác nhận khi không có tín hiệu đủ tin cậy.

Kết quả đối soát có thể dẫn đến:

- `SENT`: tìm thấy message tương ứng hoặc có bằng chứng Slack đã xác nhận thành công; lưu `channel` và `ts` nếu xác định được.
- `RETRY_WAIT`: có bằng chứng request chưa được Slack xử lý hoặc đã xác nhận không có message, và retry còn trong giới hạn.
- `FAILED`: không thể tiếp tục tự động hoặc cần sửa cấu hình.
- Giữ `UNKNOWN`: bằng chứng chưa đủ; chờ thao tác tiếp theo.

Không suy ra message đã gửi chỉ từ việc worker đã bắt đầu request. Cũng không kết luận chưa gửi chỉ vì không có `ts` trong database.

## 15. Transactional outbox và độ bền của event

Nếu sự kiện nghiệp vụ được tạo trong một transaction database, có thể dùng **Transactional Outbox** để không mất event giữa lúc commit nghiệp vụ và gửi thông báo.

Trong cùng transaction với thay đổi nghiệp vụ, ứng dụng ghi một outbox row. Worker đọc outbox, tạo notification/delivery và xử lý gửi sau khi transaction commit.

```mermaid
flowchart TD
    A[Business transaction] --> B[Cap nhat du lieu nghiep vu]
    A --> C[Insert outbox event]
    B --> D[Commit transaction]
    C --> D
    D --> E[Outbox dispatcher]
    E --> F[Create notification/delivery idempotently]
    F --> G[Slack sender workers]
    G --> H[Persist attempts and results]
```

Outbox bảo đảm event được lưu cùng thay đổi nghiệp vụ. Nó không làm cho thao tác gửi Slack trở thành exactly-once; delivery vẫn cần idempotency, attempt history và xử lý trạng thái không xác định.

Nếu broker đã được dùng, có thể publish event qua outbox relay hoặc CDC. Consumer vẫn phải chịu được redelivery và dùng idempotency key để không tạo delivery logic trùng.

## 16. Lưu lịch sử kết quả có ích cho vận hành

Lịch sử cần đủ để điều tra và hỗ trợ nhưng không biến database thành nơi lưu mọi dữ liệu Slack. Nên lưu metadata có cấu trúc:

| Dữ liệu | Nên lưu? | Lý do |
|---|---|---|
| `event_id`, `notification_id`, `delivery_id` | Có | Liên kết với nghiệp vụ và luồng gửi |
| `attempt_number`, `started_at`, `finished_at` | Có | Biết số lần thử và thời gian xử lý |
| HTTP status và Slack error code | Có | Phân loại lỗi và theo dõi xu hướng |
| `Retry-After` | Có khi nhận được | Giải thích lịch retry |
| `channel_id`, Slack `ts`, `thread_ts` | Có khi xác định được | Tham chiếu message và thread |
| `duration_ms`, `outcome` | Có | Đo độ trễ và tỷ lệ thành công |
| Token, webhook URL, proxy credential | Không | Đây là thông tin xác thực |
| File bytes hoặc toàn bộ request/response | Thường không | Tăng rủi ro dữ liệu và dung lượng lưu trữ |
| Nội dung message đầy đủ | Chỉ khi có nhu cầu và chính sách rõ | Có thể chứa dữ liệu nhạy cảm hoặc thông tin khách hàng |

Nếu cần lưu payload để retry, hãy lưu ở kho có kiểm soát quyền truy cập, mã hóa khi lưu và áp dụng retention. Ưu tiên lưu tham chiếu đến payload đã render hoặc phiên bản template cùng dữ liệu tối thiểu cần thiết. Không ghi nguyên văn lỗi HTTP hoặc exception nếu chúng có thể chứa token hay URL bí mật.

## 17. Audit event và lịch sử chuyển trạng thái

Đối với hệ thống cần kiểm toán, có thể ghi một event cho mỗi chuyển trạng thái:

| Trường audit | Nội dung |
|---|---|
| `audit_id` | ID duy nhất của sự kiện audit |
| `delivery_id` | Delivery được thay đổi |
| `from_status` | Trạng thái trước đó |
| `to_status` | Trạng thái mới |
| `reason_code` | Lý do chuyển trạng thái |
| `actor_type` | `WORKER`, `SYSTEM` hoặc `OPERATOR` |
| `actor_id` | Worker hoặc người vận hành nếu cần |
| `occurred_at` | Thời điểm chuyển trạng thái |
| `attempt_id` | Attempt liên quan nếu có |

Ví dụ lịch sử:

```text
PENDING -> PROCESSING   reason=worker_claimed
PROCESSING -> RETRY_WAIT reason=slack_rate_limited
RETRY_WAIT -> PROCESSING reason=retry_due
PROCESSING -> SENT       reason=slack_ok
```

Audit log nên append-only và chỉ ghi mã lý do ổn định. Không dùng nội dung exception tùy ý làm reason code. Lịch sử này cho phép dựng lại diễn biến mà không phải dựa vào log text rời rạc từ nhiều pod.

## 18. Định danh và lịch sử khi gửi vào thread

Với thông báo dùng thread, lưu rõ:

- `root_ts`: `ts` của message gốc.
- `reply_ts`: `ts` của reply cụ thể sau khi gửi thành công.
- `channel_id`: conversation chứa thread.
- `notification_id` hoặc `incident_id`: định danh nghiệp vụ liên kết với thread.

Mỗi reply là một delivery hoặc một message action riêng theo mô hình nghiệp vụ. Không ghi đè `root_ts` bằng `reply_ts` của cập nhật mới. Khi gửi reply tiếp theo, dùng `thread_ts = root_ts`.

Nếu reply được gửi với `reply_broadcast: true`, đó vẫn là cùng một reply thuộc thread; broadcast chỉ thay đổi cách hiển thị. Lịch sử attempt nên ghi lại thuộc tính broadcast đã dùng để giải thích vì sao một cập nhật xuất hiện ở luồng chính của channel.

## 19. Theo dõi retry nội bộ và retry bên trong SDK

Một `attempt_number` trong database thường đại diện cho một lần ứng dụng giao việc gửi đến Slack gateway. Tuy nhiên, một số client có thể tự retry ở tầng HTTP. Ví dụ, `AsyncMethodsClient` của Java Slack SDK có cơ chế queue và xử lý HTTP 429 theo cấu hình.

Do đó, cần phân biệt:

- **Application attempt:** một lần worker gọi sender/gateway cho delivery.
- **Transport attempt:** một HTTP request thực tế được gửi qua mạng.
- **SDK internal retry:** lần gọi HTTP bổ sung do SDK tự thực hiện trong cùng một application attempt.

Nếu chỉ cần lịch sử nghiệp vụ, application attempt thường đủ. Nếu cần audit từng HTTP request, cần instrumentation hoặc response/transport hook phù hợp với SDK, hoặc tự quản lý retry ở tầng ứng dụng. Không tăng `attempt_count` một cách giả tạo nếu SDK tự retry mà ứng dụng không quan sát được từng request.

Tránh đồng thời bật retry tự động trong SDK và một vòng retry độc lập ở worker mà không phối hợp. Hai tầng retry có thể nhân số request, kéo dài deadline và làm lịch sử khó giải thích. Chọn rõ tầng chịu trách nhiệm cho HTTP 429, số lần thử tối đa và tổng deadline.

## 20. Quan sát hiệu quả sender

Các metric giúp nhận biết sender đang gửi ổn định hay bị backlog:

| Metric | Ý nghĩa |
|---|---|
| `slack_delivery_created_total` | Tổng delivery được tạo |
| `slack_delivery_sent_total` | Tổng delivery đã gửi thành công |
| `slack_delivery_failed_total` | Tổng delivery thất bại cuối cùng |
| `slack_delivery_unknown_total` | Delivery chưa xác định kết quả |
| `slack_delivery_retry_total` | Số lần ứng dụng lên lịch retry |
| `slack_attempt_duration_seconds` | Thời gian một application attempt |
| `slack_delivery_queue_age_seconds` | Tuổi của delivery đang chờ |
| `slack_delivery_attempts` | Số lần thử trung bình hoặc phân bố số lần thử |
| `slack_rate_limited_total` | Số lần bị Slack giới hạn tốc độ |

Dùng nhãn giới hạn như `transport`, `outcome`, `environment` và `error_class`. Tránh dùng `event_id`, `delivery_id`, channel name hoặc tenant tùy ý làm metric label vì cardinality sẽ tăng rất nhanh. Các ID cụ thể phù hợp hơn trong log có kiểm soát hoặc hệ thống trace.

Đặt cảnh báo vận hành cho backlog tăng liên tục, tuổi delivery quá cao, tỷ lệ `UNKNOWN` tăng, tỷ lệ `FAILED` tăng và số lần rate limit bất thường. Dashboard nên cho phép tìm theo `event_id` hoặc `delivery_id` mà không hiển thị secret hoặc payload nhạy cảm.

## 21. Kiểm thử idempotency, retry và lịch sử

Một bộ kiểm thử có giá trị nên tập trung vào các tình huống gây lỗi thực tế:

1. Cùng một event được nhận hai lần: chỉ tạo một notification/delivery cho cùng idempotency key.
2. Hai worker cùng claim một delivery: chỉ một worker nhận được claim hợp lệ.
3. Slack trả `ok: true`: delivery chuyển `SENT`, attempt lưu `SUCCEEDED`, channel và `ts` được lưu nguyên vẹn.
4. Slack trả `ok: false`: lưu mã lỗi và chuyển trạng thái theo phân loại.
5. HTTP 429: lưu `Retry-After` và không gửi lại trước thời điểm cho phép.
6. HTTP 5xx: retry theo backoff và dừng ở `max_attempts`.
7. `missing_scope` hoặc `invalid_auth`: không retry vô hạn.
8. Timeout sau khi Slack có thể đã xử lý request: delivery chuyển `UNKNOWN`, không tạo message mới ngay.
9. Worker chết sau khi claim: lease hết hạn cho phép worker khác tiếp quản theo chính sách.
10. Worker chết sau khi Slack thành công nhưng trước khi lưu response: hệ thống giữ khả năng đối soát và không giả định chắc chắn chưa gửi.
11. Delivery nội bộ thành công nhưng delivery đối tác thất bại: chỉ retry delivery đối tác.
12. Lịch sử attempt vẫn giữ được thứ tự và không chứa token hoặc nội dung nhạy cảm.

Kiểm thử database nên chạy với transaction và concurrency thật ở mức cần thiết để xác nhận unique constraint, lock hoặc optimistic version. Mock Slack API để mô phỏng response và timeout; integration test dùng workspace thử nghiệm, channel riêng và token có scope tối thiểu.

## 22. Ví dụ xuyên suốt: incident có hai đích nhận

Giả sử `billing-api` phát hiện lỗi thanh toán. Business transaction tạo `event_id = evt-2026-004281` và một outbox event. Dispatcher tạo notification `notification_id` tương ứng và hai delivery:

- `delivery_id` nội bộ với destination `internal-alerts`.
- `delivery_id` đối tác với destination `customer-shared`.

Worker claim delivery nội bộ, tạo attempt 1, gọi Slack và nhận `ok: true`. Nó lưu `channel_id`, `ts` và đánh dấu `SENT`. Worker khác xử lý delivery đối tác nhưng gặp HTTP 429; attempt ghi `RATE_LIMITED`, delivery chuyển `RETRY_WAIT` theo `Retry-After`. Khi đến hạn, worker claim lại delivery đối tác và gửi thành công. Hai delivery có lịch sử độc lập dù cùng thuộc một event.

Nếu request đối tác timeout và kết quả không rõ, delivery chuyển `UNKNOWN`. Hệ thống thực hiện đối soát theo chính sách trước khi retry để giảm nguy cơ gửi hai cảnh báo cho khách hàng.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> SENT: Slack ok true
    PROCESSING --> RETRY_WAIT: Loi tam thoi / 429
    PROCESSING --> FAILED: Loi khong retry / het so lan thu
    PROCESSING --> UNKNOWN: Timeout khong ro ket qua
    RETRY_WAIT --> PROCESSING: Den han retry
    UNKNOWN --> SENT: Doi soat thay message
    UNKNOWN --> RETRY_WAIT: Xac nhan co the thu lai
    UNKNOWN --> FAILED: Can can thiep
    SENT --> [*]
    FAILED --> [*]
```

## 23. Những lỗi thiết kế thường gặp

- **Dùng Slack `ts` làm event ID:** `ts` chỉ có sau khi Slack tạo message; nó không đại diện cho sự kiện nghiệp vụ.
- **Dùng một ID cho notification và mọi delivery:** khó theo dõi khi một event gửi đến nhiều audience hoặc channel.
- **Không có unique constraint cho idempotency key:** hai worker có thể tạo delivery trùng trong race condition.
- **Tạo idempotency key từ nội dung message:** nội dung có thể thay đổi hoặc trùng giữa các event khác nhau.
- **Đếm retry không nhất quán:** `max_attempts` phải tính cả lần gửi đầu tiên.
- **Chỉ ghi log sau khi gửi:** process chết giữa request và log sẽ làm mất bằng chứng về attempt.
- **Giữ transaction database trong khi gọi Slack:** gây lock lâu và làm giảm khả năng xử lý đồng thời.
- **Retry mọi lỗi:** lỗi scope, token hoặc channel không được khắc phục bằng retry.
- **Coi timeout là chắc chắn chưa gửi:** Slack có thể đã xử lý request; cần trạng thái `UNKNOWN`.
- **Tuyên bố exactly-once nhờ unique key:** unique key chỉ chống tạo delivery logic trùng trong database, không bảo đảm Slack chỉ nhận một HTTP request.
- **Không tách lịch sử từng delivery:** một đích thành công có thể bị gửi lại khi đích khác thất bại.
- **Không phân biệt SDK retry và application retry:** số lần HTTP thực tế có thể khác số attempt mà worker ghi nhận.
- **Lưu token hoặc webhook URL trong attempt history:** biến audit database thành nơi chứa secret.
- **Ghi toàn bộ payload vào log:** tăng rủi ro lộ dữ liệu và khó kiểm soát retention.

## 24. Nguyên tắc triển khai

Hãy tạo định danh riêng cho event, notification, delivery và attempt. Dùng idempotency key có unique constraint để chống tạo delivery logic trùng; lưu từng lần thử trước và sau khi gọi Slack; phân loại lỗi để chọn retry phù hợp; và giữ trạng thái `UNKNOWN` khi không biết chắc Slack đã xử lý request hay chưa.

Tách notification khỏi từng delivery để một event có thể gửi đến nhiều audience độc lập. Lưu `channel_id`, Slack `ts` và `thread_ts` khi có response thành công; giữ timestamp dưới dạng chuỗi. Dùng transactional outbox nếu cần bảo đảm event không mất giữa transaction nghiệp vụ và sender. Cuối cùng, giữ lịch sử có cấu trúc, không lưu secret, và đo backlog, retry, failure cùng trạng thái chưa xác định để đội vận hành có thể truy vết toàn bộ vòng đời thông báo.
