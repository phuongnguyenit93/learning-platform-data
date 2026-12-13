# Lưu installation theo workspace hoặc enterprise và ngữ cảnh cài đặt

## Installation là ngữ cảnh cấp quyền của Slack app

Một Slack app có thể được cài vào một workspace, nhiều workspace hoặc toàn tổ chức Enterprise Grid. Mỗi lần cài đặt tạo ra một ngữ cảnh cấp quyền riêng: app nào được cài, ở đâu, ai thực hiện cài đặt, bot/user identity nào được cấp và credential nào được phép dùng.

Với ứng dụng Java/Spring gửi thông báo, không nên lưu một bot token duy nhất trong cấu hình rồi dùng cho mọi workspace. Bộ gửi cần tra cứu installation phù hợp với sự kiện và đích Slack. Nếu chọn nhầm token, request có thể đi tới sai workspace, không nhìn thấy channel hoặc thực hiện thao tác dưới danh tính không mong muốn.

Ba loại định danh cần phân biệt:

- **Workspace ID (`team_id`):** xác định workspace cụ thể, ví dụ một workspace của nhóm Support.
- **Enterprise ID (`enterprise_id`):** xác định tổ chức Enterprise Grid có thể chứa nhiều workspace.
- **Installation context:** cho biết app được cài ở cấp workspace hay cấp enterprise, thường được thể hiện qua `is_enterprise_install` cùng các ID tương ứng.

Một enterprise có thể có nhiều workspace. Vì vậy, lưu mỗi installation chỉ bằng `enterprise_id` sẽ làm mất phân biệt giữa các workspace install. Ngược lại, chỉ lưu `team_id` sẽ không mô tả đầy đủ trường hợp cài đặt ở cấp enterprise khi response không gắn với một workspace đơn lẻ.

```mermaid
flowchart TD
    A[Slack app được cài đặt] --> B{Ngữ cảnh cài đặt}
    B -->|Workspace install| C[team_id + app_id]
    B -->|Enterprise install| D[enterprise_id + app_id]
    C --> E[Installation Store]
    D --> E
    E --> F[Credential reference và scope]
    G[Event hoặc delivery] --> H[Đọc team_id / enterprise_id / app_id]
    H --> I[Resolver chọn installation phù hợp]
    I --> J[Slack Web API hoặc Webhook]
```

Với module `SUPPORT_NOTIFICATION_SLACK`, installation store là nguồn dữ liệu để xác định token, bot identity và quyền theo workspace/enterprise trước khi gửi cảnh báo.

## Phân biệt workspace installation và enterprise installation

### Cài đặt vào một workspace

Workspace installation gắn với một Slack workspace cụ thể. OAuth response thường có thông tin `team` gồm ID và tên workspace. `team.id` là định danh ổn định cần lưu; tên workspace chỉ là metadata hiển thị và có thể thay đổi.

Một enterprise có thể có nhiều workspace installation riêng. Ví dụ tổ chức có `T_SUPPORT`, `T_ENGINEERING` và `T_OPERATIONS`; mỗi workspace có thể cài cùng một Slack app nhưng được cấp credential, bot membership và cấu hình destination riêng.

Trong mô hình này, key tra cứu cơ bản là app ID kết hợp workspace ID và loại installation. Không dùng tên workspace làm key và không giả định token của workspace A có thể gửi vào channel thuộc workspace B.

### Cài đặt ở cấp Enterprise Grid

Slack hỗ trợ cài đặt app ở cấp enterprise cho các tổ chức dùng Enterprise Grid, tùy khả năng của app và quy trình quản trị tổ chức. OAuth v2 response có thể cung cấp `enterprise` và cờ `is_enterprise_install`; trong một số ngữ cảnh cài đặt cấp enterprise, thông tin `team` có thể không gắn với một workspace cụ thể.

Vì vậy, cần lưu `enterprise_id` và `is_enterprise_install` tường minh. Không suy luận enterprise installation chỉ từ việc response có `enterprise` object, vì một workspace cũng có thể thuộc một enterprise. Cũng không coi mọi enterprise installation có thể gọi mọi API trên mọi workspace: từng method vẫn có quy tắc scope, conversation visibility, membership và khả năng hỗ trợ enterprise install riêng.

### Một tổ chức có thể có cả hai loại installation

Trong thực tế, cùng một Slack app có thể được cài vào một số workspace riêng và đồng thời được quản trị theo mô hình enterprise. Nếu store chỉ giữ một record cho mỗi `enterprise_id`, một installation có thể ghi đè installation khác. Nếu resolver chỉ ưu tiên enterprise token mà không xem xét workspace context, ứng dụng có thể chọn sai credential.

Hãy lưu loại installation như một phần của danh tính và định nghĩa rõ chính sách chọn token. Ví dụ, một delivery gửi vào channel thuộc `T_SUPPORT` có thể yêu cầu workspace installation của `T_SUPPORT`; một workflow được thiết kế cho enterprise-wide installation có thể chọn record enterprise tương ứng. Không tự động fallback giữa hai loại nếu chưa xác minh API method và quyền cần thiết.

## Những trường nên lưu từ OAuth v2 response

Sau khi người quản trị hoàn tất OAuth, Slack trả về dữ liệu installation và token. Cấu trúc cụ thể phụ thuộc loại cài đặt và scope đã được cấp, nhưng các trường thường cần xử lý gồm:

| Trường từ OAuth response | Ý nghĩa | Cách lưu gợi ý |
|---|---|---|
| `app_id` | Slack app được authorize | Lưu để phân vùng installation |
| `team.id` | Workspace ID nếu response gắn với workspace | Lưu dạng ID; có thể null trong ngữ cảnh enterprise install |
| `team.name` | Tên workspace | Metadata hiển thị, có thể đồng bộ lại |
| `enterprise.id` | Enterprise Grid ID nếu có | Lưu riêng, không thay cho `team_id` |
| `enterprise.name` | Tên tổ chức | Metadata hiển thị |
| `is_enterprise_install` | Cho biết app được cài ở cấp enterprise | Lưu boolean rõ ràng |
| `authed_user.id` | Slack user đã authorize/cài app | Lưu actor ID nếu nghiệp vụ cần audit |
| `authed_user.access_token` | User token nếu flow/scope trả về | Lưu riêng, mã hóa và chỉ dùng khi cần user context |
| `access_token` | Token của installation, thường là bot token khi app có bot scope | Không lưu plaintext; đưa vào secret store |
| `scope` | Scope được cấp | Lưu danh sách đã chuẩn hóa để kiểm tra quyền |
| `bot_user_id` | Bot user ID của installation | Lưu để audit và chẩn đoán |
| `incoming_webhook.url` | URL webhook được cấp nếu flow trả về | Xem như secret, lưu trong secret store |
| `incoming_webhook.channel_id` | Channel được gắn với webhook | Lưu ID đích cùng installation |
| `incoming_webhook.configuration_url` | URL cấu hình webhook nếu có | Bảo vệ và chỉ hiển thị cho admin phù hợp |

Không phải mọi flow đều trả về tất cả trường trên. Chỉ lưu field thực sự có trong response và phù hợp với nghiệp vụ; không tạo giá trị giả cho field bị thiếu.

### Bot token và user token là hai credential khác nhau

Bot token đại diện cho bot của app và thường được dùng cho `chat.postMessage`, quản lý message và các thao tác được bot scope cho phép. User token đại diện cho người dùng đã authorize và chỉ nên dùng khi nghiệp vụ thực sự yêu cầu user context.

Không đặt bot token và user token vào cùng một cột `access_token` mà không có loại credential. Nếu lưu cả hai, tách theo principal type, scope, thời hạn và secret reference. Resolver cần biết method đang gọi yêu cầu bot identity hay user identity.

Không dùng `authed_user.id` để suy ra rằng mọi hành động của bot được thực hiện dưới danh tính user đó. Người cài app và bot user là hai actor khác nhau.

## Thiết kế schema cho Installation Store

Một schema quan hệ nên giữ installation metadata và tham chiếu secret riêng. Ví dụ:

```sql
CREATE TABLE slack_installation (
    id                    UUID PRIMARY KEY,
    app_id                VARCHAR(64) NOT NULL,
    installation_type     VARCHAR(24) NOT NULL,
    team_id               VARCHAR(64),
    team_name             VARCHAR(255),
    enterprise_id         VARCHAR(64),
    enterprise_name       VARCHAR(255),
    is_enterprise_install BOOLEAN NOT NULL,
    bot_user_id           VARCHAR(64),
    installer_user_id     VARCHAR(64),
    bot_token_ref         VARCHAR(255),
    user_token_ref        VARCHAR(255),
    webhook_secret_ref    VARCHAR(255),
    granted_scopes        TEXT,
    installation_status   VARCHAR(24) NOT NULL,
    installed_at          TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL,
    revoked_at            TIMESTAMP
);
```

Đây là schema minh họa; kiểu UUID, kiểu lưu danh sách scope và timestamp cần điều chỉnh theo database. `installation_type` nên có giá trị rõ ràng như `WORKSPACE` hoặc `ENTERPRISE`; cần kiểm tra tính nhất quán giữa loại này, `is_enterprise_install`, `team_id` và `enterprise_id`.

Một số quy tắc dữ liệu:

- Workspace installation phải có `team_id`.
- Enterprise installation phải có `enterprise_id` và `is_enterprise_install = true`; `team_id` có thể null nếu không có workspace cụ thể trong response.
- `app_id` luôn cần được lưu để tránh trộn installation của nhiều Slack app.
- `installer_user_id` phục vụ audit, không phải key xác định bot token.
- Token chỉ được lưu dưới dạng `*_token_ref`; giá trị secret thực nằm trong secret manager hoặc vault.
- `granted_scopes` nên được chuẩn hóa thành danh sách để kiểm tra scope theo method.
- Trạng thái `ACTIVE`, `REVOKED`, `PENDING_REAUTH` hoặc tương đương giúp resolver không dùng installation đã bị thu hồi.

### Khóa duy nhất và tránh ghi đè installation

Có thể dùng hai nhóm unique key riêng:

```sql
CREATE UNIQUE INDEX uq_slack_workspace_install
ON slack_installation (app_id, team_id, installation_type)
WHERE installation_type = 'WORKSPACE';

CREATE UNIQUE INDEX uq_slack_enterprise_install
ON slack_installation (app_id, enterprise_id, installation_type)
WHERE installation_type = 'ENTERPRISE';
```

Ví dụ dùng partial index theo cú pháp PostgreSQL. Với database khác, triển khai unique constraint tương đương. Không tạo một unique constraint chỉ trên `enterprise_id`, vì một enterprise có thể có nhiều workspace installation và một app có thể được cài ở nhiều ngữ cảnh.

Nếu tổ chức cho phép nhiều installation cùng loại trong một workspace (ví dụ nhiều app ID hoặc nhiều tenant mapping), cần đưa đúng phạm vi vào key. Không ép mọi tổ chức dùng chung một key khi nghiệp vụ cho phép nhiều installation độc lập.

### Tách token khỏi metadata

Database nghiệp vụ chỉ cần giữ tham chiếu tới secret, ví dụ `vault://slack/prod/app-A/team-T_SUPPORT/bot-token`. Secret manager cần kiểm soát quyền đọc, audit và mã hóa. Không dùng tên ref có chứa token, webhook URL hoặc dữ liệu cá nhân.

Nếu bật token rotation, lưu thêm metadata như `token_expires_at`, `refresh_token_ref` và thời điểm refresh gần nhất trong một bảng credential riêng. Refresh token cũng là secret; không lưu plaintext trong bảng installation.

## Luồng OAuth v2 và ghi installation

Một flow cài đặt điển hình gồm các bước:

1. Người quản trị chọn cài app vào workspace hoặc enterprise theo quyền được cấp.
2. Ứng dụng tạo `state` ngẫu nhiên, liên kết với browser session hoặc giao dịch OAuth tạm thời và lưu thời hạn.
3. Trình duyệt được chuyển tới Slack OAuth authorization URL với `client_id`, `redirect_uri`, scope phù hợp và `state`.
4. Người quản trị xem và phê duyệt các quyền Slack yêu cầu.
5. Slack redirect về callback cùng authorization `code` và `state`.
6. Backend kiểm tra `state`, sau đó đổi code lấy token bằng `oauth.v2.access` ở server side.
7. Backend xác minh response thuộc `app_id` mong đợi, đọc `team`, `enterprise`, `is_enterprise_install`, bot/user identity và scope được cấp.
8. Credential được ghi vào secret manager; installation metadata được lưu hoặc cập nhật trong database.
9. Ghi audit sự kiện cài đặt và chỉ đánh dấu installation `ACTIVE` sau khi lưu thành công.

Không tin `team_id`, `enterprise_id` hoặc scope do browser gửi về như dữ liệu có thẩm quyền. Hãy lấy các giá trị này từ OAuth response đã đổi code thành công và kiểm tra chúng khớp app/flow mong đợi.

### `state` chống CSRF cho OAuth callback

`state` cần đủ ngẫu nhiên, dùng một lần và gắn với giao dịch OAuth được lưu phía server. Khi callback về, so sánh state nhận được với giá trị đã lưu, kiểm tra thời hạn và đánh dấu đã dùng trước khi xử lý tiếp. Không chỉ kiểm tra rằng query parameter `state` có tồn tại.

Không đặt Signing Secret, bot token, user token hoặc thông tin bí mật vào `state`. `state` là correlation/CSRF token của flow, không phải nơi vận chuyển credential.

### Chỉ cập nhật installation sau khi xác minh response

Không ghi installation `ACTIVE` ngay khi người dùng quay lại callback. Authorization code có thể hết hạn, bị dùng lại hoặc đổi token thất bại. Chỉ cập nhật sau khi `oauth.v2.access` thành công và secret đã được lưu an toàn.

Nếu secret manager ghi thành công nhưng database update thất bại, cần một quy trình phục hồi để tránh credential mồ côi. Nếu database ghi trước nhưng secret manager lỗi, installation phải ở trạng thái chưa hoạt động và không được resolver chọn.

## Chọn installation đúng cho mỗi event hoặc delivery

Trong hệ thống multi-workspace, resolver cần nhận context rõ ràng từ event hoặc delivery record. Các thuộc tính thường cần có:

- `api_app_id`: Slack app nhận event hoặc được cấu hình cho integration.
- `team_id`: workspace context nếu event thuộc workspace cụ thể.
- `enterprise_id`: enterprise context nếu có.
- `is_enterprise_install`: context cài đặt cấp enterprise khi payload hoặc installation metadata cung cấp.
- `destination_key` và `channel_id`: đích gửi đã được cấu hình cho nghiệp vụ.
- Principal type: bot hay user token, tùy thao tác.

Quy tắc resolver nên rõ ràng:

1. Xác minh app ID và workspace/enterprise của event khớp với integration đã cấu hình.
2. Nếu delivery yêu cầu workspace installation cụ thể, tra theo `app_id + team_id + WORKSPACE`.
3. Nếu delivery được cấu hình dùng enterprise installation, tra theo `app_id + enterprise_id + ENTERPRISE`.
4. Chỉ fallback từ workspace sang enterprise installation nếu chính sách ứng dụng cho phép, API method hỗ trợ và quyền thực tế đã được kiểm tra.
5. Kiểm tra installation còn `ACTIVE`, token reference tồn tại và scope cần thiết đã được cấp.
6. Xác minh channel đích thuộc workspace context phù hợp và bot có membership/quyền cần thiết.
7. Nếu không tìm thấy installation hợp lệ, chuyển delivery sang trạng thái cấu hình cần xử lý; không lấy token mặc định của workspace khác.

Không chọn record “mới nhất” hoặc “đầu tiên tìm thấy” khi có nhiều installation phù hợp. Quy tắc chọn phải dựa trên tenant, app ID, loại installation và destination đã được phê duyệt.

### Ví dụ resolver trong Java

```java
public record SlackInstallContext(
    String appId,
    String teamId,
    String enterpriseId,
    boolean enterpriseInstall
) {}

public enum InstallationType {
    WORKSPACE,
    ENTERPRISE
}

public Installation resolve(
        SlackInstallContext context,
        InstallationPolicy policy) {

    if (context.teamId() != null && policy.requiresWorkspaceInstall()) {
        return repository.findActiveWorkspaceInstall(
                context.appId(), context.teamId())
            .orElseThrow(() -> new InstallationNotFoundException(
                "No active workspace installation"));
    }

    if (context.enterpriseId() != null
            && policy.allowsEnterpriseInstall()
            && context.enterpriseInstall()) {
        return repository.findActiveEnterpriseInstall(
                context.appId(), context.enterpriseId())
            .orElseThrow(() -> new InstallationNotFoundException(
                "No active enterprise installation"));
    }

    throw new InstallationNotFoundException("No permitted installation context");
}
```

Đây là ví dụ minh họa, không phải quy tắc mặc định cho mọi Slack API method. Trong triển khai thật, context enterprise có thể đến từ installation record hoặc event envelope; cần phân biệt “event thuộc workspace nằm trong enterprise” với “app được cài ở cấp enterprise”. Hai điều này không đồng nghĩa. `InstallationPolicy` nên được xác định theo destination và method, không do payload không tin cậy tự quyết định.

### Ngữ cảnh event và ngữ cảnh gửi có thể khác nhau

Một event nhận từ workspace `T_SUPPORT` có thể kích hoạt cảnh báo gửi tới channel của workspace `T_ONCALL`. Khi đó, token được chọn phải dựa trên destination đã cấu hình, không mặc định dùng installation của event source.

Lưu riêng:

- Workspace/enterprise phát sinh event.
- Workspace/enterprise của destination.
- Installation được dùng để gửi.
- Channel ID đích.

Việc tách context giúp audit và tránh gửi nhầm khi một app nhận event từ nhiều workspace nhưng định tuyến tới các nhóm hỗ trợ khác nhau.

## Tích hợp với Slack Bolt hoặc installation store tự xây dựng

Slack Bolt hỗ trợ mô hình lưu installation thông qua installation store. Nếu dùng Bolt for Java, hãy triển khai hoặc cấu hình store theo abstraction của đúng phiên bản thư viện đã pin, để OAuth callback lưu installation và event handler tra cứu installation phù hợp.

Nếu tự xây store bằng Spring Data/JPA, giữ các thao tác sau thành service rõ ràng:

- `saveInstallation`: ghi metadata và secret reference sau OAuth thành công.
- `findWorkspaceInstallation`: tra theo app ID và team ID.
- `findEnterpriseInstallation`: tra theo app ID và enterprise ID.
- `findInstallationForContext`: áp dụng policy chọn workspace/enterprise.
- `markRevoked`: vô hiệu hóa installation khi nhận tín hiệu uninstall/revoke.
- `updateCredentialReference`: thay secret reference sau token rotation hoặc reauthorization.

Không để business service truy cập bảng installation rồi tự chọn token bằng cách lấy cột đầu tiên. Mọi thao tác chọn credential nên đi qua resolver để policy, scope check và audit được áp dụng nhất quán.

## Token rotation, reauthorization và thu hồi installation

Installation không phải dữ liệu bất biến. Admin có thể gỡ app, thu hồi token, thay đổi scope hoặc cài lại app. Hệ thống cần cập nhật trạng thái để ngăn dùng credential cũ.

### Token rotation

Nếu Slack app bật token rotation, access token có thời hạn và cần refresh theo cơ chế OAuth của Slack. Lưu `expires_at`, refresh token reference và trạng thái refresh. Việc refresh phải được đồng bộ để nhiều worker không cùng dùng một refresh token một cách cạnh tranh; cập nhật credential mới một cách nguyên tử sau khi refresh thành công.

Không giả định mọi bot token đều có cùng thời hạn hoặc mọi installation đều bật token rotation. Dựa vào metadata OAuth response và cấu hình app thực tế.

### Reauthorization và thay đổi scope

Khi thêm scope, người quản trị có thể cần authorize lại hoặc reinstall app để cấp quyền mới. Sau callback, cập nhật scope theo response mới và thay credential reference nếu token thay đổi. Không tự cộng scope mới vào danh sách cũ nếu Slack chưa thực sự cấp quyền đó.

Nếu token bị `invalid_auth`, `token_revoked` hoặc lỗi tương đương, đánh dấu installation cần reauthorization và ngừng retry vô hạn. Cảnh báo vận hành nên chỉ rõ workspace/enterprise và app ID nhưng không hiển thị token.

### Gỡ app hoặc thu hồi quyền

Khi nhận event uninstall hoặc tín hiệu revoke phù hợp, đánh dấu installation `REVOKED`, vô hiệu hóa credential reference và ngăn resolver chọn nó. Xử lý secret trong vault theo chính sách xóa/retention; không chỉ xóa record database rồi để credential hoạt động mà không có kiểm soát.

Các delivery đang chờ cần được đánh giá lại. Không tự chuyển chúng sang token của workspace khác; yêu cầu admin cài lại app hoặc phê duyệt destination khác.

## Bảo mật installation và dữ liệu multi-tenant

Installation store chứa dữ liệu có thể mở rộng quyền của ứng dụng trên Slack. Bảo vệ nó như một kho credential và authorization metadata.

Các nguyên tắc:

- Mã hóa bot token, user token, refresh token và webhook URL trong secret manager.
- Chỉ lưu secret reference trong database nghiệp vụ.
- Phân quyền truy cập theo service identity; admin UI không hiển thị secret plaintext.
- Audit OAuth install, reauthorization, scope change, token refresh và revoke.
- Kiểm tra `app_id`, `team_id`, `enterprise_id` và installation type trước khi gửi.
- Không dùng một tenant mapping để truy cập installation của tenant khác.
- Không ghi access token, refresh token, webhook URL hoặc authorization header vào log.
- Giới hạn các endpoint quản trị installation; callback OAuth phải kiểm tra state và redirect URI cố định.
- Có backup/restore an toàn cho metadata và quy trình phục hồi secret reference.

Workspace ID và Enterprise ID không phải token, nhưng vẫn là định danh nội bộ. Không đưa chúng vào log/metric cardinality cao nếu không cần thiết. Nếu cần support trace, dùng ID đã chuẩn hóa hoặc correlation ID.

## Kiểm thử Installation Store và chọn token

Unit test và integration test cần kiểm tra cả việc lưu lẫn resolver, đặc biệt khi nhiều workspace cùng thuộc một enterprise.

| Kịch bản | Kết quả mong đợi |
|---|---|
| OAuth cài app vào workspace A | Lưu `app_id`, `team_id=A`, loại `WORKSPACE` và secret reference tương ứng |
| Cài cùng app vào workspace B | Tạo record riêng, không ghi đè workspace A |
| Cài app ở cấp enterprise | Lưu `enterprise_id`, `is_enterprise_install=true` và context theo response |
| Enterprise có nhiều workspace | Mỗi workspace installation vẫn phân biệt; không dùng enterprise ID làm khóa duy nhất cho tất cả |
| Cùng enterprise có workspace install và enterprise install | Resolver chọn theo policy, không chọn tùy tiện |
| OAuth response thiếu `team` trong enterprise context | Lưu enterprise install hợp lệ nếu response có dữ liệu cần thiết; không tự tạo team ID |
| `team_id` và `enterprise_id` thuộc context không khớp | Từ chối hoặc đưa vào xử lý cấu hình cần xác minh |
| Token của workspace A được yêu cầu cho channel B | Chặn trước khi gọi Slack nếu workspace mismatch |
| Bot token và user token cùng tồn tại | Resolver chọn đúng principal type theo method/policy |
| Scope không đủ | Không đánh dấu installation có quyền; yêu cầu reauthorization hoặc sửa scope |
| Token rotation thành công | Cập nhật secret reference và expiry an toàn, không ghi token vào log |
| App bị uninstall/revoke | Installation chuyển `REVOKED`; resolver không trả credential đó |
| OAuth callback có state sai/hết hạn | Từ chối callback, không lưu installation |
| Secret manager ghi thành công nhưng DB lỗi | Có quy trình xử lý credential mồ côi; installation không bị đánh dấu ACTIVE sai |

Với integration test, dùng Slack app và workspace staging riêng. Kiểm tra OAuth v2 response thực tế cho cả workspace install và enterprise install nếu tổ chức có Enterprise Grid. Không giả định mọi field luôn hiện diện giống nhau ở mọi loại cài đặt.

## Checklist trước khi phát hành

- [ ] Installation được phân loại rõ `WORKSPACE` hoặc `ENTERPRISE`.
- [ ] Lưu `app_id`, `team_id`, `enterprise_id` và `is_enterprise_install` theo response thực tế.
- [ ] Workspace installation có key theo workspace; enterprise installation có key theo enterprise.
- [ ] Không dùng riêng `enterprise_id` làm unique key cho mọi installation.
- [ ] Bot token, user token, refresh token và webhook URL được tách loại và lưu trong secret manager.
- [ ] Database chỉ lưu secret reference, không lưu plaintext credential.
- [ ] OAuth `state` ngẫu nhiên, một lần, có thời hạn và được xác minh ở callback.
- [ ] Installation chỉ ACTIVE sau khi OAuth exchange và lưu secret thành công.
- [ ] Resolver nhận app/workspace/enterprise context và áp dụng policy rõ ràng.
- [ ] Không fallback sang installation khác nếu method hoặc quyền chưa được xác minh.
- [ ] Kiểm tra scope, membership, destination và trạng thái installation trước khi gửi.
- [ ] Có quy trình token rotation, reauthorization và uninstall/revoke.
- [ ] Delivery lưu riêng event source context và destination context.
- [ ] Có audit cho cài đặt, thay đổi scope, refresh và thu hồi.
- [ ] Kiểm thử nhiều workspace trong cùng enterprise và các trường hợp mismatch.

## Kết luận

Installation store phải giữ đúng ngữ cảnh mà Slack app được cài: workspace installation gắn với `team_id`, còn enterprise installation gắn với `enterprise_id` và `is_enterprise_install`. Một enterprise có thể chứa nhiều workspace, nên không dùng enterprise ID làm khóa duy nhất cho mọi record. Sau OAuth v2, lưu app/workspace/enterprise identity, bot/user identity và scope; đưa token cùng webhook URL vào secret manager và chỉ giữ reference trong database. Khi gửi thông báo, resolver phải chọn installation theo app, destination và policy rõ ràng, kiểm tra trạng thái, scope và membership trước khi gọi API. Thiết kế này giúp ứng dụng Java/Spring hỗ trợ nhiều workspace hoặc Enterprise Grid mà không trộn credential, quyền và đích gửi.
