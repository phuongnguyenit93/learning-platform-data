# HTTP 200 nhưng thông báo thất bại do `ok=false`

Khi gọi Slack Web API, HTTP `200 OK` chỉ cho biết Slack đã trả về một HTTP response thành công ở tầng giao thức. Nó không bảo đảm method nghiệp vụ đã thực hiện thành công. Slack Web API thường biểu diễn kết quả của method trong JSON body bằng trường `ok`: `true` là method thành công, còn `false` cho biết method thất bại và thường đi kèm mã `error`.

Vì vậy, một ứng dụng Java/Spring chỉ kiểm tra HTTP status có thể ghi nhận nhầm thông báo thất bại thành công. Ví dụ `chat.postMessage` trả HTTP 200 cùng `{"ok":false,"error":"not_in_channel"}`: request đã tới Slack và nhận response bình thường, nhưng message không được đăng. Cần kiểm tra kết quả API trước khi cập nhật delivery state, đồng thời phân loại lỗi để quyết định sửa cấu hình, sửa payload hay retry.

## 1. Phân biệt HTTP success và Slack API success

Một lời gọi Slack Web API có ít nhất hai lớp kết quả:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| HTTP transport | Request có nhận được response HTTP hợp lệ không? | `200`, `429`, `500` |
| Slack API method | Method có hoàn thành thành công theo hợp đồng Slack không? | JSON `ok: true` hoặc `ok: false` |

Ví dụ method thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1797163200.000100",
  "message": {
    "text": "Bản phát hành đã hoàn tất."
  }
}
```

Ví dụ method thất bại dù HTTP thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

Trong ví dụ thứ hai, không có message mới được xác nhận là đã đăng. Nếu ứng dụng chỉ kiểm tra `statusCode == 200`, nó sẽ ghi sai trạng thái delivery, không retry hoặc không báo lỗi cho owner.

Quy tắc xử lý là:

1. Kiểm tra HTTP status và headers.
2. Nếu body là Slack Web API JSON, parse body và kiểm tra `ok`.
3. Chỉ coi method thành công khi `ok == true` và response có các field cần thiết theo method.
4. Nếu `ok == false`, đọc `error` và phân loại theo nguyên nhân.
5. Chỉ retry nếu lỗi được xác định là tạm thời và retry policy cho phép.

Không gộp hai lớp thành một boolean như `httpSuccess`. Hãy lưu riêng HTTP status và API result để chẩn đoán.

## 2. `ok` là kết quả chính của Slack Web API

Trong response JSON của Slack Web API, `ok` là boolean thể hiện method thành công hay thất bại:

- `ok: true`: Slack xác nhận method đã thành công theo hợp đồng API.
- `ok: false`: method thất bại; trường `error` thường chứa mã lỗi.

Một số method còn trả thêm thông tin hữu ích như `channel`, `ts`, `file`, `message`, `needed`, `provided` hoặc `response_metadata`. Những field này phụ thuộc method. Không giả định tất cả response đều có cùng schema.

Với `chat.postMessage`, khi `ok: true`, ứng dụng thường cần lưu `channel` và `ts` để tham chiếu message về sau. Nếu `ok: false`, không ghi `ts` giả hoặc đánh dấu notification đã gửi. Nếu response thành công nhưng thiếu field bắt buộc theo hợp đồng method, coi đó là response bất thường cần chẩn đoán, không tự suy đoán dữ liệu.

### `warning` không làm `ok: true` thành thất bại

Slack có thể trả response thành công kèm warning. Ví dụ:

```json
{
  "ok": true,
  "warning": "missing_charset",
  "response_metadata": {
    "warnings": ["missing_charset"]
  }
}
```

Method này vẫn thành công. Ứng dụng nên ghi nhận warning để sửa request hoặc header, nhưng không chuyển delivery thành failed và không retry chỉ vì warning.

## 3. Các lỗi `ok=false` thường gặp khi gửi notification

Mã `error` cụ thể phụ thuộc method và có thể thay đổi. Bảng dưới đây là nhóm lỗi thường gặp khi gửi message hoặc tương tác Slack:

| `error` | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| `not_in_channel` | Bot/user token không có quyền gửi vào conversation đó hoặc bot chưa tham gia channel | Kiểm tra channel membership và scope; mời bot vào channel nếu cần |
| `channel_not_found` | Channel ID sai, workspace không khớp hoặc app không truy cập được conversation | Kiểm tra installation, channel ID và quyền truy cập |
| `missing_scope` | Token thiếu OAuth scope cần thiết cho method | Kiểm tra `needed`/`provided`, bổ sung scope và hoàn tất reauthorization/reinstall |
| `invalid_auth`, `not_authed` | Token thiếu, sai hoặc không được gửi đúng | Kiểm tra token type, secret store và Authorization header |
| `token_revoked` | Token đã bị thu hồi | Dừng dùng token đó; xử lý revocation hoặc OAuth lại theo installation |
| `invalid_arguments` | Tham số method không hợp lệ | Sửa request builder và dữ liệu đầu vào |
| `invalid_blocks` | Block Kit JSON không hợp lệ hoặc không đúng schema | Validate block type, text object, element và giới hạn |
| `msg_too_long` | Text hoặc nội dung message vượt giới hạn | Rút gọn nội dung hoặc chuyển phần chi tiết sang trang nghiệp vụ |
| `is_archived` | Conversation đã archive | Chọn channel còn hoạt động theo policy |
| `no_permission`, `restricted_action` | Workspace hoặc resource policy không cho phép thao tác | Kiểm tra quyền admin, app policy và membership |
| `internal_error`, `service_unavailable` | Lỗi phía dịch vụ có thể tạm thời | Retry có giới hạn theo policy và theo method |
| `ratelimited` | Method bị giới hạn tần suất | Kiểm tra HTTP status/header và tuân thủ `Retry-After` nếu được trả |

Không coi danh sách này là đầy đủ. Hãy xem method reference cụ thể để hiểu các error code được method đó hỗ trợ. Một số lỗi có cùng biểu hiện HTTP nhưng nguyên nhân và cách phục hồi khác nhau.

## 4. Phân loại lỗi trước khi quyết định retry

Retry chỉ hữu ích khi nguyên nhân có khả năng tự phục hồi. Gửi lại request không sửa được token sai, thiếu scope, channel không tồn tại hoặc Block Kit payload lỗi.

Có thể phân loại lỗi thành các nhóm nội bộ:

| Nhóm | Ví dụ | Retry? | Việc cần làm |
|---|---|---|---|
| Authentication | `invalid_auth`, `not_authed`, `token_revoked` | Không retry cùng credential | Dừng token, kiểm tra rotation/revocation và reauthorization |
| Authorization/configuration | `missing_scope`, `not_in_channel`, `no_permission` | Không retry cho tới khi cấu hình đổi | Sửa scope, membership hoặc workspace policy |
| Destination | `channel_not_found`, `is_archived` | Không retry nguyên trạng | Sửa channel mapping hoặc đích nhận |
| Payload | `invalid_arguments`, `invalid_blocks`, `msg_too_long` | Không retry nguyên trạng | Sửa template, dữ liệu hoặc Block Kit |
| Rate limit | HTTP 429, error rate-limit được method trả | Có, sau thời gian được phép | Đọc `Retry-After`, cập nhật bucket và delayed queue |
| Transient service | `internal_error`, `service_unavailable` | Có giới hạn | Backoff, jitter, retry budget và TTL |
| Unknown | Error code chưa được nhận diện | Không retry vô hạn | Ghi nhận, dead-letter hoặc yêu cầu phân tích |

Classifier phải giữ lại mã lỗi gốc. Không biến mọi lỗi không biết thành transient; làm vậy sẽ khiến queue retry liên tục các request không thể thành công.

### Ví dụ classifier trong Java

```java
public enum SlackFailureKind {
    AUTHENTICATION,
    AUTHORIZATION,
    DESTINATION,
    INVALID_PAYLOAD,
    RATE_LIMIT,
    TRANSIENT,
    UNKNOWN
}

public final class SlackErrorClassifier {
    private SlackErrorClassifier() {}

    public static SlackFailureKind classify(String error) {
        if (error == null || error.isBlank()) {
            return SlackFailureKind.UNKNOWN;
        }

        return switch (error) {
            case "invalid_auth", "not_authed", "token_revoked" ->
                SlackFailureKind.AUTHENTICATION;
            case "missing_scope", "not_in_channel", "no_permission",
                 "restricted_action" -> SlackFailureKind.AUTHORIZATION;
            case "channel_not_found", "is_archived" ->
                SlackFailureKind.DESTINATION;
            case "invalid_arguments", "invalid_blocks", "msg_too_long" ->
                SlackFailureKind.INVALID_PAYLOAD;
            case "ratelimited" -> SlackFailureKind.RATE_LIMIT;
            case "internal_error", "service_unavailable" ->
                SlackFailureKind.TRANSIENT;
            default -> SlackFailureKind.UNKNOWN;
        };
    }
}
```

Ví dụ dùng Java 17 switch expression. Nếu dự án dùng Java 8/11, viết switch statement hoặc map tương đương. Danh sách error code cần được kiểm tra theo Slack method đang dùng; bổ sung mã method-specific khi cần, không sao chép classifier này thành một danh sách bất biến cho mọi method.

## 5. Đọc `ok` bằng Slack Java SDK

Slack Java SDK cung cấp response model riêng cho từng Web API method. Ví dụ `chat.postMessage` trả `ChatPostMessageResponse`, thường có `isOk()`, `getError()`, `getChannel()` và `getTs()`.

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text(messageText));

if (!response.isOk()) {
    String error = response.getError();
    SlackFailureKind kind = SlackErrorClassifier.classify(error);

    deliveryRepository.markApiFailure(
        notificationId,
        200,
        error,
        kind.name()
    );

    retryPolicy.handleApiFailure(notificationId, kind, error);
    return;
}

if (response.getChannel() == null || response.getTs() == null) {
    deliveryRepository.markResponseAnomaly(notificationId);
    return;
}

deliveryRepository.markAccepted(
    notificationId,
    response.getChannel(),
    response.getTs()
);
```

`deliveryRepository` và `retryPolicy` là abstraction nội bộ. Ví dụ cố ý truyền HTTP status `200` vào bản ghi lỗi để cho thấy HTTP success vẫn có thể là API failure; trong code thực tế hãy lấy status từ transport metadata nếu cần thay vì hard-code. Accessor và kiểu response có thể thay đổi theo version SDK, nên xác nhận bằng Javadoc của dependency đang pin.

Không viết:

```java
if (httpResponse.getStatusCode().is2xxSuccessful()) {
    deliveryRepository.markAccepted(notificationId);
}
```

Đoạn code này chỉ kiểm tra HTTP layer và sẽ đánh dấu nhầm response `ok:false` thành thành công.

## 6. Tách lỗi API khỏi lỗi transport trong Java

Một lời gọi SDK có thể gặp hai tình huống khác nhau:

- Slack trả response HTTP và JSON parse được, trong đó `ok` là `false`.
- Request không nhận được response hợp lệ vì timeout, DNS, TLS, connection reset hoặc HTTP status ngoài dải thành công.

Với Slack Java SDK, method call có thể trả response model khi Slack trả HTTP 200, kể cả `ok:false`; các lỗi transport/HTTP ngoài dự kiến có thể được biểu diễn bằng exception như `IOException` hoặc `SlackApiException` tùy method và phiên bản SDK.

Ví dụ khung:

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(req -> req
        .channel(channelId)
        .text(messageText));

    if (!response.isOk()) {
        handleSlackApiFailure(response.getError());
        return;
    }

    markAccepted(response.getChannel(), response.getTs());
} catch (SlackApiException e) {
    // HTTP/API transport response không được SDK xử lý như response model bình thường.
    handleHttpFailure(e);
} catch (IOException e) {
    // Không nhận được response chắc chắn: có thể cần trạng thái UNKNOWN.
    handleTransportFailure(e);
}
```

Đây là mẫu xử lý tổng quát; chữ ký exception cụ thể phụ thuộc method và phiên bản SDK. Nếu transport layer cho phép đọc status/header/body từ exception, lưu các dữ liệu đó đã redact. Không ghi toàn bộ exception hoặc response body nếu chúng có thể chứa token hay nội dung nhạy cảm.

### Timeout khác với `ok:false`

Nếu Slack trả `ok:false`, ứng dụng đã nhận được kết quả method thất bại và có thể phân loại theo error code. Nếu request timeout sau khi gửi, ứng dụng không biết chắc Slack đã nhận và xử lý request hay chưa. Đây là trạng thái `UNKNOWN`, không nên gộp với `FAILED_PERMANENT` hoặc `RETRY_SCHEDULED` ngay lập tức.

Với `chat.postMessage`, retry một request timeout có thể tạo message trùng nếu Slack đã đăng message nhưng response bị mất. Dùng correlation ID nội bộ, lưu trạng thái attempt và có quy trình đối soát khi method hỗ trợ đọc lịch sử/replies. Không giả định Web API cung cấp idempotency key chung cho mọi lần gửi message.

## 7. Kiểm tra raw JSON khi không dùng SDK

Nếu ứng dụng gọi Web API bằng `WebClient`, `RestClient` hoặc HTTP client riêng, hãy parse body và kiểm tra `ok` tường minh.

Ví dụ dùng Jackson:

```java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode okNode = root.get("ok");

if (okNode == null || !okNode.isBoolean()) {
    throw new SlackProtocolException("Slack response is missing boolean 'ok'");
}

if (!okNode.booleanValue()) {
    String error = root.path("error").asText(null);
    handleSlackApiFailure(error);
    return;
}

handleSlackApiSuccess(root);
```

Không dùng `root.path("ok").asBoolean(true)` vì giá trị mặc định `true` có thể biến response thiếu field thành thành công. Nếu `ok` vắng mặt, sai kiểu hoặc body không parse được, đó là response bất thường cần được ghi nhận như protocol/unknown result.

Không tự dựng JSON bằng string concatenation. Dùng serializer cho request và parser cho response để xử lý đúng dấu ngoặc kép, backslash, newline và Unicode.

## 8. Phân biệt Slack Web API với Incoming Webhooks

Không áp dụng parser `ok` của Web API cho mọi cách gửi Slack.

| Đặc điểm | Slack Web API | Incoming Webhooks |
|---|---|---|
| Ví dụ endpoint | `chat.postMessage` | URL webhook được cấp khi cài app |
| Response body thành công thường gặp | JSON `{"ok":true,...}` | Text body `ok` |
| API failure | JSON `{"ok":false,"error":"..."}` có thể đi cùng HTTP 200 | HTTP status lỗi và body text như `invalid_payload` hoặc mã webhook cụ thể |
| Parser | JSON response model và kiểm tra `isOk()` | HTTP status/body text theo webhook contract |
| Dữ liệu response | Có thể có `channel`, `ts`, `response_metadata` | Không có cùng schema Web API `ok/error` |

Ví dụ Incoming Webhook thành công:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
```

```text
ok
```

Với webhook, cần kiểm tra status và body text theo hợp đồng webhook. Không deserialize body text `ok` thành JSON Web API response. Tương tự, không kỳ vọng Incoming Webhook trả `channel` và `ts` như `chat.postMessage`.

## 9. Đọc thêm `needed`, `provided` và `response_metadata`

Một số lỗi trả thêm dữ liệu giúp chẩn đoán. Ví dụ `missing_scope`:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

`needed` cho biết scope cần thiết; `provided` cho biết scope token đang có theo response. Hãy dùng dữ liệu này để xác định bước sửa quyền. Chỉ thêm scope trong Slack app configuration chưa đủ để token hiện có nhận quyền mới; có thể cần OAuth consent/reinstall theo quy trình.

`response_metadata` có thể chứa `warnings`, `messages` hoặc field riêng của method. Nó bổ sung thông tin chẩn đoán, không thay thế `ok` và `error`. Hãy kiểm tra null trước khi đọc metadata vì không phải response nào cũng có object này.

Nếu `ok:true` kèm warning, đánh dấu method thành công và ghi warning riêng. Nếu `ok:false` kèm messages, giữ error code làm tín hiệu phân loại chính; messages chỉ bổ sung ngữ cảnh.

## 10. Mô hình trạng thái delivery để tránh false success

Nên lưu trạng thái gửi theo vòng đời rõ ràng thay vì một cột `sent=true/false`.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT
    IN_FLIGHT --> ACCEPTED: HTTP response + ok true
    IN_FLIGHT --> FAILED_PERMANENT: ok false, lỗi cấu hình/payload
    IN_FLIGHT --> RETRY_SCHEDULED: lỗi tạm thời hoặc 429
    IN_FLIGHT --> UNKNOWN: timeout / response không xác định
    RETRY_SCHEDULED --> IN_FLIGHT: đến hạn và còn retry budget
    RETRY_SCHEDULED --> DEAD_LETTER: hết retry budget hoặc TTL
    UNKNOWN --> ACCEPTED: đối soát xác nhận đã đăng
    UNKNOWN --> RETRY_SCHEDULED: xác nhận chưa có side effect và được phép retry
```

Ý nghĩa:

- `ACCEPTED`: Slack xác nhận method thành công. Với `chat.postMessage`, lưu `channel` và `ts` trả về.
- `FAILED_PERMANENT`: lỗi không tự phục hồi như payload, scope hoặc destination; cần người sửa.
- `RETRY_SCHEDULED`: lỗi có thể phục hồi, có thời điểm thử lại và retry budget.
- `UNKNOWN`: không đủ bằng chứng để kết luận request có được Slack xử lý hay không.
- `DEAD_LETTER`: job đã hết chính sách retry hoặc cần điều tra thủ công.

`ACCEPTED` không có nghĩa người nhận đã đọc hoặc nhìn thấy message. Nó chỉ có nghĩa Slack đã chấp nhận thao tác theo response API. Nếu nghiệp vụ cần xác nhận người dùng đã nhận/đọc, phải có workflow tương tác riêng.

## 11. Chính sách retry cho `ok=false`

Không retry chỉ vì HTTP status là 200 hoặc vì `ok` là false. Hãy dùng error classifier:

### Không retry nguyên trạng

- `invalid_auth`, `not_authed`, `token_revoked`.
- `missing_scope`, `not_in_channel`, `no_permission`.
- `channel_not_found`, `is_archived`.
- `invalid_arguments`, `invalid_blocks`, `msg_too_long`.

Các lỗi này cần sửa token, quyền, đích hoặc payload. Sau khi nguyên nhân được sửa, có thể đưa job vào retry/replay có chủ đích; không để worker tự gửi lại cùng request liên tục.

### Có thể retry có giới hạn

- HTTP 429: đọc `Retry-After` từ HTTP response header và không gọi lại trước thời điểm được yêu cầu.
- Lỗi dịch vụ tạm thời như `internal_error` hoặc `service_unavailable`, nếu method reference và response cho thấy thao tác có thể thử lại.
- Lỗi kết nối xảy ra trước khi request được gửi, nếu transport có thể xác định chắc chắn request chưa tới Slack.

Với HTTP 200 + `ok:false` có error rate-limit, dùng thông tin rate limit và header nếu response có. Không giả định mọi `ratelimited` đều có cùng header hoặc cùng semantics giữa các method; kiểm tra tài liệu method và dữ liệu thực tế.

### Dùng backoff và retry budget

Với lỗi tạm thời không có `Retry-After`, dùng exponential backoff có jitter và giới hạn số lần thử/tổng thời gian. Lưu `attempt_count`, `next_attempt_at`, `expires_at` và `last_error`. Không giữ worker trong `Thread.sleep()`; đưa job vào delayed queue để worker xử lý việc khác.

Với message creation, phải cân nhắc duplicate khi kết quả không rõ. Chỉ retry khi đã phân loại được lỗi hoặc có quy trình idempotency/đối soát phù hợp.

## 12. Cách ghi log để chẩn đoán HTTP 200 / `ok=false`

Log cần cho phép người vận hành tìm nguyên nhân mà không làm lộ credential hoặc dữ liệu khách hàng.

Nên ghi các trường có cấu trúc:

- Slack method, ví dụ `chat.postMessage`.
- HTTP status.
- `ok` nếu parse được.
- `error` code và failure kind.
- Request ID từ response header nếu transport expose.
- Workspace/channel alias nội bộ.
- Notification ID/correlation ID.
- Attempt number, retry decision và `next_attempt_at`.
- SDK version và app release version.
- Delivery state trước/sau.

Không ghi:

- Bot Token, User Token, App-level Token, Signing Secret hoặc `Authorization` header.
- Incoming Webhook URL.
- Nội dung message đầy đủ nếu có dữ liệu khách hàng/nhạy cảm.
- Raw response/request body chưa redact.
- File bytes, upload URL hoặc session secret.

Không dùng `error` text hoặc message body tùy ý làm metric label có cardinality cao. Metric nên dùng method, delivery mode, error class, HTTP status và priority với tập giá trị được kiểm soát.

## 13. Metrics và cảnh báo cho API-level failure

Theo dõi riêng HTTP success và Slack API success:

| Metric | Mục đích |
|---|---|
| `slack_http_responses_total{method,status}` | Đếm response theo HTTP status |
| `slack_api_results_total{method,ok,error_class}` | Đếm method success/failure |
| `slack_delivery_accepted_total{method}` | Số notification được Slack chấp nhận |
| `slack_delivery_failed_total{method,error_class}` | Số lỗi không gửi được |
| `slack_delivery_retry_total{method,reason}` | Số lần retry |
| `slack_delivery_unknown_total{method}` | Kết quả chưa xác định |
| `slack_queue_oldest_age_seconds` | Tuổi job chờ lâu nhất |
| `slack_api_warning_total{method,warning}` | Warning được ghi nhận |

Đặt alert khi HTTP 2xx vẫn đi cùng tỷ lệ `ok:false` tăng cao. Đây là dấu hiệu mà dashboard chỉ dựa vào HTTP status sẽ bỏ sót. Theo dõi theo method và installation alias để phân biệt lỗi scope của một workspace với lỗi payload toàn hệ thống.

Không đặt token, user ID cá nhân, message text hoặc webhook URL vào metric label. Với workspace/channel, dùng alias hoặc ID đã kiểm soát cardinality và chính sách dữ liệu.

## 14. Kiểm thử để không đánh dấu nhầm thành công

Unit và contract tests cần bao phủ ít nhất:

- HTTP 200 + `ok:true` được đánh dấu `ACCEPTED`.
- HTTP 200 + `ok:false` + `not_in_channel` không được đánh dấu accepted.
- HTTP 200 + `ok:false` + `missing_scope` được phân loại configuration/authorization.
- HTTP 200 + `ok:false` + `invalid_blocks` không retry nguyên trạng.
- HTTP 200 + `ok:false` + `internal_error` đi qua transient policy có giới hạn.
- HTTP 429 đọc `Retry-After` và không retry sớm.
- HTTP 5xx và `IOException` được phân biệt với API-level `ok:false`.
- Body không phải JSON, JSON malformed hoặc thiếu boolean `ok` không được đánh dấu accepted.
- `ok:true` kèm warning vẫn là success và warning được ghi nhận.
- `ok:true` thiếu field method-specific bắt buộc được ghi nhận là response anomaly.
- Incoming Webhook `200` + body `ok` được xử lý theo webhook contract.
- Incoming Webhook body `invalid_payload` không bị parse như JSON Web API.
- Timeout sau khi gửi không bị đánh dấu failed chắc chắn hoặc retry mù quáng.
- Log/metric không chứa token, webhook URL hoặc nội dung nhạy cảm.

Ví dụ test cho lỗi HTTP 200 nhưng API thất bại:

```java
@Test
void http200WithOkFalseMustNotBeMarkedAccepted() {
    ChatPostMessageResponse response = new ChatPostMessageResponse();
    response.setOk(false);
    response.setError("not_in_channel");

    deliveryHandler.handle(response, notificationId);

    verify(deliveryRepository).markApiFailure(
        notificationId,
        200,
        "not_in_channel",
        "AUTHORIZATION"
    );
    verify(deliveryRepository, never()).markAccepted(any(), any(), any());
}
```

Tên setter và khả năng khởi tạo response model trực tiếp tùy phiên bản SDK. Có thể deserialize JSON fixture thành `ChatPostMessageResponse` để test sát serializer hơn. `deliveryHandler` là service nội bộ cần kiểm tra cả trạng thái và retry decision.

## 15. Quy trình điều tra khi dashboard báo HTTP 200 nhưng không có message

1. Tìm notification ID/correlation ID trong delivery store.
2. Xác định Slack method và delivery mode (Web API hay Incoming Webhook).
3. Đọc HTTP status, response content type và request ID nếu có.
4. Nếu Web API JSON, kiểm tra boolean `ok` trước khi đọc `error`.
5. Nếu `ok:false`, phân loại error code và đọc `needed`, `provided` hoặc metadata nếu có.
6. Kiểm tra workspace, token type, scope, channel membership và trạng thái channel.
7. Nếu payload lỗi, tái tạo template trong test và validate Block Kit trước khi gửi lại.
8. Nếu rate limit, kiểm tra `Retry-After`, bucket và thời điểm retry.
9. Nếu lỗi dịch vụ tạm thời, kiểm tra retry budget, TTL và dead-letter.
10. Nếu timeout hoặc response không xác định, đối soát trước khi gửi message mới.
11. Cập nhật trạng thái và ticket với error code, method, request ID đã redact.

Không dùng câu “HTTP 200 nên Slack đã gửi” trong incident report nếu chưa kiểm tra `ok`. Hãy dùng từ chính xác: “HTTP response thành công, Slack API method trả lỗi `...`” hoặc “Slack xác nhận method thành công (`ok:true`)”.

## 16. Runbook khắc phục các lỗi phổ biến

| Lỗi | Kiểm tra | Khắc phục |
|---|---|---|
| `not_in_channel` | Bot có ở channel không? Có dùng đúng workspace token không? | Mời bot vào channel hoặc cập nhật routing/membership theo policy |
| `channel_not_found` | ID có đúng workspace? Channel có archive? | Sửa mapping và kiểm tra quyền truy cập |
| `missing_scope` | `needed` và `provided` là gì? | Cập nhật scope, OAuth consent/reinstall và token store |
| `invalid_auth`/`token_revoked` | Token version, expiry, revocation event và installation status | Dừng token lỗi; refresh hoặc reauthorize đúng quy trình |
| `invalid_blocks` | Block type, text object, action và giới hạn có hợp lệ? | Sửa template và chạy contract test |
| `msg_too_long` | Text/blocks nào vượt giới hạn? | Rút gọn và đưa chi tiết sang link nghiệp vụ |
| `ratelimited`/429 | Header `Retry-After`, method/workspace/channel bucket | Đặt `blocked_until`, đưa job vào delayed queue |
| `internal_error` | Tỷ lệ lỗi theo method, Slack request ID và thời điểm | Retry có giới hạn, theo dõi duplicate và dead-letter |

Sau khi khắc phục, replay job chỉ khi notification còn giá trị, installation vẫn active và trạng thái trước đó không phải đã accepted. Không replay toàn bộ dead-letter một cách mù quáng.

## 17. Tài liệu tham khảo

- [Slack: Web API](https://docs.slack.dev/web-api/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API errors](https://docs.slack.dev/reference/methods/)
- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack Java SDK: Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## 18. Nguyên tắc cần ghi nhớ

HTTP `200 OK` không chứng minh Slack Web API method đã thành công. Với Web API, luôn kiểm tra boolean `ok`; nếu `false`, đọc `error` và phân loại theo authentication, authorization, destination, payload, rate limit hoặc transient service. Không retry lỗi cấu hình/payload nguyên trạng. Với 429, tuân thủ `Retry-After`; với timeout sau khi request đã gửi, dùng trạng thái `UNKNOWN` và đối soát để tránh duplicate.

Trong Java/Spring, dùng `isOk()`/`getError()` của response model Slack Java SDK hoặc parse JSON tường minh; không chỉ kiểm tra HTTP status. Phân biệt API-level failure với lỗi transport, giữ `warning` riêng khi `ok:true`, và dùng parser khác cho Incoming Webhooks. Lưu delivery state, metrics và log theo method/error code mà không lộ credential. Cách xử lý này ngăn false-success và giúp notification được sửa hoặc retry đúng nguyên nhân.
