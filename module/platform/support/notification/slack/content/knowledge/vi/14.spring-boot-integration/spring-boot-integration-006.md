# Tạo template thông báo từ dữ liệu nghiệp vụ

Trong ứng dụng Java/Spring, thông báo Slack nên được tạo từ dữ liệu nghiệp vụ đã được chuẩn hóa thay vì ghép chuỗi ngay tại controller hoặc nơi phát sinh sự kiện. Một template tốt biến dữ liệu như mã đơn hàng, trạng thái thanh toán, số tiền, thời điểm và người phụ trách thành message dễ đọc, nhất quán và có thể kiểm thử.

Với hệ thống thông báo Slack, luồng phù hợp là: nhận sự kiện nghiệp vụ, chuyển thành notification model, chọn template theo loại sự kiện và ngôn ngữ, render nội dung, sau đó chuyển kết quả thành payload Web API hoặc Block Kit. Cách tổ chức này giúp thay đổi cách trình bày mà không phải sửa logic thanh toán, hỗ trợ hoặc vận hành.

## 1. Tách dữ liệu nghiệp vụ khỏi nội dung Slack

Giả sử hệ thống thanh toán phát sinh sự kiện giao dịch thất bại. Sự kiện có thể chứa transaction ID, mã khách hàng nội bộ, số tiền, tiền tệ, thời điểm và mã lỗi. Không nên để service thanh toán tự tạo Slack JSON hoặc biết tên channel.

Thay vào đó, tách thành các lớp:

- **Business event:** dữ liệu gốc mô tả điều đã xảy ra.
- **Notification model:** dữ liệu đã chọn lọc, chuẩn hóa và phù hợp với người nhận.
- **Template:** quy định nội dung, thứ tự thông tin, nhãn và cách định dạng.
- **Renderer:** thay dữ liệu vào template và tạo text/blocks.
- **Slack adapter:** ánh xạ nội dung thành ChatPostMessageRequest, chọn đích đã được định tuyến và gửi.

~~~mermaid
flowchart LR
    A["Business event"] --> B["Notification mapper"]
    B --> C["Notification model"]
    C --> D["Template resolver"]
    D --> E["Template renderer"]
    E --> F["Text + Block Kit"]
    F --> G["Slack adapter"]
    G --> H["Slack Web API"]
~~~

Ví dụ, service thanh toán chỉ phát ra PaymentFailedEvent. Thành phần thông báo quyết định đây là cảnh báo mức cao, chọn template payment-failed, định dạng số tiền và thời gian, rồi gửi tới destination key payment-alerts.

## 2. Xác định notification model

Notification model chỉ nên chứa các trường cần thiết để người nhận hiểu sự kiện và hành động. Tránh truyền nguyên entity JPA hoặc toàn bộ request HTTP vào template; các object đó thường có nhiều trường nội bộ, quan hệ lazy và dữ liệu không nên gửi ra Slack.

Ví dụ DTO cho cảnh báo thanh toán:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record PaymentFailedEvent(
    String eventId,
    String transactionId,
    BigDecimal amount,
    String currency,
    Instant occurredAt,
    String reasonCode,
    String serviceName,
    String environment
) {}

public record PaymentAlertModel(
    String eventId,
    String transactionReference,
    String amountText,
    String occurredAtText,
    String reason,
    String serviceName,
    String environment,
    String severity,
    String dashboardUrl
) {}
~~~

Mapper chuyển sự kiện thành model hiển thị:

~~~java
import java.text.NumberFormat;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class PaymentAlertMapper {
    private final Locale locale;
    private final ZoneId zoneId;

    public PaymentAlertMapper(Locale locale, ZoneId zoneId) {
        this.locale = locale;
        this.zoneId = zoneId;
    }

    public PaymentAlertModel toModel(PaymentFailedEvent event) {
        NumberFormat money = NumberFormat.getCurrencyInstance(locale);
        money.setCurrency(java.util.Currency.getInstance(event.currency()));

        DateTimeFormatter timeFormat = DateTimeFormatter
            .ofPattern("dd/MM/yyyy HH:mm:ss z", locale)
            .withZone(zoneId);

        return new PaymentAlertModel(
            event.eventId(),
            event.transactionId(),
            money.format(event.amount()),
            timeFormat.format(event.occurredAt()),
            describeReason(event.reasonCode()),
            event.serviceName(),
            event.environment(),
            "Cao",
            buildDashboardUrl(event.eventId())
        );
    }

    private String describeReason(String code) {
        return switch (code) {
            case "INSUFFICIENT_FUNDS" -> "Không đủ số dư";
            case "GATEWAY_TIMEOUT" -> "Cổng thanh toán hết thời gian chờ";
            default -> "Không xử lý được giao dịch";
        };
    }

    private String buildDashboardUrl(String eventId) {
        return "https://ops.example.com/payments/events/" + eventId;
    }
}
~~~

Đây là ví dụ minh họa; trong ứng dụng thực tế, kiểm tra mã tiền tệ hợp lệ, validate event ID trước khi đưa vào URL và lấy domain dashboard từ cấu hình đã được kiểm soát. Không dùng dữ liệu do người dùng nhập trực tiếp để tạo host hoặc URL đích.

## 3. Template là hợp đồng trình bày

Template mô tả cách trình bày một loại thông báo, không chứa logic nghiệp vụ phức tạp. Nó nên xác định:

- Tiêu đề message.
- Mức độ và trạng thái.
- Các trường dữ liệu được phép hiển thị.
- Nội dung dự phòng ở trường text.
- Cấu trúc Block Kit nếu cần.
- Liên kết hoặc hành động dành cho người nhận.
- Ngôn ngữ và định dạng theo locale.

Ví dụ template văn bản, dùng cú pháp placeholder minh họa:

~~~text
[{{severity}}] {{serviceName}}: giao dịch thanh toán thất bại
Mã giao dịch: {{transactionReference}}
Số tiền: {{amountText}}
Thời điểm: {{occurredAtText}}
Nguyên nhân: {{reason}}
Môi trường: {{environment}}
Sự kiện: {{eventId}}
~~~

Đây là mẫu minh họa cú pháp. Nếu dùng một template engine như FreeMarker hoặc Thymeleaf, hãy cấu hình engine chỉ render các template được ứng dụng tin cậy và không cho template thực thi biểu thức tùy ý từ dữ liệu bên ngoài. Với số lượng template nhỏ, Java method hoặc text block cũng có thể đủ; không cần thêm template engine chỉ để thay vài trường.

Không đặt channel ID, bot token hoặc webhook URL trong template. Đích gửi là chính sách định tuyến của ứng dụng, còn template chỉ chịu trách nhiệm nội dung.

## 4. Chọn cách triển khai template

Có ba cách thường gặp:

| Cách | Phù hợp khi | Lưu ý |
|---|---|---|
| Java method hoặc text block | Ít template, cấu trúc ổn định, code được review cùng ứng dụng | Dễ refactor và kiểm tra kiểu dữ liệu |
| Template file trong resources | Nội dung cần tách khỏi Java và có nhiều mẫu | Cần quản lý encoding, phiên bản và lỗi render |
| Template engine như FreeMarker | Có nhiều biến thể, điều kiện trình bày và người phụ trách nội dung riêng | Giữ logic nghiệp vụ ngoài template, kiểm soát quyền render |

Với ứng dụng mới, hãy bắt đầu từ cách đơn giản nhất đáp ứng được số lượng mẫu. Khi nội dung tăng lên, có thể chuyển phần văn bản sang resource file hoặc template engine mà không thay đổi business event và notification model.

Một interface nội bộ có thể định nghĩa hợp đồng:

~~~java
public interface SlackNotificationTemplate<T> {
    String templateKey();
    RenderedSlackMessage render(T model, Locale locale);
}

public record RenderedSlackMessage(
    String fallbackText,
    java.util.List<com.slack.api.model.block.LayoutBlock> blocks
) {}
~~~

Mỗi template nhận một kiểu model rõ ràng và trả về nội dung đã render. Nếu một template cần dữ liệu không có trong model, hãy bổ sung qua mapper thay vì truy vấn database bên trong template.

## 5. Tạo template bằng Java text block

Với một message văn bản đơn giản, Java text block giúp giữ xuống dòng và làm nội dung dễ đọc:

~~~java
public final class PaymentAlertTextTemplate {
    private PaymentAlertTextTemplate() {}

    public static String render(PaymentAlertModel model) {
        return """
            [%s] %s: giao dịch thanh toán thất bại
            Mã giao dịch: %s
            Số tiền: %s
            Thời điểm: %s
            Nguyên nhân: %s
            Môi trường: %s
            Sự kiện: %s
            """.formatted(
                model.severity(),
                model.serviceName(),
                model.transactionReference(),
                model.amountText(),
                model.occurredAtText(),
                model.reason(),
                model.environment(),
                model.eventId()
            ).strip();
    }
}
~~~

String.formatted phù hợp khi template đơn giản và các placeholder đã biết. Tránh nối chuỗi từ nhiều lớp vì dễ làm mất nhãn, xuống dòng hoặc thứ tự trường. Nếu dữ liệu có thể chứa ký tự định dạng Slack, cần xử lý an toàn trước khi đưa vào nội dung mrkdwn.

## 6. Tạo Block Kit từ cùng notification model

Một notification model có thể tạo cả text fallback và Block Kit. Hai dạng này phải thể hiện cùng một sự kiện; không để text nói giao dịch thất bại trong khi block hiển thị trạng thái thành công.

Ví dụ dùng Slack Java SDK:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.header;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.Blocks.context;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

public class PaymentAlertBlockTemplate {
    public RenderedSlackMessage render(PaymentAlertModel model) {
        String fallback = "[%s] %s: giao dịch %s thất bại. Số tiền %s. "
            .formatted(
                model.severity(),
                model.serviceName(),
                model.transactionReference(),
                model.amountText()
            )
            + "Nguyên nhân: " + model.reason()
            + ". Sự kiện: " + model.eventId();

        List<LayoutBlock> blocks = asBlocks(
            header(h -> h.text(plainText(
                "Thanh toán thất bại - " + model.serviceName()
            ))),
            section(s -> s.text(markdownText(
                "*Mức độ:* " + escapeSlackMrkdwn(model.severity())
                    + "\n*Trạng thái:* Thất bại"
                    + "\n*Mã giao dịch:* "
                    + escapeSlackMrkdwn(model.transactionReference())
                    + "\n*Số tiền:* " + escapeSlackMrkdwn(model.amountText())
                    + "\n*Thời điểm:* " + escapeSlackMrkdwn(model.occurredAtText())
                    + "\n*Nguyên nhân:* " + escapeSlackMrkdwn(model.reason())
            ))),
            context(c -> c.elements(List.of(
                plainText("Môi trường: " + model.environment()),
                plainText("Sự kiện: " + model.eventId())
            )))
        );

        return new RenderedSlackMessage(fallback, blocks);
    }

    private static String escapeSlackMrkdwn(String value) {
        return value == null ? "" : value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
~~~

Các helper Block Kit minh họa theo Java Slack SDK; xác nhận tên builder và kiểu composition với phiên bản SDK đã pin trong dự án. Trong ví dụ, dữ liệu động đưa vào mrkdwn được escape các ký tự đặc biệt của Slack. Nếu không cần định dạng, ưu tiên plain_text cho dữ liệu động để giảm nguy cơ cú pháp do đầu vào điều khiển.

Không tự ghép link Slack mrkdwn từ URL do người dùng cung cấp. Với URL dashboard, validate scheme và host theo allowlist trước khi tạo button hoặc link.

## 7. Định dạng số tiền, thời gian và locale

Dữ liệu nghiệp vụ thường cần định dạng trước khi hiển thị. Không để mỗi template tự định dạng theo một cách khác nhau.

- **Số tiền:** dùng NumberFormat với Locale và Currency phù hợp; không nối số với ký hiệu tiền tệ bằng chuỗi tùy ý.
- **Thời gian:** lưu thời điểm nghiệp vụ dưới dạng Instant hoặc kiểu thời gian có múi giờ, rồi chuyển sang ZoneId đã chọn cho nhóm người nhận.
- **Số lượng và tỷ lệ:** hiển thị đơn vị rõ ràng, ví dụ 18%, 250 giao dịch hoặc 3,2 giây.
- **Locale:** chọn ngôn ngữ theo cấu hình workspace, nhóm nhận hoặc preference đã được lưu; không suy đoán từ nội dung event.

Ví dụ cùng một số tiền có thể được trình bày khác nhau theo locale. Cần thống nhất quy ước giữa template và hệ thống nguồn, đặc biệt khi nhiều quốc gia hoặc tiền tệ cùng xuất hiện trong một channel. Nếu message có nhiều currency, luôn ghi mã tiền tệ để tránh nhầm lẫn.

Múi giờ cần được quy định rõ. Nếu cảnh báo được đọc bởi nhóm vận hành ở nhiều quốc gia, có thể hiển thị UTC hoặc cả UTC và giờ địa phương của nhóm trực. Không bỏ timezone khỏi timestamp của sự cố.

## 8. Xử lý dữ liệu thiếu và dữ liệu không hợp lệ

Template không nên thất bại chỉ vì một trường tùy chọn bị null. Xác định trường bắt buộc và cách thể hiện khi thiếu:

| Trường | Khi thiếu | Cách xử lý |
|---|---|---|
| Event ID | Không thể truy vết | Từ chối tạo cảnh báo hoặc tạo mã tương quan ở lớp nghiệp vụ |
| Service name | Không biết nguồn phát sinh | Dùng tên dịch vụ từ cấu hình đã xác thực |
| Amount/currency | Không phải mọi sự kiện đều có số tiền | Bỏ dòng số tiền hoặc ghi “Không áp dụng” |
| Occurred at | Thiếu thời điểm sự kiện | Dùng thời điểm nhận sự kiện và ghi rõ đó là thời điểm nhận |
| Reason code | Không ánh xạ được | Dùng mô tả chung, giữ mã lỗi đã làm sạch nếu cần |
| Dashboard URL | Không có trang chi tiết | Bỏ button/link, giữ event ID để tra cứu |

Không biến null thành chuỗi "null" trong message. Mapper nên chuẩn hóa dữ liệu trước khi gọi renderer và áp dụng validation cho trường bắt buộc.

Nếu event chứa số tiền âm, currency code không hợp lệ hoặc thời gian không thể parse, xử lý lỗi ở mapper và ghi nhận sự kiện cần kiểm tra. Đừng âm thầm hiển thị giá trị mặc định sai như 0 VND, vì người nhận có thể hiểu nhầm dữ liệu.

## 9. An toàn khi đưa dữ liệu nghiệp vụ vào Slack mrkdwn

Slack mrkdwn có cú pháp riêng cho in đậm, liên kết, mention và các ký tự đặc biệt. Dữ liệu do người dùng nhập hoặc lấy từ hệ thống bên ngoài có thể vô tình hoặc cố ý tạo cú pháp không mong muốn.

Các quy tắc:

- Escape &, < và > trong giá trị động trước khi đưa vào Slack mrkdwn.
- Ưu tiên plain_text cho tên, mã hoặc mô tả không cần định dạng.
- Chỉ tạo mention từ Slack user ID đã được xác minh và được chính sách cho phép.
- Không cho phép event payload quyết định channel, username, icon hoặc URL đích.
- Validate URL theo scheme/host allowlist trước khi gắn vào button.
- Loại bỏ hoặc che dữ liệu nhạy cảm như access token, mật khẩu, thông tin thẻ và dữ liệu cá nhân không cần thiết.

Ví dụ, nếu transaction reference chứa chuỗi giống cú pháp mention, không đưa nguyên văn vào mrkdwn. Dùng plain_text hoặc escape trước khi render. Một template không được biến nội dung do người dùng nhập thành một lệnh mention tới người khác.

## 10. Đăng ký và chọn template trong Spring Boot

Có thể để Spring quản lý các template như bean và chọn theo template key. Ví dụ:

~~~java
import org.springframework.stereotype.Component;
import java.util.Map;

@Component
public class SlackTemplateRegistry {
    private final Map<String, SlackNotificationTemplate<?>> templates;

    public SlackTemplateRegistry(
            java.util.List<SlackNotificationTemplate<?>> templateList) {
        this.templates = templateList.stream().collect(
            java.util.stream.Collectors.toUnmodifiableMap(
                SlackNotificationTemplate::templateKey,
                template -> template
            )
        );
    }

    public SlackNotificationTemplate<?> get(String key) {
        SlackNotificationTemplate<?> template = templates.get(key);
        if (template == null) {
            throw new IllegalArgumentException(
                "Unknown Slack template key: " + key
            );
        }
        return template;
    }
}
~~~

Trong ứng dụng thực tế, generic model cần được xử lý qua một dispatcher có kiểu cụ thể hoặc một interface không generic ở ranh giới registry. Không ép kiểu tùy tiện từ Object; map template key với event type trong cấu hình hoặc code và kiểm tra tương thích trước khi render.

Nếu template được lưu trong resources/templates, đặt tên rõ như slack/payment-failed.ftl hoặc slack/support-updated.ftl. Chỉ load template từ classpath hoặc kho template đã được tin cậy. Không cho người dùng upload template có thể thực thi biểu thức hoặc truy cập bean Spring.

## 11. Cấu hình template và đích gửi tách biệt

Spring Boot có thể dùng @ConfigurationProperties để quản lý locale mặc định, timezone, URL dashboard và destination key:

~~~yaml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    default-locale: vi-VN
    zone-id: Asia/Ho_Chi_Minh
    dashboard-base-url: https://ops.example.com
    destinations:
      payment-alerts: ${SLACK_PAYMENT_CHANNEL_ID:}
      support-alerts: ${SLACK_SUPPORT_CHANNEL_ID:}
~~~

Các giá trị channel ID được lấy từ biến môi trường hoặc cấu hình an toàn theo môi trường. Không đặt token hoặc webhook URL trong template. Tách:

- **Template key** chọn cách viết message, ví dụ payment-failed.
- **Destination key** chọn nơi nhận, ví dụ payment-alerts.
- **Credential** xác định app/workspace và quyền gửi.

Ba loại cấu hình này không nên thay thế cho nhau. Cùng một template có thể gửi tới channel khác nhau theo môi trường, còn cùng một channel có thể nhận nhiều template khác nhau.

## 12. Kết nối renderer với Slack adapter

Sau khi render, adapter tạo request model và gửi bằng MethodsClient. Phần gửi không nên biết chi tiết event gốc; nó chỉ nhận payload đã hoàn chỉnh và destination đã được xác minh.

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackNotificationSender {
    private final MethodsClient methods;

    public SlackNotificationSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String channelId, RenderedSlackMessage rendered)
            throws java.io.IOException, com.slack.api.methods.SlackApiException {
        ChatPostMessageRequest request = ChatPostMessageRequest.builder()
            .channel(channelId)
            .text(rendered.fallbackText())
            .blocks(rendered.blocks())
            .unfurlLinks(false)
            .unfurlMedia(false)
            .build();

        ChatPostMessageResponse response = methods.chatPostMessage(request);
        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack rejected notification: " + response.getError()
            );
        }
        return response.getTs();
    }
}
~~~

Trước khi gọi sender, router phải ánh xạ destination key sang channel ID thuộc đúng workspace. Kiểm tra isOk() và trường error; HTTP 200 không đảm bảo Web API đã chấp nhận message. Nếu response thành công, lưu channel và ts khi cần cập nhật cùng thread.

## 13. Quản lý phiên bản và thay đổi template

Template là một phần của hành vi sản phẩm. Thay đổi nhãn, trường dữ liệu hoặc liên kết có thể ảnh hưởng tới người nhận và quy trình xử lý sự cố. Hãy review thay đổi template cùng code:

- Đặt tên template key ổn định và mô tả mục đích.
- Ghi nhận phiên bản hoặc revision khi cần điều tra message đã gửi theo mẫu nào.
- Giữ tương thích với notification model hoặc version hóa model khi thay đổi cấu trúc.
- Không xóa trường bắt buộc mà worker hoặc báo cáo cũ vẫn cần.
- Kiểm thử mẫu với dữ liệu thật đã được làm sạch và dữ liệu biên.
- Xem trước text fallback và blocks trước khi bật ở production.

Nếu thay đổi nội dung quan trọng, thử ở workspace sandbox trước. Tránh cập nhật template trực tiếp trong môi trường production mà không có lịch sử và khả năng quay lại.

## 14. Kiểm thử template từ dữ liệu nghiệp vụ

Kiểm thử nên bao phủ mapper, renderer và payload cuối:

1. Sự kiện thanh toán thất bại tạo đúng notification model.
2. Số tiền được định dạng đúng currency và locale.
3. Thời gian hiển thị đúng timezone và có nhãn múi giờ.
4. Trường tùy chọn null không tạo chuỗi "null" hoặc làm renderer lỗi.
5. Reason code chưa biết có mô tả dự phòng an toàn.
6. Text fallback và Block Kit mô tả cùng một trạng thái.
7. Dữ liệu có &, <, > hoặc cú pháp mention không làm thay đổi ý nghĩa mrkdwn.
8. URL dashboard chỉ thuộc host được allowlist.
9. Template key không tồn tại tạo lỗi cấu hình rõ ràng.
10. Destination key không tồn tại bị từ chối trước khi gọi Slack.
11. Payload đáp ứng giới hạn độ dài và Block Kit.
12. Log không chứa token hoặc dữ liệu nghiệp vụ nhạy cảm.

Ví dụ unit test cho template text:

~~~java
@Test
void rendersPaymentFailureWithBusinessContext() {
    PaymentAlertModel model = new PaymentAlertModel(
        "evt-42",
        "txn-9001",
        "1.250.000 ₫",
        "13/12/2026 10:30:00 ICT",
        "Không đủ số dư",
        "payment-api",
        "production",
        "Cao",
        "https://ops.example.com/payments/events/evt-42"
    );

    String text = PaymentAlertTextTemplate.render(model);

    assertTrue(text.contains("txn-9001"));
    assertTrue(text.contains("1.250.000"));
    assertTrue(text.contains("Không đủ số dư"));
    assertTrue(text.contains("production"));
}
~~~

Test kiểm tra kết quả render mà không gọi Slack thật. Kiểm thử tích hợp gửi message chỉ nên chạy trong workspace và channel sandbox với dữ liệu giả lập.

## 15. Checklist trước khi đưa template vào production

- [ ] Business event được ánh xạ sang notification model nhỏ và rõ kiểu dữ liệu.
- [ ] Entity JPA và request HTTP không được truyền thẳng vào template.
- [ ] Template chỉ chịu trách nhiệm trình bày, không chứa logic nghiệp vụ hoặc định tuyến.
- [ ] Text fallback và Block Kit cùng mô tả một sự kiện.
- [ ] Số tiền, thời gian, locale và timezone được định dạng nhất quán.
- [ ] Trường thiếu có quy tắc xử lý rõ ràng.
- [ ] Dữ liệu động được escape hoặc dùng plain_text khi phù hợp.
- [ ] URL, mention và destination được kiểm tra theo allowlist.
- [ ] Template key, destination key và credential được quản lý riêng.
- [ ] Có unit test cho mapper, renderer, dữ liệu biên và payload.
- [ ] Đã xem trước template trong workspace sandbox trước khi bật production.
- [ ] Log không chứa token hoặc dữ liệu nghiệp vụ nhạy cảm.

Tạo template từ dữ liệu nghiệp vụ giúp thông báo Slack nhất quán và dễ thay đổi. Hãy chuẩn hóa event thành model hiển thị, render bằng template có kiểm soát, rồi giao payload đã hoàn chỉnh cho Slack adapter để định tuyến và gửi.
