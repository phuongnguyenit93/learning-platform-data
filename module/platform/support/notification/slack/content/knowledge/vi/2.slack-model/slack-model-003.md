# Bot user, thành viên và danh tính của bên gửi

Khi tích hợp Slack vào ứng dụng Java/Spring, cần xác định rõ **ứng dụng nào đang gửi**, **danh tính nào xuất hiện trên tin nhắn** và **danh tính đó có quyền truy cập kênh đích hay không**. Ba khái niệm này liên quan với nhau nhưng không đồng nhất. Nếu nhầm bot user với người cài ứng dụng, hoặc nhầm quyền gửi tin với quyền tham gia kênh, hệ thống có thể gửi bằng sai danh tính hoặc gặp lỗi dù token vẫn hợp lệ.

Bài học này đặt các khái niệm đó trong phạm vi hệ thống thông báo Slack sử dụng Incoming Webhooks, Web API, Slack SDK và Block Kit. Các quyết định về danh tính cần được giữ nhất quán khi định tuyến thông báo tới channel hoặc thread.

## 1. Phân biệt Slack app, bot user và thành viên workspace

Slack app là gói tích hợp do nhóm phát triển tạo ra. App khai báo chức năng, cấu hình, OAuth scopes và những điểm kết nối mà ứng dụng bên ngoài sử dụng. Khi app được cài vào một workspace, Slack cấp quyền theo lần cài đặt đó. Nếu app có cấu hình bot user, workspace sẽ có một danh tính bot đại diện cho app.

**Bot user** là danh tính mà app dùng để tham gia hội thoại và gửi thông báo với tư cách bot. Trong giao diện Slack, bot thường xuất hiện như một thành viên có tên và ảnh đại diện riêng. Bot user có thể được mời vào channel, được nhắc tên và có thể xuất hiện trong danh sách thành viên của channel.

**Thành viên workspace** thường là tài khoản người dùng của một cá nhân trong workspace. Một người có thể cài app hoặc cấp quyền cho app, nhưng điều đó không biến bot user thành chính người đó. Người cài đặt và bot user là hai principal khác nhau, có thể có quyền và phạm vi truy cập khác nhau.

Cần phân biệt thêm **thành viên channel**. Một tài khoản có thể thuộc workspace nhưng không thuộc một channel riêng tư. Tương tự, app đã được cài vào workspace không có nghĩa bot tự động được tham gia mọi channel.

| Thành phần | Đại diện cho | Vai trò trong hệ thống thông báo |
|---|---|---|
| Slack app | Tích hợp do nhóm phát triển tạo | Khai báo cấu hình, OAuth scopes, webhook và chức năng API |
| Bot user | Danh tính bot của app trong workspace | Là người gửi thông báo khi dùng bot token hoặc Incoming Webhook |
| Thành viên workspace | Người dùng trong workspace | Có thể cài app, cấp quyền hoặc nhận thông báo |
| Thành viên channel | Người dùng hoặc bot được thêm vào một channel cụ thể | Xác định ai có thể tham gia và tương tác trong channel |
| Bot ID | Định danh thực thể bot | Giúp nhận diện bot trong dữ liệu Slack |
| User ID | Định danh một user, bao gồm cả bot user | Dùng khi tra cứu user, nhắc tên hoặc kiểm tra danh tính |

Slack thường dùng các tiền tố như **U** cho user ID, **B** cho bot ID và **A** cho app ID. Đây là dấu hiệu nhận biết hữu ích khi đọc log hoặc payload, nhưng mã định danh cần được lấy từ Slack API hoặc cấu hình thực tế, không nên tự tạo hay dựa hoàn toàn vào tiền tố.

Có thể hình dung quan hệ như sau:

~~~text
Slack workspace
  |
  +-- Thành viên là người
  |     +-- Cài đặt hoặc cấp quyền cho Slack app
  |
  +-- Slack app đã được cài
        |
        +-- Bot user
              |
              +-- Được mời vào channel phù hợp
              +-- Gửi tin nhắn với danh tính bot
~~~

Việc cài app, tạo hoặc kích hoạt bot user, và thêm bot vào channel là các bước khác nhau. Khi thiết kế luồng triển khai, cần xác nhận cả ba điều kiện theo đúng mô hình quyền của workspace.

## 2. Danh tính người gửi phụ thuộc vào cách gửi tin

Slack có nhiều cách gửi thông báo. Nội dung tin nhắn có thể giống nhau, nhưng danh tính hiển thị phụ thuộc vào credential và cơ chế gửi được sử dụng.

### 2.1. Incoming Webhooks

Incoming Webhook là một URL được Slack cấp cho một app sau khi cấu hình và cài đặt. Webhook gắn với app và channel đã chọn trong quá trình thiết lập. Khi ứng dụng Java gửi HTTP POST đến URL này, tin nhắn xuất hiện dưới danh tính của app/bot tương ứng.

Đặc điểm cần nhớ:

- Webhook đại diện cho app, không đại diện cho người đang chạy tiến trình Java.
- Channel đích được gắn với webhook. Một webhook thông thường không phải cơ chế để tùy ý chọn channel mới trong từng request.
- Tên và ảnh đại diện hiển thị theo cấu hình danh tính của app. Không nên thiết kế hệ thống dựa trên giả định rằng mỗi request có thể tùy ý đổi người gửi, tên, ảnh hoặc channel.
- Có thể gửi tin nhắn vào thread khi cung cấp timestamp của tin nhắn cha trong trường **thread_ts**.
- URL webhook là bí mật truy cập. Ai có URL đều có thể sử dụng quyền gửi mà URL đó cung cấp, vì vậy không đưa URL vào mã nguồn, log hoặc phản hồi lỗi công khai.

Incoming Webhook phù hợp với thông báo một chiều có channel đích tương đối ổn định, chẳng hạn cảnh báo triển khai hoặc thông báo trạng thái dịch vụ. Nếu cần chọn channel động, kiểm tra quyền thành viên, tra cứu thông tin hội thoại hoặc thực hiện nhiều thao tác Slack, Web API thường phù hợp hơn.

### 2.2. Web API với bot token

Khi gọi **chat.postMessage** bằng bot token, Slack xử lý request dưới danh tính bot user của app đã được cài đặt. Đây là lựa chọn thường dùng cho hệ thống thông báo tự động cần định tuyến tới nhiều channel hoặc thread.

Bot token thường có tiền tố **xoxb-**. Tiền tố chỉ là dấu hiệu nhận biết; ứng dụng cần quản lý token như một credential bí mật và lấy đúng token từ cấu hình triển khai.

Để gửi tin nhắn, app cần scope phù hợp, thường là **chat:write**. Bot cũng cần có quyền truy cập channel đích:

- Với channel riêng tư, bot phải được mời vào channel và có quyền cần thiết.
- Với channel công khai, bot thường cần tham gia channel. Scope **chat:write.public** có thể cho phép bot gửi vào channel công khai mà bot chưa tham gia, nhưng không cấp quyền tương tự cho channel riêng tư.
- Với thread, request cần dùng **thread_ts** của tin nhắn cha trong đúng channel.

Không nên coi việc token hợp lệ là bằng chứng bot có thể gửi đến mọi channel. Xác thực token và quyền truy cập channel là hai kiểm tra riêng.

### 2.3. Web API với user token

Slack cũng có user token, thường có tiền tố **xoxp-**, đại diện cho một người dùng đã cấp quyền. Khi gọi API bằng user token, hành động được thực hiện dưới danh tính của người dùng đó theo quyền được cấp.

Cách này chỉ phù hợp khi sản phẩm thực sự cần hành động thay mặt người dùng và đã có luồng cấp quyền phù hợp. Với cảnh báo hệ thống, dùng user token dễ khiến người nhận hiểu nhầm rằng một cá nhân đang trực tiếp gửi thông báo. Vì vậy, nên ưu tiên bot user làm danh tính gửi tự động.

Không lấy token của người cài đặt rồi mặc định rằng đó là token bot. Cũng không chọn token chỉ dựa trên tên biến cấu hình. Hãy xác định rõ loại principal mà token đại diện và kiểm tra bằng API.

### 2.4. Slack SDK và Block Kit không tự quyết định người gửi

Slack SDK Java là lớp hỗ trợ gọi Slack API. SDK không tự tạo ra danh tính gửi độc lập; danh tính được xác định bởi token truyền vào client.

Tương tự, Block Kit định dạng phần nội dung hiển thị như section, context, button hoặc action. Một message dùng Block Kit vẫn được gửi dưới danh tính của token hoặc webhook đã sử dụng. Việc thêm block, đổi nội dung hoặc thêm nút không biến bot thành người dùng.

| Cơ chế | Credential | Danh tính người gửi thường thấy | Khi nên dùng |
|---|---|---|---|
| Incoming Webhook | URL webhook của app | App/bot user gắn với webhook | Thông báo một chiều tới channel đã cấu hình |
| Web API chat.postMessage | Bot token | Bot user | Thông báo tự động, định tuyến channel hoặc thread |
| Web API chat.postMessage | User token | Người dùng đã cấp quyền | Hành động thực sự cần thực hiện dưới danh tính người dùng |
| Slack SDK Java | Token được truyền vào SDK | Theo principal của token | Gọi Web API từ ứng dụng Java/Spring |
| Block Kit | Không phải credential | Không thay đổi danh tính | Tạo nội dung thông báo có cấu trúc |

## 3. Xác minh danh tính mà token đại diện

Không nên suy luận danh tính từ tên app, tên biến môi trường hoặc người triển khai dịch vụ. Khi khởi tạo tích hợp, có thể gọi **auth.test** bằng chính token sẽ dùng để gửi thông báo. API này trả về thông tin principal và workspace gắn với token, trong đó có thể có **user_id** và **bot_id**.

Ví dụ với Slack SDK Java:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.auth.AuthTestResponse;

public class SlackIdentityService {
    private final MethodsClient methods;

    public SlackIdentityService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public void verifyBotIdentity() throws Exception {
        AuthTestResponse identity = methods.authTest(request -> request);

        if (!identity.isOk()) {
            throw new IllegalStateException(
                "Slack auth.test failed: " + identity.getError()
            );
        }

        String workspaceId = identity.getTeamId();
        String senderUserId = identity.getUserId();
        String senderBotId = identity.getBotId();

        // Ghi nhận các ID cần thiết theo chính sách log của hệ thống.
        // Không ghi token hoặc URL webhook vào log.
    }
}
~~~

Với bot token, **user_id** là user ID của bot user đang xác thực; **bot_id** là định danh bot nếu Slack trả về. Hai ID này có ý nghĩa khác nhau. Không dùng **bot_id** làm đối số cho API yêu cầu user ID, chẳng hạn tra cứu user hoặc tạo cú pháp mention.

Kết quả **auth.test** cũng giúp phát hiện cấu hình nhầm workspace. Một token có thể hợp lệ nhưng thuộc workspace khác với channel ID mà ứng dụng đang định tuyến tới. Nên kiểm tra workspace và principal trong bước khởi tạo hoặc health check tích hợp.

Khi gửi bằng Web API, ví dụ dưới đây cho thấy client được tạo từ bot token và gọi **chat.postMessage**:

~~~java
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public void sendToChannel(
    MethodsClient methods,
    String channelId,
    String message
) throws Exception {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack chat.postMessage failed: " + response.getError()
        );
    }
}
~~~

Nếu gửi vào thread, bổ sung timestamp của tin nhắn cha:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(message)
    .threadTs(parentMessageTs)
);
~~~

**channelId** và **parentMessageTs** phải thuộc cùng một channel. Nên lưu ID channel và timestamp do Slack trả về từ các lần gửi trước, thay vì tự tạo ID hoặc dùng tên hiển thị làm định danh.

## 4. Kiểm tra thành viên và quyền truy cập channel

Danh tính người gửi và quyền truy cập channel cần được kiểm tra độc lập. Một bot user có thể tồn tại trong workspace nhưng chưa được thêm vào channel riêng tư mà ứng dụng muốn gửi thông báo.

Các thao tác thường gặp:

- Dùng **auth.test** để biết token hiện tại đại diện cho principal nào và thuộc workspace nào.
- Dùng **conversations.members** để lấy danh sách user ID trong một conversation mà token có quyền đọc. API có phân trang; không nên giả định một response luôn chứa toàn bộ thành viên.
- Dùng **users.info** khi cần tra cứu hồ sơ của một user ID, ví dụ để hiển thị tên thành viên trong log nghiệp vụ hoặc giao diện quản trị.
- Dùng **conversations.info** khi cần đọc thông tin conversation và xác minh loại channel.
- Với channel riêng tư, yêu cầu quản trị viên hoặc thành viên có quyền mời bot vào channel theo quy trình của workspace. Việc cấp thêm OAuth scope không tự động biến bot thành thành viên của mọi channel riêng tư.

**users.list** trả về danh sách user trong phạm vi workspace mà token có quyền đọc. API này không thay thế việc kiểm tra thành viên của một channel cụ thể. Muốn biết bot có tham gia channel hay không, hãy kiểm tra thành viên của chính conversation đó.

Một quy trình gửi thông báo có thể thực hiện theo thứ tự:

1. Xác thực token và workspace bằng **auth.test**.
2. Xác định channel đích bằng channel ID đã cấu hình.
3. Kiểm tra bot có quyền truy cập channel theo loại conversation và scope hiện có.
4. Gửi tin nhắn bằng bot token.
5. Lưu channel ID, timestamp Slack trả về và kết quả gửi để hỗ trợ truy vết.

Không nên gọi API liệt kê thành viên trước mọi thông báo nếu không cần thiết. Có thể kiểm tra khi cấu hình channel, khi khởi động, hoặc khi Slack trả về lỗi quyền truy cập. Cách này giảm số request và tránh tạo tải không cần thiết lên Slack API.

## 5. Đọc danh tính từ message event

Khi ứng dụng nhận sự kiện Slack, payload message có thể chứa một số trường giúp xác định nguồn gửi:

| Trường | Ý nghĩa |
|---|---|
| **user** | User ID của người gửi; với bot message, trường này có thể là user ID của bot user |
| **bot_id** | Bot ID của bot gửi tin |
| **app_id** | App ID liên quan đến message |
| **channel** | Channel chứa message |
| **ts** | Timestamp định danh message |
| **thread_ts** | Timestamp của message cha nếu message thuộc thread |
| **subtype** | Loại message đặc biệt, nếu có |

Ví dụ minh họa một message do bot gửi:

~~~json
{
  "type": "message",
  "user": "U012ABCDEF",
  "bot_id": "B012ABCDEF",
  "app_id": "A012ABCDEF",
  "channel": "C012ABCDEF",
  "ts": "1730000000.000100"
}
~~~

Payload thực tế thay đổi theo loại message và ngữ cảnh. Có message có **bot_id**, có message chỉ có **user**, và một số trường có thể không xuất hiện. Vì vậy:

- Không kết luận message là của người thật chỉ vì có trường **user**; bot user cũng có user ID.
- Không dùng **bot_id** như user ID.
- Không dựa vào **username** hoặc tên hiển thị để xác thực người gửi; tên có thể thay đổi và không phải định danh ổn định.
- Khi xử lý event, kiểm tra các trường định danh có mặt, loại event và ngữ cảnh app; xử lý trường thiếu một cách an toàn.
- Nếu cần xác định một người dùng cụ thể, dùng user ID và tra cứu hồ sơ qua API có scope phù hợp.

Với luồng thông báo nội bộ, nên lưu các định danh cần thiết như workspace ID, app ID, bot user ID, channel ID và message timestamp. Không cần lưu token hoặc toàn bộ payload chứa dữ liệu không phục vụ truy vết.

## 6. Mention thành viên và định tuyến thông báo

Khi cần nhắc một người trong thông báo, dùng user ID trong cú pháp mention của Slack, ví dụ **<@U012ABCDEF>**. Không ghép tên hiển thị vào nội dung với giả định Slack sẽ nhận diện đúng người. Hai thành viên có thể có tên giống nhau, và tên hiển thị có thể thay đổi.

Tương tự, nên dùng channel ID để định tuyến. Tên channel phục vụ con người đọc cấu hình, còn channel ID là định danh ổn định hơn cho request API. Có thể lưu cả tên và ID trong cấu hình để log dễ đọc, nhưng request gửi tin nên dùng ID.

Ví dụ một cấu hình định tuyến:

~~~yaml
slack:
  bot-token: "<giá trị được inject từ secret SLACK_BOT_TOKEN>"
  channels:
    production-alerts:
      id: "<channel ID của workspace production>"
    support:
      id: "<channel ID của workspace support>"
~~~

Trong ví dụ này, **production-alerts** và **support** là khóa cấu hình do ứng dụng quản lý. Giá trị ID thực tế cần lấy từ workspace Slack tương ứng. Không dùng tên channel làm giá trị thay thế cho ID khi gọi **chat.postMessage**.

Khi gửi cảnh báo vào thread, cần lưu timestamp của message gốc cùng channel ID. Một timestamp không đủ để định tuyến nếu hệ thống không biết channel chứa message đó. Nếu thread không còn phù hợp hoặc message cha không tồn tại, cần xử lý lỗi từ Slack và quyết định gửi thông báo mới theo chính sách của ứng dụng.

## 7. Bảo vệ credential và cấu hình danh tính

Bot token và Incoming Webhook URL đều là bí mật có thể cho phép gửi thông báo vào Slack. Cần lưu chúng trong secret manager hoặc biến môi trường được quản lý an toàn, giới hạn người có quyền đọc và xoay vòng khi bị lộ.

Một số nguyên tắc triển khai:

- Không commit token hoặc webhook URL vào Git.
- Không ghi credential vào log, exception message, metric label hoặc nội dung trả về cho client.
- Không đưa bot token xuống trình duyệt hoặc ứng dụng di động.
- Chỉ cấp OAuth scopes cần thiết cho chức năng đang triển khai.
- Tách cấu hình theo môi trường và workspace; không tái sử dụng channel ID của môi trường này cho môi trường khác.
- Đặt tên cấu hình thể hiện rõ principal, chẳng hạn **SLACK_BOT_TOKEN**, thay vì tên chung như **SLACK_TOKEN**.
- Khi thay app hoặc cài lại app, xác minh lại token, bot user ID và channel membership.

Tên và ảnh đại diện của bot nên được cấu hình rõ trong Slack app để người nhận nhận ra nguồn thông báo. Không nên dùng danh tính cá nhân của nhân viên để làm cho cảnh báo tự động trông như tin nhắn do người đó trực tiếp gửi.

## 8. Lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| **auth.test** thành công nhưng gửi channel thất bại | Token hợp lệ nhưng bot thiếu quyền hoặc không thuộc channel | Kiểm tra channel ID, loại channel, membership và OAuth scopes |
| Tin nhắn hiển thị dưới tên một cá nhân | Ứng dụng đang dùng user token | Kiểm tra token được truyền vào Slack SDK và kết quả **auth.test** |
| Bot không gửi được vào channel riêng tư | Bot chưa được mời vào channel hoặc thiếu quyền liên quan | Mời bot vào channel và kiểm tra quyền truy cập |
| Gửi được channel này nhưng không gửi được channel khác | Quyền thành viên hoặc cấu hình định tuyến khác nhau | Xác minh từng channel ID và membership |
| Mention không nhận diện đúng người | Dùng tên hiển thị thay cho user ID | Dùng cú pháp mention với user ID |
| Thread reply xuất hiện thành message mới | Thiếu hoặc dùng sai **thread_ts** | Kiểm tra timestamp message cha và channel tương ứng |
| Log ghi bot ID nhưng API yêu cầu user ID | Nhầm hai loại định danh | Dùng **user_id** cho thao tác yêu cầu user ID; giữ **bot_id** cho nhận diện bot |

Khi kiểm thử tích hợp, nên dùng một channel thử nghiệm và xác nhận tối thiểu các điểm sau:

1. **auth.test** trả về đúng workspace và bot user dự kiến.
2. Tin nhắn gửi bằng bot token hiển thị đúng tên và ảnh đại diện của bot.
3. Bot có thể gửi vào channel công khai hoặc riêng tư theo đúng quyền đã cấu hình.
4. Tin nhắn thread được gắn vào đúng message cha.
5. Mention dùng đúng user ID và hiển thị đúng thành viên.
6. Khi dùng nhầm user token hoặc token thuộc workspace khác, hệ thống phát hiện được qua bước xác minh danh tính.
7. Log hỗ trợ truy vết bằng workspace ID, channel ID và timestamp nhưng không làm lộ credential.

Một bài kiểm thử hữu ích là so sánh hai lần gửi trong môi trường thử nghiệm: lần đầu dùng bot token, lần thứ hai dùng user token đã được cấp quyền cho mục đích kiểm thử. Quan sát danh tính hiển thị để xác nhận hệ thống đang dùng đúng principal. Không thực hiện thử nghiệm này trên channel thông báo sản xuất.

## 9. Quy tắc thiết kế cần giữ nhất quán

Đối với hệ thống cảnh báo và thông báo tự động, hãy chọn bot user làm danh tính gửi mặc định. Dùng Incoming Webhook khi channel đích cố định và nhu cầu chủ yếu là gửi nội dung. Dùng Web API với bot token khi cần chọn channel, gửi vào thread, tra cứu conversation hoặc phối hợp nhiều thao tác Slack.

Luôn xác minh token bằng **auth.test**, kiểm tra quyền truy cập channel theo từng conversation, và dùng user ID/channel ID/timestamp do Slack cung cấp. Người cài app, bot user, thành viên workspace và thành viên channel là những vai trò khác nhau; mô hình hóa đúng các vai trò này giúp thông báo đến đúng nơi, dưới đúng danh tính và có thể truy vết khi xảy ra lỗi.

Block Kit chỉ định dạng nội dung. Slack SDK chỉ hỗ trợ gọi API. Danh tính thực tế vẫn đến từ credential được sử dụng và cấu hình app trong workspace.
