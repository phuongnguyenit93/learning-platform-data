# Mention người dùng, nhóm người dùng và channel bằng định danh

## 1. Vì sao nên mention bằng ID?

Trong một thông báo Slack, đôi khi chỉ đăng message vào channel là chưa đủ. Người nhận cần biết ai đang phụ trách, nhóm nào cần tiếp nhận hoặc channel nào chứa cuộc thảo luận liên quan. Mention giúp tạo liên kết trực tiếp tới người dùng, nhóm người dùng hoặc channel trong Slack và có thể kích hoạt thông báo theo thiết lập của người nhận.

Không nên tạo mention bằng cách ghép `@` với tên hiển thị hoặc username. Tên có thể thay đổi, không duy nhất hoặc không còn được Slack sử dụng như định danh. Slack cung cấp cú pháp mention dựa trên ID để tham chiếu đúng đối tượng trong workspace.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể tạo message bằng Slack Web API, Slack SDK, Incoming Webhooks và Block Kit. Lớp nghiệp vụ nên cung cấp khóa người nhận có ý nghĩa, còn thành phần định tuyến tra cứu Slack ID đã được xác minh và tạo cú pháp mention phù hợp. Việc này giúp thông báo tới đúng người, đúng nhóm và đúng channel mà không làm lộ dữ liệu hoặc gây nhiễu.

## 2. Các dạng mention thường dùng

Slack hỗ trợ những dạng tham chiếu chính sau trong nội dung có phân tích `mrkdwn`:

| Đối tượng | Cú pháp | Ý nghĩa |
| --- | --- | --- |
| Người dùng | `<@U012ABCDEF>` | Mention một thành viên Slack theo user ID. |
| Nhóm người dùng (user group) | `<!subteam^S012ABCDEF>` | Mention một user group theo group ID. |
| Channel | `<#C012ABCDEF>` | Tạo liên kết tới channel theo channel ID. |
| Thành viên đang hoạt động | `<!here>` | Broadcast tới những thành viên đang hoạt động trong channel, theo hành vi và chính sách Slack. |
| Thành viên của channel | `<!channel>` | Broadcast tới thành viên của channel. |
| Thành viên workspace | `<!everyone>` | Broadcast cấp workspace trong ngữ cảnh Slack cho phép, thường gắn với channel `#general`. |

Các ID trong bảng chỉ là ví dụ minh họa. Hãy lấy ID từ workspace và installation tương ứng; không tự tạo ID từ tên người dùng hoặc tên channel.

## 3. Mention một người dùng bằng user ID

Để mention một thành viên, dùng cú pháp:

```text
<@USER_ID>
```

Ví dụ:

```text
<@U012ABCDEF> vui lòng kiểm tra tác vụ xuất báo cáo EXP-8241.
```

Slack phân giải ID thành người dùng tương ứng và hiển thị mention trong message. Cách này vẫn tham chiếu đúng người dùng khi họ đổi display name. Một chuỗi như `@minh.nguyen` chỉ là văn bản theo tên; không nên dựa vào nó để xác định người nhận hoặc bảo đảm Slack tạo mention đúng.

Ứng dụng cần có mapping đã xác minh giữa tài khoản nội bộ và Slack user ID. Mapping nên gắn với tenant, Slack installation và workspace:

| Trường nội bộ | Ý nghĩa |
| --- | --- |
| `tenantId` | Tenant sở hữu tài khoản hoặc sự kiện. |
| `installationId` | Slack app installation được sử dụng. |
| `teamId` | Workspace chứa người dùng. |
| `internalUserId` | Định danh người dùng trong ứng dụng. |
| `slackUserId` | User ID được Slack cấp. |
| `status` | Trạng thái liên kết, ví dụ `ACTIVE`, `PENDING` hoặc `REVOKED`. |

Trước khi tạo mention, kiểm tra mapping còn hoạt động và thuộc đúng workspace của token. Nếu user mapping thuộc workspace khác, không được dùng ID đó chỉ vì cùng một người có tài khoản ở nhiều workspace. Nếu mapping thiếu hoặc đã bị thu hồi, router nên trả lỗi định tuyến hoặc chọn fallback đã được cấu hình cho tenant, chẳng hạn channel của nhóm phụ trách.

Mention một người trong channel không giống với gửi DM. Mention chỉ tham chiếu người dùng trong message đang đăng; nếu cần gửi tin nhắn riêng, ứng dụng phải mở hoặc tìm conversation DM phù hợp rồi gửi message tới conversation ID. Không giả định rằng truyền user ID vào trường `channel` của `chat.postMessage` luôn thay thế được quy trình mở DM.

## 4. Mention một nhóm người dùng bằng user group ID

Slack user group đại diện cho một tập hợp thành viên, ví dụ nhóm trực vận hành, nhóm hỗ trợ cấp hai hoặc nhóm xử lý thanh toán. Mention user group giúp thông báo tới nhóm có trách nhiệm mà không phải liệt kê từng người.

Cú pháp mention user group:

```text
<!subteam^USER_GROUP_ID>
```

Ví dụ:

```text
<!subteam^S012ABCDEF> vui lòng tiếp nhận cảnh báo payment-service.
```

ID user group thường có dạng `S...`, nhưng ứng dụng nên xem ID là định danh do Slack cấp và xác minh từ dữ liệu workspace thay vì chỉ kiểm tra tiền tố. Có thể tra cứu user group bằng phương thức Slack Web API phù hợp, chẳng hạn `usergroups.list`, rồi lưu mapping `recipientKey` tới group ID trong phạm vi installation.

Ví dụ mapping:

| `recipientKey` | User group ID đã xác minh | Mục đích |
| --- | --- | --- |
| `platform-oncall` | `S012PLATFORM` | Nhóm trực vận hành nền tảng. |
| `payment-operations` | `S012PAYMENTS` | Nhóm xử lý sự cố thanh toán. |
| `customer-support-l2` | `S012SUPPORTL2` | Nhóm hỗ trợ cấp hai. |

Các ID trên là dữ liệu giả. Trong ứng dụng thật, không dùng handle hoặc tên nhóm làm khóa chính vì chúng có thể đổi. Cần kiểm tra user group vẫn tồn tại, đang được bật và thuộc đúng workspace trước khi sử dụng.

Mention user group có thể thông báo tới các thành viên của nhóm theo hành vi Slack và thiết lập notification của từng người. Không nên mention nhóm cho mọi sự kiện chỉ vì có sẵn group ID. Hãy giới hạn theo loại sự kiện, severity và trách nhiệm của nhóm; nếu chỉ cần thông báo để tham khảo, có thể đăng nội dung mà không mention.

## 5. Tham chiếu channel bằng channel ID

Để tạo liên kết tới một channel trong nội dung message, dùng cú pháp:

```text
<#CHANNEL_ID>
```

Ví dụ:

```text
Vui lòng theo dõi phần trao đổi tại <#C012ABCDEF>.
```

Slack phân giải channel ID thành liên kết channel và hiển thị tên channel tương ứng. Cách này bền vững hơn việc gõ `#platform-operations` như văn bản thông thường, vì tên channel có thể thay đổi.

Điểm cần phân biệt: `<#CHANNEL_ID>` là tham chiếu/link tới channel. Nó không phải broadcast mention và không tự động thông báo cho tất cả thành viên channel. Muốn gửi tới channel, trường `channel` của `chat.postMessage` vẫn phải được đặt thành channel ID đích. Cú pháp `<#...>` trong phần nội dung chỉ giúp người đọc mở channel được nhắc tới.

Trước khi tạo liên kết channel, kiểm tra channel thuộc workspace/installation liên quan và người nhận có quyền truy cập theo chính sách Slack. Không tạo link tới channel của tenant khác hoặc channel nội bộ khi message được gửi vào channel có thành viên bên ngoài.

## 6. Phân biệt channel mention với broadcast mention

Hai cú pháp dễ bị nhầm:

- `<#C012ABCDEF>`: tạo liên kết tới một channel cụ thể.
- `<!channel>`: broadcast tới thành viên của channel hiện tại.

Tương tự, `<@U012ABCDEF>` mention một người dùng cụ thể, còn `<!here>` và `<!everyone>` có phạm vi rộng hơn. Broadcast mention có thể làm gián đoạn nhiều người và thường tạo notification mạnh hơn một liên kết channel thông thường.

Chỉ sử dụng broadcast khi sự kiện cần sự chú ý ngay lập tức và chính sách vận hành cho phép. Ví dụ, một sự cố production nghiêm trọng đang ảnh hưởng tới toàn bộ dịch vụ có thể cần `<!here>` trong channel trực sự cố. Một tác vụ báo cáo hoàn tất bình thường không nên dùng `<!channel>`.

Slack có thể áp dụng giới hạn theo channel, workspace, quyền người gửi hoặc loại cuộc hội thoại. Đừng giả định mọi broadcast mention đều được phép ở mọi nơi. Nếu Slack từ chối hoặc không phân tích mention như mong đợi, hãy kiểm tra response và chính sách workspace thay vì thử nhiều biến thể mention trên production.

## 7. Mention trong `text` và Block Kit

Mention được phân tích trong nội dung Slack hỗ trợ `mrkdwn`. Với `chat.postMessage`, trường `text` thường hỗ trợ cú pháp này. Trong Block Kit, dùng đối tượng văn bản có `type: "mrkdwn"` cho phần cần mention.

Ví dụ message có mention người dùng trong `text`:

```json
{
  "channel": "C012ABCDEF",
  "text": "<@U012ABCDEF> vui lòng kiểm tra cảnh báo của report-service."
}
```

Ví dụ mention trong một section của Block Kit:

```json
{
  "channel": "C012ABCDEF",
  "text": "Nhóm trực vận hành cần kiểm tra cảnh báo payment-service.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "<!subteam^S012ABCDEF> vui lòng tiếp nhận sự cố *payment-service*."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Theo dõi channel liên quan: <#C012FEDCBA>"
        }
      ]
    }
  ]
}
```

`plain_text` hiển thị nội dung nguyên văn và không phân tích cú pháp mention như `mrkdwn`. Nếu cần mention, hãy đặt nó trong trường hỗ trợ `mrkdwn`; nếu chỉ cần hiển thị chuỗi người dùng nhập, ưu tiên `plain_text` để tránh diễn giải nhầm thành mention hoặc liên kết.

Trường `text` cấp message nên có nội dung fallback đủ rõ khi message có blocks. Nếu mention là thông tin quan trọng đối với việc tiếp nhận, fallback nên diễn đạt bằng ngôn ngữ tự nhiên, chẳng hạn “Nhóm trực vận hành cần tiếp nhận sự cố”, thay vì chỉ phụ thuộc vào một cú pháp mention nằm trong block.

## 8. Tạo mention bằng Slack SDK cho Java

Ứng dụng có thể xây dựng cú pháp mention sau khi đã tra cứu và xác minh ID. Ví dụ:

```java
public final class SlackMentions {
    private SlackMentions() {}

    public static String user(String slackUserId) {
        return "<@" + requireId(slackUserId) + ">";
    }

    public static String userGroup(String userGroupId) {
        return "<!subteam^" + requireId(userGroupId) + ">";
    }

    public static String channel(String channelId) {
        return "<#" + requireId(channelId) + ">";
    }

    private static String requireId(String id) {
        if (id == null || id.isBlank() || id.contains("<") || id.contains(">")) {
            throw new IllegalArgumentException("Invalid Slack identifier");
        }
        return id;
    }
}
```

Hàm kiểm tra trên chỉ là lớp bảo vệ cú pháp cơ bản. Nó không chứng minh ID tồn tại hoặc thuộc workspace hiện tại. Việc xác minh phải được thực hiện khi tạo hoặc cập nhật mapping, và router phải kiểm tra mapping thuộc đúng installation trước khi render message.

Ví dụ gửi message bằng Slack SDK:

```java
String mention = SlackMentions.user(recipient.slackUserId());
String safeSummary = escapeSlackMrkdwn(event.summary());
String message = mention + " " + safeSummary;

ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(message)
    );

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

`escapeSlackMrkdwn` là hàm ứng dụng dùng để escape nội dung không đáng tin cậy trước khi ghép vào message có cú pháp Slack. Không escape chuỗi mention do ứng dụng vừa tạo, vì việc escape dấu `<` và `>` sẽ khiến Slack hiển thị cú pháp như văn bản thường thay vì phân tích thành mention.

Với Incoming Webhooks, có thể dùng cùng cú pháp mention trong trường `text` hoặc Block Kit `mrkdwn` của payload. Webhook URL chỉ xác định channel đích; nó không thay thế việc xác minh ID người dùng hoặc nhóm trong nội dung message.

## 9. Xử lý dữ liệu đầu vào để tránh mention ngoài ý muốn

Một rủi ro thường gặp là nội dung do người dùng nhập được ghép trực tiếp vào `mrkdwn`. Người dùng có thể nhập chuỗi trông giống mention, broadcast hoặc liên kết Slack. Nếu ứng dụng đưa nguyên văn nội dung đó vào message, Slack có thể phân tích nó thành cú pháp đặc biệt và tạo notification hoặc liên kết không mong muốn.

Hãy tách rõ hai loại nội dung:

- **Cú pháp do ứng dụng tạo:** mention, liên kết và định dạng được tạo từ ID đã xác minh theo quy tắc của hệ thống.
- **Văn bản không đáng tin cậy:** tên, ghi chú, tiêu đề hoặc nội dung do người dùng nhập; phải được escape hoặc hiển thị bằng `plain_text`.

Ví dụ hàm escape cơ bản cho nội dung được chèn vào `mrkdwn`:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }
    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Hãy escape từng phần văn bản đầu vào trước khi ghép với cú pháp mention được tạo từ dữ liệu tin cậy. Không escape toàn bộ message sau khi đã chèn mention vì thao tác đó sẽ biến mention thành chuỗi hiển thị thông thường. Nếu dữ liệu không cần định dạng, dùng `plain_text` để tránh phải xây dựng `mrkdwn` từ nội dung tùy ý.

## 10. Quy tắc chọn người nhận và tránh spam

Mention làm tăng khả năng người có trách nhiệm chú ý tới thông báo, nhưng dùng quá nhiều sẽ khiến người nhận bỏ qua cảnh báo. Nên xác định chính sách mention theo loại sự kiện và mức độ nghiêm trọng:

| Loại sự kiện | Người nhận phù hợp | Chính sách mention gợi ý |
| --- | --- | --- |
| Sự cố production nghiêm trọng | Nhóm on-call hoặc người trực hiện tại | Mention nhóm hoặc cá nhân chịu trách nhiệm; chỉ dùng broadcast nếu cần huy động cả channel. |
| Tác vụ nền thất bại cần xử lý | Chủ tác vụ hoặc nhóm vận hành tác vụ | Mention người yêu cầu hoặc nhóm phụ trách theo mapping. |
| Tác vụ hoàn tất bình thường | Channel theo dõi kết quả | Thường không cần mention. |
| Cập nhật nghiệp vụ cần phê duyệt | Người phê duyệt hoặc nhóm có thẩm quyền | Mention đúng người/nhóm có trách nhiệm và kèm liên kết hồ sơ. |
| Thông tin tham khảo | Channel phù hợp | Không mention nếu không có hành động cần thực hiện. |

Không dùng `<!channel>` hoặc `<!everyone>` như cách thay thế cho định tuyến người nhận. Nếu chỉ một nhóm cần hành động, mention đúng user group hoặc người phụ trách. Nếu chỉ cần dẫn người đọc sang channel khác, dùng channel link `<#...>` thay vì broadcast.

Với cảnh báo lặp lại, nên gộp message theo sự cố, cập nhật thread hoặc giới hạn tần suất. Không mention cùng một nhóm cho mỗi lần retry hoặc mỗi lần health check thất bại nếu chưa có thay đổi trạng thái đáng kể.

## 11. Kiểm thử mention và định tuyến

Kiểm thử cần xác minh cú pháp lẫn ngữ cảnh định tuyến:

- **User mention:** ID người dùng đã xác minh tạo đúng chuỗi `<@...>` và thuộc workspace của installation.
- **User group mention:** group ID tồn tại, đang hoạt động và được ánh xạ tới đúng tenant/workspace.
- **Channel link:** channel ID được tham chiếu thuộc workspace hợp lệ; link không bị hiểu nhầm thành broadcast mention.
- **Broadcast policy:** `<!here>`, `<!channel>` và `<!everyone>` chỉ xuất hiện khi loại sự kiện và chính sách cho phép.
- **Plain text:** dữ liệu người dùng hiển thị nguyên văn, không vô tình tạo mention.
- **Mrkdwn escaping:** chuỗi đầu vào chứa `<`, `>` hoặc `&` không tạo mention hoặc liên kết ngoài ý muốn.
- **Tenant isolation:** mapping của tenant A không thể tạo mention người dùng hoặc nhóm thuộc tenant B.
- **Delivery:** message được gửi tới channel đích đúng; response Slack được kiểm tra và lưu trạng thái.

Unit test có thể kiểm tra helper tạo cú pháp mention mà không gọi Slack thật. Integration test nên dùng workspace/channel thử nghiệm với user group và tài khoản thử nghiệm riêng. Không gửi broadcast mention trong channel production để kiểm thử cú pháp.

## 12. Chẩn đoán lỗi mention

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `<@...>` hiển thị như văn bản | Nội dung đang ở `plain_text`, bị escape hoặc ID không được phân tích trong ngữ cảnh đó. | Dùng trường hỗ trợ `mrkdwn`, kiểm tra cú pháp và ID. |
| Mention không trỏ tới đúng người | Mapping sai workspace hoặc dùng tên thay cho ID. | Tra cứu lại user ID trong installation đúng và cập nhật mapping. |
| User group mention không được phân giải | Group ID sai, group không tồn tại/đã bị vô hiệu hóa hoặc workspace không khớp. | Tra cứu lại user group bằng Slack API và xác minh trạng thái. |
| Channel link không mở được | Channel ID sai, channel đã bị xóa hoặc người xem không có quyền truy cập. | Kiểm tra channel mapping và quyền thành viên. |
| Message tạo notification quá rộng | Dùng broadcast mention thay vì mention người/nhóm cụ thể. | Thay bằng user/group mention hoặc channel link phù hợp. |
| Nội dung người dùng tạo mention ngoài ý muốn | Ghép dữ liệu chưa escape vào `mrkdwn`. | Escape văn bản đầu vào hoặc dùng `plain_text`. |

Khi Slack API trả lỗi, kiểm tra response `ok` và `error` cùng ngữ cảnh channel, token và payload. Không retry liên tục với cùng một ID sai hoặc payload sai; cần sửa mapping hoặc renderer trước.

## 13. Checklist trước khi bật mention trong production

- [ ] User ID, user group ID và channel ID được lấy từ Slack và lưu theo đúng installation/workspace.
- [ ] Mapping nội bộ gắn với `tenantId`, `installationId` và trạng thái còn hiệu lực.
- [ ] Router kiểm tra quyền và workspace trước khi tạo mention.
- [ ] Mention dùng cú pháp ID trong `mrkdwn`; không tạo từ display name hoặc username tùy ý.
- [ ] Channel link `<#...>` được phân biệt với broadcast `<!channel>`.
- [ ] Broadcast mention chỉ được dùng cho tình huống thực sự cần và đã được chính sách cho phép.
- [ ] Dữ liệu người dùng nhập được escape hoặc hiển thị bằng `plain_text`.
- [ ] Fallback `text` của message có blocks diễn đạt rõ người/nhóm cần tiếp nhận.
- [ ] Unit test bao phủ user, user group, channel, escaping và tenant isolation.
- [ ] Integration test dùng workspace/channel thử nghiệm, không phát broadcast trong production.

## 14. Nguyên tắc cần ghi nhớ

Hãy dùng `<@USER_ID>` để mention người dùng, `<!subteam^USER_GROUP_ID>` để mention nhóm người dùng và `<#CHANNEL_ID>` để tạo liên kết tới channel. Các cú pháp này cần được đặt trong nội dung hỗ trợ `mrkdwn`. Channel link không phải broadcast mention; `<!here>`, `<!channel>` và `<!everyone>` có phạm vi thông báo rộng và cần được kiểm soát chặt.

Trong Java/Spring, hãy tra cứu và xác minh ID theo tenant, installation và workspace trước khi render. Tách cú pháp do ứng dụng tạo khỏi văn bản không đáng tin cậy, escape dữ liệu đầu vào hoặc dùng `plain_text`, rồi gửi qua adapter. Chỉ mention người hoặc nhóm có trách nhiệm thực hiện hành động; với thông báo tham khảo, chỉ cần đăng vào channel phù hợp. Cách làm này giúp người nhận chú ý đúng thông tin và hạn chế cảnh báo không cần thiết.
