# plain_text, mrkdwn và khác biệt với Markdown thông thường

Khi gửi thông báo Slack từ ứng dụng Java/Spring, nội dung văn bản có thể được gửi dưới dạng **plain_text** hoặc **mrkdwn**. Hai kiểu này quyết định Slack hiển thị nội dung như văn bản thuần hay diễn giải một phần cú pháp định dạng. **mrkdwn** có tên gần giống Markdown nhưng chỉ hỗ trợ một tập cú pháp riêng; không thể lấy nguyên tài liệu Markdown thông thường rồi kỳ vọng Slack hiển thị giống trình xem Markdown.

Chọn đúng kiểu văn bản giúp thông báo dễ đọc, tránh link hoặc mention ngoài ý muốn và giữ nguyên dữ liệu do người dùng cung cấp. Với Block Kit, mỗi text object còn phải khai báo đúng trường **type** theo loại block.

## 1. Phân biệt plain_text và mrkdwn

**plain_text** hiển thị nội dung như văn bản thuần. Slack không diễn giải cú pháp in đậm, in nghiêng, liên kết theo cú pháp Slack hay cấu trúc mention. Kiểu này phù hợp với tiêu đề, nhãn, mã tham chiếu, tên dịch vụ hoặc nội dung cần giữ nguyên.

**mrkdwn** cho phép Slack diễn giải một tập cú pháp định dạng riêng, gồm nhấn mạnh, code, liên kết và một số cú pháp đặc thù của Slack như mention user hoặc channel. Kiểu này phù hợp với thông báo có mô tả, liên kết tới dashboard hoặc nhắc người phụ trách.

| Tiêu chí | plain_text | mrkdwn |
|---|---|---|
| Hiển thị văn bản | Văn bản thuần | Văn bản có định dạng theo cú pháp Slack |
| In đậm/in nghiêng/gạch ngang | Không diễn giải cú pháp | Có cú pháp riêng |
| Inline code và code block | Không định dạng theo cú pháp | Có hỗ trợ dấu backtick |
| Liên kết | Không diễn giải cú pháp link Slack | Có thể dùng cú pháp link của Slack |
| Mention user/channel | Hiển thị chuỗi literal | Có thể tạo mention bằng ID Slack |
| Dữ liệu do người dùng nhập | Phù hợp khi cần hiển thị nguyên văn | Cần escape ký tự đặc biệt và kiểm soát mention |
| Block Kit | Hỗ trợ ở những trường cho phép plain_text | Hỗ trợ ở những trường cho phép mrkdwn |

Không phải trường văn bản nào của Block Kit cũng chấp nhận cả hai kiểu. Ví dụ, Header block yêu cầu **plain_text**; Section block cho phép **plain_text** hoặc **mrkdwn**. Luôn kiểm tra schema của block trước khi tạo payload.

## 2. Cú pháp mrkdwn của Slack

Slack mrkdwn có một số cú pháp quen thuộc, nhưng ký hiệu và cách diễn giải khác Markdown thông thường.

### 2.1. Nhấn mạnh văn bản

| Mục đích | Cú pháp Slack | Ví dụ hiển thị |
|---|---|---|
| In đậm | Dấu sao đơn ở hai bên, ví dụ `*nội dung*` | **nội dung** |
| In nghiêng | Dấu gạch dưới đơn ở hai bên, ví dụ `_nội dung_` | *nội dung* |
| Gạch ngang | Dấu ngã đơn ở hai bên, ví dụ `~nội dung~` | ~~nội dung~~ |
| Inline code | Một dấu backtick ở hai bên, ví dụ `nội dung` | Mã hiển thị dạng code |
| Code block | Ba dấu backtick ở đầu và cuối khối | Khối code riêng |

Ví dụ một thông báo:

~~~text
*Cảnh báo:* dịch vụ _payment-api_ đang chậm.
Mã sự cố: `INC-2026-031`
Trạng thái: ~Đang xử lý~
~~~

Slack sẽ diễn giải các dấu định dạng theo mrkdwn. Nếu gửi cùng chuỗi đó dưới dạng plain_text, các dấu sao, gạch dưới, dấu ngã và backtick sẽ được hiển thị như ký tự thông thường.

### 2.2. Xuống dòng và danh sách

Slack mrkdwn hỗ trợ xuống dòng trong nội dung. Có thể dùng ký tự xuống dòng thật trong chuỗi. Slack không tự động tạo danh sách có cấu trúc giống Markdown chỉ vì mỗi dòng bắt đầu bằng dấu gạch nối hoặc dấu sao.

Để tạo danh sách dễ đọc, dùng ký tự bullet hoặc dấu đầu dòng trực tiếp:

~~~text
*Các bước xử lý*
• Kiểm tra database
• Xác minh kết nối mạng
• Cập nhật trạng thái incident
~~~

Khi nội dung được tạo trong Java, dùng ký tự newline trong chuỗi hoặc để JSON serializer xử lý xuống dòng. Không tự nối JSON bằng cách chèn dấu xuống dòng vào giữa cấu trúc JSON.

### 2.3. Trích dẫn và code

Có thể dùng dấu lớn hơn ở đầu dòng để trình bày nội dung trích dẫn:

~~~text
> Database connection timeout
> Retry count exceeded
~~~

Dùng một dấu backtick cho đoạn code ngắn:

~~~text
Request ID: `req-8f2a`
~~~

Dùng ba dấu backtick cho khối code. Trong payload thực tế, ba dấu backtick phải liền nhau ở đầu và cuối khối:

~~~text
```
java -jar support-notifier.jar
```
~~~

Code block giúp Slack hiển thị nội dung kỹ thuật dễ đọc, nhưng không thay thế việc giới hạn độ dài log hoặc loại bỏ secret trước khi gửi. Không đưa access token, password, webhook URL hoặc dữ liệu cá nhân vào khối code.

### 2.4. Liên kết theo cú pháp Slack

Markdown thông thường dùng nhãn trong ngoặc vuông, theo sau là URL trong ngoặc tròn. Slack mrkdwn dùng dấu ngoặc nhọn và dấu phân cách |:

~~~text
<https://status.example.com|Mở trang trạng thái>
~~~

Nếu không cần nhãn, có thể gửi URL trong dấu ngoặc nhọn:

~~~text
<https://status.example.com>
~~~

Slack cũng có thể tự nhận diện URL trong nội dung. Khi cần nhãn link rõ ràng, nên dùng cú pháp Slack thay vì cú pháp Markdown thông thường.

Một số ví dụ không tương đương:

| Markdown thông thường | Slack mrkdwn |
|---|---|
| In đậm bằng hai dấu sao ở mỗi bên | In đậm bằng một dấu sao ở mỗi bên |
| Link theo dạng [Dashboard](URL) | Link theo dạng <URL|Dashboard> |
| # Incident report | Không có cú pháp heading tương ứng |
| - Item | Dùng ký tự bullet hoặc dấu đầu dòng trong nội dung |

Không gửi nguyên cú pháp Markdown link với kỳ vọng Slack sẽ chuyển thành liên kết có nhãn. Slack có thể hiển thị nó như văn bản thường.

### 2.5. Mention user, channel và nhóm người nhận

Slack mrkdwn có cú pháp mention dựa trên ID do Slack cung cấp:

| Đối tượng | Cú pháp | Ý nghĩa |
|---|---|---|
| User | `<@U012ABCDEF>` | Nhắc một thành viên cụ thể |
| Channel | `<#C012ABCDEF>` | Hiển thị liên kết tới channel |
| Nhóm user | `<!subteam^S012ABCDEF>` | Nhắc một user group |
| Mọi người trong channel | `<!here>` hoặc `<!channel>` | Có thể tạo thông báo tới nhiều thành viên |

Dùng ID thật lấy từ Slack API hoặc cấu hình được quản lý. Không tự ghép mention từ tên hiển thị hoặc email. Đối với user group, cần dùng đúng group ID và cú pháp Slack tương ứng.

Các mention như `<!here>`, `<!channel>` hoặc `<!everyone>` có thể làm nhiều người nhận thông báo. Chỉ dùng khi thực sự cần thiết và phù hợp với chính sách cảnh báo của nhóm. Tránh đưa chuỗi mention do người dùng nhập trực tiếp vào payload mrkdwn.

### 2.6. Emoji

Slack mrkdwn hỗ trợ shortcode emoji, ví dụ:

~~~text
:warning: Cảnh báo
:white_check_mark: Hoàn tất
:information_source: Thông tin
~~~

Emoji shortcode là cách biểu diễn riêng của Slack. Không nên giả định mọi tên emoji từ một hệ thống khác đều tồn tại trong Slack. Với plain_text, object có thể có thuộc tính **emoji** để điều khiển việc chuyển shortcode emoji thành hình ảnh emoji theo schema của Slack.

## 3. Markdown thông thường khác Slack mrkdwn như thế nào?

Markdown là họ cú pháp đánh dấu được nhiều công cụ tài liệu sử dụng. Slack mrkdwn là tập cú pháp riêng cho nội dung message và Block Kit. Một số khác biệt quan trọng:

| Thành phần | Markdown thông thường | Slack mrkdwn |
|---|---|---|
| In đậm | Hai dấu sao hoặc hai dấu gạch dưới | Một dấu sao |
| In nghiêng | Một dấu sao hoặc một dấu gạch dưới | Một dấu gạch dưới |
| Gạch ngang | Hai dấu ngã trong nhiều trình render | Một dấu ngã |
| Link có nhãn | Nhãn trong ngoặc vuông, URL trong ngoặc tròn | <URL|label> |
| Heading | Dấu # trước tiêu đề | Không hỗ trợ heading bằng dấu #; dùng Header block hoặc định dạng phù hợp |
| Danh sách | Dấu gạch nối hoặc số thứ tự | Không tự động parse thành danh sách Markdown; dùng bullet/ký tự và xuống dòng |
| Bảng | Cú pháp pipe table trong nhiều renderer | Không hỗ trợ bảng Markdown; dùng Block Kit hoặc bố cục text |
| Mention | Không có cú pháp mention Slack chuẩn | <@USER_ID>, <#CHANNEL_ID> |
| Emoji | Phụ thuộc renderer | Có shortcode như :warning: |
| Code | Backtick và code fence | Backtick và code fence theo cú pháp Slack |

Vì vậy, nội dung Markdown từ README, issue hoặc tài liệu nội bộ cần được chuyển đổi trước khi gửi Slack nếu muốn giữ đúng định dạng. Không chỉ thay dấu in đậm; link, heading, bảng, danh sách và mention đều cần được xử lý theo mục đích hiển thị.

### 3.1. Ví dụ chuyển đổi Markdown sang Slack mrkdwn

Markdown đầu vào:

~~~text
# Incident: Payment API

**Mức độ:** Critical

Xem [Dashboard](https://status.example.com).

- Service: payment-api
- Owner: Linh
~~~

Slack mrkdwn tương ứng:

~~~text
*Incident: Payment API*

*Mức độ:* Critical

Xem <https://status.example.com|Dashboard>.

• Service: `payment-api`
• Owner: Linh
~~~

Nếu muốn tiêu đề có cấp bậc trực quan, có thể dùng Header block thay vì giả lập heading bằng dấu #. Nếu cần bảng, hãy cân nhắc Section block với fields hoặc chia thành nhiều section.

### 3.2. Không coi mrkdwn là bộ chuyển đổi Markdown

Slack không cung cấp cam kết rằng mọi cú pháp Markdown phổ biến đều được diễn giải. Một số trình render Markdown hỗ trợ bảng, heading, HTML hoặc danh sách lồng nhau; Slack mrkdwn không phải trình render đầy đủ cho các tính năng đó.

Nếu ứng dụng nhận Markdown từ nguồn khác, có thể xây dựng một bước chuyển đổi có giới hạn:

1. Xác định những cú pháp đầu vào mà hệ thống thực sự sử dụng.
2. Chuyển cú pháp đó sang Slack mrkdwn hoặc Block Kit.
3. Escape nội dung động do người dùng cung cấp.
4. Kiểm tra payload theo schema Slack.
5. Gửi thử nghiệm và kiểm tra trên Slack client.

Không dùng regex thay thế toàn bộ Markdown phức tạp nếu tài liệu đầu vào có code fence, link lồng nhau hoặc bảng. Với nhu cầu tài liệu phong phú, chuyển đổi sang các Block Kit block có cấu trúc thường dễ kiểm soát hơn.

## 4. Dùng plain_text và mrkdwn trong Block Kit

Block Kit sử dụng **text object** để chỉ rõ kiểu nội dung. Ví dụ object plain_text:

~~~json
{
  "type": "plain_text",
  "text": "Deployment completed",
  "emoji": true
}
~~~

Object mrkdwn:

~~~json
{
  "type": "mrkdwn",
  "text": "*Deployment completed*\nService: `payment-api`",
  "verbatim": true
}
~~~

**plain_text** phù hợp cho nội dung cần hiển thị nguyên văn. Thuộc tính **emoji** điều khiển việc chuyển shortcode emoji trong plain text theo khả năng của Slack. **mrkdwn** bật cú pháp định dạng Slack. Thuộc tính **verbatim** trong mrkdwn object điều khiển việc Slack tự động phân tích một số nội dung như URL, tên channel hoặc tên user; nó không biến mrkdwn thành plain_text và không vô hiệu hóa cú pháp mrkdwn được viết rõ trong chuỗi.

### 4.1. Ví dụ Section block

Section block cho phép dùng plain_text hoặc mrkdwn:

~~~json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* `payment-api`\n*Status:* :warning: Degraded"
      }
    }
  ]
}
~~~

Nếu nội dung không cần định dạng:

~~~json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "plain_text",
        "text": "Service: payment-api\nStatus: Degraded",
        "emoji": true
      }
    }
  ]
}
~~~

### 4.2. Ví dụ Header block và Context block

Header block yêu cầu text object dạng plain_text:

~~~json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Production incident",
    "emoji": true
  }
}
~~~

Context block có thể dùng các text object phù hợp với schema của phần tử:

~~~json
{
  "type": "context",
  "elements": [
    {
      "type": "plain_text",
      "text": "Incident: INC-2026-031"
    },
    {
      "type": "mrkdwn",
      "text": "<https://status.example.com|Status page>"
    }
  ]
}
~~~

Không áp dụng một kiểu text object cho mọi block. Hãy đối chiếu tài liệu Block Kit của loại block cụ thể, vì một số block chỉ chấp nhận plain_text hoặc giới hạn kiểu phần tử con.

### 4.3. Message text bên ngoài Block Kit

Khi gọi **chat.postMessage**, ứng dụng có thể gửi trường **text** cấp cao nhất và **blocks**. Trường text có thể dùng mrkdwn theo mặc định; tham số **mrkdwn** của phương thức gửi có thể tắt việc diễn giải mrkdwn cho phần text đó.

Ví dụ:

~~~json
{
  "channel": "C012ABCDEF",
  "text": "Deployment completed for payment-api.",
  "mrkdwn": false,
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Deployment completed*\nService: `payment-api`"
      }
    }
  ]
}
~~~

Thiết lập ở message-level và text object trong Block Kit có phạm vi riêng. Khi cần định dạng trong block, khai báo **type: mrkdwn** ngay trên text object tương ứng. Đừng dựa vào một cờ ở cấp message để thay thế việc khai báo type cho từng block.

Nếu message có blocks, trường **text** cấp cao nhất còn có vai trò nội dung dự phòng cho thông báo và trình đọc màn hình. Trình đọc màn hình thường ưu tiên trường text cấp cao nhất thay vì duyệt mọi block. Vì vậy, hãy cung cấp một câu tóm tắt có ý nghĩa, hoặc thiết kế nội dung block sao cho thông tin quan trọng cũng có trong phần dự phòng phù hợp.

## 5. Escape nội dung động và tránh mention ngoài ý muốn

Một lỗi thường gặp là ghép dữ liệu do người dùng nhập vào chuỗi mrkdwn. Các ký tự đặc biệt có thể bị Slack diễn giải thành link hoặc mention.

Trong mrkdwn, cần escape các ký tự literal sau khi đưa nội dung động vào vùng định dạng:

| Ký tự | Cách escape |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

Escape dấu ampersand trước, rồi mới escape dấu nhỏ hơn và dấu lớn hơn để không escape lặp các entity vừa tạo.

Ví dụ, người dùng nhập:

~~~text
Please check <@U012ABCDEF> & <https://evil.example>
~~~

Nếu đưa nguyên văn vào mrkdwn, Slack có thể diễn giải các đoạn trong dấu ngoặc nhọn thành mention hoặc liên kết. Hãy escape trước khi chèn vào phần text mrkdwn:

~~~text
Please check &lt;@U012ABCDEF&gt; &amp; &lt;https://evil.example&gt;
~~~

Ví dụ hàm Java:

~~~java
public final class SlackTextEscaper {
    private SlackTextEscaper() {
    }

    public static String escapeMrkdwn(String value) {
        if (value == null) {
            return "";
        }

        return value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
~~~

Chỉ escape dữ liệu động cần hiển thị nguyên văn. Các cú pháp Slack mà ứng dụng chủ động tạo, như mention user hoặc link có nhãn, phải được tạo từ dữ liệu đã xác minh và không bị escape nếu muốn Slack diễn giải chúng.

Với **plain_text**, Slack không diễn giải cú pháp mrkdwn. Tuy vậy, vẫn phải dùng JSON serializer để encode dấu nháy, dấu gạch chéo ngược và ký tự xuống dòng đúng chuẩn JSON. Plain text không có nghĩa là có thể nối chuỗi JSON bằng tay.

### 5.1. Kiểm soát mention và notification

Một chuỗi chứa `<!here>` hoặc `<!channel>` có thể làm phát sinh thông báo tới nhiều người khi được Slack diễn giải. Không đưa nội dung không tin cậy vào mrkdwn mà không escape. Nếu muốn mention một thành viên, lấy user ID từ nguồn đáng tin cậy và tạo cú pháp mention có chủ đích.

Nếu không muốn Slack tự phân tích tên user hoặc channel trong một mrkdwn object, xem xét thuộc tính **verbatim**. Thuộc tính này kiểm soát auto-parsing; nó không thay thế escape cho nội dung không tin cậy và không ngăn cú pháp mention rõ ràng do ứng dụng chủ động tạo.

## 6. Chọn kiểu văn bản cho từng thành phần thông báo

Một thông báo vận hành có thể kết hợp cả hai kiểu:

- Dùng plain_text cho tiêu đề cố định, nhãn, ID và chuỗi cần giữ nguyên.
- Dùng mrkdwn cho mô tả, link có nhãn, code ngắn và mention đã được xác minh.
- Dùng Block Kit để bố trí nội dung thành section, fields, context và action.
- Dùng trường text cấp cao nhất làm nội dung dự phòng dễ hiểu.
- Escape dữ liệu do người dùng cung cấp trước khi chèn vào mrkdwn.

Ví dụ một thông báo hoàn chỉnh:

~~~json
{
  "text": "Production incident INC-2026-031: payment-api is degraded. View the status page.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Production incident",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* `payment-api`\n*Severity:* :warning: High\n*Incident:* `INC-2026-031`"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "The service is degraded. <https://status.example.com/incidents/INC-2026-031|Open incident details>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Environment: production"
        }
      ]
    }
  ]
}
~~~

Trong ví dụ, header và context dùng plain_text để giữ nội dung đơn giản. Các section dùng mrkdwn để nhấn mạnh nhãn, hiển thị mã trong code và tạo liên kết có nhãn. Trường text cấp cao nhất tóm tắt nội dung cho notification và accessibility.

## 7. Lỗi định dạng thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| Dấu hai sao xuất hiện nguyên văn | Dùng cú pháp Markdown thông thường | Đổi thành một dấu sao ở mỗi bên |
| Link Markdown không có nhãn như mong muốn | Slack không dùng cú pháp link Markdown thông thường | Dùng cú pháp dấu ngoặc nhọn, URL, dấu phân cách và nhãn |
| Dấu # không tạo heading | Slack mrkdwn không hỗ trợ heading kiểu Markdown | Dùng Header block hoặc text có định dạng |
| Bảng pipe hiển thị lộn xộn | Slack mrkdwn không render bảng Markdown | Dùng fields, nhiều section hoặc nội dung text theo dòng |
| Mention không tạo liên kết | Dùng tên hiển thị thay vì cú pháp ID | Dùng mention với user ID hoặc channel ID hợp lệ |
| Nội dung người dùng nhập vô tình ping thành viên | Dữ liệu động được chèn nguyên vào mrkdwn | Escape dấu ngoặc nhọn và ampersand; kiểm soát mention |
| Block Kit trả lỗi xác thực | Sai type hoặc cấu trúc text object | Kiểm tra schema của từng block |
| Header block không hợp lệ | Dùng mrkdwn object trong trường chỉ chấp nhận plain_text | Chuyển text object sang plain_text |
| Nội dung hiển thị khác với thông báo notification | Trường text cấp cao nhất không phản ánh nội dung blocks | Viết fallback text có ý nghĩa |
| Emoji shortcode không chuyển thành emoji | Kiểu text hoặc tùy chọn emoji không phù hợp | Kiểm tra plain_text và thuộc tính emoji |

Khi gặp lỗi, trước hết xác định nội dung đang được gửi trong trường text cấp cao nhất hay trong text object của Block Kit. Sau đó kiểm tra kiểu **plain_text/mrkdwn**, cú pháp, escaping và schema của block. Không nên sửa bằng cách thay toàn bộ dấu định dạng trên chuỗi vì có thể làm hỏng URL, code hoặc mention hợp lệ.

## 8. Quy trình kiểm thử định dạng

Nên tạo một channel thử nghiệm và kiểm tra từng trường hợp:

1. Gửi cùng một chuỗi ở plain_text và mrkdwn để so sánh cách Slack diễn giải.
2. Kiểm tra in đậm, in nghiêng, gạch ngang, inline code và code block.
3. Kiểm tra link theo cú pháp Slack có nhãn và so sánh với link Markdown.
4. Kiểm tra mention bằng user ID và channel ID thử nghiệm.
5. Gửi nội dung động có dấu nhỏ hơn, dấu lớn hơn, ampersand, dấu nháy và xuống dòng để xác nhận escape.
6. Xác nhận chuỗi mention do người dùng nhập không tạo thông báo ngoài ý muốn.
7. Kiểm tra Header block dùng plain_text và Section block dùng đúng loại text object.
8. Kiểm tra fallback text khi message có Block Kit.
9. Kiểm tra thông báo trên cả desktop và mobile để xác nhận bố cục dễ đọc.
10. Kiểm tra log không chứa token, webhook URL hoặc dữ liệu nhạy cảm trong payload.

Có thể giữ một tập mẫu payload làm regression fixture trong dự án. Khi thay đổi formatter hoặc nâng phiên bản Slack SDK, gửi lại các payload đó vào channel thử nghiệm và so sánh kết quả hiển thị.

## 9. Nguyên tắc áp dụng

Slack mrkdwn là cú pháp định dạng riêng của Slack, không phải Markdown đầy đủ. Dùng plain_text khi cần hiển thị nguyên văn và dùng mrkdwn khi cần định dạng, link hoặc mention có kiểm soát. Với Block Kit, khai báo đúng type cho từng text object và cung cấp fallback text có ý nghĩa ở cấp message.

Đối với thông báo Java/Spring, hãy chuyển đổi Markdown đầu vào theo một tập cú pháp được hỗ trợ, escape dữ liệu động trước khi đưa vào mrkdwn và dùng JSON serializer để tạo payload. Cách này giúp thông báo giữ đúng nội dung, dễ đọc trên Slack và tránh tạo mention hoặc liên kết ngoài ý muốn.

## 10. Tài liệu tham khảo chính thức

- [Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Text object](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/)
- [Block Kit blocks](https://docs.slack.dev/reference/block-kit/blocks/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Block Kit Builder](https://app.slack.com/block-kit-builder/)
