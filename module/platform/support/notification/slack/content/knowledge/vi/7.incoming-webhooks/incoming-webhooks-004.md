# Phân biệt HTTP status với body văn bản ok hoặc mã lỗi

Khi ứng dụng Java/Spring gửi thông báo qua Slack Incoming Webhooks, kết quả trả về có hai phần cần đọc cùng nhau: **HTTP status** và **response body**. HTTP status cho biết kết quả ở tầng HTTP; body cho biết Slack phản hồi gì về yêu cầu webhook. Với một lần gửi thành công, Slack thường trả `HTTP 200 OK` và body văn bản `ok`.

Chỉ kiểm tra HTTP status có thể khiến ứng dụng ghi nhận sai kết quả. Ví dụ, `200 OK` đi kèm body bất thường không phải bằng chứng theo hợp đồng webhook rằng Slack đã chấp nhận thông điệp. Ngược lại, khi Slack trả status lỗi cùng body như `invalid_payload`, body giúp xác định nguyên nhân để sửa cấu hình hoặc payload. Bài viết này hướng dẫn cách đọc, phân loại, ghi log và kiểm thử hai phần phản hồi.

## 1. HTTP status và response body trả lời hai câu hỏi khác nhau

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| HTTP status | Request được xử lý ở tầng HTTP như thế nào? | `200`, `400`, `403`, `404`, `429`, `500` |
| Response body | Slack phản hồi nội dung gì cho request webhook? | `ok`, `invalid_payload`, `action_prohibited` |
| Response headers | Có thông tin điều khiển hoặc chẩn đoán nào đi kèm không? | `Retry-After` khi bị giới hạn tốc độ |

Incoming Webhooks có hợp đồng phản hồi đơn giản: thành công thường là HTTP `200 OK` với body văn bản `ok`. Body này là plain text, không phải JSON của Slack Web API. Vì vậy, không nên parse response webhook như `{"ok": true}` hoặc dùng một DTO response của `chat.postMessage` để xử lý nó.

Slack Web API có định dạng phản hồi khác. Ví dụ `chat.postMessage` thường trả JSON chứa `ok: true` hoặc `ok: false`, cùng các trường dữ liệu hoặc lỗi. Đừng áp dụng cách đọc JSON của Web API cho Incoming Webhooks.

## 2. Nhận diện kết quả gửi thành công

Điều kiện xác nhận thành công của Incoming Webhooks nên kiểm tra đồng thời:

1. HTTP status bằng `200`.
2. Body sau khi loại bỏ khoảng trắng ở đầu và cuối bằng đúng chuỗi `ok`.

| HTTP status | Body | Cách hiểu |
| --- | --- | --- |
| `200` | `ok` | Slack xác nhận đã chấp nhận yêu cầu webhook để đăng thông điệp |
| `200` | Rỗng hoặc khác `ok` | Phản hồi không khớp hợp đồng thành công; đánh dấu bất thường hoặc chưa xác định và điều tra |
| `2xx` khác `200` | `ok` hoặc nội dung khác | Không tự suy diễn là thành công; kiểm tra hợp đồng phản hồi và thành phần trung gian |
| `4xx` | Mã lỗi hoặc thông báo văn bản | Request bị từ chối; đọc body để xác định lỗi |
| `429` | Có thể kèm thông tin lỗi | Đã chạm giới hạn tốc độ; đọc `Retry-After` trước khi gửi lại |
| `5xx` | Có thể là body lỗi hoặc body rỗng | Lỗi phía dịch vụ hoặc thành phần trung gian; cần chính sách thử lại có kiểm soát |

HTTP `200` chỉ nói rằng máy chủ đã trả phản hồi HTTP thành công. Body `ok` là tín hiệu webhook chấp nhận yêu cầu. Cặp điều kiện này vẫn chỉ xác nhận Slack chấp nhận thông điệp ở tầng gửi; nó không chứng minh thành viên channel đã đọc hoặc xử lý cảnh báo.

Nếu nhận `200` nhưng body rỗng, HTML từ proxy hoặc một chuỗi không mong đợi, không nên tự đổi trạng thái thành `SENT`. Ghi nhận `UNEXPECTED_RESPONSE` hoặc `UNKNOWN`, lưu status và dấu vết request cần thiết, rồi kiểm tra proxy, gateway, URL webhook và response thực tế.

## 3. Hiểu body lỗi và không nhầm mã lỗi với HTTP status

Slack có thể trả body văn bản mô tả nguyên nhân khi webhook bị từ chối. Một số nội dung lỗi có thể gặp gồm:

| Body ví dụ | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| `invalid_payload` | Payload không hợp lệ hoặc cấu trúc không được chấp nhận | Kiểm tra JSON, encoding, Block Kit và giới hạn payload |
| `action_prohibited` | Workspace hoặc chính sách quản trị không cho phép hành động | Kiểm tra chính sách Slack và cấu hình ứng dụng với quản trị viên |
| `channel_is_archived` | Channel gắn với webhook đã được lưu trữ | Chọn channel hoạt động và cập nhật cấu hình webhook |
| `channel_not_found` hoặc lỗi đích tương tự | Channel hoặc webhook đích không còn hợp lệ | Xác minh webhook URL và channel đã cấu hình |
| `no_active_hooks` hoặc lỗi webhook tương tự | Webhook không còn hoạt động hoặc đã bị thu hồi | Cấp lại webhook và cập nhật secret trong backend |

Các chuỗi trên là nội dung body, không phải HTTP status. Status HTTP đi kèm có thể thay đổi theo loại lỗi và cách Slack phản hồi. Hãy ghi nhận cả hai giá trị thay vì suy ra status chỉ từ body hoặc ngược lại. Body thực tế là dữ liệu cần kiểm tra; danh sách ví dụ không phải danh mục lỗi đầy đủ.

Không phải mọi body lỗi đều là JSON. Hãy giữ nguyên body dạng văn bản để phân loại theo hợp đồng đã biết. Nếu body không thuộc danh sách đã nhận diện, xử lý theo nhóm lỗi tổng quát và giữ thông tin chẩn đoán an toàn để điều tra. Không dùng `contains("ok")` để xác định thành công vì chuỗi lỗi hoặc HTML cũng có thể chứa ký tự đó.

## 4. Đọc phản hồi trong ứng dụng Java/Spring

Khi dùng HTTP client, cần lấy được status, body và header trước khi quyết định trạng thái thông báo. Với Spring `WebClient`, `exchangeToMono` cho phép đọc response mà không để cơ chế mặc định biến mọi status 4xx/5xx thành exception trước khi ứng dụng phân loại body.

Ví dụ sau minh họa việc giữ lại ba thành phần cần thiết:

```java
record WebhookResponse(
    int statusCode,
    String body,
    String retryAfter
) {}

Mono<WebhookResponse> postWebhook(String webhookUrl, String payloadJson) {
    return webClient.post()
        .uri(webhookUrl)
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(payloadJson)
        .exchangeToMono(response -> response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(body -> new WebhookResponse(
                response.statusCode().value(),
                body,
                response.headers().asHttpHeaders()
                    .getFirst(HttpHeaders.RETRY_AFTER)
            ))
        );
}
```

`WebhookResponse` lưu status HTTP dưới dạng số nguyên, body văn bản và giá trị `Retry-After` nếu có. Trong ứng dụng thực tế, hãy cấu hình timeout, connection pool và giới hạn kích thước body. Không ghi `webhookUrl` vào log vì URL này là credential cho phép đăng thông điệp.

### Phân loại kết quả

Sau khi nhận response, có thể phân loại theo một hàm riêng:

```java
enum WebhookOutcome {
    ACCEPTED,
    RATE_LIMITED,
    REJECTED,
    RETRYABLE_FAILURE,
    UNKNOWN,
    UNEXPECTED_RESPONSE
}

WebhookOutcome classify(WebhookResponse response) {
    String body = response.body() == null
        ? ""
        : response.body().trim();

    if (response.statusCode() == 200 && "ok".equals(body)) {
        return WebhookOutcome.ACCEPTED;
    }

    if (response.statusCode() == 429) {
        return WebhookOutcome.RATE_LIMITED;
    }

    if (response.statusCode() == 408) {
        return WebhookOutcome.UNKNOWN;
    }

    if (response.statusCode() >= 500) {
        return WebhookOutcome.RETRYABLE_FAILURE;
    }

    if (response.statusCode() >= 400) {
        return WebhookOutcome.REJECTED;
    }

    return WebhookOutcome.UNEXPECTED_RESPONSE;
}
```

Đây là chính sách phân loại tối thiểu. Có thể bổ sung loại lỗi riêng cho `invalid_payload`, `action_prohibited` hoặc channel không hợp lệ để dashboard và cảnh báo vận hành dễ hiểu hơn. Với timeout, lỗi DNS, TLS hoặc mất kết nối trước khi đọc được response, không có `WebhookResponse` để phân loại; hãy ghi trạng thái `UNKNOWN` vì không đủ bằng chứng xác định Slack đã nhận request hay chưa.

Nếu dùng `retrieve()` thay cho `exchangeToMono`, Spring WebClient mặc định phát sinh `WebClientResponseException` với status và body cho response 4xx/5xx. Có thể bắt exception đó để lấy `getStatusCode()` và `getResponseBodyAsString()`. Tuy nhiên, cần bảo đảm cả nhánh thành công lẫn nhánh lỗi đều được xử lý thống nhất; đừng bỏ qua body chỉ vì client đã ném exception.

## 5. Quyết định retry dựa trên status, body và header

Không phải mọi lỗi đều nên retry. Cần phân biệt lỗi payload hoặc cấu hình với lỗi tạm thời:

| Kết quả | Hành động đề xuất | Có retry tự động? |
| --- | --- | --- |
| `200` + `ok` | Đánh dấu `SLACK_ACCEPTED`, lưu thời điểm và event ID | Không |
| `200` + body bất thường | Đánh dấu `UNEXPECTED_RESPONSE`, điều tra response hoặc proxy | Không retry mù quáng |
| `400` với `invalid_payload` | Sửa payload, Block Kit hoặc encoding | Không retry cùng payload |
| `403` hoặc lỗi chính sách | Kiểm tra quyền và chính sách workspace | Không retry cho đến khi cấu hình được sửa |
| `404` hoặc lỗi đích không hợp lệ | Xác minh URL, webhook và channel | Không retry liên tục |
| `429` | Đọc `Retry-After`, đưa request vào hàng đợi chờ | Có, sau thời gian Slack chỉ định |
| `408` | Đánh dấu `UNKNOWN`; kiểm tra request có thể đã tới Slack hay chưa | Chỉ retry sau khi đánh giá nguy cơ gửi trùng |
| `5xx` | Backoff có giới hạn và ghi nhận lần thử | Có, nhưng cần tính tới khả năng kết quả chưa chắc chắn |
| Timeout hoặc mất kết nối | Đánh dấu `UNKNOWN`, điều tra hoặc thử lại theo chính sách chống trùng | Có điều kiện |

Khi Slack trả HTTP `429`, đọc header `Retry-After` và đợi đủ thời gian trước khi gửi lại. Không cố định một khoảng retry ngắn cho mọi lần bị giới hạn. Có thể thêm jitter sau thời gian tối thiểu được Slack yêu cầu để nhiều worker không đồng loạt gửi lại.

Với lỗi `5xx` hoặc timeout, cần lưu ý request có thể đã tới máy chủ trước khi kết nối bị lỗi. Incoming Webhooks không cung cấp khóa idempotency do ứng dụng tự đặt trong request để Slack tự loại trùng. Vì vậy, mỗi thông báo nên có `eventId` ổn định; lưu lịch sử lần gửi, giới hạn số lần thử và chấp nhận rằng retry trong tình huống không xác định có thể tạo thông điệp trùng. Với sự kiện quan trọng, có thể thêm mã tham chiếu trong nội dung để người vận hành nhận ra bản trùng.

## 6. Lưu trạng thái gửi đúng với bằng chứng

Không nên chỉ có một cờ `sent`. Một mô hình trạng thái tối thiểu có thể là:

| Trạng thái | Khi nào sử dụng |
| --- | --- |
| `PENDING` | Sự kiện đã được ghi nhận và chờ gửi |
| `SENDING` | Worker đang gửi request |
| `SLACK_ACCEPTED` | Đã nhận HTTP `200` và body `ok` |
| `RETRY_WAIT` | Slack trả `429` hoặc lỗi tạm thời đang chờ lần thử tiếp theo |
| `REJECTED` | Slack từ chối do payload, quyền hoặc đích gửi |
| `UNKNOWN` | Timeout hoặc response bất thường khiến chưa thể kết luận |

Lưu các trường `eventId`, `webhookConfigId`, `httpStatus`, `responseBodyCode`, `attemptCount`, `retryAfter`, `lastAttemptAt` và `nextAttemptAt`. Không lưu webhook URL trực tiếp trong bảng log hoặc bản ghi thông báo. Thay vào đó, dùng một mã cấu hình nội bộ tham chiếu tới secret store.

Chỉ chuyển sang `SLACK_ACCEPTED` khi nhận đủ bằng chứng `200` và `ok`. Không chuyển sang trạng thái này khi request mới được đưa vào queue, khi HTTP client vừa bắt đầu gửi hoặc chỉ vì status thuộc nhóm 2xx. Trạng thái này cũng không có nghĩa người nhận đã đọc hoặc xử lý thông điệp.

## 7. Ghi log và bảo vệ dữ liệu phản hồi

Log nên giúp xác định request nào thất bại và vì sao, nhưng không làm lộ credential. Một bản ghi có cấu trúc có thể gồm:

```json
{
  "eventId": "evt-2026-00125",
  "webhookConfigId": "prod-payments-alerts",
  "httpStatus": 400,
  "responseBodyCode": "invalid_payload",
  "attempt": 1,
  "outcome": "REJECTED"
}
```

Đây là ví dụ log nội bộ, không phải response JSON của Incoming Webhooks. Hãy tránh lưu toàn bộ body nếu nội dung có thể chứa thông tin không cần thiết; ưu tiên lưu mã lỗi đã nhận diện, status, request ID nếu có và một đoạn body đã giới hạn, loại bỏ dữ liệu nhạy cảm. Không ghi URL webhook, token, nội dung giao dịch, dữ liệu cá nhân hoặc toàn bộ payload vào log.

Khi body không phải mã lỗi quen thuộc, ghi nhận một bản rút gọn đã sanitize để hỗ trợ điều tra. Cần giới hạn độ dài body, loại ký tự điều khiển và tránh đưa response trực tiếp vào log format có thể gây log injection. Bảo vệ log bằng quyền truy cập và thời hạn lưu phù hợp.

## 8. Kiểm thử theo từng cặp status và body

Kiểm thử phải xác nhận ứng dụng không chỉ nhìn vào status hoặc chỉ nhìn vào body. Dùng mock HTTP server để trả về các cặp phản hồi xác định:

| Tình huống | Response giả lập | Kết quả mong đợi |
| --- | --- | --- |
| Gửi thành công | `200`, body `ok` | `SLACK_ACCEPTED` |
| Status thành công nhưng body rỗng | `200`, body rỗng | `UNEXPECTED_RESPONSE`, không đánh dấu accepted |
| Status thành công nhưng body sai | `200`, body `invalid_payload` | `UNEXPECTED_RESPONSE` hoặc lỗi giao thức, không đánh dấu accepted |
| Payload sai | `400`, body `invalid_payload` | `REJECTED`, sửa payload trước khi gửi lại |
| Bị chính sách chặn | `403`, body `action_prohibited` | `REJECTED`, chuyển kiểm tra quyền/chính sách |
| Bị giới hạn tốc độ | `429`, header `Retry-After: 30` | `RETRY_WAIT`, không gửi lại trước 30 giây |
| Request timeout từ server | `408`, body có thể rỗng | `UNKNOWN`, kiểm tra khả năng request đã được xử lý trước khi retry |
| Lỗi dịch vụ | `500`, body rỗng hoặc thông báo lỗi | Retry có giới hạn, backoff và ghi lại từng lần thử |
| Redirect hoặc status không mong đợi | `3xx` hoặc `204` | Không tự coi là accepted |
| Không nhận được response | Timeout hoặc connection reset | `UNKNOWN`, xử lý theo chính sách chống gửi trùng |

Ngoài kiểm thử đơn vị cho hàm phân loại, cần kiểm thử tích hợp để xác nhận HTTP client đọc body đúng một lần, lấy được `Retry-After`, timeout được cấu hình và log không chứa URL bí mật. Chạy kiểm thử gửi thật trên workspace thử nghiệm với webhook riêng; không dùng webhook production cho payload thử nghiệm.

## 9. Quy trình xử lý khi webhook báo lỗi

Khi một thông báo thất bại, có thể điều tra theo trình tự:

1. Tìm bản ghi bằng `eventId` và `webhookConfigId`.
2. Xem HTTP status, body code, thời điểm gửi và số lần retry.
3. Nếu là `invalid_payload`, kiểm tra JSON, Block Kit, ký tự Unicode, kiểu dữ liệu và giới hạn kích thước.
4. Nếu là lỗi chính sách hoặc đích gửi, kiểm tra webhook đã được cấp cho workspace/channel nào, channel còn hoạt động không và ứng dụng có bị thu hồi quyền không.
5. Nếu là `429`, kiểm tra `Retry-After` và lịch retry của worker.
6. Nếu là `5xx` hoặc timeout, kiểm tra log mạng, gateway và lịch sử request; đánh giá khả năng Slack đã nhận thông điệp trước khi retry.
7. Sau khi sửa nguyên nhân, gửi lại bằng cùng `eventId` để giữ khả năng truy vết.

Nếu một webhook liên tục lỗi cấu hình, tạm ngưng hàng đợi tương ứng hoặc chuyển sang dead-letter queue để tránh retry vô hạn. Thông báo cho người vận hành qua kênh dự phòng đã được phê duyệt nếu luồng cảnh báo chính đang gặp sự cố.

## 10. Nguyên tắc áp dụng

- Đọc HTTP status, body và header như ba phần của cùng một response.
- Chỉ coi `HTTP 200` cùng body văn bản `ok` là bằng chứng Slack chấp nhận webhook.
- Không parse body webhook như JSON của Slack Web API.
- Phân loại lỗi theo status và body; sửa lỗi payload/quyền trước khi thử lại.
- Tôn trọng `Retry-After` với HTTP `429`; dùng backoff có giới hạn cho lỗi tạm thời.
- Đánh dấu `UNKNOWN` khi timeout hoặc response bất thường khiến kết quả chưa rõ.
- Gắn `eventId` ổn định, lưu lịch sử gửi và không ghi webhook URL hoặc dữ liệu nhạy cảm vào log.

Khi phân biệt rõ HTTP status với body `ok` hoặc mã lỗi, ứng dụng Java/Spring có thể ghi nhận chính xác Slack đã chấp nhận request hay từ chối, chọn cách khắc phục phù hợp và tránh retry gây trùng hoặc làm nhiễu channel.
