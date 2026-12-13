# Khai báo OAuth scopes theo tính năng thực sự cần

## OAuth scope quyết định Slack app được phép làm gì

OAuth scope là quyền mà Slack app yêu cầu khi được cài đặt vào workspace. Scope cho biết ứng dụng có thể thực hiện những nhóm thao tác nào, chẳng hạn đăng thông điệp, đọc danh sách channel hoặc gửi tệp. Slack cấp quyền theo lần cài đặt và loại token; việc thêm một scope vào cấu hình app không tự động làm token đã cấp có thêm quyền.

Với hệ thống thông báo Slack cho Java/Spring, danh sách scope nên xuất phát từ các thao tác mà ứng dụng thực sự thực hiện. Một service chỉ gửi cảnh báo tới channel đã cấu hình sẵn có nhu cầu quyền khác với một service cần tìm channel, mở DM, đọc lịch sử hội thoại hoặc xử lý tương tác từ button.

Ba khái niệm cần phân biệt:

- **Scope** là quyền OAuth được yêu cầu và cấp cho token.
- **Quyền truy cập thực tế** còn phụ thuộc app đã được cài vào workspace, token đang sử dụng, tư cách thành viên của bot và chính sách quản trị.
- **Tính năng Slack app** như Incoming Webhooks, Event Subscriptions hoặc Interactivity cần được bật và cấu hình tương ứng. Chỉ thêm scope không tự bật các tính năng này.

```mermaid
flowchart TD
    A[Liệt kê thao tác ứng dụng cần làm] --> B[Chọn scope tối thiểu]
    B --> C[Slack admin xem xét và cài app]
    C --> D[Slack cấp token và quyền được duyệt]
    D --> E[Java/Spring gọi đúng phương thức API]
    E --> F{Scope và quyền truy cập hợp lệ?}
    F -->|Có| G[Thực hiện thao tác]
    F -->|Không| H[Phân loại lỗi và rà soát quyền]
```

Scope thường được khai báo trong phần **OAuth & Permissions** của Slack app, tách thành Bot Token Scopes và User Token Scopes. Với một bot gửi cảnh báo do hệ thống tự động tạo, hãy ưu tiên bot token. Chỉ yêu cầu user token khi có một chức năng cụ thể cần thực hiện thay mặt người dùng và đã được tổ chức chấp thuận.

## Ánh xạ tính năng sang scope

Bảng dưới đây là điểm bắt đầu để thiết kế quyền. Scope cuối cùng cần được đối chiếu với tài liệu của đúng Slack API method mà ứng dụng gọi, vì một số phương thức có yêu cầu riêng theo loại conversation và loại token.

| Tính năng cần hỗ trợ | Scope thường cần | Khi nào nên yêu cầu |
|---|---|---|
| Gửi thông điệp bằng Web API (`chat.postMessage`) | `chat:write` (bot) | Khi ứng dụng đăng thông điệp bằng bot token vào conversation mà bot có quyền tham gia |
| Gửi qua Incoming Webhooks | `incoming-webhook` | Khi app cần tạo webhook URL gắn với channel đã chọn trong quá trình cài đặt |
| Đăng vào public channel mà bot chưa tham gia | `chat:write.public` cùng `chat:write` | Chỉ khi có yêu cầu cụ thể không thể giải quyết bằng cách mời bot vào channel |
| Liệt kê hoặc khám phá public channel | `channels:read` | Khi ứng dụng thật sự cần tìm channel thay vì dùng channel ID cấu hình sẵn |
| Khám phá private channel | `groups:read` | Khi ứng dụng cần liệt kê hoặc xem thông tin private channel mà bot được phép truy cập |
| Mở DM với một người dùng | `im:write` và `chat:write` | Khi ứng dụng cần mở conversation trực tiếp rồi đăng thông điệp vào đó |
| Tra cứu thông tin thành viên | `users:read` | Khi ứng dụng cần gọi API tra cứu user theo ID hoặc đọc hồ sơ cơ bản |
| Tra cứu email thành viên | `users:read.email` | Chỉ khi một chức năng bắt buộc cần địa chỉ email; đây là dữ liệu nhạy cảm hơn và cần lý do rõ ràng |
| Thêm reaction | `reactions:write` | Khi ứng dụng cần gắn emoji reaction vào thông điệp |
| Đọc reaction | `reactions:read` | Khi ứng dụng cần đọc reaction đã có |
| Tải tệp lên Slack | `files:write` | Khi yêu cầu nghiệp vụ thật sự cần đính kèm tệp |
| Đọc hoặc tải nội dung tệp | `files:read` | Khi ứng dụng cần truy xuất tệp từ Slack |

Các scope `channels:history`, `groups:history`, `im:history` và `mpim:history` chỉ nên được xem xét khi ứng dụng cần đọc lịch sử của loại conversation tương ứng. Chúng không phải quyền mặc định để gửi thông báo. Tương tự, các scope như `app_mentions:read` hoặc scope lịch sử cần thiết cho từng loại message event chỉ được thêm khi ứng dụng đăng ký Event Subscriptions và thực sự xử lý những sự kiện đó.

### Trường hợp gửi thông báo đơn giản

Giả sử ứng dụng chỉ gửi cảnh báo tới hai channel đã biết trước: `#support-queue` và `#support-oncall`. Channel ID được lưu trong cấu hình triển khai, bot được mời vào hai channel và không cần tìm kiếm danh sách thành viên.

Với Web API, quyền cơ bản thường là `chat:write`. Không cần thêm `channels:read` chỉ để gửi tới channel ID đã biết; cũng không cần `users:read` nếu nội dung không cần tra cứu hồ sơ người dùng. Nếu dùng Incoming Webhooks cho channel cố định, hãy yêu cầu `incoming-webhook` và bật tính năng Incoming Webhooks trong Slack app. Không cần đồng thời yêu cầu cả hai phương thức gửi nếu hệ thống chỉ dùng một phương thức.

Ví dụ cấu hình phạm vi quyền ở mức khái niệm:

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
```

Đây chỉ là phần khai báo scope minh họa, không phải toàn bộ Slack app manifest. Nếu ứng dụng dùng Incoming Webhooks, thêm `incoming-webhook` và bật tính năng tương ứng trong cấu hình app. Không đưa token hoặc webhook URL vào manifest được lưu trong repository.

## Chọn quyền theo từng cách gửi

### Incoming Webhooks

Incoming Webhooks phù hợp với thông báo có đích cố định hoặc một tập hợp đích được cấu hình trước. Khi bật tính năng Incoming Webhooks và cấp scope `incoming-webhook`, quy trình cài đặt có thể trả về webhook URL gắn với workspace và channel đã chọn.

Webhook URL hoạt động như một bí mật cho phép đăng thông điệp vào đích đã gắn. Ứng dụng lưu URL trong secret manager và gọi URL đó khi cần gửi. Không xem webhook URL là channel ID, không đưa URL vào log và không chia sẻ nó trong ticket hoặc tài liệu công khai.

Incoming Webhooks không đồng nghĩa với việc bot token có scope `chat:write`. Hai cách gửi có thông tin xác thực và cách xác định đích khác nhau. Nếu hệ thống chỉ gửi qua webhook, không yêu cầu thêm bot scope cho Web API khi không có thao tác API nào khác cần đến.

### Web API và Slack SDK

Khi ứng dụng cần chọn channel động, đăng vào thread hoặc sử dụng thêm các phương thức Slack, Web API thường phù hợp hơn. Với `chat.postMessage`, bot token cần scope `chat:write` và bot phải có quyền đăng vào conversation đích.

Ví dụ gửi một cảnh báo bằng Slack SDK for Java:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Ticket SUP-4821 cần được xử lý")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Trong ví dụ này, `chat:write` là quyền liên quan tới thao tác đăng thông điệp. `channelId` được cung cấp từ cấu hình hoặc logic định tuyến. Nếu bot đã được mời vào channel và channel ID đã biết, ứng dụng không cần quyền liệt kê channel chỉ để gửi.

Nếu cần đăng câu trả lời trong thread, ứng dụng truyền thêm `thread_ts` cùng channel khi gọi `chat.postMessage`. Việc trả lời trong thread vẫn dùng quyền đăng thông điệp; không có một scope riêng chỉ dành cho thread. Tương tự, sử dụng Block Kit trong payload không tự tạo ra nhu cầu một scope riêng: quyền phụ thuộc phương thức gửi và thao tác tương tác được bật.

### Gửi DM hoặc nhắc người dùng

Nếu cần gửi DM, ứng dụng thường phải mở conversation bằng `conversations.open`, thao tác này cần `im:write`, rồi gửi thông điệp bằng `chat.postMessage` với `chat:write`. Cần kiểm tra chính sách workspace và khả năng app tương tác với người dùng đích.

Khi nhắc một thành viên trong thông điệp, Slack sử dụng user ID, ví dụ `<@U012ABCDEF>`. Nếu hệ thống đã có user ID từ một sự kiện hoặc cấu hình đáng tin cậy, không cần đọc toàn bộ danh bạ chỉ để tạo cú pháp mention. Chỉ thêm `users:read` nếu thật sự phải tra cứu hồ sơ; chỉ thêm `users:read.email` nếu chức năng cần email và đã được phê duyệt.

### Đọc sự kiện, lịch sử và tương tác

Một hệ thống chỉ gửi cảnh báo đi không cần đăng ký quyền đọc message history. Nếu ứng dụng mở rộng để phản hồi khi được mention, xử lý message event hoặc đọc lịch sử, hãy lập danh sách event/API method cụ thể rồi chọn scope tương ứng. Ví dụ, sự kiện mention của bot có thể cần `app_mentions:read`; sự kiện message trong channel hoặc DM có thể cần scope lịch sử tương ứng với loại conversation.

Button và menu trong Block Kit cần bật Interactivity và cấu hình Request URL để Slack gửi payload tương tác về backend. Việc hiển thị block không đòi hỏi một scope riêng chỉ vì payload có button. Nếu handler của button sau đó đăng một thông điệp, thao tác đăng đó vẫn cần quyền tương ứng như `chat:write`. Nếu handler đọc hoặc thay đổi dữ liệu ở hệ thống khác, quyền của hệ thống đó được quản lý riêng.

## Vì sao không nên xin scope dự phòng

Mỗi scope bổ sung mở rộng phạm vi hành động của token. Nếu token bị lộ, bị sử dụng sai hoặc ứng dụng có lỗi, phạm vi quyền lớn hơn có thể làm tăng tác động. Scope rộng còn khiến Slack admin khó đánh giá yêu cầu cài đặt và có thể kéo dài quy trình phê duyệt.

Một số ví dụ về quyền thường bị xin thừa:

- **`channels:read`** khi channel ID đã được cấu hình và ứng dụng chỉ cần gửi thông điệp.
- **`users:read` hoặc `users:read.email`** khi ứng dụng đã có user ID cần mention và không cần tra cứu danh bạ.
- **Scope history** khi ứng dụng chỉ phát thông báo một chiều, không đọc nội dung hội thoại.
- **`chat:write.public`** khi có thể mời bot vào public channel như một thành viên thông thường.
- **`files:write`** khi thông điệp chỉ cần text hoặc Block Kit, không tải tệp lên.

Không nên thêm tất cả scope có thể hữu ích trong tương lai. Khi phát sinh tính năng mới, cập nhật ma trận quyền, giải thích nhu cầu và xin phê duyệt bổ sung tại thời điểm đó.

## Quy trình khai báo, cài đặt và thay đổi scope

Một quy trình có thể kiểm soát được gồm các bước sau:

1. **Liệt kê thao tác:** ghi rõ ứng dụng sẽ gửi thông điệp, mở DM, đọc event, tra cứu thành viên hay tải tệp. Mô tả API method hoặc tính năng Slack tương ứng.
2. **Chọn token phù hợp:** dùng bot token cho tác vụ tự động của ứng dụng; chỉ dùng user token nếu thực sự cần hành động thay mặt một người dùng.
3. **Tra cứu scope của từng method:** đối chiếu tài liệu Slack API chính thức cho loại token và loại conversation sẽ sử dụng.
4. **Khai báo scope tối thiểu:** thêm các quyền vào Bot Token Scopes hoặc User Token Scopes trong OAuth & Permissions. Bật riêng Incoming Webhooks, Event Subscriptions hoặc Interactivity nếu tính năng yêu cầu.
5. **Cài app vào workspace:** thực hiện OAuth installation và để Slack admin phê duyệt nếu workspace yêu cầu. Chỉ dùng token được cấp cho đúng workspace đích.
6. **Lưu credential an toàn:** đưa bot token và webhook URL vào secret manager hoặc cơ chế bảo mật tương đương; không commit vào source code, manifest hay file cấu hình mẫu.
7. **Kiểm tra sau cài đặt:** xác nhận app đã được cài, bot có mặt trong channel cần gửi và API method hoạt động với quyền được cấp.
8. **Rà soát khi thay đổi:** nếu thêm hoặc thay đổi scope, thực hiện lại quy trình authorize/reinstall theo yêu cầu của Slack và workspace; cập nhật credential đang dùng trong môi trường chạy một cách có kiểm soát.

Thêm scope vào cấu hình app không tự cập nhật quyền của token đã phát hành. Nếu triển khai thêm scope mà bỏ qua bước cấp quyền lại, API có thể trả lỗi `missing_scope`. Tương tự, token có scope phù hợp vẫn có thể bị từ chối nếu app chưa được cài đúng workspace, bot chưa tham gia channel hoặc admin đã thu hồi quyền.

## Chẩn đoán lỗi quyền trong ứng dụng

Không phải mọi lỗi gửi Slack đều là lỗi scope. Bộ gửi cần phân biệt phản hồi API và xử lý theo nguyên nhân:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `missing_scope` | Token chưa được cấp scope mà method yêu cầu | Đối chiếu method và token type; kiểm tra scope được cấp sau lần cài gần nhất |
| `not_in_channel` | Bot chưa là thành viên của channel | Xác minh channel ID và mời bot vào channel nếu chính sách cho phép |
| `channel_not_found` | ID sai, conversation không tồn tại hoặc token không có quyền truy cập | Kiểm tra cấu hình đích, workspace và quyền truy cập |
| `invalid_auth` hoặc `token_revoked` | Token sai, hết hiệu lực hoặc đã bị thu hồi | Kiểm tra secret và trạng thái cài đặt; yêu cầu quy trình cấp credential hợp lệ |
| HTTP 429 | Vượt giới hạn tốc độ của phương thức | Tuân thủ `Retry-After`, xếp hàng và retry có giới hạn |

Không retry vô hạn với lỗi `missing_scope`, `not_in_channel` hoặc `invalid_auth`; chúng cần thay đổi cấu hình, cài đặt hoặc quyền. Với HTTP 429, tuân thủ thời gian chờ Slack trả về. Không ghi access token, webhook URL hoặc toàn bộ payload nhạy cảm vào log khi chẩn đoán.

## Kiểm thử ma trận quyền

Trước khi phát hành, nên kiểm thử cả trường hợp được phép và bị từ chối trên workspace thử nghiệm. Một ma trận nhỏ giúp phát hiện scope thừa hoặc thiếu:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Gửi text tới channel bot đã tham gia với `chat:write` | Slack chấp nhận thông điệp |
| Gửi tới channel bot chưa tham gia | Bị từ chối; ứng dụng ghi nhận lỗi quyền channel và không retry liên tục |
| Gửi bằng webhook đã cấu hình đúng | Thông điệp xuất hiện trong channel gắn với webhook |
| Gọi tính năng đọc danh sách channel khi không có scope đọc | API từ chối; ứng dụng không tự yêu cầu quyền rộng hơn |
| Thêm scope mới nhưng chưa authorize/reinstall | Token cũ chưa có quyền mới và có thể trả `missing_scope` |
| Gửi quá nhanh | Bộ gửi xử lý 429 theo `Retry-After` và giới hạn retry |
| Đăng thông điệp Block Kit bằng phương thức đã cấp quyền gửi | Nội dung hiển thị; button chỉ hoạt động khi Interactivity được cấu hình |

Một bài kiểm thử tốt phải chứng minh rằng mỗi tính năng chỉ hoạt động với các quyền đã khai báo và ứng dụng xử lý rõ ràng khi quyền bị thiếu hoặc bị thu hồi. Khi thêm tính năng, cập nhật ma trận cùng với thay đổi mã nguồn và cấu hình app.

## Ví dụ thiết kế tối thiểu

Với dịch vụ chỉ gửi cảnh báo ticket tới channel đã cấu hình, thiết kế ban đầu có thể đơn giản:

- Chọn Web API với bot token và `chat:write`.
- Cấu hình channel ID trong môi trường triển khai và mời bot vào channel.
- Dùng `chat.postMessage` để gửi text hoặc Block Kit; dùng `thread_ts` khi cần nối cập nhật vào thread đã biết.
- Không xin `channels:read`, `users:read`, scope history hoặc `files:write` nếu không có chức năng tương ứng.
- Nếu yêu cầu chỉ là gửi vào một channel cố định và không cần Web API, cân nhắc Incoming Webhooks với `incoming-webhook`.

Khi sau này cần gửi DM, đọc mention hoặc tải báo cáo lên Slack, nhóm phát triển bổ sung đúng scope cho thao tác mới, đánh giá tác động dữ liệu, xin phê duyệt và authorize lại app. Cách này giữ quyền của Slack app gắn với trách nhiệm thực tế của ứng dụng, đồng thời giúp Slack admin hiểu vì sao mỗi quyền được yêu cầu.
