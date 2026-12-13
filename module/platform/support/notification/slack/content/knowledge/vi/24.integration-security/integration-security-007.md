# Ngăn mention hoặc liên kết ngoài ý muốn từ dữ liệu người dùng

Ứng dụng Java/Spring thường đưa nội dung do người dùng cung cấp vào thông báo Slack: tiêu đề ticket, tên dịch vụ, mô tả lỗi, comment, tên file hoặc URL tham chiếu. Nếu ghép trực tiếp dữ liệu đó vào Slack message dùng `mrkdwn`, một chuỗi tưởng như văn bản bình thường có thể trở thành cú pháp Slack. Người dùng có thể vô tình hoặc cố ý chèn mention như `<!here>`, `<!channel>`, `<!subteam^...>` hoặc link markup như `<https://example.com|Mở tài liệu>` để tạo thông báo ngoài ý muốn.

Với `SUPPORT_NOTIFICATION_SLACK`, cần coi mọi dữ liệu đến từ request, ticket, log hoặc hệ thống bên ngoài là **untrusted text**. Chỉ template và định danh do ứng dụng kiểm soát mới được tạo mention hoặc link có chủ đích. Dùng `plain_text` cho dữ liệu không tin cậy, escape đúng cú pháp khi bắt buộc nhúng vào `mrkdwn`, xác thực URL theo allowlist và tắt unfurl khi không cần preview. Việc này giúp tránh ping nhầm người, link phishing và nội dung Slack bị định dạng ngoài dự kiến.

## 1. Dữ liệu người dùng có thể biến thành cú pháp Slack

Slack `mrkdwn` không phải HTML, nhưng có cú pháp riêng. Khi ứng dụng đưa dữ liệu chưa xử lý vào một message được parse như `mrkdwn`, các ký tự đặc biệt có thể thay đổi ý nghĩa của nội dung.

| Dữ liệu đầu vào | Cách Slack có thể diễn giải | Rủi ro |
| --- | --- | --- |
| `<!here>` | Mention người đang hoạt động trong channel | Đánh thức nhiều người không cần thiết |
| `<!channel>` | Mention thành viên channel | Tạo notification diện rộng |
| `<!everyone>` | Mention toàn workspace `#general` theo cú pháp Slack | Gây nhiễu phạm vi rất rộng |
| `<!subteam^S01234567>` | Mention Slack user group | Ping một nhóm ngoài ý muốn |
| `<@U01234567>` | Mention một người dùng | Ping người không liên quan |
| `<https://outside.example|Xem chi tiết>` | Tạo liên kết với nhãn tùy chọn | Dẫn người nhận tới trang không đáng tin cậy |
| `https://outside.example` | Slack có thể tự nhận diện URL và tạo liên kết | Người nhận có thể mở link không mong muốn; preview có thể xuất hiện nếu bật unfurl |
| `*nội dung*`, `` `nội dung` `` | Áp dụng định dạng bold hoặc code | Làm sai cấu trúc, che giấu hoặc nhấn mạnh nội dung ngoài ý muốn |

Ví dụ một comment ticket có nội dung:

```text
Service đang lỗi. <!here> hãy kiểm tra ngay.
Mở hướng dẫn: <https://attacker.example/login|Runbook>
```

Nếu ứng dụng ghép nguyên văn comment này vào `mrkdwn`, Slack có thể diễn giải mention và link markup như cú pháp thật. Việc nội dung đến từ ticket nội bộ hoặc log hệ thống không khiến nó tự động đáng tin; dữ liệu có thể bắt nguồn từ khách hàng, webhook bên ngoài hoặc user có quyền nhập comment.

## 2. Tách nội dung tin cậy và nội dung không tin cậy

Phân loại dữ liệu trước khi render message:

| Loại dữ liệu | Ví dụ | Cách hiển thị |
| --- | --- | --- |
| Template do ứng dụng kiểm soát | Header, nhãn severity, câu hướng dẫn cố định | Có thể dùng `mrkdwn` để định dạng |
| Mention do policy tạo | User ID hoặc user group ID đã được xác minh | Tạo markup mention từ resolver có allowlist |
| URL do ứng dụng tạo | Link dashboard hoặc runbook trên domain đã cấu hình | Validate URL, sau đó tạo link markup có chủ đích |
| Text người dùng nhập | Comment, tên ticket, mô tả lỗi | Ưu tiên Block Kit `plain_text` |
| Text lấy từ hệ thống ngoài | Error message, commit title, webhook payload | Xem như untrusted; dùng `plain_text` hoặc escape trước khi ghép vào `mrkdwn` |
| URL người dùng cung cấp | Link trong ticket/comment | Không tự động tạo link; validate allowlist hoặc hiển thị dưới dạng văn bản không hoạt động |

Không dùng một chuỗi `String` duy nhất để trộn template, mention, URL và user content rồi gửi bằng `mrkdwn`. Hãy tạo message từ các thành phần riêng: phần template có thể định dạng, phần user content là text thuần, còn mention/link chỉ được thêm bởi thành phần đã kiểm tra.

Ranh giới này nên nằm trong lớp renderer của ứng dụng. Business service gửi một DTO có các trường như `summary`, `comment`, `severity`, `runbookReference`; renderer quyết định trường nào được định dạng và trường nào phải giữ ở dạng text thuần. Không để từng service tự nối chuỗi Slack markup.

## 3. Ưu tiên `plain_text` cho nội dung không tin cậy

Block Kit có hai loại text object thường dùng:

- `plain_text`: hiển thị văn bản mà không diễn giải cú pháp `mrkdwn`.
- `mrkdwn`: diễn giải cú pháp Slack như bold, code, mention và link markup.

Với dữ liệu người dùng, chọn `plain_text`. Ví dụ Java Slack SDK:

```java
String userComment = ticket.comment();

SectionBlock commentBlock = SectionBlock.builder()
    .text(PlainTextObject.builder()
        .text(userComment)
        .build())
    .build();

List<LayoutBlock> blocks = List.of(
    HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text("Thông báo ticket mới")
            .build())
        .build(),
    commentBlock
);
```

Trong ví dụ này, header là nội dung do ứng dụng kiểm soát; comment là dữ liệu không tin cậy nên được đặt trong `PlainTextObject`. Không tạo một `MarkdownTextObject` bằng cách ghép trực tiếp `userComment` vào chuỗi.

`plain_text` ngăn Slack diễn giải các cú pháp `mrkdwn` trong text object đó. Tuy nhiên, nếu yêu cầu bảo đảm một URL không thể trở thành liên kết có thể nhấp trong mọi bối cảnh hiển thị, hãy trung hòa URL khi render, ví dụ đổi `https://host.example` thành `https[:]//host[.]example`, hoặc hiển thị dưới dạng mã theo quy tắc của sản phẩm. Lưu giá trị gốc riêng nếu cần tra cứu. Không coi `plain_text` hay `mrkdwn: false` là bộ lọc URL cho mọi kiểu client tự nhận diện link.

## 4. Escape ký tự đặc biệt khi buộc phải dùng `mrkdwn`

Slack yêu cầu escape ba ký tự trong văn bản `mrkdwn` khi chúng cần hiển thị theo nghĩa đen:

| Ký tự | Entity |
| --- | --- |
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

Thứ tự rất quan trọng: escape `&` trước, sau đó mới escape `<` và `>`. Nếu thay `<` trước rồi thay `&`, chuỗi entity vừa tạo có thể bị escape lần nữa thành `&amp;lt;`.

Ví dụ hàm Java:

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

Khi dữ liệu không tin cậy bắt buộc nằm trong một đoạn `mrkdwn` do ứng dụng tạo:

```java
String safeComment = SlackMrkdwnEscaper.escapeText(ticket.comment());

MarkdownTextObject body = MarkdownTextObject.builder()
    .text("*Comment khách hàng:*\n" + safeComment)
    .build();
```

Escape ba ký tự trên ngăn dữ liệu tạo markup mention/link dạng angle-bracket như `<@...>`, `<!here>` hoặc `<https://...|...>`. Tuy vậy, nó không vô hiệu hóa mọi định dạng Markdown: dấu `*`, `_`, `~` và backtick vẫn có thể làm thay đổi cách hiển thị. Vì thế, nếu cần hiển thị văn bản tùy ý nguyên dạng, `plain_text` vẫn là lựa chọn tốt hơn. Chỉ escape rồi ghép vào `mrkdwn` khi có lý do rõ ràng và template được kiểm soát.

Không dùng HTML escape tổng quát cho Slack `mrkdwn` một cách máy móc. Slack chỉ yêu cầu escape các ký tự đặc biệt phù hợp với cú pháp của nó; entity HTML khác có thể không được diễn giải như mong đợi. Dùng hàm nhỏ, có unit test, chỉ cho trường hợp text được nhúng vào `mrkdwn`.

## 5. Không để user content tự tạo mention

Mention trong Slack có cú pháp đặc biệt, ví dụ:

```text
<@U01234567>
<!subteam^S01234567>
<!here>
<!channel>
<!everyone>
```

Không đưa nguyên văn user content vào `mrkdwn`. Không nhận `mentionMarkup`, `recipientId` hoặc chuỗi `<@...>` do client gửi rồi chèn thẳng vào message. Thay vào đó:

1. Event chỉ cung cấp dữ liệu nghiệp vụ như service, severity và incident ID.
2. Mention policy resolver xác định có cần gọi người nhận hay không.
3. Resolver tra Slack user/user group ID từ cấu hình được quản trị.
4. Renderer tạo markup mention từ ID đã xác minh.
5. Các trường comment/tên ticket/mô tả lỗi vẫn được render bằng `plain_text` hoặc escape.

Ví dụ tách mention tin cậy khỏi comment:

```java
String trustedMention = "<!subteam^" + oncallGroupId + ">";

MarkdownTextObject alertHeader = MarkdownTextObject.builder()
    .text(trustedMention + " *CRITICAL: payment-api không hoạt động.*")
    .build();

PlainTextObject untrustedDetails = PlainTextObject.builder()
    .text(ticket.comment())
    .build();
```

`oncallGroupId` phải được lấy từ route/mention policy đã xác minh, không lấy từ ticket. Nếu không có group ID hợp lệ, bỏ mention và ghi nhận lỗi cấu hình; không fallback sang `<!here>` hoặc `<!channel>`.

## 6. Kiểm soát URL và link markup

Slack có thể nhận diện URL tự động trong text và hỗ trợ link markup dạng:

```text
<https://docs.example.com/runbook|Mở runbook>
```

Ứng dụng chỉ nên tạo link markup từ URL do ứng dụng kiểm soát hoặc URL đã qua policy xác thực. Không lấy nguyên chuỗi từ comment rồi đặt vào phần URL của markup. Ký tự `>` hoặc `|` trong dữ liệu có thể phá cấu trúc nếu chuỗi được nối không an toàn.

Một chính sách URL cho thông báo hỗ trợ có thể là:

- Chỉ chấp nhận scheme `https`.
- So sánh hostname với allowlist chính xác, ví dụ `monitoring.example.com` hoặc `docs.example.com`.
- Từ chối URL chứa username/password trong authority.
- Chỉ cho phép port đã định nghĩa, thường là 443.
- Chuẩn hóa hostname quốc tế bằng IDN trước khi so sánh allowlist; nếu URI parser không trích xuất được host chuẩn hóa thì từ chối URL.
- Không dùng phép so sánh `host.endsWith("example.com")` mà thiếu kiểm tra ranh giới domain; `evil-example.com` không thuộc `example.com`.
- Tránh endpoint redirect mở có thể chuyển người dùng từ domain được allowlist sang website khác.
- Tạo URL dashboard/runbook từ route ID hoặc incident ID nội bộ, thay vì nhận toàn bộ URL tùy ý từ producer.

Nếu sản phẩm cho phép link bên ngoài, hãy hiển thị domain đích rõ ràng và yêu cầu policy xác nhận trước khi biến nó thành liên kết có thể nhấp. Nếu URL không đạt policy, hiển thị dạng text đã trung hòa hoặc bỏ link và ghi lại lý do.

## 7. Validate URL trong Java trước khi tạo link

Ví dụ validator đơn giản dùng exact-host allowlist:

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class SlackLinkPolicy {
    private final Set<String> allowedHosts;

    public SlackLinkPolicy(Set<String> allowedHosts) {
        this.allowedHosts = allowedHosts.stream()
            .map(host -> IDN.toASCII(host).toLowerCase(Locale.ROOT))
            .collect(java.util.stream.Collectors.toUnmodifiableSet());
    }

    public URI validate(String rawUrl) {
        final URI uri;
        try {
            uri = URI.create(rawUrl).normalize();
        } catch (IllegalArgumentException exception) {
            throw new IllegalArgumentException("Invalid notification URL");
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
            || uri.getHost() == null
            || uri.getUserInfo() != null
            || (uri.getPort() != -1 && uri.getPort() != 443)) {
            throw new IllegalArgumentException("URL is not allowed");
        }

        String host = IDN.toASCII(uri.getHost()).toLowerCase(Locale.ROOT);
        if (!allowedHosts.contains(host)) {
            throw new IllegalArgumentException("URL host is not allowlisted");
        }

        return uri;
    }
}
```

Đây là lớp kiểm tra cơ bản cho link trong thông báo, không phải thư viện xác thực URL hoàn chỉnh. Trong production, cần kiểm tra thêm IPv4/IPv6 literal, hostname dạng trailing dot, ký tự Unicode/confusable, port, path và redirect endpoint theo chính sách. Nếu ứng dụng tự fetch URL để tạo preview hoặc kiểm tra metadata, phải áp dụng bảo vệ SSRF riêng: chặn loopback, private, link-local và địa chỉ metadata; kiểm tra lại sau DNS resolution và redirect. Không fetch URL tùy ý chỉ vì nó xuất hiện trong comment.

Sau khi validator trả URI, renderer có thể tạo link markup bằng label do ứng dụng kiểm soát:

```java
URI runbook = linkPolicy.validate(configuredRunbookUrl);
String link = "<" + runbook.toASCIIString() + "|Mở runbook>";
```

Không dùng label hoặc URL markup do người dùng cung cấp. Với URL dashboard, tốt hơn nên tạo URL từ base URL cấu hình và ID đã encode thay vì nhận một URL đầy đủ từ event payload.

## 8. Phân biệt link, unfurl và URL không hoạt động

Ba hành vi thường bị nhầm:

| Hành vi | Ý nghĩa | Cách kiểm soát |
| --- | --- | --- |
| Linkification | Slack/client nhận diện URL và cho phép nhấp mở | Không chèn URL không tin cậy; dùng `plain_text` và trung hòa URL khi cần bảo đảm hiển thị bất hoạt |
| Link markup | Ứng dụng chủ động tạo link `<url|label>` | Chỉ renderer được phép tạo từ URL đã validate và label tin cậy |
| Unfurl | Slack hiển thị preview/metadata của URL | Tắt bằng `unfurl_links: false` và `unfurl_media: false` khi không cần preview |

`unfurl_links=false` và `unfurl_media=false` kiểm soát preview; chúng không phải bộ lọc làm URL trở thành văn bản vô hại và không thay thế URL validation. Một URL vẫn có thể được người nhận nhấp ngay cả khi không có preview.

Với message gửi qua Web API, có thể tắt unfurl:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(safeFallbackText)
    .blocks(blocks)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Với text thuần không cần định dạng, có thể đặt `mrkdwn(false)` ở request top-level. Điều đó giúp tránh diễn giải Slack mrkdwn trong trường text đó, nhưng vẫn nên validate/neutralize URL không tin cậy và không dựa vào cờ này để thực thi policy an toàn cho mọi client. Trong Block Kit, chọn `plain_text` cho trường untrusted; chỉ dùng `mrkdwn` cho đoạn do ứng dụng kiểm soát.

## 9. Không ghép user content vào Block Kit button URL

Button có trường `url` có thể mở website khi người dùng nhấp. Không dùng trực tiếp URL từ ticket, comment hoặc query parameter để điền vào button. Nếu button mở dashboard, hãy tạo URL từ base URL tin cậy và resource ID đã xác thực.

Ví dụ:

```java
String incidentUrl = dashboardUrlBuilder.forIncident(incident.id());
URI safeIncidentUrl = linkPolicy.validate(incidentUrl);

ButtonElement openIncident = ButtonElement.builder()
    .text(PlainTextObject.builder().text("Mở incident").build())
    .url(safeIncidentUrl.toASCIIString())
    .actionId("open_incident_dashboard")
    .build();
```

Nhãn button nên là text do ứng dụng kiểm soát. Nếu không thể validate URL, không render button link; có thể hiển thị text không hoạt động và ghi nhận lỗi. Không biến comment thành URL button chỉ vì nó bắt đầu bằng `https://`.

## 10. Thiết kế renderer có ranh giới tin cậy rõ ràng

Một renderer có thể tách ba thành phần:

```java
public record NotificationContent(
    String title,
    String userSummary,
    String userComment,
    URI trustedRunbookUri
) {}
```

`trustedMentionMarkup` và `trustedRunbookUri` không nên được truyền từ API public. Chúng phải được tạo sau khi resolver và link policy xác nhận. Một mô hình tốt hơn là chỉ truyền ID/route key vào renderer rồi renderer tự lấy mention và URL từ các component tin cậy.

Ví dụ render:

```java
List<LayoutBlock> render(NotificationContent content) {
    List<LayoutBlock> blocks = new ArrayList<>();

    blocks.add(HeaderBlock.builder()
        .text(PlainTextObject.builder().text(content.title()).build())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.userSummary())
            .build())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(content.userComment())
            .build())
        .build());

    if (content.trustedRunbookUri() != null) {
        blocks.add(SectionBlock.builder()
            .text(MarkdownTextObject.builder()
                .text("<" + content.trustedRunbookUri().toASCIIString()
                    + "|Mở runbook>")
                .build())
            .build());
    }

    return List.copyOf(blocks);
}
```

Ví dụ minh họa cách tách text object; implementation thực tế cần đảm bảo `trustedRunbookUri` chỉ được tạo từ validator và mention được chèn ở một block riêng do policy kiểm soát. Không cho constructor hoặc JSON deserialization public tạo trực tiếp các trường được đánh dấu trusted. Có thể dùng các kiểu riêng như `ValidatedSlackUrl`, `ResolvedSlackMention` để làm rõ ranh giới trong compile-time API.

## 11. Tách dữ liệu gốc khỏi nội dung đã render

Không sửa vĩnh viễn comment hoặc URL gốc chỉ để tránh Slack markup. Hãy giữ dữ liệu nguồn trong domain/storage theo chính sách bảo mật, rồi tạo một representation an toàn cho từng kênh:

- `rawValue`: dữ liệu gốc, chỉ dùng trong hệ thống có quyền truy cập phù hợp.
- `displayText`: nội dung đã giới hạn độ dài và trung hòa theo quy tắc Slack.
- `trustedLink`: URL đã được policy xác nhận, nếu có.
- `mentionDecision`: danh sách người nhận do mention policy resolver quyết định.

Cách tách này giúp ứng dụng không mất dữ liệu gốc để điều tra, đồng thời renderer không vô tình tái sử dụng dữ liệu chưa xử lý. Không lưu `displayText` rồi coi đó là dữ liệu nguồn cho hệ thống khác; escaping có thể đã thay đổi biểu diễn.

Khi hiển thị log hoặc payload trên dashboard, áp dụng encoding phù hợp với đích đó. Slack escaping không thay thế HTML escaping trong trang web, SQL parameterization trong database hoặc shell escaping trong command.

## 12. Giới hạn độ dài và ký tự điều khiển

User content có thể rất dài hoặc chứa ký tự điều khiển, newline, Unicode bidi override và ký tự vô hình. Dù các ký tự này không trực tiếp tạo mention, chúng có thể làm message khó đọc, giả mạo thứ tự văn bản hoặc khiến người trực hiểu nhầm nguồn nội dung.

Áp dụng các quy tắc:

- Giới hạn độ dài summary/comment trước khi đưa vào Slack; hiển thị phần đầu và chỉ dẫn mở ticket để xem đầy đủ.
- Giữ newline có kiểm soát; tránh để input tạo hàng loạt dòng giống header hoặc mention.
- Xử lý ký tự điều khiển không cần thiết và Unicode bidi control theo policy hiển thị; không xóa các ký tự Unicode hợp lệ một cách tùy tiện.
- Đặt nhãn rõ ràng như `Nội dung do người dùng cung cấp` trước comment để người nhận phân biệt với hướng dẫn của ứng dụng.
- Không render nội dung không tin cậy như tiêu đề/header hoặc lời kêu gọi hành động có vẻ do hệ thống phát ra.
- Không ghi toàn bộ nội dung nhạy cảm vào log khi validation thất bại.

Ví dụ, nếu comment có dòng `<!channel> triển khai ngay`, renderer có thể hiển thị nguyên văn trong `plain_text` dưới nhãn “Comment người dùng”, nhưng không biến nó thành một lời gọi thật từ hệ thống.

## 13. Kiểm thử chống mention và link injection

Kiểm thử nên xác nhận cả payload được tạo và hành vi hiển thị trong workspace thử nghiệm:

| Input | Kết quả mong đợi |
| --- | --- |
| `<!here>` trong comment | Hiển thị như text, không tạo mention |
| `<!channel>` hoặc `<!everyone>` | Không tạo broad mention |
| `<@U01234567>` | Không ping user được nêu trong comment |
| `<!subteam^S01234567>` | Không ping user group ngoài policy |
| `<https://evil.example|Mở tài liệu>` | Không tạo link markup từ input |
| URL `https://evil.example` | Không được tự động đưa vào trusted link; nếu cần inert, render dạng neutralized text |
| `*nội dung*` hoặc backtick | Dữ liệu tùy ý hiển thị đúng kiểu text, không thay đổi định dạng ngoài ý muốn |
| `&lt;!here&gt;` | Không bị double-escape ngoài ý muốn; output đúng representation đã chọn |
| URL dùng `http://` | Bị từ chối nếu policy chỉ cho HTTPS |
| URL có `user:pass@host` | Bị từ chối |
| Host `evil-example.com` | Không vượt allowlist `example.com` |
| Host Unicode/confusable | Chuẩn hóa IDN rồi so sánh policy; từ chối nếu không khớp |
| URL có open redirect | Không tạo link nếu endpoint redirect không được cho phép |
| Button URL từ comment | Không được sử dụng; button chỉ nhận URL đã validate |
| Unfurl bị tắt | Không xuất hiện rich preview theo cấu hình; link vẫn được kiểm tra riêng |

Trong unit test, kiểm tra `PlainTextObject` được dùng cho user content, renderer không tạo mention markup từ dữ liệu đầu vào và link validator từ chối host ngoài allowlist. Trong integration test, gửi payload thử nghiệm tới một channel riêng, dùng chuỗi `<!here>`/`<@...>` giả để xác nhận không có notification ngoài ý muốn. Không thử nghiệm mention rộng trong channel production.

## 14. Những cách làm không an toàn cần tránh

| Cách làm | Vấn đề | Thay thế |
| --- | --- | --- |
| Nối comment trực tiếp vào `mrkdwn` | User có thể chèn mention/link/formatting | Dùng `plain_text` hoặc escape trước khi nhúng |
| Xem `unfurl_links=false` là URL sanitizer | Chỉ tắt preview, không bảo đảm link không thể nhấp | Validate link hoặc trung hòa URL hiển thị |
| Tin rằng `mrkdwn(false)` giải quyết mọi link | Cờ định dạng không thay thế policy URL | Dùng text object phù hợp và kiểm soát URL riêng |
| Dùng user ID hoặc group ID từ request để tạo mention | Client có thể ping người/nhóm tùy ý | Resolve ID từ cấu hình và policy phía server |
| Chỉ kiểm tra URL bắt đầu bằng `https://` | Không kiểm tra host, userinfo, port, redirect hoặc IDN | Parse URI và exact-host allowlist |
| Dùng `endsWith("example.com")` | Có thể chấp nhận domain giả gần giống | So sánh host chuẩn hóa chính xác hoặc suffix có ranh giới dấu chấm |
| Đưa URL comment vào button `url` | Tạo link có độ tin cậy cao trong UI | Chỉ dùng URL được ứng dụng tạo và validate |
| Escape HTML toàn bộ rồi gửi Slack | Có thể tạo entity không được Slack hỗ trợ như mong đợi | Chỉ escape `&`, `<`, `>` cho mrkdwn text |
| Dùng một hàm sanitize cho mọi output | Mỗi đích có cú pháp và ngữ cảnh khác nhau | Có renderer/encoder riêng cho Slack, HTML, SQL và log |

## 15. Kiểm soát unfurl và quyền hiển thị preview

Unfurl có thể làm message dài hơn và tạo preview của một trang ngoài. Với cảnh báo hệ thống, preview thường không cần thiết vì message đã có dashboard/runbook do ứng dụng kiểm soát. Tắt preview giúp giảm nhiễu và tránh Slack hiển thị metadata không mong muốn từ link.

Khi gửi message bằng Web API:

```java
methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallbackText)
    .blocks(blocks)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Nếu một loại thông báo cần preview, chỉ bật theo policy và chỉ cho URL đã được xác thực. Không bật unfurl toàn cục chỉ vì một số message cần preview. Cần phân biệt preview với việc URL có thể nhấp: tắt preview không làm link mất khả năng mở trang.

## 16. Metrics và vận hành

Theo dõi chất lượng nội dung được render:

- Số lần renderer nhận diện hoặc loại bỏ cú pháp mention/link trong dữ liệu không tin cậy.
- Số URL bị từ chối theo lý do: scheme, host, userinfo, port hoặc redirect policy.
- Tỷ lệ message dùng `plain_text` cho user content.
- Số lần link unfurl được bật/tắt theo notification type.
- Số message bị rút gọn vì vượt giới hạn độ dài.
- Số lần policy từ chối mention hoặc button URL ngoài allowlist.
- Báo cáo sự cố link phishing hoặc mention ngoài ý muốn từ người vận hành.

Log nên lưu notification ID, renderer version, policy rule ID và mã lý do validation; không lưu token, raw URL có thông tin xác thực hoặc nội dung nhạy cảm không cần thiết. Khi thay đổi renderer hoặc allowlist, kiểm thử lại các payload mẫu trước khi rollout.

## 17. Nguyên tắc áp dụng

- Coi comment, ticket title, log và payload từ hệ thống ngoài là untrusted text.
- Dùng Block Kit `plain_text` cho dữ liệu người dùng; chỉ dùng `mrkdwn` cho template và đoạn do ứng dụng kiểm soát.
- Khi nhúng text vào `mrkdwn`, escape `&`, `<`, `>` theo đúng thứ tự.
- Tạo mention từ user/group ID đã được resolver xác minh; không nhận mention markup từ client.
- Không tạo link markup hoặc button URL trực tiếp từ dữ liệu người dùng.
- Validate URL bằng HTTPS và exact-host allowlist; kiểm tra IDN, userinfo, port và redirect theo policy.
- Hiểu rằng `unfurl_links=false`/`unfurl_media=false` tắt preview, không làm URL trở thành văn bản bất hoạt.
- Trung hòa URL không tin cậy nếu cần hiển thị mà không cho nhấp.
- Tách dữ liệu gốc khỏi display representation và giới hạn độ dài/ký tự điều khiển.
- Kiểm thử mention/link injection trong workspace thử nghiệm và theo dõi metric validation.

Khi dữ liệu người dùng được giữ ở dạng text thuần, còn mention và liên kết chỉ được tạo bởi renderer có policy, nội dung Slack sẽ không vô tình trở thành lệnh ping hoặc đường dẫn ngoài ý muốn. Ranh giới tin cậy rõ ràng giữa template, mention, URL và user content giúp hệ thống thông báo Java/Spring an toàn hơn mà vẫn giữ được ngữ cảnh cần thiết cho người trực.
