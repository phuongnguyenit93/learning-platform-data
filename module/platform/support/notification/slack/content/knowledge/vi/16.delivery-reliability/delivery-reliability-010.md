# Chỉ ghi nhận gửi thành công sau khi xác minh phản hồi đúng cơ chế API

## 1. Vì sao không thể chỉ dựa vào việc request đã được gửi?

Một notification sender thường gọi Slack qua Incoming Webhooks hoặc Slack Web API. Việc HTTP client gửi request đi không chứng minh Slack đã chấp nhận thông báo. Request có thể bị từ chối vì token, scope, channel, payload hoặc rate limit; kết nối cũng có thể timeout trước khi ứng dụng nhận được phản hồi.

Vì vậy, trạng thái `SENT` chỉ được ghi sau khi ứng dụng xác minh phản hồi theo đúng hợp đồng của cơ chế gửi đang sử dụng. Hai cơ chế phổ biến có cách xác nhận khác nhau:

- **Slack Web API:** response là JSON. Với `chat.postMessage`, cần kiểm tra HTTP response, trường `ok` và metadata message như `channel`, `ts`.
- **Incoming Webhooks:** response thành công thông thường là HTTP `200` với body văn bản thuần `ok`. Không xử lý body này như JSON của Web API.

Không dùng chung một bộ kiểm tra response cho cả hai transport. Nếu sender chỉ kiểm tra HTTP 2xx, nó có thể đánh dấu thành công một Web API response có `ok: false`, hoặc chấp nhận một webhook response không đúng nội dung xác nhận.

## 2. Phân biệt ba kết quả: accepted, delivered và read

Trong hệ thống thông báo, cần phân biệt rõ ba mức độ:

| Mức độ | Ý nghĩa | Có thể xác minh bằng phản hồi gửi? |
|---|---|---|
| `ACCEPTED` | Slack đã chấp nhận thao tác gửi theo hợp đồng API | Có, dựa trên response hợp lệ |
| `DELIVERED` | Thông báo đã đến thiết bị hoặc được hiển thị cho người nhận | Không thể kết luận chỉ từ response gửi message |
| `READ` | Người nhận đã mở hoặc đọc nội dung | Không thể kết luận từ response gửi message |

Trong bài này, `SENT` có nghĩa Slack đã xác nhận chấp nhận thao tác gửi. Nó không có nghĩa mọi thành viên channel đã nhận push notification, nhìn thấy message hoặc đọc message. Notification preferences, mute, Do Not Disturb, trạng thái thiết bị và quyền truy cập của từng thành viên ảnh hưởng đến trải nghiệm nhận thông báo.

Nếu sản phẩm cần biết người dùng đã đọc hoặc đã xử lý cảnh báo, cần một tín hiệu riêng như acknowledgement workflow hoặc thao tác xác nhận trong ứng dụng. Không suy ra trạng thái đó từ HTTP status hay `ok: true`.

## 3. Response contract của Slack Web API

Slack Web API thường trả JSON envelope có trường `ok`. Ví dụ thành công khi gọi `chat.postMessage`:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200",
  "message": {
    "type": "message",
    "text": "Billing API error rate increased",
    "ts": "1733834700.000200"
  }
}
```

Với thao tác gửi message, `ok: true` cho biết Slack chấp nhận request. `channel` và `ts` là tham chiếu quan trọng để ứng dụng lưu lịch sử, tạo permalink hoặc tiếp tục thread.

Một response lỗi ở cấp Slack API có thể vẫn dùng HTTP `200`:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

Do đó, **HTTP 200 không đồng nghĩa Web API call thành công**. Ứng dụng phải đọc body JSON và kiểm tra `ok`. Nếu `ok` là `false`, lấy `error` để phân loại lỗi; không ghi `SENT` và không coi response đó là thành công chỉ vì HTTP status nằm trong nhóm 2xx.

## 4. Điều kiện xác nhận `chat.postMessage`

Với `chat.postMessage`, có thể áp dụng hợp đồng xác nhận ở tầng sender như sau:

1. HTTP response được nhận và status là response thành công theo giao thức.
2. Body được parse thành JSON hợp lệ.
3. Trường `ok` tồn tại và có giá trị Boolean `true`.
4. Trường `channel` có giá trị hợp lệ.
5. Trường `ts` có giá trị hợp lệ để tham chiếu message vừa tạo.
6. Ứng dụng lưu được kết quả vào kho delivery trước khi xác nhận hoàn tất xử lý.

Khi đủ các điều kiện này, delivery có thể chuyển sang `SENT` và lưu `channel_id`, `message_ts`. Nếu message là reply, lưu thêm `thread_ts` gốc do ứng dụng đã sử dụng.

Nếu `ok: true` nhưng thiếu `channel` hoặc `ts`, Slack đã trả lời chấp nhận thao tác nhưng ứng dụng không có đủ metadata để quản lý message theo hợp đồng nội bộ. Không gửi lại ngay vì có thể tạo message trùng. Ghi một trạng thái như `ACKNOWLEDGED_UNTRACKED` hoặc `NEEDS_RECONCILIATION`, lưu response đã làm sạch và chuyển sang quy trình đối soát.

Không tự tạo `ts` từ thời gian hiện tại, không dùng `event_id` thay cho `ts` và không ép timestamp sang kiểu số dấu phẩy động. Giữ nguyên chuỗi timestamp Slack trả về.

## 5. Điều kiện xác nhận Incoming Webhooks

Incoming Webhooks dùng một URL bí mật gắn với một Slack app installation và channel đích đã cấu hình. Ứng dụng gửi payload JSON đến URL này. Response thành công thông thường của Slack là:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
```

Body `ok` là văn bản thuần, không phải JSON object có trường `ok`. Vì vậy, không parse body này bằng Jackson để tìm `json.ok`.

Một hợp đồng xác nhận chặt chẽ cho webhook sender là:

- Đã nhận response từ endpoint.
- HTTP status đúng `200` theo hợp đồng Incoming Webhooks.
- Body tồn tại và sau khi loại bỏ khoảng trắng bao quanh có nội dung chính xác `ok`.
- Ứng dụng lưu được kết quả xác nhận vào delivery history.

Chỉ khi đáp ứng các điều kiện trên mới đánh dấu delivery webhook là `SENT`. Nếu status là 4xx hoặc 5xx, body rỗng hoặc body chứa nội dung khác `ok`, không ghi thành công. Hãy giữ status, body đã làm sạch và thông tin lỗi cần thiết để phân loại.

Webhook response thông thường không trả `channel` và `ts` như `chat.postMessage`. Do đó, delivery webhook có thể được xác nhận `SENT` mà `slack_message_ts` vẫn để trống. Nếu hệ thống bắt buộc phải lưu timestamp để tạo thread hoặc permalink, nên dùng Web API hoặc xây dựng luồng đối soát riêng.

## 6. Bảng so sánh cách xác minh theo transport

| Kiểm tra | Slack Web API (`chat.postMessage`) | Incoming Webhooks |
|---|---|---|
| Endpoint | Web API method endpoint | Webhook URL được cấp |
| HTTP method | `POST` | `POST` |
| Request body | JSON | JSON |
| Response body thành công | JSON | Văn bản thuần `ok` |
| Dấu hiệu chấp nhận | JSON `ok: true` | HTTP 200 và body `ok` |
| Response lỗi | Có thể HTTP 200 với `ok: false`; cũng có HTTP error như 429 | Thường là HTTP error và body mô tả lỗi |
| Channel ID trong response | Có với `chat.postMessage` thành công | Thông thường không có |
| Message `ts` trong response | Có với `chat.postMessage` thành công | Thông thường không có |
| Có thể gửi reply bằng timestamp đã biết | Có, dùng `thread_ts` | Không có khả năng linh hoạt tương đương từ response webhook |

Transport phải được xác định trước khi parse response. Không thử parse response webhook như Web API rồi fallback sang body text một cách âm thầm; cách đó che giấu lỗi cấu hình và làm hợp đồng xác nhận không rõ ràng.

## 7. Kiểm tra Web API bằng Java Slack SDK

Với Java Slack SDK, `MethodsClient.chatPostMessage(...)` trả về response object của phương thức. Kiểm tra `isOk()` trước khi lấy các trường kết quả:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackWebApiSender {
    private final MethodsClient methods;

    public SlackWebApiSender(MethodsClient methods) {
        this.methods = methods;
    }

    public SentMessage send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new SlackApiRejectedException(response.getError());
        }

        String returnedChannel = response.getChannel();
        String messageTs = response.getTs();

        if (returnedChannel == null || returnedChannel.isBlank()
                || messageTs == null || messageTs.isBlank()) {
            throw new SlackAcknowledgementIncompleteException(
                "Slack acknowledged the call without message reference metadata"
            );
        }

        return new SentMessage(returnedChannel, messageTs);
    }
}

public record SentMessage(String channelId, String messageTs) {}
```

`SlackApiRejectedException` và `SlackAcknowledgementIncompleteException` là exception do ứng dụng định nghĩa để phân biệt lỗi API với response thiếu metadata. Các exception thực tế từ SDK như `SlackApiException` hoặc `IOException` cũng cần được xử lý ở tầng gọi bên ngoài.

Không bắt mọi exception rồi trả về `true`. Nếu SDK ném lỗi truyền tải, ứng dụng chưa có response xác nhận. Tùy loại lỗi, delivery có thể là `RETRY_WAIT`, `FAILED` hoặc `UNKNOWN`; không đánh dấu `SENT`.

## 8. Kiểm tra Incoming Webhook bằng Spring `RestClient`

Với Incoming Webhooks, ứng dụng cần kiểm tra cả HTTP status và body text. Ví dụ sau minh họa cách gọi bằng Spring `RestClient`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public class SlackWebhookSender {
    private final RestClient restClient;

    public SlackWebhookSender(RestClient restClient) {
        this.restClient = restClient;
    }

    public void send(String webhookUrl, Object payload) {
        ResponseEntity<String> response = restClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .toEntity(String.class);

        String body = response.getBody();
        boolean accepted = response.getStatusCode().value() == 200
            && body != null
            && "ok".equals(body.trim());

        if (!accepted) {
            throw new SlackWebhookRejectedException(
                "Incoming Webhook did not return the expected acknowledgement"
            );
        }
    }
}
```

Trong ví dụ này, `retrieve()` có thể ném exception cho HTTP 4xx/5xx trước khi trả `ResponseEntity`; cần bắt và phân loại các exception đó ở lớp điều phối. Không đưa `webhookUrl` vào exception message hoặc log vì URL chứa secret. Với nhu cầu lưu response lỗi, có thể dùng `onStatus(...)` hoặc `exchange(...)` để đọc status và body an toàn.

`payload` nên là DTO hoặc object được Jackson serialize. Không tự ghép JSON bằng nối chuỗi. URL webhook phải được lấy từ secret manager hoặc credential store theo destination đã được phê duyệt.

## 9. Không dùng chung parser cho hai loại response

Một lỗi thiết kế phổ biến là tạo một hàm `isSuccess(response)` cho tất cả transport và chỉ kiểm tra HTTP status. Cách này không đủ vì body của Web API và Incoming Webhooks khác nhau.

Nên tạo một kết quả chuẩn ở tầng ứng dụng nhưng giữ parser riêng theo transport:

```java
public enum SendOutcome {
    ACCEPTED,
    REJECTED,
    RETRYABLE,
    UNKNOWN,
    ACKNOWLEDGED_UNTRACKED
}

public record SendAcknowledgement(
    SendOutcome outcome,
    String channelId,
    String messageTs,
    String errorCode,
    Integer httpStatus
) {}
```

`SlackWebApiSender` chịu trách nhiệm parse JSON, kiểm tra `ok`, và lấy `channel` cùng `ts`. `SlackWebhookSender` chịu trách nhiệm kiểm tra HTTP 200 và body `ok`. Sau khi xác minh, cả hai có thể chuyển kết quả sang `SendAcknowledgement` để lớp delivery service cập nhật trạng thái thống nhất.

Không để lớp repository tự đoán thành công dựa trên việc method sender trả về mà không ném exception. Hãy yêu cầu sender trả một acknowledgement đã phân loại rõ ràng hoặc ném exception có kiểu để delivery service quyết định trạng thái.

## 10. Ma trận phân loại response

| Tình huống | Kết quả cần ghi | Hành động tiếp theo |
|---|---|---|
| Web API HTTP 200, JSON `ok: true`, có `channel` và `ts` | `SENT` | Lưu message reference |
| Web API HTTP 200, JSON `ok: false` | `REJECTED` | Phân loại `error`, sửa quyền hoặc payload |
| Web API HTTP 429 | `RETRY_WAIT` | Tôn trọng `Retry-After` |
| Web API HTTP 5xx | `RETRYABLE` hoặc `UNKNOWN` tùy bằng chứng | Retry có giới hạn; cân nhắc khả năng Slack đã xử lý |
| Web API response `ok: true` nhưng thiếu `channel` hoặc `ts` | `ACKNOWLEDGED_UNTRACKED` | Không gửi lại ngay; đối soát metadata |
| Webhook HTTP 200, body `ok` | `SENT` | Lưu xác nhận, không giả định có `ts` |
| Webhook HTTP 200, body khác `ok` | `REJECTED` hoặc `UNKNOWN` theo nội dung | Lưu body đã làm sạch và điều tra |
| Webhook HTTP 4xx | `REJECTED` | Kiểm tra URL, payload hoặc cấu hình |
| Webhook HTTP 429 | `RETRY_WAIT` nếu endpoint trả rate limit | Tôn trọng `Retry-After` nếu có |
| Webhook HTTP 5xx | `RETRYABLE` hoặc `UNKNOWN` | Retry có giới hạn sau khi đánh giá khả năng xử lý |
| Timeout hoặc mất kết nối trước khi nhận response | `UNKNOWN` nếu không xác định được request đã được xử lý hay chưa | Đối soát trước khi retry |
| Lỗi serialization trước khi gửi request | `FAILED` | Sửa payload; không retry cùng payload |

Mã trạng thái cụ thể phụ thuộc transport và bằng chứng mà HTTP client cung cấp. Nếu không thể chứng minh Slack chưa xử lý request, không được phân loại timeout thành “chắc chắn chưa gửi”.

## 11. Lưu trạng thái sau khi xác minh phản hồi

Thứ tự xử lý nên tách biệt giữa request mạng và transaction database:

1. Claim delivery và tạo attempt `STARTED` trong transaction ngắn.
2. Commit transaction.
3. Gọi Slack qua transport đã chọn.
4. Xác minh response theo contract của transport.
5. Mở transaction mới để lưu attempt outcome và trạng thái delivery.
6. Chỉ chuyển `SENT` khi có acknowledgement hợp lệ.

Ví dụ logic cập nhật:

```java
switch (acknowledgement.outcome()) {
    case ACCEPTED -> deliveryRepository.markSent(
        deliveryId,
        acknowledgement.channelId(),
        acknowledgement.messageTs()
    );
    case ACKNOWLEDGED_UNTRACKED -> deliveryRepository.markNeedsReconciliation(
        deliveryId,
        "acknowledgement_missing_reference"
    );
    case RETRYABLE -> deliveryRepository.scheduleRetry(
        deliveryId,
        acknowledgement.errorCode(),
        retryPolicy.nextAttemptAt(acknowledgement)
    );
    case REJECTED -> deliveryRepository.markFailed(
        deliveryId,
        acknowledgement.errorCode()
    );
    case UNKNOWN -> deliveryRepository.markUnknown(
        deliveryId,
        acknowledgement.errorCode()
    );
}
```

Ví dụ dùng `ACCEPTED` như kết quả đã xác minh ở tầng transport. Nếu dùng một enum riêng, có thể đặt tên `VERIFIED_SUCCESS`. Điểm quan trọng là chỉ một nhánh có quyền gọi `markSent`; các nhánh khác không được cập nhật `SENT`.

Nếu database không ghi được kết quả sau khi Slack đã xác nhận, delivery không được âm thầm bỏ qua. Ghi nhận tình huống này bằng log/metric có correlation ID và để recovery worker xử lý attempt còn mở. Không gửi lại ngay vì Slack có thể đã tạo message.

## 12. Vì sao timeout phải là `UNKNOWN`?

Timeout có thể xảy ra ở nhiều thời điểm:

- Trước khi client thiết lập được kết nối.
- Trong lúc gửi request body.
- Sau khi Slack đã nhận và xử lý request nhưng trước khi response đến ứng dụng.
- Trong lúc đọc response hoặc ghi dữ liệu vào database.

Chỉ một số trường hợp có bằng chứng rõ rằng request chưa được truyền đến Slack mới có thể kết luận chưa gửi. Với timeout đọc response, ứng dụng thường không biết Slack đã tạo message hay chưa.

Ví dụ:

1. Sender gửi `chat.postMessage`.
2. Slack tạo message và trả `ok: true`.
3. Kết nối bị ngắt trước khi ứng dụng nhận JSON response.
4. Sender nhận timeout nhưng không có `ts`.

Nếu sender đánh dấu `FAILED` rồi retry ngay, channel có thể xuất hiện hai message. Nếu đánh dấu `SENT` mà không có response, ứng dụng lại tuyên bố thành công khi chưa có bằng chứng. Trạng thái phù hợp là `UNKNOWN`, sau đó đối soát theo quy trình đã thiết kế.

Không có idempotency key tự đặt nào được Slack Web API tự động bảo đảm loại bỏ duplicate cho `chat.postMessage`. Idempotency ở database ngăn tạo delivery logic trùng, nhưng không biến hai request HTTP thành một thao tác duy nhất ở Slack.

## 13. Xử lý HTTP 429 và `Retry-After`

Khi Slack trả HTTP 429, ứng dụng cần đọc header `Retry-After` nếu client cung cấp. Đây là thời gian tối thiểu cần chờ trước khi gửi lại request bị giới hạn.

Quy tắc:

- Không retry trước thời gian Slack chỉ định.
- Lưu status 429 và giá trị `Retry-After` vào attempt history.
- Đặt `next_attempt_at` theo thời điểm hiện tại cộng thời gian chờ.
- Có thể thêm jitter sau thời điểm tối thiểu để tránh nhiều worker đồng loạt retry.
- Giới hạn tổng số lần thử và theo dõi backlog.

Với Java Slack SDK, cần hiểu hành vi client đang dùng. `AsyncMethodsClient` có cơ chế queue và xử lý rate limit; `MethodsClient` đồng bộ có hành vi khác. Nếu SDK tự retry HTTP 429, đừng đồng thời thêm một vòng retry độc lập mà không tính đến số request thực tế và deadline tổng.

HTTP 429 không có nghĩa message đã được gửi thành công. Không ghi `SENT` cho attempt bị rate limit. Nếu sau đó một lần thử khác được Slack xác nhận thành công, delivery mới chuyển `SENT`.

## 14. Xử lý `ok: false` và lỗi nghiệp vụ

Web API có thể trả `ok: false` cùng một mã lỗi. Một số ví dụ:

| Mã lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `invalid_auth` | Token không hợp lệ hoặc không được chấp nhận | Kiểm tra secret và installation |
| `token_revoked` | Token đã bị thu hồi | Cập nhật credential theo quy trình OAuth |
| `missing_scope` | Token thiếu scope cần thiết | Cấp đúng scope và cài đặt lại app nếu cần |
| `not_in_channel` | Bot chưa tham gia channel | Mời bot vào channel hoặc sửa route |
| `channel_not_found` | Channel ID sai hoặc không thể truy cập | Kiểm tra workspace và mapping |
| `is_archived` | Channel đã được lưu trữ | Vô hiệu hóa route hoặc chọn đích đã phê duyệt |
| `invalid_blocks` | Block Kit payload không hợp lệ | Sửa payload và kiểm thử trước khi gửi lại |

Các lỗi này không phải thành công và không nên được retry vô hạn. Chuyển delivery sang `FAILED` hoặc trạng thái chờ sửa cấu hình, lưu error code và thông báo cho người vận hành theo mức độ phù hợp.

Với Incoming Webhooks, body lỗi thường là văn bản thay vì JSON envelope. Giữ parser riêng và không cố chuyển body thành `SlackApiResponse`.

## 15. Không làm mất bằng chứng khi ghi database thất bại

Có thể Slack trả xác nhận thành công nhưng database tạm thời không ghi được `SENT`. Đây là một lỗi hai hệ thống không đồng bộ:

- Slack đã chấp nhận message.
- Ứng dụng chưa lưu được message reference hoặc attempt outcome.

Một số biện pháp giảm rủi ro:

- Tạo attempt `STARTED` trước khi gọi Slack.
- Ghi response đã xác minh vào một durable event hoặc recovery record nếu kiến trúc có hỗ trợ.
- Retry thao tác ghi database riêng biệt khi có thể, không gọi Slack lại chỉ vì transaction lưu kết quả thất bại.
- Nếu process chết và không thể phục hồi response, chuyển attempt cũ sang `UNKNOWN` khi lease hết hạn.
- Đối soát message trước khi tạo request gửi mới.

Không giữ transaction database mở trong khi chờ Slack. Nếu transaction mở quá lâu, database lock có thể gây nghẽn; hơn nữa, rollback không thể thu hồi message Slack đã tạo.

## 16. Lưu response và log một cách an toàn

Chỉ lưu dữ liệu cần thiết để truy vết:

| Dữ liệu | Web API | Incoming Webhooks |
|---|---|---|
| HTTP status | Có | Có |
| `ok` Boolean | Có, từ JSON body | Không; body xác nhận là text `ok` |
| `error` | Có thể có khi `ok: false` | Có thể là text lỗi, tùy response |
| `channel` | Có trong response `chat.postMessage` thành công | Thông thường không có |
| `ts` | Có trong response `chat.postMessage` thành công | Thông thường không có |
| Response body nguyên văn | Chỉ lưu nếu có nhu cầu, đã lọc dữ liệu | Tránh lưu nguyên văn nếu có thể chứa URL hoặc thông tin không cần thiết |

Log nên có `event_id`, `delivery_id`, `attempt_id`, transport, HTTP status, outcome, error code và duration. Không ghi:

- Bot token hoặc header `Authorization`.
- Incoming Webhook URL.
- Toàn bộ payload nếu chứa dữ liệu khách hàng hoặc bí mật.
- Upload URL tạm thời hoặc file bytes.
- Exception message chưa được làm sạch nếu có thể chứa credential.

Nếu cần lưu response body phục vụ điều tra, hãy áp dụng giới hạn kích thước, lọc secret, kiểm soát quyền truy cập và retention. Không biến log thành kho lưu trữ credential.

## 17. Ví dụ state machine cho delivery

Một mô hình trạng thái đơn giản:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> SENT: Verified acknowledgement
    PROCESSING --> RETRY_WAIT: Confirmed retryable response
    PROCESSING --> FAILED: Permanent rejection
    PROCESSING --> UNKNOWN: Missing or ambiguous response
    PROCESSING --> ACKNOWLEDGED_UNTRACKED: ok true but reference missing
    RETRY_WAIT --> PROCESSING: Retry due
    UNKNOWN --> SENT: Reconciliation confirms message
    UNKNOWN --> RETRY_WAIT: Reconciliation proves safe retry
    UNKNOWN --> FAILED: Operator resolves as failed
    ACKNOWLEDGED_UNTRACKED --> SENT: Reference recovered
    ACKNOWLEDGED_UNTRACKED --> FAILED: Reconciliation finds invalid operation
    SENT --> [*]
    FAILED --> [*]
```

`ACKNOWLEDGED_UNTRACKED` là trạng thái tùy chọn cho trường hợp Slack xác nhận `ok: true` nhưng thiếu metadata mà ứng dụng cần để quản lý message. Với Incoming Webhooks, thiếu `channel` và `ts` là đặc điểm bình thường của response; không được chuyển webhook thành `ACKNOWLEDGED_UNTRACKED` chỉ vì hai trường này không tồn tại.

## 18. Ví dụ sender thống nhất nhưng parser riêng

Có thể định nghĩa interface chung để các transport trả về acknowledgement đã được xác minh:

```java
public interface SlackTransport {
    SendAcknowledgement send(DeliveryCommand command);
}
```

Mỗi implementation có logic riêng:

```java
public final class WebApiTransport implements SlackTransport {
    // Parse JSON response, require ok == true,
    // and capture channel + ts for chat.postMessage.
}

public final class IncomingWebhookTransport implements SlackTransport {
    // Require HTTP 200 and plain-text body "ok".
    // Do not expect channel or ts in the response.
}
```

Delivery service chỉ nhận `SendAcknowledgement` và quyết định cập nhật database. Nhờ đó, nó không phải biết cách parse JSON hay body text của từng API, nhưng vẫn nhận được kết quả đủ rõ để cập nhật trạng thái.

Không để implementation trả `true` ngay sau khi gọi HTTP client. Hợp đồng method phải bảo đảm việc xác minh response đã hoàn tất trước khi trả `ACCEPTED`.

## 19. Kiểm thử xác minh response

Kiểm thử cần xác nhận cả nhánh thành công, từ chối và không xác định:

1. Web API HTTP 200 với `ok: true`, `channel` và `ts`: delivery chuyển `SENT` và lưu tham chiếu nguyên vẹn.
2. Web API HTTP 200 với `ok: false`: delivery không chuyển `SENT`.
3. Web API body JSON không hợp lệ: không coi là thành công.
4. Web API thiếu `channel` hoặc `ts` sau `ok: true`: chuyển trạng thái cần đối soát, không retry mù.
5. Web API HTTP 429: lưu `Retry-After`, không chuyển `SENT` và không retry sớm.
6. Webhook HTTP 200 body `ok`: delivery chuyển `SENT`.
7. Webhook HTTP 200 body khác `ok`: không chuyển `SENT`.
8. Webhook HTTP 4xx hoặc 5xx: phân loại lỗi theo status và body, không parse như JSON Web API.
9. Webhook body rỗng: không ghi thành công.
10. Timeout sau khi request có thể đã đến Slack: chuyển `UNKNOWN`.
11. Database lỗi sau khi Slack xác nhận: không gửi lại ngay; tạo đường phục hồi hoặc đối soát.
12. Log không chứa token, webhook URL hoặc dữ liệu nhạy cảm.

Có thể dùng MockWebServer hoặc WireMock để mô phỏng status, header, body và timeout. Unit test cho parser nên kiểm tra chính xác body `ok` của webhook và JSON `ok` của Web API. Integration test dùng workspace thử nghiệm, channel riêng và credential có scope tối thiểu.

## 20. Ví dụ luồng xử lý hoàn chỉnh

Giả sử `support-api` phát hiện incident và tạo một delivery gửi vào channel `#support-alerts`.

1. Delivery được tạo với `status = PENDING` và một `idempotency_key` ổn định.
2. Worker claim delivery, tạo attempt `STARTED` rồi commit transaction.
3. Sender chọn transport theo cấu hình: Web API hoặc Incoming Webhooks.
4. Transport gửi request và xác minh response đúng hợp đồng của nó.
5. Nếu Web API trả `ok: true` cùng `channel` và `ts`, hoặc webhook trả HTTP 200 cùng body `ok`, sender trả acknowledgement thành công.
6. Delivery service ghi attempt `SUCCEEDED`, trạng thái `SENT` và metadata response có sẵn.
7. Nếu response bị từ chối, service phân loại lỗi và quyết định retry hoặc `FAILED`.
8. Nếu timeout hoặc response không đủ để kết luận, service ghi `UNKNOWN` hoặc trạng thái cần đối soát; không đánh dấu `SENT`.

```mermaid
flowchart TD
    A[Claim delivery va ghi attempt STARTED] --> B[Chon transport]
    B --> C{Web API hay Webhook?}
    C -->|Web API| D[Parse JSON va kiem tra ok]
    C -->|Webhook| E[Kiem tra HTTP 200 va body ok]
    D --> F{Acknowledgement hop le?}
    E --> F
    F -->|Co| G[Luu SENT va message reference neu co]
    F -->|Khong| H[Phan loai rejected / retryable / unknown]
    H --> I[Cap nhat delivery va attempt history]
```

## 21. Những lỗi thường gặp

- **Chỉ kiểm tra HTTP 200:** Web API có thể trả `ok: false` trong JSON body.
- **Parse Incoming Webhook body như JSON:** body xác nhận thông thường là text `ok`.
- **Dùng một parser cho mọi transport:** hai cơ chế có response contract khác nhau.
- **Đánh dấu `SENT` ngay sau khi gửi request:** chưa có acknowledgement từ Slack.
- **Coi `ok: true` là người nhận đã đọc:** đây chỉ là xác nhận API chấp nhận thao tác.
- **Không lưu `channel` và `ts` của Web API:** làm mất tham chiếu message và khó tiếp tục thread.
- **Yêu cầu webhook phải trả `ts`:** webhook response thông thường không có metadata đó.
- **Retry ngay sau timeout:** có thể tạo message trùng nếu Slack đã xử lý request.
- **Coi mọi lỗi là retryable:** lỗi scope, token, channel hoặc payload cần sửa nguyên nhân.
- **Ghi body lỗi hoặc URL webhook vào log:** có thể làm lộ dữ liệu hoặc credential.
- **Không xử lý lỗi database sau acknowledgement:** Slack đã nhận message nhưng lịch sử nội bộ chưa được cập nhật.

## 22. Nguyên tắc triển khai

Hãy xác minh response theo đúng transport: Web API cần JSON `ok: true` và metadata message cần thiết; Incoming Webhooks cần HTTP 200 cùng body text `ok`. Chỉ sau khi xác minh acknowledgement và ghi được kết quả cần thiết vào delivery history mới chuyển trạng thái sang `SENT`.

Nếu Slack từ chối request, phân loại mã lỗi và quyết định sửa cấu hình, retry hoặc dừng. Nếu timeout hoặc thiếu bằng chứng, giữ trạng thái `UNKNOWN` để đối soát. Ghi nhớ rằng `SENT` chỉ biểu thị Slack đã chấp nhận thao tác gửi; nó không chứng minh người nhận đã được thông báo hoặc đã đọc nội dung.
