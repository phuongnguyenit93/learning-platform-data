# Tải báo cáo bằng upload V2 và chia sẻ đúng channel

Bài thực hành này thuộc module SUPPORT_NOTIFICATION_SLACK, tập trung xây dựng một luồng hoàn chỉnh trong ứng dụng Java/Spring: tạo báo cáo delivery, xin URL upload từ Slack, truyền bytes của file và hoàn tất upload để chia sẻ vào đúng channel. Bạn sẽ dùng Slack Web API cùng quy trình External File Upload V2, sau đó kiểm tra kết quả, xử lý lỗi và bảo đảm file không bị gửi nhầm workspace hoặc channel.

Quy trình V2 có ba bước tách biệt:

1. Gọi files.getUploadURLExternal để lấy upload URL tạm thời và file ID.
2. POST nội dung file tới upload URL do Slack trả về.
3. Gọi files.completeUploadExternal để hoàn tất file và chia sẻ nó vào conversation được chọn.

Việc upload bytes thành công chưa có nghĩa file đã được chia sẻ trong channel. Bước complete là bước gắn file vào Slack conversation. Ứng dụng chỉ được đánh dấu báo cáo đã chia sẻ khi API complete trả kết quả thành công.

## Mục tiêu thực hành

Sau bài tập, bạn có thể:

- Tạo báo cáo CSV từ dữ liệu notification đã được lọc.
- Xác định đúng Slack installation theo tenant/workspace.
- Chọn channel bằng channel ID từ route đã cấu hình.
- Kiểm tra bot scope và quyền truy cập channel trước khi upload.
- Gọi files.getUploadURLExternal với filename và kích thước tính theo byte.
- Upload nội dung file lên URL tạm thời mà không gửi kèm bot token.
- Gọi files.completeUploadExternal với file ID và channel ID chính xác.
- Xử lý lỗi ở từng bước mà không đánh dấu thành công giả hoặc tạo file trùng không kiểm soát.
- Kiểm thử toàn bộ luồng bằng mock HTTP server và workspace thử nghiệm.

## Bối cảnh bài toán

Một dịch vụ notification gửi cảnh báo vận hành vào Slack. Nhóm on-call muốn nhận báo cáo CSV hằng ngày gồm số notification đã gửi, số lần retry, lỗi theo loại và thời gian xử lý. Báo cáo phải được chia sẻ vào channel vận hành của đúng tenant.

Ví dụ hai tenant có cùng route key nhưng khác workspace:

| Tenant | Installation | Team ID | Route key | Channel ID |
| --- | --- | --- | --- | --- |
| tenant-a | install-a | T_A | daily-delivery-report | C_A_REPORTS |
| tenant-b | install-b | T_B | daily-delivery-report | C_B_REPORTS |

Cả hai cùng dùng route key daily-delivery-report, nhưng file của tenant-a phải được chia sẻ vào C_A_REPORTS và file của tenant-b phải được chia sẻ vào C_B_REPORTS. Không chọn channel bằng tên hiển thị, không dùng token mặc định toàn cục và không nhận channel ID tùy ý từ request của người dùng.

## Điều kiện trước khi bắt đầu

Cần có:

- Ứng dụng Spring Boot đã cấu hình Slack Web API client.
- Slack app đã được cài vào workspace thử nghiệm.
- Bot token của installation được lấy từ secret store hoặc installation store.
- Bot scope files:write đã được cấp và installation đã được cài lại nếu vừa thêm scope.
- Bot có quyền truy cập channel đích; với private channel, bot phải được mời vào channel.
- Route store ánh xạ tenant và route key sang installation cùng channel ID.
- Một bộ dữ liệu delivery tổng hợp hoặc database test để tạo báo cáo.
- Một thư mục tạm riêng để ghi file trước khi upload.

Chỉ dùng workspace và channel thử nghiệm trong bài thực hành. Không upload báo cáo có dữ liệu khách hàng thật. Không ghi bot token, upload URL hoặc response URL vào log.

## Sơ đồ luồng upload V2

```mermaid
sequenceDiagram
    participant App as Spring service
    participant Store as Installation and route store
    participant Slack as Slack Web API
    participant Upload as Slack upload URL
    participant Channel as Target channel

    App->>Store: Resolve tenant and route
    Store-->>App: Installation, token reference, channel ID
    App->>App: Generate and sanitize CSV
    App->>Slack: files.getUploadURLExternal
    Slack-->>App: upload_url and file_id
    App->>Upload: POST raw file bytes
    Upload-->>App: HTTP success
    App->>Slack: files.completeUploadExternal
    Slack->>Channel: Share file
    Slack-->>App: ok=true and file metadata
    App->>App: Persist SHARED result
```

Không gửi bot token tới upload URL. Token chỉ dùng khi gọi Slack Web API. Upload URL là URL capability tạm thời được Slack cấp riêng cho lần upload; người có URL có thể thực hiện bước upload tương ứng, vì vậy cần bảo vệ nó như dữ liệu nhạy cảm.

## Bước 1: Resolve installation và channel đích

Đầu tiên, nhận tenant ID và route key từ ngữ cảnh nghiệp vụ đã xác thực. Route resolver phải trả về installation đang hoạt động, team ID và channel ID đã cấu hình.

Mô hình nội bộ minh họa:

```java
public record SlackDestination(
    String tenantId,
    String installationId,
    String teamId,
    String channelId,
    String botToken
) {}

public interface SlackRouteResolver {
    SlackDestination resolve(String tenantId, String routeKey);
}
```

Trong triển khai thực tế, không nhất thiết trả bot token ra khỏi credential provider. Có thể trả installation reference rồi yêu cầu SlackClientProvider lấy client hoặc token đúng lúc gửi. Điểm bắt buộc là caller không tự truyền token hoặc channel ID để quyết định đích.

Quy trình resolve:

1. Xác thực tenant từ phiên hoặc event nội bộ.
2. Tra route key trong route store theo tenant.
3. Tìm installation tương ứng và xác nhận trạng thái ACTIVE.
4. Kiểm tra team ID của route khớp installation context.
5. Lấy channel ID đã lưu, không tra cứu theo channel name tại thời điểm gửi.
6. Kiểm tra bot có scope files:write và được phép truy cập channel.
7. Nếu installation bị revoke hoặc route chưa được cấu hình, dừng trước khi tạo upload URL.

Ví dụ route service:

```java
public SlackDestination resolveReportDestination(
        AuthenticatedTenant tenant,
        String routeKey) {

    SlackRoute route = routeStore.findByTenantAndKey(
            tenant.id(), routeKey)
        .orElseThrow(() -> new SlackRouteMissingException(routeKey));

    SlackInstallation installation = installationStore
        .findActive(route.installationId())
        .orElseThrow(SlackInstallationMissingException::new);

    if (!installation.matchesTeam(route.teamId())) {
        throw new SlackRouteMismatchException();
    }

    installation.requireScope("files:write");

    return destinationFactory.create(tenant, route, installation);
}
```

Đây là ví dụ về các interface nội bộ. Kiểm tra membership và quyền thực tế theo dữ liệu installation/Slack; không giả định scope files:write tự động làm bot thành thành viên của mọi channel.

## Bước 2: Tạo báo cáo CSV đã làm sạch

Báo cáo thực hành gồm các cột:

- notification_ref
- route_key
- delivery_method
- result
- error_category
- attempt_count
- duration_ms
- created_at

Không xuất bot token, webhook URL, message body đầy đủ, email người nhận, customer data hoặc raw exception. Dùng notification reference đã được tạo cho mục đích báo cáo.

Ví dụ DTO:

```java
public record DeliveryReportRow(
    String notificationRef,
    String routeKey,
    String deliveryMethod,
    String result,
    String errorCategory,
    int attemptCount,
    long durationMs,
    Instant createdAt
) {}
```

Ví dụ tạo CSV bằng Apache Commons CSV:

```java
public Path generateReport(
        List<DeliveryReportRow> rows,
        Path reportDirectory,
        Clock clock) throws IOException {

    Files.createDirectories(reportDirectory);

    String fileName = "slack-delivery-" +
        DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss")
            .withZone(ZoneOffset.UTC)
            .format(clock.instant()) +
        ".csv";

    Path report = reportDirectory.resolve(fileName);

    CSVFormat format = CSVFormat.DEFAULT.builder()
        .setHeader(
            "notification_ref",
            "route_key",
            "delivery_method",
            "result",
            "error_category",
            "attempt_count",
            "duration_ms",
            "created_at")
        .get();

    try (Writer writer = Files.newBufferedWriter(
            report, StandardCharsets.UTF_8);
         CSVPrinter csv = new CSVPrinter(writer, format)) {

        for (DeliveryReportRow row : rows) {
            csv.printRecord(
                row.notificationRef(),
                row.routeKey(),
                row.deliveryMethod(),
                row.result(),
                row.errorCategory(),
                row.attemptCount(),
                row.durationMs(),
                row.createdAt());
        }
    }

    return report;
}
```

Đây là ví dụ rút gọn; cấu hình version Apache Commons CSV phù hợp dự án. Nếu CSV được mở bằng spreadsheet, xử lý formula injection cho các ô có thể bắt đầu bằng dấu =, +, - hoặc @. Chỉ xuất các trường allowlist. Nếu cần pseudonym hóa tenant hoặc user reference, thực hiện trước khi tạo DTO.

### Kiểm tra file trước upload

Trước khi xin URL:

- File tồn tại và là regular file.
- Kích thước lớn hơn 0 và nằm trong giới hạn sản phẩm/Slack hiện hành.
- Filename không chứa path traversal, token hoặc dữ liệu cá nhân.
- MIME type và phần mở rộng phù hợp nội dung.
- File đã đóng writer và hoàn tất flush.
- Hash SHA-256 được tính nếu cần đối soát artifact.
- File được lưu trong thư mục tạm có quyền truy cập giới hạn.

Kích thước truyền cho Slack là số byte, không phải số ký tự hay số dòng CSV. Dùng Files.size(path). Không dùng String.length() để tính file length vì UTF-8 có thể dùng nhiều byte cho một ký tự.

```java
long fileLength = Files.size(reportPath);
if (fileLength <= 0) {
    throw new EmptyReportException();
}
if (fileLength > configuredMaxBytes) {
    throw new ReportTooLargeException(fileLength);
}

String filename = reportPath.getFileName().toString();
String sha256 = sha256Hex(reportPath);
```

configuredMaxBytes là giới hạn nội bộ do sản phẩm đặt theo Slack API hiện hành và loại file được hỗ trợ. Không hard-code một giới hạn chung cho mọi loại file nếu policy Slack thay đổi.

## Bước 3: Xin upload URL bằng files.getUploadURLExternal

Gọi Slack Web API với filename và length:

```json
{
  "filename": "slack-delivery-20261213-090000.csv",
  "length": 18432
}
```

Request phải dùng bot token của installation đã resolve:

- HTTP method: POST.
- Endpoint: https://slack.com/api/files.getUploadURLExternal
- Header Authorization: Bearer token của installation.
- Content-Type: application/json.
- Body có filename và length tính bằng byte.

Response thành công có cấu trúc tương tự:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/temporary-capability",
  "file_id": "F0123456789"
}
```

Giá trị URL trong ví dụ chỉ là placeholder. Không lưu hoặc in URL thật vào log. Lấy cả upload_url và file_id từ response; nếu ok=false hoặc thiếu một trong hai field, dừng quy trình và phân loại lỗi.

Ví dụ gọi API bằng Java HttpClient và Jackson:

```java
public JsonNode postSlackApi(
        String method,
        Object requestBody,
        String botToken) throws IOException, InterruptedException {

    String json = objectMapper.writeValueAsString(requestBody);

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://slack.com/api/" + method))
        .timeout(Duration.ofSeconds(10))
        .header("Authorization", "Bearer " + botToken)
        .header("Content-Type", "application/json; charset=utf-8")
        .POST(HttpRequest.BodyPublishers.ofString(
            json, StandardCharsets.UTF_8))
        .build();

    HttpResponse<String> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

    if (response.statusCode() == 429) {
        throw new SlackRateLimitedException(
            response.headers().firstValue("Retry-After").orElse(null));
    }

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new SlackHttpException(response.statusCode());
    }

    JsonNode body = objectMapper.readTree(response.body());
    if (!body.path("ok").asBoolean(false)) {
        throw new SlackApiException(
            safeSlackError(body.path("error").asText("unknown")));
    }

    return body;
}
```

Ví dụ này minh họa cách gọi Web API. Trong ứng dụng thực tế, có thể dùng Slack Java SDK MethodsClient cho các API methods hoặc WebClient theo convention của dự án. Luôn kiểm tra HTTP status và JSON field ok; Slack Web API có thể trả HTTP 200 nhưng ok=false. Method name phải là hằng số nội bộ, không lấy từ input bên ngoài.

Lấy dữ liệu trả về:

```java
JsonNode uploadRequest = postSlackApi(
    "files.getUploadURLExternal",
    Map.of(
        "filename", filename,
        "length", fileLength),
    botToken);

String uploadUrl = uploadRequest.path("upload_url").asText(null);
String fileId = uploadRequest.path("file_id").asText(null);

if (uploadUrl == null || fileId == null) {
    throw new SlackUploadProtocolException();
}
```

Kiểm tra URL dùng HTTPS và host thuộc allowlist upload domain do Slack công bố cho môi trường đang dùng; chỉ sử dụng URL do Slack API vừa trả về. Không dùng phép kiểm tra chuỗi con đơn giản như contains("slack.com") để xác thực host. Không nhận upload URL từ request của người dùng. Vì URL là capability tạm thời, không đưa nó vào log, exception, tracing span hoặc metric label.

## Bước 4: Upload bytes lên URL được cấp

Sau khi có upload URL, gửi nội dung file trực tiếp tới URL đó. Đây là request upload file bytes, không phải request Slack Web API thông thường.

Ví dụ dùng JDK HttpClient:

```java
public void uploadBytes(URI uploadUri, Path reportPath)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder()
        .uri(uploadUri)
        .timeout(Duration.ofSeconds(60))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(reportPath))
        .build();

    HttpResponse<Void> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.discarding());

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new SlackFileBytesUploadException(response.statusCode());
    }
}
```

Request upload dùng raw file bytes với Content-Type application/octet-stream. Không gửi Authorization: Bearer bot-token tới upload URL. URL do Slack cấp đã chứa capability cần thiết cho bước upload; chuyển bot token tới host upload là không cần thiết và làm tăng phạm vi rò rỉ nếu URL hoặc host bị thay đổi ngoài dự kiến.

Kiểm tra HTTP status thành công của upload endpoint. Không parse response upload như JSON Web API và không yêu cầu body phải là {"ok":true}. Việc xác nhận file được hoàn tất/chia sẻ sẽ diễn ra ở bước completeUploadExternal.

Nếu upload URL được trả về nhưng file bytes chưa upload thành công, chưa gọi complete. Với lỗi có thể retry, hãy đánh giá xem upload URL còn hiệu lực và request trước đã truyền đủ bytes hay chưa. Nếu không xác định được, khởi tạo một attempt upload mới theo trạng thái job thay vì tái sử dụng URL cũ một cách vô hạn.

## Bước 5: Hoàn tất upload và chia sẻ vào đúng channel

Khi bytes đã được upload thành công, gọi files.completeUploadExternal. Trường files chứa file ID do bước đầu trả về. Trường channel_id xác định conversation nơi file được chia sẻ.

Ví dụ JSON:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Báo cáo Slack delivery"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo delivery hằng ngày đã sẵn sàng."
}
```

Trong production, file ID và channel ID phải đến từ các bước trước và route resolver đã xác thực. Không copy channel ID trong ví dụ vào cấu hình thật.

Ví dụ:

```java
Map<String, Object> fileDescriptor = Map.of(
    "id", fileId,
    "title", "Báo cáo Slack delivery");

Map<String, Object> completeRequest = Map.of(
    "files", List.of(fileDescriptor),
    "channel_id", destination.channelId(),
    "initial_comment", "Báo cáo delivery hằng ngày đã sẵn sàng.");

JsonNode completeResponse = postSlackApi(
    "files.completeUploadExternal",
    completeRequest,
    botToken);

if (!completeResponse.path("ok").asBoolean(false)) {
    throw new SlackFileCompletionException(
        safeSlackError(completeResponse.path("error").asText("unknown")));
}
```

Chỉ khi completeUploadExternal được Slack xác nhận thành công mới ghi trạng thái SHARED. Nếu bỏ channel_id, upload có thể được hoàn tất mà không chia sẻ vào channel mong muốn. Nếu cần chia sẻ trong thread, kiểm tra tham số thread_ts và contract của method trong Slack API version đang dùng; không giả định thread_ts thay thế channel_id.

Nếu bot không có quyền truy cập channel hoặc route sai workspace, bước complete có thể bị từ chối. Vì vậy, kiểm tra destination trước khi upload và kiểm tra response complete sau khi gửi. Không xem việc upload bytes thành công là bằng chứng channel đã nhận file.

## Bước 6: Điều phối ba bước bằng trạng thái bền vững

Không nên giữ toàn bộ tiến trình trong một request đồng bộ dài nếu báo cáo lớn hoặc gửi qua worker nền. Lưu trạng thái để có thể tiếp tục hoặc điều tra sau khi process restart.

Một state machine gợi ý:

| Trạng thái | Ý nghĩa | Chuyển tiếp |
| --- | --- | --- |
| REPORT_CREATED | File đã tạo và kiểm tra | URL_REQUESTED |
| URL_REQUESTED | Slack trả upload URL và file ID | BYTES_UPLOADED |
| BYTES_UPLOADED | Upload endpoint xác nhận nhận bytes | COMPLETING |
| COMPLETING | Đang gọi completeUploadExternal | SHARED hoặc COMPLETION_UNKNOWN |
| SHARED | Slack xác nhận file đã chia sẻ | Kết thúc |
| RETRYABLE_FAILURE | Lỗi tạm thời có thể thử lại | Chờ next_attempt_at |
| PERMANENT_FAILURE | Lỗi route, scope, payload hoặc file cần sửa | Cần can thiệp |
| URL_REQUEST_UNKNOWN | Request xin upload URL bị timeout trước khi nhận file ID | Tạo attempt mới theo policy; không có file ID cũ để complete |
| COMPLETION_UNKNOWN | Timeout/mất kết nối khi complete, chưa biết file đã share chưa | Reconcile trước khi tạo upload mới |

Lưu metadata tối thiểu như report ID, tenant reference, installation ID, team ID, channel ID, file ID, hash, attempt count và trạng thái. Không lưu upload URL plaintext vào bảng nghiệp vụ. Nếu cần giữ tạm để tiếp tục một attempt, mã hóa và đặt TTL ngắn; tốt hơn là giới hạn URL trong memory của worker và persist trạng thái bước.

Tạo idempotency key từ tenant, kỳ báo cáo, loại báo cáo và route key. Ví dụ, cùng một tenant yêu cầu báo cáo delivery cho cùng ngày và cùng channel thì chỉ nên có một job đang hoạt động. Đặt unique constraint hoặc dùng insert-if-absent để hai scheduler/worker không đồng thời tạo hai file giống nhau. Nếu người vận hành chủ động yêu cầu gửi lại, tạo một resend revision rõ ràng thay vì xóa lịch sử job cũ.

Mỗi attempt nên có attempt ID riêng và giữ cùng report hash. Nếu response của files.getUploadURLExternal bị mất, ứng dụng chưa có file ID để tiếp tục; đánh dấu attempt là URL_REQUEST_UNKNOWN rồi tạo attempt mới theo policy. Nếu response của files.completeUploadExternal bị mất, giữ file ID cũ ở COMPLETION_UNKNOWN và reconcile trước khi xin URL mới. Không gộp hai tình huống timeout này thành một lỗi chung vì khả năng file đã được chia sẻ khác nhau.

Ví dụ bảng:

```sql
CREATE TABLE slack_report_upload (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    installation_id VARCHAR(120) NOT NULL,
    team_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    report_filename VARCHAR(255) NOT NULL,
    report_sha256 VARCHAR(64) NOT NULL,
    file_id VARCHAR(80),
    status VARCHAR(32) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, idempotency_key)
);
```

Không cần lưu bot token, refresh token hoặc upload URL trong bảng này. Credential được resolve riêng theo installation khi worker chạy.

## Bước 7: Xử lý lỗi theo từng chặng

Mỗi chặng có lỗi và cách phục hồi khác nhau:

| Chặng | Lỗi ví dụ | Cách xử lý |
| --- | --- | --- |
| Resolve route | Tenant chưa cài app, installation inactive, team mismatch | Dừng trước upload; yêu cầu cấu hình/re-authorize |
| getUploadURLExternal | invalid_auth, missing_scope, file_too_large hoặc lỗi API | Phân loại; sửa credential/scope/file trước khi retry |
| Upload bytes | Timeout, DNS/TLS, HTTP 4xx/5xx | Không gọi complete khi chưa xác nhận bytes; đánh giá URL còn dùng được hay tạo attempt mới |
| completeUploadExternal | channel_not_found, not_in_channel, missing_scope | Không đánh dấu SHARED; sửa route/membership/scope |
| Complete timeout | Không biết Slack đã chia sẻ file hay chưa | Đánh dấu COMPLETION_UNKNOWN; reconcile bằng file ID/API phù hợp hoặc xử lý thủ công |
| Local file read | File bị xóa, permission denied, size thay đổi | Hủy attempt và tạo lại artifact từ nguồn bền vững |

Với Slack Web API, kiểm tra cả HTTP status và trường JSON ok. HTTP 200 nhưng ok=false vẫn là lỗi. Với upload URL, kiểm tra status HTTP của upload response; không dùng JSON parser của Web API cho bước truyền bytes.

### Xử lý 429

Nếu Web API trả HTTP 429, đọc Retry-After và lập lịch lại sau khoảng thời gian được chỉ định. Không retry liên tục trong cùng thread và không giữ worker bằng Thread.sleep dài. Lưu next_attempt_at trong database hoặc queue delay.

Upload URL là tài nguyên có thời hạn; nếu bước getUploadURLExternal đã xảy ra từ lâu, có thể cần xin URL mới. Không ghi upload URL vào log để kiểm tra thủ công.

### Xử lý timeout ở bước complete

Đây là tình huống cần chú ý nhất. Slack có thể đã hoàn tất chia sẻ file nhưng response bị mất trên đường về. Nếu ứng dụng lập tức xin upload URL mới và upload lại, channel có thể nhận hai file.

Khi timeout:
1. Lưu COMPLETION_UNKNOWN cùng file ID, report hash và channel ID.
2. Không đánh dấu SHARED hoặc FAILED ngay.
3. Nếu app có scope và quyền phù hợp, dùng API đọc file như files.info để kiểm tra trạng thái/chia sẻ.
4. Nếu không thể xác minh tự động, đưa vào hàng đợi reconciliation hoặc thao tác vận hành.
5. Chỉ tạo attempt upload mới sau khi có quyết định dựa trên trạng thái thực tế và duplicate policy.

Không yêu cầu files:read nếu sản phẩm không cần đọc metadata file. Nếu cần dùng files.info để reconciliation, đánh giá scope bổ sung theo tài liệu Slack hiện hành và nguyên tắc least privilege.

## Bước 8: Xây service điều phối upload

Một service điều phối nên chia rõ các trách nhiệm: tạo artifact, resolve destination, gọi Slack API lấy URL, upload bytes, complete và persist kết quả.

Pseudo implementation:

```java
public SharedReport uploadAndShare(
        AuthenticatedTenant tenant,
        String routeKey,
        Path reportPath) {

    SlackDestination destination =
        routeResolver.resolve(tenant.id(), routeKey);

    ReportMetadata report = reportInspector.inspect(reportPath);

    UploadUrlResponse uploadInfo = slackApi.getUploadUrl(
        destination.installationId(),
        report.filename(),
        report.lengthBytes());

    uploadTransport.upload(
        uploadInfo.uploadUrl(),
        reportPath);

    CompleteUploadResponse completed = slackApi.completeUpload(
        destination.installationId(),
        uploadInfo.fileId(),
        report.title(),
        destination.channelId(),
        "Báo cáo delivery đã sẵn sàng.");

    if (!completed.ok()) {
        throw new SlackFileCompletionException(completed.error());
    }

    return new SharedReport(
        report.id(),
        uploadInfo.fileId(),
        destination.teamId(),
        destination.channelId(),
        completed.filePermalink());
}
```

Đây là pseudocode thể hiện ranh giới trách nhiệm; các interface và DTO cần được triển khai theo Slack Java SDK hoặc HTTP client của dự án. Trường permalink chỉ đọc nếu response thực tế có và DTO ánh xạ đúng. Không log token, upload URL hoặc raw response.

Service thực tế nên chạy trong worker nền khi file lớn hoặc tác vụ có retry. Controller chỉ tạo report job và trả job reference; worker cập nhật state machine và lưu kết quả.

## Bước 9: Kiểm thử bằng mock server

Không gọi Slack production trong unit test. Dùng MockWebServer, WireMock hoặc mock transport để xác minh ba chặng được gọi đúng thứ tự.

Các test quan trọng:

| Test case | Kết quả mong đợi |
| --- | --- |
| Route tenant-a | Chọn installation-a và channel C_A_REPORTS |
| Route tenant-b | Chọn installation-b và channel C_B_REPORTS |
| Team ID không khớp installation | Dừng trước khi gọi Slack |
| Bot thiếu files:write | Dừng trước khi xin upload URL |
| Channel private nhưng bot chưa tham gia | Không complete; báo lỗi membership rõ ràng |
| getUploadURLExternal ok=true | Lấy đúng upload_url và file_id |
| getUploadURLExternal ok=false | Không upload bytes |
| File length | Giá trị gửi lên bằng Files.size(path), tính theo byte |
| Upload bytes HTTP 2xx | Tiếp tục gọi complete |
| Upload bytes HTTP lỗi | Không gọi complete |
| Upload request | Không có Authorization bearer token |
| Complete request | Chứa file ID và đúng channel ID đã resolve |
| Complete ok=true | Persist SHARED |
| Complete ok=false | Persist lỗi phù hợp, không đánh dấu SHARED |
| Complete timeout | Persist COMPLETION_UNKNOWN và reconciliation |
| Retry-After | Retry được lập lịch sau thời gian Slack yêu cầu |
| Report có marker secret | Marker bị loại trước upload |
| Filename không hợp lệ | Từ chối trước khi gọi Slack |

### Kiểm thử thứ tự request

Mock server có thể xác minh sequence:

1. POST /api/files.getUploadURLExternal.
2. POST tới upload URL giả lập với raw bytes.
3. POST /api/files.completeUploadExternal.

Xác minh body của bước đầu có filename và length. Xác minh bước thứ hai có đúng file bytes, không có bearer token. Xác minh bước thứ ba có file ID và channel ID của route đã resolve.

### Kiểm thử cách ly tenant

Tạo hai installation giả, hai token giả và hai channel ID giả. Gửi job của tenant-a rồi tenant-b. Assert rằng:
- Token A chỉ được dùng với Slack API request của installation A.
- File A chỉ complete vào channel A.
- Token B và channel B không xuất hiện trong job A.
- Thay tenant ID của job không được phép đổi destination sau khi job đã được xác thực và lưu.

## Bước 10: Quan sát và bảo mật

Ghi metrics/log đủ để vận hành nhưng không làm lộ credential:

| Trường | Có thể ghi? | Ghi chú |
| --- | --- | --- |
| report reference | Có, nếu không nhạy cảm | Dùng ID nội bộ |
| installation reference | Có theo policy | Không dùng token làm identifier |
| channel ID | Theo policy | Không phải token nhưng là metadata nội bộ |
| file ID | Có theo policy | Dùng để đối soát |
| file size | Có | Đơn vị byte |
| upload duration | Có | Histogram |
| completion result | Có | SHARED/FAILED/UNKNOWN |
| upload URL | Không | Capability URL tạm thời |
| bot token | Không | Credential |
| raw report content | Không | Có thể chứa dữ liệu nhạy cảm |
| raw HTTP request/response | Không mặc định | Chỉ lưu bản đã làm sạch nếu cần điều tra |

Metrics bounded có thể gồm:
- slack.file_upload.requests theo result và workspace_class.
- slack.file_upload.bytes theo delivery mode.
- slack.file_upload.duration.
- slack.file_share.errors theo error_category.
- slack.file_share.completion_unknown.
- slack.file_share.retry_count.

Không dùng team ID, file ID hoặc report ID làm metric label không giới hạn. Đưa định danh cụ thể vào structured log có access control.

## Bài tập cần hoàn thành

Triển khai một endpoint nội bộ hoặc command chạy một lần để tạo và chia sẻ báo cáo delivery hằng ngày.

Đầu vào:
- tenant ID đã xác thực.
- route key daily-delivery-report.
- khoảng thời gian báo cáo.
- định dạng CSV.

Đầu ra:
- report reference.
- file ID do Slack cấp.
- team ID và channel ID đã resolve.
- trạng thái cuối SHARED, RETRYABLE_FAILURE, PERMANENT_FAILURE hoặc COMPLETION_UNKNOWN.
- thời điểm hoàn tất và số byte đã upload.

Yêu cầu:
1. Tạo CSV chỉ từ các trường allowlist.
2. Resolve installation và channel theo tenant.
3. Kiểm tra scope files:write và channel access.
4. Gọi files.getUploadURLExternal với length theo byte.
5. Upload raw bytes lên URL được cấp.
6. Gọi files.completeUploadExternal với file ID và channel ID.
7. Chỉ đánh dấu SHARED sau khi complete response có ok=true.
8. Lưu trạng thái từng bước để có thể phục hồi sau restart.
9. Không log token, upload URL hoặc nội dung file.
10. Viết unit/integration test cho thành công, lỗi upload, lỗi complete và cross-tenant routing.

## Tiêu chí nghiệm thu

| Tiêu chí | Điều kiện đạt |
| --- | --- |
| Báo cáo | CSV mở được, đúng header và không chứa dữ liệu bị cấm |
| Route | Tenant được ánh xạ đúng installation, team và channel |
| Scope | Thiếu files:write thì job dừng trước upload |
| Upload URL | Gọi đúng files.getUploadURLExternal với filename và byte length |
| Bytes upload | Gửi đúng nội dung file tới upload URL qua HTTPS |
| Credential boundary | Không gửi bot token tới upload URL |
| Complete | Gọi files.completeUploadExternal với đúng file ID/channel ID |
| Trạng thái | SHARED chỉ được ghi sau complete ok=true |
| Retry | 429 tôn trọng Retry-After; timeout complete chuyển UNKNOWN |
| Isolation | Không thể chia sẻ file của tenant A vào channel tenant B |
| Observability | Có metrics/log bounded, không có secret hoặc raw report |
| Test | Có mock cho ba chặng và test cross-tenant |

## Gợi ý mở rộng

Sau khi hoàn thành luồng một file, có thể mở rộng:
- Upload nhiều file trong một lần complete nếu API contract cho phép và từng file ID đã được upload.
- Chia sẻ file vào thread nếu method hỗ trợ thread_ts và route có root message timestamp hợp lệ.
- Gửi report theo lịch bằng scheduler bền vững hoặc job queue.
- Lưu report hash để tránh tạo lại cùng báo cáo khi job được giao lặp.
- Tạo canary trong channel test để xác minh end-to-end mà không làm nhiễu channel production.
- Áp dụng retention cho file tạm và artifact sau upload.

## Nguyên tắc triển khai

- Dùng quy trình External File Upload V2: get upload URL, upload bytes, complete upload.
- Resolve đúng installation và channel ID từ tenant-scoped route.
- Cấp files:write tối thiểu và xác nhận bot truy cập được channel đích.
- Tính length bằng số byte của file đã đóng, không dùng số ký tự.
- Upload raw bytes qua HTTPS tới URL Slack trả về; không gửi bot token tới URL đó.
- Gọi completeUploadExternal với file ID và channel ID để chia sẻ file.
- Chỉ ghi SHARED khi response complete xác nhận ok=true.
- Persist state từng bước; phân biệt lỗi upload với completion outcome chưa xác định.
- Không retry mù quáng sau timeout complete vì có thể tạo file trùng.
- Bảo vệ upload URL, bot token và nội dung báo cáo khỏi log/telemetry.
- Kiểm thử thứ tự ba request, byte length, quyền channel và tenant isolation.

Bài thực hành hoàn tất khi một báo cáo đã được tạo từ dữ liệu an toàn, upload qua V2 và xuất hiện trong đúng channel của workspace tương ứng. Ba bước API phải được kiểm tra độc lập; trạng thái chia sẻ chỉ được xác nhận sau bước complete.
