# Di chuyển khỏi `files.upload` đã ngừng hoạt động

Slack đã ngừng hỗ trợ method `files.upload` từ ngày 12/11/2025. Ứng dụng Java/Spring còn gọi method cũ cần chuyển sang quy trình tải file bên ngoài gồm ba bước: xin URL tải lên bằng `files.getUploadURLExternal`, gửi bytes tới URL đó, rồi hoàn tất và chia sẻ file bằng `files.completeUploadExternal`. Đây là luồng mới mà Slack dùng để tách việc cấp quyền tải lên, truyền dữ liệu file và công bố file trong workspace.

Trong ứng dụng thông báo, việc chuyển đổi cần giữ đúng thứ tự và trạng thái của từng bước. Có URL tải lên chưa có nghĩa file đã được chia sẻ; gửi bytes thành công cũng chưa hoàn tất cho tới khi gọi `files.completeUploadExternal`. Nếu bỏ qua bước cuối, file có thể không xuất hiện trong channel và dữ liệu tải lên chưa hoàn tất sẽ bị Slack dọn sau một khoảng thời gian.

```mermaid
flowchart TD
    A[File trong ung dung] --> B[files.getUploadURLExternal]
    B --> C[upload_url va file_id]
    C --> D[POST file bytes toi upload_url]
    D --> E{Upload thanh cong?}
    E -->|Khong| F[Phan loai loi upload]
    E -->|Co| G[files.completeUploadExternal]
    G --> H{Slack hoan tat?}
    H -->|Khong| I[Retry buoc complete neu phu hop]
    H -->|Co| J[File duoc cong bo theo tham so chia se]
```

## 1. Vì sao cần bỏ `files.upload`?

`files.upload` từng là method một bước để gửi nội dung file lên Slack, có thể kèm channel và comment. Slack đã kết thúc hỗ trợ method này vào ngày 12/11/2025. Những ứng dụng vẫn gọi endpoint cũ sẽ gặp lỗi và không thể dựa vào retry để khôi phục vì endpoint đã ngừng hoạt động.

Luồng thay thế tách thành ba thao tác độc lập:

| Bước | Method hoặc đích gọi | Trách nhiệm |
|---|---|---|
| 1 | `files.getUploadURLExternal` | Xin `upload_url` và `file_id` cho file có tên và kích thước đã biết |
| 2 | HTTP POST tới `upload_url` | Truyền nội dung file tới dịch vụ upload của Slack |
| 3 | `files.completeUploadExternal` | Hoàn tất file, cung cấp metadata và tùy chọn chia sẻ tới channel |

Hai method ở bước 1 và 3 là Slack Web API và cần token cùng scope phù hợp. URL ở bước 2 là URL upload do Slack trả về; ứng dụng gửi file tới URL này theo giao thức upload được chỉ định. Không gọi endpoint `files.upload` cũ ở bất kỳ bước nào.

Việc tách bước giúp Slack cấp trước một đích upload dành cho file cụ thể. Ứng dụng có thể truyền bytes qua HTTP upload service mà không phải gửi toàn bộ file trong request JSON của Web API. Sau đó, bước hoàn tất xác nhận file đã được upload và cho Slack biết file cần được công bố như thế nào.

## 2. Chuẩn bị scope và dữ liệu file

Bot hoặc user token cần scope `files:write` để thực hiện quy trình upload. Nếu ứng dụng chia sẻ file vào channel, token cũng phải có quyền truy cập channel đích; bot thường cần được mời vào channel riêng tư. Cần xác nhận Slack app đã được cài vào đúng workspace và token đang dùng thuộc workspace đó.

Trước khi xin URL upload, ứng dụng cần biết:

- Tên file sẽ hiển thị, ví dụ `payment-report-2026-12.csv`.
- Kích thước file tính bằng byte.
- Đường dẫn hoặc nguồn stream chứa nội dung file.
- Loại nội dung (MIME type) nếu cần đặt header upload phù hợp.
- Channel đích nếu muốn chia sẻ file ngay sau khi upload.
- Comment hoặc ngữ cảnh đi kèm file nếu cần.

Kích thước phải là số byte của nội dung thực tế, không phải số ký tự của tên file hoặc nội dung văn bản. Với file trên đĩa, dùng `Files.size(path)`. Với stream, cần biết trước độ dài hoặc ghi file tạm có kích thước xác định trước khi gọi API.

Ví dụ:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("reports", "payment-report.csv");
String filename = file.getFileName().toString();
long length = Files.size(file);
```

Không giả định mọi workspace đều có cùng giới hạn dung lượng. Kích thước tối đa, loại file được phép và chính sách lưu trữ có thể phụ thuộc cấu hình workspace, gói dịch vụ hoặc chính sách quản trị. Hãy kiểm tra giới hạn hiện hành của Slack và áp dụng giới hạn nội bộ thấp hơn nếu cần.

## 3. Bước 1: xin URL bằng `files.getUploadURLExternal`

Gọi `files.getUploadURLExternal` với `filename` và `length`. Slack trả về hai giá trị quan trọng:

- `upload_url`: URL tạm thời dùng để truyền bytes của file.
- `file_id`: ID đại diện cho file trong quy trình upload và dùng ở bước hoàn tất.

Request minh họa:

```json
{
  "filename": "payment-report.csv",
  "length": 18432
}
```

Response minh họa:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/example-temporary-url",
  "file_id": "F0123456789"
}
```

URL và ID trong ví dụ không phải giá trị sử dụng được. Ứng dụng phải dùng chính giá trị Slack trả về, không tự tạo URL hoặc file ID.

Ví dụ gọi bằng Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;

import java.nio.file.Files;
import java.nio.file.Path;

public class SlackUploadCoordinator {
    private final MethodsClient methods;

    public SlackUploadCoordinator(MethodsClient methods) {
        this.methods = methods;
    }

    public UploadTicket requestUpload(Path path) throws Exception {
        String filename = path.getFileName().toString();
        long length = Files.size(path);

        var response = methods.filesGetUploadURLExternal(request -> request
            .filename(filename)
            .length(length)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack không cấp URL upload: " + response.getError()
            );
        }

        return new UploadTicket(
            response.getUploadUrl(),
            response.getFileId(),
            filename,
            length
        );
    }

    public record UploadTicket(
        String uploadUrl,
        String fileId,
        String filename,
        long length
    ) {}
}
```

Đoạn code minh họa dùng Slack Java SDK; chữ ký builder và kiểu response cần được đối chiếu với phiên bản dependency đang khóa trong dự án. Chỉ coi bước này thành công khi response có `ok: true`, `upload_url` và `file_id` không rỗng.

`upload_url` là URL có khả năng cấp quyền upload trong thời gian ngắn. Không ghi URL đầy đủ vào log, exception, metric label hoặc ticket. Không lưu nó lâu hơn thời gian cần thiết. Nếu cần lưu trạng thái để worker tiếp tục sau khi restart, bảo vệ URL như một bí mật tạm thời và đặt thời hạn hết hiệu lực.

## 4. Bước 2: POST nội dung file tới `upload_url`

Sau khi có `upload_url`, ứng dụng gửi file content bằng HTTP POST tới đúng URL. Đây là request upload dữ liệu file, không phải request gọi method Web API thông thường. Theo mẫu upload multipart, phần file dùng field tên `file`:

```bash
curl -F file=@payment-report.csv "$UPLOAD_URL"
```

`UPLOAD_URL` trong ví dụ phải là URL Slack vừa cấp. Không thêm bot token vào header `Authorization` của request tới upload URL; token được dùng ở các method Web API để xin URL và hoàn tất file. URL upload tự mang thông tin cần thiết cho thao tác upload. Tránh in URL này ra terminal log hoặc hệ thống quan sát.

Ví dụ dùng Spring `RestClient` với multipart form:

```java
import java.nio.file.Path;

import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

public class SlackFileBytesUploader {
    private final RestClient uploadClient;

    public SlackFileBytesUploader(RestClient.Builder builder) {
        this.uploadClient = builder.build();
    }

    public void upload(Path path, String uploadUrl) {
        MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
        parts.add("file", new FileSystemResource(path));

        uploadClient.post()
            .uri(uploadUrl)
            .contentType(MediaType.MULTIPART_FORM_DATA)
            .body(parts)
            .retrieve()
            .toBodilessEntity();
    }
}
```

Spring cần có multipart message converter phù hợp; `RestClient.Builder` mặc định của Spring Boot thường đã cấu hình các converter cần thiết. Nếu ứng dụng tùy biến converter, hãy kiểm tra request thực tế có boundary và phần `file` đúng định dạng multipart. Với file lớn, ưu tiên truyền bằng `Resource` hoặc stream thay vì đọc toàn bộ file vào `byte[]` để tránh tăng áp lực bộ nhớ.

Chỉ chuyển sang bước hoàn tất khi upload endpoint trả về HTTP status thành công theo contract của Slack. Response upload có thể không phải JSON Slack Web API và không nhất thiết chứa trường `ok`; không dùng parser response `chat.postMessage` cho request này.

Nếu upload thất bại, ghi nhận trạng thái và loại lỗi. Không gọi `files.completeUploadExternal` cho file chưa được upload đầy đủ. Với timeout, kết quả có thể chưa xác định; kiểm tra response hoặc trạng thái theo khả năng của quy trình trước khi gửi lại bytes. Không tạo một file message mới trong channel chỉ để che lỗi upload.

## 5. Bước 3: hoàn tất bằng `files.completeUploadExternal`

Sau khi upload bytes thành công, gọi `files.completeUploadExternal`. Request phải cung cấp `file_id` đã nhận ở bước 1. Có thể cung cấp `title` để đặt tiêu đề hiển thị, `channel_id` để chia sẻ file vào channel và `initial_comment` để thêm nội dung đi kèm.

Payload JSON minh họa:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Báo cáo thanh toán tháng 12"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo đối soát đã sẵn sàng để nhóm trực kiểm tra."
}
```

`files` là danh sách file đã được upload. Với một file, danh sách có một phần tử; khi upload nhiều file, mỗi phần tử phải tham chiếu tới `file_id` tương ứng và các file đó phải được upload thành công trước khi hoàn tất. Không dùng tên file thay cho `id`.

Ví dụ với Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.files.FilesCompleteUploadExternalRequest;

import java.util.List;

public class SlackFileCompletion {
    private final MethodsClient methods;

    public SlackFileCompletion(MethodsClient methods) {
        this.methods = methods;
    }

    public void complete(
        String fileId,
        String title,
        String channelId,
        String initialComment
    ) throws Exception {
        var file = FilesCompleteUploadExternalRequest.FileSummary.builder()
            .id(fileId)
            .title(title)
            .build();

        var response = methods.filesCompleteUploadExternal(request -> request
            .files(List.of(file))
            .channelId(channelId)
            .initialComment(initialComment)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack không hoàn tất file: " + response.getError()
            );
        }
    }
}
```

Kiểu `FileSummary` và cách tạo request có thể khác giữa các phiên bản Slack Java SDK. Đối chiếu generated request model trong dependency của dự án; các trường API cốt lõi vẫn là `files`, `channel_id` và `initial_comment`. Chỉ đánh dấu hoàn tất khi response có `ok: true`.

Nếu không truyền `channel_id`, không được giả định file sẽ tự động xuất hiện trong channel thông báo. Hãy xác định rõ mục tiêu chia sẻ và truyền tham số theo contract API. Để chia sẻ trong channel riêng tư, bot phải có quyền truy cập channel. Nếu muốn gắn file vào thread, kiểm tra phiên bản method và SDK có hỗ trợ tham số thread tương ứng trước khi sử dụng; không tự thêm field chưa được API chấp nhận.

## 6. Khác biệt giữa upload bytes và chia sẻ file

Ba bước đại diện cho ba trạng thái khác nhau:

| Trạng thái | Điều đã xảy ra | File đã được chia sẻ vào channel? |
|---|---|---|
| URL được cấp | Slack đã tạo ticket upload và `file_id` | Chưa |
| Bytes đã upload | Nội dung file đã được truyền tới upload service | Chưa hoàn tất chia sẻ |
| Complete thành công | Slack hoàn tất file theo metadata và tham số chia sẻ | Có, nếu request chỉ định channel hợp lệ |

Đây là khác biệt quan trọng khi thiết kế retry. Nếu bước 1 thành công nhưng bước 2 thất bại, cần tiếp tục hoặc cấp ticket upload mới theo trạng thái thực tế. Nếu bước 2 thành công nhưng bước 3 thất bại, không cần mặc định upload lại file; có thể thử lại bước complete với cùng `file_id` nếu upload ticket vẫn còn hiệu lực và Slack chấp nhận. Nếu ticket đã hết hạn hoặc file upload chưa hoàn chỉnh, khởi động lại quy trình từ bước xin URL.

Khi `files.completeUploadExternal` thành công, response có thể chứa thông tin file đã hoàn tất. Lưu file ID và metadata cần thiết để tham chiếu về sau. Nếu ứng dụng cần URL tải xuống hoặc permalink của file, dùng trường mà Slack trả về hoặc method phù hợp; không suy ra URL công khai từ file ID.

## 7. Migration từ `files.upload` sang ba bước mới

Không nên thay endpoint cũ bằng một lệnh gọi `files.getUploadURLExternal` đơn lẻ. Cần chuyển toàn bộ luồng và mô hình trạng thái.

| Cách cũ | Cách mới |
|---|---|
| `files.upload` nhận file và tham số chia sẻ trong một request | `files.getUploadURLExternal` cấp URL và file ID |
| Body upload gắn với request Web API cũ | POST file bytes tới `upload_url` |
| Method cũ hoàn tất và chia sẻ file | `files.completeUploadExternal` hoàn tất và chia sẻ |
| Một kết quả request | Ba kết quả cần theo dõi riêng |
| Retry toàn bộ request cũ | Retry theo bước và trạng thái đã lưu |

Checklist chuyển đổi:

1. Tìm mọi chỗ gọi `files.upload` trong code, job, script và thư viện nội bộ.
2. Nâng Slack SDK lên phiên bản có hỗ trợ hai method external upload, hoặc gọi Web API bằng HTTP client nếu SDK chưa có wrapper phù hợp.
3. Xác nhận app có scope `files:write` và quyền truy cập channel đích.
4. Tách logic xin URL, upload bytes và complete thành các bước có kết quả riêng.
5. Chuyển kích thước file sang byte và kiểm tra file tồn tại/đọc được trước khi xin URL.
6. Không gửi bot token tới upload URL; bảo vệ URL tạm thời như một bí mật.
7. Chỉ công bố trạng thái thành công sau khi `files.completeUploadExternal` trả `ok: true`.
8. Bổ sung xử lý retry theo từng bước và chống tạo file/message trùng.
9. Kiểm thử với file nhỏ, file lớn, file có tên Unicode, channel công khai và channel riêng tư.
10. Gỡ mã gọi `files.upload` sau khi đã chuyển tất cả caller và xác minh không còn đường gọi cũ.

Đừng duy trì fallback âm thầm sang `files.upload` khi luồng mới lỗi. Endpoint cũ đã ngừng hoạt động; fallback chỉ làm khó chẩn đoán và kéo dài đường code không còn dùng được.

## 8. Tổ chức service trong ứng dụng Java/Spring

Nên chia trách nhiệm thành các thành phần nhỏ:

- `SlackUploadUrlClient`: gọi `files.getUploadURLExternal` và nhận `upload_url`, `file_id`.
- `SlackFileBytesUploader`: gửi file tới upload URL bằng HTTP client.
- `SlackUploadCompletionClient`: gọi `files.completeUploadExternal` để hoàn tất và chia sẻ.
- `SlackFileUploadService`: điều phối ba bước và lưu trạng thái.
- `FilePolicyValidator`: kiểm tra loại file, kích thước, tên và quyền chia sẻ trước khi upload.

Interface nội bộ có thể tách biệt khỏi Slack SDK:

```java
public interface SlackFileUploadService {
    UploadedFile uploadAndShare(
        java.nio.file.Path path,
        String channelId,
        String title,
        String initialComment
    );
}

public record UploadedFile(
    String fileId,
    String filename,
    String channelId,
    String title
) {}
```

Service điều phối không nên giữ transaction cơ sở dữ liệu mở trong lúc upload một file lớn. Hãy ghi trạng thái công việc, commit, thực hiện HTTP request, rồi cập nhật kết quả theo từng bước. Nếu tiến trình dừng giữa chừng, worker có thể đọc trạng thái để biết đã xin URL hay upload bytes chưa.

## 9. Quản lý trạng thái và khả năng phục hồi

Một bảng trạng thái upload có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `upload_job_id` | ID công việc nội bộ |
| `event_id` | Sự kiện nghiệp vụ liên quan |
| `workspace_key` | Workspace Slack đích |
| `filename` | Tên file đã kiểm tra |
| `file_size_bytes` | Kích thước nội dung theo byte |
| `file_id` | ID do Slack cấp |
| `upload_url_secret_ref` | Tham chiếu lưu URL tạm thời nếu cần tiếp tục |
| `status` | Trạng thái hiện tại của ba bước |
| `attempt_count` | Số lần thử theo từng bước |
| `channel_id` | Channel đích nếu chia sẻ |
| `completed_at` | Thời điểm Slack hoàn tất |
| `last_error_code` | Mã lỗi gần nhất |

Có thể dùng các trạng thái như `PENDING`, `URL_ISSUED`, `BYTES_UPLOADED`, `COMPLETED`, `RETRY_WAIT`, `FAILED` và `UNKNOWN`. Mỗi trạng thái cần quy định rõ bước kế tiếp. Không lưu `upload_url` trong cột log thông thường; nếu bắt buộc lưu để worker tiếp tục, mã hóa hoặc dùng kho secret tạm thời, giới hạn quyền đọc và đặt TTL ngắn.

Ví dụ luồng phục hồi:

| Trạng thái trước khi dừng | Khi worker chạy lại |
|---|---|
| `PENDING` | Xin URL mới |
| `URL_ISSUED` | Nếu URL còn hiệu lực và file nguồn còn nguyên, thử upload; nếu hết hạn, xin URL mới |
| `BYTES_UPLOADED` | Thử `files.completeUploadExternal` với `file_id` đã lưu |
| `COMPLETED` | Không upload lại; trả kết quả đã hoàn tất |
| `UNKNOWN` | Đối soát response hoặc kiểm tra trạng thái trước khi tạo upload mới |

Để tránh file trùng, mỗi `event_id` hoặc `upload_job_id` nên có khóa duy nhất trong hệ thống nội bộ. Khóa này chống worker tạo nhiều job cho cùng sự kiện; Slack không tự biến quy trình upload thành thao tác idempotent theo khóa nội bộ đó.

## 10. Xử lý lỗi ở từng bước

Không gộp mọi lỗi thành “upload Slack thất bại”. Mỗi bước có kiểu lỗi và cách phục hồi khác nhau.

| Bước | Lỗi có thể gặp | Cách xử lý |
|---|---|---|
| Xin URL | `missing_scope`, `invalid_auth`, tham số sai, rate limit | Sửa quyền hoặc dữ liệu; với 429 tôn trọng `Retry-After` |
| Upload bytes | Timeout, kết nối đóng, URL hết hạn, file không đọc được | Kiểm tra file và trạng thái upload; xin URL mới nếu ticket hết hạn |
| Complete | `file_id` không hợp lệ, upload chưa xong, bot không có quyền channel | Kiểm tra bước upload, file ID và membership; retry riêng complete khi phù hợp |
| Toàn luồng | Tiến trình dừng, worker nhận lại job, response bị mất | Đọc trạng thái đã lưu và tiếp tục từ bước cuối được xác nhận |

Các mã lỗi cụ thể tùy response Slack. Với method Web API, kiểm tra cả HTTP status lẫn trường `ok`; HTTP 200 không đảm bảo `ok: true`. Với upload URL, kiểm tra HTTP status của dịch vụ upload và không cố parse body thành response JSON Web API nếu contract không yêu cầu.

Với HTTP 429, đọc header `Retry-After` và trì hoãn theo số giây Slack yêu cầu. Với HTTP 5xx hoặc lỗi mạng tạm thời, dùng exponential backoff kèm jitter và giới hạn số lần thử. Không retry vô hạn lỗi xác thực, thiếu scope, file không hợp lệ hoặc channel không truy cập được.

## 11. Bảo vệ URL upload và nội dung file

`upload_url` là URL tạm thời có khả năng cho phép tải dữ liệu lên file cụ thể. Cần xử lý nó như thông tin nhạy cảm trong suốt vòng đời ngắn của upload job.

- Không log URL đầy đủ hoặc đưa URL vào metric label.
- Không gửi bot token trong request tới upload URL.
- Chỉ gửi bytes của file đã được kiểm tra tới URL Slack trả về.
- Giới hạn quyền truy cập file nguồn và xóa file tạm theo chính sách lưu trữ.
- Kiểm tra tên file, phần mở rộng, MIME type và kích thước; không tin hoàn toàn metadata do client cung cấp.
- Quét file nếu hệ thống nhận nội dung từ người dùng hoặc nguồn bên ngoài.
- Không chia sẻ file vào channel nếu người nhận không được phép xem dữ liệu đó.
- Không đưa token, webhook URL hoặc nội dung bí mật vào `initial_comment`.

Đối với file chứa dữ liệu khách hàng, báo cáo tài chính hoặc log nhạy cảm, kiểm tra quyền truy cập channel trước khi chia sẻ. Channel công khai trong workspace có thể có nhiều người xem hơn nhóm trực; không dùng nó làm đích mặc định cho mọi file.

## 12. Upload nhiều file trong một lần hoàn tất

External upload flow hỗ trợ hoàn tất một hoặc nhiều file bằng cách đưa các file đã upload vào mảng `files` của `files.completeUploadExternal`. Với mỗi file, ứng dụng cần xin URL riêng, upload bytes tới URL tương ứng và giữ lại `file_id` cùng title.

Luồng tổng quát:

1. Với từng file, gọi `files.getUploadURLExternal` bằng tên và kích thước byte.
2. Upload nội dung file tới URL được cấp.
3. Chỉ sau khi các upload cần thiết thành công, tạo danh sách file gồm ID và title.
4. Gọi `files.completeUploadExternal` một lần với danh sách đó và tham số chia sẻ phù hợp.
5. Kiểm tra response và lưu metadata của từng file.

Không đưa file ID vào danh sách hoàn tất nếu bytes chưa được upload thành công. Nếu một trong nhiều file thất bại, quyết định rõ có hoàn tất những file thành công hay hủy/restart toàn bộ nhóm. Không giả định thao tác nhiều file là transaction nguyên tử với mọi upload URL; trạng thái của từng file cần được theo dõi riêng.

Với file lớn, upload song song chỉ nên thực hiện trong giới hạn concurrency đã cấu hình. Quá nhiều request upload đồng thời có thể gây áp lực mạng, bộ nhớ hoặc giới hạn dịch vụ. Giữ liên kết giữa `file_id`, filename và job ID để tránh hoàn tất nhầm file.

## 13. Chia sẻ file vào channel và thêm comment

`files.completeUploadExternal` có thể nhận `channel_id` và `initial_comment` để chia sẻ file cùng nội dung giải thích. Comment nên cho người nhận biết file nói về gì, kỳ báo cáo nào và cần thực hiện hành động nào.

Ví dụ:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Báo cáo đối soát thanh toán"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo ngày 13/12 đã sẵn sàng. Nhóm payments vui lòng kiểm tra các giao dịch cần đối soát."
}
```

Không gửi một comment chung chung như “File đây” nếu channel có nhiều loại báo cáo. Comment nên chứa mã kỳ báo cáo hoặc mã đối tượng không nhạy cảm để người nhận tra cứu. Nếu cần gửi file vào thread, kiểm tra tham số thread được hỗ trợ bởi method/SDK hiện tại và xác nhận channel cùng timestamp thuộc cùng conversation.

File đã hoàn tất nhưng không chia sẻ tới channel có thể có quyền hiển thị khác với file đã được chia sẻ. Hãy xác định rõ mục tiêu: upload để lưu trong Slack, hay upload và gửi tới channel. Đừng đánh dấu “đã thông báo” chỉ vì file đã được upload bytes.

## 14. Kiểm thử migration

Không nên kiểm thử migration bằng cách gọi endpoint cũ để xem có còn hoạt động hay không. Hãy kiểm tra rằng code mới gọi đúng ba bước và không còn tham chiếu runtime tới `files.upload`.

Các test quan trọng:

**Unit test cho bước xin URL:** xác nhận filename và file length theo byte được truyền chính xác; response `ok: false` không tạo upload job đã sẵn sàng.

**HTTP test cho bước upload:** dùng server giả hoặc mock HTTP client để xác nhận POST multipart có field `file`, bytes đúng, không có header bot token và lỗi HTTP được chuyển thành trạng thái upload thất bại.

**Unit test cho bước complete:** xác nhận request chứa đúng `file_id`, title, channel ID và initial comment; chỉ đánh dấu hoàn tất khi `ok: true`.

**Test phục hồi:** mô phỏng ứng dụng dừng sau khi nhận URL, sau khi upload bytes và sau khi Slack complete nhưng response bị mất. Xác nhận worker tiếp tục từ trạng thái phù hợp và không tạo file trùng không cần thiết.

**Test quyền:** mô phỏng thiếu `files:write`, token không hợp lệ, bot không tham gia channel và channel ID sai.

**Integration test:** dùng workspace thử nghiệm, file không nhạy cảm và channel riêng. Xác nhận file xuất hiện, title/comment đúng và thành viên được phép mở file.

| Kịch bản | Kết quả mong đợi |
|---|---|
| File nhỏ, ba bước thành công | File được hoàn tất và chia sẻ đúng channel |
| File có tên Unicode | Tên file được giữ nguyên theo API và client hỗ trợ |
| Kích thước truyền sai | Slack từ chối hoặc upload lỗi; job được phân loại rõ |
| Upload bytes thất bại | Không gọi complete cho file chưa upload |
| Complete thất bại tạm thời | Retry riêng bước complete nếu upload ticket còn hiệu lực |
| Bot không có quyền vào channel | Không đánh dấu chia sẻ thành công |
| HTTP 429 | Tôn trọng `Retry-After` |
| Tiến trình restart giữa các bước | Worker phục hồi từ trạng thái đã lưu |
| Một file trong batch thất bại | Không đưa file lỗi vào danh sách complete |

## 15. Ví dụ tổng hợp: gửi báo cáo từ ứng dụng Spring

Giả sử một job đối soát tạo file `payment-report-2026-12.csv` và cần chia sẻ tới channel `payments-on-call`. Job kiểm tra file tồn tại, xác minh kích thước, kiểm tra chính sách nội dung và ghi một upload job với trạng thái `PENDING`.

Worker gọi `files.getUploadURLExternal` bằng bot token có scope `files:write`, nhận `upload_url` và `file_id`, rồi lưu trạng thái `URL_ISSUED` cùng tham chiếu bí mật tạm thời. Worker POST multipart file bytes tới URL, không gửi Authorization header, xác nhận HTTP upload thành công và cập nhật trạng thái `BYTES_UPLOADED`.

Tiếp theo, worker gọi `files.completeUploadExternal` với file ID, title “Báo cáo đối soát tháng 12”, channel ID đã được allowlist và comment giải thích nội dung. Khi Slack trả `ok: true`, job chuyển sang `COMPLETED` và lưu file ID cùng metadata cần thiết. Nếu bước complete timeout, worker tra trạng thái job và thử lại bước hoàn tất theo khả năng của ticket; không gọi lại `files.getUploadURLExternal` hoặc upload lại file một cách mù quáng.

Nếu channel không cho bot truy cập, Slack có thể từ chối bước hoàn tất chia sẻ. Nhóm vận hành cần xác minh channel ID và membership, sau đó phát lại bước complete nếu file ID vẫn còn hiệu lực. Nếu upload URL hết hạn trước khi bytes được gửi, xin URL mới và thực hiện upload theo trạng thái đã xác nhận. Nếu file không còn hợp lệ hoặc đã hết hạn, tạo upload job mới theo quy trình kiểm soát.

Migration thành công khi mọi caller đã dùng external upload flow, file chỉ được đánh dấu hoàn tất sau `files.completeUploadExternal`, retry được tách theo từng bước và không còn code phụ thuộc `files.upload`. Điều này giúp hệ thống Java/Spring tiếp tục gửi file tới Slack sau khi method cũ ngừng hoạt động, đồng thời kiểm soát tốt hơn quyền chia sẻ, lỗi mạng và việc phục hồi job.
