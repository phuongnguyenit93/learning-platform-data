# Nguyên tắc cấp quyền tối thiểu và tránh đọc lịch sử khi không cần

## 1. Vì sao cần cấp quyền tối thiểu?

Slack app chỉ nên được cấp những quyền cần thiết để thực hiện chức năng đã xác định. Đây là nguyên tắc **least privilege** (quyền tối thiểu): nếu ứng dụng chỉ gửi cảnh báo vào một số channel, nó không cần quyền đọc toàn bộ lịch sử tin nhắn, truy cập DM hoặc quản lý mọi conversation trong workspace.

Quyền càng rộng thì hậu quả khi token bị lộ, mã ứng dụng có lỗi hoặc một luồng xử lý bị lạm dụng càng lớn. Một bot chỉ có quyền gửi message vào các channel được chỉ định có phạm vi ảnh hưởng nhỏ hơn bot vừa gửi, vừa đọc lịch sử của nhiều loại conversation, vừa truy cập file và thông tin người dùng.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, cần phân biệt rõ các nhu cầu:

- Gửi thông báo mới đến channel đã cấu hình.
- Gửi reply vào thread mà ứng dụng đã lưu định danh.
- Đọc lịch sử hoặc nội dung thread để đồng bộ, phân tích hay phản hồi theo hội thoại.
- Đọc danh sách channel hoặc thông tin thành viên để khám phá đích gửi.
- Tải file lên, nhận sự kiện hoặc thực hiện thao tác tương tác khác.

Đây là những chức năng khác nhau và có thể cần scope khác nhau. Không nên cấp sẵn tất cả quyền chỉ vì ứng dụng có thể sẽ cần trong tương lai. Khi phát sinh yêu cầu mới, hãy xác định API cụ thể, scope cần thiết và lý do nghiệp vụ trước khi cập nhật quyền.

## 2. Phân biệt token và scope

**Token** là thông tin xác thực để Slack nhận biết ứng dụng hoặc người dùng đang gọi API. **Scope** mô tả những nhóm thao tác API mà token được phép thực hiện sau khi quyền được chấp thuận. Token hợp lệ không đồng nghĩa ứng dụng có mọi quyền; quyền thực tế còn phụ thuộc loại token, scope đã cấp, installation và quyền truy cập conversation.

Các loại token thường gặp:

| Loại token | Vai trò | Lưu ý với hệ thống thông báo |
|---|---|---|
| Bot token | Đại diện bot user của một app installation trong workspace | Thường là lựa chọn phù hợp để gửi thông báo tự động bằng `chat.postMessage` |
| User token | Đại diện người dùng đã cấp quyền cho ứng dụng | Chỉ dùng khi tính năng thực sự cần hành động dưới danh tính người dùng; không dùng thay bot token cho tiện |
| App-level token | Xác thực một số chức năng ở cấp ứng dụng, ví dụ Socket Mode | Không phải token thông thường để gọi `chat.postMessage` thay bot user |
| Incoming Webhook URL | Bí mật cho phép gửi message đến channel đã cấu hình | Là thông tin xác thực dạng URL; bảo vệ như secret và không nhầm với Web API token |

Prefix thường gặp như `xoxb-`, `xoxp-` hoặc `xapp-` có thể giúp nhận biết loại token trong quá trình vận hành, nhưng không nên dùng prefix làm cơ chế xác minh duy nhất. Hãy dựa vào cách token được tạo, thông tin installation và kết quả xác minh từ Slack.

**Slack SDK không tạo ra một hệ quyền riêng.** SDK Java là thư viện gọi Slack Web API. Quyền mà request có thể sử dụng vẫn được xác định bởi token, scope và quyền truy cập tương ứng của Slack app.

## 3. Xác định scope theo chức năng thực tế

Trước khi thêm scope, hãy lập bảng ánh xạ từ chức năng sang API và quyền. Với một bot chỉ gửi cảnh báo, cấu hình có thể rất nhỏ.

| Nhu cầu | API hoặc cách thực hiện | Quyền thường liên quan | Có cần đọc history không? |
|---|---|---|---|
| Gửi message mới bằng Web API | `chat.postMessage` | Bot scope `chat:write` | Không |
| Gửi reply vào thread đã biết `thread_ts` | `chat.postMessage` với `thread_ts` | `chat:write` | Không |
| Gửi message bằng Incoming Webhooks | POST đến webhook URL đã cấu hình | Webhook được cấu hình và bảo vệ riêng | Không |
| Đọc danh sách hoặc metadata conversation | Các phương thức `conversations.*` tương ứng | Scope đọc metadata phù hợp với loại conversation và API | Không nhất thiết cần đọc nội dung history |
| Đọc lịch sử message của channel hoặc DM | `conversations.history` | Scope history tương ứng với loại conversation | Có |
| Đọc nội dung thread | `conversations.replies` | Scope history tương ứng với loại conversation | Có |
| Tải file lên Slack | API upload file tương ứng | Quyền upload file, thường là `files:write` | Không |

Tên scope cụ thể và điều kiện truy cập có thể phụ thuộc loại conversation, loại token và thay đổi trong Slack API. Hãy đối chiếu tài liệu của phương thức API mà ứng dụng thực sự gọi trước khi khai báo scope. Bảng trên dùng để định hướng thiết kế, không thay thế việc kiểm tra yêu cầu quyền chính thức của từng API.

Nếu bot chỉ gửi thông báo, bắt đầu bằng `chat:write` và quyền truy cập vào các channel cần gửi. Không thêm `channels:history`, `groups:history`, `im:history` hoặc `mpim:history` chỉ để phòng xa. Các scope history cho phép đọc nội dung conversation tương ứng và mở rộng đáng kể phạm vi dữ liệu mà app có thể truy cập.

## 4. Gửi message không cần đọc lịch sử

Một lỗi thiết kế phổ biến là đọc `conversations.history` để tìm message mới nhất trước khi gửi cảnh báo. Nếu mục tiêu chỉ là tạo message mới, thao tác đó không cần thiết: `chat.postMessage` trả về `channel` và `ts` khi gửi thành công. Ứng dụng có thể lưu các giá trị này để tham chiếu về sau.

Luồng gửi message gốc:

1. Notification service nhận sự kiện nghiệp vụ.
2. Chính sách định tuyến lấy channel ID từ cấu hình đã được phê duyệt.
3. Slack adapter gọi `chat.postMessage` bằng bot token có `chat:write`.
4. Khi Slack trả về thành công, adapter lấy `channel` và `ts` trong phản hồi.
5. Ứng dụng lưu tham chiếu đó cùng `event_id` hoặc `incident_id` của mình.

Ví dụ phản hồi rút gọn:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200"
}
```

`ts` là định danh message do Slack cấp. Hãy giữ nguyên giá trị dưới dạng chuỗi. Không cần đọc lịch sử channel để suy ra timestamp vừa tạo.

### Ví dụ gửi bằng Slack Java SDK

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackAlertSender {
    private final MethodsClient methods;
    private final String channelId;

    public SlackAlertSender(String botToken, String channelId) {
        this.methods = Slack.getInstance().methods(botToken);
        this.channelId = channelId;
    }

    public String send(String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        return response.getTs();
    }
}
```

Đoạn mã minh họa đường gửi tối thiểu. Trong ứng dụng Spring, token nên được nạp từ secret manager hoặc cấu hình bí mật của môi trường; channel ID phải đến từ cấu hình định tuyến đã kiểm soát. Không cần thêm API đọc message vào lớp gửi này.

## 5. Gửi reply vào thread đã biết mà không đọc history

Nếu ứng dụng lưu `channel_id` và `root_ts` của message gốc, nó có thể tiếp tục thread bằng `chat.postMessage` với trường `thread_ts`. Việc gửi reply không yêu cầu đọc lại toàn bộ lịch sử thread.

Ví dụ:

```java
public String reply(String channelId, String rootTs, String text)
        throws Exception {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .threadTs(rootTs)
        .text(text)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack thread reply failed: " + response.getError()
        );
    }

    // ts này thuộc reply mới; rootTs vẫn giữ nguyên.
    return response.getTs();
}
```

`rootTs` phải là `ts` của message gốc, không phải `ts` của reply gần nhất. Ứng dụng có thể lưu tham chiếu theo `incident_id` trong database:

| Trường | Mục đích |
|---|---|
| `incident_id` | Khóa nghiệp vụ để tìm sự cố trong ứng dụng |
| `channel_id` | Conversation chứa message gốc |
| `root_ts` | `ts` của message gốc, dùng làm `thread_ts` cho các reply |
| `created_at` | Thời điểm ứng dụng lưu tham chiếu |

Khi có cập nhật sự cố, service đọc bản ghi tham chiếu của chính ứng dụng rồi gửi reply. Đây là đọc dữ liệu mà ứng dụng sở hữu, không phải đọc Slack history. Cách này giảm scope cần cấp và tránh phụ thuộc vào việc tìm kiếm message trong channel.

## 6. Khi nào thực sự cần đọc lịch sử?

Đọc history có thể là chức năng hợp lệ, nhưng phải có yêu cầu cụ thể. Một số trường hợp có thể cần:

- Đồng bộ nội dung Slack về hệ thống lưu trữ hoặc công cụ tìm kiếm nội bộ.
- Xây dựng tính năng phân tích cuộc hội thoại hoặc báo cáo dựa trên message đã gửi.
- Khôi phục tham chiếu thread khi ứng dụng bị mất dữ liệu `root_ts` và không còn nguồn dữ liệu khác.
- Xử lý một workflow cần đọc nội dung conversation để xác định trạng thái hoặc câu trả lời.
- Hỗ trợ công cụ quản trị cần hiển thị lịch sử trong phạm vi được phép.

Ngay cả khi có một trong các nhu cầu này, hãy giới hạn phạm vi:

1. Xác định chính xác loại conversation cần đọc: public channel, private channel, DM hay group DM.
2. Chọn API và scope tương ứng với loại conversation đó.
3. Giới hạn channel ID trong allowlist hoặc phạm vi đã được người quản trị phê duyệt.
4. Chỉ truy xuất khoảng thời gian hoặc số lượng message cần cho tác vụ.
5. Xử lý phân trang và lưu checkpoint để không tải lại toàn bộ dữ liệu trong mỗi lần chạy.
6. Không lưu nội dung nhạy cảm lâu hơn thời gian cần thiết; áp dụng chính sách lưu giữ và xóa.
7. Ghi audit về lý do đọc, conversation được truy cập và kết quả xử lý.

Không dùng quyền history để thay thế một kho dữ liệu nghiệp vụ hoặc một bảng tham chiếu mà ứng dụng có thể tự duy trì. Nếu mục tiêu chỉ là biết một thông báo đã được gửi hay chưa, hãy lưu kết quả API, `channel`, `ts` và trạng thái gửi của ứng dụng.

## 7. Scope đọc history và hệ quả

Slack có các scope đọc lịch sử tương ứng với từng loại conversation. Các tên thường gặp gồm:

| Scope | Phạm vi dữ liệu liên quan |
|---|---|
| `channels:history` | Nội dung lịch sử của public channel mà app có thể truy cập |
| `groups:history` | Nội dung lịch sử của private channel mà app có thể truy cập |
| `im:history` | Nội dung lịch sử DM |
| `mpim:history` | Nội dung lịch sử group DM |

Việc thêm một scope không đảm bảo bot có thể đọc mọi conversation thuộc loại đó. App vẫn phải đáp ứng điều kiện truy cập và membership của Slack. Ngược lại, không nên thêm cả bốn scope chỉ để xử lý một channel thông báo.

Đọc history có thể đưa vào hệ thống dữ liệu mà ứng dụng không cần để gửi cảnh báo, chẳng hạn trao đổi riêng của nhân viên hoặc nội dung channel có nhiều nhóm tham gia. Điều này làm tăng yêu cầu về bảo mật, kiểm soát truy cập, audit, lưu giữ và xử lý dữ liệu cá nhân. Chỉ bật scope khi có use case được chủ sở hữu dữ liệu chấp thuận.

Các scope đọc metadata conversation như `channels:read` hoặc scope tương ứng cũng cần được cân nhắc riêng. Nếu channel ID đã được cấu hình cố định và quản lý ngoài Slack, ứng dụng gửi message có thể không cần liệt kê toàn bộ channel. Đừng cấp quyền đọc metadata chỉ để tránh lưu một cấu hình nhỏ mà ứng dụng đã biết.

## 8. Incoming Webhooks và phạm vi quyền

Incoming Webhooks là một phương thức gửi message khác với gọi Web API bằng bot token. Webhook URL được tạo và cấu hình cho một channel đích. Ứng dụng gửi HTTP POST đến URL đó để đăng nội dung; với trường hợp gửi thông báo cơ bản, không cần cấp các scope đọc history.

Một số điểm cần nhớ:

- Webhook URL là secret. Ai có URL có thể sử dụng nó để gửi nội dung đến đích đã cấu hình.
- Webhook bị ràng buộc với channel đã cấu hình; không nên xem nó là cơ chế định tuyến tùy ý đến mọi channel.
- Gửi message qua webhook không tự động cấp cho ứng dụng quyền đọc message hoặc thread.
- Nếu cần lấy `ts` ngay trong phản hồi gửi hoặc cần thao tác Web API khác, hãy chọn phương thức phù hợp và thiết kế luồng lưu tham chiếu rõ ràng.
- Nếu chỉ cần gửi thông báo, không thêm bot history scopes vào installation chỉ vì webhook được dùng trong cùng module.

Với Slack Web API, bot scope `chat:write` là điểm bắt đầu phổ biến cho chức năng gửi message. Với Incoming Webhooks, việc sử dụng webhook phụ thuộc vào cấu hình và secret URL của integration. Hai cơ chế có mô hình xác thực khác nhau, nên quản lý secret và quyền tương ứng một cách riêng biệt.

## 9. Block Kit, Events API và các chức năng mở rộng

Block Kit là định dạng trình bày message. Khi gửi blocks trong payload của `chat.postMessage`, ứng dụng vẫn cần quyền gửi message tương ứng; chỉ sử dụng Block Kit không có nghĩa phải cấp scope đọc history.

Một số tính năng mở rộng có thể phát sinh nhu cầu quyền khác:

| Tính năng | Điều cần xem xét |
|---|---|
| Button hoặc interactive component | Cấu hình Interactivity Request URL và xác minh request Slack; scope API bổ sung chỉ cần khi thao tác phía server gọi thêm API yêu cầu quyền |
| Nhận sự kiện message từ Slack | Khai báo Event Subscriptions và các bot event cần thiết; một số loại event yêu cầu scope đọc tương ứng |
| Tải file lên | Chỉ cấp quyền upload cần thiết, ví dụ `files:write`, nếu sản phẩm thực sự gửi file |
| Đọc thông tin người dùng | Chỉ thêm scope user information phù hợp khi có chức năng cần tra cứu danh tính hoặc hồ sơ |
| Đọc thread để đồng bộ | Dùng `conversations.replies` và scope history phù hợp với loại conversation khi có yêu cầu cụ thể |

Không bật Event Subscriptions hoặc Socket Mode nếu ứng dụng chỉ gửi thông báo một chiều và không cần nhận sự kiện. Không thêm scope đọc message chỉ để hiển thị button trong Block Kit. Hãy tách nhu cầu gửi, nhận sự kiện, đọc lịch sử và thao tác với file thành các quyết định quyền riêng.

## 10. Khai báo bot scope tối thiểu

Với một Slack app chỉ cần gửi thông báo đến channel mà bot đã được thêm vào, manifest minh họa có thể chỉ khai báo `chat:write`:

```yaml
display_information:
  name: Support Notifications

features:
  bot_user:
    display_name: Support Notifier

oauth_config:
  scopes:
    bot:
      - chat:write
```

Đây là manifest rút gọn để minh họa scope gửi message, không phải cấu hình đầy đủ cho mọi app. App thực tế cần các thông tin và tính năng khác theo cách cài đặt, redirect flow và use case. Không thêm `channels:history`, `groups:history`, `im:history` hoặc `mpim:history` nếu app không đọc nội dung tương ứng.

Nếu cần gửi đến public channel mà bot chưa tham gia, Slack có scope `chat:write.public` cho một số trường hợp gửi vào public channel. Hãy cân nhắc kỹ trước khi thêm quyền này. Với hệ thống cảnh báo có danh sách đích xác định, cách dễ kiểm soát hơn thường là mời bot vào đúng các channel được phê duyệt và chỉ cấp `chat:write`.

Sau khi thay đổi OAuth scopes, app có thể cần được cài đặt lại hoặc yêu cầu người quản trị chấp thuận lại để token nhận quyền mới. Việc cập nhật manifest hoặc mã nguồn không tự làm token đã cấp có thêm scope.

## 11. Bảo vệ token và kiểm soát phạm vi triển khai

Quyền tối thiểu cần đi cùng quản lý secret tốt:

- Lưu bot token và webhook URL trong secret manager hoặc kho bí mật của nền tảng triển khai.
- Không commit secret vào Git, file cấu hình mẫu, tài liệu, ticket hoặc log.
- Tách secret giữa staging và production; không dùng token production trong môi trường thử nghiệm.
- Giới hạn người và service account có quyền đọc secret.
- Xoay vòng hoặc thu hồi token khi nghi ngờ lộ lọt, nhân sự thay đổi hoặc app không còn sử dụng.
- Không ghi toàn bộ HTTP request header hoặc URL webhook vào log khi xử lý lỗi.
- Theo dõi lỗi xác thực và thay đổi quyền để phát hiện cấu hình sai.

Ngoài scope, hãy giới hạn đích gửi bằng channel ID trong cấu hình đã phê duyệt. Không nhận một `channel_id` tùy ý từ payload không đáng tin cậy rồi gửi message đến đó. Tách cấu hình theo môi trường và ghi nhận installation, workspace, channel đích để có thể kiểm tra khi vận hành.

## 12. Kiểm thử least privilege

Kiểm thử quyền nên xác nhận cả thao tác được phép lẫn thao tác không được phép. Với bot chỉ gửi cảnh báo, bộ kiểm thử có thể gồm:

1. Gửi message vào channel thử nghiệm mà bot đã được thêm; xác nhận API trả về thành công và ứng dụng lưu `channel` cùng `ts`.
2. Gửi reply bằng `thread_ts` đã lưu; xác nhận reply xuất hiện đúng thread.
3. Kiểm tra app không khai báo scope history nếu không có chức năng đọc lịch sử.
4. Kiểm tra luồng gửi không gọi `conversations.history` hoặc `conversations.replies` khi chỉ tạo message mới hoặc reply đã biết.
5. Kiểm tra bot không gửi được vào đích ngoài allowlist theo chính sách của ứng dụng.
6. Kiểm tra token không xuất hiện trong log, exception message hoặc output của pipeline.
7. Thử thu hồi hoặc thay token trong môi trường kiểm thử để xác nhận lỗi xác thực được phân loại và xử lý rõ ràng.

Một kiểm thử thiết kế hữu ích là rà soát danh sách scope trong installation cùng danh sách phương thức Slack API được gọi trong mã nguồn. Mỗi scope phải có ít nhất một chức năng cụ thể giải thích vì sao nó tồn tại. Scope không có use case, không có người sở hữu hoặc không còn được dùng nên được loại bỏ sau khi xác nhận không có luồng nào phụ thuộc.

## 13. Ví dụ xuyên suốt: bot chỉ gửi cảnh báo

Giả sử `support-api` cần gửi cảnh báo khi một tác vụ xử lý yêu cầu thất bại. Ứng dụng chỉ cần một bot user, một bot token có `chat:write` và quyền truy cập channel `#support-alerts` đã được cấu hình.

Khi sự kiện phát sinh, notification service chọn channel từ allowlist, tạo message, gọi `chat.postMessage` và lưu `channel_id` cùng `ts`. Nếu cần cập nhật sự cố, ứng dụng đọc `root_ts` từ database rồi gọi `chat.postMessage` với `thread_ts`. Cả hai luồng đều không cần đọc lịch sử channel.

Nếu sau này sản phẩm cần đồng bộ các câu trả lời của nhân viên từ Slack về hệ thống, đó là một yêu cầu mới. Nhóm cần xác định conversation nào được đọc, mục đích sử dụng dữ liệu, thời hạn lưu giữ, quyền history tương ứng và quy trình phê duyệt. Chỉ khi quyết định đó được thông qua mới bổ sung scope và triển khai luồng đọc.

```mermaid
flowchart TD
    A[Su kien ung dung] --> B[Notification service]
    B --> C[Chon channel tu allowlist]
    C --> D[Slack API voi chat:write]
    D --> E[Nhan channel va ts]
    E --> F[Luu root_ts trong database]
    F --> G[Can cap nhat?]
    G -->|Co| H[Gui reply voi thread_ts da luu]
    G -->|Khong| I[Ket thuc]
    H --> I
```

Thiết kế này giữ quyền của bot tập trung vào việc gửi thông báo. Ứng dụng sở hữu trạng thái gửi và tham chiếu thread của chính nó, nhờ đó không phải đọc dữ liệu hội thoại trong Slack chỉ để hoàn thành chức năng gửi cảnh báo.

## 14. Những lỗi thường gặp

- **Cấp tất cả scope ngay từ đầu:** làm tăng phạm vi ảnh hưởng khi token bị lộ và khiến quyền khó kiểm toán.
- **Thêm history scopes để gửi message:** gửi message và đọc history là hai chức năng khác nhau; `chat:write` thường đủ cho luồng gửi.
- **Đọc history để tìm message vừa tạo:** hãy lấy `channel` và `ts` từ phản hồi `chat.postMessage` rồi lưu lại.
- **Đọc lại thread trước mỗi reply:** nếu đã lưu `root_ts`, có thể gửi reply trực tiếp bằng `thread_ts`.
- **Nhầm SDK với cơ chế phân quyền:** SDK chỉ là client; token và scope của Slack vẫn quyết định quyền.
- **Nhầm Incoming Webhook với bot token:** webhook URL là secret riêng và không tự cấp quyền đọc conversation.
- **Cho rằng scope đảm bảo truy cập mọi channel:** app vẫn phải đáp ứng quyền truy cập và membership của conversation.
- **Dùng `chat:write.public` thay cho quản lý membership mà không cân nhắc:** quyền rộng hơn có thể không cần thiết nếu bot chỉ gửi đến một danh sách channel cố định.
- **Coi scope đã sửa trong manifest là đã áp dụng:** installation và token cần được cập nhật theo quy trình Slack yêu cầu.
- **Không rà soát scope định kỳ:** quyền cũ có thể tồn tại dù chức năng đã bị loại bỏ.

Hãy bắt đầu từ chức năng nhỏ nhất, chọn token và scope phù hợp, lưu `channel_id` cùng `ts` khi gửi thành công, và chỉ đọc history khi có use case được phê duyệt. Cách làm này giảm dữ liệu Slack mà ứng dụng có thể truy cập, đơn giản hóa kiểm toán và thu hẹp rủi ro khi thông tin xác thực gặp sự cố.
