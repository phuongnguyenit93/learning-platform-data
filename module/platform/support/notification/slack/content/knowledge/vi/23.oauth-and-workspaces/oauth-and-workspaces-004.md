# Chọn đúng bot token, webhook và đích gửi cho từng installation

Một Slack app có thể được cài vào nhiều workspace, và mỗi workspace có thể chọn channel nhận thông báo khác nhau. Khi đó, ứng dụng Java/Spring phải xác định đúng installation trước khi lấy credential và định tuyến message. Dùng một bot token hoặc một Incoming Webhook URL dùng chung cho mọi workspace có thể khiến message đi sai tenant, bị từ chối quyền hoặc làm lộ dữ liệu giữa các khách hàng.

Hãy coi mỗi lần cài đặt Slack app là một installation có định danh và credential riêng. Lưu `team_id`, `enterprise_id` khi có, bot token, webhook URL nếu installation cấp webhook, scope và trạng thái installation trong kho dữ liệu bảo mật. Khi gửi, resolve installation từ tenant/workspace của sự kiện, sau đó resolve recipient key thành channel ID hoặc webhook của chính installation đó. Không chọn credential bằng channel name hoặc bằng một token mặc định toàn cục.

```mermaid
flowchart TD
    A[Business event] --> B[Resolve tenant/workspace context]
    B --> C[Find active Slack installation]
    C --> D{Credential available?}
    D -->|No| E[Hold / report installation missing]
    D -->|Yes| F[Resolve recipient key]
    F --> G{Transport policy}
    G -->|Web API| H[Use installation bot token]
    G -->|Incoming Webhook| I[Use installation webhook URL]
    H --> J[Send to validated channel ID]
    I --> K[Send to configured webhook destination]
    J --> L[Store delivery result]
    K --> L
```

## 1. Installation là ranh giới credential và định tuyến

Slack app là định nghĩa tích hợp; installation là lần app được cài vào một workspace hoặc enterprise context. Một app có thể có nhiều installation độc lập. Mỗi installation có thể có bot user, token, scope và cấu hình đích gửi riêng.

Ví dụ, một nền tảng SaaS phục vụ ba khách hàng:

| Khách hàng | Slack workspace | Channel nhận cảnh báo | Credential |
|---|---|---|---|
| Công ty A | `T_A` | `C_A_SUPPORT` | Bot token của installation A |
| Công ty B | `T_B` | `C_B_SUPPORT` | Bot token của installation B |
| Công ty C | `T_C` | `C_C_SUPPORT` | Webhook URL của installation C hoặc bot token C |

Sự kiện từ khách hàng B phải được gửi bằng installation B. Không được lấy channel `C_B_SUPPORT` rồi dùng token của A chỉ vì token A đang có sẵn trong cấu hình. Channel ID có ý nghĩa trong workspace tương ứng; credential và đích phải được kiểm tra như một cặp.

Một installation record nên đại diện cho đúng phạm vi Slack đã cài app. Với workspace thông thường, `team_id` là định danh quan trọng. Với Slack Enterprise Grid, cần lưu thêm `enterprise_id` và thông tin team/workspace cụ thể khi có. Một installation cấp enterprise không có nghĩa mọi channel trong mọi team đều có thể được định tuyến tùy ý; vẫn phải xác định team/channel đích và quyền truy cập tương ứng.

## 2. Phân biệt bot token, user token và Incoming Webhook

Ba loại credential có mục đích và quyền khác nhau:

| Credential | Đặc điểm | Dùng khi |
|---|---|---|
| Bot token (`xoxb-...`) | Đại diện bot của app trong installation; quyền dựa trên bot scopes và membership | Gửi message, cập nhật message, đọc dữ liệu mà bot được cấp quyền |
| User token (`xoxp-...`) | Đại diện người dùng đã cấp quyền; phạm vi quyền và vòng đời gắn với user authorization | Chỉ khi tính năng thực sự cần hành động dưới danh nghĩa user |
| Incoming Webhook URL | URL bí mật được cấp cho installation và channel đã chọn | Gửi message một chiều tới destination webhook đã cấu hình |

Đối với hệ thống thông báo, bot token thường là lựa chọn phù hợp cho Web API vì hành động được thực hiện dưới danh nghĩa bot và có thể dùng các method như `chat.postMessage`, `chat.update` hoặc `chat.getPermalink` theo scope được cấp. User token chỉ nên dùng khi có yêu cầu rõ ràng về danh nghĩa hoặc quyền của người dùng; không dùng user token như một cách né giới hạn bot membership.

Incoming Webhook phù hợp với luồng gửi một chiều. URL webhook gắn với một destination đã chọn trong quá trình cài đặt. Webhook không thay thế bot token cho các thao tác cần quản lý message lifecycle, truy vấn channel hoặc thực hiện nhiều Web API method.

Không suy ra loại credential chỉ từ chuỗi hiển thị trong log. Lưu `credential_type`/`transport` rõ ràng trong installation record và giữ giá trị secret trong secret store.

## 3. Luồng OAuth cài đặt Slack app

Với ứng dụng nhiều workspace, OAuth là quy trình tạo hoặc cập nhật installation. Luồng OAuth v2 thường gồm:

1. Người quản trị workspace bắt đầu cài Slack app.
2. Ứng dụng tạo URL authorize với `client_id`, redirect URI, bot scopes cần thiết và tham số `state` ngẫu nhiên.
3. Slack chuyển người dùng tới màn hình cấp quyền.
4. Sau khi chấp thuận, Slack redirect về callback của ứng dụng với authorization `code` và `state`.
5. Backend xác minh `state`, sau đó đổi code bằng `oauth.v2.access`.
6. Backend đọc installation metadata và credential từ response.
7. Backend lưu installation và destination configuration an toàn.
8. Ứng dụng đánh dấu installation active sau khi dữ liệu được commit.

`state` chống CSRF và phải gắn với phiên cài đặt bắt đầu từ ứng dụng. Dùng giá trị khó đoán, có thời hạn và chỉ chấp nhận một lần. Không tin `team_id` hoặc workspace được gửi từ browser làm bằng chứng cài đặt; lấy thông tin installation từ response OAuth đã xác thực.

Ví dụ URL authorize rút gọn:

```text
https://slack.com/oauth/v2/authorize
  ?client_id=YOUR_CLIENT_ID
  &scope=chat:write,channels:read
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fslack%2Foauth%2Fcallback
  &state=RANDOM_ONE_TIME_STATE
```

Các scope trong ví dụ chỉ minh họa. Chọn scope nhỏ nhất đáp ứng chức năng thực tế; nếu dùng Incoming Webhooks, yêu cầu scope `incoming-webhook` theo luồng cài đặt Slack hỗ trợ. Không xin quyền đọc message hoặc quản trị workspace nếu ứng dụng chỉ cần gửi cảnh báo.

## 4. Đọc OAuth response và tạo installation record

OAuth v2 response có thể cung cấp thông tin như `access_token`, `token_type`, `scope`, `app_id`, `team`, `enterprise`, `bot_user_id`, `authed_user` và `incoming_webhook` khi scope/luồng cài đặt tương ứng được sử dụng.

Các trường cần quan tâm:

| Trường response | Cách dùng |
|---|---|
| `team.id` | Workspace ID của installation khi có |
| `team.name` | Tên hiển thị để vận hành; không dùng làm khóa duy nhất |
| `enterprise.id` | Enterprise ID nếu installation thuộc Enterprise Grid |
| `access_token` | Bot token hoặc token tương ứng được trả về; lưu dưới dạng secret |
| `scope` | Scope đã được cấp; lưu để kiểm tra khả năng method |
| `bot_user_id` | Định danh bot user trong installation |
| `incoming_webhook.url` | Webhook URL nếu OAuth response cấp webhook |
| `incoming_webhook.channel_id` | Channel ID được liên kết với webhook |
| `incoming_webhook.channel` | Tên channel để hiển thị; có thể thay đổi |
| `incoming_webhook.configuration_url` | Link cấu hình webhook nếu Slack trả về |

Không phải response nào cũng có mọi trường. Ví dụ, nếu app không yêu cầu Incoming Webhook thì không có lý do để giả định `incoming_webhook.url` tồn tại. Enterprise installation có thể có cấu trúc team khác workspace thông thường. Parse các trường nullable và validate điều kiện cần cho loại installation trước khi lưu.

Ví dụ JSON minh họa:

```json
{
  "ok": true,
  "access_token": "xoxb-example-token",
  "token_type": "bot",
  "scope": "chat:write,channels:read",
  "app_id": "A0123456789",
  "team": {
    "id": "T0123456789",
    "name": "Acme Workspace"
  },
  "enterprise": null,
  "bot_user_id": "U0123456789"
}
```

Token và ID trong ví dụ không phải credential thật. Nếu response có `incoming_webhook`, lưu webhook URL riêng dưới dạng secret và lấy `channel_id` từ response; không tự tạo URL dựa trên channel name.

## 5. Thiết kế dữ liệu installation và secret store

Không lưu tất cả credential trong một biến môi trường duy nhất nếu ứng dụng phục vụ nhiều workspace. Cần có một installation registry và một kho secret có phân quyền.

Một mô hình dữ liệu có thể gồm:

| Bảng/đối tượng | Trường tiêu biểu | Vai trò |
|---|---|---|
| `slack_installation` | `installation_id`, `app_id`, `team_id`, `enterprise_id`, `bot_user_id`, `status`, `installed_at`, `updated_at` | Metadata installation và trạng thái |
| `slack_installation_secret` | `installation_id`, `credential_type`, `secret_ref`, `expires_at`, `refresh_secret_ref` | Tham chiếu secret, không lưu plaintext trong bảng thường |
| `slack_scope_grant` | `installation_id`, `scope_type`, `scope_name` | Scope đã được cấp |
| `slack_destination` | `installation_id`, `recipient_key`, `channel_id`, `transport`, `secret_ref`, `enabled` | Mapping recipient tới channel hoặc webhook |
| `slack_delivery` | `delivery_id`, `event_id`, `installation_id`, `recipient_key`, `status`, `attempt_count` | Truy vết từng lần gửi |

Nếu lưu credential trong secret manager, database chỉ giữ `secret_ref`. Nếu tổ chức yêu cầu mã hóa trực tiếp trong database, dùng envelope encryption/KMS, giới hạn quyền đọc và rotation. Không lưu token hoặc webhook URL trong cột có thể xuất ra analytics, debug dump hoặc bản backup không được bảo vệ.

Khóa installation nên ổn định và duy nhất trong phạm vi app. Một lựa chọn là `app_id + enterprise_id + team_id` với xử lý rõ các trường null; hoặc dùng `installation_id` nội bộ được tạo khi callback OAuth được xác nhận. Không dùng tên workspace vì tên có thể đổi hoặc trùng.

## 6. Lưu Incoming Webhook đúng installation

Khi OAuth cấp Incoming Webhook, Slack trả URL và thông tin channel liên quan. Lưu cả webhook URL và `channel_id` dưới cùng installation. URL webhook là secret có khả năng gửi message; người có URL có thể sử dụng quyền gửi tới destination đó.

Ví dụ destination record:

```json
{
  "installation_id": "inst-7f12",
  "recipient_key": "support-on-call",
  "transport": "INCOMING_WEBHOOK",
  "channel_id": "C0123456789",
  "channel_name_snapshot": "support-alerts",
  "secret_ref": "secret/slack/inst-7f12/webhook/support-on-call",
  "enabled": true
}
```

`channel_name_snapshot` chỉ để hiển thị. Nếu channel được đổi tên, ID vẫn là định danh ổn định hơn. Nếu người quản trị thay đổi webhook hoặc cài lại app, cập nhật secret reference theo installation mới và giữ audit thay đổi. Không ghi webhook URL đầy đủ vào log, exception hoặc giao diện cấu hình.

Một installation có thể có nhiều recipient key. Nếu mỗi webhook gắn với một channel, tạo mapping riêng cho từng destination được cấu hình. Không giả định một webhook có thể đổi channel bằng cách thêm `channel` vào payload; đích gửi được ràng buộc với webhook đã cấp.

## 7. Chọn destination theo tenant context

Mỗi business event cần mang tenant/workspace context đáng tin cậy từ hệ thống nội bộ. Recipient router dùng context đó để tìm installation active, sau đó mapping `recipient_key` để tìm destination.

Luồng resolve:

1. Lấy tenant ID từ domain nghiệp vụ đã xác thực.
2. Tra Slack installation đang active của tenant và app.
3. Kiểm tra `team_id`/`enterprise_id` phù hợp với context.
4. Tra recipient key, ví dụ `support-on-call` hoặc `payments-alerts`.
5. Kiểm tra destination enabled và transport được policy cho phép.
6. Lấy channel ID hoặc secret reference của webhook từ registry.
7. Gửi qua adapter tương ứng và ghi lại installation/destination đã chọn.

Không nhận `channel_id`, bot token hoặc webhook URL tùy ý từ request client rồi gửi trực tiếp. Client có thể yêu cầu recipient key đã được allowlist; server mới là nơi resolve key thành destination cụ thể. Điều này giảm nguy cơ tenant A gửi nhầm thông báo sang workspace B hoặc gửi tới channel không được phép.

Ví dụ router:

```java
public record SlackDestination(
    String installationId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String transport,
    String secretRef
) {}

public SlackDestination resolve(
    String tenantId,
    String recipientKey
) {
    SlackInstallation installation = installations
        .findActiveByTenant(tenantId)
        .orElseThrow(() -> new SlackInstallationMissingException(tenantId));

    return destinations
        .findEnabled(installation.id(), recipientKey)
        .orElseThrow(() -> new SlackDestinationMissingException(recipientKey));
}
```

Ví dụ chỉ thể hiện logic tra cứu; implementation cần kiểm tra app ID, workspace/enterprise context và trạng thái secret trước khi trả destination. Không fallback sang installation đầu tiên trong database khi không tìm thấy mapping. Thiếu installation là lỗi định tuyến cần được ghi nhận và xử lý rõ.

## 8. Chọn bot token cho Slack Web API

Với Web API, lấy bot token từ secret reference của installation đã resolve. Không dùng một `MethodsClient` mặc định toàn cục gắn với token của workspace đầu tiên.

Có thể tạo client theo installation và cache có giới hạn:

```java
public MethodsClient methodsClientFor(SlackInstallation installation) {
    String botToken = secretStore.read(installation.botTokenSecretRef());
    return slack.methods(botToken);
}
```

Đây là ví dụ ngắn; `slack` là Slack SDK facade được quản lý bởi ứng dụng. Trong production, tránh tạo client mới cho từng message nếu việc đó tạo transport/connection pool mới. Có thể cache `MethodsClient` theo installation ID và secret version, đồng thời loại cache khi token bị rotation, revoke hoặc installation bị gỡ.

Cache key không được chứa token plaintext. Khi secret version thay đổi, invalidation phải bảo đảm request mới dùng credential mới. Request đang chạy có thể hoàn tất bằng token cũ theo chính sách chuyển đổi; không xóa secret cũ trước khi các tác vụ hợp lệ đã được xử lý hoặc hết thời hạn.

Một app phục vụ nhiều workspace có thể có nhiều bot token khác nhau. Không dùng token của installation A cho channel thuộc B dù method và scope trùng nhau. Kiểm tra installation context trước khi gọi API; Slack response có thể trả `channel_not_found` hoặc lỗi quyền nếu token không thể truy cập channel đích.

## 9. Scope và quyền phải gắn với installation

Scope được cấp trong OAuth response là một phần của cấu hình installation. Một workspace có thể cài app với scope khác workspace khác nếu quá trình cài đặt hoặc nâng quyền diễn ra ở thời điểm khác nhau.

Ví dụ scope thường gặp:

| Nhu cầu | Scope thường cần xem xét |
|---|---|
| Gửi message bằng bot | `chat:write` |
| Gửi message tới public channel mà bot chưa tham gia (nếu thiết kế cho phép) | `chat:write.public` |
| Đọc danh sách public channel để chọn đích | `channels:read` |
| Đọc thông tin private channel mà bot có quyền | `groups:read` hoặc scope tương ứng theo API cần gọi |
| Upload file | `files:write` |
| Gửi Incoming Webhook | `incoming-webhook` trong luồng cài đặt phù hợp |

Scope cụ thể phụ thuộc method, loại token và phiên bản Slack API. Kiểm tra tài liệu method đang gọi và chỉ xin quyền tối thiểu. `chat:write.public` không thay thế mọi yêu cầu membership hoặc quyền truy cập channel riêng tư. Cách an toàn phổ biến là mời bot vào channel đích.

Lưu scope đã cấp để adapter có thể kiểm tra capability trước khi gọi method. Nếu thiếu scope, dừng retry tự động và yêu cầu người quản trị reauthorize/reinstall để cấp quyền. Không thử đổi sang user token hoặc webhook khác một cách âm thầm để né lỗi scope.

## 10. OAuth callback trong Java/Spring

Callback cần xác minh state trước khi đổi code. Sau đó đổi code bằng Slack OAuth v2 và lưu installation. Ví dụ cấu trúc:

```java
@RestController
public class SlackOAuthController {
    private final OAuthStateStore states;
    private final SlackOAuthService oauthService;

    @GetMapping("/slack/oauth/callback")
    public ResponseEntity<String> callback(
        @RequestParam String code,
        @RequestParam String state
    ) {
        OAuthInstallContext context = states.consumeValid(state);
        SlackInstallationData installation = oauthService.exchangeCode(code);
        oauthService.persistInstallation(context, installation);
        return ResponseEntity.ok("Slack workspace connected");
    }
}
```

`consumeValid` phải kiểm tra state tồn tại, chưa dùng, chưa hết hạn và gắn với người dùng/tenant đã bắt đầu quy trình. `exchangeCode` gọi `oauth.v2.access` qua SDK hoặc HTTP client; `persistInstallation` phải lưu secret an toàn và metadata trong transaction phù hợp. Không đưa `code`, token hoặc webhook URL vào response browser hay log.

Ví dụ service pseudo-code:

```java
public SlackInstallationData exchangeCode(String code) {
    var response = slack.methods().oauthV2Access(request -> request
        .clientId(properties.clientId())
        .clientSecret(secretStore.read(properties.clientSecretRef()))
        .code(code)
        .redirectUri(properties.redirectUri())
    );

    if (!response.isOk()) {
        throw new SlackOAuthException(response.getError());
    }

    return SlackInstallationData.from(response);
}
```

Tên builder/getter phụ thuộc phiên bản Slack Java SDK. Không log request/response OAuth đầy đủ vì chúng có thể chứa credential. Dùng TLS cho callback, kiểm tra redirect URI cố định và không cho client truyền redirect URI tùy ý.

## 11. Token rotation và refresh

Nếu Slack app bật token rotation, access token có thời hạn và response OAuth có thể chứa `expires_in`, `refresh_token` cùng metadata liên quan. Khi đó, installation store cần giữ access token và refresh token trong secret store, kèm thời điểm hết hạn và version. Worker phải lấy token còn hiệu lực; không giữ một token cũ trong cache vô thời hạn.

Luồng refresh tổng quát:

1. Trước khi access token hết hạn, một worker claim quyền refresh cho installation.
2. Gọi OAuth v2 token endpoint với `grant_type=refresh_token`, refresh token hiện tại, client ID và client secret.
3. Kiểm tra response thành công.
4. Lưu access token mới và refresh token mới một cách nguyên tử.
5. Tăng secret version và invalidate client cache cũ.
6. Chỉ sau khi lưu thành công mới cho request mới dùng token mới.

Refresh token có thể được rotate khi refresh; không tiếp tục dùng refresh token cũ sau khi đã nhận token mới nếu Slack trả một refresh token thay thế. Dùng distributed lock/lease theo installation để nhiều replica không refresh đồng thời. Nếu refresh thất bại do credential bị revoke hoặc app secret sai, đánh dấu installation cần reauthorization và ngừng retry gửi bằng token không còn hợp lệ.

Nếu app không bật token rotation, không tự giả định access token có `expires_in` hoặc refresh token. Lưu đúng metadata mà Slack trả về và triển khai theo chế độ OAuth đã cấu hình.

## 12. Reinstall, scope upgrade và uninstall

Installation có thể thay đổi theo thời gian:

- Người quản trị cài lại app.
- App yêu cầu thêm scope và người quản trị chấp thuận.
- Token bị revoke.
- Người quản trị gỡ app khỏi workspace.
- Webhook bị thay đổi hoặc cấu hình destination được cập nhật.
- Workspace đổi tên hoặc channel được đổi tên/di chuyển.

Không coi installation record là bất biến. Mỗi callback OAuth thành công cần xác định đó là installation mới hay cập nhật installation hiện tại, rồi thay credential theo transaction và audit. Khi scope thay đổi, cập nhật danh sách scope thực tế; không chỉ cộng scope mong muốn vào database.

Nếu app nhận sự kiện uninstall/revoke phù hợp, đánh dấu installation `DISABLED` hoặc `REVOKED`, vô hiệu hóa destination liên quan và ngăn worker gửi mới. Không xóa lịch sử delivery hoặc audit. Nếu app được cài lại, tạo credential version mới và kích hoạt lại sau khi xác minh destination.

Không giữ webhook URL cũ hoạt động trong cấu hình sau khi installation đã bị gỡ. Xóa hoặc revoke secret theo chính sách, đồng thời giữ secret reference đã vô hiệu hóa để audit nếu cần.

## 13. Routing trong Slack Enterprise Grid

Enterprise Grid có thể có một enterprise chứa nhiều workspace/team. Không nên dùng riêng `enterprise_id` làm destination key cho mọi message. Một channel thuộc một team cụ thể; sự kiện và recipient mapping cần giữ đúng context.

Lưu tối thiểu:

- `enterprise_id` nếu response cung cấp.
- `team_id` khi installation hoặc event có workspace context.
- `channel_id` đích.
- `installation_id` và loại installation.
- `recipient_key` nội bộ.

Nếu app được cài ở cấp enterprise, kiểm tra yêu cầu `team_id` hoặc tham số định tuyến tương ứng của method đang gọi. Không suy đoán rằng token enterprise có thể gửi tới mọi channel mà không cần context hoặc quyền bổ sung. Với mỗi delivery, xác minh channel thuộc workspace/team được phép và installation có quyền truy cập.

Nếu event đến từ một team trong Enterprise Grid, dùng `team_id` trong event/verified context để resolve destination. Nếu thiếu team context, không đoán channel dựa trên tên hoặc chọn workspace đầu tiên; đưa delivery vào trạng thái cần xác minh.

## 14. Xử lý nhiều installation trong cùng một ứng dụng

Một registry service có thể chịu trách nhiệm tra installation, scope, secret và destination. Slack adapter nhận `installationId` hoặc một credential provider đã resolve; business service không tự đọc secret trực tiếp.

Kiến trúc gợi ý:

```text
Business Event
    |
    v
Tenant / Workspace Resolver
    |
    v
Slack Installation Registry
    |-- installation metadata
    |-- scope grants
    |-- credential secret references
    `-- recipient -> destination mappings
    |
    v
Slack Transport Router
    |-- Web API adapter (bot token)
    `-- Incoming Webhook adapter (webhook URL)
    |
    v
Delivery Store / Retry Queue
```

Các service nên có trách nhiệm rõ:

- `SlackInstallationService`: tạo/cập nhật/trạng thái installation.
- `SlackCredentialProvider`: lấy và refresh credential đúng installation.
- `SlackDestinationResolver`: resolve recipient key thành channel/webhook.
- `SlackTransportRouter`: chọn Web API hoặc webhook theo policy.
- `SlackDeliveryService`: gửi, lưu kết quả, retry và phân loại lỗi.

Không để controller nhận một token rồi truyền token qua nhiều tầng. Truyền installation ID hoặc destination context đã xác thực; credential provider lấy secret ở sát tầng transport.

## 15. Ví dụ sender chọn đúng installation

Một event nghiệp vụ mang `tenantId` và recipient key. Sender resolve installation rồi lấy bot token tương ứng:

```java
public SlackSendResult send(
    String tenantId,
    String recipientKey,
    String text
) {
    SlackInstallation installation = installationService
        .requireActiveForTenant(tenantId);

    SlackDestination destination = destinationResolver
        .requireEnabled(installation.id(), recipientKey);

    if (!"WEB_API".equals(destination.transport())) {
        throw new IllegalStateException("Destination is not configured for Web API");
    }

    String token = credentialProvider.botToken(installation.id());
    MethodsClient methods = methodsClientFactory.forInstallation(
        installation.id(), token
    );

    var response = methods.chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(text)
    );

    if (!response.isOk()) {
        return SlackSendResult.failed(response.getError());
    }

    return SlackSendResult.sent(
        installation.id(),
        response.getChannel(),
        response.getTs()
    );
}
```

Đây là ví dụ minh họa; factory cần quản lý client/transport lifecycle và cache theo installation/secret version. Trước khi gửi, kiểm tra channel ID thuộc đúng workspace/team context. Kết quả cần lưu installation ID, recipient key, channel và `ts` để truy vết. Không trả token trong `SlackSendResult`.

## 16. Ví dụ sender chọn Incoming Webhook

Nếu destination được cấu hình là webhook, lấy secret URL theo installation và recipient key. Không gửi bot token vào webhook request.

```java
public void sendWebhook(
    SlackInstallation installation,
    SlackDestination destination,
    Map<String, Object> payload
) {
    if (!"INCOMING_WEBHOOK".equals(destination.transport())) {
        throw new IllegalArgumentException("Wrong transport for destination");
    }

    String webhookUrl = secretStore.read(destination.secretRef());
    webhookClient.postJson(webhookUrl, payload);
}
```

`webhookClient` cần giới hạn HTTPS/host theo Slack, timeout, redirect policy và xử lý HTTP status. Không log URL hoặc đưa URL vào exception. Vì webhook response không cung cấp đầy đủ metadata như Web API, nếu cần lưu `ts` để update/reply về sau thì nên dùng Web API cho luồng đó.

Nếu webhook URL không còn hợp lệ, không fallback sang webhook của installation khác. Đánh dấu destination cần quản trị cập nhật và giữ delivery ở trạng thái retry/blocked phù hợp.

## 17. Bảo vệ credential và cô lập tenant

Bot token, user token, refresh token và Incoming Webhook URL đều là secret. Cần bảo vệ cả lúc lưu, lúc đọc và khi xoay vòng.

- Lưu trong secret manager/KMS hoặc kho mã hóa có kiểm soát truy cập.
- Phân quyền service account chỉ đọc credential của installation cần thiết.
- Không log token, webhook URL, refresh token hoặc Authorization header.
- Không đưa credential vào queue, event payload, exception hoặc metric label.
- Dùng TLS cho OAuth callback và Slack API.
- Giới hạn outbound host khi gọi webhook/response URL để giảm SSRF.
- Xóa hoặc revoke credential khi installation bị gỡ.
- Audit thao tác cài đặt, cấp scope, refresh, thay destination và revoke.
- Tách tenant context trong cache key, database query và delivery record.

Không dùng channel name làm ranh giới bảo mật. Hai workspace có thể cùng channel name như `#alerts`; chỉ channel ID kết hợp workspace/installation mới đủ ngữ cảnh định tuyến. Không để cache lookup bỏ qua tenant ID hoặc installation ID.

## 18. Lỗi định tuyến và lỗi credential

| Lỗi | Nguyên nhân có thể | Hành động |
|---|---|---|
| Không có installation active | Tenant chưa cài app hoặc đã uninstall | Đánh dấu `INSTALLATION_MISSING`; yêu cầu cài đặt |
| `invalid_auth` / `token_revoked` | Token sai, bị revoke hoặc hết hiệu lực | Dừng retry gửi; refresh/reauthorize theo chế độ OAuth |
| `missing_scope` | Installation chưa cấp scope cần thiết | Yêu cầu scope upgrade/reinstall |
| `channel_not_found` | Channel ID sai, channel thuộc workspace khác hoặc bot không có quyền truy cập | Kiểm tra mapping và installation context |
| `not_in_channel` | Bot chưa được mời vào channel | Mời bot hoặc chọn destination hợp lệ |
| Webhook 404/410 hoặc response lỗi | Webhook bị revoke/xóa hoặc URL sai | Vô hiệu hóa secret reference và yêu cầu cấu hình lại |
| Destination disabled | Quản trị viên tắt recipient | Không gửi; giữ trạng thái theo policy |
| Tenant/workspace mismatch | Event và installation không cùng context | Từ chối định tuyến, ghi security event |
| Secret store unavailable | Không lấy được credential | Defer delivery; không dùng credential cache sai tenant |

Không retry vô hạn lỗi xác thực, scope hoặc mapping. Không fallback sang token mặc định. Với lỗi 429, tôn trọng `Retry-After`; với 5xx hoặc lỗi mạng tạm thời, retry có giới hạn. Nếu request timeout sau khi có thể Slack đã tạo message, lưu trạng thái `UNKNOWN` để đối soát trước khi gửi lại.

## 19. Reinstall và cập nhật destination an toàn

Khi quản trị viên thay đổi channel nhận cảnh báo, ứng dụng cần cập nhật destination mapping có kiểm soát. Không sửa `channel_id` dựa trên channel name mà không xác minh quyền.

Quy trình cập nhật:

1. Xác thực người thực hiện thuộc tenant và có quyền quản lý tích hợp.
2. Liệt kê hoặc xác minh channel trong đúng workspace bằng token có scope phù hợp.
3. Kiểm tra bot có thể truy cập channel; mời bot nếu cần theo quy trình.
4. Lưu channel ID mới cùng installation/recipient key.
5. Kiểm tra hoặc gửi một test notification có nội dung an toàn nếu quy trình cho phép.
6. Kích hoạt mapping mới và audit mapping cũ/mới.
7. Xử lý delivery đang chờ theo policy: giữ destination snapshot cũ hoặc resolve lại sau khi được xác nhận.

Khi cài lại app, credential mới có thể thay thế credential cũ. Cập nhật secret version trước khi xóa secret cũ; invalidate client cache và ngừng gửi bằng installation đã revoke. Giữ lịch sử để có thể giải thích vì sao một delivery được gửi tới destination nào tại thời điểm đó.

## 20. Kiểm thử nhiều workspace và installation

Test đơn workspace không đủ để phát hiện lỗi rò rỉ tenant. Cần kiểm thử với ít nhất hai installation có token và channel khác nhau.

**OAuth test:**

- State hợp lệ được chấp nhận một lần; state giả hoặc hết hạn bị từ chối.
- Callback OAuth lưu đúng `team_id`, `enterprise_id`, scope và bot user ID.
- Response không có `incoming_webhook` không tạo webhook secret rỗng.
- Reinstall cập nhật credential version và trạng thái đúng installation.
- Token rotation lưu access/refresh token mới nguyên tử nếu chế độ rotation được bật.

**Routing test:**

- Tenant A chỉ resolve installation A và destination A.
- Tenant B chỉ resolve installation B và destination B.
- Cùng tên channel ở hai workspace vẫn map tới hai channel ID khác nhau.
- Event thiếu workspace context bị từ chối hoặc đưa vào trạng thái cần xác minh.
- Installation disabled/revoked không được chọn cho delivery mới.

**Credential test:**

- Web API dùng bot token đúng installation.
- Webhook adapter lấy URL từ secret reference đúng installation.
- Token hoặc URL không xuất hiện trong log/exception/result.
- Secret store lỗi làm delivery defer, không fallback sang secret khác.
- Cache invalidation khi secret version thay đổi hoạt động đúng.

**Permission và lifecycle test:**

- Thiếu scope được phân loại là lỗi cấu hình, không retry liên tục.
- Bot chưa ở channel được xử lý theo membership policy.
- Uninstall/revoke vô hiệu hóa destination.
- Reinstall không làm mất lịch sử delivery.
- Enterprise Grid giữ đúng enterprise/team/channel context.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Event tenant A | Chỉ dùng credential và destination A |
| Event tenant B | Chỉ dùng credential và destination B |
| Hai workspace cùng tên `#alerts` | Không nhầm channel ID |
| Workspace chưa cài app | Không dùng token mặc định; báo installation missing |
| Bot token bị revoke | Dừng gửi, yêu cầu reauthorize |
| Webhook URL bị revoke | Destination bị vô hiệu hóa, không dùng URL khác |
| Scope chưa đủ | Báo lỗi quyền và yêu cầu nâng scope |
| Installation được cài lại | Credential mới được dùng sau khi lưu an toàn |
| Redis/client cache còn token cũ | Invalidate theo secret version |
| Event có enterprise nhưng thiếu team context | Không đoán destination |

## 21. Monitoring và audit installation

Theo dõi trạng thái installation để nhóm vận hành biết workspace nào đã kết nối và có thể nhận cảnh báo.

Metric và trạng thái nên có:

- Số installation active, disabled, revoked và cần reauthorization.
- Số destination enabled theo transport.
- Số delivery lỗi theo workspace tier, transport và error class.
- Số lỗi `invalid_auth`, `missing_scope`, `not_in_channel` và webhook failure.
- Thời điểm refresh token gần nhất và trạng thái hết hạn nếu rotation bật.
- Số lần OAuth install/reinstall, scope upgrade và uninstall.
- Thời gian resolve installation/destination và lỗi secret store.

Không đưa `team_id`, channel ID, installation ID hoặc secret reference có cardinality cao vào metric label nếu không cần. Log có cấu trúc có thể dùng installation ID nội bộ và event ID để truy vết; vẫn không ghi credential hoặc URL bí mật.

Audit nên ghi actor, tenant, workspace/enterprise, hành động, scope trước/sau, destination trước/sau, thời điểm và kết quả. Không ghi token trong audit record. Khi có nghi ngờ gửi chéo tenant, audit cần cho biết installation nào và recipient mapping nào đã được resolve cho delivery đó.

## 22. Ví dụ tổng hợp: gửi cảnh báo cho nhiều khách hàng

Giả sử nền tảng giám sát có ba khách hàng A, B và C. Mỗi khách hàng cài cùng Slack app vào workspace riêng. Trong OAuth callback, backend xác minh state, đổi code và nhận bot token cùng team ID cho A và B; khách hàng C chọn Incoming Webhook nên response có webhook URL và channel ID. Mỗi lần cài được lưu thành installation riêng với scope và secret reference tương ứng.

Một event `ServiceDegraded` của khách hàng B đến từ hệ thống nội bộ với tenant ID B và recipient key `support-on-call`. Router tìm installation B đang active, kiểm tra scope `chat:write`, resolve channel ID `C_B_SUPPORT` và lấy bot token B. Sender tạo `MethodsClient` gắn với credential B, gọi `chat.postMessage` và lưu channel/ts trong delivery record.

Một event của khách hàng C dùng recipient key tương tự nhưng installation C được cấu hình transport `INCOMING_WEBHOOK`. Router lấy webhook secret reference C và POST payload tới URL của C. Không có bước nào dùng bot token B hoặc webhook URL của A. Nếu secret store không truy cập được, delivery được defer thay vì thử credential của tenant khác.

Sau đó quản trị viên B gỡ app. Hệ thống nhận biết uninstall/revoke, đánh dấu installation B inactive, vô hiệu hóa destination và ngừng gửi delivery mới. Một tuần sau B cài lại app với scope được cập nhật; callback OAuth tạo credential version mới, cập nhật secret và kích hoạt installation sau khi xác minh channel. Lịch sử delivery cũ vẫn giữ installation ID cũ để audit.

Với mô hình này, OAuth xác định installation, secret store giữ credential, destination registry ánh xạ recipient key tới channel hoặc webhook, và transport router gửi bằng đúng credential. Việc phân tách này cho phép một ứng dụng Java/Spring phục vụ nhiều workspace mà không trộn token, không nhầm channel trùng tên và có thể xử lý an toàn việc cài đặt lại, thu hồi quyền hoặc thay đổi destination.
