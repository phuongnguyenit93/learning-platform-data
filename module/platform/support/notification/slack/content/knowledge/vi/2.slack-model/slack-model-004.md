# Channel ID, user ID, team ID và enterprise ID

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring gửi cảnh báo qua Slack bằng Incoming Webhooks, Web API, Slack SDK và Block Kit. Để thông báo đến đúng người nhận, ứng dụng cần phân biệt các định danh mà Slack dùng cho cuộc trò chuyện, người dùng, workspace và tổ chức Enterprise Grid. Bốn loại ID này có liên quan với nhau nhưng không thể thay thế cho nhau.

Slack ID là chuỗi định danh do Slack cấp. Hãy xem chúng như giá trị opaque: lưu nguyên chuỗi, truyền lại cho API và không phân tích cấu trúc bên trong, tự tạo ID hoặc suy ra ID từ tên hiển thị. Một số ID có tiền tố thường gặp như `C`, `G`, `D`, `U`, `T` hoặc `E`, nhưng không nên dùng tiền tố làm quy tắc nghiệp vụ.

## Bốn loại định danh chính

| Định danh | Đại diện cho | Dùng trong thông báo |
| --- | --- | --- |
| `channel_id` | Một Slack conversation, thường là channel công khai hoặc riêng tư; conversation cũng có thể là DM hoặc group DM | Đích gửi của `chat.postMessage`, `chat.postEphemeral` và các API hội thoại |
| `user_id` | Một người dùng Slack trong ngữ cảnh mà API trả về | Xác định người nhận, tra cứu hồ sơ hoặc nhắc tên người dùng trong nội dung |
| `team_id` | Một workspace Slack | Xác định workspace chứa cấu hình, channel hoặc ngữ cảnh cài đặt ứng dụng |
| `enterprise_id` | Một tổ chức Slack Enterprise Grid | Xác định tổ chức cấp cao hơn, có thể bao gồm nhiều workspace |

Ví dụ, một cảnh báo có thể được gửi đến `channel_id` của channel `#production-alerts`, trong workspace có `team_id` tương ứng. Nội dung cảnh báo có thể nhắc một người bằng `user_id`. Nếu workspace thuộc Enterprise Grid, cấu hình còn có thể gắn với `enterprise_id` của tổ chức. Tên channel và tên người dùng giúp con người đọc cấu hình, còn API cần ID.

## Channel ID: định danh conversation nhận thông báo

Trong Slack Web API, tham số `channel` của `chat.postMessage` là ID của conversation đích. Với channel công khai hoặc riêng tư, ID thường có dạng bắt đầu bằng `C` hoặc `G`. Tin nhắn trực tiếp và group DM cũng có conversation ID riêng, thường bắt đầu bằng `D`. Hãy dùng giá trị `id` do Slack trả về thay vì tự suy đoán loại conversation từ tiền tố.

Có thể lấy channel ID từ các nguồn sau:

- Kết quả `conversations.list`, với loại conversation và quyền OAuth scope phù hợp.
- Event Slack nhận được, nếu payload có trường `channel`.
- Thông tin channel được quản trị viên chọn và lưu khi cấu hình tích hợp.

`conversations.list` có phân trang. Khi tải danh sách đầy đủ, cần tiếp tục đọc bằng `response_metadata.next_cursor` cho đến khi cursor rỗng. Danh sách trả về phụ thuộc vào loại conversation được yêu cầu, scope của token và quyền truy cập của ứng dụng. Đối với channel riêng tư, bot thường phải được mời vào channel để đọc hoặc gửi tin nhắn.

Không dùng tên như `#alerts` làm khóa định tuyến lâu dài. Tên channel có thể đổi, có thể trùng giữa các workspace và không đủ để xác định một đích gửi duy nhất. Nên lưu ID cùng ngữ cảnh workspace để tránh gửi nhầm khi ứng dụng kết nối nhiều workspace.

Một DM cũng là conversation. Nếu cần mở DM với người dùng, cách rõ ràng là gọi `conversations.open` với `user_id`, sau đó dùng `channel.id` trong response làm `channel_id` khi gửi tin. `user_id` và ID của DM là hai giá trị khác nhau.

## User ID: định danh người nhận hoặc người được nhắc

`user_id` xác định một người dùng Slack. Ứng dụng có thể lấy ID từ trường `user` trong event, từ `users.list`, `users.info` hoặc tra cứu email bằng `users.lookupByEmail` khi đã cấp scope cần thiết. Nếu đã nhận được `user_id` từ event hoặc cấu hình đáng tin cậy, hãy dùng trực tiếp ID đó.

Tên hiển thị, username và email là thuộc tính có thể thay đổi hoặc không duy nhất trong mọi ngữ cảnh. Không dùng chúng thay cho `user_id` trong dữ liệu định tuyến. Nếu cần tra cứu theo email, hãy dùng API tra cứu để lấy ID rồi lưu kết quả theo đúng ngữ cảnh workspace hoặc tổ chức của ứng dụng.

Trong nội dung `mrkdwn`, có thể nhắc người dùng bằng cú pháp `<@USER_ID>`, ví dụ:

```text
<@U0123456789> vui lòng kiểm tra cảnh báo triển khai.
```

Thay `U0123456789` bằng ID thật lấy từ Slack. Cú pháp này giúp Slack liên kết lời nhắc với tài khoản người dùng. Không ghép email hoặc tên hiển thị vào cú pháp mention.

Khi gửi tin nhắn riêng, không nhầm `user_id` với `channel_id`. Hãy mở conversation bằng `conversations.open`, lấy ID conversation trả về và gửi tin đến ID đó. Với `chat.postEphemeral`, API nhận cả channel ID và user ID vì tin nhắn tạm thời được hiển thị cho một người trong một channel cụ thể.

## Team ID: định danh workspace

`team_id` xác định workspace Slack. Đây là ngữ cảnh quan trọng khi ứng dụng được cài ở nhiều workspace hoặc phục vụ nhiều khách hàng. Hai workspace có thể cùng có channel tên `#alerts`, nhưng mỗi channel có ID riêng và thuộc ngữ cảnh workspace tương ứng.

Ứng dụng có thể nhận `team_id` từ response `auth.test`, event envelope hoặc thông tin workspace được Slack trả về. Khi khởi tạo tích hợp, nên lưu ngữ cảnh cài đặt cùng token và cấu hình đích gửi. Không suy ra `team_id` từ tên workspace hoặc từ `channel_id`.

Với Slack Connect, một channel có thể được chia sẻ giữa nhiều workspace. Conversation object có thể cung cấp các trường như `context_team_id`, `shared_team_ids`, `is_ext_shared` hoặc `is_org_shared`. Khi nghiệp vụ cần biết workspace nào đang là ngữ cảnh thao tác, hãy đọc trường ngữ cảnh Slack trả về thay vì giả định channel chỉ thuộc một workspace.

## Enterprise ID: định danh tổ chức Enterprise Grid

`enterprise_id` xác định tổ chức Enterprise Grid, cấp cao hơn workspace. Một tổ chức có thể quản lý nhiều workspace, vì vậy `enterprise_id` không thay thế `team_id`: hai ID biểu diễn hai cấp khác nhau.

Với ứng dụng cài ở cấp tổ chức, payload hoặc response xác thực có thể cung cấp `enterprise_id` và thông tin cho biết đây là enterprise installation. Tùy loại cài đặt và event, `team_id` có thể không có hoặc không đại diện cho một workspace duy nhất. Vì vậy, mã xử lý event cần coi các trường ngữ cảnh có thể vắng mặt là dữ liệu tùy chọn, rồi áp dụng đúng chính sách định tuyến cho kiểu cài đặt đó.

Nếu ứng dụng chỉ gửi cảnh báo đến một workspace, `team_id` thường là khóa ngữ cảnh cần thiết. Nếu ứng dụng hỗ trợ Enterprise Grid, hãy lưu thêm `enterprise_id` khi Slack cung cấp và xác định rõ cấu hình nào thuộc tổ chức, cấu hình nào thuộc workspace. Không gộp hai cấp thành một trường ID chung.

## Lấy và lưu ID trong ứng dụng Java/Spring

Một luồng thiết lập tích hợp điển hình gồm các bước:

1. Xác thực token bằng `auth.test` để biết danh tính và ngữ cảnh cài đặt mà token đại diện.
2. Lấy danh sách conversation bằng `conversations.list`, hoặc nhận channel ID từ event hay cấu hình do quản trị viên chọn.
3. Lấy user ID từ event hoặc API `users.*` nếu cần định tuyến hay mention người dùng.
4. Lưu ID cùng tenant/workspace và thông tin cấu hình cần thiết; giữ token và Incoming Webhook URL trong kho bí mật.
5. Khi gửi, chọn đúng channel ID theo workspace và truyền ID đó vào API.

Có thể tạo value object để tránh truyền nhầm các chuỗi ID giữa các tầng của ứng dụng. Ví dụ sau dùng Java record (Java 17 trở lên) và chỉ kiểm tra giá trị không rỗng; nó không cố xác thực tiền tố của ID:

```java
public record SlackChannelId(String value) {
    public SlackChannelId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("channel ID must not be blank");
        }
    }
}

public record SlackUserId(String value) {
    public SlackUserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("user ID must not be blank");
        }
    }
}

public record SlackWorkspaceContext(
    String teamId,
    String enterpriseId
) {}
```

Khi gửi bằng Slack Java SDK, `channel` nhận giá trị của `SlackChannelId`. Nếu gửi vào thread, `thread_ts` nhận timestamp của tin nhắn gốc trong conversation đó; đây không phải channel ID hay user ID.

```java
String token = tokenProvider.getBotToken();
String channelId = target.channelId().value();

ChatPostMessageResponse response = Slack.getInstance()
    .methods(token)
    .chatPostMessage(request -> request
        .channel(channelId)
        .text("Cảnh báo: dịch vụ payment đang gặp lỗi."));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Đoạn mã minh họa gửi một tin nhắn mới. Trong luồng gửi thực tế, cần xử lý ngoại lệ mạng và phản hồi lỗi của Slack theo chính sách retry của ứng dụng. Nếu gửi vào thread, bổ sung `threadTs(...)` bằng timestamp gốc đã lưu. Không dùng `team_id`, `user_id` hoặc `enterprise_id` để điền vào `channel(...)`.

## ID trong Incoming Webhooks, Web API và Block Kit

Incoming Webhook URL được Slack gắn với một channel khi cấu hình tích hợp. Vì vậy, đích nhận thường được quyết định bởi webhook URL; trường `channel_id` có thể được lưu trong cấu hình ứng dụng để mô tả và kiểm tra đích đó. Không thiết kế payload với giả định có thể tùy ý chuyển webhook sang channel khác bằng cách gửi tên channel hoặc ID trong body.

Với Web API, ứng dụng chọn đích trực tiếp qua `channel_id`, chẳng hạn tham số `channel` của `chat.postMessage`. Đây là lựa chọn phù hợp khi cần định tuyến linh hoạt giữa nhiều channel hoặc gửi vào thread. `thread_ts` là timestamp của tin nhắn gốc, lấy từ response gửi tin hoặc event tương ứng; phải dùng cùng conversation với channel ID.

Block Kit quyết định cách trình bày nội dung, không thay đổi ý nghĩa các ID định tuyến. Một block có thể chứa văn bản `mrkdwn` để mention bằng user ID, trong khi channel ID vẫn được truyền ở lớp gọi Web API. Tách dữ liệu đích gửi khỏi nội dung block giúp kiểm thử và thay đổi giao diện cảnh báo dễ hơn.

## Lỗi định tuyến thường gặp

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `channel_not_found` | ID sai, channel không thuộc workspace của token hoặc ứng dụng không có quyền truy cập | Đối chiếu channel ID, team context, token và scope; xác minh bot đã được mời nếu channel yêu cầu |
| `not_in_channel` | Bot chưa là thành viên channel cần gửi | Mời bot vào channel hoặc dùng cơ chế cấp quyền phù hợp |
| `user_not_found` | User ID không hợp lệ trong ngữ cảnh hiện tại hoặc người dùng không còn khả dụng | Tra cứu lại user bằng API và kiểm tra workspace/enterprise context |
| Gửi đúng tên nhưng sai nơi | Ứng dụng dùng tên channel thay cho ID hoặc chọn nhầm workspace | Lưu và định tuyến bằng ID cùng ngữ cảnh workspace |
| Mention không liên kết đúng người | Nội dung dùng email hoặc tên thay cho cú pháp mention với user ID | Dùng `<@USER_ID>` với ID do Slack trả về |

Các lỗi ID hoặc quyền truy cập thường cần sửa cấu hình hay quyền, không nên retry vô hạn. Với phản hồi rate limit, tôn trọng `Retry-After` và áp dụng retry có giới hạn; không biến lỗi định tuyến cố định thành một vòng gửi lặp.

## Những điểm cần kiểm tra trước khi bật cảnh báo

- Channel ID tồn tại trong đúng workspace và bot có quyền gửi vào conversation đó.
- User ID được lấy từ Slack, dùng đúng mục đích và đúng ngữ cảnh cài đặt.
- Team ID và enterprise ID được lưu ở các trường riêng; không giả định mọi event đều có đủ cả hai.
- Thread timestamp được lưu riêng với channel ID và chỉ dùng trong đúng conversation.
- Incoming Webhook URL được liên kết với channel đã chọn; token và webhook URL được bảo vệ như thông tin bí mật.
- Khi đổi workspace, cài lại ứng dụng hoặc thay đổi quyền, cấu hình ID và quyền truy cập được kiểm tra lại.

Phân biệt rõ `channel_id`, `user_id`, `team_id` và `enterprise_id` giúp hệ thống thông báo Slack định tuyến chính xác trong ứng dụng Java/Spring, kể cả khi có nhiều workspace, channel riêng tư, DM hoặc Enterprise Grid. Điều này cũng giúp chẩn đoán lỗi gửi, kiểm thử tích hợp và tránh gửi cảnh báo nhầm người nhận.
