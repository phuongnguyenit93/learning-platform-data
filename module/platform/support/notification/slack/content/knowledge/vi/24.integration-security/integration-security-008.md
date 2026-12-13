# Che dữ liệu nhạy cảm trong log, stub, ảnh và file báo cáo

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring thu thập log để điều tra lỗi, dùng stub để kiểm thử Slack API, chụp ảnh giao diện để chia sẻ sự cố và tạo file báo cáo cho nhóm vận hành. Những artifact này thường được lưu lâu hơn một lần gửi Slack và có thể được chuyển qua CI, ticket, email hoặc kho tài liệu. Nếu chúng chứa bot token, webhook URL, thông tin khách hàng, dữ liệu cá nhân hoặc nội dung production chưa được lọc, phạm vi rò rỉ sẽ vượt xa channel Slack ban đầu.

Việc che dữ liệu cần được thực hiện trước khi ghi log, lưu fixture, chụp/xuất ảnh hoặc tạo báo cáo. Không nên chờ đến lúc upload lên Slack mới tìm cách xóa bí mật. Mỗi loại artifact có cấu trúc và rủi ro riêng: log có field lồng nhau và stack trace; stub có request/response mẫu; ảnh có pixel, metadata và lớp ẩn; file báo cáo có sheet ẩn, comment, thuộc tính tài liệu hoặc dữ liệu còn trong object model.

## Phân loại dữ liệu trước khi tạo artifact

Trước khi thiết kế sanitizer, xác định dữ liệu nào có thể xuất hiện và ai được phép xem. Một chính sách thực tế nên phân biệt ít nhất các nhóm sau:

| Nhóm dữ liệu | Ví dụ trong hệ thống Slack | Cách xử lý mặc định |
| --- | --- | --- |
| Credential | Bot token, user token, Client Secret, signing secret, refresh token, Incoming Webhook URL, `response_url` | Loại bỏ hoàn toàn; không chỉ che một phần nếu không có nhu cầu nghiệp vụ |
| Thông tin xác thực phiên | Cookie, session ID, OAuth `code`, OAuth `state`, `Authorization` header | Loại bỏ hoặc thay bằng marker không thể dùng lại |
| Dữ liệu cá nhân | Email, số điện thoại, tên, địa chỉ, user ID có thể liên kết cá nhân | Che hoặc giả lập theo mục đích; giới hạn quyền truy cập |
| Dữ liệu khách hàng/tenant | Tên khách hàng, tenant ID nội bộ, workspace mapping | Thay bằng mã giả hoặc pseudonym nếu không cần nhận diện thật |
| Dữ liệu vận hành | Channel ID, incident ID, release ID, HTTP status, Slack error code | Giữ nếu cần chẩn đoán và được policy cho phép |
| Nội dung hệ thống | Hostname nội bộ, IP, stack trace, SQL, đường dẫn file, cấu hình | Chọn lọc; loại bỏ topology, secret hoặc thông tin không cần thiết |
| Nội dung message | Text, Block Kit fields, file, ảnh chụp dashboard | Chỉ giữ phần người nhận cần để xử lý; kiểm tra cả dữ liệu ẩn và metadata |

Một giá trị không phải credential vẫn có thể là dữ liệu nhạy cảm. Ví dụ, channel ID không tự cấp quyền gọi Slack API, nhưng có thể tiết lộ cấu trúc workspace; incident ID có thể dẫn tới hồ sơ khách hàng khi tra cứu ở hệ thống khác. Hãy áp dụng phân loại theo ngữ cảnh và chính sách của tổ chức.

## Thiết kế pipeline làm sạch chung

Thay vì mỗi nơi tự viết một vài biểu thức thay thế, hãy có một pipeline làm sạch dùng chung với chính sách theo loại artifact:

```text
Nguồn dữ liệu
     |
     v
Phân loại trường và độ nhạy
     |
     v
Chọn allowlist dữ liệu được phép xuất
     |
     v
Sanitize / mask / pseudonymize
     |
     +--> Logger / trace exporter
     +--> Test stub / fixture
     +--> Ảnh đã làm sạch
     +--> File báo cáo / attachment Slack
     |
     v
Kiểm tra marker và review đầu ra
     |
     v
Lưu theo quyền truy cập và retention policy
```

Các nguyên tắc quan trọng:

- **Allowlist trước, redaction sau:** chỉ đưa các trường cần thiết vào artifact. Regex redaction là lớp bảo vệ bổ sung, không phải cách duy nhất để quyết định dữ liệu được phép xuất.
- **Làm sạch ở ranh giới xuất dữ liệu:** tạo một bản view đã làm sạch dành riêng cho log, test, ảnh hoặc báo cáo; không sửa bản ghi nghiệp vụ gốc chỉ để phục vụ chia sẻ.
- **Giữ nguyên cấu trúc cần chẩn đoán:** giữ error code, HTTP status, route key hoặc correlation ID giả khi chúng không nhạy cảm và giúp truy vết.
- **Dùng marker nhất quán:** thay dữ liệu bằng `[REDACTED_TOKEN]`, `[REDACTED_EMAIL]` hoặc pseudonym ổn định để người đọc hiểu vì sao giá trị bị che.
- **Kiểm tra đầu ra sau khi tạo:** artifact có thể chứa metadata, hidden fields hoặc dữ liệu cũ ngoài phần nhìn thấy.
- **Không ghi bản chưa làm sạch vào nơi dùng chung:** nếu cần raw data để điều tra, lưu riêng trong hệ thống hạn chế quyền và retention ngắn theo policy.

Không dùng một sanitizer chung cho mọi loại dữ liệu mà không xét ngữ cảnh. Ví dụ, xóa toàn bộ ID khỏi log có thể khiến không thể nối các event của cùng một request; nhưng giữ nguyên email khách hàng trong ảnh chụp lại là không cần thiết. Chính sách nên mô tả trường nào giữ, trường nào che và mục đích của từng artifact.

## Che dữ liệu trong log ứng dụng Java/Spring

Log nên có cấu trúc, chỉ ghi các field cần cho vận hành. Tránh ghi nguyên request, response, DTO hoặc cấu hình Slack vì chúng có thể chứa `Authorization`, webhook URL, `response_url`, payload hoặc thông tin khách hàng.

Ví dụ log có cấu trúc an toàn:

```java
log.info(
    "Slack delivery result: notificationId={}, route={}, team={}, status={}, errorCode={}, durationMs={}",
    notificationId,
    routeKey,
    safeTeamReference,
    httpStatus,
    safeSlackErrorCode,
    duration.toMillis());
```

Ví dụ cần tránh:

```java
log.debug("Slack request: {}", request);
log.debug("Slack response: {}", response);
log.info("Properties: {}", slackProperties);
log.error("Webhook failed for URL " + webhookUrl, exception);
```

Ngay cả khi response API hiện tại không chứa token, một phiên bản SDK hoặc transport khác có thể thêm header, URL hoặc body vào exception. Không dựa vào giả định rằng `toString()` của DTO luôn an toàn.

### Dùng allowlist DTO cho log

Tạo một object riêng chỉ chứa field đã được duyệt:

```java
public record SlackDeliveryLogView(
    String notificationRef,
    String routeKey,
    String deliveryMode,
    int httpStatus,
    String slackErrorCode,
    long durationMs,
    int attempt
) {}
```

Không đưa bot token, webhook URL, message body đầy đủ, email hoặc exception object vào DTO này. Nếu cần correlation, dùng ID nội bộ không mang quyền truy cập. Khi cần liên kết với tenant thật, chỉ log tenant reference đã được policy cho phép.

### Làm sạch exception và stack trace

Stack trace thường hữu ích cho lập trình viên nhưng có thể chứa SQL, URL, request body, đường dẫn file hoặc dữ liệu đầu vào. Không phải mọi exception đều an toàn để ghi nguyên văn.

Nên:

1. Phân loại exception thành nhóm ổn định như `DNS_FAILURE`, `TLS_FAILURE`, `RATE_LIMITED`, `INVALID_AUTH` hoặc `INVALID_PAYLOAD`.
2. Log exception class, mã lỗi đã làm sạch và correlation ID.
3. Chỉ ghi stack trace đầy đủ trong sink nội bộ được giới hạn quyền nếu policy cho phép.
4. Redact URL path/query, header và giá trị nhạy cảm trước khi export tới hệ thống log tập trung.
5. Tránh đưa exception message nguyên văn vào Slack channel hoặc ticket công khai.

Ví dụ chuyển lỗi thành mã chẩn đoán:

```java
public record SafeFailure(String code, String category) {}

public SafeFailure classify(Throwable error) {
    if (hasCause(error, UnknownHostException.class)) {
        return new SafeFailure("DNS_LOOKUP_FAILED", "NETWORK");
    }
    if (hasCause(error, SSLException.class)) {
        return new SafeFailure("TLS_HANDSHAKE_FAILED", "TLS");
    }
    if (hasCause(error, SocketTimeoutException.class)) {
        return new SafeFailure("RESPONSE_TIMEOUT", "NETWORK");
    }
    return new SafeFailure("SLACK_DELIVERY_FAILED", "INTEGRATION");
}
```

`hasCause` là helper nội bộ cần duyệt cause chain. Mã lỗi tổng quát nên được giữ ổn định và không chứa message từ server. Nếu cần stack trace để debug, tách sink và quyền truy cập thay vì gửi tất cả tới Slack.

### Bảo vệ MDC và trace context

Mapped Diagnostic Context (MDC) và tracing baggage thường được thêm tự động vào mọi log/span. Không đưa email, access token, webhook URL, raw channel message hoặc dữ liệu cá nhân vào MDC chỉ để thuận tiện truy vết. Chỉ đưa correlation ID, notification reference, route key hoặc installation reference đã được duyệt.

Kiểm tra cấu hình OpenTelemetry/APM để không tự động capture HTTP headers và body nhạy cảm. Nếu cần lưu `http.url`, loại bỏ query string và các path chứa webhook capability. Không dùng token hoặc customer ID làm metric label vì chúng có thể gây rò rỉ và cardinality cao.

## Che dữ liệu trong stub, mock server và fixture kiểm thử

Stub và fixture thường được commit vào repository để test chạy lặp lại. Vì vậy, chúng phải dùng dữ liệu tổng hợp, không copy request/response production nguyên trạng. Điều này áp dụng cho WireMock mappings, MockWebServer recordings, Postman collections, JSON fixture, snapshot test và cassette từ công cụ ghi HTTP.

Ví dụ stub an toàn cho Slack Web API:

```json
{
  "ok": false,
  "error": "channel_not_found",
  "response_metadata": {
    "messages": ["[REDACTED_INTERNAL_DETAIL]"]
  }
}
```

Ví dụ request fixture dùng ID giả và không có token:

```json
{
  "channel": "C_TEST_ALERTS_001",
  "text": "Test notification for incident INC-TEST-2048"
}
```

Token trong HTTP request nên được inject riêng trong test runtime và không được ghi vào fixture. Nếu kiểm thử authorization header, dùng giá trị giả như `Bearer TEST_ONLY_TOKEN`, rồi xác minh logger/recorder đã loại bỏ header đó.

### Không dùng dữ liệu production làm stub

Khi cần tái hiện lỗi production, tạo fixture tổng hợp có cùng cấu trúc và loại lỗi nhưng thay giá trị nhận diện:

- Thay email bằng `user@example.test`.
- Thay tên khách hàng bằng `Customer Example`.
- Thay tenant/workspace thật bằng mã giả.
- Thay token bằng marker giả không có khả năng xác thực.
- Thay URL nội bộ bằng hostname test hoặc route giả.
- Rút gọn stack trace và loại bỏ query/body nhạy cảm.

Không chỉ đổi một phần token nhưng giữ lại phần còn có thể dùng để nhận diện hoặc xác thực. Không copy file HAR, cURL command hoặc HTTP recording có header `Authorization`, cookie và webhook URL vào test folder.

### Sanitizer cho JSON fixture

Với fixture có cấu trúc, ưu tiên loại bỏ field theo schema thay vì regex trên toàn bộ chuỗi JSON. Ví dụ, một sanitizer có thể loại bỏ các key nhạy cảm ở mọi cấp lồng nhau:

```java
private static final Set<String> SENSITIVE_KEYS = Set.of(
    "token", "access_token", "refresh_token", "client_secret",
    "signing_secret", "authorization", "cookie", "webhook_url",
    "response_url", "password", "api_key"
);

JsonNode sanitize(JsonNode node, ObjectMapper mapper) {
    if (node.isObject()) {
        ObjectNode output = mapper.createObjectNode();
        node.fields().forEachRemaining(entry -> {
            String key = entry.getKey();
            if (!SENSITIVE_KEYS.contains(key.toLowerCase(Locale.ROOT))) {
                output.set(key, sanitize(entry.getValue(), mapper));
            } else {
                output.put(key, "[REDACTED]");
            }
        });
        return output;
    }
    if (node.isArray()) {
        ArrayNode output = mapper.createArrayNode();
        node.forEach(value -> output.add(sanitize(value, mapper)));
        return output;
    }
    return node.deepCopy();
}
```

Đây là ví dụ khung dùng Jackson; cần bổ sung schema allowlist, xử lý alias như `botToken`, `webhookUrl`, header viết hoa/thường và secret nằm trong chuỗi URL. Không coi danh sách key là hoàn chỉnh. Với payload Slack, cần quét cả text value và URL; secret có thể được nhúng trong một trường có tên bình thường.

### Kiểm soát recording và snapshot

Nếu dùng công cụ ghi request/response để tạo stub:

1. Tắt ghi các header nhạy cảm trước khi bắt đầu recording.
2. Dùng dữ liệu test đã được tổng hợp.
3. Chạy sanitizer trên cassette trước khi lưu vào Git.
4. Quét toàn bộ file sau khi recording, không chỉ phần hiển thị trong IDE.
5. Review diff để phát hiện body, cookie hoặc URL bất thường.
6. Nếu phát hiện secret thật, revoke credential và xóa khỏi history/artifact theo quy trình.

Không dùng snapshot test để lưu toàn bộ Slack payload production. Snapshot nên phản ánh contract và các trường hiển thị cần kiểm tra, không chứa thông tin cá nhân hoặc credential.

## Che dữ liệu trong ảnh chụp màn hình và hình ảnh

Ảnh chụp dashboard, Slack desktop, browser hoặc log viewer có thể chứa nhiều dữ liệu ngoài vùng người chụp định chia sẻ: email ở góc màn hình, workspace name, URL, browser tab, notification preview, token trong address bar, customer ID, IP nội bộ hoặc nội dung channel khác.

Trước khi chia sẻ ảnh:

1. Chụp từ môi trường demo hoặc dữ liệu tổng hợp nếu có thể.
2. Đóng tab, cửa sổ và panel không liên quan; ẩn notification preview.
3. Che trực tiếp token, email, customer data, channel riêng tư và hostname nội bộ.
4. Kiểm tra toàn bộ ảnh ở độ phân giải gốc, không chỉ thumbnail.
5. Làm phẳng ảnh sau khi redaction để lớp che không thể bị kéo ra hoặc tắt.
6. Loại bỏ metadata không cần thiết như EXIF GPS, author, device name và timestamp nhạy cảm.
7. Mở lại file đã xuất để xác minh vùng che và metadata.

Không dùng một hình chữ nhật bán trong suốt hoặc blur nhẹ cho token và thông tin có thể khôi phục. Với dữ liệu nhạy cảm, che bằng vùng opaque hoặc thay hẳn bằng nền mới rồi export thành ảnh phẳng. Nếu ảnh có layer, annotation hoặc object ẩn, cần flatten và kiểm tra file kết quả.

### OCR và kiểm tra nội dung ảnh

OCR có thể giúp phát hiện text còn sót như email, token, URL hoặc ID trong ảnh. Tuy nhiên OCR không phát hiện được mọi nội dung: text nhỏ, xoay, mờ, nằm trong icon hoặc ảnh nền có thể bị bỏ qua. Dùng OCR như một bước kiểm tra bổ sung kết hợp review bằng mắt ở độ phân giải gốc.

Đối với screenshot Slack, kiểm tra:

- Workspace, channel và tên người dùng trong sidebar.
- Nội dung message/thread không liên quan.
- Mention, email hoặc avatar có thể nhận diện cá nhân.
- Browser address bar và query string.
- Toast, notification preview và tên file.
- Developer tools, console hoặc network panel có header/request body.

Đối với dashboard monitoring, kiểm tra hostname, IP, tenant label, customer ID, query text, trace ID và dữ liệu trên tooltip. Tooltip đôi khi chỉ xuất hiện khi hover, nên cần kiểm tra từng trạng thái trước khi chụp.

### Metadata và định dạng ảnh

PNG, JPEG và WebP có thể mang metadata hoặc profile màu. JPEG thường chứa EXIF; PNG có thể chứa text chunks hoặc metadata phần mềm tạo ảnh. Trước khi phát hành, loại bỏ metadata không cần thiết bằng công cụ xuất ảnh phù hợp và xác minh lại file đầu ra.

Không chỉ đổi tên file hoặc crop ảnh rồi cho rằng metadata đã biến mất. Crop có thể giữ nguyên EXIF và các chunk phụ. Nếu ảnh cần chứng minh một phần giao diện, tạo bản raster mới từ vùng đã làm sạch, không giữ layer gốc có dữ liệu nhạy cảm.

## Che dữ liệu trong file báo cáo và tài liệu đính kèm

File báo cáo có thể chứa dữ liệu không hiển thị trên trang đầu hoặc sheet đang mở. Cần kiểm tra cấu trúc bên trong trước khi gửi qua Slack, ticket hoặc kho chia sẻ.

| Định dạng | Vùng dễ bị bỏ sót | Cách kiểm tra/làm sạch |
| --- | --- | --- |
| PDF | Metadata author/title, text layer dưới vùng che, annotation, attachment, form field, trang ẩn hoặc OCR layer | Redact thật bằng công cụ hỗ trợ redaction, sanitize metadata, kiểm tra text extraction và attachment |
| XLSX | Sheet ẩn, row/column ẩn, comment/note, named range, hidden formula, external link, pivot cache, custom properties | Xóa dữ liệu nhạy cảm khỏi workbook model, kiểm tra toàn bộ sheet/metadata và mở lại file đã xuất |
| CSV | Cột không hiển thị trong spreadsheet, header nhạy cảm, dòng ẩn do filter, dữ liệu cá nhân | Xuất allowlist cột và dòng; không export toàn bộ dataset rồi chỉ ẩn cột trong UI |
| DOCX | Comment, tracked changes, hidden text, header/footer, document properties, embedded object | Accept/reject changes theo policy, xóa comments/hidden content và inspect package trước khi chia sẻ |
| JSON/XML | Field lồng nhau, attribute, debug metadata, token trong URL hoặc message | Sanitize theo schema và quét toàn bộ output |
| ZIP/archive | File con, bản sao tạm, log debug hoặc metadata trong từng file | Liệt kê và kiểm tra mọi entry; chỉ đóng gói file được duyệt |

### PDF: redaction thật và kiểm tra text layer

Vẽ một hình chữ nhật màu đen lên PDF không nhất thiết xóa text bên dưới. Người nhận có thể copy text, tìm kiếm, mở layer hoặc dùng công cụ chỉnh sửa để lấy lại dữ liệu. Dùng chức năng redaction thực sự của công cụ PDF để loại bỏ nội dung, sau đó sanitize metadata và attachment.

Sau khi redaction:

- Copy/paste text từ vùng đã che để xác minh nội dung không còn.
- Chạy text extraction trên toàn bộ trang.
- Kiểm tra annotation, form fields, embedded files và OCR layer.
- Xem từng trang ở độ phóng đại phù hợp.
- Kiểm tra author, title, subject, keywords và custom metadata.

Nếu chỉ cần chia sẻ hình ảnh của một trang, có thể rasterize trang đã làm sạch thành ảnh phẳng rồi tạo PDF mới. Cách này loại bỏ một số lớp văn bản/annotation nhưng vẫn phải kiểm tra ảnh raster và metadata.

### XLSX: kiểm tra cả workbook, không chỉ sheet đang mở

Một workbook có thể có sheet hidden/very hidden, cột hoặc hàng ẩn, comment, named range và pivot cache chứa dữ liệu cũ. Ẩn cột trong Excel không xóa dữ liệu khỏi file. Hãy tạo workbook báo cáo mới từ các cột được phép xuất, thay vì sao chép toàn bộ workbook production rồi ẩn phần không cần thiết.

Trước khi chia sẻ:

- Liệt kê tất cả worksheet và trạng thái visibility.
- Kiểm tra hidden rows/columns, comments/notes và named ranges.
- Kiểm tra formulas, external links, data connections và pivot cache.
- Xóa custom document properties và author nếu không cần.
- Kiểm tra ảnh, chart data và embedded object.
- Mở lại file đã xuất bằng một reader độc lập hoặc Excel trong môi trường test.

### CSV: chỉ xuất cột được phép

CSV không có cơ chế bảo vệ cột ẩn. Nếu dữ liệu có email hoặc customer identifier, loại bỏ ngay trong query/export DTO. Không tạo CSV chứa toàn bộ dữ liệu rồi dựa vào filter hoặc thao tác hiển thị để che cột.

Nếu file CSV sẽ được mở trong spreadsheet, cần xử lý thêm dữ liệu bắt đầu bằng `=`, `+`, `-` hoặc `@` theo chính sách chống formula injection. Việc escape formula không thay thế redaction dữ liệu nhạy cảm; cả hai cần được xử lý trước khi file được chia sẻ.

## Ví dụ tạo report DTO đã làm sạch

Thay vì export trực tiếp entity hoặc database row, xây một view model chứa trường cho phép xuất:

```java
public record SlackDeliveryReportRow(
    String notificationRef,
    String routeKey,
    String deliveryMode,
    String result,
    String errorCategory,
    Instant createdAt,
    long durationMs
) {}
```

Không thêm bot token, webhook URL, message body đầy đủ, email người nhận hoặc raw exception. Nếu báo cáo cần xác định người xử lý, dùng user alias/pseudonym theo chính sách thay vì email thật.

Ví dụ tạo CSV từ allowlist:

```java
CSVPrinter printer = new CSVPrinter(writer, CSVFormat.DEFAULT
    .withHeader("notification_ref", "route", "mode", "result", "error_category"));

for (SlackDeliveryReportRow row : rows) {
    printer.printRecord(
        row.notificationRef(),
        row.routeKey(),
        row.deliveryMode(),
        row.result(),
        row.errorCategory());
}
```

Ví dụ chỉ xuất những cột đã được chọn. Nếu báo cáo cần thêm field, cập nhật DTO và review chính sách dữ liệu trước khi thêm.

## Pseudonymization khi cần giữ khả năng đối chiếu

Đôi khi cần biết nhiều event thuộc cùng một người dùng hoặc tenant mà không để lộ giá trị thật. Có thể thay ID bằng pseudonym ổn định trong một phạm vi:

- Dùng mã giả tổng hợp cho fixture và demo.
- Dùng HMAC với secret key quản lý riêng nếu cần liên kết ổn định qua nhiều log mà không lưu ID gốc.
- Không dùng hash thuần cho email, số điện thoại hoặc ID có miền giá trị nhỏ; kẻ tấn công có thể dò ngược bằng dictionary.
- Giữ mapping từ pseudonym về giá trị thật trong hệ thống riêng, quyền truy cập hạn chế và audit.

Ví dụ tạo reference ổn định:

```java
String pseudonym = hmacService.reference("tenant", tenantId);
```

`hmacService` phải dùng khóa bí mật được quản lý ngoài source code. Không đưa HMAC key vào log hoặc artifact. Pseudonym vẫn có thể là dữ liệu có khả năng liên kết, nên không tự động coi nó là dữ liệu công khai.

## Kiểm tra trước khi upload file hoặc ảnh lên Slack

Khi gửi file qua Slack Web API, kiểm tra nội dung trước khi upload và sau khi tạo file. Với Incoming Webhooks, không thể dùng webhook như kho lưu file tùy ý; nếu file cần upload, dùng API phù hợp và scope tương ứng.

Checklist trước upload:

1. Xác nhận người nhận/channel có quyền xem loại dữ liệu này.
2. Xác nhận file được tạo từ DTO/dataset đã làm sạch.
3. Quét text, metadata, hidden content, embedded object và attachment.
4. Kiểm tra tên file không chứa email, customer name hoặc secret.
5. Kiểm tra kích thước và loại file theo policy.
6. Lưu hash/version của artifact đã được review nếu cần audit.
7. Ghi nhận file upload result mà không log file URL hoặc credential.

Không upload file gốc rồi đăng một message nói rằng nội dung đã được redacted. File đính kèm phải là bản đã làm sạch. Nếu có nhiều phiên bản, xóa hoặc thu hồi quyền truy cập bản cũ theo khả năng Slack và chính sách lưu trữ.

## Retention, quyền truy cập và xóa artifact

Artifact đã làm sạch vẫn có thể chứa thông tin nội bộ. Áp dụng quyền truy cập theo mục đích:

- Log production chỉ cho nhóm vận hành/security cần thiết.
- Fixture và stub trong repository chỉ dùng dữ liệu tổng hợp.
- Screenshot dùng trong ticket cần giới hạn audience và thời gian lưu.
- Báo cáo gửi qua Slack chỉ vào channel có thành viên phù hợp.
- File tạm, bản xuất cũ và artifact CI cần retention ngắn theo policy.
- Bản raw cần điều tra phải được lưu riêng, mã hóa, có audit và xóa theo hạn.

Không giữ ảnh chụp, log hoặc báo cáo vô thời hạn chỉ vì chi phí lưu trữ thấp. Cần xác định owner, mục đích, audience và retention period. Khi incident đóng, xóa hoặc archive artifact theo quy trình của tổ chức.

## Kiểm thử redaction và phát hiện rò rỉ

Tạo marker giả riêng cho từng nhóm dữ liệu để dễ phát hiện trong test, ví dụ `FAKE_BOT_TOKEN_MARKER_01`, `person@example.test` và `CUSTOMER_TEST_2048`. Không dùng secret thật làm test input.

| Artifact | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Application log | Capture log output và quét marker giả | Không còn token, email hoặc dữ liệu bị cấm; còn correlation/error code cần thiết |
| Stack trace | Kiểm tra sink log/trace sau redaction | Không có URL query, header hoặc payload nhạy cảm |
| JSON stub | Parse đệ quy và quét key/value | Không có secret field hoặc giá trị marker |
| HTTP cassette | Kiểm tra request/response headers và body | Không chứa Authorization, cookie, webhook URL hoặc dữ liệu production |
| Screenshot | OCR, xem ở độ phân giải gốc và kiểm tra metadata | Không còn text/ảnh nhạy cảm hoặc metadata không cần thiết |
| PDF | Text extraction, kiểm tra annotation/attachment và metadata | Nội dung đã redaction không thể copy/tìm lại |
| XLSX | Liệt kê sheet, hidden content, comments và named ranges | Không có dữ liệu ngoài allowlist |
| CSV | Kiểm tra header và mọi dòng | Chỉ chứa cột được duyệt; không có dữ liệu nhạy cảm |
| Slack attachment | Tải lại file test và quét nội dung | File được upload là bản đã làm sạch |
| CI artifact | Quét file sau build/test | Không có secret marker hoặc fixture production |

Không chỉ kiểm tra chuỗi đầu ra ở unit test. Cần kiểm tra artifact thực sau khi được tạo bởi đúng thư viện export và công cụ đóng gói, vì metadata hoặc hidden data có thể được thêm ở bước cuối.

Ví dụ test log redaction:

```java
@Test
void logDoesNotContainSensitiveMarkers() {
    String fakeToken = "FAKE_BOT_TOKEN_MARKER_01";
    String fakeEmail = "person@example.test";

    deliveryLogger.logFailure(
        "NTF-TEST-2048",
        "production-critical",
        "invalid_auth",
        fakeToken,
        fakeEmail);

    String output = testAppender.capturedText();
    assertThat(output).doesNotContain(fakeToken, fakeEmail);
    assertThat(output).contains("NTF-TEST-2048", "invalid_auth");
}
```

Ví dụ là cấu trúc minh họa; test thực tế cần đưa dữ liệu giả qua đúng code path mà production dùng để render/log, rồi kiểm tra cả logger appender, encoder và exporter nếu có.

## Checklist trước khi chia sẻ artifact

- [ ] Artifact được tạo từ allowlist field hoặc dữ liệu tổng hợp.
- [ ] Bot/user token, webhook URL, Client Secret, signing secret và `response_url` đã bị loại bỏ.
- [ ] Email, customer data, tenant identifier và hostname nội bộ được xử lý theo policy.
- [ ] Log và stack trace không chứa raw request/response hoặc exception message chưa lọc.
- [ ] Stub, fixture, cassette và snapshot không lấy trực tiếp từ production.
- [ ] Ảnh đã được che bằng vùng opaque, flatten và kiểm tra ở độ phân giải gốc.
- [ ] EXIF, author, hidden layer và metadata không cần thiết đã được loại bỏ.
- [ ] PDF text layer, annotation, attachment và metadata đã được kiểm tra.
- [ ] XLSX hidden sheet/row/column, comment, formula, pivot cache và external link đã được kiểm tra.
- [ ] CSV chỉ xuất cột được phép và xử lý formula injection khi cần.
- [ ] File upload lên Slack là bản đã làm sạch, không phải bản gốc.
- [ ] Audience, quyền truy cập, owner và retention của artifact đã được xác định.
- [ ] Redaction test và secret scanning chạy trong CI.

## Nguyên tắc triển khai

- Phân loại dữ liệu trước khi ghi log, tạo stub, chụp ảnh hoặc xuất báo cáo.
- Ưu tiên allowlist và view model riêng cho từng artifact; dùng regex redaction như lớp bổ sung.
- Không ghi raw Slack request/response, credential properties hoặc exception message chưa làm sạch.
- Dùng dữ liệu tổng hợp trong stub, mock server, cassette và snapshot; không commit recording production.
- Che ảnh bằng vùng opaque, flatten, loại metadata và kiểm tra OCR/ảnh ở độ phân giải gốc.
- Redact PDF thực sự; kiểm tra XLSX hidden content; xuất CSV từ danh sách cột được duyệt.
- Dùng pseudonym/HMAC khi cần đối chiếu, không dùng hash thuần cho định danh có thể dò ngược.
- Kiểm tra artifact sau bước export cuối cùng và trước khi upload Slack.
- Giới hạn quyền, retention và audit cho log, ảnh, fixture và báo cáo.
- Dùng marker giả để kiểm thử rò rỉ qua log, stub, ảnh, file và CI artifact.

Che dữ liệu trong log, stub, ảnh và file báo cáo giúp giữ lại thông tin cần để chẩn đoán mà không phát tán credential hoặc dữ liệu production. Khi ứng dụng Java/Spring tạo từng artifact từ dữ liệu đã phân loại, kiểm tra cả nội dung hiển thị lẫn metadata/hidden content và giới hạn quyền lưu trữ, quy trình thông báo Slack sẽ an toàn hơn từ lúc tạo đến lúc chia sẻ.
