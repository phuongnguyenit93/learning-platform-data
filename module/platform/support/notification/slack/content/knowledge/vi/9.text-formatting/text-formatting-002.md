# Escaping ký tự `&`, `<`, `>` và dữ liệu do người dùng cung cấp

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring thường đưa dữ liệu từ log, biểu mẫu, ticket hoặc dịch vụ nghiệp vụ vào thông báo Slack. Khi nội dung được Slack phân tích theo định dạng `mrkdwn`, một số chuỗi có ý nghĩa đặc biệt: dấu `<` có thể mở đầu cú pháp mention, channel hoặc liên kết; dấu `>` kết thúc cú pháp đó; dấu `&` bắt đầu một entity. Nếu chèn nguyên văn dữ liệu không tin cậy vào thông báo, Slack có thể diễn giải một phần dữ liệu thành cú pháp định dạng hoặc mention.

Quy tắc cơ bản là escape ba ký tự đặc biệt trước khi chèn dữ liệu không tin cậy vào văn bản `mrkdwn`:

| Ký tự gốc | Dạng cần gửi trong `mrkdwn` | Lý do |
| --- | --- | --- |
| `&` | `&amp;` | Tránh Slack hiểu nhầm chuỗi bắt đầu bằng ampersand là entity |
| `<` | `&lt;` | Tránh tạo cú pháp mention, channel, link hoặc lệnh đặc biệt |
| `>` | `&gt;` | Tránh kết thúc hoặc làm biến dạng cú pháp đặc biệt |

Slack nhận các dạng escape này trong nội dung văn bản và hiển thị ký tự tương ứng. Không cần escape mọi ký tự Unicode hoặc biến toàn bộ nội dung thành HTML. Quy tắc trên áp dụng cho dữ liệu được đưa vào ngữ cảnh Slack `mrkdwn`.

## Vì sao dữ liệu không tin cậy cần được escape?

Slack `mrkdwn` dùng dấu ngoặc nhọn cho nhiều dạng cú pháp:

```text
<@U0123456789>                 mention một user
<#C0123456789>                 tham chiếu một channel
<https://example.com|Runbook>  liên kết có nhãn
<!here>                        mention nhóm người trong channel
```

Giả sử người dùng gửi nội dung sau vào form hỗ trợ:

```text
Sự cố ở <https://attacker.example|mở hướng dẫn> & cần kiểm tra > ngay
```

Nếu ứng dụng nối nguyên văn chuỗi này vào `mrkdwn`, Slack có thể phân tích đoạn bắt đầu bằng `<` như một liên kết. Tương tự, dữ liệu có dạng `<@U...>` hoặc `<!here>` có thể tạo mention ngoài ý muốn. Việc escape ngăn dữ liệu đầu vào trở thành cú pháp Slack.

Ví dụ sau cho thấy cách biến đổi:

```text
Raw:      <@U0123456789> & trạng thái > ngưỡng
Escaped:  &lt;@U0123456789&gt; &amp; trạng thái &gt; ngưỡng
```

Nội dung escaped được xem là văn bản hiển thị thay vì cú pháp mention. Nếu nghiệp vụ thực sự cần mention một người hoặc tạo link, ứng dụng phải chủ động tạo cú pháp từ ID hoặc URL đã được xác minh, không lấy nguyên cú pháp từ đầu vào của người dùng.

## Hàm escape cho Slack `mrkdwn` trong Java

Có thể dùng `String.replace` theo thứ tự: escape `&` trước, rồi mới escape `<` và `>`. Thứ tự này tránh việc ký tự `&` vừa được tạo trong `&lt;` hoặc `&gt;` lại bị escape lần nữa trong cùng một lần gọi.

```java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {}

    public static String escape(String raw) {
        if (raw == null) {
            return "";
        }

        return raw
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Ví dụ sử dụng khi tạo nội dung cảnh báo:

```java
String serviceName = SlackMrkdwnEscaper.escape(event.serviceName());
String userMessage = SlackMrkdwnEscaper.escape(event.description());

String text = "*Dịch vụ:* " + serviceName
    + "\n*Chi tiết:* " + userMessage;
```

Các dấu `*` và `\n` trong ví dụ là định dạng do ứng dụng chủ động tạo. Chỉ giá trị động lấy từ event được escape. Không escape toàn bộ `text` sau khi ghép, vì làm như vậy sẽ biến các dấu `<`, `>` và `&` trong cú pháp Slack có chủ đích thành văn bản thường.

Hàm trên nhận chuỗi thô và chỉ nên được gọi một lần tại ranh giới chuyển dữ liệu vào `mrkdwn`. Nếu gọi lại trên chuỗi đã escape, dấu `&` trong `&lt;` sẽ thành `&amp;lt;`, gây double-escaping. Hãy đặt tên hàm và quy ước kiểu dữ liệu rõ ràng để tránh trộn lẫn chuỗi thô với chuỗi đã escape.

## Escape Slack `mrkdwn` khác với serialize JSON

Hai bước này giải quyết hai vấn đề khác nhau:

1. **Slack escaping:** bảo vệ ngữ nghĩa `mrkdwn` bằng cách chuyển `&`, `<`, `>` trong dữ liệu không tin cậy thành `&amp;`, `&lt;`, `&gt;`.
2. **JSON serialization:** bảo đảm chuỗi được biểu diễn hợp lệ trong JSON, chẳng hạn dấu nháy kép, dấu gạch chéo ngược và ký tự xuống dòng.

Khi gửi Incoming Webhook hoặc Web API, hãy escape dữ liệu cho ngữ cảnh Slack trước, sau đó dùng thư viện JSON như Jackson để serialize payload. JSON serializer không tự ngăn Slack diễn giải `<@U...>` thành mention; ngược lại, Slack escaping cũng không thay thế serialization JSON.

Ví dụ với Jackson:

```java
String safeDescription = SlackMrkdwnEscaper.escape(event.description());
String message = "*Chi tiết:* " + safeDescription;

Map<String, Object> payload = Map.of("text", message);
String json = objectMapper.writeValueAsString(payload);
```

Không tự tạo JSON bằng nối chuỗi. Dữ liệu có dấu nháy hoặc xuống dòng có thể làm hỏng payload nếu không được serialize đúng cách.

## Ưu tiên `plain_text` khi hiển thị nội dung tùy ý

Nếu dữ liệu do người dùng cung cấp cần được hiển thị nguyên văn, không cần định dạng Slack, hãy dùng text object có `type: "plain_text"` trong Block Kit. `plain_text` không diễn giải cú pháp `mrkdwn`, nên phù hợp cho tên, tiêu đề, nội dung nhập tự do hoặc đoạn log có thể chứa ký tự đặc biệt.

Ví dụ một section block với nội dung plain text:

```json
{
  "type": "section",
  "text": {
    "type": "plain_text",
    "text": "Người dùng nhập: <@U0123456789> & trạng thái > ngưỡng"
  }
}
```

Trong block này, dữ liệu được đưa vào trường `plain_text`, vì vậy chuỗi trông giống cú pháp mention vẫn được xem là nội dung văn bản. Với các trường cần định dạng như tiêu đề có bold, link hoặc mention có chủ đích, dùng `mrkdwn` và escape các phần dữ liệu động trước khi ghép.

Không phải mọi vị trí trong Block Kit đều chấp nhận cả hai loại text object. Hãy kiểm tra schema của block cụ thể: ví dụ header yêu cầu `plain_text`, trong khi section có thể dùng `plain_text` hoặc `mrkdwn`. Chọn kiểu phù hợp với mục đích hiển thị và schema của block.

## Dữ liệu động trong mention và liên kết có chủ đích

Có những trường hợp ứng dụng muốn tạo mention hoặc link thật. Khi đó, cú pháp Slack phải được tạo từ dữ liệu có nguồn tin cậy:

- Mention: lấy `user_id` từ Slack event hoặc API đã xác thực, sau đó tạo `<@USER_ID>` trong phần template do ứng dụng quản lý.
- Channel reference: dùng channel ID đã được xác minh để tạo `<#CHANNEL_ID>` nếu muốn hiển thị tham chiếu channel.
- Link: dùng URL đã được kiểm tra theo chính sách ứng dụng; escape nhãn hiển thị nếu nhãn chứa dữ liệu động.

Ví dụ tạo mention từ ID đáng tin cậy và escape phần mô tả do người dùng nhập:

```java
String trustedMention = "<@" + validatedSlackUserId + ">";
String safeDetails = SlackMrkdwnEscaper.escape(userProvidedDetails);

String text = trustedMention + " vui lòng kiểm tra: " + safeDetails;
```

Không nhận một chuỗi như `<@U0123456789>` từ người dùng rồi nối thẳng vào `mrkdwn` với ý định mention. Hãy xác thực danh tính và ID qua Slack, sau đó tạo markup ở tầng ứng dụng. Nếu không cần mention thật, escape toàn bộ giá trị hoặc dùng `plain_text`.

Tương tự, không đưa URL tùy ý vào cú pháp `<URL|label>` mà không kiểm tra scheme và host theo yêu cầu nghiệp vụ. Dữ liệu không tin cậy có thể chứa link giả mạo hoặc ký tự làm thay đổi cách Slack phân tích markup.

## Lưu ý về các ký tự định dạng khác

Escape `&`, `<` và `>` bảo vệ các ký tự đặc biệt trong cú pháp Slack, nhưng không biến mọi chuỗi `mrkdwn` thành văn bản thuần. Slack còn dùng `*`, `_`, `~` và dấu backtick cho bold, italic, strikethrough và code. Nếu nội dung không tin cậy chứa các dấu này, nó có thể làm thay đổi cách trình bày phần văn bản xung quanh.

Vì vậy:

- Với nội dung tự do cần hiển thị nguyên văn, ưu tiên `plain_text`.
- Với nội dung buộc phải nhúng vào `mrkdwn`, chỉ escape `&`, `<`, `>` theo quy tắc Slack và thiết kế template sao cho phần dữ liệu không tin cậy được tách biệt.
- Không giả định backslash hoặc HTML escaping chung sẽ vô hiệu hóa mọi cú pháp `mrkdwn`.
- Không cho người dùng tự cung cấp một đoạn `mrkdwn` hoàn chỉnh nếu ứng dụng không có yêu cầu và quy trình kiểm soát rõ ràng.

Đừng dùng `StringEscapeUtils.escapeHtml4` như một giải pháp thay thế mặc định. HTML có nhiều entity và quy tắc khác Slack `mrkdwn`; việc encode thêm dấu nháy hoặc ký tự khác có thể làm thay đổi nội dung hiển thị. Dùng hàm escape nhỏ, đúng ba ký tự Slack yêu cầu cho văn bản `mrkdwn`.

## Kiểm thử hàm escape

Kiểm thử các ký tự đơn lẻ, kết hợp, chuỗi rỗng, null và dữ liệu trông giống cú pháp Slack. Ví dụ với JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SlackMrkdwnEscaperTest {
    @Test
    void escapesSlackSpecialCharacters() {
        assertEquals(
            "&amp; &lt;tag&gt;",
            SlackMrkdwnEscaper.escape("& <tag>"));
    }

    @Test
    void preventsUserInputFromBecomingMentionMarkup() {
        assertEquals(
            "&lt;@U0123456789&gt;",
            SlackMrkdwnEscaper.escape("<@U0123456789>"));
    }

    @Test
    void escapesAmpersandBeforeOtherCharacters() {
        assertEquals(
            "&amp;lt;",
            SlackMrkdwnEscaper.escape("&lt;"));
    }

    @Test
    void handlesNullAndEmptyInput() {
        assertEquals("", SlackMrkdwnEscaper.escape(null));
        assertEquals("", SlackMrkdwnEscaper.escape(""));
    }
}
```

Ngoài unit test, kiểm thử tích hợp trong workspace thử nghiệm để xác nhận chuỗi đầu vào có `<@...>`, `<!here>`, `<https://...>` và `&` được hiển thị như nội dung thường khi đã escape. Kiểm tra riêng các block `plain_text` để bảo đảm nội dung người dùng không kích hoạt mention hoặc link. Không cần dùng tài khoản thật hoặc dữ liệu nhạy cảm trong fixture.

## Nguyên tắc triển khai

- Xem mọi nội dung từ người dùng, log bên ngoài và dịch vụ khác là dữ liệu không tin cậy.
- Trước khi đưa dữ liệu vào `mrkdwn`, escape `&`, `<`, `>` theo đúng thứ tự.
- Escape giá trị động, không escape toàn bộ template đã có markup Slack.
- Không trộn chuỗi thô và chuỗi đã escape; tránh gọi escape hai lần.
- Serialize JSON bằng Jackson hoặc thư viện tương đương sau khi chuẩn bị nội dung Slack.
- Ưu tiên Block Kit `plain_text` cho dữ liệu tùy ý cần hiển thị nguyên văn.
- Chỉ tạo mention, channel reference hoặc link từ ID/URL đã xác minh và markup do ứng dụng kiểm soát.
- Kiểm thử cả escaping, JSON serialization và cách Slack render nội dung trong workspace thử nghiệm.

Tách dữ liệu không tin cậy khỏi cú pháp Slack giúp cảnh báo vẫn giữ đúng nội dung, tránh mention ngoài ý muốn và hạn chế việc người dùng điều khiển cách trình bày thông báo. Trong ứng dụng Java/Spring, hãy escape theo ngữ cảnh `mrkdwn`, serialize JSON riêng biệt và ưu tiên `plain_text` khi không cần định dạng.
