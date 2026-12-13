# Emoji, Unicode, tiếng Việt và nội dung đa ngôn ngữ

Thông báo Slack có thể chứa tiếng Việt có dấu, nhiều ngôn ngữ, emoji và ký tự đặc biệt. Để nội dung hiển thị nhất quán, ứng dụng Java/Spring cần xử lý văn bản theo Unicode từ lúc nhận dữ liệu, chuẩn hóa và tạo payload JSON cho tới khi Slack hiển thị thông điệp. Những lỗi thường gặp như mất dấu, ký tự thành ô vuông, emoji bị tách đôi hoặc mention ngoài ý muốn thường xuất phát từ việc xử lý chuỗi theo byte hoặc theo đơn vị UTF-16 thay vì theo ký tự Unicode mà người dùng nhìn thấy.

Trong hệ thống thông báo Slack, văn bản nên được tạo từ dữ liệu nghiệp vụ đã được kiểm tra. Formatter cần phân biệt nội dung thuần với nội dung có cú pháp Slack mrkdwn, giữ nguyên dấu tiếng Việt, dùng emoji có chủ đích và tạo fallback text dễ hiểu khi giao diện không hiển thị đầy đủ Block Kit.

```mermaid
flowchart TD
    A[Du lieu nghiep vu va van ban nguoi dung] --> B[Kiem tra va chuan hoa Unicode]
    B --> C[Chon plain_text hoac mrkdwn]
    C --> D[Escape du lieu dong va kiem soat mention]
    D --> E[Tao text, blocks va fallback]
    E --> F[Ma hoa JSON UTF-8]
    F --> G[Slack Web API hoac Incoming Webhook]
    G --> H[Slack hien thi tren nhieu thiet bi]
```

## 1. Unicode và UTF-8 trong thông báo Slack

Unicode gán mã cho ký tự của nhiều hệ chữ, bao gồm chữ Latin có dấu tiếng Việt, chữ Hán, chữ Nhật, chữ Hàn và emoji. UTF-8 là một cách mã hóa các mã Unicode thành byte. Khi gửi JSON tới Slack, ứng dụng nên dùng HTTP client và JSON serializer hỗ trợ UTF-8 đúng chuẩn, đồng thời khai báo `Content-Type: application/json; charset=utf-8` khi phù hợp với client.

Ví dụ payload có tiếng Việt:

```json
{
  "text": "Cảnh báo: giao dịch thanh toán đã thất bại. Vui lòng kiểm tra trạng thái trước khi thử lại."
}
```

JSON có thể chứa ký tự Unicode trực tiếp như `Cảnh báo` hoặc biểu diễn bằng escape dạng `\uXXXX`. Hai cách biểu diễn có thể tương đương sau khi parser giải mã. Không cần tự chuyển toàn bộ tiếng Việt thành chuỗi `\u` nếu serializer đã xử lý Unicode đúng.

Tránh các bước chuyển mã không cần thiết như lấy byte theo charset mặc định của máy rồi dựng lại chuỗi bằng charset khác. Ví dụ, `new String(bytes)` phụ thuộc charset mặc định của môi trường nếu không chỉ định charset; hành vi có thể khác giữa máy phát triển và production. Khi phải chuyển đổi byte, hãy chỉ rõ `StandardCharsets.UTF_8`.

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
```

Với Spring `RestClient`, `WebClient` hoặc Slack Java SDK, hãy để message converter/SDK serialize đối tượng thành JSON. Không tự nối chuỗi JSON bằng phép cộng vì dấu ngoặc kép, dấu xuống dòng, dấu gạch chéo và ký tự Unicode cần được escape đúng quy tắc JSON.

## 2. Tiếng Việt có dấu và Unicode normalization

Một ký tự nhìn thấy trên màn hình đôi khi có thể được biểu diễn bằng nhiều chuỗi mã Unicode tương đương. Ví dụ, chữ `ế` có thể được biểu diễn bằng một mã dựng sẵn hoặc bằng chữ `e` kết hợp dấu mũ và dấu sắc. Người đọc thường thấy giống nhau, nhưng so sánh chuỗi theo từng mã có thể cho kết quả khác.

Unicode normalization đưa các chuỗi tương đương về một dạng chuẩn. Với văn bản tiếng Việt, NFC thường là lựa chọn phù hợp khi ứng dụng cần so sánh, tìm kiếm, tạo khóa hoặc kiểm tra dữ liệu nhất quán. Không nên dùng NFKC một cách máy móc cho mọi nội dung vì dạng tương thích có thể thay đổi những khác biệt mà một số nghiệp vụ cần giữ lại.

Java cung cấp `java.text.Normalizer`:

```java
import java.text.Normalizer;

public final class TextNormalizer {
    private TextNormalizer() {}

    public static String toNfc(String value) {
        if (value == null) {
            return null;
        }
        return Normalizer.normalize(value, Normalizer.Form.NFC);
    }
}
```

Có thể chuẩn hóa văn bản người dùng trước khi so sánh hoặc lập chỉ mục. Với nội dung hiển thị, hãy cân nhắc giữ nguyên văn bản nguồn trong dữ liệu nghiệp vụ và chuẩn hóa bản dùng cho tìm kiếm/so sánh. Không xóa dấu tiếng Việt để “tránh lỗi font”; việc đó làm giảm khả năng đọc và có thể khiến tên riêng hoặc nội dung nghiệp vụ trở nên mơ hồ.

Ví dụ kiểm tra hai dạng Unicode:

```java
String first = "ế";
String second = "e\u0302\u0301";

boolean sameAfterNormalization = Normalizer.normalize(first, Normalizer.Form.NFC)
    .equals(Normalizer.normalize(second, Normalizer.Form.NFC));
```

Kết quả so sánh sau NFC có thể là `true` dù chuỗi đầu vào ban đầu không giống nhau theo phép `String.equals`. Điều này hữu ích cho tra cứu và chống trùng, nhưng không có nghĩa cần ghi đè dữ liệu gốc trong mọi trường hợp.

## 3. Đếm độ dài chuỗi đúng cách

Trong Java, `String.length()` trả về số đơn vị mã UTF-16, không phải số ký tự mà người đọc nhìn thấy. Một emoji ngoài Basic Multilingual Plane có thể chiếm hai đơn vị UTF-16. Một emoji kết hợp với màu da, ký tự nối zero-width joiner (ZWJ) hoặc dấu biến thể có thể gồm nhiều mã Unicode nhưng hiển thị như một biểu tượng.

Ví dụ:

```java
String text = "A🙂B";

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());
```

Hai giá trị có thể khác nhau. `codePointCount` đếm Unicode code point và tránh xem cặp surrogate là hai ký tự độc lập, nhưng vẫn chưa đếm chính xác grapheme cluster mà người dùng cảm nhận là một ký tự. Ví dụ emoji gia đình có thể gồm nhiều code point được nối với nhau nhưng hiển thị thành một hình.

Khi giới hạn độ dài payload theo quy tắc hiển thị, không cắt chuỗi tùy tiện bằng `substring(0, limit)`. Cách đó có thể cắt giữa một cặp surrogate, dấu kết hợp hoặc chuỗi emoji ZWJ. Nếu yêu cầu cắt theo ký tự người dùng nhìn thấy, dùng thư viện hỗ trợ grapheme cluster như ICU4J và kiểm thử với các chuỗi emoji thực tế. Đồng thời, đối chiếu giới hạn của từng Slack field/block vì giới hạn API có thể được quy định theo độ dài chuỗi chứ không theo số glyph trên màn hình.

## 4. Emoji Unicode và emoji shortcode của Slack

Slack có thể hiển thị emoji được gửi dưới dạng ký tự Unicode trực tiếp hoặc cú pháp shortcode như `:warning:` và `:white_check_mark:` trong nội dung hỗ trợ mrkdwn. Cả hai cách đều hữu ích, nhưng có đặc điểm khác nhau.

| Cách biểu diễn | Ví dụ | Khi nên dùng |
|---|---|---|
| Unicode trực tiếp | `⚠️`, `✅`, `🚀` | Nội dung ngắn, cần tự nhiên và dễ đọc ở nhiều nơi |
| Slack shortcode | `:warning:`, `:white_check_mark:`, `:rocket:` | Muốn mã nguồn dễ tìm kiếm và biểu tượng nhất quán trong mrkdwn |
| Custom emoji của workspace | `:team_status:` | Chỉ khi workspace đã định nghĩa emoji đó và người nhận có thể xem |

Shortcode phải được Slack nhận diện. Tên emoji tùy chỉnh chỉ tồn tại trong workspace đã tạo nó; một workspace khác có thể không có cùng tên. Với nội dung đa workspace hoặc cần tái sử dụng ngoài Slack, nên có fallback bằng từ ngữ hoặc emoji Unicode phổ biến.

Không dùng emoji làm tín hiệu duy nhất cho trạng thái. Ví dụ, chỉ gửi `🚨` không cho biết hệ thống nào gặp lỗi hoặc ai cần xử lý. Hãy kết hợp biểu tượng với nhãn rõ ràng:

```text
🚨 [HIGH] Thanh toán PAY-1042 thất bại trong production.
✅ Đã khôi phục dịch vụ customer-sync.
⚠️ Hàng đợi notification đang tăng nhanh; cần kiểm tra worker.
```

Emoji có thể được hiển thị khác nhau giữa hệ điều hành, font và phiên bản Slack. Một biểu tượng có thể có màu hoặc hình dáng hơi khác nhau; vì vậy hãy chọn emoji phổ biến, dễ nhận biết và không mang ý nghĩa mơ hồ trong ngữ cảnh vận hành.

## 5. Emoji trong `plain_text` và `mrkdwn`

Block Kit text object có hai kiểu phổ biến:

- `plain_text`: hiển thị văn bản mà không diễn giải cú pháp mrkdwn. Phù hợp với tiêu đề, nhãn, mã định danh và dữ liệu người dùng.
- `mrkdwn`: diễn giải cú pháp Slack như nhấn mạnh, liên kết, mention và shortcode emoji.

Ví dụ một `section` dùng cả hai kiểu:

```json
{
  "type": "section",
  "fields": [
    {
      "type": "plain_text",
      "text": "Môi trường\nproduction"
    },
    {
      "type": "mrkdwn",
      "text": "*Trạng thái*\n:warning: Cần kiểm tra"
    }
  ]
}
```

Với `plain_text`, có thể đưa emoji Unicode trực tiếp vào text nếu cần. Với `mrkdwn`, có thể dùng shortcode hoặc Unicode tùy nội dung và cách hiển thị mong muốn. Không giả định shortcode luôn được phân tích trong mọi trường plain text.

Nếu dùng trường `emoji` của text object, hãy tuân theo schema Block Kit và hành vi của loại text object tương ứng trong phiên bản API/SDK đang dùng. Không tự thêm trường vào object mà không kiểm tra schema. Một payload hợp lệ cần đúng `type`, `text` và các thuộc tính được hỗ trợ.

## 6. Emoji kết hợp, màu da và ZWJ

Một số emoji không phải là một mã Unicode đơn lẻ. Chúng có thể gồm:

- Emoji cơ bản và variation selector để chọn cách hiển thị dạng emoji.
- Emoji cộng với modifier màu da.
- Hai hoặc nhiều emoji nối bằng zero-width joiner (ZWJ) để tạo hình kết hợp.
- Cờ được tạo từ các regional indicator code point.
- Ký tự và dấu kết hợp tạo thành một grapheme hiển thị.

Ví dụ, một emoji nghề nghiệp hoặc gia đình có thể gồm nhiều code point. Khi ứng dụng xử lý chuỗi, không nên giả định mỗi emoji chiếm một `char` Java hoặc một vị trí `substring`.

Đối với nội dung vận hành, nên chọn emoji đơn giản và phổ biến nếu không cần biểu đạt chi tiết về người hoặc danh tính. Nếu người dùng có thể nhập emoji, giữ nguyên chuỗi Unicode hợp lệ và tránh tự tách hoặc tái tạo từng phần. Không loại bỏ zero-width joiner hay variation selector bằng một bộ lọc ký tự chung, vì thao tác đó có thể làm thay đổi hình emoji.

## 7. Xử lý ký tự đặc biệt trong Slack mrkdwn

Slack mrkdwn có cú pháp riêng. Trong văn bản mrkdwn, các ký tự `&`, `<` và `>` có ý nghĩa đặc biệt và cần được escape khi chúng xuất phát từ dữ liệu động không tin cậy. Nếu không, một chuỗi đầu vào có thể bị hiểu thành cú pháp link hoặc mention.

Ví dụ hàm escape:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Phải escape `&` trước `<` và `>` để không escape lại các entity vừa tạo. Hàm này chỉ xử lý các ký tự đặc biệt cơ bản của Slack mrkdwn; nó không phải bộ lọc HTML tổng quát và không thay thế kiểm tra URL, mention hay nội dung theo chính sách ứng dụng.

Nếu cần mention một user hoặc channel, không escape rồi hy vọng Slack tự nhận diện. Hãy tạo cú pháp mention từ ID đã được xác minh và cho phép, ví dụ `<@U0123456789>`. Không ghép tên hiển thị hoặc dữ liệu người dùng trực tiếp thành mention. Đặc biệt, không cho phép chuỗi tùy ý kích hoạt `@here`, `@channel` hoặc `@everyone` ngoài chính sách cảnh báo.

Với trường không cần định dạng, ưu tiên `plain_text`. Cách này giảm rủi ro cú pháp mrkdwn và giúp nội dung tiếng Việt có dấu hiển thị như văn bản thông thường.

## 8. Dấu xuống dòng, tab và khoảng trắng

Thông báo tiếng Việt thường dùng dấu xuống dòng để tách tiêu đề, mã đối tượng và hướng xử lý. Trong JSON, xuống dòng bên trong chuỗi phải được escape thành `\n` khi viết JSON thủ công; khi dùng serializer, truyền chuỗi Java có ký tự newline và để serializer xử lý.

Ví dụ:

```java
String message = "Thanh toán thất bại\n"
    + "Mã giao dịch: PAY-1042\n"
    + "Môi trường: production\n"
    + "Hành động: kiểm tra trạng thái trước khi thử lại.";
```

Không xóa toàn bộ whitespace hoặc chuyển mọi khoảng trắng liên tiếp thành một dấu cách nếu nội dung có bố cục. Ngược lại, cũng không tạo quá nhiều dòng trống làm thông điệp dài. Với dữ liệu copy từ email, HTML hoặc hệ thống ngoài, hãy chuẩn hóa line ending (`\r\n`, `\r`) thành `\n` khi phù hợp và loại bỏ ký tự điều khiển không cần thiết.

Không loại bỏ dấu tiếng Việt hoặc chuyển chữ hoa/thường tùy tiện để làm sạch văn bản. Nếu cần tạo khóa tìm kiếm không dấu, hãy tạo một trường dẫn xuất riêng, không thay thế nội dung gốc hiển thị trong Slack.

## 9. Nội dung đa ngôn ngữ và locale

Một ứng dụng có thể gửi thông báo tới nhiều nhóm sử dụng ngôn ngữ khác nhau. Nên tách dữ liệu sự kiện khỏi bước dịch và định dạng. Event chứa thông tin trung lập như loại sự kiện, mã giao dịch, thời điểm và mức độ; formatter chọn template theo locale của recipient hoặc workspace.

Ví dụ cấu trúc template:

| Locale | Tiêu đề | Nội dung |
|---|---|---|
| `vi-VN` | Thanh toán thất bại | Giao dịch `{paymentId}` thất bại trong `{environment}`. |
| `en-US` | Payment failed | Payment `{paymentId}` failed in `{environment}`. |
| `ja-JP` | 決済に失敗しました | `{paymentId}` の決済が `{environment}` で失敗しました。 |

Không ghép câu bằng cách nối từng mảnh theo thứ tự cố định nếu ngôn ngữ có trật tự từ khác nhau. Dùng template hoặc thư viện message formatting có hỗ trợ locale. Định dạng ngày giờ, số và tiền tệ theo locale phù hợp, nhưng vẫn ghi rõ múi giờ trong thông báo vận hành khi thời điểm có ý nghĩa.

Java hỗ trợ `Locale` và `DateTimeFormatter`:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

DateTimeFormatter formatter = DateTimeFormatter
    .ofPattern("dd/MM/uuuu HH:mm:ss", Locale.forLanguageTag("vi-VN"))
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String occurredAt = formatter.format(Instant.now());
```

Ví dụ trên chọn múi giờ Việt Nam cho người nhận ở Việt Nam. Nếu channel có người trực ở nhiều khu vực, hãy dùng UTC hoặc hiển thị múi giờ rõ ràng để tránh hiểu nhầm. Không giả định ngôn ngữ của server cũng là locale của người nhận.

## 10. Thiết kế fallback text cho đa ngôn ngữ và emoji

Khi payload có Block Kit, trường `text` cấp cao nhất nên tóm tắt thông tin quan trọng bằng ngôn ngữ mà nhóm nhận hiểu. Không nên để fallback chỉ chứa emoji hoặc một tiêu đề thiếu ngữ cảnh.

Ví dụ:

```json
{
  "text": "[HIGH] Thanh toán PAY-1042 thất bại trong production. Nhóm payments cần kiểm tra giao dịch trước khi thử lại.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "🚨 Thanh toán thất bại"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mã giao dịch:* PAY-1042\n*Trạng thái:* :warning: Cần kiểm tra"
      }
    }
  ]
}
```

Fallback text không nhất thiết lặp lại từng chi tiết trang trí trong block. Nó nên chứa ý nghĩa chính, đối tượng và hành động. Nếu gửi cùng loại thông báo tới nhiều nhóm ngôn ngữ, tạo fallback theo locale của người nhận thay vì dùng một câu tiếng Việt cho mọi workspace.

## 11. Giới hạn độ dài và cắt văn bản an toàn

Slack đặt giới hạn độ dài cho các trường và block khác nhau. Giới hạn có thể khác giữa message text, header, section, button label và các thành phần khác; hãy kiểm tra tài liệu Slack cho method và block đang sử dụng thay vì áp dụng một con số chung cho mọi trường.

Khi nội dung vượt giới hạn:

- Rút gọn phần mô tả nhưng giữ mã tham chiếu và hành động cần thiết.
- Đưa chi tiết dài như stack trace vào hệ thống log có kiểm soát truy cập.
- Chia báo cáo lớn thành nhiều thông điệp có liên kết hoặc dùng digest.
- Cắt theo grapheme cluster nếu phải cắt nội dung hiển thị, không cắt giữa surrogate pair, dấu kết hợp hoặc chuỗi ZWJ.
- Giữ fallback text đủ ý nghĩa ngay cả khi block chi tiết bị rút gọn.

`String.length()` không phải số ký tự hiển thị. `codePointCount()` an toàn hơn khi cần đếm code point, nhưng không đảm bảo ranh giới emoji kết hợp. Với yêu cầu cắt chính xác theo grapheme cluster, dùng ICU4J hoặc thư viện Unicode phù hợp, và kiểm thử với tiếng Việt có dấu cùng emoji nhiều code point.

## 12. Ví dụ formatter Java cho nội dung tiếng Việt

Ví dụ dưới đây chuẩn hóa văn bản theo NFC, escape dữ liệu động dùng trong mrkdwn và tạo fallback text cùng Block Kit. Dữ liệu định danh được kiểm tra trước khi đưa vào link hoặc message.

```java
import java.text.Normalizer;
import java.util.List;
import java.util.Map;

public class SlackVietnameseFormatter {
    public Map<String, Object> paymentFailed(
        String paymentId,
        String environment,
        String reason
    ) {
        String safePaymentId = normalize(paymentId);
        String safeEnvironment = normalize(environment);
        String safeReason = escapeMrkdwn(normalize(reason));

        String fallback = "[HIGH] Thanh toán " + safePaymentId
            + " thất bại trong " + safeEnvironment
            + ". Vui lòng kiểm tra trạng thái giao dịch.";

        List<Map<String, Object>> blocks = List.of(
            Map.of(
                "type", "header",
                "text", Map.of(
                    "type", "plain_text",
                    "text", "🚨 Thanh toán thất bại"
                )
            ),
            Map.of(
                "type", "section",
                "fields", List.of(
                    Map.of("type", "plain_text", "text", "Mã giao dịch\n" + safePaymentId),
                    Map.of("type", "plain_text", "text", "Môi trường\n" + safeEnvironment)
                )
            ),
            Map.of(
                "type", "section",
                "text", Map.of(
                    "type", "mrkdwn",
                    "text", "*Nguyên nhân:* " + safeReason
                )
            )
        );

        return Map.of("text", fallback, "blocks", blocks);
    }

    private String normalize(String value) {
        if (value == null) {
            return "";
        }
        return Normalizer.normalize(value, Normalizer.Form.NFC);
    }

    private String escapeMrkdwn(String value) {
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Đây là ví dụ formatter, chưa bao gồm kiểm tra domain, xác thực mã giao dịch hoặc chính sách che dữ liệu. Trong ứng dụng thực tế, URL nên được tạo từ route nội bộ đã kiểm soát. Nếu `reason` có thể chứa nội dung dài, hãy giới hạn theo ranh giới grapheme cluster hoặc chuyển chi tiết sang trang log. Nếu trường không cần định dạng, ưu tiên `plain_text` thay vì escape rồi đưa vào mrkdwn.

## 13. Kiểm thử Unicode, tiếng Việt và emoji

Kiểm thử nên bao gồm dữ liệu thực tế mà ứng dụng có thể nhận, không chỉ chuỗi ASCII. Một bộ kiểm thử tốt sẽ phát hiện lỗi charset, normalization, cắt chuỗi và cú pháp mrkdwn trước khi thông điệp tới channel vận hành.

Các trường hợp nên kiểm tra:

| Dữ liệu đầu vào | Điều cần xác nhận |
|---|---|
| `Cảnh báo giao dịch thất bại` | Dấu tiếng Việt được giữ nguyên sau serialize/deserialize JSON |
| `ế` và `e` kết hợp dấu | NFC tạo biểu diễn nhất quán khi so sánh |
| `🚨`, `✅`, `⚠️` | Emoji không bị mất hoặc thay thành ký tự lỗi |
| Emoji có modifier màu da | Chuỗi không bị cắt giữa các code point |
| Emoji dùng ZWJ | Không xóa ký tự nối làm thay đổi hình |
| `<!here>` trong dữ liệu người dùng | Không kích hoạt mention ngoài ý muốn khi đưa vào mrkdwn |
| Chuỗi có `&`, `<`, `>` | Escape đúng thứ tự trong mrkdwn |
| Văn bản tiếng Nhật hoặc tiếng Hàn | JSON giữ nguyên Unicode và Slack hiển thị đúng |
| Nội dung vượt giới hạn block | Formatter rút gọn hoặc chuyển chi tiết mà không cắt hỏng Unicode |
| Dữ liệu có `\r\n` và tab | Line ending được xử lý theo chính sách mà không phá bố cục |

Unit test cho formatter có thể kiểm tra map trước khi gửi. Integration test có thể serialize payload bằng Jackson, deserialize lại rồi so sánh nội dung Unicode. Nếu cần xác nhận font và hình emoji trên các thiết bị, gửi thử tới channel kiểm thử và kiểm tra trên những client mà nhóm hỗ trợ sử dụng.

## 14. Checklist trước khi gửi thông báo đa ngôn ngữ

- Chuỗi được giữ ở Unicode và serialize JSON bằng UTF-8.
- Tiếng Việt có dấu được bảo toàn; không loại dấu để né lỗi font.
- Normalization được áp dụng có chủ đích, thường dùng NFC cho so sánh.
- Không cắt chuỗi bằng `substring` tại vị trí có thể tách surrogate hoặc grapheme.
- Chọn `plain_text` cho dữ liệu thuần và `mrkdwn` cho nội dung cần định dạng.
- Escape dữ liệu động trong mrkdwn và kiểm soát cú pháp mention.
- Emoji có ý nghĩa rõ ràng; shortcode tùy chỉnh có fallback cho workspace khác.
- Fallback text truyền đạt được sự kiện và hành động mà không phụ thuộc emoji.
- Ngôn ngữ, định dạng thời gian và locale phù hợp với nhóm nhận.
- Nội dung tuân thủ giới hạn của từng Slack field/block và không chứa bí mật.
- Kiểm thử với tiếng Việt, emoji kết hợp và ít nhất một ngôn ngữ ngoài Latin nếu hệ thống hỗ trợ.

## 15. Ví dụ tổng hợp: cảnh báo thanh toán cho nhóm trực tại Việt Nam

Giả sử dịch vụ thanh toán phát sự kiện `PaymentFailed` với mã giao dịch, môi trường, nguyên nhân và thời điểm. Formatter chọn locale `vi-VN`, chuẩn hóa các trường văn bản theo NFC cho mục đích nhất quán, định dạng thời gian theo múi giờ đã chọn và tạo fallback text: `[HIGH] Thanh toán PAY-1042 thất bại trong production. Vui lòng kiểm tra trạng thái giao dịch.`

Block Kit hiển thị tiêu đề `🚨 Thanh toán thất bại`, các trường `Mã giao dịch`, `Môi trường`, một phần nguyên nhân đã escape và liên kết tới trang chi tiết nội bộ. Emoji giúp người trực nhận biết mức độ nhanh hơn nhưng vẫn đi kèm chữ `HIGH` và mô tả cụ thể. Nếu gửi tới nhóm ở Mỹ, formatter có thể chọn template `en-US` và múi giờ phù hợp, trong khi event nghiệp vụ vẫn giữ nguyên dữ liệu.

Payload được serialize bằng thư viện JSON và gửi qua Slack Web API hoặc Incoming Webhook. Adapter ghi nhận kết quả mà không làm thay đổi nội dung Unicode; log chỉ lưu event ID, recipient key, trạng thái và mã lỗi, không ghi token hay webhook URL. Khi nội dung dài, formatter rút gọn an toàn hoặc chuyển chi tiết sang trang được bảo vệ.

Với cách tổ chức này, tiếng Việt có dấu, emoji và các ngôn ngữ khác được xử lý như dữ liệu Unicode xuyên suốt hệ thống. Thông báo vẫn dễ đọc, có ý nghĩa với người nhận và giữ được cấu trúc ổn định khi chạy trên nhiều workspace, hệ điều hành và phiên bản Slack khác nhau.
