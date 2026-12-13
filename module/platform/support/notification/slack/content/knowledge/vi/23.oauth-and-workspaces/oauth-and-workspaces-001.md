# Phân biệt app một workspace với ứng dụng được cài ở nhiều workspace

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo tới Slack bằng Incoming Webhooks, Slack Web API và Slack Java SDK. Một Slack app có thể chỉ được cài trong một workspace do cùng nhóm vận hành quản lý, hoặc được cài ở nhiều workspace để phục vụ nhiều khách hàng/đơn vị. Hai mô hình này khác nhau chủ yếu ở vòng đời cài đặt OAuth, cách lưu credential và cách chọn token khi gửi.

Với một workspace, ứng dụng thường có một bot token được cấu hình qua secret manager và một tập channel ID đã biết. Với nhiều workspace, không thể dùng một token chung cho mọi nơi: mỗi installation tạo ra credential và ngữ cảnh workspace riêng. Backend phải lưu từng installation, xác định workspace của route hoặc event, rồi lấy đúng token và đích gửi tương ứng.

## Workspace, Enterprise và Slack app là các khái niệm khác nhau

Slack app là ứng dụng được tạo trong Slack API. Workspace là không gian làm việc nơi app được cài đặt. Một tổ chức có thể quản lý nhiều workspace; với Slack Enterprise Grid, các workspace có thể thuộc cùng một Enterprise organization.

| Khái niệm | Định danh thường gặp | Vai trò trong ứng dụng |
| --- | --- | --- |
| Slack app | App ID, Client ID | Xác định cấu hình app, OAuth scopes, redirect URL và signing secret |
| Workspace/team | `team_id` dạng `T...` | Xác định workspace mà một installation hoặc route thuộc về |
| Enterprise organization | `enterprise_id` dạng `E...` | Xác định tổ chức chứa nhiều workspace hoặc ngữ cảnh cài đặt cấp tổ chức |
| Conversation/channel | `channel_id` dạng `C...` | Xác định nơi đăng message trong Slack |
| Bot user | `bot_user_id` dạng `U...` | Xác định bot user được tạo cho installation |
| Installation | Bản ghi cài đặt app và token được cấp | Gắn app với workspace hoặc Enterprise context cụ thể |

Không dùng tên workspace hoặc tên channel làm khóa chính. Tên có thể thay đổi, trùng nhau hoặc không đủ để xác định tenant. Lưu ID Slack cùng tenant context và route key nội bộ.

Một app được cài ở nhiều workspace vẫn là cùng một Slack app với cùng Client ID. Tuy nhiên, mỗi workspace installation có thể có bot token, bot user, scope được cấp và webhook URL riêng. Không suy ra token của workspace A có thể gửi vào workspace B chỉ vì cả hai cùng cài một app.

## Mô hình một workspace

Mô hình một workspace phù hợp với bot nội bộ chỉ phục vụ một tổ chức hoặc một workspace do cùng nhóm vận hành kiểm soát. Quy trình triển khai thường đơn giản:

1. Tạo Slack app và cấu hình bot scopes cần thiết.
2. Cài app vào workspace mục tiêu.
3. Lấy bot token của installation và lưu trong secret manager.
4. Cấu hình team ID, channel ID và route key theo môi trường.
5. Ứng dụng khởi tạo `MethodsClient` từ token đã cấu hình và gửi tới channel ID được cho phép.

Ví dụ cấu hình Spring cho một workspace:

```yaml
notification:
  slack:
    team-id: ${SLACK_TEAM_ID}
    bot-token: ${SLACK_BOT_TOKEN}
    destinations:
      production-critical:
        channel-id: ${SLACK_PRODUCTION_CHANNEL_ID}
      staging-alerts:
        channel-id: ${SLACK_STAGING_CHANNEL_ID}
```

Token được inject từ môi trường hoặc secret store; file YAML chỉ chứa placeholder. Khi có nhiều môi trường dev/staging/prod, mỗi môi trường vẫn có thể dùng installation riêng hoặc credential riêng theo chính sách vận hành. Đây vẫn là mô hình một workspace trên mỗi deployment nếu mỗi instance chỉ phục vụ một workspace.

Ví dụ khởi tạo client:

```java
MethodsClient methods = Slack.getInstance().methods(properties.botToken());

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(route.channelId())
    .text(message));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Đây là cách đơn giản khi token và route đã được xác định trước cho một workspace. Cần kiểm tra `response.isOk()` và lưu `response.getTs()` nếu cần tiếp tục thread. Bot vẫn phải có scope phù hợp và quyền truy cập channel đích.

## Khi nào cần mô hình nhiều workspace?

Mô hình nhiều workspace cần thiết khi một dịch vụ phục vụ nhiều tenant, mỗi tenant cài cùng Slack app vào workspace của họ. Ví dụ, nền tảng hỗ trợ nhiều khách hàng muốn gửi cảnh báo vào workspace Slack riêng của từng khách hàng.

Trong trường hợp này, ứng dụng phải:

- Cung cấp OAuth installation flow để quản trị viên từng workspace cài app.
- Lưu token và metadata riêng cho từng installation.
- Liên kết installation với tenant nội bộ đã được xác thực.
- Chọn installation theo route hoặc event context, không dùng token mặc định.
- Lưu channel ID theo workspace và kiểm tra quyền truy cập trước khi gửi.
- Xử lý uninstall, token revoke, thay đổi scope và token rotation.

Sơ đồ tổng quan:

```text
             Slack app (một Client ID)
                       |
                 OAuth install flow
                       |
          +------------+------------+
          |            |            |
          v            v            v
      Workspace A  Workspace B  Workspace C
      install A    install B    install C
          |            |            |
      token A      token B      token C
          |            |            |
          +------------+------------+
                       |
               Installation store
                       |
          Route/tenant -> installation
                       |
               Slack sender service
                       |
          MethodsClient đúng token
                       |
          Channel ID đúng workspace
```

Mỗi lần gửi phải kết hợp đúng cặp installation và conversation. Chọn token B rồi gửi tới channel ID của workspace A là lỗi định tuyến/ủy quyền, ngay cả khi cả hai workspace đã cài cùng app.

## OAuth installation cho nhiều workspace

Với app cần được cài bởi nhiều workspace, hãy triển khai OAuth v2. Slack app cần cấu hình redirect URL chính xác, bot scopes tối thiểu và phân phối app phù hợp với đối tượng cài đặt. Nếu app được dùng ngoài workspace phát triển ban đầu, cần bật và hoàn tất các bước phân phối/ủy quyền theo chính sách Slack và quản trị viên của tổ chức.

Luồng cài đặt thường gồm:

1. Quản trị viên hoặc người có quyền cài app chọn **Add to Slack** hoặc liên kết cài đặt do ứng dụng cung cấp.
2. Backend tạo `state` ngẫu nhiên, dùng một lần, gắn với phiên đăng nhập/tenant và thời hạn ngắn.
3. Trình duyệt được chuyển tới Slack OAuth authorize URL với `client_id`, `scope`, `redirect_uri` và `state`.
4. Slack hiển thị màn hình xác nhận quyền và workspace cài đặt.
5. Slack chuyển về redirect URL với authorization `code` và `state`.
6. Backend so sánh state, xác minh còn hạn/chưa dùng, rồi đổi code lấy token qua `oauth.v2.access`.
7. Backend đọc team/enterprise context, bot identity, scopes và thông tin webhook nếu được cấp.
8. Backend mã hóa credential và lưu installation trước khi đánh dấu hoàn tất.

`state` giúp chống CSRF và liên kết callback với phiên bắt đầu cài đặt. Không bỏ qua kiểm tra state chỉ vì callback đến từ hostname Slack. Không đặt client secret, bot token hoặc refresh token trong URL hay trình duyệt.

## Chọn OAuth scopes tối thiểu

Scopes được khai báo trong Slack app và được người cài đặt chấp thuận. Chỉ yêu cầu những quyền cần cho chức năng thật:

| Nhu cầu | Scope thường cần xem xét | Lưu ý |
| --- | --- | --- |
| Gửi message bằng bot | `chat:write` | Bot cần quyền truy cập conversation đích |
| Gửi tới public channel mà bot chưa tham gia | `chat:write.public` | Chỉ dùng khi thực sự cần; không thay thế quyền cho private channel |
| Cấp Incoming Webhook | `incoming-webhook` | OAuth response có thể trả thông tin webhook gắn với channel được chọn |
| Upload file | `files:write` | Cần thêm quyền đọc nếu nghiệp vụ phải tra cứu file |
| Đọc metadata conversation | Scope đọc conversation phù hợp, ví dụ `channels:read` hoặc scope tương ứng cho loại channel | Quyền đọc phụ thuộc loại conversation và token |
| Nhận sự kiện | Event subscriptions và bot/user scopes phù hợp | Cần cấu hình request URL, xác minh chữ ký và đăng ký event cần thiết |

Scope bot và user scope là hai nhóm khác nhau. Không yêu cầu user token scopes nếu chức năng có thể chạy bằng bot token. Sau khi thêm scope mới, installation hiện tại có thể cần re-authorize/reinstall để người quản trị cấp quyền mới. Việc chỉ thay đổi cấu hình app không tự động cập nhật quyền của token đã cấp trước đó.

## Đổi authorization code lấy installation

Sau callback, backend gọi Slack OAuth v2 access endpoint bằng `client_id`, `client_secret`, `code` và `redirect_uri` đã đăng ký. Response có thể chứa các trường như:

- `access_token` và `token_type` cho bot installation.
- `scope` phản ánh quyền đã cấp.
- `bot_user_id` và thông tin app.
- `team` với team ID/name khi installation gắn với workspace.
- `enterprise` với enterprise ID/name khi có Enterprise context.
- `is_enterprise_install` để nhận diện kiểu cài đặt cấp tổ chức.
- `incoming_webhook` nếu app yêu cầu và được cấp Incoming Webhook.
- Các trường refresh token/expiry nếu token rotation được bật.

Không giả định mọi response đều có `team.id` khác null. Với Enterprise Grid, một installation có thể có enterprise context; cần lưu `enterprise_id`, `team_id` nếu có và `is_enterprise_install` theo response thực tế. Không suy ra workspace từ tên tổ chức hoặc tự gán team ID mặc định.

Chỉ đánh dấu installation `ACTIVE` sau khi đã kiểm tra response thành công, xác định được installation context và lưu credential an toàn. Nếu database ghi thất bại sau khi OAuth cấp token, không bỏ token vào log để cứu tiến trình; hãy dùng quy trình retry/cài đặt lại có kiểm soát.

## Lưu installation riêng cho từng workspace

Không lưu một `SLACK_BOT_TOKEN` toàn cục khi một backend phục vụ nhiều workspace. Thay vào đó, tạo installation store với khóa phù hợp. Ví dụ schema rút gọn:

```sql
CREATE TABLE slack_installation (
    id UUID PRIMARY KEY,
    app_id VARCHAR(80) NOT NULL,
    tenant_id VARCHAR(120) NOT NULL,
    enterprise_id VARCHAR(80),
    team_id VARCHAR(80),
    is_enterprise_install BOOLEAN NOT NULL DEFAULT FALSE,
    bot_user_id VARCHAR(80),
    bot_access_token_ciphertext TEXT NOT NULL,
    refresh_token_ciphertext TEXT,
    token_expires_at TIMESTAMPTZ,
    granted_scopes TEXT NOT NULL,
    webhook_url_ciphertext TEXT,
    webhook_channel_id VARCHAR(80),
    status VARCHAR(30) NOT NULL,
    installed_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

Trong triển khai thực tế, đặt unique constraint phù hợp cho loại installation. Ví dụ workspace-scoped installation có thể được định danh bởi `app_id + team_id`; org-wide installation cần khóa theo `app_id + enterprise_id + is_enterprise_install`. Nếu database cho phép nullable fields trong unique index, hãy thiết kế partial index hoặc khóa chuẩn hóa để tránh nhiều bản ghi có cùng ý nghĩa nhưng không bị constraint bắt.

Credential phải được mã hóa khi lưu, với encryption key nằm ngoài database. Phân quyền truy cập installation store theo service role và tenant. Không trả token về API quản trị hoặc giao diện frontend; chỉ expose metadata không nhạy cảm như workspace name, team ID, scopes và trạng thái cài đặt khi cần.

## Chọn đúng installation và token khi gửi

Route nên xác định tenant, installation context và channel ID. Sender không nhận token từ caller; sender dùng route để truy vấn installation store, giải mã credential ở tầng bảo vệ, rồi tạo hoặc lấy `MethodsClient` tương ứng.

Ví dụ model và store interface:

```java
public record SlackInstallationKey(
    String appId,
    String enterpriseId,
    String teamId,
    boolean enterpriseInstall
) {}

public record SlackInstallation(
    SlackInstallationKey key,
    String botAccessToken,
    String botUserId,
    Set<String> grantedScopes
) {}

public interface SlackInstallationStore {
    Optional<SlackInstallation> findActive(SlackInstallationKey key);
}
```

Ví dụ sender chọn client theo route đã được xác thực:

```java
public String send(SlackRoute route, String text) throws IOException, SlackApiException {
    SlackInstallation installation = installationStore
        .findActive(route.installationKey())
        .orElseThrow(() -> new SlackInstallationMissingException(route.teamId()));

    MethodsClient methods = Slack.getInstance().methods(installation.botAccessToken());

    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(route.channelId())
        .text(text));

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    return response.getTs();
}
```

Các record/store trong ví dụ là mô hình nội bộ. `SlackRoute` phải được lấy từ route store đã kiểm tra quyền tenant; không cho request bên ngoài tự khai báo `teamId`, `channelId` hoặc installation key rồi dùng trực tiếp. Kiểm tra `grantedScopes` khi cần chẩn đoán và vẫn xử lý lỗi Slack thực tế vì scope được cấp không bảo đảm bot đã được mời vào mọi channel.

Để giảm chi phí tạo client, có thể cache `MethodsClient` theo installation ID hoặc credential version. Khi token được refresh, revoke hoặc thay thế, phải làm mới cache tương ứng. Không dùng bot token làm cache key dạng loggable; nếu cần fingerprint, dùng ID nội bộ hoặc hash không thể đảo ngược.

## Định tuyến theo tenant và workspace

Một hệ thống nhiều tenant nên có lớp ánh xạ:

```text
tenant_id
   |
   v
Slack route key (ví dụ: production-critical)
   |
   v
installation_id / enterprise context
   |
   v
team_id + channel_id
   |
   v
MethodsClient của installation tương ứng
```

Ví dụ bảng route:

| Tenant | Route key | Team ID | Channel ID |
| --- | --- | --- | --- |
| `tenant-a` | `production-critical` | `T_A` | `C_A_ALERTS` |
| `tenant-b` | `production-critical` | `T_B` | `C_B_ALERTS` |

Route key có thể giống nhau giữa các tenant, nhưng installation và channel ID phải được phân tách. Không truy vấn route chỉ bằng `route_key` nếu thiếu tenant context. Khi nhận event từ Slack, xác minh chữ ký request trước, sau đó dùng team/enterprise context từ payload đã xác minh để tìm installation và tenant mapping.

Với Enterprise Grid, cần phân biệt workspace-scoped installation và org-wide installation. Một org-wide installation không có nghĩa mọi channel đều tự động là đích hợp lệ; vẫn phải xác định conversation ID, kiểm tra quyền và chính sách tổ chức. Không ép `team_id` giả cho một installation có `is_enterprise_install=true` nếu Slack không trả team cụ thể.

## Incoming Webhook trong mô hình nhiều workspace

Nếu OAuth response có `incoming_webhook`, thông tin này thường gồm webhook URL, channel ID/name và configuration URL. Webhook URL được cấp cho installation và channel được chọn trong quá trình cài đặt. Lưu URL mã hóa cùng installation/route; không dùng một URL webhook chung cho tất cả workspace.

```text
Installation A -> webhook URL A -> channel A
Installation B -> webhook URL B -> channel B
Installation C -> webhook URL C -> channel C
```

Incoming Webhook phù hợp với đích cố định theo installation. Nếu một tenant cần nhiều channel, có thể cần cấu hình nhiều webhook/route theo quy trình Slack app hỗ trợ hoặc chuyển sang Web API để chọn channel ID động. Không giả định payload field `channel` có thể đổi đích của webhook.

Webhook URL là secret có quyền gửi tin vào channel liên kết. Không đưa URL vào log, frontend, metric, exception hoặc database plaintext. Khi app bị gỡ cài đặt hay webhook bị thu hồi, vô hiệu hóa route tương ứng và yêu cầu cài đặt/cấp lại theo quy trình.

## Installation lifecycle: cài đặt, cập nhật scope, gỡ cài đặt

Installation không phải dữ liệu bất biến. Quản trị viên có thể gỡ app, thay đổi quyền hoặc cài lại app. Hệ thống cần xử lý các sự kiện vòng đời:

| Sự kiện | Việc ứng dụng cần làm |
| --- | --- |
| Cài đặt lần đầu | Tạo installation record, lưu token mã hóa, scopes và workspace context |
| Cài đặt lại/cấp thêm scope | Cập nhật installation hiện tại hoặc tạo revision mới, làm mới cache client và route |
| App bị gỡ khỏi workspace | Đánh dấu installation inactive/uninstalled, vô hiệu hóa route và ngừng gửi |
| Token bị revoke/không còn hợp lệ | Đánh dấu credential invalid, không retry liên tục; yêu cầu OAuth lại |
| Channel đổi tên | Cập nhật metadata tên; giữ channel ID nếu conversation không đổi |
| Bot bị xóa khỏi channel | Giữ installation nhưng đánh dấu route cần kiểm tra membership |
| Tenant ngừng liên kết | Vô hiệu hóa mapping và áp dụng chính sách lưu/xóa credential |

Có thể nhận sự kiện `app_uninstalled` nếu app đăng ký subscription phù hợp, đồng thời xử lý lỗi xác thực như `token_revoked` hoặc `invalid_auth` từ Web API. Event không phải nguồn duy nhất: nên có quy trình đối soát và thao tác quản trị để xử lý sự kiện bị bỏ lỡ.

Khi app được cài lại, không tiếp tục dùng token cũ theo giả định nó còn hợp lệ. Lưu token mới, scope mới, bot identity và webhook URL mới nếu có; cập nhật installation status và cache atomically theo version.

## Token rotation và quản lý vòng đời credential

Nếu Slack app bật token rotation, access token có thời hạn và cần refresh theo `expires_in` cùng refresh token được Slack cấp. Lưu thời điểm hết hạn, refresh token mã hóa và cập nhật token mới theo cách atomic để nhiều worker không refresh cùng một credential gây ghi đè hoặc dùng refresh token đã bị thay thế.

Quy trình refresh tổng quát:

1. Trước khi access token hết hạn, một worker claim quyền refresh cho installation.
2. Gọi OAuth token endpoint theo flow refresh được Slack hỗ trợ.
3. Kiểm tra response và lưu access token, refresh token mới cùng expiry.
4. Tăng credential version và làm mới `MethodsClient` cache.
5. Nếu refresh thất bại do token bị revoke, đánh dấu installation cần OAuth lại; không retry vô hạn.

Không giả định mọi installation đều bật rotation hoặc mọi token có cùng expiry. Dựa trên response thực tế và cấu hình Slack app. Không log token cũ/mới và không gửi refresh token tới client. Nếu hệ thống dùng token không rotation, vẫn cần xử lý revoke, reinstall và secret rotation theo chính sách.

## Bảo mật OAuth và phân tách tenant

Với nhiều workspace, OAuth callback là ranh giới bảo mật quan trọng. Cần:

- Dùng HTTPS cho authorize callback và redirect URL đã đăng ký chính xác.
- Tạo `state` ngẫu nhiên, một lần, có thời hạn và ràng buộc với phiên/tenant bắt đầu cài đặt.
- Không tin `team_id` hoặc `enterprise_id` do trình duyệt gửi lên; lấy từ response OAuth đã xác thực hoặc event đã xác minh chữ ký.
- Giữ `client_secret`, bot token, refresh token, signing secret và webhook URL trong secret manager/encrypted store.
- Kiểm tra người cài đặt có quyền liên kết Slack workspace với tenant nội bộ được chọn.
- Không cho một tenant truy xuất installation, channel hoặc token của tenant khác.
- Xóa hoặc vô hiệu hóa credential khi tenant disconnect theo chính sách retention.

Signing secret của app dùng để xác minh request từ Slack, không thay thế bot token và cũng không xác định installation. Sau khi xác minh chữ ký, dùng context trong payload để chọn installation. Không dùng một signing secret khác nhau cho từng workspace nếu các workspace cài cùng một Slack app; signing secret gắn với app, còn bot token gắn với installation.

## Lỗi thường gặp khi chuyển từ một workspace sang nhiều workspace

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng một bot token global cho mọi tenant | Gửi sai workspace hoặc lỗi quyền | Lưu token theo installation và resolve theo tenant/team |
| Chỉ lưu `team_name` | Không xác định duy nhất workspace khi tên đổi/trùng | Dùng `team_id` và enterprise context |
| Dùng channel name thay channel ID | Route hỏng khi đổi tên hoặc trùng tên | Lưu `channel_id`, giữ name làm metadata |
| Chọn token theo team ID do client gửi | Có thể truy cập nhầm tenant | Xác minh tenant/route trước, rồi resolve installation nội bộ |
| Bỏ qua `is_enterprise_install` | Không phân biệt workspace install và org install | Lưu enterprise/team context đúng response OAuth |
| Lưu webhook URL chung | Nhiều tenant có thể nhận nhầm hoặc lộ secret | Lưu webhook riêng theo installation/route |
| Thêm scope nhưng không reinstall | Token cũ vẫn thiếu quyền | Yêu cầu re-authorize/reinstall để cấp scope mới |
| Không xử lý uninstall/revoke | Sender tiếp tục dùng credential chết | Vô hiệu hóa installation và yêu cầu OAuth lại |
| Refresh token không atomic | Nhiều worker có thể ghi đè token mới | Dùng lease/version và cập nhật cặp token trong một transaction |
| Cache client không được làm mới | Sender tiếp tục dùng credential cũ | Cache theo installation ID và credential version |

## Kiểm thử mô hình một và nhiều workspace

Kiểm thử cần chứng minh route luôn chọn đúng installation và không rò rỉ dữ liệu giữa tenant:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Một workspace với bot token cấu hình | Sender dùng đúng client và channel ID đã cấu hình |
| Cài app vào workspace A | Tạo installation record riêng cho A |
| Cài cùng app vào workspace B | Tạo installation record riêng cho B với token/context B |
| Tenant A gửi cảnh báo | Chọn token A và channel ID A |
| Tenant B gửi cảnh báo | Chọn token B và channel ID B |
| Route A tham chiếu channel B | Validation/route resolver từ chối |
| Callback OAuth có state sai hoặc hết hạn | Từ chối callback, không lưu token |
| OAuth response là enterprise install | Lưu enterprise context và cờ `is_enterprise_install` đúng |
| App bị gỡ khỏi workspace A | Installation A inactive; B vẫn hoạt động |
| Token A bị revoke | Chặn gửi A và yêu cầu OAuth lại; B không bị ảnh hưởng |
| Scope được cấp thêm sau reinstall | Cập nhật granted scopes và client version |
| Token rotation bật | Refresh có khóa; token mới được lưu atomically |
| Webhook URL của A bị thu hồi | Chỉ route webhook A bị vô hiệu hóa |
| Event từ workspace A | Xác minh signature rồi map đúng installation/tenant A |

Unit test nên mock installation store và xác minh sender không bao giờ dùng token của tenant khác. Integration test OAuth nên dùng workspace thử nghiệm và kiểm tra install, callback, scope, token lưu trữ và uninstall. Không dùng token production trong test hoặc fixture.

## Nguyên tắc triển khai

- Dùng một bot token cấu hình đơn giản chỉ khi deployment thực sự phục vụ một workspace/installation.
- Dùng OAuth v2 và installation store khi cùng một app phục vụ nhiều workspace hoặc tenant.
- Lưu riêng `team_id`, `enterprise_id`, `is_enterprise_install`, bot identity và scopes theo response thực tế.
- Mỗi route kết hợp tenant, installation context và channel ID; không dùng tên channel làm khóa.
- Resolve token từ installation store phía server; không nhận token hoặc workspace context tùy ý từ client.
- Mã hóa bot token, refresh token và Incoming Webhook URL; không log hoặc trả về frontend.
- Xử lý reinstall, scope change, app uninstall, token revoke và token rotation.
- Với Incoming Webhooks, lưu URL riêng cho installation/đích nhận; với Web API, chọn channel ID qua route đã xác minh.
- Kiểm thử cách ly tenant, callback OAuth, enterprise install và credential refresh.

Mô hình một workspace đơn giản vì ứng dụng có thể dùng một installation đã cấu hình sẵn. Mô hình nhiều workspace cần OAuth và installation store để mỗi tenant có credential, workspace context và route riêng. Khi Java/Spring chọn đúng installation trước mỗi lần gửi, ứng dụng có thể mở rộng từ bot nội bộ sang dịch vụ đa workspace mà vẫn giữ ranh giới bảo mật và định tuyến rõ ràng.
