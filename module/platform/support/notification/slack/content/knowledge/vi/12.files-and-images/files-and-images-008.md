# Quản lý kích thước, stream, file tạm và lỗi giữa các bước upload

## 1. Vì sao upload file cần một quy trình riêng?

Một cảnh báo đôi khi cần kèm báo cáo, ảnh chụp màn hình, log đã lọc hoặc file kết quả để người nhận điều tra. Gửi một message văn bản qua Slack Web API hoặc Incoming Webhooks không đồng nghĩa với việc file đã được upload. File có luồng xác thực, truyền dữ liệu và hoàn tất riêng; nếu một bước thất bại, ứng dụng phải biết file đang ở trạng thái nào để tiếp tục hoặc dọn dẹp an toàn.

Với ứng dụng Java/Spring, những lỗi thường gặp gồm đọc toàn bộ file vào RAM, không biết chính xác số byte trước khi xin upload URL, giữ file tạm quá lâu, retry làm upload trùng hoặc đánh dấu thành công dù file chưa được chia sẻ vào channel. Các vấn đề này càng dễ xảy ra khi file lớn, request đến đồng thời hoặc worker chạy trên nhiều instance.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng gửi thông báo bằng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit. Upload file cần Slack Files API. Quy trình hiện đại dùng `files.getUploadURLExternal`, truyền bytes tới upload URL được cấp, rồi gọi `files.completeUploadExternal` để hoàn tất và tùy chọn chia sẻ file vào channel hoặc thread. Cần quản lý kích thước, stream, file tạm và trạng thái từng bước một cách tường minh.

## 2. Luồng upload file qua Slack Files API

Upload theo external upload flow gồm ba chặng:

1. **Xin URL và file ID:** gọi `files.getUploadURLExternal` với tên file và độ dài chính xác tính bằng byte. Slack trả về `upload_url` và `file_id`.
2. **Truyền nội dung file:** gửi bytes của file bằng HTTP POST tới `upload_url`. Đây là endpoint upload riêng do Slack trả về; request chứa nội dung file, thường dùng `Content-Type: application/octet-stream`.
3. **Hoàn tất upload:** gọi `files.completeUploadExternal` với `file_id` và thông tin hoàn tất. Nếu muốn chia sẻ file, cung cấp `channel_id`; có thể thêm `initial_comment` và `thread_ts` để đăng file cùng lời nhắn hoặc trong thread.

```mermaid
sequenceDiagram
    participant App as Spring application
    participant API as Slack Web API
    participant Store as Slack upload endpoint
    participant Channel as Slack conversation
    App->>App: Validate and stage file
    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Store: POST file bytes
    Store-->>App: Upload accepted
    App->>API: files.completeUploadExternal(file_id, channel_id, ...)
    API-->>App: Completed file metadata
    API->>Channel: Share file (if channel_id supplied)
```

Việc truyền bytes thành công chưa có nghĩa file đã được chia sẻ. Bước `files.completeUploadExternal` hoàn tất quy trình; khi có `channel_id`, Slack chia sẻ file vào cuộc hội thoại đích theo quyền của app. Vì vậy, ứng dụng chỉ đánh dấu delivery thành công sau khi bước hoàn tất trả kết quả hợp lệ.

Incoming Webhooks chỉ đăng message vào channel đã liên kết; webhook URL không thay thế Slack Files API và không thực hiện quy trình upload file. Nếu message cần đính kèm file, dùng Files API rồi có thể gửi message riêng hoặc kèm `initial_comment` trong bước hoàn tất.

## 3. Xác định kích thước file và giới hạn upload

`files.getUploadURLExternal` yêu cầu `length`, là kích thước nội dung tính bằng byte. Không truyền số ký tự, số dòng hoặc kích thước ước lượng. Với file được tạo trên đĩa, có thể lấy kích thước bằng `Files.size(path)`. Với stream đầu vào chưa biết độ dài, cần đếm số byte thực tế trước khi xin upload URL.

Slack áp dụng giới hạn file và dung lượng lưu trữ tùy loại workspace, gói dịch vụ và chính sách quản trị. Không nên mã hóa một con số giới hạn cố định vào logic mà không kiểm tra tài liệu và giới hạn hiện hành của workspace. Ứng dụng nên có `maxUploadBytes` riêng, thấp hơn hoặc bằng giới hạn được phép, để kiểm soát tài nguyên trước khi bắt đầu truyền file.

Một số nguyên tắc:

- Kiểm tra kích thước metadata trước khi đọc để từ chối sớm file chắc chắn quá lớn.
- Không tin hoàn toàn `Content-Length` hoặc kích thước do client khai báo; vẫn đếm số byte thực tế khi stream.
- Kiểm tra tổng kích thước khi xử lý nhiều file, không chỉ giới hạn từng file riêng lẻ.
- Dành dung lượng đĩa cho file tạm, đồng thời giới hạn số upload đồng thời.
- Từ chối file rỗng nếu nghiệp vụ không cho phép; nếu Slack hoặc loại file yêu cầu kích thước tối thiểu, xác thực theo hợp đồng API.
- Lưu kích thước theo kiểu số nguyên đủ lớn, không ép về `int` nếu hệ thống cho phép file lớn.

Ví dụ cấu hình:

```yaml
slack:
  files:
    max-upload-bytes: 52428800
    staging-directory: ${SLACK_UPLOAD_TEMP_DIR}
    buffer-size-bytes: 65536
    max-concurrent-uploads: 4
```

Các giá trị trên là ví dụ cấu hình ứng dụng: giới hạn 50 MiB, buffer 64 KiB và tối đa bốn upload đồng thời. Hãy điều chỉnh theo giới hạn Slack thực tế, dung lượng đĩa và tải của hệ thống. Không đưa token hoặc upload URL vào file cấu hình được commit.

## 4. Vì sao cần stream thay vì đọc toàn bộ file vào RAM?

Đoạn mã sau có vẻ đơn giản nhưng không phù hợp với file lớn:

```java
byte[] content = Files.readAllBytes(path);
```

`readAllBytes` nạp toàn bộ nội dung file vào heap. Nếu có nhiều upload đồng thời, bộ nhớ cần thiết tăng gần bằng tổng kích thước các file, chưa tính các bản sao do HTTP client, serializer hoặc framework tạo ra. Điều này có thể gây áp lực GC hoặc `OutOfMemoryError`.

Stream chia file thành các phần nhỏ và xử lý tuần tự. Bộ nhớ dùng cho truyền file khi đó chủ yếu phụ thuộc vào buffer và số upload đồng thời, thay vì kích thước toàn bộ file. Ví dụ với buffer 64 KiB và bốn luồng xử lý, phần buffer ứng dụng chỉ khoảng 256 KiB, chưa tính bộ nhớ nội bộ của framework và HTTP client.

Java `InputStream`, `OutputStream`, `Files.newInputStream`, `Files.newOutputStream` và HTTP body publisher dạng file đều hỗ trợ xử lý theo luồng. Trong Spring, có thể dùng `DataBuffer`/`DataBufferUtils` để truyền dữ liệu dạng reactive. Chọn một cách nhất quán, giới hạn concurrency và bảo đảm đóng stream khi thành công, lỗi hoặc hủy request.

## 5. File tạm để biết độ dài và có thể retry

Một stream đến từ HTTP request có thể không hỗ trợ đọc lại. Trong khi đó, Slack yêu cầu độ dài trước khi cấp upload URL, và retry thường cần phát lại cùng nội dung. Một cách thực tế là ghi stream đầu vào vào file tạm trước:

1. Tạo file tạm trong thư mục staging riêng của ứng dụng.
2. Đọc input theo từng buffer nhỏ.
3. Đếm số byte thực tế, đồng thời dừng ngay khi vượt giới hạn.
4. Tùy nhu cầu, tính SHA-256 trong cùng lượt đọc để nhận diện nội dung.
5. Đóng file và lấy kích thước chính xác từ hệ thống file.
6. Upload file tạm bằng stream có thể đọc lại nếu cần retry.

Ví dụ hàm staging có giới hạn kích thước:

```java
public record StagedFile(Path path, long length, String sha256) {}

public StagedFile stage(
        InputStream input,
        Path tempDirectory,
        long maxBytes) throws IOException, NoSuchAlgorithmException {

    Path tempFile = Files.createTempFile(tempDirectory, "slack-upload-", ".bin");
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    long total = 0;
    boolean complete = false;

    try {
        try (OutputStream output = Files.newOutputStream(
                tempFile, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) {
                if (total > maxBytes - read) {
                    throw new FileTooLargeException(maxBytes);
                }
                total += read;
                digest.update(buffer, 0, read);
                output.write(buffer, 0, read);
            }
        }
        complete = true;
    } finally {
        if (!complete) {
            Files.deleteIfExists(tempFile);
        }
    }

    return new StagedFile(
        tempFile,
        total,
        HexFormat.of().formatHex(digest.digest())
    );
}
```

Đây là ví dụ minh họa; `FileTooLargeException` là exception của ứng dụng. Caller cần quản lý quyền sở hữu file tạm và xóa nó sau khi upload hoàn tất hoặc khi job bị hủy. Nếu hàm staging không sở hữu `InputStream`, caller phải đóng stream đầu vào trong `try-with-resources` ở lớp gọi.

Việc dùng phép so sánh `total > maxBytes - read` giúp tránh tràn số khi cộng kích thước. Không lấy tên file do client gửi làm đường dẫn lưu trực tiếp; tên file tạm được hệ thống sinh ngẫu nhiên.

## 6. Bảo vệ thư mục staging và vòng đời file tạm

File tạm có thể chứa báo cáo nội bộ, dữ liệu khách hàng hoặc log nhạy cảm. Hãy coi thư mục staging là vùng dữ liệu cần bảo vệ:

- Đặt thư mục staging ngoài web root và không phục vụ file tạm trực tiếp qua HTTP.
- Chỉ tài khoản chạy ứng dụng có quyền đọc/ghi cần thiết; dùng ACL hoặc quyền hệ thống tương ứng với môi trường triển khai.
- Tạo tên file ngẫu nhiên, không ghép đường dẫn từ tên do người dùng cung cấp.
- Kiểm tra dung lượng đĩa còn lại và giới hạn tổng dung lượng staging.
- Đóng file handle trước khi upload hoặc xóa; điều này đặc biệt quan trọng trên Windows.
- Xóa file khi job kết thúc, thất bại vĩnh viễn hoặc bị hủy.
- Có tác vụ dọn file quá hạn để xử lý trường hợp process bị kill trước khi chạy `finally`.
- Không ghi nội dung file, upload URL hoặc token vào log.

Không nên xóa file tạm ngay khi worker mới bắt đầu upload nếu HTTP client còn đang đọc nó. File chỉ được xóa sau khi request upload đã kết thúc và bước hoàn tất đã được xử lý theo chính sách. Với worker bất đồng bộ, lưu metadata job và bảo đảm file tạm tồn tại cho tới khi worker thực sự hoàn thành.

Nếu job có thể chạy trên nhiều máy hoặc được đưa vào queue dùng chung, đường dẫn file cục bộ có thể không tồn tại ở worker khác. Khi đó, lưu file trong object storage hoặc shared volume có quyền truy cập phù hợp; queue chỉ truyền tham chiếu tới object, kích thước, checksum và metadata cần thiết.

## 7. Xin upload URL và truyền file theo luồng

Sau khi staging hoàn tất, ứng dụng đã có tên file an toàn và kích thước chính xác. Gọi Slack Web API bằng bot token có scope `files:write` để xin upload URL. Không dùng Incoming Webhook cho bước này.

Ví dụ logic gọi Slack SDK:

```java
FilesGetUploadURLExternalResponse allocation = methods
    .filesGetUploadURLExternal(request -> request
        .filename(safeFileName)
        .length(stagedFile.length())
    );

if (!allocation.isOk()) {
    throw new SlackUploadException(allocation.getError());
}

String uploadUrl = allocation.getUploadUrl();
String fileId = allocation.getFileId();
```

Tên response và builder cần khớp phiên bản Slack SDK đang dùng. `uploadUrl` là URL upload được Slack cấp; `fileId` là định danh để hoàn tất bước sau. Coi upload URL như credential tạm thời: không ghi nó vào log, trace hoặc exception công khai.

Sau đó truyền file bytes tới upload URL. Với Java `HttpClient`, `BodyPublishers.ofFile(path)` đọc nội dung từ file khi gửi thay vì nạp toàn bộ file vào một `byte[]`:

```java
HttpRequest uploadRequest = HttpRequest.newBuilder(URI.create(uploadUrl))
    .header("Content-Type", "application/octet-stream")
    .POST(HttpRequest.BodyPublishers.ofFile(stagedFile.path()))
    .build();

HttpResponse<String> uploadResponse = httpClient.send(
    uploadRequest,
    HttpResponse.BodyHandlers.ofString()
);

if (uploadResponse.statusCode() < 200 || uploadResponse.statusCode() >= 300) {
    throw new SlackBinaryUploadException(uploadResponse.statusCode());
}
```

Request gửi tới upload URL không phải request Web API thông thường. Không thêm bot token vào header `Authorization` của upload request trừ khi hợp đồng endpoint cụ thể yêu cầu; upload URL đã được Slack cấp để nhận bytes. Đặc biệt, không chuyển bot token sang một host khác chỉ vì URL xuất hiện trong response API.

Trong production, đặt timeout phù hợp với kích thước file và tốc độ mạng, giới hạn số upload đồng thời, và tránh đưa URL đầy đủ vào thông báo lỗi. Với file rất lớn hoặc client reactive, có thể dùng Spring `WebClient` cùng `DataBufferUtils.read(path, ...)` để phát các buffer tuần tự; cần xử lý giải phóng buffer đúng cách khi request bị hủy.

## 8. Hoàn tất upload và chia sẻ vào channel hoặc thread

Sau khi endpoint upload nhận bytes thành công, gọi `files.completeUploadExternal` với `file_id`. Ví dụ payload khái niệm:

```json
{
  "files": [
    {
      "id": "F012ABCDEF",
      "title": "Báo cáo xử lý tác vụ EXP-8241"
    }
  ],
  "channel_id": "C012ABCDEF",
  "initial_comment": "Báo cáo kết quả tác vụ đã sẵn sàng.",
  "thread_ts": "1734081300.000200"
}
```

`file_id`, channel ID và timestamp trên chỉ là ví dụ. `channel_id` chọn nơi chia sẻ; nếu muốn file xuất hiện trong thread, cung cấp `thread_ts` của message gốc trong cùng channel. `initial_comment` là lời nhắn đi kèm. Nếu không cung cấp channel đích, file có thể được hoàn tất mà chưa được chia sẻ vào channel như mong muốn.

Ví dụ Slack SDK:

```java
FilesCompleteUploadExternalResponse completed = methods
    .filesCompleteUploadExternal(request -> request
        .files(List.of(
            ExternalUpload.builder()
                .id(fileId)
                .title(title)
                .build()
        ))
        .channelId(channelId)
        .initialComment("Báo cáo kết quả tác vụ đã sẵn sàng.")
        .threadTs(threadRootTs)
    );

if (!completed.isOk()) {
    throw new SlackUploadCompletionException(completed.getError());
}
```

Kiểu `ExternalUpload` và các builder có thể khác theo phiên bản Slack SDK. Nếu không chia sẻ vào thread, bỏ `threadTs`; nếu không cần lời nhắn, bỏ `initialComment`. Chỉ ghi trạng thái `SHARED` sau khi response hoàn tất hợp lệ và xác nhận file được gắn với đích dự kiến.

## 9. Mô hình trạng thái để xử lý lỗi giữa các bước

Upload gồm nhiều request độc lập nên cần lưu trạng thái của từng job. Một mô hình tham khảo:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| `RECEIVED` | Đã nhận yêu cầu upload. | Kiểm tra quyền, metadata và giới hạn. |
| `STAGING` | Đang ghi stream vào file tạm. | Đếm byte, tính checksum, dừng nếu quá giới hạn. |
| `STAGED` | File tạm hoàn chỉnh, có length. | Xin upload URL. |
| `URL_ALLOCATED` | Đã có `upload_url` và `file_id`. | Truyền bytes. |
| `BYTES_UPLOADED` | Endpoint upload đã chấp nhận bytes. | Gọi bước hoàn tất. |
| `COMPLETING` | Đang gọi `files.completeUploadExternal`. | Chờ response và ghi nhận kết quả. |
| `SHARED` | File đã hoàn tất và chia sẻ tới đích yêu cầu. | Lưu metadata, dọn file tạm. |
| `RETRYABLE_FAILURE` | Lỗi tạm thời có thể thử lại. | Lên lịch retry theo đúng bước và chính sách. |
| `COMPLETION_UNKNOWN` | Timeout hoặc mất kết nối khi chưa biết Slack đã hoàn tất hay chưa. | Đối soát trước khi gọi lại. |
| `FAILED_FINAL` | Lỗi dữ liệu, quyền hoặc cấu hình không thể tự retry. | Báo lỗi vận hành và dọn file theo chính sách. |
| `CLEANUP_PENDING` | Upload đã kết thúc nhưng file tạm chưa xóa được. | Thử dọn lại bằng tác vụ nền. |

Lưu `uploadJobId`, `tenantId`, `installationId`, `teamId`, tên file đã chuẩn hóa, kích thước, checksum, `fileId`, trạng thái, số lần thử và thời điểm cập nhật. `upload_url` là dữ liệu nhạy cảm có thời hạn; nếu phải lưu tạm để tiếp tục một job, bảo vệ nó như secret và xóa sau khi không còn cần thiết. Không dùng upload URL làm định danh lâu dài.

## 10. Xử lý lỗi ở từng giai đoạn

| Giai đoạn | Lỗi thường gặp | Cách xử lý |
| --- | --- | --- |
| Nhận/staging | File vượt giới hạn, stream bị ngắt, hết dung lượng đĩa. | Dừng đọc, xóa file dở dang, trả lỗi phù hợp; không gọi Slack. |
| Xin URL | Token sai, thiếu `files:write`, rate limit, lỗi mạng. | Phân loại lỗi; sửa quyền/secret hoặc retry theo `Retry-After` và backoff. |
| Upload bytes | Timeout, lỗi HTTP, file bị thay đổi hoặc không đọc được. | Kiểm tra file staging còn nguyên; không gọi complete khi upload chưa được xác nhận. |
| Complete | `file_id` không hợp lệ, channel sai, thiếu quyền hoặc lỗi tạm thời. | Kiểm tra installation/destination; phân biệt lỗi chắc chắn với kết quả chưa rõ. |
| Cleanup | File đang mở, quyền xóa bị từ chối, process dừng đột ngột. | Đóng handle, đưa vào `CLEANUP_PENDING`, chạy tác vụ dọn file quá hạn. |

Không retry cùng một thao tác một cách mù quáng. Ví dụ, nếu xin upload URL thất bại rõ ràng trước khi Slack cấp `file_id`, có thể thử lại bước xin URL theo chính sách. Nếu upload bytes bị timeout, endpoint có thể đã nhận một phần hoặc toàn bộ dữ liệu; cần coi kết quả là chưa rõ, kiểm tra trạng thái job và tạo một lượt upload mới có kiểm soát khi cần. Không gọi `files.completeUploadExternal` nếu chưa xác nhận bước truyền bytes đã hoàn tất.

Nếu bước complete timeout, Slack có thể đã hoàn tất và chia sẻ file nhưng ứng dụng chưa nhận response. Đừng lập tức tạo một file upload mới và chia sẻ lần nữa. Đánh dấu `COMPLETION_UNKNOWN`, lưu `file_id`, channel và thời điểm; đối soát qua cơ chế tra cứu file phù hợp nếu app có scope cần thiết hoặc qua quy trình vận hành. Chỉ tạo lượt mới sau khi xác định file chưa được chia sẻ hoặc quyết định rõ việc phát lại.

## 11. Retry, rate limit và tránh upload trùng

Slack Web API có thể trả HTTP 429 khi vượt rate limit. Tôn trọng header `Retry-After`, giới hạn số lần thử và dùng backoff kèm jitter cho lỗi tạm thời. Không retry lỗi xác thực, thiếu scope, file quá lớn, payload sai hoặc channel không hợp lệ mà chưa sửa nguyên nhân.

Một upload job có thể tạo ra nhiều bản ghi file nếu worker khởi động lại ở sai thời điểm. Để giảm rủi ro:

- Dùng `uploadJobId` duy nhất ở tầng ứng dụng và lưu trạng thái bền vững sau mỗi chặng.
- Giữ file staging bất biến trong suốt một lượt upload; không sửa nội dung sau khi đã tính length và checksum.
- Lưu `file_id` ngay khi nhận upload URL.
- Không tạo job mới chỉ vì worker không nhận được response; trước hết xác định trạng thái chặng trước.
- Xử lý `COMPLETION_UNKNOWN` bằng đối soát, tránh gọi complete lặp lại hoặc chia sẻ file lần hai.
- Dùng khóa xử lý theo `uploadJobId` để ngăn hai worker cùng upload một job.

`uploadJobId` là khóa idempotency nội bộ, không phải cam kết rằng mọi endpoint Slack tự hỗ trợ idempotency key. Cần quản lý trạng thái và khóa đồng thời ở database hoặc queue của ứng dụng.

## 12. Xác thực file và bảo vệ dữ liệu

Tên file và MIME type do client gửi có thể không đáng tin cậy. Trước khi upload, nên:

- Chuẩn hóa tên file, loại bỏ đường dẫn, ký tự điều khiển và tên gây nhầm lẫn.
- Kiểm tra phần mở rộng kết hợp với MIME type và chữ ký nội dung khi phù hợp.
- Áp dụng allowlist loại file nếu nghiệp vụ chỉ cho phép PDF, CSV, ảnh hoặc định dạng cụ thể.
- Quét mã độc theo yêu cầu bảo mật của hệ thống trước khi chia sẻ.
- Kiểm tra người yêu cầu có quyền gửi file và channel đích có quyền nhận dữ liệu đó.
- Không đưa token, webhook URL, thông tin đăng nhập hoặc dữ liệu cá nhân không cần thiết vào file hay comment.
- Không ghi nội dung file, upload URL hoặc token vào log và trace.

Slack file được chia sẻ trong channel có thể được nhiều thành viên xem hoặc tải xuống. Quyền gửi của bot không thay thế việc kiểm tra người nhận. Với channel Slack Connect hoặc channel có thành viên ngoài tổ chức, áp dụng chính sách phân loại dữ liệu trước khi chia sẻ.

## 13. Dọn dẹp và phục hồi sau khi ứng dụng bị dừng

Khối `finally` giúp dọn file trong luồng chạy bình thường, nhưng không chạy nếu máy bị mất điện, process bị kill hoặc container bị hủy đột ngột. Vì vậy, cần một tác vụ dọn file staging cũ:

1. Mỗi file tạm có metadata job và thời điểm tạo.
2. Tác vụ cleanup tìm các file quá thời hạn lưu giữ đã cấu hình.
3. Trước khi xóa, kiểm tra job không còn ở trạng thái `STAGING`, `URL_ALLOCATED`, `BYTES_UPLOADED` hoặc `COMPLETING` đang hoạt động.
4. Đánh dấu `CLEANUP_PENDING`, đóng các handle nếu có thể và xóa file.
5. Ghi nhận kết quả xóa; nếu lỗi, thử lại ở lần cleanup sau.

Không xóa file đang được worker khác upload. Trong môi trường nhiều instance, cần lease/lock hoặc trạng thái job bền vững để cleanup không đụng vào file đang sử dụng. Nếu dùng object storage, áp dụng lifecycle policy theo prefix riêng và giữ object đủ lâu cho các lượt retry hợp lệ.

## 14. Ví dụ luồng xử lý tổng thể trong Spring

Một service ứng dụng có thể điều phối các bước, trong khi adapter riêng gọi Slack Web API và HTTP upload endpoint:

```java
public UploadedSlackFile upload(
        InputStream source,
        String originalName,
        String channelId,
        String threadRootTs) throws Exception {

    String safeName = fileNamePolicy.normalize(originalName);
    StagedFile staged = stagingService.stage(source, maxUploadBytes);

    try {
        FilesGetUploadURLExternalResponse allocation = methods
            .filesGetUploadURLExternal(request -> request
                .filename(safeName)
                .length(staged.length())
            );
        requireOk(allocation.isOk(), allocation.getError());

        binaryUploader.postFile(
            allocation.getUploadUrl(),
            staged.path()
        );

        FilesCompleteUploadExternalResponse completed = methods
            .filesCompleteUploadExternal(request -> request
                .files(List.of(ExternalUpload.builder()
                    .id(allocation.getFileId())
                    .title(safeName)
                    .build()))
                .channelId(channelId)
                .threadTs(threadRootTs)
                .initialComment("File đính kèm đã được tải lên.")
            );
        requireOk(completed.isOk(), completed.getError());

        return UploadedSlackFile.from(completed);
    } finally {
        stagingService.deleteWhenSafe(staged.path());
    }
}
```

Đây là phác thảo để thể hiện thứ tự xử lý; `StagedFile`, `stagingService`, `binaryUploader`, `requireOk` và `UploadedSlackFile` là thành phần do ứng dụng định nghĩa. Trong production, không nên chỉ dựa vào `finally` để quyết định xóa file nếu bước complete có kết quả chưa rõ. Hãy lưu trạng thái job trước, xử lý `COMPLETION_UNKNOWN` và chỉ xóa khi đã có quyết định an toàn.

Nếu service chạy bất đồng bộ, không giữ `InputStream` của request web sau khi response HTTP kết thúc. Hãy stage file trước, lưu job và chuyển tham chiếu file cho worker. Nếu worker khác instance, file phải nằm trên storage mà worker đó truy cập được.

## 15. Kiểm thử kích thước, stream và lỗi giữa các bước

Unit test nên bao phủ:

- File nhỏ, file đúng ngưỡng và file vượt `maxUploadBytes`.
- Stream kết thúc bình thường, stream ném IOException giữa chừng và stream không biết trước độ dài.
- Kích thước đếm được khớp `Files.size` sau khi staging.
- Nội dung upload được truyền theo stream, không gọi `readAllBytes` cho file lớn.
- Tên file được chuẩn hóa và không thể tạo path traversal.
- File tạm được xóa khi staging thất bại hoặc job kết thúc an toàn.
- `files.getUploadURLExternal` thất bại thì không gọi upload hoặc complete.
- Upload bytes thất bại thì không gọi complete.
- Complete thất bại rõ ràng được phân loại; timeout được đưa vào `COMPLETION_UNKNOWN`.
- Retry không tạo nhiều worker xử lý cùng `uploadJobId`.
- Cleanup không xóa file đang được upload.

Integration test nên dùng workspace và channel thử nghiệm, file giả không chứa dữ liệu khách hàng thật và credential có scope tối thiểu cần thiết. Kiểm tra file xuất hiện ở channel đúng sau bước complete; kiểm tra `thread_ts` nếu chia sẻ trong thread. Mô phỏng HTTP 429, lỗi mạng, lỗi quyền và timeout bằng HTTP stub để không phụ thuộc vào sự cố thật của Slack.

## 16. Checklist trước khi triển khai upload file

- [ ] App có scope `files:write` và credential thuộc đúng workspace.
- [ ] Luồng dùng `files.getUploadURLExternal`, upload bytes và `files.completeUploadExternal`.
- [ ] Kích thước được tính bằng byte thực tế và kiểm tra với giới hạn ứng dụng.
- [ ] Stream được đọc theo buffer, không nạp toàn bộ file lớn vào heap.
- [ ] File tạm được lưu trong thư mục riêng, có quyền hạn chế và quota.
- [ ] Upload URL được coi là secret tạm thời; không ghi log và không gửi bot token tới upload endpoint.
- [ ] File staging giữ nguyên trong suốt retry và có thể được worker cần thiết truy cập.
- [ ] Trạng thái từng bước cùng `file_id` được lưu bền vững.
- [ ] Timeout khi upload/complete được phân loại là kết quả chưa rõ và được đối soát.
- [ ] Retry có giới hạn, tôn trọng `Retry-After` và không tạo file chia sẻ trùng.
- [ ] Cleanup có xử lý process crash và không xóa file đang được dùng.
- [ ] Channel/thread đích đã được kiểm tra quyền và chính sách dữ liệu.

## 17. Nguyên tắc cần ghi nhớ

Upload file lên Slack là một quy trình nhiều chặng: xin `upload_url` và `file_id` bằng `files.getUploadURLExternal`, truyền bytes theo stream, rồi gọi `files.completeUploadExternal` để hoàn tất và chia sẻ tới channel hoặc thread. Kích thước `length` phải là số byte chính xác; với stream chưa biết độ dài, hãy staging vào file tạm có giới hạn trước khi xin URL.

Trong Java/Spring, dùng buffer nhỏ, file tạm an toàn, upload body dạng stream và giới hạn concurrency. Lưu trạng thái sau từng chặng để xử lý lỗi, timeout và retry mà không tạo file trùng. Xóa file tạm sau khi job kết thúc an toàn và có cleanup nền cho process crash. Chỉ đánh dấu thành công sau khi Slack xác nhận bước complete; kiểm tra quyền, channel và dữ liệu trước khi chia sẻ để file đến đúng người nhận mà không làm lộ thông tin.
