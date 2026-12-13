# Kiểm thử upload nhiều bước, timeout và lỗi hoàn tất file

## 1. Vì sao upload file cần được kiểm thử theo từng bước?

Khi gửi file vào Slack bằng Web API, ứng dụng không thực hiện một request duy nhất. Luồng upload hiện đại gồm ba bước riêng:

1. Gọi `files.getUploadURLExternal` để xin URL tải lên và `file_id`.
2. Gửi nội dung file đến URL upload mà Slack trả về.
3. Gọi `files.completeUploadExternal` để hoàn tất file và, nếu cần, chia sẻ file vào conversation.

Một lỗi ở bất kỳ bước nào cũng có thể làm file ở trạng thái chưa hoàn tất, không được chia sẻ hoặc ứng dụng không biết kết quả cuối cùng. Nếu chỉ kiểm thử trường hợp cả ba bước thành công, các tình huống timeout và retry có thể tạo file mồ côi, upload lặp hoặc chia sẻ trùng.

Với `SUPPORT_NOTIFICATION_SLACK`, bài kiểm thử phải xác nhận thứ tự gọi API, tính toàn vẹn bytes, cách xử lý lỗi theo từng giai đoạn và việc lưu trạng thái delivery. Không được đánh dấu file đã gửi chỉ vì bước upload bytes trả thành công; Slack chỉ hoàn tất luồng sau khi `files.completeUploadExternal` được xử lý thành công.

## 2. Hợp đồng của luồng upload v2

`files.upload` kiểu cũ đã được thay thế bằng quy trình upload external. Không xây mới luồng upload dựa trên method cũ. Quy trình v2 có các vai trò:

| Bước | Slack API/endpoint | Đầu vào chính | Kết quả cần lưu |
|---|---|---|---|
| Xin URL | `files.getUploadURLExternal` | `filename`, `length` theo byte | `upload_url`, `file_id` |
| Upload bytes | HTTP request đến `upload_url` | Nội dung file | HTTP outcome của upload |
| Hoàn tất/chia sẻ | `files.completeUploadExternal` | `files` chứa `file_id`, tùy chọn `channel_id`, `initial_comment` | `ok`, file metadata và trạng thái chia sẻ |

`upload_url` là URL được Slack cấp cho lần upload cụ thể. Dùng nguyên URL trả về, không tự ghép hostname hoặc đường dẫn. URL này có thể chứa thông tin cấp quyền tạm thời; không ghi nó vào log hoặc trả về cho client.

Bot token được dùng khi gọi Slack Web API ở bước xin URL và hoàn tất file. URL upload là endpoint riêng được trả về trong response; không tự động gắn bot token vào request upload bytes. Tách HTTP client có Authorization header khỏi HTTP client upload để tránh gửi token đến host khác.

## 3. Request và response của `files.getUploadURLExternal`

Request cần có tên file và kích thước file tính bằng byte:

```http
POST https://slack.com/api/files.getUploadURLExternal
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "filename": "incident-report.pdf",
  "length": 48231
}
```

Response thành công có dạng:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/example-upload-token",
  "file_id": "F012ABCDEF"
}
```

Các điểm cần xác minh:

- `ok` phải là Boolean `true`.
- `upload_url` phải tồn tại và là HTTPS URL hợp lệ.
- `file_id` phải tồn tại, không rỗng.
- `length` gửi lên phải bằng số byte thực tế sẽ upload, không phải số ký tự của tên file hay nội dung text.
- `filename` phải được chuẩn hóa và không chứa đường dẫn máy tính hoặc dữ liệu nhạy cảm.

Nếu response có `ok: false`, không chuyển sang upload. Ghi error code đã chuẩn hóa và xử lý theo nhóm lỗi. Nếu HTTP request timeout và không biết Slack đã tạo upload slot hay chưa, lưu trạng thái chưa xác định để đối soát hoặc khởi tạo attempt mới theo chính sách; không giả định request chưa được Slack xử lý.

## 4. Upload bytes đến `upload_url`

Sau khi nhận URL, ứng dụng gửi nội dung file đến URL đó bằng HTTP POST theo hợp đồng upload của Slack. Ví dụ cURL thường dùng multipart field `file`:

```bash
curl -X POST \
  -F "file=@incident-report.pdf" \
  "${UPLOAD_URL}"
```

Request upload bytes khác với request gọi Web API: không gửi JSON `channel`, không gọi `/api/files.upload`, và không thêm bot token vào header upload URL trừ khi tài liệu của endpoint cụ thể yêu cầu. Hãy làm theo đúng contract trả về từ Slack và giữ nguyên bytes của file.

Khi kiểm thử, xác minh:

- Request được gửi đến đúng `upload_url` trả về ở bước 1.
- Form có field `file` và filename mong đợi.
- Nội dung bytes khớp file nguồn.
- Kích thước bytes thực tế khớp `length` đã đăng ký.
- Không có Authorization header chứa bot token trên upload request.
- Chỉ coi upload thành công khi HTTP status và response body của upload endpoint thể hiện thành công theo contract hiện hành.

Không gọi `files.completeUploadExternal` nếu upload chưa được xác nhận thành công.

### Ví dụ adapter upload bằng Spring `WebClient`

Đối với file nhỏ đã có trong bộ nhớ, adapter có thể gửi multipart field `file` như sau:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.http.client.MultipartBodyBuilder;

public final class WebClientFileBytesUploader implements FileBytesUploader {
    private final WebClient uploadClient;

    public WebClientFileBytesUploader(WebClient uploadClient) {
        this.uploadClient = uploadClient;
    }

    @Override
    public UploadResult upload(String uploadUrl, String filename, byte[] bytes) {
        URI uri = URI.create(uploadUrl);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Slack upload URL must use HTTPS");
        }

        ByteArrayResource filePart = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return filename;
            }
        };

        MultipartBodyBuilder multipart = new MultipartBodyBuilder();
        multipart.part("file", filePart)
            .contentType(MediaType.APPLICATION_OCTET_STREAM);

        ResponseEntity<String> response = uploadClient.post()
            .uri(uri)
            .contentType(MediaType.MULTIPART_FORM_DATA)
            .body(BodyInserters.fromMultipartData(multipart.build()))
            .exchangeToMono(clientResponse -> clientResponse.toEntity(String.class))
            .block(Duration.ofSeconds(30));

        if (response == null) {
            throw new UploadTimeoutException("upload_response_missing");
        }
        return new UploadResult(
            response.getStatusCode().value(),
            response.getStatusCode().is2xxSuccessful()
        );
    }
}
```

Đoạn code minh họa cho file nhỏ; import có thể được IDE tối ưu theo phiên bản Spring. Trong cấu hình, `uploadClient` phải là WebClient riêng, không có filter tự động thêm `Authorization: Bearer ...`. Dùng `Resource`/stream có thể đọc lại cho file lớn để tránh giữ toàn bộ nội dung trong heap. `UploadTimeoutException` là exception của ứng dụng; nếu timeout xảy ra sau khi request đã gửi, trạng thái phải là `UPLOAD_UNKNOWN`.

## 5. Hoàn tất file bằng `files.completeUploadExternal`

Sau khi upload bytes thành công, gọi API hoàn tất bằng `file_id` nhận từ bước đầu. Nếu muốn chia sẻ vào channel, truyền `channel_id` đã được resolver cho phép:

```http
POST https://slack.com/api/files.completeUploadExternal
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "files": [
    {
      "id": "F012ABCDEF",
      "title": "Báo cáo incident"
    }
  ],
  "channel_id": "C012ABCDEF",
  "initial_comment": "Báo cáo điều tra đã sẵn sàng."
}
```

`files` là danh sách file đã upload, mỗi phần tử tham chiếu `id` và có thể có `title`. Có thể hoàn tất nhiều file trong cùng request theo contract của method. `channel_id` và `initial_comment` được dùng khi cần chia sẻ file vào conversation cùng lời nhắn.

Ví dụ response thành công được rút gọn:

```json
{
  "ok": true,
  "files": [
    {
      "id": "F012ABCDEF",
      "name": "incident-report.pdf",
      "title": "Báo cáo incident",
      "size": 48231
    }
  ]
}
```

Chỉ chuyển delivery sang `COMPLETED` hoặc `SHARED` sau khi xác minh `ok: true` và file ID trong response khớp file đang xử lý. Nếu không chỉ định conversation, file có thể được hoàn tất ở trạng thái riêng tư theo hành vi Slack; không giả định file tự động xuất hiện trong channel.

### Ví dụ gửi request hoàn tất bằng WebClient

Phần Web API có thể dùng client cố định base URL Slack và gắn bot token ở client này:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public JsonNode completeUpload(
        WebClient slackApiClient,
        String botToken,
        String fileId,
        String title,
        String channelId,
        String initialComment) {

    Map<String, Object> file = Map.of("id", fileId, "title", title);
    Map<String, Object> body = new LinkedHashMap<>();
    body.put("files", List.of(file));
    if (channelId != null && !channelId.isBlank()) {
        body.put("channel_id", channelId);
    }
    if (initialComment != null && !initialComment.isBlank()) {
        body.put("initial_comment", initialComment);
    }

    JsonNode response = slackApiClient.post()
        .uri("/files.completeUploadExternal")
        .headers(headers -> headers.setBearerAuth(botToken))
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(body)
        .retrieve()
        .bodyToMono(JsonNode.class)
        .block(Duration.ofSeconds(15));

    if (response == null || !response.path("ok").asBoolean(false)) {
        String error = response == null ? "empty_response"
            : response.path("error").asText("unknown_error");
        throw new SlackApiRejectedException(error);
    }
    return response;
}
```

Đây là method minh họa cần đặt trong một class có cấu hình `slackApiClient` với base URL `https://slack.com/api`. `SlackApiRejectedException` là exception của ứng dụng. Production code cần phân biệt HTTP 429/5xx, timeout và response `ok: false`; không biến mọi lỗi thành cùng một exception có thể retry. Không dùng client có bearer-token filter để gửi đến `upload_url`.

## 6. Phân biệt ba loại kết quả

Không gộp trạng thái của ba bước thành một cờ `uploaded`:

| Trạng thái | Ý nghĩa | Có thể chia sẻ trong channel chưa? |
|---|---|---|
| `URL_RESERVED` | Slack đã cấp `file_id` và `upload_url` | Chưa |
| `BYTES_UPLOADED` | Upload endpoint xác nhận nhận bytes | Chưa |
| `COMPLETED_PRIVATE` | Slack đã hoàn tất file nhưng không gắn channel | Không có nghĩa đã chia sẻ channel |
| `SHARED` | Slack hoàn tất file và chấp nhận chia sẻ vào channel | Có, theo response/API contract |
| `UNKNOWN` | Timeout/mất response khiến kết quả một bước chưa xác định | Chưa được phép giả định |
| `FAILED` | Bước thất bại rõ ràng và không thể tiếp tục attempt hiện tại | Không |

Nếu sản phẩm chỉ cần upload file riêng tư, trạng thái hoàn tất có thể khác `SHARED`. Hãy dùng tên trạng thái phản ánh đúng use case. Không đánh dấu `SHARED` chỉ vì Slack trả `ok: true` cho bước upload bytes.

## 7. State machine cho upload nhiều bước

Một state machine ứng dụng có thể biểu diễn từng giai đoạn:

```mermaid
stateDiagram-v2
    [*] --> REQUESTING_URL
    REQUESTING_URL --> URL_RESERVED: getUploadURLExternal ok
    REQUESTING_URL --> FAILED: API reject
    REQUESTING_URL --> UNKNOWN: timeout
    URL_RESERVED --> UPLOADING: start upload
    UPLOADING --> BYTES_UPLOADED: upload confirmed
    UPLOADING --> FAILED: definite upload error
    UPLOADING --> UPLOAD_UNKNOWN: timeout / connection lost
    UPLOAD_UNKNOWN --> BYTES_UPLOADED: reconcile upload success
    UPLOAD_UNKNOWN --> UPLOADING: retry same upload if still valid
    BYTES_UPLOADED --> COMPLETING: call completeUploadExternal
    COMPLETING --> SHARED: ok and channel share confirmed
    COMPLETING --> COMPLETED_PRIVATE: ok without channel
    COMPLETING --> COMPLETION_REJECTED: definitive API error
    COMPLETING --> COMPLETION_UNKNOWN: timeout
    COMPLETION_UNKNOWN --> SHARED: reconcile share exists
    COMPLETION_UNKNOWN --> COMPLETED_PRIVATE: reconcile private file
    COMPLETION_UNKNOWN --> COMPLETING: retry only when safe
```

State machine thực tế có thể có `CANCELLED`, `QUARANTINED` hoặc `CLEANUP_PENDING`. Mỗi lần chuyển trạng thái phải được lưu bền vững cùng timestamp, attempt number và error code. Không dùng trạng thái của một bước để suy ra bước kế tiếp đã thành công.

## 8. Lưu attempt và trạng thái từng file

Với file upload, nên lưu một bản ghi cho file và một bản ghi attempt cho từng giai đoạn hoặc lần thử. Ví dụ schema tối giản:

```sql
CREATE TABLE slack_file_upload (
    upload_id          UUID PRIMARY KEY,
    delivery_id        UUID NOT NULL,
    workspace_id       VARCHAR(80) NOT NULL,
    channel_id         VARCHAR(80),
    filename           VARCHAR(255) NOT NULL,
    content_length     BIGINT NOT NULL,
    content_sha256     VARCHAR(64) NOT NULL,
    slack_file_id      VARCHAR(80),
    status             VARCHAR(32) NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL,
    completed_at       TIMESTAMPTZ,
    shared_at          TIMESTAMPTZ,
    last_error_code    VARCHAR(120)
);

CREATE TABLE slack_file_upload_attempt (
    attempt_id         UUID PRIMARY KEY,
    upload_id          UUID NOT NULL REFERENCES slack_file_upload(upload_id),
    stage              VARCHAR(32) NOT NULL,
    attempt_number     INTEGER NOT NULL,
    started_at         TIMESTAMPTZ NOT NULL,
    finished_at        TIMESTAMPTZ,
    outcome            VARCHAR(32),
    http_status        INTEGER,
    slack_error_code   VARCHAR(120)
);
```

Không lưu `upload_url` lâu dài nếu không cần đối soát ngay; đây là URL tạm thời có thể mang quyền upload. Nếu buộc phải lưu tạm, mã hóa ở rest, giới hạn quyền đọc và đặt TTL/xóa sau khi hoàn tất. Không lưu bot token trong bảng upload.

Lưu `content_length` và hash như SHA-256 giúp kiểm tra tính toàn vẹn file trước khi upload và khi retry. Với file lớn, tính hash theo stream thay vì đọc toàn bộ vào memory.

## 9. Kiểm thử thứ tự gọi API

Happy-path test phải xác nhận đúng thứ tự:

1. Gọi `files.getUploadURLExternal` với filename và length.
2. Lấy `upload_url` và `file_id` từ response.
3. Upload đúng bytes tới URL đó.
4. Chỉ sau khi upload thành công mới gọi `files.completeUploadExternal`.
5. Complete request chứa đúng `file_id`, title và channel nếu cần share.
6. Response complete có `ok: true` và file ID phù hợp.
7. Delivery lưu trạng thái cuối và tham chiếu file.

Kiểm tra số lần gọi của từng stage. Trong happy path, mỗi file có một lần xin URL, một lần upload thành công và một lần complete. Nếu upload fail, số lần complete phải bằng 0. Nếu xin URL fail, upload và complete đều không được gọi.

## 10. Tạo test double cho ba stage

Tách orchestration khỏi HTTP client giúp unit test không cần Slack thật:

```java
public interface SlackFileApi {
    UploadSlot requestUploadUrl(String filename, long length);
    CompletedFile completeUpload(String fileId, String title,
                                 String channelId, String initialComment);
}

public interface FileBytesUploader {
    UploadResult upload(String uploadUrl, String filename, byte[] bytes);
}

public record UploadSlot(String fileId, String uploadUrl) {}
public record UploadResult(int httpStatus, boolean successful) {}
public record CompletedFile(String fileId, boolean shared) {}
```

Các interface và record trên là abstraction của ứng dụng, không phải class có sẵn trong Slack SDK. Unit test có thể mock `SlackFileApi` và `FileBytesUploader` để mô phỏng thành công, lỗi hoặc timeout tại đúng stage.

Orchestrator cần có trách nhiệm chuyển trạng thái sau mỗi bước và ghi attempt. Không để test double tự cập nhật trạng thái thay cho code production; nếu làm vậy, test sẽ không kiểm tra được orchestration thật.

## 11. Ví dụ orchestrator Java

Một skeleton đồng bộ minh họa trình tự:

```java
public class SlackFileUploadService {
    private final SlackFileApi slackFileApi;
    private final FileBytesUploader uploader;
    private final FileUploadRepository repository;

    public SlackFileUploadService(
            SlackFileApi slackFileApi,
            FileBytesUploader uploader,
            FileUploadRepository repository) {
        this.slackFileApi = slackFileApi;
        this.uploader = uploader;
        this.repository = repository;
    }

    public CompletedFile uploadAndShare(
            UUID uploadId,
            String filename,
            byte[] bytes,
            String channelId,
            String comment) {

        repository.markRequestingUrl(uploadId);
        UploadSlot slot = slackFileApi.requestUploadUrl(filename, bytes.length);
        repository.recordFileId(uploadId, slot.fileId());
        repository.markUrlReserved(uploadId);

        repository.markUploading(uploadId);
        UploadResult upload = uploader.upload(slot.uploadUrl(), filename, bytes);
        if (!upload.successful()) {
            repository.markUploadFailed(uploadId, upload.httpStatus());
            throw new FileUploadFailedException("upload_stage_failed");
        }
        repository.markBytesUploaded(uploadId);

        repository.markCompleting(uploadId);
        try {
            CompletedFile completed = slackFileApi.completeUpload(
                slot.fileId(), filename, channelId, comment
            );
            repository.markCompleted(uploadId, completed.shared());
            return completed;
        } catch (SlackApiRejectedException rejected) {
            repository.markCompletionRejected(uploadId, rejected.getCode());
            throw rejected;
        } catch (CompletionUnknownException unknown) {
            repository.markCompletionUnknown(uploadId, unknown.getMessage());
            throw unknown;
        }
    }
}
```

`FileUploadRepository` và các exception là thành phần do ứng dụng định nghĩa. Code rút gọn này thể hiện thứ tự, chưa bao gồm transaction, retry, timeout hoặc kết quả chưa xác định. Trong production, mỗi lần gọi API phải ghi attempt và phân loại exception trước khi quyết định chuyển trạng thái.

Không giữ transaction database mở qua ba request mạng. Mỗi lần chuyển trạng thái nên commit riêng để process restart có thể tiếp tục từ bước gần nhất đã xác nhận.

## 12. Kiểm thử happy path bằng Mockito

Ví dụ JUnit 5 và Mockito kiểm tra thứ tự stage ở mức orchestration:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.mockito.Mockito;

class SlackFileUploadServiceTest {
    @Test
    void uploadsBytesBeforeCompletingFile() {
        SlackFileApi api = Mockito.mock(SlackFileApi.class);
        FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
        FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

        when(api.requestUploadUrl("report.pdf", 4))
            .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
        when(uploader.upload(
                "https://files.slack.test/upload/abc", "report.pdf", new byte[]{1, 2, 3, 4}))
            .thenReturn(new UploadResult(200, true));
        when(api.completeUpload("F123", "report.pdf", "C123", "Report ready"))
            .thenReturn(new CompletedFile("F123", true));

        SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);
        CompletedFile result = service.uploadAndShare(
            UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
        );

        assertEquals("F123", result.fileId());
        assertEquals(true, result.shared());

        InOrder order = inOrder(api, uploader);
        order.verify(api).requestUploadUrl("report.pdf", 4);
        order.verify(uploader).upload(
            "https://files.slack.test/upload/abc", "report.pdf", new byte[]{1, 2, 3, 4}
        );
        order.verify(api).completeUpload("F123", "report.pdf", "C123", "Report ready");
        verify(repository).markBytesUploaded(Mockito.any());
    }
}
```

Đây là ví dụ minh họa; thêm import `UUID`, khai báo repository methods và exception theo package của dự án. Test xác nhận orchestration gọi đủ ba stage theo đúng thứ tự. Test riêng cần xác nhận state transition và nội dung request thực tế ở HTTP adapter.

## 13. Kiểm thử lỗi xin upload URL

Khi `files.getUploadURLExternal` trả `ok: false` hoặc lỗi HTTP rõ ràng:

- Ghi stage `REQUEST_URL` cùng error code.
- Không gọi upload endpoint.
- Không gọi `files.completeUploadExternal`.
- Không lưu `file_id` giả hoặc `upload_url` rỗng.
- Phân loại lỗi cấu hình, scope, file length hoặc lỗi tạm thời.

Các test nên có:

| Kịch bản | Kết quả mong đợi |
|---|---|
| `ok: false`, `missing_scope` | Dừng, trạng thái lỗi quyền, không upload |
| `ok: false`, lỗi tham số | Dừng, không retry payload không đổi |
| HTTP 429 | Tôn trọng `Retry-After` trước khi thử lại theo policy |
| HTTP 5xx | Có thể retry có giới hạn theo policy |
| Timeout, không biết Slack đã tạo slot chưa | `REQUEST_URL_UNKNOWN`, không giả định đã có `file_id` |
| Response `ok: true` nhưng thiếu `file_id` hoặc `upload_url` | Lỗi response contract, không upload |

Nếu timeout ở bước này, Slack có thể đã tạo file slot nhưng response bị mất. Một lần thử mới có thể tạo slot khác. Ghi attempt cũ là `UNKNOWN`, không ghi đè dữ liệu và không đánh dấu thất bại cuối cùng nếu chưa đối soát. Nếu không có cách tra cứu slot vì chưa nhận `file_id`, có thể tạo attempt mới theo chính sách retry nhưng phải chấp nhận khả năng có upload slot mồ côi và có quy trình cleanup/retention phù hợp.

## 14. Kiểm thử lỗi upload bytes

Upload bytes có thể lỗi do timeout, connection reset, HTTP status không thành công, file size không khớp hoặc URL upload không còn hợp lệ.

Kiểm tra:

- Không gọi complete nếu upload chưa được xác nhận.
- Không thay đổi `file_id` trong cùng attempt chỉ vì upload lỗi.
- Không ghi file thành `SHARED` hoặc `COMPLETED`.
- Ghi HTTP status và nhóm lỗi đã chuẩn hóa.
- Không log URL upload hoặc bytes của file.
- Chỉ retry theo khả năng của upload endpoint và thời hạn URL; không tạo vòng lặp vô hạn.

Nếu upload timeout, server có thể đã nhận đủ bytes nhưng response bị mất. Đây là `UPLOAD_UNKNOWN`, không phải chắc chắn `UPLOAD_FAILED`. Nếu URL vẫn hợp lệ và hợp đồng endpoint cho phép gửi lại cùng nội dung, có thể retry upload cùng `file_id` và bytes; nếu không thể xác minh, tạo attempt mới theo quy trình cleanup và reconciliation. Không gọi complete cho đến khi có bằng chứng upload đã thành công.

## 15. Kiểm thử lỗi `files.completeUploadExternal`

Đây là bước quyết định file có được hoàn tất và chia sẻ hay không. Các trường hợp cần kiểm thử:

| Kịch bản | Hành vi mong đợi |
|---|---|
| `ok: true`, file ID đúng | Chuyển `COMPLETED` hoặc `SHARED` theo channel |
| `ok: false`, `not_in_channel` | Ghi lỗi quyền channel; không đánh dấu shared |
| `ok: false`, `missing_scope` | Ghi lỗi scope; yêu cầu sửa installation |
| `ok: false`, file ID không hợp lệ | Dừng attempt và điều tra upload state |
| HTTP 429 | Chờ theo `Retry-After`; xem xét semantics của completion trước khi retry |
| HTTP 5xx | Ghi outcome; nếu không rõ Slack đã hoàn tất chưa, đối soát trước retry |
| Timeout sau khi gửi request | `COMPLETION_UNKNOWN`; không gọi lại mù |
| Response `ok: true` nhưng file không nằm trong kết quả mong đợi | Không xác nhận shared; đối soát file metadata |

Không coi upload bytes thành công là đủ để báo file đã chia sẻ. Khi complete trả lỗi, giữ trạng thái file đã upload nhưng chưa hoàn tất để có thể xử lý tiếp mà không tải bytes lại nếu không cần.

## 16. Timeout và kết quả chưa xác định

Timeout khác với lỗi từ chối rõ ràng. Khi client timeout, ứng dụng không biết Slack đã nhận và xử lý request đến đâu. Với upload nhiều bước, phải xác định timeout xảy ra ở stage nào:

| Stage | Rủi ro khi response bị mất | Hướng xử lý |
|---|---|---|
| `getUploadURLExternal` | Slack có thể đã tạo slot nhưng ứng dụng chưa nhận `file_id` | Ghi `REQUEST_URL_UNKNOWN`; retry có giới hạn và theo dõi slot mồ côi |
| Upload bytes | Slack có thể đã nhận một phần hoặc toàn bộ bytes | Ghi `UPLOAD_UNKNOWN`; xác minh/retry cùng slot nếu contract cho phép |
| `completeUploadExternal` | File có thể đã được hoàn tất/chia sẻ nhưng response bị mất | Ghi `COMPLETION_UNKNOWN`; tra cứu file/share trước khi gọi lại |

Không biến mọi timeout thành `FAILED` và cũng không biến chúng thành `RETRY_NOW`. Dùng trạng thái `UNKNOWN` để biểu thị ứng dụng cần đối soát.

## 17. Đối soát sau timeout ở bước hoàn tất

Khi `files.completeUploadExternal` timeout, Slack có thể đã hoàn tất file và chia sẻ vào channel. Gọi lại ngay có thể tạo lỗi do thao tác hoàn tất đã được thực hiện hoặc làm phức tạp trạng thái delivery.

Quy trình đối soát:

1. Giữ nguyên `file_id`, `channel_id`, attempt ID và trạng thái `COMPLETION_UNKNOWN`.
2. Dùng `files.info` với `file_id` nếu token có quyền phù hợp để đọc metadata file.
3. Kiểm tra file có tồn tại, metadata có khớp và phần chia sẻ có chứa channel đích hay không.
4. Nếu xác nhận file đã share đúng channel, cập nhật `SHARED` và lưu metadata.
5. Nếu file đã hoàn tất nhưng không share đúng channel, không giả định complete cũ có thể chạy lại; chọn hành động tiếp theo theo contract API và quyền file.
6. Nếu không tìm thấy file hoặc không thể xác định kết quả, giữ trạng thái chưa xác định và đưa vào retry/reconciliation queue có giới hạn.

`files.info` là một nguồn đối chiếu metadata; schema chia sẻ có thể khác theo loại conversation và quyền truy cập. Nếu không đủ bằng chứng để xác nhận channel, có thể cần đối chiếu message/file event hoặc conversation history theo kiến trúc. Không suy ra thành công chỉ từ việc `file_id` tồn tại.

## 18. Kiểm thử không gọi complete khi upload thất bại

Đây là một invariant quan trọng: Slack không được yêu cầu hoàn tất file khi ứng dụng chưa xác nhận upload bytes thành công.

Ví dụ test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void doesNotCompleteWhenBytesUploadFails() {
    SlackFileApi api = Mockito.mock(SlackFileApi.class);
    FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
    FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

    when(api.requestUploadUrl("report.pdf", 4))
        .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
    when(uploader.upload(Mockito.anyString(), Mockito.anyString(), Mockito.any()))
        .thenReturn(new UploadResult(500, false));

    SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);

    assertThrows(FileUploadFailedException.class, () -> service.uploadAndShare(
        UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
    ));

    verify(api, never()).completeUpload(Mockito.anyString(), Mockito.anyString(),
        Mockito.anyString(), Mockito.anyString());
    verify(repository).markUploadFailed(Mockito.any(), Mockito.eq(500));
}
```

Test này kiểm tra điều kiện dừng tại stage upload. Trong production, `UploadResult` nên có thêm error category và retryability thay vì chỉ dựa trên status integer.

## 19. Kiểm thử lỗi hoàn tất và không đánh dấu shared

Khi complete bị từ chối rõ ràng, bytes vẫn đã upload nhưng file chưa được xác nhận hoàn tất. Test cần chứng minh ứng dụng lưu lỗi đúng stage và không chuyển trạng thái sang `SHARED`:

```java
@Test
void recordsCompletionRejectionWithoutMarkingFileShared() {
    SlackFileApi api = Mockito.mock(SlackFileApi.class);
    FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
    FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

    when(api.requestUploadUrl("report.pdf", 4))
        .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
    when(uploader.upload(Mockito.anyString(), Mockito.anyString(), Mockito.any()))
        .thenReturn(new UploadResult(200, true));
    when(api.completeUpload("F123", "report.pdf", "C123", "Report ready"))
        .thenThrow(new SlackApiRejectedException("not_in_channel"));

    SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);

    assertThrows(SlackApiRejectedException.class, () -> service.uploadAndShare(
        UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
    ));

    verify(repository).markBytesUploaded(Mockito.any());
    verify(repository).markCompletionRejected(Mockito.any(), Mockito.eq("not_in_channel"));
    verify(repository, never()).markCompleted(Mockito.any(), Mockito.anyBoolean());
}
```

`SlackApiRejectedException` trong ví dụ có accessor `getCode()` và constructor nhận error code; bổ sung theo implementation thực tế. `FileUploadRepository` cần method `markCompletionRejected` và `markCompletionUnknown` để ghi outcome riêng.

## 20. Kiểm thử timeout sau khi complete đã được gửi

Timeout ở bước cuối cần test riêng vì Slack có thể đã hoàn tất và share file. Giả lập `CompletionUnknownException` và xác nhận service giữ trạng thái cần đối soát:

```java
@Test
void recordsUnknownWhenCompletionResponseTimesOut() {
    SlackFileApi api = Mockito.mock(SlackFileApi.class);
    FileBytesUploader uploader = Mockito.mock(FileBytesUploader.class);
    FileUploadRepository repository = Mockito.mock(FileUploadRepository.class);

    when(api.requestUploadUrl("report.pdf", 4))
        .thenReturn(new UploadSlot("F123", "https://files.slack.test/upload/abc"));
    when(uploader.upload(Mockito.anyString(), Mockito.anyString(), Mockito.any()))
        .thenReturn(new UploadResult(200, true));
    when(api.completeUpload("F123", "report.pdf", "C123", "Report ready"))
        .thenThrow(new CompletionUnknownException("complete_response_timeout"));

    SlackFileUploadService service = new SlackFileUploadService(api, uploader, repository);

    assertThrows(CompletionUnknownException.class, () -> service.uploadAndShare(
        UUID.randomUUID(), "report.pdf", new byte[]{1, 2, 3, 4}, "C123", "Report ready"
    ));

    verify(repository).markCompletionUnknown(Mockito.any(),
        Mockito.eq("complete_response_timeout"));
    verify(repository, never()).markCompleted(Mockito.any(), Mockito.anyBoolean());
}
```

Test không được xác nhận delivery là thất bại cuối cùng hoặc gọi lại complete tự động. Worker reconciliation sẽ tra cứu `file_id` và trạng thái share trước khi quyết định bước tiếp theo.

## 19. Kiểm thử HTTP contract bằng MockWebServer hoặc WireMock

Unit test với mock interface không chứng minh HTTP adapter serialize request đúng. Hãy thêm contract test với HTTP server giả lập để kiểm tra ba endpoint.

Thiết lập server giả:

- Route `/api/files.getUploadURLExternal` trả JSON `ok: true`, upload URL và file ID.
- Route upload URL nhận multipart form field `file`, kiểm tra filename và bytes.
- Route `/api/files.completeUploadExternal` kiểm tra `files[0].id`, title, channel và initial comment rồi trả response hoàn tất.

Các assertion quan trọng:

1. Web API request có Bearer token và JSON content type.
2. `length` bằng số byte thực tế.
3. Upload request gửi đến URL nhận từ response, không phải endpoint tự ghép.
4. Upload multipart chứa đúng bytes và filename.
5. Upload request không mang Authorization header của bot.
6. Complete request chứa đúng `file_id` đã nhận từ bước 1.
7. Complete request chỉ được gửi sau upload success.
8. Slack API response `ok: false` được phân loại đúng dù HTTP status là 200.
9. HTTP timeout được ánh xạ thành trạng thái `UNKNOWN` phù hợp với stage.

Với URL upload có host khác Slack Web API, MockWebServer có thể dùng base URL của server giả trong test. Không hard-code host test vào code production; truyền URL từ response API.

## 20. Kiểm thử bytes và file metadata

Không chỉ kiểm tra file ID. Một file có thể được upload thành công nhưng bytes sai hoặc metadata không khớp.

Các kiểm thử nên bao gồm:

- Byte length trong request xin URL bằng chính xác `byte[].length` hoặc kích thước stream đã tính.
- Hash SHA-256 trước upload bằng hash của bytes được gửi.
- File rỗng được xử lý theo chính sách rõ ràng; không vô tình gửi length âm hoặc thiếu.
- Filename không chứa path traversal như `../../secret.txt`.
- Tên Unicode được giữ đúng encoding.
- MIME type phù hợp với nội dung hoặc được xác định từ nguồn đáng tin cậy.
- Kích thước vượt giới hạn ứng dụng bị từ chối trước khi xin upload URL.
- Content không được thay đổi giữa lúc tính length/hash và lúc upload.
- Nếu file lấy từ stream, test stream đóng đúng cách và xử lý lỗi đọc giữa chừng.

Với file lớn, tránh giữ toàn bộ bytes trong heap. Dùng file tạm được kiểm soát hoặc stream có thể đọc lại, tính length/hash trong giai đoạn chuẩn bị và dùng cùng nguồn nội dung cho upload retry.

## 21. Kiểm thử timeout với thời gian giới hạn

Mỗi stage nên có timeout riêng vì endpoint Web API và upload endpoint có đặc điểm khác nhau:

- Timeout xin URL.
- Timeout upload bytes.
- Timeout hoàn tất file.
- Timeout đọc response body.
- Timeout tổng của workflow.

Timeout tổng không nên khiến một stage bị hủy sau khi Slack đã có thể thực hiện side effect mà ứng dụng không ghi nhận. Khi cancellation xảy ra, lưu attempt outcome là chưa xác định nếu không biết server đã xử lý đến đâu.

Trong test, dùng mock server trì hoãn response ở từng route. Xác nhận:

1. Timeout xảy ra đúng stage đã cấu hình.
2. Các stage sau không được gọi khi stage trước chưa xác nhận.
3. Delivery được lưu trạng thái `UNKNOWN` thay vì `SHARED` hoặc `FAILED` sai nghĩa.
4. Retry không bắt đầu trước khi policy cho phép.
5. Request timeout không để worker thread hoặc connection bị giữ vô hạn.

Không dùng `Thread.sleep` dài để tạo timeout trong unit test. Dùng mock server delay có kiểm soát, fake clock cho lịch retry và timeout ngắn trong test.

## 22. Kiểm thử lỗi hoàn tất file và quyền channel

Các lỗi ở bước complete thường liên quan quyền hoặc trạng thái file:

- Bot không ở trong channel hoặc không có quyền share file.
- Token thiếu scope `files:write` hoặc scope cần thiết theo loại thao tác.
- Channel ID không tồn tại hoặc không thuộc workspace installation.
- File ID không thuộc upload attempt đang xử lý.
- File đã được hoàn tất hoặc trạng thái file không còn phù hợp.
- Workspace policy không cho phép chia sẻ file vào conversation.

Test phải xác nhận error code được lưu mà không chứa token. Lỗi quyền không nên retry nguyên trạng. Khi scope hoặc membership được sửa, có thể chạy lại bước phù hợp theo trạng thái file; không upload lại bytes nếu file đã upload thành công và Slack vẫn giữ file ID hợp lệ.

Không dùng một channel production để thử `not_in_channel` hoặc lỗi chia sẻ. Dùng workspace thử nghiệm và bot installation có quyền giới hạn.

## 23. Kiểm thử nhiều file trong một lần hoàn tất

Slack cho phép gửi danh sách file đã upload trong `files.completeUploadExternal` theo contract method. Nếu sản phẩm cần chia sẻ nhiều file cùng lúc, kiểm thử các điều kiện:

- Mỗi file có một upload slot/file ID riêng.
- Tất cả file bytes cần chia sẻ đã upload thành công trước khi gọi complete batch.
- `files` array chứa đúng ID và title, không thiếu hoặc trùng ID.
- Nếu một file upload fail, policy quyết định dừng cả batch hay hoàn tất phần thành công; quyết định phải rõ và được test.
- Không đánh dấu cả batch `SHARED` nếu response không xác nhận các file mong đợi.
- Khi timeout complete batch, đối soát từng file ID và trạng thái share.

Nếu cần tính nguyên tử ở cấp nghiệp vụ, không giả định Slack hoàn tất mọi file theo transaction database của ứng dụng. Ghi trạng thái theo từng file và có batch ID để có thể xử lý phần thành công/phần lỗi.

## 24. Kiểm thử cleanup file upload dở dang

Lỗi giữa bước upload và complete có thể để lại file slot hoặc file chưa được chia sẻ. Cần có chính sách cleanup phù hợp:

- Ghi lại `file_id` nếu đã nhận được.
- Đặt tuổi tối đa cho upload chưa hoàn tất.
- Đưa các file ở `UPLOAD_UNKNOWN` hoặc `BYTES_UPLOADED` quá lâu vào reconciliation queue.
- Nếu xác nhận file không cần giữ và API/quyền cho phép, dùng `files.delete` để xóa file mồ côi.
- Không xóa file khi trạng thái complete/share còn chưa xác định.
- Ghi audit cleanup và giữ error code.

Không xóa file chỉ vì worker restart hoặc một request timeout. Có thể Slack đã hoàn tất file trong khi ứng dụng mất response. Reconcile trước khi cleanup.

## 25. Idempotency và chống chia sẻ trùng

Upload file có side effect ở nhiều bước. Database idempotency key có thể ngăn tạo nhiều delivery logic, nhưng không tự làm cho ba request Slack exactly-once.

Một delivery nên có:

- `delivery_id` nội bộ ổn định.
- `upload_id` cho từng file.
- `attempt_id` cho từng lần gọi ở từng stage.
- `file_id` do Slack cấp.
- `channel_id` dự định share.
- Hash và length của file.
- Trạng thái từng stage.

Khi retry, tiếp tục từ stage cuối cùng đã xác nhận nếu API contract cho phép. Nếu complete timeout, đối soát file ID và channel share trước khi tạo attempt complete mới. Không tạo một upload slot mới và gửi lại toàn bộ file chỉ vì không nhận được response của bước cuối.

## 26. Kiểm thử bảo mật file

File upload là đường đưa dữ liệu ra khỏi ứng dụng. Trước khi gửi:

- Xác minh caller có quyền gửi file.
- Kiểm tra destination/channel nằm trong allowlist.
- Xác minh audience được phép xem file.
- Kiểm tra kích thước, loại file và chính sách nội dung.
- Quét malware nếu hệ thống có yêu cầu.
- Loại bỏ credential, secret, dữ liệu cá nhân hoặc nội dung không được phép chia sẻ.
- Chuẩn hóa filename và không đưa đường dẫn máy chủ vào Slack.
- Không log bytes, token, upload URL hoặc nội dung nhạy cảm.
- Dùng TLS và giới hạn thời gian upload.

Kiểm thử rằng bot token chỉ xuất hiện trong request Web API. Upload URL cần được bảo vệ như credential tạm thời. Nếu dùng tracing, không ghi URL này vào span attribute.

## 27. Kiểm thử tích hợp trong Slack workspace thử nghiệm

Sau unit test và HTTP contract test, chạy một integration test có kiểm soát:

1. Dùng Slack app/bot thử nghiệm với scope file cần thiết.
2. Mời bot vào channel test.
3. Tạo một file nhỏ với nội dung không nhạy cảm.
4. Xin upload URL, upload bytes và complete/share vào channel test.
5. Xác nhận response file ID và channel share.
6. Kiểm tra file hiển thị trong Slack và nội dung có thể tải về khớp hash nguồn nếu workflow hỗ trợ.
7. Chạy thử lỗi quyền hoặc timeout bằng mock server riêng; không gây lỗi giả trên channel production.
8. Xóa file test nếu policy yêu cầu và ghi nhận kết quả cleanup.

Integration test không nên chạy liên tục trong mọi unit-test suite nếu nó phụ thuộc credential hoặc workspace thật. Đặt thành profile riêng, yêu cầu secret từ môi trường CI và chỉ chạy trong workspace sandbox.

## 28. Bộ test matrix tối thiểu

| Nhóm | Kịch bản | Assertion chính |
|---|---|---|
| Xin URL | Thành công | Có `file_id`, `upload_url`; upload bắt đầu sau đó |
| Xin URL | `ok: false` | Không upload, không complete |
| Xin URL | Timeout | `REQUEST_URL_UNKNOWN`; không giả định có file ID |
| Upload | Thành công | Bytes/hash/length đúng; complete được gọi |
| Upload | HTTP 4xx/5xx | Không complete; lưu stage/error |
| Upload | Timeout | `UPLOAD_UNKNOWN`; không đánh dấu file hoàn tất |
| Complete | Thành công | Lưu file metadata và `SHARED` nếu đúng channel |
| Complete | `ok: false` | Không đánh dấu shared; phân loại lỗi |
| Complete | Timeout | `COMPLETION_UNKNOWN`; reconcile trước retry |
| Batch | Một file lỗi | Kết quả từng file/batch đúng policy |
| Cleanup | File chưa rõ trạng thái | Không xóa trước reconciliation |
| Security | Upload URL/token | Không log và không gửi bot token đến upload URL |
| Idempotency | Event lặp | Không tạo thêm share ngoài ý muốn |
| Metadata | File bytes | Filename, length, hash và MIME phù hợp |

## 29. Quan sát và log theo stage

Để tìm lỗi nhanh, ghi log có cấu trúc cho từng giai đoạn:

```json
{
  "event": "slack_file_upload_stage_completed",
  "delivery_id": "dly-20261213-001",
  "upload_id": "upl-001",
  "attempt": 1,
  "stage": "UPLOAD_BYTES",
  "file_id": "F012ABCDEF",
  "content_length": 48231,
  "duration_ms": 735,
  "http_status": 200,
  "outcome": "success"
}
```

Đây là ví dụ dữ liệu giả. `file_id` có thể được ghi trong log nội bộ có kiểm soát để truy vết, nhưng không ghi `upload_url`, bot token, file bytes hoặc raw response chứa URL tạm thời. Không dùng `delivery_id`, `upload_id` hoặc `file_id` làm metric tag có cardinality cao.

Metric hữu ích gồm số upload theo stage/outcome, stage duration, timeout count, completion unknown count, file size histogram và số file cleanup. Tag chỉ nên gồm giá trị hữu hạn như `stage`, `transport`, `outcome` và `environment`.

## 30. Những lỗi thường gặp

- **Gọi complete trước khi upload bytes:** file chưa được tải lên đầy đủ.
- **Đánh dấu thành công sau upload bytes:** file có thể chưa được hoàn tất hoặc chia sẻ.
- **Gắn bot token vào upload URL:** làm lộ token đến endpoint upload riêng.
- **Tự ghép upload URL:** bỏ qua URL được Slack cấp và có thể gửi bytes sai endpoint.
- **Dùng `length` là số ký tự:** phải là số byte thực tế.
- **Retry toàn bộ workflow sau timeout complete:** có thể tạo upload/share trùng.
- **Coi timeout là thất bại chắc chắn:** Slack có thể đã xử lý request.
- **Không lưu `file_id`:** không thể đối soát file sau timeout.
- **Không phân biệt file riêng tư và file đã share:** response complete không có channel không đồng nghĩa đã đăng vào channel.
- **Ghi upload URL vào log:** URL có thể mang quyền upload tạm thời.
- **Đọc toàn bộ file lớn vào heap:** có thể gây memory pressure hoặc OutOfMemoryError.
- **Không test multipart bytes:** filename/field/bytes có thể sai dù request trả 2xx.
- **Cleanup trước khi reconcile:** có thể xóa file đã hoàn tất nhưng response bị mất.

## 31. Nguyên tắc triển khai

Hãy kiểm thử riêng ba giai đoạn `files.getUploadURLExternal`, upload bytes và `files.completeUploadExternal`. Xác minh request/response, thứ tự gọi, byte length/hash và channel share. Mỗi giai đoạn cần timeout, attempt history và trạng thái riêng; timeout phải tạo trạng thái chưa xác định khi Slack có thể đã thực hiện side effect.

Không gọi complete khi upload chưa được xác nhận. Khi complete timeout, đối soát bằng `file_id` và metadata/share trước khi retry. Bảo vệ upload URL và bot token, dùng file stream cho nội dung lớn, không cleanup khi trạng thái chưa rõ, và chỉ đánh dấu `SHARED` sau khi có bằng chứng Slack hoàn tất file vào đúng conversation.

## 32. Tài liệu tham khảo

- [Slack API: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/) — xin upload URL và file ID.
- [Slack API: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/) — hoàn tất và chia sẻ file đã upload.
- [Slack API: `files.info`](https://docs.slack.dev/reference/methods/files.info/) — đọc metadata file để đối soát.
- [Slack API: `files.delete`](https://docs.slack.dev/reference/methods/files.delete/) — xóa file theo quyền được cấp.
- [Slack API: Uploading files](https://docs.slack.dev/messaging/working-with-files/) — hướng dẫn upload và chia sẻ file.
- [Slack Java SDK](https://docs.slack.dev/tools/java-slack-sdk/) — SDK Java cho Slack Web API.
