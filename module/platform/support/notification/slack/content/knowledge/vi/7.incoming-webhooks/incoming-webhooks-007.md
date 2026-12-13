# Webhook không cung cấp trực tiếp timestamp tin mới trong phản hồi chuẩn

Incoming Webhook là cách đơn giản để ứng dụng Java/Spring gửi thông báo tới một cuộc trò chuyện Slack đã được cấu hình. Sau khi nhận HTTP POST hợp lệ, Slack thường trả về trạng thái HTTP thành công cùng nội dung văn bản `ok`. Phản hồi chuẩn này chỉ xác nhận yêu cầu đã được chấp nhận; nó không trả về message object, `channel_id` hoặc timestamp (`ts`) của tin nhắn vừa tạo.

Điểm này ảnh hưởng trực tiếp tới thiết kế định tuyến và thread trong `SUPPORT_NOTIFICATION_SLACK`. Nếu ứng dụng cần lưu timestamp của tin mới để cập nhật hoặc tham chiếu tin nhắn sau đó, Incoming Webhook không cung cấp dữ liệu đó ngay trong response. Khi cần timestamp một cách chắc chắn, nên gửi bằng Slack Web API `chat.postMessage`, vì response của phương thức này có thông tin message và `ts`.

## 1. Phản hồi chuẩn của Incoming Webhook chứa gì?

Một request gửi webhook thường có dạng HTTP POST với payload JSON. Ví dụ:

```http
POST /services/... HTTP/1.1
Host: hooks.slack.com
Content-Type: application/json

{"text":"Dịch vụ thanh toán đang gặp lỗi."}
```

Khi Slack chấp nhận thông báo, phản hồi thường có dạng:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
```

Response không chứa cấu trúc như sau:

```json
{
  "ok": true,
  "channel": "C012CHANNEL",
  "ts": "1712345678.000100",
  "message": {
    "text": "Dịch vụ thanh toán đang gặp lỗi."
  }
}
```

Đây chỉ là ví dụ minh họa về dạng dữ liệu mà một API trả về message object có thể cung cấp; Incoming Webhook không trả về JSON message object này trong phản hồi chuẩn.

Vì vậy, không thể đọc `ts` từ body `ok`, không thể lấy channel ID từ response và cũng không thể dựa vào webhook response để biết chính xác Slack đã gán timestamp nào cho message. Channel nhận đã được gắn với webhook URL trong cấu hình Slack app.

## 2. `200 OK` và `ok` xác nhận điều gì?

Khi nhận HTTP 200 với body `ok`, ứng dụng có thể đánh dấu request webhook đã được Slack chấp nhận. Điều đó hữu ích cho trạng thái delivery ở mức transport, nhưng không chứng minh một người dùng đã đọc, nhìn thấy hoặc xử lý cảnh báo. Việc hiển thị còn phụ thuộc channel, quyền truy cập, trạng thái ứng dụng Slack và trải nghiệm của người nhận.

Nên phân biệt ba trạng thái trong hệ thống:

| Trạng thái | Ý nghĩa | Có thể kết luận từ response webhook? |
|---|---|---|
| Request được chấp nhận | Slack trả phản hồi thành công cho lần gửi | Có, khi status và body phản hồi đúng như mong đợi |
| Message có timestamp cụ thể | Có `ts` để định danh message trong conversation | Không, response chuẩn không cung cấp `ts` |
| Người nhận đã đọc hoặc xử lý | Người dùng đã tiếp nhận nội dung cảnh báo | Không, webhook không cung cấp read receipt hoặc xác nhận nghiệp vụ |

Trong log và metric, dùng tên trạng thái rõ ràng như `ACCEPTED_BY_SLACK` hoặc `WEBHOOK_REQUEST_SUCCEEDED`. Tránh đặt tên `MESSAGE_READ`, `ALERT_ACKNOWLEDGED` hoặc `DELIVERED_TO_USER` nếu ứng dụng không có tín hiệu riêng chứng minh điều đó.

## 3. Xử lý response trong Java/Spring

Ứng dụng nên kiểm tra cả HTTP status và response body. Không coi mọi response không ném exception là thành công; cũng không ghi nguyên webhook URL vào log khi xử lý lỗi.

Ví dụ dùng Java `HttpClient` và Jackson để tạo JSON:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public class IncomingWebhookSender {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;

    public IncomingWebhookSender(HttpClient httpClient, ObjectMapper objectMapper) {
        this.httpClient = httpClient;
        this.objectMapper = objectMapper;
    }

    public void send(String webhookUrl, String text) throws Exception {
        String json = objectMapper.writeValueAsString(Map.of("text", text));

        HttpRequest request = HttpRequest.newBuilder(URI.create(webhookUrl))
            .timeout(Duration.ofSeconds(10))
            .header("Content-Type", "application/json; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        boolean accepted = response.statusCode() == 200
            && "ok".equals(response.body().trim());

        if (!accepted) {
            throw new IllegalStateException(
                "Slack webhook request was not accepted; HTTP status="
                    + response.statusCode()
            );
        }
        // Thành công ở đây chỉ có nghĩa Slack đã chấp nhận request.
        // Incoming Webhook không trả về message timestamp.
    }
}
```

Trong ứng dụng thật, `HttpClient` và `ObjectMapper` nên được quản lý như dependency dùng chung. `webhookUrl` phải được lấy từ secret manager theo destination đã chọn. Exception hoặc log nên ghi mã destination, event ID nội bộ và HTTP status; không ghi URL đầy đủ, payload nhạy cảm hoặc response chứa thông tin có thể tiết lộ cấu hình.

Nếu dùng Slack SDK for Java, có thể sử dụng client Incoming Webhook tương ứng để gửi payload. Dù chọn SDK hay HTTP client trực tiếp, giới hạn của phản hồi chuẩn vẫn như nhau: không có message timestamp để đọc từ response.

## 4. Vì sao timestamp quan trọng với thread?

Slack định danh message bằng timestamp `ts` trong phạm vi conversation. Khi tạo thread, `thread_ts` thường là timestamp của message gốc. Để đăng reply vào thread đã tồn tại, ứng dụng cần biết conversation ID và timestamp gốc của thread.

Incoming Webhook có thể gửi reply vào một thread đã biết nếu payload chứa `thread_ts` hợp lệ. Ví dụ:

```json
{
  "text": "Kết quả kiểm tra ban đầu: đang xử lý.",
  "thread_ts": "1712345678.000100"
}
```

Trong trường hợp này, `thread_ts` phải được lấy từ message gốc đã có trước đó và thuộc đúng conversation được gắn với webhook. Webhook không cần trả timestamp mới để đăng reply vào thread đó.

Vấn đề phát sinh khi chính Incoming Webhook tạo một message gốc mới và ứng dụng muốn dùng message vừa tạo làm parent cho các reply tiếp theo. Response `ok` không chứa `ts` của message gốc, nên ứng dụng không có timestamp cần thiết để thiết lập thread tiếp theo. Việc đoán timestamp từ thời điểm gửi, lấy timestamp của event nghiệp vụ hoặc dùng timestamp của message gần nhất đều không an toàn.

```mermaid
flowchart TD
    A[Ứng dụng gửi message gốc qua Incoming Webhook] --> B[Slack trả HTTP 200 và body ok]
    B --> C[Không có message ts trong response]
    C --> D{Có cần reply vào message vừa tạo?}
    D -->|Không| E[Lưu trạng thái request được chấp nhận]
    D -->|Có| F[Cần lấy timestamp bằng nguồn khác]
    F --> G[Ưu tiên chat.postMessage nếu cần ts ngay]
    F --> H[Hoặc truy vấn lịch sử với quyền đọc và khóa đối chiếu]
```

## 5. Cách lấy timestamp khi nghiệp vụ cần nó

### Cách 1: Dùng `chat.postMessage` để tạo message gốc

Đây là lựa chọn nên ưu tiên khi ứng dụng cần thread, cập nhật message, lưu permalink hoặc tham chiếu chính xác tới message mới. Phương thức `chat.postMessage` trả response có `channel` và `ts` khi thành công. Ứng dụng lưu hai giá trị đó để sử dụng cho các thao tác tiếp theo.

Ví dụ:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackThreadPublisher {
    private final MethodsClient methods;

    public SlackThreadPublisher(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public MessageReference publishRoot(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        return new MessageReference(response.getChannel(), response.getTs());
    }

    public void reply(MessageReference root, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(root.channelId())
            .threadTs(root.timestamp())
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack thread reply failed: " + response.getError()
            );
        }
    }

    public record MessageReference(String channelId, String timestamp) {}
}
```

Ví dụ giả định `MethodsClient` đã được tạo bằng bot token của đúng installation và token có scope `chat:write`. Lớp nghiệp vụ cần lưu `MessageReference` cùng tenant/workspace và mã sự kiện nội bộ để tránh sử dụng nhầm channel hoặc token khi xử lý bất đồng bộ.

### Cách 2: Tra cứu conversation history sau khi gửi webhook

Nếu hệ thống bắt buộc dùng Incoming Webhook để tạo message, có thể tra cứu lịch sử conversation bằng Web API sau khi gửi để tìm message vừa được đăng. Cách này yêu cầu một token có scope đọc lịch sử phù hợp và quyền truy cập conversation đích. Ứng dụng cần biết conversation ID trước, vì webhook response không trả về ID đó.

Để đối chiếu an toàn, nên gắn một correlation key duy nhất với nội dung hoặc cấu trúc message theo cách phù hợp với trải nghiệm người dùng, sau đó tìm message có khóa đó trong khoảng thời gian liên quan. Chỉ chấp nhận kết quả khi tìm được đúng một message; nếu không có hoặc có nhiều kết quả, đánh dấu trạng thái chưa xác định và xử lý theo quy trình vận hành. Không tìm chỉ bằng đoạn text phổ biến, không giả định message cuối cùng trong history là message của request vừa gửi và không chọn timestamp gần với đồng hồ hệ thống nhất.

Đây là cách bổ sung có độ phức tạp cao hơn: phải xử lý pagination, độ trễ xuất hiện trong history, quyền đọc, message trùng và các message đồng thời từ người dùng hoặc bot khác. Nếu việc lấy timestamp là yêu cầu cốt lõi của sản phẩm, dùng Web API ngay từ đầu thường đơn giản và đáng tin cậy hơn.

### Cách 3: Nhận timestamp từ một sự kiện Slack phù hợp

Một ứng dụng đã đăng ký Events API và có quyền nhận message event có thể nhận được event chứa `channel` và `ts` khi Slack phát sinh message tương ứng. Có thể dùng sự kiện đó để liên kết message với event nghiệp vụ nếu có một khóa tương quan đủ tin cậy.

Tuy nhiên, không nên mặc định mọi message do webhook tạo đều sẽ được chuyển tới handler theo cách ứng dụng mong đợi, hoặc sự kiện sẽ tới trước khi luồng gửi cần timestamp. Cần xác nhận subscription, scope, loại message event, điều kiện nhận bot message và khả năng chống xử lý trùng. Đây là kiến trúc event-driven cần được kiểm thử riêng, không phải một trường thay thế có sẵn trong webhook response.

## 6. Lưu message reference đúng ngữ cảnh

Khi đã có timestamp từ Web API hoặc nguồn đối chiếu đáng tin cậy, không lưu riêng `ts` như một khóa toàn cục. Timestamp chỉ có ý nghĩa trong conversation tương ứng. Một bản ghi message reference nội bộ có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `installationId` | Installation Slack đã dùng để gửi hoặc nhận message |
| `teamId` | Workspace chứa conversation, nếu có |
| `channelId` | Conversation ID chứa message |
| `messageTs` | Timestamp của message được tham chiếu |
| `rootThreadTs` | Timestamp của message gốc nếu message thuộc thread |
| `eventId` | ID sự kiện nghiệp vụ dùng để đối chiếu nội bộ |
| `deliveryMethod` | `INCOMING_WEBHOOK` hoặc `WEB_API` |

Nếu message là root, `rootThreadTs` có thể bằng `messageTs`. Nếu message là reply, giữ timestamp của reply và timestamp gốc của thread theo nhu cầu nghiệp vụ. Trước khi gọi `chat.update` hoặc gửi reply, xác nhận `channelId`, `messageTs` và installation thuộc cùng ngữ cảnh.

Không dùng thời gian hệ thống như `Instant.now()` để thay cho Slack `ts`. Thời điểm ứng dụng bắt đầu gửi, thời điểm nhận HTTP response và timestamp Slack gán cho message là các mốc khác nhau. Độ trễ mạng, queue và các message đồng thời làm cho phép suy đoán này có thể trỏ nhầm message.

## 7. Xử lý timeout và retry khi không có timestamp

Không có timestamp trong response cũng làm việc xử lý timeout trở nên quan trọng. Nếu ứng dụng gửi request nhưng kết nối bị timeout trước khi nhận response, có hai khả năng: Slack chưa nhận request, hoặc Slack đã nhận và đăng message nhưng response không tới được ứng dụng. Trong trường hợp thứ hai, retry mù có thể tạo message trùng.

Nên phân loại tình huống:

- **HTTP 200 và body `ok`:** đánh dấu request được Slack chấp nhận; không có `ts` để lưu.
- **HTTP 429:** tôn trọng `Retry-After` nếu response cung cấp, đặt retry có giới hạn và không gửi dồn dập.
- **HTTP 5xx hoặc lỗi mạng:** áp dụng backoff có jitter và giới hạn số lần thử; với timeout không rõ kết quả, ghi trạng thái `UNKNOWN` để có thể đối soát trước khi gửi lại.
- **HTTP 4xx do payload hoặc URL:** sửa cấu hình hoặc payload; không retry vô hạn một lỗi không thể tự hồi phục.
- **Webhook bị thu hồi hoặc không hợp lệ:** xử lý như lỗi credential/destination, cập nhật secret hoặc cấu hình theo quy trình quản trị.

Một outbox nội bộ với `eventId` duy nhất giúp tránh ứng dụng tạo nhiều job gửi cho cùng một sự kiện nghiệp vụ. Tuy nhiên, outbox không tự làm cho Incoming Webhook idempotent ở phía Slack. Khi kết quả một lần gửi không rõ, cần đối soát bằng correlation key hoặc chuyển sang quy trình xử lý thủ công trước khi retry nếu duplicate gây ảnh hưởng đáng kể.

## 8. Chọn phương thức gửi theo nhu cầu timestamp

| Nhu cầu | Incoming Webhook | Slack Web API `chat.postMessage` |
|---|---|---|
| Gửi thông báo cố định tới một đích đã cấu hình | Phù hợp | Phù hợp |
| Chỉ cần biết Slack đã chấp nhận request | Phù hợp | Phù hợp |
| Lấy `channel` và `ts` ngay từ response | Không hỗ trợ trong response chuẩn | Có |
| Tạo message gốc rồi lưu để reply/update | Cần tra cứu bổ sung | Phù hợp trực tiếp |
| Reply vào thread đã biết `thread_ts` | Có thể gửi nếu webhook và payload hỗ trợ | Có |
| Cần gọi nhiều phương thức API hoặc quản lý message | Hạn chế | Phù hợp hơn |

Nếu ứng dụng chỉ gửi cảnh báo độc lập, không cần cập nhật hoặc liên kết message sau đó, Incoming Webhook vẫn là lựa chọn gọn. Nếu nghiệp vụ cần thread, update, permalink hoặc lưu message reference chính xác, dùng Web API để tạo message gốc và nhận `ts` ngay trong response.

## 9. Checklist triển khai

Trước khi phát hành luồng gửi thông báo, xác nhận các điểm sau:

1. Kiểm tra thành công dựa trên HTTP status và body response theo hợp đồng webhook.
2. Không tìm hoặc parse `ts` từ body `ok`; response chuẩn không chứa timestamp message.
3. Ghi nhận trạng thái `ACCEPTED_BY_SLACK` riêng với trạng thái người dùng đã đọc hoặc xác nhận.
4. Lưu destination key và workspace/channel đã cấu hình ở phía ứng dụng; không trông chờ webhook response trả channel ID.
5. Nếu cần timestamp ngay, gửi message gốc bằng `chat.postMessage` và lưu `channel` cùng `ts`.
6. Nếu tra cứu history hoặc nhận Events API để lấy timestamp, dùng correlation key, kiểm tra quyền và xử lý kết quả không duy nhất.
7. Chỉ dùng `thread_ts` đã biết và thuộc đúng conversation; không tự tạo timestamp từ đồng hồ hệ thống.
8. Phân loại lỗi, tôn trọng `Retry-After`, giới hạn retry và xử lý trạng thái timeout không rõ kết quả để giảm message trùng.
9. Che webhook URL và nội dung nhạy cảm trong log; không đưa credential vào exception hoặc telemetry.
10. Kiểm thử trường hợp thành công, lỗi HTTP, timeout sau khi gửi, message trùng, tra cứu không tìm thấy và thread sai conversation.

Incoming Webhook phù hợp với thông báo gửi đi đơn giản, nhưng response chuẩn chỉ cho biết Slack đã chấp nhận request. Khi ứng dụng cần định danh message mới bằng timestamp để theo dõi hoặc tạo luồng thread tiếp theo, hãy thiết kế lấy timestamp qua Web API hoặc một cơ chế đối chiếu có kiểm soát.
