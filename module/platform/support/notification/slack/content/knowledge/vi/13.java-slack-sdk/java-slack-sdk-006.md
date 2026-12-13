# Payload, WebhookResponse và gửi Incoming Webhook

Slack Java SDK cung cấp cách gửi Incoming Webhook trực tiếp từ Java thông qua `Slack.send(...)`. Ứng dụng có thể truyền payload dưới dạng JSON string hoặc dùng lớp `Payload` để tạo nội dung có kiểu dữ liệu rõ ràng. Kết quả trả về là `WebhookResponse`, chứa HTTP status, reason phrase và body dạng văn bản thuần. Nắm rõ ba thành phần này giúp ứng dụng gửi đúng payload, đọc đúng kết quả và phân loại lỗi phù hợp.

Incoming Webhook là cơ chế gửi một chiều đến channel đã gắn với URL. Khi gửi bằng webhook, ứng dụng không cần bot token cho request đó; URL webhook chính là credential cần bảo vệ. Java SDK thực hiện HTTP POST với payload. Nếu cần chọn channel động, đọc lịch sử, cập nhật/xóa message hoặc quản lý message bằng Web API, hãy dùng `MethodsClient` với token và scope tương ứng.

## 1. Thêm Slack Java SDK vào dự án

Incoming Webhook được hỗ trợ trong module `slack-api-client`. Slack Java SDK dùng được với OpenJDK 8 trở lên; hãy chọn phiên bản tương thích với JDK và Spring Boot của dự án, rồi pin phiên bản rõ ràng trong dependency management.

Ví dụ Maven:

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>1.56.0</version>
</dependency>
```

Ví dụ Gradle:

```kotlin
dependencies {
    implementation("com.slack.api:slack-api-client:1.56.0")
}
```

Phiên bản `1.56.0` là ví dụ theo trang cài đặt/reference của Slack Java SDK tại thời điểm biên soạn. Trước khi nâng cấp, kiểm tra release notes và Javadoc của phiên bản đang dùng. Không trộn các module Slack SDK ở nhiều phiên bản khác nhau trong cùng ứng dụng.

Các import chính khi gửi webhook:

```java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;
```

## 2. Khởi tạo `Slack` và lấy webhook URL từ cấu hình

`Slack.getInstance()` tạo facade của SDK. Từ đối tượng này, ứng dụng gọi `send(webhookUrl, payload)` để gửi thông báo. Có thể tái sử dụng instance `Slack` trong ứng dụng thay vì tạo mới cho từng message.

Webhook URL được Slack tạo khi app được cài vào workspace và một channel được chọn. URL có dạng HTTPS dưới domain Slack và gắn với đích nhận đã cấu hình. Không hard-code URL vào mã nguồn, file cấu hình được commit hoặc Docker image.

Ví dụ `application.yml` chỉ tham chiếu biến môi trường:

```yaml
slack:
  webhook:
    url: ${SLACK_WEBHOOK_URL}
```

Trong môi trường triển khai, `SLACK_WEBHOOK_URL` cần được cấp từ secret manager hoặc cơ chế secret của nền tảng. Không in URL ra log, exception, metric label hay trang quản trị. Nếu URL bị lộ, người khác có thể gửi nội dung vào channel đã liên kết; hãy thu hồi/tạo lại URL theo quy trình của Slack.

Webhook URL khác với bot token. Không cần gắn `Authorization: Bearer xoxb-...` vào lời gọi webhook; URL đã mang thông tin xác thực. Cũng không dùng webhook URL như endpoint nhận Events API.

## 3. Gửi payload dưới dạng JSON string

Cách trực tiếp nhất là truyền JSON string cho `Slack.send`:

```java
Slack slack = Slack.getInstance();
String webhookUrl = System.getenv("SLACK_WEBHOOK_URL");

String payloadJson = "{\"text\":\"Build hoàn tất.\"}";
WebhookResponse response = slack.send(webhookUrl, payloadJson);
```

Cách này gần giống việc tự gửi HTTP POST với `Content-Type: application/json`. Nó hữu ích khi payload đã được tạo bởi một serializer hoặc được lưu dưới dạng JSON hợp lệ.

Không nối dữ liệu động trực tiếp vào chuỗi JSON. Ví dụ, nếu `message` có dấu ngoặc kép, dấu gạch chéo ngược hoặc ký tự xuống dòng, JSON tự ghép có thể bị sai định dạng hoặc thay đổi nội dung. Khi có dữ liệu động, ưu tiên `Payload` builder hoặc JSON serializer đã được cấu hình.

Nếu buộc phải gửi chuỗi JSON, hãy serialize object bằng thư viện JSON thay vì tự escape thủ công. Đồng thời validate schema payload trước khi gọi Slack.

## 4. Dùng `Payload` builder

Slack Java SDK có lớp `Payload` để biểu diễn nội dung Incoming Webhook. Cách này rõ ràng hơn so với việc tự tạo JSON string và giúp SDK serialize các trường thành JSON.

Ví dụ tối giản:

```java
Slack slack = Slack.getInstance();
String webhookUrl = System.getenv("SLACK_WEBHOOK_URL");

Payload payload = Payload.builder()
    .text("Build billing-service đã hoàn tất.")
    .build();

WebhookResponse response = slack.send(webhookUrl, payload);
```

Payload có thể chứa nội dung text, Block Kit blocks và các tùy chọn message được hỗ trợ bởi schema Incoming Webhook. Dùng builder giúp tránh lỗi cú pháp JSON, nhưng không tự kiểm tra mọi quy tắc hiển thị hoặc quyền truy cập channel.

### Dùng helper `WebhookPayloads.payload(...)`

Nếu muốn tạo payload ngay tại chỗ, SDK cung cấp helper tĩnh `payload(...)`:

```java
import static com.slack.api.webhook.WebhookPayloads.payload;

WebhookResponse response = slack.send(
    webhookUrl,
    payload(p -> p.text("Build billing-service đã hoàn tất."))
);
```

Helper nhận lambda cấu hình builder và trả về `Payload`. Cách này phù hợp với sender nhỏ hoặc khi payload được tạo theo từng loại sự kiện.

## 5. Kết hợp `Payload` với Block Kit

Incoming Webhook có thể gửi Block Kit giống các cơ chế message khác. Trong Java SDK, dùng các helper để dựng block thay vì ghép JSON thủ công.

```java
import static com.slack.api.webhook.WebhookPayloads.payload;
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;
import static com.slack.api.model.block.element.BlockElements.*;

Payload payload = payload(p -> p
    .text("Slack không hiển thị được bố cục cảnh báo này.")
    .blocks(asBlocks(
        section(s -> s.text(markdownText("*Cảnh báo triển khai*"))),
        divider(),
        section(s -> s.fields(asSectionFields(
            markdownText("*Dịch vụ*\nbilling-service"),
            markdownText("*Môi trường*\nproduction"),
            markdownText("*Phiên bản*\n2.8.1"),
            markdownText("*Kết quả*\nThành công")
        )))
    ))
);

WebhookResponse response = slack.send(webhookUrl, payload);
```

Các helper `section`, `divider`, `markdownText`, `asBlocks` và `asSectionFields` tạo các model Block Kit có kiểu. Tên helper và cấu trúc builder có thể thay đổi theo phiên bản SDK; đối chiếu Javadoc của dependency đã pin khi IDE không nhận ra một method.

Khi có `blocks`, nên đặt `text` dự phòng ngắn gọn để notification và screen reader vẫn có nội dung hữu ích nếu client không render đầy đủ bố cục. Trường `text` nên tóm tắt sự kiện và hành động cần làm, không chỉ ghi “xem blocks”.

## 6. `WebhookResponse` chứa gì?

Khác với response của Slack Web API, Incoming Webhook trả về HTTP response với body dạng văn bản thuần. `WebhookResponse` của Java SDK cung cấp các thành phần:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `code` | HTTP status code | `200`, `400`, `403`, `404`, `429`, `500` |
| `message` | HTTP reason phrase | `OK`, `Not Found`, `Bad Request` |
| `body` | Nội dung phản hồi dạng text | `ok`, `invalid_payload`, `no_team` |

Khi gửi thành công, ví dụ thường gặp là `WebhookResponse(code=200, message=OK, body=ok)`. Khi URL không hợp lệ hoặc workspace không tồn tại, có thể nhận `404 Not Found` với body `no_team`.

Không tìm `isOk()` hoặc `getError()` như trên một số response model của Web API. Với `WebhookResponse`, hãy kiểm tra HTTP status và body. Body thường là một mã text ngắn, không phải JSON object có trường `ok` và `error`.

Ví dụ kiểm tra kết quả:

```java
WebhookResponse response = slack.send(webhookUrl, payload);

if (response.getCode() == 200 && "ok".equalsIgnoreCase(response.getBody())) {
    // Slack đã chấp nhận thông báo ở mức webhook.
} else {
    // Phân loại theo HTTP status và response body.
    throw new IllegalStateException(
        "Slack webhook failed: HTTP " + response.getCode()
            + " " + response.getMessage()
            + " (" + response.getBody() + ")"
    );
}
```

Đoạn code minh họa các getter `getCode()`, `getMessage()` và `getBody()` của response model. Nếu phiên bản SDK trong dự án dùng API khác, hãy kiểm tra Javadoc tương ứng.

HTTP 200 và body `ok` chỉ xác nhận Slack đã nhận request webhook thành công. Nó không chứng minh người trong channel đã đọc, đã hiểu hoặc đã xử lý thông báo.

## 7. Phân biệt lỗi HTTP với lỗi kết nối

`Slack.send(...)` có thể trả về `WebhookResponse` chứa HTTP status lỗi, hoặc ném `IOException` khi request không thể hoàn tất do vấn đề kết nối.

| Kết quả | Ví dụ | Ý nghĩa | Cách xử lý |
|---|---|---|---|
| HTTP 200, body `ok` | `200 OK / ok` | Slack chấp nhận thông báo | Ghi nhận trạng thái accepted |
| HTTP 400 | `invalid_payload`, `no_text` | Payload sai hoặc thiếu nội dung bắt buộc | Sửa payload, không retry nguyên trạng |
| HTTP 403 | `action_prohibited`, `posting_to_general_channel_denied` | Chính sách workspace chặn gửi | Chuyển cho admin/owner kiểm tra chính sách |
| HTTP 404 | `no_team`, `no_service`, `no_service_id` | URL/workspace/webhook không hợp lệ hoặc đã bị thu hồi | Kiểm tra secret và cấu hình webhook |
| HTTP 429 | Rate limit | Gửi quá nhanh | Tôn trọng `Retry-After` nếu có, backoff và giới hạn retry |
| HTTP 5xx | Lỗi phía dịch vụ | Có thể là lỗi tạm thời | Retry có giới hạn và jitter; cân nhắc khả năng gửi trùng |
| `IOException` | Timeout, DNS hoặc lỗi socket | Không nhận được kết quả HTTP đáng tin cậy | Ghi trạng thái chưa xác định và xử lý retry có kiểm soát |

Một số body lỗi phổ biến khác gồm `channel_is_archived`, `invalid_token`, `no_active_hooks`, `no_service`, `team_disabled`, `too_many_attachments`, `user_not_found` và `channel_not_found`. Mã lỗi cụ thể và HTTP status có thể thay đổi theo nguyên nhân; hãy giữ lại status/body để phân loại nhưng không ghi webhook URL vào log.

Không coi mọi exception là lỗi có thể retry. `invalid_payload`, `no_text`, URL bị thu hồi hoặc chính sách chặn là lỗi cần sửa cấu hình/nội dung. Retry nguyên trạng chỉ làm tăng lưu lượng và không giải quyết nguyên nhân.

## 8. Xử lý `IOException`, timeout và nguy cơ gửi trùng

Nếu request timeout sau khi ứng dụng đã gửi body, Slack có thể đã nhận và đăng message nhưng client không nhận được response. Ứng dụng không thể kết luận chắc chắn rằng message chưa được gửi. Retry ngay có thể tạo thông báo trùng.

Với các thông báo có thể retry, hãy:

1. Gắn correlation ID hoặc mã sự kiện vào nội dung/message metadata nội bộ để hỗ trợ đối soát.
2. Ghi trạng thái gửi như `PENDING`, `ACCEPTED`, `FAILED` hoặc `UNKNOWN`.
3. Retry có giới hạn với backoff và jitter đối với lỗi mạng tạm thời hoặc HTTP 5xx.
4. Với HTTP 429, chờ theo `Retry-After` nếu response cung cấp header đó.
5. Không retry lỗi payload, URL, quyền hoặc chính sách cho đến khi nguyên nhân được sửa.
6. Với sự kiện nghiêm trọng, lưu bản ghi nguồn trong database/queue và có cơ chế đối soát; không coi webhook là hàng đợi bền vững.

Incoming Webhook không cung cấp idempotency key chung để Slack tự loại bỏ hai request giống nhau. Deduplication ở ứng dụng giúp tránh worker gửi cùng một job nhiều lần, nhưng không thể loại bỏ hoàn toàn trường hợp timeout sau khi Slack đã đăng message mà response bị mất. Cần chấp nhận và xử lý trạng thái `UNKNOWN` trong thiết kế vận hành.

## 9. Tổ chức sender trong Spring

Trong Spring, nên gom URL và Slack client vào bean dùng chung. URL được nạp từ secret manager/biến môi trường; service nghiệp vụ chỉ truyền payload cần gửi.

Ví dụ cấu hình đơn giản:

```java
@Configuration
public class SlackWebhookConfiguration {

    @Bean
    Slack slackClient() {
        return Slack.getInstance();
    }
}
```

Properties có thể bind từ cấu hình Spring:

```java
@ConfigurationProperties(prefix = "slack.webhook")
@Validated
public class SlackWebhookProperties {
    @NotBlank
    private String url;

    public String getUrl() { return url; }
    public void setUrl(String url) { this.url = url; }
}
```

Sender dùng `Payload` builder và kiểm tra `WebhookResponse`:

```java
@Service
public class SlackWebhookSender {
    private final Slack slack;
    private final SlackWebhookProperties properties;

    public SlackWebhookSender(
            Slack slack,
            SlackWebhookProperties properties) {
        this.slack = slack;
        this.properties = properties;
    }

    public void sendText(String message) throws IOException {
        Payload payload = Payload.builder()
            .text(message)
            .build();

        WebhookResponse response = slack.send(properties.getUrl(), payload);

        if (response.getCode() != 200
                || !"ok".equalsIgnoreCase(response.getBody())) {
            throw new IllegalStateException(
                "Slack webhook rejected the request: HTTP "
                    + response.getCode() + " " + response.getBody());
        }
    }
}
```

Đăng ký `@ConfigurationProperties` bằng `@EnableConfigurationProperties` hoặc `@ConfigurationPropertiesScan` theo cấu trúc Spring Boot của dự án. Trong production, có thể trả về một result object thay vì ném exception chung để caller phân loại retryable/permanent failure. Không đưa `properties.getUrl()` vào log hoặc exception.

Nếu có nhiều webhook URL cho nhiều môi trường/đích, tạo mapping có tên như `deployment`, `support` hoặc `security` và chỉ cho phép sender chọn các key đã cấu hình. Không nhận URL tùy ý từ request bên ngoài.

## 10. Khi nào dùng `Payload`, khi nào dùng chuỗi JSON?

| Tình huống | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Tin nhắn text đơn giản | `Payload.builder().text(...).build()` | Rõ ràng, không phải tự escape JSON |
| Nội dung có Block Kit | `Payload` + typed block helpers | Dễ tái sử dụng và ít lỗi cấu trúc |
| Payload được tạo bởi hệ thống template | Deserialize bằng JSON mapper hoặc truyền JSON string đã validate | Giữ được cấu trúc do template sinh |
| Dữ liệu động từ người dùng | `Payload` builder hoặc JSON serializer | Tránh phá JSON do ký tự đặc biệt |
| Cần kiểm soát raw payload hoàn toàn | JSON string đã serialize/validate | Hữu ích khi SDK model chưa hỗ trợ trường cần thiết |

Ưu tiên object model cho code ứng dụng thông thường. Raw JSON phù hợp khi có lý do cụ thể, nhưng phải validate schema và không nối chuỗi dữ liệu chưa tin cậy.

## 11. Kiểm thử sender và response

Nên kiểm tra cả payload trước khi gửi và cách sender diễn giải `WebhookResponse`:

- Payload text đơn giản được serialize thành JSON hợp lệ.
- Payload có ký tự Unicode, dấu ngoặc kép, xuống dòng, backslash và dữ liệu động không làm hỏng JSON.
- Block Kit payload có fallback text phù hợp.
- HTTP 200/body `ok` được đánh dấu accepted.
- HTTP 400/body `invalid_payload` được đánh dấu lỗi không retry.
- HTTP 403/body `action_prohibited` được chuyển sang xử lý chính sách.
- HTTP 404/body `no_service` hoặc `no_team` được xử lý như URL/installation lỗi.
- HTTP 429 tôn trọng `Retry-After` nếu có.
- HTTP 5xx và `IOException` dùng retry có giới hạn, không lặp vô hạn.
- Timeout sau khi gửi được đánh dấu `UNKNOWN` để tránh retry mù quáng.
- URL webhook không xuất hiện trong log, trace, exception hoặc test snapshot.
- Integration test gửi vào workspace/channel sandbox và xác nhận đúng đích cùng nội dung.

Có thể bọc lời gọi `Slack.send` sau một interface như `WebhookTransport` để unit test sender mà không gọi Slack thật. Integration test nên dùng webhook riêng của workspace thử nghiệm; không dùng channel production để thử payload sai hoặc retry.

## 12. Quy trình gửi hoàn chỉnh

```mermaid
sequenceDiagram
    participant App as Spring service
    participant SDK as Slack Java SDK
    participant Slack as Slack Incoming Webhook
    App->>App: Tạo Payload và lấy URL từ secret config
    App->>SDK: send(webhookUrl, payload)
    SDK->>Slack: HTTPS POST JSON
    Slack-->>SDK: HTTP status + plain-text body
    SDK-->>App: WebhookResponse
    App->>App: Kiểm tra code/body và ghi trạng thái
```

Ứng dụng chỉ đánh dấu `ACCEPTED` khi nhận response thành công theo hợp đồng webhook. Nếu nhận response lỗi, lưu mã lỗi đã chuẩn hóa và xác định cần sửa payload, secret, quyền hay chờ retry. Nếu có lỗi kết nối khiến kết quả không rõ, ghi `UNKNOWN` để đối soát.

## 13. Quy tắc cần ghi nhớ

`Payload` là mô hình Java để xây dựng JSON gửi đi; `WebhookResponse` là kết quả HTTP trả về từ Incoming Webhook. Dùng `Slack.getInstance().send(webhookUrl, payload)` để gửi, ưu tiên builder thay vì nối JSON thủ công, kiểm tra HTTP code và body dạng text, đồng thời bắt `IOException` cho lỗi kết nối.

Webhook URL là bí mật và gắn với một đích gửi đã cấu hình. HTTP 200/body `ok` chỉ xác nhận Slack chấp nhận request, không xác nhận người nhận đã đọc. Phân loại lỗi theo status/body, retry có giới hạn, tránh retry lỗi cấu hình và xử lý timeout như trạng thái chưa xác định để hạn chế message trùng.

## Tài liệu tham khảo

- [Slack Java SDK: Incoming Webhooks](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)
- [Slack Java SDK: API Client Installation](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-client-setup/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [Slack: Sending messages using Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
