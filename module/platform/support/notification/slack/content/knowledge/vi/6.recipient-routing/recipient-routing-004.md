# conversations.open và gửi thông báo trực tiếp theo quyền được cấp

Khi một cảnh báo chỉ liên quan tới một người, ứng dụng có thể gửi thông báo vào cuộc trò chuyện trực tiếp (DM) của người đó. Với Slack Web API, luồng rõ ràng là xác định Slack user ID của người nhận, gọi **conversations.open** để mở hoặc lấy lại DM, rồi dùng **chat.postMessage** để gửi message vào channel ID mà Slack trả về.

Việc gửi DM cần được kiểm soát ở cả hai lớp: Slack app phải có token và OAuth scopes phù hợp, còn ứng dụng phải có quy tắc xác định ai được nhận loại thông báo nào. Có quyền gọi API không đồng nghĩa với việc mọi message đều phù hợp để gửi trực tiếp cho mọi thành viên.

## 1. Phân biệt DM, group DM và channel

- **DM một-một (IM)** là cuộc trò chuyện trực tiếp giữa bot hoặc người gọi API và một người dùng Slack.
- **Group DM (MPIM)** là cuộc trò chuyện trực tiếp có nhiều người tham gia. Đây là một cuộc trò chuyện chung, nên tất cả thành viên có thể nhìn thấy nội dung và danh sách người tham gia.
- **Channel** là nơi thông báo được gửi tới một nhóm đã được tổ chức theo dõi. Channel có thể public hoặc private.

Hãy chọn đích nhận theo mục đích:

| Nhu cầu | Đích phù hợp |
|---|---|
| Cảnh báo cần một cá nhân xử lý | DM một-một |
| Cập nhật riêng cho một người phụ trách | DM một-một |
| Cùng trao đổi về một sự cố giữa một nhóm nhỏ đã xác định | Group DM hoặc thread trong channel sự cố |
| Cảnh báo cần cả nhóm trực cùng quan sát | Channel chuyên trách |
| Thông báo chung cho nhiều nhóm | Channel theo nhóm hoặc quy trình thông báo đã được phê duyệt |

Không tạo một group DM lớn để thay thế channel thông báo. Group DM làm lộ danh sách người tham gia cho nhau, khó quản lý khi thành viên thay đổi và có thể tạo nhiều cuộc trò chuyện rời rạc. Nếu mỗi người cần nhận nội dung riêng, mở DM riêng cho từng người.

## 2. Luồng gửi DM bằng Slack Web API

**conversations.open** mở một DM hoặc trả về cuộc trò chuyện hiện có cho tập người dùng được chỉ định. Với DM một-một, truyền Slack user ID của người nhận trong trường **users**. Response chứa đối tượng conversation, trong đó có **id** của DM.

Sau đó gọi **chat.postMessage** với channel ID vừa nhận. Không truyền display name hoặc email vào trường **channel**; API cần ID của conversation. Không tự tạo channel ID và không giả định ID DM có thể suy ra từ user ID.

~~~mermaid
sequenceDiagram
    participant App as Java/Spring
    participant Slack as Slack Web API
    participant User as Người nhận
    App->>App: Kiểm tra chính sách và Slack user ID
    App->>Slack: conversations.open(users=userId)
    Slack-->>App: conversation.id
    App->>Slack: chat.postMessage(channel=conversation.id)
    Slack-->>App: ok, message ts
    Slack-->>User: Message trong DM
~~~

**conversations.open** có thể trả về DM đã tồn tại thay vì tạo một cuộc trò chuyện mới. Vì vậy, ứng dụng nên coi response của Slack là nguồn xác định channel ID, không cần giả định mỗi lần gửi sẽ sinh một DM mới.

## 3. Chuẩn bị danh tính người nhận

### Dùng Slack user ID

Trong dữ liệu nghiệp vụ, người nhận thường được biểu diễn bằng tài khoản nội bộ, vai trò hoặc nhóm trực. Trước khi gọi Slack, chuyển thông tin đó thành Slack user ID đã được xác minh.

Ví dụ ánh xạ:

| Khóa người nhận nội bộ | Slack user ID | Mục đích |
|---|---|---|
| **payment-oncall** | ID Slack của người trực thanh toán | Cảnh báo thanh toán nghiêm trọng |
| **support-owner-42** | ID Slack của người phụ trách yêu cầu | Cập nhật riêng về yêu cầu |
| **incident-commander** | ID Slack của người chỉ huy sự cố | Thông báo cần quyết định |

Các khóa và ID trong bảng chỉ là ví dụ. ID thực tế phải lấy từ workspace đã cài Slack app và được lưu trong cấu hình hoặc kho ánh xạ có kiểm soát. Không suy ra user ID từ display name, tên đăng nhập hoặc email.

Nên lưu ánh xạ giữa định danh nội bộ và Slack user ID cùng workspace/team ID. Một user ID thuộc workspace này không nên được dùng với token của workspace khác. Khi người dùng rời workspace hoặc thay đổi vai trò, cập nhật ánh xạ theo quy trình provisioning của tổ chức.

### Có nên tra cứu bằng email?

Nếu hệ thống chỉ có email, có thể tra cứu Slack user bằng API phù hợp, nhưng cách này đòi hỏi scope đọc email người dùng, thường là **users:read.email**, và làm tăng phạm vi dữ liệu cá nhân mà ứng dụng xử lý. Ưu tiên đồng bộ Slack user ID qua quy trình quản lý danh tính hoặc lưu ánh xạ khi người dùng liên kết tài khoản.

Nếu buộc phải tra cứu bằng email:

- Chỉ thực hiện khi có mục đích nghiệp vụ và quyền phù hợp.
- Chuẩn hóa email và xử lý trường hợp không tìm thấy hoặc có dữ liệu không nhất quán.
- Không ghi email đầy đủ vào log nếu không cần thiết.
- Không dùng kết quả tra cứu chưa xác minh để gửi thông báo nhạy cảm.

## 4. OAuth scopes và quyền cần có

Mỗi phương thức Slack API yêu cầu token type và scope phù hợp. Với luồng DM một-một, thông thường cần quyền mở DM (**im:write**) và quyền gửi message (**chat:write**). Nếu mở group DM, cần quyền tương ứng cho MPIM (**mpim:write**) cùng quyền gửi message. Hãy kiểm tra yêu cầu scope hiện hành của từng phương thức trong tài liệu Slack và khai báo đúng nhóm bot token scopes hoặc user token scopes.

| Tác vụ | Scope thường cần |
|---|---|
| Mở hoặc lấy lại DM một-một bằng **conversations.open** | **im:write** |
| Mở hoặc lấy lại group DM bằng **conversations.open** | **mpim:write** |
| Gửi message vào DM bằng **chat.postMessage** | **chat:write** |
| Tra cứu user bằng email nếu thật sự cần | **users:read.email** cùng quyền đọc user phù hợp |

Với backend gửi cảnh báo dưới danh tính bot, ưu tiên bot token và bot scopes. Không thêm user scopes chỉ vì bot scope đang thiếu. Sau khi thay đổi scopes, thực hiện lại quy trình cài đặt/ủy quyền để token được cấp các quyền mới.

Scope chỉ cho phép app gọi API trong phạm vi được cấp. Nó không thay thế chính sách nội bộ về người nhận, sự đồng ý nhận thông báo hoặc quyền truy cập dữ liệu nghiệp vụ. Nếu workspace admin giới hạn DM hoặc app không được phép nhắn cho một số nhóm người dùng, phải tuân theo chính sách đó.

## 5. Mở DM và gửi message bằng Slack Java SDK

Thêm Slack Java SDK vào dự án và tạo **MethodsClient** từ bot token đã được nạp an toàn. Ví dụ dưới đây mở DM với một người dùng, kiểm tra response, rồi gửi message tới conversation ID do Slack trả về:

~~~java
import java.io.IOException;

import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;

public class SlackDirectMessageSender {
    private final MethodsClient methods;

    public SlackDirectMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String sendToUser(String slackUserId, String text)
            throws IOException, SlackApiException {
        if (slackUserId == null || slackUserId.isBlank()) {
            throw new IllegalArgumentException("Slack user ID is required");
        }
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Message text must not be blank");
        }

        ConversationsOpenResponse opened = methods.conversationsOpen(request ->
            request.users(slackUserId)
        );

        if (!opened.isOk()
                || opened.getChannel() == null
                || opened.getChannel().getId() == null) {
            throw new SlackDeliveryException(
                "Unable to open Slack DM: " + opened.getError()
            );
        }

        String dmChannelId = opened.getChannel().getId();
        ChatPostMessageResponse posted = methods.chatPostMessage(request ->
            request.channel(dmChannelId).text(text)
        );

        if (!posted.isOk()) {
            throw new SlackDeliveryException(
                "Unable to send Slack DM: " + posted.getError()
            );
        }

        return posted.getTs();
    }
}
~~~

**SlackDeliveryException** trong ví dụ là exception runtime do ứng dụng định nghĩa. Đoạn mã giả định **MethodsClient** đã được cấu hình bằng bot token và các scopes cần thiết. Khi dùng trong Spring, inject client qua constructor thay vì tạo client mới cho từng message.

Giá trị trả về là timestamp (**ts**) của message vừa gửi. Có thể lưu timestamp cùng mã sự kiện nội bộ nếu cần gửi cập nhật liên quan vào thread của DM. Nếu chỉ gửi một thông báo độc lập, không cần lưu thêm dữ liệu hội thoại ngoài những gì chính sách lưu trữ yêu cầu.

## 6. Gửi group DM khi thật sự cần

**conversations.open** cũng có thể mở group DM bằng cách truyền danh sách user ID phân tách bằng dấu phẩy. Ví dụ về cách gọi:

~~~java
ConversationsOpenResponse opened = methods.conversationsOpen(request ->
    request.users("U01234567,U07654321")
);
~~~

Danh sách trong ví dụ là ID giả. Với group DM, cần scope **mpim:write** và quyền gửi message phù hợp. Chỉ dùng group DM khi tất cả người tham gia cần cùng nhìn thấy một nội dung và việc chia sẻ danh sách người tham gia là phù hợp.

Nếu mục tiêu là gửi cùng một cảnh báo cho nhiều người nhưng mỗi người nhận riêng, lặp qua danh sách Slack user ID đã được cho phép và mở DM một-một cho từng người. Cần giới hạn tốc độ và xử lý lỗi theo từng người để một recipient lỗi không làm mất kết quả của những recipient còn lại.

Trước khi gửi group DM, hãy xác nhận danh sách thành viên sau khi chuẩn hóa và loại bỏ ID trùng. Không lấy danh sách user tùy ý từ request công khai để mở cuộc trò chuyện chung.

## 7. Quyết định ai được nhận DM

Đừng gửi DM chỉ vì đã biết Slack user ID. Bộ định tuyến nên áp dụng chính sách rõ ràng trước khi gọi Slack:

1. Xác định loại sự kiện và mức độ nghiêm trọng.
2. Tìm vai trò hoặc người chịu trách nhiệm trong hệ thống nghiệp vụ.
3. Tra ánh xạ Slack user ID thuộc đúng workspace.
4. Kiểm tra người nhận có bật loại thông báo đó và có được phép nhận dữ liệu tương ứng không.
5. Chọn DM, channel hoặc thread theo quy tắc đã cấu hình.
6. Ghi nhận quyết định định tuyến bằng event ID và destination key không nhạy cảm.

Ví dụ, cảnh báo thanh toán mức nghiêm trọng cao có thể gửi DM cho người trực thanh toán, đồng thời gửi một bản tóm tắt vào channel vận hành. Thông báo trạng thái thông thường có thể chỉ cập nhật channel hoặc thread để tránh tạo quá nhiều DM.

Nên có tùy chọn người nhận cho các thông báo không khẩn cấp: bật/tắt theo loại sự kiện, giờ yên tĩnh hoặc kênh ưa thích. Với cảnh báo bắt buộc theo chính sách vận hành, quy định rõ ngoại lệ, người chịu trách nhiệm và cách kiểm toán. Không coi Slack OAuth scope là sự đồng ý nhận mọi loại thông báo.

## 8. Nội dung DM và dữ liệu nhạy cảm

DM vẫn là nội dung được lưu trong workspace và có thể xuất hiện trong lịch sử, tìm kiếm, retention hoặc công cụ quản trị theo chính sách của tổ chức. Không gửi token, mật khẩu, dữ liệu thanh toán đầy đủ, thông tin cá nhân không cần thiết hoặc stack trace nguyên bản vào DM.

Một thông báo hữu ích thường gồm:

- Tiêu đề ngắn và mức độ ưu tiên.
- Dịch vụ hoặc thành phần phát sinh sự kiện.
- Mã sự kiện/correlation ID để truy vết.
- Thời điểm xảy ra và môi trường.
- Tóm tắt tác động cùng hành động cần thực hiện.
- Liên kết tới hệ thống nội bộ có xác thực nếu cần xem chi tiết.

Với nội dung có dữ liệu không tin cậy, dùng cơ chế serialize JSON của SDK và chọn format phù hợp. Không nối chuỗi JSON thủ công. Nếu dùng Block Kit, cung cấp **text** dự phòng và xử lý ký tự người dùng nhập trước khi đưa vào phần **mrkdwn**.

## 9. Lỗi khi mở DM hoặc gửi trực tiếp

Hai bước mở conversation và gửi message có thể thất bại độc lập. Hãy ghi nhận rõ bước lỗi để xử lý đúng nguyên nhân.

| Lỗi hoặc tình huống | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| **missing_scope** khi mở DM | Thiếu scope mở IM/MPIM | Kiểm tra token type, thêm scope cần thiết và cài lại app |
| Không tìm thấy hoặc không nhìn thấy user | Sai Slack user ID, user thuộc workspace khác hoặc app không có quyền tra cứu | Xác minh workspace và ánh xạ người nhận |
| Không mở được DM theo chính sách workspace | App hoặc hành động bị giới hạn | Kiểm tra chính sách admin và quy tắc recipient |
| **not_allowed_token_type** | Phương thức không chấp nhận loại token đang dùng | Dùng token type được phương thức yêu cầu |
| **channel_not_found** khi gửi | Channel ID lấy từ response không hợp lệ hoặc token không truy cập được | Kiểm tra response **conversations.open**, workspace và quyền |
| **missing_scope** khi gửi | Thiếu **chat:write** | Cấp đúng scope và cài lại app |
| HTTP 429 | Rate limit | Tôn trọng **Retry-After** trước khi thử lại |
| HTTP 5xx hoặc lỗi mạng | Slack hoặc kết nối tạm thời gặp sự cố | Retry có giới hạn và backoff |

Với Web API, kiểm tra cả HTTP status lẫn trường **ok** và **error** trong JSON. Không xem HTTP 200 là gửi thành công nếu **ok** là false. Không ghi nguyên token, nội dung DM hoặc response nhạy cảm vào log.

## 10. Retry, chống trùng và giới hạn tốc độ

Việc mở DM và gửi message là hai request riêng. Nếu **conversations.open** thành công nhưng **chat.postMessage** gặp timeout, Slack có thể đã nhận message dù ứng dụng không nhận được response. Gửi lại ngay có thể tạo message trùng.

Một quy trình gửi bền vững nên:

- Gán **eventId** ổn định cho mỗi thông báo.
- Lưu trạng thái theo cặp event ID và recipient ID.
- Ghi nhận kết quả mở DM riêng với kết quả gửi message.
- Giới hạn số lần thử và dùng exponential backoff có jitter cho lỗi tạm thời.
- Tôn trọng **Retry-After** khi Slack trả HTTP 429.
- Không retry liên tục với lỗi quyền, user không tồn tại hoặc token bị thu hồi.
- Có trạng thái cuối như sent, retrying, failed hoặc cần xử lý thủ công.

Nếu gửi cho nhiều người, giới hạn đồng thời và rate limit theo workspace/loại API. Lỗi của một người nhận nên được ghi nhận độc lập; không gửi lại cho tất cả chỉ vì một DM thất bại. Cân nhắc gộp các cập nhật lặp lại vào một thread hoặc channel thay vì gửi nhiều DM liên tiếp.

## 11. Phương án dự phòng khi không gửi được DM

DM có thể không phù hợp nếu user ID chưa được ánh xạ, người dùng không còn thuộc workspace, app thiếu quyền hoặc chính sách tổ chức không cho phép. Khi đó, ứng dụng cần một quy tắc dự phòng được định nghĩa trước:

- Chuyển cảnh báo tới channel vận hành đã phê duyệt.
- Đưa thông báo vào hàng đợi để xử lý sau khi ánh xạ hoặc quyền được sửa.
- Ghi nhận sự kiện trong hệ thống nội bộ và báo cho nhóm chịu trách nhiệm qua kênh dự phòng độc lập.

Không tự động chuyển một message riêng tư sang channel rộng hơn. Trước khi fallback, kiểm tra mức độ nhạy cảm của nội dung và quyền của người nhận mới. Nếu không có đích dự phòng an toàn, đánh dấu lỗi và yêu cầu xử lý thay vì làm lộ dữ liệu.

## 12. Kiểm thử luồng DM

Kiểm thử phần lớn logic bằng mock hoặc HTTP client giả lập, sau đó xác nhận một luồng nhỏ trong workspace phát triển:

1. **conversations.open** trả về DM hiện có; ứng dụng dùng đúng channel ID từ response.
2. Slack mở DM mới; ứng dụng gửi message tới conversation ID vừa nhận.
3. Slack trả **ok: false** khi mở DM; ứng dụng không gọi **chat.postMessage**.
4. Mở DM thành công nhưng gửi message thất bại; trạng thái ghi nhận đúng bước lỗi.
5. Recipient ID sai hoặc thuộc workspace khác; ứng dụng không gửi nhầm tới người khác.
6. Thiếu **im:write** hoặc **chat:write**; lỗi quyền được phân loại, không retry vô hạn.
7. HTTP 429 có **Retry-After**; worker chờ đúng khoảng thời gian.
8. Timeout sau khi gửi; trạng thái hỗ trợ đối soát để hạn chế message trùng.
9. Gửi tới nhiều recipient; lỗi của một người không làm mất kết quả của người còn lại.
10. Log không chứa token, email đầy đủ hoặc nội dung nhạy cảm.

Kiểm thử tích hợp nên dùng user thử nghiệm có chủ đích, channel/workspace sandbox và nội dung giả lập. Không gửi message thử tới nhân viên thật hoặc workspace production khi chưa có phê duyệt.

## 13. Checklist định tuyến và gửi DM

- [ ] Đã xác định DM một-một, group DM hay channel là đích phù hợp.
- [ ] Recipient được ánh xạ sang Slack user ID thuộc đúng workspace.
- [ ] Đã kiểm tra chính sách nhận thông báo và quyền truy cập dữ liệu.
- [ ] Token có scope mở DM phù hợp (**im:write** hoặc **mpim:write**).
- [ ] Token có **chat:write** để gửi message.
- [ ] Ứng dụng gọi **conversations.open** và lấy channel ID từ response.
- [ ] Ứng dụng kiểm tra **ok** trước khi gọi **chat.postMessage**.
- [ ] Retry có giới hạn, tôn trọng **Retry-After** và có cơ chế chống trùng.
- [ ] Fallback không làm lộ nội dung sang người nhận rộng hơn.
- [ ] Đã kiểm thử trong workspace sandbox và không log secret.

Khi tuân thủ các bước này, ứng dụng Java/Spring có thể gửi thông báo trực tiếp tới đúng người nhận bằng Slack Web API, đồng thời kiểm soát được danh tính, quyền, nội dung và tình huống lỗi.
