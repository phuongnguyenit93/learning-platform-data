# Tra cứu người dùng theo email và đánh giá phạm vi quyền bổ sung

Khi một ứng dụng Java/Spring cần gửi thông báo Slack cho một nhân viên cụ thể, dữ liệu nghiệp vụ thường có email của người nhận trong khi Slack Web API cần user ID để mở cuộc trò chuyện trực tiếp. Phương thức `users.lookupByEmail` giúp ánh xạ email sang hồ sơ người dùng Slack. Để gọi phương thức này, bot token cần scope `users:read.email`; nếu ứng dụng tiếp tục mở DM và gửi tin, nó còn cần các quyền tương ứng với hai thao tác đó.

Bài học này thuộc chương **Định tuyến người nhận** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là tra cứu người dùng theo email, hiểu dữ liệu mà scope bổ sung cho phép truy cập và quyết định khi nào nên cấp quyền đó.

Sau bài học, bạn có thể:

- Giải thích vì sao email cần được ánh xạ sang Slack user ID trước khi mở DM.
- Dùng `users.lookupByEmail` với scope `users:read.email`.
- Phân biệt scope tra cứu email với scope mở DM và gửi tin.
- Đánh giá rủi ro riêng tư khi ứng dụng truy cập địa chỉ email của thành viên workspace.
- Xử lý trường hợp không tìm thấy người dùng, thiếu scope hoặc không mở được DM mà không gửi nhầm người.

## 1. Vì sao cần tra cứu email?

Hệ thống hỗ trợ thường nhận một sự kiện từ nghiệp vụ với thông tin người phụ trách, ví dụ email của nhân viên trực ca hoặc người đã tạo yêu cầu. Slack API cần định danh người dùng trong workspace để mở DM. Email và Slack user ID là hai loại định danh khác nhau:

- Email là thuộc tính trong hệ thống danh tính hoặc hồ sơ người dùng. Nó có thể thay đổi theo tổ chức hoặc chính sách tài khoản.
- Slack user ID là định danh của một thành viên trong một workspace, thường có dạng như `U012ABCDEF0`. Ứng dụng dùng ID này để tham chiếu người dùng qua API.
- Conversation ID là định danh cuộc trò chuyện DM được Slack trả về khi ứng dụng mở DM. Đây là giá trị dùng làm đích gửi trong `chat.postMessage`.

Luồng định tuyến cá nhân thường gồm ba bước:

1. Nhận email người nhận từ nguồn dữ liệu nghiệp vụ đáng tin cậy.
2. Gọi `users.lookupByEmail` để lấy Slack user ID.
3. Gọi `conversations.open` với user ID để mở hoặc lấy DM conversation, rồi dùng conversation ID trả về để gửi tin bằng `chat.postMessage`.

Không truyền email trực tiếp vào trường `channel` của `chat.postMessage`. Cũng không dùng user ID như thể nó luôn là conversation ID. Mỗi bước có đầu vào và quyền riêng: tra cứu email tạo ra user ID; mở DM tạo ra conversation ID; gửi tin sử dụng conversation ID.

## 2. `users.lookupByEmail` và scope `users:read.email`

Phương thức `users.lookupByEmail` tìm thành viên trong workspace theo địa chỉ email và trả về hồ sơ người dùng tương ứng, bao gồm Slack user ID. Email được truyền vào phải khớp với địa chỉ email mà Slack lưu cho thành viên. Phương thức này cần scope `users:read.email` trên token được sử dụng.

Scope `users:read.email` cho phép ứng dụng xem địa chỉ email của người dùng trong workspace. Đây là dữ liệu cá nhân và có thể được dùng để liên kết tài khoản Slack với hồ sơ trong hệ thống bên ngoài. Vì vậy, chỉ cấp scope này khi chức năng định tuyến thực sự cần tra cứu email.

Ví dụ khai báo bot token scope trong cấu hình Slack app:

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
      - users:read.email
```

Đoạn YAML trên minh họa hai quyền cho một luồng có tra cứu email và gửi tin. Nó không phải manifest đầy đủ cho mọi Slack app. Chỉ thêm scope `users:read.email` khi ứng dụng cần ánh xạ email sang user ID; nếu ứng dụng đã lưu user ID hợp lệ từ một nguồn được quản lý và không tra cứu email, có thể không cần quyền này.

Phân biệt các scope thường liên quan:

| Scope | Mục đích | Khi nào cần |
|---|---|---|
| `users:read.email` | Tra cứu hoặc truy cập địa chỉ email của thành viên theo API được hỗ trợ | Khi gọi `users.lookupByEmail` bằng token cần quyền này |
| `users:read` | Đọc thông tin thành viên theo các phương thức người dùng tương ứng | Khi ứng dụng còn gọi các phương thức đọc hồ sơ hoặc danh sách người dùng cần scope này |
| `im:write` | Mở hoặc tạo DM bằng `conversations.open` | Khi ứng dụng cần mở DM trước khi gửi |
| `chat:write` | Gửi tin bằng `chat.postMessage` | Khi ứng dụng gửi thông báo bằng Web API |

Không thêm `users:read` chỉ vì đã thêm `users:read.email`. Hai scope phục vụ các nhu cầu khác nhau; hãy kiểm tra scope của từng phương thức API mà ứng dụng thực sự gọi. Tương tự, `chat:write.public` không giúp tra cứu người dùng và không thay thế `users:read.email`.

Sau khi thêm scope vào Slack app, cần cài đặt lại ứng dụng hoặc hoàn tất lại quy trình OAuth để token được cấp quyền mới. Việc sửa cấu hình scope mà vẫn dùng token cũ không bảo đảm request có quyền bổ sung.

## 3. Đánh giá có cần cấp quyền bổ sung hay không

Trước khi thêm scope, hãy xác định ứng dụng có thật sự cần tra cứu email tại thời điểm gửi hay không.

**Trường hợp đã có Slack user ID đáng tin cậy:** nếu hệ thống danh tính hoặc quy trình đăng ký đã lưu user ID đúng workspace và có cơ chế cập nhật khi người dùng thay đổi tài khoản, ứng dụng có thể dùng ID đó để mở DM. Khi không gọi `users.lookupByEmail`, không cần cấp `users:read.email` chỉ để gửi tin.

**Trường hợp chỉ có email:** nếu nguồn nghiệp vụ chỉ cung cấp email và không có bảng ánh xạ email sang Slack user ID, `users.lookupByEmail` là một cách tra cứu phù hợp. Khi đó cần `users:read.email`, đồng thời phải giới hạn việc tra cứu vào những email có nhu cầu thông báo hợp lệ.

**Trường hợp cần danh bạ hoặc hồ sơ rộng hơn:** nếu chức năng còn liệt kê thành viên, đọc hồ sơ hoặc đồng bộ danh bạ, hãy đánh giá các scope đọc tương ứng như `users:read`. Không cấp quyền đọc danh bạ rộng hơn chỉ để giải quyết một lần tra cứu email.

**Trường hợp gửi tới channel cố định:** nếu thông báo luôn đi vào một channel được cấu hình, Incoming Webhook hoặc bot token có `chat:write` có thể đáp ứng nhu cầu. Không cần tra cứu người dùng theo email nếu không có DM cá nhân.

Ma trận quyết định:

| Nhu cầu | Quyền cần xem xét | Quyết định |
|---|---|---|
| Gửi vào channel đã biết bằng Web API | `chat:write` | Không cần `users:read.email` |
| Tra cứu email để tìm Slack user ID | `users:read.email` | Cấp nếu chức năng thực sự cần tra cứu |
| Mở DM từ user ID | `im:write` | Cấp khi ứng dụng gọi `conversations.open` |
| Gửi tin vào DM đã mở | `chat:write` | Dùng conversation ID trả về từ Slack |
| Đọc danh sách hoặc hồ sơ người dùng bằng phương thức khác | Scope tương ứng, có thể gồm `users:read` | Chỉ cấp nếu có chức năng đó |

Quyền nên được xét theo toàn bộ chuỗi thao tác. Một ứng dụng tra cứu email, mở DM và gửi tin cần quyền cho cả ba bước; một ứng dụng chỉ gửi vào channel không cần thêm quyền đọc email. Cấp scope theo từng tính năng giúp giảm lượng dữ liệu cá nhân mà token có thể truy cập.

## 4. Quy trình tra cứu và định tuyến an toàn

Một quy trình có thể triển khai trong ứng dụng hỗ trợ như sau:

1. Xác thực sự kiện và xác định người nhận từ hệ thống nghiệp vụ hoặc dữ liệu phân công.
2. Kiểm tra email có tồn tại, đúng định dạng và thuộc nguồn dữ liệu được phép sử dụng.
3. Gọi `users.lookupByEmail` bằng bot token có scope `users:read.email`.
4. Kiểm tra phản hồi thành công và lấy user ID từ hồ sơ trả về.
5. Mở DM bằng `conversations.open` nếu chưa có conversation ID hợp lệ.
6. Gửi tin tới conversation ID bằng `chat.postMessage` với bot token có `chat:write`.
7. Lưu mã sự kiện, user ID, conversation ID, timestamp và kết quả gửi theo chính sách lưu trữ nội bộ.

Nếu một bước thất bại, dừng chuỗi gửi và ghi nhận trạng thái phù hợp. Không thay người nhận bằng một kết quả tìm kiếm gần đúng, không gửi vào DM của người có tên gần giống và không chuyển nội dung riêng tư sang channel chung.

Email nên đến từ nguồn đã xác thực như hệ thống danh tính hoặc bản ghi yêu cầu đã được kiểm tra. Không cho phép người gửi sự kiện tùy ý nhập email đích rồi khiến bot gửi thông tin nhạy cảm tới địa chỉ đó. Với thao tác do người dùng yêu cầu, cần kiểm tra họ có quyền yêu cầu gửi loại thông báo đó cho người nhận.

## 5. Ví dụ tra cứu bằng Slack Java SDK

Với Slack Java SDK, tạo `MethodsClient` bằng bot token đã được cấp scope `users:read.email`. Token nên được nạp từ biến môi trường hoặc secret manager:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Ví dụ service tra cứu user ID:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.users.UsersLookupByEmailRequest;
import com.slack.api.methods.response.users.UsersLookupByEmailResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackUserDirectory {
    private final MethodsClient methods;

    public SlackUserDirectory(MethodsClient methods) {
        this.methods = methods;
    }

    public String findUserId(String email)
            throws IOException, SlackApiException {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Recipient email is required");
        }

        UsersLookupByEmailRequest request =
                UsersLookupByEmailRequest.builder()
                        .email(email.trim())
                        .build();

        UsersLookupByEmailResponse response =
                methods.usersLookupByEmail(request);

        if (!response.isOk() || response.getUser() == null) {
            throw new IllegalStateException(
                    "Slack user lookup failed: " + response.getError());
        }

        return response.getUser().getId();
    }
}
```

Ví dụ chỉ trim khoảng trắng ở hai đầu trước khi gửi email vào API. Không tự ý biến đổi địa chỉ thành một email khác hoặc đoán alias. Nếu hệ thống danh tính có quy tắc chuẩn hóa email, hãy áp dụng quy tắc đó tại ranh giới dữ liệu và giữ lại định danh nguồn để truy vết.

Không ghi email đầy đủ hoặc toàn bộ hồ sơ Slack vào log. Khi cần điều tra, có thể ghi mã sự kiện nội bộ, tên phương thức, mã lỗi Slack và một định danh đã được che hoặc băm theo chính sách của tổ chức. Đoạn code minh họa ném lỗi để làm rõ luồng; trong ứng dụng thực tế, nên chuyển lỗi thành kết quả nghiệp vụ có loại lỗi cụ thể thay vì để exception chứa dữ liệu người nhận lan ra log.

## 6. Mở DM và gửi tin sau khi tra cứu

Sau khi có user ID, ứng dụng có thể mở DM. Phương thức `conversations.open` nhận danh sách user ID và trả về channel/conversation ID. Sau đó dùng ID này làm đích gửi:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.conversations.ConversationsOpenRequest;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import java.util.List;

public String openDmAndSend(
        MethodsClient methods,
        String userId,
        String message) throws IOException, SlackApiException {

    ConversationsOpenResponse openResponse = methods.conversationsOpen(
            ConversationsOpenRequest.builder()
                    .users(List.of(userId))
                    .build());

    if (!openResponse.isOk()
            || openResponse.getChannel() == null
            || openResponse.getChannel().getId() == null) {
        throw new IllegalStateException(
                "Slack could not open recipient DM: " + openResponse.getError());
    }

    String conversationId = openResponse.getChannel().getId();
    ChatPostMessageResponse postResponse = methods.chatPostMessage(
            ChatPostMessageRequest.builder()
                    .channel(conversationId)
                    .text(message)
                    .build());

    if (!postResponse.isOk()) {
        throw new IllegalStateException(
                "Slack rejected DM message: " + postResponse.getError());
    }

    return postResponse.getTs();
}
```

Đoạn code trên giả định ứng dụng đã kiểm tra người nhận và có scope phù hợp cho thao tác mở DM (`im:write`) cùng gửi tin (`chat:write`). Có thể tách phần mở DM và gửi tin thành hai service riêng để dễ kiểm soát retry, lưu conversation ID và kiểm thử.

Nếu hệ thống gửi nhiều thông báo cho cùng người nhận, có thể lưu conversation ID sau lần mở thành công để tái sử dụng khi còn hợp lệ. Cần gắn conversation ID với workspace và user ID tương ứng; không dùng ID của workspace khác hoặc suy ra ID từ email. Khi Slack từ chối do conversation không còn khả dụng, thực hiện quy trình xác minh và mở lại theo quyền được cấp.

## 7. Xử lý kết quả tra cứu và lỗi quyền

Tra cứu email có thể không thành công vì nhiều nguyên nhân. Không nên gom mọi trường hợp thành lỗi gửi tin chung vì hành động khắc phục khác nhau.

| Lỗi hoặc kết quả | Ý nghĩa có thể gặp | Hướng xử lý |
|---|---|---|
| `missing_scope` | Token thiếu `users:read.email` hoặc scope của phương thức đang gọi | Kiểm tra đúng token và scope; cấp quyền tối thiểu, cài đặt lại app và cập nhật token |
| `users_not_found` | Không có thành viên khớp email trong workspace mà token đang truy cập | Kiểm tra nguồn email, workspace và trạng thái tài khoản; không đoán user ID |
| `invalid_email` | Email đầu vào không hợp lệ theo API | Kiểm tra dữ liệu từ nguồn danh tính và quy tắc chuẩn hóa |
| `invalid_auth` | Token sai, hết hiệu lực hoặc bị thu hồi | Kiểm tra secret và quy trình cấp token; không ghi token ra log |
| `team_access_not_granted` hoặc lỗi truy cập tương tự | Token không được phép truy cập workspace hoặc dữ liệu cần thiết | Xác minh workspace và quá trình cài đặt/ủy quyền |
| HTTP `429` | Slack giới hạn tốc độ gọi API | Tuân thủ `Retry-After` và retry có giới hạn |
| Lỗi mạng hoặc HTTP `5xx` | Lỗi tạm thời khi gọi API | Retry có backoff, jitter và giới hạn số lần thử |
| Mở DM thất bại | Bot không thể mở conversation với người dùng hoặc thiếu scope của phương thức | Kiểm tra user ID, workspace, quyền `im:write` và trạng thái tài khoản |

Tên lỗi cụ thể có thể thay đổi theo phương thức và phiên bản API; hãy dùng trường `error` trong phản hồi Slack làm dữ liệu phân loại và đối chiếu tài liệu của phương thức đang gọi. Không suy luận rằng mọi trường hợp không tìm thấy đều có thể khắc phục bằng cách cấp thêm scope.

`users_not_found` thường là kết quả nghiệp vụ cần xác minh email hoặc workspace, không phải lý do để mở rộng quyền. `missing_scope` mới là dấu hiệu cần xem xét quyền, nhưng phải xác nhận đó là scope của đúng phương thức. Khi thêm scope, cài đặt lại ứng dụng và nạp token mới trước khi thử lại.

Với `429`, chờ theo `Retry-After`. Với lỗi tạm thời, dùng exponential backoff có jitter và giới hạn số lần thử. Không retry liên tục các lỗi `invalid_email`, `users_not_found`, `missing_scope` hoặc `invalid_auth` khi chưa thay đổi dữ liệu hay cấu hình.

## 8. Quyền riêng tư và giới hạn sử dụng email

Email là dữ liệu cá nhân. Scope `users:read.email` có thể cho phép ứng dụng truy cập địa chỉ email của thành viên workspace, vì vậy cần xác định mục đích và giới hạn phạm vi sử dụng.

- Chỉ tra cứu email khi cần định tuyến một thông báo đã được nghiệp vụ cho phép.
- Ưu tiên email từ hệ thống danh tính hoặc dữ liệu phân công đã xác thực.
- Không dùng tra cứu email để thu thập danh bạ hàng loạt nếu tính năng không yêu cầu.
- Không ghi email đầy đủ, token hoặc hồ sơ người dùng vào log thông thường.
- Chỉ lưu user ID và conversation ID khi có nhu cầu vận hành rõ ràng; đặt thời hạn lưu và quyền truy cập phù hợp.
- Khi nhân viên rời tổ chức hoặc thay đổi tài khoản, đồng bộ trạng thái người nhận để không gửi thông tin tới tài khoản cũ.
- Không dùng kết quả tra cứu để suy đoán vai trò, quyền nghiệp vụ hoặc mức độ tin cậy của một người.

Việc tra cứu thành công chỉ chứng minh Slack tìm thấy một tài khoản khớp email trong phạm vi workspace của token. Nó không chứng minh người đó có quyền xem mọi loại thông tin hoặc được phép nhận mọi cảnh báo. Quyền nhận thông báo cần được quyết định từ chính sách nghiệp vụ và phân loại dữ liệu trước khi gọi Slack API.

Nếu email không có trong workspace, có thể người nhận chưa được mời, đang dùng địa chỉ khác hoặc thuộc workspace khác. Hãy chuyển sự kiện sang trạng thái chờ xác minh hoặc hàng đợi phân công. Không tự động gửi sang người có email tương tự, alias chưa được xác nhận hoặc một channel rộng hơn.

## 9. Kiểm thử tra cứu và định tuyến DM

Unit test nên xác minh ứng dụng gửi đúng email tới `users.lookupByEmail`, xử lý phản hồi không thành công và không gọi bước mở DM khi không có user ID hợp lệ. Có thể giả lập `MethodsClient` để kiểm tra chuỗi phương thức mà không cần gửi tin thật.

Các trường hợp nên kiểm thử:

1. Email hợp lệ có người dùng tương ứng: lấy đúng user ID từ response.
2. Email rỗng hoặc sai định dạng: từ chối trước khi gọi Slack.
3. Slack trả `users_not_found`: đánh dấu người nhận chưa được ánh xạ và không gửi tin.
4. Token thiếu `users:read.email`: ghi nhận lỗi scope, không retry vô hạn.
5. Mở DM thành công: dùng conversation ID do Slack trả về khi gửi.
6. Mở DM thất bại: không gọi `chat.postMessage` với user ID hoặc email thay thế.
7. Gửi DM thành công: lưu timestamp `ts` và trạng thái giao nhận.
8. HTTP `429`: tôn trọng `Retry-After` và giới hạn số lần thử.
9. Log và exception: không chứa bot token hoặc email đầy đủ.
10. Người nhận thay đổi hoặc tài khoản bị vô hiệu hóa: đồng bộ lại ánh xạ trước khi gửi thông báo mới.

Integration test nên dùng workspace thử nghiệm và một số tài khoản được tạo cho mục đích kiểm thử. Không dùng danh sách email nhân viên thật để thử tra cứu hàng loạt. Không gửi nội dung nhạy cảm trong quá trình xác nhận quyền; chỉ dùng một thông điệp kiểm thử có thể nhận diện rõ.

## 10. Ví dụ áp dụng cho hệ thống hỗ trợ

Giả sử hệ thống quản lý yêu cầu lưu email của nhân viên đang trực. Khi một sự cố cần người đó xác nhận, bộ điều phối lấy email từ bản ghi phân công đã xác thực. Slack directory service tra cứu email để lấy user ID. DM service mở conversation và gửi một thông báo ngắn có mã sự cố, mức độ ưu tiên và hành động cần thực hiện.

Nếu tra cứu thành công nhưng mở DM thất bại, sự kiện chuyển sang trạng thái chờ xử lý quyền hoặc người nhận. Nếu Slack không tìm thấy email, bộ điều phối yêu cầu xác minh dữ liệu phân công. Nếu token thiếu scope, quản trị viên xem xét có cần `users:read.email` hay token runtime chưa được cập nhật sau lần cài đặt lại. Không gửi nội dung sự cố sang channel công khai để thay thế.

Một cấu hình quyền tối thiểu cho luồng đầy đủ có thể gồm:

```yaml
oauth_config:
  scopes:
    bot:
      - users:read.email
      - im:write
      - chat:write
```

Đây là ví dụ cho ứng dụng cần tra cứu email, mở DM và gửi tin. Nếu ứng dụng chỉ gửi vào channel, bỏ các scope không cần thiết. Nếu đã có user ID và conversation ID đáng tin cậy, có thể bỏ bước tra cứu hoặc mở DM tương ứng. Mỗi scope cần được gắn với một chức năng cụ thể và được rà soát khi chức năng đó thay đổi.

Khi gửi thành công, lưu `event_id`, Slack user ID, conversation ID, timestamp `ts` và trạng thái gửi. Hạn chế lưu email đầy đủ nếu không cần thiết; nếu cần đối soát, dùng khóa tham chiếu nội bộ hoặc cơ chế bảo vệ dữ liệu phù hợp. Cách này giúp hệ thống truy vết được việc định tuyến mà không biến log thành một danh bạ email thứ hai.

## Kết luận

`users.lookupByEmail` ánh xạ email thành Slack user ID và cần scope `users:read.email`. Nếu ứng dụng mở DM, cần thêm quyền phù hợp cho `conversations.open`; nếu gửi tin, cần `chat:write`. Hãy cấp từng scope theo đúng thao tác thực tế, ưu tiên ID đã được quản lý khi có thể, xác minh người nhận từ nguồn tin cậy và bảo vệ email như dữ liệu cá nhân. Khi tra cứu hoặc mở DM thất bại, giữ sự kiện ở trạng thái cần xác minh thay vì đoán người nhận hoặc chuyển thông tin sang một đích rộng hơn.
