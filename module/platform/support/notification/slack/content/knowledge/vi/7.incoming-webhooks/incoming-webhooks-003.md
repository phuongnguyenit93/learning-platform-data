# Tạo payload text và Block Kit cho webhook

Incoming Webhook nhận một HTTP POST chứa JSON payload. Payload đơn giản có thể chỉ gồm trường `text`; khi cần trình bày cảnh báo rõ ràng hơn, ứng dụng có thể gửi thêm mảng `blocks` theo cấu trúc Block Kit. Trong ứng dụng Java/Spring, nên tạo payload từ dữ liệu nghiệp vụ đã được chuẩn hóa, giữ nội dung dự phòng dễ hiểu và kiểm tra dữ liệu động trước khi gửi.

Incoming Webhook thích hợp cho luồng gửi một chiều tới channel đã gắn với webhook. Ứng dụng chịu trách nhiệm tạo nội dung và gửi request; webhook không cung cấp đầy đủ khả năng quản lý thông điệp như Slack Web API. Vì vậy, thiết kế payload cần tính đến nội dung sẽ hiển thị ngay khi gửi và thông tin người nhận cần đọc được mà không phải thực hiện thêm thao tác.

```mermaid
flowchart TD
    A[Su kien nghiep vu] --> B[Notification formatter]
    B --> C[Chuan hoa du lieu dong]
    C --> D[Tao fallback text]
    C --> E[Tao Block Kit blocks]
    D --> F[JSON payload]
    E --> F
    F --> G[HTTP POST webhook URL]
    G --> H[Slack channel da cau hinh]
    H --> I[Hien thi thong diep]
    G --> J[HTTP status va response]
```

## 1. Cấu trúc payload Incoming Webhook

Payload được gửi dưới dạng JSON. Trường `text` chứa nội dung văn bản của thông điệp. Trường `blocks` là mảng các Block Kit block để tạo bố cục có cấu trúc. Có thể gửi chỉ `text` cho thông báo ngắn hoặc kết hợp `text` và `blocks` cho cảnh báo cần phân cấp thông tin.

Ví dụ payload tối giản:

```json
{
  "text": "Tác vụ đồng bộ khách hàng đã hoàn tất."
}
```

Slack hiển thị nội dung `text` trong channel được cấu hình cho webhook. Với thông báo vận hành, câu văn nên nêu rõ sự kiện và đối tượng liên quan. Một thông điệp như “Có lỗi xảy ra” thiếu ngữ cảnh; “Tác vụ đồng bộ khách hàng thất bại ở production” giúp người nhận hiểu nhanh vấn đề hơn.

Khi dùng Block Kit, payload có thể có dạng:

```json
{
  "text": "Thanh toán PAY-1042 thất bại trong production. Mức độ: High. Mở trang giao dịch để kiểm tra.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Thanh toán thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "plain_text", "text": "Payment\nPAY-1042" },
        { "type": "plain_text", "text": "Order\nORD-8821" },
        { "type": "plain_text", "text": "Environment\nproduction" },
        { "type": "plain_text", "text": "Severity\nHigh" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Cổng thanh toán từ chối yêu cầu. Kiểm tra trạng thái giao dịch trước khi thử lại."
      }
    }
  ]
}
```

Trường `text` ở cấp payload là nội dung dự phòng quan trọng. Hãy viết nó sao cho người nhận vẫn hiểu thông báo khi giao diện không hiển thị đầy đủ block. Trình đọc màn hình cũng có thể ưu tiên đọc trường `text` này thay vì lần lượt đọc toàn bộ block; vì vậy nội dung dự phòng nên chứa sự kiện, đối tượng và mức độ chính, không chỉ là một câu chung chung như “Có thông báo mới”.

Không đưa các trường không được Slack hỗ trợ vào payload với kỳ vọng Slack sẽ tự hiểu. Cấu trúc block và text object cần tuân theo Block Kit. Nên tạo payload qua formatter riêng để các quy tắc hiển thị được kiểm thử độc lập với logic nghiệp vụ.

## 2. Viết nội dung `text` ngắn gọn và có thể hành động

Một thông báo vận hành nên trả lời nhanh các câu hỏi: điều gì đã xảy ra, đối tượng nào bị ảnh hưởng, môi trường nào liên quan và người nhận cần làm gì tiếp theo. Với cảnh báo cần xử lý, hãy ưu tiên:

- Tên sự kiện hoặc trạng thái, ví dụ `Payment failed` hay `Deployment completed`.
- Mã đối tượng để tra cứu, ví dụ `PAY-1042` hoặc `INC-2081`.
- Môi trường hoặc service, ví dụ `production` và `customer-sync`.
- Mức độ nghiêm trọng nếu chính sách cảnh báo có phân cấp.
- Hướng xử lý hoặc liên kết tới trang chi tiết trong ứng dụng.

Ví dụ nội dung tốt hơn:

```text
[HIGH] Payment PAY-1042 failed in production. Check the transaction details before retrying.
```

Không nên đưa toàn bộ stack trace, request body, dữ liệu cá nhân hoặc thông tin thanh toán vào `text`. Hãy đưa một mã tham chiếu và liên kết nội bộ tới trang có phân quyền để người trực xem chi tiết. Nội dung ngắn cũng giúp channel dễ quét và giảm nguy cơ cảnh báo quan trọng bị chìm giữa các đoạn văn dài.

Không dùng mức độ `critical` cho mọi lỗi. Nếu mọi thông báo đều được đánh dấu khẩn cấp, người nhận sẽ khó phân biệt sự cố cần hành động ngay với thông tin trạng thái thông thường. Hãy để mức độ phản ánh chính sách nghiệp vụ và quy tắc định tuyến.

## 3. Sử dụng định dạng văn bản của Slack

Slack hỗ trợ cú pháp định dạng riêng trong nội dung thông điệp. Trong Block Kit, text object có thể dùng `plain_text` hoặc `mrkdwn` tùy mục đích.

| Kiểu text object | Cách hiển thị | Khi nên dùng |
|---|---|---|
| `plain_text` | Hiển thị văn bản, không diễn giải cú pháp mrkdwn | Mã giao dịch, tên service, dữ liệu người dùng, nhãn ngắn |
| `mrkdwn` | Diễn giải cú pháp định dạng của Slack | Nhấn mạnh, liên kết, danh sách hoặc mention đã được kiểm soát |

Ví dụ `mrkdwn`:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Payment:* PAY-1042\n*Environment:* `production`\n*Status:* :warning: Failed"
  }
}
```

Slack mrkdwn không hoàn toàn giống Markdown của GitHub. Không giả định mọi cú pháp Markdown đều được hỗ trợ giống nhau. Hãy kiểm tra cú pháp Slack dành cho liên kết, mention và định dạng nếu thông điệp phụ thuộc vào chúng.

Trong `mrkdwn`, các ký tự `&`, `<` và `>` có ý nghĩa đặc biệt. Khi chèn dữ liệu động không tin cậy vào đoạn mrkdwn, cần escape chúng thành `&amp;`, `&lt;` và `&gt;` để ngăn dữ liệu biến thành cú pháp mention hoặc liên kết ngoài ý muốn. Dữ liệu không cần định dạng nên đặt trong `plain_text` để tránh phải diễn giải cú pháp.

Không nối trực tiếp nội dung do người dùng nhập vào chuỗi mrkdwn. Một chuỗi chứa cú pháp mention như `<!here>` hoặc `<@U...>` có thể tạo ping. Nếu cần mention một người hoặc nhóm, chỉ sinh cú pháp từ ID đã được xác minh và cho phép trong chính sách ứng dụng.

## 4. Chọn Block Kit block theo mục đích

Block Kit giúp chia thông điệp thành các phần dễ đọc. Một số block thường dùng trong cảnh báo:

| Block | Công dụng | Lưu ý |
|---|---|---|
| `header` | Tiêu đề nổi bật | Text object của header dùng `plain_text` |
| `section` | Nội dung chính hoặc các trường dữ liệu | Có thể dùng `text`, `fields` và accessory phù hợp |
| `context` | Metadata ngắn như service, môi trường hoặc thời điểm | Giữ nội dung ngắn, ít quan trọng hơn phần chính |
| `divider` | Tách các nhóm thông tin | Dùng khi thông điệp có nhiều phần |
| `actions` | Nhóm nút hoặc phần tử thao tác | Nút URL điều hướng; tương tác cần cấu hình Slack app riêng |

Không cần dùng mọi block trong mỗi thông báo. Một cảnh báo chỉ có tiêu đề, hai trường dữ liệu và mô tả ngắn thường dễ đọc hơn một payload dài với nhiều phần trang trí.

### Header và section

`header` phù hợp cho tiêu đề ngắn, ví dụ “Tác vụ nền thất bại”. Phần chi tiết nên đặt trong `section` để người nhận nhìn thấy mã đối tượng, service và trạng thái.

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Tác vụ nền thất bại"
  }
}
```

Một `section` có thể dùng `fields` để xếp các cặp nhãn/giá trị:

```json
{
  "type": "section",
  "fields": [
    { "type": "mrkdwn", "text": "*Service*\ncustomer-sync" },
    { "type": "mrkdwn", "text": "*Environment*\nproduction" },
    { "type": "mrkdwn", "text": "*Run ID*\nSYNC-2026-0412" },
    { "type": "mrkdwn", "text": "*Severity*\nHigh" }
  ]
}
```

Mỗi field nên ngắn và độc lập để người nhận dễ so sánh. Nội dung dài hoặc giải thích nguyên nhân nên đặt trong một `section` riêng thay vì nhồi vào fields.

### Context và divider

`context` phù hợp cho thông tin phụ như tên hệ thống phát cảnh báo hoặc thời điểm xảy ra. `divider` tạo khoảng tách giữa phần nhận diện và phần hướng dẫn xử lý.

```json
{
  "type": "context",
  "elements": [
    { "type": "mrkdwn", "text": "support-notification · production" },
    { "type": "mrkdwn", "text": "Occurred at: 2026-12-13 09:45 UTC" }
  ]
}
```

Thời gian trong ví dụ chỉ minh họa định dạng. Ứng dụng nên chuyển timestamp sang múi giờ phù hợp với người trực hoặc ghi rõ múi giờ, tránh để người nhận đoán thời điểm.

### Actions và liên kết xử lý

Nếu muốn người nhận mở trang chi tiết, có thể dùng button có `url`. Nút URL điều hướng trình duyệt tới đích; nó không tự tạo callback về ứng dụng.

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở giao dịch"
      },
      "url": "https://app.example.com/payments/PAY-1042",
      "action_id": "open_payment_details"
    }
  ]
}
```

Chỉ tạo URL từ route do ứng dụng kiểm soát và dữ liệu định danh đã xác thực. Không đưa URL tùy ý từ người dùng vào button. Nếu cần nút thực hiện hành động trong Slack như xác nhận hoặc phân công, phải cấu hình Interactivity & Shortcuts cho Slack app và xử lý payload tương tác ở endpoint bảo mật. Incoming Webhook tự nó chỉ gửi thông điệp; nó không cung cấp endpoint nhận callback cho button action.

## 5. Payload Block Kit hoàn chỉnh cho cảnh báo

Ví dụ sau kết hợp fallback text, header, các trường thông tin, mô tả nguyên nhân, context và nút mở trang giao dịch:

```json
{
  "text": "[HIGH] Thanh toán PAY-1042 thất bại trong production. Kiểm tra trạng thái giao dịch trước khi thử lại.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Thanh toán thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Payment*\nPAY-1042" },
        { "type": "mrkdwn", "text": "*Order*\nORD-8821" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Severity*\nHigh" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Cổng thanh toán từ chối yêu cầu. Kiểm tra trạng thái giao dịch trước khi gửi lại để tránh xử lý trùng."
      }
    },
    {
      "type": "divider"
    },
    {
      "type": "context",
      "elements": [
        { "type": "mrkdwn", "text": "payment-service · production" }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": { "type": "plain_text", "text": "Mở giao dịch" },
          "url": "https://app.example.com/payments/PAY-1042",
          "action_id": "open_payment_details"
        }
      ]
    }
  ]
}
```

Trong hệ thống thật, các mã `PAY-1042`, `ORD-8821` và URL phải được tạo từ dữ liệu đã xác thực. Đường dẫn trong ví dụ dùng domain minh họa; thay bằng domain ứng dụng đã được phê duyệt. Kiểm tra giới hạn số block và độ dài text theo tài liệu Block Kit trước khi tạo payload có nội dung lớn.

## 6. Tạo payload bằng Java và Spring

Có thể dùng `Map` và `List` để dựng JSON payload khi cấu trúc còn nhỏ. `RestClient` của Spring có thể serialize map thành JSON qua message converter được cấu hình.

```java
import java.util.List;
import java.util.Map;

public class PaymentSlackPayloadFactory {
    public Map<String, Object> create(PaymentFailed event) {
        String fallback = "[HIGH] Thanh toán " + event.paymentId()
            + " thất bại trong " + event.environment()
            + ". Kiểm tra giao dịch trước khi thử lại.";

        List<Map<String, Object>> blocks = List.of(
            Map.of(
                "type", "header",
                "text", Map.of(
                    "type", "plain_text",
                    "text", "Thanh toán thất bại"
                )
            ),
            Map.of(
                "type", "section",
                "fields", List.of(
                    Map.of("type", "mrkdwn", "text", "*Payment*\n" + event.paymentId()),
                    Map.of("type", "mrkdwn", "text", "*Order*\n" + event.orderId()),
                    Map.of("type", "mrkdwn", "text", "*Environment*\n" + event.environment()),
                    Map.of("type", "mrkdwn", "text", "*Severity*\nHigh")
                )
            ),
            Map.of(
                "type", "section",
                "text", Map.of(
                    "type", "mrkdwn",
                    "text", "Reason: " + escapeMrkdwn(event.reason())
                )
            )
        );

        return Map.of("text", fallback, "blocks", blocks);
    }

    private String escapeMrkdwn(String value) {
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Thứ tự escape là quan trọng: thay `&` trước để không escape lại các entity vừa tạo. Nếu một trường được đưa vào `plain_text`, không cần escape cú pháp mrkdwn; tuy vậy vẫn nên giới hạn độ dài và loại bỏ ký tự điều khiển không phù hợp. Ví dụ factory chỉ minh họa cách dựng payload; trong mã thật, cần kiểm tra `event.reason()` không null và áp dụng chính sách che dữ liệu trước khi đưa vào Slack.

Mô hình sự kiện dùng trong ví dụ:

```java
public record PaymentFailed(
    String paymentId,
    String orderId,
    String environment,
    String reason
) {}
```

Với payload lớn hoặc có nhiều loại thông báo, nên tạo các DTO riêng cho `Block`, `TextObject`, `SectionBlock` và `ButtonElement`. DTO có kiểu giúp compiler hỗ trợ refactor, dễ tái sử dụng và giảm lỗi sai tên field. Dù dùng DTO hay map, JSON cuối cùng vẫn phải tuân theo schema Block Kit.

### Gửi payload tới webhook URL

Webhook URL là thông tin xác thực vì người có URL có thể gửi thông điệp tới channel được cấu hình. Nạp URL từ secret manager hoặc cấu hình môi trường, không commit URL vào Git và không ghi đầy đủ URL vào log.

Có thể bind URL vào một record cấu hình Spring Boot:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.slack")
public record SlackWebhookProperties(String webhookUrl) {}
```

Đăng ký record này bằng `@EnableConfigurationProperties(SlackWebhookProperties.class)` hoặc cơ chế scan configuration properties của ứng dụng.

Ví dụ service dùng Spring `RestClient`:

```java
import java.net.URI;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class SlackWebhookSender {
    private final RestClient restClient;
    private final URI webhookUri;

    public SlackWebhookSender(RestClient.Builder builder, SlackWebhookProperties properties) {
        this.restClient = builder.build();
        this.webhookUri = URI.create(properties.webhookUrl());
    }

    public String send(Map<String, Object> payload) {
        return restClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .body(String.class);
    }
}
```

`SlackWebhookProperties` là cấu hình ứng dụng chứa URL lấy từ secret, ví dụ được nạp qua `SLACK_WEBHOOK_URL`. Trong production, cần cấu hình connect timeout, response timeout và xử lý status code tại HTTP client phù hợp với phiên bản Spring đang dùng. `RestClient.retrieve()` mặc định phát sinh exception với HTTP 4xx/5xx; lớp tích hợp cần bắt và phân loại lỗi ở tầng gửi, đồng thời loại bỏ URL bí mật khỏi thông tin lỗi được log.

Incoming Webhook thường trả body `ok` khi request được chấp nhận. Hãy kiểm tra cả HTTP status và body theo contract đang dùng. Webhook không trả `channel` và `ts` như `chat.postMessage`; nếu ứng dụng cần lưu timestamp để trả lời thread, cập nhật hoặc xóa thông điệp, cần chọn Web API hoặc thiết kế cơ chế tra cứu phù hợp.

## 7. Tách formatter khỏi logic nghiệp vụ

Không nên xây dựng chuỗi JSON hoặc Block Kit ngay trong event listener. Listener nên gọi một formatter có trách nhiệm chuyển dữ liệu nghiệp vụ thành payload Slack. Cách này giúp cùng một sự kiện có thể được gửi qua Incoming Webhook hoặc một adapter khác mà không làm lẫn logic nghiệp vụ với chi tiết trình bày.

Một cấu trúc đơn giản:

```java
public interface SlackPayloadFactory<T> {
    Map<String, Object> create(T event);
}

public class PaymentFailedHandler {
    private final SlackPayloadFactory<PaymentFailed> payloadFactory;
    private final SlackWebhookSender sender;

    public PaymentFailedHandler(
        SlackPayloadFactory<PaymentFailed> payloadFactory,
        SlackWebhookSender sender
    ) {
        this.payloadFactory = payloadFactory;
        this.sender = sender;
    }

    public void handle(PaymentFailed event) {
        Map<String, Object> payload = payloadFactory.create(event);
        sender.send(payload);
    }
}
```

Trong hệ thống có hàng đợi, handler có thể lưu yêu cầu gửi trước rồi để worker thực hiện HTTP request. Khi đó, formatter nên thuần hoặc có kết quả xác định từ cùng một event, còn worker quản lý retry, trạng thái giao nhận và chống xử lý lặp. Không để một lần retry tạo ra payload khác nhau chỉ vì formatter lấy thời gian hiện tại hoặc dữ liệu biến động ở mỗi lần gọi.

## 8. Những giới hạn cần hiểu khi dùng Incoming Webhook

Incoming Webhook là cơ chế gửi một chiều tới đích đã cấu hình. Điều này ảnh hưởng trực tiếp tới cách thiết kế payload và quy trình vận hành.

| Nhu cầu | Incoming Webhook | Hướng xử lý |
|---|---|---|
| Gửi text hoặc Block Kit | Có | POST JSON payload |
| Gửi tới channel gắn với webhook | Có | Dùng đúng webhook URL đã cấu hình |
| Chọn channel động cho từng event | Không phải cơ chế định tuyến tổng quát | Dùng Web API `chat.postMessage` với channel ID |
| Nhận timestamp của thông điệp mới | Không có response giàu metadata như Web API | Dùng Web API nếu cần lưu `ts` |
| Cập nhật hoặc xóa thông điệp | Không hỗ trợ đầy đủ qua webhook đơn thuần | Dùng Web API với quyền phù hợp |
| Xử lý callback từ button action | Không do webhook gửi tự cung cấp | Cấu hình Slack app Interactivity và endpoint xử lý |

Không giả định có thể đổi channel bằng cách thêm trường `channel` vào JSON. Webhook URL đã được gắn với cấu hình đích khi tạo. Nếu một ứng dụng cần gửi cùng một loại cảnh báo tới nhiều channel cố định, có thể cấu hình nhiều webhook và chọn URL bằng recipient key đã được allowlist. Nếu cần định tuyến linh hoạt, quản lý thread hoặc cập nhật message, dùng Web API sẽ phù hợp hơn.

## 9. Kiểm tra payload và xử lý lỗi

Payload cần được kiểm tra trước khi gửi. Những lỗi phổ biến gồm JSON không hợp lệ, block thiếu trường bắt buộc, text object sai kiểu, URL không hợp lệ hoặc nội dung vượt giới hạn của Slack.

Nên xác nhận các điều sau:

- Payload serialize được thành JSON hợp lệ.
- `text` dự phòng có nội dung có nghĩa và không chứa bí mật.
- Mỗi block có `type` hợp lệ và các trường phù hợp với loại block.
- `header` dùng text object hợp lệ; `section` có ít nhất phần nội dung cần thiết.
- `mrkdwn` đã escape dữ liệu động không tin cậy.
- URL được tạo từ domain và route được phép.
- Không có mention ngoài ý muốn hoặc dữ liệu nhạy cảm.
- Tổng số block và độ dài từng text nằm trong giới hạn Block Kit hiện hành.

Incoming Webhook có thể trả lỗi HTTP hoặc response body mô tả nguyên nhân. Hãy phân biệt lỗi payload/cấu hình với lỗi tạm thời:

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Payload | JSON sai, block không hợp lệ, nội dung vượt giới hạn | Sửa formatter; không retry nguyên payload lỗi |
| URL hoặc đích nhận | Webhook không hợp lệ, channel đã archive hoặc URL bị thu hồi | Kiểm tra cấu hình và tạo/cập nhật secret theo quy trình |
| Quyền/chính sách | Workspace chặn thao tác hoặc chính sách không cho phép | Chuyển cho quản trị viên xử lý |
| Rate limit | HTTP 429 | Tôn trọng `Retry-After` nếu được cung cấp |
| Lỗi tạm thời | HTTP 5xx, timeout hoặc lỗi mạng | Retry có giới hạn với backoff và jitter |

Không retry vô hạn một payload bị từ chối vì cấu trúc sai. Với timeout, Slack có thể đã nhận thông điệp nhưng response không về tới ứng dụng; gửi lại có thể tạo thông điệp trùng. Hãy ghi nhận trạng thái chưa xác định, dùng event ID để deduplicate trong hệ thống và áp dụng quy trình đối soát trước khi phát lại.

## 10. Giữ thông báo dễ đọc và không gây nhiễu

Block Kit không tự làm cho thông báo hữu ích. Một payload có nhiều block, emoji và button vẫn có thể gây nhiễu nếu không giúp người nhận quyết định hành động. Hãy dùng bố cục phù hợp với mức độ khẩn cấp:

- Cảnh báo cần xử lý ngay: tiêu đề rõ, mã đối tượng, môi trường, nguyên nhân ngắn và liên kết xử lý.
- Thông báo trạng thái: một câu text hoặc một section ngắn.
- Báo cáo tổng hợp: nhóm dữ liệu theo service hoặc khoảng thời gian, tránh một message cho mỗi bản ghi nhỏ.
- Sự kiện lặp lại: gộp theo khóa như service, environment và error code nếu chính sách cho phép.

Không dùng mention `@here` hoặc `@channel` theo mặc định. Chỉ tạo mention khi có chính sách rõ ràng và sự kiện thật sự cần thu hút người trực. Với dữ liệu ít khẩn cấp, có thể gửi digest định kỳ thay vì phát từng message.

Tránh đưa quá nhiều chi tiết kỹ thuật lên channel. Stack trace đầy đủ, request/response body hoặc dữ liệu cá nhân nên nằm trong hệ thống log có kiểm soát truy cập. Thông điệp Slack nên chứa mã tương quan và liên kết tới nơi tra cứu.

## 11. Kiểm thử formatter và payload

Formatter nên được kiểm thử như một thành phần độc lập. Có thể kiểm tra map trước khi serialize, hoặc serialize thành JSON rồi xác minh cấu trúc bằng Jackson.

**Unit test cho text:** xác nhận fallback chứa tên sự kiện, mã đối tượng, môi trường và mức độ cần thiết; xác nhận không chứa token hoặc dữ liệu nhạy cảm.

**Unit test cho Block Kit:** xác nhận thứ tự block, loại block, text object và button URL đúng; kiểm tra block không được tạo khi dữ liệu tùy chọn không có.

**Test escape:** đưa vào reason chứa `&`, `<`, `>`, chuỗi giống mention hoặc link; xác nhận dữ liệu không thể tạo mention ngoài ý muốn trong `mrkdwn`.

**Test payload serialization:** serialize thành JSON hợp lệ, deserialize lại hoặc kiểm tra các trường bắt buộc; xác nhận không có giá trị null làm hỏng `Map.of` hoặc JSON.

**HTTP test cho sender:** dùng HTTP server giả hoặc mock HTTP client để kiểm tra POST, content type, body, timeout và phản hồi lỗi. Không gọi webhook production trong unit test.

**Integration test:** dùng webhook và channel thử nghiệm riêng để xác nhận message hiển thị đúng. Không gửi thông tin khách hàng hoặc dữ liệu thật trong payload test.

Một số kịch bản kiểm thử:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Chỉ có `text` | Slack nhận thông điệp văn bản đơn giản |
| Có `text` và `blocks` | Hiển thị bố cục và nội dung dự phòng có nghĩa |
| Reason chứa ký tự đặc biệt | Dữ liệu được escape trong mrkdwn |
| URL không thuộc domain cho phép | Formatter từ chối hoặc bỏ nút URL |
| Block thiếu trường bắt buộc | Test phát hiện trước khi gửi |
| HTTP 429 | Sender chờ theo `Retry-After` trước khi retry |
| Timeout sau khi POST | Trạng thái được đánh dấu chưa xác định, tránh retry mù |
| Webhook URL bị thu hồi | Lỗi cấu hình được ghi nhận, không retry vô hạn |

## 12. Ví dụ tổng hợp: cảnh báo tác vụ đồng bộ thất bại

Giả sử ứng dụng có sự kiện `CustomerSyncFailed` gồm mã lần chạy, môi trường, service, nguyên nhân và đường dẫn tới trang theo dõi. Formatter tạo fallback text ngắn: `[HIGH] Customer sync failed in production. Run SYNC-2026-0412 needs review.` Sau đó tạo Block Kit gồm header “Đồng bộ khách hàng thất bại”, các fields cho run ID, service và environment, một section mô tả nguyên nhân đã được escape, và button URL mở trang theo dõi.

Worker lấy webhook URL từ secret manager, gửi payload JSON qua HTTP POST và ghi nhận kết quả. Nếu Slack trả `ok`, worker đánh dấu lần gửi thành công. Nếu payload bị từ chối, nhóm phát triển sửa formatter và phát lại theo event ID. Nếu nhận 429, worker tôn trọng `Retry-After`; nếu timeout làm kết quả chưa rõ, hệ thống đánh dấu trạng thái chưa xác định để đối soát trước khi gửi lại.

Vì webhook URL gắn với channel đã cấu hình, thông báo sẽ đến đúng channel của webhook. Nếu nhóm trực thay đổi channel, người vận hành cần cập nhật webhook hoặc chọn một webhook khác qua recipient key được quản lý. Nếu yêu cầu cần chọn channel động, reply trong thread hoặc cập nhật thông điệp sau khi incident được giải quyết, hãy chuyển luồng đó sang Slack Web API.

Một payload tốt kết hợp nội dung dự phòng có ý nghĩa, block phù hợp với thông tin cần quét nhanh và dữ liệu động đã được kiểm soát. Khi formatter được tách riêng và có kiểm thử, hệ thống Java/Spring có thể thay đổi cách trình bày cảnh báo mà không làm rối logic nghiệp vụ hoặc khiến channel nhận quá nhiều thông báo khó hành động.
