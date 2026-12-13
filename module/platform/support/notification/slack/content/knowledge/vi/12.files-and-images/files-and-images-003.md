# Lấy upload URL bằng files.getUploadURLExternal

Để tải một file từ ứng dụng Java/Spring lên Slack, hãy dùng quy trình upload bất đồng bộ gồm ba bước: gọi **files.getUploadURLExternal** để lấy URL upload và file ID, gửi bytes của file tới URL đó, rồi gọi **files.completeUploadExternal** để hoàn tất và chia sẻ file. Bước đầu tiên chỉ cấp thông tin cho lần upload; nó chưa tải file lên và cũng chưa làm file xuất hiện trong channel.

Quy trình này phù hợp khi ứng dụng cần gửi báo cáo, ảnh dashboard, log đã làm sạch hoặc tệp kết quả xử lý vào Slack. Nó tách phần truyền dữ liệu nhị phân khỏi Web API và giúp Slack xử lý file theo cơ chế bất đồng bộ. Với Java Slack SDK, có thể gọi từng bước để kiểm soát chi tiết hoặc dùng tiện ích **filesUploadV2** để SDK thực hiện cả quy trình.

## 1. Vì sao cần quy trình upload mới?

API cũ **files.upload** đã ngừng hoạt động từ ngày 12 tháng 11 năm 2025. Ứng dụng mới và ứng dụng đang được duy trì cần dùng **files.getUploadURLExternal** cùng **files.completeUploadExternal**. Không xây dựng tích hợp mới dựa trên files.upload hoặc ví dụ SDK cũ còn gọi phương thức đó.

Quy trình mới tách thành ba thao tác:

1. **Xin upload URL:** gửi tên file và kích thước tính bằng byte tới Slack. Slack trả về **upload_url** và **file_id**.
2. **Truyền dữ liệu:** gửi bytes của file bằng HTTP POST tới upload_url. Có thể gửi raw bytes hoặc multipart form data.
3. **Hoàn tất:** gửi file_id tới **files.completeUploadExternal**, kèm channel đích nếu muốn chia sẻ file trong một cuộc trò chuyện.

~~~mermaid
sequenceDiagram
    participant App as Java/Spring
    participant API as Slack Web API
    participant Store as Slack File Upload
    participant Channel as Slack channel
    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Store: POST file bytes tới upload_url
    Store-->>App: HTTP 200
    App->>API: files.completeUploadExternal(file_id, channel_id)
    API-->>App: ok, files[]
    API-->>Channel: Chia sẻ file
~~~

Slack xử lý file theo một job bất đồng bộ, có thể quét file trước khi file sẵn sàng cho người dùng. Ứng dụng không cần chờ job xử lý hoàn tất trước khi gọi **files.completeUploadExternal**; Slack sẽ chỉ hoàn tất thao tác chia sẻ khi quá trình upload và xử lý đã sẵn sàng. Nếu bỏ qua bước complete, file và metadata liên quan sẽ bị hủy.

## 2. Chuẩn bị Slack app và quyền

Trong phần **OAuth & Permissions** của Slack app, thêm scope **files:write** cho loại token mà backend sử dụng. Scope này cho phép upload file và cũng cho phép xóa file. Nếu chỉ cần gửi file, không thêm **files:read** trừ khi ứng dụng cần gọi các API đọc như **files.info** hoặc **files.list**.

Các điều kiện trước khi upload:

- Slack app đã được cài vào đúng workspace.
- Bot token hoặc user token thuộc workspace sẽ nhận file.
- Token có scope **files:write**.
- Nếu chia sẻ vào channel, danh tính token phải có quyền truy cập channel đó; với bot, hãy mời bot vào channel.
- Workspace cho phép upload loại file và kích thước file dự kiến.
- Ứng dụng đã xác định channel ID hoặc thread đích bằng cấu hình/định tuyến đã được kiểm soát.

| Scope hoặc quyền | Khi cần |
|---|---|
| **files:write** | Xin upload URL và hoàn tất upload |
| **files:read** | Chỉ khi cần đọc metadata hoặc danh sách file bằng API đọc |
| Thành viên channel | Khi chia sẻ file vào channel mà bot/user cần có quyền truy cập |
| **chat:write.customize** | Chỉ khi tùy chỉnh username hoặc icon của message chia sẻ file |

Không cần scope **chat:write** chỉ để thay thế **files:write** trong quy trình upload file. Nếu ứng dụng còn gửi message độc lập bằng **chat.postMessage**, tính năng đó có thể cần scope riêng.

## 3. Xác định tên file và kích thước chính xác

Phương thức **files.getUploadURLExternal** yêu cầu hai tham số:

- **filename:** tên file mà Slack sẽ gắn với file được upload.
- **length:** kích thước file theo byte, không phải số ký tự hoặc số dòng.

Trong Java, lấy kích thước bằng **Files.size(path)**. Không dùng độ dài chuỗi tên file, số ký tự của nội dung hoặc số byte ước lượng. Với file được tạo ngay trước khi upload, hãy tính kích thước sau khi ghi xong và bảo đảm nội dung không bị thay đổi trong lúc truyền.

Ví dụ:

~~~java
Path path = Path.of("build/reports/notification-summary.pdf");
String filename = path.getFileName().toString();
long length = Files.size(path);

if (length <= 0) {
    throw new IllegalArgumentException("File must not be empty");
}
~~~

Nếu file rỗng, dừng trước khi gọi Slack. API có thể trả lỗi thiếu tham số khi **length** bằng 0. Cũng nên kiểm tra loại file, phần mở rộng và kích thước tối đa do chính sách workspace cho phép trước khi yêu cầu upload URL.

Tên file nên dễ hiểu và không chứa dữ liệu nhạy cảm. Ví dụ **payment-report-2026-12-13.pdf** hữu ích hơn **tmp-8271.bin**. Không đưa token, email, số tài khoản hoặc dữ liệu cá nhân vào tên file.

## 4. Gọi files.getUploadURLExternal

Đây là bước cấp thông tin upload. Gửi request POST tới endpoint:

~~~text
https://slack.com/api/files.getUploadURLExternal
~~~

Request cần Authorization header mang token có scope **files:write**, cùng **filename** và **length**. Ví dụ dùng curl:

~~~bash
curl --location 'https://slack.com/api/files.getUploadURLExternal' \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form 'filename="notification-summary.pdf"' \
  --form 'length="184320"'
~~~

Trong ví dụ, **184320** là số byte minh họa. Ứng dụng phải thay bằng kích thước thực tế của file. Không ghi token thật vào script hoặc lịch sử terminal.

Response thành công có dạng:

~~~json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/REDACTED_UPLOAD_TICKET",
  "file_id": "F012AB3CDE4"
}
~~~

Hai trường cần giữ:

- **upload_url** là URL nhận dữ liệu file trong bước tiếp theo.
- **file_id** là ID cần truyền cho **files.completeUploadExternal**.

Chỉ tiếp tục khi **ok** là true và cả hai giá trị đều tồn tại. HTTP 200 không tự động có nghĩa API thành công; Web API có thể trả JSON với **ok: false** và trường **error**. Hãy kiểm tra cả mã HTTP lẫn response body.

### Tham số tùy chọn

| Tham số | Ý nghĩa |
|---|---|
| **alt_txt** | Mô tả hình ảnh dành cho screen reader; giới hạn 1.000 ký tự |
| **snippet_type** | Gợi ý kiểu cú pháp cho snippet, ví dụ **python** |

Chỉ gửi **alt_txt** khi file là hình ảnh và ứng dụng có mô tả phù hợp. Mô tả nên nêu thông tin quan trọng trong ảnh, không chỉ ghi “ảnh dashboard”. **snippet_type** dành cho nội dung dạng snippet; snippet có giới hạn riêng và không phù hợp để upload báo cáo hoặc file nhị phân lớn.

## 5. Gửi bytes tới upload_url

Sau khi nhận upload URL, gửi dữ liệu file bằng HTTP POST trực tiếp tới URL đó. Slack chấp nhận raw bytes hoặc multipart form data. Ví dụ raw bytes:

~~~bash
curl --location 'https://files.slack.com/upload/v1/REDACTED_UPLOAD_TICKET' \
  --header 'Content-Type: application/octet-stream' \
  --data-binary '@build/reports/notification-summary.pdf'
~~~

Response thành công thường là HTTP 200 với nội dung xác nhận như **OK - 184320**. Kiểm tra HTTP status code của bước truyền file. Nếu status khác 200, coi upload chưa thành công và không gọi bước complete với giả định file đã được tải lên đầy đủ.

Điểm quan trọng về bảo mật: request upload dữ liệu tới **upload_url** không cần gửi lại bot token. URL do Slack cấp đã chứa thông tin cho lần upload. Không thêm header Authorization chứa bot token vào request truyền file; không ghi upload URL đầy đủ vào log, exception hoặc metric vì URL này là thông tin có khả năng cấp quyền upload.

## 6. Gọi files.completeUploadExternal để hoàn tất

Sau khi upload URL trả HTTP 200, gọi **files.completeUploadExternal** bằng token có scope **files:write**. Trường **files** là mảng gồm file ID và tiêu đề tùy chọn. Để chia sẻ file trong channel, truyền **channel_id**. Có thể thêm **initial_comment** để giới thiệu file cho người nhận.

Ví dụ curl:

~~~bash
curl --location 'https://slack.com/api/files.completeUploadExternal' \
  --header "Authorization: Bearer $SLACK_BOT_TOKEN" \
  --form 'files=[{"id":"F012AB3CDE4","title":"Báo cáo thông báo"}]' \
  --form 'channel_id="C0123AB4CDE"' \
  --form 'initial_comment="Báo cáo tổng hợp đã sẵn sàng."'
~~~

Nếu **channel_id** bị bỏ qua, file được upload nhưng vẫn ở trạng thái riêng tư, không xuất hiện trong channel nào. Đây là khác biệt quan trọng giữa “đã tải file lên Slack” và “đã chia sẻ file cho người nhận”.

Response thành công có trường **ok: true** và mảng **files** chứa file đã hoàn tất. Hãy kiểm tra response này trước khi đánh dấu thông báo đã gửi.

~~~json
{
  "ok": true,
  "files": [
    {
      "id": "F012AB3CDE4",
      "title": "Báo cáo thông báo"
    }
  ]
}
~~~

Phương thức **files.completeUploadExternal** chỉ được gọi một lần cho upload ticket đó. Nếu không gọi, file và metadata sẽ bị loại bỏ. Không gọi complete nhiều lần như một cơ chế retry thông thường; khi timeout ở bước complete, hãy ghi trạng thái chưa xác định và đối soát file trước khi khởi tạo một lần upload mới.

### Chia sẻ vào thread

Có thể truyền **thread_ts** để file xuất hiện như một reply trong thread. Timestamp phải là của message cha, không phải timestamp của reply trước đó. Khi dùng **thread_ts**, chỉ chỉ định một channel. Nếu không cần thread, truyền **channel_id** để file được chia sẻ ở cấp channel.

**channels** là tham số tùy chọn khác cho danh sách channel/user nhận file, nhưng không dùng cùng cách định tuyến nhiều channel khi đang gửi vào thread. Chỉ chia sẻ file tới đích đã được allowlist và phù hợp với độ nhạy cảm của nội dung.

## 7. Tích hợp ba bước bằng Spring RestClient và Java HttpClient

Ví dụ dưới đây minh họa rõ ba request. **RestClient** gọi hai Web API endpoint; **HttpClient** truyền bytes tới upload URL. Cấu hình **slackApi** có base URL là **https://slack.com/api**. Token được inject từ secret manager hoặc biến môi trường, không đặt trong mã nguồn.

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

@Service
public class SlackFileUploader {
    private final RestClient slackApi;
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String botToken;

    public SlackFileUploader(
            RestClient.Builder restClientBuilder,
            ObjectMapper objectMapper,
            SlackProperties properties) {
        this.slackApi = restClientBuilder
            .baseUrl("https://slack.com/api")
            .build();
        this.httpClient = HttpClient.newHttpClient();
        this.objectMapper = objectMapper;
        this.botToken = properties.botToken();
    }

    public void uploadAndShare(
            Path path,
            String channelId,
            String title,
            String initialComment)
            throws IOException, InterruptedException {

        String filename = path.getFileName().toString();
        long length = Files.size(path);
        if (length <= 0) {
            throw new IllegalArgumentException("File must not be empty");
        }

        // Step 1: Ask Slack for an upload URL and file ID.
        MultiValueMap<String, String> ticketForm = new LinkedMultiValueMap<>();
        ticketForm.add("filename", filename);
        ticketForm.add("length", Long.toString(length));

        UploadTicket ticket = slackApi.post()
            .uri("/files.getUploadURLExternal")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(ticketForm)
            .retrieve()
            .body(UploadTicket.class);

        if (ticket == null || !ticket.ok()
                || ticket.uploadUrl() == null || ticket.fileId() == null) {
            throw new IOException("Slack did not return a valid upload ticket");
        }

        // Step 2: Send the raw file bytes. The upload URL does not need the bot token.
        HttpRequest uploadRequest = HttpRequest.newBuilder()
            .uri(URI.create(ticket.uploadUrl()))
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofFile(path))
            .build();

        HttpResponse<String> uploadResponse = httpClient.send(
            uploadRequest,
            HttpResponse.BodyHandlers.ofString()
        );
        if (uploadResponse.statusCode() != 200) {
            throw new IOException(
                "Slack file transfer failed with HTTP "
                    + uploadResponse.statusCode()
            );
        }

        // Step 3: Finalize and share the file in the selected channel.
        String filesJson = objectMapper.writeValueAsString(List.of(
            Map.of("id", ticket.fileId(), "title", title)
        ));

        MultiValueMap<String, String> completeForm = new LinkedMultiValueMap<>();
        completeForm.add("files", filesJson);
        completeForm.add("channel_id", channelId);
        if (initialComment != null && !initialComment.isBlank()) {
            completeForm.add("initial_comment", initialComment);
        }

        CompleteUploadResponse completed = slackApi.post()
            .uri("/files.completeUploadExternal")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(completeForm)
            .retrieve()
            .body(CompleteUploadResponse.class);

        if (completed == null || !completed.ok()) {
            String error = completed == null ? "empty response" : completed.error();
            throw new IOException("Slack could not complete file upload: " + error);
        }
    }

    public record UploadTicket(
        boolean ok,
        String error,
        @JsonProperty("upload_url") String uploadUrl,
        @JsonProperty("file_id") String fileId
    ) {}

    public record CompleteUploadResponse(
        boolean ok,
        String error,
        List<Map<String, Object>> files
    ) {}
}
~~~

**SlackProperties** là cấu hình ứng dụng đã được bind bằng **@ConfigurationProperties**. Ví dụ giả định **RestClient.Builder** và **ObjectMapper** đã được Spring cung cấp. Trong production, nên tái sử dụng một **HttpClient** được cấu hình timeout phù hợp thay vì tạo client cho từng lần upload.

Đoạn code tập trung vào đường đi thành công và các kiểm tra tối thiểu. Khi triển khai thực tế, bổ sung xử lý HTTP 429, lỗi HTTP 4xx/5xx, timeout, response body đã làm sạch và trạng thái từng bước. Không ghi **uploadUrl**, token hoặc nội dung file vào log. Không để file nguồn bị thay đổi sau khi đã tính **length** và trước khi truyền bytes.

## 8. Dùng tiện ích FilesUploadV2 của Java Slack SDK

Nếu không cần tự kiểm soát từng request, Java Slack SDK có tiện ích **filesUploadV2**. Tiện ích này bọc quy trình xin URL, truyền file và hoàn tất upload. Nó phù hợp với phần lớn ứng dụng Spring chỉ cần gửi file tới channel:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.files.FilesUploadV2Response;

import java.io.File;

MethodsClient methods = Slack.getInstance().methods(botToken);

FilesUploadV2Response response = methods.filesUploadV2(request ->
    request.file(new File("build/reports/notification-summary.pdf"))
        .filename("notification-summary.pdf")
        .title("Báo cáo thông báo")
        .channel(channelId)
        .initialComment("Báo cáo tổng hợp đã sẵn sàng.")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(
        "Slack file upload failed: " + response.getError()
    );
}
~~~

Đây là API tiện ích của Java Slack SDK; nó vẫn dựa trên luồng upload URL bên ngoài. Dùng quy trình ba bước tường minh khi cần quan sát hoặc kiểm soát riêng từng giai đoạn, chẳng hạn truyền file qua HTTP client tùy chỉnh, theo dõi upload ticket hoặc tích hợp hàng đợi. Không trộn lẫn hai cách trong cùng một lần upload.

## 9. Quản lý upload URL và file ID an toàn

**upload_url** là địa chỉ dành cho lần truyền dữ liệu tương ứng. Xem nó như một thông tin nhạy cảm: chỉ giữ trong bộ nhớ trong thời gian cần thiết, không đưa vào log, metric, trace, exception hoặc message Slack. Không gửi URL này cho frontend hoặc người nhận file.

**file_id** là định danh file trong Slack và cần được giữ đủ lâu để gọi complete. Có thể ghi file ID cùng event ID, channel ID và trạng thái upload trong kho dữ liệu của ứng dụng để phục hồi quy trình khi worker bị dừng.

Một bản ghi trạng thái có thể gồm:

| Trường | Mục đích |
|---|---|
| **eventId** | Liên kết file với sự kiện nghiệp vụ |
| **workspaceId** | Xác định workspace của credential |
| **channelId** | Đích chia sẻ dự kiến |
| **filename** | Tên file gửi lên Slack |
| **length** | Kích thước byte đã đăng ký |
| **fileId** | ID trả về từ bước lấy upload URL |
| **status** | requested, uploaded, completed hoặc failed |
| **updatedAt** | Thời điểm cập nhật trạng thái |

Không cần lưu **upload_url** lâu dài trong database. Nếu ứng dụng phải tiếp tục một công việc sau thời gian gián đoạn, hãy thiết kế trạng thái để biết ticket hiện tại còn dùng được hay cần bắt đầu một upload mới theo quy trình Slack.

## 10. Upload file vào channel hoặc thread

Việc upload bytes không quyết định người nhận. Đích chia sẻ được chọn ở bước **files.completeUploadExternal**:

- Có **channel_id**: file được chia sẻ vào channel đó.
- Không có **channel_id** hoặc **channels**: file được lưu riêng tư trong Slack và không tự xuất hiện trong cuộc trò chuyện.
- Có **thread_ts**: file được chia sẻ như reply trong thread; phải dùng timestamp của message cha và chỉ định một channel.
- Có **initial_comment**: Slack đăng lời giới thiệu cùng file.
- Có **blocks**: có thể dùng bố cục Block Kit cho message chia sẻ file; nếu truyền cả **initial_comment**, trường **blocks** bị bỏ qua.

Bot cần có quyền truy cập channel đích. Không nhận channel ID tùy ý từ request bên ngoài. Hãy ánh xạ destination key nội bộ như **support-reports** sang channel ID đã được cấu hình và cho phép.

## 11. Lỗi thường gặp

| Lỗi hoặc dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **missing_scope** | Token chưa có **files:write** | Cấp scope và cài đặt lại app/ủy quyền lại |
| **invalid_auth** hoặc **token_revoked** | Token sai, hết hiệu lực hoặc bị thu hồi | Kiểm tra secret và installation; không retry vô hạn |
| **missing_argument** | Thiếu filename hoặc length, length bằng 0 | Kiểm tra tên file và kích thước byte |
| **file_type_not_allowed** | Workspace chặn loại file | Kiểm tra chính sách loại file với admin |
| **file_upload_size_restricted** | File vượt giới hạn kích thước của workspace | Giảm kích thước hoặc dùng kho lưu trữ được phép |
| **file_uploads_disabled** | Workspace đã tắt upload | Làm việc với admin hoặc dùng kênh lưu trữ được phê duyệt |
| **storage_limit_reached** | Workspace đã đạt giới hạn lưu trữ | Kiểm tra quota và chính sách lưu trữ |
| HTTP khác 200 ở upload URL | Truyền bytes thất bại hoặc upload URL không hợp lệ | Kiểm tra file nguồn, Content-Type, length và response |
| **file_not_found** khi complete | File ID không có upload hoàn tất tương ứng | Đối chiếu file ID và kết quả bước POST |
| **not_in_channel** hoặc **no_permission** | Bot/user không có quyền vào channel đích | Mời bot hoặc chọn channel đã được cấp quyền |
| **ratelimited** | Gọi API quá nhanh | Tôn trọng header **Retry-After** |

Các lỗi **file_type_not_allowed**, **file_upload_size_restricted** và **file_uploads_disabled** thường cần thay đổi file hoặc cấu hình workspace; retry cùng request không giải quyết được nguyên nhân. Khi nhận 429, chờ theo **Retry-After** trước khi thử lại.

## 12. Retry và phục hồi theo từng giai đoạn

Ba bước có kết quả độc lập, vì vậy cần ghi nhận trạng thái riêng:

1. **URL_REQUESTED:** Slack đã cấp file ID và upload URL.
2. **BYTES_UPLOADED:** upload endpoint trả HTTP 200.
3. **UPLOAD_COMPLETED:** **files.completeUploadExternal** trả **ok: true**.

Nếu bước 1 thất bại, chưa có ticket để truyền file. Nếu bước 2 thất bại, chưa gọi complete. Nếu bước 3 thất bại, file bytes có thể đã được truyền nhưng file chưa được chia sẻ; xử lý theo response và trạng thái ticket.

Không retry mù quáng toàn bộ quy trình. Nếu timeout xảy ra sau khi Slack nhận bytes nhưng trước khi client nhận response, ứng dụng có thể không biết upload đã hoàn tất hay chưa. Ghi trạng thái **UNKNOWN** để đối soát. Không tạo nhiều file trùng chỉ vì một response bị mất.

Khi complete đã được Slack xác nhận, đánh dấu hoàn tất và không gọi complete lần nữa. Khi cần gửi một bản mới, tạo một lần upload mới với file ID mới. Dùng event ID và khóa idempotency nội bộ để worker không xử lý cùng một yêu cầu nhiều lần.

Đối với file lớn, truyền bằng stream/file publisher thay vì đọc toàn bộ file vào heap. Cấu hình timeout theo kích thước file và tốc độ mạng; giới hạn số upload đồng thời để không làm cạn bộ nhớ hoặc băng thông của ứng dụng.

## 13. Kiểm thử quy trình upload

Kiểm thử từng bước bằng HTTP mock hoặc server giả lập trước khi thử với workspace phát triển:

1. File hợp lệ trả về upload URL và file ID; ứng dụng kiểm tra **ok** và hai trường bắt buộc.
2. **length** đúng bằng kích thước byte thực tế của file.
3. Request POST tới upload URL dùng đúng bytes và Content-Type.
4. Upload endpoint trả HTTP 200 thì ứng dụng mới gọi complete.
5. Upload endpoint trả HTTP 4xx/5xx thì ứng dụng không đánh dấu file đã upload.
6. Complete truyền đúng file ID, title và channel ID.
7. Bỏ channel ID thì ứng dụng hiểu file sẽ ở trạng thái riêng tư.
8. Bot không ở channel nhận lỗi quyền và không retry vô hạn.
9. HTTP 429 được xử lý theo **Retry-After**.
10. Token không xuất hiện trong request truyền bytes, log hoặc exception.
11. Timeout ở từng bước tạo trạng thái có thể đối soát, không tự động tạo file trùng.
12. File bị chặn bởi chính sách workspace được báo lỗi rõ ràng.

Trong kiểm thử tích hợp, dùng một file giả lập nhỏ và channel sandbox. Xác nhận file xuất hiện cùng lời giới thiệu, mở được file và metadata trong Slack khớp với tên file. Không dùng file chứa token, dữ liệu khách hàng hoặc log production chưa được làm sạch.

## 14. Checklist trước khi đưa upload vào production

- [ ] Slack app có **files:write** và token thuộc đúng workspace.
- [ ] Đã kiểm tra file tồn tại, tên hợp lệ và kích thước byte chính xác.
- [ ] Đã gọi **files.getUploadURLExternal** và kiểm tra **ok**, **upload_url**, **file_id**.
- [ ] Đã POST bytes tới upload URL và xác nhận HTTP 200.
- [ ] Đã gọi **files.completeUploadExternal** đúng một lần cho ticket.
- [ ] Đã chỉ định channel hoặc thread đã được allowlist nếu cần chia sẻ.
- [ ] Đã hiểu rằng bỏ channel đích sẽ để file ở trạng thái riêng tư.
- [ ] Upload URL và bot token không xuất hiện trong log hoặc telemetry.
- [ ] Có timeout, giới hạn upload đồng thời, retry và đối soát trạng thái.
- [ ] Đã kiểm thử file type, quota, quyền channel và rate limit.
- [ ] Không còn dùng API cũ **files.upload**.

Quy trình **files.getUploadURLExternal → POST file bytes → files.completeUploadExternal** giúp ứng dụng kiểm soát rõ việc cấp URL, truyền dữ liệu và chia sẻ file. Hãy xem upload thành công ở bước truyền bytes là một trạng thái trung gian; chỉ đánh dấu file đã chia sẻ sau khi bước complete trả về thành công.

## Tài liệu Slack

- [Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Thông báo sunset files.upload và quy trình thay thế](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
