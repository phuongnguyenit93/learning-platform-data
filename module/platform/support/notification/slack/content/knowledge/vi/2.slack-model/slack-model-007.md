# Phân biệt cấu hình ứng dụng, quyền cài đặt và quyền trong hội thoại

## 1. Vì sao cần phân biệt ba lớp cấu hình và quyền?

Khi một ứng dụng Java/Spring gửi thông báo tới Slack, việc có bot token hoặc Incoming Webhook URL chưa đủ để đảm bảo tin nhắn sẽ tới được channel mong muốn. Tích hợp Slack phụ thuộc vào nhiều lớp quyết định khác nhau: ứng dụng Slack được khai báo những tính năng nào, workspace đã cài đặt và cấp những quyền nào cho ứng dụng, và bot có được phép tham gia hoặc gửi tin vào cuộc hội thoại đích hay không.

Ba lớp này thường bị nhầm lẫn vì chúng cùng xuất hiện trong quá trình thiết lập một Slack app. Tuy nhiên, chúng giải quyết các câu hỏi khác nhau:

1. **Cấu hình ứng dụng Slack:** ứng dụng được khai báo có những tính năng, endpoint, loại token và OAuth scope nào?
2. **Quyền cài đặt trong workspace:** workspace hoặc tổ chức đã chấp thuận cài ứng dụng và cấp những scope nào cho lần cài đặt đó?
3. **Quyền trong hội thoại:** bot có thể truy cập channel cụ thể và gửi nội dung vào đó theo chính sách của channel hay không?

Ngoài ba lớp ở phía Slack, ứng dụng Java/Spring còn có cấu hình chạy riêng để lưu token, webhook URL, channel ID và quy tắc định tuyến. Cấu hình chạy này giúp ứng dụng sử dụng thông tin đã được cấp; nó không tự tạo ra quyền mới trên Slack.

Phạm vi module `SUPPORT_NOTIFICATION_SLACK` là xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit. Việc phân biệt đúng các lớp giúp định tuyến tới channel hoặc thread chính xác, bảo vệ thông tin xác thực, xử lý lỗi gửi và kiểm thử được cả cấu hình lẫn quyền truy cập.

## 2. Bản đồ tổng thể

Có thể hình dung luồng thiết lập và gửi thông báo như sau:

```mermaid
flowchart TD
    A[Slack app configuration] --> B[Workspace installation and OAuth grant]
    B --> C[Bot token or Incoming Webhook URL]
    C --> D[Spring runtime configuration]
    D --> E[Choose destination channel or thread]
    E --> F{Conversation access allowed?}
    F -->|Yes| G[Send message]
    F -->|No| H[Fix membership or channel policy]
    H --> F
```

Cấu hình ứng dụng định nghĩa khả năng và quyền mà ứng dụng yêu cầu. Quá trình cài đặt ghi nhận sự chấp thuận của workspace và tạo thông tin xác thực tương ứng. Khi gửi, Slack tiếp tục kiểm tra đích đến và quyền trong cuộc hội thoại. Nếu một lớp chưa đáp ứng, request có thể thất bại dù các lớp còn lại đã được thiết lập đúng.

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Cấu hình Slack app | Ứng dụng được thiết kế để làm gì và cần scope nào? | Bật Incoming Webhooks, khai báo bot user, thêm scope `chat:write`. |
| Cài đặt workspace | Workspace đã cài ứng dụng và chấp thuận scope chưa? | Admin hoặc người có quyền cài app chấp thuận OAuth; bot token được cấp. |
| Quyền hội thoại | Bot có quyền gửi tới channel cụ thể không? | Bot được mời vào channel riêng tư hoặc channel có chính sách phù hợp. |
| Cấu hình Java/Spring | Ứng dụng đang dùng credential và đích nào? | Secret `SLACK_BOT_TOKEN`, channel ID và mapping `recipientKey`. |

## 3. Cấu hình ứng dụng Slack

### 3.1. Cấu hình ứng dụng mô tả khả năng, không phải quyền đã được cấp

Slack app được quản lý trong trang cấu hình ứng dụng của Slack API. Tại đây, người phát triển khai báo các thành phần mà ứng dụng có thể sử dụng, ví dụ bot user, Incoming Webhooks, OAuth & Permissions, Event Subscriptions, Interactivity và app manifest.

Với ứng dụng chỉ gửi thông báo, thường cần tập trung vào:

- **Bot user:** danh tính bot đại diện cho ứng dụng khi đăng tin bằng bot token.
- **OAuth & Permissions:** danh sách bot token scopes hoặc user token scopes mà ứng dụng yêu cầu.
- **Incoming Webhooks:** bật tính năng này nếu chọn gửi qua webhook.
- **App manifest:** mô tả cấu hình ứng dụng dưới dạng có thể quản lý và tái sử dụng giữa các môi trường.
- **Event Subscriptions hoặc Interactivity:** chỉ bật khi ứng dụng cần nhận sự kiện từ Slack hoặc xử lý thao tác tương tác như nút bấm, menu hay shortcut.

Một ứng dụng chỉ gửi tin không cần bật Event Subscriptions hay Interactivity chỉ vì nó sử dụng Block Kit. Block Kit định dạng nội dung gửi đi; tính năng tương tác chỉ cần thiết khi ứng dụng muốn nhận và xử lý hành động từ người dùng. Chỉ khai báo endpoint và scope tương ứng khi chức năng thực tế yêu cầu.

### 3.2. OAuth scopes xác định nhóm thao tác API được phép

Scope là quyền mà ứng dụng yêu cầu khi workspace cài đặt hoặc cấp lại quyền cho ứng dụng. Với bot gửi thông báo, scope `chat:write` thường là quyền nền tảng để bot đăng tin qua phương thức phù hợp của Web API. Nếu dùng Incoming Webhooks, cần bật tính năng Incoming Webhooks và cấp quyền `incoming-webhook` trong quy trình cài đặt để Slack tạo webhook cho channel được chọn.

Một số scope khác chỉ cần khi có chức năng tương ứng. Chẳng hạn, ứng dụng cần đọc danh sách channel có thể cần scope đọc thông tin channel phù hợp; ứng dụng cần nhận sự kiện sẽ cần cấu hình Event Subscriptions và scope liên quan đến loại sự kiện. Không nên thêm các scope đọc, ghi hoặc quản trị rộng chỉ để tiện cho một chức năng gửi thông báo.

Bot token scopes và user token scopes có ý nghĩa khác nhau. Bot token đại diện cho bot của ứng dụng; user token đại diện cho một người dùng đã ủy quyền. Với hệ thống thông báo tự động phía máy chủ, bot token thường phù hợp hơn vì vòng đời và hành vi gửi không phụ thuộc vào tài khoản cá nhân của một nhân viên. Chỉ sử dụng user token khi yêu cầu sản phẩm thực sự cần hành động dưới danh nghĩa người dùng và đã đánh giá đầy đủ mô hình quyền.

Scope trả lời câu hỏi “ứng dụng có thể gọi nhóm thao tác nào?”. Nó không tự động đưa bot vào mọi channel, không vượt qua chính sách quản trị workspace và không cấp quyền đọc mọi nội dung trong workspace.

### 3.3. Cấu hình webhook khác với cấu hình Web API

Incoming Webhooks là một cách tích hợp để đăng message tới đích đã được liên kết với webhook. Khi bật Incoming Webhooks và hoàn tất quy trình cài đặt/ủy quyền, người cấu hình chọn channel đích và Slack cung cấp một webhook URL. URL này là thông tin xác thực có khả năng đăng tin, vì vậy phải được giữ bí mật.

Webhook được gắn với channel đã chọn trong quá trình thiết lập. Với cách dùng Incoming Webhooks thông thường của Slack app, ứng dụng không thể tùy ý đổi channel đích bằng cách thay tên channel trong payload. Nếu cần định tuyến linh hoạt giữa nhiều channel, gửi vào thread hoặc sử dụng các thao tác API khác, hãy cân nhắc Web API với bot token và channel ID.

Slack Web API hoạt động theo mô hình request tới phương thức cụ thể, ví dụ `chat.postMessage`. Ứng dụng gửi bot token trong cơ chế xác thực, cung cấp channel ID và nội dung message. Khi cần trả lời trong thread, request có thể kèm `thread_ts` của message gốc. Slack SDK cho Java là thư viện hỗ trợ gọi Web API; SDK không tự cấp scope hoặc bỏ qua kiểm tra quyền của Slack.

## 4. Quyền cài đặt trong workspace

### 4.1. Cài đặt là bước workspace chấp thuận ứng dụng

Sau khi cấu hình Slack app, ứng dụng cần được cài vào một workspace hoặc được phân phối theo chính sách của tổ chức. Trong quá trình OAuth installation, Slack hiển thị danh tính ứng dụng và các quyền được yêu cầu. Người có thẩm quyền cài đặt hoặc quản trị viên chấp thuận theo chính sách của workspace.

Khi cài đặt thành công, Slack tạo hoặc cập nhật thông tin xác thực gắn với workspace và các quyền đã được cấp. Với bot token, giá trị thường có tiền tố `xoxb-`; Incoming Webhook URL là một secret URL riêng. Một lần cài đặt vào workspace khác có thể tạo bộ thông tin xác thực khác. Vì vậy, không nên giả định một token dùng chung cho mọi workspace hoặc mọi khách hàng.

Trong tổ chức có chính sách quản trị chặt, người phát triển có thể không được tự cài ứng dụng. Quy trình có thể yêu cầu admin review, phê duyệt scope, cho phép ứng dụng trong danh mục nội bộ hoặc phê duyệt lại khi quyền thay đổi. Đây là quyết định ở cấp workspace hoặc tổ chức, không thể sửa bằng cách thêm một biến môi trường trong ứng dụng Java.

### 4.2. Thay đổi scope thường cần cấp quyền lại

Khai báo thêm scope trong trang cấu hình Slack app chỉ cập nhật những quyền ứng dụng muốn yêu cầu. Workspace phải chấp thuận quyền mới thì token mới được cấp các scope đó. Trong quy trình thông thường, sau khi thêm hoặc thay đổi OAuth scopes, cần cài đặt lại hoặc hoàn tất lại bước OAuth để cập nhật grant.

Điều này giải thích một tình huống hay gặp: mã nguồn đã gọi một API mới và cấu hình Slack app đã có scope tương ứng, nhưng API vẫn trả lỗi thiếu scope. Nguyên nhân có thể là workspace vẫn đang dùng token được cấp trước khi scope mới được chấp thuận. Cần kiểm tra grant thực tế của lần cài đặt, sau đó thực hiện quy trình cấp quyền lại theo chính sách quản trị.

Khi gỡ ứng dụng, thu hồi token hoặc xoay vòng secret, ứng dụng đang chạy có thể mất khả năng gửi. Quy trình triển khai cần cập nhật secret trong hệ thống quản lý cấu hình, khởi động hoặc reload thành phần sử dụng credential theo cách an toàn, rồi kiểm thử gửi tới channel thử nghiệm.

### 4.3. Token và webhook thuộc về lần cài đặt

Bot token và webhook URL là credential, không phải cấu hình công khai. Chúng phải được lưu trong secret manager hoặc cơ chế quản lý secret của nền tảng triển khai. Không ghi chúng vào mã nguồn, file YAML được commit, log, exception, ảnh chụp màn hình hay tài liệu hướng dẫn.

Ứng dụng nên phân biệt rõ credential theo môi trường và workspace. Ví dụ, staging dùng bot token và channel thử nghiệm riêng; production dùng credential được admin phê duyệt và channel vận hành đã thống nhất. Không tái sử dụng webhook production trong kiểm thử tự động.

## 5. Quyền trong channel và thread

### 5.1. Có scope không đồng nghĩa bot đã tham gia channel

Sau khi cài app, bot có thể có scope `chat:write` nhưng vẫn không gửi được tới một channel cụ thể. Với cách triển khai phổ biến, bot cần được mời vào channel đích để đăng tin. Điều này đặc biệt quan trọng với private channel: bot phải được thêm vào channel và chỉ thành viên được phép mới có thể truy cập nội dung.

Với public channel, Slack có cơ chế scope `chat:write.public` cho trường hợp bot cần đăng vào public channel mà không tham gia channel. Đây là quyền rộng hơn và chỉ nên sử dụng khi có nhu cầu rõ ràng, đã được quản trị viên chấp thuận và phù hợp chính sách workspace. Cách đơn giản, dễ kiểm soát là mời bot vào các channel mà ứng dụng thực sự cần gửi.

Một số workspace còn áp dụng quy tắc quản trị hoặc hạn chế ứng dụng tham gia, đăng tin hay truy cập channel. Vì vậy, ngay cả khi token có scope phù hợp, chính sách của workspace và trạng thái channel vẫn có thể khiến request bị từ chối.

### 5.2. Channel ID, tên channel và quyền truy cập

Tên channel giúp con người nhận biết mục đích, nhưng ứng dụng nên lưu channel ID làm định danh kỹ thuật khi gọi Web API. Tên channel có thể thay đổi; ID giúp mapping trong cấu hình ổn định hơn trong phạm vi workspace. Khi triển khai nhiều workspace, mapping phải gắn với đúng workspace và credential tương ứng.

Ví dụ, cấu hình định tuyến có thể ánh xạ `recipientKey` của ứng dụng tới channel ID:

| `recipientKey` | Đích cấu hình | Mục đích |
| --- | --- | --- |
| `platform-operations` | Channel ID của nhóm vận hành nền tảng | Cảnh báo sức khỏe dịch vụ và sự cố hạ tầng. |
| `report-operations` | Channel ID của nhóm xử lý báo cáo | Kết quả tác vụ xuất hoặc đồng bộ báo cáo. |
| `business-alerts` | Channel ID của nhóm nghiệp vụ | Sự kiện cần bộ phận nghiệp vụ tiếp nhận. |

Các giá trị channel ID trong bảng là cấu hình môi trường, không nên viết cố định vào logic nghiệp vụ. Trước khi đưa mapping vào production, cần xác minh bot đã được thêm vào channel tương ứng và channel có chính sách cho phép gửi.

### 5.3. Thread là một phần của cuộc hội thoại gốc

Thread không phải một channel riêng. Một thread gắn với message gốc trong channel và được định danh bằng timestamp của message gốc (`ts`). Khi gửi trả lời, ứng dụng cung cấp channel ID cùng `thread_ts` tương ứng. Bot phải có quyền truy cập channel chứa message gốc; biết timestamp không tự tạo ra quyền truy cập.

Nếu ứng dụng cần cập nhật một tác vụ qua nhiều lần chạy hoặc qua nhiều instance, nên lưu quan hệ giữa khóa nghiệp vụ như `task-EXP-8241` và channel ID cùng timestamp message gốc. Khi không tìm thấy thread mapping, ứng dụng cần có chính sách rõ ràng: tạo message mới, báo lỗi cấu hình hoặc đưa yêu cầu vào hàng đợi cần xử lý. Không nên tự chọn một thread bất kỳ.

## 6. Cấu hình phía Java/Spring sử dụng quyền đã cấp

Phía ứng dụng cần một lớp cấu hình riêng để nạp credential và đích đến. Ví dụ dưới đây minh họa cách dùng biến môi trường; các giá trị thực tế phải được cung cấp từ secret manager hoặc môi trường triển khai.

```yaml
slack:
  mode: ${SLACK_MODE:web-api}
  bot-token: ${SLACK_BOT_TOKEN:}
  webhook-url: ${SLACK_WEBHOOK_URL:}
  destinations:
    platform-operations: ${SLACK_CHANNEL_PLATFORM_OPS:}
    report-operations: ${SLACK_CHANNEL_REPORT_OPS:}
```

Trong ứng dụng Spring, có thể bind các thuộc tính này bằng `@ConfigurationProperties` và kiểm tra cấu hình lúc khởi động. Ví dụ:

```java
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
    String mode,
    String botToken,
    String webhookUrl,
    Map<String, String> destinations
) {}
```

Lớp cấu hình cần kiểm tra theo chế độ gửi. Nếu `mode` là `web-api`, phải có bot token và mapping channel cần thiết. Nếu `mode` là `webhook`, phải có webhook URL hợp lệ. Không nên log toàn bộ object cấu hình vì nó có thể chứa secret. Khi thiếu channel ID, ứng dụng nên báo lỗi cấu hình có tên `recipientKey` để người vận hành sửa đúng mapping.

Khi gọi Web API, adapter sử dụng bot token đã được workspace cấp và channel ID đã được định tuyến. Ví dụ minh họa bằng pseudocode Java:

```java
public SendResult send(SlackDestination destination, SlackMessage message) {
    ChatPostMessageResponse response = slack.methods(token)
        .chatPostMessage(request -> request
            .channel(destination.channelId())
            .text(message.fallbackText())
            .blocks(message.blocks())
            .threadTs(destination.threadTs())
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }
    return SendResult.sent(response.getTs());
}
```

Đây là phác thảo về luồng gọi API; mã thực tế cần xử lý trường hợp không có thread timestamp, lỗi mạng, rate limit, response không thành công và kiểu dữ liệu cụ thể của phiên bản Slack SDK đang dùng. Việc dùng Slack SDK không thay đổi yêu cầu về OAuth scope hoặc quyền hội thoại.

Với Incoming Webhooks, adapter gửi JSON tới webhook URL đã cấu hình. Vì webhook URL đã gắn với channel được chọn trong bước cài đặt, routing phía ứng dụng phải chọn đúng webhook tương ứng nếu hệ thống có nhiều đích webhook. Không gửi URL này vào log hoặc trả về client.

## 7. Các lỗi thường gặp khi ba lớp quyền không khớp

| Triệu chứng | Lớp cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| `invalid_auth` hoặc token không hợp lệ | Cài đặt workspace và secret runtime | Kiểm tra token của đúng workspace, trạng thái cài đặt, secret được nạp và việc thu hồi/đổi token. |
| `missing_scope` | Cấu hình Slack app và OAuth grant | Xác nhận scope được khai báo, workspace đã chấp thuận và token đang dùng đã được cấp lại. |
| `not_in_channel` | Quyền trong hội thoại | Mời bot vào channel đích hoặc đánh giá quyền `chat:write.public` cho public channel nếu thật sự cần. |
| Không tìm thấy channel hoặc không truy cập được channel | Mapping đích và quyền hội thoại | Kiểm tra channel ID thuộc đúng workspace, channel còn tồn tại và bot có quyền truy cập. |
| Gửi được channel thử nghiệm nhưng thất bại ở channel production | Quyền hội thoại hoặc chính sách workspace | So sánh membership của bot, channel type, chính sách quản trị và mapping giữa hai môi trường. |
| Webhook trả lỗi hoặc đăng nhầm channel | Cấu hình Incoming Webhooks và runtime secret | Xác minh webhook được tạo cho channel nào, workspace nào và ứng dụng đang dùng đúng URL hay chưa. |
| API trả lỗi khi gửi vào thread | Quyền hội thoại và dữ liệu thread | Kiểm tra channel ID, timestamp `thread_ts`, message gốc và quyền bot trong channel. |

Không nên xử lý mọi lỗi bằng cách thêm tất cả scope có thể có. Hãy đọc mã lỗi, xác định lớp bị thiếu và chỉ thay đổi quyền tối thiểu cần thiết. Việc tăng scope mà không có lý do làm tăng phạm vi truy cập và có thể khiến admin từ chối cài đặt.

## 8. Quy trình thiết lập theo thứ tự

Một quy trình có thể lặp lại giữa staging và production nên được thực hiện theo thứ tự sau:

1. **Xác định luồng gửi:** chọn Incoming Webhooks cho đích đã cố định hoặc Web API/Slack SDK khi cần định tuyến linh hoạt, gửi thread hay thao tác API.
2. **Khai báo Slack app:** tạo bot user nếu cần, bật Incoming Webhooks nếu dùng, khai báo scope tối thiểu và chỉ cấu hình Event Subscriptions/Interactivity khi có chức năng nhận sự kiện hoặc tương tác.
3. **Cài đặt vào workspace:** hoàn tất OAuth installation, xin phê duyệt admin nếu chính sách yêu cầu và xác nhận các scope thực tế đã được cấp.
4. **Cấp quyền hội thoại:** mời bot vào từng channel cần gửi; kiểm tra loại channel, membership và chính sách đăng tin.
5. **Lưu credential:** đưa bot token hoặc webhook URL vào secret manager theo môi trường; không lưu trong repository.
6. **Cấu hình ứng dụng Spring:** nạp credential, channel ID, mapping `recipientKey` và chế độ gửi; xác thực cấu hình khi khởi động.
7. **Kiểm thử từ đơn giản tới đầy đủ:** gửi một message thử tới channel thử nghiệm, sau đó kiểm thử thread, Block Kit, định tuyến nhiều channel và các tình huống thiếu quyền.
8. **Triển khai production:** xác nhận đúng workspace, đúng channel, đúng secret và người chịu trách nhiệm quản trị ứng dụng; theo dõi kết quả gửi sau triển khai.

Thứ tự này giúp phát hiện lỗi ở đúng tầng. Ví dụ, nếu token chưa có scope, việc mời bot vào channel không sửa được lỗi `missing_scope`; nếu bot chưa là thành viên private channel, việc thêm `chat:write` cũng không tự cấp quyền vào channel đó.

## 9. Kiểm thử quyền mà không làm lộ secret

Kiểm thử nên xác nhận từng lớp độc lập:

- **Cấu hình Slack app:** kiểm tra tính năng và scope khai báo khớp với chức năng thực tế; không yêu cầu quyền không dùng.
- **Cài đặt workspace:** xác nhận app đã được cài vào workspace dự kiến và token tương ứng đã được cấp các scope cần thiết.
- **Quyền hội thoại:** xác minh bot tham gia đúng channel; thử gửi vào channel thử nghiệm và thread đã biết.
- **Cấu hình runtime:** xác nhận ứng dụng nạp đúng secret và mapping cho môi trường hiện tại mà không in giá trị secret ra log.
- **Kiểm thử lỗi:** mô phỏng token sai, thiếu scope, channel không truy cập được, webhook không hợp lệ và thread timestamp không đúng.

Trong unit test, nên mock Slack adapter để kiểm tra router đã chọn đúng destination và renderer đã tạo đúng message. Trong integration test, sử dụng workspace hoặc channel thử nghiệm với credential riêng. Không dùng token production trong log test, bản ghi CI hay file snapshot. Khi cần kiểm tra credential, chỉ ghi trạng thái đã cấu hình hoặc một định danh đã che bớt, tuyệt đối không ghi toàn bộ token hay webhook URL.

Một bài kiểm thử định tuyến nên bao gồm ít nhất hai trường hợp: sự kiện `report-operations` được gửi tới channel báo cáo đã cấu hình, và sự kiện không có mapping bị từ chối với lỗi cấu hình rõ ràng. Một bài kiểm thử quyền nên chứng minh rằng bot gửi được vào channel thử nghiệm nơi bot đã được mời, đồng thời ứng dụng xử lý có kiểm soát khi channel đích không cho bot truy cập.

## 10. Ví dụ thực tế: một bot gửi cảnh báo tới hai channel

Giả sử ứng dụng Spring có hai loại thông báo: lỗi dịch vụ nền cần gửi tới channel vận hành và kết quả xuất báo cáo cần gửi tới channel báo cáo. Nhóm phát triển tạo một Slack app với bot user và scope gửi tin cần thiết. Admin cài app vào workspace production và chấp thuận quyền. Sau đó, bot được mời vào cả hai channel.

Ứng dụng lưu bot token trong secret manager, đồng thời cấu hình hai channel ID thành hai giá trị runtime riêng. Khi sự kiện lỗi dịch vụ phát sinh, router chọn `platform-operations`; khi tác vụ xuất báo cáo kết thúc, router chọn `report-operations`. Slack Web API nhận channel ID tương ứng và nội dung message. Nếu một channel chưa mời bot, chỉ thông báo định tuyến tới channel đó thất bại; thông báo tới channel còn lại vẫn có thể hoạt động.

Nếu nhóm muốn thay đổi channel báo cáo, người quản trị cập nhật mapping channel ID và xác minh bot có quyền trong channel mới. Không cần thêm scope mới nếu thao tác vẫn chỉ là gửi message bằng quyền hiện có. Nếu nhóm bổ sung chức năng đọc lịch sử channel, lúc đó mới đánh giá scope đọc tương ứng, cập nhật cấu hình Slack app và hoàn tất quy trình cấp quyền lại.

Ví dụ này cho thấy scope, installation và membership giải quyết ba điều kiện khác nhau. Scope cho phép gọi thao tác gửi; installation cấp quyền đó cho ứng dụng trong workspace; membership và chính sách hội thoại quyết định bot có thể gửi tới đích cụ thể hay không.

## 11. Nguyên tắc thiết kế cần ghi nhớ

Cấu hình Slack app mô tả tính năng và scope mà ứng dụng yêu cầu. Cài đặt workspace là bước tổ chức chấp thuận và cấp quyền thực tế, tạo token hoặc webhook cho lần cài đặt. Quyền trong channel quyết định bot có thể truy cập và gửi tin vào cuộc hội thoại cụ thể hay không. Cấu hình Java/Spring chỉ nạp và sử dụng credential, channel ID cùng quy tắc định tuyến đã được cấp.

Khi gặp lỗi, hãy xác định lớp gây ra vấn đề trước khi thay đổi cấu hình. Kiểm tra scope và OAuth grant với lỗi thiếu quyền API; kiểm tra membership và chính sách channel khi bot không gửi được vào một cuộc hội thoại; kiểm tra secret và workspace khi token hoặc webhook không hợp lệ. Giữ scope ở mức tối thiểu, quản lý credential như secret và kiểm thử trên channel riêng giúp hệ thống Slack gửi cảnh báo đúng người nhận, đúng nơi và có thể vận hành an toàn.
