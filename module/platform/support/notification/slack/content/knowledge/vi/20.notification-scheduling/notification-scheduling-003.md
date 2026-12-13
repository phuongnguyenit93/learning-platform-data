# Giới hạn thời gian, số bản tin và payload theo method hiện hành

## Lập lịch Slack cần tuân thủ giới hạn của API

Slack Web API cho phép ứng dụng đặt lịch gửi một message trong tương lai bằng method `chat.scheduleMessage`. Với hệ thống Java/Spring, tính năng này hữu ích khi cần nhắc xử lý ticket, gửi thông báo bảo trì hoặc thông báo trước một mốc vận hành.

Một lịch gửi có ba nhóm giới hạn cần kiểm tra độc lập:

1. **Thời gian gửi:** `post_at` phải là thời điểm hợp lệ trong tương lai và nằm trong khoảng Slack cho phép.
2. **Số lượng lịch được tạo:** method có giới hạn số scheduled message được tạo trong một cửa sổ thời gian cho mỗi channel.
3. **Kích thước nội dung:** text và từng thành phần Block Kit phải nằm trong giới hạn của message API.

Ngoài ra, method vẫn chịu rate limit HTTP của Slack. Một request có thể thỏa điều kiện thời gian và payload nhưng vẫn bị HTTP `429` vì vượt giới hạn tốc độ. Ngược lại, `ok=false` với lỗi thời gian hoặc nội dung không phải lúc nào cũng là rate limit.

```mermaid
flowchart TD
    A[Nhận yêu cầu lập lịch] --> B[Kiểm tra thời gian post_at]
    B --> C{Trong khoảng hợp lệ?}
    C -->|Không| X[Từ chối hoặc yêu cầu chọn thời điểm khác]
    C -->|Có| D[Kiểm tra quota lịch theo channel]
    D --> E{Còn quota?}
    E -->|Không| Y[Đưa vào hàng đợi chờ quota]
    E -->|Có| F[Kiểm tra text và Block Kit]
    F --> G{Payload hợp lệ?}
    G -->|Không| Z[Sửa hoặc rút gọn nội dung]
    G -->|Có| H[chat.scheduleMessage]
    H --> I{HTTP và Slack API response}
    I -->|429| J[Tuân thủ Retry-After]
    I -->|ok=false| K[Phân loại lỗi method]
    I -->|ok=true| L[Lưu scheduled_message_id]
```

## Giới hạn thời gian của `chat.scheduleMessage`

`chat.scheduleMessage` nhận `post_at` là Unix timestamp tính bằng giây. Đây là thời điểm Slack được yêu cầu đăng message, không phải thời điểm ứng dụng tạo delivery record.

Theo giới hạn được Slack công bố cho scheduled messages, một message có thể được đặt lịch tối đa **120 ngày trong tương lai**. Thời điểm đã ở quá khứ hoặc quá xa có thể bị từ chối với lỗi thời gian như `time_in_past`, `time_too_far`, `time_too_close` hoặc `invalid_time` tùy điều kiện và phản hồi method. Không nên dựa vào việc API sẽ tự điều chỉnh thời điểm sai.

Hãy kiểm tra giới hạn hiện hành trong tài liệu `chat.scheduleMessage` trước khi phát hành vì Slack có thể cập nhật quy tắc. Ứng dụng nên đặt một khoảng đệm an toàn giữa thời điểm hiện tại và `post_at`, thay vì lập lịch sát giây cuối cùng. Khoảng đệm giúp tránh trường hợp request đến Slack sau khi thời điểm dự kiến đã qua do độ trễ mạng hoặc hàng đợi.

### Unix timestamp trong Java

Không gửi `LocalDateTime` trực tiếp vào Slack. `LocalDateTime` không chứa timezone hoặc offset, trong khi `post_at` biểu diễn một thời điểm tuyệt đối.

Với thời điểm đã được xác định theo timezone nghiệp vụ, chuyển sang `Instant` rồi lấy epoch seconds:

```java
Instant scheduledInstant = ZonedDateTime
    .of(localDateTime, businessZone)
    .toInstant();

long postAt = scheduledInstant.getEpochSecond();
```

Ví dụ trên minh họa cách chuyển đổi cơ bản. Trong hệ thống có lịch theo giờ địa phương, cần quy định rõ cách xử lý thời điểm không tồn tại hoặc xuất hiện hai lần khi timezone đổi giờ mùa hè (DST). Dùng `ZoneId` cụ thể như `Asia/Ho_Chi_Minh`, không dựa vào timezone mặc định của máy chủ. Nếu lịch có thể chạy ở nhiều khu vực, lưu cả thời gian địa phương, `ZoneId`, quy tắc xử lý DST và `Instant` đã phân giải.

### Kiểm tra khoảng thời gian trước khi gọi Slack

Ứng dụng nên kiểm tra thời điểm dự kiến so với clock hiện tại:

```java
private static final Duration MINIMUM_BUFFER = Duration.ofMinutes(2);
private static final Duration MAX_SCHEDULE_HORIZON = Duration.ofDays(120);

void validatePostAt(Instant postAt, Clock clock) {
    Instant now = clock.instant();

    if (!postAt.isAfter(now.plus(MINIMUM_BUFFER))) {
        throw new IllegalArgumentException(
            "Scheduled time must be sufficiently far in the future"
        );
    }

    if (postAt.isAfter(now.plus(MAX_SCHEDULE_HORIZON))) {
        throw new IllegalArgumentException(
            "Scheduled time exceeds Slack scheduling horizon"
        );
    }
}
```

Hai phút là khoảng đệm vận hành do ứng dụng chọn trong ví dụ, không phải khẳng định về mức tối thiểu bắt buộc của Slack. Mốc 120 ngày là giới hạn tối đa cần kiểm tra lại theo tài liệu method hiện hành. Dùng `Clock` được inject để unit test không phụ thuộc thời gian thật.

### Lập lịch lặp lại

`chat.scheduleMessage` tạo một message được gửi một lần tại `post_at`; nó không phải bộ lập lịch recurring như cron. Nếu cần nhắc mỗi ngày, mỗi tuần hoặc theo lịch bảo trì định kỳ, ứng dụng nên lưu quy tắc lặp trong database hoặc scheduler riêng, sau đó tạo từng lần gửi sắp tới bằng Slack API.

Với lịch lặp dài hơn 120 ngày, không tạo toàn bộ scheduled messages cho cả năm ngay từ đầu. Hãy giữ recurrence rule trong ứng dụng và chỉ tạo các occurrence nằm trong cửa sổ Slack cho phép. Khi một occurrence được gửi hoặc bị hủy, scheduler mới tạo occurrence tiếp theo theo chính sách.

## Giới hạn số scheduled messages theo channel

Slack công bố giới hạn tạo tối đa **30 scheduled messages trong mỗi 5 phút cho một channel**. Đây là giới hạn số lịch được tạo, không phải số message mà channel có thể lưu tổng cộng và cũng không phải một lời hứa rằng mọi message sẽ được đăng đúng thứ tự khi ứng dụng tạo lịch đồng thời.

Ứng dụng cần phân biệt ba con số:

- **Quota tạo lịch:** số lần `chat.scheduleMessage` được chấp nhận trong cửa sổ thời gian theo channel.
- **HTTP rate limit của method:** giới hạn tốc độ API; khi vượt có thể nhận HTTP `429` và header `Retry-After`.
- **Số lịch đang chờ:** lượng scheduled message đã được tạo nhưng chưa đến thời điểm đăng. Không suy ra rằng giới hạn 30/5 phút là tổng số lịch đang chờ tối đa trong channel.

Đừng chia quota theo từng thread hoặc từng worker. Nếu nhiều service cùng tạo lịch vào một channel, chúng phải dùng chung bộ đếm. Một limiter trong bộ nhớ của từng JVM không bảo vệ được giới hạn khi ứng dụng chạy nhiều instance.

### Điều tiết bằng cửa sổ trượt

Với giới hạn 30 lịch trong 5 phút/channel, có thể dùng một cửa sổ trượt để đếm số lần tạo lịch đã được chấp nhận gần đây. Trước khi gửi request mới, dispatcher kiểm tra quota của khóa:

`workspace_id + app_id + channel_id + chat.scheduleMessage`

Nếu đã gần ngưỡng, đưa delivery vào hàng đợi và tính thời điểm kiểm tra lại khi các lần tạo lịch cũ rời khỏi cửa sổ. Nên đặt ngưỡng nội bộ thấp hơn giới hạn Slack một khoảng an toàn để dành chỗ cho các tác vụ khác và giảm rủi ro do nhiều worker đồng thời.

Ví dụ, limiter có thể theo dõi timestamp của các lần schedule trong Redis sorted set. Một Lua script hoặc thao tác nguyên tử sẽ loại các timestamp đã quá 5 phút, đếm phần còn lại và thêm lượt mới nếu còn quota. Không thực hiện `GET` rồi `SET` riêng rẽ vì hai instance có thể cùng thấy quota còn chỗ và cùng vượt ngưỡng.

Giới hạn 30/5 phút áp dụng theo channel; do đó, một channel đang đầy quota không nhất thiết phải chặn lịch của channel khác. Tuy nhiên, các channel vẫn có thể chia sẻ HTTP rate limit của app/workspace hoặc giới hạn method khác. Hãy tách các bucket đúng phạm vi và tuân thủ mọi phản hồi 429.

### Phân phối lịch theo mức độ ưu tiên

Nếu một đợt triển khai cần tạo hàng trăm lịch nhắc trong nhiều channel, không gửi toàn bộ request cùng lúc. Hãy đưa chúng vào hàng đợi có ưu tiên:

| Mức | Ví dụ | Cách điều phối |
|---|---|---|
| P0 | Nhắc trước một sự kiện vận hành khẩn cấp đã được phê duyệt | Ưu tiên tạo lịch sớm, nhưng vẫn tuân thủ quota và thời hạn |
| P1 | Nhắc on-call hoặc người phụ trách ticket khẩn | Xếp sau P0, giữ deadline nghiệp vụ |
| P2 | Nhắc công việc thông thường | Chia lượt theo quota còn lại |
| P3 | Digest hoặc báo cáo định kỳ | Gom lô và xếp lịch khi tải thấp |

Ưu tiên quyết định thứ tự xử lý nội bộ, không cho phép vượt giới hạn Slack. Nếu quota của channel đã hết, P0 vẫn phải chờ lượt hợp lệ hoặc dùng một kênh dự phòng đã được phê duyệt trước. Không tự động chuyển message sang `#general` hoặc channel khác chỉ để né quota.

## Giới hạn payload của scheduled message

Scheduled message vẫn là message Slack. Nội dung cần tuân thủ giới hạn của message API và từng Block Kit element; việc đặt lịch không tạo ra một loại payload lớn hơn.

Các giới hạn thường cần kiểm tra gồm:

| Thành phần | Giới hạn được công bố thường dùng | Lưu ý triển khai |
|---|---:|---|
| Trường `text` của message | Tối đa 40.000 ký tự | Slack có thể cắt nội dung vượt giới hạn; ứng dụng nên validate trước |
| Số block trong một message | Tối đa 50 blocks | Chia nội dung thành phần hợp lý hoặc chuyển chi tiết sang trang nghiệp vụ |
| Text object `mrkdwn` hoặc `plain_text` trong nhiều block | Thường tối đa 3.000 ký tự mỗi text object | Kiểm tra giới hạn riêng của loại block và object |
| Header block text | Tối đa 150 ký tự | Dùng tiêu đề ngắn, không đưa mô tả dài vào header |
| Section `fields` | Tối đa 10 field | Mỗi field có giới hạn riêng; tránh nhồi dữ liệu |
| Actions block | Tối đa 25 elements | Chỉ thêm button/select cần thiết cho tác vụ |
| Context block | Tối đa 10 elements | Dùng cho metadata ngắn như nguồn và thời điểm |

Đây là các giới hạn phổ biến của Slack message/Block Kit; giới hạn cụ thể có thể khác theo loại element và được Slack cập nhật. Trước khi phát hành, kiểm tra tài liệu Block Kit và method API hiện hành cho đúng schema đang dùng. Không suy luận rằng mọi block đều cho phép 3.000 ký tự chỉ vì một số text object có mức đó.

### Dùng `text` fallback khi gửi blocks

Khi `chat.scheduleMessage` gửi Block Kit, nên cung cấp `text` fallback ngắn gọn để thông báo vẫn có ý nghĩa trong notification hoặc client không hiển thị đầy đủ blocks.

Ví dụ payload gọn:

```json
{
  "channel": "C0123456789",
  "post_at": 1797152400,
  "text": "Nhắc bảo trì: dịch vụ Payments sẽ bảo trì theo lịch. Xem runbook để biết chi tiết.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Nhắc bảo trì Payments"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Thời gian:* 22:00\n*Phạm vi:* API Payments\n*Hành động:* Theo dõi dashboard trong thời gian bảo trì."
      }
    }
  ]
}
```

Timestamp trong ví dụ chỉ minh họa cấu trúc. Khi chạy thật, phải tính `post_at` từ `Instant` đã được kiểm tra; không sao chép một giá trị thời gian mẫu vào production.

### Rút gọn payload thay vì cắt chuỗi tùy tiện

Khi payload quá dài, không cắt chuỗi ở vị trí ngẫu nhiên vì có thể làm hỏng mrkdwn, JSON hoặc URL. Hãy ưu tiên:

- Giữ tiêu đề, mức độ, thời gian và đối tượng cần hành động.
- Gom các trường phụ vào context hoặc fields nếu schema cho phép.
- Chuyển log, bảng dữ liệu lớn và lịch sử dài sang trang nghiệp vụ có xác thực.
- Đặt link rõ ràng tới nguồn dữ liệu có thẩm quyền.
- Chia một báo cáo lớn thành các message có liên kết hoặc digest theo chính sách.
- Escape dữ liệu động và kiểm tra từng text object trước khi tạo payload.

Không gửi token, signed URL dài hạn hoặc dữ liệu khách hàng vào scheduled message chỉ vì người nhận sẽ nhận message ở thời điểm sau. Payload đã được Slack chấp nhận vẫn có thể tồn tại trong lịch chờ và được gửi sau khi audience hoặc quyền truy cập thay đổi.

## Tạo lịch bằng Slack SDK for Java

Slack SDK for Java cung cấp method tương ứng với `chat.scheduleMessage`. Ví dụ:

```java
public ScheduledSlackMessage schedule(
        String channelId,
        Instant postAt,
        String text) throws IOException, SlackApiException {

    validatePostAt(postAt, clock);

    ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
        .channel(channelId)
        .postAt(postAt.getEpochSecond())
        .text(text)
    );

    if (!response.isOk()) {
        throw new SlackScheduleException(response.getError());
    }

    return new ScheduledSlackMessage(
        response.getChannel(),
        response.getScheduledMessageId(),
        postAt
    );
}
```

`methods` được tạo từ bot token của đúng Slack app installation. Token cần scope ghi phù hợp, thường là `chat:write`, và bot phải có quyền truy cập channel đích. Chi tiết tên accessor và kiểu response có thể khác theo phiên bản SDK; hãy pin phiên bản thư viện và kiểm tra generated API tương ứng.

Response thành công cung cấp `scheduled_message_id` để quản lý lịch. Đây **không phải** `ts` của message sau khi được đăng. Trước khi message thực sự xuất hiện, ứng dụng nên lưu `scheduled_message_id`, `channel` và `post_at`; khi Slack đăng message, lấy `ts` qua event hoặc API đọc phù hợp nếu cần quản lý vòng đời message đã đăng.

### Lưu lịch bền vững

Không chỉ giữ lịch trong một `ScheduledExecutorService` của JVM. Nếu tiến trình restart, lịch trong bộ nhớ có thể mất và ứng dụng không biết Slack đã nhận lịch hay chưa.

Một bản ghi nội bộ có thể gồm:

| Trường | Mục đích |
|---|---|
| `delivery_id` | ID công việc nội bộ |
| `event_id` | ID sự kiện nguồn ổn định |
| `workspace_id` | Workspace đích |
| `channel_id` | Channel nhận message |
| `requested_at` | Thời điểm tạo yêu cầu |
| `post_at` | Thời điểm dự kiến Slack đăng, lưu dưới dạng Instant/UTC |
| `scheduled_message_id` | ID lịch Slack trả về |
| `status` | `PENDING`, `SCHEDULING`, `SCHEDULED`, `CANCELLED`, `POSTED`, `UNKNOWN` hoặc `FAILED` |
| `payload_version` | Phiên bản formatter/schema đã tạo nội dung |
| `attempt_count` | Số lần gọi API |

Ghi delivery vào outbox/database trước khi gọi Slack. Sau response `ok=true`, lưu `scheduled_message_id` trong transaction riêng. Nếu Slack đã tạo lịch nhưng database lỗi trước khi lưu ID, chuyển bản ghi sang `UNKNOWN` và đối soát trước khi gọi lại để tránh tạo hai lịch cho cùng event.

Không có transaction phân tán nguyên tử giữa database và Slack API. Một unique constraint theo workspace, event ID, loại nhắc và occurrence giúp tránh tạo delivery record trùng, nhưng không tự ngăn Slack nhận hai lần `chat.scheduleMessage` nếu response đầu tiên bị mất.

## Hủy và kiểm tra lịch đã tạo

### Hủy trước khi message được đăng

Dùng `chat.deleteScheduledMessage` với `channel` và `scheduled_message_id` để hủy một lịch chưa được đăng. Lưu ý method này hủy scheduled message; nó không phải `chat.delete` dành cho message đã xuất hiện trong channel.

Ví dụ với SDK:

```java
ChatDeleteScheduledMessageResponse response =
    methods.chatDeleteScheduledMessage(request -> request
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId)
    );

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}
```

Nếu thời điểm đăng đã tới hoặc lịch không còn tồn tại, Slack có thể trả lỗi tương ứng. Khi đó, cần kiểm tra trạng thái trước khi quyết định dùng `chat.delete` cho message đã được đăng; không gửi một lệnh hủy lặp vô hạn.

### Liệt kê lịch đã tạo

`chat.scheduledMessages.list` giúp ứng dụng lấy danh sách scheduled messages theo channel hoặc phạm vi method hỗ trợ. Dùng nó để đối soát lịch khi database chưa lưu được response, kiểm tra lịch còn tồn tại và phát hiện lịch mồ côi.

Khi đối soát, so sánh workspace, channel, thời điểm `post_at`, nội dung/reference và `scheduled_message_id` nếu đã biết. Nếu API trả cursor, cần xử lý pagination. Không giả định một trang đầu tiên chứa mọi lịch.

### Thay đổi thời điểm hoặc nội dung

Nếu người dùng đổi thời gian hoặc nội dung của một lịch, quy trình an toàn thường là:

1. Xác định lịch cũ bằng `channel` và `scheduled_message_id`.
2. Hủy lịch cũ bằng `chat.deleteScheduledMessage` nếu nó vẫn còn chờ.
3. Tạo một scheduled message mới với `post_at` và payload đã được kiểm tra.
4. Lưu ID lịch mới và liên kết nó với cùng event/occurrence nội bộ.
5. Nếu hủy thành công nhưng tạo lịch mới thất bại, giữ trạng thái chờ tạo lại; không coi lịch cũ còn tồn tại.

Không dùng `chat.update` như thể nó sửa một scheduled message chưa được đăng. `chat.update` dành cho message đã tồn tại; lịch chờ cần được quản lý bằng các method scheduled message tương ứng.

## Xử lý rate limit và lỗi method

Scheduled message có giới hạn tạo theo channel và vẫn chịu rate limit của Slack Web API. Khi nhận HTTP `429`, đọc header `Retry-After`, lưu thời điểm thử lại và không gửi tiếp request thuộc phạm vi bucket bị giới hạn trước thời điểm đó.

Một số nhóm lỗi cần phân biệt:

| Lỗi hoặc phản hồi | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `time_in_past` | `post_at` đã qua | Tính lại thời điểm hoặc đánh dấu occurrence hết hạn |
| `time_too_far` | Vượt cửa sổ lập lịch tối đa | Đưa occurrence xa vào scheduler nội bộ và chỉ tạo lịch khi vào cửa sổ hợp lệ |
| `time_too_close` / `invalid_time` | Thời điểm không đáp ứng quy tắc method hoặc định dạng | Kiểm tra epoch seconds, timezone và khoảng đệm |
| `channel_not_found` | Channel ID sai hoặc token không truy cập được đích | Kiểm tra workspace, installation và destination registry |
| `not_in_channel` | Bot chưa tham gia channel khi thao tác yêu cầu membership | Xác minh channel và mời bot theo chính sách |
| `missing_scope` / `invalid_auth` | Token thiếu quyền hoặc không hợp lệ | Sửa OAuth scope/credential; không retry request không đổi |
| `msg_too_long` / `invalid_blocks` | Payload vượt giới hạn hoặc sai schema | Rút gọn và validate payload trước khi tạo lại lịch |
| HTTP `429` | Rate limit | Tuân thủ `Retry-After` và quota tạo lịch theo channel |
| HTTP `5xx` hoặc timeout | Lỗi tạm thời hoặc kết quả chưa xác định | Đối soát lịch trước khi retry nếu request có thể đã được chấp nhận |

Tên lỗi cụ thể có thể thay đổi theo method và phiên bản API. Dựa vào response thực tế và tài liệu Slack hiện hành; không coi bảng này là danh sách đầy đủ.

### Tách thời điểm đăng khỏi thời điểm retry

Hai trường thời gian thường bị nhầm:

- `post_at`: thời điểm Slack sẽ đăng message nếu lịch được tạo thành công.
- `next_attempt_at`: thời điểm ứng dụng được phép gọi lại API sau rate limit hoặc lỗi tạm thời.

Nếu `chat.scheduleMessage` bị 429, không thay `post_at` bằng `Retry-After`. Hãy giữ nguyên thời điểm nghiệp vụ mong muốn, đặt `next_attempt_at` sau cooldown rồi thử tạo lịch lại. Nếu thời điểm đó đã qua hoặc quá gần khi retry, đánh giá lại occurrence theo chính sách thay vì gửi một lịch sai giờ.

### Timeout khi tạo lịch

Nếu request timeout sau khi gửi, Slack có thể đã tạo scheduled message nhưng ứng dụng không nhận được `scheduled_message_id`. Retry ngay có thể tạo lịch thứ hai.

Hãy đánh dấu `UNKNOWN`, dùng `chat.scheduledMessages.list` để tìm lịch phù hợp nếu có quyền và dữ liệu đối chiếu đủ tin cậy, rồi lưu ID nếu tìm thấy đúng lịch. Nếu không thể xác minh, áp dụng chính sách at-most-once/at-least-once đã chọn cho loại thông báo; không tuyên bố method tự chống trùng nếu không có idempotency guarantee được Slack công bố.

## Ví dụ service lập lịch trong Spring

Service nên kiểm tra thời gian và nội dung trước khi gọi Slack, sau đó lưu ID lịch và trạng thái:

```java
@Service
public class SlackSchedulingService {
    private final MethodsClient methods;
    private final Clock clock;
    private final ScheduledDeliveryRepository repository;

    public SlackSchedulingService(
            MethodsClient methods,
            Clock clock,
            ScheduledDeliveryRepository repository) {
        this.methods = methods;
        this.clock = clock;
        this.repository = repository;
    }

    public void schedule(ScheduledDelivery delivery) throws IOException {
        Instant postAt = delivery.postAt();
        validatePostAt(postAt, clock);
        validatePayload(delivery.text(), delivery.blocks());

        repository.markScheduling(delivery.id());

        try {
            ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
                .channel(delivery.channelId())
                .postAt(postAt.getEpochSecond())
                .text(delivery.text())
            );

            if (!response.isOk()) {
                repository.markFailed(delivery.id(), response.getError());
                return;
            }

            repository.markScheduled(
                delivery.id(),
                response.getChannel(),
                response.getScheduledMessageId(),
                postAt
            );
        } catch (SlackApiException e) {
            repository.recordApiFailure(delivery.id(), e);
            throw e;
        } catch (IOException e) {
            repository.markUnknown(delivery.id(), "SCHEDULE_RESPONSE_NOT_RECEIVED");
            throw e;
        }
    }
}
```

Đây là skeleton minh họa. Cần bổ sung phân loại HTTP `429` và `Retry-After`, xử lý lỗi database khi lưu `scheduled_message_id`, kiểm tra quota dùng chung và đối soát khi timeout. Không bắt mọi exception rồi đánh dấu `FAILED`, vì request có thể đã được Slack chấp nhận. Trong code thực tế, truyền cả `blocks` bằng builder method phù hợp với phiên bản SDK và kiểm tra schema trước khi gửi.

## Kiểm thử giới hạn thời gian, số lượng và payload

Unit test nên kiểm tra các biên thời gian bằng `Clock` giả:

- Thời điểm ở quá khứ bị từ chối trước khi gọi Slack.
- Thời điểm quá gần hiện tại bị từ chối theo khoảng đệm nội bộ.
- Thời điểm nằm trong cửa sổ hợp lệ được chuyển thành epoch seconds chính xác.
- Thời điểm vượt 120 ngày bị từ chối hoặc giữ lại trong scheduler nội bộ.
- Lịch qua DST được phân giải theo chính sách timezone đã cấu hình.

Kiểm thử quota theo channel:

- Nhiều worker cùng tạo lịch cho một channel không vượt cửa sổ 30/5 phút.
- Hai channel khác nhau có bucket riêng.
- Hai instance dùng chung Redis/database limiter không cấp permit vượt ngưỡng.
- Khi nhận 429, mọi worker cùng bucket tuân thủ `Retry-After`.
- Sau cooldown, dispatcher phân phối dần thay vì tạo burst đồng loạt.

Kiểm thử payload:

- `text` sát giới hạn và vượt giới hạn 40.000 ký tự.
- Message có đúng 50 blocks và payload vượt 50 blocks.
- Section text, header, fields, actions và context tuân thủ giới hạn riêng.
- JSON Block Kit sai schema bị phát hiện trước khi gọi Slack.
- Fallback `text` vẫn tóm tắt được message khi blocks không hiển thị.
- Dữ liệu Unicode, emoji và ký tự mrkdwn được xử lý đúng khi tính độ dài.

Kiểm thử vòng đời lịch:

- `ok=true` lưu `scheduled_message_id`, channel và `post_at`.
- `ok=false` không đánh dấu `SCHEDULED`.
- Hủy lịch trước thời điểm đăng dùng đúng `scheduled_message_id`.
- Timeout sau khi Slack có thể tạo lịch dẫn tới `UNKNOWN` và reconciliation, không retry mù quáng.
- Lịch đã đăng được phân biệt với scheduled message còn chờ.
- Thay đổi thời điểm tạo lịch mới sau khi hủy lịch cũ thành công.

## Checklist trước khi phát hành

- [ ] `post_at` được chuyển từ `Instant` sang Unix epoch seconds.
- [ ] Có kiểm tra thời gian quá khứ, quá gần và tối đa 120 ngày.
- [ ] Lịch recurring được quản lý trong scheduler nội bộ; Slack chỉ nhận từng occurrence.
- [ ] Có limiter dùng chung theo workspace/app/channel cho quota tạo lịch.
- [ ] Không vượt giới hạn 30 scheduled messages trong 5 phút trên một channel.
- [ ] HTTP 429 được xử lý riêng và tuân thủ `Retry-After`.
- [ ] Payload `text`, số block và giới hạn từng Block Kit element được validate.
- [ ] Có `text` fallback ngắn gọn khi gửi blocks.
- [ ] Lưu `scheduled_message_id`; không nhầm nó với message `ts` sau khi đăng.
- [ ] Có trạng thái `SCHEDULING`, `SCHEDULED`, `CANCELLED`, `POSTED` và `UNKNOWN` phù hợp.
- [ ] Hủy lịch dùng `chat.deleteScheduledMessage`; message đã đăng dùng vòng đời message thông thường.
- [ ] Timeout tạo lịch được đối soát trước khi retry.
- [ ] Lịch, timezone và quy tắc DST được lưu rõ ràng.
- [ ] Unit/integration test bao phủ thời gian, quota, payload, cancel và response lỗi.

## Kết luận

`chat.scheduleMessage` cần được kiểm tra đồng thời về `post_at`, quota tạo lịch theo channel và kích thước payload. Slack công bố cửa sổ tối đa 120 ngày và giới hạn 30 scheduled messages trong 5 phút cho mỗi channel; các giới hạn này khác với HTTP rate limit và phải được kiểm tra lại theo tài liệu method hiện hành. Dùng Unix timestamp giây từ `Instant`, lưu timezone nghiệp vụ, validate text/Block Kit trước khi gọi API và lưu `scheduled_message_id` riêng với `ts` của message đã đăng. Khi nhận 429, tuân thủ `Retry-After`; khi timeout, đối soát lịch trước khi retry để tránh tạo lịch trùng. Cách tổ chức này giúp ứng dụng Java/Spring lập lịch đúng thời điểm, giữ payload hợp lệ và điều phối nhiều thông báo mà không vượt giới hạn Slack.
