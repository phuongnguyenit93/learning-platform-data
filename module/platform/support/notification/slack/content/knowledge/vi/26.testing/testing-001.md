# Kiểm thử template, escaping, mention và payload Block Kit

Thông báo Slack thường được tạo từ template có dữ liệu động như tên dịch vụ, nội dung cảnh báo, người phụ trách, channel và liên kết tới hệ thống nghiệp vụ. Nếu chỉ kiểm tra rằng hàm gửi không ném exception, ứng dụng vẫn có thể gửi sai nội dung, vô tình mention cả channel, làm hỏng JSON hoặc tạo Block Kit không hợp lệ.

Một bộ kiểm thử tốt cần xác minh riêng bốn lớp: **template tạo đúng nội dung**, **dữ liệu động được hiển thị an toàn**, **mention chỉ được tạo có chủ đích**, và **payload Block Kit tuân thủ cấu trúc Slack**. Sau đó mới kiểm thử adapter gửi HTTP và xác nhận Slack chấp nhận payload trong workspace thử nghiệm.

## 1. Phân chia các lớp cần kiểm thử

Không nên gom template, escaping, mention và HTTP delivery vào một test lớn. Mỗi lớp có rủi ro khác nhau và cần test ở đúng ranh giới.

| Lớp | Điều cần xác minh | Ví dụ lỗi cần phát hiện |
|---|---|---|
| Template | Đúng nội dung, thứ tự, fallback và dữ liệu bắt buộc | Thiếu tên service, nhầm môi trường, thiếu link incident |
| Escaping | Dữ liệu người dùng không bị hiểu thành Slack markup hoặc JSON syntax | Tên khách hàng chứa `<@U...>` gây mention, ký tự `&` làm sai nội dung |
| Mention | Chỉ user/group/channel đã được cho phép mới được mention | Nội dung tự do kích hoạt `<!here>` hoặc `<!channel>` |
| Block Kit | JSON đúng schema, block/element/type và giới hạn | `actions` thiếu `action_id`, section text sai kiểu, vượt số block |
| HTTP adapter | Đúng URL, header, body và xử lý response | Payload bị serialize sai, retry nhầm lỗi `invalid_blocks` |
| Integration | Slack thực sự chấp nhận và hiển thị đúng | Payload hợp lệ về JSON nhưng Slack từ chối cấu trúc hoặc quyền |

Nên giữ phần dựng nội dung thuần (template renderer) tách khỏi phần gọi Slack SDK. Khi đó unit test có thể kiểm tra nội dung mà không cần token hoặc kết nối mạng; integration test chỉ tập trung vào hợp đồng HTTP và hành vi Slack.

## 2. Phân biệt JSON escaping và Slack mrkdwn escaping

Hai loại escaping giải quyết hai vấn đề khác nhau:

- **JSON escaping** bảo đảm chuỗi được serialize thành JSON hợp lệ. Ví dụ dấu ngoặc kép, backslash và ký tự xuống dòng phải được serializer biểu diễn đúng.
- **Slack mrkdwn escaping** ngăn ký tự đặc biệt trong văn bản bị hiểu thành cú pháp Slack. Trong text object dạng `mrkdwn`, các ký tự `&`, `<` và `>` cần được biểu diễn bằng entity tương ứng khi muốn hiển thị như ký tự literal: `&amp;`, `&lt;`, `&gt;`.

Không tự nối chuỗi JSON rồi dùng một hàm HTML escape cho toàn bộ payload. Hãy xây object/model rồi dùng JSON serializer. Việc escape cho Slack mrkdwn chỉ áp dụng tại ranh giới đưa dữ liệu động vào một trường `mrkdwn`.

### Ví dụ về dữ liệu đầu vào

Giả sử người dùng nhập tên dự án:

```text
Payments <@U0123456789> & <https://evil.example|mở liên kết>
```

Nếu đưa nguyên văn vào trường mrkdwn, các chuỗi mention và link có thể được Slack diễn giải. Khi cần hiển thị nguyên văn, escape `&`, `<`, `>`:

```text
Payments &lt;@U0123456789&gt; &amp; &lt;https://evil.example|mở liên kết&gt;
```

Khi cần hiển thị dữ liệu tự do đúng nguyên văn, lựa chọn an toàn hơn thường là `plain_text` object thay vì chèn trực tiếp vào mrkdwn. `plain_text` không diễn giải cú pháp mention/link/mrkdwn như một trường mrkdwn.

Lưu ý: escaping `&`, `<`, `>` ngăn cú pháp mention/link dựa trên dấu `<`, nhưng không biến mọi ký tự định dạng mrkdwn như `*`, `_`, `~` hoặc backtick thành văn bản literal. Nếu phải hiển thị toàn bộ nội dung không tin cậy, dùng `plain_text`. Không tự phát minh một cơ chế backslash escape cho toàn bộ Slack mrkdwn nếu Slack không hỗ trợ cú pháp đó.

## 3. Viết hàm escape riêng cho mrkdwn

Nếu một template cần chèn giá trị động vào mrkdwn, dùng một hàm nhỏ có trách nhiệm rõ ràng. Phải escape `&` trước để không escape lại các entity vừa tạo.

```java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {}

    public static String escapeLiteral(String value) {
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

Hàm này chỉ xử lý các ký tự cần escape để ngăn cú pháp Slack dạng `<...>` và entity bị hiểu sai trong mrkdwn. Nó không phải JSON serializer, không loại bỏ mọi định dạng mrkdwn và không thay thế kiểm tra URL/mention theo allowlist.

### Unit test cho escaping

```java
class SlackMrkdwnEscaperTest {

    @Test
    void escapesSlackControlCharactersInOrder() {
        String input = "A & B <@U123> > C";

        assertEquals(
            "A &amp; B &lt;@U123&gt; &gt; C",
            SlackMrkdwnEscaper.escapeLiteral(input)
        );
    }

    @Test
    void keepsUnicodeAndOrdinaryText() {
        String input = "Thanh toán lỗi — khách hàng Nguyễn An 🚨";

        assertEquals(input, SlackMrkdwnEscaper.escapeLiteral(input));
    }

    @Test
    void handlesNullAsEmptyWhenTemplateAllowsOptionalValue() {
        assertEquals("", SlackMrkdwnEscaper.escapeLiteral(null));
    }
}
```

Nếu trường bắt buộc không được null, hãy validate ở lớp template/domain và ném lỗi có ý nghĩa thay vì âm thầm đổi null thành chuỗi rỗng. Quy tắc `null -> ""` chỉ phù hợp với trường tùy chọn.

Các test bổ sung nên bao gồm:

- Chuỗi chỉ có `&`, `<`, `>`.
- Chuỗi đã chứa literal `&lt;` để xác nhận kết quả thành `&amp;lt;` khi cần hiển thị đúng chuỗi gốc.
- Unicode, emoji, dấu tiếng Việt và ký tự kết hợp.
- Dòng mới `\n`, tab, dấu ngoặc kép và backslash.
- Chuỗi rất dài và chuỗi rỗng.
- Input có `<!here>`, `<!channel>`, `<@U...>` và `<https://...>`.

Không dùng test snapshot duy nhất để kiểm tra escaping. Assert cụ thể các ký tự và kết quả mong muốn giúp phát hiện thứ tự escape sai.

## 4. Dùng `plain_text` cho dữ liệu tự do

Không phải mọi trường trong Block Kit đều cần mrkdwn. Với tên người dùng nhập, tiêu đề ticket, tên file, mô tả từ hệ thống bên ngoài hoặc nội dung khách hàng, ưu tiên text object `plain_text` nếu không cần định dạng.

Ví dụ payload:

```json
{
  "type": "section",
  "text": {
    "type": "plain_text",
    "text": "Payments <@U0123456789> & urgent"
  }
}
```

Ở đây chuỗi được hiển thị như văn bản thường; Slack không coi `<@U0123456789>` là cú pháp mention. Khi template cần cả nội dung định dạng và dữ liệu tự do, tách thành các block hoặc section text object riêng thay vì nối tất cả thành một chuỗi mrkdwn.

Ví dụ:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Dịch vụ gặp lỗi*"
  },
  "fields": [
    {
      "type": "plain_text",
      "text": "Payments <@U0123456789>"
    },
    {
      "type": "plain_text",
      "text": "production"
    }
  ]
}
```

Trường động được tách khỏi đoạn mrkdwn cố định, giúp template dễ kiểm thử và giảm nguy cơ markup injection.

## 5. Kiểm soát mention theo allowlist

Slack mention không nên được tạo bằng cách nối chuỗi tên người dùng tùy ý. Để mention user cụ thể, Slack dùng cú pháp ID như `<@U0123456789>`. Channel mention và user group mention cũng có cú pháp riêng. Những cú pháp đặc biệt như `<!here>`, `<!channel>` và `<!everyone>` có thể thông báo cho nhiều người.

Hãy tạo mention từ ID đã được xác minh trong hệ thống:

```java
public final class SlackMentions {
    private SlackMentions() {}

    public static String user(String slackUserId) {
        if (slackUserId == null || !slackUserId.matches("[UW][A-Z0-9]+")) {
            throw new IllegalArgumentException("Invalid Slack user ID");
        }
        return "<@" + slackUserId + ">";
    }
}
```

Regex trên chỉ là kiểm tra định dạng sơ bộ. Backend vẫn phải xác minh user ID thuộc workspace/installation tương ứng và được phép nhận thông báo. Không coi việc chuỗi có dạng `U...` là bằng chứng danh tính hợp lệ.

### Không tạo mention từ tên hiển thị

Không làm như sau:

```java
String mention = "@" + userSuppliedName;
```

Tên hiển thị có thể đổi, trùng nhau hoặc chứa ký tự không mong muốn. Dùng Slack user ID lấy từ dữ liệu đã xác thực và tạo cú pháp mention đúng định dạng.

### Không cho nội dung tự do kích hoạt mass mention

Không nối trực tiếp nội dung người dùng nhập vào mrkdwn. Ví dụ nội dung có `<!here>` hoặc `<!channel>` có thể gây thông báo ngoài ý muốn nếu được đưa vào trường mrkdwn như cú pháp Slack. Với nội dung tự do, dùng `plain_text` hoặc escape ký tự `<` trước khi chèn vào mrkdwn.

Mass mention nên là quyết định có chủ đích của template và policy. Nếu nghiệp vụ cần ping toàn channel, hãy có một cờ riêng, giới hạn người được phép kích hoạt và kiểm thử riêng. Không để dữ liệu từ ticket, log hoặc webhook bên ngoài tự quyết định `<!here>`.

## 6. Kiểm thử mention

Một bộ test mention nên chứng minh cả mention hợp lệ và khả năng ngăn mention ngoài ý muốn.

```java
class SlackMentionsTest {

    @Test
    void formatsVerifiedUserId() {
        assertEquals("<@U0123456789>", SlackMentions.user("U0123456789"));
    }

    @Test
    void rejectsDisplayNameInsteadOfUserId() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SlackMentions.user("minh.nguyen")
        );
    }

    @Test
    void doesNotTreatUntrustedTextAsMention() {
        String input = "Please check <!here> <@U999999999>";

        assertEquals(
            "Please check &lt;!here&gt; &lt;@U999999999&gt;",
            SlackMrkdwnEscaper.escapeLiteral(input)
        );
    }
}
```

Các test cần xác minh:

- User ID được tra cứu từ directory/installation đúng workspace.
- Tên hiển thị không được dùng thay user ID.
- `<!here>`, `<!channel>`, `<!everyone>` chỉ xuất hiện trong template được phê duyệt.
- Chuỗi `<@U...>` từ dữ liệu người dùng không trở thành mention.
- Channel ID hoặc user group ID không được lấy trực tiếp từ input không tin cậy.
- Mention không được thêm vào fallback text nếu template không chủ ý gửi thông báo.
- Số lượng mention nằm trong giới hạn sản phẩm và không làm message gây nhiễu.

Nếu app có nhiều workspace, test cùng một user ID ở hai workspace khác nhau để bảo đảm việc tra cứu và authorization dùng đúng installation. Không giả định một ID trong workspace A có thể được dùng với token của workspace B.

## 7. Kiểm thử template độc lập với Slack SDK

Template renderer nên nhận một model đầu vào rõ ràng và trả về một model message. Không nên để template tự gọi `MethodsClient` hoặc đọc biến môi trường.

Ví dụ model nội bộ:

```java
public record IncidentNotification(
    String incidentId,
    String serviceName,
    String environment,
    String severity,
    String summary,
    String incidentUrl,
    String ownerSlackUserId) {
}
```

Renderer có thể dựng nội dung:

```java
public final class IncidentMessageTemplate {

    public SlackMessage render(IncidentNotification incident) {
        String title = "Incident " + incident.incidentId();
        String summary = SlackMrkdwnEscaper.escapeLiteral(incident.summary());
        String owner = incident.ownerSlackUserId() == null
            ? "Chưa có người phụ trách"
            : SlackMentions.user(incident.ownerSlackUserId());

        return SlackMessage.builder()
            .fallbackText(title + ": " + incident.summary())
            .header(title)
            .summary(summary)
            .owner(owner)
            .url(incident.incidentUrl())
            .build();
    }
}
```

`SlackMessage` là DTO nội bộ do ứng dụng định nghĩa. Khi thiết kế thực tế, `summary` có thể được biểu diễn bằng `plain_text` thay vì mrkdwn; `owner` là mention chỉ sau khi user ID được xác minh; `incidentUrl` phải qua allowlist HTTPS/domain. Ví dụ tập trung vào việc tách renderer khỏi transport.

### Những điều cần assert ở template test

- Tiêu đề có incident ID và mức độ ưu tiên chính xác.
- Environment hiển thị đúng, không lấy nhầm giá trị production/staging.
- Summary không bị mất Unicode, xuống dòng hoặc bị biến thành mention.
- Owner trống tạo fallback dễ hiểu, không tạo chuỗi `<@null>`.
- URL đúng record, đúng domain và không chứa token.
- Fallback text đủ ngữ cảnh cho notification preview và client không render blocks.
- Các trường tùy chọn không tạo block rỗng hoặc text `null`.
- Template không tự thêm `<!here>`/`<!channel>` khi không có policy cho phép.

## 8. Kiểm thử cấu trúc Block Kit

Block Kit là JSON có cấu trúc. Một message có thể gồm `header`, `section`, `context`, `divider`, `actions` và các block khác. Trong mỗi block, element và text object phải có đúng `type` cùng các trường bắt buộc.

Ví dụ message có header, summary và button:

```json
{
  "text": "Incident INC-842: tỷ lệ lỗi thanh toán tăng cao. Mở incident để xem chi tiết.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Cảnh báo thanh toán"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Incident:* INC-842\n*Mức độ:* High"
      }
    },
    {
      "type": "actions",
      "block_id": "incident_INC-842_actions_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident_open",
          "text": {
            "type": "plain_text",
            "text": "Mở incident"
          },
          "url": "https://ops.example.com/incidents/INC-842"
        }
      ]
    }
  ]
}
```

Trong test, không chỉ assert JSON có chuỗi `"type":"actions"`. Hãy parse JSON thành tree và kiểm tra đường dẫn, kiểu dữ liệu và giá trị quan trọng. Ví dụ:

- Top-level `text` có fallback.
- `blocks` là array và không rỗng.
- Mỗi block có `type` hợp lệ.
- `header.text.type` là `plain_text`.
- `section.text.type` là `mrkdwn` hoặc `plain_text` theo thiết kế.
- Button có `text` hợp lệ và `action_id` duy nhất khi là interactive action.
- Link button có URL HTTPS thuộc domain được phép.
- `block_id` ổn định và không bị trùng trong cùng message nếu ứng dụng dùng chúng để định danh.

### Giới hạn Block Kit

Slack áp dụng giới hạn về số block, độ dài text, số field và số element trong các block. Các giới hạn phụ thuộc loại block và có thể được cập nhật. Ví dụ message có giới hạn tổng số block; section có giới hạn text và số field; actions block giới hạn số element. Hãy quản lý các giới hạn trong một lớp validation tập trung và đối chiếu tài liệu Block Kit hiện hành khi nâng cấp SDK/API.

Không rải số giới hạn trong nhiều template. Tạo validator dùng các hằng số theo tài liệu đã kiểm tra, và viết boundary test cho giá trị tối đa, vượt tối đa và dữ liệu Unicode. Đừng cắt chuỗi bằng số UTF-16 code unit một cách tùy tiện nếu việc đó có thể tách surrogate pair hoặc emoji; chọn cách cắt theo code point/grapheme phù hợp với yêu cầu hiển thị.

## 9. Kiểm thử JSON serialization

Không tự nối chuỗi JSON. Dùng serializer để xử lý dấu ngoặc kép, backslash, newline, tab và Unicode.

Ví dụ test một DTO payload do ứng dụng sở hữu bằng Jackson:

```java
@Test
void serializesDynamicTextAsValidJson() throws Exception {
    SlackMessage message = SlackMessage.builder()
        .fallbackText("Customer said: \"retry\"\\again\nThanh toán lỗi 🚨")
        .build();

    String json = objectMapper.writeValueAsString(message);
    JsonNode root = objectMapper.readTree(json);

    assertEquals(
        "Customer said: \"retry\"\\again\nThanh toán lỗi 🚨",
        root.path("fallbackText").asText()
    );
}
```

Trong payload Slack thật, property thường được serialize theo snake_case như `block_id`, `action_id`, `response_url` tùy model. Cần cấu hình serializer/model đúng với Slack SDK hoặc dùng DTO có tên field đúng. Test trên minh họa nguyên tắc round-trip: serialize rồi parse lại phải giữ nguyên nội dung gốc.

Nếu dùng Slack Java SDK `Payload` và Block Kit model, hãy kiểm thử chính serializer mà transport SDK dùng hoặc bắt request body ở HTTP adapter. Không kiểm tra một serializer Jackson riêng rồi suy ra Gson/serializer của SDK chắc chắn tạo JSON giống hệt.

## 10. Contract test cho Block Kit template

Có thể lưu một số payload fixture JSON đã được review để phát hiện thay đổi ngoài ý muốn. Fixture nên tập trung vào hợp đồng quan trọng thay vì cố định mọi thứ như thứ tự property JSON.

Ví dụ các contract:

| Contract | Assertion |
|---|---|
| Fallback | Top-level `text` tồn tại và có nội dung đủ hiểu |
| Header | Có tối đa một header và title không rỗng |
| Dynamic summary | Nội dung từ nguồn ngoài được đặt trong `plain_text` hoặc escape đúng khi dùng mrkdwn |
| Mention | Chỉ có mention do helper/policy tạo |
| Actions | Mỗi interactive button có `action_id` được đăng ký |
| Link | URL HTTPS và domain nằm trong allowlist |
| IDs | `block_id`/`action_id` ổn định, có version khi template thay đổi |
| Limits | Số block, field, element và độ dài nằm trong giới hạn |
| Accessibility | Có fallback text; hình ảnh có alt text; nhãn button dễ hiểu |

Golden/snapshot test hữu ích cho layout lớn, nhưng dễ tạo diff nhiễu khi thứ tự JSON hoặc metadata không quan trọng thay đổi. Kết hợp snapshot với semantic assertions để test chỉ thất bại khi hợp đồng thực sự bị phá vỡ.

## 11. Kiểm thử Block Kit helper của Slack Java SDK

Slack Java SDK cung cấp model và helper để dựng Block Kit. Có thể dùng builder/helper thay cho JSON string thủ công.

Ví dụ tạo payload:

```java
import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.*;
import static com.slack.api.webhook.WebhookPayloads.payload;

Payload payload = payload(p -> p
    .text("Incident INC-842 cần được kiểm tra.")
    .blocks(asBlocks(
        section(s -> s.text(markdownText("*Incident INC-842*"))),
        section(s -> s.text(plainText("Payments <@U0123456789>"))),
        divider()
    ))
);
```

Ví dụ minh họa sự kết hợp giữa mrkdwn cố định và plain text động. Tên helper, package và builder có thể khác theo phiên bản SDK; kiểm tra Javadoc của dependency đang pin. `Payload` ở đây là payload Incoming Webhook; với Web API, dùng request model của method như `ChatPostMessageRequest` và truyền `blocks` theo kiểu được SDK hỗ trợ.

Trong test, có thể kiểm tra model trước khi gửi và kiểm tra JSON cuối cùng ở transport boundary. Điều này phát hiện cả lỗi template lẫn lỗi serialize/adapter.

## 12. Kiểm thử link button và URL

Button có trường `url` sẽ điều hướng người dùng tới trang nghiệp vụ. URL cần được kiểm tra độc lập với JSON escaping.

Các assertion nên có:

- Chỉ chấp nhận `https` trong production.
- Host phải thuộc allowlist domain của hệ thống.
- Không cho phép `javascript:`, `data:` hoặc scheme không được hỗ trợ.
- Không chứa access token, API key, password hoặc session cookie trong query string.
- URL được encode đúng khi có query parameter.
- URL trỏ tới đúng incident/ticket tương ứng với message.
- Trang đích vẫn yêu cầu authentication và authorization.

Không dùng regex đơn giản để xác thực toàn bộ URL. Parse bằng `URI`, kiểm tra scheme/host/port và áp dụng allowlist. Kiểm tra redirect đích nếu hệ thống có short URL hoặc redirect service.

## 13. Kiểm thử nội dung mention và fallback text

Slack message có `blocks` vẫn nên có top-level `text` fallback phù hợp cho notification preview và client không hiển thị đầy đủ block. Fallback text cũng là một bề mặt có thể tạo mention ngoài ý muốn.

Kiểm thử cần bảo đảm:

- Fallback không vô tình chứa `<!here>`, `<!channel>` hoặc `<!everyone>`.
- Nếu template chủ đích mention một user, mention xuất hiện đúng nơi và đúng user ID.
- Nếu chỉ muốn hiển thị tên người dùng, dùng plain text thay vì mention syntax.
- Không tạo mention từ `summary`, log line, tên file hoặc trường do khách hàng kiểm soát.
- Fallback text không làm lộ dữ liệu mà blocks đã ẩn theo vai trò.
- Fallback có nội dung ngắn gọn, diễn đạt được sự kiện và hành động chính.

Đừng giả định mention chỉ được parse trong blocks; top-level text cũng cần kiểm tra theo cách Slack xử lý message text và parse options của method.

## 14. Kiểm thử response và lỗi payload

Một payload có thể là JSON hợp lệ nhưng Slack vẫn từ chối vì schema hoặc giới hạn Block Kit. Test adapter nên phân biệt:

| Response | Ý nghĩa | Assertion |
|---|---|---|
| HTTP 200 + Web API `ok: true` | Slack chấp nhận method | Đánh dấu accepted |
| HTTP 200 + `ok: false`, `invalid_blocks` | Payload Block Kit sai | Permanent request error; không retry nguyên trạng |
| HTTP 200 + `ok: false`, `msg_too_long` | Nội dung vượt giới hạn | Sửa template hoặc rút gọn |
| HTTP 200 + `ok: false`, `missing_scope` | Token thiếu quyền | Configuration blocked |
| HTTP 429 | Rate limit | Tôn trọng `Retry-After` |
| HTTP 5xx | Lỗi dịch vụ | Retry có giới hạn |
| Webhook HTTP 200/body `ok` | Incoming Webhook chấp nhận request | Đánh dấu accepted |
| Webhook HTTP 400/body `invalid_payload` | Payload webhook không hợp lệ | Sửa payload; không retry nguyên trạng |

Không dùng cùng parser response cho Slack Web API và Incoming Webhooks. Web API trả JSON `ok/error`; Incoming Webhooks thường trả HTTP status và body text.

## 15. Integration test trong workspace thử nghiệm

Unit test và contract test không thể chứng minh mọi client Slack render giống nhau. Nên có một integration test có kiểm soát với workspace/channel sandbox:

1. Cài app thử nghiệm với scope tối thiểu cần thiết.
2. Cấu hình webhook hoặc Bot Token riêng cho môi trường test.
3. Gửi một payload đại diện cho mỗi template quan trọng.
4. Kiểm tra message được chấp nhận và hiển thị đúng block, link, mention và fallback.
5. Thử dữ liệu Unicode, ký tự đặc biệt và trường rỗng.
6. Kiểm tra button action nếu template có tương tác.
7. Xóa hoặc dọn message test nếu chính sách workspace cho phép.
8. Thu hồi credential test khi không còn dùng.

Không gửi payload lỗi, thử mass mention hoặc chạy stress test trong channel production. Không dùng credential production trong CI. Integration test nên được chạy theo lịch hoặc trước release, còn unit/contract tests chạy thường xuyên trong pipeline.

## 16. Kiểm thử khả năng truy cập và trải nghiệm đọc

Block Kit message có thể render khác nhau trên desktop, mobile, notification preview và screen reader. Kiểm thử nên xác nhận:

- Top-level `text` mô tả được thông báo khi blocks không hiển thị.
- Image block có `alt_text` phù hợp.
- Button label mô tả hành động, không chỉ ghi “Click here”.
- Thông tin quan trọng không chỉ được thể hiện bằng màu sắc hoặc emoji.
- Thứ tự block hợp lý khi đọc từ trên xuống.
- Message không quá dài và có link tới nguồn chi tiết khi cần.
- Nội dung mrkdwn không tạo bố cục khó đọc khi xuống dòng hoặc có Unicode.

Với cảnh báo khẩn cấp, đặt mức độ và hành động chính trong phần đầu message để người nhận hiểu nhanh ngay cả khi preview bị cắt ngắn.

## 17. Bộ test tối thiểu trước khi phát hành template

| Nhóm | Test tối thiểu |
|---|---|
| Template | Nội dung đầy đủ, fallback, trường tùy chọn, môi trường và severity |
| Escaping | `&`, `<`, `>`, quote, backslash, newline, Unicode, emoji và chuỗi mention giả |
| Mention | User ID hợp lệ, user không thuộc workspace, mass mention bị chặn, tên hiển thị không thành mention |
| Block Kit | Block type, text object type, action ID, URL, block ID và giới hạn |
| Serialization | JSON round-trip, snake_case và không nối JSON thủ công |
| Response | `invalid_blocks`, `msg_too_long`, `missing_scope`, 429, 5xx và webhook text response |
| Integration | Gửi đến sandbox, kiểm tra render, link và mention thực tế |
| Security | Không lộ token/URL, không cho dữ liệu tự do tạo link/mention hoặc URL ngoài allowlist |
| Accessibility | Fallback text, alt text, nhãn button và thứ tự đọc |

Một template chỉ nên được đánh dấu sẵn sàng khi các test liên quan đều đạt và payload đại diện đã được kiểm tra trong workspace sandbox.

## 18. Ví dụ tổ chức test trong dự án Spring

Có thể chia package theo trách nhiệm:

```text
src/main/java/com/example/notification/slack/
  template/
    IncidentMessageTemplate.java
  format/
    SlackMrkdwnEscaper.java
    SlackMentions.java
  validation/
    SlackPayloadValidator.java
    SlackUrlPolicy.java
  delivery/
    SlackMessageSender.java

src/test/java/com/example/notification/slack/
  template/
    IncidentMessageTemplateTest.java
  format/
    SlackMrkdwnEscaperTest.java
    SlackMentionsTest.java
  validation/
    SlackPayloadValidatorTest.java
    SlackUrlPolicyTest.java
  delivery/
    SlackMessageSenderTest.java
```

Đây là cách tổ chức gợi ý. Điểm quan trọng là template/format/validation có thể kiểm thử độc lập, còn sender kiểm tra request/response và retry policy. Không đặt logic escape hoặc tạo mention bên trong controller hoặc rải rác ở mọi service nghiệp vụ.

## 19. Quy trình kiểm thử một template mới

1. Xác định người nhận, mục đích thông báo và hành động mà người dùng cần thực hiện.
2. Tạo model đầu vào có kiểu dữ liệu rõ ràng.
3. Dựng template bằng block/text object; dùng `plain_text` cho nội dung tự do khi không cần định dạng.
4. Nếu phải chèn dữ liệu động vào mrkdwn, escape `&`, `<`, `>` và không nối chuỗi markup không tin cậy.
5. Tạo mention từ ID đã xác minh và áp dụng allowlist cho mass mention.
6. Validate Block Kit structure, text length, số block/element, `action_id`, `block_id` và URL.
7. Serialize bằng serializer của adapter/SDK và parse lại để kiểm tra hợp đồng JSON.
8. Chạy unit/contract tests với dữ liệu Unicode, ký tự đặc biệt và payload biên.
9. Gửi integration test đến workspace/channel sandbox và kiểm tra render.
10. Theo dõi response Slack, phân loại lỗi payload và chỉ phát hành template đã được xác nhận.

## 20. Tài liệu tham khảo

- [Slack: Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack: Block Kit](https://docs.slack.dev/block-kit/)
- [Slack: Block Kit blocks reference](https://docs.slack.dev/reference/block-kit/blocks/)
- [Slack: Block Kit composition objects](https://docs.slack.dev/reference/block-kit/composition-objects/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Incoming Webhooks](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## 21. Nguyên tắc cần ghi nhớ

Kiểm thử template, escaping, mention và Block Kit ở các lớp riêng. JSON serializer xử lý cú pháp JSON; Slack mrkdwn escaping xử lý `&`, `<`, `>` khi cần hiển thị literal trong mrkdwn. Với nội dung tự do hoặc không tin cậy, ưu tiên `plain_text` thay vì nối trực tiếp vào mrkdwn. Mention phải được tạo từ Slack ID đã xác minh và theo allowlist; không để nội dung ngoài kiểm soát kích hoạt `<!here>`, `<!channel>` hoặc `<!everyone>`.

Block Kit cần được kiểm tra theo cấu trúc JSON, text object, action IDs, URL, fallback text, accessibility và giới hạn hiện hành. Dùng unit tests cho renderer/escaper, contract tests cho payload serialize và integration tests trong workspace sandbox. Không retry nguyên trạng lỗi `invalid_blocks` hoặc `msg_too_long`; sửa template trước khi gửi lại. Cách kiểm thử theo lớp giúp ứng dụng Java/Spring gửi thông báo đúng nội dung, an toàn và nhất quán trên Slack.
