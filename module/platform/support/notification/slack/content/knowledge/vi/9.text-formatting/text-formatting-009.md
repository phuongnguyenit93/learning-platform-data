# text, blocks và markdown_text theo khả năng của method và SDK

Khi gửi thông báo đến Slack, ứng dụng Java/Spring có thể truyền nội dung dưới dạng chuỗi `text`, cấu trúc giao diện bằng `blocks`, hoặc chuỗi Markdown qua tham số `markdown_text` nếu method đang gọi hỗ trợ. Ba cách này có liên quan nhưng không đồng nghĩa. `text` là phần nội dung cấp cao nhất của message; `blocks` là một mảng thành phần Block Kit; `markdown_text` là một tham số riêng để Slack diễn giải Markdown theo quy tắc của nó. Trong Block Kit còn có hai khái niệm dễ nhầm: text object kiểu `mrkdwn` dùng cú pháp riêng của Slack và block kiểu `markdown` dùng Markdown tiêu chuẩn.

Chọn đúng định dạng giúp thông báo dễ đọc, hỗ trợ screen reader, tránh lỗi payload và giữ nội dung động an toàn. Cần kiểm tra tài liệu của method cụ thể và phiên bản Slack SDK đang dùng; một trường có trong Web API không có nghĩa mọi method hoặc mọi phiên bản SDK đều có setter tương ứng.

## 1. Phân biệt nội dung và cấu trúc message

Một message gửi bằng Slack Web API có thể dùng một trong các cách chính sau:

| Cách gửi | Mục đích | Cách Slack hiển thị |
|---|---|---|
| `text` | Nội dung văn bản đơn giản hoặc văn bản dùng Slack `mrkdwn` | Nội dung chính nếu không có `blocks`; có thể là fallback khi có `blocks` |
| `blocks` | Tạo bố cục có cấu trúc bằng Block Kit như header, section, context, divider, actions | Slack render từng block theo loại và trường được hỗ trợ |
| `markdown_text` | Gửi một chuỗi Markdown tiêu chuẩn qua tham số cấp cao nhất của method hỗ trợ | Slack diễn giải chuỗi Markdown thành nội dung message |

Không gửi đồng thời `text`, `blocks` và `markdown_text` như ba bản nội dung cạnh tranh. Với `chat.postMessage`, `chat.postEphemeral` và `chat.update`, tài liệu method hiện tại mô tả `markdown_text` là trường không dùng cùng `text` hoặc `blocks`. Nếu cần bố cục nhiều phần, hãy dùng `blocks`; nếu chỉ cần một đoạn văn Markdown, cân nhắc `markdown_text` khi endpoint và SDK hỗ trợ.

## 2. `text`: nội dung cấp cao nhất và fallback

Với `chat.postMessage`, nếu không truyền `blocks`, trường `text` là phần thân chính của message. Slack có thể xử lý định dạng `mrkdwn` trong chuỗi này theo mặc định. Ví dụ:

```json
{
  "channel": "C0123456789",
  "text": "*Cảnh báo billing*\nTỷ lệ lỗi hiện tại: `8.4%`. Xem <https://internal.example/metrics|dashboard>."
}
```

Một số cú pháp Slack `mrkdwn` thường dùng:

| Cú pháp | Kết quả |
|---|---|
| `*nội dung*` | Chữ đậm |
| `_nội dung_` | Chữ nghiêng |
| `~nội dung~` | Gạch ngang |
| `` `code` `` | Mã inline |
| Ba dấu backtick | Khối code nhiều dòng |
| `> nội dung` | Trích dẫn |
| `<https://example.com|Xem trang>` | Liên kết có nhãn |
| `<@U0123456789>` | Nhắc một người dùng theo Slack user ID |
| `<#C0123456789>` | Liên kết tới channel theo ID |

Slack `mrkdwn` được lấy cảm hứng từ Markdown nhưng có cú pháp riêng. Ví dụ, chữ đậm dùng một dấu `*` ở mỗi bên; liên kết thường dùng dạng `<URL|nhãn>`; danh sách trong app-published text không có cú pháp list riêng như Markdown tiêu chuẩn, nên thường được trình bày bằng các dòng có dấu đầu dòng trong chuỗi.

### `text` khi message có `blocks`

Khi có `blocks`, Slack render bố cục từ mảng block. Trường `text` cấp cao nhất được dùng làm nội dung dự phòng cho notification và khả năng truy cập. Vì screen reader mặc định đọc `text` cấp cao nhất thay vì đi qua mọi block bên trong, hãy chọn một trong hai cách:

- Cung cấp `text` tóm tắt nhưng vẫn chứa đầy đủ thông tin thiết yếu mà người dùng cần hiểu và hành động.
- Nếu không muốn duy trì bản tóm tắt riêng, bỏ `text` và để Slack thử tạo nội dung đọc được từ các block được hỗ trợ.

Ví dụ:

```json
{
  "channel": "C0123456789",
  "text": "[PRODUCTION] billing-service đang có tỷ lệ lỗi cao; nhóm trực cần xem dashboard và incident.",
  "blocks": [
    {
      "type": "header",
      "text": {"type": "plain_text", "text": "Cảnh báo thanh toán"}
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Dịch vụ*\nbilling-service"},
        {"type": "mrkdwn", "text": "*Môi trường*\nproduction"},
        {"type": "mrkdwn", "text": "*Tỷ lệ lỗi*\n8.4%"},
        {"type": "mrkdwn", "text": "*Trạng thái*\nĐang điều tra"}
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Mở <https://internal.example/incident/INC-842|incident INC-842> để xem diễn biến và người phụ trách."
      }
    }
  ]
}
```

Trường `text` không phải bản sao bắt buộc của toàn bộ JSON blocks. Nó nên là phần tóm tắt có thể hiểu độc lập và không chứa dữ liệu nhạy cảm mà người nhận notification không được phép xem.

## 3. Text object trong Block Kit: `plain_text` và `mrkdwn`

Block Kit sử dụng text object trong nhiều block và element. Text object có trường `type` xác định cách diễn giải nội dung.

### `plain_text`

`plain_text` hiển thị văn bản mà không diễn giải cú pháp định dạng Slack. Dùng khi nội dung là nhãn, tên, trạng thái hoặc dữ liệu người dùng nhập mà không cần markup.

```json
{
  "type": "section",
  "text": {
    "type": "plain_text",
    "text": "Tác vụ đã hoàn tất"
  }
}
```

Một số trường Block Kit chỉ chấp nhận `plain_text`, ví dụ nội dung header và nhãn button. Hãy xem đặc tả của block hoặc element thay vì giả định mọi trường text đều hỗ trợ `mrkdwn`.

### `mrkdwn`

`mrkdwn` cho phép dùng cú pháp định dạng của Slack trong text object. Ví dụ:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Triển khai hoàn tất*\nPhiên bản: `2.8.1`\nMôi trường: _staging_"
  }
}
```

Text object kiểu `mrkdwn` có thể có thuộc tính `verbatim`. Khi `verbatim` là `true`, Slack bỏ qua một số bước tự động chuyển URL, tên channel và một số mention thành liên kết; cú pháp parsing được viết thủ công vẫn có thể hoạt động. Khi không đặt `verbatim`, hành vi mặc định cho phép xử lý tự động này.

Giới hạn độ dài của text object phụ thuộc đặc tả, phổ biến là tối đa 3.000 ký tự cho trường `text`. Không nhồi một bản log dài vào một section; hãy rút gọn nội dung hoặc chia thành các block phù hợp.

## 4. `blocks`: bố cục có cấu trúc bằng Block Kit

`blocks` là một mảng các block, mỗi block có `type` và các trường riêng. Một message có thể kết hợp header, section, context, divider, image, actions hoặc block khác được hỗ trợ trên message surface.

Ví dụ bố cục cảnh báo:

```json
{
  "channel": "C0123456789",
  "text": "[STAGING] Bản phát hành billing-service đã hoàn tất.",
  "blocks": [
    {
      "type": "header",
      "text": {"type": "plain_text", "text": "Triển khai hoàn tất"}
    },
    {"type": "divider"},
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Dịch vụ*\nbilling-service"},
        {"type": "mrkdwn", "text": "*Phiên bản*\n2.8.1"},
        {"type": "mrkdwn", "text": "*Môi trường*\nstaging"},
        {"type": "mrkdwn", "text": "*Kết quả*\nThành công"}
      ]
    },
    {
      "type": "context",
      "elements": [
        {"type": "mrkdwn", "text": "Người triển khai: <@U0123456789> · Pipeline #842"}
      ]
    }
  ]
}
```

### Khi nào dùng blocks?

- Cần làm nổi bật tiêu đề, trạng thái hoặc số liệu chính.
- Cần sắp xếp nhiều trường dữ liệu thành một bố cục dễ quét.
- Cần thêm button, select menu hoặc hành động tương tác.
- Cần kết hợp text, hình ảnh, context và divider.
- Cần tái sử dụng template message trong nhiều loại sự kiện.

Mỗi block và element có giới hạn riêng về số lượng, độ dài, loại text object và bề mặt hiển thị. Message surface cũng có giới hạn số block. Hãy kiểm tra Block Kit reference và dùng Block Kit Builder để xem trước layout trước khi phát hành.

### Markdown block `type: markdown`

Ngoài text object kiểu `mrkdwn`, Block Kit hiện có block riêng với `type` là `markdown`. Block này nhận Markdown tiêu chuẩn, hữu ích khi ứng dụng đã có nội dung Markdown hoàn chỉnh, chẳng hạn kết quả do một hệ thống hoặc mô hình tạo ra.

```json
{
  "channel": "C0123456789",
  "blocks": [
    {
      "type": "markdown",
      "text": "# Báo cáo triển khai\n\n**Kết quả:** Thành công\n\n- Dịch vụ: `billing-service`\n- Phiên bản: `2.8.1`\n- Môi trường: staging\n\n[Xem pipeline](https://internal.example/pipelines/842)"
    }
  ]
}
```

Markdown block hỗ trợ các cấu trúc như heading, danh sách, bảng, link, code fence và task list theo đặc tả Slack. Tổng nội dung của tất cả Markdown block trong một payload bị giới hạn 12.000 ký tự. `block_id` của Markdown block hiện bị bỏ qua và không được giữ lại. Không nhầm `type: markdown` với text object `type: mrkdwn`: chúng có cú pháp, mục đích và giới hạn khác nhau.

## 5. `markdown_text`: tham số Markdown cấp cao nhất

`markdown_text` là một tham số riêng của một số Slack method. Giá trị của nó là chuỗi Markdown tiêu chuẩn, không phải một text object và cũng không phải một block. Ví dụ payload cho method có hỗ trợ:

```json
{
  "channel": "C0123456789",
  "markdown_text": "# Cảnh báo production\n\n**Mức độ:** High\n\n- Dịch vụ: `billing-service`\n- Tỷ lệ lỗi: 8.4%\n\n[Xem incident](https://internal.example/incident/INC-842)"
}
```

Với các method mà tài liệu chỉ định `markdown_text` không được dùng cùng `text` hoặc `blocks`, chỉ gửi một trong các dạng đó. Nếu gửi cả hai, Slack có thể trả lỗi `markdown_text_conflict`. Trường này có giới hạn 12.000 ký tự theo tài liệu method hiện tại.

### Không phải method nào cũng hỗ trợ

Khả năng nhận tham số phụ thuộc method. Tài liệu Slack hiện tại liệt kê `markdown_text` ở một số method như `chat.postMessage`, `chat.postEphemeral`, `chat.update` và các method streaming như `chat.startStream`/`chat.appendStream`. Các method khác có thể chỉ hỗ trợ `text`, `blocks` hoặc trường riêng. Với Incoming Webhooks, hãy theo schema webhook và dùng `text`/`blocks` được tài liệu webhook hỗ trợ; không tự giả định tham số Web API `markdown_text` được chấp nhận.

Đối với streaming, `chat.startStream` mở một stream và `chat.appendStream` thêm nội dung vào stream đó. `chat.appendStream` nhận `markdown_text` hoặc `chunks`; không truyền đồng thời hai dạng trong cùng request. Giới hạn nội dung stream và thời gian tồn tại được áp dụng cho toàn stream, không chỉ từng lần append.

Lưu ý tài liệu định dạng tổng quát của Slack nhấn mạnh `markdown_text` trong ngữ cảnh streaming, trong khi reference của một số method gửi message cũng liệt kê tham số này. Vì tài liệu và khả năng nền tảng có thể thay đổi theo method, hãy lấy API reference của endpoint đang gọi làm căn cứ cuối cùng.

## 6. Phân biệt ba kiểu Markdown trong Slack

Tên gọi gần giống nhau dễ gây nhầm lẫn:

| Thành phần | Vị trí trong payload | Cú pháp | Mục đích |
|---|---|---|---|
| `mrkdwn` | `type` của text object trong block; hoặc định dạng mặc định của `text` ở một số method | Slack-specific, ví dụ `*đậm*`, `<URL|nhãn>`, `<@USER_ID>` | Định dạng từng text object hoặc nội dung message truyền thống |
| `markdown` block | Một phần tử trong mảng `blocks`, có `type: "markdown"` và `text` | Markdown tiêu chuẩn | Hiển thị một đoạn Markdown hoàn chỉnh trong Block Kit |
| `markdown_text` | Tham số cấp cao nhất của method hỗ trợ | Markdown tiêu chuẩn | Gửi nội dung Markdown trực tiếp mà không dựng mảng blocks |

Ví dụ cùng một ý được viết theo ba cách:

```text
Slack mrkdwn text object:
*Cảnh báo billing*\nMức độ: `High`\n<Xem dashboard|https://internal.example/metrics>

Markdown block hoặc markdown_text:
# Cảnh báo billing

**Mức độ:** High

[Xem dashboard](https://internal.example/metrics)
```

Không chuyển đổi cú pháp một cách máy móc. Nếu nguồn nội dung đã là Markdown tiêu chuẩn, có thể dùng Markdown block hoặc `markdown_text` nếu method hỗ trợ. Nếu cần bố cục tương tác, dùng Block Kit với text object `plain_text`/`mrkdwn` và các element tương ứng.

## 7. Dùng Slack Java SDK để tạo nội dung

Slack Java SDK cung cấp request builder cho Web API và các model có kiểu cho Block Kit. Cách dùng phổ biến với text đơn giản:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("*Cảnh báo billing*\nTỷ lệ lỗi hiện tại: `8.4%`."));

if (!response.isOk()) {
    // Phân loại response.getError() và ghi log an toàn.
}
```

### Dựng blocks bằng model có kiểu

Với Block Kit, SDK cung cấp các helper như `plainText()`, `markdownText()`, `section()`, `header()`, `divider()` và `asBlocks()`. Ví dụ:

```java
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .blocks(asBlocks(
        header(h -> h.text(plainText("Cảnh báo billing"))),
        section(s -> s.text(markdownText("*Mức độ:* `High`"))),
        divider(),
        section(s -> s.text(plainText("Nhóm trực đang điều tra.")))
    )));
```

Trong ví dụ này, helper Java `markdownText("...")` tạo một `MarkdownTextObject` có `type: "mrkdwn"` bên trong Block Kit. Nó **không** có nghĩa là request đang gửi tham số cấp cao nhất `markdown_text`. Tên helper và tên API parameter gần giống nhưng tạo JSON khác nhau.

### Dùng `blocksAsString()` khi layout đến từ template

SDK cũng có setter `blocksAsString(String)` để truyền mảng blocks đã được serialize thành JSON string. Cách này phù hợp khi layout được tải từ template hoặc file cấu hình đã kiểm soát. Cần validate JSON, kiểm tra schema và không nối trực tiếp nội dung không tin cậy vào chuỗi JSON.

### Dùng tham số `markdown_text` với Java SDK

Web API có thể hỗ trợ `markdown_text` trong khi builder của một phiên bản SDK cụ thể chưa chắc đã expose setter tương ứng. Trước khi viết `.markdownText(...)`, hãy kiểm tra `ChatPostMessageRequest` hoặc request class của method trong đúng phiên bản `slack-api-client` đang pin. Đừng nhầm setter `markdownText()` dùng để tạo `MarkdownTextObject` trong blocks với setter của request.

Nếu request builder của phiên bản đang dùng có trường top-level đó, hãy dùng đúng setter do SDK cung cấp và chỉ truyền `markdown_text`. Nếu chưa có, cân nhắc nâng cấp SDK lên phiên bản hỗ trợ hoặc gọi endpoint bằng HTTP client với JSON body và `Authorization: Bearer ...`; khi gọi HTTP trực tiếp, vẫn phải xử lý response `ok`, lỗi API, rate limit và timeout như bình thường.

## 8. Giới hạn độ dài và số lượng

Giới hạn phụ thuộc loại field và block. Một số mốc cần nhớ:

| Thành phần | Giới hạn/thực hành |
|---|---|
| Top-level `text` của message | Nên giữ khoảng 4.000 ký tự hoặc ngắn hơn để dễ đọc; nội dung rất dài có thể bị tách hoặc cắt |
| Top-level `text` cực dài | Slack có thể truncate khi vượt 40.000 ký tự |
| `markdown_text` | Tối đa 12.000 ký tự theo method reference hiện tại |
| Text object trong Block Kit | Trường `text` phổ biến giới hạn 3.000 ký tự; kiểm tra từng block/element |
| Markdown block | Tổng các Markdown block trong một payload tối đa 12.000 ký tự |
| `blocks` | Message surface có giới hạn số block; kiểm tra giới hạn hiện hành của Block Kit và giới hạn riêng từng block |

Không nên gửi stack trace, log đầy đủ hoặc báo cáo nhiều trang trong một message. Hãy tóm tắt sự kiện, hiển thị số liệu cần thiết và liên kết tới dashboard, log hoặc ticket có quyền truy cập phù hợp.

## 9. Escape dữ liệu động và tránh mention ngoài ý muốn

Slack dùng các ký tự `&`, `<` và `>` để điều khiển một số dạng parsing đặc biệt trong text object. Khi đưa dữ liệu do người dùng hoặc hệ thống bên ngoài cung cấp vào `mrkdwn`, hãy escape các ký tự này thành `&amp;`, `&lt;` và `&gt;` nếu chúng không có mục đích parsing.

Ví dụ, một nội dung người dùng nhập như `@here xem giúp` không nên tự động trở thành mention toàn channel chỉ vì ứng dụng ghép chuỗi đó vào message. Các cú pháp như `<!here>`, `<!channel>`, `<@USER_ID>` hoặc `<#CHANNEL_ID>` có thể kích hoạt mention/link. Hãy dùng `plain_text` cho dữ liệu không cần markup, hoặc escape và kiểm soát rõ các mention được phép.

Các nguyên tắc thực tế:

- Ưu tiên `plain_text` cho tên khách hàng, tiêu đề do người dùng nhập, mã giao dịch và nội dung không cần định dạng.
- Chỉ dùng `mrkdwn` cho phần nội dung do ứng dụng kiểm soát hoặc đã được escape.
- Chỉ tạo mention từ Slack user ID đã được xác thực và khi nghiệp vụ thực sự cần thông báo người đó.
- Không nối chuỗi JSON bằng cách thay thế text thủ công; dùng object model hoặc serializer.
- Kiểm tra URL, nội dung link và dữ liệu nhạy cảm trước khi đưa vào message.

## 10. Chọn định dạng theo method

| Method/cơ chế | `text` | `blocks` | `markdown_text` | Lưu ý |
|---|---|---|---|---|
| `chat.postMessage` | Có | Có | Có trong method reference hiện tại | `markdown_text` không đi cùng `text` hoặc `blocks`; `text` là fallback khi dùng blocks |
| `chat.postEphemeral` | Có | Có | Có trong method reference hiện tại | Chỉ người nhận được chỉ định thấy; nội dung không bền vững |
| `chat.update` | Có | Có | Có trong method reference hiện tại | Chỉ cập nhật message đủ điều kiện; không cập nhật ephemeral message |
| `chat.startStream` | Theo stream schema | Có thể qua `chunks` | Có | Dùng để mở một streaming conversation |
| `chat.appendStream` | Không dùng như message mới | Có thể qua `chunks` | Có | Cần `markdown_text` hoặc `chunks`; không gửi cả hai cùng lúc |
| Incoming Webhooks | Có | Có | Không nên giả định được hỗ trợ | Theo schema webhook; dùng `text` và `blocks` |

Bảng là hướng dẫn đọc API reference hiện tại, không thay thế tài liệu method và phiên bản SDK cụ thể. Một SDK có thể chưa cập nhật cùng lúc với API schema; kiểm tra request class, model và release notes trước khi dùng trường mới.

## 11. Kiểm thử nội dung trước khi phát hành

Một message hợp lệ về JSON chưa chắc hiển thị đúng hoặc dễ tiếp cận. Nên kiểm thử các trường hợp sau:

- `text` đơn giản, `mrkdwn` và xuống dòng được hiển thị đúng.
- `plain_text` không diễn giải markup; `mrkdwn` xử lý đúng link, code và mention.
- Block Kit đúng cấu trúc, đúng loại text object cho từng block và không vượt giới hạn.
- Markdown block hiển thị Markdown tiêu chuẩn như heading, list, table và code fence.
- `markdown_text` chỉ được gửi tới method có hỗ trợ và không đi cùng `text`/`blocks` khi method cấm kết hợp.
- Fallback `text` chứa đủ thông tin quan trọng cho notification và screen reader, hoặc được bỏ có chủ đích để Slack tạo bản đọc từ blocks.
- Nội dung động chứa `&`, `<`, `>`, chuỗi mention, URL có ký tự đặc biệt và Unicode không làm hỏng format.
- Test các giới hạn ký tự và số lượng block; xử lý lỗi `invalid_blocks`, `msg_blocks_too_long`, `markdown_text_conflict` hoặc lỗi tương ứng.
- Kiểm tra response API `ok` và log không làm lộ token hoặc dữ liệu nhạy cảm.

Trong Java unit test, có thể kiểm tra JSON đã serialize từ model để xác nhận đúng `type`, `text`, `blocks` và trường fallback. Trong integration test, gửi tới workspace/channel sandbox và xem kết quả bằng Slack client hoặc Block Kit Builder. Không dùng channel production để thử payload sai hoặc thử mention hàng loạt.

## 12. Quy trình quyết định nhanh

1. Nếu chỉ cần một câu hoặc vài dòng thông báo, dùng top-level `text`.
2. Nếu cần layout, nhiều trường, button hoặc tương tác, dùng `blocks`.
3. Nếu nội dung là Markdown tiêu chuẩn và không cần layout tương tác, cân nhắc Markdown block hoặc `markdown_text` khi method hỗ trợ.
4. Nếu đang dùng Block Kit text object, chọn `plain_text` cho nội dung không định dạng và `mrkdwn` cho cú pháp Slack.
5. Nếu dùng Java SDK, phân biệt `markdownText()` tạo text object với `markdown_text` là tham số request; xác minh setter trong phiên bản dependency.
6. Kiểm tra fallback/accessibility, giới hạn độ dài, escape dữ liệu động và preview trước khi phát hành.

Định dạng phù hợp không chỉ làm message đẹp hơn. Nó giúp nội dung dễ đọc trên nhiều thiết bị, screen reader có đủ ngữ cảnh, dữ liệu người dùng không kích hoạt mention ngoài ý muốn và ứng dụng không phụ thuộc vào tham số mà method hoặc SDK chưa hỗ trợ.

## Tài liệu tham khảo

- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: chat.postEphemeral](https://docs.slack.dev/reference/methods/chat.postEphemeral/)
- [Slack: chat.update](https://docs.slack.dev/reference/methods/chat.update/)
- [Slack: Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack: Markdown block](https://docs.slack.dev/reference/block-kit/blocks/markdown-block/)
- [Slack: Text object](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/)
- [Slack Java SDK: Composing messages](https://docs.slack.dev/tools/java-slack-sdk/guides/composing-messages/)
