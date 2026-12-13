# Tải file vào thread và liên hệ với thông báo cha

Khi một cảnh báo Slack cần kèm log, ảnh chụp màn hình, báo cáo hoặc file chẩn đoán, ứng dụng nên đưa file vào đúng thread của thông báo liên quan. Người trực sẽ thấy nội dung cảnh báo ở message cha và có thể mở phần trao đổi bên dưới để xem file cùng các cập nhật tiếp theo. Để làm được điều đó, ứng dụng phải giữ đúng `channel_id` và timestamp của message cha (`thread_ts`) trong suốt quá trình upload.

Với `SUPPORT_NOTIFICATION_SLACK` trên Java/Spring, luồng phổ biến là tạo message cha bằng `chat.postMessage`, lấy `ts` do Slack trả về, sau đó tải file bằng cơ chế upload mới và hoàn tất việc chia sẻ với `channel_id` cùng `thread_ts`. Java Slack SDK cung cấp `filesUploadV2` để gom quy trình upload thành một lời gọi tiện dụng. Nếu tự triển khai REST, quy trình gồm `files.getUploadURLExternal`, POST dữ liệu file lên upload URL và `files.completeUploadExternal`.

## 1. Quan hệ giữa message cha, thread và file

Trong Slack, một thread được neo vào một message gốc trong conversation. Message gốc có timestamp `ts`; khi thêm reply hoặc file vào thread, ứng dụng truyền timestamp gốc đó trong `thread_ts`. Mỗi reply trong thread có timestamp riêng, nhưng timestamp của reply không thay thế timestamp của message cha.

Khi upload file vào thread, Slack tạo một file share message trong thread. File share là một message riêng có liên hệ với message cha; nó không chèn byte file vào nội dung của message cha và cũng không tự động sửa text/Block Kit của message cha. Có thể thêm lời giới thiệu file bằng `initial_comment` để người đọc biết file dùng để làm gì.

```mermaid
flowchart TD
    A[Message cha trong channel] --> B[Thread của message cha]
    B --> C[Reply cập nhật điều tra]
    B --> D[File share message]
    D --> E[File log hoặc ảnh chụp]
    B --> F[Reply kết quả xử lý]
```

Ví dụ, bot đăng cảnh báo `INC-1042` trong `#incident-response`. Sau khi thu thập log, ứng dụng upload `payment-api.log` vào thread của cảnh báo đó. Người trực mở thread sẽ thấy cả phần mô tả sự cố, các reply và file đính kèm trong cùng ngữ cảnh.

## 2. Trước tiên phải có timestamp của message cha

Nếu ứng dụng tự tạo cảnh báo, hãy gửi message cha bằng `chat.postMessage` và lưu `channel` cùng `ts` trong response thành công. Không dùng thời gian hiện tại của Java làm timestamp; `ts` phải là giá trị do Slack trả về.

Ví dụ:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public record SlackParentMessage(String channelId, String threadTs) {}

public class IncidentPublisher {
    private final MethodsClient methods;

    public IncidentPublisher(MethodsClient methods) {
        this.methods = methods;
    }

    public SlackParentMessage publishIncident(
        String channelId,
        String incidentId,
        String summary
    ) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text("Cảnh báo " + incidentId + ": " + summary)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Could not create Slack parent message: " + response.getError()
            );
        }

        return new SlackParentMessage(response.getChannel(), response.getTs());
    }
}
```

`SlackParentMessage.threadTs` trong ví dụ là timestamp của message gốc, dù tên trường được dùng để truyền vào `thread_ts` ở bước upload. Nếu message cha đã tồn tại từ trước, lấy `channel_id` và `ts` từ event hoặc message reference đã lưu. Nếu người dùng đang trả lời một thread có sẵn, dùng timestamp của message gốc, không dùng timestamp của reply gần nhất.

## 3. Quy trình upload file hiện hành

Slack đã ngừng hỗ trợ method cũ `files.upload` từ ngày 12/11/2025. Ứng dụng mới nên dùng `filesUploadV2` của SDK hoặc chuỗi API upload ngoài gồm ba bước:

1. Gọi `files.getUploadURLExternal` với `filename` và `length` tính bằng byte. Slack trả về `upload_url` và `file_id`.
2. POST nội dung file dưới dạng raw bytes hoặc multipart form tới `upload_url`. Kiểm tra HTTP status của lần upload dữ liệu.
3. Gọi `files.completeUploadExternal` với `file_id`, `title`, `channel_id` và `thread_ts` để hoàn tất upload và chia sẻ file trong thread.

`files.completeUploadExternal` mới là bước hoàn tất và gắn file vào conversation/thread. Nếu bỏ qua bước này, file và metadata liên quan sẽ bị hủy. Method hoàn tất chỉ được gọi một lần cho upload đó. Nếu không truyền `channel_id`, file sẽ ở trạng thái riêng tư và không được chia sẻ vào thread.

### Các tham số liên kết với thread

| Tham số | Ý nghĩa | Cách dùng |
|---|---|---|
| `files` | Danh sách file ID và title cần hoàn tất | Dùng `file_id` nhận từ bước cấp upload URL |
| `channel_id` | Conversation sẽ nhận file share | Truyền một channel/conversation ID cụ thể |
| `thread_ts` | Timestamp của message cha | Dùng `ts` của message gốc trong đúng conversation |
| `initial_comment` | Lời giới thiệu file trong file share message | Nêu tên file, nguồn và mục đích |
| `blocks` | Nội dung Block Kit đi kèm file share | Nếu truyền `initial_comment`, trường `blocks` sẽ bị bỏ qua |

Khi dùng `thread_ts`, chỉ truyền một `channel_id`. Không dùng danh sách nhiều channel cùng lúc với thread timestamp. `thread_ts` phải trỏ tới message cha; tài liệu Slack nêu rõ không dùng timestamp của một reply làm thread parent.

## 4. Upload bằng Java Slack SDK `filesUploadV2`

Java Slack SDK cung cấp `FilesUploadV2Request` để gom các bước lấy upload URL, truyền dữ liệu và hoàn tất chia sẻ. Ví dụ dưới đây dùng byte array đã đọc từ file; với file lớn, nên dùng cách đọc/stream phù hợp để tránh giữ nhiều bản sao trong heap.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.files.FilesUploadV2Request;
import com.slack.api.methods.response.files.FilesUploadV2Response;
import java.nio.file.Files;
import java.nio.file.Path;

public class SlackThreadFileUploader {
    private final MethodsClient methods;

    public SlackThreadFileUploader(MethodsClient methods) {
        this.methods = methods;
    }

    public void uploadToThread(
        Path filePath,
        String filename,
        String title,
        SlackParentMessage parent,
        String initialComment
    ) throws Exception {
        byte[] fileBytes = Files.readAllBytes(filePath);
        if (fileBytes.length == 0) {
            throw new IllegalArgumentException("File must not be empty");
        }

        FilesUploadV2Request request = FilesUploadV2Request.builder()
            .filename(filename)
            .title(title)
            .fileData(fileBytes)
            .channel(parent.channelId())
            .threadTs(parent.threadTs())
            .initialComment(initialComment)
            .build();

        FilesUploadV2Response response = methods.filesUploadV2(request);
        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack file upload failed: " + response.getError()
            );
        }
    }
}
```

Ví dụ giả định `MethodsClient` được tạo bằng bot token của đúng installation, file vừa với giới hạn ứng dụng và bot có quyền chia sẻ vào conversation. `filesUploadV2` thực hiện quy trình upload mới ở phía SDK; tên class, overload và các trường hỗ trợ cần được đối chiếu với phiên bản Java Slack SDK đang dùng. Không dùng method `files.upload` cũ trong triển khai mới.

Nếu file là ảnh, có thể cung cấp mô tả thay thế cho screen reader qua trường alt text nếu phiên bản SDK và request hỗ trợ. Đối với log hoặc báo cáo, title và `initialComment` nên cho biết nguồn, khoảng thời gian và incident liên quan mà không tiết lộ dữ liệu nhạy cảm.

## 5. Tự triển khai ba bước qua Web API

Trong trường hợp cần kiểm soát từng bước, ứng dụng có thể gọi trực tiếp hai Web API và upload dữ liệu bằng HTTP client. Pseudocode dưới đây minh họa dữ liệu quan trọng cần truyền; phần serialize request, xử lý lỗi và quản lý HTTP client được rút gọn:

```text
1) POST https://slack.com/api/files.getUploadURLExternal
   Authorization: Bearer <bot-token>
   filename=payment-api.log
   length=<file-size-in-bytes>

   Response:
   {
     "ok": true,
     "upload_url": "https://files.slack.com/upload/v1/...",
     "file_id": "F012AB3CDE4"
   }

2) POST <upload_url>
   Content-Type: application/octet-stream
   Body: <raw file bytes>

3) POST https://slack.com/api/files.completeUploadExternal
   Authorization: Bearer <bot-token>
   files=[{"id":"F012AB3CDE4", "title":"payment-api.log"}]
   channel_id=C012INCIDENT
   thread_ts=1712345678.000100
   initial_comment=Log của payment-api cho INC-1042
```

Ở bước 2, upload URL do Slack cấp được dùng để truyền dữ liệu file; không cần gửi bot token như một tham số Web API thông thường tới URL đó. Hãy bảo vệ URL này như dữ liệu nhạy cảm trong thời gian upload và không ghi nó vào log. Kiểm tra HTTP 200 của bước 2 trước khi gọi bước 3.

Khi gọi `files.completeUploadExternal`, `files` là mảng các cặp file ID/title. Với thread, truyền đúng một `channel_id` cùng `thread_ts` của message cha. Nếu muốn dùng Block Kit làm phần giới thiệu file, có thể truyền `blocks`; nếu đồng thời có `initial_comment`, Slack bỏ qua `blocks`.

## 6. Giữ liên hệ giữa file và thông báo cha trong dữ liệu ứng dụng

Slack dùng `channel_id` và `thread_ts` để đặt file vào đúng thread. Ứng dụng cũng nên lưu liên kết này trong dữ liệu nghiệp vụ để về sau có thể tiếp tục cập nhật, đối soát hoặc tìm lại file.

Một bản ghi đính kèm nội bộ có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `installationId` | Slack installation đã upload file |
| `teamId` | Workspace chứa conversation |
| `channelId` | Conversation chứa thông báo cha |
| `parentMessageTs` | Timestamp của message gốc |
| `fileId` | File ID Slack trả về sau khi cấp upload URL |
| `filename` | Tên file hiển thị |
| `title` | Tiêu đề file được chia sẻ |
| `incidentId` | Mã sự cố nội bộ liên kết với message cha |
| `uploadStatus` | Trạng thái như `URL_ISSUED`, `BYTES_UPLOADED`, `SHARED`, `FAILED` |

Không chỉ lưu `fileId` mà bỏ `channelId` và `parentMessageTs`. File ID xác định file, còn channel cùng thread timestamp xác định vị trí file được chia sẻ. Trong hệ thống nhiều workspace, credential và mapping phải gắn với installation tương ứng.

Nếu message cha được tạo bởi một luồng khác, có thể nhận diện nó qua event hoặc message reference đã lưu. Hãy kiểm tra `team_id`, channel và trạng thái message trước khi upload. Không ghép file vào một thread chỉ vì nội dung text hoặc incident ID trùng nhau.

## 7. Các quy tắc quan trọng khi gắn file vào thread

### Luôn dùng timestamp của message gốc

Nếu thread có nhiều reply, `thread_ts` vẫn là timestamp của message gốc. Ví dụ:

| Message | Timestamp | Giá trị dùng làm `thread_ts` |
|---|---|---|
| Cảnh báo cha | `1712345678.000100` | Có |
| Reply “đang kiểm tra” | `1712345680.000200` | Không |
| Reply “đã tìm thấy log” | `1712345690.000300` | Không |

Không truyền timestamp của reply cuối cùng để tạo một thread mới lồng sai vị trí. Slack không hỗ trợ cấu trúc thread lồng thread theo cách đó.

### Chọn đúng conversation

`channel_id` và `thread_ts` phải thuộc cùng một conversation. Dùng ID do Slack cấp, không dùng tên channel. Bot cần được thêm vào channel nếu quyền truy cập yêu cầu; private channel luôn cần quyền truy cập phù hợp. Nếu message cha nằm trong DM, dùng conversation ID của DM cùng timestamp cha.

### Tách upload khỏi quyền đăng message cha

Đăng message cha bằng `chat.postMessage` cần scope `chat:write`. Upload và chia sẻ file cần scope `files:write`. Một luồng thực hiện cả hai phải có cả hai quyền, cùng token hợp lệ và quyền truy cập conversation. Nếu message cha đã được đăng bởi một installation, nên upload file bằng credential của installation tương ứng.

### Không chia sẻ file vào nhiều channel khi đang dùng thread

Khi có `thread_ts`, chỉ truyền một `channel_id`. Nếu cần chia sẻ cùng file vào nhiều channel, hãy hoàn tất upload không gắn thread hoặc thực hiện các thao tác chia sẻ riêng phù hợp; không cố kết hợp danh sách channel với một timestamp cha duy nhất.

## 8. Lỗi thường gặp và cách xử lý

| Lỗi / tình huống | Nguyên nhân | Cách xử lý |
|---|---|---|
| `missing_scope` | Token thiếu `files:write` hoặc scope cần cho bước gửi message cha | Cấp scope tối thiểu, cài đặt/ủy quyền lại và dùng token mới |
| `not_in_channel` | Bot chưa tham gia conversation | Mời bot vào channel hoặc kiểm tra đúng conversation đích |
| `channel_not_found` / `no_permission` | Sai channel ID, sai installation hoặc không có quyền truy cập | Đối chiếu workspace, destination và quyền channel |
| `invalid_thread_ts` | Timestamp không hợp lệ hoặc không thuộc conversation | Dùng `ts` gốc từ message cha trong đúng channel |
| Upload URL nhận HTTP khác 200 | Lỗi truyền bytes, kích thước hoặc file bị từ chối | Ghi nhận status, kiểm tra dữ liệu và xin upload URL mới theo quy trình |
| `file_type_not_allowed` | Workspace không cho phép loại file | Kiểm tra chính sách loại file và dùng định dạng được phép |
| `file_upload_size_restricted` | File vượt giới hạn do workspace quản lý | Giảm kích thước hoặc dùng cơ chế lưu trữ được tổ chức phê duyệt |
| `malware_detected` | Slack phát hiện nội dung có thể độc hại | Không thử gửi lại cùng file; cách ly và kiểm tra nguồn file |
| `ratelimited` | Vượt giới hạn API | Tôn trọng `Retry-After`, backoff có jitter và giới hạn retry |
| File được upload nhưng không xuất hiện trong thread | Bỏ qua `files.completeUploadExternal` hoặc không truyền `channel_id`/`thread_ts` đúng | Hoàn tất upload đúng một lần; kiểm tra trạng thái và file share response |

Không retry vô hạn các lỗi quyền, file type hoặc malware. Với lỗi rate limit, tôn trọng `Retry-After`. Với lỗi mạng không rõ bước complete đã thành công hay chưa, tránh gọi complete lặp mù quáng vì method chỉ được gọi một lần cho upload đó; đối soát trạng thái file trước khi quyết định tạo upload mới.

## 9. Thiết kế luồng upload bền vững trong Spring

Upload file thường gồm nhiều bước mạng và có thể kéo dài hơn một request HTTP của người dùng. Nên xử lý trong service hoặc worker bất đồng bộ thay vì giữ controller mở trong toàn bộ quá trình.

Một luồng nghiệp vụ gợi ý:

1. Tạo incident và message cha; lưu `channelId` cùng `parentMessageTs`.
2. Tạo bản ghi upload ở trạng thái `PENDING` với incident ID, tên file và kích thước.
3. Kiểm tra file có được phép gửi, kích thước, loại file và quyền người yêu cầu.
4. Gọi `filesUploadV2` hoặc thực hiện ba bước upload; truyền đúng channel và timestamp cha.
5. Khi thành công, lưu `fileId`, metadata và trạng thái `SHARED`.
6. Khi thất bại, lưu bước đã hoàn tất, mã lỗi và correlation ID để vận hành có thể đối soát.
7. Nếu cần cập nhật thông báo cha, dùng `chat.update` riêng bằng đúng bot identity đã tạo message; việc chia sẻ file không tự sửa message cha.

Không giữ file byte trong database nghiệp vụ nếu không cần. Có thể dùng object storage nội bộ được kiểm soát, chỉ tải file vào bộ nhớ khi cần gửi và xóa bản tạm theo chính sách retention. Với file lớn, chọn API streaming hoặc cách đọc theo luồng mà phiên bản SDK hỗ trợ để tránh `Files.readAllBytes` gây áp lực heap.

## 10. Bảo mật và quyền riêng tư của file

File log và ảnh chụp màn hình có thể chứa access token, cookie, email, thông tin khách hàng, địa chỉ IP hoặc dữ liệu nội bộ. Trước khi upload:

- Kiểm tra loại file và kích thước ở backend; không tin MIME type do trình duyệt khai báo.
- Quét malware hoặc áp dụng kiểm tra nội dung theo chính sách của hệ thống.
- Che secret, token, cookie và dữ liệu cá nhân không cần thiết trong log/ảnh.
- Chọn đúng channel hoặc DM theo phân loại dữ liệu; không gửi file nhạy cảm vào channel công khai.
- Không ghi bot token, upload URL hoặc nội dung file nhạy cảm vào log/trace.
- Kiểm tra người yêu cầu có quyền chia sẻ file vào incident và conversation tương ứng.
- Đặt retention và quy trình xóa file theo chính sách dữ liệu của tổ chức.

`files:write` cho phép upload/chia sẻ file theo quyền được cấp; nó không thay thế kiểm tra nghiệp vụ về người nhận. Một file upload thành công nhưng gửi nhầm channel vẫn là lỗi định tuyến nghiêm trọng.

## 11. Kiểm thử liên kết file với message cha

Kiểm thử cần xác nhận cả file lẫn vị trí thread:

1. **Message cha mới:** tạo parent bằng `chat.postMessage`, lấy `channel` và `ts` từ response.
2. **Upload vào thread:** gọi `filesUploadV2` với `channel` và `threadTs` tương ứng; xác nhận file share xuất hiện dưới message cha.
3. **Thread có nhiều reply:** upload file bằng timestamp của root, không dùng timestamp của reply mới nhất.
4. **Sai conversation:** truyền `channel_id` không khớp với message cha; xác nhận Slack từ chối hoặc ứng dụng chặn trước khi gọi.
5. **Thiếu `channel_id`:** xác nhận file hoàn tất nhưng vẫn private, không xuất hiện trong thread.
6. **Thiếu bước complete:** xác nhận upload không được chia sẻ và metadata bị hủy theo quy trình Slack.
7. **Nhiều channel cùng thread:** kiểm tra ứng dụng từ chối cấu hình nhiều channel khi truyền `thread_ts`.
8. **Quyền:** thử token thiếu `files:write`, bot chưa tham gia channel và channel riêng tư không được cấp quyền.
9. **File bị từ chối:** kiểm tra kích thước, loại file, malware và storage limit.
10. **Retry:** giả lập 429 và timeout; đảm bảo không hoàn tất cùng upload nhiều lần hoặc tạo nhiều file share ngoài ý muốn.
11. **Liên kết dữ liệu:** xác nhận bản ghi nội bộ lưu `installationId`, `channelId`, `parentMessageTs` và `fileId`.
12. **Bảo mật log:** xác nhận token, upload URL và nội dung nhạy cảm không xuất hiện trong log.

Trong unit test, mock `MethodsClient` để kiểm tra `FilesUploadV2Request` nhận đúng `channel`, `threadTs`, filename, title và initial comment. Trong integration test, dùng workspace thử nghiệm, một message cha và một file nhỏ vô hại; xác nhận file xuất hiện trong thread mong đợi. Không dùng log production hoặc dữ liệu khách hàng thật làm fixture.

## 12. Checklist trước khi phát hành

- Message cha đã tồn tại và có `channel_id` cùng `ts` do Slack trả về.
- `thread_ts` luôn là timestamp của message gốc, không phải reply.
- File được gửi qua `filesUploadV2` hoặc ba bước `getUploadURLExternal` → upload bytes → `completeUploadExternal`.
- `files:write` đã được cấp cho đúng installation; `chat:write` có nếu ứng dụng tạo message cha.
- Bot có quyền truy cập conversation đích.
- Chỉ dùng một `channel_id` khi truyền `thread_ts`.
- `initial_comment` mô tả file rõ ràng; không truyền đồng thời `blocks` nếu cần dùng initial comment.
- Upload được hoàn tất đúng một lần; không để file ở trạng thái upload dở dang.
- Bản ghi nội bộ liên kết `fileId` với `installationId`, `channelId` và `parentMessageTs`.
- File được kiểm tra nội dung, loại, kích thước và dữ liệu nhạy cảm trước khi chia sẻ.
- Retry tuân theo `Retry-After` và không tạo file share trùng.
- Log chỉ lưu correlation ID, destination và mã lỗi cần thiết, không lưu secret hoặc bytes file.

Khi tải file vào thread, điều quan trọng nhất là giữ nguyên mối liên hệ giữa file share và message gốc. Tạo hoặc tìm đúng message cha, dùng `channel_id` cùng timestamp gốc trong `thread_ts`, hoàn tất upload bằng API hiện hành và lưu tham chiếu trong ứng dụng. Nhờ đó, log, ảnh và báo cáo luôn nằm cạnh thông báo mà chúng giải thích, giúp nhóm hỗ trợ theo dõi sự cố trong một ngữ cảnh thống nhất.

## Tài liệu tham khảo

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack API: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack API: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack API: files.upload (deprecated)](https://docs.slack.dev/reference/methods/files.upload/)
- [Slack: Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
