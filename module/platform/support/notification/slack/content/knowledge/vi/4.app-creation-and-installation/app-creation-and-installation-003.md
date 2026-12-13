# Thiết lập bot identity và thông tin hiển thị

## 1. Bot identity là gì?

Khi một ứng dụng Java/Spring gửi thông báo vào Slack, người đọc cần nhận ra message đến từ hệ thống tự động nào và chịu trách nhiệm cho loại thông báo đó. **Bot identity** là danh tính của bot user do Slack app cung cấp khi ứng dụng thực hiện các thao tác thay mặt bot trong workspace.

Bot identity thường được thể hiện qua tên bot, ảnh đại diện và thông tin của Slack app. Ví dụ, một hệ thống có thể hiển thị người gửi là `Support Notifier` với biểu tượng riêng. Người đọc có thể phân biệt message tự động này với message do một thành viên trong nhóm viết.

Bot user là một thực thể riêng trong Slack. Nó không phải tài khoản của lập trình viên tạo app, cũng không phải tài khoản của người đang trực vận hành. Vì vậy, message tự động nên thể hiện rõ đây là thông báo do hệ thống gửi. Không đặt tên bot giống một nhân viên cụ thể hoặc khiến người nhận hiểu nhầm rằng con người đã trực tiếp xác nhận nội dung.

Trong module `SUPPORT_NOTIFICATION_SLACK`, bot identity là một phần của trải nghiệm thông báo. Nó giúp người nhận nhận diện nguồn gửi, hiểu loại message và biết nơi tìm thông tin về ứng dụng khi cần hỗ trợ.

## 2. Phân biệt tên Slack app và tên bot user

Slack app và bot user có liên quan nhưng có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Slack app name | Tên ứng dụng được quản lý và cài đặt trong workspace; xuất hiện trong thông tin ứng dụng | `Support Notifications` |
| Bot display name | Tên bot user được hiển thị như người gửi message | `Support Notifier` |
| App description | Mô tả mục đích của ứng dụng để quản trị viên và người dùng hiểu app làm gì | `Gửi cảnh báo vận hành từ hệ thống hỗ trợ` |
| App icon / avatar | Hình ảnh nhận diện ứng dụng hoặc bot trong giao diện Slack | Biểu tượng chuông hoặc logo của nhóm vận hành |
| Bot user ID | Định danh bot user trong workspace | `U012ABCDEF` (giá trị minh họa) |
| Bot ID | Định danh bot tương ứng trong các phản hồi Slack khi có | `B012ABCDEF` (giá trị minh họa) |

Tên ứng dụng và tên bot có thể giống nhau, nhưng không bắt buộc. Tách biệt hai tên giúp người quản trị hiểu ứng dụng nào được cài đặt, còn người đọc message nhận ra bot nào đang gửi thông báo.

Tên hiển thị có thể thay đổi theo cấu hình. ID do Slack cấp mới là định danh kỹ thuật cần dùng khi ứng dụng cần đối chiếu bot hoặc người dùng. Không lưu tên hiển thị làm khóa định danh vì tên có thể được đổi, có thể trùng và có thể khác giữa các workspace.

## 3. Chọn tên bot dễ nhận diện

Tên bot nên mô tả rõ vai trò và phạm vi của nó. Một tên tốt giúp người nhận trả lời nhanh ba câu hỏi: hệ thống nào đang gửi, thông báo thuộc nhóm nào và có thể tin cậy nguồn gửi đến mức nào.

Một số quy tắc đặt tên:

- **Mô tả đúng chức năng:** dùng tên như `Support Notifier`, `Deployment Bot` hoặc `Billing Alerts` thay vì tên chung chung như `Bot`.
- **Nhất quán với tên ứng dụng:** tên bot có thể ngắn hơn app name, nhưng người dùng cần liên hệ được hai tên với nhau.
- **Phân biệt môi trường:** nếu có bot staging và production, thể hiện môi trường rõ ràng trong tên hoặc cấu hình, ví dụ `Support Notifier (Staging)` và `Support Notifier (Production)`.
- **Tránh giả danh con người:** không dùng tên cá nhân hoặc chức danh khiến message tự động trông như lời nhắn do nhân viên gửi.
- **Dễ đọc trong channel:** tên ngắn, rõ nghĩa và không chứa mã nội bộ khó hiểu.
- **Ổn định:** không đổi tên liên tục theo phiên bản triển khai hoặc theo từng sự kiện.

Ví dụ, nếu cùng một Slack app phục vụ thông báo từ nhiều dịch vụ, có thể dùng tên bot chung `Platform Alerts` và thể hiện dịch vụ trong tiêu đề message. Nếu các môi trường cần được tách biệt về quyền, token hoặc channel, tạo app riêng cho staging và production thường giúp giảm nhầm lẫn và giới hạn phạm vi sự cố.

## 4. Cấu hình thông tin hiển thị trong Slack app

Khi tạo hoặc chỉnh sửa Slack app, hãy kiểm tra các thông tin cơ bản trong phần cấu hình ứng dụng:

1. **App name:** đặt tên nhận diện ứng dụng trong workspace.
2. **Description:** giải thích ngắn gọn mục đích của app, nhóm nào sở hữu và loại thông báo app gửi.
3. **App icon:** chọn hình ảnh dễ nhận diện ở kích thước nhỏ, có độ tương phản tốt và phù hợp với quy chuẩn thương hiệu.
4. **Bot user display name:** cấu hình tên bot hiển thị như người gửi message.
5. **App Home / bot presence:** kiểm tra các tùy chọn hiển thị hoặc tương tác với bot nếu ứng dụng có dùng chúng. Chỉ bật tính năng mà sản phẩm thực sự cần.

Tên mục trên giao diện Slack có thể thay đổi theo phiên bản. Hãy kiểm tra phần thông tin ứng dụng và cấu hình bot user trong Slack API dashboard của app. Thông tin hiển thị không thay thế việc cấp quyền hoặc cài đặt app vào workspace.

### Ví dụ cấu hình bằng App Manifest

Slack App Manifest cho phép khai báo một số thông tin hiển thị và bot user bằng YAML. Ví dụ rút gọn sau minh họa tên app, tên bot và bot scope dùng để gửi message:

```yaml
display_information:
  name: Support Notifications
  description: Gui thong bao van hanh tu ung dung ho tro

features:
  bot_user:
    display_name: Support Notifier

oauth_config:
  scopes:
    bot:
      - chat:write
```

Đây là đoạn manifest minh họa các trường liên quan, không phải cấu hình đầy đủ cho mọi ứng dụng. Một app thực tế có thể cần thêm redirect URL, event subscription, interactivity hoặc các scope khác tùy chức năng. Chỉ khai báo những quyền cần thiết cho use case.

`display_information.name` đặt tên Slack app; `features.bot_user.display_name` đặt tên bot user. Scope `chat:write` cho phép bot gửi message theo quyền được cấp. Scope này không tự động cho bot quyền đọc mọi channel hoặc tham gia mọi conversation. Bot vẫn phải có quyền truy cập conversation đích theo yêu cầu của Slack và chính sách workspace.

## 5. Ảnh đại diện và tính nhất quán của giao diện

Ảnh đại diện giúp người đọc nhận ra message tự động trong một channel có nhiều người gửi. Nên chọn biểu tượng:

- Nhìn rõ ở kích thước nhỏ và không phụ thuộc vào chữ li ti.
- Có độ tương phản tốt ở giao diện sáng và tối.
- Không dùng logo của đối tác hoặc thương hiệu khác nếu chưa được phép.
- Phù hợp với mục đích app, chẳng hạn chuông cảnh báo cho hệ thống thông báo.
- Giữ nhất quán giữa tên app, tên bot, mô tả và nội dung message.

Không nên dùng màu sắc hoặc biểu tượng để ngụ ý mức độ nghiêm trọng nếu tổ chức chưa có quy ước chung. Mức độ cảnh báo nên được thể hiện bằng nhãn rõ ràng trong nội dung, ví dụ `SEV-1`, `SEV-2` hoặc `INFO`, để không phụ thuộc hoàn toàn vào cách giao diện hiển thị màu.

App icon và bot identity là thông tin nhận diện, không phải bằng chứng xác thực độc lập. Người nhận vẫn cần dựa vào workspace, nguồn cài đặt, quyền ứng dụng và quy trình vận hành để xác định message có hợp lệ hay không.

## 6. Cài đặt app và xác minh danh tính bot

Sau khi cấu hình thông tin hiển thị, app cần được cài đặt vào workspace đích bằng quy trình OAuth hoặc quy trình cài đặt được Slack cung cấp. Khi cài đặt, Slack cấp token tương ứng với quyền đã chấp thuận. Ứng dụng Java/Spring sử dụng bot token để gọi Slack Web API.

Quy trình khái quát:

1. Tạo Slack app trong workspace hoặc tổ chức quản lý app.
2. Đặt app name, description, icon và bot display name.
3. Khai báo bot scope cần thiết, ví dụ `chat:write` nếu app cần gửi message.
4. Cài đặt hoặc cài đặt lại app vào workspace và chấp thuận các quyền được yêu cầu.
5. Lưu bot token trong secret manager hoặc kho bí mật của môi trường chạy.
6. Xác minh token thuộc workspace và bot user mong muốn trước khi bật gửi thông báo.
7. Mời bot vào channel cần gửi nếu loại conversation và quyền của Slack yêu cầu.

Phương thức `auth.test` của Slack Web API có thể giúp xác minh token đang đại diện cho workspace và user nào. Phản hồi có thể chứa các trường như `team`, `team_id`, `user`, `user_id` và `bot_id` tùy loại token và ngữ cảnh.

Ví dụ phản hồi rút gọn:

```json
{
  "ok": true,
  "team": "Example Workspace",
  "team_id": "T012ABCDEF",
  "user": "support-notifier",
  "user_id": "U012ABCDEF",
  "bot_id": "B012ABCDEF"
}
```

Các giá trị trong ví dụ là giả định. Không hard-code `team_id`, `user_id` hoặc `bot_id` của workspace khác vào cấu hình chung. Trong môi trường nhiều workspace, cần xác minh kết quả cài đặt và lưu metadata tương ứng với từng bộ thông tin xác thực.

## 7. Quản lý bot identity theo môi trường

Thông báo staging và production thường có mức độ quan trọng, người nhận và dữ liệu khác nhau. Nếu cả hai môi trường dùng chung tên, icon, token và channel, người vận hành có thể nhầm cảnh báo thử nghiệm với sự cố thật.

Một cấu hình minh họa:

| Thuộc tính | Staging | Production |
|---|---|---|
| App name | `Support Notifications Staging` | `Support Notifications Production` |
| Bot display name | `Support Notifier (Staging)` | `Support Notifier (Production)` |
| Bot token | Secret riêng của staging | Secret riêng của production |
| Channel | Channel thử nghiệm | Channel vận hành production |
| Mục đích | Kiểm tra tích hợp, template và luồng gửi | Gửi cảnh báo vận hành thực tế |

Tách biệt app hoặc installation theo môi trường giúp giới hạn phạm vi token và giảm nguy cơ gửi nhầm. Nếu tổ chức chọn dùng chung một app, vẫn cần cấu hình token, channel allowlist, tên môi trường và chính sách gửi rõ ràng cho từng deployment.

Không đưa hậu tố môi trường chỉ vào nội dung message rồi dùng chung mọi cấu hình mà thiếu kiểm soát. Tên bot, channel, secret và metadata của môi trường cần nhất quán để người vận hành dễ nhận ra đích gửi.

## 8. Dùng bot identity khi gửi message từ Java/Spring

Khi gọi `chat.postMessage` bằng bot token, Slack xác định bot user dựa trên token và app installation. Ứng dụng không cần truyền tên một nhân viên vào payload để giả lập người gửi. Hãy để message thể hiện danh tính bot đã cấu hình và dùng nội dung để mô tả sự kiện.

Ví dụ gửi một thông báo đơn giản bằng Slack Java SDK:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SupportSlackNotifier {
    private final MethodsClient methods;
    private final String channelId;

    public SupportSlackNotifier(String botToken, String channelId) {
        this.methods = Slack.getInstance().methods(botToken);
        this.channelId = channelId;
    }

    public void sendAlert(String service, String environment, String detail)
            throws Exception {
        String text = "[ALERT] " + service + " on " + environment
            + ": " + detail;

        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack send failed: " + response.getError()
            );
        }
    }
}
```

Trong ví dụ, `botToken` phải được nạp từ cấu hình bí mật và `channelId` phải được chọn từ cấu hình đã được phê duyệt. Danh tính người gửi đến từ bot token và app installation. Tên dịch vụ, môi trường và chi tiết sự kiện thuộc nội dung message; chúng không thay đổi danh tính của bot.

Trong ứng dụng Spring, nên đặt Slack client sau một service hoặc adapter để quản lý token, timeout, lỗi API và chính sách định tuyến tập trung. Tránh tạo client hoặc truyền token qua nhiều lớp nghiệp vụ nếu không cần thiết.

## 9. Những điều bot identity không quyết định

Tên và avatar giúp nhận diện người gửi, nhưng không quyết định quyền của bot. Cần phân biệt rõ các yếu tố:

| Yếu tố | Quyết định điều gì? | Không quyết định điều gì? |
|---|---|---|
| App name và bot display name | Cách người dùng nhận diện app và bot trong giao diện | Không cấp scope hoặc quyền gửi message |
| App icon | Hình ảnh nhận diện | Không chứng minh message đã được hệ thống nghiệp vụ xác thực |
| Bot token | Danh tính cài đặt và quyền API được cấp | Không tự động cho phép truy cập mọi channel |
| Bot scopes | Các nhóm thao tác API mà app được phép thực hiện | Không thay thế quyền tham gia hoặc truy cập conversation |
| Channel membership và policy | Conversation mà bot có thể truy cập theo điều kiện Slack | Không quyết định nội dung nào được phép chia sẻ theo chính sách nội bộ của tổ chức |

Đổi tên bot hoặc icon không làm token có thêm quyền. Ngược lại, cấp thêm scope không tự động làm tên hoặc avatar thay đổi. Khi cập nhật scope, cần thực hiện quy trình cài đặt lại hoặc chấp thuận lại nếu Slack yêu cầu. Khi chỉ đổi thông tin hiển thị, hãy cập nhật cấu hình app và kiểm tra giao diện sau khi thay đổi được áp dụng.

## 10. Kiểm thử và vận hành bot identity

Trước khi dùng bot để gửi cảnh báo thật, hãy kiểm tra:

1. App name, bot display name và description có đúng mục đích không?
2. Avatar có rõ ở kích thước nhỏ và nhất quán với quy ước của nhóm không?
3. Token có đại diện đúng workspace và bot user không?
4. Bot có scope cần thiết và truy cập được channel thử nghiệm không?
5. Message thử nghiệm hiển thị đúng tên bot và avatar trong channel không?
6. Tên môi trường có giúp phân biệt staging và production không?
7. Log có tránh ghi token, webhook URL và dữ liệu nhạy cảm không?
8. Có quy trình đổi tên, đổi icon, thu hồi token và gỡ app khi không còn sử dụng không?

Một bài kiểm thử đơn giản là gửi một message không chứa dữ liệu nhạy cảm vào channel thử nghiệm, sau đó xác nhận người gửi hiển thị là bot mong muốn, nội dung dễ hiểu và message đến đúng channel. Nếu tên hiển thị không đúng, hãy kiểm tra app installation và bot user được token đại diện; không cố sửa danh tính bằng cách đưa tên nhân viên vào nội dung message.

Khi đổi app hoặc bot identity trong production, thông báo cho nhóm sở hữu tích hợp và cập nhật tài liệu vận hành. Nếu app được cài ở nhiều workspace, xác minh riêng từng installation. Khi token bị lộ hoặc app không còn được sử dụng, thu hồi hoặc xoay vòng thông tin xác thực theo quy trình quản lý secret.

## 11. Những lỗi thường gặp

- **Nhầm app name với bot display name:** app có thể có tên quản trị và tên bot hiển thị khác nhau; cần kiểm tra cả hai.
- **Đặt tên bot quá chung:** người đọc không biết message đến từ hệ thống nào hoặc nhóm nào sở hữu.
- **Dùng tên người thật cho bot:** tạo cảm giác một cá nhân đã gửi hoặc phê duyệt message.
- **Dùng chung bot production và staging mà không có dấu hiệu phân biệt:** dễ khiến người vận hành phản ứng với cảnh báo thử nghiệm như sự cố thật.
- **Cho rằng đổi tên hoặc icon sẽ thay đổi quyền:** metadata hiển thị không thay thế bot scope, token hoặc quyền conversation.
- **Cho rằng token hợp lệ có thể gửi vào mọi channel:** bot vẫn phải đáp ứng quyền truy cập và membership của channel đích.
- **Ghi token trong mã nguồn hoặc log để dễ debug:** làm lộ thông tin xác thực có thể dùng để gọi API thay mặt bot.
- **Dùng nội dung message để giả lập người gửi:** danh tính bot phải được cấu hình trong Slack app và xác định qua installation/token.

Bot identity nên nhất quán, minh bạch và dễ nhận ra. Khi cấu hình Slack app, hãy đặt tên ứng dụng và bot user rõ ràng, chọn avatar phù hợp, xác minh token thuộc đúng workspace, phân biệt môi trường và kiểm thử message trước khi bật gửi cảnh báo production.
