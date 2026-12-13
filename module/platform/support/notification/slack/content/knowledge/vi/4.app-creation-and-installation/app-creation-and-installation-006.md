# Cài đặt app vào workspace và xác định quyền được cấp

Một Slack app chỉ có thể thực hiện các thao tác được cấp quyền trong workspace sau khi được cài đặt và người có thẩm quyền chấp thuận. Với ứng dụng Java/Spring gửi thông báo, quá trình này thường cấp bot token hoặc cấu hình Incoming Webhook để backend gửi message. Nếu ứng dụng cần đọc sự kiện, tra cứu người dùng hoặc xử lý nút tương tác, nó còn phải khai báo đúng OAuth scopes và bật các tính năng tương ứng.

Trong module `SUPPORT_NOTIFICATION_SLACK`, việc cài đặt cần được xem là một phần của thiết kế bảo mật. `SERVICE_NAME` xác định phạm vi là hệ thống thông báo Slack cho Java/Spring; mô tả module bao gồm Incoming Webhooks, Web API, Slack SDK, Block Kit, định tuyến channel/thread, bảo vệ token, rate limit, retry và kiểm thử. Vì vậy, bài này tập trung vào cách đưa app vào workspace, hiểu các quyền được chấp thuận và lưu thông tin cài đặt để backend chỉ sử dụng đúng quyền cần thiết.

## 1. Phân biệt Slack app, workspace và token

Slack app là cấu hình tích hợp được tạo trong Slack API. App định nghĩa các tính năng như bot user, Incoming Webhooks, Event Subscriptions, Interactivity và OAuth scopes. Workspace là môi trường Slack mà app được cài đặt. Việc tạo app trong trang quản lý ứng dụng chưa tự động cấp quyền cho app truy cập workspace.

Khi app được cài đặt, Slack thực hiện quy trình ủy quyền OAuth. Người cài đặt xem các quyền app yêu cầu và chấp thuận theo chính sách workspace. Sau khi hoàn tất, Slack trả về token và thông tin cài đặt tương ứng. Backend sử dụng token đúng loại để gọi Web API.

Các khái niệm cần phân biệt:

- **App configuration:** cấu hình ứng dụng, gồm tính năng, OAuth scopes, URL callback và các thiết lập liên quan.
- **Workspace installation:** một lần cài đặt app vào workspace cụ thể. Cùng một app có thể được cài ở nhiều workspace và mỗi nơi có thông tin cấp quyền riêng.
- **Bot token:** token đại diện cho bot user của app, thường dùng để gửi message bằng `chat.postMessage` hoặc gọi các API được cấp scope cho bot.
- **User token:** token đại diện cho người dùng đã ủy quyền. Chỉ dùng khi nghiệp vụ thực sự cần hành động dưới quyền người dùng và người dùng đã cấp scope tương ứng.
- **Incoming Webhook URL:** URL bí mật được cấp cho cấu hình webhook đã ủy quyền channel. Backend gửi HTTP POST tới URL này thay vì gọi Web API bằng bot token cho thao tác gửi đơn giản.
- **OAuth scope:** tên quyền mà app yêu cầu cho một loại token. Scope mô tả loại thao tác hoặc dữ liệu có thể truy cập; nó không tự bảo đảm bot là thành viên của mọi channel hoặc vượt qua chính sách quản trị workspace.

Không đồng nhất việc app đã được tạo, app đã được cài và app đang có quyền thực hiện một thao tác. Đây là ba trạng thái khác nhau cần kiểm tra riêng.

## 2. Chuẩn bị app trước khi cài đặt

Trước khi cài app, xác định rõ luồng nghiệp vụ và các tính năng thực sự cần bật. Với một dịch vụ chỉ gửi cảnh báo tới channel cố định, có thể dùng Incoming Webhooks. Nếu cần chọn channel động, gửi vào thread hoặc quản lý message, cấu hình bot user và bot token với Web API. Nếu cần nhận sự kiện hoặc xử lý thao tác từ người dùng, bổ sung Event Subscriptions hoặc Interactivity và endpoint tương ứng.

Quy trình chuẩn bị thường gồm:

1. Tạo Slack app trong trang quản lý ứng dụng Slack API, chọn workspace phát triển phù hợp.
2. Đặt tên app và kiểm tra workspace đích.
3. Mở **OAuth & Permissions** và khai báo bot token scopes hoặc user token scopes theo nhu cầu.
4. Bật **Bot Users**, **Incoming Webhooks**, **Event Subscriptions** hoặc **Interactivity & Shortcuts** nếu kiến trúc sử dụng các tính năng đó.
5. Nếu dùng OAuth redirect, đăng ký Redirect URL chính xác của backend. URL trong request ủy quyền phải khớp với URL đã cấu hình.
6. Triển khai hoặc chuẩn bị endpoint callback có HTTPS, xác minh `state` và xử lý mã OAuth ở phía server.
7. Kiểm tra quyền cài app của workspace. Workspace admin hoặc người quản lý ứng dụng có thể cần phê duyệt.

Không bật tất cả tính năng chỉ vì chúng có sẵn. Ví dụ, một sender Incoming Webhook không cần đọc lịch sử tin nhắn, nhận mọi event trong channel hoặc mở modal. Mỗi tính năng thêm vào sẽ mở rộng bề mặt quyền và số endpoint cần bảo vệ.

## 3. Cài đặt app vào workspace

Trong cấu hình Slack app, sau khi khai báo các scopes cần thiết, chọn **Install to Workspace** hoặc nút cài đặt tương ứng. Slack chuyển người cài đặt tới màn hình ủy quyền. Màn hình này hiển thị app và các quyền được yêu cầu. Người cài đặt kiểm tra thông tin rồi chọn cho phép.

```mermaid
sequenceDiagram
    actor Admin as Người cài đặt
    participant Slack
    participant App as Spring Boot
    Admin->>Slack: Chọn Install to Workspace
    Slack->>Admin: Hiển thị app và quyền yêu cầu
    Admin->>Slack: Chấp thuận
    Slack-->>App: Redirect về callback kèm code và state
    App->>App: Kiểm tra state và đổi code lấy token
    App->>Slack: oauth.v2.access
    Slack-->>App: Installation info và token
    App->>App: Lưu token an toàn theo workspace
```

Nếu app đã được cài, trang cấu hình có thể hiển thị nút **Reinstall to Workspace** khi scopes hoặc một số thiết lập quyền thay đổi. Việc thay đổi cấu hình trong trang Slack API không có nghĩa token cũ đã tự nhận thêm quyền. Cần hoàn thành quy trình cài đặt lại hoặc ủy quyền lại theo yêu cầu của Slack để workspace chấp thuận các quyền mới.

### Ai có thể cài đặt?

Quyền cài app phụ thuộc chính sách workspace hoặc Enterprise Grid. Một số workspace cho phép thành viên tự cài app; nơi khác chỉ admin được cài hoặc mọi yêu cầu đều phải qua quy trình phê duyệt. Nếu không thấy nút cài đặt, không thể hoàn tất OAuth hoặc màn hình báo cần phê duyệt, hãy kiểm tra chính sách app của workspace và làm việc với admin theo quy trình nội bộ.

Với app nội bộ, cài vào workspace thử nghiệm trước khi đưa vào workspace vận hành. Với app phân phối cho nhiều workspace, cần quản lý mỗi lần cài đặt độc lập, gắn token với đúng `team_id` hoặc thông tin enterprise phù hợp. Không dùng một token của workspace thử nghiệm để gửi thông báo vào workspace production.

## 4. OAuth scopes: quyền của bot và quyền của người dùng

Slack phân loại OAuth scopes theo ngữ cảnh token. **Bot Token Scopes** cấp quyền cho bot user của app. **User Token Scopes** cấp quyền cho token đại diện người dùng đã ủy quyền. Hai nhóm này không thể thay thế tùy ý cho nhau.

Ví dụ, nếu backend cần gửi message bằng bot user, hãy yêu cầu `chat:write` trong Bot Token Scopes. Thêm `chat:write` vào User Token Scopes không tự cấp quyền gửi bằng bot token. Ngược lại, một scope dành cho user token không làm bot có quyền đọc dữ liệu của người dùng.

Một số scope thường gặp trong hệ thống thông báo:

| Nhu cầu | Scope hoặc cấu hình liên quan | Ý nghĩa và lưu ý |
|---|---|---|
| Gửi message bằng bot | `chat:write` trong Bot Token Scopes | Cho phép bot gửi message qua các phương thức chat được scope này hỗ trợ |
| Gửi message tới public channel mà bot chưa tham gia | `chat:write.public` nếu thật sự cần | Có thể cho phép gửi tới public channel mà bot không phải thành viên; cân nhắc mời bot vào channel thay vì mở rộng quyền |
| Xem thông tin cơ bản của public channel | `channels:read` | Phục vụ tra cứu metadata channel, không cấp quyền đọc toàn bộ nội dung message |
| Đọc lịch sử public channel | `channels:history` | Quyền đọc nội dung lịch sử public channel; chỉ thêm nếu bot thực sự cần |
| Đọc lịch sử private channel | `groups:history` | Cần quyền phù hợp và bot phải được tham gia private channel theo điều kiện của Slack |
| Đọc tin nhắn trực tiếp | `im:history` hoặc `mpim:history` | Chỉ yêu cầu nếu sản phẩm cần xử lý nội dung DM hoặc nhóm DM tương ứng |
| Tra cứu thông tin người dùng | `users:read` | Dùng khi cần lấy thông tin user; cân nhắc phạm vi dữ liệu truy cập |
| Gửi bằng Incoming Webhook | Bật Incoming Webhooks và ủy quyền channel | Slack cấp URL webhook gắn với channel; quản lý URL như bí mật |

Bảng trên là ví dụ định hướng, không phải danh sách quyền mặc định cho mọi app. Tên scope, khả năng của phương thức API và yêu cầu quyền có thể thay đổi theo API hoặc loại token. Khi triển khai, đối chiếu tài liệu Slack cho từng phương thức cụ thể và chỉ yêu cầu scope thực sự cần.

### Scope không đồng nghĩa với quyền truy cập mọi channel

Một bot có `chat:write` vẫn có thể không gửi được vào một private channel mà bot chưa được mời. Một bot có scope đọc lịch sử cũng không mặc nhiên được đọc mọi private channel trong workspace. Scope là một điều kiện quyền ở cấp API; membership, quyền của người cài đặt và chính sách workspace vẫn có thể giới hạn kết quả.

Đối với cảnh báo vận hành, cách dễ kiểm soát thường là mời bot vào các channel đã được phê duyệt và lưu channel ID trong cấu hình. Chỉ cân nhắc `chat:write.public` nếu có lý do rõ ràng để gửi tới public channel mà bot không tham gia.

## 5. Hiểu kết quả OAuth sau khi cài đặt

Với OAuth v2, Slack chuyển người dùng về Redirect URL đã đăng ký kèm authorization `code` và `state`. Backend kiểm tra `state`, sau đó đổi `code` lấy thông tin cài đặt bằng phương thức `oauth.v2.access`. Việc đổi code phải diễn ra ở server; không gửi client secret hoặc access token xuống trình duyệt.

Phản hồi OAuth v2 có thể chứa thông tin như:

- `ok`: kết quả xử lý OAuth.
- `access_token` và `token_type`: token và loại token ở cấp cài đặt.
- `scope`: các scope được cấp cho token tương ứng.
- `team`: thông tin workspace, thường gồm ID và tên.
- `enterprise`: thông tin tổ chức nếu có.
- `is_enterprise_install`: cho biết kiểu cài đặt ở cấp enterprise.
- `bot_user_id`: ID bot user nếu app có bot.
- `authed_user`: thông tin token người dùng nếu luồng cài đặt trả về user token.
- `incoming_webhook`: thông tin webhook nếu tính năng và luồng ủy quyền có cấp webhook, có thể gồm URL, channel và channel ID.

Không phải phản hồi nào cũng có tất cả các trường trên. Kiểu cài đặt, scopes, tính năng app và cấu hình token rotation quyết định trường nào xuất hiện. Hãy kiểm tra trường thực tế và không giả định `incoming_webhook`, `authed_user` hoặc `bot_user_id` luôn tồn tại.

Đặc biệt, trường `scope` trong phản hồi OAuth là bằng chứng quan trọng để ghi nhận quyền được cấp. Lưu lại scopes thực tế cùng token và workspace để backend có thể đối chiếu trước khi gọi API. Không chỉ dựa vào danh sách scopes đang hiển thị trong trang cấu hình app vì danh sách yêu cầu và danh sách đã được workspace chấp thuận có thể khác nhau cho đến khi cài đặt hoặc cài đặt lại hoàn tất.

## 6. Ví dụ luồng OAuth callback trong Spring Boot

Ví dụ dưới đây minh họa cách tạo authorization URL với `state` và nhận callback. Phần lưu state cần dùng session hoặc kho lưu trữ phía server có thời hạn, dùng một lần và gắn với người bắt đầu cài đặt. Không chấp nhận `state` do trình duyệt tự gửi mà không so sánh với giá trị đã lưu.

```java
@Controller
public class SlackInstallController {
    private final SlackOAuthService oauthService;
    private final InstallStateStore stateStore;

    public SlackInstallController(
            SlackOAuthService oauthService,
            InstallStateStore stateStore) {
        this.oauthService = oauthService;
        this.stateStore = stateStore;
    }

    @GetMapping("/integrations/slack/install")
    public void install(HttpServletResponse response, HttpSession session)
            throws IOException {
        String state = stateStore.createAndStore(session.getId());
        URI authorizeUri = oauthService.buildAuthorizeUri(state);
        response.sendRedirect(authorizeUri.toString());
    }

    @GetMapping("/integrations/slack/oauth/callback")
    public ResponseEntity<String> callback(
            @RequestParam String code,
            @RequestParam String state,
            HttpSession session) {
        if (!stateStore.consumeIfValid(session.getId(), state)) {
            return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                    .body("Invalid OAuth state");
        }

        oauthService.exchangeCodeAndStoreInstallation(code);
        return ResponseEntity.ok("Slack workspace installation completed");
    }
}
```

`SlackOAuthService` trong ví dụ chịu trách nhiệm tạo URL ủy quyền, đổi code qua `oauth.v2.access`, kiểm tra phản hồi và lưu installation. `InstallStateStore` đại diện cho kho state có thời hạn; đây là giao diện minh họa, không phải lớp có sẵn trong Spring. Trong ứng dụng thực tế, cần xử lý cả callback có `error`, xác thực session hoặc correlation phù hợp, giới hạn thời gian của state và tránh xử lý lại cùng một code.

URL ủy quyền thường chứa `client_id`, `scope` cho bot token, `user_scope` nếu cần user token, `redirect_uri` và `state`. Hãy URL-encode các tham số. Redirect URI phải trùng với một URL đã đăng ký trong cấu hình Slack app. Chỉ thêm `user_scope` khi có nghiệp vụ cần token đại diện người dùng.

Khi đổi code, gửi `client_id`, `client_secret`, `code` và `redirect_uri` tương ứng tới endpoint OAuth v2 của Slack qua HTTPS. Giữ client secret ở backend. Kiểm tra `ok` và các trường bắt buộc trước khi ghi nhận cài đặt. Nếu Slack trả lỗi, không lưu một installation giả hoặc token rỗng.

## 7. Lưu installation và token an toàn

Một ứng dụng có thể được cài ở nhiều workspace. Vì vậy, không nên lưu một biến `SLACK_BOT_TOKEN` duy nhất nếu backend phục vụ nhiều workspace. Cần lưu thông tin cài đặt theo định danh workspace hoặc enterprise thích hợp.

Một bản ghi cài đặt có thể có các trường sau:

| Trường | Mục đích |
|---|---|
| `team_id` | Xác định workspace đã cài app |
| `enterprise_id` | Xác định enterprise nếu phản hồi cung cấp |
| `is_enterprise_install` | Phân biệt kiểu cài đặt enterprise |
| `bot_user_id` | Nhận diện bot user của installation |
| `bot_access_token` | Token bot đã mã hóa hoặc tham chiếu tới secret store |
| `bot_scopes` | Danh sách scope bot thực tế được cấp |
| `user_access_token` | Chỉ lưu nếu luồng cần user token và Slack trả về |
| `user_scopes` | Scope thực tế của user token |
| `incoming_webhook_url` | URL webhook nếu được cấp; luôn coi là secret |
| `webhook_channel_id` | Channel gắn với webhook |
| `installed_at` / `updated_at` | Thời điểm cài hoặc cập nhật quyền |
| `token_expires_at` / refresh token | Dùng khi bật token rotation |

Không nhất thiết phải lưu tất cả các trường. Chỉ lưu thông tin cần cho luồng sản phẩm. Token và webhook URL phải được mã hóa khi lưu hoặc giữ trong secret manager; hạn chế người và service có thể đọc; không trả chúng trong API quản trị hoặc ghi vào log.

Với Slack token rotation, access token có thời hạn và cần refresh bằng refresh token theo quy trình Slack quy định. Khi bật rotation, lưu refresh token mới an toàn sau mỗi lần refresh thành công, cập nhật thời hạn và xử lý đồng bộ để hai worker không cùng refresh một token cũ. Không giả định mọi token đều có cùng thời hạn hoặc refresh token luôn có sẵn; dựa vào trường thực tế Slack trả về và cấu hình ứng dụng.

Khi một workspace gỡ app hoặc thu hồi quyền, token có thể không còn sử dụng được. Cần có cơ chế đánh dấu installation không hoạt động khi nhận tín hiệu gỡ cài đặt phù hợp hoặc khi API xác nhận token bị thu hồi. Không tiếp tục retry gửi thông báo vô hạn bằng token đã mất hiệu lực.

## 8. Xác định quyền thực tế trước khi gọi API

Trước khi gọi một Slack API, backend cần biết:

1. Request đang dùng installation của workspace nào?
2. Token là bot token hay user token?
3. Scope thực tế được cấp cho đúng token đó là gì?
4. Bot có tham gia channel đích hoặc có quyền truy cập tài nguyên không?
5. Workspace có chính sách hoặc giới hạn nào ảnh hưởng tới thao tác không?

Ví dụ, service gửi cảnh báo cần `chat:write` trên bot token. Nếu scope không có, xử lý như lỗi cấu hình quyền và hướng dẫn admin cài đặt lại app sau khi bổ sung scope. Nếu scope đã có nhưng Slack báo bot không ở trong channel, kiểm tra membership và mời bot vào channel được phép. Hai tình huống này có nguyên nhân khác nhau nên không nên xử lý cùng một cách.

Có thể xây dựng một kiểm tra trước khi gửi:

```java
public void requireScope(Installation installation, String requiredScope) {
    if (!installation.botScopes().contains(requiredScope)) {
        throw new MissingSlackScopeException(
                "Installation is missing required bot scope: " + requiredScope);
    }
}
```

Đây là ví dụ kiểm tra trong ứng dụng, không thay thế việc Slack xác thực token và quyền ở phía API. `Installation` và `MissingSlackScopeException` là kiểu dữ liệu nội bộ do dự án định nghĩa. Sau khi kiểm tra scope, vẫn phải xử lý lỗi API vì token có thể bị thu hồi, channel có thể bị xóa hoặc chính sách workspace có thể thay đổi.

Nên lưu danh sách scope theo từng token riêng biệt. Nếu chỉ lưu một chuỗi `scope` chung cho cả bot và user token, hệ thống có thể vô tình cho rằng bot được cấp một quyền chỉ tồn tại trên user token.

## 9. Thay đổi scope và cài đặt lại app

Khi phát triển tính năng mới, có thể cần thêm scope. Ví dụ, bản đầu chỉ gửi cảnh báo với `chat:write`; bản sau muốn tra cứu tên channel có thể cần thêm scope đọc metadata phù hợp. Quy trình thay đổi an toàn gồm:

1. Xác định API mới và scope tối thiểu mà API yêu cầu.
2. Cập nhật Bot Token Scopes hoặc User Token Scopes đúng loại token.
3. Kiểm tra các quyền hiện tại và đánh giá ảnh hưởng của quyền bổ sung.
4. Cài đặt lại app vào workspace để người có thẩm quyền xem và chấp thuận quyền mới.
5. Nhận kết quả OAuth mới, cập nhật token và danh sách scope được cấp.
6. Kiểm thử thao tác mới bằng installation đã cập nhật.

Không xóa một scope cũ khỏi cấu hình rồi giả định token đã mất quyền ngay lập tức. Hãy kiểm tra trạng thái installation và làm theo quy trình cài đặt lại hoặc thu hồi phù hợp. Trong môi trường nhiều workspace, có thể có workspace đã chấp thuận scope mới và workspace khác chưa; lưu trạng thái theo từng installation và thông báo rõ workspace nào cần được cập nhật.

Nếu một scope mới làm tăng khả năng truy cập dữ liệu, cần đánh giá lại log, lưu trữ và quyền của nhân sự vận hành. Thay đổi quyền là thay đổi bảo mật, không chỉ là một bước cấu hình để làm API hết lỗi.

## 10. Kiểm thử cài đặt và quyền

Kiểm thử cần bao gồm cả trường hợp cài thành công và các tình huống quyền không đầy đủ:

- Người cài đặt chấp thuận OAuth và callback nhận đúng installation.
- `state` hợp lệ được chấp nhận; `state` sai, hết hạn hoặc đã dùng bị từ chối.
- Callback bị người dùng hủy hoặc Slack trả lỗi OAuth được xử lý rõ ràng.
- Backend đổi code ở server và không đưa client secret hoặc token vào trình duyệt.
- Installation lưu đúng `team_id`, enterprise metadata, bot user ID và scopes thực tế.
- Bot token và user token được lưu, truy xuất và kiểm tra riêng.
- Bot có `chat:write` gửi được tới channel thử nghiệm mà bot có quyền truy cập.
- Thiếu scope được nhận diện là lỗi cấu hình; bot không có membership được nhận diện riêng.
- Khi thêm scope, quy trình cài đặt lại cập nhật installation và token theo phản hồi Slack.
- Khi token bị thu hồi hoặc app bị gỡ, installation chuyển sang trạng thái không hoạt động và ngừng gửi tự động.
- Khi bật token rotation, refresh token được cập nhật và không ghi vào log.

Dùng workspace thử nghiệm và channel riêng cho kiểm thử. Không xác nhận cài đặt thành công chỉ dựa vào việc trình duyệt quay về callback; phải kiểm tra phản hồi OAuth, lưu trữ installation và thực hiện một API call phù hợp để xác nhận quyền cần dùng.

## 11. Checklist trước khi đưa app vào workspace vận hành

- [ ] Đã xác định app cần Incoming Webhooks, Web API, Events API hay Interactivity.
- [ ] Bot Token Scopes và User Token Scopes được khai báo riêng, ở mức tối thiểu.
- [ ] Người cài đặt có quyền theo chính sách workspace và đã xem màn hình ủy quyền.
- [ ] Redirect URL đã đăng ký chính xác; OAuth `state` được tạo, kiểm tra và chỉ dùng một lần.
- [ ] Code OAuth được đổi ở backend; client secret không xuất hiện ở trình duyệt.
- [ ] Đã lưu đúng workspace/enterprise, token type và scopes thực tế.
- [ ] Bot token, user token, refresh token và Incoming Webhook URL được bảo vệ như bí mật.
- [ ] Bot đã được mời vào channel cần gửi nếu thao tác yêu cầu membership.
- [ ] Quy trình cài đặt lại app đã được xác định khi thêm hoặc thay đổi scopes.
- [ ] Có xử lý thu hồi token, gỡ app và trạng thái installation không hoạt động.
- [ ] Đã kiểm thử callback, scope thiếu, quyền channel và gửi message trong workspace thử nghiệm.

App chỉ nên được đưa vào workspace vận hành sau khi quyền được yêu cầu, quyền thực tế được cấp và cách lưu token đã được xác minh. Với hệ thống thông báo Slack cho Java/Spring, hãy bắt đầu từ quyền gửi tối thiểu, cài app vào workspace thử nghiệm, xác nhận bot hoặc webhook gửi đúng channel, rồi mới mở rộng sang đọc event hay tương tác khi sản phẩm thực sự cần.
