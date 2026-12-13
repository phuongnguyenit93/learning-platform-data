# Block không hiển thị đúng do loại text, surface hoặc giới hạn payload

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring có thể gửi cảnh báo bằng Incoming Webhooks, Slack Web API, Slack Java SDK và Block Kit. Khi message hiển thị sai, mất định dạng hoặc bị Slack từ chối, nguyên nhân thường nằm ở ba nhóm: text object dùng sai loại, block/element không được hỗ trợ trên surface đang gửi, hoặc payload vượt giới hạn cấu trúc/kích thước.

Cách chẩn đoán hiệu quả là xác định đúng surface và API trước, sau đó kiểm tra JSON được tạo, loại text của từng trường, block/element được hỗ trợ và giới hạn hiện hành. Đừng vội thay toàn bộ mrkdwn bằng plain text hoặc xóa ngẫu nhiên blocks; thay đổi như vậy có thể che triệu chứng mà không sửa đúng nguyên nhân.

## Xác định surface trước khi xem payload

Block Kit được dùng trên nhiều surface của Slack, nhưng không phải mọi block và element đều dùng được ở mọi nơi. Một payload hợp lệ cho message không tự động hợp lệ cho modal hoặc App Home.

| Surface | API thường dùng | Dạng payload | Đặc điểm cần kiểm tra |
| --- | --- | --- | --- |
| Message trong channel hoặc DM | chat.postMessage, chat.update | Message có text và/hoặc blocks | Block phù hợp message; top-level text fallback; giới hạn blocks của message |
| Ephemeral message | chat.postEphemeral | Message có text và/hoặc blocks | Phải có user đích; kiểm tra element được hỗ trợ và vòng đời ephemeral |
| Thread reply | chat.postMessage với thread_ts | Message trong thread | thread_ts quyết định vị trí; không làm thay đổi loại text hoặc schema blocks |
| Modal | views.open, views.update, views.push | View có type, title, blocks, callback_id và metadata phù hợp | Block input và element tương tác phải hợp lệ trong modal; kiểm tra view schema |
| App Home | views.publish | View type home với blocks | Surface Home có tập block/element và giới hạn riêng |
| Incoming Webhook | POST webhook URL | Message payload với text/blocks | Chỉ đăng message tới đích webhook; không dùng để mở modal hoặc publish Home tab |
| Message response qua response_url | URL trong interaction payload | Response message theo contract của Slack | Giới hạn thời gian/lượt dùng và kiểu response; không coi URL này là Web API method tổng quát |

Một thread reply vẫn là message surface. Việc thêm thread_ts không cho phép dùng block chỉ dành cho modal. Tương tự, Incoming Webhook không thể thay thế views.open để mở modal. Nếu block không hiển thị, hãy xác nhận payload được gửi tới đúng API và đúng surface trước khi sửa nội dung.

## Phân biệt plain_text và mrkdwn

Slack dùng text object với type xác định cách diễn giải nội dung. Hai loại thường gặp là plain_text và mrkdwn. Chúng không thể thay thế tùy ý trong mọi trường.

| Loại | Hành vi | Dùng khi |
| --- | --- | --- |
| plain_text | Hiển thị nội dung như văn bản; không diễn giải cú pháp định dạng Slack | Nhãn button, header, label input, option text và các trường yêu cầu plain text |
| mrkdwn | Diễn giải cú pháp định dạng riêng của Slack như bold, italic, link, mention và xuống dòng | Nội dung section, context hoặc trường text có hỗ trợ mrkdwn |
| rich_text block | Cấu trúc nội dung phong phú theo block/element riêng, không phải text object | Khả năng gửi phụ thuộc API/surface; không giả định app có thể dùng thay section mrkdwn |

Một số trường bắt buộc plain_text. Ví dụ phổ biến: header block text, button text, option text, input label và confirm dialog title/confirm/deny text. Một section block có thể dùng text object hỗ trợ plain_text hoặc mrkdwn. Hãy kiểm tra schema của từng block và element thay vì đổi mọi type thành mrkdwn.

Ví dụ header hợp lệ:

```json
{
  "type": "header",
  "text": {
    "type": "plain_text",
    "text": "Cảnh báo production"
  }
}
```

Ví dụ section có định dạng:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*payment-api* đang có tỷ lệ lỗi cao.\n<https://runbooks.example.test/payment|Mở runbook>"
  }
}
```

Ví dụ button phải dùng plain_text:

```json
{
  "type": "button",
  "action_id": "incident_open",
  "text": {
    "type": "plain_text",
    "text": "Mở sự cố"
  },
  "value": "INC-2048"
}
```

Nếu dùng mrkdwn trong trường chỉ nhận plain_text, Slack có thể từ chối block hoặc hiển thị nguyên ký tự định dạng. Nếu dùng plain_text trong trường cần format, nội dung vẫn hiển thị nhưng dấu định dạng hoặc cú pháp link không được diễn giải.

## Mrkdwn của Slack không phải Markdown đầy đủ

Slack mrkdwn có cú pháp riêng. Không nên giả định mọi cú pháp CommonMark/GitHub Markdown đều hoạt động.

| Mục đích | Cú pháp Slack thường dùng | Cách viết dễ nhầm |
| --- | --- | --- |
| In đậm | *văn bản* | **văn bản** |
| In nghiêng | _văn bản_ | *văn bản* theo cách dùng Markdown phổ thông |
| Gạch ngang | ~văn bản~ | ~~văn bản~~ |
| Link có nhãn | <https://example.test|Mở trang> | [Mở trang](https://example.test) |
| Mention user | <@U0123456789> | @username dạng text |
| Mention channel | <#C0123456789> | #channel-name nếu cần mention thực |
| Xuống dòng | Ký tự newline | Thẻ HTML br hoặc Markdown heading |
| Code inline | Dấu backtick đơn quanh mã | Cần dùng trong trường mrkdwn |

Slack mrkdwn không cung cấp đầy đủ bảng Markdown, heading kiểu #, HTML tùy ý hoặc mọi nested list như tài liệu Markdown. Nếu muốn trình bày dạng bảng, thường dùng fields, nhiều section hoặc text có cấu trúc dễ đọc. Với nội dung dài, nên rút gọn message và liên kết tới tài liệu đã xác thực.

Không gửi raw HTML rồi mong Slack render như trình duyệt. Slack Block Kit có schema riêng; các thẻ HTML không được coi là markup hợp lệ cho text object.

## Escape dữ liệu động trước khi đưa vào mrkdwn

Dữ liệu lấy từ exception, user input, tên service hoặc external system có thể chứa &, <, > và chuỗi trông giống cú pháp mention/link. Nếu ghép trực tiếp vào mrkdwn, Slack có thể diễn giải thành markup ngoài ý muốn hoặc làm hỏng nội dung.

Với text động không cần markup, hãy escape các ký tự đặc biệt theo quy tắc Slack trước khi ghép vào mrkdwn. Một helper cơ bản:

```java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {}

    public static String escapeText(String value) {
        if (value == null) {
            return "";
        }
        return value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }
}
```

Thứ tự thay thế quan trọng: escape & trước để không escape lại dấu & vừa được tạo trong &amp;. Helper này chỉ xử lý text thuần; không áp dụng lên toàn bộ message đã có cú pháp mrkdwn hợp lệ, nếu không sẽ phá link và mention do ứng dụng chủ động tạo.

Nên tách phần markup tin cậy khỏi phần text động đã escape:

```java
String safeService = SlackMrkdwnEscaper.escapeText(serviceName);
String safeSummary = SlackMrkdwnEscaper.escapeText(summary);

String text = "*" + safeService + "*\n" + safeSummary;
```

Chỉ tạo cú pháp mention như <@USER_ID> từ user ID đã xác minh. Không cho dữ liệu bên ngoài tự cung cấp đoạn markup có thể mention @here, @channel, chèn link hoặc thay đổi nội dung message.

Text object mrkdwn có thuộc tính verbatim trong những trường hỗ trợ. Thuộc tính này kiểm soát một số dạng tự động nhận diện như URL, tên user/channel và emoji; nó không biến text thành plain_text và không thay thế bước escape dữ liệu đầu vào.

## Block hợp lệ trên surface này chưa chắc hợp lệ trên surface khác

Mỗi surface có schema và tập element được hỗ trợ. Hãy kiểm tra tài liệu Block Kit cho đúng loại block, element và API. Một số nguyên tắc thường gặp:

- Header block chỉ nhận plain_text.
- Button text phải là plain_text.
- Input block cần label và element theo schema input; không thể đặt một button bất kỳ vào vị trí input element.
- Actions block chỉ chứa interactive elements được hỗ trợ.
- Section accessory phải là element được phép trong section accessory.
- Modal yêu cầu cấu trúc view hợp lệ, gồm type, title và callback_id/submit/close phù hợp với loại view.
- App Home dùng view type home; không gửi view modal vào views.publish.
- Rich text block có schema riêng, không phải text object; không giả định mọi API/surface cho phép app gửi block này. Với message do app tạo, ưu tiên section mrkdwn trừ khi tài liệu API hiện hành xác nhận rich_text được hỗ trợ.
- Block hoặc element mới có thể chưa được hỗ trợ ở surface hoặc client version mà ứng dụng nhắm tới.

Nếu một block chỉ lỗi trong modal nhưng hoạt động trong message, hãy kiểm tra compatibility của modal trước khi thay đổi text. Nếu button xuất hiện trong message nhưng không ở section, xác minh button có được đặt trong actions block hoặc vị trí accessory hợp lệ hay không.

## Giới hạn blocks và kích thước payload

Slack áp dụng giới hạn cho số block, số element, độ dài text và kích thước message. Các giới hạn có thể khác nhau theo surface và thay đổi theo tài liệu/API version. Các mốc thường gặp trong Block Kit gồm tối đa 50 blocks cho message và tối đa 100 blocks cho modal hoặc App Home; section text, fields, header và button label cũng có giới hạn ký tự riêng.

Không chỉ đếm số ký tự của top-level text. Payload còn chứa JSON keys, block IDs, text objects, fields, accessories, URLs, metadata và các thành phần khác. Một message có thể vượt giới hạn do nhiều fields hoặc blocks dù từng text object riêng lẻ có vẻ ngắn.

Khi thiết kế, nên:
- Giữ message ngắn và chia nội dung dài thành nhiều message hoặc thread.
- Dùng fields để trình bày một số thông tin song song, không nhồi hàng chục fields vào một section.
- Giới hạn số blocks theo surface và để khoảng trống dưới giới hạn tối đa.
- Cắt gọn stack trace/log excerpt và cung cấp link tới log viewer.
- Không gửi toàn bộ event JSON hoặc database row vào Block Kit.
- Đo kích thước JSON UTF-8 sau serialization, không chỉ đo số ký tự Java.
- Kiểm tra limit của endpoint và surface cụ thể trong tài liệu Slack hiện hành trước khi release.

Một quy tắc nội bộ có thể đặt budget thấp hơn giới hạn Slack, ví dụ tối đa 20 blocks cho một cảnh báo thông thường và giới hạn chiều dài summary. Budget nội bộ giúp message dễ đọc và giảm rủi ro khi thêm field về sau; nó không thay thế giới hạn chính thức của Slack.

## Phân biệt lỗi schema với lỗi kích thước

Các lỗi Slack trả về có thể cho biết payload sai cấu trúc hoặc vượt giới hạn. Cần giữ lại error code và response metadata đã làm sạch để chẩn đoán.

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| invalid_blocks | Block JSON hoặc cấu trúc block không hợp lệ | Kiểm tra block type, required fields, element placement và text type |
| invalid_arguments | Tham số API sai hoặc thiếu | Kiểm tra channel/view/ts và schema request của method |
| invalid_payload | JSON hoặc payload webhook không hợp lệ | Kiểm tra serialization, content type và cấu trúc |
| msg_too_long | Text/message vượt giới hạn | Kiểm tra top-level text và tổng nội dung |
| no_text | Thiếu nội dung được endpoint yêu cầu | Kiểm tra text fallback và blocks |
| invalid_blocks_format hoặc lỗi tương tự | Sai định dạng block/element | So sánh payload thực với schema đúng surface |
| HTTP 429 | Rate limit | Đọc Retry-After; không sửa Block Kit vì đây không phải lỗi schema |
| HTTP 5xx | Slack/proxy/server tạm thời lỗi | Phân loại lỗi hạ tầng, không mặc định payload sai |

Với Slack Web API, HTTP response có thể là 200 nhưng JSON chứa ok: false và error. Vì vậy, phải kiểm tra cả HTTP status lẫn trường ok. Nếu có response_metadata.messages, lưu thông tin chẩn đoán đã làm sạch vì nó có thể chỉ ra block hoặc field cụ thể.

Với Incoming Webhooks, thành công điển hình là HTTP 200 cùng body text ok; lỗi thường trả body text ngắn như invalid_payload. Không dùng parser JSON của Web API cho response webhook. Một HTTP 200 có body khác ok không phải bằng chứng gửi thành công.

## Luôn giữ top-level text fallback phù hợp

Khi gửi message có blocks, top-level text có vai trò dự phòng cho notification và khả năng truy cập. Screen reader có thể dựa vào top-level text nếu được cung cấp; nếu không, Slack có thể đọc nội dung blocks theo cách riêng. Vì vậy, hãy cung cấp một fallback ngắn, có nghĩa, mô tả nội dung chính.

Ví dụ:

```json
{
  "text": "Cảnh báo production: payment-api đang có tỷ lệ lỗi cao. Mở runbook để xử lý.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Production alert"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*payment-api* đang có tỷ lệ lỗi cao.\n<https://runbooks.example.test/payment|Mở runbook>"
      }
    }
  ]
}
```

Fallback không nên là một chuỗi rỗng hoặc nội dung chung chung như Notification. Nó nên truyền được dịch vụ, tác động và hành động chính ngay cả khi blocks không được render như dự kiến.

Không đưa credential hoặc dữ liệu nhạy cảm vào fallback. Top-level text cũng là nội dung message và có thể xuất hiện trong notification preview, search hoặc client khác.

## Kiểm tra JSON thực tế được SDK tạo ra

Khi dùng Slack Java SDK, builder giúp giảm lỗi JSON thủ công nhưng không đảm bảo mọi tổ hợp block đều hợp lệ trên mọi surface. Cần kiểm tra payload sau serialization, không chỉ nhìn code builder.

Ví dụ cấu trúc builder rút gọn:

```java
List<LayoutBlock> blocks = Blocks.asBlocks(
    Blocks.header(h -> h.text(
        BlockCompositions.plainText("Production alert"))),
    Blocks.section(s -> s.text(
        BlockCompositions.markdownText(
            "*payment-api* đang có tỷ lệ lỗi cao."))),
    Blocks.actions(a -> a.elements(List.of(
        Blocks.button(b -> b
            .actionId("incident_open")
            .text(BlockCompositions.plainText("Mở sự cố"))
            .value("INC-2048"))
    )))
);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Cảnh báo production: payment-api đang có tỷ lệ lỗi cao.")
    .blocks(blocks));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Tên builder và accessor có thể khác theo phiên bản Slack Java SDK. Kiểm tra dependency thực tế, import và kiểu response. Không giả định compile thành công đồng nghĩa payload hợp lệ; Slack vẫn kiểm tra schema và quyền tại thời điểm nhận request.

Nếu tự tạo JSON bằng Map/ObjectNode, kiểm tra:
- type ở từng block và element.
- Các field bắt buộc có mặt.
- Giá trị enum hợp lệ.
- Kiểu text object đúng trường.
- Không có null hoặc field sai kiểu.
- Không có JSON string lồng sai do serialize hai lần.
- Không có trailing comma hoặc escape newline/quote sai.
- Số blocks, fields và tổng kích thước nằm trong budget.

Không ghép JSON bằng string concatenation. Dùng Jackson hoặc SDK serializer để escape ký tự đúng cách.

## Quy trình chẩn đoán theo thứ tự

Khi message không hiển thị đúng, xử lý tuần tự:

1. **Xác định API và surface:** chat.postMessage, chat.update, chat.postEphemeral, views.open, views.publish hay Incoming Webhook.
2. **Lưu payload đã sanitize:** capture JSON sau serialization; loại token, webhook URL, response_url và dữ liệu nhạy cảm trước khi ghi.
3. **Kiểm tra response đầy đủ:** HTTP status, Content-Type, Web API ok/error hoặc webhook text body.
4. **Kiểm tra schema:** block type, element type, required fields, text type và vị trí element.
5. **Kiểm tra format:** mrkdwn có đúng cú pháp Slack, dữ liệu động đã escape và fallback text có nghĩa.
6. **Kiểm tra giới hạn:** block count, fields, text length, message size và tổng JSON bytes.
7. **Tách block lỗi:** giảm payload thành một block tối thiểu, rồi thêm từng block cho tới khi lỗi xuất hiện.
8. **Kiểm tra client/surface:** so sánh message trên desktop/mobile và surface thực tế; phân biệt lỗi payload với khác biệt rendering.
9. **Lưu regression test:** tạo fixture tổng hợp tái hiện lỗi và kiểm tra payload trước khi release.

Cách binary isolation có thể giúp tìm block gây lỗi: bắt đầu từ payload tối thiểu, thêm từng nhóm blocks, sau đó thêm từng element. Không dùng payload production chứa dữ liệu khách hàng làm fixture.

## Ví dụ chẩn đoán một số lỗi phổ biến

### Trường button text dùng mrkdwn

Payload sai:

```json
{
  "type": "button",
  "text": {
    "type": "mrkdwn",
    "text": "*Mở sự cố*"
  },
  "action_id": "incident_open"
}
```

Sửa bằng plain_text:

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Mở sự cố"
  },
  "action_id": "incident_open"
}
```

Button label không cần markup; nếu muốn nhấn mạnh, dùng style của button trong phạm vi Slack hỗ trợ, không nhúng cú pháp mrkdwn vào label.

### Dùng Markdown link thay cú pháp Slack

Payload sai nếu mong Slack diễn giải như link:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "[Mở dashboard](https://monitor.example.test)"
  }
}
```

Cú pháp Slack:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "<https://monitor.example.test|Mở dashboard>"
  }
}
```

### Dùng header trong trường hợp cần plain_text

Nếu nội dung header được tạo bằng markdownText builder hoặc text object type mrkdwn, hãy đổi sang plainText builder. Đừng đổi toàn bộ section text; chỉ sửa field không chấp nhận mrkdwn.

### Payload quá dài

Nếu một section chứa toàn bộ stack trace hoặc hàng nghìn dòng log, hãy:
- Giữ summary, error category và vài dòng đầu/cuối cần thiết.
- Đặt link tới log viewer đã xác thực.
- Chia tiến trình dài thành thread reply.
- Upload file đã được làm sạch nếu nghiệp vụ thực sự cần file.
- Kiểm tra giới hạn ký tự của block và tổng message sau khi rút gọn.

Không chia một stack trace dài thành nhiều message tự động nếu điều đó làm channel bị spam; hãy dùng thread hoặc hệ thống log.

### Message hiển thị khác nhau trên các client

Nếu API chấp nhận payload nhưng desktop và mobile hiển thị khác nhau, hãy xác minh:
- Block/element có được hỗ trợ đồng nhất trên client version không.
- Có dùng trường accessory hoặc rich text mới không.
- Fallback text có đủ nghĩa không.
- Nội dung có dựa vào màu sắc, emoji hoặc căn chỉnh mà một client không hiển thị không.
- Có phụ thuộc vào HTML/CSS hoặc markdown ngoài Slack mrkdwn không.

Không thể dùng CSS tùy chỉnh để sửa rendering Block Kit. Hãy thiết kế layout theo component Slack cung cấp và bảo đảm nội dung vẫn hiểu được khi một số chi tiết trình bày khác nhau.

## Dùng Block Kit Builder và kiểm thử tự động

Block Kit Builder hữu ích để thử bố cục và xem preview nhanh. Tuy nhiên, preview không thay thế kiểm thử API thật: quyền, surface, scope, channel membership và giới hạn endpoint vẫn có thể khiến request thất bại.

Một quy trình kiểm thử tốt gồm:

- Lưu fixture JSON đã sanitize cho từng surface.
- Validate schema trước khi gửi.
- Test text type theo từng block/element.
- Test mrkdwn escape với &, <, >, newline và chuỗi giống mention.
- Test giới hạn block count, fields và text length.
- Test Web API response ok: false dù HTTP status 200.
- Test Incoming Webhook body text ok và error code văn bản.
- Test message, thread, modal và Home bằng đúng API của surface.
- Test fallback text và nội dung accessibility.
- Dùng workspace/channel test; không gửi payload thử vào channel production.

Ví dụ test kiểm tra button text và section text:

```java
@Test
void buttonLabelUsesPlainText() {
    Map<String, Object> button = payload.blocks().stream()
        .filter(block -> "actions".equals(block.get("type")))
        .flatMap(block -> elements(block).stream())
        .filter(element -> "button".equals(element.get("type")))
        .findFirst()
        .orElseThrow();

    Map<String, Object> label = (Map<String, Object>) button.get("text");
    assertThat(label.get("type")).isEqualTo("plain_text");
}
```

Đây là pseudocode minh họa; điều chỉnh kiểu dữ liệu theo DTO/SDK của dự án. Tốt nhất, model Block Kit nội bộ có type riêng cho PlainText và MarkdownText để lỗi loại text được phát hiện sớm hơn, thay vì mọi text object đều là Map tự do.

## Thiết kế payload builder an toàn theo surface

Nếu ứng dụng gửi message, modal và Home tab, không nên dùng một builder tùy ý nhận mọi block ở mọi nơi. Tạo builder hoặc validator theo surface:

| Thành phần | Trách nhiệm |
| --- | --- |
| MessageBlockFactory | Tạo block và element cho message/ephemeral/thread |
| ModalViewFactory | Tạo view modal và validate input/action/submit/close |
| HomeViewFactory | Tạo view Home theo schema Home tab |
| SlackTextFactory | Tạo PlainText và MarkdownText rõ ràng |
| PayloadValidator | Kiểm tra required fields, vị trí element, limits và surface |
| SlackResponseMapper | Phân loại Web API JSON hoặc Incoming Webhook text response |

Ví dụ model text object có type rõ ràng:

```java
public sealed interface SlackText
    permits PlainText, MarkdownText {}

public record PlainText(String value) implements SlackText {}

public record MarkdownText(String value, boolean verbatim) implements SlackText {}
```

Factory cho header chỉ nhận PlainText; factory cho section nhận loại text được schema hỗ trợ. Nhờ vậy, lỗi dùng mrkdwn cho button label có thể bị chặn ngay trong unit test.

Validator nội bộ nên trả lỗi dễ hiểu như BUTTON_TEXT_MUST_BE_PLAIN_TEXT, BLOCK_NOT_SUPPORTED_ON_MODAL hoặc MESSAGE_BLOCK_LIMIT_EXCEEDED. Đây là mã lỗi của ứng dụng, không phải Slack error code; không trộn chúng vào cùng taxonomy nếu dashboard cần phân biệt lỗi trước gửi và lỗi Slack trả về.

## Checklist trước khi phát hành Block Kit

- [ ] Đã xác định đúng API và surface: message, ephemeral, thread, modal, Home hay webhook.
- [ ] Mỗi text object dùng type được trường đó hỗ trợ.
- [ ] Header, button, option và input label dùng plain_text theo schema.
- [ ] Mrkdwn dùng cú pháp Slack, không giả định CommonMark hoặc HTML.
- [ ] Dữ liệu động được escape; mention/link chỉ được tạo từ dữ liệu đã xác minh.
- [ ] Top-level fallback text ngắn, có nghĩa và không chứa dữ liệu nhạy cảm.
- [ ] Block count, element count, text length và tổng payload nằm trong giới hạn hiện hành.
- [ ] JSON được tạo bằng SDK/serializer, không ghép chuỗi thủ công.
- [ ] Web API kiểm tra cả HTTP status lẫn ok; webhook kiểm tra HTTP 200 và body ok.
- [ ] invalid_blocks, invalid_arguments, msg_too_long và response bất thường có test riêng.
- [ ] Đã preview bằng Block Kit Builder và kiểm thử API trong workspace test.
- [ ] Fixture, log và payload debug đã được sanitize.

## Nguyên tắc triển khai

- Xác định surface trước khi chọn block và element; không tái sử dụng nguyên payload modal cho message hoặc Home.
- Dùng plain_text cho trường bắt buộc plain_text và mrkdwn cho trường cho phép định dạng.
- Nhớ Slack mrkdwn có cú pháp riêng, không phải Markdown đầy đủ hoặc HTML.
- Escape text động trước khi ghép vào mrkdwn; tạo mention từ ID đã xác minh.
- Giữ top-level text fallback có ý nghĩa cho message có blocks.
- Theo dõi giới hạn block, fields, ký tự và kích thước JSON theo tài liệu Slack hiện hành.
- Dùng SDK/JSON serializer và validator theo surface để phát hiện lỗi trước khi gửi.
- Phân biệt Web API JSON errors với Incoming Webhook text errors.
- Khi lỗi, cô lập block/element bằng payload tối thiểu và lưu regression fixture đã sanitize.
- Không dựa riêng vào Block Kit Builder preview; kiểm thử trên đúng API, workspace và client cần hỗ trợ.

Block không hiển thị đúng thường là dấu hiệu payload đang dùng sai loại text, sai surface hoặc vượt giới hạn. Khi ứng dụng Java/Spring xác định đúng API, validate schema theo từng block/element, escape dữ liệu động và kiểm tra response theo đúng contract Web API hoặc Incoming Webhook, lỗi sẽ dễ tái hiện và sửa chính xác hơn mà không làm mất nội dung cần thiết của cảnh báo.
