# Lưu `scheduled_message_id` khác với `ts` của thông điệp đã gửi

## 1. Hai định danh thuộc hai giai đoạn khác nhau

Slack hỗ trợ lên lịch gửi một message trong tương lai bằng Web API `chat.scheduleMessage`. Khi Slack chấp nhận lịch, response trả về `scheduled_message_id`. Đến thời điểm đã đặt, Slack mới đăng message vào conversation và message đó có `ts` riêng.

Hai giá trị này không thể thay thế cho nhau:

- **`scheduled_message_id`** định danh một mục đang chờ trong hàng đợi scheduled messages của Slack. Ứng dụng dùng nó để tra cứu hoặc hủy lịch trước khi message được đăng.
- **`ts`** định danh message thực tế sau khi Slack đăng message vào channel hoặc DM. Ứng dụng dùng nó để reply trong thread, cập nhật, xóa hoặc lấy permalink của message đã tồn tại.

Vì thế, khi lưu lịch gửi, cần có cột riêng cho `scheduled_message_id` và `message_ts`. Lúc vừa schedule thành công, có thể đã có `scheduled_message_id` nhưng chưa có `message_ts`. Sau khi message được đăng và ứng dụng thu thập được message event hoặc tra cứu được message, mới điền `message_ts`.

## 2. Vòng đời của một scheduled message

Luồng cơ bản có hai giai đoạn:

1. Ứng dụng gọi `chat.scheduleMessage` với `channel`, nội dung và `post_at`.
2. Slack xác nhận lịch bằng `scheduled_message_id`.
3. Trong thời gian chờ, ứng dụng có thể liệt kê hoặc hủy lịch bằng API dành cho scheduled messages.
4. Đến thời điểm đã đặt, Slack đăng message vào conversation.
5. Message đã đăng có `ts` bình thường như message gửi bằng `chat.postMessage`.
6. Ứng dụng lưu `ts` để quản lý message đã tồn tại.

```mermaid
sequenceDiagram
    participant App as Java/Spring app
    participant API as Slack Web API
    participant Queue as Slack scheduled queue
    participant Channel as Slack conversation
    App->>API: chat.scheduleMessage(channel, text, post_at)
    API->>Queue: Tao scheduled item
    API-->>App: ok=true, scheduled_message_id
    Note over App: Luu scheduled_message_id; message_ts chua co
    Queue->>Channel: Dang message den han
    Channel-->>App: message event voi channel va ts
    Note over App: Luu message_ts rieng voi scheduled_message_id
```

Một scheduled message là một lịch gửi một lần. Nếu cần thông báo lặp theo ngày hoặc tuần, ứng dụng vẫn cần scheduler riêng để tạo lần schedule tiếp theo sau mỗi kỳ hoặc sau khi xác nhận lần trước đã được xử lý.

## 3. Response của `chat.scheduleMessage` không phải response của `chat.postMessage`

Ví dụ request:

```http
POST https://slack.com/api/chat.scheduleMessage
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8

{
  "channel": "C012ABCDEF",
  "text": "Bắt đầu bảo trì hệ thống trong 15 phút nữa.",
  "post_at": 1797156000
}
```

`post_at` là Unix timestamp tính bằng giây. Ví dụ response thành công:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "scheduled_message_id": "Q1298393284",
  "post_at": "1797156000",
  "message": {
    "text": "Bắt đầu bảo trì hệ thống trong 15 phút nữa.",
    "type": "delayed_message",
    "subtype": "bot_message"
  }
}
```

Response xác nhận một scheduled item đã được tạo. `message` trong response mô tả nội dung đang chờ; nó không phải message đã xuất hiện trong channel và không cung cấp `ts` của message cuối cùng. Không lấy `scheduled_message_id` gán vào cột `ts`, cũng không tự tạo `ts` bằng cách chuyển `post_at` thành chuỗi.

Khi gọi `chat.postMessage` trực tiếp, Slack trả `channel` và `ts` của message vừa tạo. Với `chat.scheduleMessage`, response trả `scheduled_message_id` và `post_at`; message timestamp chỉ xuất hiện khi message thực sự được đăng.

## 4. Phân biệt các trường cần lưu

| Trường | Kiểu lưu gợi ý | Thời điểm có giá trị | Dùng cho việc gì? |
|---|---|---|---|
| `channel_id` | `VARCHAR` | Khi tạo delivery | Conversation đích |
| `scheduled_message_id` | `VARCHAR` | Sau khi `chat.scheduleMessage` trả `ok: true` | Hủy hoặc đối chiếu lịch đang chờ |
| `post_at` | `BIGINT` hoặc timestamp UTC | Khi tạo lịch | Thời điểm Slack dự kiến đăng message |
| `message_ts` | `VARCHAR` | Sau khi message đã được đăng và thu thập được | Định danh message thực tế |
| `thread_ts` | `VARCHAR`, nullable | Khi lịch được tạo như reply hoặc khi có thread context | Timestamp message gốc của thread |
| `status` | Enum hoặc `VARCHAR` | Xuyên suốt vòng đời | Theo dõi trạng thái lịch và message |
| `event_id` | `VARCHAR`/UUID | Từ nghiệp vụ | Liên kết với sự kiện nguồn |
| `delivery_id` | UUID | Khi tạo delivery | Định danh lần phân phối trong ứng dụng |

`scheduled_message_id` là chuỗi opaque do Slack cấp. Hãy lưu nguyên văn, không parse phần số, không suy luận prefix `Q` và không chuyển sang kiểu timestamp. `message_ts` cũng nên được lưu dưới dạng chuỗi vì đó là định danh message Slack, dù hình thức của nó giống Unix timestamp có phần thập phân.

`post_at` và `message_ts` có hình thức gần giống thời gian nhưng ý nghĩa khác nhau. `post_at` là thời điểm dự kiến gửi, còn `message_ts` là ID của message đã được tạo trong một conversation.

## 5. Ví dụ schema lưu lịch và message

Có thể lưu lịch Slack và message thực tế trong cùng bảng nếu vòng đời đơn giản:

```sql
CREATE TABLE slack_scheduled_delivery (
    delivery_id           UUID PRIMARY KEY,
    event_id              VARCHAR(160) NOT NULL,
    idempotency_key       VARCHAR(400) NOT NULL UNIQUE,
    workspace_id          VARCHAR(80) NOT NULL,
    channel_id            VARCHAR(80) NOT NULL,
    scheduled_message_id  VARCHAR(120),
    post_at_epoch_seconds BIGINT NOT NULL,
    message_ts            VARCHAR(40),
    thread_ts             VARCHAR(40),
    status                VARCHAR(32) NOT NULL,
    template_id           VARCHAR(120),
    template_version      INTEGER,
    created_at            TIMESTAMPTZ NOT NULL,
    updated_at            TIMESTAMPTZ NOT NULL,
    posted_at             TIMESTAMPTZ,
    cancelled_at          TIMESTAMPTZ,
    last_error_code       VARCHAR(120)
);

CREATE UNIQUE INDEX uq_slack_scheduled_id
    ON slack_scheduled_delivery (workspace_id, channel_id, scheduled_message_id)
    WHERE scheduled_message_id IS NOT NULL;

CREATE UNIQUE INDEX uq_slack_posted_message
    ON slack_scheduled_delivery (workspace_id, channel_id, message_ts)
    WHERE message_ts IS NOT NULL;
```

Hai index riêng bảo vệ hai loại định danh ở đúng phạm vi. `message_ts` chỉ duy nhất trong phạm vi conversation; vì vậy cần kết hợp `channel_id` khi tạo khóa duy nhất. `scheduled_message_id` được lưu cùng workspace và channel để tránh đối chiếu nhầm giữa các installation.

Nếu hệ thống lưu nhiều attempt hoặc cần audit chi tiết, có thể tách `slack_scheduled_delivery` và bảng lịch sử attempt. Dù chọn schema nào, không dùng một cột `slack_message_id` mơ hồ để chứa lúc thì schedule ID, lúc thì message timestamp.

## 6. Tạo scheduled message bằng Java Slack SDK

Java Slack SDK cung cấp `MethodsClient.chatScheduleMessage(...)`. Ví dụ:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatScheduleMessageResponse;

import java.time.Duration;
import java.time.Instant;

public record ScheduledDelivery(
    String eventId,
    String channelId,
    String scheduledMessageId,
    long postAtEpochSeconds
) {}

public interface ScheduledDeliveryRepository {
    ScheduledDelivery saveScheduled(
        String eventId,
        String channelId,
        String scheduledMessageId,
        long postAtEpochSeconds
    );
}

public class SlackScheduleService {
    private final MethodsClient methods;
    private final ScheduledDeliveryRepository repository;

    public SlackScheduleService(
            MethodsClient methods,
            ScheduledDeliveryRepository repository) {
        this.methods = methods;
        this.repository = repository;
    }

    public ScheduledDelivery schedule(
            String channelId,
            String text,
            Instant scheduledAt,
            String eventId) throws Exception {

        Instant now = Instant.now();
        if (!scheduledAt.isAfter(now)) {
            throw new IllegalArgumentException("Scheduled time must be in the future");
        }
        if (scheduledAt.isAfter(now.plus(Duration.ofDays(120)))) {
            throw new IllegalArgumentException("Slack scheduling is limited to 120 days");
        }

        long postAt = scheduledAt.getEpochSecond();

        ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
            .channel(channelId)
            .text(text)
            .postAt(postAt)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack schedule rejected: " + response.getError()
            );
        }

        String scheduledMessageId = response.getScheduledMessageId();
        if (scheduledMessageId == null || scheduledMessageId.isBlank()) {
            throw new IllegalStateException(
                "Slack acknowledged schedule without scheduled_message_id"
            );
        }

        return repository.saveScheduled(
            eventId,
            channelId,
            scheduledMessageId,
            postAt
        );
    }
}
```

`ScheduledDeliveryRepository` là lớp do ứng dụng định nghĩa. Ví dụ tập trung vào điểm quan trọng: lấy `scheduled_message_id` từ response và lưu riêng; không đọc `response.getTs()` vì schedule response không phải response của `chat.postMessage`.

Trong production, nên tạo bản ghi `SCHEDULING` trước khi gọi Slack và cập nhật thành `SCHEDULED` sau khi nhận response. Nếu Slack đã tạo lịch nhưng database không lưu được response, delivery phải được đưa vào trạng thái cần đối soát thay vì gọi schedule lại ngay.

## 7. Hủy lịch bằng Java Slack SDK

Khi người vận hành hủy một lịch còn chờ, truyền schedule ID vào `scheduledMessageId`:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatDeleteScheduledMessageResponse;

public void cancel(
        MethodsClient methods,
        String channelId,
        String scheduledMessageId) throws Exception {

    ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack scheduled-message cancellation failed: " + response.getError()
        );
    }
}
```

Sau khi response xác nhận `ok: true`, cập nhật delivery thành `CANCELLED`. Nếu Slack trả `invalid_scheduled_message_id`, lịch có thể đã bị xóa, đã đăng hoặc đã đi vào khoảng thời gian không còn cho phép hủy. Đối soát trạng thái trước khi thử thao tác khác.

## 8. Chuyển thời gian địa phương thành `post_at`

Slack yêu cầu `post_at` là Unix timestamp tính bằng giây. Hãy chuyển một thời điểm có timezone rõ ràng thành `Instant`, sau đó lấy `getEpochSecond()`.

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime localScheduleTime = LocalDateTime.of(2026, 12, 15, 9, 0);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant scheduledAt = localScheduleTime.atZone(zone).toInstant();

long postAt = scheduledAt.getEpochSecond();
```

Không chuyển `LocalDateTime` trực tiếp thành epoch vì nó không chứa timezone. Một thời điểm `09:00` có thể là các thời điểm UTC khác nhau tùy khu vực. Lưu cả thời điểm UTC và timezone nghiệp vụ nếu người dùng tạo lịch theo giờ địa phương.

Không dùng `toEpochMilli()` làm `post_at`; API nhận giây, không phải milliseconds. Nếu truyền milliseconds, Slack sẽ hiểu đó là một thời điểm xa ngoài giới hạn và có thể trả `time_too_far`.

## 9. Giới hạn và điều kiện của Slack scheduling

Theo tài liệu Slack hiện tại:

- Có thể lên lịch message tối đa **120 ngày** trong tương lai.
- Không thể lên lịch hơn **30 message trong cùng một cửa sổ 5 phút cho cùng một channel**; vượt giới hạn có thể nhận `restricted_too_many`.
- `post_at` phải là thời điểm hợp lệ trong tương lai; thời gian đã qua có thể trả `time_in_past`.
- Channel phải là public channel, private channel hoặc DM mà token có quyền gửi.
- Bot token cần scope `chat:write` và quyền truy cập conversation đích.

Không coi giới hạn 120 ngày là lịch recurring. Với lịch lặp xa hơn, ứng dụng cần tạo từng lần schedule trong phạm vi Slack cho phép. Nếu nhiều thông báo có cùng channel và cùng thời điểm, cần phân tán thời điểm hoặc gom nội dung theo chính sách để tránh `restricted_too_many`.

## 10. Lưu `scheduled_message_id` ngay sau khi Slack xác nhận

Sau response `ok: true`, ứng dụng cần lưu ít nhất:

- `workspace_id` và `channel_id`.
- `scheduled_message_id` nguyên vẹn.
- `post_at` mà Slack xác nhận.
- `event_id`, `delivery_id` và idempotency key nội bộ.
- `status = SCHEDULED`.
- Nội dung/template version hoặc payload reference theo chính sách lưu trữ.

Không điền `message_ts` ở thời điểm này. Có thể đặt `message_ts = NULL` để thể hiện message chưa được đăng hoặc ứng dụng chưa thu thập được timestamp thực tế.

Ví dụ bản ghi:

| Trường | Giá trị minh họa |
|---|---|
| `delivery_id` | `8d7b...` |
| `event_id` | `evt-maint-2026-120` |
| `channel_id` | `C012ABCDEF` |
| `scheduled_message_id` | `Q1298393284` |
| `post_at_epoch_seconds` | `1797156000` |
| `message_ts` | `NULL` |
| `status` | `SCHEDULED` |

Khi message xuất hiện, cập nhật `message_ts` và `posted_at`, chuyển trạng thái sang `POSTED`. Không xóa `scheduled_message_id` ngay khi đã đăng; giữ lại để audit và đối chiếu lịch sử, nhưng đánh dấu nó không còn dùng để hủy message đã đăng.

## 11. Thu thập `ts` sau khi Slack đăng message

Khi scheduled message được đăng, nó trở thành message bình thường trong conversation và có `ts`. Có thể thu thập timestamp qua các cách phù hợp với kiến trúc:

1. **Events API:** đăng ký message event phù hợp với loại conversation và quyền cần thiết, nhận `channel` và `ts` của message mới. Ví dụ, channel công khai dùng `message.channels`, private channel dùng `message.groups`, DM dùng event tương ứng. Xác nhận app có quyền truy cập conversation và kiểm thử việc nhận message do chính app tạo trong workspace đích.
2. **Tra cứu lịch sử conversation:** dùng `conversations.history` hoặc API đọc phù hợp để tìm message trong channel quanh thời điểm `post_at`; cần scope và quyền truy cập tương ứng.
3. **Quy trình đối soát:** nếu event bị bỏ lỡ hoặc webhook event không được xử lý, worker có thể tìm lại message theo channel, thời gian và dấu hiệu tương quan của ứng dụng.

Message event cung cấp `channel` và `ts`. Tuy nhiên, không nên giả định event luôn mang `scheduled_message_id` để liên kết tự động với bản ghi schedule. Hãy thiết kế correlation rõ ràng từ trước.

Vì `chat.scheduleMessage` hiện có cảnh báo trong tài liệu rằng message có thể không được đăng nếu dùng tham số `metadata`, không dựa vào metadata để liên kết lịch cho đến khi tài liệu Slack xác nhận lỗi này đã được khắc phục. Một cách thực tế là thêm mã tham chiếu ứng dụng ngắn vào nội dung hoặc context block, hoặc đối chiếu bằng channel, thời gian, nội dung đã chuẩn hóa và người gửi. Nếu không thể xác định duy nhất message, giữ trạng thái cần đối soát thay vì gán nhầm `ts`.

Khi nhận message event, lưu `event_id` của Events API để chống xử lý lặp. Khóa duy nhất `(workspace_id, channel_id, message_ts)` giúp tránh lưu cùng một message hai lần nếu event được gửi lại hoặc worker xử lý đồng thời.

## 12. Liệt kê các lịch còn chờ bằng `chat.scheduledMessages.list`

`chat.scheduledMessages.list` trả về danh sách scheduled messages đang chờ. Có thể lọc theo `channel`, khoảng thời gian `oldest`/`latest` và phân trang bằng cursor.

Ví dụ response:

```json
{
  "ok": true,
  "scheduled_messages": [
    {
      "id": "Q1298393284",
      "channel_id": "C012ABCDEF",
      "post_at": 1797156000,
      "date_created": 1797069600,
      "text": "Bắt đầu bảo trì hệ thống trong 15 phút nữa."
    }
  ],
  "response_metadata": {
    "next_cursor": ""
  }
}
```

Trong response list, trường `id` là định danh scheduled item tương ứng với `scheduled_message_id` đã lưu. Đối chiếu cùng `channel_id` và `post_at`; không nhầm `id` này với `ts` của message đã đăng.

API list trả về các lịch còn pending. Nếu một ID không còn xuất hiện, điều đó tự nó không chứng minh message đã được đăng: lịch có thể đã bị hủy hoặc đã đến hạn. Cần dùng Events API hoặc tra cứu lịch sử conversation để xác nhận message thực tế.

Khi dùng cursor, tiếp tục đọc đến khi `next_cursor` rỗng nếu cần đối chiếu toàn bộ kết quả trong phạm vi. Không giả định một trang đầu tiên chứa mọi lịch đang chờ.

## 13. Hủy một scheduled message trước khi đăng

Để hủy lịch, gọi `chat.deleteScheduledMessage` với `channel` và `scheduled_message_id`:

```http
POST https://slack.com/api/chat.deleteScheduledMessage
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json

{
  "channel": "C012ABCDEF",
  "scheduled_message_id": "Q1298393284"
}
```

API trả `ok: true` nếu lịch được xóa khỏi hàng đợi. Khi đó ứng dụng chuyển delivery sang `CANCELLED` và ghi `cancelled_at`.

Một số giới hạn cần biết:

- `chat.deleteScheduledMessage` chỉ xóa lịch đang chờ trước khi được đăng.
- Slack không cho xóa lịch đã đăng hoặc lịch sẽ được đăng trong vòng 60 giây kể từ request hủy; có thể nhận `invalid_scheduled_message_id`.
- API cần cả `channel` và `scheduled_message_id`; không truyền `message_ts` vào trường này.

Nếu lịch đã được đăng, muốn xóa message thực tế thì dùng `chat.delete` với `channel` và `ts`, cùng quyền cần thiết. Hai thao tác xóa khác nhau vì chúng tác động đến hai đối tượng khác nhau.

## 14. Cập nhật nội dung của một lịch

Slack không cung cấp thao tác sửa trực tiếp nội dung của một scheduled item đang chờ trong luồng thông thường. Cách xử lý là:

1. Gọi `chat.deleteScheduledMessage` với `scheduled_message_id` cũ.
2. Xác nhận response `ok: true`.
3. Tạo một lịch mới bằng `chat.scheduleMessage` với nội dung hoặc `post_at` mới.
4. Lưu `scheduled_message_id` mới và giữ lịch sử ID cũ ở trạng thái `CANCELLED`.

Không ghi đè ID cũ bằng ID mới mà không lưu audit. Nếu bước hủy thất bại vì lịch đã đăng hoặc gần đến hạn, cần đối soát message thực tế trước khi tạo lịch mới để tránh gửi trùng.

Sau khi message đã được đăng, có thể dùng `chat.update` với `channel` và `ts` nếu cần sửa nội dung message đã tồn tại và token có quyền phù hợp. Lúc đó thao tác update dùng `ts`, không dùng `scheduled_message_id`.

## 15. State machine cho scheduled delivery

Một state machine ứng dụng có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Chuyển tiếp thường gặp |
|---|---|---|
| `SCHEDULING` | Ứng dụng đã ghi yêu cầu nhưng chưa có xác nhận Slack | `SCHEDULED`, `FAILED`, `UNKNOWN` |
| `SCHEDULED` | Slack đã xác nhận lịch và ứng dụng đã lưu `scheduled_message_id` | `POSTED`, `CANCELLED`, `UNKNOWN` |
| `POSTED` | Message đã xuất hiện và ứng dụng lưu được `message_ts` | `UPDATED`, `DELETED` nếu nghiệp vụ thực hiện |
| `CANCELLED` | Lịch đã được hủy trước khi đăng | Trạng thái kết thúc |
| `FAILED` | Slack từ chối tạo lịch hoặc lỗi cấu hình không thể retry | Sửa nguyên nhân rồi tạo delivery mới theo chính sách |
| `UNKNOWN` | Timeout hoặc mất response nên chưa biết Slack đã tạo lịch hay chưa | Đối soát để xác định `SCHEDULED`, `POSTED`, `CANCELLED` hoặc `FAILED` |

`SCHEDULED` không có nghĩa message đã gửi. `POSTED` mới biểu thị message đã xuất hiện và có `ts` được ghi nhận. `CANCELLED` là hủy lịch; `DELETED` là xóa message đã đăng. Không dùng một trạng thái `CANCELLED` để biểu thị cả hai hành động.

```mermaid
stateDiagram-v2
    [*] --> SCHEDULING
    SCHEDULING --> SCHEDULED: Slack ok va luu schedule ID
    SCHEDULING --> FAILED: Slack tu choi
    SCHEDULING --> UNKNOWN: Timeout / khong ro response
    SCHEDULED --> POSTED: Nhan message event va luu ts
    SCHEDULED --> CANCELLED: deleteScheduledMessage ok
    SCHEDULED --> UNKNOWN: Missed event / can doi soat
    UNKNOWN --> SCHEDULED: Tim thay pending schedule
    UNKNOWN --> POSTED: Tim thay message da dang
    UNKNOWN --> CANCELLED: Xac nhan da huy
    POSTED --> UPDATED: chat.update thanh cong
    POSTED --> DELETED: chat.delete thanh cong
    CANCELLED --> [*]
    FAILED --> [*]
```

## 16. Xử lý timeout khi tạo lịch

Tình huống khó xảy ra khi ứng dụng gửi `chat.scheduleMessage`, Slack đã tạo lịch nhưng response bị mất trước khi ứng dụng lưu `scheduled_message_id`. Nếu retry ngay, ứng dụng có thể tạo hai lịch cùng nội dung và cùng thời điểm.

Hãy xử lý như một kết quả chưa xác định:

1. Tạo bản ghi delivery với idempotency key trước khi gọi Slack.
2. Ghi trạng thái `SCHEDULING` và attempt đang chạy.
3. Gọi `chat.scheduleMessage`.
4. Nếu response thành công, lưu `scheduled_message_id` và chuyển `SCHEDULED`.
5. Nếu timeout hoặc process chết trước khi lưu response, chuyển `UNKNOWN` khi có thể.
6. Gọi `chat.scheduledMessages.list` để tìm lịch phù hợp theo channel, post_at và nội dung/correlation marker.
7. Nếu tìm được đúng một lịch, lưu ID và chuyển `SCHEDULED`.
8. Nếu đã đến hạn, kiểm tra message history hoặc Events API để xác định message có được đăng không.
9. Nếu có nhiều kết quả hoặc không thể xác định duy nhất, không tự schedule lại; đưa vào xử lý đối soát.

Slack không cung cấp idempotency key tùy chỉnh cho `chat.scheduleMessage` trong hợp đồng API này. Unique constraint trong database chỉ ngăn ứng dụng tạo hai delivery logic; nó không khiến Slack tự loại bỏ hai request schedule đã nhận.

## 17. Không dùng `scheduled_message_id` cho thao tác message thông thường

Sau khi message được đăng, dùng `channel` cùng `ts` cho các thao tác message:

| Nhu cầu | API | Định danh cần dùng |
|---|---|---|
| Hủy lịch trước khi đăng | `chat.deleteScheduledMessage` | `channel` + `scheduled_message_id` |
| Liệt kê lịch đang chờ | `chat.scheduledMessages.list` | Có thể lọc theo `channel`; response trả schedule `id` |
| Reply trong thread sau khi đăng | `chat.postMessage` | `channel` + `thread_ts` của message gốc |
| Cập nhật message đã đăng | `chat.update` | `channel` + `ts` |
| Xóa message đã đăng | `chat.delete` | `channel` + `ts` |
| Lấy permalink | `chat.getPermalink` | `channel` + `message_ts` |

Không truyền `scheduled_message_id` vào `thread_ts`, `chat.update`, `chat.delete` hoặc `chat.getPermalink`. Slack sẽ không coi schedule ID là timestamp của message.

Nếu schedule một reply vào thread, `thread_ts` phải là `ts` thật của message gốc đã tồn tại. Một lịch chưa đăng không có `ts` của message tương lai để làm parent cho lịch khác. Không thể dùng `scheduled_message_id` của một lịch làm `thread_ts` cho lịch tiếp theo.

## 18. `metadata` và cách liên kết lịch với event nội bộ

Thông thường, message metadata có thể giúp ứng dụng gắn event nghiệp vụ với message Slack. Tuy nhiên, tài liệu `chat.scheduleMessage` hiện có cảnh báo rằng scheduled messages sẽ không được đăng nếu tham số `metadata` được sử dụng.

Vì vậy:

- Không thêm `metadata` vào `chat.scheduleMessage` với giả định nó hoạt động giống `chat.postMessage`.
- Dùng `event_id` và `delivery_id` trong database của ứng dụng để quản lý lịch.
- Nếu cần correlation khi nhận message event, có thể thêm mã tham chiếu không nhạy cảm vào nội dung hoặc context block theo thiết kế sản phẩm.
- Hoặc đối chiếu bằng channel, thời gian, nội dung đã chuẩn hóa và danh tính app; nếu không đủ chắc chắn thì giữ `UNKNOWN`.
- Kiểm tra lại tài liệu Slack trước khi thay đổi cách dùng metadata vì cảnh báo này có thể được cập nhật trong tương lai.

Không đưa token, thông tin khách hàng hoặc dữ liệu bí mật vào mã tham chiếu hiển thị trong message.

## 19. Bảo mật và quyền truy cập

Scheduled message sẽ được đăng vào conversation đã chỉ định. Thành viên có quyền xem conversation có thể xem nội dung khi message xuất hiện. Việc lên lịch không tạo một vùng lưu trữ riêng tư ngoài channel.

Các nguyên tắc cần giữ:

- Dùng bot token có scope `chat:write` và quyền truy cập channel cần thiết.
- Chỉ schedule vào channel đã được định tuyến và phê duyệt.
- Kiểm tra audience tại thời điểm tạo lịch; cân nhắc việc membership hoặc thành phần channel có thể thay đổi trước `post_at`.
- Không lưu token hoặc webhook URL trong bản ghi schedule.
- Không đưa secret vào text, blocks, URL hoặc mã correlation.
- Nếu lịch gửi vào Slack Connect, dùng nội dung đã được duyệt cho đối tác.
- Khi lịch không còn phù hợp, hủy bằng `scheduled_message_id` trước thời điểm Slack không còn cho phép hủy.

Quyền truy cập có thể thay đổi trong thời gian chờ. Một lịch tạo thành công không đảm bảo mọi người nhận sẽ còn là thành viên channel tại thời điểm message được đăng.

## 20. Kiểm thử schedule ID và message timestamp

Kiểm thử cần xác nhận hai định danh không bị trộn lẫn:

1. `chat.scheduleMessage` trả `ok: true`; lưu `scheduled_message_id` và để `message_ts` null.
2. `scheduled_message_id` được lưu dưới dạng chuỗi nguyên vẹn.
3. `post_at` được chuyển từ thời gian có timezone thành epoch seconds, không phải milliseconds.
4. `chat.scheduleMessage` trả `ok: false`; delivery không chuyển `SCHEDULED`.
5. Khi nhận message event, lưu `channel` và `ts` vào `message_ts`, giữ nguyên `scheduled_message_id`.
6. Duplicate Events API delivery không tạo hai bản ghi message vì có khóa `(workspace_id, channel_id, ts)`.
7. `chat.deleteScheduledMessage` dùng schedule ID; `chat.delete` dùng message `ts`.
8. Không cho phép dùng schedule ID làm `thread_ts`.
9. Lịch được cập nhật bằng quy trình hủy rồi schedule mới; lịch sử ID cũ được giữ lại.
10. Timeout sau khi schedule có thể đã được Slack chấp nhận chuyển `UNKNOWN`, không tự retry mù.
11. `chat.scheduledMessages.list` được phân trang và chỉ được xem là danh sách lịch đang chờ.
12. Lịch gửi trong vòng 60 giây tới không được giả định có thể hủy thành công.
13. Message đã đăng có `ts` và có thể được tra cứu hoặc lấy permalink bằng API phù hợp.
14. Không đưa metadata vào scheduled message khi Slack còn cảnh báo lỗi không đăng message.

Nên dùng workspace và channel thử nghiệm, schedule ở thời điểm gần trong tương lai rồi xác nhận cả trước và sau khi đăng. Mock API có thể kiểm tra parser và database mapping, nhưng integration test cần xác minh hành vi thực tế của Slack.

## 21. Ví dụ xuyên suốt: nhắc lịch bảo trì

Giả sử hệ thống cần thông báo trước thời điểm bảo trì. Ứng dụng tạo delivery với `event_id = maintenance-2026-120`, chọn channel `C012ABCDEF` và tính `post_at` từ giờ địa phương đã được người vận hành chọn.

Sau khi gọi `chat.scheduleMessage`, Slack trả `scheduled_message_id = Q1298393284`. Ứng dụng lưu schedule ID và `post_at`, trạng thái `SCHEDULED`, còn `message_ts` vẫn null. Nếu người vận hành đổi lịch trước khi đến hạn, ứng dụng hủy bằng `chat.deleteScheduledMessage`, sau đó tạo lịch mới và lưu schedule ID mới.

Đến giờ bảo trì, Slack đăng message. Events API gửi message event với `channel` và `ts`. Notification service đối chiếu correlation marker, cập nhật bản ghi `message_ts` và chuyển `POSTED`. Từ thời điểm này, nếu cần sửa nội dung hoặc xóa message, ứng dụng dùng `chat.update` hoặc `chat.delete` với `ts`.

```mermaid
flowchart TD
    A[Tao maintenance event] --> B[Tinh post_at tu timezone]
    B --> C[chat.scheduleMessage]
    C --> D[Luu scheduled_message_id]
    D --> E[status SCHEDULED, message_ts NULL]
    E --> F{Huy lich truoc gio gui?}
    F -->|Co| G[chat.deleteScheduledMessage]
    G --> H[status CANCELLED]
    F -->|Khong| I[Slack dang message]
    I --> J[Nhan message event: channel + ts]
    J --> K[Luu message_ts, status POSTED]
    K --> L[chat.update / chat.delete / getPermalink dung ts]
```

## 22. Những lỗi thường gặp

- **Lưu `scheduled_message_id` vào cột `ts`:** hai ID đại diện hai đối tượng và hai giai đoạn khác nhau.
- **Giả định schedule response đã có timestamp cuối:** response trả schedule ID, không phải `ts` của message đã đăng.
- **Dùng `scheduled_message_id` làm `thread_ts`:** Slack cần timestamp của message gốc, không phải ID lịch.
- **Gọi `chat.delete` để hủy lịch:** dùng `chat.deleteScheduledMessage` trước khi đăng.
- **Gọi `chat.deleteScheduledMessage` sau khi message đã đăng:** dùng `chat.delete` với `ts` nếu muốn xóa message thực tế.
- **Chuyển `post_at` thành milliseconds:** Slack nhận Unix seconds.
- **Dùng `LocalDateTime` mà không có timezone:** có thể lên lịch sai thời điểm.
- **Không giữ schedule ID sau khi đăng:** làm mất dấu vết audit của lịch ban đầu.
- **Coi lịch biến mất khỏi list là đã đăng:** nó cũng có thể đã bị hủy; cần message event hoặc history để xác minh.
- **Retry ngay sau timeout:** có thể tạo hai scheduled messages; phải đối soát trước.
- **Dùng `metadata` trên `chat.scheduleMessage` khi Slack còn cảnh báo:** message có thể không được đăng.
- **Giả định hủy lịch luôn thành công:** Slack không cho hủy lịch đã đăng hoặc sắp đăng trong vòng 60 giây.
- **Không lưu `channel_id` cùng ID:** khó gọi API cancel và dễ đối chiếu nhầm conversation.

## 23. Nguyên tắc triển khai

Hãy coi `scheduled_message_id` là định danh của lịch đang chờ và `ts` là định danh của message sau khi đã đăng. Lưu hai trường riêng, cùng `channel_id`, `post_at`, `event_id` và trạng thái vòng đời. Sau khi schedule thành công, chỉ lưu `scheduled_message_id`; chỉ điền `message_ts` khi thu thập được message thực tế qua Events API hoặc tra cứu conversation.

Hủy lịch bằng `chat.deleteScheduledMessage`; thao tác với message đã đăng bằng `chat.update`, `chat.delete`, `chat.getPermalink` hoặc `thread_ts` cùng `ts` phù hợp. Xử lý timeout bằng đối soát, không retry mù; lưu lịch sử ID cũ khi hủy và schedule lại; luôn giữ timezone rõ ràng và chuyển `post_at` sang Unix seconds.

## 24. Tài liệu tham khảo

- [Slack: Sending and scheduling messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/) — hướng dẫn schedule, list, delete và cập nhật scheduled messages.
- [Slack API: `chat.scheduleMessage`](https://docs.slack.dev/reference/methods/chat.scheduleMessage/) — tham số `post_at`, response `scheduled_message_id`, giới hạn và lỗi.
- [Slack API: `chat.scheduledMessages.list`](https://docs.slack.dev/reference/methods/chat.scheduledMessages.list/) — liệt kê lịch đang chờ và phân trang.
- [Slack API: `chat.deleteScheduledMessage`](https://docs.slack.dev/reference/methods/chat.deleteScheduledMessage/) — hủy lịch bằng channel và schedule ID.
- [Slack Events API: `message` event](https://docs.slack.dev/reference/events/message/) — thu thập `channel` và `ts` khi message xuất hiện.
- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — response của message đã đăng với `channel` và `ts`.
