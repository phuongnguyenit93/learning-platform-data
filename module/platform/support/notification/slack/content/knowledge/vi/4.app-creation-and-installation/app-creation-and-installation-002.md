# Tạo Slack app bằng cấu hình trực tiếp hoặc App Manifest

Để ứng dụng Java/Spring gửi thông báo qua Slack, trước tiên cần tạo một **Slack app**, cấu hình danh tính bot và cấp đúng quyền cho cách gửi dự kiến. Slack app là đơn vị chứa cấu hình tích hợp; bot user là danh tính đại diện cho app trong workspace; bot token và Incoming Webhook URL là hai loại credential riêng được tạo hoặc cấp trong quá trình cài đặt.

Có hai cách phổ biến để cấu hình app:

- **Cấu hình trực tiếp trên Slack API Dashboard**: thao tác từng tính năng trong giao diện. Cách này dễ quan sát và phù hợp khi tạo app thử nghiệm hoặc app đơn giản.
- **App Manifest**: mô tả cấu hình app bằng YAML hoặc JSON. Cách này phù hợp khi cần lưu cấu hình trong Git, xem lại thay đổi và tái tạo app nhất quán giữa các môi trường.

Dù chọn cách nào, app vẫn cần được cài vào workspace và được cấp quyền. Việc tạo cấu hình chưa tự động tạo ra một bot token có thể dùng trong ứng dụng Java.

## 1. Chuẩn bị trước khi tạo app

Trước khi mở Slack API Dashboard, xác định workspace sẽ nhận thông báo và môi trường sử dụng app. Người tạo cần có quyền tạo hoặc cài app theo chính sách của workspace. Một số workspace doanh nghiệp yêu cầu quản trị viên phê duyệt app hoặc thay đổi OAuth scopes.

Làm rõ nhu cầu gửi tin ngay từ đầu:

| Nhu cầu | Cấu hình cần có |
|---|---|
| Gửi thông báo tự động bằng bot | Bot user và bot token |
| Gửi tin qua Web API chat.postMessage | Bot token cùng scope chat:write |
| Gửi một chiều tới channel đã chọn | Incoming Webhooks được bật và webhook URL cho channel đó |
| Gửi tới nhiều channel hoặc channel được chọn theo cấu hình | Web API với bot token; bot cần quyền truy cập từng channel |
| Gửi thông báo vào thread | Web API hoặc Incoming Webhook với timestamp của message cha theo khả năng của endpoint |
| Nhận sự kiện hoặc xử lý tương tác từ Slack | Event Subscriptions hoặc Interactivity và một endpoint nhận request phù hợp |

Một app có thể bật cả Incoming Webhooks và Web API. Tuy nhiên, chỉ bật tính năng không đồng nghĩa app đã có đầy đủ quyền hoặc đã được cài đặt vào workspace.

Nên tạo app thử nghiệm riêng cho môi trường phát triển. Khi triển khai thật, có thể dùng app riêng cho production để tách token, channel và quyền truy cập. Việc tách môi trường giúp tránh gửi nhầm thông báo thử nghiệm vào channel vận hành.

## 2. Tạo app bằng cấu hình trực tiếp

### 2.1. Tạo Slack app mới

1. Mở Slack API Dashboard tại https://api.slack.com/apps.
2. Chọn **Create New App**.
3. Chọn **From scratch**.
4. Nhập tên app dễ nhận biết, ví dụ **Spring Support Notifier**.
5. Chọn workspace dùng để phát triển hoặc cài app.
6. Xác nhận tạo app.

Tên app là tên tích hợp hiển thị trong Slack. Nên chọn tên thể hiện mục đích, chẳng hạn **Production Alerts** hoặc **Support Notifications**, để người nhận nhận ra nguồn thông báo.

Việc chọn workspace ở bước tạo app xác định workspace phát triển ban đầu. App có thể được phân phối hoặc cài ở workspace khác tùy cấu hình phân phối và chính sách tổ chức. Không giả định app tạo trong workspace thử nghiệm đã tự động được cài vào workspace production.

### 2.2. Cấu hình bot user

Trong phần cấu hình app, mở khu vực **App Home** hoặc phần thiết lập bot user tương ứng với giao diện hiện tại của Slack. Bật hoặc cấu hình bot user và đặt tên hiển thị dễ nhận diện.

Ví dụ:

- Tên app: **Spring Support Notifier**
- Tên bot hiển thị: **Support Notifier**
- Mục đích: gửi cảnh báo và thông báo hỗ trợ tự động

Bot user là danh tính gửi tin khi sử dụng bot token. Người tạo app, người cài app và bot user là những vai trò khác nhau. Người cài app cấp quyền cho app; bot user là principal mà ứng dụng Java sử dụng khi gọi Web API bằng bot token.

Tên và ảnh đại diện nên phản ánh nguồn thông báo. Tránh đặt bot giống tên một nhân viên để người nhận không hiểu nhầm cảnh báo tự động là tin nhắn do cá nhân đó gửi.

### 2.3. Bật Incoming Webhooks nếu cần

Nếu hệ thống có nhu cầu gửi qua webhook:

1. Trong trang app, mở mục **Incoming Webhooks**.
2. Bật **Activate Incoming Webhooks**.
3. Lưu thay đổi.
4. Cài app vào workspace nếu app chưa được cài.
5. Chọn **Add New Webhook to Workspace**.
6. Chọn channel nhận thông báo và xác nhận quyền truy cập.
7. Sao chép webhook URL Slack cấp.

Mỗi webhook được liên kết với app và channel đã chọn. Một URL webhook là credential bí mật có quyền gửi tin vào đích được cấu hình. Không đưa URL này vào Git, mã nguồn, log, ảnh chụp màn hình hoặc ticket công khai.

Webhook URL khác bot token:

- Webhook URL được dùng làm đích HTTP POST cho Incoming Webhooks.
- Bot token được dùng để xác thực các phương thức Web API như chat.postMessage.
- Không truyền webhook URL vào Slack SDK như thể đó là bot token.
- Không dùng bot token thay cho URL webhook trong request Incoming Webhooks.

Nếu cần định tuyến tới nhiều channel theo dữ liệu nghiệp vụ, Web API thường phù hợp hơn. Với webhook, có thể tạo các webhook cho những channel đã chọn và lưu chúng dưới tên cấu hình riêng, nhưng ứng dụng phải quản lý từng URL tương ứng.

### 2.4. Cấp OAuth bot scopes

Mở **OAuth & Permissions** và thêm các quyền trong phần **Bot Token Scopes** theo chức năng thực tế.

Với ứng dụng chỉ gửi thông báo bằng Web API, scope thường cần là:

- **chat:write**: cho phép bot gửi tin nhắn.

Có thể cân nhắc **chat:write.public** khi app cần gửi vào channel công khai mà bot chưa tham gia. Quyền này không cho phép bot gửi vào channel riêng tư mà bot chưa được mời. Trong đa số hệ thống, mời bot vào channel đích là cách kiểm soát quyền rõ ràng hơn.

Nếu ứng dụng cần đọc thông tin channel, user hoặc nhận event, phải xác định scope bổ sung theo API và event cụ thể. Không thêm hàng loạt quyền dự phòng. Quyền rộng làm tăng phạm vi ảnh hưởng nếu token bị lộ và khiến người cài app khó đánh giá yêu cầu cấp quyền.

Các bot scopes khác với user scopes. Với hệ thống gửi cảnh báo dưới danh tính bot, cấu hình quyền trong phần bot scopes và dùng bot token sau khi cài đặt.

### 2.5. Cài app vào workspace

Sau khi cấu hình bot user và scopes:

1. Mở **OAuth & Permissions**.
2. Chọn **Install to Workspace** hoặc **Reinstall to Workspace**.
3. Đọc danh sách quyền Slack yêu cầu.
4. Chọn workspace đúng và xác nhận **Allow**.
5. Sau khi cài đặt, lấy bot token trong khu vực **OAuth Tokens for Your Workspace**.

Bot token thường có tiền tố **xoxb-**. Token này đại diện cho bot user của app trong workspace đã cài đặt. Lưu token vào secret manager hoặc biến môi trường của dịch vụ Java/Spring.

Khi thay đổi scopes, app thường cần được cài đặt lại để workspace cấp quyền mới. Sau khi cài lại, kiểm tra token và quyền đã được cập nhật đúng. Không giả định việc lưu thay đổi trên Dashboard tự động áp dụng quyền mới cho lần cài đặt đang tồn tại.

### 2.6. Thêm bot vào channel

Cài app vào workspace không đồng nghĩa bot đã tham gia mọi channel. Với channel mà bot cần gửi tin, hãy mời bot vào channel theo chính sách workspace, ví dụ dùng lệnh Slack:

~~~text
/invite @support-notifier
~~~

Tên mention trong ví dụ là minh họa; hãy nhập lệnh /invite rồi chọn đúng bot user từ danh sách gợi ý của Slack. Trong channel riêng tư, người mời cần có quyền phù hợp và bot phải được thêm vào channel. Nếu bot chưa tham gia, request gửi tin có thể thất bại dù bot token vẫn hợp lệ.

Với **chat:write.public**, bot có thể gửi tới channel công khai mà chưa tham gia khi app được cấp scope đó. Quyền này không thay thế quyền truy cập channel riêng tư và không nên được thêm chỉ để tránh quản lý membership.

## 3. Tạo app bằng App Manifest

App Manifest là bản mô tả cấu hình app bằng YAML hoặc JSON. Thay vì mở từng trang cấu hình để bật tính năng và thêm scope, người phát triển khai báo các phần cần thiết trong một tài liệu có cấu trúc.

Cách làm tổng quát:

1. Mở Slack API Dashboard và chọn **Create New App**.
2. Chọn **From an app manifest** nếu tạo app mới, hoặc mở phần **App Manifest** của app hiện có.
3. Chọn workspace phát triển khi Slack yêu cầu.
4. Chọn định dạng YAML hoặc JSON.
5. Dán manifest và kiểm tra lỗi xác thực.
6. Tạo app hoặc áp dụng thay đổi manifest.
7. Cài app vào workspace và cấp quyền theo yêu cầu.

Manifest mô tả cấu hình app; bước cài đặt và cấp quyền vẫn là một thao tác riêng. Không thể lấy bot token chỉ bằng cách lưu một file YAML.

### 3.1. Manifest mẫu cho app thông báo

Ví dụ sau khai báo bot user, quyền gửi tin qua Web API và bật Incoming Webhooks:

~~~yaml
_metadata:
  major_version: 1
  minor_version: 1

display_information:
  name: Spring Support Notifier
  description: Sends support and service notifications

features:
  bot_user:
    display_name: Support Notifier
    always_online: false
  incoming_webhooks:
    incoming_webhooks_enabled: true

oauth_config:
  scopes:
    bot:
      - chat:write
      - incoming-webhook

settings:
  org_deploy_enabled: false
  socket_mode_enabled: false
  token_rotation_enabled: false
~~~

Các phần chính:

| Trường | Ý nghĩa |
|---|---|
| _metadata | Phiên bản cấu trúc manifest |
| display_information | Tên và mô tả hiển thị của app |
| features.bot_user | Khai báo bot user và tên hiển thị |
| features.incoming_webhooks | Bật khả năng tạo Incoming Webhooks |
| oauth_config.scopes.bot | Danh sách OAuth scopes của bot; chat:write dùng cho Web API và incoming-webhook dùng cho Incoming Webhooks |
| settings.org_deploy_enabled | Cấu hình phân phối app ở cấp tổ chức |
| settings.socket_mode_enabled | Bật hoặc tắt Socket Mode |
| settings.token_rotation_enabled | Cấu hình xoay vòng token |

Manifest mẫu khai báo **chat:write** cho luồng gửi qua Web API và **incoming-webhook** cho Incoming Webhooks. Nếu app chỉ dùng một cơ chế, chỉ yêu cầu scope tương ứng và cấu hình tính năng cần thiết. Nếu app dùng cả hai cách, giữ các cấu hình tương ứng và quản lý hai loại credential riêng.

Không khai báo token, webhook URL, channel ID bí mật hoặc giá trị secret trong manifest. Manifest có thể được commit vào repository; credential phải được cấp và lưu ở hệ thống quản lý bí mật.

### 3.2. Khi nào cần Event Subscriptions và Interactivity?

Một ứng dụng chỉ gửi thông báo chủ động thường không cần đăng ký event. Chỉ bật Event Subscriptions khi app phải nhận sự kiện Slack, ví dụ cần biết một thành viên gửi message hoặc một channel thay đổi.

Tương tự, chỉ bật Interactivity khi nội dung Block Kit có nút, menu hoặc thành phần tương tác cần gửi action về backend. Khi bật các tính năng này, cần cấu hình Request URL HTTPS có thể được Slack truy cập và triển khai endpoint xử lý request phù hợp.

Ví dụ, một bot chỉ gửi cảnh báo triển khai qua **chat.postMessage** không cần đăng ký **message.channels** chỉ để gửi tin. Thêm event không liên quan làm tăng quyền và công việc vận hành.

Nếu sử dụng Socket Mode, app kết nối qua WebSocket và cần cấu hình app-level token với scope phù hợp. Socket Mode là một lựa chọn nhận event, không phải điều kiện bắt buộc để gửi thông báo qua Web API hoặc Incoming Webhooks.

## 4. Cấu hình ứng dụng Java/Spring sau khi cài app

Sau khi cài app, đưa bot token vào môi trường chạy dịch vụ. Ví dụ cấu hình Spring Boot:

~~~yaml
slack:
  bot-token: "<SLACK_BOT_TOKEN>"
  channels:
    support: "<SLACK_SUPPORT_CHANNEL_ID>"
    production-alerts: "<SLACK_PRODUCTION_ALERTS_CHANNEL_ID>"
~~~

Trong môi trường triển khai, các biến trên cần được cấp từ secret manager hoặc cơ chế quản lý cấu hình an toàn. Không đặt token thật trong file YAML được commit vào Git.

Nếu dùng Incoming Webhooks, có thể quản lý URL riêng theo channel:

~~~yaml
slack:
  webhooks:
    support: "<SLACK_SUPPORT_WEBHOOK_URL>"
    production-alerts: "<SLACK_PRODUCTION_WEBHOOK_URL>"
~~~

Không cần cấu hình cả bot token lẫn webhook URL nếu ứng dụng chỉ sử dụng một cơ chế. Khi dùng cả hai, đặt tên rõ ràng để tránh truyền nhầm credential vào client hoặc HTTP request.

Với Web API, khởi tạo Slack SDK bằng bot token. Với Incoming Webhooks, gửi HTTP POST đến URL webhook. Cả hai đều cần xử lý lỗi gửi và bảo vệ credential; app được tạo thành công không đảm bảo mọi request đều được chấp nhận.

## 5. Xác nhận app đã sẵn sàng

Sau khi tạo và cài đặt, kiểm tra theo thứ tự sau:

1. **Đúng app và workspace**: tên app, workspace cài đặt và môi trường phải khớp cấu hình dịch vụ.
2. **Bot user tồn tại**: xác nhận tên hiển thị của bot và bot đã được cài trong workspace.
3. **Token hợp lệ**: gọi **auth.test** bằng bot token để xác minh workspace và danh tính principal.
4. **Đủ scope**: xác nhận bot token có **chat:write** nếu dùng **chat.postMessage**.
5. **Đúng channel membership**: bot đã được mời vào channel cần gửi, đặc biệt với channel riêng tư.
6. **Webhook hoạt động**: nếu dùng Incoming Webhooks, kiểm tra URL đã được tạo cho đúng channel và gửi một thông báo thử nghiệm.
7. **Không lộ credential**: log không chứa bot token hoặc webhook URL.

Có thể ghi nhận các thông tin không bí mật sau để hỗ trợ vận hành:

| Thông tin | Mục đích |
|---|---|
| App ID | Nhận diện Slack app |
| Workspace ID | Xác định workspace cài đặt |
| Bot user ID | Nhận diện danh tính bot |
| Channel ID | Định tuyến thông báo |
| Tên môi trường | Phân biệt development, staging và production |
| Danh sách scopes đã cấp | Đối chiếu quyền cần thiết |

Không ghi token hoặc webhook URL vào bảng kiểm tra này. Nếu credential bị lộ, cần thu hồi hoặc xoay vòng theo cơ chế của Slack và cập nhật secret trong môi trường triển khai.

## 6. Lỗi thường gặp khi tạo và cài app

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tạo hoặc cài được app | Workspace giới hạn quyền tạo/cài app | Nhờ quản trị viên phê duyệt hoặc cấp quyền theo quy trình |
| App có bot user nhưng không gửi được tin | Chưa cấp chat:write, dùng nhầm token hoặc app chưa được cài lại | Kiểm tra bot scopes, token và trạng thái cài đặt |
| Token hợp lệ nhưng gửi vào channel thất bại | Bot chưa tham gia channel hoặc channel ID sai | Kiểm tra membership và channel ID |
| Không thấy bot trong channel | App đã cài vào workspace nhưng bot chưa được mời vào channel | Mời bot vào channel cần gửi |
| Incoming Webhook không xuất hiện | Chưa bật tính năng hoặc chưa thêm webhook vào workspace | Bật Incoming Webhooks và hoàn tất bước Add New Webhook to Workspace |
| Webhook gửi vào sai channel | Chọn nhầm channel khi tạo webhook hoặc dùng nhầm URL | Đối chiếu URL với cấu hình channel và tạo lại webhook đúng đích |
| Thay scope nhưng quyền không thay đổi | Chưa cài đặt lại app | Reinstall app và xác nhận quyền được cấp |
| Manifest bị từ chối | Sai cấu trúc, tên trường hoặc giá trị không được hỗ trợ | Đọc lỗi xác thực của Slack và sửa manifest theo schema |
| Bản thử nghiệm gửi vào production | Dùng chung app, token hoặc channel cấu hình giữa môi trường | Tách app/credential/channel theo môi trường |

Khi manifest bị lỗi, sửa theo thông báo xác thực của Slack. Không tự thêm trường không có trong schema chỉ vì một tính năng tương tự tồn tại trên Dashboard. Nếu thay đổi manifest làm thay đổi OAuth scopes, cần thực hiện lại bước cấp quyền bằng cài đặt hoặc cài đặt lại app.

## 7. Chọn cách cấu hình phù hợp

| Tiêu chí | Cấu hình trực tiếp | App Manifest |
|---|---|---|
| Cách thao tác | Bật/tắt và nhập từng mục trên Dashboard | Khai báo bằng YAML hoặc JSON |
| Phù hợp | App thử nghiệm, ít thay đổi, cần thao tác trực quan | App cần quản lý cấu hình theo phiên bản |
| Khả năng xem lại thay đổi | Dựa vào Dashboard và lịch sử thao tác | Có thể review bằng Git và pull request |
| Tái tạo môi trường | Cần lặp lại thao tác hoặc ghi chép | Có thể áp dụng cùng manifest cho môi trường khác |
| Kiểm tra cấu hình | Kiểm tra từng trang tính năng | Slack xác thực manifest trước khi áp dụng |
| Quản lý bí mật | Token và webhook vẫn phải lưu riêng | Manifest không chứa credential; secret vẫn quản lý riêng |

Với tích hợp Slack cho Java/Spring, App Manifest hữu ích khi nhóm cần tái tạo app hoặc review thay đổi scope. Cấu hình trực tiếp thuận tiện khi thử nghiệm và khám phá giao diện. Hai cách có thể được dùng bổ sung: tạo app bằng manifest rồi tiếp tục quản lý cài đặt, credential và channel trên Dashboard.

Dù chọn phương thức nào, hãy giữ một quy trình nhất quán: tạo app, cấu hình bot user và tính năng gửi, cấp scope tối thiểu, cài app vào đúng workspace, thêm bot vào channel cần thiết, rồi xác minh bằng một thông báo thử nghiệm. Sau các bước đó, dịch vụ Java/Spring mới có đủ thông tin để gửi cảnh báo dưới đúng danh tính và tới đúng nơi nhận.
