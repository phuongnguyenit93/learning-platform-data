# Phân biệt danh tính bot với tùy chỉnh username hoặc icon theo quyền

Khi gửi message bằng Slack Web API, ứng dụng thường muốn message có tên và biểu tượng dễ nhận biết. Cần phân biệt hai việc: **danh tính của bot user** được cấu hình cho Slack app và **cách hiển thị của từng message** có thể được tùy chỉnh bằng các trường như username hoặc icon khi app có quyền phù hợp.

Với backend Java/Spring, mặc định nên gửi bằng bot token và để Slack hiển thị danh tính bot đã cấu hình. Chỉ thêm quyền tùy chỉnh tên hoặc biểu tượng khi có nhu cầu sản phẩm rõ ràng. Việc đổi username hay icon chỉ thay đổi cách message xuất hiện; nó không biến bot thành một nhân viên hoặc một tài khoản Slack khác.

## 1. Danh tính bot và diện mạo message là hai lớp khác nhau

Một Slack app có thể có bot user với tên hiển thị và biểu tượng mặc định. Khi bot gọi **chat.postMessage**, Slack ghi nhận message được gửi dưới danh tính bot của app. Người nhận có thể nhận biết app qua tên bot, hình đại diện và dấu hiệu cho biết message đến từ một ứng dụng.

Khi được cấp quyền tùy chỉnh, ứng dụng có thể chọn tên hoặc icon khác cho một message cụ thể. Ví dụ, cùng một bot vận hành có thể gửi cảnh báo thanh toán với tên hiển thị “Payment Alerts” và cảnh báo nền tảng với tên “Platform Monitor”. Dù cách trình bày khác nhau, cả hai message vẫn do cùng Slack app gửi.

| Thành phần | Vai trò | Nơi cấu hình |
|---|---|---|
| Bot user | Danh tính kỹ thuật của ứng dụng trong workspace | Cấu hình bot user của Slack app |
| Tên hiển thị mặc định | Tên người dùng nhìn thấy khi bot gửi message bình thường | Cấu hình hiển thị của app/bot |
| Icon mặc định | Biểu tượng nhận diện app hoặc bot | Cấu hình hiển thị của app/bot |
| Username của message | Tên hiển thị riêng cho một message được phép tùy chỉnh | Trường username của Web API |
| Icon của message | Emoji hoặc ảnh dùng cho message được phép tùy chỉnh | Trường icon_emoji hoặc icon_url của Web API |

Không nên thay đổi danh tính bot theo từng người nhận hoặc theo dữ liệu tự do trong sự kiện. Danh tính ổn định giúp người dùng nhận ra nguồn gửi, phân biệt thông báo tự động với lời nhắn của đồng nghiệp và truy vết sự cố dễ hơn.

## 2. Các trường tùy chỉnh trong chat.postMessage

Phương thức **chat.postMessage** hỗ trợ các trường trình bày message sau khi app có quyền cần thiết:

- **username**: tên hiển thị được dùng cho message.
- **icon_emoji**: emoji Slack được dùng làm biểu tượng, ví dụ **:rotating_light:**.
- **icon_url**: URL của ảnh được dùng làm biểu tượng.

Ứng dụng có thể đặt username và chọn một kiểu icon cho message. Dùng emoji phù hợp với nội dung thường dễ triển khai và nhất quán hơn. Nếu dùng ảnh, URL cần truy cập được từ phía Slack và ảnh nên có hình vuông, kích thước phù hợp, dễ nhận biết ở kích thước nhỏ.

Ví dụ request khái niệm:

~~~json
{
  "channel": "C0123456789",
  "text": "Tỷ lệ thanh toán thất bại đang tăng.",
  "username": "Payment Alerts",
  "icon_emoji": ":rotating_light:"
}
~~~

Channel ID trong ví dụ là dữ liệu giả. Trong ứng dụng thật, lấy ID từ cấu hình định tuyến đã được kiểm soát. Không truyền username, icon hoặc channel trực tiếp từ request công khai mà chưa xác thực.

### Chọn emoji hay ảnh

| Lựa chọn | Ví dụ | Khi nên dùng |
|---|---|---|
| Emoji | **:rotating_light:** | Cảnh báo, trạng thái hoặc nhóm sự kiện dễ nhận biết |
| URL ảnh | URL ảnh thương hiệu hoặc biểu tượng dịch vụ | Khi cần một nhận diện hình ảnh ổn định và đã được quản lý |
| Icon mặc định của bot | Không truyền trường icon | Khi muốn giữ nhận diện chung của ứng dụng |

Nên chọn một trường icon cho mỗi message để tránh cấu hình mâu thuẫn. Dùng emoji có sẵn trong Slack hoặc emoji tùy chỉnh đã được workspace cho phép. Nếu dùng icon URL, tránh URL nội bộ chỉ truy cập được từ mạng riêng, URL có chữ ký ngắn hạn hoặc ảnh cần cookie đăng nhập.

## 3. Quyền chat:write.customize

Để tùy chỉnh username hoặc icon khi gửi bằng Web API, Slack yêu cầu scope **chat:write.customize**. Quyền gửi message thông thường là **chat:write**. Hai scope phục vụ hai mục đích khác nhau:

| Scope | Mục đích |
|---|---|
| **chat:write** | Cho phép app gửi message theo danh tính bot/user được cấp quyền |
| **chat:write.customize** | Cho phép app tùy chỉnh username và biểu tượng của message theo khả năng API |

Nếu chỉ cần gửi cảnh báo bằng danh tính bot đã cấu hình, **chat:write** thường là đủ. Không thêm **chat:write.customize** chỉ để thử nghiệm hoặc vì muốn message trông giống người gửi hơn. Quyền tùy chỉnh làm tăng khả năng gây nhầm lẫn về nguồn gốc message, nên phải có lý do và quy tắc sử dụng rõ ràng.

### Cấp scope cho Slack app

Trong cấu hình Slack app:

1. Mở phần **OAuth & Permissions**.
2. Xác định đúng nhóm **Bot Token Scopes** nếu backend gửi dưới danh tính bot.
3. Thêm **chat:write.customize** khi tính năng thực sự cần username/icon riêng.
4. Lưu thay đổi và cài đặt lại app hoặc chạy lại quy trình ủy quyền theo hướng dẫn của workspace để quyền mới có hiệu lực.
5. Cập nhật credential trong secret manager nếu quy trình cài đặt cấp token mới.
6. Gửi message thử trong workspace/channel phát triển và xác nhận cách hiển thị.

Chỉ sửa danh sách scope trong cấu hình app không tự động mở rộng quyền của token đã cấp trước đó. Nếu API trả lỗi thiếu scope, kiểm tra token đang được ứng dụng nạp có thuộc đúng installation và đã được cấp lại quyền hay chưa.

### Scope không cho phép giả mạo người dùng

Quyền tùy chỉnh chỉ dành cho cách trình bày message của app. Không dùng nó để làm message trông như thể được gửi bởi một nhân viên cụ thể, một quản trị viên hoặc một người không liên quan. Không đặt username theo tên người thật nhằm tạo ấn tượng rằng họ đã trực tiếp gửi message.

Nếu cần hiển thị người chịu trách nhiệm, hãy ghi rõ trong nội dung, ví dụ “Người phụ trách: nhóm thanh toán” hoặc dùng mention theo đúng Slack user ID và chính sách của workspace. Không dùng trường username để thay thế thông tin người gửi thật.

## 4. Tùy chỉnh không thay đổi danh tính kỹ thuật

Có thể phân biệt ba thông tin:

1. **Bot identity**: Slack app/bot user đã được cài vào workspace và sở hữu credential gọi API.
2. **Message presentation**: username và icon có thể thay đổi theo từng message nếu token có scope phù hợp.
3. **Nội dung message**: tiêu đề, văn bản hoặc Block Kit mô tả sự kiện và hành động cần làm.

Ví dụ, bot có tên mặc định “Support Notifier”. Khi gửi cảnh báo thanh toán, message có thể dùng username “Payment Alerts” cùng emoji cảnh báo. Khi gửi cảnh báo nền tảng, message có thể dùng username “Platform Monitor” cùng emoji máy chủ. Đây là các nhãn hiển thị do cùng app lựa chọn, không phải hai tài khoản Slack độc lập.

Việc tùy chỉnh không cấp thêm quyền vào channel, không thay đổi workspace, không làm bot trở thành thành viên của một channel mới và không thay đổi quyền OAuth. Bot vẫn cần có quyền truy cập channel đích và token vẫn cần scope của phương thức gửi.

## 5. Gửi message tùy chỉnh bằng Slack Java SDK

Slack Java SDK cung cấp builder cho request **chat.postMessage**. Các thuộc tính Java tương ứng thường dùng camelCase như **username**, **iconEmoji** và **iconUrl**.

Ví dụ gửi message với username và emoji:

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.io.IOException;

public class SlackAlertSender {
    private final MethodsClient methods;

    public SlackAlertSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String sendPaymentAlert(String channelId, String text)
            throws IOException, SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(request ->
            request.channel(channelId)
                .text(text)
                .username("Payment Alerts")
                .iconEmoji(":rotating_light:")
        );

        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack rejected payment alert: " + response.getError()
            );
        }

        return response.getTs();
    }
}
~~~

Ví dụ dùng ảnh làm icon:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Dịch vụ hỗ trợ đã phục hồi.")
        .username("Support Monitor")
        .iconUrl("https://assets.example.com/slack/support-monitor.png")
);
~~~

URL trong ví dụ là địa chỉ minh họa, không phải tài nguyên thật. **SlackDeliveryException** là exception runtime do ứng dụng định nghĩa. Cần kiểm tra response **ok** và **error**; không coi HTTP 200 là thành công nếu response API báo **ok = false**.

### Giữ client và token ở lớp cấu hình

Trong Spring, tạo **MethodsClient** từ bot token đã được inject qua cấu hình bảo mật. Không tạo client mới cho mỗi message và không ghi token ra log. Nếu ứng dụng có nhiều workspace, lấy client/credential theo installation đã xác thực thay vì dùng một bot token chung.

Ví dụ lời gọi trên giả định token đã được cấp cả **chat:write** và **chat:write.customize**. Nếu chỉ có **chat:write**, hãy bỏ các trường username/icon và để Slack dùng danh tính mặc định của bot.

## 6. Quản lý profile hiển thị thay vì nhận giá trị tùy ý

Không nên để mỗi nơi trong code tự đặt tên và icon theo cách riêng. Tạo một số profile trình bày được duyệt trước:

| Profile | Username | Icon | Loại thông báo |
|---|---|---|---|
| **payment-alert** | Payment Alerts | **:rotating_light:** | Thanh toán |
| **platform-alert** | Platform Monitor | **:gear:** | Nền tảng |
| **support-update** | Support Monitor | **:speech_balloon:** | Hỗ trợ |

Các profile là ví dụ. Tên và icon thực tế nên thống nhất với quy ước nhận diện của nhóm. Lớp nghiệp vụ chỉ chọn profile theo loại sự kiện; lớp gửi message tra profile từ cấu hình và kiểm tra nó thuộc allowlist.

Một mô hình Java đơn giản:

~~~java
public record SlackPresentation(
    String username,
    String iconEmoji
) {}
~~~

Sau đó, bộ gửi nhận một profile đã được kiểm tra:

~~~java
public String send(
        String channelId,
        String text,
        SlackPresentation presentation) throws IOException, SlackApiException {

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request.channel(channelId)
            .text(text)
            .username(presentation.username())
            .iconEmoji(presentation.iconEmoji())
    );

    if (!response.isOk()) {
        throw new SlackDeliveryException(
            "Slack rejected message: " + response.getError()
        );
    }
    return response.getTs();
}
~~~

Trong production, chỉ gọi overload tùy chỉnh khi tính năng được bật và token có scope tương ứng. Nếu không, dùng một phương thức gửi cơ bản không đặt username/icon. Cấu hình profile nên được kiểm tra khi ứng dụng khởi động để phát hiện tên trống, icon không hợp lệ hoặc profile chưa được phê duyệt.

## 7. Quy tắc an toàn cho username và icon

Tên và icon là một phần của tín hiệu tin cậy trong Slack. Nếu thay đổi tùy tiện, người nhận có thể không nhận ra message đến từ app, nhầm cảnh báo tự động với người thật hoặc bỏ qua message vì hình thức thay đổi liên tục.

Áp dụng các quy tắc:

- Dùng tên có dấu hiệu nhận biết là hệ thống, ví dụ **Payment Alerts** hoặc **Support Monitor**.
- Không dùng tên hoặc avatar của nhân viên, quản trị viên, lãnh đạo hay người nổi tiếng để mô phỏng họ.
- Không nhận username/icon từ payload người dùng hoặc API công khai.
- Giới hạn profile trong allowlist và review thay đổi như một phần cấu hình ứng dụng.
- Giữ biểu tượng nhất quán theo loại sự kiện; tránh đổi icon ở mỗi lần gửi.
- Không đưa tên môi trường vào username nếu có thể phân biệt môi trường rõ ràng bằng nội dung hoặc channel; nếu cần, dùng quy ước thống nhất như **DEV Payment Alerts**.
- Không dùng ảnh chứa thông tin bí mật hoặc URL có token nhúng trong query string.

Nếu một message yêu cầu người nhận thực hiện hành động quan trọng, nội dung vẫn phải nêu rõ nguồn hệ thống, môi trường và mã sự kiện. Đừng dựa vào icon hoặc username để truyền tải mức độ nghiêm trọng.

## 8. Block Kit và nhận diện message

Khi dùng Block Kit, username/icon vẫn là phần trình bày của message ở cấp Web API. Nội dung blocks nên tập trung vào thông tin sự kiện. Ví dụ:

~~~json
{
  "channel": "C0123456789",
  "text": "Cảnh báo: dịch vụ thanh toán đang gặp lỗi.",
  "username": "Payment Alerts",
  "icon_emoji": ":rotating_light:",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Thanh toán cần được kiểm tra"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mức độ:* Cao\n*Dịch vụ:* payment-api\n*Môi trường:* production"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Event: pay-4821 · Correlation: corr-73a1"
        }
      ]
    }
  ]
}
~~~

Trường **text** cung cấp nội dung dự phòng cho notification và các client không hiển thị đầy đủ blocks. Không đưa dữ liệu người dùng chưa tin cậy vào **mrkdwn** mà không xử lý ký tự định dạng. Username/icon không thay thế tiêu đề hoặc nội dung dự phòng.

## 9. Khác biệt với Incoming Webhooks

Bài này tập trung vào **chat.postMessage** của Slack Web API. Incoming Webhooks có cơ chế cấu hình và payload riêng, trong đó app/webhook có thể có tên và icon mặc định gắn với cấu hình webhook. Không suy luận rằng scope **chat:write.customize** hoặc mọi quy tắc của Web API áp dụng nguyên xi cho webhook.

Nếu cùng một hệ thống hỗ trợ cả webhook và Web API, hãy định nghĩa profile trình bày ở lớp ứng dụng nhưng triển khai adapter theo đúng khả năng của từng phương thức. Kiểm thử riêng cách Slack hiển thị message từ webhook và message từ bot token. Không giả định hai phương thức sẽ có cùng danh tính, badge hoặc cách xử lý trường tùy chỉnh.

## 10. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| API báo **missing_scope** | Token chưa có **chat:write.customize** | Cấp scope cần thiết, cài lại app và xác nhận token mới |
| Message vẫn dùng tên/icon mặc định | Scope thiếu, token chưa được cập nhật hoặc client không gửi trường tùy chỉnh | Kiểm tra scope, installation và request đã serialize |
| Username/icon không được chấp nhận | Giá trị sai định dạng hoặc URL icon không truy cập được | Dùng profile đã kiểm tra và emoji/URL hợp lệ |
| Message gây nhầm là người thật gửi | Username/avatar mô phỏng cá nhân | Đổi sang tên hệ thống rõ ràng và icon được phê duyệt |
| Dev tùy chỉnh được nhưng production không | Token hoặc installation production chưa có scope | Kiểm tra cấu hình scope và quy trình cài đặt của production |
| API trả HTTP 200 nhưng message thất bại | Response JSON có **ok = false** | Kiểm tra trường **error** và phân loại lỗi |

Không retry liên tục với **missing_scope** hoặc dữ liệu icon không hợp lệ. Đây là lỗi cấu hình hoặc payload, cần sửa nguyên nhân trước khi gửi lại.

## 11. Kiểm thử quyền và cách hiển thị

Kiểm thử trong workspace phát triển với bot user và channel thử nghiệm:

1. Chỉ có **chat:write**: message gửi thành công với danh tính mặc định của bot.
2. Có thêm **chat:write.customize**: message có username và icon tùy chỉnh theo request.
3. Thiếu **chat:write.customize**: request tùy chỉnh bị từ chối hoặc không được chấp nhận theo response Slack; ứng dụng ghi nhận lỗi rõ ràng.
4. Gửi với **iconEmoji**: emoji hiển thị đúng trên Slack client.
5. Gửi với **iconUrl**: ảnh có thể được Slack tải và hiển thị.
6. Không truyền username/icon: danh tính mặc định được giữ.
7. Profile không nằm trong allowlist bị từ chối trước khi gọi Slack.
8. Dữ liệu sự kiện không thể thay đổi username/icon tùy ý.
9. Message từ các profile khác nhau vẫn nhận diện rõ cùng nguồn là ứng dụng.
10. Log và exception không chứa token hoặc URL ảnh có thông tin bí mật.

Sau khi xác nhận trong sandbox, kiểm tra lại scope và profile ở từng workspace trước khi bật tính năng trong production. Không dùng tài khoản nhân viên thật làm mẫu hiển thị để thử quyền tùy chỉnh.

## 12. Checklist trước khi bật tùy chỉnh

- [ ] Đã cấu hình tên và icon mặc định rõ ràng cho bot user.
- [ ] Đã xác định trường hợp thực sự cần username/icon riêng cho từng message.
- [ ] Bot token có **chat:write** để gửi message.
- [ ] Chỉ khi cần tùy chỉnh, app mới được cấp **chat:write.customize**.
- [ ] Đã cài lại app/ủy quyền lại sau khi thay đổi scope.
- [ ] Username và icon lấy từ profile allowlist đã được duyệt.
- [ ] Không mô phỏng danh tính hoặc avatar của người thật.
- [ ] URL icon có thể truy cập từ Slack và không chứa secret.
- [ ] Message vẫn nêu rõ nguồn hệ thống, môi trường và mã sự kiện.
- [ ] Đã kiểm thử cách hiển thị và lỗi scope trong workspace sandbox.

Giữ danh tính bot ổn định là nền tảng để người nhận tin tưởng nguồn gửi. Chỉ dùng username hoặc icon tùy chỉnh khi có quyền **chat:write.customize**, có profile được quản lý và không gây nhầm lẫn về người hoặc ứng dụng thực sự gửi message.
