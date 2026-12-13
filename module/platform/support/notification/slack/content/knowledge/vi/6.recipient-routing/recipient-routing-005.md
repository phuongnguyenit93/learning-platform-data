# Phân biệt user ID với conversation ID khi gọi API

Khi gửi thông báo Slack tới một người cụ thể, ứng dụng thường nhận được `user_id` từ sự kiện, dữ liệu nghiệp vụ hoặc kết quả tìm kiếm người dùng. Tuy nhiên, danh tính người dùng và cuộc trò chuyện nhận tin nhắn là hai khái niệm khác nhau. `user_id` nhận diện một người; `conversation_id` nhận diện một cuộc trò chuyện Slack như channel, DM hoặc nhóm DM.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK` trên Java/Spring, phân biệt hai loại ID giúp định tuyến đúng người nhận, tránh gửi nhầm channel và xử lý chính xác các API như `users.info`, `conversations.open`, `chat.postMessage` và `conversations.replies`. Quy tắc thực tế là lấy user ID để xác định người nhận, sau đó xác định conversation ID phù hợp với installation và dùng conversation ID cho các thao tác làm việc với cuộc trò chuyện.

## 1. Hai loại ID đại diện cho hai đối tượng

### User ID: danh tính của một người

User ID nhận diện tài khoản thành viên Slack. Trong payload event, trường `user` thường chứa ID của người thực hiện hành động hoặc người gửi sự kiện. Các phương thức như `users.info` và `users.getPresence` làm việc với user ID vì chúng truy vấn thông tin hoặc trạng thái của một người.

Ví dụ, một sự kiện App Mention có thể chứa `user` là `U012ABCDEF`. Giá trị này cho biết ai đã nhắc bot. Nó không cho biết channel nào đang chứa sự kiện; channel thường được thể hiện bằng trường `channel` riêng trong payload.

### Conversation ID: định danh một cuộc trò chuyện

Conversation ID nhận diện một đối tượng hội thoại trong Slack. Đối tượng đó có thể là public channel, private channel, direct message (DM) giữa bot và một người hoặc một nhóm DM. Các API như `chat.postMessage`, `conversations.history` và `conversations.replies` cần ngữ cảnh cuộc trò chuyện để biết tin nhắn thuộc nơi nào.

Ví dụ, bot có thể mở DM với user `U012ABCDEF` và nhận về conversation ID `D045GHIJKL`. Hai ID cùng liên quan tới một luồng nhắn tin nhưng không biểu diễn cùng một đối tượng: một ID chỉ người, ID còn lại chỉ cuộc trò chuyện.

| Thuộc tính | User ID | Conversation ID |
|---|---|---|
| Đại diện cho | Một thành viên Slack | Một channel hoặc cuộc trò chuyện |
| Dùng với API tiêu biểu | `users.info`, `users.getPresence`, trường `users` của `conversations.open` | `chat.postMessage`, `conversations.history`, `conversations.replies` |
| Ví dụ trong payload | `user` | `channel` |
| Có thể dùng làm khóa thay thế cho nhau? | Không | Không |

Các tiền tố thường gặp như `U`, `C`, `G` hoặc `D` có thể giúp đọc log, nhưng không nên dựa vào tiền tố để tự tạo hoặc suy ra ID. Hãy dùng nguyên giá trị do Slack trả về và coi ID là opaque identifier.

## 2. Đọc đúng trường trong Slack event

Một event thường chứa nhiều định danh khác nhau. Ví dụ payload rút gọn:

```json
{
  "type": "event_callback",
  "team_id": "T012TEAMAB",
  "event": {
    "type": "app_mention",
    "user": "U012USERAB",
    "channel": "C012CHANNEL",
    "ts": "1712345678.000100",
    "text": "@notify kiểm tra dịch vụ thanh toán"
  }
}
```

Trong ví dụ này:

- `team_id` xác định workspace phát sinh event.
- `event.user` xác định người nhắc bot.
- `event.channel` xác định conversation nơi lời nhắc xuất hiện.
- `event.ts` là timestamp của message; nó không phải user ID hoặc conversation ID.

Nếu bot cần trả lời ngay trong channel đã nhận event, dùng `event.channel` làm conversation ID và có thể dùng `event.ts` làm `thread_ts` nếu muốn trả lời trong thread. Nếu bot cần gửi một DM riêng cho người nhắc, dùng `event.user` để mở hoặc tra cứu DM rồi gửi tới conversation ID mà Slack trả về.

```mermaid
flowchart TD
    A[Slack event] --> B[Đọc team_id]
    A --> C[Đọc event.user]
    A --> D[Đọc event.channel]
    C --> E{Muốn gửi tới đâu?}
    D --> F[Trả lời trong conversation hiện tại]
    E -->|Channel hiện tại| F
    E -->|DM riêng cho người dùng| G[conversations.open với user_id]
    G --> H[Lấy channel.id từ response]
    H --> I[chat.postMessage với conversation_id]
    F --> J[chat.postMessage với conversation_id hiện tại]
```

Đừng lấy `user` rồi gán thẳng vào mọi trường có tên `channel`. Tương tự, không dùng `channel` để gọi `users.info`; mỗi API yêu cầu đúng loại định danh của tài nguyên mà nó thao tác.

## 3. Mở DM bằng user ID rồi gửi bằng conversation ID

Khi muốn gửi tin nhắn riêng cho một người, cách rõ ràng và dễ kiểm soát là gọi `conversations.open` với user ID. Slack trả về đối tượng conversation; lấy ID của conversation trong response để gọi `chat.postMessage`.

Luồng tổng quát:

1. Nhận hoặc tra cứu `user_id` của người nhận.
2. Xác định installation/workspace và bot token phù hợp.
3. Gọi `conversations.open` với user ID.
4. Kiểm tra response thành công và lấy `channel.id` (đây là conversation ID của DM).
5. Gọi `chat.postMessage` với conversation ID vừa nhận.
6. Ghi nhận kết quả gửi cùng workspace và conversation ID, không ghi token.

Ví dụ Java dùng Slack SDK:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;
import java.util.List;

public class SlackDirectMessageSender {
    private final MethodsClient methods;

    public SlackDirectMessageSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String sendToUser(String userId, String text) throws Exception {
        ConversationsOpenResponse opened = methods.conversationsOpen(request -> request
            .users(List.of(userId))
        );

        if (!opened.isOk() || opened.getChannel() == null) {
            throw new IllegalStateException(
                "Could not open Slack DM: " + opened.getError()
            );
        }

        String conversationId = opened.getChannel().getId();
        ChatPostMessageResponse posted = methods.chatPostMessage(request -> request
            .channel(conversationId)
            .text(text)
        );

        if (!posted.isOk()) {
            throw new IllegalStateException(
                "Could not send Slack DM: " + posted.getError()
            );
        }

        return conversationId;
    }
}
```

Đây là ví dụ cho một installation và bot token đã được cấp quyền. Trong ứng dụng Spring thực tế, lấy token từ installation tương ứng thay vì truyền token qua request người dùng. `conversations.open` cần scope và quyền phù hợp với loại conversation; gửi message cần quyền `chat:write`. Nếu dùng API tra cứu người dùng, kiểm tra thêm scope đọc user phù hợp.

Một số phương thức gửi tin nhắn có thể chấp nhận user ID như cách chỉ định người nhận DM. Tuy vậy, không nên suy rộng hành vi đó cho mọi API hoặc lưu user ID như thể nó là conversation ID. Mở DM tường minh giúp ứng dụng nhận được ID hội thoại để dùng nhất quán cho gửi tin nhắn, đọc lịch sử hoặc thao tác thread.

## 4. Dùng đúng ID theo từng Slack API

| API | Đầu vào định danh chính | Ý nghĩa |
|---|---|---|
| `users.info` | `user` (user ID) | Lấy hồ sơ của một thành viên |
| `users.list` | Không cần một user ID cụ thể để liệt kê | Trả về danh sách thành viên mà token được phép xem |
| `conversations.open` | `users` (một hoặc nhiều user ID) | Mở hoặc lấy DM/group DM và trả về conversation object |
| `chat.postMessage` | `channel` (conversation ID; một số luồng DM có thể nhận user ID theo hành vi API) | Đăng message vào conversation |
| `chat.postEphemeral` | `channel` và `user` | Gửi nội dung chỉ hiển thị với một user trong conversation |
| `conversations.history` | `channel` (conversation ID) | Đọc lịch sử của conversation |
| `conversations.replies` | `channel` và `ts` | Đọc thread trong conversation |
| `chat.update` | `channel` và `ts` | Cập nhật message đã có trong conversation |

Điểm đáng chú ý là `chat.postEphemeral` cần cả hai loại ID: `channel` xác định nơi hiển thị, còn `user` xác định người duy nhất được nhìn thấy nội dung. Đây là ví dụ rõ ràng cho thấy hai định danh có vai trò bổ sung chứ không thay thế nhau.

## 5. Conversation ID, channel ID và thread timestamp

Trong Slack API, conversation là khái niệm chung cho các loại hội thoại. Channel ID thường được dùng làm tên trường API, nhưng giá trị đó có thể đại diện cho public channel, private channel hoặc DM. Do đó, khi đọc `channel` trong API request, hiểu nó là conversation ID trong ngữ cảnh endpoint đó.

Thread lại là một lớp định danh khác. `thread_ts` là timestamp của message gốc trong conversation, không phải conversation ID và cũng không phải user ID. Muốn trả lời trong thread, phải cung cấp cả conversation ID đúng và `thread_ts` thuộc chính conversation đó.

Ví dụ:

```java
String conversationId = "C012CHANNEL";
String parentMessageTs = "1712345678.000100";

methods.chatPostMessage(request -> request
    .channel(conversationId)
    .threadTs(parentMessageTs)
    .text("Đang kiểm tra và sẽ cập nhật kết quả tại đây.")
);
```

Không dùng `user_id` làm `thread_ts`, không dùng timestamp làm channel ID và không mang thread timestamp từ conversation này sang conversation khác.

## 6. Định tuyến trong ứng dụng đa workspace

Một user ID chỉ có ý nghĩa trong ngữ cảnh Slack mà nó được cung cấp. Với ứng dụng cài ở nhiều workspace hoặc Enterprise Grid, không nên tra cứu DM chỉ bằng một chuỗi `user_id` trên toàn hệ thống. Hãy gắn thông tin người nhận với installation/workspace đã phát sinh event hoặc đã được cấu hình.

Một khóa định tuyến nội bộ có thể gồm:

| Trường | Mục đích |
|---|---|
| `installationId` | Chọn cài đặt Slack và credential tương ứng |
| `enterpriseId` | Ghi nhận organization nếu có |
| `teamId` | Xác định workspace của installation hoặc event |
| `userId` | Xác định người nhận trong ngữ cảnh workspace |
| `conversationId` | Conversation ID được Slack trả về khi mở DM hoặc lấy từ event |
| `threadTs` | Thread gốc nếu thông báo cần phản hồi theo thread |

Luồng định tuyến nên làm theo thứ tự: xác định installation từ event hoặc tenant; lấy token của installation; xác minh user ID thuộc ngữ cảnh được phép; mở DM hoặc lấy conversation ID hợp lệ; cuối cùng gửi message. Nếu không tìm được installation phù hợp hoặc không thể xác định workspace, dừng gửi và ghi nhận lỗi cấu hình thay vì thử token mặc định.

Không giả định một user có cùng một conversation ID DM trong mọi workspace. DM là một conversation cụ thể gắn với ngữ cảnh cài đặt và các thành viên tham gia. Khi cần lưu cache mapping `user_id` sang DM conversation ID, khóa cache theo installation/workspace và user ID, đặt thời hạn phù hợp, đồng thời xử lý trường hợp API trả về lỗi hoặc mapping không còn dùng được.

## 7. Các lỗi thường gặp khi trộn lẫn ID

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `users.info` báo user không hợp lệ | Truyền conversation ID vào trường `user` | Lấy user ID từ event hoặc danh sách user phù hợp |
| Gửi message thất bại vì channel không hợp lệ | Truyền user ID vào API cần conversation ID hoặc dùng conversation không thuộc installation hiện tại | Gọi `conversations.open` rồi dùng `channel.id` trả về |
| Tin nhắn xuất hiện sai nơi | Dùng channel ID của event khác hoặc mapping cũ | Kiểm tra `team_id`, installation và destination mapping |
| Không đọc được thread | Dùng `thread_ts` sai hoặc channel không khớp | Dùng cặp conversation ID và timestamp gốc từ cùng một message |
| `chat.postEphemeral` không hiển thị | User không thuộc conversation, hoặc `user` và `channel` bị đảo | Truyền đúng channel ID và user ID; kiểm tra user có mặt trong conversation theo yêu cầu API |
| DM không mở được | Thiếu scope, token sai installation hoặc user không khả dụng trong workspace | Kiểm tra scope, installation, trạng thái user và response `conversations.open` |

Không xử lý mọi lỗi bằng cách thử lần lượt user ID, channel ID hoặc tên channel. Cách thử ngẫu nhiên có thể làm tăng request, gây khó truy vết và tạo nguy cơ gửi nhầm. Hãy kiểm tra kiểu định danh theo hợp đồng của endpoint trước khi gửi.

## 8. Kiểm thử định tuyến user và conversation

Các kiểm thử nên xác nhận loại ID được chuyển đúng qua từng lớp:

1. **Event trong channel:** `event.user` được giữ làm người gửi; `event.channel` được dùng để trả lời trong conversation hiện tại.
2. **DM riêng:** resolver gọi `conversations.open` với user ID và sender dùng conversation ID trong response.
3. **Sai loại ID:** truyền conversation ID vào `users.info` hoặc user ID vào endpoint chỉ nhận conversation phải bị phát hiện trong unit test.
4. **Đa workspace:** cùng một user key trong hai installation khác nhau phải chọn credential và mapping theo đúng workspace.
5. **Thread:** cặp `channel` và `thread_ts` phải đến từ cùng một conversation.
6. **Ephemeral message:** request chứa đúng conversation ID và user ID; kiểm tra người nhận có quyền xem trong conversation.
7. **API lỗi:** khi `conversations.open` hoặc `chat.postMessage` trả `ok=false`, không ghi nhận thông báo đã gửi thành công.
8. **Cache mapping:** mapping hết hạn hoặc không còn hợp lệ được làm mới bằng API thay vì gửi lặp vô hạn tới ID cũ.

Với unit test cho sender, mock `MethodsClient` để xác nhận `conversations.open` nhận user ID và `chat.postMessage` nhận conversation ID từ response. Không chỉ kiểm tra message text; cần kiểm tra chính xác các đối số định tuyến. Với integration test, dùng workspace thử nghiệm và user bot có quyền phù hợp, tránh gửi thông báo thử vào channel production.

## 9. Nguyên tắc ghi nhớ

User ID trả lời câu hỏi “ai là người nhận hoặc người thực hiện hành động?”. Conversation ID trả lời câu hỏi “tin nhắn thuộc cuộc trò chuyện nào?”. Một event có thể chứa cả hai vì Slack cần biểu diễn người gửi và nơi diễn ra hành động. Đối với DM, dùng user ID để mở hoặc xác định cuộc trò chuyện, rồi dùng conversation ID do Slack trả về cho các thao tác hội thoại. Khi làm việc với thread, bổ sung timestamp gốc trong đúng conversation.

Giữ riêng các trường `team_id`, `user_id`, `conversation_id` và `thread_ts` trong mô hình dữ liệu, đồng thời chọn credential theo installation. Cách này giúp Java/Spring định tuyến thông báo đúng người nhận qua Slack Web API hoặc Slack SDK, giữ được ngữ cảnh workspace và giảm lỗi do trộn lẫn các loại ID.
