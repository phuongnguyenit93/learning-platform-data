# Chuyển files.upload sang luồng external upload và kiểm thử hồi quy

Slack đã ngừng cung cấp API **files.upload** từ ngày 12/11/2025. Ứng dụng Java/Spring còn gọi phương thức này cần chuyển sang luồng upload mới gồm **files.getUploadURLExternal**, một HTTP POST gửi bytes tới URL được cấp và **files.completeUploadExternal**. Java Slack SDK có helper **FilesUploadV2Request/filesUploadV2** để thực hiện chuỗi đó; nếu cần kiểm soát từng bước, ứng dụng có thể gọi các API riêng và quản lý upload session của mình.

Migration phải giữ nguyên hành vi người dùng đang dựa vào: tên và nội dung file, channel đích, thread cha, comment/Block Kit, quyền riêng tư của file và kết quả trả về cho caller. Kiểm thử hồi quy cần xác minh cả đường thành công lẫn lỗi ở từng chặng, đặc biệt là trường hợp Slack đã nhận bytes nhưng ứng dụng không nhận được response.

## 1. Vì sao phải bỏ files.upload?

**files.upload** là API cũ nhận file qua một request multipart duy nhất. Slack chuyển sang quy trình upload bất đồng bộ để xử lý file tốt hơn, nhất là file lớn. Ứng dụng mới đã không thể sử dụng API cũ từ năm 2024; phương thức này được retire ngày 12/11/2025. Vì vậy, trong năm 2026 không nên giữ **files.upload** làm fallback production.

Luồng mới tách trách nhiệm thành ba chặng:

1. **Xin upload URL:** gọi **files.getUploadURLExternal** với tên file và kích thước bytes; Slack trả **upload_url** và **file_id**.
2. **Tải bytes:** gửi nội dung file bằng HTTP POST tới **upload_url**.
3. **Hoàn tất và chia sẻ:** gọi **files.completeUploadExternal** với **file_id**, tiêu đề và thông tin channel/thread cần chia sẻ.

Slack xử lý file bất đồng bộ. Việc POST bytes thành công chưa có nghĩa file đã được chia sẻ trong channel. Chỉ chặng complete mới kết thúc upload và thực hiện chia sẻ theo tham số được gửi.

## 2. Đối chiếu files.upload cũ với external upload mới

| Hành vi cũ | Luồng mới |
|---|---|
| **files.upload** | **files.getUploadURLExternal** + upload bytes + **files.completeUploadExternal** |
| **file** hoặc **content** | **filename** và **length** ở bước lấy URL, sau đó gửi bytes |
| **channels** | **channel_id** cho một channel hoặc **channels** cho nhiều đích ở bước complete |
| **thread_ts** | Vẫn truyền ở bước complete; dùng timestamp của message cha |
| **initial_comment** | Truyền ở bước complete |
| **title** | Truyền cùng file ID ở bước complete |
| Response có **file** | Response complete có mảng **files** |
| Một request thực hiện tất cả | Upload ticket, data transfer và finalize là ba thao tác riêng |

Khi migrate, không chỉ thay tên phương thức. Cần chuyển logic kiểm tra lỗi và retry sang đúng từng chặng, vì mỗi chặng có response, timeout và khả năng phục hồi khác nhau.

## 3. Quy trình external upload đầy đủ

~~~mermaid
sequenceDiagram
    participant App as Java/Spring
    participant API as Slack Web API
    participant Edge as Slack upload service
    participant Channel as Slack channel/thread

    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Edge: POST raw file bytes
    Edge-->>App: HTTP 200
    App->>API: files.completeUploadExternal(files, channel_id, thread_ts)
    API->>Channel: Finalize and share file
    API-->>App: ok=true, files[]
~~~

Thứ tự này có ý nghĩa:

- Không thể upload bytes trước khi nhận URL và **file_id**.
- Không được bỏ qua bước complete sau khi bytes đã upload thành công.
- Không coi HTTP 200 từ upload endpoint là bằng chứng file đã xuất hiện trong channel.
- Không gọi complete nhiều lần cho cùng upload session; Slack quy định phương thức complete chỉ được gọi một lần.

Nếu không gọi **files.completeUploadExternal**, file và metadata của upload sẽ bị loại bỏ. Nếu không truyền **channel_id** hoặc **channels**, file được lưu riêng tư và không được chia sẻ vào conversation.

## 4. Chuẩn bị scope và destination

Ứng dụng cần scope **files:write** để upload file. Token có thể là bot token hoặc user token được cấp scope phù hợp. Trước khi chia sẻ vào channel:

- Xác minh channel ID thuộc đúng workspace/installation.
- Bảo đảm bot/user sở hữu token có quyền truy cập conversation.
- Với channel cần membership, mời bot vào channel trước khi upload.
- Kiểm tra workspace policy về loại file, kích thước file và chia sẻ Slack Connect.
- Nếu cần đọc metadata hoặc đối soát file sau một response không rõ ràng, cân nhắc scope **files:read**.

Lỗi **missing_scope**, **not_in_channel**, **channel_not_found**, **file_type_not_allowed** hoặc **file_upload_size_restricted** cần được phân loại riêng. Không retry vô hạn lỗi quyền hoặc policy; sửa scope, membership, destination hay giới hạn file trước khi gửi lại.

## 5. Bước 1: lấy upload URL và file ID

Gọi **files.getUploadURLExternal** với:

| Tham số | Bắt buộc | Ý nghĩa |
|---|---|---|
| **filename** | Có | Tên file sẽ hiển thị trong Slack |
| **length** | Có | Kích thước file theo bytes |
| **alt_txt** | Không | Mô tả ảnh cho screen reader |
| **snippet_type** | Không | Gợi ý loại cú pháp cho snippet |

Ví dụ HTTP:

~~~bash
curl --request POST \
  --url https://slack.com/api/files.getUploadURLExternal \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form "filename=incident-report.pdf" \
  --form "length=24576"
~~~

Response thành công có dạng:

~~~json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/opaque-upload-ticket",
  "file_id": "F012AB3CDE4"
}
~~~

**length** phải là kích thước byte thực tế, không phải số ký tự hoặc kích thước ước lượng. Với file local, dùng **Files.size(path)** hoặc **File.length()**. Với stream chưa biết kích thước, cần spool vào file tạm hoặc storage có thể xác định length trước khi gọi API; không gửi một giá trị ước lượng.

Kiểm tra **ok** và cả **upload_url**, **file_id** trước khi tiếp tục. Không log upload URL: URL này là ticket cấp quyền upload cho file cụ thể và cần được bảo vệ như dữ liệu nhạy cảm. Không lưu URL này trong metric label hoặc exception message.

## 6. Bước 2: POST nội dung file tới upload URL

Sau khi nhận upload URL, gửi bytes tới URL đó bằng HTTP POST. Ví dụ raw binary:

~~~bash
curl --request POST \
  --url "$SLACK_UPLOAD_URL" \
  --header "Content-Type: application/octet-stream" \
  --data-binary "@incident-report.pdf"
~~~

Slack cũng hỗ trợ multipart form encoding cho bước upload bytes. Dùng raw bytes thường đơn giản và tránh nhầm kích thước multipart envelope với kích thước file đã khai báo ở bước 1.

Điểm cần giữ:

- Kiểm tra HTTP status của upload endpoint; Slack trả HTTP 200 khi bytes được nhận thành công.
- Gửi đúng bytes của file, không gửi JSON metadata ở bước này.
- Không tự thêm bot token vào request upload URL; token xác thực Web API đã được dùng ở bước lấy URL và complete.
- Không ghi upload URL vào log, trace, error report hoặc dashboard.
- Đóng stream và HTTP response body sau khi gửi.

Upload URL là endpoint riêng được Slack trả về. Không ghép URL, không tự thay host/path và không gửi token Web API tới host ngoài luồng xác thực Slack đã quy định.

## 7. Bước 3: hoàn tất và chia sẻ file

Khi upload endpoint trả thành công, gọi **files.completeUploadExternal** với mảng **files** chứa ID và title. Các tham số chia sẻ thường dùng:

| Tham số | Ý nghĩa |
|---|---|
| **files** | Danh sách file ID và title tương ứng |
| **channel_id** | Channel ID đích khi chia sẻ vào một channel |
| **channels** | Danh sách channel/user ID dạng chuỗi phân tách bằng dấu phẩy |
| **thread_ts** | Timestamp của message cha để chia sẻ file vào thread |
| **initial_comment** | Nội dung giới thiệu file |
| **blocks** | Block Kit JSON cho message chia sẻ |

Ví dụ HTTP:

~~~bash
curl --request POST \
  --url https://slack.com/api/files.completeUploadExternal \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form 'files=[{"id":"F012AB3CDE4","title":"Incident report"}]' \
  --form "channel_id=C0123456789" \
  --form "initial_comment=Incident report attached"
~~~

Response thành công có **ok: true** và mảng **files**. Kiểm tra **ok** thay vì chỉ kiểm tra HTTP status, vì Slack Web API có thể trả response HTTP thành công nhưng body chứa **ok: false** cùng mã lỗi.

Nếu không truyền **channel_id** hoặc **channels**, file vẫn được host trong Slack nhưng ở trạng thái riêng tư và không được chia sẻ vào conversation. Nếu cần người trong channel truy cập, phải hoàn tất với đúng destination.

## 8. Giữ nguyên channel, thread và nội dung giới thiệu

Khi thay **files.upload**, kiểm tra mapping routing:

- Với một channel, dùng **channel_id** là channel ID duy nhất.
- Với nhiều channel, dùng **channels** theo định dạng được API hỗ trợ.
- Với thread, dùng **thread_ts** của message cha, không dùng timestamp của reply.
- Khi truyền **thread_ts**, chỉ dùng một channel đích.
- Nếu có **initial_comment**, trường **blocks** bị bỏ qua; chọn một cách tạo nội dung giới thiệu.

Không chuyển channel name tùy ý từ code cũ sang API mới nếu route đã có channel ID. Giữ channel ID và workspace mapping đã được kiểm tra. Nếu file được chia sẻ vào thread, kiểm thử parent timestamp thuộc đúng channel; không tái sử dụng **thread_ts** từ channel khác.

Với nội dung Block Kit, serialize blocks đúng schema rồi truyền vào complete request. Không đưa cả **initial_comment** và **blocks** với kỳ vọng Slack sẽ kết hợp hai phần; theo API, khi **initial_comment** được cung cấp thì **blocks** bị bỏ qua.

## 9. Java Slack SDK: ưu tiên FilesUploadV2Request

Java Slack SDK cung cấp helper **FilesUploadV2Request** để bao bọc quy trình upload mới. Helper thực hiện việc xin URL, gửi bytes và hoàn tất upload. Cách này giảm lượng code tự quản lý và giúp tránh bỏ quên bước complete.

Ví dụ một file:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.files.FilesUploadV2Request;
import com.slack.api.methods.response.files.FilesUploadV2Response;

import java.io.File;

public class SlackFileSender {
    private final MethodsClient methods;

    public SlackFileSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public FilesUploadV2Response upload(
            File file,
            String channelId,
            String parentThreadTs) throws Exception {

        if (!file.isFile() || !file.canRead() || file.length() <= 0) {
            throw new IllegalArgumentException("File is missing, unreadable, or empty");
        }

        FilesUploadV2Request request = FilesUploadV2Request.builder()
            .file(file)
            .filename(file.getName())
            .title(file.getName())
            .channel(channelId)
            .threadTs(parentThreadTs)
            .initialComment("Báo cáo được đính kèm.")
            .build();

        FilesUploadV2Response response = methods.filesUploadV2(request);
        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack file upload failed: " + response.getError()
            );
        }
        return response;
    }
}
~~~

**parentThreadTs** có thể là **null** nếu chia sẻ file vào channel mà không dùng thread. Kiểm tra response **isOk()** và error code. Trong code production, không đưa token, upload URL hoặc nội dung file vào exception message. Tùy phiên bản SDK đang pin, kiểm tra constructor/builder và response model trong Javadoc của đúng version.

Thêm dependency **com.slack.api:slack-api-client** theo cùng phiên bản Java Slack SDK mà ứng dụng đang dùng. Không trộn các module **slack-api-model**, **slack-api-client** và Bolt ở các version khác nhau.

## 10. Khi nào cần gọi từng API thay vì dùng helper?

**FilesUploadV2Request** là lựa chọn mặc định khi ứng dụng chỉ cần gửi file và chia sẻ vào destination. Tự điều khiển ba bước khi cần:

- Upload file qua HTTP client hoặc storage adapter riêng.
- Theo dõi trạng thái từng giai đoạn để phục hồi sau restart.
- Áp dụng retry/backoff riêng cho API metadata và byte transfer.
- Gửi nhiều file theo batch với chính sách giới hạn riêng.
- Ghi audit chi tiết **file_id**, channel và thread routing.
- Dùng stream/storage trung gian mà helper hiện tại không đáp ứng yêu cầu.

Khi tự triển khai, tách **SlackFileUploadService** thành các thao tác rõ ràng như **requestUploadUrl**, **transferBytes** và **completeUpload**. Không gom tất cả logic vào controller; controller chỉ xác thực yêu cầu và enqueue tác vụ.

## 11. Mô hình dữ liệu cho upload session

Nếu upload cần retry hoặc phục hồi qua nhiều process, lưu trạng thái upload session bền vững:

| Trường | Mục đích |
|---|---|
| **upload_job_id** | ID nội bộ của tác vụ upload |
| **notification_id** | Notification nghiệp vụ liên quan |
| **file_name** | Tên file đã validate |
| **file_size_bytes** | Kích thước byte chính xác |
| **content_sha256** | Hash nội bộ để xác minh bytes không đổi |
| **file_id** | ID Slack trả về sau khi lấy upload URL |
| **upload_stage** | REQUESTED, BYTES_UPLOADED, COMPLETED, FAILED hoặc UNKNOWN |
| **destination_channel_id** | Channel đích đã được xác minh |
| **thread_ts** | Parent message timestamp nếu có |
| **attempt_count** | Số lần thử theo từng giai đoạn |
| **created_at / updated_at** | Thời điểm tạo và cập nhật |

Không lưu **upload_url** lâu dài nếu không cần. Nếu buộc phải giữ URL để retry trong một phiên upload, bảo vệ như secret và không đưa vào log. Lưu **file_id** để đối soát, không nhầm nó với notification ID nội bộ.

**content_sha256** hữu ích để xác minh file tạm không bị thay đổi giữa lúc tính **length** và lúc gửi bytes. Nếu file thay đổi sau khi đã xin upload URL, kích thước hoặc nội dung có thể không khớp; hãy tạo upload session mới thay vì tái sử dụng metadata cũ.

## 12. Kiểm soát kích thước, tên file và stream

Trước khi xin upload URL:

1. Xác định file tồn tại và có thể đọc.
2. Kiểm tra file size lớn hơn 0 và nằm trong giới hạn ứng dụng/workspace.
3. Validate tên file, phần mở rộng và loại nội dung.
4. Tính đúng byte length.
5. Nếu dùng file tạm, giữ file ổn định cho tới khi upload hoàn tất.
6. Không đọc toàn bộ file vào heap nếu có thể stream.

Với file lớn, ưu tiên **File/Path** hoặc stream để tránh tạo thêm một bản byte array lớn trong JVM. Cấu hình timeout, connection pool và giới hạn upload theo workload thực tế. Không tăng timeout vô hạn để chờ một file không giới hạn kích thước.

Nếu dữ liệu được tạo động, ghi ra một file tạm có quyền truy cập hạn chế, tính size, upload, sau đó xóa theo lifecycle. Nếu cần retry, giữ bản nguồn bất biến cho đến khi upload đạt trạng thái terminal.

## 13. Lỗi ở từng giai đoạn và cách xử lý

| Giai đoạn | Lỗi ví dụ | Hướng xử lý |
|---|---|---|
| **getUploadURLExternal** | missing_scope, invalid_auth, file_upload_size_restricted, 429 | Sửa credential/policy hoặc retry theo Retry-After |
| Upload bytes | HTTP 4xx/5xx, timeout, connection reset | Ghi nhận upload stage; không gọi complete nếu bytes chưa được xác nhận |
| **completeUploadExternal** | file_not_found, not_in_channel, channel_not_found, invalid_blocks, 429 | Phân loại quyền, destination, payload hoặc rate limit |
| Complete timeout | Không rõ Slack đã finalize hay chưa | Đánh dấu UNKNOWN và đối soát theo file ID trước khi tạo upload khác |
| File processing | File chưa hiển thị ngay | Cho Slack hoàn tất xử lý/scan; không upload lại chỉ vì metadata xuất hiện chậm |

Không chỉ dựa vào HTTP status. Với hai Web API method, kiểm tra JSON response và **ok**. Với upload URL endpoint, kiểm tra HTTP status của byte transfer. Lưu riêng **http_status**, Slack **error**, stage và correlation ID nội bộ.

## 14. Retry an toàn và giới hạn exactly-once

Ba chặng có ngữ nghĩa khác nhau:

- Nếu **getUploadURLExternal** trả lỗi rõ ràng trước khi tạo session, có thể retry theo loại lỗi.
- Nếu byte upload thất bại rõ ràng, không gọi complete. Tùy kết quả HTTP và khả năng xác định bytes đã được nhận, quyết định retry transfer hay bắt đầu session mới.
- Nếu complete trả **ok: true**, đánh dấu upload completed một lần.
- Nếu complete timeout hoặc mất kết nối, không thể kết luận Slack chưa finalize. Không gọi complete lần nữa một cách mù quáng vì API quy định chỉ gọi một lần.

Khi complete có kết quả chưa xác định:

1. Lưu **file_id**, attempt ID và trạng thái **UNKNOWN**.
2. Nếu có **files:read**, dùng **files.info** để kiểm tra file metadata và trạng thái chia sẻ có thể quan sát được.
3. Đối chiếu channel/thread dự kiến với metadata hoặc conversation thực tế theo quy trình vận hành.
4. Chỉ tạo upload session mới khi đã xác định session trước chưa hoàn tất hoặc đã bị loại bỏ.
5. Nếu không thể xác định, đưa vào hàng đợi đối soát thay vì tự động gửi lặp liên tục.

Không cam kết exactly-once cho upload chỉ dựa vào outbox. Database và Slack không cùng transaction; timeout sau khi Slack đã xử lý có thể tạo file trùng nếu ứng dụng gửi lại từ đầu.

## 15. Trạng thái xử lý đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> URL_REQUESTED: get upload URL ok
    URL_REQUESTED --> BYTES_UPLOADED: upload HTTP 200
    BYTES_UPLOADED --> COMPLETING: call complete
    COMPLETING --> COMPLETED: Slack ok true
    PENDING --> RETRY_WAIT: retryable URL error
    URL_REQUESTED --> RETRY_WAIT: transfer failed safely
    BYTES_UPLOADED --> UNKNOWN: complete outcome unclear
    COMPLETING --> UNKNOWN: timeout or lost response
    RETRY_WAIT --> PENDING: retry due
    UNKNOWN --> COMPLETED: reconciliation confirms share
    UNKNOWN --> PENDING: prior session confirmed incomplete
    PENDING --> FAILED: permanent error
    COMPLETED --> [*]
    FAILED --> [*]
~~~

Không chuyển **UNKNOWN** về **PENDING** chỉ vì timeout. Phải đối soát file ID trước để giảm nguy cơ tạo duplicate. State machine có thể được đơn giản hóa nếu dùng SDK helper, nhưng log và kết quả cuối vẫn nên phân biệt lỗi chắc chắn với kết quả chưa xác định.

## 16. Bảo vệ credential và upload URL

**files.getUploadURLExternal** và **files.completeUploadExternal** dùng Slack token có scope **files:write**. URL upload được trả về là ticket riêng để gửi bytes:

- Không log bot token, upload URL, raw request headers hoặc response đầy đủ.
- Không gửi Slack bearer token trong request POST bytes tới upload URL.
- Chỉ cho phép HTTP client gửi tới upload host được Slack cấp trong response; không lấy URL từ người dùng.
- Không đưa URL hoặc token vào exception, metric tag hay tracing baggage.
- Giữ file tạm ở vùng lưu trữ có quyền truy cập hạn chế và xóa sau khi hoàn tất.

Nếu ứng dụng nhận file từ người dùng, kiểm tra kích thước, loại file, tên file và quyền truy cập trước khi upload. Không tin phần mở rộng do client gửi; có thể kiểm tra MIME/magic bytes theo policy. Slack cũng thực hiện quét malware và có thể từ chối một số loại file.

## 17. Chia sẻ file riêng tư hay vào channel

**files.completeUploadExternal** có thể finalize file mà không chia sẻ vào channel. Khi không có **channel_id/channels**, file vẫn private. Điều này có thể khác với hành vi cũ nếu code trước đây luôn truyền **channels**.

Kiểm tra rõ yêu cầu nghiệp vụ:

- File chỉ lưu cho token holder: không truyền channel.
- File phải hiển thị trong một channel: truyền **channel_id**.
- File phải chia sẻ vào nhiều channel: dùng **channels** theo định dạng API hỗ trợ.
- File thuộc thread: truyền channel và **thread_ts** của parent message; chỉ một channel khi dùng thread.

Không coi upload thành công là chia sẻ thành công. Kiểm thử cần xác minh response complete và destination thực tế.

## 18. Chuyển đổi code cũ theo từng bước

Một kế hoạch migration có thể thực hiện như sau:

1. Tìm mọi call site đang dùng **files.upload** trong sender, service và test.
2. Ghi lại cách dùng cũ: file hay content, filename, title, channels, thread_ts, initial_comment, filetype và response mapping.
3. Nâng/pin Java Slack SDK version có **FilesUploadV2Request** nếu dùng helper.
4. Thay lời gọi cũ bằng **filesUploadV2** hoặc adapter external upload ba bước.
5. Chuyển **channels** thành **channel/channel_id** phù hợp với số destination.
6. Giữ parent **thread_ts** và comment/blocks theo đúng quy tắc complete.
7. Đổi response mapping từ **file** sang **files**.
8. Cập nhật error classification và retry theo stage.
9. Thêm metric cho URL request, byte transfer, complete, unknown và duplicate.
10. Chạy regression suite và canary trên Slack test workspace.
11. Gỡ code production gọi **files.upload** sau khi migration được xác nhận.

Không giữ legacy call như fallback sau khi phương thức đã retired. Fallback cần dùng transport/API còn được Slack hỗ trợ; nếu upload mới lỗi do thiếu quyền, gọi API cũ cũng không giải quyết được.

## 19. Kiểm thử hồi quy: ma trận chức năng

| Trường hợp | Dữ liệu đầu vào | Kết quả cần xác nhận |
|---|---|---|
| File nhỏ | Text hoặc PDF hợp lệ | File được finalize và chia sẻ đúng channel |
| File binary | PNG/ZIP/PDF | Bytes không bị đổi |
| Unicode filename | Tên file có dấu/ký tự Unicode | Tên hiển thị đúng |
| File lớn trong giới hạn | File gần ngưỡng ứng dụng | Upload stream không làm heap tăng bất thường |
| File rỗng | Length bằng 0 | Validation từ chối trước khi gọi Slack |
| Channel route | Channel ID hợp lệ | File xuất hiện trong channel đích |
| Thread route | Parent **thread_ts** hợp lệ | File gắn vào đúng thread |
| Private upload | Không truyền channel | File không bị chia sẻ ngoài ý muốn |
| Block Kit | Blocks hợp lệ và không có initial_comment | Message/file share có blocks |
| Comment | initial_comment được cung cấp | Comment xuất hiện; blocks không được kỳ vọng xử lý |
| Thiếu scope | Token không có files:write | Lỗi permission được phân loại permanent |
| Bot chưa ở channel | Destination yêu cầu membership | Lỗi membership rõ ràng, không retry vô hạn |
| File type bị cấm | Phần mở rộng hoặc MIME bị policy chặn | Không tạo vòng retry vô hạn |
| Upload URL rate limit | API trả 429 | Chờ Retry-After |
| Byte transfer thất bại | Upload endpoint trả non-200 | Không gọi complete như thể bytes đã thành công |
| Complete thất bại | Slack trả ok: false | Ghi lỗi ở stage complete |
| Complete timeout | Response bị mất | Chuyển UNKNOWN và đối soát theo file ID |
| Duplicate delivery | Cùng notification được redeliver | Không tạo thêm upload session ngoài policy |

## 20. Kiểm thử tự động với HTTP mock server

Với adapter tự quản lý ba bước, dùng WireMock hoặc MockWebServer để mô phỏng:

1. Web API **files.getUploadURLExternal** trả **upload_url** và **file_id**.
2. Upload endpoint nhận POST và kiểm tra raw body đúng bằng file fixture.
3. Web API **files.completeUploadExternal** nhận đúng file ID, title, channel ID, thread timestamp và comment/blocks.
4. Response complete trả **ok: true** và mảng **files**.

Assertions quan trọng:

- **length** bằng số byte của fixture.
- **filename** đúng tên mong muốn.
- Bytes gửi tới upload URL giống hệt file nguồn.
- Request upload dùng **Content-Type: application/octet-stream** nếu dùng raw bytes.
- Không có Slack bearer token trong request upload URL.
- Complete chỉ được gọi sau khi upload endpoint trả thành công.
- **thread_ts** luôn là parent timestamp và channel đúng.
- Không gửi cả **initial_comment** lẫn **blocks** nếu kỳ vọng blocks được hiển thị.
- Complete không bị gọi hai lần trong một session.

Với helper **filesUploadV2**, unit test có thể mock **MethodsClient** để kiểm tra request builder và mapping response. Bổ sung integration test trên test workspace để xác minh quyền, channel membership và hành vi file sharing thực tế.

## 21. Fault injection cho từng chặng

Không chỉ test happy path. Mô phỏng lỗi ở từng ranh giới:

| Điểm lỗi | Hành vi mong đợi |
|---|---|
| **getUploadURLExternal** trả 429 | Tôn trọng Retry-After, chưa có bytes được gửi |
| **getUploadURLExternal** trả missing_scope | Dừng retry và báo cấu hình quyền |
| Mất kết nối trước khi POST bytes | Ghi transfer chưa thành công |
| Upload endpoint trả 413/5xx | Không gọi complete; phân loại theo khả năng retry |
| Upload trả 200 nhưng process chết trước complete | Session chưa hoàn tất; phục hồi theo file ID và trạng thái |
| Complete trả ok: false | Ghi lỗi Slack và quyết định sửa destination/payload |
| Complete timeout sau khi Slack xử lý | UNKNOWN; không gọi complete lần hai một cách mù quáng |
| DB update thất bại sau complete thành công | Đối soát bằng file ID trước khi redrive |

Test trường hợp cuối đặc biệt quan trọng: Slack có thể đã chia sẻ file trong khi database chưa ghi được **COMPLETED**. Nếu worker restart và gửi lại từ đầu, channel có thể xuất hiện hai file. Giữ file ID và attempt history giúp quy trình phục hồi biết đã đi tới chặng nào.

## 22. Kiểm thử hồi quy cho response và metadata

Đảm bảo code gọi downstream không bị ảnh hưởng bởi response shape mới:

- Response mới có **files[]**; không còn phụ thuộc vào field đơn **file**.
- Với một file, lấy phần tử đúng từ **files**.
- Với nhiều file, map từng file ID/title theo request tương ứng.
- Nếu caller cần permalink, dùng metadata file trả về hoặc gọi **files.info** khi cần thêm thông tin và có scope phù hợp.
- Không giả định **url_private** có thể truy cập mà không có token/permission.
- Không tự bật public URL chỉ để test; chia sẻ file theo channel policy.

Nếu code cũ trả về một object file duy nhất cho caller, có thể giữ interface nội bộ bằng cách map **files[0]** khi request chỉ có một file. Với nhiều file, chuyển sang collection rõ ràng thay vì âm thầm bỏ phần tử còn lại.

## 23. Canary và rollout production

Triển khai migration theo phạm vi nhỏ:

1. Nâng SDK và build trong môi trường dev.
2. Chạy unit/integration tests với file fixture.
3. Chạy test workspace với file nhỏ, file binary và thread upload.
4. Canary một route/loại notification không critical.
5. Theo dõi tỷ lệ thành công của từng stage, duration, 429, unknown và queue age.
6. Mở rộng theo nhóm route.
7. Gỡ legacy **files.upload** path và kiểm tra dependency/source không còn call site.

Không dual-send file bằng cả API cũ và API mới. Điều đó vừa không còn khả thi sau sunset vừa tạo duplicate. Nếu cần so sánh output, dùng fixture/test workspace và xác minh metadata thay vì đăng cùng file hai lần vào production.

## 24. Metric và log nên có

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| **slack_file_upload_url_requests_total** | Số lần xin upload URL theo outcome |
| **slack_file_upload_bytes_total** | Tổng bytes đã gửi thành công |
| **slack_file_upload_transfer_duration_seconds** | Thời gian gửi bytes |
| **slack_file_upload_complete_total** | Số lần complete theo outcome |
| **slack_file_upload_unknown_total** | Số session có kết quả complete chưa xác định |
| **slack_file_upload_retry_total** | Số retry theo stage |

Tag chỉ dùng tập giá trị giới hạn như **stage**, **outcome**, **transport**, **file_size_bucket** và **error_category**. Không dùng file ID, channel ID, filename, upload URL, token hoặc exception message làm Prometheus label.

Log có cấu trúc có thể ghi **upload_job_id**, **notification_id**, **file_id**, route key, channel ID đã được phép log, stage, attempt number và config version. Không ghi bytes, token hoặc upload URL. Nếu channel ID bị coi là dữ liệu nhạy cảm theo policy nội bộ, dùng route key thay thế.

## 25. Gỡ bỏ files.upload và kiểm tra source

Sau khi migration:

- Tìm và loại bỏ mọi lời gọi **files.upload** khỏi production source.
- Loại bỏ model/request builder legacy nếu không còn dùng.
- Cập nhật mock server và fixture không còn kỳ vọng endpoint cũ.
- Xóa cấu hình fallback không còn khả thi.
- Cập nhật tài liệu vận hành và dashboard theo ba stage.
- Giữ test xác nhận sender mới gọi **files.getUploadURLExternal** và **files.completeUploadExternal**.

Có thể dùng static search trong pipeline để phát hiện call site legacy. Nếu chuỗi **files.upload** xuất hiện trong tài liệu migration hoặc test kiểm tra không còn call site, đó không phải request runtime; cần phân biệt bằng ngữ cảnh thay vì cấm chuỗi một cách máy móc.

## 26. Checklist hoàn tất migration

- [ ] Không còn production call tới **files.upload**.
- [ ] SDK version có **FilesUploadV2Request** nếu dùng helper.
- [ ] Upload URL request truyền đúng filename và byte length.
- [ ] Byte transfer gửi đúng bytes và kiểm tra HTTP status.
- [ ] Không gửi Slack bearer token tới upload URL.
- [ ] Complete truyền đúng file ID/title.
- [ ] Channel ID và thread parent được giữ nguyên.
- [ ] **initial_comment** và **blocks** tuân thủ quy tắc loại trừ.
- [ ] Không truyền channel ngoài ý muốn khiến file bị chia sẻ sai audience.
- [ ] Response mới được map từ **files[]**.
- [ ] Retry phân biệt rõ từng stage và tôn trọng **Retry-After**.
- [ ] Complete timeout được đánh dấu UNKNOWN và đối soát trước redrive.
- [ ] File size, type, filename và stream được validate.
- [ ] Secret và upload URL không xuất hiện trong logs/metrics/traces.
- [ ] Đã test happy path, 429, permission, transfer failure và complete timeout.
- [ ] Đã chạy canary trên Slack test workspace.
- [ ] Dashboard theo dõi URL request, transfer, complete và unknown.

Migration thành công khi ứng dụng không còn phụ thuộc **files.upload**, file được tải bằng external upload flow và sau đó chia sẻ đúng channel/thread. Hãy coi ba chặng là một quy trình có trạng thái: kiểm tra bytes ở bước transfer, chỉ finalize khi upload thành công, và xử lý kết quả complete chưa xác định bằng đối soát **file_id**. Java Slack SDK **FilesUploadV2Request** là lựa chọn phù hợp cho luồng thông thường; adapter tự quản lý chỉ cần thiết khi ứng dụng phải kiểm soát chi tiết từng chặng.

## Tài liệu tham khảo

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack: files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack: files.upload deprecation](https://docs.slack.dev/reference/methods/files.upload/)
- [Slack: files.upload retirement changelog](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Java Slack SDK: FilesUploadV2Request introduction](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Java Slack SDK reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
