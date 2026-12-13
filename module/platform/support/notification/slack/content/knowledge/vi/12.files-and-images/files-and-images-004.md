# Gửi dữ liệu file đến upload URL và kiểm tra kết quả từng bước

Slack dùng quy trình upload file theo ba bước. Ứng dụng trước hết gọi `files.getUploadURLExternal` để nhận một upload URL và `file_id`; tiếp theo gửi byte của file trực tiếp tới URL đó; cuối cùng gọi `files.completeUploadExternal` để hoàn tất upload và chia sẻ file vào conversation. Mỗi bước có một phản hồi riêng và phải được kiểm tra trước khi chuyển sang bước tiếp theo.

Bài học này thuộc chương **File và hình ảnh** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là truyền dữ liệu file đến upload URL, xác minh kết quả của từng bước và xử lý các trường hợp upload chưa hoàn tất.

Sau bài học, bạn có thể:

- Mô tả đúng thứ tự ba bước của external file upload.
- Lấy upload URL và file ID bằng `files.getUploadURLExternal`.
- Gửi byte file bằng HTTP POST tới upload URL và kiểm tra HTTP status.
- Hoàn tất và chia sẻ file bằng `files.completeUploadExternal`.
- Phân biệt upload thành công với upload đã được hoàn tất và chia sẻ.
- Xử lý lỗi theo từng giai đoạn mà không làm lộ token hoặc tạo trạng thái file khó đối soát.

## 1. Vì sao Slack dùng quy trình upload ba bước?

File có thể lớn hơn nhiều so với một message JSON thông thường. Quy trình external upload tách việc cấp quyền upload, truyền dữ liệu và hoàn tất chia sẻ thành các bước riêng. Nhờ vậy, ứng dụng có thể truyền byte file tới dịch vụ upload, trong khi Web API quản lý metadata và conversation đích.

Quy trình hiện hành gồm:

1. **Xin upload URL:** gọi `files.getUploadURLExternal` với tên file và kích thước byte. Slack trả về `upload_url` và `file_id`.
2. **Truyền dữ liệu:** gửi HTTP POST chứa nội dung file tới đúng `upload_url`. Có thể gửi raw bytes hoặc multipart form data. Kiểm tra HTTP status của request này.
3. **Hoàn tất upload:** gọi `files.completeUploadExternal` với `file_id` và tùy chọn chia sẻ vào channel hoặc thread. Slack hoàn tất xử lý và trả về thông tin file.

Nếu không gọi bước thứ ba, upload sẽ bị hủy và file cùng metadata liên quan bị loại bỏ. Vì vậy, HTTP 200 ở bước truyền byte chỉ chứng minh dữ liệu đã được nhận tại upload endpoint; nó chưa chứng minh file đã được hoàn tất hoặc chia sẻ trong channel.

```text
files.getUploadURLExternal
        |
        | upload_url + file_id
        v
POST bytes to upload_url
        |
        | HTTP 200
        v
files.completeUploadExternal
        |
        | ok: true + files[]
        v
File finalized and shared
```

Đây là luồng của Files API. Không gửi byte file vào `chat.postMessage`, không đưa file vào `blocks` như thể blocks là kho lưu trữ, và không dùng endpoint `files.upload` cũ. Slack đã ngừng hỗ trợ endpoint `files.upload`; các ứng dụng nên dùng `files.getUploadURLExternal` và `files.completeUploadExternal`.

## 2. Quyền và dữ liệu cần chuẩn bị

Hai phương thức Web API `files.getUploadURLExternal` và `files.completeUploadExternal` yêu cầu scope `files:write` trên bot token hoặc user token. Với hệ thống thông báo tự động, bot token thường phù hợp vì file được tải lên dưới danh tính bot của ứng dụng.

Trước khi upload, ứng dụng cần biết:

| Dữ liệu | Mục đích |
|---|---|
| Bot token có `files:write` | Xác thực hai lời gọi Web API |
| `filename` | Tên file Slack sẽ nhận diện |
| `length` | Kích thước file tính bằng byte |
| Nội dung file | Byte thực tế gửi tới upload URL |
| `file_id` | Định danh upload do Slack cấp ở bước đầu |
| `channel_id` hoặc `channels` | Conversation sẽ nhận file sau khi hoàn tất |
| `thread_ts` (tùy chọn) | Timestamp của message gốc nếu file được chia sẻ như reply trong thread |
| `initial_comment` (tùy chọn) | Nội dung giới thiệu file trong conversation |

Scope `files:write` không có nghĩa bot có thể chia sẻ file vào bất kỳ conversation nào. Bot vẫn phải có quyền truy cập đích nhận; nếu channel yêu cầu membership, bot cần được mời vào channel. Workspace cũng có thể giới hạn upload, loại file, dung lượng hoặc dung lượng lưu trữ.

Nên kiểm tra file trước khi xin upload URL:

- File phải tồn tại, có kích thước lớn hơn 0 và nằm trong giới hạn của ứng dụng.
- Tên file nên rõ ràng, không chứa đường dẫn máy cục bộ hoặc ký tự không cần thiết.
- Loại file phải được workspace cho phép.
- File log, báo cáo hoặc ảnh phải được rà soát để loại bỏ token, mật khẩu, cookie, dữ liệu khách hàng và thông tin cá nhân không cần thiết.
- Đích nhận phải được xác định từ cấu hình hoặc chính sách định tuyến đã kiểm soát.

Ví dụ cấu hình Spring:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-reports: ${SLACK_CHANNEL_SUPPORT_REPORTS}
```

Không ghi bot token vào file cấu hình được commit. Upload URL do Slack trả về cũng nên được xem là dữ liệu nhạy cảm trong thời gian truyền file: không ghi URL đầy đủ vào log, exception hoặc telemetry.

## 3. Bước 1: lấy upload URL và file ID

Gọi `files.getUploadURLExternal` bằng HTTP POST tới Slack Web API. Request cần có `filename` và `length`; `length` là số byte thực tế của file, không phải số ký tự hoặc số dòng.

Ví dụ HTTP request:

```http
POST https://slack.com/api/files.getUploadURLExternal
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/x-www-form-urlencoded

filename=incident-report.txt&length=2480
```

Slack trả về JSON có `ok`, `upload_url` và `file_id` khi thành công:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/opaque-upload-ticket",
  "file_id": "F012ABC3456"
}
```

Ứng dụng phải kiểm tra:

1. Phản hồi JSON tồn tại.
2. `ok` là `true`.
3. `upload_url` không rỗng và là URL HTTPS do Slack trả về.
4. `file_id` không rỗng.
5. Kích thước đã gửi là đúng với file sẽ truyền ở bước tiếp theo.

Không tự dựng upload URL từ `file_id`, không chỉnh sửa path hoặc query của URL được trả về. Hai giá trị `upload_url` và `file_id` thuộc cùng một upload ticket; cần giữ chúng cùng nhau trong quá trình xử lý một file.

Ngoài `filename` và `length`, API có thể nhận `alt_txt` để mô tả hình ảnh cho screen reader và `snippet_type` cho một số loại snippet. `alt_txt` có giới hạn độ dài; chỉ gửi khi nội dung mô tả có ích. Các tham số này không thay thế byte file và không làm thay đổi thứ tự ba bước.

## 4. Bước 2: POST byte file tới upload URL

Sau khi có `upload_url`, gửi nội dung file tới chính URL đó bằng HTTP POST. Với raw upload, dùng `Content-Type: application/octet-stream` và body là byte của file. Slack cũng hỗ trợ multipart form data; hãy chọn một cách và bảo đảm body chứa đúng file.

Ví dụ dùng raw bytes với `curl`:

```bash
curl --location \
  --request POST \
  --header "Content-Type: application/octet-stream" \
  --data-binary "@incident-report.txt" \
  "${SLACK_UPLOAD_URL}"
```

Trong request này, URL upload là đích nhận byte do Slack cấp. Không gọi `files.completeUploadExternal` thay cho bước truyền dữ liệu; cũng không gửi JSON mô tả file vào upload URL. Nội dung body phải là byte file thực tế.

Slack trả HTTP 200 khi upload byte thành công. Một response ví dụ:

```text
HTTP/1.1 200 OK

OK - 2480
```

Hãy kiểm tra HTTP status code. Nếu status không thuộc nhóm 2xx, xem bước upload thất bại và không gọi bước hoàn tất như thể dữ liệu đã được truyền thành công. Với HTTP client có xử lý redirect, bảo đảm nó theo đúng redirect do endpoint upload trả về nếu có; không tự thay đổi URL hoặc gửi token Slack tới một host khác.

Đừng chỉ kiểm tra rằng request không ném exception. Cần xác nhận response status thành công và ghi nhận số byte dự kiến đã được truyền nếu client có thể cung cấp thông tin đó. Không log nội dung file để chẩn đoán; log tên file đã làm sạch, kích thước, `file_id` và kết quả từng bước là đủ trong phần lớn trường hợp.

## 5. Bước 3: hoàn tất upload và chia sẻ file

Khi byte file đã được upload thành công, gọi `files.completeUploadExternal` bằng token có `files:write`. Trường `files` là mảng chứa `id` và tùy chọn `title` của từng file. Nếu muốn chia sẻ vào channel, truyền `channel_id` hoặc `channels` theo nhu cầu.

Ví dụ request:

```http
POST https://slack.com/api/files.completeUploadExternal
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json

{
  "files": [
    {
      "id": "F012ABC3456",
      "title": "Báo cáo sự cố INC-2026-0042"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo chẩn đoán đã được làm sạch và sẵn sàng cho nhóm vận hành."
}
```

Nếu không truyền `channel_id` hoặc `channels`, file vẫn ở trạng thái riêng tư và chưa được chia sẻ vào conversation. Điều này có thể hữu ích khi ứng dụng cần hoàn tất upload trước rồi quyết định chia sẻ sau theo quy trình được kiểm soát.

Khi thành công, Slack trả về `ok: true` và danh sách file:

```json
{
  "ok": true,
  "files": [
    {
      "id": "F012ABC3456",
      "title": "Báo cáo sự cố INC-2026-0042"
    }
  ]
}
```

Chỉ đánh dấu file là `SHARED` hoặc `COMPLETED` trong hệ thống nội bộ khi response có `ok: true` và chứa file tương ứng. Việc có `file_id` từ bước 1 hoặc HTTP 200 từ bước 2 chưa đủ để đánh dấu hoàn tất.

Phương thức `files.completeUploadExternal` chỉ được gọi một lần cho upload ticket. Nếu không gọi phương thức này, Slack sẽ hủy upload và loại bỏ file cùng metadata liên quan. Vì vậy, phải lưu trạng thái bước 3 riêng và xử lý timeout cẩn thận; không gọi lặp mù quáng khi chưa biết lần gọi trước đã được Slack tiếp nhận hay chưa.

## 6. Chia sẻ file vào channel hoặc thread

`files.completeUploadExternal` có thể chia sẻ file vào conversation bằng `channel_id` hoặc danh sách `channels`. Nếu chỉ có một channel đích, ưu tiên `channel_id` để cấu hình rõ ràng. Khi không có trường channel, file vẫn riêng tư.

Nếu file là một phần cập nhật của sự cố đang có, có thể truyền `thread_ts` là timestamp của message gốc. Trong trường hợp dùng `thread_ts`, chỉ chia sẻ vào một channel. Luôn dùng timestamp của message gốc, không dùng timestamp của một reply trong thread.

Ví dụ payload chia sẻ file vào thread:

```json
{
  "files": [
    {
      "id": "F012ABC3456",
      "title": "Log đã lọc của payment-api"
    }
  ],
  "channel_id": "C0123456789",
  "thread_ts": "1732100000.000100",
  "initial_comment": "Đính kèm log đã loại bỏ thông tin xác thực cho INC-2026-0042."
}
```

Không dùng timestamp của reply làm `thread_ts`. Không truyền nhiều channel cùng lúc khi dùng `thread_ts`. Trước khi hoàn tất, xác nhận bot có quyền chia sẻ file trong channel và conversation ID thuộc đúng workspace.

`initial_comment` tạo lời giới thiệu file trong conversation. Phương thức cũng có trường `blocks` cho nội dung có cấu trúc; nếu `initial_comment` được truyền, `blocks` sẽ bị bỏ qua. Chọn một cách trình bày để tránh nghĩ rằng Slack sẽ hiển thị đồng thời cả hai. Với thông báo đơn giản, `initial_comment` thường đủ; nếu cần giao diện Block Kit phức tạp, thiết kế request theo đúng quy tắc của API và kiểm thử kết quả hiển thị.

## 7. Ví dụ triển khai ba bước bằng Spring RestClient

Ví dụ sau sử dụng `RestClient` của Spring Framework 6.1 trở lên. Nó gửi request Web API có xác thực, truyền file dạng raw bytes qua `FileSystemResource`, rồi gọi API hoàn tất. `RestClient` riêng cho upload URL không gắn Authorization header của Slack; upload ticket được dùng nguyên trạng từ response.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

@Service
public class SlackFileUploadService {
    private final RestClient slackApi;
    private final RestClient uploadClient;

    public SlackFileUploadService(
            RestClient.Builder builder,
            @Value("${slack.bot-token}") String botToken) {
        this.slackApi = builder.clone()
                .baseUrl("https://slack.com/api")
                .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
                .build();
        this.uploadClient = builder.clone().build();
    }

    public String uploadAndShare(
            Path file,
            String channelId,
            String title,
            String initialComment) throws IOException {

        if (!Files.isRegularFile(file) || !Files.isReadable(file)) {
            throw new IllegalArgumentException("File is missing or unreadable");
        }

        long length = Files.size(file);
        if (length <= 0) {
            throw new IllegalArgumentException("File must not be empty");
        }

        String filename = file.getFileName().toString();

        // Step 1: request an upload URL and file ID.
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("filename", filename);
        form.add("length", Long.toString(length));

        UploadUrlResponse ticket = slackApi.post()
                .uri("/files.getUploadURLExternal")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(form)
                .retrieve()
                .body(UploadUrlResponse.class);

        if (ticket == null || !ticket.ok()
                || ticket.uploadUrl() == null || ticket.uploadUrl().isBlank()
                || ticket.fileId() == null || ticket.fileId().isBlank()) {
            String error = ticket == null ? "empty_response" : ticket.error();
            throw new IllegalStateException("Could not get Slack upload URL: " + error);
        }

        // Step 2: send the file bytes to the returned URL.
        ResponseEntity<Void> uploadResponse = uploadClient.post()
                .uri(URI.create(ticket.uploadUrl()))
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(new FileSystemResource(file))
                .retrieve()
                .toBodilessEntity();

        if (!uploadResponse.getStatusCode().is2xxSuccessful()) {
            throw new IllegalStateException(
                    "Slack file byte upload failed: HTTP "
                            + uploadResponse.getStatusCode().value());
        }

        // Step 3: finalize the upload and share it in the channel.
        Map<String, Object> completionRequest = Map.of(
                "files", List.of(Map.of(
                        "id", ticket.fileId(),
                        "title", title)),
                "channel_id", channelId,
                "initial_comment", initialComment);

        CompleteUploadResponse completed = slackApi.post()
                .uri("/files.completeUploadExternal")
                .contentType(MediaType.APPLICATION_JSON)
                .body(completionRequest)
                .retrieve()
                .body(CompleteUploadResponse.class);

        if (completed == null || !completed.ok()
                || completed.files() == null || completed.files().isEmpty()) {
            String error = completed == null ? "empty_response" : completed.error();
            throw new IllegalStateException("Could not complete Slack upload: " + error);
        }

        return completed.files().get(0).id();
    }

    public record UploadUrlResponse(
            boolean ok,
            String error,
            @JsonProperty("upload_url") String uploadUrl,
            @JsonProperty("file_id") String fileId) {}

    public record CompleteUploadResponse(
            boolean ok,
            String error,
            List<UploadedFile> files) {}

    public record UploadedFile(String id, String title) {}
}
```

Đây là ví dụ tập trung vào thứ tự và kiểm tra kết quả. Dự án cần cấu hình Jackson và HTTP message converters phù hợp với phiên bản Spring đang dùng. `builder.clone()` tạo cấu hình client riêng; nếu phiên bản Spring hoặc cấu hình dự án không hỗ trợ cách này, khai báo hai bean `RestClient` riêng. Không dùng chung client có Authorization header Slack để gọi upload URL.

Trong ứng dụng sản xuất, nên bổ sung kiểm tra MIME type, giới hạn kích thước, allowlist loại file và kiểm tra domain upload URL do Slack trả về. Với file lớn, dùng cách truyền streaming phù hợp với HTTP client để tránh đọc toàn bộ file vào RAM. Nếu client trả exception với status không thành công, ghi nhận lỗi theo bước và không log upload URL hoặc byte file.

## 8. Kiểm tra kết quả từng bước

Hãy coi mỗi bước là một trạng thái riêng trong quy trình giao nhận:

| Bước | Dấu hiệu thành công | Dữ liệu cần lưu | Nếu thất bại |
|---|---|---|---|
| Xin URL | JSON `ok: true`, có `upload_url` và `file_id` | `file_id`, tên file, kích thước, thời điểm xin URL | Kiểm tra token, `files:write`, tham số và giới hạn workspace |
| Truyền byte | HTTP 2xx từ upload URL | `file_id`, HTTP status, số byte đã gửi nếu có | Dừng luồng; kiểm tra kết nối, body, content type và URL |
| Hoàn tất | JSON `ok: true`, `files[]` chứa file mong đợi | File ID, title, channel, kết quả chia sẻ | Kiểm tra quyền conversation, file ticket và phản hồi Slack |

Không gộp ba trạng thái thành một cờ `uploaded=true`. Một bản ghi giao nhận nội bộ có thể dùng các trạng thái như:

```text
PENDING
URL_ISSUED
BYTES_UPLOADED
COMPLETED_PRIVATE
SHARED
FAILED
UNKNOWN
```

`COMPLETED_PRIVATE` có nghĩa upload đã hoàn tất nhưng chưa chia sẻ vào channel; `SHARED` chỉ dùng khi bước hoàn tất xác nhận file được chia sẻ tới đích. `UNKNOWN` dùng khi timeout khiến ứng dụng không biết Slack đã xử lý bước hiện tại hay chưa.

Khi gọi API, Slack có thể trả HTTP 200 nhưng JSON chứa `ok: false`. Vì vậy, với hai phương thức Web API, phải kiểm tra cả response body và trường `ok`; với upload URL, kiểm tra HTTP status của request truyền byte. Đây là ba loại phản hồi khác nhau.

## 9. Xử lý lỗi theo từng giai đoạn

### Lỗi khi xin upload URL

Các lỗi có thể gặp gồm:

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `missing_scope` | Token thiếu `files:write` | Cấp scope cần thiết, cài đặt lại app và cập nhật token |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ hoặc đã bị thu hồi | Kiểm tra secret và workspace, không log token |
| `missing_argument` | Thiếu `filename` hoặc `length`, hoặc kích thước không hợp lệ | Kiểm tra file và tham số trước khi gọi API |
| `file_type_not_allowed` | Workspace không cho phép loại file | Kiểm tra chính sách upload và định dạng file |
| `file_upload_size_restricted` | File vượt giới hạn dung lượng | Giảm kích thước hoặc dùng cơ chế lưu trữ được tổ chức cho phép |
| `file_uploads_disabled` | Workspace đã tắt upload | Liên hệ quản trị viên workspace |
| `ratelimited` | Vượt giới hạn tốc độ | Tuân thủ header `Retry-After` |

Không retry lỗi thiếu scope, sai tham số hoặc loại file bị cấm khi chưa sửa nguyên nhân. Với HTTP 429, chờ theo `Retry-After` rồi thử lại có giới hạn.

### Lỗi khi truyền byte

Nếu upload endpoint trả non-2xx hoặc kết nối bị ngắt, không gọi `files.completeUploadExternal` như thể file đã được truyền đầy đủ. Kiểm tra file nguồn còn đọc được, kích thước có khớp với `length` đã khai báo và HTTP client có gửi body đầy đủ hay không. Nếu kết quả timeout không rõ ràng, đánh dấu `UNKNOWN` và xử lý theo quy trình đối soát thay vì gửi lặp vô hạn.

Không tự dùng lại một upload URL cũ sau khi đã có lỗi mà chưa biết ticket còn hợp lệ hay không. Nếu cần bắt đầu lại, tạo một upload ticket mới bằng `files.getUploadURLExternal` và quản lý riêng `file_id` mới.

### Lỗi khi hoàn tất

Một số lỗi thường gặp:

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `file_not_found` | File ID không khớp upload ticket hoặc upload không còn hợp lệ | Kiểm tra `file_id` và trạng thái bước truyền byte |
| `channel_not_found` | `channel_id` không hợp lệ hoặc sai workspace | Xác minh conversation ID và installation |
| `no_permission` | Bot không có quyền chia sẻ vào conversation | Kiểm tra membership và quyền của bot |
| `file_type_not_allowed` | Chính sách workspace từ chối loại file | Kiểm tra allowlist của workspace |
| `file_uploads_except_images_disabled` | Workspace chỉ cho phép upload ảnh | Chọn định dạng được phép hoặc làm việc với quản trị viên |
| `file_update_failed` | Slack không thể cập nhật trạng thái file | Ghi nhận lỗi và đối soát trạng thái file trước khi xử lý lại |
| `ratelimited` | Vượt giới hạn tốc độ | Tuân thủ `Retry-After` |

`files.completeUploadExternal` chỉ được gọi một lần. Nếu request timeout, không thể biết chắc chỉ từ timeout rằng Slack chưa hoàn tất. Lưu `file_id`, thời điểm, channel dự kiến và kết quả HTTP; kiểm tra trạng thái file qua API phù hợp hoặc chuyển cho quy trình vận hành đối soát. Không tự động gọi lại cùng thao tác chỉ vì client không nhận được response.

## 10. Retry, idempotency và đối soát

Một upload có ba request và có thể thất bại ở bất kỳ bước nào. Retry phải dựa trên trạng thái đã lưu:

- Nếu xin upload URL thất bại trước khi có `file_id`, có thể xin ticket mới sau khi xử lý lỗi tạm thời.
- Nếu đã có `file_id` nhưng truyền byte thất bại, xác định ticket còn sử dụng được hay không; nếu bắt đầu lại, tạo ticket mới và liên kết với cùng `event_id` nội bộ.
- Nếu byte đã được truyền thành công, chỉ chuyển sang bước hoàn tất sau khi xác nhận upload endpoint trả 2xx.
- Nếu hoàn tất trả `ok: true`, đánh dấu hoàn tất và không gọi lại.
- Nếu hoàn tất timeout, chuyển trạng thái `UNKNOWN` để đối soát trước khi thử lại hoặc tạo upload mới.

Không giả định Slack cung cấp một idempotency key chung cho toàn bộ chuỗi upload. Ứng dụng nên tạo `event_id` hoặc `upload_job_id` riêng để tránh hai worker xử lý cùng một file. Dùng transaction hoặc outbox để giữ trạng thái công việc; khóa theo `event_id` giúp ngăn một sự kiện tạo nhiều file trùng.

Nếu người dùng yêu cầu upload lại, hãy tạo một phiên bản hoặc upload job mới có quan hệ với bản ghi gốc. Đừng âm thầm ghi đè file đã chia sẻ. Lưu metadata đủ để đối chiếu, nhưng không lưu upload URL lâu dài hoặc đưa nó vào log.

## 11. Bảo vệ upload URL và dữ liệu file

Upload URL được Slack cấp để nhận nội dung của file tương ứng. Nó không phải URL Web API dùng để gọi `files.completeUploadExternal`. Chỉ gửi byte tới URL này và chỉ dùng file ID cho bước hoàn tất.

Các nguyên tắc an toàn:

- Không ghi upload URL vào log, exception, trace hoặc ticket.
- Không gắn bot token vào request gửi byte tới upload URL; token được dùng với các phương thức Web API đã xác thực.
- Không gửi URL cho client hoặc người dùng không cần thực hiện upload.
- Chỉ upload file từ thư mục và nguồn dữ liệu được ứng dụng cho phép.
- Quét hoặc làm sạch log và báo cáo trước khi chia sẻ; loại bỏ credential và dữ liệu cá nhân không cần thiết.
- Giới hạn quyền đọc file nguồn và quyền truy cập bot token.
- Chỉ chia sẻ file vào conversation đã được chính sách định tuyến cho phép.
- Không bật public sharing chỉ để khắc phục lỗi người nhận không truy cập được file.

Tên file cũng có thể chứa dữ liệu nhạy cảm. Tránh đưa tên khách hàng, email, mã tài khoản hoặc thông tin nội bộ không cần thiết vào filename. Dùng tên có ý nghĩa nhưng không tiết lộ dữ liệu ngoài phạm vi người xem.

## 12. Kiểm thử upload URL và kết quả từng bước

Unit test nên kiểm tra logic tạo request và chuyển trạng thái. Mock Web API response để xác nhận ứng dụng dừng đúng bước khi `ok=false`, upload URL rỗng hoặc thiếu file ID. Mock HTTP upload endpoint để kiểm tra content type, body và cách xử lý status.

Các trường hợp kiểm thử cần có:

1. File không tồn tại hoặc không đọc được: không gọi Slack.
2. File rỗng: từ chối trước khi xin upload URL.
3. `length` gửi lên bằng đúng kích thước byte thực tế.
4. `files.getUploadURLExternal` trả `ok=false`: không gửi byte.
5. Response bước 1 thiếu `upload_url` hoặc `file_id`: dừng và ghi lỗi cấu hình/phản hồi.
6. Upload URL trả HTTP 200: chuyển sang bước hoàn tất.
7. Upload URL trả non-2xx hoặc timeout: không đánh dấu file hoàn tất.
8. `files.completeUploadExternal` trả `ok=false`: không đánh dấu file đã chia sẻ.
9. Bỏ `channel_id`: file được đánh dấu riêng tư, không phải đã chia sẻ.
10. Chia sẻ vào thread dùng timestamp của message gốc và chỉ một channel.
11. HTTP 429 tuân thủ `Retry-After` ở các phương thức Web API.
12. Timeout ở bước hoàn tất chuyển sang `UNKNOWN` và kích hoạt đối soát.
13. Hai worker cùng xử lý một `event_id` không tạo hai upload job.
14. Log không chứa bot token, upload URL hoặc byte file.

Integration test nên dùng Slack workspace thử nghiệm và một channel sandbox. Thử ít nhất một file nhỏ hợp lệ, một file bị workspace từ chối và một trường hợp bot không có quyền chia sẻ vào channel. Kiểm tra cả response của ba bước và trạng thái file cuối cùng trong Slack. Không dùng file log sản xuất hoặc tài liệu chứa dữ liệu khách hàng để thử upload.

## 13. Ví dụ áp dụng cho hệ thống thông báo hỗ trợ

Khi một sự cố `INC-2026-0042` được xử lý, dịch vụ Spring tạo một báo cáo chẩn đoán đã loại bỏ token và thông tin khách hàng. Bộ điều phối xác định channel `#incident-updates` là nơi nhóm vận hành có quyền truy cập. File service đọc kích thước, lấy upload URL, truyền byte và hoàn tất upload vào channel.

Sau khi Slack xác nhận hoàn tất, ứng dụng lưu file ID, title, channel ID và `event_id` nội bộ. Một message ngắn trong channel nêu báo cáo đã sẵn sàng, thời điểm tạo và mã sự cố. Nếu báo cáo là cập nhật của một sự cố đang có, bước hoàn tất có thể nhận `thread_ts` của message gốc để chia sẻ file trong đúng thread.

Nếu bước truyền byte thất bại, hệ thống không gửi message nói rằng file đã được chia sẻ. Nếu bước hoàn tất thất bại vì bot không có quyền vào channel, hệ thống giữ file job ở trạng thái lỗi hoặc cần đối soát và yêu cầu cập nhật quyền. Không chuyển file sang channel công khai khác để né lỗi. Khi đã hoàn tất và chia sẻ thành công, hệ thống đánh dấu `SHARED` và không tạo một upload trùng cho cùng `event_id`.

## Tài liệu tham khảo

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: `files:write` scope](https://docs.slack.dev/reference/scopes/files.write/)
- [Slack: `files.upload` deprecation](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)

## Kết luận

External file upload của Slack gồm ba bước có kết quả riêng: lấy `upload_url` và `file_id`, POST byte file tới upload URL, rồi gọi `files.completeUploadExternal` để hoàn tất và chia sẻ. HTTP 200 ở bước truyền byte chưa có nghĩa file đã được chia sẻ; chỉ response hoàn tất thành công mới cho phép ứng dụng đánh dấu giao nhận hoàn tất. Hãy kiểm tra phản hồi từng bước, lưu trạng thái upload, tôn trọng quyền `files:write` và quyền conversation, bảo vệ upload URL, đồng thời đối soát timeout trước khi thử lại để tránh file trùng hoặc trạng thái sai.
