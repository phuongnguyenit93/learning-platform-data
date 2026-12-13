# Chuẩn bị workspace và channel dành cho môi trường phát triển

Trước khi tạo Slack app hoặc cấu hình Incoming Webhooks, hãy chuẩn bị một workspace và các channel dành riêng cho việc phát triển, thử nghiệm thông báo. Mục tiêu là có nơi gửi thử an toàn, biết rõ ai sẽ nhìn thấy message và bảo đảm thông báo từ máy phát triển không đi nhầm vào channel vận hành production.

Với ứng dụng Java/Spring, workspace và channel là một phần của cấu hình môi trường. Nếu chuẩn bị đúng ngay từ đầu, nhóm có thể kiểm tra luồng gửi, quyền truy cập và định tuyến mà không làm phiền người trực vận hành hoặc tiết lộ dữ liệu thật.

## 1. Phân biệt workspace, Slack app và channel

Ba khái niệm này có vai trò khác nhau:

- **Workspace** là không gian làm việc Slack của một tổ chức hoặc nhóm. Thành viên, chính sách quản trị và các ứng dụng được cài đặt thuộc phạm vi workspace.
- **Slack app** là ứng dụng tích hợp được tạo trong Slack API. App có thể khai báo Incoming Webhooks, bot user, OAuth scopes và các tính năng như interactivity.
- **Channel** là nơi các thành viên trao đổi và nhận thông báo trong workspace. Channel có thể công khai với thành viên workspace hoặc riêng tư theo danh sách thành viên được mời.

Một Slack app được cài đặt vào workspace và có thể được cấp quyền truy cập các channel phù hợp. Incoming Webhook được cấu hình cho một channel đích cụ thể. Với Web API, ứng dụng thường truyền channel ID trong từng lần gọi API.

~~~mermaid
flowchart TB
    W["Workspace phát triển"]
    W --> A["Slack app dành cho dev"]
    W --> C1["#dev-notification-test"]
    W --> C2["#dev-platform-alerts"]
    A --> H["Incoming Webhook gắn với channel"]
    A --> B["Bot token và OAuth scopes"]
    H --> C1
    B --> C2
~~~

Không nên xem tên workspace hoặc tên channel là thông tin xác thực. Token và webhook URL là bí mật riêng của ứng dụng; channel ID là định danh đích nhận được cấu hình cho bộ gửi.

## 2. Chọn workspace phát triển

### Ưu tiên workspace sandbox

Tốt nhất là dùng workspace sandbox hoặc workspace thử nghiệm được tổ chức cho phép. Workspace riêng giúp cô lập thành viên, app, channel và thông báo thử nghiệm khỏi hoạt động hằng ngày.

Nếu tổ chức không cho phép tạo workspace mới, hãy hỏi workspace owner hoặc Slack admin về workspace phát triển được phê duyệt. Không tự cài app vào workspace production khi chưa rõ chính sách quản trị, quyền tạo app và quy trình phê duyệt.

Nếu bắt buộc dùng chung workspace với production, tạo channel dev riêng, dùng Slack app và credential dành riêng cho dev, đồng thời giới hạn thành viên của channel theo nhóm phát triển. Cách này giảm nguy cơ gửi nhầm nhưng vẫn có rủi ro do các channel cùng nằm trong một workspace.

### Tách biệt theo môi trường

Mỗi môi trường nên có đích nhận và credential riêng. Ví dụ:

| Môi trường | Workspace | Slack app / credential | Channel gợi ý |
|---|---|---|---|
| Local | Workspace sandbox | App và webhook/token dev | **#dev-notification-test** |
| Development | Workspace sandbox hoặc workspace dev | Credential development | **#dev-platform-alerts** |
| Staging | Workspace thử nghiệm được phê duyệt | Credential staging | **#staging-platform-alerts** |
| Production | Workspace production | Credential production do người có thẩm quyền quản lý | **#platform-alerts** |

Tên trong bảng chỉ là quy ước minh họa. Điều quan trọng là ứng dụng local hoặc development không được dùng webhook URL hay bot token production. Cũng không nên dùng chung một channel cho cảnh báo thử nghiệm và cảnh báo production vì người nhận khó phân biệt mức độ tin cậy của thông tin.

### Xác nhận quyền quản trị

Trước khi tạo app, xác nhận những việc sau với workspace owner hoặc Slack admin:

- Bạn có được phép tạo Slack app trong workspace này không?
- Ai có quyền cài app và phê duyệt OAuth scopes?
- Workspace có chính sách hạn chế Incoming Webhooks, bot user hoặc app bên thứ ba không?
- Channel nào được phép nhận thông báo thử nghiệm?
- Ai chịu trách nhiệm thu hồi app hoặc credential khi thử nghiệm kết thúc?

Quyền tạo app, cài app và cấp scope có thể do các vai trò quản trị khác nhau kiểm soát. Nếu thao tác bị chặn bởi chính sách workspace, ghi nhận yêu cầu và nhờ admin thực hiện hoặc phê duyệt theo quy trình của tổ chức.

## 3. Thiết kế channel cho thông báo phát triển

Không cần tạo một channel cho mỗi loại message ngay từ đầu. Hãy bắt đầu với một channel kiểm thử chung và thêm channel theo nhóm chịu trách nhiệm khi có nhu cầu thực tế.

Một cấu trúc nhỏ có thể gồm:

| Channel | Mục đích | Ai nên tham gia |
|---|---|---|
| **#dev-notification-test** | Gửi message thử, kiểm tra payload và xác nhận webhook | Người phát triển tích hợp và người kiểm thử |
| **#dev-platform-alerts** | Nhận cảnh báo từ các dịch vụ development | Nhóm phát triển nền tảng |
| **#dev-support-alerts** | Kiểm tra thông báo liên quan tới hỗ trợ | Nhóm phát triển tính năng hỗ trợ |

Nếu nhóm nhỏ, có thể chỉ cần **#dev-notification-test**. Tách channel khi lượng message tăng, quyền truy cập khác nhau hoặc các nhóm cần theo dõi độc lập. Quá nhiều channel ít người đọc sẽ làm thông tin bị phân tán.

### Quy tắc đặt tên

Chọn quy ước dễ nhận biết, nhất quán và có thể tìm kiếm. Ví dụ:

- Dùng tiền tố môi trường như **dev-**, **staging-** hoặc **prod-**.
- Dùng phần sau để mô tả nhóm hoặc mục đích như **platform-alerts**, **support-alerts** hoặc **notification-test**.
- Viết tên ngắn, dễ đọc; tránh nhồi tên cá nhân hoặc thông tin nhạy cảm vào tên channel.
- Không dùng một tên chung như **#alerts** cho nhiều môi trường nếu thành viên có thể nhầm lẫn.

### Chọn public hay private

Channel public hiển thị với các thành viên workspace và phù hợp khi nhóm phát triển cần cùng quan sát thông báo. Channel private chỉ hiển thị với thành viên được mời; phù hợp khi nội dung hoặc quyền truy cập cần giới hạn.

Quyết định dựa trên người cần nhận thông báo và mức độ nhạy cảm của nội dung. Channel private không thay thế việc bảo vệ token, webhook URL hoặc dữ liệu nhạy cảm trong message. Không đưa thông tin bí mật vào Slack chỉ vì channel đang ở chế độ private.

Nếu bot dùng Web API để gửi vào channel private, hãy mời bot vào channel đó. Với channel public, bot cũng nên được thêm vào channel để quyền truy cập rõ ràng; chỉ cân nhắc scope cho phép gửi vào public channel khi chưa tham gia nếu kiến trúc thực sự cần và admin đã phê duyệt.

## 4. Tạo channel và ghi rõ mục đích

Trong Slack, tạo channel từ khu vực Channels hoặc chức năng tạo channel của workspace. Tên và vị trí menu có thể khác nhau theo phiên bản giao diện và quyền của tài khoản.

Sau khi tạo channel:

1. Chọn public hoặc private theo nhóm người nhận.
2. Thêm những thành viên chịu trách nhiệm kiểm tra thông báo.
3. Đặt channel description nêu mục đích và loại message được gửi.
4. Đặt topic ngắn, chẳng hạn môi trường, nhóm sở hữu và liên kết tới hướng dẫn kiểm thử.
5. Ghim hướng dẫn hoặc quy ước nhận diện message thử nghiệm nếu nhóm cần tham chiếu thường xuyên.

Ví dụ description cho channel kiểm thử:

> Kênh kiểm thử tích hợp Slack cho ứng dụng Java/Spring. Chỉ gửi dữ liệu giả lập; không dùng để trực vận hành hoặc trao đổi thông tin production.

Ví dụ topic:

> DEV · Owner: Platform team · Test messages only

Nội dung mô tả cần nói rõ channel dành cho môi trường nào, nhóm nào sở hữu và người nhận cần làm gì khi thấy message. Khi mục đích channel thay đổi, cập nhật description và topic để người mới không hiểu nhầm.

## 5. Ghi nhận channel ID

Slack hiển thị tên channel cho người dùng, nhưng Web API cần channel ID để gửi message. Hãy ghi nhận channel ID sau khi tạo channel và đưa nó vào cấu hình của môi trường tương ứng.

Có thể lấy channel ID từ phần chi tiết channel hoặc từ liên kết channel mà Slack cung cấp. Khi dùng liên kết, channel ID là thành phần định danh channel trong URL. Giao diện Slack có thể thay đổi, vì vậy hãy xác nhận lại ID với đúng workspace và đúng channel trước khi cấu hình ứng dụng.

Không dùng tên channel thay cho ID trong lời gọi **chat.postMessage**. Tên có thể được đổi; ID là giá trị ổn định hơn cho cấu hình định tuyến. Không tự suy đoán ID từ tên channel.

Lưu một bảng cấu hình có kiểm soát:

| Khóa cấu hình trong ứng dụng | Giá trị | Ghi chú |
|---|---|---|
| **SLACK_DEV_CHANNEL_ID** | ID channel dev đã xác nhận | Dùng với Web API |
| **SLACK_STAGING_CHANNEL_ID** | ID channel staging đã xác nhận | Chỉ có trong cấu hình staging |
| **SLACK_DEV_WEBHOOK_URL** | Secret webhook dành cho dev | Webhook đã gắn với channel dev |

Các giá trị thực tế cần được lấy từ workspace của nhóm. Không ghi token hoặc webhook URL thật vào tài liệu, source code hay file cấu hình được commit. Có thể lưu tên biến môi trường và hướng dẫn lấy secret; giá trị secret phải được quản lý bởi secret manager hoặc hệ thống cấu hình an toàn của tổ chức.

## 6. Chuẩn bị channel cho Incoming Webhooks và Web API

### Nếu dùng Incoming Webhooks

Incoming Webhook phù hợp khi ứng dụng gửi tới một channel cố định. Khi cấu hình webhook trong Slack app, chọn đúng workspace và channel phát triển đã chuẩn bị. Slack tạo một webhook URL gắn với đích nhận đó.

Vì webhook URL đã gắn với channel, đổi channel thường có nghĩa là cấu hình thêm webhook cho channel mới và cập nhật secret tương ứng. Không dùng URL webhook dev trong staging hoặc production. Nếu có nhiều môi trường, đặt tên secret rõ ràng theo môi trường và giới hạn quyền đọc secret.

Sau khi tạo webhook, gửi một message có nhãn rõ ràng như **[DEV TEST]** để xác nhận message xuất hiện trong channel dự kiến. Nếu message đi sai nơi, dừng kiểm thử và xác minh lại workspace, channel được chọn và secret đang nạp.

### Nếu dùng Slack Web API

Với Web API, ứng dụng gửi channel ID trong request. Slack app cần được cài vào workspace và bot cần có OAuth scope phù hợp, thường là **chat:write** để gửi message. Mời bot vào channel đích, đặc biệt với channel private. Chỉ yêu cầu thêm scope khi có tính năng cụ thể cần đến và đã được phê duyệt.

Khi dùng nhiều channel, ánh xạ khóa đích nội bộ sang ID đã xác nhận, ví dụ:

~~~yaml
notifications:
  slack:
    destinations:
      dev-platform: ${SLACK_DEV_CHANNEL_ID}
      dev-support: ${SLACK_DEV_SUPPORT_CHANNEL_ID}
~~~

Ví dụ trên chỉ minh họa cách đặt cấu hình. Các biến môi trường phải được khai báo trong môi trường chạy; không đưa ID giả hoặc secret vào source code. Trong ứng dụng, chỉ chấp nhận các khóa destination đã định nghĩa thay vì cho phép request bên ngoài truyền channel tùy ý.

### Dùng app và credential riêng

Đối với một quy trình phát triển có nhiều môi trường, nên tạo Slack app hoặc bộ cài đặt/credential riêng cho development và production theo chính sách của tổ chức. Điều này giúp thu hồi credential thử nghiệm mà không ảnh hưởng tuyến thông báo production và giúp admin xem xét quyền theo từng môi trường.

Nếu tổ chức quản lý app tập trung, hãy làm theo cách phân phối và cài đặt app do admin quy định. Không tự tạo bản sao app hoặc cấp scope rộng hơn chỉ để vượt qua hạn chế của workspace.

## 7. Cấu hình ứng dụng Spring theo môi trường

Ứng dụng nên đọc cấu hình Slack từ profile hoặc biến môi trường. Bật gửi thông báo trong local chỉ khi đã chuẩn bị channel thử nghiệm và credential dev.

Ví dụ cấu hình cho webhook:

~~~yaml
# application-dev.yml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    webhook-url: ${SLACK_DEV_WEBHOOK_URL:}
~~~

Ví dụ cấu hình cho Web API:

~~~yaml
# application-dev.yml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    bot-token: ${SLACK_DEV_BOT_TOKEN:}
    channel-id: ${SLACK_DEV_CHANNEL_ID:}
~~~

Đây là hai phương án cấu hình theo phương thức gửi; không cần khai báo cả webhook URL và bot token nếu ứng dụng chỉ dùng một phương thức. Mặc định tắt thông báo giúp local không vô tình gửi message khi chưa cấu hình. Khi bật, kiểm tra rằng secret và channel ID thuộc đúng môi trường.

Không lưu giá trị thật của **SLACK_DEV_WEBHOOK_URL** hoặc **SLACK_DEV_BOT_TOKEN** trong Git. File profile chỉ nên chứa tên biến và giá trị mặc định an toàn. Trên máy phát triển, dùng secret manager, biến môi trường cục bộ không được commit hoặc cơ chế cấp secret do nhóm quy định.

Đặt tên destination theo mục đích nghiệp vụ, chẳng hạn **dev-platform**, thay vì rải channel ID trực tiếp trong nhiều service. Cách này giúp thay đổi channel mà không phải sửa mã nghiệp vụ.

## 8. Kiểm tra trước khi gửi message đầu tiên

Trước khi kết nối ứng dụng, xác nhận các điều kiện sau:

1. Workspace được phê duyệt để thử nghiệm và không phải workspace production.
2. Channel tồn tại trong đúng workspace, có đúng chế độ public/private và đúng thành viên.
3. Description hoặc topic ghi rõ mục đích channel và môi trường.
4. Channel ID đã được sao chép và đối chiếu với channel dự kiến.
5. Slack app được tạo hoặc cài theo quy trình của workspace.
6. Webhook URL hoặc bot token thuộc môi trường dev và được lưu như secret.
7. Nếu dùng Web API, bot có scope cần thiết và đã tham gia channel đích.
8. Cấu hình Spring đang dùng profile dev và thông báo chỉ được bật có chủ đích.

Message đầu tiên nên dùng dữ liệu giả lập và có tiền tố dễ nhận diện, ví dụ:

~~~text
[DEV TEST] Slack notification connection check
Service: support-notification
Environment: development
Event: test-001
~~~

Kiểm tra message xuất hiện đúng channel, nội dung không bị cắt hoặc sai ký tự và không có bản sao bất ngờ. Nếu kiểm tra thất bại, đối chiếu lần lượt workspace, channel đích, credential, quyền bot và response của Slack. Không chuyển sang thử nghiệm với dữ liệu production để tìm lỗi.

## 9. Quản lý channel sau khi thiết lập

Channel phát triển vẫn cần người sở hữu và quy tắc sử dụng. Chỉ định nhóm hoặc người chịu trách nhiệm dọn channel, rà soát thành viên và cập nhật hướng dẫn khi môi trường thay đổi.

Khi kết thúc một đợt thử nghiệm:

- Tắt cấu hình gửi tự động nếu không còn sử dụng.
- Thu hồi webhook hoặc credential tạm thời không còn cần thiết.
- Xóa hoặc lưu trữ channel theo chính sách lưu trữ của workspace.
- Cập nhật bảng ánh xạ destination nếu channel được thay thế.
- Kiểm tra lại profile local và development để không còn trỏ tới channel đã ngừng dùng.

Không tái sử dụng một webhook URL hoặc bot token đã bị chia sẻ rộng rãi. Nếu nghi ngờ credential bị lộ, thu hồi hoặc xoay vòng theo quy trình quản trị và cập nhật secret ở các môi trường liên quan.

## 10. Checklist chuẩn bị workspace và channel

- [ ] Đã chọn workspace sandbox hoặc workspace dev được phê duyệt.
- [ ] Đã xác nhận quyền tạo và cài Slack app với workspace admin.
- [ ] Đã xác định channel kiểm thử và nhóm chịu trách nhiệm.
- [ ] Tên, description và topic của channel nêu rõ môi trường và mục đích.
- [ ] Đã chọn public/private theo nhu cầu truy cập.
- [ ] Đã ghi nhận đúng channel ID từ workspace.
- [ ] Đã tách webhook URL hoặc bot token dev khỏi staging và production.
- [ ] Nếu dùng Web API, bot có scope tối thiểu và đã vào channel đích.
- [ ] Spring profile dev mặc định tắt gửi nếu chưa có cấu hình.
- [ ] Đã gửi message thử bằng dữ liệu giả lập và xác nhận đúng nơi nhận.

Khi workspace, channel và credential dev đã sẵn sàng, nhóm có thể chuyển sang tạo Slack app, bật Incoming Webhooks hoặc cấu hình bot/Web API trên một đích nhận đã được kiểm soát.
