# Chính sách quản trị, Slack Connect và giới hạn khi phân phối ứng dụng

Một Slack app chạy tốt trong workspace phát triển chưa chắc cài được ở workspace của khách hàng hoặc hoạt động đúng trong Enterprise Grid và Slack Connect. Mỗi tổ chức có thể yêu cầu phê duyệt app, giới hạn nguồn cài đặt, cài app ở cấp workspace hoặc cấp Enterprise organization và kiểm soát những channel được phép dùng app. Khi một channel được chia sẻ với đối tác, người bên ngoài có thể nhìn thấy message của bot nhưng không tự động trở thành người dùng được cấp quyền cho installation của ứng dụng.

Bài học này thuộc chương **OAuth và nhiều workspace** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là hiểu chính sách quản trị app, mô hình installation nhiều workspace, Slack Connect và các giới hạn khi phân phối app nội bộ, unlisted hoặc qua Slack Marketplace.

Sau bài học, bạn có thể:

- Phân biệt app chưa phân phối, app unlisted và app được duyệt trên Slack Marketplace.
- Hiểu quy trình app approval ở workspace và cấp Enterprise organization.
- Thiết kế OAuth installation store cho nhiều workspace và org-level installation.
- Nhận diện token, scope và ngữ cảnh tenant phù hợp cho từng installation.
- Xử lý channel và user bên ngoài trong Slack Connect.
- Chọn đúng token qua `authorized_users` và tránh lộ dữ liệu nội bộ cho đối tác.
- Sử dụng Conversations API, shared-channel events và Slack Connect scopes đúng mục đích.
- Đánh giá các yêu cầu SSL, Marketplace review, least privilege và giới hạn phân phối.
- Kiểm thử app trong nhiều workspace, Enterprise Grid và shared channels trước khi tuyên bố tương thích.

Nội dung được đối chiếu với Slack Developer Docs và Slack Help Center vào ngày **13/12/2026**. Chính sách quản trị, yêu cầu Marketplace và hành vi API có thể thay đổi; trước khi phát hành, hãy kiểm tra lại tài liệu chính thức được liên kết ở cuối bài.

## 1. Vì sao chính sách quản trị ảnh hưởng tới kiến trúc app?

Trong workspace thử nghiệm, thành viên có thể cài app và bot token có thể hoạt động ngay. Khi triển khai cho doanh nghiệp, quy trình thường khác:

- Workspace Owner yêu cầu app phải được phê duyệt trước khi thành viên cài.
- Tổ chức chỉ cho phép app đã được Slack Marketplace review hoặc app nội bộ do tổ chức tự xây dựng.
- Enterprise Org Admin muốn cài app một lần ở cấp tổ chức rồi chọn các workspace được dùng.
- Nhóm bảo mật giới hạn người được tương tác với app hoặc giới hạn channel được thêm app.
- Một channel Slack Connect chứa nhân viên nội bộ và đối tác; message của bot được mọi thành viên trong channel nhìn thấy.
- Một đối tác cài app của riêng họ trong workspace khác; app của bạn không tự nhận được token hoặc quyền từ installation đó.

Vì vậy, kiến trúc không thể chỉ có một biến `SLACK_BOT_TOKEN` toàn cục và một danh sách channel cố định. Ứng dụng phân phối cho nhiều khách hàng cần nhận diện installation, lưu token theo installation, hiểu ngữ cảnh Enterprise, kiểm tra người dùng bên ngoài và áp dụng chính sách dữ liệu theo đích nhận.

## 2. Ba loại app theo mô hình phân phối

Slack phân biệt app theo nơi app được cài và trạng thái Marketplace:

| Loại | Phạm vi | Cách cài đặt | Khi phù hợp |
|---|---|---|---|
| Undistributed/internal | Workspace gốc hoặc Enterprise org nơi app được tạo | Cài trực tiếp trong workspace/org được liên kết | Công cụ nội bộ hoặc thử nghiệm trong tổ chức sở hữu app |
| Unlisted distributed | Workspace/org khác với nơi tạo app, chưa được liệt kê trên Marketplace | Bật public distribution và triển khai OAuth 2.0 để mỗi nơi cài đặt được cấp quyền | Pilot hoặc phân phối giới hạn cho khách hàng sớm |
| Marketplace app | Nhiều workspace/org, đã qua Slack Marketplace review và được listing | Người dùng cài qua Marketplace hoặc direct install theo listing | Sản phẩm phân phối thương mại ở quy mô lớn |

Một app có thể là **internal** trong org tạo ra nó và **unlisted** ở các tổ chức khác. Vì vậy, “đã bật distribution” không đồng nghĩa mọi installation của app đều được Slack phân loại như nhau. Một số tính năng và hạn mức phụ thuộc loại installation tại workspace/org đang gọi API.

Undistributed app chỉ hoạt động trong workspace gốc và không thể phân phối cho workspace khác. Khi cần cài ở workspace khác, app phải bật public distribution và triển khai OAuth. Slack khuyến nghị app dành cho phân phối thương mại nên gửi Marketplace review; unlisted distribution phù hợp hơn cho pilot và thử nghiệm với khách hàng sớm. <https://docs.slack.dev/app-management/distribution/>

## 3. Workspace app approval và quyền quản trị

Theo cấu hình mặc định, thành viên có thể cài app vào workspace. Workspace Owner có thể bật app approval để thành viên gửi yêu cầu cài đặt và quản trị viên xem xét trước khi app được dùng.

Các khả năng quản trị thường gặp:

- **Pre-approve:** cho phép một app đã được xem xét để thành viên cài đặt.
- **Restrict:** ngăn cài đặt hoặc yêu cầu cài app cụ thể.
- **Allow app requests:** cho phép thành viên gửi yêu cầu với app chưa được duyệt nhưng chưa bị restrict.
- **Only allow apps from Slack Marketplace:** giới hạn app bên ngoài vào các app đã được Marketplace review.
- **Manage who can use an app:** giới hạn quyền bắt đầu tương tác với app cho mọi người, không ai hoặc nhóm người dùng cụ thể.
- **Manage channel access:** trong các workspace đủ điều kiện khi tính năng được rollout, giới hạn app có thể xuất hiện ở mọi channel, một số channel hoặc mọi channel trừ danh sách loại trừ.

Chính sách “Only allow apps from Slack Marketplace” vẫn không ngăn thành viên tạo và cài app nội bộ do chính tổ chức xây dựng. Vì thế, không được hiểu cài đặt này là lệnh cấm mọi custom app. <https://slack.com/help/articles/1500009181142-Manage-app-settings-and-permissions>

Khi phê duyệt một app, quản trị viên đang phê duyệt cả các OAuth scopes mà app yêu cầu. Nếu developer thêm scope mới, tổ chức có thể yêu cầu xem xét hoặc phê duyệt lại. Đây là lý do app nên xin scope tối thiểu và giải thích rõ từng quyền trong onboarding.

### Quy trình phê duyệt điển hình

```text
Thành viên chọn Add to Slack
          |
          v
Slack kiểm tra app approval policy
          |
          +---- app đã pre-approved ----> Cho phép tiếp tục cài đặt
          |
          +---- chưa được duyệt --------> Gửi installation request
                                           |
                                           v
                                    Workspace Owner xem scopes
                                           |
                              +------------+------------+
                              |                         |
                              v                         v
                           Approve                   Restrict/Deny
                              |                         |
                              v                         v
                         OAuth tiếp tục             Không cài được
```

Khi app bị restrict sau khi đã được cài, việc restrict không nhất thiết tự gỡ các installation hiện có. Quản trị viên cần thực hiện uninstall/remove theo quy trình của Slack nếu muốn thu hồi app đang hoạt động. <https://slack.com/help/articles/222386767-Manage-app-approval-for-your-workspace>

## 4. Quản trị app ở cấp Enterprise organization

Enterprise Grid có thể chứa nhiều workspace trong một tổ chức. Slack cho phép một số app được cài ở cấp organization rồi thêm vào các workspace được chọn. Điều này giúp quản trị viên kiểm soát app tập trung, nhưng không có nghĩa mọi app bot thông thường tự động được cài vào mọi workspace.

Vai trò quản trị cần phân biệt:

| Vai trò | Quyền quản lý app ở cấp org theo Slack Help Center |
|---|---|
| Org Owner | Có thể xem, quản lý, cài, approve hoặc restrict app cấp org |
| Org Admin | Có thể xem, quản lý, cài, approve hoặc restrict app cấp org |
| Integrations Admin | Có thể xem và quản lý app trong khu vực Integrations, nhưng không được cài, approve hoặc restrict app cấp org |
| Workspace Owner | Quản lý app trong workspace của mình theo policy org/workspace |

Quy trình cài app cấp org gồm hai giai đoạn:

1. Org Owner hoặc Org Admin cài app ở cấp Enterprise organization và cấp quyền cho org.
2. Quản trị viên chọn một hoặc nhiều workspace để thêm app; có thể đặt app làm mặc định cho workspace mới nếu chính sách cho phép.

App có thể được đánh dấu `Approved`, `Restricted` hoặc `Set by workspace policy`. Trạng thái này quyết định app có được phép cài ở các workspace trong org hay không. Admin dashboard cũng cho biết app đến từ Marketplace, do nội bộ xây dựng hay do developer phân phối chưa qua Marketplace review. <https://slack.com/help/articles/360000281563-Manage-apps-in-an-Enterprise-organization>

Một ngoại lệ cần hiểu đúng: app dùng Admin API, Discovery API hoặc SCIM API có thể truy cập dữ liệu cần thiết ở cấp org sau khi được cài ở cấp org; chúng không cần được thêm vào từng workspace theo cách của bot app thông thường. Các quyền này có phạm vi rộng và cần được quản trị viên đánh giá kỹ.

## 5. Chuẩn bị app để được cài ở cấp Enterprise organization

Slack yêu cầu app được chuẩn bị cho org-level installation. Theo hướng dẫn Enterprise hiện hành, app cần có ít nhất một bot scope trong OAuth & Permissions, sau đó bật opt-in ở mục Org Level Apps. Manifest tương ứng có cờ:

```yaml
settings:
  org_deploy_enabled: true
```

Sau khi opt-in, app có thể được chuẩn bị cho private distribution trong Enterprise organization. Org Admin nhận yêu cầu cài đặt và quyết định cấp quyền cho tổ chức; sau đó quản trị viên chọn workspace được thêm app. <https://docs.slack.dev/enterprise/developing-for-enterprise-orgs/>

Org-level installation có ngữ cảnh khác installation của một workspace. Trong response `oauth.v2.access`:

- Installation theo workspace có `team.id`.
- Installation cấp organization có `team: null`, `enterprise.id` và `is_enterprise_install: true`.

Không dùng `team.id` làm khóa bắt buộc trong mọi trường hợp. Với org-level installation, `team` có thể null. Backend cần lưu `enterprise_id` và cờ `is_enterprise_install` để phân biệt loại installation.

## 6. OAuth 2.0 cho nhiều workspace và organization

Slack sử dụng OAuth v2 authorization code flow để cài app vào workspace hoặc organization. Trong quá trình authorize, app yêu cầu bot scopes qua tham số `scope` và user scopes qua `user_scope`. Người cài đặt xem và chấp thuận các quyền trước khi Slack trả authorization code.

Luồng tổng quát:

1. Backend tạo URL `/oauth/v2/authorize` với `client_id`, scopes, `redirect_uri` HTTPS và `state` ngẫu nhiên.
2. Người quản trị hoặc người được phép cài app đăng nhập Slack và phê duyệt scopes.
3. Slack redirect về callback URL với authorization `code` và `state`.
4. Backend so sánh `state` với giá trị đã tạo, chống CSRF.
5. Backend đổi code lấy access token bằng `oauth.v2.access`, kèm client credentials.
6. Backend xác định installation từ response thực tế và lưu token theo installation.

Authorization code có thời hạn ngắn, tối đa 10 phút. Redirect URI phải dùng HTTPS và phải khớp URL đã cấu hình. Nếu gửi `redirect_uri` ở bước authorize, phải gửi cùng giá trị ở bước access. Tham số `team` chỉ là gợi ý workspace đích, không phải cam kết Slack sẽ cài vào đúng workspace đó; hãy dùng response `oauth.v2.access` làm nguồn sự thật. <https://docs.slack.dev/authentication/installing-with-oauth/>

Ví dụ URL authorize mang tính minh họa:

```text
https://slack.com/oauth/v2/authorize
  ?client_id=YOUR_CLIENT_ID
  &scope=chat:write,channels:read
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fslack%2Foauth%2Fcallback
  &state=RANDOM_CSRF_VALUE
```

Không đưa `client_secret`, bot token hoặc refresh token vào URL. `state` phải khó đoán, gắn với phiên cài đặt đang chờ và chỉ sử dụng một lần. Callback phải kiểm tra `state` trước khi đổi code.

## 7. Lưu installation theo đúng khóa tenant

Một installation đại diện cho quyền mà một app được cấp trong một workspace hoặc organization. Một khách hàng có thể cài app ở nhiều workspace; cùng một người dùng có thể có identity khác nhau ở các workspace khác nhau. Vì vậy, không lưu một token duy nhất cho tất cả tenant.

Mô hình lưu trữ tham khảo:

```sql
CREATE TABLE slack_installation (
    id                      UUID PRIMARY KEY,
    app_id                  VARCHAR(32) NOT NULL,
    installation_type       VARCHAR(20) NOT NULL,
    workspace_id            VARCHAR(32),
    enterprise_id           VARCHAR(32),
    is_enterprise_install   BOOLEAN NOT NULL DEFAULT false,
    bot_user_id             VARCHAR(32),
    bot_token_ciphertext    TEXT,
    bot_refresh_ciphertext  TEXT,
    bot_expires_at          TIMESTAMPTZ,
    granted_bot_scopes      TEXT[] NOT NULL DEFAULT '{}',
    installed_by_user_id    VARCHAR(32),
    status                  VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    installed_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_installation_type
        CHECK (installation_type IN ('WORKSPACE', 'ENTERPRISE_ORG')),
    CONSTRAINT ck_installation_context
        CHECK (
            (installation_type = 'WORKSPACE'
                AND workspace_id IS NOT NULL
                AND is_enterprise_install = false)
            OR
            (installation_type = 'ENTERPRISE_ORG'
                AND enterprise_id IS NOT NULL
                AND is_enterprise_install = true)
        )
);

CREATE UNIQUE INDEX uq_slack_workspace_install
    ON slack_installation (app_id, workspace_id)
    WHERE installation_type = 'WORKSPACE';

CREATE UNIQUE INDEX uq_slack_enterprise_install
    ON slack_installation (app_id, enterprise_id)
    WHERE installation_type = 'ENTERPRISE_ORG';
```

Đây là schema mẫu; nếu app dùng user token, lưu user authorization ở bảng riêng với `authed_user.id`, scopes và token tương ứng. Không trộn user token với bot token trong cùng một trường không có loại token.

Các nguyên tắc lưu trữ:

- Khóa workspace installation bằng `app_id + workspace_id`.
- Khóa org-level installation bằng `app_id + enterprise_id`.
- Không yêu cầu `workspace_id` luôn có giá trị.
- Lưu scopes thực tế Slack trả về, không chỉ scopes mà code đã yêu cầu.
- Mã hóa access token và refresh token bằng KMS/secret manager hoặc lớp mã hóa có quản lý khóa.
- Không ghi token, refresh token hoặc OAuth code vào log.
- Lưu trạng thái `ACTIVE`, `UNINSTALLED`, `REVOKED` hoặc `REAUTH_REQUIRED` để ngừng dùng token đã mất hiệu lực.
- Khi nhận `app_uninstalled` hoặc lỗi token bị thu hồi, cập nhật installation và dừng dispatch tới workspace đó.

## 8. Không tin tham số team trong URL authorize

Slack cho phép tham số `team` để gợi ý workspace mà người dùng muốn cài app. Tuy nhiên, Slack có thể bỏ qua tham số này nếu phiên đăng nhập hiện tại không có workspace đó hoặc người dùng chuyển sang workspace khác trong màn hình authorize.

Sau khi đổi code, hãy xác định loại installation từ response:

```json
{
  "ok": true,
  "app_id": "A12345678",
  "team": null,
  "enterprise": {
    "id": "E12345678",
    "name": "Example Enterprise"
  },
  "is_enterprise_install": true,
  "access_token": "xoxb-...",
  "scope": "chat:write,commands"
}
```

Với workspace installation, `team.id` xác định workspace. Với org-level installation, `team` null và phải dùng `enterprise.id` cùng `is_enterprise_install`. Không suy workspace từ domain, tên công ty, email của người cài hoặc tham số `team` ban đầu.

Nếu cần xác minh org, gọi `auth.test` sau khi nhận token để lấy ngữ cảnh hiện tại; Slack khuyến nghị kiểm tra định kỳ vì workspace có thể được chuyển vào Enterprise organization sau khi app đã cài. Lưu `enterprise_id` cùng dữ liệu workspace thay vì chỉ lưu `team_id`. <https://docs.slack.dev/enterprise/developing-for-enterprise-orgs/>

## 9. Token rotation và vòng đời credential

Nếu bật token rotation, access token Slack có thời hạn 12 giờ. Khi refresh, ứng dụng nhận access token mới và refresh token mới; refresh token cũ bị thu hồi sau khi sử dụng. Mỗi refresh token chỉ được dùng một lần, vì vậy phải lưu refresh token mới trước khi tiến trình khác có thể tiếp tục refresh.

Các điểm cần triển khai:

- Lưu `expires_in` và tính `bot_expires_at` theo thời gian nhận response.
- Lên lịch refresh trước thời điểm hết hạn.
- Dùng distributed lock hoặc compare-and-swap để hai instance không refresh cùng một refresh token đồng thời.
- Sau khi refresh thành công, thay access token và refresh token trong cùng transaction.
- Nếu refresh thất bại do token đã được dùng hoặc bị thu hồi, đánh dấu installation cần reauthorization; không retry vô hạn với token cũ.
- Bảo vệ refresh token như access token vì nó có thể tạo credential mới.

Bolt for Java có hỗ trợ token rotation ở các phiên bản phù hợp; nếu tự quản lý OAuth, phải tự triển khai vòng refresh. Slack cảnh báo không thể tắt token rotation sau khi bật, nên cần thử nghiệm trước khi áp dụng production. <https://docs.slack.dev/authentication/using-token-rotation/>

## 10. Slack Connect là gì và điều gì được chia sẻ?

Slack Connect cho phép nhiều tổ chức cộng tác trong cùng channel hoặc DM. Các workspace tham gia shared channel có thể đọc và gửi message, chia sẻ file và truy cập lịch sử channel được chia sẻ. Một channel có thể kết nối tối đa 250 tổ chức.

Tuy nhiên, Slack Connect không biến các tổ chức thành một tenant duy nhất:

- Mỗi tổ chức vẫn có workspace, chính sách lưu trữ, cấu hình channel và quản trị riêng.
- Tên channel có thể khác nhau giữa các workspace; luôn dùng channel ID.
- Một bên có thể xem channel là public trong workspace của họ, bên khác xem channel đó là private.
- Data retention policy có thể khác nhau giữa các tổ chức.
- App được cài trong một workspace không tự động được cài trong workspace đối tác.
- Người ngoài có thể nhìn thấy message của bot trong shared channel dù họ không có quyền sử dụng mọi tính năng của app.

Slack yêu cầu dùng Conversations API (`conversations.*`) để xử lý channel được chia sẻ; không dựa vào các API cũ như `channels.*`, `groups.*` hoặc `ims.*`. <https://docs.slack.dev/apis/slack-connect/>

## 11. Nhận diện shared channel và thay đổi trạng thái chia sẻ

Ứng dụng có thể subscribe `channel_shared` và `channel_unshared` để biết channel được chia sẻ với workspace/org khác hoặc bị ngắt kết nối. Event có `channel` ID và `connected_team_id` để xác định workspace được kết nối.

Ví dụ `channel_shared`:

```json
{
  "type": "event_callback",
  "team_id": "T_INSTALLING_TEAM",
  "event": {
    "type": "channel_shared",
    "connected_team_id": "T_EXTERNAL_TEAM",
    "channel": "C_SHARED_CHANNEL",
    "event_ts": "1565722340.000000"
  }
}
```

Nếu cần nhận shared events của tất cả channel trong workspace, app cần scopes `channels:read` hoặc `groups:read` tùy loại channel. Nếu chỉ cần shared events cho channel mà bot đã tham gia, subscription bot có thể đủ theo hướng dẫn Slack. Chỉ xin phạm vi rộng hơn khi nghiệp vụ thật sự cần.

Khi một private channel bắt đầu được chia sẻ, ID có thể đổi từ `G...` sang `C...` ngay khi share được khởi tạo, kể cả khi lời mời sau đó không được chấp nhận. Subscribe `channel_id_changed` để cập nhật mapping channel ID. Không suy ra loại channel chỉ từ prefix ID.

## 12. Xác định đúng loại channel bằng Conversations API

Các workspace trong Slack Connect có thể đặt cùng channel thành public hoặc private khác nhau. Dùng `conversations.info` hoặc `conversations.list` và kiểm tra các cờ:

| Thuộc tính | Ý nghĩa |
|---|---|
| `is_ext_shared` | Channel được chia sẻ với tổ chức bên ngoài |
| `is_org_shared` | Channel được chia sẻ giữa các workspace trong cùng Enterprise organization |
| `is_private` | Channel private trong ngữ cảnh workspace đang xét |
| `is_mpim` | Group direct message |
| `is_shared` | Có chia sẻ với một hay nhiều workspace, có thể là nội bộ hoặc bên ngoài |

Không dùng riêng `is_shared` để kết luận Slack Connect, vì channel chia sẻ giữa nhiều workspace trong cùng Enterprise org cũng có `is_shared=true`. Dùng `is_ext_shared` để xác định chia sẻ ra ngoài. Cũng không dùng prefix `C` hoặc `G` để quyết định quyền riêng tư; Slack Connect có thể giữ prefix `C` ngay cả sau khi unshare một private channel.

Nếu channel bị unshare, workspace được mời có thể nhận channel ID mới trong khi host workspace giữ ID cũ. Một số channel có thể bị freeze/archive sau khi kết nối bị ngắt. Hãy cập nhật route mapping theo event và response Conversations API; không tiếp tục gửi tới ID cũ nếu Slack trả `channel_not_found`. <https://docs.slack.dev/apis/slack-connect/>

## 13. Chọn token từ authorized_users

Một shared channel không thuộc duy nhất một workspace. Khi Slack gửi event từ shared channel, payload có thể chứa `authorizations` hoặc `authorized_users` tùy loại payload. Danh sách này cho biết user/bot nào có installation với token hợp lệ, đúng scope và có membership trong channel nơi event xảy ra.

Khi cần chọn token để đọc dữ liệu hoặc phản hồi event, dùng `authorized_users` thay vì giả định `team_id` luôn là workspace gốc của channel. `team_id` ở outer event payload phản ánh phần tử đầu tiên trong danh sách authorization. Nếu cần danh sách đầy đủ, dùng `apps.event.authorizations.list` theo hướng dẫn Slack.

Ví dụ logic chọn installation:

```java
public SlackInstallation resolveAuthorizedInstallation(
        SlackEventContext event,
        InstallationRepository installations) {

    for (AuthorizedInstallationCandidate authorization
            : event.authorizationCandidates()) {
        if (authorization.isBot()) {
            return installations.findForAuthorization(
                    event.appId(),
                    authorization.teamId(),
                    event.enterpriseId(),
                    authorization.userId())
                    .filter(SlackInstallation::isActive)
                    .orElse(null);
        }
    }

    return null;
}
```

Đây là pseudo-code minh họa; cấu trúc payload và model cần khớp event type cụ thể. `findForAuthorization` nên ưu tiên workspace installation khi `team_id` có giá trị; với org-level authorization, resolve theo `enterprise_id` và cờ installation phù hợp. Trong thực tế, `authorized_users` có thể chứa bot user hoặc người đã cài app. Chỉ chọn installation có token còn hiệu lực và scopes đáp ứng API định gọi. Nếu không có authorization phù hợp, không mượn token của một workspace khác để thử truy cập channel.

## 14. Xử lý external members và global user IDs

Trong shared channel, app có thể nhận message và event từ người dùng của workspace khác. Thông tin profile của họ có thể thiếu một số trường so với thành viên local. `users.list` không nhất thiết trả về người dùng từ workspace khác; Slack hướng dẫn dùng `users.info` với foreign user ID khi cần thông tin bổ sung.

Các nguyên tắc:

- Dùng Slack user ID thay vì username hoặc display name.
- Lưu `workspace_id` hoặc `enterprise_id` cùng user reference để tránh nhầm người giữa các workspace.
- Chấp nhận global user IDs trong Enterprise Grid.
- Không giả định email, locale hoặc profile fields luôn có mặt cho external members.
- Khi mention user từ workspace khác, bật entity resolution phù hợp nếu dùng slash command.
- Xác minh user có quan hệ shared-channel hợp lệ trước khi thực hiện thao tác phụ thuộc quyền local.

Slack Connect cũng có khái niệm **stranger**: người thuộc workspace bên ngoài nhưng app không có shared channel chung với họ. User object có thể có `is_stranger=true`. Không gán quyền cho stranger chỉ vì họ được nhắc tới trong một message hoặc file share.

## 15. Giới hạn của slash command, shortcut và interactive message

Một số hành vi không được chia sẻ tự động qua Slack Connect:

| Tính năng | Hành vi trong Slack Connect |
|---|---|
| Slash command | Chỉ người thuộc workspace đã cài app mới có thể gọi command |
| Message action | Chỉ người thuộc workspace đã cài app mới có thể khởi tạo action |
| Shortcut của app | Có thể khả dụng với thành viên ngoài nếu app được cài trong workspace của họ; action chỉ áp dụng cho account đã kết nối với app đó |
| Interactive button/menu | Người ngoài có thể tương tác với message, nhưng app phải kiểm tra họ có thuộc installation authorization và có quyền nghiệp vụ hay không |
| Incoming Webhook | Message đăng vào shared channel hiển thị cho mọi thành viên; webhook chỉ gửi DM tới user thuộc workspace đã cài app |
| Bot DM | Bot có thể DM thành viên local và external member có shared channel chung với bot |
| Link unfurl | `link_shared` từ external member không được gửi tới app nếu app chưa cài trong workspace của họ |

Nếu một slash command được người nội bộ gọi và app đăng kết quả vào shared channel, thành viên bên ngoài vẫn có thể nhìn thấy kết quả đó. Vì vậy, giới hạn ai được gọi command không tự bảo vệ nội dung message khỏi người ngoài. Hãy xác định rõ nội dung có được phép chia sẻ ra channel đối tác hay không.

Với interactive message, kiểm tra user trong `authorized_users` của interaction payload trước khi dùng token hoặc thực hiện thao tác. Sau đó vẫn phải chạy authorization nghiệp vụ của chính ứng dụng; Slack Connect membership không có nghĩa người ngoài được phê duyệt ticket hoặc thay đổi dữ liệu nội bộ.

## 16. Thiết kế bảo vệ dữ liệu khi bot hoạt động trong shared channel

Slack khuyến nghị mặc định tiết lộ ít thông tin hơn trong shared channel. Một message do bot đăng có thể được mọi tổ chức trong channel nhìn thấy. Vì vậy, trước khi đưa dữ liệu vào message hoặc Block Kit, cần xác định phạm vi người xem.

Ví dụ, khi nhân viên nội bộ hỏi bot trạng thái ticket trong channel có khách hàng:

- Nếu ticket chứa ghi chú nội bộ, thông tin thanh toán hoặc dữ liệu cá nhân, không tự động đưa vào shared channel.
- Có thể trả lời rằng dữ liệu nhạy cảm cần được xem trong DM hoặc hệ thống nội bộ.
- Nếu gửi DM cho người bên ngoài, bot phải có shared-channel relationship phù hợp; nếu không, không tự mở đường gửi bằng một token không liên quan.
- Nếu dùng `response_url` hoặc interactive response, vẫn xem đó là capability có phạm vi hiển thị cần bảo vệ.
- Với button **Approve** hoặc **Resolve**, kiểm tra installation authorization và quyền nội bộ của actor trước khi cập nhật dữ liệu.

Nên có một lớp `ExternalSharingPolicy` hoặc policy resolver quyết định event/message nào được chia sẻ:

```java
public enum SharingDecision {
    ALLOW_PUBLIC_SUMMARY,
    REQUIRE_PRIVATE_REPLY,
    BLOCK_EXTERNAL_DISCLOSURE
}

public SharingDecision evaluate(
        NotificationPayload payload,
        ConversationContext conversation,
        RecipientContext recipient) {
    if (!conversation.isExternallyShared()) {
        return SharingDecision.ALLOW_PUBLIC_SUMMARY;
    }
    if (payload.containsInternalNotes() || payload.containsSensitiveData()) {
        return SharingDecision.REQUIRE_PRIVATE_REPLY;
    }
    if (!recipient.isAuthorizedForResource()) {
        return SharingDecision.BLOCK_EXTERNAL_DISCLOSURE;
    }
    return SharingDecision.ALLOW_PUBLIC_SUMMARY;
}
```

Đây là policy minh họa; các thuộc tính nhạy cảm và quyền xem phải đến từ domain model có thẩm quyền. Không chỉ dựa vào channel name hoặc người gửi event để quyết định dữ liệu có thể chia sẻ.

## 17. Slack Connect API scopes và quản trị lời mời

Nếu app chỉ cần gửi message trong channel đã được chia sẻ, không cần xin các scope quản trị Slack Connect. Chỉ xin chúng khi app thực sự phải quản lý invitation hoặc quyền chia sẻ:

| Scope | Khả năng |
|---|---|
| `conversations.connect:read` | Nhận Slack Connect invitation events gửi tới channel mà app tham gia |
| `conversations.connect:write` | Tạo lời mời Slack Connect cho channel app đã được thêm vào và chấp nhận invitation gửi tới app |
| `conversations.connect:manage` | Quản lý channel, approve/decline và liệt kê invitation; scope này yêu cầu app được cài bởi workspace owner/admin |

Các method thường gặp:

- `conversations.inviteShared`: gửi lời mời chia sẻ channel.
- `conversations.acceptSharedInvite`: chấp nhận lời mời.
- `conversations.approveSharedInvite` và `conversations.declineSharedInvite`: phê duyệt hoặc từ chối invitation.
- `conversations.listConnectInvites`: liệt kê lời mời chưa được các bên phê duyệt đầy đủ.
- `team.externalTeams.list`: xem tổ chức bên ngoài đang kết nối.
- `team.externalTeams.disconnect`: ngắt kết nối với tổ chức bên ngoài.

Scope `conversations.connect:manage` có quyền quản trị cao hơn `write`; Slack chỉ cho app có scope này được cài bởi workspace owner hoặc admin. Không xin scope manage chỉ để gửi thông báo vào một shared channel. <https://docs.slack.dev/reference/slack-connect-api-reference/>

## 18. Giới hạn khi phân phối app unlisted và Marketplace

Unlisted distribution giúp cài app vào workspace khác bằng OAuth, nhưng không thay thế Marketplace review. Slack khuyến nghị app dành cho phân phối thương mại ở quy mô lớn phải được submit và approve trên Slack Marketplace. Developer policy cũng cấm dùng một app unlisted/custom song song để né các giới hạn hoặc yêu cầu Marketplace.

Một số yêu cầu phân phối quan trọng:

- OAuth redirect URL phải dùng HTTPS.
- Request URL cho interaction payload, slash command, Block Kit options và Events API phải dùng SSL khi app được mở cài cho workspace khác.
- App cần onboarding rõ ràng vì developer không thể hướng dẫn thủ công từng workspace khi số khách hàng tăng.
- Chỉ yêu cầu scopes tối thiểu cần cho chức năng.
- Cung cấp thông tin privacy, cách sử dụng dữ liệu và trải nghiệm trong Slack.
- Kiểm thử app với nhiều workspace và Enterprise organization trước khi phân phối.
- Nếu app dùng custom steps hoặc tính năng đặc biệt, kiểm tra điều kiện tương thích của OAuth/distribution trước khi thiết kế flow.

Khi tắt public distribution, Slack sẽ gỡ app khỏi các workspace bên ngoài đã cài, ngoại trừ workspace gốc. App đã publish trên Marketplace phải ngừng listing theo quy trình Marketplace thay vì chỉ tắt public distribution. <https://docs.slack.dev/app-management/distribution/>

Marketplace review xem xét chất lượng, bảo mật, privacy, scopes, giá trị thực tế trong Slack và tuân thủ Developer Policy. Một số trường hợp không phù hợp listing gồm app xin quyền quá rộng mà không có lý do, thu thập dữ liệu không có consent phù hợp, né admin controls, hoặc dùng Slack data để train LLM. Các yêu cầu có thể thay đổi theo quy trình review hiện hành. <https://docs.slack.dev/slack-marketplace/slack-marketplace-app-guidelines-and-requirements/>

## 19. Quy trình triển khai cho ứng dụng Java/Spring

Một hệ thống notification nhiều workspace nên tách các thành phần sau:

| Thành phần | Trách nhiệm |
|---|---|
| OAuth controller | Tạo authorize URL, kiểm tra state, nhận callback và đổi code |
| Installation service | Xác định workspace/org installation từ response Slack |
| Installation repository | Lưu token, scopes, app ID, workspace ID, enterprise ID và trạng thái |
| Token manager | Mã hóa token, refresh token và xử lý token rotation |
| Workspace context resolver | Chọn đúng installation cho event hoặc notification delivery |
| Slack Connect resolver | Đọc channel flags, authorized users và external user context |
| Sharing policy | Quyết định nội dung nào có thể gửi ra shared channel |
| Notification sender | Gửi qua Web API hoặc Incoming Webhook theo installation/route |

Một model Java minh họa:

```java
public record SlackInstallation(
        String appId,
        String workspaceId,
        String enterpriseId,
        boolean enterpriseInstall,
        String botUserId,
        String encryptedBotToken,
        String encryptedRefreshToken,
        java.time.Instant expiresAt,
        java.util.Set<String> grantedScopes) {
}

public record SlackConversationContext(
        String channelId,
        String hostWorkspaceId,
        boolean externallyShared,
        boolean organizationShared,
        boolean privateChannel,
        boolean botIsMember) {
}
```

Khi nhận event từ Slack Connect, xử lý theo thứ tự:

1. Xác định app ID và event type.
2. Đọc `authorized_users` hoặc `authorizations` của payload.
3. Chọn installation có token hợp lệ và scopes phù hợp.
4. Dùng Conversations API lấy channel context nếu cần.
5. Xác định external member hoặc stranger từ user object và team context.
6. Kiểm tra policy chia sẻ dữ liệu.
7. Xử lý nghiệp vụ và chỉ gửi message tới đúng destination.

Khi gửi thông báo chủ động, route phải gắn với workspace/enterprise installation và conversation ID. Không tìm token bằng cách lấy workspace ID do người dùng gửi trong request mà không đối chiếu với installation đã xác minh.

## 20. Ví dụ: một app được cài ở hai workspace và một shared channel

Giả sử công ty Acme cài bot trong workspace `T_ACME`; đối tác Beta cài app riêng của họ trong workspace `T_BETA`. Hai bên chia sẻ channel `C_PROJECT` bằng Slack Connect. Bot của Acme được thêm vào channel.

Một thành viên Beta gửi message trong shared channel. App Acme nhận event có external user và authorization context tương ứng. Bot không được dùng token của Beta vì Acme chưa có installation đó. Nó dùng token installation Acme hợp lệ với shared channel. Khi trả lời, bot chỉ đưa thông tin được phép chia sẻ cho đối tác.

Nếu người dùng Beta bấm button trong message do bot Acme đăng, handler kiểm tra người đó có nằm trong authorization context và có quyền nghiệp vụ tương ứng không. Nếu thao tác chỉ dành cho nhân viên Acme, app trả lời rằng tính năng chỉ khả dụng cho workspace cài app. Nếu người Beta được phép tham gia một hành động cộng tác, backend vẫn kiểm tra quyền tài nguyên và không mặc định quyền chỉ vì họ ở trong shared channel.

Nếu Beta muốn dùng slash command riêng của app Acme, command không tự được chia sẻ. Beta cần cài app vào workspace của họ theo OAuth và chính sách quản trị Beta. Sau installation, app có thể nhận token riêng cho Beta và xử lý command trong installation đó.

## 21. Kiểm thử chính sách quản trị và Slack Connect

Không nên chỉ kiểm thử app trong workspace gốc. Hãy chuẩn bị ít nhất hai workspace thử nghiệm; với tính năng Enterprise và Slack Connect, dùng Enterprise sandbox hoặc workspace có đủ quyền để tạo shared channel.

| Tình huống | Kết quả mong đợi |
|---|---|
| App undistributed được cài trong workspace gốc | Hoạt động với installation đó; không cho cài workspace khác |
| App unlisted được cài qua OAuth ở workspace thứ hai | Lưu token và scopes riêng cho workspace thứ hai |
| Workspace bật app approval | Người dùng gửi request; app chưa pre-approved không tự được cài |
| Workspace chỉ cho Marketplace apps | App unlisted bị chặn; internal apps vẫn có thể được phép theo policy |
| Org Admin cài app cấp Enterprise | `team` có thể null; lưu `enterprise_id` và `is_enterprise_install` |
| App được cài ở cấp org nhưng chưa add workspace | Không giả định bot đã có mặt trong mọi workspace |
| Org Admin restrict app | Không cho cài mới; xử lý remove/uninstall installation hiện có theo quy trình |
| Slack Connect phát `channel_shared` | Cập nhật connected team và shared channel mapping |
| Slack Connect phát `channel_unshared` | Cập nhật trạng thái kết nối và route |
| Private channel bắt đầu share | Xử lý `channel_id_changed` và cập nhật ID |
| Channel có `is_shared=true`, `is_ext_shared=false` | Nhận diện chia sẻ nội bộ Enterprise, không kết luận là Slack Connect |
| Event có nhiều `authorized_users` | Chọn token từ authorization hợp lệ, không giả định một team duy nhất |
| External user không có trong `users.list` | Dùng `users.info` nếu cần và chấp nhận profile thiếu trường |
| External user gọi slash command | Không giả định command được chia sẻ; hiển thị hướng dẫn phù hợp |
| External user bấm interactive button | Kiểm tra authorization và business permission trước mutation |
| Bot đăng message có dữ liệu nhạy cảm vào shared channel | Sharing policy chặn hoặc chuyển sang kênh riêng phù hợp |
| Token rotation refresh thành công | Lưu token mới và refresh token mới; token cũ không được dùng lại |
| App bị uninstall | Đánh dấu installation inactive và dừng delivery |
| App đổi scopes | Yêu cầu review/reauthorization khi cần; không giả định token cũ có scope mới |

Slack Connect có các khác biệt về channel ID, user profile, event authorization và file metadata. Khi event file có `file_access: check_file_info`, app cần gọi `files.info` nếu thực sự cần metadata đầy đủ. Hãy kiểm thử các trường hợp này trong sandbox thay vì chỉ dựa vào mock object. <https://docs.slack.dev/apis/slack-connect/>

## 22. Những sai lầm cần tránh

**Dùng một bot token cho tất cả workspace.** Mỗi installation có token và scopes riêng. Hãy resolve theo workspace/org context.

**Giả định `team.id` luôn có giá trị.** Org-level installation có thể trả `team: null`; dùng `enterprise.id` và `is_enterprise_install`.

**Cho rằng cài app ở cấp org là app đã có mặt trong mọi workspace.** Quản trị viên vẫn phải thêm app vào workspace theo policy.

**Nhầm Integrations Admin với Org Admin.** Integrations Admin có thể xem/quản lý một số app nhưng không có quyền cài, approve hoặc restrict app cấp org theo Slack Help Center.

**Cho rằng Slack Connect chia sẻ installation.** Shared channel chia sẻ nội dung channel; app authorization và token vẫn gắn với installation.

**Dùng channel name để định tuyến.** Tên có thể khác giữa các workspace; dùng conversation ID và Conversations API.

**Dùng `is_shared` để nhận diện external sharing.** Cờ này bao gồm cả chia sẻ nội bộ Enterprise; kiểm tra `is_ext_shared` và `is_org_shared`.

**Dùng prefix channel ID để xác định private/public.** ID có thể đổi khi share/unshare; đọc channel flags từ Conversations API.

**Giả định external member có đầy đủ profile.** `users.list` có thể không trả foreign user; profile có thể thiếu email hoặc locale.

**Cho rằng slash command hoạt động cho mọi thành viên trong shared channel.** Command và message action chỉ được khởi tạo bởi workspace cài app.

**Đăng nội dung nội bộ vào shared channel.** Mọi thành viên bên ngoài trong channel có thể nhìn thấy message của bot; áp dụng sharing policy trước khi gửi.

**Xin `conversations.connect:manage` chỉ để gửi message.** Đây là scope quản trị invitation, chỉ xin khi app thật sự cần quản lý Slack Connect.

**Dùng unlisted app để né Marketplace review.** App thương mại phân phối ở quy mô lớn nên đi theo Slack Marketplace và tuân thủ Developer Policy.

## Tài liệu tham khảo

- [Slack: App lifecycle & distribution](https://docs.slack.dev/app-management/distribution/)
- [Slack: Installing via OAuth authorization code flow](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Slack: Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: Developing apps for Enterprise orgs](https://docs.slack.dev/enterprise/developing-for-enterprise-orgs/)
- [Slack: Understanding Slack Connect](https://docs.slack.dev/apis/slack-connect/)
- [Slack: Slack Connect API reference](https://docs.slack.dev/reference/slack-connect-api-reference/)
- [Slack Help Center: Manage app approval for your workspace](https://slack.com/help/articles/222386767-Manage-app-approval-for-your-workspace)
- [Slack Help Center: Manage apps in an Enterprise organization](https://slack.com/help/articles/360000281563-Manage-apps-in-an-Enterprise-organization)
- [Slack Help Center: Manage app settings and permissions](https://slack.com/help/articles/1500009181142-Manage-app-settings-and-permissions)
- [Slack Marketplace: Submission guidelines and requirements](https://docs.slack.dev/slack-marketplace/slack-marketplace-app-guidelines-and-requirements/)
- [Slack App Developer Policy updates](https://docs.slack.dev/changelog/2024/12/10/dev-policy-update/)

## Kết luận

Chính sách quản trị quyết định ai được cài và sử dụng app; OAuth quyết định installation nào đã cấp token và scopes; Slack Connect quyết định nội dung nào được chia sẻ giữa các tổ chức trong channel. App nhiều workspace cần lưu installation theo workspace hoặc enterprise, xử lý org-level installation có `team: null`, quản lý token rotation và kiểm tra app approval trước khi hướng dẫn cài đặt. Với Slack Connect, dùng Conversations API, đọc `authorized_users`, nhận diện external members và giảm tối đa dữ liệu nhạy cảm gửi ra shared channel. Unlisted distribution phù hợp cho pilot; app thương mại ở quy mô lớn nên qua Marketplace review và tuân thủ chính sách phân phối của Slack.
