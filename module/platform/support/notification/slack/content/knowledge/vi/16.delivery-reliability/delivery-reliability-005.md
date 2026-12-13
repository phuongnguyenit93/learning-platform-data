# Phân loại lỗi tạm thời, lỗi vĩnh viễn và lỗi cần sửa cấu hình

Không phải mọi lần gửi Slack thất bại đều nên retry. Một lỗi mạng có thể tự hết sau vài giây; lỗi token sai hoặc thiếu quyền sẽ tiếp tục xảy ra cho đến khi cấu hình được sửa; payload không hợp lệ cần được sửa dữ liệu trước khi gửi lại. Nếu ứng dụng Java/Spring retry tất cả lỗi theo cùng một cách, nó có thể làm tăng tải, tạo thông báo trùng, che khuất lỗi cấu hình và làm channel bị nhiễu.

Thiết kế gửi tin cậy cần phân loại lỗi theo nguyên nhân và khả năng phục hồi: **lỗi tạm thời có thể retry**, **lỗi vĩnh viễn đối với request hiện tại**, và **lỗi cần sửa cấu hình hoặc quyền trước khi tiếp tục**. Cần xem đồng thời tầng vận chuyển, HTTP status, nội dung response của Slack và trạng thái nghiệp vụ. HTTP 200 không phải lúc nào cũng có nghĩa Web API thành công; ngược lại, timeout không chứng minh Slack chưa nhận message.

## 1. Ba nhóm lỗi và cách phản ứng

| Nhóm | Đặc điểm | Hành động phù hợp | Ví dụ |
|---|---|---|---|
| Tạm thời (transient) | Có khả năng tự phục hồi sau một khoảng chờ hoặc khi dịch vụ ổn định | Retry có giới hạn, backoff và jitter; tôn trọng `Retry-After` | HTTP 429, một số lỗi 5xx, kết nối reset, DNS tạm thời, timeout có thể đối soát |
| Vĩnh viễn đối với request (permanent/request error) | Gửi lại cùng dữ liệu không làm lỗi biến mất | Không retry nguyên trạng; đánh dấu thất bại và sửa payload hoặc dữ liệu nghiệp vụ | `invalid_payload`, `invalid_blocks`, `no_text`, `invalid_arguments`, file vượt giới hạn |
| Cần sửa cấu hình/quyền (configuration or authorization) | Ứng dụng hoặc installation chưa được cấu hình đúng, token không hợp lệ hoặc đích không được phép | Dừng retry, cảnh báo owner/admin, sửa secret/scope/membership/channel rồi gửi lại có kiểm soát | `invalid_auth`, `token_revoked`, `missing_scope`, `not_in_channel`, `channel_not_found`, webhook bị thu hồi |

Ba nhóm này mô tả hành động vận hành, không chỉ là một danh sách HTTP code. Một lỗi `channel_not_found` có thể được khắc phục bằng cách sửa channel ID hoặc installation; nó không phải lỗi mạng tạm thời. Một lỗi HTTP 500 thường có thể retry, nhưng nếu cùng request liên tục tạo lỗi do payload hoặc giới hạn dịch vụ thì cần dừng và điều tra. Một request timeout sau khi gửi body có thể ở trạng thái chưa xác định, không nên tự động xem là thất bại chắc chắn.

## 2. Đọc đúng kết quả từ Slack

### Slack Web API: kiểm tra cả HTTP và `ok`

Các method như `chat.postMessage`, `chat.update` và `files.completeUploadExternal` trả response theo hợp đồng Web API. Nhiều lỗi nghiệp vụ được thể hiện trong JSON với `ok: false` và trường `error`, kể cả khi HTTP status là 200. Vì vậy, không chỉ kiểm tra việc lời gọi HTTP không ném exception.

Ví dụ response lỗi ở mức API:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

Trong Slack Java SDK, kiểm tra response object bằng `isOk()` và đọc mã lỗi bằng `getError()`:

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text(message));

if (!response.isOk()) {
    String slackError = response.getError();
    // Phân loại slackError trước khi quyết định retry.
}
```

Các method và model response khác nhau có thể cung cấp thêm metadata riêng. Khi cần đọc HTTP headers như `Retry-After`, hãy dùng khả năng response metadata của phiên bản SDK đang dùng hoặc lớp HTTP transport/interceptor được cấu hình để giữ header. Không giả định mọi response model đều expose cùng một getter.

### Incoming Webhooks: kiểm tra HTTP status và body dạng text

Incoming Webhook thường trả HTTP status cùng body văn bản thuần, ví dụ `200 OK` với body `ok`. Body lỗi có thể là các mã như `invalid_payload`, `no_text`, `no_service`, `no_team` hoặc `action_prohibited`. Đừng parse body webhook như JSON `{"ok":false}` nếu tài liệu của cơ chế đó không quy định như vậy.

Với Slack Java SDK, `WebhookResponse` cung cấp status code, reason phrase và body. Có thể kiểm tra:

```java
WebhookResponse response = slack.send(webhookUrl, payload);

boolean accepted = response.getCode() == 200
    && "ok".equalsIgnoreCase(response.getBody());

if (!accepted) {
    // Phân loại theo HTTP status và body; không log webhookUrl.
}
```

Lỗi kết nối như `IOException` có thể xảy ra trước khi Slack nhận request hoặc sau khi Slack đã xử lý nhưng client chưa nhận được response. Với trường hợp sau, trạng thái gửi là chưa xác định; retry mù quáng có thể tạo message trùng.

## 3. Lỗi tạm thời: retry khi có cơ sở

Lỗi tạm thời là lỗi có thể biến mất nếu chờ, giảm tốc độ hoặc thử lại sau khi dịch vụ phục hồi. Tuy nhiên, retry phải có giới hạn và dựa trên nguyên nhân.

### HTTP 429 và rate limit

Slack có thể trả HTTP `429 Too Many Requests` khi ứng dụng vượt giới hạn. Response có thể kèm header `Retry-After` cho biết cần chờ bao nhiêu giây trước khi gửi lại. Hãy tuân thủ giá trị này; không retry ngay, không bỏ qua header và không dùng một khoảng chờ cố định ngắn hơn.

Ví dụ quy tắc:

1. Đọc `Retry-After` từ response headers.
2. Chuyển số giây thành thời điểm retry tiếp theo.
3. Đưa job vào scheduler/queue để gửi lại sau thời điểm đó.
4. Trong lúc chờ, giảm tốc độ gửi cho cùng method/workspace và tránh để worker tiếp tục bắn request mới vào cùng giới hạn.
5. Nếu không có header, dùng backoff có giới hạn theo chính sách của ứng dụng và tài liệu method.

Slack áp dụng giới hạn theo method, workspace và các điều kiện khác. Không hard-code một con số request/giây dùng chung cho mọi API method. Tách rate limiter theo loại method và installation, đồng thời theo dõi số lần bị 429 để điều chỉnh throughput.

### HTTP 5xx và lỗi dịch vụ

Các status như 500, 502, 503 hoặc 504 có thể cho thấy Slack, proxy hoặc hạ tầng trung gian đang gặp sự cố. Có thể retry nếu request phù hợp, nhưng cần giới hạn số lần thử và thời gian tổng thể. Nếu lỗi kéo dài, mở circuit breaker hoặc tạm dừng queue thay vì tiếp tục tạo áp lực lên dịch vụ.

### Lỗi mạng và timeout

`UnknownHostException`, `ConnectException`, connection reset hoặc lỗi DNS có thể là lỗi hạ tầng. Nếu chắc chắn request chưa được gửi, retry có kiểm soát thường hợp lý. Nếu timeout xảy ra sau khi body đã được gửi, ứng dụng không biết Slack đã tạo message hay chưa. Ghi trạng thái `UNKNOWN`, sau đó đối soát hoặc áp dụng chính sách retry có nhận thức về khả năng trùng.

### Backoff và jitter

Khi không có `Retry-After`, dùng exponential backoff có giới hạn. Một cách tính thường gặp:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Trong đó `n` là số lần retry đã thực hiện. Jitter ngẫu nhiên giúp nhiều worker không cùng thức dậy và gửi lại vào một thời điểm. Giới hạn cả số lần thử lẫn tổng thời gian retry; hết giới hạn thì chuyển job sang trạng thái thất bại cần xử lý hoặc dead-letter queue.

Không để thread HTTP của controller ngủ nhiều giây để chờ retry. Với ứng dụng Spring, đưa lần gửi tiếp theo vào scheduler, message queue hoặc worker có khả năng trì hoãn job.

## 4. Lỗi vĩnh viễn của request: sửa nội dung trước khi gửi lại

Nhóm này thường do payload hoặc dữ liệu đầu vào không hợp lệ. Gửi lại cùng request không làm nó hợp lệ hơn.

| Mã lỗi hoặc dấu hiệu | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| `invalid_payload` | JSON hoặc payload Incoming Webhook sai định dạng | Sửa serializer/schema và kiểm thử payload |
| `no_text` | Payload thiếu nội dung phù hợp khi không có blocks hợp lệ | Bổ sung `text` hoặc cấu trúc blocks được hỗ trợ |
| `invalid_blocks`, `msg_blocks_too_long` | Block Kit sai schema hoặc vượt giới hạn | Validate block type, field và độ dài |
| `invalid_arguments` | Tham số method không đúng định dạng | Sửa request builder và dữ liệu đầu vào |
| `too_many_attachments` | Vượt giới hạn attachment | Giảm số lượng hoặc chuyển sang Block Kit phù hợp |
| `file_upload_size_restricted` | File vượt giới hạn upload của workspace | Giảm file hoặc dùng nơi lưu trữ khác được phê duyệt |
| `file_type_not_allowed` | Loại file không được workspace cho phép | Chọn định dạng được phép; không đổi đuôi file để né kiểm soát |
| `message_too_long` hoặc lỗi độ dài tương đương | Nội dung vượt giới hạn method/block | Rút gọn và dẫn liên kết tới hệ thống nguồn |

Hãy ghi nhận request ID/correlation ID, loại payload, method và mã lỗi đã chuẩn hóa. Không lưu toàn bộ dữ liệu nhạy cảm chỉ để điều tra. Nếu payload được tạo từ template, có thể đánh dấu template version để tìm đúng phiên bản cần sửa.

Một job bị lỗi payload nên chuyển sang `FAILED_PERMANENT` hoặc dead-letter queue có lý do cụ thể. Sau khi code/template được sửa, chỉ phát lại các job phù hợp; không tự động replay toàn bộ dead-letter queue mà chưa kiểm tra nội dung.

## 5. Lỗi cần sửa cấu hình, token hoặc quyền

Đây là nhóm thường gây lãng phí nhất nếu retry liên tục. Cần dừng gửi tới đích hoặc credential bị lỗi và yêu cầu người có trách nhiệm sửa cấu hình.

| Mã lỗi hoặc dấu hiệu | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `invalid_auth`, `not_authed` | Token thiếu, sai, không được gửi đúng hoặc không hợp lệ | Kiểm tra secret source, token type và cấu hình authorization |
| `token_revoked`, `account_inactive` | Token đã bị thu hồi hoặc tài khoản/installation không còn hoạt động | Cài đặt lại app, cấp credential mới hoặc xác minh trạng thái workspace |
| `missing_scope` | Token không có scope cần thiết | Bổ sung đúng scope tối thiểu, cài lại app theo quy trình và dùng token mới |
| `channel_not_found` | Channel ID sai, workspace không khớp hoặc app không thể truy cập channel | Kiểm tra Team/Workspace ID, channel ID và installation |
| `not_in_channel` | Bot chưa là thành viên channel | Nhờ channel owner/admin thêm bot; không retry trước khi membership được khôi phục |
| `is_archived` | Channel đã được archive | Chuyển sang đích đang hoạt động sau khi owner phê duyệt |
| `restricted_action`, `posting_to_channel_denied`, `action_prohibited` | Chính sách workspace/channel chặn thao tác | Nhờ admin/owner kiểm tra app approval và quyền đăng |
| `no_service`, `no_team`, `no_active_hooks` | Incoming Webhook URL sai, đã thu hồi hoặc installation không còn hiệu lực | Cấp lại webhook URL đúng workspace/channel và cập nhật secret |
| HTTP 401/403 | Xác thực hoặc quyền bị từ chối ở tầng HTTP/proxy/API | Kiểm tra token, scope, policy và gateway; không retry nguyên trạng |

Không phải mọi lỗi 403 đều do Slack OAuth scope; proxy, WAF hoặc chính sách workspace cũng có thể từ chối request. Ghi nhận tầng phát sinh lỗi để chuyển đúng đội phụ trách.

### Khi cấu hình được sửa

Sau khi token, scope, channel, membership hoặc webhook URL đã được sửa, không nhất thiết phải replay toàn bộ job đang chờ. Chỉ mở lại các job còn hiệu lực, chưa hết hạn nghiệp vụ và không được gửi trước đó. Ghi lại người hoặc quy trình đã xác nhận thay đổi, thời điểm và môi trường được phép tiếp tục gửi.

## 6. Ma trận phân loại thực tế

| Lớp lỗi | Ví dụ | Phân loại mặc định | Có retry tự động? |
|---|---|---|---|
| DNS/connect trước khi gửi request | DNS tạm lỗi, connection refused | Tạm thời nếu hạ tầng có thể phục hồi | Có, giới hạn và backoff |
| Read timeout sau khi gửi body | Client không nhận response | Kết quả chưa xác định | Chỉ sau khi cân nhắc duplicate/đối soát |
| HTTP 429 | Rate limit | Tạm thời | Có, sau `Retry-After` |
| HTTP 5xx | Service/proxy lỗi tạm thời | Tạm thời, cần theo dõi | Có, giới hạn và circuit breaker |
| Web API HTTP 200, `ok:false`, `ratelimited` | Rate limit được biểu diễn trong response | Tạm thời | Theo `Retry-After` nếu có; không gửi ngay |
| Web API HTTP 200, `ok:false`, `invalid_blocks` | Payload sai | Vĩnh viễn đối với payload hiện tại | Không |
| Web API HTTP 200, `ok:false`, `missing_scope` | Token thiếu quyền | Cần sửa cấu hình/quyền | Không, cho đến khi cấp quyền đúng |
| Web API HTTP 200, `ok:false`, `not_in_channel` | Bot không phải thành viên channel | Cần sửa membership/đích | Không, cho đến khi membership được sửa |
| Webhook HTTP 200, body `ok` | Slack chấp nhận webhook request | Accepted | Không cần |
| Webhook HTTP 400, `invalid_payload` | JSON/payload sai | Vĩnh viễn đối với payload hiện tại | Không |
| Webhook HTTP 403, `action_prohibited` | Chính sách chặn | Cần sửa quyền/chính sách | Không |
| Webhook HTTP 404, `no_service` | Webhook URL không hợp lệ/đã thu hồi | Cần sửa secret/cấu hình | Không |

Đây là phân loại mặc định. Hãy dùng response thực tế và tài liệu method đang gọi làm căn cứ; không suy đoán nguyên nhân chỉ từ status code. Ví dụ, HTTP 404 ở một proxy có thể là route sai, còn body `no_service` từ Incoming Webhook gợi ý webhook/service không còn hợp lệ.

## 7. Thiết kế trạng thái gửi trong ứng dụng Spring

Một sender tin cậy nên lưu trạng thái theo từng notification thay vì chỉ ghi một dòng log. Có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã tạo job, chưa gửi |
| `SENDING` | Worker đang thực hiện request |
| `ACCEPTED` | Slack xác nhận chấp nhận request theo response của cơ chế gửi |
| `RETRY_SCHEDULED` | Lỗi tạm thời; đã lên lịch lần thử tiếp theo |
| `FAILED_PERMANENT` | Payload hoặc dữ liệu request không thể gửi lại nguyên trạng |
| `CONFIG_BLOCKED` | Token, scope, installation, membership hoặc đích cần được sửa |
| `UNKNOWN` | Không xác định Slack đã nhận request hay chưa |
| `DEAD_LETTER` | Hết retry budget hoặc cần người vận hành xử lý |

Ví dụ luồng:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SENDING
    SENDING --> ACCEPTED: response thành công
    SENDING --> RETRY_SCHEDULED: transient / 429
    SENDING --> FAILED_PERMANENT: payload không hợp lệ
    SENDING --> CONFIG_BLOCKED: token / scope / channel
    SENDING --> UNKNOWN: timeout không rõ kết quả
    RETRY_SCHEDULED --> SENDING: đến hạn và còn retry budget
    RETRY_SCHEDULED --> DEAD_LETTER: hết retry budget
    UNKNOWN --> ACCEPTED: đối soát xác nhận đã gửi
    UNKNOWN --> RETRY_SCHEDULED: quyết định retry có kiểm soát
    FAILED_PERMANENT --> [*]
    CONFIG_BLOCKED --> PENDING: cấu hình đã sửa và được mở lại
    ACCEPTED --> [*]
    DEAD_LETTER --> [*]
```

Lưu tối thiểu: notification ID, event/correlation ID, Slack method hoặc delivery mode, workspace, channel đích logic, attempt count, thời điểm thử gần nhất, thời điểm retry tiếp theo, phân loại lỗi, mã lỗi Slack và trạng thái. Không lưu bot token, webhook URL hoặc Signing Secret trong bản ghi job.

### Ví dụ classifier trong Java

Có thể tách quyết định retry khỏi code gọi Slack:

```java
enum FailureKind {
    TRANSIENT,
    PERMANENT_REQUEST,
    CONFIGURATION,
    UNKNOWN
}

static FailureKind classifySlackApiError(String error) {
    if (error == null || error.isBlank()) {
        return FailureKind.UNKNOWN;
    }

    return switch (error) {
        case "ratelimited", "internal_error", "fatal_error",
             "service_unavailable" -> FailureKind.TRANSIENT;

        case "invalid_payload", "invalid_blocks", "invalid_arguments",
             "no_text", "msg_blocks_too_long" -> FailureKind.PERMANENT_REQUEST;

        case "invalid_auth", "not_authed", "token_revoked", "missing_scope",
             "channel_not_found", "not_in_channel", "is_archived",
             "restricted_action", "posting_to_channel_denied" ->
            FailureKind.CONFIGURATION;

        default -> FailureKind.UNKNOWN;
    };
}
```

Danh sách mã lỗi chỉ là các trường hợp thường gặp; cần cập nhật theo method và response mới của Slack. `UNKNOWN` không đồng nghĩa được retry vô hạn. Hãy ghi nhận và chuyển sang nhánh đối soát hoặc xử lý vận hành.

### Ví dụ kiểm tra response Web API

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text(message));

if (response.isOk()) {
    deliveryRepository.markAccepted(notificationId);
} else {
    FailureKind kind = classifySlackApiError(response.getError());
    switch (kind) {
        case TRANSIENT -> retryScheduler.schedule(notificationId);
        case PERMANENT_REQUEST ->
            deliveryRepository.markPermanentFailure(notificationId, response.getError());
        case CONFIGURATION ->
            deliveryRepository.markConfigBlocked(notificationId, response.getError());
        case UNKNOWN ->
            deliveryRepository.markForReview(notificationId, response.getError());
    }
}
```

Đây là mẫu phân tách trách nhiệm, không phải implementation đầy đủ của retry scheduler. Trong production, `retryScheduler` phải biết thời gian chờ, retry budget, `Retry-After`, concurrency và trạng thái job. Không gọi lại API ngay bên trong nhánh `TRANSIENT` mà không có delay.

## 8. Retry an toàn và nguy cơ gửi trùng

Slack Web API và Incoming Webhooks không cung cấp một idempotency key chung cho mọi thao tác gửi message. Vì vậy, retry một request gửi message có thể tạo message thứ hai nếu lần đầu Slack đã nhận nhưng response bị mất.

### Phân biệt lỗi trước và sau khi gửi

- Nếu DNS hoặc kết nối thất bại trước khi request được gửi, khả năng Slack đã tạo message thấp; retry có giới hạn thường hợp lý.
- Nếu client timeout khi đang chờ response sau khi gửi body, kết quả là `UNKNOWN`. Không khẳng định request thất bại.
- Nếu Slack trả `ok: true` hoặc webhook `200/ok`, đánh dấu `ACCEPTED` và không gửi lại chỉ vì một bước ghi log nội bộ thất bại.
- Nếu Slack trả lỗi rõ ràng như `invalid_blocks` hoặc `missing_scope`, không retry nguyên trạng.

### Dùng outbox và deduplication ở phía ứng dụng

Với sự kiện nghiệp vụ quan trọng, ghi notification vào outbox trong cùng transaction với thay đổi nghiệp vụ. Worker đọc outbox, claim job bằng cơ chế khóa/lease, gửi Slack và cập nhật trạng thái. Unique key theo event ID và notification type giúp ngăn hai worker tạo cùng một job nhiều lần.

Deduplication trong database chỉ bảo vệ việc tạo và xử lý job ở phía ứng dụng; nó không thể đảm bảo Slack chỉ tạo một message khi kết quả request trước không rõ. Hãy thêm mã tham chiếu ngắn trong nội dung để hỗ trợ người vận hành đối soát, nhưng không coi mã đó là tính năng chống trùng do Slack thực hiện.

Với các thao tác cập nhật trạng thái bằng `chat.update`, retry cùng một nội dung cho cùng message thường dễ kiểm soát hơn việc tạo message mới. Dù vậy, vẫn phải kiểm tra quyền, timestamp và kết quả method; không áp dụng giả định idempotent cho mọi Slack method.

## 9. Circuit breaker, queue và giới hạn retry

Khi Slack hoặc mạng gặp sự cố kéo dài, retry từng job liên tục có thể tạo hàng đợi lớn và làm tăng áp lực. Một số cơ chế hữu ích:

- **Retry budget:** giới hạn số lần thử và tổng thời gian giữ job. Chọn giá trị theo mức độ quan trọng và thời hạn hữu ích của notification.
- **Circuit breaker:** tạm dừng request mới khi tỷ lệ lỗi tạm thời vượt ngưỡng; cho phép kiểm tra lại sau thời gian chờ.
- **Bulkhead:** giới hạn số worker gọi Slack đồng thời để một loại thông báo không chiếm hết tài nguyên.
- **Queue có lịch:** hỗ trợ `next_attempt_at`, trì hoãn job theo `Retry-After` và phân phối lại sau khi worker dừng bất thường.
- **Dead-letter queue:** giữ job hết retry budget hoặc lỗi cần con người sửa, kèm lý do và correlation ID.
- **Rate limiter:** điều tiết theo method/workspace và ưu tiên thông báo có mức độ cao hơn nếu chính sách cho phép.

Không giữ một thread servlet hoặc request người dùng mở trong lúc chờ Slack phục hồi. Gửi notification nên chạy trong worker nền, có timeout riêng và metric quan sát được.

## 10. Không retry các lỗi theo cách làm tăng nhiễu

Một số hành vi retry gây hại:

- Retry ngay khi nhận 429 làm tăng thời gian bị giới hạn và có thể khiến các worker đồng loạt thất bại.
- Retry `missing_scope` không thể tự thêm OAuth scope.
- Retry `not_in_channel` không thể tự thêm bot vào private channel.
- Retry `invalid_payload` không thể sửa JSON hoặc Block Kit.
- Retry webhook URL đã bị thu hồi không thể tạo lại URL.
- Retry timeout không phân biệt có thể tạo nhiều message giống nhau trong channel.
- Replay toàn bộ dead-letter queue sau khi sửa một lỗi có thể phát lại notification đã hết hạn hoặc không còn phù hợp.

Với cảnh báo đã được khôi phục, job cũ có thể không còn giá trị. Ví dụ cảnh báo “dịch vụ đang down” được gửi sau khi dịch vụ đã hồi phục sẽ gây hiểu nhầm. Cần có thời hạn hiệu lực (TTL), kiểm tra trạng thái hiện tại trước khi replay và có thể thay bằng một thông báo tóm tắt đã khôi phục.

## 11. Quan sát và vận hành

Theo dõi chất lượng gửi theo loại method và đích logic, không dùng secret làm nhãn metric. Một số chỉ số nên có:

- Số notification accepted, retry scheduled, config blocked, permanent failure và unknown.
- Tỷ lệ HTTP 429, 5xx, lỗi `ok:false` và `IOException`.
- Số lần retry trung bình, retry budget đã tiêu thụ và tuổi job lâu nhất trong queue.
- Thời gian từ event phát sinh đến khi Slack chấp nhận request.
- Số job dead-letter và số job hết TTL trước khi gửi.
- Lỗi theo Slack method, workspace/environment và mã đích channel đã chuẩn hóa.

Log nên chứa notification ID, correlation ID, method, môi trường, channel alias, attempt number, HTTP status, Slack error code và trạng thái quyết định. Không log token, webhook URL, Signing Secret, upload URL, nội dung file hoặc toàn bộ payload nếu có dữ liệu nhạy cảm.

Tạo cảnh báo vận hành cho tình trạng cấu hình bị chặn kéo dài, dead-letter tăng, queue age vượt ngưỡng hoặc tỷ lệ 429/5xx bất thường. Tránh gửi cảnh báo về chính channel đang bị quá tải nếu có kênh vận hành dự phòng.

## 12. Ví dụ chính sách retry tham khảo

| Điều kiện | Hành động | Trạng thái |
|---|---|---|
| Web API `ok:true` | Không retry; ghi nhận accepted | `ACCEPTED` |
| Webhook HTTP 200/body `ok` | Không retry; ghi nhận accepted | `ACCEPTED` |
| HTTP 429 có `Retry-After` | Đặt lịch đúng thời gian Slack yêu cầu, thêm jitter nhỏ sau thời điểm tối thiểu nếu phù hợp | `RETRY_SCHEDULED` |
| HTTP 5xx | Exponential backoff + jitter, tối đa N lần theo policy | `RETRY_SCHEDULED` hoặc `DEAD_LETTER` |
| DNS/connect lỗi trước khi gửi | Retry giới hạn, kiểm tra sức khỏe hạ tầng | `RETRY_SCHEDULED` |
| Timeout sau khi gửi body | Đối soát hoặc retry có kiểm soát theo mức chấp nhận duplicate | `UNKNOWN` |
| `invalid_payload` / `invalid_blocks` | Không retry; sửa template/payload | `FAILED_PERMANENT` |
| `missing_scope` / `invalid_auth` | Dừng gửi, sửa credential/scope và xác nhận installation | `CONFIG_BLOCKED` |
| `not_in_channel` / `channel_not_found` | Dừng gửi đến đích đó, sửa membership/channel mapping | `CONFIG_BLOCKED` |
| Hết retry budget hoặc hết TTL | Chuyển dead-letter; yêu cầu xử lý thủ công hoặc bỏ theo policy | `DEAD_LETTER` |

`N`, `delay_base`, `delay_max` và TTL phải được cấu hình theo nghiệp vụ. Không có một bộ số áp dụng cho mọi loại notification. Cảnh báo nghiêm trọng có thể cần queue ưu tiên và escalation khác với báo cáo định kỳ.

## 13. Kiểm thử phân loại và retry

Unit test nên bao phủ các nhóm lỗi và xác nhận không retry sai loại:

- Web API `ok:true` được đánh dấu `ACCEPTED`.
- HTTP 200 nhưng `ok:false` với `missing_scope` được đánh dấu `CONFIG_BLOCKED`, không retry.
- `ratelimited`/HTTP 429 đọc `Retry-After` và không gọi lại trước thời điểm cho phép.
- HTTP 500/503 dùng backoff và dừng khi hết retry budget.
- `invalid_blocks` và `invalid_payload` được chuyển `FAILED_PERMANENT`.
- `not_in_channel` không retry cho đến khi membership được sửa.
- Webhook 404/body `no_service` được phân loại là lỗi secret/configuration.
- `IOException` trước khi gửi và timeout sau khi gửi được xử lý theo hai chính sách khác nhau.
- Timeout sau khi Slack có thể đã nhận request không tạo retry vô hạn hoặc đánh dấu accepted giả.
- Job hết TTL không được replay như cảnh báo hiện tại.
- Hai worker cùng claim một notification không tạo hai job gửi độc lập.
- Log và metric không chứa token, webhook URL hoặc nội dung nhạy cảm.

Integration test nên dùng workspace/channel sandbox để xác minh response thực tế cho các loại credential, scope và channel. Có thể mock HTTP transport để mô phỏng 429, 5xx, timeout và response body lỗi. Không cố tình tạo tải lớn hoặc spam channel production để kiểm tra rate limit.

## 14. Quy trình xử lý một lỗi gửi

Khi một notification thất bại, người vận hành hoặc worker nên đi theo trình tự:

1. Xác định delivery mode và method: Incoming Webhook hay Slack Web API.
2. Thu thập HTTP status, Slack error/body, header `Retry-After`, exception type và correlation ID.
3. Xác định request đã được gửi tới Slack hay lỗi xảy ra trước khi gửi; nếu không rõ, đánh dấu `UNKNOWN`.
4. Phân loại transient, permanent request error hoặc configuration/authorization.
5. Với transient, đặt lịch retry có giới hạn và không vượt `Retry-After`.
6. Với permanent request error, sửa payload/template/dữ liệu rồi tạo lần gửi mới có kiểm soát.
7. Với configuration error, dừng đích bị lỗi, sửa token/scope/installation/channel/membership và xác minh bằng smoke test.
8. Trước khi replay, kiểm tra notification còn hiệu lực, chưa được gửi và không tạo thông tin lỗi thời.
9. Ghi kết quả và nguyên nhân để cải thiện policy, dashboard và runbook.

## 15. Nguyên tắc cần ghi nhớ

Retry chỉ dành cho lỗi có khả năng phục hồi. HTTP 429 phải tôn trọng `Retry-After`; lỗi 5xx hoặc mạng tạm thời có thể retry theo backoff, jitter và retry budget. Payload không hợp lệ phải được sửa trước khi gửi lại. Token, scope, installation, webhook URL, channel và membership sai cần được sửa cấu hình hoặc quyền; retry nguyên trạng chỉ tạo thêm lỗi.

Với Slack Web API, kiểm tra cả HTTP status lẫn `ok`/`error`; với Incoming Webhooks, kiểm tra `WebhookResponse` code và body text. Xử lý timeout sau khi gửi như kết quả chưa xác định, vì Slack có thể đã nhận message. Lưu trạng thái gửi, dùng outbox/deduplication ở phía ứng dụng, đặt TTL cho notification và đưa job hết retry budget vào dead-letter queue. Cách phân loại rõ ràng giúp hệ thống Java/Spring phục hồi khi Slack hoặc mạng gặp sự cố mà không gây trùng lặp và nhiễu channel.
