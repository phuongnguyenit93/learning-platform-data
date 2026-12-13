# files:write và điều kiện chia sẻ file vào hội thoại

Slack app có thể tải file lên workspace và chia sẻ file đó vào channel hoặc conversation bằng Slack Web API. Quyền `files:write` cho phép app thực hiện các thao tác ghi file, nhưng có scope này chưa đủ để bảo đảm file được chia sẻ vào mọi nơi. Ứng dụng còn phải dùng đúng installation, có quyền truy cập conversation đích và hoàn tất quy trình upload trước khi file xuất hiện trong hội thoại.

Với API hiện hành, quy trình upload gồm ba giai đoạn: xin upload URL và file ID, gửi bytes của file đến URL đó, rồi gọi `files.completeUploadExternal` để hoàn tất và chỉ định nơi chia sẻ. Từ ngày 12-11-2025, method cũ `files.upload` đã được Slack sunset; ứng dụng mới cần dùng luồng external upload này.

## 1. `files:write` cấp quyền gì?

`files:write` là OAuth scope dùng để upload, chỉnh sửa và xóa file do Slack app quản lý. Scope này được hỗ trợ với bot token và user token. Với Slack app hiện nay, `files:write` thay thế các scope cũ `files:write:user` và `files:write:bot`.

Một số method liên quan:

| Method | Mục đích | Scope chính |
|---|---|---|
| `files.getUploadURLExternal` | Xin URL upload tạm thời và file ID | `files:write` |
| `files.completeUploadExternal` | Hoàn tất upload và tùy chọn chia sẻ file vào conversation | `files:write` |
| `files.delete` | Xóa file theo quyền và điều kiện API | `files:write` |
| `files.info` | Đọc metadata của file | `files:read` |
| `files.list` | Liệt kê file theo bộ lọc được hỗ trợ | `files:read` |

Nếu ứng dụng chỉ cần upload và chia sẻ file, thường chỉ cần `files:write`. Chỉ thêm `files:read` khi cần đọc metadata, liệt kê hoặc tải file đã chia sẻ. Không xin quyền đọc chỉ vì ứng dụng có thao tác upload.

Scope là quyền ở cấp app/token, còn khả năng chia sẻ vào một conversation cụ thể phụ thuộc quyền truy cập conversation. `files:write` không biến bot thành thành viên của mọi channel và không vượt qua chính sách riêng tư của workspace.

## 2. Phân biệt upload file với chia sẻ file

Upload và share là hai bước logic khác nhau:

- **Upload:** truyền nội dung bytes đến dịch vụ file của Slack. Slack trả file ID để nhận diện file trong workspace.
- **Share:** hoàn tất upload và chỉ định conversation nhận file. Đây là lúc Slack gắn file với channel hoặc conversation mà ứng dụng muốn chia sẻ.

Nếu không truyền `channel_id` hoặc `channels` khi gọi `files.completeUploadExternal`, file sẽ ở trạng thái riêng tư và chưa được chia sẻ vào channel. Việc nhận HTTP 200 từ upload URL chỉ xác nhận bytes đã được nhận; nó không đồng nghĩa file đã xuất hiện trong hội thoại.

```mermaid
flowchart TD
    A[Ứng dụng Java/Spring có file] --> B[files.getUploadURLExternal]
    B --> C[Nhận upload_url và file_id]
    C --> D[POST bytes tới upload_url]
    D --> E{HTTP upload thành công?}
    E -->|Không| F[Ghi nhận lỗi upload]
    E -->|Có| G[files.completeUploadExternal]
    G --> H{Có đích share hợp lệ?}
    H -->|Không| I[File giữ riêng tư]
    H -->|Có| J[File được chia sẻ vào conversation]
```

Nếu bỏ qua bước `files.completeUploadExternal`, upload và metadata liên quan sẽ bị hủy; Slack không coi file là một file đã hoàn tất để chia sẻ.

## 3. Điều kiện app được chia sẻ file vào conversation

Trước khi upload, hãy xác định đích nhận và kiểm tra các điều kiện sau:

1. Slack app đã được cài vào đúng workspace chứa conversation.
2. Token thuộc installation tương ứng và có scope `files:write`.
3. Bot user hoặc chủ sở hữu user token có quyền truy cập conversation đích. API có thể trả `no_permission` nếu app không phải thành viên của conversation cần đăng file. Với private channel, bot phải được thêm vào channel; cài app vào workspace không tự động thêm bot vào mọi private channel.
4. Workspace và channel cho phép chia sẻ file theo chính sách quản trị, loại file và giới hạn dung lượng.
5. Người thực hiện không thuộc nhóm bị Slack hạn chế upload/share, ví dụ external guest có thể bị từ chối.
6. Channel ID hoặc danh sách đích đã được ứng dụng xác thực và allowlist; không nhận channel tùy ý từ client.

Khi thiếu quyền hoặc membership, API có thể trả lỗi như `no_permission`, `not_in_channel`, `channel_not_found`, `posting_to_channel_denied` hoặc `missing_scope`. Không giải quyết các lỗi này bằng retry liên tục; cần sửa installation, scope, membership hoặc chính sách workspace.

### Channel công khai và channel riêng tư

Với channel công khai, app vẫn cần dùng installation hợp lệ và có quyền truy cập conversation theo yêu cầu của method; không giả định `files:write` cho phép đăng vào mọi channel công khai. Với private channel, bot phải là thành viên của channel để truy cập và chia sẻ file vào đó. Người có quyền mời bot cần thêm bot user vào channel theo chính sách workspace.

Không suy ra quyền truy cập từ việc người dùng thấy channel trong Slack client. Bot token và user token đại diện cho danh tính khác nhau; quyền của thành viên đang đăng nhập không tự động được kế thừa bởi bot.

### Direct Message và conversation của người dùng

Tham số `channels` của `files.completeUploadExternal` có thể nhận danh sách channel ID hoặc user ID theo API reference. Khi chia sẻ đến một người dùng, hãy xác định đúng user/conversation mà token được phép truy cập và kiểm thử với workspace sandbox. Không đưa file nhạy cảm vào nhiều đích chỉ vì API chấp nhận danh sách ID.

## 4. Quy trình external upload hiện hành

### Bước 1: Xin upload URL

Gọi `files.getUploadURLExternal` với hai tham số bắt buộc:

- `filename`: tên file muốn hiển thị.
- `length`: kích thước file tính bằng bytes, không phải số ký tự hoặc kilobytes.

Có thể truyền thêm `alt_txt` để mô tả hình ảnh cho screen reader. Với snippet, có thể dùng `snippet_type` để khai báo ngôn ngữ cú pháp khi phù hợp.

Response thành công chứa:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/EXAMPLE_TICKET",
  "file_id": "F0123456789"
}
```

`upload_url` là URL tạm thời để gửi bytes. Xem URL này như thông tin nhạy cảm trong thời gian upload: không ghi đầy đủ vào log, trace hoặc exception.

### Bước 2: Gửi bytes đến upload URL

Gửi HTTP POST đến `upload_url` vừa nhận. Slack hỗ trợ gửi bytes thô hoặc multipart form. Với bytes thô, dùng `Content-Type: application/octet-stream` và body là nội dung file. Không gọi Slack Web API endpoint ở bước này và không cần gắn bot token vào request upload URL; quyền đã được xác lập khi xin upload URL.

Slack xử lý file qua job handler bất đồng bộ. Kiểm tra HTTP status của upload request: response HTTP 200 cho biết nội dung đã được nhận thành công; status khác cần được xử lý như lỗi upload.

### Bước 3: Hoàn tất và chia sẻ

Gọi `files.completeUploadExternal` với mảng `files` chứa file ID nhận được ở bước 1 và tiêu đề tùy chọn. Nếu muốn chia sẻ, truyền `channel_id` hoặc `channels`. Có thể thêm `initial_comment` để giới thiệu file trong hội thoại.

Không cần tự chờ một khoảng thời gian cố định để Slack xử lý file trước khi gọi complete. Hãy gọi `files.completeUploadExternal` sau khi bytes upload thành công; method sẽ xử lý việc chờ các công đoạn xử lý file hoàn tất. Nếu không gọi method này, file và metadata sẽ bị bỏ.

Method `files.completeUploadExternal` chỉ được gọi một lần cho một lần upload. Thiết kế trạng thái upload để tránh hoàn tất trùng lặp khi retry hoặc khi response bị timeout.

## 5. Chia sẻ file vào một channel, nhiều channel hoặc thread

`files.completeUploadExternal` cung cấp các tham số định tuyến:

| Tham số | Cách dùng | Lưu ý |
|---|---|---|
| `channel_id` | Chia sẻ file vào một channel | Nếu bỏ qua, file vẫn riêng tư |
| `channels` | Danh sách channel ID hoặc user ID, phân tách bằng dấu phẩy | Tối đa 100 đích trong một request |
| `thread_ts` | Chia sẻ file như một reply trong thread | Phải dùng timestamp message gốc và chỉ định đúng một channel |
| `initial_comment` | Nội dung giới thiệu file trong conversation | Nếu có `initial_comment`, trường `blocks` bị bỏ qua |
| `blocks` | JSON array của rich text blocks, truyền dưới dạng chuỗi URL-encoded | Chỉ dùng khi không cung cấp `initial_comment` |

Method cũng có các tùy chọn `username`, `icon_url` và `icon_emoji` để tùy chỉnh danh tính hiển thị của share message; các trường này yêu cầu scope `chat:write.customize`. Chỉ xin scope đó khi sản phẩm thực sự cần tùy chỉnh danh tính và tuân thủ chính sách workspace.

Nếu chia sẻ vào thread, `thread_ts` phải là `ts` của message cha/root, không phải timestamp của một reply. Chỉ dùng một channel cho thao tác thread; không kết hợp yêu cầu thread với danh sách nhiều channel. Timestamp Slack nên được giữ dưới dạng chuỗi nguyên vẹn.

Ví dụ một file được chia sẻ vào channel cùng lời giới thiệu:

```json
{
  "files": [
    {"id": "F0123456789", "title": "deployment-report.pdf"}
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo triển khai production đã sẵn sàng."
}
```

Ví dụ chia sẻ file vào thread:

```json
{
  "files": [
    {"id": "F0123456789", "title": "incident-log.txt"}
  ],
  "channel_id": "C0123456789",
  "thread_ts": "1712345678.000200",
  "initial_comment": "Log đã lọc cho bước điều tra tiếp theo."
}
```

Nếu cần chia sẻ một file vào nhiều channel, dùng `channels` với các ID đã được allowlist và kiểm tra quyền truy cập ở từng đích. Không dùng danh sách nhiều channel khi cần reply trong thread.

## 6. File riêng tư và quyền đọc sau khi upload

Nếu `channel_id` không được chỉ định khi complete upload, file vẫn riêng tư. Chỉ có file ID không có nghĩa mọi thành viên workspace đều có thể xem file. Việc đọc file phụ thuộc trạng thái chia sẻ và quyền truy cập của người dùng/app.

`files:write` không đồng nghĩa với `files:read`. Nếu ứng dụng cần lấy metadata hoặc đọc/tải file sau khi chia sẻ, xem xét scope `files:read` và method tương ứng như `files.info`. Bot token chỉ có thể truy cập thông tin file trong các conversation mà bot được thêm vào và có quyền nhìn thấy.

Không gọi `files.sharedPublicURL` hoặc tạo public link chỉ để làm cho file dễ truy cập hơn. Chỉ bật chia sẻ công khai khi nghiệp vụ và chính sách dữ liệu cho phép rõ ràng. Với file nội bộ, giữ phạm vi chia sẻ trong conversation được phê duyệt.

## 7. Ví dụ tích hợp Java/Spring với Slack SDK

Ví dụ sau minh họa luồng upload một file từ đường dẫn local, sau đó chia sẻ vào một channel. Tên model/request builder có thể thay đổi nhẹ theo phiên bản `slack-api-client` đang sử dụng; hãy đối chiếu dependency đã pin.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.files.FilesGetUploadURLExternalResponse;
import com.slack.api.methods.response.files.FilesCompleteUploadExternalResponse;
import com.slack.api.methods.request.files.FilesCompleteUploadExternalRequest;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class SlackFileUploader {
    private final MethodsClient methods;
    private final HttpClient http = HttpClient.newHttpClient();

    public SlackFileUploader(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String uploadAndShare(
            Path path,
            String channelId,
            String title,
            String comment) throws Exception {

        String filename = path.getFileName().toString();
        long fileLength = Files.size(path);

        FilesGetUploadURLExternalResponse ticket =
            methods.filesGetUploadURLExternal(req -> req
                .filename(filename)
                .length(Math.toIntExact(fileLength)));

        if (!ticket.isOk()) {
            throw new IllegalStateException(
                "Cannot get Slack upload URL: " + ticket.getError());
        }

        HttpRequest uploadRequest = HttpRequest.newBuilder()
            .uri(URI.create(ticket.getUploadUrl()))
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofFile(path))
            .build();

        HttpResponse<String> uploadResponse = http.send(
            uploadRequest, HttpResponse.BodyHandlers.ofString());

        if (uploadResponse.statusCode() != 200) {
            throw new IllegalStateException(
                "Slack file bytes upload failed with HTTP "
                    + uploadResponse.statusCode());
        }

        FilesCompleteUploadExternalResponse completed =
            methods.filesCompleteUploadExternal(req -> req
                .files(List.of(
                    new FilesCompleteUploadExternalRequest.FileDetails(
                        ticket.getFileId(), title)))
                .channelId(channelId)
                .initialComment(comment));

        if (!completed.isOk()) {
            throw new IllegalStateException(
                "Cannot complete Slack file upload: " + completed.getError());
        }

        return completed.getFiles().get(0).getId();
    }
}
```

Trong ví dụ, `MethodsClient` đã gắn bot token để gọi hai Web API method. Request gửi bytes đến `upload_url` chỉ mang nội dung file và `Content-Type`; không thêm bot token vào URL upload. `Math.toIntExact` giúp phát hiện file length vượt phạm vi kiểu số mà request builder đang nhận.

Đây là khung tích hợp cần được điều chỉnh theo phiên bản SDK và chính sách của ứng dụng. Trong production, bổ sung timeout, giới hạn kích thước, kiểm tra loại file, xử lý `InterruptedException`, phân loại lỗi và ghi trạng thái từng giai đoạn. Không log `ticket.getUploadUrl()` hoặc bot token. Không đưa đường dẫn file nội bộ hoặc nội dung nhạy cảm vào exception.

Nếu dùng một file lớn, tránh đọc toàn bộ nội dung vào `byte[]` nếu không cần; `BodyPublishers.ofFile(path)` cho phép HTTP client đọc file từ đường dẫn. `length` gửi cho Slack vẫn phải là số bytes thực tế của file.

## 8. Xử lý lỗi theo từng giai đoạn

Lỗi có thể xảy ra khi xin URL, gửi bytes hoặc hoàn tất chia sẻ. Hãy ghi nhận giai đoạn và mã lỗi để xử lý đúng.

| Giai đoạn | Lỗi/triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|---|
| Xin upload URL | `missing_scope` | Token chưa có `files:write` | Cấp scope đúng, cài lại app và dùng token mới |
| Xin upload URL | `file_uploads_disabled` | Workspace đã tắt upload | Trao đổi với admin hoặc chọn luồng chia sẻ được phép |
| Xin upload URL | `file_upload_size_restricted` | File vượt giới hạn workspace | Giảm kích thước hoặc dùng nơi lưu trữ được phê duyệt |
| Xin upload URL | `file_type_not_allowed` | Loại file bị chính sách chặn | Kiểm tra MIME/type và allowlist của workspace |
| Gửi bytes | HTTP status khác 200 | URL hết hiệu lực, body lỗi hoặc upload service gặp sự cố | Ghi nhận upload attempt và xin URL mới theo chính sách retry |
| Hoàn tất | `file_not_found` | File ID không còn hợp lệ hoặc upload chưa thành công | Kiểm tra kết quả bước upload và ticket/file ID |
| Hoàn tất | `not_in_channel` | Bot/user token owner không phải thành viên conversation | Thêm bot vào channel hoặc chọn đích hợp lệ |
| Hoàn tất | `no_permission` / `posting_to_channel_denied` | Token hoặc chính sách không cho phép chia sẻ | Kiểm tra installation, quyền và chính sách workspace |
| Hoàn tất | `channels_limit_exceeded` | Danh sách vượt 100 đích | Chia thành các lần chia sẻ được kiểm soát hoặc giảm số đích |
| Bất kỳ Web API stage nào | HTTP 429 / `ratelimited` | Bị giới hạn tần suất | Tôn trọng `Retry-After`, backoff và giới hạn retry |

Một số workspace chỉ cho phép ảnh, chặn loại file nhất định hoặc vô hiệu hóa upload qua Slack Connect. External guest cũng có thể bị từ chối upload/share. Những lỗi này là giới hạn quyền/chính sách, không phải lỗi mạng có thể sửa bằng retry.

## 9. Retry, trạng thái upload và tránh chia sẻ trùng

Luồng upload gồm nhiều thao tác nên cần lưu trạng thái nội bộ. Ví dụ các trạng thái:

```text
NEW
  -> URL_ISSUED
  -> BYTES_UPLOADED
  -> SHARE_COMPLETED

Lỗi ở từng bước -> FAILED hoặc UNKNOWN để đối soát
```

Nên lưu correlation ID nội bộ, tên file, kích thước, workspace/channel đích, file ID Slack và trạng thái từng giai đoạn. Không lưu upload URL hoặc token trong log; nếu cần lưu URL tạm thời để tiếp tục một job, hãy bảo vệ nó như secret và đặt thời hạn ngắn.

Các nguyên tắc retry:

1. Nếu `files.getUploadURLExternal` bị rate limit, chờ theo `Retry-After` rồi xin ticket mới theo chính sách.
2. Nếu POST bytes thất bại, không gọi complete như thể file đã upload thành công. Xác định ticket còn dùng được hay cần xin URL mới.
3. Nếu bytes upload thành công nhưng response của `files.completeUploadExternal` timeout, trạng thái có thể chưa rõ. Không gọi complete vô hạn vì method chỉ được gọi một lần; đối soát bằng file ID và `files.info` nếu token có `files:read`, hoặc dùng quy trình xử lý sự cố nội bộ.
4. Chỉ đánh dấu `SHARE_COMPLETED` khi response complete xác nhận thành công.
5. Nếu cần gửi cùng file đến nhiều channel, quyết định rõ dùng `channels` trong một lần complete hay thực hiện luồng chia sẻ riêng theo khả năng API; tránh tạo nhiều upload không cần thiết.

Không coi HTTP 200 ở bước POST bytes là trạng thái `SHARE_COMPLETED`. Chỉ bước complete mới xác nhận việc hoàn tất và chia sẻ theo đích đã yêu cầu.

## 10. Chia sẻ file trong thread và liên kết với message

Khi muốn file xuất hiện như một reply trong thread, truyền `thread_ts` vào `files.completeUploadExternal` cùng `channel_id`. Timestamp phải là chuỗi `ts` của message gốc trong cùng channel. Không truyền timestamp của reply gần nhất và không dùng nhiều channel trong cùng thao tác thread.

Response của `files.completeUploadExternal` trả thông tin file đã hoàn tất, nhưng không nên giả định nó luôn trả `ts` của một message để dùng cho `chat.update`. Nếu nghiệp vụ cần một message có thể cập nhật hoặc theo dõi bằng timestamp, hãy tạo message riêng bằng `chat.postMessage` sau khi file đã được chia sẻ và lưu `channel` cùng `ts` từ response đó.

Nếu dùng `initial_comment`, nó giới thiệu file trong conversation. Nếu cần rich layout, API có tham số `blocks`; tuy nhiên khi `initial_comment` được cung cấp, `blocks` bị bỏ qua. Chọn một trong hai cách theo yêu cầu hiển thị.

## 11. Bảo mật file và dữ liệu người dùng

File có thể chứa log, ảnh chụp màn hình, báo cáo, dữ liệu khách hàng hoặc thông tin xác thực. Trước khi chia sẻ, ứng dụng cần:

- Kiểm tra người yêu cầu có quyền chia sẻ file và quyền gửi vào conversation đích.
- Allowlist channel ID theo loại thông báo và môi trường.
- Kiểm tra loại file, kích thước và chính sách dữ liệu; không dựa vào phần mở rộng tên file để kết luận nội dung an toàn.
- Loại bỏ token, password, secret và dữ liệu cá nhân không cần thiết khỏi log hoặc file đính kèm.
- Không công khai file bằng public URL nếu không có phê duyệt rõ ràng.
- Bảo vệ bot token, upload URL và metadata nhạy cảm; không ghi chúng vào log hoặc telemetry.
- Xem xét quyền thành viên của channel, đặc biệt với private channel và Slack Connect.
- Đặt thời hạn lưu trữ và quy trình xóa file theo chính sách dữ liệu của tổ chức.

Slack thực hiện quét file trước khi file sẵn sàng cho người dùng. Thời gian xử lý có thể tăng theo kích thước file; ứng dụng nên theo dõi trạng thái và xử lý bất đồng bộ thay vì giả định mọi file sẵn sàng ngay lập tức. Quá trình quét của nền tảng không thay thế kiểm tra dữ liệu và quyền chia sẻ ở phía ứng dụng.

### Chia sẻ file ảnh và văn bản thay thế

Với hình ảnh, có thể truyền `alt_txt` khi xin upload URL để cung cấp mô tả cho screen reader. Mô tả có giới hạn 1.000 ký tự theo API reference. Hãy mô tả nội dung có ý nghĩa, không lặp lại tên file hoặc để trống nếu ảnh truyền tải thông tin cần thiết cho người dùng.

## 12. Kiểm thử

Kiểm thử phải phân biệt được upload bytes thành công và chia sẻ file thành công.

- **Scope:** token thiếu `files:write` phải nhận lỗi rõ ràng; app không tự thêm scope ngoài nhu cầu.
- **Độ dài:** `length` phải đúng số bytes, kể cả file Unicode hoặc file nhị phân.
- **Upload bytes:** POST đúng URL, đúng HTTP method và content type; kiểm tra status 200.
- **Hoàn tất:** chỉ gọi `files.completeUploadExternal` sau upload thành công và chỉ gọi một lần cho ticket.
- **Chia sẻ channel:** file xuất hiện trong đúng channel đã cấu hình.
- **Private channel:** bot chưa được mời phải bị từ chối; sau khi thêm bot và cấp quyền đúng, kiểm thử lại trong sandbox.
- **Không truyền đích:** complete upload không có channel phải để file riêng tư.
- **Thread:** dùng parent `ts` hợp lệ, xác nhận file nằm trong đúng thread.
- **Nhiều đích:** kiểm tra giới hạn tối đa 100 channel/user ID và xác nhận quyền ở từng đích.
- **Chính sách:** mô phỏng file type bị chặn, upload bị tắt, file quá lớn và Slack Connect không cho upload.
- **Retry:** mô phỏng HTTP 429, timeout sau bytes upload và timeout ở bước complete; xác minh không chia sẻ trùng.
- **Bảo mật:** xác nhận token, upload URL, nội dung file và đường dẫn local không xuất hiện trong log.
- **Accessibility:** hình ảnh có `alt_txt` phù hợp và comment giới thiệu file dễ hiểu.

Trong unit test, mock `MethodsClient` và HTTP client để kiểm tra thứ tự ba giai đoạn, file ID, channel ID, thread timestamp và trạng thái. Trong integration test, dùng workspace/channel sandbox; không thử file nhạy cảm hoặc spam channel production.

## 13. Quy tắc cần ghi nhớ

`files:write` cho phép app upload và thao tác file, nhưng quyền chia sẻ vẫn phụ thuộc installation, membership, conversation và chính sách workspace. Luồng chuẩn hiện nay là `files.getUploadURLExternal` → POST bytes → `files.completeUploadExternal`. Bỏ channel khi complete thì file vẫn riêng tư; thêm `channel_id` hoặc `channels` mới chia sẻ file vào hội thoại.

Với Java/Spring, hãy giữ file ID và trạng thái từng bước, kiểm tra số bytes chính xác, bảo vệ upload URL và token, chỉ complete sau khi upload thành công, dùng parent `thread_ts` khi gửi vào thread và không retry complete mù quáng. Những điều kiện này giúp file đến đúng conversation, tránh chia sẻ trùng và giảm nguy cơ lộ dữ liệu.

## Tài liệu tham khảo

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: files:write scope](https://docs.slack.dev/reference/scopes/files.write/)
- [Slack: files:read scope](https://docs.slack.dev/reference/scopes/files.read/)
- [Slack: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: files.upload deprecation and sunset](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Slack Java SDK: Releases](https://github.com/slackapi/java-slack-sdk/releases)
