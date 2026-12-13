# Kiểm tra tham số, loại token và phạm vi quyền của từng method

Slack Web API không dùng một loại token và một bộ quyền chung cho mọi thao tác. Mỗi method có hợp đồng riêng về tham số bắt buộc, loại token được chấp nhận, OAuth scopes và điều kiện truy cập tài nguyên. Một lời gọi `chat.postMessage` có thể thất bại dù token vẫn hợp lệ, vì token thiếu `chat:write`, bot chưa tham gia channel hoặc `channel_id` thuộc workspace khác.

Với dịch vụ `SUPPORT_NOTIFICATION_SLACK` trên Java/Spring, cần kiểm tra ba lớp trước khi gọi API: tham số có đúng kiểu và đúng ngữ cảnh không; token có đúng danh tính và installation không; scopes cùng quyền truy cập tài nguyên có đủ không. Sau khi gọi, phải kiểm tra cả HTTP status và trường `ok` trong response. Cách làm này giúp định tuyến đúng channel hoặc thread, bảo vệ token và phân loại lỗi gửi để retry có kiểm soát.

## 1. Ba lớp cần kiểm tra cho mỗi method

### Tham số và ngữ cảnh tài nguyên

Tham số phải đúng tên, kiểu dữ liệu và đối tượng Slack mà method yêu cầu. Ví dụ:

- `chat.postMessage` nhận `channel` là conversation ID; `thread_ts` là timestamp của message gốc trong chính conversation đó.
- `users.info` nhận `user` là user ID.
- `conversations.open` nhận danh sách user ID trong `users` để mở hoặc lấy DM/group DM.
- `conversations.history` nhận `channel` là conversation ID cần đọc lịch sử.

Không thay thế user ID bằng conversation ID, không dùng tên channel làm khóa định tuyến nếu đã có ID, và không lấy `thread_ts` từ một conversation khác. Trong môi trường nhiều workspace, một ID hợp lệ vẫn có thể không truy cập được bằng token của installation khác.

### Loại token

Slack có nhiều loại credential, mỗi loại phục vụ một ngữ cảnh xác thực:

| Loại credential | Mục đích | Dùng gọi Web API method thông thường? |
|---|---|---|
| Bot token (`xoxb-...`) | Gọi API dưới danh tính bot của một installation | Có, với method và scopes hỗ trợ bot token |
| User token (`xoxp-...`) | Gọi API dưới danh tính người dùng đã cấp quyền | Có, với method và scopes hỗ trợ user token |
| App-level token (`xapp-...`) | Dùng cho chức năng cấp app như mở kết nối Socket Mode | Không dùng thay bot/user token cho `chat.postMessage` |
| OAuth client secret | Xác thực ứng dụng trong quy trình OAuth phía server | Không phải bearer token để gọi method |
| Incoming Webhook URL | Gửi payload tới cuộc trò chuyện gắn với webhook | Không phải token Web API; chỉ dùng tại endpoint webhook |

Đối với hệ thống thông báo backend, bot token thường là lựa chọn phù hợp để gửi dưới danh tính bot. Chỉ dùng user token khi use case thực sự cần hành động dưới danh tính người dùng và method cho phép. App-level token không thể thay thế bot token khi gọi `chat.postMessage`.

### OAuth scopes và quyền truy cập tài nguyên

Scopes xác định loại hành động app được phép thực hiện. Nhưng có scope không đồng nghĩa bot tự động truy cập được mọi channel. Ví dụ, `chat:write` cho phép gửi message, còn bot vẫn phải có quyền truy cập conversation đích. Channel riêng tư yêu cầu bot được mời vào channel. Với channel công khai, bot thông thường cần tham gia channel; scope `chat:write.public` có thể cho phép bot đăng vào public channel mà không cần tham gia, nhưng không cấp quyền vào private channel và không thay thế các kiểm tra khác.

Do đó, trước khi gọi method, phải xác minh cả scope và điều kiện tài nguyên như membership, trạng thái channel, workspace và installation.

## 2. Bảng tham chiếu method, token và scopes

Bảng sau là hướng dẫn thiết kế cho các method thường gặp trong hệ thống thông báo. Scopes cần thiết có thể khác theo loại token, loại conversation, cấu hình app và phiên bản API; luôn đối chiếu tài liệu của đúng method trước khi phát hành.

| Method | Tham số định danh chính | Token thường dùng | Scope thường cần |
|---|---|---|---|
| `chat.postMessage` | `channel`; tùy chọn `thread_ts`, `text` hoặc `blocks` | Bot token; user token nếu hành động dưới danh tính user | `chat:write`; bot có thể cần thêm `chat:write.public` để đăng vào public channel mà không tham gia |
| `chat.update` | `channel`, `ts`, nội dung mới | Bot/user token theo chủ sở hữu message và quyền method | `chat:write` |
| `chat.delete` | `channel`, `ts` | Token có quyền xóa message tương ứng | `chat:write` |
| `chat.postEphemeral` | `channel`, `user`, `text` hoặc `blocks` | Bot/user token phù hợp | `chat:write` và quyền truy cập conversation; user nhận phải thuộc conversation theo yêu cầu method |
| `conversations.open` | `users` (một hoặc nhiều user ID) | Bot hoặc user token được hỗ trợ | `im:write` cho DM; `mpim:write` khi mở group DM |
| `conversations.history` | `channel`, tùy chọn `limit`, `cursor`, `oldest`, `latest` | Bot/user token | `channels:history`, `groups:history`, `im:history` hoặc `mpim:history` tùy loại conversation |
| `conversations.replies` | `channel`, `ts` của message gốc | Bot/user token | Scope history tương ứng với loại conversation |
| `conversations.list` | Tùy chọn `types`, `limit`, `cursor` | Bot/user token | `channels:read`, `groups:read`, `im:read`, `mpim:read` tùy loại conversation cần liệt kê |
| `users.info` | `user` | Bot/user token | `users:read`; cần `users:read.email` nếu truy xuất email |
| `reactions.add` | `channel`, `timestamp`, `name` | Bot/user token phù hợp | `reactions:write` |
| `files.uploadV2` | File hoặc nội dung upload; có thể chỉ định channel chia sẻ | Bot/user token phù hợp | `files:write` |
| `apps.connections.open` | Không có channel; mở WebSocket connection | App-level token | `connections:write` |

Đối với Incoming Webhooks, app thường cần scope `incoming-webhook` trong quá trình cài đặt để cấp webhook URL. Sau khi có URL, backend gửi payload trực tiếp tới URL đó; không gọi `chat.postMessage` bằng webhook URL và không dùng `chat:write` để thay thế URL webhook.

Một số method có thể hỗ trợ nhiều loại token nhưng giới hạn hành vi theo chủ sở hữu tài nguyên. Ví dụ, `chat.update` không cho phép bot sửa tùy ý message do người khác gửi. Vì vậy, chỉ kiểm tra token type và scope vẫn chưa đủ; cần đọc cả phần điều kiện và giới hạn của method.

## 3. Đọc tham số theo hợp đồng của method

### `chat.postMessage`

Các tham số thường cần quan tâm:

| Tham số | Vai trò | Lưu ý |
|---|---|---|
| `channel` | Conversation nhận message | Dùng ID do Slack cấp và thuộc installation đang gọi |
| `text` | Nội dung văn bản hoặc fallback text | Cung cấp text phù hợp ngay cả khi dùng blocks để hỗ trợ notification/accessibility |
| `blocks` | Nội dung Block Kit | Cấu trúc block phải hợp lệ và tuân theo giới hạn của Slack |
| `thread_ts` | Message gốc của thread | Phải thuộc cùng conversation với `channel` |
| `reply_broadcast` | Điều khiển việc hiển thị reply ra channel theo hành vi thread | Chỉ đặt khi phù hợp với trải nghiệm mong muốn |

Nếu gửi message mới, cần có nội dung phù hợp trong `text` hoặc `blocks`. Nếu gửi reply, dùng conversation ID và `thread_ts` đã lưu từ message gốc. Không đoán timestamp từ đồng hồ hệ thống.

### `conversations.open`

Method này mở hoặc lấy DM/group DM cho một tập người dùng. `users` chứa user ID, không phải conversation ID. Sau khi thành công, lấy `channel.id` từ response để gọi các method làm việc với conversation như `chat.postMessage`. Mở DM không có nghĩa người nhận đã đọc tin nhắn; nó chỉ cung cấp ngữ cảnh conversation.

### `conversations.history` và `conversations.replies`

Hai method này đọc message trong conversation. Chúng cần scope history phù hợp với loại conversation và token phải có quyền truy cập. `conversations.replies` còn cần timestamp của message gốc. Khi đọc theo pagination, dùng `response_metadata.next_cursor` để lấy trang tiếp theo; không giả định một response luôn chứa toàn bộ lịch sử hoặc thread.

### `users.info`

`users.info` nhận user ID. Nếu chỉ cần tên hiển thị hoặc trạng thái cơ bản, yêu cầu scope đọc user phù hợp. Nếu nghiệp vụ cần email, phải kiểm tra scope bổ sung `users:read.email` và chính sách dữ liệu cá nhân của tổ chức. Không yêu cầu scope email chỉ vì muốn hiển thị tên thành viên.

## 4. Chọn token theo installation và workspace

Trong ứng dụng chỉ cài ở một workspace, việc tạo một client từ bot token có thể đủ. Nhưng với ứng dụng nhiều workspace hoặc Enterprise Grid, mỗi installation có thể có token, scopes và trạng thái khác nhau. Không tạo một `MethodsClient` toàn cục bằng token đầu tiên rồi dùng cho mọi workspace.

Một bản ghi installation nội bộ có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| `installationId` | Khóa bản ghi cài đặt Slack |
| `enterpriseId` | Enterprise organization nếu có |
| `teamId` | Workspace gắn với installation nếu có |
| `botUserId` | Danh tính bot trong installation |
| `botTokenSecretRef` | Tham chiếu tới bot token trong secret manager |
| `userTokenSecretRef` | Tham chiếu tới user token nếu ứng dụng thực sự cần |
| `botScopes` / `userScopes` | Scopes đã được cấp cho từng loại token |
| `status` | Trạng thái installation, ví dụ active hoặc revoked |

Luồng gọi method nên thực hiện như sau:

1. Xác định workspace hoặc installation từ event/tenant và destination.
2. Tìm installation đang hoạt động tương ứng.
3. Chọn bot token hoặc user token theo danh tính mà method cần.
4. Kiểm tra method được hỗ trợ với token type đó và scopes đã cấp.
5. Lấy token từ secret manager qua tham chiếu; tạo hoặc lấy client gắn với đúng token.
6. Gọi method với ID tài nguyên thuộc cùng workspace.
7. Kiểm tra response và ghi nhận kết quả mà không log token.

Nếu không xác định được installation, thiếu token hoặc token đã bị thu hồi, dừng gửi và ghi nhận lỗi cấu hình/xác thực. Không thử token của workspace mặc định vì điều đó có thể gửi thông báo sang sai tenant.

## 5. Ví dụ Java: kiểm tra và gọi `chat.postMessage`

Ví dụ dưới đây giả định lớp cài đặt đã chọn đúng bot token và kiểm tra scopes đã được cấp. Phần kiểm tra scope được thể hiện qua một guard của ứng dụng; đây là logic nội bộ, không phải method Slack.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.Set;

public class SlackMessageService {
    private final MethodsClient methods;
    private final Set<String> grantedScopes;

    public SlackMessageService(MethodsClient methods, Set<String> grantedScopes) {
        this.methods = methods;
        this.grantedScopes = Set.copyOf(grantedScopes);
    }

    public String post(String channelId, String text, String threadTs) throws Exception {
        requireScope("chat:write");

        ChatPostMessageResponse response = methods.chatPostMessage(request -> {
            var builder = request.channel(channelId).text(text);
            if (threadTs != null && !threadTs.isBlank()) {
                builder.threadTs(threadTs);
            }
            return builder;
        });

        if (!response.isOk()) {
            String error = response.getError();
            if ("missing_scope".equals(error)) {
                throw new IllegalStateException("Slack installation lacks a required scope");
            }
            if ("not_in_channel".equals(error)) {
                throw new IllegalStateException("Bot is not a member of the target conversation");
            }
            throw new IllegalStateException("Slack chat.postMessage failed: " + error);
        }

        return response.getTs();
    }

    private void requireScope(String scope) {
        if (!grantedScopes.contains(scope)) {
            throw new IllegalStateException("Installation is missing scope: " + scope);
        }
    }
}
```

Ví dụ này chỉ minh họa cách kiểm tra scope đã ghi nhận trong installation và xử lý response. `grantedScopes` phải được lưu từ kết quả OAuth/cài đặt đáng tin cậy, không lấy từ request người dùng. Nếu app sử dụng `chat:write.public`, guard cần kiểm tra scope bổ sung khi destination là public channel mà bot chưa tham gia. Với channel riêng tư, vẫn phải xác nhận bot có quyền truy cập.

Trong mã production, nên phân biệt lỗi cấu hình nội bộ với lỗi Slack trả về. Không chuyển nguyên exception chứa request URL, token hoặc payload nhạy cảm ra API công khai. Ghi log `team_id`, destination key, method, Slack error code và correlation ID ở mức được phép.

## 6. Kiểm tra token và scopes khi vận hành

### Xác nhận token thuộc installation nào

Method `auth.test` hữu ích để xác nhận token hiện tại còn được Slack nhận diện và trả về ngữ cảnh như user/team tương ứng. Đây là kiểm tra danh tính và ngữ cảnh; nó không chứng minh token có đủ scopes cho mọi method hoặc có quyền truy cập một private channel cụ thể.

Để kiểm tra scopes, sử dụng metadata lưu từ quy trình OAuth/cài đặt và đối chiếu với yêu cầu của method. Trong lúc phát triển, response lỗi `missing_scope` có thể chỉ ra scope cần có và scope hiện tại, nhưng không nên đợi production mới phát hiện. Kiểm tra thêm membership, trạng thái channel và quyền của bot.

### Khi thêm scope mới

Nếu method mới yêu cầu scope chưa được cấp, cập nhật cấu hình Slack app rồi thực hiện lại quy trình cài đặt/ủy quyền theo hướng dẫn của Slack để token nhận quyền mới. Chỉ sửa danh sách scope trong mã nguồn hoặc database mà không có sự chấp thuận tương ứng sẽ không cấp quyền thực tế cho token.

Nếu bật token rotation, lưu access token, refresh token và thời hạn hết hạn theo đúng installation. Khi refresh, cập nhật token mới một cách nhất quán để các instance không tiếp tục dùng token cũ đã bị thay thế. Không nhầm refresh token với OAuth client secret hoặc signing secret.

## 7. Phân loại lỗi theo nguyên nhân

Slack Web API có thể trả HTTP 200 nhưng JSON chứa `ok: false`. Vì vậy, chỉ kiểm tra HTTP status là chưa đủ. Với Slack SDK, kiểm tra `response.isOk()` và đọc `response.getError()` khi thất bại.

| Lỗi / dấu hiệu | Nhóm nguyên nhân | Hướng xử lý |
|---|---|---|
| `missing_scope` | Token thiếu OAuth scope | Đối chiếu method, thêm scope tối thiểu, xin chấp thuận/cài đặt lại và cập nhật installation |
| `not_authed`, `invalid_auth`, `token_revoked` | Token thiếu, sai hoặc bị thu hồi | Kiểm tra secret reference, installation và quy trình OAuth/refresh |
| `not_in_channel` | Bot chưa tham gia conversation | Mời bot vào channel hoặc chọn destination phù hợp; không retry liên tục |
| `channel_not_found` | Conversation ID sai, không tồn tại hoặc token không có quyền nhìn thấy | Kiểm tra workspace, installation, ID và quyền truy cập |
| `is_archived` | Channel đã lưu trữ | Chọn destination đang hoạt động hoặc cập nhật cấu hình |
| `invalid_arguments`, `missing_argument` | Tham số thiếu hoặc sai định dạng | Kiểm tra request builder, ID và payload |
| `cant_update_message`, `message_not_found` | Không có quyền sửa message hoặc message không còn tồn tại | Kiểm tra chủ sở hữu message, channel và timestamp |
| HTTP 429 / `ratelimited` | Vượt giới hạn tốc độ | Tôn trọng `Retry-After`, backoff có jitter và giới hạn retry |
| HTTP 5xx hoặc timeout | Lỗi tạm thời hoặc kết quả không xác định | Retry có giới hạn; với thao tác gửi có nguy cơ trùng, đối soát trước khi gửi lại |

Không coi mọi lỗi là retryable. Lỗi thiếu scope, sai tham số, channel không tồn tại hoặc bot không có quyền thường cần sửa cấu hình hoặc dữ liệu. Retry những lỗi này chỉ làm tăng request và gây nhiễu log.

## 8. Rate limit và retry theo method

Giới hạn tốc độ được áp dụng theo method và ngữ cảnh sử dụng, không phải chỉ theo một con số chung cho toàn bộ Slack app. Một worker gửi hàng loạt `chat.postMessage` có thể gặp rate limit khác với luồng đọc history. Khi nhận HTTP 429, đọc `Retry-After` và hoãn lần gọi tiếp theo ít nhất khoảng thời gian Slack yêu cầu.

Thiết kế queue nên tách theo installation và method/destination khi lưu lượng lớn. Giữ giới hạn đồng thời, thêm jitter để nhiều worker không retry cùng lúc và có dead-letter hoặc trạng thái lỗi cuối cùng cho request không thể gửi. Với message tạo mới, timeout có thể xảy ra sau khi Slack đã nhận message; không retry mù nếu duplicate gây tác động nghiệp vụ. Dùng event ID nội bộ để idempotency ở phía ứng dụng và có cơ chế đối soát phù hợp.

## 9. Checklist trước khi gọi một method

Trước khi triển khai một method mới, hãy trả lời các câu hỏi sau:

1. Method thao tác với loại tài nguyên nào và tham số định danh nào là bắt buộc?
2. ID truyền vào là user ID, conversation ID, message timestamp hay installation ID?
3. Method hỗ trợ bot token, user token hay cần app-level token?
4. OAuth scope nào cần cho đúng loại token và loại conversation?
5. Token được chọn từ installation/workspace nào; destination có thuộc cùng ngữ cảnh không?
6. Bot có là thành viên conversation hoặc có quyền truy cập tài nguyên không?
7. Có cần thêm scope như `chat:write.public` hoặc `users:read.email` cho use case cụ thể không?
8. Response có `ok` và dữ liệu cần thiết như `ts` không; code có kiểm tra lỗi nghiệp vụ không?
9. Lỗi nào có thể retry, `Retry-After` được xử lý ra sao và làm thế nào tránh gửi trùng?
10. Log có đủ correlation ID và mã lỗi để vận hành mà không lộ token hoặc payload nhạy cảm không?

Với hệ thống thông báo Slack, hãy bắt đầu từ method cụ thể rồi xác định tham số, loại token, scopes và quyền tài nguyên tương ứng. Lưu token theo installation, kiểm tra response `ok`, phân loại lỗi và retry theo giới hạn của method. Quy trình này giữ cho Java/Spring gửi đúng người nhận, đúng workspace và đúng thread mà không cấp quyền rộng hơn nhu cầu thực tế.
