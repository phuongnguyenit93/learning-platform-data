# Lưu workspace, channel, ts và tham chiếu tài nguyên đã tạo

## Vì sao bộ gửi cần lưu định danh Slack

Một bộ gửi Slack trong ứng dụng Java/Spring thường phải làm nhiều hơn việc gửi một HTTP request. Sau khi đăng cảnh báo, ứng dụng có thể cần cập nhật message, thêm reply vào thread, xóa thông báo sai, đính kèm file hoặc đối soát kết quả gửi. Muốn thực hiện các thao tác đó chính xác, hệ thống phải lưu những định danh Slack trả về cùng với sự kiện nghiệp vụ nguồn.

Các định danh quan trọng nhất của một message là:

- **Workspace ID**: xác định workspace Slack mà app installation và token thuộc về.
- **Channel ID**: xác định conversation nơi message được đăng.
- **Message timestamp (`ts`)**: định danh message trong channel; cần giữ nguyên dưới dạng chuỗi.
- **Thread timestamp (`thread_ts`)**: tham chiếu message gốc của thread khi message hiện tại là reply.
- **Resource references**: định danh các tài nguyên được tạo hoặc chia sẻ cùng message, ví dụ Slack file ID hoặc ID tài nguyên trong hệ thống nguồn.

Không nên dùng tên workspace, tên channel hoặc thời điểm nghiệp vụ làm khóa thay cho các ID này. Tên hiển thị có thể thay đổi; timestamp Slack là giá trị do Slack cấp và phải được lưu nguyên dạng.

```mermaid
flowchart TD
    A[Sự kiện nghiệp vụ và event ID] --> B[Bộ gửi chọn workspace/channel]
    B --> C[Gửi message hoặc upload tài nguyên]
    C --> D[Slack trả channel, ts và resource IDs]
    D --> E[Lưu message record và resource references]
    E --> F[Update, reply, delete hoặc đối soát]
```

Đối với module `SUPPORT_NOTIFICATION_SLACK`, việc lưu định danh giúp cảnh báo hỗ trợ được liên kết với ticket hoặc incident nguồn, đồng thời cho phép ứng dụng quản lý vòng đời message thay vì chỉ biết rằng một request đã được gửi.

## Workspace ID: xác định đúng nơi cài Slack app

Slack app có thể được cài vào nhiều workspace. Mỗi installation có danh tính và credential riêng. Vì vậy, một `channel_id` không nên được lưu hoặc sử dụng độc lập mà không có workspace tương ứng.

Slack thường cung cấp workspace/team ID trong dữ liệu installation, event hoặc interaction. Trong payload, trường `team.id` thường biểu diễn workspace; với tổ chức dùng Enterprise Grid, có thể xuất hiện thêm thông tin enterprise. Hãy giữ các ID này đúng theo ngữ cảnh Slack trả về và xác minh token đang dùng thuộc installation nào.

Một bảng installation có thể lưu metadata không nhạy cảm:

| Trường | Mục đích |
|---|---|
| `workspace_id` | Slack team/workspace ID |
| `enterprise_id` | ID tổ chức Enterprise nếu có |
| `app_id` | Định danh Slack app |
| `bot_user_id` | Bot user ID được cấp cho installation |
| `credential_ref` | Tham chiếu tới secret manager, không phải token plaintext |
| `installation_status` | Trạng thái cài đặt hoặc thu hồi |
| `installed_at` / `updated_at` | Thời điểm cài đặt và cập nhật |

Không lưu bot token trực tiếp trong bảng này nếu có thể dùng secret manager hoặc kho credential có kiểm soát. `credential_ref` chỉ là khóa tham chiếu để workload lấy secret ở runtime; nó không thay thế kiểm tra quyền truy cập secret.

Khi nhận một sự kiện nghiệp vụ, bộ gửi cần xác định workspace đích từ tenant hoặc cấu hình đã được phê duyệt. Không lấy `workspace_id` tùy ý từ dữ liệu người dùng rồi dùng credential của một workspace khác. Trước khi gửi, kiểm tra installation đang hoạt động và token được chọn khớp workspace đích.

## Channel ID: lưu đích thực tế, không phụ thuộc tên channel

Tên channel như `#support-queue` hữu ích cho con người nhưng không phải định danh bền vững. Channel có thể được đổi tên; cùng một tên cũng có thể xuất hiện ở các workspace khác nhau. Hãy lưu `channel_id` do Slack cung cấp và gắn nó với `workspace_id`.

Ví dụ một cấu hình đích:

```yaml
notifications:
  slack:
    destinations:
      support-queue:
        workspace-id: ${SLACK_SUPPORT_WORKSPACE_ID}
        channel-id: ${SLACK_SUPPORT_CHANNEL_ID}
      support-oncall:
        workspace-id: ${SLACK_SUPPORT_WORKSPACE_ID}
        channel-id: ${SLACK_ONCALL_CHANNEL_ID}
```

Tên `support-queue` là khóa cấu hình nội bộ do ứng dụng quản lý; `channel-id` là ID Slack thực tế. Khi admin đổi tên channel, ID thường vẫn là tham chiếu cần dùng. Nếu channel bị xóa, lưu trữ hoặc bot bị loại khỏi channel, bộ gửi phải nhận diện lỗi và yêu cầu cập nhật cấu hình hoặc quyền.

Không suy luận rằng channel ID tự cấp quyền truy cập. Bot vẫn cần có quyền tham gia hoặc đăng vào conversation theo loại channel, OAuth scope và chính sách workspace.

## Message timestamp `ts` và `thread_ts`

### `ts` là định danh message

Khi gọi `chat.postMessage` thành công, Slack trả về `channel` và `ts` của message đã đăng. Ví dụ:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 cần được xử lý"
  }
}
```

Ứng dụng cần lưu nguyên chuỗi `ts`, bao gồm phần thập phân. Không parse sang `double`, không làm tròn, không đổi sang millisecond Unix timestamp rồi dựng lại. Sai khác nhỏ có thể khiến thao tác `chat.update`, `chat.delete` hoặc reply thread trỏ tới message không tồn tại.

Với `chat.postMessage`, chỉ ghi nhận message đã tạo khi `ok` là `true`. HTTP `200` nhưng `ok: false` không cung cấp một message thành công để lưu. Nếu response hợp lệ nhưng thiếu trường cần thiết, ghi trạng thái lỗi response và không tự dựng timestamp.

### Phân biệt `ts` và `thread_ts`

`ts` xác định chính message hiện tại. `thread_ts` xác định message gốc của thread mà reply thuộc về.

| Loại message | `message_ts` | `thread_ts` |
|---|---|---|
| Message gốc không thuộc thread | Timestamp do Slack trả về | Không có hoặc null |
| Reply trong thread | Timestamp riêng của reply | Timestamp của message gốc |
| Message gốc mà ứng dụng dùng làm thread root | Timestamp của message gốc | Có thể lưu cùng giá trị trong trường `thread_root_ts` nội bộ để tham chiếu nhất quán |

Nên đặt tên cột trong database theo ý nghĩa rõ ràng, ví dụ `message_ts` và `thread_ts`. Đừng dùng một cột `ts` cho cả timestamp của reply lẫn timestamp gốc nếu ứng dụng phải cập nhật hoặc xóa từng message riêng.

Khi đăng reply bằng `chat.postMessage`, truyền `thread_ts` của message gốc. Response vẫn trả `ts` của reply vừa tạo; lưu cả hai để lần sau có thể cập nhật đúng reply hoặc tiếp tục cùng thread.

## Lưu message record gắn với sự kiện nguồn

Một message Slack nên có bản ghi nội bộ liên kết với event ID, installation, đích và kết quả API. Ví dụ schema quan hệ:

```sql
CREATE TABLE slack_message (
    id                UUID PRIMARY KEY,
    event_id          VARCHAR(100) NOT NULL,
    workspace_id      VARCHAR(64) NOT NULL,
    channel_id        VARCHAR(64) NOT NULL,
    message_ts        VARCHAR(32),
    thread_ts         VARCHAR(32),
    sender_type       VARCHAR(16) NOT NULL,
    sender_id         VARCHAR(64),
    transport         VARCHAR(32) NOT NULL,
    delivery_status   VARCHAR(24) NOT NULL,
    payload_version   VARCHAR(32),
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, channel_id, message_ts)
);
```

Đây là schema minh họa; cú pháp kiểu dữ liệu và UUID tùy database. Với message chưa gửi hoặc kết quả chưa xác định, `message_ts` có thể chưa có. Cần điều chỉnh unique constraint để phù hợp database đang dùng nếu nhiều bản ghi có `message_ts = NULL` được phép.

Các trường có ý nghĩa:

- `event_id` liên kết message với sự kiện nguồn, chẳng hạn ticket được nâng mức độ hoặc incident được mở.
- `workspace_id` và `channel_id` xác định phạm vi Slack.
- `message_ts` xác định message đã được Slack tạo.
- `thread_ts` lưu message gốc nếu message hiện tại là reply.
- `sender_type` và `sender_id` cho biết message được gửi bởi bot hay danh tính user nào.
- `transport` cho biết gửi bằng Web API, Incoming Webhook hoặc phương thức khác.
- `delivery_status` theo dõi trạng thái gửi và xử lý tiếp.
- `payload_version` giúp biết formatter/schema Block Kit nào đã tạo message.

### Liên kết message với dữ liệu nghiệp vụ

Không nên chỉ lưu nội dung Slack rồi cố tìm lại ticket bằng cách phân tích text. Hãy lưu ID đối tượng nguồn trong cột hoặc bảng tham chiếu riêng, ví dụ `source_type = TICKET`, `source_id = SUP-4821`. Điều này giúp cập nhật, đối soát và xử lý yêu cầu xóa mà không phụ thuộc vào câu chữ hiển thị.

Một message có thể liên kết nhiều resource, và một resource có thể xuất hiện trong nhiều message. Có thể dùng bảng nối:

```sql
CREATE TABLE slack_message_resource (
    message_id          UUID NOT NULL,
    resource_type       VARCHAR(32) NOT NULL,
    source_resource_id  VARCHAR(128),
    slack_file_id       VARCHAR(64),
    resource_version    VARCHAR(64),
    created_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (message_id, resource_type, source_resource_id)
);
```

Nếu một resource có thể được liên kết nhiều lần trong cùng message, bổ sung `resource_sequence` hoặc một ID riêng thay vì dùng khóa chính minh họa trên. Lưu các ID và version cần thiết để tìm lại tài nguyên; tránh sao chép file bytes hoặc signed URL vào bảng tham chiếu nếu không có yêu cầu lưu trữ cụ thể.

## Lưu tham chiếu tài nguyên được tạo hoặc chia sẻ

Thông báo Slack có thể chứa file upload, ảnh, link tới ticket hoặc tài nguyên trong hệ thống nguồn. Hãy phân biệt ID tài nguyên do Slack cấp với ID tài nguyên nguồn.

| Loại tham chiếu | Giá trị nên lưu | Không nên dùng làm khóa chính |
|---|---|---|
| Slack file đã upload | `file_id` do Slack trả về | Tên file hoặc URL download tạm thời |
| Tệp nguồn trong hệ thống hỗ trợ | ID tài liệu/tệp nội bộ và version | Signed URL có chữ ký và thời hạn |
| Ảnh ngoài được nhúng | ID asset trong kho nguồn, URL canonical đã được kiểm soát nếu cần | URL có query string chứa token |
| Trang ticket/incident | `source_type`, `source_id` và version nếu có | Toàn bộ nội dung trang hoặc URL tùy ý từ người dùng |
| Message permalink nếu đã lấy | URL permalink theo quyền Slack | Không thay thế `workspace_id`, `channel_id` và `message_ts` |

### Tài nguyên Slack file

Với quy trình upload file hiện đại, ứng dụng có thể gọi `files.getUploadURLExternal`, gửi bytes tới URL upload tạm thời rồi gọi `files.completeUploadExternal` để hoàn tất và chia sẻ file. Slack trả về `file_id` và metadata file theo response. Lưu `file_id` cùng workspace và liên kết message/resource.

URL upload tạm thời là thông tin nhạy cảm và chỉ dùng trong bước upload. Không lưu URL này lâu dài, không ghi vào log và không đưa vào thông điệp Slack. Sau khi hoàn tất, dùng `file_id` làm tham chiếu tới file trong Slack. Nếu cần truy xuất metadata hoặc kiểm tra trạng thái, gọi API phù hợp với scope và quyền hiện hành.

Việc hoàn tất upload và việc chia sẻ file vào conversation có thể là các bước khác nhau. Lưu trạng thái từng bước để biết file đã được upload nhưng chưa chia sẻ, đã chia sẻ vào channel nào hoặc bị lỗi khi hoàn tất. Không đánh dấu resource là `SHARED` chỉ vì bytes đã được gửi tới upload URL.

### Tài nguyên ngoài Slack

Nếu message chứa link tới hệ thống ticket hoặc dashboard, lưu ID tài nguyên nguồn và loại tài nguyên. Nếu URL canonical được lưu để tái tạo link, hãy tạo nó từ base URL được cấu hình và ID đã kiểm tra; không lưu signed URL như định danh tài nguyên.

Với ảnh ngoài, lưu `asset_id` hoặc `source_resource_id`, phiên bản và phân loại visibility. Nếu ảnh được công khai để Slack có thể tải `image_url`, hãy lưu metadata về quyết định chia sẻ và audience đã được phê duyệt. Không lưu thông tin xác thực dùng để truy cập asset trong bảng message.

## Khác biệt quan trọng giữa Web API và Incoming Webhooks

Không phải phương thức gửi nào cũng trả cùng metadata.

| Phương thức gửi | Thông tin trả về điển hình | Hệ quả lưu trữ |
|---|---|---|
| Web API `chat.postMessage` | Response JSON có `ok`, `channel`, `ts` và message data | Có thể lưu ngay workspace, channel và message timestamp để update/reply/delete |
| Incoming Webhooks | Thường trả body đơn giản `ok` khi chấp nhận request | Không có `channel`/`ts` trong response webhook để lưu trực tiếp; lưu cấu hình workspace/channel và trạng thái gửi, không tự bịa `ts` |

Incoming Webhook URL được cấu hình cho một đích đã chọn, nhưng response thành công thông thường không cung cấp message timestamp như `chat.postMessage`. Nếu nghiệp vụ cần sửa, xóa hoặc reply vào message cụ thể về sau, Web API thường phù hợp hơn vì cung cấp `channel` và `ts`. Không tự suy ra `ts` từ thời điểm gửi hoặc từ nội dung thông điệp.

Nếu một kiến trúc vẫn dùng Incoming Webhooks nhưng cần theo dõi message đã tạo, phải có cơ chế khác được thiết kế và cấp quyền rõ ràng để tìm message, chẳng hạn một luồng event phù hợp. Cơ chế đó cần được kiểm tra kỹ về độ trễ, quyền đọc và khả năng ghép đúng message với event nguồn; không nên giả định việc quan sát event luôn xảy ra tức thời hoặc không mất sự kiện.

## Quản lý trạng thái và xử lý gửi chưa xác định

Một message record cần phân biệt trạng thái của yêu cầu gửi với trạng thái của message Slack đã tạo. Có thể dùng các trạng thái nội bộ như:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Sự kiện đã được lưu, chưa gọi Slack |
| `SENDING` | Worker đang thực hiện request |
| `SENT` | Slack xác nhận thành công và ứng dụng đã lưu định danh message |
| `RETRY_WAIT` | Lỗi tạm thời hoặc HTTP 429; chờ thời điểm được phép gửi lại |
| `FAILED_PERMANENT` | Lỗi scope, auth, channel hoặc payload cần sửa |
| `UNKNOWN` | Timeout/mất response khiến chưa biết Slack đã tạo message hay chưa |
| `DELETED` | Slack xác nhận message đã bị xóa |

Không chuyển `UNKNOWN` thẳng thành `FAILED_PERMANENT` hoặc gửi lại ngay. Với `chat.postMessage`, Slack có thể đã tạo message trước khi response bị mất. Gắn một `event_id` ổn định, lưu lần thử và áp dụng quy trình đối soát để tránh gửi trùng.

Một transactional outbox có thể lưu sự kiện cùng giao dịch nghiệp vụ. Worker đọc outbox, gửi Slack và cập nhật trạng thái. Tuy nhiên, DB transaction không bao trùm Slack API; vẫn có khoảng thời gian request thành công nhưng DB chưa kịp lưu `channel`/`ts`. Cần xử lý trạng thái chưa xác định và có cách đối soát, không tuyên bố exactly-once nếu hệ thống không bảo đảm được.

### Idempotency và khóa duy nhất

`event_id` nên ổn định qua các lần retry của cùng một sự kiện. Có thể đặt unique constraint theo `workspace_id`, `event_id` và loại thông báo để tránh tạo hai message record cho cùng công việc. Nếu một sự kiện cố ý tạo nhiều message, bổ sung `notification_kind` hoặc `sequence` vào khóa.

Không dùng `message_ts` làm idempotency key trước khi gửi vì giá trị này chỉ xuất hiện sau khi Slack tạo message. Không dùng nội dung text làm khóa vì cùng một cảnh báo có thể lặp lại hợp lệ hoặc thay đổi câu chữ theo template.

## Ví dụ repository và service trong Java/Spring

Một entity rút gọn có thể mô hình hóa định danh Slack như sau:

```java
@Entity
@Table(name = "slack_message")
public class SlackMessageEntity {
    @Id
    private UUID id;

    private String eventId;
    private String workspaceId;
    private String channelId;
    private String messageTs;
    private String threadTs;
    private String senderId;
    private String transport;
    private String deliveryStatus;

    // Getter/setter hoặc constructor theo chuẩn dự án.
}
```

Giữ `messageTs` và `threadTs` dưới dạng `String`. Không map chúng sang `long` hoặc `double`. Nếu cần sắp xếp theo thời gian, có thể lưu thêm một cột thời gian chuẩn hóa riêng, nhưng cột timestamp Slack gốc vẫn phải được giữ nguyên để gọi API.

Ví dụ sau khi `chat.postMessage` thành công:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(destination.channelId())
    .text(messageText)
);

if (!response.isOk()) {
    deliveryRepository.markFailed(eventId, response.getError());
    return;
}

SlackMessageEntity record = new SlackMessageEntity();
record.setEventId(eventId);
record.setWorkspaceId(destination.workspaceId());
record.setChannelId(response.getChannel());
record.setMessageTs(response.getTs());
record.setTransport("WEB_API");
record.setDeliveryStatus("SENT");
repository.save(record);
```

Đây là ví dụ rút gọn. Trong production, cần ghi trạng thái `SENDING` trước khi gọi API, xử lý trường hợp API thành công nhưng database save thất bại, bảo đảm event ID duy nhất và lưu lỗi đã làm sạch. Nếu response trả channel khác với cấu hình dự kiến, hãy kiểm tra và lưu đúng giá trị Slack xác nhận hoặc đánh dấu bất thường theo chính sách; không âm thầm gán nhầm.

## Dùng các tham chiếu đã lưu cho vòng đời message

Khi có `workspace_id`, `channel_id`, `message_ts` và `thread_ts`, ứng dụng có thể thực hiện các thao tác sau theo quyền Slack app:

- **Reply vào thread:** gọi `chat.postMessage` với `channel` và `thread_ts` của message gốc; lưu `ts` mới của reply.
- **Cập nhật message:** gọi `chat.update` với `channel` và `ts` của message cần thay đổi, nếu token có quyền cập nhật message đó.
- **Xóa message:** gọi `chat.delete` với `channel` và `ts`, theo danh tính token và quyền tác giả mà Slack cho phép.
- **Lấy permalink:** gọi API phù hợp với `channel` và `message_ts` nếu cần đường dẫn tới message; quyền truy cập permalink vẫn phụ thuộc conversation.
- **Theo dõi file:** dùng `slack_file_id` cùng workspace để lấy metadata hoặc quản lý tài nguyên theo API hỗ trợ.

Không dùng `thread_ts` thay cho `message_ts` khi cập nhật hoặc xóa một reply cụ thể. `thread_ts` định vị thread gốc; `message_ts` định vị message đang thao tác.

## Bảo mật, phân vùng dữ liệu và retention

Các ID Slack thường không phải secret theo nghĩa token, nhưng vẫn là dữ liệu định danh nội bộ. Cần kiểm soát ai có thể truy vấn bảng message và tài nguyên, nhất là khi ứng dụng phục vụ nhiều tenant hoặc workspace.

Một số nguyên tắc:

- Luôn truy vấn message theo cả workspace và ID nội bộ; tránh tìm theo `channel_id` đơn lẻ trong hệ thống multi-tenant.
- Kiểm tra workspace trong record khớp installation/token đang dùng trước khi gọi API.
- Lưu token trong secret manager; chỉ lưu `credential_ref` hoặc ID installation trong database nghiệp vụ.
- Không lưu upload URL tạm thời, signed URL hoặc `response_url` trong bảng tham chiếu lâu dài.
- Không lưu toàn bộ payload có dữ liệu cá nhân nếu chỉ cần `payload_version`, event ID và ID đối tượng nguồn.
- Đặt thời hạn lưu cho message metadata và resource references theo chính sách tổ chức; xóa hoặc ẩn tham chiếu khi resource nguồn bị xóa theo yêu cầu.
- Audit thao tác update/delete/share bằng actor, thời điểm, message ID và kết quả đã làm sạch.

Nếu cần lưu permalink, hãy coi đó là đường dẫn tới tài nguyên có quyền truy cập chứ không phải credential. Tuy vậy, không đưa permalink của channel riêng tư vào nơi công khai hoặc log không được kiểm soát.

## Kiểm thử việc lưu và sử dụng định danh

Nên kiểm thử repository, mapping response và các thao tác vòng đời với dữ liệu Slack giả lập trước khi dùng workspace thật.

| Kịch bản | Kết quả mong đợi |
|---|---|
| `chat.postMessage` trả `ok=true`, channel và ts | Lưu đúng workspace, channel, ts nguyên dạng và event ID |
| `ok=false` | Không tạo message record trạng thái `SENT`; lưu lỗi đã làm sạch |
| Message là reply | Lưu `message_ts` của reply và `thread_ts` của root riêng biệt |
| Timestamp có phần thập phân | Đọc/ghi không thay đổi chuỗi gốc |
| Hai workspace có channel cùng tên | Record vẫn phân biệt bằng workspace ID và channel ID |
| Channel bị đổi tên | Định tuyến vẫn dùng channel ID đã lưu; metadata tên có thể cập nhật riêng |
| Incoming Webhook trả `ok` | Lưu đích cấu hình và kết quả; không tự tạo `message_ts` |
| Upload file thành công nhưng chưa complete/share | Resource ở trạng thái upload chưa hoàn tất, không đánh dấu đã chia sẻ |
| Lưu database thất bại sau khi Slack trả thành công | Ghi nhận tình huống chưa đồng bộ và có quy trình đối soát |
| Token thuộc workspace khác | Chặn gửi trước khi gọi Slack hoặc xử lý lỗi xác thực phù hợp |
| Một event được phát lại | Unique key/idempotency ngăn tạo message record trùng ngoài ý muốn |
| Message trong thread cần xóa | Dùng `channel_id` và `message_ts` của đúng reply |

Với integration test, dùng workspace staging và app riêng. Không sử dụng channel production hoặc file chứa dữ liệu thật để kiểm tra update/delete/upload.

## Checklist thiết kế dữ liệu cho Slack sender

- [ ] Có installation record cho từng workspace và tham chiếu credential an toàn.
- [ ] Mỗi message record lưu `workspace_id` và `channel_id`.
- [ ] Lưu `message_ts` nguyên dạng chuỗi từ response `chat.postMessage`.
- [ ] Lưu `thread_ts` riêng cho reply; không trộn với timestamp message hiện tại.
- [ ] Liên kết message với `event_id` và ID tài nguyên nguồn.
- [ ] Lưu Slack file ID thay vì URL upload tạm thời.
- [ ] Phân biệt metadata của Web API và Incoming Webhooks; không giả định webhook trả `ts`.
- [ ] Có trạng thái `PENDING`, `SENDING`, `SENT`, `RETRY_WAIT`, `UNKNOWN` và lỗi cuối cùng phù hợp.
- [ ] Có unique constraint hoặc idempotency key cho sự kiện gửi.
- [ ] Xử lý trường hợp Slack thành công nhưng database chưa lưu được response.
- [ ] Kiểm tra workspace/token/đích khớp trước các thao tác update, reply hoặc delete.
- [ ] Không lưu token, signed URL hoặc upload URL tạm thời trong bảng message.
- [ ] Có retention và audit cho message/resource references.

## Kết luận

Một bộ gửi Slack có thể quản lý vòng đời thông báo khi lưu đúng workspace ID, channel ID, message `ts`, thread root `thread_ts` và tham chiếu tài nguyên được tạo. `chat.postMessage` trả `channel` và `ts` để lưu; Incoming Webhooks thường chỉ xác nhận `ok`, nên không được tự dựng timestamp. Giữ timestamp dưới dạng chuỗi, liên kết message với event ID và tài nguyên nguồn, lưu Slack file ID thay vì URL upload tạm thời, đồng thời phân biệt `UNKNOWN` với thất bại chắc chắn. Những dữ liệu này tạo nền tảng cho reply, update, delete, đối soát và kiểm thử sender trong ứng dụng Java/Spring.
