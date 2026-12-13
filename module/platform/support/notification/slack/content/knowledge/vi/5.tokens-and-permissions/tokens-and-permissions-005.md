# Scopes cho hội thoại trực tiếp, tra cứu người dùng và tải file

Khi xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring, bot thường cần làm nhiều việc ngoài gửi tin vào channel: mở cuộc trò chuyện riêng với một thành viên, tra cứu thông tin người nhận và đính kèm báo cáo hoặc file log. Mỗi thao tác sử dụng một nhóm OAuth scope riêng.

**Scope** là quyền mà Slack cấp cho token của app sau khi người dùng hoặc quản trị viên cài đặt và chấp thuận app. Slack không tự cấp quyền truy cập dữ liệu chỉ vì app đã được tạo. Token chỉ gọi được các API nằm trong phạm vi quyền đã được cấp, đồng thời vẫn phải tuân theo membership và chính sách của workspace.

Bài học tập trung vào ba nhóm chức năng:

- Hội thoại trực tiếp (Direct Message, DM) và hội thoại nhóm.
- Tra cứu user ID, hồ sơ thành viên và email.
- Tải file lên Slack, chia sẻ file vào channel hoặc DM, và đọc file.

Mục tiêu là chọn đúng scope cho từng chức năng, tránh cấp quyền rộng hơn nhu cầu và nhận biết lỗi khi token thiếu quyền hoặc bot không có quyền truy cập conversation đích.

## 1. Hiểu scope và loại token

Slack có hai nhóm scope thường gặp:

| Nhóm scope | Principal thực hiện hành động | Cách sử dụng |
|---|---|---|
| Bot scopes | Bot user của Slack app | Dùng khi hệ thống tự động gửi thông báo hoặc thao tác với danh tính bot |
| User scopes | Người dùng đã cấp quyền cho app | Dùng khi tính năng thực sự cần hành động thay mặt người dùng đó |

Với hệ thống cảnh báo Java/Spring, nên ưu tiên bot scopes. Bot token thường có tiền tố **xoxb-**; user token thường có tiền tố **xoxp-**. Tiền tố chỉ là dấu hiệu nhận biết, cần xác minh token và principal theo cấu hình thực tế.

Scope được khai báo trong OAuth & Permissions hoặc App Manifest, sau đó được cấp trong quy trình cài đặt OAuth. Việc thêm scope vào cấu hình chưa có nghĩa token hiện tại đã được cấp quyền đó. Khi thay đổi scope, cần thực hiện lại bước cài đặt hoặc cài đặt lại app và chấp thuận quyền mới.

Một nguyên tắc quan trọng: **chỉ yêu cầu scope khi có chức năng cụ thể cần nó**. Ví dụ, bot chỉ gửi cảnh báo vào một channel không cần quyền đọc toàn bộ danh sách user, lịch sử DM hoặc file của workspace.

## 2. Gửi tin nhắn trong DM

### 2.1. Phân biệt mở DM và gửi tin nhắn

Gửi tin vào DM thường gồm hai thao tác:

1. Mở hoặc lấy lại cuộc trò chuyện trực tiếp giữa bot và người nhận bằng **conversations.open**.
2. Gửi nội dung vào conversation ID trả về bằng **chat.postMessage**.

Hai thao tác này có scope khác nhau:

| Thao tác | API | Scope cần thiết |
|---|---|---|
| Mở hoặc tiếp tục DM 1:1 với thành viên | conversations.open | im:write |
| Gửi tin nhắn vào DM đã mở | chat.postMessage | chat:write |
| Xem thông tin cơ bản của DM | Conversations API, ví dụ conversations.info hoặc conversations.list | im:read |
| Đọc lịch sử tin nhắn DM | conversations.history | im:history |

Nếu ứng dụng chỉ cần gửi thông báo riêng cho một thành viên, thông thường cần **im:write** và **chat:write**. Chỉ thêm **im:read** hoặc **im:history** nếu ứng dụng phải xem thông tin conversation hoặc đọc nội dung đã trao đổi.

**im:write** cho phép app bắt đầu DM với người dùng. Nó không tự cấp quyền đọc lịch sử tin nhắn. Tương tự, **im:history** phục vụ đọc nội dung DM, không thay thế quyền gửi tin.

### 2.2. Mở DM bằng user ID

Dùng user ID do Slack cung cấp để mở DM. Không dùng tên hiển thị hoặc email làm giá trị thay thế cho user ID trong trường users.

Ví dụ với Slack SDK Java:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackDirectMessageService {
    private final MethodsClient methods;

    public SlackDirectMessageService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public void sendDirectMessage(String targetUserId, String message)
            throws Exception {

        ConversationsOpenResponse opened = methods.conversationsOpen(request ->
            request.users(targetUserId)
        );

        if (!opened.isOk() || opened.getChannel() == null) {
            throw new IllegalStateException(
                "Cannot open Slack DM: " + opened.getError()
            );
        }

        String dmChannelId = opened.getChannel().getId();

        ChatPostMessageResponse sent = methods.chatPostMessage(request ->
            request.channel(dmChannelId)
                .text(message)
        );

        if (!sent.isOk()) {
            throw new IllegalStateException(
                "Cannot send Slack DM: " + sent.getError()
            );
        }
    }
}
~~~

Trong ví dụ:

- **targetUserId** là user ID của người nhận.
- **conversations.open** mở hoặc tiếp tục DM và trả về một conversation ID, thường có tiền tố **D**.
- **chat.postMessage** gửi tin vào conversation ID đó.
- Bot token phải có **im:write** để mở DM và **chat:write** để gửi tin.

Slack có thể trả về DM đã tồn tại thay vì tạo một DM mới. Vì vậy, nên gọi **conversations.open** để lấy đúng conversation ID thay vì tự tạo ID hoặc ghép ID từ user ID.

Không nên truyền trực tiếp user ID vào channel của **chat.postMessage** khi mục đích là gửi vào DM của app. Slack phân biệt DM channel của app với App Home/Slackbot conversation. Hãy dùng DM channel ID do **conversations.open** trả về để xác định đúng nơi gửi.

Bot user cũng không thể tùy ý gửi tin vào cuộc trò chuyện riêng giữa hai người dùng khác. Luồng thông báo cần gửi vào DM có bot tham gia.

### 2.3. Đọc DM và nhận tin nhắn từ thành viên

Nếu bot cần đọc lịch sử DM, thêm **im:history**. Scope này được dùng bởi **conversations.history** và các luồng nhận message event trong DM, chẳng hạn event **message.im**.

Nếu chỉ cần xem metadata của DM hoặc liệt kê các DM mà app có quyền truy cập, dùng **im:read**. Scope này không đồng nghĩa với quyền đọc nội dung tin nhắn.

| Nhu cầu | Scope |
|---|---|
| Bắt đầu DM 1:1 | im:write |
| Xem metadata hoặc danh sách DM | im:read |
| Đọc lịch sử DM | im:history |
| Nhận event message trong DM | im:history cùng đăng ký event message.im |
| Gửi nội dung vào DM | chat:write |

Khi đăng ký event **message.im**, cần cấu hình Event Subscriptions và endpoint nhận event theo yêu cầu của Slack. Scope cho phép nhận loại dữ liệu tương ứng; nó không tự tạo endpoint hoặc đăng ký event thay cho ứng dụng.

Không yêu cầu **im:history** chỉ vì bot có chức năng gửi DM. Nếu sản phẩm chỉ gửi cảnh báo một chiều, quyền đọc nội dung riêng tư của thành viên là không cần thiết.

### 2.4. Hội thoại nhóm khác với DM 1:1

Slack phân biệt DM 1:1 (**im**) và multi-person direct message (**mpim**). Nếu nghiệp vụ cần mở hoặc đọc hội thoại nhóm, phải xem xét các scope riêng như **mpim:write**, **mpim:read** và **mpim:history**.

Không giả định **im:write** tự động cho phép mọi thao tác trên hội thoại nhóm. Khả năng dùng scope còn phụ thuộc loại token và quyền mà Slack cho phép đối với app. Với hệ thống thông báo, channel chuyên dụng thường dễ quản lý người nhận và quyền hơn group DM.

## 3. Tra cứu thông tin thành viên

### 3.1. Tra cứu bằng user ID

Scope **users:read** cho phép app xem thông tin thành viên trong workspace thông qua các API như:

- **users.info**: lấy hồ sơ của một user theo user ID.
- **users.list**: lấy danh sách thành viên trong workspace.
- **users.getPresence**: lấy trạng thái hiện diện theo quyền và khả năng API.

Nếu hệ thống đã lưu user ID của người nhận, dùng **users.info** để tra cứu hồ sơ khi cần. Nếu cần chọn người nhận từ danh sách, dùng **users.list** và xử lý phân trang bằng cursor.

Ví dụ với Slack SDK Java:

~~~java
import com.slack.api.methods.response.users.UsersInfoResponse;

public String getSlackDisplayName(
        MethodsClient methods,
        String userId
) throws Exception {

    UsersInfoResponse response = methods.usersInfo(request ->
        request.user(userId)
    );

    if (!response.isOk() || response.getUser() == null) {
        throw new IllegalStateException(
            "Cannot look up Slack user: " + response.getError()
        );
    }

    return response.getUser().getRealName();
}
~~~

Thông tin hồ sơ có thể thiếu hoặc để trống tùy cách thành viên cấu hình profile. Không giả định mọi user đều có **real_name**, **display_name**, số điện thoại hoặc các trường tùy chỉnh.

Với **users.list**, cần xử lý phân trang. Slack trả về **response_metadata.next_cursor**; khi cursor còn giá trị, gửi request tiếp theo với cursor đó để lấy trang kế tiếp. Không giả định một response chứa toàn bộ thành viên của workspace lớn.

### 3.2. Khi nào cần users:read.email?

**users:read** cho phép xem thông tin thành viên, nhưng không đủ để đọc email trong user profile đối với các app/token mới. Nếu chức năng thực sự cần email, hãy yêu cầu thêm **users:read.email**.

| Nhu cầu | Scope |
|---|---|
| Tra cứu tên, user ID và các trường profile được phép | users:read |
| Đọc trường email trong kết quả users.info hoặc users.list | users:read và users:read.email |
| Tra cứu thành viên theo email | users:read.email theo API users.lookupByEmail; với OAuth app, nên khai báo đồng thời users:read nếu cần đọc profile |

Email là dữ liệu cá nhân. Chỉ thu thập khi có mục đích nghiệp vụ rõ ràng, chẳng hạn ánh xạ tài khoản nội bộ với thành viên Slack. Không nên yêu cầu quyền email chỉ để gửi cảnh báo nếu ứng dụng đã có user ID.

API **users.lookupByEmail** có thể bị giới hạn với một số loại custom bot user. Nếu API không hỗ trợ token hoặc principal đang dùng, hãy xử lý lỗi phù hợp và dùng quy trình ánh xạ user ID được quản trị trước thay vì giả định mọi token đều có thể tra cứu theo email.

Không dùng email làm định danh lưu trữ lâu dài nếu hệ thống có thể lưu user ID. Email có thể thay đổi; user ID phù hợp hơn cho việc định tuyến thông báo trong workspace.

## 4. Tải file lên Slack

### 4.1. Chọn scope cho file

Slack tách quyền đọc file và quyền ghi file:

| Nhu cầu | Scope |
|---|---|
| Tải file lên Slack, cập nhật hoặc xóa file | files:write |
| Đọc metadata, danh sách hoặc tải nội dung file | files:read |

Nếu ứng dụng chỉ gửi báo cáo đính kèm cảnh báo, thường chỉ cần **files:write**. Không thêm **files:read** trừ khi ứng dụng cần đọc hoặc tải file đã được chia sẻ.

**files:write** là scope hiện hành thay thế các scope cũ **files:write:user** và **files:write:bot** trong Slack apps.

### 4.2. Dùng quy trình upload mới

API **files.upload** đã bị ngừng hoạt động. Không xây dựng tích hợp mới dựa trên endpoint này. Slack yêu cầu dùng quy trình tải file bất đồng bộ gồm **files.getUploadURLExternal** và **files.completeUploadExternal**.

Quy trình gồm ba bước:

1. **Xin URL upload**: gọi **files.getUploadURLExternal** với tên file và kích thước tính bằng byte. Slack trả về **upload_url** và **file_id**.
2. **Gửi nội dung file**: POST dữ liệu nhị phân hoặc multipart tới **upload_url** được cấp. Đây là endpoint upload dữ liệu file, không phải lời gọi Web API thông thường.
3. **Hoàn tất và chia sẻ**: gọi **files.completeUploadExternal** với **file_id**, tiêu đề file và đích chia sẻ nếu muốn đưa file vào channel hoặc DM.

Ví dụ request xin URL:

~~~http
POST https://slack.com/api/files.getUploadURLExternal
Authorization: Bearer <SLACK_BOT_TOKEN>
Content-Type: application/x-www-form-urlencoded

filename=incident-report.csv&length=2048
~~~

Response thành công có dạng:

~~~json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/...",
  "file_id": "F0123456789"
}
~~~

Tiếp theo, gửi bytes của file tới URL vừa nhận:

~~~http
POST <upload_url>
Content-Type: application/octet-stream

<raw file bytes>
~~~

Slack cũng chấp nhận dữ liệu multipart theo cách upload được tài liệu API mô tả. Kiểm tra HTTP status của lần upload dữ liệu; response thành công ở bước này chưa có nghĩa file đã được chia sẻ trong conversation.

Cuối cùng, gọi API hoàn tất:

~~~http
POST https://slack.com/api/files.completeUploadExternal
Authorization: Bearer <SLACK_BOT_TOKEN>
Content-Type: application/json

{
  "files": [
    {
      "id": "F0123456789",
      "title": "Incident report"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo sự cố đính kèm."
}
~~~

**files.completeUploadExternal** hoàn tất việc xử lý và chia sẻ file. Nếu không gọi bước này, file và metadata liên quan sẽ bị hủy. API chỉ được gọi một lần cho upload ticket đó.

### 4.3. Chia sẻ file vào channel, DM hoặc thread

Khi hoàn tất upload, ứng dụng có thể chọn đích chia sẻ:

- **channel_id**: ID của channel hoặc conversation nhận file.
- **channels**: danh sách ID đích theo định dạng API hỗ trợ.
- **initial_comment**: nội dung giới thiệu file.
- **thread_ts**: timestamp của message cha nếu muốn chia sẻ file như một phản hồi trong thread.

Nếu bỏ **channel_id** và không chỉ định đích chia sẻ, file sẽ ở trạng thái riêng tư thay vì xuất hiện trong conversation. Nếu chia sẻ vào DM, hãy lấy DM channel ID từ **conversations.open** và dùng ID đó làm đích.

Khi dùng **thread_ts**, phải truyền timestamp của message cha, không dùng timestamp của một reply. Đồng thời chỉ chia sẻ vào một channel trong request có **thread_ts**.

Bot phải có quyền truy cập conversation đích. Scope **files:write** cho phép thao tác file nhưng không tự động thêm bot vào channel riêng tư hoặc vượt qua chính sách chia sẻ của workspace.

## 5. Kết hợp các scope theo chức năng thực tế

Không nên đưa mọi scope vào app ngay từ đầu. Hãy lập danh sách hành động mà dịch vụ thực hiện và chọn scope tối thiểu cho từng hành động.

| Chức năng | Scope nên xem xét | Ghi chú |
|---|---|---|
| Gửi thông báo vào channel | chat:write | Không cần quyền đọc lịch sử channel nếu chỉ gửi |
| Mở DM 1:1 và gửi tin | im:write, chat:write | Dùng conversations.open, sau đó chat.postMessage |
| Xem metadata hoặc danh sách DM | im:read | Không cấp quyền đọc nội dung message |
| Đọc lịch sử hoặc nhận message event trong DM | im:history | Chỉ thêm khi có nghiệp vụ cần đọc |
| Mở group DM | mpim:write | Kiểm tra khả năng hỗ trợ theo token type |
| Xem metadata group DM | mpim:read | Chỉ cần nếu phải tra cứu hội thoại nhóm |
| Đọc lịch sử group DM | mpim:history | Quyền đọc nội dung hội thoại nhóm |
| Tra cứu hồ sơ thành viên | users:read | Dùng users.info hoặc users.list |
| Tra cứu email thành viên | users:read, users:read.email | Chỉ yêu cầu nếu nghiệp vụ cần email |
| Upload hoặc quản lý file | files:write | Dùng external upload flow |
| Đọc metadata hoặc tải file | files:read | Không cần nếu chỉ upload |

Ví dụ manifest cho bot gửi thông báo vào channel, mở DM 1:1, tra cứu profile và upload file:

~~~yaml
oauth_config:
  scopes:
    bot:
      - chat:write
      - im:write
      - users:read
      - files:write
~~~

Nếu ứng dụng cần thêm email, khai báo **users:read.email**. Nếu cần đọc lịch sử DM, khai báo **im:history**. Nếu cần xem danh sách hoặc metadata DM, khai báo **im:read**.

Manifest chỉ mô tả scope yêu cầu. Sau khi thay đổi, cần cài đặt lại app và xác nhận người cài đặt đã chấp thuận quyền. Không đưa token thật hoặc webhook URL vào manifest.

## 6. Xử lý lỗi liên quan đến scope và quyền

Slack API thường trả về trường **ok** và mã **error**. Ứng dụng cần kiểm tra kết quả của từng request thay vì chỉ dựa vào HTTP status.

| Lỗi hoặc hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| missing_scope | Token chưa được cấp scope mà API yêu cầu | Kiểm tra scope tương ứng, cài đặt lại app và cập nhật token |
| not_in_channel | Bot chưa tham gia channel đích | Mời bot vào channel hoặc kiểm tra lại ID đích |
| channel_not_found khi mở DM | User ID không hợp lệ, sai workspace hoặc app không thể mở DM với người đó | Xác minh user ID, workspace và quyền truy cập |
| users_not_found hoặc user_not_found | User ID/email không tồn tại hoặc thành viên đã bị vô hiệu hóa | Tra cứu lại danh sách user và xử lý thành viên không còn hoạt động |
| Không có trường email trong profile | Thiếu users:read.email hoặc workspace không cung cấp trường đó | Kiểm tra scope và chính sách dữ liệu |
| file_uploads_disabled | Workspace tắt upload file | Kiểm tra chính sách workspace với quản trị viên |
| file_type_not_allowed | Loại file bị chính sách workspace chặn | Dùng loại file được phép hoặc điều chỉnh chính sách |
| file_upload_size_restricted | File vượt giới hạn cho phép | Giảm kích thước hoặc chia nhỏ nội dung |
| not_in_channel khi chia sẻ file | Bot không có quyền truy cập conversation | Mời bot vào channel hoặc chọn đúng DM/channel |
| ratelimited | API bị giới hạn tần suất | Đọc header Retry-After và lên lịch thử lại phù hợp |

Một lỗi **missing_scope** thường có nghĩa token hiện tại chưa được cấp scope cần thiết. Chỉ sửa manifest hoặc thêm scope trong Dashboard là chưa đủ nếu app chưa được cài đặt lại để nhận quyền. Sau khi cài đặt lại, cập nhật secret token trong môi trường Java/Spring nếu token được cấp lại.

Lỗi quyền truy cập không phải lúc nào cũng là lỗi scope. Bot có thể có **chat:write** hoặc **files:write** nhưng vẫn không thể thao tác trong một channel riêng tư nếu chưa được tham gia. Cần phân biệt quyền OAuth với quyền membership và chính sách của workspace.

## 7. Quản lý dữ liệu và bảo mật

Các scope trong bài này có thể cho app truy cập dữ liệu riêng tư như nội dung DM, email thành viên và file. Vì vậy, ngoài việc cấp scope tối thiểu, cần giới hạn cách ứng dụng sử dụng dữ liệu:

- Không ghi bot token, user token hoặc upload URL vào log.
- Không lưu toàn bộ lịch sử DM nếu nghiệp vụ chỉ cần gửi một thông báo.
- Chỉ lưu user ID và thông tin profile thật sự cần cho việc định tuyến.
- Không lưu email nếu không có yêu cầu nghiệp vụ rõ ràng.
- Không tự động tải hoặc chia sẻ file ngoài phạm vi conversation đã được xác định.
- Giới hạn quyền đọc secret cho các service cần gọi Slack.
- Tách bot token và cấu hình channel theo workspace/môi trường.
- Khi thu hồi app hoặc xoay vòng credential, cập nhật secret và kiểm tra lại các tác vụ gửi.

Đối với file báo cáo, chỉ chia sẻ vào channel hoặc DM đã được chọn rõ ràng. Tránh dùng danh sách channel động không được kiểm soát vì file có thể chứa log, thông tin khách hàng hoặc dữ liệu vận hành nhạy cảm.

## 8. Checklist kiểm thử trước khi triển khai

Trước khi đưa tích hợp lên production, kiểm thử từng nhóm scope bằng một workspace và channel thử nghiệm:

1. Gọi **conversations.open** bằng bot token để mở DM với một user ID hợp lệ.
2. Dùng DM channel ID trả về để gửi tin bằng **chat.postMessage**.
3. Xác nhận bot gửi đúng vào DM của app, không phải conversation riêng giữa hai người dùng.
4. Gọi **users.info** với user ID hợp lệ và xác nhận chỉ đọc các trường cần thiết.
5. Nếu cần email, kiểm tra app đã được cấp cả **users:read** và **users:read.email**.
6. Upload file bằng **files.getUploadURLExternal**, gửi bytes tới upload URL và gọi **files.completeUploadExternal**.
7. Xác nhận file xuất hiện trong đúng channel, DM hoặc thread.
8. Thử một request thiếu scope để xác nhận log ghi nhận **missing_scope** mà không làm lộ token.
9. Xác nhận app không yêu cầu **im:history**, **files:read** hoặc quyền email khi tính năng không sử dụng chúng.
10. Kiểm tra app hoạt động đúng sau khi cài đặt lại với bộ scope cuối cùng.

Khi các kiểm thử này thành công, dịch vụ Java/Spring có thể mở DM, định tuyến thông báo riêng, tra cứu người nhận và đính kèm báo cáo theo đúng quyền đã cấp. Việc tách quyền gửi, quyền đọc hội thoại, quyền tra cứu profile và quyền quản lý file giúp kiểm soát phạm vi truy cập của bot trong workspace.

## 9. Tài liệu tham khảo chính thức

- [Slack OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [conversations.open](https://docs.slack.dev/reference/methods/conversations.open/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [users.info](https://docs.slack.dev/reference/methods/users.info/)
- [users.list](https://docs.slack.dev/reference/methods/users.list/)
- [users.lookupByEmail](https://docs.slack.dev/reference/methods/users.lookupByEmail/)
- [files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Working with files](https://docs.slack.dev/messaging/working-with-files/)
