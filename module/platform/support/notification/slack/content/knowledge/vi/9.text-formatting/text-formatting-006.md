# Kiểm soát @here, @channel, @everyone và tránh thông báo hàng loạt ngoài ý muốn

Các mention diện rộng trong Slack có thể làm nhiều người nhận được thông báo cùng lúc. Khi ứng dụng Java/Spring gửi message qua Web API hoặc Incoming Webhook, một chuỗi mention được tạo không đúng lúc có thể đánh thức cả channel hoặc workspace, gây gián đoạn và làm người nhận bỏ qua cảnh báo quan trọng. Vì vậy, backend cần kiểm soát rõ khi nào được phép dùng @here, @channel hoặc @everyone, ai được quyền kích hoạt và dữ liệu nào được phép tạo mention.

Trong module SUPPORT_NOTIFICATION_SLACK, nội dung message có thể được tạo từ sự kiện hệ thống, ticket, log hoặc dữ liệu người dùng. Không nên ghép trực tiếp những dữ liệu này vào chuỗi mrkdwn mà không xử lý. Bài này giải thích phạm vi từng mention, cú pháp Slack dùng trong API, cách bảo vệ nội dung động, thiết kế allow-list và kiểm thử để tránh gửi thông báo hàng loạt ngoài ý muốn.

## 1. Phân biệt phạm vi của ba mention

Ba mention có phạm vi người nhận khác nhau:

| Mention | Phạm vi thông báo | Khi nào có thể dùng |
|---|---|---|
| @here | Thành viên đang hoạt động trong channel | Cần chú ý ngay từ những người đang hoạt động trong channel |
| @channel | Tất cả thành viên của channel | Sự cố ảnh hưởng đến toàn channel và mọi thành viên cần biết |
| @everyone | Thành viên trong channel #general | Thông báo thực sự áp dụng ở cấp workspace và mọi thành viên cần nhận |

@here và @channel tác động tới channel nơi message được đăng. @everyone có phạm vi đặc biệt dành cho channel #general; không dùng nó như một cách thay thế @channel ở các channel khác.

Mention là yêu cầu thông báo, không phải bằng chứng rằng tất cả người nhận đã đọc message. Người dùng có thể có trạng thái Do Not Disturb, thiết lập notification riêng hoặc không nhận được thông báo đẩy do thiết bị và chính sách của họ. Không dùng mention để thay thế việc theo dõi xác nhận hoặc quy trình escalation của sự cố.

Một cảnh báo chỉ liên quan tới nhóm trực không nhất thiết cần đánh thức toàn channel. Hãy chọn đúng người nhận hoặc nhóm được phân công nếu workspace có cơ chế mention nhóm phù hợp. Nếu không, gửi vào channel vận hành và để người phụ trách theo dõi theo lịch trực.

## 2. Cú pháp mention trong message gửi qua API

Trong nội dung message do ứng dụng gửi qua Slack API, special mention được biểu diễn bằng cú pháp đặc biệt:

| Mention hiển thị trong Slack | Cú pháp gửi trong message |
|---|---|
| @here | <!here> |
| @channel | <!channel> |
| @everyone | <!everyone> |

Ví dụ gửi cảnh báo có chủ đích tới người đang hoạt động trong channel:

~~~java
String text = "<!here> [HIGH] payment-service không kết nối được database. "
        + "Mã sự cố: INC-4821.";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

if (!response.isOk()) {
    throw new SlackMessageException(response.getError());
}
~~~

Slack diễn giải các token mention đặc biệt khi xử lý message. Vì vậy, chuỗi <!here> trong nội dung được gửi có thể tạo mention thật và kích hoạt thông báo tới những thành viên phù hợp. Đây là hành vi có tác động tới người dùng, không nên thêm vào message chỉ để làm tiêu đề nổi bật.

Trong văn bản thông thường, ký tự @here hoặc @channel được dùng để mô tả mention không đồng nghĩa với việc ứng dụng đã tạo special mention. Tuy nhiên, khi xây dựng formatter, đừng dựa vào cách hiển thị của chuỗi để bảo đảm an toàn. Hãy chủ động kiểm soát token special mention và escape dữ liệu động có thể chứa cú pháp này.

Với Block Kit, trường text có kiểu mrkdwn có thể diễn giải special mention. Trường plain_text dùng để hiển thị văn bản thuần, phù hợp với dữ liệu người dùng hoặc giá trị không cần định dạng Slack. Chọn đúng loại text object cho từng phần của message.

## 3. Thiết kế chính sách trước khi gửi mention diện rộng

Một sender không nên tự quyết định gửi @channel chỉ vì message có mức độ nghiêm trọng cao. Hãy tạo chính sách tập trung để xác định mention nào được phép theo loại sự kiện, channel, môi trường và quyền của người kích hoạt.

Một chính sách cơ bản có thể gồm:

- Mặc định không thêm mention diện rộng.
- Chỉ cho phép @here với một số loại cảnh báo cần người đang hoạt động chú ý ngay.
- Chỉ cho phép @channel khi sự cố ảnh hưởng tới mọi thành viên của channel và có điều kiện phê duyệt rõ ràng.
- Chỉ cho phép @everyone cho thông báo cấp workspace trong #general, theo chính sách quản trị.
- Không cho phép dữ liệu bên ngoài, ticket title, log message hoặc tên người dùng tự chọn mention.
- Gộp cảnh báo lặp và giới hạn tần suất để một sự cố không tạo ra nhiều lần đánh thức cùng một nhóm.

Ví dụ, có thể định nghĩa policy theo loại thông báo:

| Loại sự kiện | Mention mặc định | Lý do |
|---|---|---|
| Deploy thành công | Không mention | Thông tin để theo dõi, không cần đánh thức người nhận |
| Ticket mới | Không mention hoặc mention người phụ trách | Chỉ người xử lý cần hành động |
| Cảnh báo lỗi có thể tự phục hồi | Không mention | Ghi nhận để theo dõi, tránh gây nhiễu |
| Sự cố mức nghiêm trọng cao cần phản ứng ngay | Có thể dùng @here nếu channel và lịch trực phù hợp | Cần người đang hoạt động tiếp nhận |
| Sự cố ảnh hưởng mọi thành viên channel | Chỉ dùng @channel khi được policy cho phép | Mọi thành viên trong channel cần biết |
| Thông báo toàn workspace | Chỉ dùng @everyone trong #general khi được phê duyệt | Phạm vi tác động thực sự là toàn workspace |

Mức độ severity là một tín hiệu để xét policy, không phải quyền tự động gửi mention. Một sự cố có thể có severity cao nhưng chỉ ảnh hưởng một dịch vụ và một nhóm nhỏ. Khi đó, mention cả channel có thể làm tăng nhiễu mà không giúp xử lý nhanh hơn.

## 4. Không đưa dữ liệu động trực tiếp vào mrkdwn

Một rủi ro phổ biến là ghép dữ liệu không đáng tin vào message có bật mrkdwn. Ví dụ, tên ticket, nội dung log hoặc trường mô tả có thể chứa chuỗi <!channel>. Nếu backend chèn nguyên văn chuỗi đó vào message, Slack có thể diễn giải thành special mention.

Ví dụ không an toàn:

~~~java
String text = "Ticket mới: " + ticket.getTitle();
methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));
~~~

Nếu title đến từ người dùng và chứa cú pháp special mention, ứng dụng có thể vô tình tạo thông báo hàng loạt. Ngoài ra, dữ liệu có ký tự <, > hoặc & có thể làm sai cách Slack diễn giải markup.

Có hai cách an toàn hơn:

1. Dùng Block Kit plain_text cho trường hiển thị dữ liệu động khi không cần mrkdwn.
2. Nếu phải đưa dữ liệu vào mrkdwn, escape các ký tự đặc biệt của Slack trước khi ghép vào template.

Hàm escape cơ bản:

~~~java
public final class SlackMrkdwnEscaper {
    private SlackMrkdwnEscaper() {
    }

    public static String escape(String value) {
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

Thứ tự thay thế quan trọng: escape dấu & trước, sau đó mới escape < và >. Nếu thay dấu & sau cùng, các chuỗi &lt; vừa tạo có thể bị biến thành &amp;lt;.

Ví dụ sử dụng:

~~~java
String safeTitle = SlackMrkdwnEscaper.escape(ticket.getTitle());

String text = "*Ticket mới*\n"
        + "Tiêu đề: " + safeTitle;

methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));
~~~

Hàm trên là lớp bảo vệ cho dữ liệu động khi đưa vào mrkdwn; nó không phải bộ lọc toàn diện cho mọi loại dữ liệu hoặc mọi ngữ cảnh Block Kit. Với nội dung không cần định dạng, ưu tiên plain_text thay vì cố escape rồi nhúng vào mrkdwn.

Không escape toàn bộ template có chủ đích chứa mention. Hãy tách phần token được policy cho phép khỏi phần văn bản động đã escape. Ví dụ, ứng dụng có thể tạo message bằng cách nối một mention constant được allow-list với một phần mô tả sự cố đã được escape. Không cho dữ liệu người dùng quyết định giá trị mention constant.

## 5. Dùng Block Kit plain_text cho nội dung không tin cậy

Nếu message có nhiều trường động, Block Kit giúp phân tách rõ phần văn bản thuần và phần có định dạng.

Ví dụ:

~~~json
{
  "text": "Ticket mới được tạo: TCK-2841",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Ticket mới"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Mã ticket: TCK-2841"
        },
        {
          "type": "plain_text",
          "text": "Tiêu đề: <!channel> kiểm tra thanh toán"
        }
      ]
    }
  ]
}
~~~

Các trường plain_text hiển thị nội dung như văn bản, không diễn giải cú pháp mrkdwn trong giá trị. Ở cấp message, trường text dự phòng cũng cần được kiểm soát riêng; đừng đưa nguyên dữ liệu không tin cậy vào fallback text nếu nó có thể được phân tích như mrkdwn.

Nếu cần nhấn mạnh một phần message bằng mrkdwn, chỉ đưa các đoạn văn bản do ứng dụng kiểm soát vào template. Mọi giá trị động như tên khách hàng, tiêu đề ticket, mô tả lỗi và nội dung comment phải được escape trước khi đưa vào mrkdwn.

## 6. Xây dựng allow-list mention trong Java

Một cách triển khai rõ ràng là biểu diễn loại mention bằng enum và chỉ ánh xạ các giá trị được phép sang special token. Không nhận trực tiếp chuỗi <!channel> từ request.

~~~java
public enum SlackBroadcastMention {
    NONE,
    HERE,
    CHANNEL,
    EVERYONE
}
~~~

Formatter có thể chọn token từ enum:

~~~java
public final class SlackMentionFormatter {
    private SlackMentionFormatter() {
    }

    public static String tokenFor(SlackBroadcastMention mention) {
        return switch (mention) {
            case NONE -> "";
            case HERE -> "<!here>";
            case CHANNEL -> "<!channel>";
            case EVERYONE -> "<!everyone>";
        };
    }
}
~~~

Đây mới là ánh xạ cú pháp. Trước khi dùng, service cần kiểm tra policy và ngữ cảnh channel. Ví dụ, không cho phép EVERYONE nếu channel đích không phải #general; cũng không cho phép CHANNEL nếu loại sự kiện không nằm trong danh sách được phê duyệt.

Có thể đóng gói policy thành một service:

~~~java
public class SlackMentionPolicy {
    private final SlackDestinationRegistry destinations;

    public SlackMentionPolicy(SlackDestinationRegistry destinations) {
        this.destinations = destinations;
    }

    public SlackBroadcastMention resolve(
            NotificationType type,
            String destinationKey,
            String channelId,
            boolean approvalRecorded) {

        if (!approvalRecorded || !destinations.matches(destinationKey, channelId)) {
            return SlackBroadcastMention.NONE;
        }

        if (type == NotificationType.CRITICAL_INCIDENT
                && "OPS".equals(destinationKey)) {
            return SlackBroadcastMention.HERE;
        }

        if (type == NotificationType.WORKSPACE_ANNOUNCEMENT
                && "GENERAL".equals(destinationKey)) {
            return destinations.isConfiguredGeneralChannel(channelId)
                    ? SlackBroadcastMention.EVERYONE
                    : SlackBroadcastMention.NONE;
        }

        return SlackBroadcastMention.NONE;
    }
}
~~~

NotificationType và SlackDestinationRegistry là kiểu nội bộ minh họa. Registry cần xác nhận channel ID đúng với destination key đã cấu hình. Giá trị approvalRecorded phải đến từ quy trình phê duyệt phía server đã xác thực, không được lấy trực tiếp từ một boolean trong request của người dùng. Registry cũng cần xác nhận channel #general bằng channel ID đã lưu. Không dựa vào tên channel do người gửi tùy ý nhập. Tên OPS và GENERAL là khóa cấu hình của ứng dụng, không phải ID Slack.

Khi policy trả về NONE, formatter không thêm mention. Khi policy trả về HERE hoặc CHANNEL, sender phải ghi nhận lý do, loại sự kiện và người hoặc quy trình đã phê duyệt. Nếu chọn EVERYONE, cần có kiểm tra riêng cho destination #general và quyền quản trị tương ứng.

## 7. Kiểm tra quyền và chính sách workspace

Khả năng sử dụng @here, @channel và @everyone có thể chịu ảnh hưởng bởi cấu hình workspace hoặc Enterprise Grid. Quản trị viên có thể giới hạn thành viên nào được sử dụng mention diện rộng. App cũng cần có quyền gửi message tới channel đích và bot phải có quyền truy cập channel theo chính sách Slack.

Do đó, một request có cú pháp mention hợp lệ vẫn có thể không tạo ra kết quả như mong đợi nếu app không được phép gửi message hoặc workspace áp dụng giới hạn. Không xem việc bot có scope chat:write là bằng chứng mọi mention diện rộng đều được phép trong mọi channel.

Trước khi bật chức năng, kiểm tra:

- App đã được cài vào đúng workspace và có scope gửi message phù hợp.
- Bot đã được mời vào channel đích nếu channel yêu cầu membership.
- Workspace cho phép app hoặc người gửi sử dụng mention tương ứng.
- Quy trình nội bộ xác định ai có thể phê duyệt mention diện rộng.
- Channel #general được xác định bằng channel ID đã cấu hình khi dùng @everyone.
- Có cơ chế fallback an toàn nếu Slack từ chối message hoặc policy không cho phép mention.

Không nên tự động thử gửi lại message bằng mention rộng hơn khi Slack từ chối mention ban đầu. Fallback cần giảm phạm vi thông báo, ví dụ gửi message không mention và báo người vận hành kiểm tra.

## 8. Giảm nhiễu và tránh lặp mention

Ngay cả khi mention được sử dụng đúng quyền, tần suất quá cao vẫn khiến channel mất giá trị. Hãy xem mention là một hành động escalation có chi phí đối với người nhận.

Các biện pháp vận hành:

- **Deduplicate:** cùng một incident hoặc event chỉ tạo một mention trong một khoảng thời gian đã định.
- **Cooldown:** sau khi đã gửi @here cho một sự cố, các cập nhật tiếp theo được đăng trong thread mà không nhắc lại toàn channel.
- **Escalation:** tăng phạm vi từ người phụ trách sang @here hoặc @channel chỉ khi điều kiện phản ứng không đạt và có policy rõ ràng.
- **Aggregation:** gộp nhiều lỗi cùng nguyên nhân vào một message tóm tắt.
- **Quiet hours:** tuân thủ lịch trực và chính sách thông báo của tổ chức; không dùng @channel để vượt qua lịch trực.
- **Clear ownership:** message nêu người hoặc nhóm chịu trách nhiệm và hành động tiếp theo để người được nhắc biết cần làm gì.

Ví dụ, khi một incident được tạo, hệ thống có thể gửi một message gốc có @here nếu policy cho phép. Các cập nhật trạng thái sau đó được gửi vào thread gốc mà không lặp mention. Chỉ khi mức độ sự cố thay đổi và người phụ trách cần escalation mới xét lại policy.

Đừng dùng @everyone cho thông báo marketing, cập nhật deploy thông thường hoặc các báo cáo định kỳ. Những nội dung này nên được gửi như message bình thường hoặc tới channel phù hợp.

## 9. Kiểm thử để phát hiện mention ngoài ý muốn

Kiểm thử nên tập trung vào formatter, policy và kết quả thực tế trong workspace thử nghiệm.

Các trường hợp cần có:

1. Message thông thường không chứa special mention token khi policy trả về NONE.
2. Chỉ loại sự kiện được allow-list mới tạo <!here> hoặc <!channel>.
3. <!everyone> bị từ chối nếu đích nhận không phải channel #general đã cấu hình.
4. Tiêu đề ticket chứa chuỗi <!channel> được hiển thị như văn bản thuần hoặc đã escape, không tạo mention.
5. Nội dung log chứa <!here>, <!everyone>, dấu <, > và & không thể thay đổi mention do ứng dụng chèn.
6. Giá trị mention từ request không được dùng trực tiếp nếu không khớp enum allow-list.
7. Policy từ chối mention khi thiếu phê duyệt hoặc channel không đúng.
8. Cùng một incident không tạo nhiều mention do retry hoặc event lặp.
9. Khi Slack từ chối message, fallback không tự nâng phạm vi mention.
10. Log không chứa token, webhook URL hoặc dữ liệu nhạy cảm của message.

Ví dụ unit test cho escape:

~~~java
@Test
void escapesSlackMrkdwnControlCharacters() {
    String input = "<!channel> & <ticket>";
    String escaped = SlackMrkdwnEscaper.escape(input);

    assertEquals("&lt;!channel&gt; &amp; &lt;ticket&gt;", escaped);
}
~~~

Ví dụ unit test cho policy nên xác nhận sự kiện deploy thông thường luôn nhận NONE, incident nghiêm trọng chỉ nhận HERE khi có phê duyệt và thông báo workspace chỉ nhận EVERYONE khi đích đã xác thực là GENERAL. Ngoài unit test, dùng workspace thử nghiệm có một channel test và thành viên đồng ý tham gia để xác nhận hành vi hiển thị và thông báo. Không thử nghiệm bằng cách mention toàn bộ workspace production.

## 10. Quan sát và audit mention

Với mỗi message có mention diện rộng, nên lưu metadata phục vụ audit:

| Trường | Mục đích |
|---|---|
| event_id | Định danh sự kiện nghiệp vụ |
| workspace_id | Workspace nhận thông báo |
| channel_id | Channel thực tế nhận message |
| mention_type | NONE, HERE, CHANNEL hoặc EVERYONE |
| policy_rule | Quy tắc đã cho phép mention |
| approval_reference | Tham chiếu phê duyệt nếu cần |
| message_ts | Timestamp Slack trả về sau khi gửi thành công |
| created_at | Thời điểm ứng dụng gửi request |

Không cần lưu token hoặc toàn bộ nội dung nhạy cảm để audit mention. Có thể lưu message ID, mã sự kiện, loại mention và rule đã áp dụng. Hạn chế quyền truy cập audit record theo chính sách vận hành.

Theo dõi số lượng mention theo workspace, channel, loại sự kiện và rule. Cảnh báo nếu số lần @channel hoặc @everyone tăng bất thường, nếu một incident tạo nhiều mention hoặc nếu message diện rộng bị gửi từ loại sự kiện không được phép.

Khi điều tra sự cố gửi nhầm, cần xác định event nào tạo message, policy nào đã chọn mention, nguồn dữ liệu nào chứa cú pháp đặc biệt và lần triển khai nào thay đổi formatter. Ghi nhận nguyên nhân và bổ sung test hồi quy trước khi bật lại rule.

## 11. Checklist trước khi bật mention diện rộng

- [ ] Đã phân biệt đúng phạm vi @here, @channel và @everyone.
- [ ] Chỉ dùng cú pháp special mention khi policy cho phép.
- [ ] Mặc định message không có mention diện rộng.
- [ ] Mention được chọn từ enum/allow-list, không lấy trực tiếp từ request hoặc nội dung người dùng.
- [ ] Dữ liệu động được đưa vào plain_text hoặc escape trước khi ghép vào mrkdwn.
- [ ] Fallback text của Block Kit cũng được kiểm soát.
- [ ] @everyone chỉ được phép với channel #general đã cấu hình và được phê duyệt.
- [ ] Đã kiểm tra workspace policy và quyền gửi của app.
- [ ] Có deduplication, cooldown, aggregation và quy tắc escalation.
- [ ] Có audit metadata cho từng mention diện rộng.
- [ ] Đã kiểm thử input chứa special token, ký tự markup, event lặp và policy từ chối.
- [ ] Đã xác nhận hành vi trong workspace thử nghiệm trước khi bật ở production.

Mention diện rộng nên là một quyết định có kiểm soát trong luồng gửi thông báo. Khi mặc định không mention, dùng allow-list, escape dữ liệu động, kiểm tra channel và phê duyệt, ứng dụng Java/Spring có thể cảnh báo đúng người cần chú ý mà không vô tình đánh thức cả channel hoặc workspace.
