# Bot token, user token và app-level token có vai trò khác nhau

Slack có nhiều loại token vì một ứng dụng có thể thực hiện hành động dưới các danh tính khác nhau. **Bot token** đại diện cho bot user của Slack app; **user token** đại diện cho người dùng đã cấp quyền cho app; **app-level token** đại diện cho chính Slack app. Ba loại token này không thể thay thế tùy ý cho nhau.

Với hệ thống thông báo Java/Spring chạy nền, bot token thường là lựa chọn phù hợp để gửi message tới channel đã cấu hình. User token chỉ nên được dùng khi chức năng thực sự cần hành động trong ngữ cảnh của một người dùng. App-level token dành cho những API hoặc tính năng xác thực ở cấp ứng dụng, chẳng hạn mở kết nối Socket Mode; nó không phải credential để gọi **chat.postMessage**.

## 1. Nhìn nhanh ba loại token

| Loại token | Danh tính được đại diện | Prefix thường gặp | Trường hợp sử dụng |
|---|---|---|---|
| Bot token | Bot user thuộc Slack app | **xoxb-** | Gửi thông báo, thao tác được cấp quyền trong workspace |
| User token | Người dùng Slack đã ủy quyền cho app | **xoxp-** | Hành động cần ngữ cảnh và quyền của người dùng đó |
| App-level token | Chính Slack app | **xapp-** | API cấp ứng dụng, ví dụ xác thực kết nối Socket Mode |

Prefix giúp nhận diện sơ bộ loại token, nhưng không cho biết đầy đủ scope, workspace, thời hạn hoặc trạng thái thu hồi. Hãy kiểm tra token được cấp từ quy trình cài đặt và lưu metadata cần thiết trong hệ thống quản lý credential. Không đưa token thật vào tài liệu, log hoặc mã nguồn.

~~~mermaid
flowchart TB
    A["Slack app"] --> B["Bot token"]
    A --> C["User token"]
    A --> D["App-level token"]
    B --> E["Bot user trong workspace"]
    C --> F["Người dùng đã ủy quyền"]
    D --> G["Danh tính của app"]
    E --> H["chat.postMessage và API bot được cấp scope"]
    F --> I["API cần quyền/ngữ cảnh người dùng"]
    G --> J["API cấp ứng dụng, ví dụ Socket Mode"]
~~~

Điểm cần nhớ là token xác định **ai đang gọi API**, còn OAuth scope xác định **người đó được phép làm gì**. Có token hợp lệ chưa chắc gọi được một phương thức: token còn phải có scope phù hợp, thuộc đúng workspace và đáp ứng điều kiện truy cập tài nguyên.

## 2. Bot token: danh tính của bot user

Bot token được cấp khi Slack app được cài đặt vào workspace với bot user và các bot token scopes đã khai báo. Khi ứng dụng dùng token này để gọi Web API, Slack thực hiện hành động dưới danh tính bot. Người nhận sẽ thấy message đến từ bot/app đã cài, thay vì từ tài khoản cá nhân của lập trình viên.

Đây thường là lựa chọn đúng cho dịch vụ backend gửi cảnh báo tự động:

- Gửi message tới channel bằng **chat.postMessage**.
- Đăng message vào thread khi đã biết **thread_ts**.
- Thực hiện các thao tác khác mà bot có scope và quyền truy cập tương ứng.
- Hoạt động độc lập với việc một nhân viên cụ thể đang đăng nhập Slack hay không.

### Scope thường gặp

| Bot scope | Mục đích |
|---|---|
| **chat:write** | Gửi message bằng bot |
| **chat:write.public** | Cho phép bot gửi vào public channel mà bot chưa tham gia; chỉ cấp khi thật sự cần |
| **channels:read** | Đọc thông tin public channel trong phạm vi scope cho phép |
| **groups:read** | Đọc thông tin private channel mà bot có quyền truy cập |
| **users:read** | Đọc thông tin người dùng khi tính năng cần đến |

Không phải ứng dụng thông báo nào cũng cần các scope đọc channel hoặc người dùng. Nếu channel ID đã được cấu hình sẵn và bot đã được mời vào channel, một luồng gửi đơn giản có thể chỉ cần **chat:write**. Quyền đọc chỉ nên được thêm khi ứng dụng thực sự phải tra cứu tài nguyên.

### Bot phải có quyền truy cập channel

Scope cho phép gọi phương thức API không tự động đưa bot vào mọi channel. Với channel private, bot phải được mời vào channel. Với public channel, cách rõ ràng và dễ kiểm soát nhất vẫn là thêm bot vào channel đích. Nếu bot không có quyền truy cập, Slack có thể trả lỗi như **not_in_channel** hoặc **channel_not_found** tùy tình huống.

Không nên giải quyết lỗi quyền bằng cách cấp mọi scope có thể có. Hãy kiểm tra bot đã được cài vào đúng workspace, đã được mời vào đúng channel và token có đúng scope trước khi thay đổi quyền.

## 3. User token: danh tính của người dùng đã ủy quyền

User token được cấp trong OAuth flow khi một người dùng ủy quyền cho Slack app. Khi dùng token này, hành động API diễn ra trong ngữ cảnh của người dùng đó và chịu giới hạn từ quyền cũng như quan hệ thành viên của họ.

User token có thể phù hợp với chức năng cần thao tác thay mặt người dùng, chẳng hạn một quy trình quản lý cá nhân hoặc truy cập dữ liệu mà chỉ người dùng đó được phép xem. Tuy nhiên, nó tạo ra sự phụ thuộc vào danh tính cá nhân:

- Người dùng có thể rời workspace hoặc mất quyền truy cập channel.
- Người dùng có thể thu hồi quyền đã cấp cho app.
- Hành động được ghi nhận theo ngữ cảnh người dùng, không phải bot user.
- Việc thay người sở hữu tích hợp có thể đòi hỏi quy trình OAuth hoặc quản lý token mới.

Đối với cảnh báo hệ thống tự động, dùng user token của một nhân viên thường tạo phụ thuộc không cần thiết vào tài khoản cá nhân. Chỉ chọn user token khi yêu cầu sản phẩm thực sự cần hành động dưới danh tính người dùng và nhóm đã có quy trình quản lý vòng đời quyền đó.

### User scope và bot scope là hai nhóm riêng

Trong phần OAuth & Permissions của Slack app, bot token scopes và user token scopes được khai báo riêng. Việc thêm một scope vào nhóm bot không tự động cấp cùng quyền cho user token, và ngược lại. Khi thiết kế OAuth, hãy xác định loại danh tính mà từng tính năng cần trước, sau đó mới chọn scope tương ứng.

Không nên yêu cầu user token chỉ vì bot token đang gặp lỗi. Trước hết hãy xác định lỗi do scope, channel membership, workspace, cài đặt app hay loại token. Đổi sang token người dùng có thể thay đổi danh tính và phạm vi truy cập của tính năng, đồng thời tạo thêm trách nhiệm bảo vệ credential cá nhân.

## 4. App-level token: danh tính của Slack app

App-level token xác thực chính Slack app, không đại diện cho bot user hay một thành viên cụ thể. Token này được tạo trong phần cài đặt app-level token của Slack app và được cấp các scope cấp ứng dụng.

Một trường hợp sử dụng phổ biến là **Socket Mode**. Khi bật Socket Mode, ứng dụng backend có thể dùng app-level token với scope **connections:write** để mở kết nối WebSocket tới Slack và nhận sự kiện qua kết nối đó. App-level token xác thực việc mở kết nối; khi cần gọi Web API để gửi message, ứng dụng vẫn dùng bot token có scope phù hợp.

| Công việc | Token thường dùng |
|---|---|
| Gửi message bằng **chat.postMessage** | Bot token |
| Gửi message thay mặt người dùng theo chức năng được cấp quyền | User token |
| Mở kết nối Socket Mode | App-level token với **connections:write** |
| Gọi API yêu cầu danh tính app-level | App-level token theo tài liệu phương thức |

Không đặt app-level token vào cấu hình **bot-token**, cũng không dùng nó thay cho bot token trong header Authorization khi gọi **chat.postMessage**. Tên gọi “app-level” không có nghĩa token này có toàn quyền với mọi API của app; mỗi phương thức vẫn quy định loại token và scope được chấp nhận.

## 5. Chọn token cho hệ thống thông báo Java/Spring

Với một backend gửi cảnh báo tự động, kiến trúc phổ biến là:

1. Slack app được cài vào workspace đích.
2. Bot user được thêm vào các channel đã định tuyến.
3. Bot token có scope tối thiểu được lưu trong secret manager.
4. Spring service nạp token khi khởi động và tạo Slack API client.
5. Service gửi message bằng bot token; nếu dùng Socket Mode để nhận sự kiện, cấu hình app-level token riêng cho kết nối đó.

Không cần user token nếu ứng dụng chỉ gửi cảnh báo bằng bot. Cũng không cần app-level token nếu ứng dụng chỉ gọi Web API thông thường và không dùng tính năng yêu cầu token cấp ứng dụng.

Ví dụ cấu hình Spring cho luồng gửi bằng bot:

~~~yaml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    bot-token: ${SLACK_BOT_TOKEN:}
    channel-id: ${SLACK_CHANNEL_ID:}
~~~

Nếu ứng dụng bật Socket Mode, khai báo thêm app-level token bằng một thuộc tính riêng:

~~~yaml
slack:
  socket-mode:
    enabled: ${SLACK_SOCKET_MODE_ENABLED:false}
    app-token: ${SLACK_APP_TOKEN:}
~~~

Các ví dụ chỉ minh họa tên cấu hình. Không đặt giá trị token thật vào YAML được commit. Profile local/dev nên mặc định tắt tính năng gửi nếu chưa có credential và channel thử nghiệm. Production cần lấy secret từ hệ thống quản lý bí mật của môi trường triển khai.

Trong Java, có thể tạo Slack MethodsClient từ bot token đã được inject qua cấu hình:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
~~~

Ví dụ giả định **SlackProperties** đã được bind bằng **@ConfigurationProperties** và ứng dụng chỉ tạo client khi cấu hình Slack được bật, có token hợp lệ. Với nhiều workspace, không nên dùng một bean chứa một token cố định cho tất cả tenant; cần tra credential theo installation/workspace đã xác thực.

## 6. OAuth scopes quyết định quyền, không phải tên token

OAuth scope là quyền cụ thể được Slack app yêu cầu và người cài đặt chấp thuận. Khi app được cài, Slack cấp token gắn với tập quyền đó. Token có thể đúng loại nhưng vẫn bị từ chối nếu thiếu scope cần thiết.

Ví dụ:

- Bot token có **chat:write** có thể gửi message theo quyền của bot.
- Bot token không có scope đọc channel thì không thể dùng API đọc danh sách channel chỉ bằng cách đổi endpoint.
- App-level token có **connections:write** có thể mở kết nối Socket Mode; scope này không cấp quyền gửi message bằng **chat.postMessage**.
- User token có một tập user scopes sẽ hoạt động trong ngữ cảnh người dùng đã ủy quyền; bot scopes không tự động áp dụng cho nó.

Một quy trình chọn scope nên bắt đầu từ phương thức API cần gọi. Đọc tài liệu phương thức Slack để xác định token type được chấp nhận và scope bắt buộc, sau đó cấp đúng quyền. Không suy luận scope chỉ từ tên tính năng hoặc prefix token.

### Khi thay đổi scope

Nếu thêm hoặc bớt OAuth scope, cần triển khai lại quy trình cài đặt/ủy quyền theo yêu cầu của Slack để workspace chấp thuận quyền mới và token được cấp có quyền tương ứng. Việc chỉ sửa danh sách scope trong cấu hình app không tự động thay đổi quyền của token đã cấp trước đó.

Sau khi thay đổi quyền:

1. Kiểm tra Slack app đã lưu cấu hình scope mới.
2. Reinstall hoặc chạy lại OAuth flow theo quy trình của workspace.
3. Cập nhật token mới vào secret manager nếu Slack cấp token mới.
4. Kiểm tra lại bot membership và quyền truy cập channel.
5. Gửi một message thử trong channel phát triển.

Không gửi token cũ vào log để so sánh. Theo dõi phiên bản credential bằng metadata không nhạy cảm như workspace ID, app ID, thời điểm cấp và trạng thái cài đặt.

## 7. Token theo workspace và quy trình cài đặt

Một Slack app có thể được cài đặt vào nhiều workspace. Mỗi installation có thể có token và tập quyền riêng. Do đó, hệ thống đa workspace cần lưu credential gắn với đúng installation, thay vì giả định một bot token dùng chung cho mọi workspace.

Metadata nên được quản lý cùng token gồm:

- App ID để nhận diện Slack app.
- Workspace/team ID để xác định installation.
- Loại token: bot, user hay app-level.
- Danh tính người dùng nếu đó là user token và nghiệp vụ cần biết người ủy quyền.
- Scope đã được cấp.
- Thời điểm cấp, thời hạn nếu có và trạng thái thu hồi.

Không lưu metadata nhạy cảm vượt nhu cầu. Token phải được mã hóa khi lưu và chỉ service cần thiết mới được quyền đọc. Khi nhận sự kiện Slack, xác minh workspace/installation trước khi chọn credential gửi phản hồi; không chọn token chỉ dựa trên channel name do request cung cấp.

## 8. Token rotation, hết hạn và thu hồi

Không phải mọi token Slack đều có cùng vòng đời. Tùy cấu hình ứng dụng và chính sách token rotation, token có thể là loại dài hạn hoặc có thời hạn và cần refresh. Khi bật token rotation, Slack cung cấp access token và refresh token theo quy trình OAuth; access token có thời hạn, còn refresh token phải được bảo vệ và sử dụng theo đúng quy trình đổi token. Refresh token có thể được luân chuyển sau khi dùng, vì vậy phải lưu token mới một cách an toàn trước khi bỏ token cũ theo đúng quy trình.

Thiết kế vòng đời token cần tính đến:

- Thời hạn access token nếu rotation được bật.
- Việc làm mới token trước khi hết hạn và xử lý lỗi refresh.
- Cập nhật credential an toàn khi refresh token thay đổi.
- Thu hồi token khi app bị gỡ, người dùng thu hồi quyền hoặc credential có nguy cơ bị lộ.
- Cảnh báo vận hành khi token không còn hợp lệ hoặc sắp hết hạn.

Không coi lỗi xác thực là lỗi tạm thời để retry liên tục. Khi nhận lỗi như **invalid_auth** hoặc **token_revoked**, dừng tuyến gửi tương ứng, ghi nhận installation bị lỗi và yêu cầu quy trình cấp lại/ủy quyền phù hợp. Retry một token đã bị thu hồi không khôi phục được quyền.

## 9. Bảo vệ token trong ứng dụng

Bot token, user token, app-level token và refresh token đều phải được xem là secret. Bất kỳ ai lấy được token đều có thể thử thực hiện các hành động trong phạm vi token đó.

Các nguyên tắc bảo vệ:

- Lưu trong secret manager hoặc kho bí mật được nền tảng triển khai hỗ trợ.
- Chỉ cấp quyền đọc secret cho service hoặc workload cần dùng.
- Không commit token vào Git, Docker image, file mẫu, notebook hoặc tài liệu.
- Không ghi token vào log, exception, trace, metric label hay thông báo Slack.
- Không truyền token qua query string hoặc tham số URL.
- Tách credential theo môi trường và theo workspace installation.
- Xoay vòng hoặc thu hồi ngay khi token bị lộ hoặc không còn cần thiết.

Trong Spring, cấu hình chỉ nên tham chiếu tới biến môi trường hoặc secret được inject:

~~~yaml
notifications:
  slack:
    bot-token: ${SLACK_BOT_TOKEN:}
~~~

Không in toàn bộ **SlackProperties** khi debug vì object này có thể chứa secret. Nếu cần kiểm tra cấu hình, chỉ ghi nhận trạng thái đã có/thiếu token, workspace ID đã làm sạch và loại credential; tuyệt đối không ghi giá trị token.

## 10. Lỗi thường gặp khi chọn token hoặc scope

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| **invalid_auth** | Token sai, hết hiệu lực hoặc bị thu hồi | Xác nhận secret đang nạp, installation và trạng thái token |
| **missing_scope** | Token không có scope mà phương thức yêu cầu | Đối chiếu API method với bot/user/app scopes rồi cài lại app |
| **not_in_channel** | Bot chưa tham gia channel đích | Mời bot vào channel và xác minh channel ID |
| **channel_not_found** | Sai workspace/channel ID hoặc bot không thấy channel | Kiểm tra installation, channel ID và membership |
| Gọi **chat.postMessage** bằng app-level token thất bại | Đang dùng sai loại token cho Web API method | Dùng bot token hoặc user token được phương thức hỗ trợ |
| Token hoạt động ở dev nhưng lỗi ở staging | Credential hoặc installation không thuộc workspace staging | Kiểm tra workspace/team ID và secret theo môi trường |

Slack có thể trả HTTP status và mã lỗi API khác nhau tùy endpoint. Với Web API, kiểm tra cả response body, đặc biệt trường **ok** và **error**; không chỉ dựa vào HTTP 200. Không đưa nguyên response có thể chứa dữ liệu nhạy cảm vào log mà chưa làm sạch.

## 11. Kiểm thử và vận hành quyền truy cập

Kiểm thử token nên tập trung vào hành vi và quyền, không in giá trị secret:

1. Bot token có **chat:write** gửi được message thử tới channel mà bot đã tham gia.
2. Bot token thiếu scope cần thiết nhận lỗi quyền phù hợp và không retry vô hạn.
3. Bot chưa được mời vào channel private không thể gửi tới channel đó; sau khi được mời, luồng gửi hoạt động.
4. User token thực hiện đúng chức năng yêu cầu ngữ cảnh người dùng; không bị dùng nhầm trong worker gửi cảnh báo.
5. App-level token mở được Socket Mode khi app đã bật tính năng và token có **connections:write**.
6. App-level token không được dùng làm bot token cho **chat.postMessage**.
7. Credential của dev không được nạp trong profile staging hoặc production.
8. Token bị thu hồi hoặc hết hạn được đánh dấu lỗi và kích hoạt quy trình cấp lại thay vì retry liên tục.
9. Log, trace và exception không chứa access token, refresh token hoặc webhook URL.

Trong môi trường phát triển, dùng workspace và channel thử nghiệm. Không kiểm thử scope bằng cách cấp quyền rộng trên workspace production. Sau khi kiểm tra xong, thu hồi credential tạm thời và xóa chúng khỏi cấu hình local theo chính sách nhóm.

## 12. Checklist chọn và quản lý token

- [ ] Đã xác định hành động cần thực hiện dưới danh tính bot, user hay app.
- [ ] Dùng bot token cho luồng gửi thông báo backend thông thường.
- [ ] Chỉ dùng user token khi tính năng cần ngữ cảnh người dùng.
- [ ] Chỉ dùng app-level token cho API cấp ứng dụng như Socket Mode.
- [ ] Đã xác định token type và OAuth scope được phương thức API chấp nhận.
- [ ] Đã cấp scope tối thiểu và cài lại app khi thay đổi quyền.
- [ ] Bot đã được mời vào channel đích phù hợp.
- [ ] Credential được lưu riêng theo môi trường và workspace installation.
- [ ] Đã xác định quy trình rotation, refresh và thu hồi token.
- [ ] Không có token trong source code, log, trace hoặc tài liệu.

Chọn đúng loại token giúp Slack ghi nhận hành động dưới đúng danh tính, còn cấp đúng scope và quản lý vòng đời credential giúp hệ thống thông báo hoạt động ổn định mà không mở rộng quyền vượt nhu cầu.
