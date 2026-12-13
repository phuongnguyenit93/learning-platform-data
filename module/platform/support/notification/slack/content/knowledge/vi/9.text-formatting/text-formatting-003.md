# In đậm, in nghiêng, code, trích dẫn và xuống dòng

## Slack dùng cú pháp mrkdwn riêng

Thông điệp Slack có thể dùng cú pháp định dạng để làm nổi bật thông tin quan trọng, phân tách nội dung và giúp người nhận đọc cảnh báo nhanh hơn. Tuy nhiên, cú pháp Slack `mrkdwn` có một số khác biệt với Markdown thường dùng trong tài liệu hoặc GitHub. Không nên lấy nguyên cú pháp Markdown tiêu chuẩn rồi giả định Slack sẽ hiển thị giống hệt.

Với hệ thống Java/Spring, nội dung thường được gửi qua `chat.postMessage` hoặc đặt trong các text object của Block Kit. Khi gửi bằng Web API, trường `text` thường được Slack xử lý theo mrkdwn mặc định. Trong Block Kit, cần chọn rõ `type: "mrkdwn"` nếu muốn định dạng; `type: "plain_text"` hiển thị văn bản thuần.

```mermaid
flowchart LR
    A[Dữ liệu nghiệp vụ] --> B[Formatter Java]
    B --> C[Slack text hoặc Block Kit]
    C --> D[Slack mrkdwn parser]
    D --> E[Thông điệp hiển thị trong channel]
```

Formatter nên chịu trách nhiệm chuyển dữ liệu nghiệp vụ thành nội dung có cấu trúc. Không để từng service tự ghép cú pháp Slack theo cách riêng, vì dễ dẫn đến thông điệp thiếu nhất quán, xuống dòng sai hoặc vô tình tạo mention không mong muốn.

## Các cú pháp định dạng cơ bản

Slack mrkdwn hỗ trợ một tập cú pháp đơn giản. Bảng sau tóm tắt các cách dùng thường gặp:

| Mục đích | Cú pháp Slack | Ví dụ hiển thị |
|---|---|---|
| In đậm | `*nội dung*` | Cảnh báo khẩn cấp (chữ đậm) |
| In nghiêng | `_nội dung_` | Đang chờ xử lý (chữ nghiêng) |
| Gạch ngang | `~nội dung~` | Đã hủy (gạch ngang) |
| Code nội dòng | `` `nội dung` `` | `HTTP 429` |
| Khối code | Ba dấu backtick mở và đóng khối | Khối nhiều dòng, giữ khoảng trắng |
| Trích dẫn | `> nội dung` ở đầu dòng | Một đoạn được trình bày như trích dẫn |
| Xuống dòng | Ký tự newline trong text | Nội dung chuyển sang dòng kế tiếp |

Một số điểm dễ nhầm:

- Slack dùng một dấu `*` ở mỗi phía cho chữ đậm; cú pháp Markdown thông thường `**chữ đậm**` không phải cách viết mrkdwn cần ưu tiên.
- Slack dùng `_` để in nghiêng và `~` để gạch ngang.
- Không dùng HTML như `<b>` hoặc `<i>` để định dạng nội dung; Slack không phải trình duyệt HTML tổng quát.
- Cú pháp code dùng backtick. Nội dung bên trong code không được xử lý như cú pháp mrkdwn thông thường.
- Không giả định mọi tính năng Markdown như heading `#`, bảng Markdown hoặc danh sách lồng nhau đều được Slack hỗ trợ nguyên vẹn. Nếu cần bố cục rõ, hãy dùng Block Kit.

### In đậm và in nghiêng

In đậm phù hợp với nhãn trạng thái hoặc mức độ nghiêm trọng; in nghiêng phù hợp với chú thích phụ. Không nên định dạng cả thông điệp thành chữ đậm vì sẽ làm mất điểm nhấn.

Ví dụ nội dung gửi trong trường `text`:

```text
*Ticket SUP-4821 cần được xử lý*
Mức độ: *P1 - Critical*
Trạng thái: _Đang chờ người phụ trách_
```

Đối với cảnh báo, nên giữ các trường quan trọng ở vị trí dễ quét: tiêu đề, mức độ, mã đối tượng, người phụ trách và liên kết xử lý. Định dạng chỉ hỗ trợ cách đọc; nó không thay thế việc cung cấp thông tin chính xác.

### Code nội dòng và khối code

Code nội dòng thích hợp để trình bày mã lỗi, tên trường, ID kỹ thuật hoặc một giá trị cấu hình ngắn:

```text
Request thất bại với mã `missing_scope`.
Retry sau `Retry-After: 30` giây.
```

Khối code phù hợp khi cần gửi nhiều dòng log hoặc đoạn cấu hình ngắn. Dùng ba dấu backtick để mở và đóng khối:

````text
Lỗi khi gọi Slack API:
```
POST /api/chat.postMessage
HTTP 200
{"ok":false,"error":"not_in_channel"}
```
````

Trong code block, Slack hiển thị nội dung như văn bản code; không trông đợi cú pháp `*bold*`, mention hoặc link được xử lý như nội dung thông thường. Không gửi log dài hoặc chứa dữ liệu nhạy cảm vào channel. Hãy lọc token, webhook URL, email, dữ liệu khách hàng và các trường bí mật trước khi định dạng log.

### Trích dẫn và xuống dòng

Ký tự `>` ở đầu dòng tạo kiểu trích dẫn. Dùng khi muốn tách một thông tin được trích từ hệ thống nguồn hoặc một ghi chú ngắn:

```text
> Khách hàng đang chờ phản hồi từ bộ phận hỗ trợ.
Nguồn: Ticket SUP-4821
```

Ký tự xuống dòng trong chuỗi gửi tới Slack tạo dòng mới trong thông điệp. Với Java, dùng `\n` trong string hoặc text block để thể hiện newline. Không nối các trường mà không có dấu phân cách, vì Slack có thể hiển thị chúng thành một đoạn khó đọc.

Ví dụ:

```java
String text = "*Ticket SUP-4821 cần được xử lý*\n"
    + "Mức độ: *P1*\n"
    + "Trạng thái: Đang chờ người phụ trách\n"
    + "Mở ticket: <https://support.example.com/tickets/SUP-4821|Xem chi tiết>";
```

Khi dùng Java text block, newline trong nội dung cũng được giữ theo quy tắc của Java. Hãy kiểm tra chuỗi cuối cùng trong unit test để tránh dòng trống thừa hoặc ký tự xuống dòng bị mất khi chuyển đổi dữ liệu.

## Link, mention và tham chiếu Slack

Slack mrkdwn có cú pháp đặc biệt cho liên kết và một số thực thể Slack. Đây không phải HTML anchor hay cú pháp Markdown link dạng `[nhãn](url)`.

### Liên kết có nhãn

Để tạo link có nhãn, dùng dạng `<URL|nhãn>`:

```text
<https://support.example.com/tickets/SUP-4821|Mở ticket SUP-4821>
```

Nên tạo URL từ dữ liệu đã được xác thực và giới hạn hostname được phép. Không đưa URL do người dùng tùy ý nhập trực tiếp vào thông điệp mà không kiểm tra, đặc biệt khi thông báo có thể được nhiều thành viên tin cậy.

### Mention người dùng và channel

Mention người dùng dùng Slack user ID:

```text
<@U012ABCDEF> vui lòng kiểm tra ticket SUP-4821.
```

Tham chiếu channel dùng channel ID:

```text
Trao đổi thêm tại <#C0123456789>.
```

Không dùng tên hiển thị hoặc tên channel thay cho ID trong cú pháp mention. ID ổn định hơn tên và giúp Slack xác định đúng đối tượng. Hệ thống nên lấy ID từ cấu hình hoặc dữ liệu Slack đã xác thực.

Các mention diện rộng dùng cú pháp đặc biệt `<!here>` và `<!channel>` có thể làm gián đoạn nhiều người. Chỉ dùng khi có lý do vận hành rõ ràng và người nhận đã được chọn theo chính sách. Với cảnh báo thường ngày, hãy mention nhóm hoặc người phụ trách cụ thể nếu cần, hoặc chỉ đăng vào channel mà không tạo thông báo diện rộng.

### Link tự động và dữ liệu không tin cậy

Slack có thể tự nhận diện URL trong văn bản. Nếu cần nhãn rõ ràng, dùng cú pháp link có nhãn. Nếu dữ liệu động chứa ký tự đặc biệt hoặc chuỗi giống cú pháp Slack, formatter cần xử lý cẩn thận để tránh biến dữ liệu thành mention hoặc link ngoài ý muốn.

Slack mrkdwn yêu cầu escape một số ký tự đặc biệt trong văn bản thường:

| Ký tự cần hiển thị nguyên dạng | Dạng escape |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

Ví dụ, nếu tiêu đề ticket do người dùng nhập là `A < B & C > D`, hãy escape các ký tự trên trước khi chèn vào mrkdwn. Không escape toàn bộ chuỗi theo HTML một cách tùy tiện; chỉ xử lý các ký tự mà Slack yêu cầu và bảo đảm URL/link hoặc cú pháp mention có chủ đích được tạo riêng.

Một helper Java đơn giản để escape văn bản thường:

```java
static String escapeSlackText(String value) {
    if (value == null) {
        return "";
    }
    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Thứ tự thay thế quan trọng: escape `&` trước để các chuỗi `&lt;` và `&gt;` được tạo sau đó không bị escape lần nữa. Hàm này chỉ xử lý ba ký tự đặc biệt mà Slack yêu cầu escape; nó không trung hòa các dấu định dạng như `*`, `_`, `~` hoặc backtick. Với dữ liệu đầu vào tùy ý, ưu tiên đưa giá trị vào text object `plain_text` của Block Kit. Nếu buộc phải chèn vào mrkdwn, hãy áp dụng quy tắc kiểm tra/chuẩn hóa riêng cho trường đó và không coi helper trên là bộ escape hoàn chỉnh. Không áp dụng helper trực tiếp lên toàn bộ chuỗi mrkdwn đã chứa cú pháp link hoặc mention được tạo có chủ đích.

## Định dạng trong Block Kit

Khi cần thông điệp có nhiều phần, section, context, button hoặc bố cục rõ ràng, hãy dùng Block Kit thay vì cố mô phỏng bố cục bằng nhiều dấu cách hoặc Markdown table.

Trong Block Kit, text object thường dùng một trong hai kiểu:

- `mrkdwn`: Slack phân tích cú pháp định dạng mrkdwn.
- `plain_text`: Slack hiển thị văn bản thuần, không xử lý cú pháp mrkdwn.

Ví dụ payload rút gọn:

```json
{
  "text": "Ticket SUP-4821 cần được xử lý",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Ticket SUP-4821 cần được xử lý*\nMức độ: *P1*"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Trạng thái: Open"
        },
        {
          "type": "mrkdwn",
          "text": "Người phụ trách: <@U012ABCDEF>"
        }
      ]
    }
  ]
}
```

Trường `text` cấp cao nhất là nội dung dự phòng và hữu ích cho notification hoặc client không trình bày đầy đủ blocks. Nên viết nội dung dự phòng ngắn gọn nhưng vẫn nêu được sự kiện chính. Không phải mọi thuộc tính văn bản trong Block Kit đều hỗ trợ cùng một kiểu; hãy dùng schema của từng block và text object tương ứng.

### Chọn mrkdwn hay plain_text

| Trường hợp | Nên dùng | Lý do |
|---|---|---|
| Tiêu đề có chữ đậm, link hoặc mention | `mrkdwn` | Cần Slack xử lý cú pháp định dạng |
| Tên người dùng hoặc giá trị lấy từ dữ liệu ngoài | `plain_text` nếu không cần format | Tránh chuỗi đầu vào bị diễn giải thành cú pháp mrkdwn |
| Mã định danh hoặc trạng thái ngắn | `plain_text` hoặc code inline trong `mrkdwn` | Chọn theo yêu cầu hiển thị |
| Đoạn mô tả có link và nhấn mạnh | `mrkdwn` | Cần link có nhãn hoặc chữ đậm/nghiêng |

Khi phải đưa dữ liệu không tin cậy vào mrkdwn, escape `&`, `<`, `>` và xử lý riêng các dấu định dạng có thể xuất hiện trong giá trị. Khi không cần định dạng, `plain_text` thường đơn giản và an toàn hơn.

## Tổ chức formatter trong Java/Spring

Nên tách dữ liệu nghiệp vụ khỏi chuỗi Slack. Service nguồn tạo DTO mô tả sự kiện; formatter chịu trách nhiệm chọn nội dung, escape dữ liệu và tạo payload; Slack gateway chỉ gửi payload tới Slack.

Ví dụ DTO và formatter đơn giản:

```java
public record SupportAlert(
    String ticketId,
    String title,
    String severity,
    String ticketUrl
) {}

public class SlackMessageFormatter {
    public String format(SupportAlert alert) {
        if (!alert.ticketId().matches("[A-Z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid ticket ID");
        }
        String safeId = alert.ticketId();
        String safeSeverity = Severity.valueOf(alert.severity()).name();
        URI ticketUrl = trustedTicketUrl(alert.ticketUrl());

        return "*Ticket " + safeId + " cần được xử lý*\n"
            + "Mức độ: *" + safeSeverity + "*\n"
            + "<" + ticketUrl + "|Mở ticket>";
    }
}
```

Đây là ví dụ rút gọn: `ticketId` được giới hạn bằng pattern, `severity` được chuyển qua enum và `trustedTicketUrl` đại diện cho bước kiểm tra URL theo allowlist hostname cùng scheme HTTPS. Phần `title` có thể chứa nội dung do người dùng nhập nên được bỏ khỏi chuỗi mrkdwn; nếu cần hiển thị, hãy đặt nó trong text object `plain_text` của Block Kit. Không escape URL đã được kiểm tra theo cách làm hỏng cú pháp link. Cũng cần quyết định trường nào được phép chứa dữ liệu người dùng, tránh để giá trị đầu vào tự tạo mention hoặc định dạng ngoài ý muốn.

Một formatter tốt nên:

- Dùng cùng quy tắc đặt tiêu đề, mức độ, trạng thái và liên kết trong mọi cảnh báo.
- Escape dữ liệu động trước khi chèn vào mrkdwn.
- Chỉ tạo mention từ Slack ID đã xác thực và có chủ đích.
- Không đưa token, webhook URL hoặc dữ liệu nhạy cảm vào nội dung.
- Giữ thông điệp ngắn, có cấu trúc và không gửi mention diện rộng nếu không cần.
- Có thể kiểm thử độc lập mà không gọi Slack thật.

## Ví dụ nội dung cảnh báo hoàn chỉnh

Một cảnh báo text gọn có thể dùng:

```text
*Ticket SUP-4821 cần được xử lý*
Mức độ: *P1 - Critical*
Trạng thái: _Open_
Người phụ trách: <@U012ABCDEF>
Mã lỗi: `PAYMENT_TIMEOUT`
> Khách hàng đang chờ phản hồi.
<https://support.example.com/tickets/SUP-4821|Mở ticket>
```

Nếu cảnh báo cần thêm các trường như thời điểm, hệ thống nguồn và nút mở ticket, dùng Block Kit để chia thành section và action block. Dù dùng text hay blocks, hãy bảo đảm trường dự phòng vẫn truyền đạt sự kiện chính và nội dung không phụ thuộc hoàn toàn vào màu sắc hoặc định dạng.

## Kiểm thử định dạng trước khi gửi

Không nên chỉ kiểm tra rằng formatter trả về một chuỗi không rỗng. Cần kiểm tra cú pháp và các trường hợp dữ liệu động có thể làm thay đổi cách Slack phân tích nội dung.

Các trường hợp nên có trong unit test:

1. Tiêu đề có ký tự `&`, `<` và `>` được escape chính xác.
2. Dữ liệu không tin cậy chứa dấu `*`, `_`, `~` hoặc backtick được đặt trong `plain_text` hoặc được xử lý theo chính sách riêng, không vô tình tạo định dạng ngoài ý muốn.
3. Mã lỗi được đặt trong code inline và không làm vỡ dấu backtick khi đầu vào chứa ký tự đó.
4. URL chỉ được tạo link khi scheme/hostname được cho phép; URL không hợp lệ được hiển thị dưới dạng text đã làm sạch hoặc bị loại bỏ theo chính sách.
5. Mention chỉ được tạo từ Slack user ID đã xác thực; dữ liệu tên hiển thị không tự biến thành mention.
6. Newline được giữ đúng và không tạo dòng trống không cần thiết.
7. Block Kit JSON hợp lệ, `mrkdwn` và `plain_text` được chọn đúng mục đích.
8. Trường `text` dự phòng vẫn có ý nghĩa khi blocks không được hiển thị.

Nên kiểm tra payload bằng test đơn vị và thử render trong workspace thử nghiệm với Slack client thực tế. Một chuỗi trông đúng trong log không đảm bảo hiển thị giống hệt Slack, vì Slack parser và từng block có quy tắc riêng.

## Kết luận

Slack mrkdwn cung cấp cách nhấn mạnh, trích dẫn, hiển thị code, link và mention trong thông điệp. Cú pháp này khác Markdown thông thường: dùng `*bold*`, `_italic_`, `~strike~`, backtick cho code và `<URL|label>` cho link. Hãy giữ newline rõ ràng, escape `&`, `<`, `>` trong dữ liệu thường, chọn `mrkdwn` hoặc `plain_text` đúng mục đích trong Block Kit và kiểm thử payload trước khi gửi. Formatter tập trung giúp cảnh báo Java/Spring dễ đọc, nhất quán và tránh dữ liệu đầu vào vô tình tạo cú pháp hoặc mention ngoài ý muốn.
