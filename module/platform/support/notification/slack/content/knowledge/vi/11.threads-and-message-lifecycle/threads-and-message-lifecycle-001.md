# Gửi tin cha và phản hồi theo thread_ts

Trong hệ thống thông báo Slack cho Java/Spring, một cảnh báo thường cần có một tin nhắn gốc để mở đầu và nhiều phản hồi bổ sung để cập nhật tiến độ. Slack tổ chức các phản hồi này thành **thread**. Khi gửi một reply, ứng dụng truyền timestamp của tin nhắn gốc trong trường **thread_ts**.

Thread giúp gom các cập nhật liên quan vào cùng một cuộc hội thoại, giữ channel chính dễ theo dõi. Để sử dụng đúng, cần phân biệt channel ID, timestamp của message và timestamp của thread; lưu timestamp do Slack trả về; và luôn trỏ reply về message gốc.

## 1. Cấu trúc tin nhắn trong Slack thread

Một thread gồm một **tin nhắn gốc (parent/root message)** và không hoặc nhiều **tin nhắn phản hồi (replies)**.

Ví dụ:

~~~text
#support-alerts

[10:15] Bot: Incident INC-2026-031 đã được mở.
        ├── [10:18] Bot: Đã xác nhận lỗi kết nối database.
        ├── [10:22] Bot: Đội vận hành đang kiểm tra.
        └── [10:35] Bot: Dịch vụ đã phục hồi.
~~~

Tin nhắn gốc xuất hiện trong channel. Các reply được nhóm bên dưới tin nhắn đó. Thread trong Slack không phải cây hội thoại lồng nhiều cấp: một reply tiếp theo vẫn gắn với message gốc, không gắn với reply ngay trước đó.

Slack dùng hai trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| **ts** | Timestamp định danh chính message hiện tại |
| **thread_ts** | Timestamp của message gốc mà reply thuộc về |

Với message gốc, Slack trả về **ts** và thường không có **thread_ts**. Với reply, **ts** là timestamp riêng của reply, còn **thread_ts** là timestamp của message gốc.

Ví dụ minh họa:

~~~json
{
  "type": "message",
  "user": "U012ABCDEF",
  "channel": "C012ABCDEF",
  "ts": "1730000000.000100",
  "text": "Incident INC-2026-031 đã được mở."
}
~~~

Một reply trong thread có thể có cấu trúc:

~~~json
{
  "type": "message",
  "user": "U012ABCDEF",
  "channel": "C012ABCDEF",
  "ts": "1730000120.000200",
  "thread_ts": "1730000000.000100",
  "text": "Đã xác nhận lỗi kết nối database."
}
~~~

Trong ví dụ, **1730000000.000100** là timestamp của message gốc. Reply có timestamp riêng là **1730000120.000200**, nhưng trường **thread_ts** vẫn trỏ về message gốc.

Không dùng channel ID thay cho **thread_ts**. Channel ID xác định nơi gửi; **thread_ts** xác định message gốc trong channel đó.

## 2. Tạo tin nhắn gốc bằng chat.postMessage

Để bắt đầu một thread, trước tiên gửi một message bình thường bằng Web API **chat.postMessage**. Dùng bot token có scope **chat:write** và bảo đảm bot có quyền truy cập channel đích.

Ví dụ với Slack SDK Java:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackThreadService {
    private final MethodsClient methods;

    public SlackThreadService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String createParentMessage(String channelId, String text)
            throws Exception {

        ChatPostMessageResponse response = methods.chatPostMessage(request ->
            request.channel(channelId)
                .text(text)
        );

        if (!response.isOk() || response.getTs() == null) {
            throw new IllegalStateException(
                "Slack could not create parent message: " + response.getError()
            );
        }

        return response.getTs();
    }
}
~~~

Giá trị trả về từ **response.getTs()** là timestamp của message vừa tạo. Ứng dụng cần lưu giá trị này để dùng làm **thread_ts** khi gửi reply.

Nên lưu tối thiểu các thông tin:

- Workspace ID để phân biệt workspace.
- Channel ID để xác định conversation.
- Parent message timestamp để định danh thread.
- Mã nghiệp vụ hoặc incident ID để liên kết với sự kiện nội bộ.
- Trạng thái gửi và thời điểm tạo message.

Timestamp của Slack là chuỗi có phần thập phân. Hãy lưu dưới dạng **String** hoặc kiểu dữ liệu giữ nguyên chính xác giá trị; không chuyển sang `double`, không làm tròn và không tự tạo timestamp. Việc chuyển qua số thực có thể làm mất độ chính xác cần thiết để Slack tìm đúng message.

## 3. Gửi reply bằng thread_ts

Khi đã có timestamp của message gốc, truyền nó vào trường **thread_ts** trong request **chat.postMessage**.

~~~java
public String replyInThread(
        String channelId,
        String parentTs,
        String text
) throws Exception {

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request.channel(channelId)
            .text(text)
            .threadTs(parentTs)
    );

    if (!response.isOk() || response.getTs() == null) {
        throw new IllegalStateException(
            "Slack could not send thread reply: " + response.getError()
        );
    }

    return response.getTs();
}
~~~

Các giá trị phải khớp:

- **channelId** là channel chứa message gốc.
- **parentTs** là trường **ts** do Slack trả về khi tạo message gốc.
- **text** là nội dung reply.

Không truyền timestamp của reply trước vào **thread_ts** để tạo một thread con. Mọi reply trong cùng thread đều trỏ về timestamp của message gốc.

Ví dụ luồng nghiệp vụ:

1. Dịch vụ phát hiện sự cố và gửi message gốc.
2. Slack trả về parent timestamp.
3. Ứng dụng lưu parent timestamp cùng incident ID.
4. Khi có cập nhật, ứng dụng tải parent timestamp từ kho dữ liệu.
5. Ứng dụng gọi **chat.postMessage** với **thread_ts** bằng parent timestamp.
6. Slack hiển thị reply trong thread của incident ban đầu.

Nên lưu timestamp ngay sau khi tạo message gốc thành công. Nếu chỉ lưu nội dung mà không lưu channel ID và timestamp, ứng dụng sẽ khó gửi cập nhật vào đúng thread.

## 4. Chọn có broadcast reply ra channel hay không

Theo mặc định, reply hiển thị trong thread. Nếu muốn một reply đồng thời xuất hiện trong channel chính, Slack hỗ trợ trường **reply_broadcast** với giá trị **true** cho reply phù hợp.

Ví dụ payload:

~~~json
{
  "channel": "C012ABCDEF",
  "text": "Sự cố đã được khắc phục.",
  "thread_ts": "1730000000.000100",
  "reply_broadcast": true
}
~~~

Với Slack SDK Java, có thể cấu hình thuộc tính tương ứng trên request:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Sự cố đã được khắc phục.")
        .threadTs(parentTs)
        .replyBroadcast(true)
);
~~~

Chỉ bật broadcast khi thông tin cần được nhìn thấy ở channel mà không cần mở thread. Ví dụ, cập nhật trạng thái incident đã phục hồi có thể cần xuất hiện trong channel chính. Các cập nhật kỹ thuật nhỏ, log bổ sung hoặc trao đổi nội bộ nên ở trong thread để giảm nhiễu.

Broadcast reply không tạo một message gốc mới cho một thread khác. Nó vẫn là reply của thread đã chọn, đồng thời được hiển thị rộng hơn theo cách Slack quy định.

Không dùng broadcast như mặc định cho mọi reply. Với hệ thống cảnh báo, nên phân loại mức độ quan trọng và chỉ broadcast các mốc có ý nghĩa với toàn channel.

## 5. Đọc nội dung thread bằng conversations.replies

Khi cần dựng lại lịch sử một incident, đồng bộ trạng thái hoặc hiển thị toàn bộ trao đổi trong thread, dùng **conversations.replies**. Request cần có channel ID và timestamp của message gốc:

~~~http
GET https://slack.com/api/conversations.replies
Authorization: Bearer <SLACK_BOT_TOKEN>
Content-Type: application/x-www-form-urlencoded

channel=C012ABCDEF&ts=1730000000.000100
~~~

Response chứa message gốc và các reply mà token có quyền xem. Tùy loại conversation, app cần scope đọc lịch sử tương ứng, ví dụ:

| Loại conversation | Scope đọc lịch sử thường dùng |
|---|---|
| Public channel | `channels:history` |
| Private channel | `groups:history` |
| DM 1:1 | `im:history` |
| Group DM | `mpim:history` |

Scope cụ thể còn phụ thuộc loại token, loại conversation và quyền truy cập của app. Bot cần có quyền truy cập conversation; scope đọc lịch sử không tự động thêm bot vào channel riêng tư.

Slack phân trang kết quả. Khi response có **response_metadata.next_cursor**, ứng dụng cần gọi tiếp với cursor đó để lấy các trang còn lại. Không giả định một response luôn chứa toàn bộ thread, đặc biệt khi thread có nhiều reply.

Ví dụ với Slack SDK Java:

~~~java
import com.slack.api.methods.response.conversations.ConversationsRepliesResponse;

public ConversationsRepliesResponse getThread(
        String channelId,
        String parentTs
) throws Exception {

    ConversationsRepliesResponse response = methods.conversationsReplies(request ->
        request.channel(channelId)
            .ts(parentTs)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack could not read thread: " + response.getError()
        );
    }

    return response;
}
~~~

Trong thực tế, cần bổ sung vòng lặp phân trang nếu muốn tải hết thread. Lưu ý rằng **conversations.history** dùng để lấy các message của conversation, còn **conversations.replies** dùng để lấy message gốc và reply của một thread cụ thể.

## 6. Gửi reply vào thread khi dùng Incoming Webhooks

Incoming Webhook cũng có thể gửi reply nếu payload chứa **thread_ts** của một message gốc trong channel gắn với webhook.

Ví dụ:

~~~json
{
  "text": "Đã hoàn tất bước kiểm tra đầu tiên.",
  "thread_ts": "1730000000.000100"
}
~~~

Webhook vẫn gửi vào channel được liên kết khi tạo URL. **thread_ts** chỉ xác định thread trong channel đó; nó không cho phép đổi channel đích.

Có một điểm cần thiết kế trước: phản hồi thành công của Incoming Webhook thường là body `ok`, không cung cấp message timestamp như response của **chat.postMessage**. Nếu ứng dụng cần tạo message gốc rồi lưu timestamp để gửi nhiều reply sau đó, Web API thường thuận tiện hơn vì response trả về **ts**. Nếu dùng webhook, ứng dụng phải có cách đáng tin cậy khác để biết timestamp của message gốc, chẳng hạn nhận message event hoặc lấy lại message bằng API có quyền đọc phù hợp.

Không tự suy ra timestamp từ thời gian gửi của ứng dụng. Thời điểm hệ thống và timestamp Slack không nhất thiết trùng khớp ở độ chính xác cần thiết.

## 7. Cập nhật và xóa message trong vòng đời thread

Ngoài tạo message và reply, hệ thống có thể cần cập nhật trạng thái hoặc xóa message do bot đã gửi.

### 7.1. Cập nhật message bằng chat.update

Dùng **chat.update** với channel ID và timestamp của chính message cần sửa. Nếu cập nhật message gốc, dùng timestamp của message gốc. Nếu cập nhật một reply, dùng timestamp riêng của reply đó.

~~~java
import com.slack.api.methods.response.chat.ChatUpdateResponse;

public void updateMessage(
        String channelId,
        String messageTs,
        String newText
) throws Exception {

    ChatUpdateResponse response = methods.chatUpdate(request ->
        request.channel(channelId)
            .ts(messageTs)
            .text(newText)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack could not update message: " + response.getError()
        );
    }
}
~~~

**thread_ts** không phải tham số định danh message cần cập nhật. Đối với **chat.update**, trường **ts** phải là timestamp của message cụ thể muốn thay đổi.

Bot thường chỉ có thể cập nhật message do chính principal đó gửi và còn tuân theo giới hạn của Slack. Không giả định bot có thể sửa message do thành viên khác gửi.

### 7.2. Xóa message bằng chat.delete

Dùng **chat.delete** với channel ID và timestamp của message do bot gửi:

~~~java
import com.slack.api.methods.response.chat.ChatDeleteResponse;

public void deleteMessage(String channelId, String messageTs)
        throws Exception {

    ChatDeleteResponse response = methods.chatDelete(request ->
        request.channel(channelId)
            .ts(messageTs)
    );

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack could not delete message: " + response.getError()
        );
    }
}
~~~

Chỉ xóa message khi có chính sách nghiệp vụ rõ ràng, ví dụ thu hồi thông báo thử nghiệm hoặc xóa một thông báo được gửi nhầm. Không dùng thao tác xóa để che giấu lịch sử sự cố cần được lưu theo quy trình kiểm toán.

### 7.3. Theo dõi thay đổi từ Slack

Nếu ứng dụng cần biết message bị người dùng sửa hoặc xóa từ Slack client, có thể đăng ký Events API cho các loại message event phù hợp với conversation. Các event như `message_changed` và `message_deleted` giúp đồng bộ trạng thái bên ngoài.

Chỉ bật event và scope đọc cần thiết nếu nghiệp vụ cần đồng bộ hai chiều. Một dịch vụ chỉ gửi thông báo và reply không cần đọc toàn bộ lịch sử message chỉ để biết request gửi thành công.

## 8. Lưu trữ định danh thread trong ứng dụng Java/Spring

Nên có một bản ghi liên kết giữa sự kiện nghiệp vụ và thread Slack. Ví dụ cấu trúc dữ liệu:

~~~sql
CREATE TABLE slack_notification_thread (
    id BIGINT PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    parent_ts VARCHAR(32) NOT NULL,
    business_reference VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, business_reference)
);
~~~

Ý nghĩa:

- **workspace_id** ngăn nhầm thread giữa các workspace.
- **channel_id** xác định conversation chứa thread.
- **parent_ts** lưu timestamp message gốc dưới dạng chuỗi.
- **business_reference** liên kết với incident, deployment hoặc yêu cầu hỗ trợ.
- Ràng buộc duy nhất giúp một sự kiện nghiệp vụ không vô tình tạo nhiều thread gốc khi xử lý lặp.

Khi tạo message gốc, chỉ lưu bản ghi thread sau khi Slack trả về thành công và có timestamp. Nếu hệ thống dùng outbox, có thể lưu trạng thái `PENDING` trước, sau đó cập nhật channel ID và parent timestamp khi gửi thành công.

Không dùng nội dung message làm khóa định danh thread. Hai sự cố có thể có nội dung giống nhau nhưng cần hai thread khác nhau.

## 9. Xử lý lỗi và retry khi gửi vào thread

Các lỗi thường gặp khi thao tác với thread:

| Hiện tượng hoặc mã lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `thread_not_found` | Timestamp không trỏ tới message gốc hợp lệ trong channel | Kiểm tra channel ID và parent timestamp đã lưu |
| `channel_not_found` | Channel ID sai, channel đã bị xóa hoặc app không truy cập được | Xác minh channel và workspace |
| `not_in_channel` | Bot chưa tham gia channel cần gửi | Mời bot vào channel theo chính sách workspace |
| `is_archived` | Channel đã được lưu trữ | Xác nhận channel thay thế và cập nhật cấu hình |
| `missing_scope` | Token thiếu quyền API tương ứng | Bổ sung scope cần thiết, cài lại app và cập nhật credential |
| `cant_update_message` | Bot không có quyền cập nhật message đó hoặc message không thuộc principal hiện tại | Chỉ cập nhật message do bot gửi và kiểm tra timestamp |
| `message_not_found` | Message đã bị xóa hoặc timestamp không đúng | Đọc lại trạng thái thread và quyết định tạo thông báo mới |
| HTTP 429 hoặc `ratelimited` | Vượt giới hạn request | Tôn trọng `Retry-After` và điều tiết hàng đợi |

Khi Slack trả về lỗi quyền hoặc lỗi định danh, sửa cấu hình trước khi gửi lại. Không retry vô hạn cùng một timestamp sai.

Với lỗi 429, đọc header **Retry-After** và chỉ thử lại sau khoảng thời gian được Slack chỉ định. Với lỗi mạng hoặc timeout, kết quả gửi có thể chưa xác định: Slack có thể đã nhận message nhưng ứng dụng chưa nhận response.

Để giảm nguy cơ tạo nhiều thread gốc cho cùng một incident:

- Dùng business reference ổn định.
- Lưu trạng thái gửi theo từng lần thử.
- Chỉ tạo parent mới khi xác định chưa có parent thành công.
- Lưu timestamp ngay khi nhận response thành công.
- Khi timeout không rõ kết quả, đối soát trước khi tạo parent mới.
- Đưa mã incident vào nội dung để người vận hành nhận ra thông báo trùng nếu có.

Không đánh dấu một thread đã tạo thành công chỉ vì client đã gửi request ra mạng. Chỉ cập nhật trạng thái thành công khi nhận response hợp lệ và có timestamp của message gốc.

## 10. Ví dụ luồng incident hoàn chỉnh

Một luồng thông báo có thể được tổ chức như sau:

~~~text
1. Incident service phát hiện lỗi
   |
   v
2. Tạo parent message trong #support-alerts
   |
   v
3. Slack trả về channel_id và parent_ts
   |
   v
4. Lưu incident_id -> workspace_id, channel_id, parent_ts
   |
   +--> 5a. Database đã được xác nhận lỗi
   |        Gửi reply với thread_ts = parent_ts
   |
   +--> 5b. Đội vận hành đang xử lý
   |        Gửi reply với thread_ts = parent_ts
   |
   +--> 5c. Dịch vụ phục hồi
            Gửi reply với thread_ts = parent_ts
            Có thể broadcast reply nếu toàn channel cần biết
~~~

Ví dụ nội dung:

- Parent: :warning: Incident INC-2026-031 — payment-api không kết nối được database.
- Reply 1: Đã xác nhận lỗi tại database cluster db-prod-02.
- Reply 2: Đội vận hành đang chuyển traffic sang node dự phòng.
- Reply 3: :white_check_mark: Dịch vụ đã phục hồi; theo dõi thêm trong 15 phút.

Tất cả reply đều dùng cùng parent timestamp. Nếu cần thông báo phục hồi tới toàn channel, chỉ reply cuối có thể dùng **reply_broadcast: true**. Các cập nhật trung gian giữ trong thread để channel chính không bị lấp đầy bởi log.

## 11. Checklist kiểm thử trước khi triển khai

Dùng workspace và channel thử nghiệm để xác minh:

1. Gửi một parent message bằng **chat.postMessage** và lưu đúng **ts** Slack trả về.
2. Gửi nhiều reply với cùng **thread_ts** và xác nhận tất cả nằm trong một thread.
3. Xác nhận reply dùng timestamp của message gốc, không dùng timestamp của reply trước.
4. Thử gửi reply với channel ID sai hoặc timestamp không tồn tại và kiểm tra cách xử lý lỗi.
5. Gửi reply với **reply_broadcast: true** và xác nhận hành vi hiển thị trong channel.
6. Đọc thread bằng **conversations.replies** và xử lý cursor khi response có phân trang.
7. Cập nhật một reply bằng timestamp riêng của reply đó.
8. Xóa một message thử nghiệm do bot tạo và xác nhận không xóa nhầm parent.
9. Kiểm tra bot không gửi được vào channel mà bot chưa có quyền truy cập.
10. Mô phỏng timeout và xác nhận ứng dụng không tạo parent trùng một cách mù quáng.
11. Xác nhận log lưu channel ID, parent timestamp và business reference nhưng không chứa token.
12. Kiểm tra thông báo dài hoặc nhiều cập nhật được gom trong thread để channel chính dễ theo dõi.

## 12. Nguyên tắc thiết kế

Dùng **chat.postMessage** để tạo message gốc và lấy **ts** từ response. Dùng **thread_ts** bằng timestamp của message gốc cho mọi reply. Lưu timestamp dưới dạng chuỗi cùng workspace ID, channel ID và mã nghiệp vụ để định tuyến chính xác.

Chỉ broadcast reply khi nội dung cần được nhìn thấy ở channel chính. Dùng **conversations.replies** khi cần đọc lại thread, và dùng **chat.update** hoặc **chat.delete** với timestamp riêng của message khi cần quản lý vòng đời. Với Incoming Webhooks, có thể gửi reply bằng **thread_ts**, nhưng cần có nguồn đáng tin cậy để lấy timestamp của message gốc.

Thiết kế như vậy giúp các cảnh báo và cập nhật tiến độ nằm trong đúng thread, giảm nhiễu channel, tránh gửi nhầm message và hỗ trợ truy vết toàn bộ vòng đời thông báo.

## 13. Tài liệu tham khảo chính thức

- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [conversations.replies](https://docs.slack.dev/reference/methods/conversations.replies/)
- [chat.update](https://docs.slack.dev/reference/methods/chat.update/)
- [chat.delete](https://docs.slack.dev/reference/methods/chat.delete/)
- [Working with messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/)
- [Slack message formatting](https://docs.slack.dev/messaging/formatting-message-text/)
