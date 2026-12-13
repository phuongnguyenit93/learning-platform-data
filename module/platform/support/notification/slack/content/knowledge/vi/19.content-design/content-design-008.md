# Ngôn ngữ, múi giờ và dữ liệu được phép hiển thị cho từng người nhận

Một thông báo Slack chỉ hữu ích khi người nhận hiểu đúng nội dung và có đủ quyền để xem dữ liệu bên trong. Cùng một sự kiện nghiệp vụ có thể cần cách diễn đạt khác nhau theo ngôn ngữ, múi giờ và vai trò của từng nhóm nhận. Ví dụ, nhóm trực ở Việt Nam cần thời điểm theo giờ địa phương, nhóm ở Mỹ cần giờ của họ; đội vận hành có thể cần mã sự cố và liên kết dashboard, trong khi channel hỗ trợ chỉ nên thấy mã yêu cầu đã che thông tin khách hàng.

Trong hệ thống Java/Spring, hãy xác định **ngữ cảnh người nhận** trước khi render message. Ngữ cảnh này chọn locale, timezone, audience policy và tập trường được phép hiển thị. Renderer dùng những quyết định đó để tạo text hoặc Block Kit; Slack adapter chỉ gửi payload tới đích đã được định tuyến. Cách làm này giúp thông báo nhất quán và tránh để template tự quyết định quyền truy cập dữ liệu.

## 1. Mỗi lần gửi cần có ngữ cảnh người nhận

Không nên để renderer chỉ nhận một business event rồi tự đoán ngôn ngữ, múi giờ hoặc mức độ chi tiết cần hiển thị. Hãy tạo một đối tượng mô tả người nhận hoặc nhóm người nhận:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Workspace | Thông báo thuộc Slack workspace nào? |
| Destination | Gửi tới channel, thread hay DM nào đã được cho phép? |
| Audience | Người nhận là nhóm trực, hỗ trợ, quản lý hay nhóm kỹ thuật? |
| Locale | Nhãn và nội dung dùng ngôn ngữ nào? |
| Time zone | Timestamp được trình bày theo múi giờ nào? |
| Allowed fields | Nhóm này được xem những trường dữ liệu nào? |
| Mention policy | Có được mention user hoặc nhóm hay không? |

Ví dụ, cùng một sự kiện **PaymentFailed** có thể tạo hai bản trình bày:

- Channel vận hành nhận mức độ, dịch vụ, thời điểm, mã sự kiện và liên kết dashboard.
- Nhóm hỗ trợ nhận mã tham chiếu đã che, trạng thái xử lý và hướng dẫn liên hệ; không nhận số thẻ, thông tin xác thực hoặc dữ liệu thanh toán đầy đủ.

Ngữ cảnh phải được lấy từ cấu hình và danh tính đã xác thực của ứng dụng. Không nhận **locale**, **timeZone**, **channelId** hoặc danh sách trường nhạy cảm tùy ý từ request công khai rồi dùng trực tiếp để gửi Slack.

## 2. Chọn ngôn ngữ theo thứ tự ưu tiên rõ ràng

Một chính sách locale dễ vận hành nên có thứ tự ưu tiên:

1. Preference ngôn ngữ do người dùng đã chọn và lưu trong ứng dụng.
2. Preference của nhóm nhận hoặc audience đã được quản trị.
3. Locale mặc định của workspace hoặc destination.
4. Locale mặc định của ứng dụng.

Nếu không xác định được locale hợp lệ, dùng fallback đã cấu hình, ví dụ **vi-VN**. Không dựa vào locale mặc định của JVM hoặc máy chủ vì cùng một ứng dụng có thể chạy trên nhiều máy với cấu hình khác nhau.

Không suy đoán ngôn ngữ từ tên, email, địa chỉ IP hoặc vị trí địa lý. Ngôn ngữ giao diện của Slack cũng không nhất thiết là ngôn ngữ mà người nhận muốn dùng cho cảnh báo vận hành. Hãy dùng preference được người dùng hoặc quản trị viên chủ động chọn.

### Locale không phải timezone

**Locale** quyết định cách định dạng ngôn ngữ, số và tiền tệ. Nó không quyết định múi giờ. Ví dụ, người dùng có thể đọc tiếng Việt (**vi-VN**) nhưng đang trực tại Singapore (**Asia/Singapore**); một người dùng tiếng Anh có thể làm việc ở Việt Nam.

Trong Java:

- Dùng **Locale** cho ngôn ngữ và quy ước định dạng.
- Dùng **ZoneId** cho múi giờ.
- Dùng **Currency** để xác định mã tiền tệ của giá trị nghiệp vụ.

Không gộp ba khái niệm này vào một chuỗi cấu hình duy nhất.

## 3. Dùng Slack profile như một nguồn timezone có điều kiện

Slack user object có thể cung cấp các trường múi giờ như **tz**, **tz_label** và **tz_offset**. Nếu ứng dụng cần lấy timezone từ hồ sơ Slack, có thể đọc thông tin người dùng qua Web API như **users.info** hoặc danh sách người dùng, với scope và quyền phù hợp, thường là **users:read**.

Tuy nhiên, profile Slack có thể thiếu, cũ hoặc không phản ánh lịch trực thực tế. Không coi **tz_offset** là timezone cố định lâu dài: offset thay đổi theo mùa ở những vùng áp dụng daylight saving time. Ưu tiên **tz** dạng IANA như **Asia/Ho_Chi_Minh**, **America/New_York** hoặc **Europe/London**; kiểm tra giá trị trước khi dùng.

Quy tắc lựa chọn:

- Nếu người dùng đã chọn timezone trong ứng dụng, dùng preference đó.
- Nếu không có preference ứng dụng và hồ sơ Slack có **tz** hợp lệ, có thể dùng theo chính sách đã công bố.
- Nếu thiếu hoặc không hợp lệ, dùng timezone của audience/workspace.
- Nếu vẫn không có, dùng **UTC**.

Không cần gọi **users.info** mỗi lần gửi thông báo. Có thể đồng bộ metadata được phép theo lịch hoặc cache trong thời gian phù hợp, đồng thời có cách làm mới khi người dùng thay đổi profile. Chỉ yêu cầu **users:read** nếu tính năng thật sự cần đọc dữ liệu người dùng; không xin scope rộng chỉ để định dạng timestamp.

Locale và timezone cần được quản lý độc lập. Nếu Slack profile không cung cấp locale đáng tin cậy cho use case của ứng dụng, giữ ngôn ngữ theo preference nội bộ hoặc mặc định workspace.

## 4. Biểu diễn timezone bằng ZoneId

Trong Java, **ZoneId** dựa trên cơ sở dữ liệu timezone và tự xử lý thay đổi offset theo quy tắc của vùng. Dùng **ZoneId.of("Asia/Ho_Chi_Minh")** thay cho **ZoneOffset.ofHours(7)** khi ý nghĩa là múi giờ địa lý.

Ví dụ:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class NotificationTimeFormatter {
    public String format(Instant occurredAt, Locale locale, ZoneId zoneId) {
        DateTimeFormatter formatter = DateTimeFormatter
            .ofPattern("dd/MM/uuuu HH:mm:ss XXX '['VV']'", locale);

        return formatter.format(occurredAt.atZone(zoneId));
    }
}
~~~

Kết quả có thể có dạng:

~~~text
13/12/2026 09:30:00 +07:00 [Asia/Ho_Chi_Minh]
~~~

Hiển thị cả offset và tên vùng giúp người đọc phân biệt các múi giờ có cùng giờ địa phương. Với cảnh báo cần đối chiếu log giữa nhiều hệ thống, có thể hiển thị UTC trong phần context hoặc thêm timestamp gốc theo UTC.

Không lưu thời gian nghiệp vụ dưới dạng chuỗi đã format. Hãy giữ **Instant** hoặc kiểu thời gian có timezone trong dữ liệu, rồi format ở bước render theo recipient context. Không dùng **LocalDateTime** nếu chưa biết múi giờ nguồn, vì nó không xác định được một thời điểm duy nhất trên toàn hệ thống.

## 5. Xử lý daylight saving time và thời điểm mơ hồ

Một số vùng thay đổi đồng hồ theo mùa. Với **ZoneId** IANA, Java áp dụng quy tắc DST khi chuyển **Instant** sang thời gian địa phương. Với offset cố định, ứng dụng có thể hiển thị sai một giờ trong một phần của năm.

Lưu ý:

- Chuyển **Instant** sang **ZonedDateTime** tại thời điểm render.
- Không tự cộng/trừ số giờ từ UTC bằng phép tính thủ công.
- Khi người dùng nhập lịch hẹn hoặc thời điểm địa phương, cần xử lý trường hợp giờ bị bỏ qua hoặc xuất hiện hai lần khi đổi DST.
- Trong thông báo cảnh báo đã phát sinh, hiển thị offset hoặc timezone để tránh nhầm timestamp.

Nếu một channel có người trực ở nhiều vùng, đừng format timestamp theo timezone của một thành viên bất kỳ. Chọn timezone theo chính sách của channel, hoặc hiển thị UTC kèm timezone của nhóm trực chính.

## 6. Định dạng số và tiền tệ theo locale

Số tiền cần giữ mã tiền tệ gốc trong dữ liệu nghiệp vụ. Locale chỉ thay đổi cách hiển thị dấu phân cách và vị trí ký hiệu; nó không thực hiện chuyển đổi tỷ giá.

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

public class NotificationMoneyFormatter {
    public String format(
            BigDecimal amount,
            Currency currency,
            Locale locale) {

        NumberFormat formatter = NumberFormat.getCurrencyInstance(locale);
        formatter.setCurrency(currency);
        return formatter.format(amount);
    }
}
~~~

Tạo **NumberFormat** mới cho mỗi lần render hoặc quản lý theo cách an toàn cho thread. **NumberFormat** không thread-safe; không giữ một instance dùng chung trong singleton Spring bean rồi gọi đồng thời từ nhiều worker.

Nếu một message có nhiều loại tiền tệ, hiển thị mã ISO như **USD**, **EUR** hoặc **VND** để người nhận không phải suy luận chỉ từ ký hiệu. Không format tất cả số tiền theo locale của người gửi nếu người nhận ở một khu vực khác.

Không làm tròn số tiền tùy tiện chỉ để message ngắn hơn. Quy tắc scale và làm tròn phải theo nghiệp vụ tiền tệ; nếu cần rút gọn số liệu dashboard, ghi rõ đây là giá trị xấp xỉ.

## 7. Một channel chung cần chính sách chung

Một message đăng trong channel có thể được nhiều người với locale và timezone khác nhau đọc. Incoming Webhook hoặc một lần gọi **chat.postMessage** tạo một nội dung chung; không thể tự thay ngôn ngữ và timestamp riêng cho từng người đọc cùng một message.

Với channel dùng chung:

- Chọn locale theo audience hoặc cấu hình channel.
- Chọn timezone theo nhóm chịu trách nhiệm chính.
- Dùng thuật ngữ nhất quán và mã sự kiện ổn định.
- Nếu có người ở nhiều vùng, cân nhắc hiển thị UTC cùng giờ của nhóm chính.
- Không đưa chi tiết cá nhân hóa vào channel chung nếu người đọc khác không có quyền xem.

Không chọn preference của thành viên đầu tiên trong danh sách làm cấu hình của channel. Danh sách thành viên có thể thay đổi và không đại diện cho toàn bộ nhóm.

Nếu từng người cần nội dung riêng, gửi DM hoặc destination riêng sau khi xác minh user ID và quyền nhận. Trước khi fan-out thành nhiều DM, cần kiểm soát số lượng người nhận, rate limit, trạng thái membership và khả năng thu hồi quyền.

## 8. Xác định dữ liệu được phép hiển thị theo audience

Quyền xem dữ liệu cần được xác định trước khi tạo message. Có thể bắt đầu bằng phân loại dữ liệu:

| Mức dữ liệu | Ví dụ | Nguyên tắc hiển thị |
|---|---|---|
| Công khai trong tổ chức | Tên dịch vụ, môi trường, mã sự cố | Có thể hiển thị trong channel nội bộ đã được phê duyệt |
| Nội bộ giới hạn | Transaction reference, trạng thái xử lý, số liệu vận hành chi tiết | Chỉ hiển thị cho nhóm có nhiệm vụ liên quan |
| Nhạy cảm | Email, số điện thoại, thông tin khách hàng, nội dung hỗ trợ riêng | Chỉ hiển thị phần tối thiểu cho recipient được cấp quyền |
| Bí mật/credential | Password, access token, webhook URL, API key, private key | Không đưa vào Slack message |
| Dữ liệu thanh toán bị hạn chế | PAN đầy đủ, CVV, dữ liệu xác thực thanh toán | Không đưa vào thông báo; dùng mã tham chiếu an toàn |

Channel private không tự động chứng minh mọi thành viên đều được phép xem mọi trường. Membership là một phần của kiểm soát truy cập; ứng dụng vẫn cần policy theo audience, workspace và loại dữ liệu.

Một thông báo vận hành thường chỉ cần biết điều gì xảy ra, mức độ, phạm vi ảnh hưởng, mã tra cứu và hành động tiếp theo. Không gửi toàn bộ bản ghi database hoặc request gốc chỉ vì Slack hỗ trợ message dài.

## 9. Dùng allowlist trường thay vì blacklist

Blacklisting vài trường nhạy cảm dễ bỏ sót khi business event được bổ sung thuộc tính mới. Hãy chọn rõ các trường được phép hiển thị cho từng audience.

Ví dụ:

| Trường | Nhóm trực | Nhóm hỗ trợ | Quản lý |
|---|---:|---:|---:|
| Service name | Có | Có | Có |
| Severity | Có | Có | Có |
| Event ID | Có | Có | Có |
| Transaction reference đã che | Có | Có nếu cần | Có thể có |
| Email khách hàng | Không mặc định | Chỉ khi được cấp quyền và cần thiết | Không mặc định |
| Số tiền tổng hợp | Có | Theo nhu cầu | Có |
| PAN/CVV/token | Không | Không | Không |
| Liên kết dashboard | Theo quyền truy cập | Link tới màn hình phù hợp | Link báo cáo phù hợp |

Allowlist nên được thể hiện bằng enum hoặc policy có kiểu dữ liệu, không phải danh sách tên trường tự do do caller gửi lên. Nếu một trường mới được thêm vào event, nó không tự động xuất hiện trong Slack cho đến khi policy cho phép.

## 10. Chiếu dữ liệu nghiệp vụ thành view model an toàn

Đừng truyền nguyên entity JPA, object request hoặc event đầy đủ cho template. Hãy tạo view model chứa đúng các trường đã được phép và đã được làm sạch.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;

public record PaymentEvent(
    String eventId,
    String serviceName,
    BigDecimal amount,
    Currency currency,
    Instant occurredAt,
    String transactionReference,
    String reason
) {}

public enum DisplayField {
    EVENT_ID,
    SERVICE_NAME,
    AMOUNT,
    OCCURRED_AT,
    TRANSACTION_REFERENCE,
    REASON
}

public record RecipientPolicy(
    String audienceKey,
    java.util.Locale locale,
    java.time.ZoneId zoneId,
    java.util.Set<DisplayField> allowedFields
) {}
~~~

Ví dụ renderer chỉ chiếu trường nằm trong allowlist:

~~~java
import java.text.NumberFormat;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

public class PaymentNotificationRenderer {
    public String render(PaymentEvent event, RecipientPolicy policy) {
        List<String> lines = new ArrayList<>();
        lines.add("Payment failed");

        if (policy.allowedFields().contains(DisplayField.SERVICE_NAME)) {
            lines.add("Service: " + event.serviceName());
        }
        if (policy.allowedFields().contains(DisplayField.EVENT_ID)) {
            lines.add("Event: " + event.eventId());
        }
        if (policy.allowedFields().contains(DisplayField.TRANSACTION_REFERENCE)) {
            lines.add("Transaction: " + maskReference(event.transactionReference()));
        }
        if (policy.allowedFields().contains(DisplayField.AMOUNT)) {
            NumberFormat money =
                NumberFormat.getCurrencyInstance(policy.locale());
            money.setCurrency(event.currency());
            lines.add("Amount: " + money.format(event.amount()));
        }
        if (policy.allowedFields().contains(DisplayField.OCCURRED_AT)) {
            DateTimeFormatter time = DateTimeFormatter
                .ofPattern("dd/MM/uuuu HH:mm:ss XXX '['VV']'", policy.locale());
            String formatted = time.format(
                event.occurredAt().atZone(policy.zoneId())
            );
            lines.add("Occurred at: " + formatted);
        }
        if (policy.allowedFields().contains(DisplayField.REASON)) {
            lines.add("Reason: " + safeReason(event.reason()));
        }

        return String.join("\n", lines);
    }

    private String maskReference(String reference) {
        if (reference == null || reference.length() <= 4) {
            return "Unavailable";
        }
        return "..." + reference.substring(reference.length() - 4);
    }

    private String safeReason(String reason) {
        return reason == null || reason.isBlank()
            ? "No additional details"
            : reason;
    }
}
~~~

Đây là ví dụ minh họa phần chiếu dữ liệu; trong production, nhãn **Payment failed**, **Service**, **Amount** và **Occurred at** nên lấy từ Spring **MessageSource** theo **policy.locale()**. View model không mang theo email khách hàng hoặc credential, vì vậy renderer không thể vô tình hiển thị các trường đó. Chỉ truy xuất một trường nhạy cảm ở bước tạo view model khi policy cụ thể cho phép và có lý do nghiệp vụ rõ ràng.

Lớp mapper phải kiểm tra **policy** đã được chọn từ cấu hình đáng tin cậy. Không để caller tự tạo **allowedFields** tùy ý từ JSON bên ngoài.

## 11. Dùng MessageSource để bản địa hóa nội dung

Trong Spring Boot, **MessageSource** giúp tách nhãn khỏi logic render. Có thể tạo các resource như **messages_vi_VN.properties** và **messages_en_US.properties**.

Ví dụ nội dung:

~~~properties
# messages_vi_VN.properties
slack.payment.failed.title=Thanh toán thất bại
slack.payment.failed.service=Dịch vụ
slack.payment.failed.amount=Số tiền
slack.payment.failed.occurredAt=Thời điểm

# messages_en_US.properties
slack.payment.failed.title=Payment failed
slack.payment.failed.service=Service
slack.payment.failed.amount=Amount
slack.payment.failed.occurredAt=Occurred at
~~~

Lấy message theo locale đã được resolve:

~~~java
String title = messageSource.getMessage(
    "slack.payment.failed.title",
    null,
    recipientPolicy.locale()
);
~~~

Nếu thiếu bản dịch cho một locale, cấu hình fallback rõ ràng và kiểm thử fallback. Không để một số nhãn tiếng Việt, một số nhãn tiếng Anh xuất hiện ngẫu nhiên trong cùng một message. Mã sự kiện, tên service và identifier thường giữ nguyên để dễ tra cứu giữa các nhóm.

## 12. Cấu hình policy theo audience trong Spring Boot

Có thể quản lý locale, timezone và trường được phép bằng cấu hình theo từng audience:

~~~yaml
notifications:
  slack:
    default-locale: vi-VN
    default-zone: Asia/Ho_Chi_Minh
    audiences:
      oncall:
        locale: vi-VN
        zone: Asia/Ho_Chi_Minh
        allowed-fields:
          - EVENT_ID
          - SERVICE_NAME
          - AMOUNT
          - OCCURRED_AT
          - TRANSACTION_REFERENCE
          - REASON
      support:
        locale: vi-VN
        zone: Asia/Ho_Chi_Minh
        allowed-fields:
          - EVENT_ID
          - SERVICE_NAME
          - OCCURRED_AT
          - TRANSACTION_REFERENCE
          - REASON
      management:
        locale: en-US
        zone: America/New_York
        allowed-fields:
          - EVENT_ID
          - SERVICE_NAME
          - AMOUNT
          - OCCURRED_AT
~~~

Các giá trị trên chỉ là ví dụ. Dùng **@ConfigurationProperties** để bind cấu hình thành kiểu **Locale**, **ZoneId** và tập enum sau khi validate. Không chấp nhận timezone tùy ý nếu hệ thống chỉ hỗ trợ một danh sách vùng đã được phê duyệt.

Tách policy audience khỏi destination mapping:

- **Audience policy** quyết định ngôn ngữ, timezone và dữ liệu được phép.
- **Destination mapping** quyết định channel/thread/DM đã được cho phép.
- **Credential** xác định app installation và quyền gửi trong workspace.

Không để một destination key tự động cấp quyền cho mọi trường dữ liệu. Cùng một channel có thể có nhiều loại thông báo với mức chi tiết khác nhau.

## 13. Tạo ngữ cảnh riêng cho DM và ngữ cảnh chung cho channel

Với DM, có thể dùng preference của người nhận nếu người đó đã được xác thực và được phép nhận loại thông báo đó. Kiểm tra user ID thuộc workspace, app có quyền gửi DM và recipient mapping là hợp lệ.

Với channel:

- Dùng audience policy của channel hoặc nhóm vận hành.
- Kiểm tra bot/app có quyền truy cập channel.
- Không lấy preference của một thành viên làm đại diện cho cả channel.
- Không gửi dữ liệu riêng của một cá nhân vào channel chỉ vì người đó là thành viên.

Nếu fan-out một sự kiện cho nhiều người, tạo recipient context riêng cho từng DM và render lại theo locale/timezone/allowed fields của từng người. Giới hạn concurrency và tuân thủ rate limit Slack; không nhân số lượng request vô hạn khi một event có nhiều người nhận.

Không gửi cùng một message riêng tư tới channel chung chỉ để tiết kiệm số lần gọi API. Hãy cân bằng chi phí gửi với quyền riêng tư và kỳ vọng của người nhận.

## 14. Giới hạn mention và nội dung cá nhân hóa

Mention có thể gây gián đoạn và làm lộ sự liên quan của một người với sự kiện. Chỉ tạo mention khi:

- User ID được xác minh trong đúng workspace.
- Người đó có trách nhiệm xử lý hoặc được chỉ định nhận thông báo.
- Audience policy cho phép mention.
- Loại sự kiện và mức độ nghiêm trọng thực sự cần thông báo trực tiếp.

Không tạo chuỗi mention từ tên hoặc email do người dùng nhập. Dùng Slack user ID đã xác minh; tránh **@channel**, **@here** hoặc **@everyone** theo mặc định. Nếu chỉ cần người trực biết sự kiện, dùng destination và cơ chế mention nhóm đã được cấu hình rõ.

Nội dung cá nhân hóa không nên đưa dữ liệu của người khác vào DM. Ví dụ, DM cho nhân viên hỗ trợ có thể chứa mã ticket họ phụ trách, nhưng không cần danh sách khách hàng hoặc toàn bộ lịch sử trao đổi.

## 15. Bảo vệ dữ liệu trong text, Block Kit và link

Chính sách dữ liệu phải áp dụng cho toàn bộ payload, không chỉ trường **text**:

- Text fallback không được chứa trường nhạy cảm bị loại khỏi blocks.
- Section, context, fields, button label, URL và metadata đều phải qua cùng policy.
- Dữ liệu động trong **mrkdwn** cần escape ký tự đặc biệt của Slack.
- Dùng **plain_text** cho mã định danh và nội dung không cần định dạng.
- Button/link chỉ trỏ tới host đã allowlist và trang có kiểm soát truy cập riêng.
- Không đính kèm file hoặc ảnh chứa dữ liệu vượt quyền của audience.

Ẩn một trường khỏi Block Kit nhưng để nó trong text fallback vẫn là rò rỉ. Hãy tạo một view model đã được lọc rồi dùng cùng model đó để render cả text và blocks.

Link tới dashboard không thay thế kiểm soát truy cập của dashboard. Người nhận có thể mở link ngoài Slack; ứng dụng đích vẫn phải xác thực và kiểm tra quyền độc lập.

## 16. Kiểm soát dữ liệu trước khi ghi log

Không log toàn bộ business event hoặc Slack payload trong môi trường production. Log có thể chứa thông tin cá nhân, transaction reference, nội dung hỗ trợ và liên kết nội bộ.

Nên ghi:

- Event ID hoặc correlation ID.
- Audience key và destination key đã làm sạch.
- Locale và timezone đã chọn.
- Tên template/version.
- Danh sách field key được phép, không cần log giá trị.
- Kết quả gửi và mã lỗi đã phân loại.

Không ghi:

- Token, webhook URL, password hoặc secret.
- PAN/CVV hoặc dữ liệu xác thực thanh toán.
- Email/số điện thoại đầy đủ nếu không cần thiết cho chẩn đoán.
- Toàn bộ request/response chứa nội dung nghiệp vụ.
- URL có query parameter chứa token hoặc dữ liệu cá nhân.

Nếu cần tái hiện lỗi render, dùng fixture giả lập hoặc dữ liệu đã mask. Quyền truy cập log cũng cần theo nguyên tắc tối thiểu; log nội bộ không mặc nhiên là nơi mọi nhân viên được xem mọi dữ liệu.

## 17. Thay đổi preference và policy có hiệu lực khi nào?

Locale và timezone có thể thay đổi theo người dùng; audience policy có thể thay đổi theo vai trò hoặc channel membership. Cần xác định thời điểm áp dụng:

- **Render-time policy:** worker đọc preference và policy mới nhất khi gửi. Phù hợp khi quyền hiện tại quan trọng hơn snapshot lúc phát sinh.
- **Event-time snapshot:** lưu locale, timezone hoặc audience version lúc tạo event. Phù hợp khi cần tái tạo chính xác nội dung dự kiến tại thời điểm phát sinh.
- **Hybrid:** lưu snapshot dữ liệu nghiệp vụ nhưng kiểm tra quyền truy cập hiện tại trước khi gửi.

Đối với quyền xem dữ liệu, ưu tiên kiểm tra quyền hiện tại trước khi gửi để tránh gửi dữ liệu cho người vừa bị gỡ khỏi audience. Nếu policy đã thay đổi, có thể cần render lại từ snapshot nghiệp vụ theo policy mới. Không dùng snapshot cũ để vượt qua việc thu hồi quyền.

Ghi nhận policy version và template version khi cần điều tra vì sao một người nhận thấy nội dung cụ thể. Không lưu preference nhạy cảm ngoài phạm vi cần thiết.

## 18. Kiểm thử locale, timezone và data policy

Kiểm thử mapper, resolver và renderer độc lập với Slack thật:

1. Preference người dùng hợp lệ được ưu tiên hơn mặc định workspace.
2. Locale không hợp lệ rơi về fallback đã cấu hình.
3. JVM default locale khác không làm thay đổi nội dung.
4. Timezone thiếu dùng fallback; timezone không hợp lệ bị từ chối hoặc thay thế theo policy.
5. Timestamp được format đúng cho hai timezone khác nhau từ cùng một **Instant**.
6. DST được xử lý bởi **ZoneId**, không dùng offset cố định.
7. Tiền tệ hiển thị đúng locale nhưng không làm thay đổi giá trị hoặc currency gốc.
8. **NumberFormat** không được chia sẻ giữa các thread.
9. Field không nằm trong allowlist không xuất hiện ở text, blocks, link hoặc attachment.
10. Trường nhạy cảm không được đưa vào fallback text hoặc log.
11. Channel chung dùng policy chung, không lấy preference của thành viên đầu tiên.
12. DM chỉ được gửi tới recipient đã xác minh và được phép nhận.
13. Mention chỉ xuất hiện khi audience policy cho phép.
14. URL chỉ dùng host đã allowlist.
15. Policy version thay đổi được áp dụng theo quy tắc đã chọn.

Ví dụ test thời gian:

~~~java
@Test
void formatsSameInstantInRecipientTimeZones() {
    Instant instant = Instant.parse("2026-12-13T02:30:00Z");
    var formatter = new NotificationTimeFormatter();

    String vietnam = formatter.format(
        instant, Locale.forLanguageTag("vi-VN"),
        ZoneId.of("Asia/Ho_Chi_Minh")
    );
    String newYork = formatter.format(
        instant, Locale.US,
        ZoneId.of("America/New_York")
    );

    assertNotEquals(vietnam, newYork);
    assertTrue(vietnam.contains("Asia/Ho_Chi_Minh"));
    assertTrue(newYork.contains("America/New_York"));
}
~~~

Đây là unit test cho formatter. Bổ sung test với thời điểm sát ngày chuyển DST của các vùng được hỗ trợ. Kiểm thử tích hợp Slack thật chỉ nên dùng workspace sandbox, channel thử nghiệm và dữ liệu giả lập đã được làm sạch.

## 19. Checklist trước khi gửi theo từng người nhận

- [ ] Locale được chọn từ preference hoặc policy đáng tin cậy, có fallback rõ ràng.
- [ ] Locale và timezone được quản lý độc lập.
- [ ] Timezone dùng **ZoneId** IANA thay cho offset cố định khi có thể.
- [ ] Timestamp nguồn được giữ dưới dạng **Instant** hoặc kiểu có timezone.
- [ ] Số tiền dùng đúng currency gốc và định dạng theo locale.
- [ ] Channel chung có locale/timezone policy chung.
- [ ] DM dùng recipient context đã xác minh.
- [ ] Audience policy xác định allowlist field trước khi render.
- [ ] Field mới không tự động xuất hiện trong Slack.
- [ ] Text fallback, Block Kit, links và attachments dùng cùng view model đã lọc.
- [ ] Mention chỉ được tạo từ user ID đã xác minh và theo policy.
- [ ] Không gửi secret hoặc dữ liệu thanh toán bị hạn chế.
- [ ] Log chỉ chứa metadata cần thiết và không chứa payload nhạy cảm.
- [ ] Đã kiểm thử fallback locale, timezone, DST và thu hồi quyền.

Ngôn ngữ, múi giờ và dữ liệu được phép hiển thị là một phần của chính sách người nhận. Hãy resolve recipient context trước khi render, dùng **Locale** và **ZoneId** đúng mục đích, chiếu business event thành view model theo allowlist, rồi mới tạo text hoặc Block Kit. Nhờ vậy, mỗi nhóm nhận được thông tin dễ hiểu và đúng phạm vi quyền của họ.

## Tài liệu tham khảo

- [Slack User object](https://docs.slack.dev/reference/objects/user-object/)
- [users.info](https://docs.slack.dev/reference/methods/users.info/)
- [Slack scopes](https://docs.slack.dev/reference/scopes/)
- [Java Locale](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html)
- [Java ZoneId](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html)
- [Spring MessageSource](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
