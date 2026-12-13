# Lỗi hoàn tất upload, hủy lịch gửi và cập nhật thông điệp không còn tồn tại

Một số lỗi Slack xuất hiện ở thời điểm kết thúc vòng đời của tài nguyên: file đã upload bytes nhưng không hoàn tất chia sẻ; lịch gửi cần hủy nhưng message đã gần đến giờ phát; hoặc ứng dụng muốn cập nhật một message đã bị xóa. Các trường hợp này cần xử lý theo trạng thái thực tế của tài nguyên. Gửi lại cùng request một cách máy móc có thể tạo file trùng, thông báo đã quá hạn hoặc một message mới ngoài ý muốn.

Ba thao tác cần phân biệt:

- `files.completeUploadExternal` hoàn tất một lần upload đã khởi tạo bằng `files.getUploadURLExternal` và tùy chọn chia sẻ file.
- `chat.deleteScheduledMessage` xóa một message còn đang chờ trong hàng đợi lịch gửi.
- `chat.update` chỉnh sửa một message đã tồn tại trong conversation bằng `channel` và timestamp `ts`.

Các ID của ba loại tài nguyên không thay thế cho nhau. `file_id` nhận diện file, `scheduled_message_id` nhận diện một lịch gửi đang chờ, còn `ts` nhận diện một message đã được đăng. Trong Java/Spring, hãy lưu đúng loại ID, trạng thái và channel/workspace tương ứng để biết nên tiếp tục, đối soát hay dừng thao tác.

## 1. Phân biệt ba vòng đời

| Tài nguyên | Tạo bằng | Thao tác kết thúc | Định danh chính | Trạng thái cần theo dõi |
|---|---|---|---|---|
| File upload | `files.getUploadURLExternal` + POST bytes | `files.completeUploadExternal` | `file_id` | `TICKET_ISSUED`, `BYTES_UPLOADED`, `COMPLETING`, `SHARED`, `FAILED`, `UNKNOWN` |
| Scheduled message | `chat.scheduleMessage` | `chat.deleteScheduledMessage` hoặc đến giờ tự đăng | `scheduled_message_id` | `SCHEDULED`, `CANCEL_REQUESTED`, `CANCELED`, `POSTED`, `UNKNOWN` |
| Message đã đăng | `chat.postMessage` hoặc scheduled message sau khi phát | `chat.update` hoặc `chat.delete` | `channel` + `ts` | `POSTED`, `UPDATED`, `DELETED`, `NOT_FOUND`, `UNKNOWN` |

Không dùng `file_id` để gọi `chat.update`, không dùng `scheduled_message_id` làm `ts`, và không dùng timestamp của message thay cho ID lịch gửi. Một message được tạo từ lịch gửi sau khi phát sẽ trở thành message thông thường và có timestamp riêng.

## 2. Hoàn tất upload bằng `files.completeUploadExternal`

Slack sử dụng luồng upload ba bước:

1. Gọi `files.getUploadURLExternal` với `filename` và `length` để nhận `upload_url` cùng `file_id`.
2. POST nội dung bytes tới `upload_url`.
3. Gọi `files.completeUploadExternal` với `file_id` và thông tin chia sẻ tùy chọn.

Chỉ bước thứ ba hoàn tất upload trong Slack. Nếu không gọi `files.completeUploadExternal`, file và metadata liên quan sẽ bị loại bỏ. Nếu bỏ `channel_id`/`channels`, file sẽ ở trạng thái riêng tư thay vì xuất hiện trong conversation.

`files.completeUploadExternal` yêu cầu scope `files:write` và chỉ được gọi một lần cho một lần upload. Response thành công thường có `ok: true` và mảng `files` chứa ID/tên file. Luôn kiểm tra `ok`, không coi việc POST bytes thành công là bằng chứng file đã được chia sẻ.

### Ví dụ gọi bằng Slack Java SDK

```java
FilesCompleteUploadExternalResponse response =
    methods.filesCompleteUploadExternal(req -> req
        .files(List.of(
            new FilesCompleteUploadExternalRequest.FileDetails(fileId, title)))
        .channelId(channelId)
        .initialComment("Báo cáo đã sẵn sàng."));

if (!response.isOk()) {
    String error = response.getError();
    // Phân loại lỗi hoàn tất upload; không gọi lại một cách mù quáng.
}
```

Đây là mẫu theo Slack Java SDK hiện hành; kiểu `FileDetails` và builder có thể khác giữa các phiên bản. Dùng đúng model trong dependency đã pin. `fileId` phải là ID trả về từ upload ticket; `channelId` phải thuộc workspace/install đang dùng và bot phải có quyền truy cập conversation đích.

## 3. Phân loại lỗi khi hoàn tất upload

Các lỗi thường gặp có thể chia theo nguyên nhân:

| Mã lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `file_not_found` | Không tìm thấy file từ upload ticket | Kiểm tra file ID, kết quả POST bytes và tuổi của ticket; nếu ticket không còn hợp lệ, bắt đầu một luồng upload mới |
| `invalid_arguments`, `missing_argument`, `invalid_array_arg` | Tham số hoặc cấu trúc `files` không đúng | Sửa request builder, kiểu dữ liệu và JSON trước khi tạo upload mới |
| `invalid_blocks` | Blocks giới thiệu file sai định dạng | Validate Block Kit; nếu có `initial_comment`, nhớ rằng `blocks` bị bỏ qua |
| `msg_too_long` | `initial_comment` hoặc blocks quá dài | Rút gọn comment/blocks rồi thực hiện upload mới |
| `channel_not_found`, `invalid_channel` | Channel ID sai hoặc không thuộc phạm vi truy cập | Kiểm tra workspace, channel ID và installation |
| `no_permission`, `not_in_channel`, `posting_to_channel_denied` | Token/app không có quyền chia sẻ vào channel | Kiểm tra membership, scope và chính sách workspace; không retry trước khi quyền được sửa |
| `blocked_file_type`, `file_type_not_allowed`, `file_uploads_except_images_disabled` | Workspace chặn loại file hoặc chỉ cho phép ảnh | Chọn loại file được phép hoặc dùng kho lưu trữ khác theo chính sách |
| `slack_connect_blocked_file_type`, `slack_connect_file_upload_sharing_blocked` | Chính sách Slack Connect chặn file | Trao đổi với admin/đối tác; không cố né bằng cách đổi phần mở rộng |
| `channels_limit_exceeded` | Vượt giới hạn 100 đích trong một request | Giảm danh sách đích và thiết kế lại việc chia sẻ |
| `missing_scope`, `invalid_auth`, `token_revoked` | Token không hợp lệ hoặc thiếu quyền | Sửa credential/scope và installation rồi mới bắt đầu luồng mới |
| `ratelimited` | Vượt rate limit | Đọc HTTP header `Retry-After` và lên lịch lại theo thời gian Slack yêu cầu |
| `internal_error`, `service_unavailable`, `fatal_error` | Lỗi dịch vụ; có thể có một phần thao tác đã thành công | Đánh dấu `UNKNOWN` và đối soát trạng thái file trước khi làm lại |

Slack ghi rõ một số lỗi nội bộ hoặc nghiêm trọng có thể xảy ra sau khi một phần thao tác đã thành công. Vì vậy, không nên giả định `ok: false` luôn có nghĩa không có thay đổi nào được thực hiện.

### Vì sao không gọi complete lần thứ hai?

Method này chỉ được gọi một lần cho một lần upload. Nếu response cho biết lỗi đầu vào rõ ràng, hãy sửa dữ liệu và tạo upload ticket mới, sau đó gửi bytes và complete theo một vòng đời mới. Nếu request complete bị timeout hoặc trả lỗi dịch vụ mà không xác định được kết quả, trước tiên đối soát file ID bằng method đọc file phù hợp như `files.info` nếu app có scope `files:read` và quyền truy cập. Xác nhận file đã được chia sẻ hay vẫn riêng tư trước khi quyết định tạo lần upload mới.

Không gửi lại cùng `file_id` chỉ vì client không nhận được response. Điều đó có thể vi phạm quy tắc gọi một lần và làm trạng thái ứng dụng lệch với Slack.

## 4. Lưu trạng thái upload để có thể phục hồi

Ứng dụng nên ghi trạng thái mỗi giai đoạn vào database, không chỉ giữ file ID trong bộ nhớ:

```text
NEW
  -> TICKET_ISSUED
  -> BYTES_UPLOADED
  -> COMPLETION_REQUESTED
  -> SHARED

Lỗi rõ ràng -> FAILED
Không rõ kết quả complete -> UNKNOWN
```

Một bản ghi upload có thể lưu:

| Trường | Mục đích |
|---|---|
| `upload_job_id` | ID nội bộ để theo dõi job |
| `workspace_id` | Workspace/installation chứa file |
| `file_id` | ID Slack trả về từ upload ticket |
| `target_channel_id` | Đích chia sẻ dự kiến |
| `upload_state` | Trạng thái của ba bước upload |
| `completion_attempted_at` | Thời điểm bắt đầu gọi complete |
| `slack_error` | Mã lỗi đã chuẩn hóa, nếu có |
| `correlation_id` | Liên kết log, queue và sự kiện nghiệp vụ |

Không lưu `upload_url` trong log; nếu phải lưu tạm để tiếp tục job, bảo vệ nó như secret và giới hạn thời gian tồn tại. Chỉ đánh dấu `SHARED` khi response complete xác nhận thành công hoặc quá trình đối soát chứng minh file đã được chia sẻ đúng đích.

## 5. Tạo và lưu lịch gửi bằng `chat.scheduleMessage`

`chat.scheduleMessage` đặt một message để gửi trong tương lai. Method cần scope `chat:write`, `channel` và `post_at` là Unix timestamp của thời điểm tương lai. Response thành công trả `scheduled_message_id`, `channel` và `post_at`.

Ví dụ:

```java
ChatScheduleMessageResponse response = methods.chatScheduleMessage(req -> req
    .channel(channelId)
    .postAt(postAtEpochSeconds)
    .text("Nhắc nhóm kiểm tra báo cáo vận hành."));

if (!response.isOk()) {
    throw new IllegalStateException("Schedule failed: " + response.getError());
}

String scheduledId = response.getScheduledMessageId();
```

Lưu `scheduled_message_id` cùng channel và workspace ngay khi nhận response. ID này khác với `ts` của message sẽ được tạo sau khi message thực sự đăng.

### Giới hạn cần biết

- Slack cho phép lên lịch tối đa 120 ngày trong tương lai. Xa hơn sẽ trả `time_too_far`.
- Không thể đặt thời gian ở quá khứ; lỗi thường gặp là `time_in_past`.
- Không thể lên lịch hơn 30 message trong cùng một cửa sổ 5 phút cho một channel; vượt giới hạn có thể trả `restricted_too_many`.
- Nếu dùng `blocks`, `text` là fallback cho notification; nếu không có blocks, `text` là nội dung chính.
- Tài liệu Slack hiện có cảnh báo lỗi: message được lên lịch bằng `chat.scheduleMessage` sẽ không được đăng nếu request dùng tham số `metadata`. Không thêm `metadata` vào request schedule cho đến khi tài liệu chính thức xác nhận vấn đề đã được xử lý.

## 6. Hủy lịch bằng `chat.deleteScheduledMessage`

Để hủy một message còn đang chờ, gọi `chat.deleteScheduledMessage` với hai tham số bắt buộc:

- `channel`: channel mà message đã được lên lịch.
- `scheduled_message_id`: ID nhận từ response `chat.scheduleMessage`.

Method cần scope `chat:write`. Ví dụ:

```java
ChatDeleteScheduledMessageResponse response =
    methods.chatDeleteScheduledMessage(req -> req
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId));

if (!response.isOk()) {
    String error = response.getError();
    // Phân loại trạng thái lịch, không coi mọi lỗi là lỗi retry.
}
```

### Cửa sổ 60 giây

Slack không cho hủy một scheduled message đã được đăng hoặc sẽ được đăng trong vòng 60 giây kể từ lúc gửi yêu cầu hủy. Nếu cố hủy, API trả `invalid_scheduled_message_id`. Mã lỗi này cũng có thể có nghĩa ID không hợp lệ, lịch đã bị xóa hoặc lịch đã được đăng.

Do đó, `invalid_scheduled_message_id` không đủ để kết luận rằng người dùng đã hủy thành công. Hãy kiểm tra trạng thái trước khi cập nhật bản ghi nội bộ:

1. Kiểm tra `channel` và `scheduled_message_id` có đúng cặp đã lưu không.
2. Gọi `chat.scheduledMessages.list` để tìm lịch còn pending.
3. Nếu ID vẫn xuất hiện, kiểm tra `post_at`; nếu còn dưới 60 giây, chờ message chuyển trạng thái hoặc thông báo rằng yêu cầu hủy đã quá muộn.
4. Nếu ID không còn trong danh sách, đối soát conversation để xác định message đã đăng hay lịch đã bị xóa.
5. Chỉ đánh dấu `CANCELED` khi có xác nhận phù hợp; nếu chưa xác định được, giữ trạng thái `UNKNOWN`.

`chat.scheduledMessages.list` chỉ trả các lịch được tạo bằng `chat.scheduleMessage` với cùng token; nó không liệt kê lịch do người dùng tạo từ giao diện Slack. Method này có thể phân trang bằng `response_metadata.next_cursor`.

### Khi message đã được đăng

Sau khi lịch đã phát, `chat.deleteScheduledMessage` không còn là method phù hợp. Nếu nghiệp vụ cho phép xóa message đã đăng, cần lấy `ts` thực tế của message rồi gọi `chat.delete` với `channel` và `ts`. Bot token chỉ có thể xóa message do chính bot đăng; user token chỉ có thể xóa message mà user đó được phép xóa. Không truyền `scheduled_message_id` vào `chat.delete`.

Nếu không có quyền xóa hoặc message không còn phù hợp để xóa, có thể gửi một message đính chính theo quy trình nghiệp vụ. Không tự động gửi đính chính nếu điều đó làm tăng nhiễu hoặc tiết lộ thông tin không cần thiết.

## 7. Lỗi khi hủy lịch gửi

| Mã lỗi | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `invalid_scheduled_message_id` | ID sai, lịch đã bị xóa/đã đăng hoặc còn dưới 60 giây trước giờ đăng | Đối soát bằng `chat.scheduledMessages.list` và conversation; không retry liên tục |
| `channel_not_found` | Channel ID sai hoặc không còn hợp lệ | Kiểm tra channel/workspace mapping |
| `missing_scope` | Token thiếu `chat:write` | Bổ sung scope và cài lại app theo quy trình |
| `invalid_auth`, `token_expired`, `token_revoked` | Credential không hợp lệ | Sửa token/installation rồi thử lại nếu lịch vẫn pending |
| `no_permission`, `access_denied` | Token không có quyền thao tác với lịch/conversation | Kiểm tra owner, workspace và quyền app |
| `ratelimited` | Method bị giới hạn tần suất | Tôn trọng `Retry-After` |
| `internal_error`, `service_unavailable`, `fatal_error` | Lỗi dịch vụ hoặc kết quả chưa rõ | Đánh dấu `UNKNOWN`, đối soát trước khi gọi lại |

Một timeout khi gọi hủy cũng tạo trạng thái không chắc chắn: Slack có thể đã xóa lịch nhưng response bị mất. Trước khi thử lại, kiểm tra lịch còn pending hay không. Nếu đã biến mất, kiểm tra xem message đã được đăng hay đã bị hủy bởi thao tác khác.

## 8. Đối soát lịch gửi bằng `chat.scheduledMessages.list`

Khi response của thao tác schedule hoặc cancel bị mất, danh sách lịch pending giúp đồng bộ lại trạng thái. Method này nhận `channel`, khoảng thời gian `oldest`/`latest`, `limit` và `cursor` tùy nhu cầu.

Ví dụ logic:

```java
ChatScheduledMessagesListResponse page = methods.chatScheduledMessagesList(req -> req
    .channel(channelId)
    .limit(100));

if (!page.isOk()) {
    // Ghi nhận lỗi đọc danh sách và giữ trạng thái đối soát chưa hoàn tất.
} else {
    // So khớp scheduled_message_id trong danh sách pending.
}
```

Tên response class và builder có thể khác theo phiên bản Slack Java SDK. Khi có nhiều trang, dùng `response_metadata.next_cursor` nguyên vẹn cho lần gọi tiếp theo. Không chỉ so khớp nội dung text vì nhiều lịch có thể có nội dung giống nhau; ưu tiên ID đã lưu, channel, thời điểm đăng và correlation ID nội bộ.

Nếu schedule request timeout trước khi ứng dụng nhận `scheduled_message_id`, có thể dùng danh sách pending để đối soát theo cùng token, channel, `post_at` và nội dung dự kiến. Vì có thể có nhiều message giống nhau, nếu không xác định duy nhất được bản ghi thì không tự tạo thêm lịch mới; chuyển sang xử lý `UNKNOWN` để tránh gửi trùng.

## 9. Cập nhật message bằng `chat.update`

`chat.update` chỉnh sửa message đã tồn tại. Request yêu cầu:

- `channel`: conversation chứa message.
- `ts`: timestamp chính xác của message.
- `text`, `blocks` hoặc `markdown_text` theo định dạng được method hỗ trợ.

Method cần scope `chat:write`. Bot có thể cập nhật message do chính bot đăng; user token bị giới hạn bởi quyền chỉnh sửa message của user. Message ephemeral không thể được cập nhật bằng `chat.update`.

Ví dụ:

```java
ChatUpdateResponse response = methods.chatUpdate(req -> req
    .channel(channelId)
    .ts(messageTs)
    .text("Trạng thái xử lý: hoàn tất."));

if (!response.isOk()) {
    String error = response.getError();
    // Xử lý message_not_found và các lỗi quyền riêng biệt.
}
```

`messageTs` phải được lưu và truyền dưới dạng `String`, giữ nguyên các chữ số sau dấu chấm. Không parse sang `double`, `long` hoặc epoch milliseconds rồi format lại. `channel` và `ts` phải cùng trỏ tới đúng message trong đúng workspace.

## 10. Xử lý `message_not_found`

`message_not_found` có nghĩa Slack không tìm thấy message tại timestamp được yêu cầu. Các nguyên nhân thường gặp:

- Message đã bị người dùng hoặc ứng dụng xóa.
- `ts` được lưu sai, bị làm tròn hoặc bị chuyển đổi định dạng.
- `channel` không phải channel chứa message đó.
- App đang dùng token/installation của workspace khác.
- Message thuộc thread khác hoặc timestamp reply bị dùng nhầm thay cho message gốc cần cập nhật.
- Message không còn khả dụng trong conversation mà app có thể truy cập.

Không retry `chat.update` với cùng cặp `channel`/`ts` nếu message thực sự không còn tồn tại. Retry chỉ có ích khi nguyên nhân là lỗi tạm thời như `internal_error` hoặc `service_unavailable`; nó không tạo lại message đã xóa.

### Các lỗi gần giống nhưng có ý nghĩa khác

| Mã lỗi | Ý nghĩa | Hành động |
|---|---|---|
| `message_not_found` | Không có message tại timestamp yêu cầu | Xác minh ID/channel; nếu đã xóa, chuyển sang nhánh nghiệp vụ phù hợp |
| `cant_update_message` | Danh tính đã xác thực không có quyền sửa message đó | Kiểm tra tác giả message và token; bot chỉ sửa message do chính bot đăng |
| `edit_window_closed` | Cài đặt workspace không cho sửa message ở thời điểm này | Tôn trọng chính sách; gửi follow-up nếu nghiệp vụ cho phép |
| `is_inactive` | Channel bị đóng băng, archive hoặc xóa | Xác minh trạng thái channel và đích thay thế đã được phê duyệt |
| `external_channel_migrating` | Channel đang di chuyển | Chờ trạng thái migration ổn định rồi thử lại có giới hạn |
| `streaming_state_conflict` | Message hiện đang ở trạng thái streaming | Chờ stream hoàn tất hoặc dùng API streaming đúng vòng đời |
| `missing_scope` / `no_permission` | Token thiếu scope hoặc app không có quyền | Sửa scope, installation hoặc membership |
| `invalid_blocks`, `block_mismatch` | Nội dung mới không hợp lệ hoặc không tương thích loại block hiện tại | Sửa payload và kiểm tra schema trước khi gửi |

Không gom các mã này thành `message_not_found`. Một lỗi quyền hoặc edit window cần xử lý khác với một message đã bị xóa.

### Kiểm tra message trước khi cập nhật

Nếu ứng dụng có scope đọc phù hợp và quyền truy cập conversation, có thể dùng method lịch sử/replies tương ứng để xác minh message còn tồn tại. Hãy kiểm tra đúng channel, timestamp và thread context. Nếu app không có quyền đọc, không suy diễn rằng message đã bị xóa chỉ vì không tìm thấy qua một truy vấn bị giới hạn quyền.

Lưu timestamp từ response `chat.postMessage` ngay khi tạo message. Với thread, lưu riêng `root_ts` và `reply_ts`; không thay thế hai giá trị cho nhau. Nếu một reply bị xóa nhưng root vẫn tồn tại, thao tác cập nhật root phải dùng timestamp root.

## 11. Có nên tạo message mới khi message cũ không còn?

Không tự động chuyển mọi lỗi `message_not_found` thành `chat.postMessage`. Message có thể đã bị người dùng xóa có chủ đích, nội dung có thể đã hết hạn hoặc một workflow khác đã thay thế nó. Tạo message mới trong mọi trường hợp có thể làm sống lại thông tin mà người dùng muốn loại bỏ.

Chỉ tạo message thay thế khi nghiệp vụ cho phép và có quy tắc rõ ràng, ví dụ trạng thái hiện tại bắt buộc phải hiển thị cho nhóm. Khi đó:

1. Ghi nhận message cũ ở trạng thái `NOT_FOUND`.
2. Kiểm tra sự kiện nghiệp vụ vẫn còn hiệu lực và chưa có message thay thế.
3. Tạo message mới bằng `chat.postMessage`.
4. Lưu `channel` và `ts` mới; không ghi đè timestamp cũ.
5. Gắn correlation ID hoặc tham chiếu đến bản ghi nghiệp vụ để đối soát.
6. Nếu cần, giải thích rõ đây là thông báo cập nhật mới, tránh khiến người đọc nghĩ message cũ đã được khôi phục.

Nếu message cũ bị xóa vì dữ liệu không còn được phép hiển thị, không tạo bản thay thế. Chuyển trạng thái nghiệp vụ sang `CANCELED`, `SUPPRESSED` hoặc trạng thái phù hợp của ứng dụng.

## 12. Lưu trạng thái và ID chính xác trong Java/Spring

Một bảng quản lý tài nguyên Slack nên tách các định danh và trạng thái:

```sql
CREATE TABLE slack_delivery_resource (
    resource_id          VARCHAR(64) PRIMARY KEY,
    workspace_id         VARCHAR(64) NOT NULL,
    channel_id           VARCHAR(64),
    file_id              VARCHAR(64),
    scheduled_message_id VARCHAR(64),
    message_ts           VARCHAR(32),
    thread_root_ts       VARCHAR(32),
    resource_state       VARCHAR(32) NOT NULL,
    last_slack_error     VARCHAR(128),
    correlation_id       VARCHAR(128),
    updated_at           TIMESTAMP NOT NULL
);
```

Đây là schema minh họa. Trong hệ thống thực tế, có thể tách file upload, scheduled message và posted message thành các bảng riêng để mỗi loại có ràng buộc dữ liệu phù hợp. Điều quan trọng là `scheduled_message_id` và `message_ts` là hai trường khác nhau, còn timestamp phải lưu dạng chuỗi.

Một enum nội bộ có thể biểu diễn kết quả:

```java
enum SlackResourceState {
    UPLOAD_PENDING,
    UPLOAD_BYTES_SENT,
    UPLOAD_COMPLETING,
    FILE_SHARED,
    SCHEDULED,
    CANCEL_REQUESTED,
    CANCELED,
    POSTED,
    UPDATED,
    DELETED,
    NOT_FOUND,
    UNKNOWN,
    FAILED
}
```

Đây là trạng thái do ứng dụng định nghĩa, không phải enum Slack trả về. Mỗi chuyển trạng thái cần được ghi bền vững trước hoặc sau lời gọi API theo thiết kế outbox/transaction phù hợp, để ứng dụng có thể tiếp tục đối soát sau khi process restart.

## 13. Phân loại lỗi và quyết định phục hồi

| Thao tác | Lỗi | Phân loại | Hành động |
|---|---|---|---|
| Complete upload | `file_not_found` | Ticket/file ID không hợp lệ | Kiểm tra upload stage; tạo upload flow mới nếu ticket đã hỏng |
| Complete upload | `invalid_blocks`, `msg_too_long` | Payload | Sửa comment/blocks rồi tạo upload flow mới |
| Complete upload | `no_permission`, `not_in_channel`, `blocked_file_type` | Quyền/chính sách | Sửa membership hoặc chọn file/đích được phép |
| Complete upload | `internal_error`, `fatal_error`, timeout | Kết quả có thể chưa rõ | Đối soát file ID trước khi upload lại |
| Delete scheduled | `invalid_scheduled_message_id` | ID cũ, lịch đã phát/xóa hoặc còn dưới 60 giây | List pending và kiểm tra message đã đăng |
| Delete scheduled | `missing_scope`, `no_permission` | Quyền | Sửa token/scope/installation |
| Delete scheduled | `ratelimited` | Tạm thời | Tôn trọng `Retry-After` |
| Update message | `message_not_found` | Message không còn tại `ts` | Xác minh channel/timestamp; không retry nguyên trạng |
| Update message | `cant_update_message`, `edit_window_closed` | Quyền/chính sách | Kiểm tra tác giả và cài đặt; follow-up nếu được phép |
| Update message | `internal_error`, `service_unavailable` | Tạm thời | Retry có giới hạn sau khi xác định message vẫn là đích phù hợp |

Các lỗi `internal_error`, `fatal_error` và timeout cần được xử lý thận trọng vì thao tác có thể đã thành công một phần. Các lỗi ID, payload, quyền và chính sách không được giải quyết bằng retry liên tục.

## 14. Tránh race condition khi hủy hoặc cập nhật

Một scheduled message có thể được Slack đăng đúng lúc ứng dụng gửi yêu cầu hủy. Tương tự, người dùng có thể xóa message trong lúc worker chuẩn bị cập nhật. Để tránh ghi đè trạng thái sai:

- Dùng optimistic locking hoặc version column khi cập nhật trạng thái trong database.
- Chỉ một worker được xử lý một resource tại một thời điểm bằng lease/claim.
- Ghi trạng thái `CANCEL_REQUESTED` trước khi gọi API, rồi chuyển `CANCELED`, `POSTED` hoặc `UNKNOWN` theo response/đối soát.
- Với `chat.update`, nếu message không còn, không tự tạo message mới trong cùng nhánh retry.
- Dùng idempotency key nội bộ cho notification job để ngăn hai worker tạo cùng một thao tác.
- Không giả định Slack cung cấp idempotency key chung cho complete upload, schedule, cancel hoặc update.

Ví dụ state transition khi hủy lịch:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELED: deleteScheduledMessage ok:true
    CANCEL_REQUESTED --> POSTED: đã đến giờ và message xuất hiện
    CANCEL_REQUESTED --> SCHEDULED: response lỗi rõ, lịch vẫn pending
    CANCEL_REQUESTED --> UNKNOWN: timeout hoặc invalid ID chưa đối soát
    UNKNOWN --> CANCELED: list xác nhận đã bị hủy
    UNKNOWN --> POSTED: xác nhận message đã đăng
    UNKNOWN --> SCHEDULED: lịch vẫn pending và có thể thao tác lại
```

## 15. Kiểm thử các lỗi vòng đời

Kiểm thử nên xác nhận trạng thái tài nguyên và quyết định phục hồi, không chỉ kiểm tra exception:

- Upload bytes thành công nhưng complete trả `file_not_found`; ứng dụng không đánh dấu file đã chia sẻ.
- Complete trả `ok: true`; file ID và channel đích được lưu đúng.
- Complete timeout; ứng dụng đánh dấu `UNKNOWN` và đối soát trước khi tạo upload mới.
- `internal_error` hoặc `fatal_error` không dẫn đến complete lặp vô hạn trên cùng upload.
- `no_permission`, `not_in_channel`, `blocked_file_type` không được retry như lỗi mạng.
- Hủy lịch đang pending thành công bằng đúng `channel` và `scheduled_message_id`.
- Lịch còn dưới 60 giây trả `invalid_scheduled_message_id`; ứng dụng kiểm tra pending list và message đã đăng.
- Hủy một lịch đã đăng không đánh dấu `CANCELED` giả.
- `chat.scheduledMessages.list` chỉ được dùng để đối soát lịch tạo bằng cùng token và xử lý pagination.
- `chat.update` với `message_not_found` không tạo message mới nếu nghiệp vụ không cho phép.
- `cant_update_message` và `edit_window_closed` được phân biệt với `message_not_found`.
- Bot không thể cập nhật message của người khác; ephemeral message không được gửi qua luồng update.
- Timestamp có phần thập phân được lưu dạng `String` và không thay đổi khi gọi `chat.update`.
- Hai worker đồng thời không cùng complete, cancel hoặc tạo message thay thế cho một resource.
- Log không chứa token, upload URL, webhook URL hoặc nội dung file nhạy cảm.

Unit test có thể mock `MethodsClient` để tạo response `ok:false` theo từng mã lỗi. Integration test nên dùng workspace/channel sandbox để kiểm tra trạng thái file, scheduled message và message thật. Không thử hủy lịch sát giờ hoặc xóa message production nếu không có quy trình thử nghiệm được phê duyệt.

## 16. Runbook xử lý sự cố

Khi một trong ba thao tác thất bại, thực hiện theo đúng loại tài nguyên:

**Hoàn tất upload:** xác định upload ticket, file ID và kết quả POST bytes; kiểm tra `ok/error`; nếu kết quả không rõ, đối soát file; nếu lỗi payload/quyền, sửa nguyên nhân rồi tạo upload flow mới; không gọi complete mù quáng lần hai.

**Hủy lịch:** dùng `channel` và `scheduled_message_id`; nếu `invalid_scheduled_message_id`, kiểm tra lịch pending và conversation; nếu message đã đăng hoặc còn dưới 60 giây, xử lý như message thông thường theo chính sách; không nhầm scheduled ID với `ts`.

**Cập nhật message:** xác minh channel và `ts` nguyên gốc; phân biệt `message_not_found` với lỗi tác giả/quyền/edit window/channel; nếu message đã bị xóa, chỉ tạo message thay thế khi nghiệp vụ cho phép và lưu timestamp mới riêng.

Mỗi lần xử lý cần lưu correlation ID, Slack method, resource ID, mã lỗi, trạng thái trước/sau và quyết định phục hồi. Không ghi credential hoặc URL bí mật vào log.

## 17. Tài liệu tham khảo

- [Slack: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: chat.scheduleMessage](https://docs.slack.dev/reference/methods/chat.scheduleMessage/)
- [Slack: chat.deleteScheduledMessage](https://docs.slack.dev/reference/methods/chat.deleteScheduledMessage/)
- [Slack: chat.scheduledMessages.list](https://docs.slack.dev/reference/methods/chat.scheduledMessages.list/)
- [Slack: chat.update](https://docs.slack.dev/reference/methods/chat.update/)
- [Slack: chat.delete](https://docs.slack.dev/reference/methods/chat.delete/)

## 18. Nguyên tắc cần ghi nhớ

`files.completeUploadExternal` là bước cuối của upload và chỉ được gọi một lần cho một upload; nếu kết quả không rõ, hãy đối soát file ID trước khi bắt đầu một luồng mới. `chat.deleteScheduledMessage` chỉ hủy lịch còn pending và không thể hủy khi message đã đăng hoặc còn dưới 60 giây trước giờ đăng. `chat.update` cần đúng channel và timestamp của message còn tồn tại, đồng thời token phải có quyền sửa message đó.

Trong Java/Spring, lưu riêng `file_id`, `scheduled_message_id` và `ts`, giữ timestamp dưới dạng chuỗi, ghi trạng thái từng bước và xử lý `UNKNOWN` khi response không đủ để kết luận. Không retry lỗi ID, payload, quyền hoặc policy như lỗi mạng; không tự tạo message thay thế khi message cũ không còn nếu nghiệp vụ chưa cho phép. Cách xử lý theo vòng đời giúp tránh file trùng, lịch gửi ngoài ý muốn và thông báo bị tạo lại sau khi người dùng đã xóa.
