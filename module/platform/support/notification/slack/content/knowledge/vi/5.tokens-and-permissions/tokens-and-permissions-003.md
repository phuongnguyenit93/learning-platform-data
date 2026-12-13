# chat:write và điều kiện gửi với danh tính bot

Để ứng dụng Java/Spring gửi thông báo bằng danh tính bot Slack, ứng dụng cần dùng đúng bot token, được cài đặt vào workspace đích và có scope cho phép gửi tin. Scope `chat:write` cho phép bot gọi phương thức gửi tin như `chat.postMessage`, nhưng riêng scope này không tự động đưa bot vào mọi channel hoặc cấp quyền đọc và gửi tới mọi conversation. Quyền gửi thực tế còn phụ thuộc vào loại conversation, tư cách thành viên của bot và cách ứng dụng được cài đặt.

Bài học này thuộc chương **Token và quyền** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là scope `chat:write`, danh tính mà Slack dùng để ghi nhận người gửi và các điều kiện cần thỏa mãn trước khi gửi thông báo.

Sau bài học, bạn có thể:

- Phân biệt bot token và user token khi gửi tin.
- Giải thích vai trò của scope `chat:write` và scope bổ sung `chat:write.public`.
- Xác định khi nào bot phải là thành viên của channel hoặc conversation.
- Cấu hình bot token an toàn trong ứng dụng Spring và gửi tin bằng Slack Java SDK.
- Chẩn đoán các lỗi thường gặp như `missing_scope`, `not_in_channel`, `channel_not_found` và `invalid_auth`.

## 1. `chat:write` cấp quyền gì?

Slack Web API xác thực request bằng access token. Token đại diện cho một danh tính và các scope đã được cấp khi ứng dụng được cài đặt vào workspace. Khi gọi `chat.postMessage`, Slack kiểm tra token, scope, workspace, conversation đích và quyền truy cập của danh tính gửi.

Scope `chat:write` cho phép ứng dụng gửi tin nhắn bằng phương thức Web API, phổ biến nhất là `chat.postMessage`. Với bot token, tin nhắn được ghi nhận là do bot của ứng dụng gửi. Scope này là quyền gọi API; nó không phải quyền tham gia channel, không tự mở DM và không thay thế các điều kiện truy cập của conversation.

Ví dụ, bot có `chat:write` và đã tham gia `#support-alerts` có thể gửi tin vào channel đó. Nếu bot chưa tham gia một channel riêng tư, chỉ thêm `chat:write` vẫn không giúp bot gửi vào channel. Với channel công khai, scope bổ sung `chat:write.public` có thể cho phép bot đăng tin mà không cần tham gia channel trước.

Phân biệt các khái niệm sau:

| Thành phần | Vai trò |
|---|---|
| Access token | Xác định danh tính và workspace mà request đang đại diện |
| Bot token | Token đại diện cho bot user của ứng dụng đã cài đặt |
| User token | Token đại diện cho một người dùng Slack đã cấp quyền cho ứng dụng |
| Scope `chat:write` | Cho phép token gọi API gửi tin nhắn |
| Scope `chat:write.public` | Cho phép bot đăng vào channel công khai mà bot chưa tham gia |
| Membership | Xác định bot có tham gia conversation cần gửi hay không |
| Conversation ID | Xác định chính xác channel hoặc DM nhận tin |

Không thể kết luận một request chắc chắn gửi được chỉ bằng cách nhìn thấy scope `chat:write` trong cấu hình. Cần kiểm tra cả token thực tế, workspace, loại conversation và membership.

## 2. Bot token và danh tính người gửi

Slack phân biệt bot user với người dùng workspace. Khi ứng dụng được cài đặt với bot user và dùng bot token, request gửi tin đại diện cho bot. Trong giao diện Slack, người đọc thấy tên và hồ sơ bot của ứng dụng; lịch sử và quyền truy cập phản ánh danh tính bot.

Bot token thường có tiền tố `xoxb-`. User token thường có tiền tố `xoxp-`. Tiền tố giúp nhận biết loại token trong quá trình cấu hình, nhưng không nên dùng tiền tố làm cơ chế xác thực duy nhất. Ứng dụng cần lấy token từ nguồn secret đáng tin cậy và để Slack xác minh token khi gọi API.

| Token | Danh tính được đại diện | Khi nào phù hợp |
|---|---|---|
| Bot token (`xoxb-...`) | Bot user của ứng dụng trong workspace | Hệ thống gửi cảnh báo tự động, cập nhật trạng thái và thông báo vận hành |
| User token (`xoxp-...`) | Người dùng đã cấp quyền cho ứng dụng | Tác vụ cần thực hiện dưới danh tính và quyền của chính người dùng đó, theo sự đồng ý và chính sách phù hợp |

Nếu mục tiêu là gửi cảnh báo dưới danh tính bot, hãy cấu hình bot token trong Slack client. Dùng user token sẽ khiến tin nhắn đại diện cho người dùng, có thể tạo cảm giác người đó trực tiếp gửi cảnh báo và khiến quyền truy cập phụ thuộc vào tài khoản cá nhân. Không dùng user token chỉ để né điều kiện membership của bot.

Bot token gắn với ứng dụng đã cài đặt trong một workspace cụ thể. Token của workspace thử nghiệm không thể được dùng như token của workspace sản xuất. Khi ứng dụng được cài đặt ở nhiều workspace, cần quản lý token theo từng workspace và định tuyến sự kiện đến đúng token tương ứng.

Bot token là bí mật có thể cấp quyền gửi tin với danh tính bot. Không đưa token vào mã nguồn, Git, ảnh chụp màn hình, ticket công khai hoặc log. Nếu token bị lộ, cần thu hồi hoặc xoay vòng thông qua quy trình quản trị ứng dụng Slack, cập nhật secret trong môi trường chạy và xác nhận token mới hoạt động.

## 3. Cài đặt ứng dụng và cấp scope

Scope được khai báo trong cấu hình OAuth của Slack app. Với một bot chỉ cần gửi tin, hãy bắt đầu từ quyền tối thiểu cần thiết:

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
```

Đây là ví dụ rút gọn về cấu hình scope trong manifest; tên trường và cấu trúc đầy đủ phụ thuộc cách bạn quản lý Slack app. Chỉ thêm scope khác khi có chức năng cụ thể cần nó.

Quy trình cấp quyền cơ bản:

1. Mở cấu hình Slack app và xác nhận bot user được bật.
2. Thêm scope `chat:write` vào bot token scopes.
3. Cài đặt ứng dụng vào workspace đích hoặc cài đặt lại nếu vừa thay đổi scope.
4. Hoàn tất bước ủy quyền theo yêu cầu của workspace và lấy bot token được cấp.
5. Lưu token vào secret manager hoặc biến môi trường của dịch vụ Java/Spring.
6. Mời bot vào channel cần gửi, trừ trường hợp channel công khai được gửi bằng scope `chat:write.public`.
7. Gửi thử một thông báo không nhạy cảm và xác nhận người gửi hiển thị là bot.

Thay đổi danh sách scope trong cấu hình ứng dụng không tự động làm token đang có nhận thêm quyền. Sau khi thêm scope, cần cài đặt lại hoặc thực hiện lại quy trình OAuth để Slack cấp token với các quyền mới. Sau đó, cập nhật token tương ứng trong môi trường chạy.

Nếu chỉ gửi vào channel mà bot đã tham gia, không cần thêm scope đọc channel chỉ để gọi `chat.postMessage` khi ứng dụng đã biết conversation ID. Nếu ứng dụng cần tự tìm channel theo tên, liệt kê conversation hoặc tra cứu thông tin channel, hãy xác định scope đọc phù hợp cho các phương thức đó và chỉ cấp khi thực sự cần.

## 4. Điều kiện gửi theo loại conversation

Scope `chat:write` và membership phối hợp với nhau theo loại đích nhận.

### Channel công khai

Với channel công khai, cách dễ kiểm soát nhất là mời bot vào channel rồi dùng `chat:write` để gửi. Bot có thể được mời bằng giao diện Slack hoặc tham gia bằng phương thức API phù hợp nếu token có scope cần thiết.

Nếu có lý do rõ ràng để bot đăng vào channel công khai mà không tham gia channel, có thể bổ sung `chat:write.public`. Scope này chỉ áp dụng cho channel công khai. Nó không cho bot đọc lịch sử channel, không cấp quyền vào channel riêng tư và không thay thế các scope khác mà phương thức API được gọi yêu cầu.

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
      - chat:write.public
```

Chỉ thêm `chat:write.public` khi thiết kế thực sự cần gửi vào channel công khai mà bot không tham gia. Trong phần lớn hệ thống cảnh báo có một số channel đích được quản lý, mời bot vào đúng channel giúp quyền truy cập minh bạch và dễ kiểm tra hơn.

### Channel riêng tư

Bot phải là thành viên của channel riêng tư trước khi gửi tin vào đó. `chat:write.public` không có tác dụng với channel riêng tư. Việc biết conversation ID cũng không chứng minh bot có quyền truy cập channel.

Quy trình nên yêu cầu người quản trị hoặc thành viên có quyền mời bot vào channel riêng tư. Sau đó, lưu conversation ID đã được xác nhận trong cấu hình. Nếu bot bị xóa khỏi channel, request gửi tin có thể thất bại; cần xử lý như lỗi membership và yêu cầu cập nhật quyền. Không tự động chuyển nội dung nhạy cảm sang channel công khai.

### Tin nhắn trực tiếp

Để gửi DM, bot cần một conversation trực tiếp với người nhận. Nếu ứng dụng mở DM bằng `conversations.open`, phương thức này có thể yêu cầu scope `im:write`; sau khi mở thành công, dùng conversation ID được trả về cùng scope `chat:write` để gọi `chat.postMessage`.

Nếu ứng dụng đã có conversation ID của DM hợp lệ và bot có quyền tham gia conversation, luồng gửi tin sử dụng `chat:write`. Không dùng user ID như thể nó luôn là conversation ID. Hãy dùng đúng kết quả từ `conversations.open` khi cần tạo hoặc lấy DM.

### Thread

Thread không phải một loại conversation riêng. Một câu trả lời trong thread vẫn được gửi tới conversation chứa tin nhắn gốc, kèm `thread_ts` là timestamp của tin gốc. Bot phải có quyền gửi vào conversation đó; `chat:write` không cho phép trả lời vào thread thuộc channel mà bot không được truy cập.

| Đích gửi | Scope gửi tin | Điều kiện truy cập chính |
|---|---|---|
| Public channel bot đã tham gia | `chat:write` | Bot là thành viên và dùng đúng conversation ID |
| Public channel bot chưa tham gia | `chat:write` và `chat:write.public` | Channel thực sự là công khai; scope bổ sung được cấp cho bot token |
| Private channel | `chat:write` | Bot phải được mời và là thành viên |
| DM đã mở | `chat:write` | Dùng conversation ID của DM mà bot có quyền truy cập |
| Mở DM rồi gửi | `im:write` cho thao tác mở, `chat:write` cho thao tác gửi | `conversations.open` trả về conversation ID hợp lệ |
| Thread | `chat:write` | Bot có quyền gửi trong conversation gốc và `thread_ts` thuộc conversation đó |

Các scope trong bảng là những quyền liên quan trực tiếp đến luồng gửi được mô tả. Nếu ứng dụng gọi thêm phương thức khác, hãy kiểm tra scope riêng của phương thức đó trong tài liệu Slack.

## 5. Gửi tin bằng Slack Java SDK trong Spring

Đưa bot token vào cấu hình runtime thông qua biến môi trường hoặc secret manager. Không commit token thật vào `application.yml`.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Tạo `MethodsClient` dùng bot token:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackConfiguration {
    @Bean
    MethodsClient slackMethods(
            @Value("${slack.bot-token}") String botToken) {
        if (botToken == null || botToken.isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methods(botToken);
    }
}
```

Service gửi tin vào conversation đã được cấu hình:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackBotNotificationService {
    private final MethodsClient methods;

    public SlackBotNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String conversationId, String message)
            throws IOException, SlackApiException {
        ChatPostMessageRequest request = ChatPostMessageRequest.builder()
                .channel(conversationId)
                .text(message)
                .build();

        ChatPostMessageResponse response = methods.chatPostMessage(request);
        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }
        return response.getTs();
    }
}
```

Ở ví dụ này, `MethodsClient` được khởi tạo bằng bot token nên request gửi với danh tính bot. `conversationId` phải là ID thuộc workspace mà token đại diện và bot phải có quyền gửi tới conversation đó. Không truyền tên hiển thị như `#support-alerts` nếu phương thức đang yêu cầu conversation ID.

Trong hệ thống thực tế, nên đưa việc chọn đích nhận vào một bộ định tuyến riêng. Service gửi tin chỉ nhận conversation ID đã được xác thực, nội dung đã được làm sạch và metadata cần lưu. Điều này giúp tránh việc một sự kiện tùy ý có thể chọn một channel ngoài danh sách được phép.

## 6. Lỗi thường gặp khi dùng `chat:write`

Slack trả lỗi theo nguyên nhân cụ thể. Hãy ghi lại mã lỗi, phương thức, workspace và conversation ID đã che bớt nếu cần; tuyệt đối không ghi access token.

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `missing_scope` | Token chưa được cấp scope mà phương thức yêu cầu | Kiểm tra scope của đúng loại token; thêm scope tối thiểu, cài đặt lại ứng dụng và cập nhật token |
| `not_in_channel` | Bot chưa tham gia channel cần gửi | Mời bot vào channel; với public channel, cân nhắc `chat:write.public` nếu có yêu cầu gửi mà không tham gia |
| `channel_not_found` | ID sai, conversation không còn tồn tại hoặc token không thể truy cập conversation | Xác minh workspace, conversation ID, trạng thái channel và quyền của bot |
| `invalid_auth` | Token không hợp lệ, bị thu hồi hoặc cấu hình sai | Kiểm tra secret được nạp vào runtime và quy trình cấp token; xoay vòng nếu token bị lộ |
| `is_archived` | Channel đã được lưu trữ | Cập nhật tuyến gửi sau khi người quản trị xác nhận đích mới |
| HTTP `429` | Request vượt giới hạn tốc độ | Đọc `Retry-After`, chờ theo chỉ dẫn rồi retry có giới hạn |
| HTTP `5xx` hoặc lỗi mạng | Slack hoặc kết nối gặp sự cố tạm thời | Retry có backoff và jitter; theo dõi trạng thái để tránh gửi trùng |

Không phải mọi lỗi đều có thể khắc phục bằng cách thêm scope. Ví dụ, `not_in_channel` thường cần thay đổi membership; thêm scope không tự mời bot vào channel. `channel_not_found` cũng có thể xuất hiện khi token không có khả năng nhìn thấy conversation, nên cần xác minh cả ID và quyền.

Không retry vô hạn với lỗi xác thực, thiếu scope, sai ID hoặc thiếu membership. Đây là lỗi cấu hình hoặc quyền cần người quản trị xử lý. Với HTTP `429`, tuân thủ header `Retry-After`; với lỗi tạm thời, dùng số lần thử hữu hạn và ghi trạng thái cuối cùng vào hàng đợi lỗi nếu cần.

## 7. Bảo vệ bot token trong ứng dụng

Bot token có thể gửi tin với danh tính ứng dụng, vì vậy cần bảo vệ như một thông tin xác thực sản xuất.

- Lưu token trong secret manager hoặc hệ thống quản lý secret của nền tảng triển khai.
- Chỉ truyền token vào ứng dụng qua biến môi trường hoặc cơ chế secret injection.
- Không commit token vào Git, Docker image, file log hoặc tài liệu hướng dẫn.
- Không đưa token vào exception message, URL theo dõi, telemetry hoặc báo cáo lỗi.
- Giới hạn người và dịch vụ có thể đọc secret; tách token giữa môi trường phát triển, kiểm thử và sản xuất.
- Thu hồi hoặc xoay vòng token khi nghi ngờ bị lộ, đồng thời cập nhật secret và kiểm tra lại dịch vụ.

Không dùng `SLACK_BOT_TOKEN` làm giá trị mặc định trong mã nguồn. Nếu biến môi trường bị thiếu, ứng dụng nên dừng khởi tạo Slack client với lỗi cấu hình rõ ràng. Không log giá trị token để giúp chẩn đoán; chỉ log rằng secret chưa được cấu hình hoặc token bị Slack từ chối.

Nếu triển khai nhiều replica, mọi replica cần nhận token của đúng workspace và cùng chính sách quyền. Khi token được xoay vòng, cần cập nhật secret theo cơ chế triển khai của nền tảng và bảo đảm các instance không tiếp tục sử dụng token cũ đã bị thu hồi.

## 8. Quy trình chẩn đoán trước khi mở rộng quyền

Khi bot không gửi được tin, kiểm tra theo thứ tự sau để tìm đúng nguyên nhân:

1. **Xác nhận môi trường:** ứng dụng đang chạy ở môi trường nào và token thuộc workspace nào?
2. **Xác nhận danh tính:** Slack client được khởi tạo bằng bot token hay user token? Token có bị thiếu, sai hoặc bị thu hồi không?
3. **Xác nhận scope:** bot token có `chat:write` không? Nếu mở DM, có scope cần thiết cho `conversations.open` không?
4. **Xác nhận đích:** conversation ID có đúng workspace và còn tồn tại không?
5. **Xác nhận membership:** bot có trong channel riêng tư hoặc channel cần gửi không? Nếu public channel chưa tham gia, cấu hình có `chat:write.public` và thực sự cần quyền đó không?
6. **Xác nhận phản hồi:** đọc mã lỗi Slack và HTTP status để phân biệt lỗi quyền với rate limit hoặc lỗi tạm thời.
7. **Kiểm tra sau sửa:** gửi một tin kiểm thử không nhạy cảm và xác nhận tên bot hiển thị đúng trong conversation.

Không thêm hàng loạt scope khi chưa biết phương thức nào báo `missing_scope`. Cấp quyền quá rộng làm tăng tác động nếu token bị lộ và khiến việc rà soát quyền khó hơn. Chỉ cấp scope mà luồng gửi thực sự cần.

## 9. Kiểm thử danh tính bot và điều kiện gửi

Kiểm thử cần chứng minh cả danh tính người gửi lẫn quyền truy cập đích. Một số trường hợp nên có:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Bot token có `chat:write`, bot đã tham gia public channel | Gửi thành công và người gửi hiển thị là bot |
| Bot token có `chat:write`, bot đã tham gia private channel | Gửi thành công trong channel riêng tư |
| Bot chưa tham gia private channel | Slack từ chối; ứng dụng ghi nhận lỗi membership, không gửi sang channel khác |
| Bot chưa tham gia public channel và không có `chat:write.public` | Không giả định gửi được; xử lý theo lỗi quyền thực tế |
| Bot chưa tham gia public channel và có `chat:write.public` | Có thể gửi vào public channel theo quyền scope được cấp |
| Token thiếu `chat:write` | Request gửi tin thất bại với lỗi scope |
| Token bị thu hồi hoặc sai workspace | Request thất bại; ứng dụng không log token |
| DM mở bằng `conversations.open` | Phương thức mở có scope phù hợp và trả về conversation ID để gửi |
| Cập nhật trong thread | Tin trả lời dùng đúng conversation ID và `thread_ts` của tin gốc |

Unit test có thể giả lập `MethodsClient` để xác nhận service gửi đúng conversation ID và nội dung, đồng thời xử lý response `ok=false`. Integration test nên dùng Slack workspace thử nghiệm với một public channel, một private channel và một tài khoản người dùng thử cho DM. Xác nhận bot đã được mời vào private channel trước khi kiểm tra gửi thành công.

Không dùng token sản xuất để thử lỗi thiếu scope hoặc quyền membership. Không đưa token thật vào test fixture. Các log kiểm thử chỉ cần chứa mã sự kiện, loại đích, mã phản hồi và kết quả; không chứa access token hoặc webhook URL.

## 10. Ví dụ cấu hình cho hệ thống thông báo hỗ trợ

Giả sử ứng dụng hỗ trợ có bot `support-notifier` gửi cảnh báo vào channel `#support-alerts` và channel riêng tư `security-incidents`.

Quy trình cấu hình:

1. Tạo hoặc chọn Slack app có bot user `support-notifier`.
2. Cấp scope bot `chat:write`.
3. Cài đặt ứng dụng vào workspace vận hành và lấy bot token.
4. Mời bot vào `#support-alerts` và channel riêng tư `security-incidents`.
5. Lưu bot token trong secret manager; lưu hai conversation ID trong cấu hình runtime.
6. Khởi động dịch vụ Spring, gửi thông báo kiểm thử riêng cho từng channel và xác nhận tên bot là người gửi.

Ví dụ cấu hình:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-alerts: ${SLACK_CHANNEL_SUPPORT_ALERTS}
    security-incidents: ${SLACK_CHANNEL_SECURITY_INCIDENTS}
```

Ở đây, các biến `SLACK_CHANNEL_*` chứa conversation ID đã được quản trị viên xác nhận, không phải tên channel. Nếu ứng dụng cần đăng vào một public channel mà bot không tham gia, mới cân nhắc thêm `chat:write.public`. Với private channel, vẫn phải mời bot vào channel.

Khi nhận sự kiện `SERVICE_DEGRADED`, bộ định tuyến chọn conversation ID của channel hỗ trợ. Khi nhận `SECURITY_EVENT`, bộ định tuyến chọn ID của channel riêng tư. Slack client dùng cùng bot token để gửi; quyền truy cập khác nhau được quyết định bởi membership của bot ở từng conversation. Nếu token hợp lệ nhưng bot bị xóa khỏi channel riêng tư, chỉ tuyến bảo mật bị lỗi quyền; ứng dụng cần báo lỗi vận hành và giữ sự kiện để xử lý, không chuyển nội dung sang channel hỗ trợ.

## Kết luận

`chat:write` cho phép bot gọi API gửi tin, còn danh tính bot token quyết định tin nhắn được ghi nhận là do bot gửi. Để gửi thành công, ứng dụng phải dùng token thuộc đúng workspace, có scope phù hợp, dùng conversation ID chính xác và thỏa mãn membership của đích nhận. `chat:write.public` chỉ bổ sung khả năng đăng vào channel công khai khi bot chưa tham gia; channel riêng tư vẫn yêu cầu bot được mời. Hãy cấp scope tối thiểu, bảo vệ token, kiểm tra phản hồi Slack và kiểm thử cả danh tính lẫn quyền truy cập trước khi bật thông báo trong môi trường vận hành.
