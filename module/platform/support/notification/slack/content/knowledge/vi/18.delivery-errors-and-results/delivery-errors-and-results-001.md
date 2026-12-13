# Đọc HTTP status, error, warnings và response_metadata

Khi gọi Slack Web API từ Java/Spring, cần đọc kết quả ở nhiều lớp. HTTP status cho biết request được xử lý thế nào ở tầng HTTP; trường `ok` và `error` trong JSON cho biết Slack API method có thực hiện thành công hay không; `warning` và `response_metadata` cung cấp thông tin chẩn đoán hoặc dữ liệu bổ sung. Nếu chỉ kiểm tra HTTP 200, ứng dụng có thể đánh dấu một thao tác thất bại là thành công. Nếu coi mọi warning là lỗi, ứng dụng lại có thể retry không cần thiết và tạo nhiễu.

Quy tắc cốt lõi là **kiểm tra transport trước, sau đó kiểm tra kết quả API, rồi mới xử lý cảnh báo và metadata**. Không gộp các trường này thành một boolean duy nhất. Mỗi trường trả lời một câu hỏi khác nhau và cần được ghi nhận theo đúng ngữ nghĩa.

## 1. Bốn lớp thông tin trong response

Một response Slack Web API có thể chứa các thông tin sau:

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| HTTP status | HTTP request/response có thành công ở tầng vận chuyển/giao thức không? | `200`, `429`, `500` |
| `ok` | Slack API method có hoàn thành thành công không? | `true` hoặc `false` |
| `error` / `warning` | Nếu method lỗi hoặc có cảnh báo, mã nào được trả về? | `missing_scope`, `invalid_arguments`, `missing_charset` |
| `response_metadata` | Có thông tin bổ sung nào cho chẩn đoán, cảnh báo hoặc phân trang không? | `warnings`, `messages`, `next_cursor` |

Các trường trong bảng không phải lúc nào cũng cùng xuất hiện. Ví dụ, response thành công có thể không có `error`; một method không phân trang có thể không có `next_cursor`; một response không có cảnh báo có thể bỏ hẳn `warning` và `response_metadata`.

## 2. HTTP status không thay thế `ok`

Slack Web API thường trả JSON response có `ok` và `error`. Nhiều lỗi ở cấp method được biểu diễn trong JSON ngay cả khi HTTP status là `200 OK`.

Ví dụ một thao tác thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000200",
  "message": {
    "text": "Bản phát hành đã hoàn tất."
  }
}
```

Ví dụ một lỗi API nhưng HTTP vẫn là 200:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

Vì vậy, kiểm tra `statusCode == 200` là chưa đủ. Với Slack Web API, cần xác nhận cả response body có `ok: true`. Nếu `ok: false`, xử lý mã `error` theo nhóm nguyên nhân dù HTTP status là 200.

Ngược lại, HTTP `429` là tín hiệu rate limit ở tầng HTTP. Hãy đọc header `Retry-After` và lên lịch retry theo thời gian Slack yêu cầu. Các lỗi HTTP `5xx` thường là lỗi dịch vụ hoặc trung gian có khả năng tạm thời; cần retry có giới hạn. HTTP `4xx` có thể đến từ Slack, reverse proxy, API gateway hoặc WAF, nên cần xem response body và nguồn phát sinh trước khi phân loại.

### Bảng đọc nhanh HTTP status

| HTTP status | Ý nghĩa ở tầng HTTP | Hành động ban đầu |
|---|---|---|
| `2xx` | Server đã trả response HTTP thành công | Với Web API, parse JSON và kiểm tra `ok`; không tự đánh dấu accepted |
| `400` | Request không hợp lệ theo tầng HTTP hoặc gateway | Đọc body, kiểm tra method, tham số và payload |
| `401` | Request bị từ chối do xác thực ở tầng HTTP | Kiểm tra token/header và lớp gateway; không retry nguyên trạng |
| `403` | Request bị cấm bởi quyền hoặc policy | Kiểm tra scope, membership, workspace policy hoặc proxy |
| `404` | Endpoint/đích không tồn tại hoặc bị che do quyền | Kiểm tra URL, method, workspace, channel và installation |
| `429` | Rate limit | Đọc `Retry-After`, trì hoãn request và điều tiết bucket |
| `5xx` | Lỗi phía server hoặc hạ tầng trung gian | Retry có giới hạn, backoff và jitter |

Đây là hướng dẫn tổng quát cho HTTP. Slack có thể trả một số lỗi nghiệp vụ dưới dạng HTTP 200 với `ok: false`; không suy ra mã lỗi Slack chỉ từ status.

## 3. Đọc `ok` và `error` trong Slack Web API

`ok` là kết quả chính ở cấp Slack API method:

- `ok: true`: method đã thực hiện thành công theo hợp đồng API.
- `ok: false`: method không hoàn tất; trường `error` thường cung cấp mã lỗi để phân loại.

Một số lỗi thường gặp:

| `error` | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `invalid_auth` / `not_authed` | Token thiếu, sai hoặc không được gửi đúng | Kiểm tra loại token và secret source |
| `token_revoked` | Token đã bị thu hồi | Cài đặt lại app hoặc cấp credential mới theo quy trình |
| `missing_scope` | Token không có OAuth scope cần thiết | Bổ sung scope tối thiểu, cài lại app và nạp token mới |
| `channel_not_found` | Channel ID sai, workspace không khớp hoặc app không truy cập được | Kiểm tra installation, channel ID và membership |
| `not_in_channel` | Bot không phải thành viên channel | Nhờ channel owner thêm bot; dừng retry trước khi quyền được sửa |
| `invalid_arguments` | Tham số không hợp lệ | Sửa request builder hoặc dữ liệu đầu vào |
| `invalid_blocks` | Block Kit payload không hợp lệ | Kiểm tra schema, loại block và giới hạn độ dài |
| `ratelimited` | Method bị giới hạn tần suất | Đọc HTTP 429/`Retry-After`; không gửi lại ngay |
| `internal_error` / `service_unavailable` | Lỗi dịch vụ có thể tạm thời | Retry có giới hạn và theo dõi tỷ lệ lỗi |

Mã lỗi cụ thể phụ thuộc method và có thể thay đổi theo API. Hãy dùng tài liệu của method đang gọi làm nguồn chuẩn, lưu mã lỗi gốc để chẩn đoán và duy trì classifier có thể cập nhật. Không giả định danh sách trên là đầy đủ.

### Ví dụ response `ok: false`

```json
{
  "ok": false,
  "error": "not_in_channel",
  "response_metadata": {
    "messages": [
      "The app is not a member of the conversation."
    ]
  }
}
```

Trong ví dụ này, `response_metadata.messages` cung cấp thông tin bổ sung; mã quyết định phân loại lỗi vẫn là `error: not_in_channel`. Metadata không biến lỗi thành warning và cũng không thay thế việc sửa membership.

## 4. `warning` không đồng nghĩa với `error`

Slack có thể trả warning trong một response mà method vẫn thành công. Cảnh báo thường cho biết request có điều gì cần chú ý, ví dụ header hoặc tham số chưa tối ưu, một trường sắp bị deprecated hoặc hành vi tương thích cũ.

Ví dụ:

```json
{
  "ok": true,
  "warning": "missing_charset",
  "response_metadata": {
    "warnings": [
      "missing_charset"
    ]
  }
}
```

Ở đây `ok: true` cho biết method thành công. `warning` và `response_metadata.warnings` cho biết request có cảnh báo. Không đổi trạng thái gửi thành `FAILED` chỉ vì có warning; cũng không bỏ qua warning mãi mãi.

Một số cảnh báo có thể chỉ là vấn đề định dạng request, ví dụ thiếu hoặc thừa charset. Cảnh báo khác có thể báo method/field đang deprecated hoặc một hành vi sắp thay đổi. Cần ghi nhận warning, phân loại mức độ và tạo công việc sửa request hoặc nâng cấp tích hợp khi cần.

### Không retry chỉ vì có warning

Retry cùng một request không loại bỏ nguyên nhân warning và có thể tạo tác dụng phụ nếu method tạo message hoặc file. Chỉ retry khi có lỗi thực sự có thể phục hồi, chẳng hạn HTTP 429 hoặc lỗi dịch vụ tạm thời. Với response `ok: true` kèm warning, thường nên ghi nhận kết quả thành công và gửi warning vào telemetry/diagnostic log.

## 5. `response_metadata` chứa thông tin gì?

`response_metadata` là object bổ sung trong một số response Slack. Nội dung phụ thuộc method và tình huống; không phải mọi response đều có cùng các field.

Các field thường gặp gồm:

| Field | Mục đích | Cách dùng |
|---|---|---|
| `warnings` | Danh sách mã cảnh báo | Ghi nhận và xử lý như diagnostic; không tự coi là lỗi gửi |
| `messages` | Thông tin chẩn đoán bổ sung | Dùng để hỗ trợ điều tra; không thay thế `ok`/`error` |
| `next_cursor` | Cursor để lấy trang kết quả tiếp theo | Truyền nguyên cursor vào request tiếp theo nếu method hỗ trợ phân trang |

Ví dụ metadata cho một response phân trang:

```json
{
  "ok": true,
  "channels": [
    {"id": "C0123456789", "name": "support"}
  ],
  "response_metadata": {
    "next_cursor": "dGVhbTpDMDYxRkE1UEI="
  }
}
```

`next_cursor` không phải mã lỗi và không phải offset số. Hãy giữ nguyên chuỗi cursor và truyền vào tham số cursor của lần gọi tiếp theo. Cursor có thể rỗng khi không còn trang tiếp theo. Không tự giải mã hoặc tạo cursor bằng cách ghép chuỗi.

### Metadata có thể vắng mặt

Không nên viết code giả định `response_metadata` luôn tồn tại. Nếu method không phân trang hoặc không có cảnh báo, object này có thể là `null` hoặc không xuất hiện trong JSON. Hãy kiểm tra null trước khi truy cập `warnings`, `messages` hoặc `next_cursor`.

### Metadata không phải HTTP headers

`response_metadata` nằm trong JSON body của Slack API. Các header như `Retry-After`, `Content-Type`, `X-Slack-Req-Id` hoặc header proxy nằm ở HTTP response. Hai nguồn dữ liệu này khác nhau:

- Đọc `Retry-After` từ HTTP headers để điều tiết rate limit.
- Đọc `ok`, `error`, `warning` và `response_metadata` từ JSON body để hiểu kết quả API.
- Ghi lại request ID từ header nếu có để hỗ trợ điều tra với log phía Slack/hạ tầng.

Không tìm `Retry-After` trong `response_metadata` và không dùng `next_cursor` như một header HTTP.

## 6. Phân biệt Web API với Incoming Webhooks

Không áp dụng cùng một response parser cho mọi cơ chế gửi Slack.

| Đặc điểm | Slack Web API | Incoming Webhooks |
|---|---|---|
| Request | Gọi method như `chat.postMessage` với token | POST JSON tới webhook URL đã cấu hình |
| Response thành công thường gặp | HTTP 200 và JSON `ok: true` | HTTP 200 và body text `ok` |
| Lỗi nghiệp vụ | Thường có JSON `ok: false`, `error` | Thường có HTTP status và body text như `invalid_payload` |
| Warning/metadata | Có thể có `warning`, `response_metadata` | Không dùng cấu trúc Web API `ok/error/response_metadata` |
| Rate limit | HTTP 429 và `Retry-After` | Kiểm tra HTTP status/headers của webhook response |
| Java SDK model | Response model của method, ví dụ `ChatPostMessageResponse` | `WebhookResponse` với code, message, body |

Với Incoming Webhooks, Java SDK `WebhookResponse` cung cấp status code, reason phrase và body text. Không tìm `isOk()`, `getError()` hoặc `getResponseMetadata()` trên model này như cách đọc Web API response. Hãy kiểm tra code/body theo hợp đồng webhook.

## 7. Đọc response bằng Slack Java SDK

Slack Java SDK tạo response model riêng cho từng method. Ví dụ `chat.postMessage` trả `ChatPostMessageResponse`; các model Web API thường cung cấp `isOk()` và `getError()`, cùng các field method-specific.

Ví dụ xử lý kết quả:

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("Bản phát hành đã hoàn tất."));

if (!response.isOk()) {
    String error = response.getError();
    // Chuyển error qua classifier: transient, permanent hoặc configuration.
    throw new SlackDeliveryException(error);
}

// API đã chấp nhận thao tác. Warning nếu có cần được ghi nhận riêng.
String warning = response.getWarning();
if (warning != null && !warning.isBlank()) {
    log.warn("Slack API returned warning: {}", warning);
}

var metadata = response.getResponseMetadata();
if (metadata != null) {
    var warnings = metadata.getWarnings();
    var messages = metadata.getMessages();
    var nextCursor = metadata.getNextCursor();
    // Xử lý theo method: diagnostics, pagination hoặc telemetry.
}
```

Đây là mẫu minh họa theo các accessor thường có trong response model Slack Java SDK hiện hành. Tên class, kiểu metadata và getter có thể thay đổi theo phiên bản dependency hoặc method. Hãy kiểm tra Javadoc của phiên bản đã pin; không giả định mọi response model đều có `getNextCursor()` hoặc mọi method đều trả cursor.

Với Java 8, thay `var` bằng kiểu cụ thể được khai báo trong SDK. Không log toàn bộ response object nếu nó chứa nội dung người dùng hoặc dữ liệu nhạy cảm.

### Khi SDK không expose HTTP headers

Response model cấp method thường tập trung vào JSON body. Để xử lý 429, cần lấy HTTP status và `Retry-After` từ tầng HTTP transport nếu SDK abstraction không expose các header này. Có thể cấu hình HTTP client/interceptor hoặc wrapper theo extension point của phiên bản SDK. Không suy ra `Retry-After` từ `response_metadata`.

Nếu lời gọi ném `SlackApiException` hoặc `IOException`, phân biệt lỗi API/response với lỗi transport. Thu thập status, body và headers nếu có; nếu timeout xảy ra sau khi request đã gửi, kết quả có thể là `UNKNOWN` chứ không phải thất bại chắc chắn.

## 8. Xử lý warnings có trách nhiệm

Warning không nên bị bỏ qua hoàn toàn. Ứng dụng cần thu thập warning để phát hiện request format lỗi thời hoặc hành vi có thể thay đổi trong tương lai.

Một quy trình phù hợp:

1. Đọc top-level `warning` nếu có.
2. Đọc `response_metadata.warnings` nếu metadata tồn tại.
3. Chuẩn hóa warning thành danh sách mã để dễ đếm và theo dõi.
4. Ghi warning ở mức log phù hợp, không ghi token hoặc payload nhạy cảm.
5. Nhóm warning theo Slack method và phiên bản ứng dụng.
6. Tạo công việc sửa khi warning liên quan đến deprecated behavior, header sai hoặc tham số cũ.
7. Không retry request chỉ vì warning nếu `ok: true`.

Ví dụ helper minh họa:

```java
static List<String> collectWarnings(SlackApiResponse response) {
    List<String> result = new ArrayList<>();

    if (response.getWarning() != null && !response.getWarning().isBlank()) {
        result.add(response.getWarning());
    }

    ResponseMetadata metadata = response.getResponseMetadata();
    if (metadata != null && metadata.getWarnings() != null) {
        result.addAll(metadata.getWarnings());
    }

    return result.stream().distinct().collect(Collectors.toList());
}
```

`SlackApiResponse` và `ResponseMetadata` ở đây biểu diễn kiểu response/metadata của SDK; tên package và khả năng dùng interface chung phụ thuộc phiên bản. Nếu các response model không có chung base type trong dự án, viết adapter riêng cho từng method hoặc tạo interface nội bộ để chuẩn hóa dữ liệu.

Không chuyển warning thành exception chỉ để dùng chung một nhánh xử lý lỗi. Nếu cần cảnh báo nghiêm trọng phải chặn phát hành, hãy viết policy rõ ràng theo warning code và method thay vì coi mọi warning đều fatal.

## 9. Dùng `response_metadata` cho pagination

Một số method trả danh sách lớn theo nhiều trang. Khi đó, `response_metadata.next_cursor` chứa cursor cho trang tiếp theo. Ứng dụng cần tiếp tục gọi method với cursor này cho đến khi cursor rỗng hoặc không còn trang tiếp theo.

Ví dụ logic:

```java
String cursor = null;
do {
    String pageCursor = cursor;
    ConversationsListResponse page = methods.conversationsList(req -> req
        .limit(200)
        .cursor(pageCursor));

    if (!page.isOk()) {
        throw new SlackDeliveryException(page.getError());
    }

    processChannels(page.getChannels());

    ResponseMetadata metadata = page.getResponseMetadata();
    cursor = metadata == null ? null : metadata.getNextCursor();
} while (cursor != null && !cursor.isBlank());
```

Đoạn code minh họa ý tưởng phân trang; trong Java thực tế, lambda builder có thể yêu cầu biến cursor effectively final ở mỗi vòng lặp. Có thể tạo biến `pageCursor` final cho từng lần gọi. Method và response model cần được chọn đúng theo mục đích; `conversations.list` là ví dụ liệt kê conversation, không phải method gửi message.

Không giả định trang cuối luôn có ít item hơn `limit`. Dùng `next_cursor` làm tín hiệu điều hướng. Cursor là opaque token, hãy lưu/truyền nguyên vẹn và không dùng làm khóa nghiệp vụ lâu dài.

## 10. Chuẩn hóa kết quả trong ứng dụng Spring

Để các service không phải hiểu mọi chi tiết của Slack response, có thể tạo một result object nội bộ:

```java
public record SlackCallResult<T>(
        boolean accepted,
        T data,
        String errorCode,
        List<String> warnings,
        List<String> diagnosticMessages,
        String requestId) {
}
```

Lớp adapter gọi Slack API sẽ:

1. Thu thập HTTP status và response headers ở transport layer.
2. Parse JSON body thành response model.
3. Kiểm tra `ok` trước khi đánh dấu accepted.
4. Thu thập `error`, top-level `warning` và `response_metadata` nếu có.
5. Lấy `next_cursor` vào một field pagination riêng khi method hỗ trợ.
6. Chuẩn hóa exception transport thành kết quả hoặc exception nội bộ có loại rõ ràng.
7. Redact token, webhook URL và nội dung nhạy cảm trước khi ghi log.

Không nhất thiết phải đưa toàn bộ `response_metadata` vào mọi result object. Chỉ giữ field ứng dụng cần dùng; metadata không biết trước hoặc thay đổi theo method có thể được giữ trong lớp adapter cho chẩn đoán.

### Phân loại kết quả

| Điều kiện | Trạng thái nội bộ gợi ý | Hành động |
|---|---|---|
| HTTP 2xx, `ok: true` | `ACCEPTED` | Lưu kết quả và xử lý warning riêng |
| HTTP 2xx, `ok: false`, lỗi payload | `FAILED_PERMANENT` | Sửa request/template |
| HTTP 2xx, `ok: false`, lỗi scope/auth/channel | `CONFIG_BLOCKED` | Sửa token, scope, installation hoặc membership |
| HTTP 429 | `RETRY_SCHEDULED` | Tôn trọng `Retry-After` |
| HTTP 5xx | `RETRY_SCHEDULED` | Backoff, jitter và retry budget |
| Timeout sau khi gửi | `UNKNOWN` | Đối soát hoặc retry có kiểm soát |
| `ok: true` kèm warning | `ACCEPTED_WITH_WARNING` hoặc `ACCEPTED` + diagnostics | Không retry; tạo công việc sửa nếu cần |

Trạng thái `ACCEPTED_WITH_WARNING` là quy ước nội bộ, không phải field Slack trả về. Điều quan trọng là không làm mất thông tin warning trong lúc giữ kết quả thành công.

## 11. Bảo vệ log và dữ liệu chẩn đoán

Response body và metadata có thể chứa tên channel, user ID, nội dung message, cursor hoặc thông tin về quyền. Không log toàn bộ JSON response ở production nếu không có nhu cầu và chính sách lưu trữ phù hợp.

Nên log có cấu trúc với các trường tối thiểu:

- Slack method và delivery mode.
- HTTP status và mã `error` nếu có.
- Danh sách warning đã chuẩn hóa.
- Request ID từ HTTP header nếu có.
- Workspace/channel alias nội bộ, không nhất thiết là toàn bộ dữ liệu nhận diện.
- Notification ID/correlation ID và attempt number.
- Kết quả `accepted`, `failed`, `retry_scheduled` hoặc `unknown`.

Không ghi:

- Bot token, App-level Token, Signing Secret hoặc Incoming Webhook URL.
- Header `Authorization`.
- Payload đầy đủ chứa dữ liệu cá nhân, thông tin khách hàng hoặc nội dung bảo mật.
- Upload URL tạm thời hoặc file bytes.
- Cursor nếu chính sách coi đó là dữ liệu vận hành nhạy cảm.

Nếu cần lưu raw response để điều tra, giới hạn quyền truy cập, thời gian lưu và trường được giữ. Redact dữ liệu trước khi gửi sang log aggregation hoặc ticket.

## 12. Kiểm thử response và metadata

Kiểm thử cần xác nhận ứng dụng không nhầm HTTP success với API success và không làm mất warning/metadata:

- HTTP 200 + `ok: true` được đánh dấu accepted.
- HTTP 200 + `ok: false` + `missing_scope` được phân loại là lỗi quyền, không accepted.
- HTTP 200 + `ok: false` + `invalid_blocks` được phân loại là lỗi payload.
- HTTP 429 đọc `Retry-After` từ HTTP header, không tìm trong JSON metadata.
- HTTP 5xx được retry có giới hạn.
- `ok: true` + top-level `warning` vẫn là thành công và warning được ghi nhận.
- `response_metadata.warnings` được thu thập mà không tạo retry.
- `response_metadata.messages` được giữ như diagnostics, không thay thế `error`.
- `response_metadata.next_cursor` được truyền nguyên vẹn sang trang kế tiếp.
- Response không có `response_metadata` không gây `NullPointerException`.
- Response không phải JSON hoặc body lỗi parse không bị đánh dấu accepted.
- Incoming Webhook response được đọc bằng status/body text, không dùng Web API parser.
- Log không chứa token, webhook URL hoặc nội dung nhạy cảm.

Ví dụ unit test cho warning không làm thất bại request:

```java
@Test
void warningDoesNotTurnSuccessfulApiCallIntoFailure() {
    ChatPostMessageResponse response = new ChatPostMessageResponse();
    response.setOk(true);
    response.setWarning("missing_charset");

    assertTrue(response.isOk());
    assertEquals("missing_charset", response.getWarning());
}
```

Tên setter và khả năng tạo response model trực tiếp tùy phiên bản SDK; có thể dùng JSON fixture deserialize thành model trong test nếu model được generate và không có constructor thuận tiện.

## 13. Quy trình đọc một response khi production báo lỗi

1. Xác định cơ chế gửi: Slack Web API hay Incoming Webhook.
2. Ghi nhận HTTP status và request ID từ header nếu có.
3. Nếu Web API, parse JSON và kiểm tra `ok` trước khi đọc `error`.
4. Nếu `ok: false`, phân loại error theo payload, auth/scope, channel/membership, rate limit hoặc lỗi dịch vụ.
5. Nếu `ok: true`, kiểm tra `warning` và `response_metadata.warnings` để tìm vấn đề cần sửa.
6. Đọc `response_metadata.messages` như thông tin chẩn đoán bổ sung.
7. Nếu method phân trang, đọc `next_cursor` và tiếp tục theo đúng hợp đồng.
8. Nếu HTTP 429, đọc `Retry-After` từ header và lên lịch gửi lại.
9. Nếu timeout hoặc body không đọc được, đánh dấu kết quả chưa xác định khi không thể chứng minh request chưa được xử lý.
10. Lưu kết quả và diagnostics đã redact, sau đó chuyển lỗi đến owner phù hợp.

## 14. Nguyên tắc cần ghi nhớ

HTTP status cho biết kết quả ở tầng HTTP; `ok` và `error` cho biết kết quả method của Slack; `warning` và `response_metadata` bổ sung thông tin chẩn đoán hoặc phân trang. HTTP 200 không đủ để kết luận Slack API thành công. Với Web API, cần kiểm tra `ok: true`; với warning, ghi nhận nhưng không retry nếu method đã thành công; với metadata, kiểm tra null và chỉ dùng field mà method hỗ trợ.

`Retry-After` là HTTP header, không phải `response_metadata`. Incoming Webhooks dùng response HTTP/body text và `WebhookResponse`, không có cùng cấu trúc JSON `ok/error/warnings` của Web API. Trong Java/Spring, hãy chuẩn hóa response ở một adapter, phân loại lỗi trước khi retry, giữ diagnostics cần thiết và redact bí mật. Cách đọc theo từng lớp giúp hệ thống báo đúng trạng thái gửi, sửa đúng nguyên nhân và tránh tạo thông báo trùng hoặc nhiễu channel.
