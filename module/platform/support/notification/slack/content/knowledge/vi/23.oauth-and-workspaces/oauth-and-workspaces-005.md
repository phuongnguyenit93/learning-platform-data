# Phân tách cấu hình, hạn mức và dữ liệu giữa các tenant

Một ứng dụng Slack có thể được cài đặt trong nhiều workspace. Mỗi workspace có bot token, scopes, channel, cấu hình định tuyến và hạn mức API riêng. Nếu ứng dụng Java/Spring dùng một token global, một cấu hình channel global hoặc một hàng đợi không mang thông tin tenant, thông báo có thể đi nhầm workspace, dữ liệu của khách hàng có thể bị truy cập chéo và một tenant gửi quá nhiều request có thể làm chậm các tenant khác.

Với SUPPORT_NOTIFICATION_SLACK, hãy coi Slack installation là ranh giới credential và workspace là ngữ cảnh gửi. Ánh xạ chúng vào tenant nội bộ theo một chính sách rõ ràng; lưu cấu hình, dữ liệu nghiệp vụ, trạng thái delivery và quota theo tenant; resolve token đúng installation ngay tại thời điểm gửi. Các thành phần dùng chung như signing secret hoặc app-level token phải được phân biệt với credential thuộc từng installation.

## 1. Xác định ranh giới tenant

Trước khi thiết kế bảng hoặc cache, cần định nghĩa tenant của sản phẩm là gì. Trong một SaaS, tenant thường là khách hàng hoặc tổ chức sử dụng ứng dụng. Slack workspace là tài nguyên bên ngoài mà tenant cài đặt ứng dụng. Hai khái niệm này có thể trùng nhau nhưng không bắt buộc.

Ví dụ:

- Một khách hàng chỉ cài ứng dụng vào một Slack workspace: một tenant nội bộ ánh xạ tới một workspace.
- Một khách hàng có nhiều workspace theo phòng ban hoặc môi trường: một tenant nội bộ có thể có nhiều Slack installations.
- Mỗi workspace thuộc một khách hàng độc lập: mỗi workspace có thể được ánh xạ tới một tenant riêng.
- Một ứng dụng được cài đặt ở cấp Enterprise Grid: installation có thể bao phủ nhiều workspace; cần ánh xạ enterprise và workspace theo chính sách sản phẩm.

Không dùng tên workspace làm khóa tenant. Tên có thể thay đổi và không phải định danh duy nhất. Slack cung cấp các định danh như team_id và enterprise_id; ứng dụng cũng nên có tenant_id nội bộ ổn định.

| Định danh | Chủ sở hữu | Vai trò |
|---|---|---|
| tenant_id | Ứng dụng của bạn | Ranh giới dữ liệu và cấu hình khách hàng |
| team_id | Slack | Định danh workspace |
| enterprise_id | Slack | Định danh tổ chức Enterprise Grid nếu có |
| installation_id | Ứng dụng của bạn | Định danh bản cài đặt/credential đã lưu |
| user_id | Slack | Người cài đặt hoặc người thao tác, tùy payload |

team_id có thể không xuất hiện trong một số ngữ cảnh cài đặt cấp enterprise. Đừng giả định mọi installation luôn có cả team_id và enterprise_id. Hãy lưu loại installation và mapping workspace được bao phủ, thay vì ép mọi trường hợp vào một khóa workspace duy nhất.

## 2. Phân biệt credential cấp ứng dụng và credential cấp installation

Không phải mọi secret Slack đều thuộc một tenant. Cần phân loại trước khi lưu:

| Credential | Phạm vi | Cách quản lý |
|---|---|---|
| Signing secret | Slack app | Lưu trong secret manager; dùng xác minh request HTTP gửi tới app |
| App-level token (xapp-...) | Slack app / Socket Mode connection | Lưu bảo mật; dùng mở Socket Mode connection với scope phù hợp |
| Bot token (xoxb-...) | Installation/workspace hoặc enterprise install | Lưu riêng cho installation, mã hóa khi lưu |
| User token (xoxp-...) nếu ứng dụng yêu cầu | User authorization trong installation | Lưu riêng theo installation và user, giới hạn scope |
| Refresh token | Token grant có rotation | Mã hóa; thay thế atomically sau mỗi lần refresh thành công |
| Incoming Webhook URL | Installation và channel đích | Lưu như credential riêng, mã hóa và không log |
| response_url | Một interaction cụ thể | Credential ngắn hạn; chỉ lưu tạm nếu cần xử lý async |

Signing secret không được chọn theo team_id như bot token. App-level token của Socket Mode cũng không phải bot token dùng để gọi chat.postMessage. Không lưu các loại token vào cùng một trường chung mà không có loại credential, owner và vòng đời rõ ràng.

Chỉ xin scopes cần cho tính năng thực tế. Lưu danh sách scopes đã được Slack cấp cùng installation để có thể giải thích lỗi missing_scope và phát hiện thay đổi quyền sau khi người quản trị cài đặt lại ứng dụng.

## 3. Mô hình lưu installation và tenant mapping

Một mô hình tối thiểu có thể tách tenant, Slack installation và workspace mapping:

~~~sql
CREATE TABLE tenant (
    tenant_id       UUID PRIMARY KEY,
    display_name    VARCHAR(200) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    created_at      TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE slack_installation (
    installation_id        UUID PRIMARY KEY,
    tenant_id              UUID NOT NULL REFERENCES tenant(tenant_id),
    enterprise_id          VARCHAR(40),
    team_id                VARCHAR(40),
    is_enterprise_install  BOOLEAN NOT NULL DEFAULT FALSE,
    bot_token_ciphertext   TEXT,
    bot_refresh_ciphertext TEXT,
    bot_expires_at         TIMESTAMP WITH TIME ZONE,
    bot_scopes             TEXT NOT NULL,
    status                 VARCHAR(30) NOT NULL,
    installed_at           TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at             TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE slack_installation_workspace (
    installation_id UUID NOT NULL
        REFERENCES slack_installation(installation_id),
    team_id          VARCHAR(40) NOT NULL,
    PRIMARY KEY (installation_id, team_id)
);
~~~

Đây là ví dụ PostgreSQL; kiểu dữ liệu, unique index và quan hệ cần điều chỉnh theo cách ứng dụng xử lý workspace install hoặc enterprise install. Nếu sản phẩm quy định mỗi workspace chỉ thuộc một tenant, thêm unique constraint tương ứng cho mapping team_id. Nếu một enterprise installation bao phủ nhiều workspace, lưu mapping từng workspace được phép định tuyến. Không suy ra workspace được phép chỉ từ enterprise_id.

Không nhất thiết phải lưu token trong bảng này dưới dạng rõ. Các cột có hậu tố ciphertext chỉ biểu thị dữ liệu đã mã hóa; khóa mã hóa nên nằm trong KMS/secret manager và có thể xoay độc lập. Có thể lưu secret reference thay cho ciphertext nếu hệ thống quản lý credential tập trung.

### Những gì nên được tách theo tenant

- Cấu hình channel đích, thread policy và loại cảnh báo được bật.
- Quy tắc định tuyến theo service, môi trường, severity hoặc team.
- Installation và token được dùng để gửi.
- Hàng đợi, outbox record, attempt count và trạng thái delivery.
- Idempotency key trong phạm vi tenant.
- Dữ liệu nghiệp vụ, lịch sử thông báo và message reference.
- Quota nội bộ, giới hạn số job và cấu hình retry.
- Cache của cấu hình và dữ liệu workspace.

Các giá trị dùng chung ở cấp ứng dụng như signing secret, schema message và template mặc định có thể dùng chung. Khi tenant override template hoặc routing rule, lưu override theo tenant và xác định thứ tự áp dụng rõ ràng.

## 4. Quy trình OAuth và gắn installation với đúng tenant

Luồng cài đặt OAuth phải bảo đảm callback được liên kết với tenant mà người quản trị có quyền cài ứng dụng. Không lấy tenant_id từ query string rồi tin trực tiếp.

Một luồng thường gồm:

1. Người quản trị đã đăng nhập vào ứng dụng nội bộ và chọn tenant được phép quản lý.
2. Backend tạo state ngẫu nhiên, gắn với phiên đăng nhập và tenant context; lưu thời hạn ngắn.
3. Redirect người quản trị tới Slack OAuth authorization với redirect URI đã đăng ký và scopes cần thiết.
4. Slack redirect về callback kèm authorization code và state.
5. Backend xác minh state, phiên người dùng và quyền quản trị tenant.
6. Backend đổi code lấy installation/token qua Slack OAuth API.
7. Kiểm tra team_id, enterprise_id, loại installation và scopes trong response.
8. Lưu hoặc cập nhật installation trong transaction ngắn, mã hóa credential và ghi mapping workspace.
9. Khởi tạo cấu hình mặc định cho tenant hoặc yêu cầu người quản trị chọn channel đích.

Không giữ database transaction mở trong lúc gọi OAuth API. Thực hiện exchange và xác thực response trước, sau đó ghi dữ liệu trong transaction. Nếu callback được gửi lại, xử lý idempotently để không tạo hai installation record cho cùng một lần cài đặt.

### Ví dụ service hoàn tất cài đặt

Đoạn code sau dùng interface nội bộ để làm rõ ranh giới trách nhiệm; tên class Slack SDK/OAuth client cụ thể phụ thuộc phiên bản và cách cấu hình Bolt:

~~~java
public class SlackInstallService {
    private final OAuthCodeExchanger oauth;
    private final OAuthStateStore states;
    private final TenantAuthorization tenantAuthorization;
    private final InstallationRepository installations;
    private final CredentialEncryptor encryptor;

    public InstallationId completeInstall(
        String code,
        String state,
        AuthenticatedAdmin admin
    ) {
        OAuthState savedState = states.consumeValid(state);
        tenantAuthorization.requireCanInstall(
            admin.userId(),
            savedState.tenantId()
        );

        SlackOAuthResult result = oauth.exchange(code);
        validateSlackIdentity(result);

        EncryptedCredential botToken =
            encryptor.encrypt(result.botAccessToken());
        EncryptedCredential refreshToken =
            result.botRefreshToken() == null
                ? null
                : encryptor.encrypt(result.botRefreshToken());

        return installations.saveOrUpdate(
            savedState.tenantId(),
            result.enterpriseId(),
            result.teamId(),
            result.isEnterpriseInstall(),
            botToken,
            refreshToken,
            result.botScopes(),
            result.botExpiresAt()
        );
    }

    private void validateSlackIdentity(SlackOAuthResult result) {
        if (result.botAccessToken() == null || result.botAccessToken().isBlank()) {
            throw new IllegalStateException("Slack did not return a bot token");
        }
        if (!result.isEnterpriseInstall()
            && (result.teamId() == null || result.teamId().isBlank())) {
            throw new IllegalStateException("Workspace installation has no team ID");
        }
    }
}
~~~

consumeValid phải kiểm tra state chưa dùng, chưa hết hạn và gắn đúng phiên đăng nhập. validateSlackIdentity là kiểm tra tối thiểu minh họa; cần xác minh tenant có được phép liên kết với workspace/enterprise trả về hay không. Không ghi authorization code hoặc token vào log.

## 5. Resolve Slack client theo installation

Một lỗi phổ biến là tạo MethodsClient một lần bằng bot token của workspace đầu tiên rồi inject singleton đó vào mọi service. Khi tenant B gửi notification, request vẫn dùng token của tenant A.

Hãy resolve installation từ tenant context và workspace đích trước khi gọi Slack:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;

public class SlackMethodsClientResolver {
    private final InstallationRepository installations;
    private final CredentialDecryptor decryptor;

    public SlackMethodsClientResolver(
        InstallationRepository installations,
        CredentialDecryptor decryptor
    ) {
        this.installations = installations;
        this.decryptor = decryptor;
    }

    public MethodsClient forWorkspace(TenantId tenantId, String teamId) {
        SlackInstallation installation = installations
            .findActiveForWorkspace(tenantId, teamId)
            .orElseThrow(() -> new IllegalStateException(
                "No active Slack installation for this tenant/workspace"
            ));

        String botToken = decryptor.decrypt(installation.botTokenCiphertext());
        return Slack.getInstance().methods(botToken);
    }
}
~~~

Slack.getInstance() có thể dùng chung như SDK factory, nhưng MethodsClient phải được tạo bằng token của installation đã resolve. Có thể cache client nếu cache key là installation/token version và cache được vô hiệu hóa khi token refresh, revoke hoặc uninstall. Không cache một client global gắn với một tenant.

Khi gửi message:

~~~java
public void sendIncident(
    TenantId tenantId,
    String teamId,
    String channelId,
    List<LayoutBlock> blocks
) throws Exception {
    MethodsClient methods = clientResolver.forWorkspace(tenantId, teamId);
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Có cảnh báo mới cần kiểm tra.")
        .blocks(blocks)
    );

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }
}
~~~

Trước khi gửi, kiểm tra channel thuộc workspace đã được ánh xạ với tenant và installation. Không nhận channel_id từ request bên ngoài rồi bỏ qua tenant validation. Slack có thể từ chối request sai quyền, nhưng ứng dụng vẫn phải ngăn việc định tuyến nhầm ngay trong domain layer.

## 6. Phân tách cấu hình theo tenant

Không đặt channel đích, severity threshold hoặc routing rule trong biến static/global nếu mỗi tenant có cấu hình khác nhau. Có thể dùng cấu hình mặc định của ứng dụng rồi áp dụng tenant override:

~~~yaml
notifications:
  slack:
    defaults:
      enabled: true
      max-attempts: 5
      request-timeout: 8s
    tenants:
      # Ví dụ minh họa; dữ liệu thực nên được quản lý trong database/config service.
      tenant-a:
        enabled: true
        destinations:
          production: C012ALERTS
      tenant-b:
        enabled: true
        destinations:
          production: C045OPS
~~~

Không lưu bot token hoặc webhook URL trong YAML cấu hình tenant được commit vào repository. Cấu hình tĩnh phù hợp cho default không nhạy cảm; credential và override do người quản trị thay đổi nên lưu trong kho bảo mật/database phù hợp.

Một cấu hình tenant có thể gồm:

| Nhóm | Ví dụ |
|---|---|
| Trạng thái tích hợp | Enabled, paused, uninstall pending |
| Destination | Channel ID theo môi trường hoặc loại sự cố |
| Routing | Severity P1/P2, service owner, giờ trực |
| Message policy | Template version, có dùng thread hay không |
| Retry policy | Max attempts, backoff cap, useful-until |
| Quota nội bộ | Số notification/phút, queue capacity |
| Retention | Thời gian giữ delivery history và payload đã redacted |

Lưu config_version hoặc updated_at để cache có thể phát hiện thay đổi. Khi người quản trị đổi channel, worker cần dùng chính sách rõ ràng: dùng destination snapshot lúc tạo event hay cấu hình hiện tại lúc gửi. Với cảnh báo gắn với một incident và channel đã chọn từ đầu, snapshot thường giúp audit nhất quán; với routing policy động, cần kiểm tra lại trước khi gửi.

## 7. Cách ly dữ liệu ở database

Mọi bảng chứa dữ liệu theo tenant nên có tenant_id hoặc một quan hệ bắt buộc tới bản ghi tenant-scoped. Ví dụ:

~~~sql
CREATE TABLE slack_notification_outbox (
    tenant_id          UUID NOT NULL REFERENCES tenant(tenant_id),
    notification_id    UUID NOT NULL,
    installation_id    UUID NOT NULL
        REFERENCES slack_installation(installation_id),
    team_id            VARCHAR(40) NOT NULL,
    destination_id     VARCHAR(40) NOT NULL,
    idempotency_key    VARCHAR(250) NOT NULL,
    payload             JSONB NOT NULL,
    status              VARCHAR(30) NOT NULL,
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMP WITH TIME ZONE,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_id, notification_id),
    UNIQUE (tenant_id, idempotency_key)
);
~~~

Khóa chính và unique key bao gồm tenant_id để một tenant không vô tình chiếm idempotency key của tenant khác. Ràng buộc foreign key nên bảo đảm installation thuộc cùng tenant; có thể dùng composite foreign key trên tenant_id và installation_id nếu schema định nghĩa unique constraint tương ứng.

Mọi query cần lọc tenant:

~~~sql
SELECT notification_id, status, created_at
FROM slack_notification_outbox
WHERE tenant_id = :trusted_tenant_id
  AND status IN ('PENDING', 'RETRY_WAIT');
~~~

trusted_tenant_id phải đến từ authentication/session hoặc mapping installation đã xác minh, không lấy trực tiếp từ query/body do người gọi tự khai. Tránh các repository method như findById(id) cho dữ liệu nhạy cảm nếu chúng bỏ qua tenant scope; ưu tiên findByTenantIdAndId(tenantId, id).

### Các lớp cách ly khác

- **Cache:** thêm tenant/installation vào cache key, ví dụ tenant:{id}:slack-config:{version}.
- **Object storage:** đặt prefix/bucket hoặc access policy theo tenant; không dùng URL công khai cho log nhạy cảm.
- **Search index:** gắn tenant filter bắt buộc vào mọi query.
- **Background job:** mang tenant_id và installation_id trong job metadata.
- **Audit log:** ghi actor, tenant, installation, destination và action; không ghi token.
- **Metrics/traces:** gắn tenant context theo cách kiểm soát cardinality và quyền truy cập.

Row-level security có thể bổ sung lớp phòng vệ cho database hỗ trợ, nhưng không thay thế tenant scoping trong ứng dụng. Nếu dùng connection pool, phải reset session variable/tenant context giữa các request để tránh rò rỉ context từ connection trước.

## 8. Truyền tenant context qua request và worker

Trong HTTP request, tenant context thường được xác định sau khi xác thực người dùng hoặc xác minh Slack installation. Khi chuyển tác vụ sang executor/queue, không giả định ThreadLocal sẽ tự truyền an toàn sang thread khác.

Hãy đưa tenant context thành dữ liệu tường minh:

~~~java
public record SlackDeliveryCommand(
    TenantId tenantId,
    InstallationId installationId,
    String teamId,
    String destinationId,
    UUID notificationId
) {}
~~~

Worker dùng command để resolve lại installation đang active, kiểm tra mapping tenant/workspace và gửi. Không đưa raw bot token vào message queue. Nếu installation bị uninstall sau khi job được enqueue, worker phải phát hiện trạng thái inactive và dừng delivery.

Nếu ứng dụng vẫn dùng TenantContextHolder dựa trên ThreadLocal, luôn đặt context trong try/finally, xóa sau khi xử lý và không coi nó là nguồn dữ liệu duy nhất. Với async execution, truyền tenant ID qua command rồi dựng context mới ở worker.

## 9. Cô lập rate limit và quota

Rate limit Slack và quota nội bộ của sản phẩm là hai lớp khác nhau:

- **Slack rate limit:** giới hạn do Slack áp dụng cho API method/installation/workspace theo chính sách của Slack. Mức cụ thể thay đổi theo method và chính sách hiện hành.
- **Quota nội bộ:** giới hạn do ứng dụng đặt để công bằng tài nguyên, tránh một tenant chiếm hết worker hoặc tạo quá nhiều notification.

Không hardcode một con số rate limit cho mọi method. Khi nhận HTTP 429, tôn trọng header Retry-After. Worker cần lưu thời điểm retry cho đúng tenant và method liên quan.

Một khóa điều phối rate limit tối thiểu nên chứa workspace/installation và method:

~~~text
rate-limit:{team_id}:{api_method}
~~~

Nếu có enterprise installation bao phủ nhiều workspace, vẫn cần phân biệt phạm vi mà Slack thực sự áp dụng cho method đó. Dùng team_id hoặc installation key phù hợp với ngữ cảnh request; không gom tất cả workspace vào một bucket duy nhất nếu Slack giới hạn riêng theo workspace.

### Không để một tenant chặn tất cả tenant khác

Giả sử workspace A bị HTTP 429 khi gọi chat.postMessage, còn workspace B vẫn gửi bình thường. Nếu ứng dụng dùng một global sleep hoặc một hàng đợi duy nhất bị pause toàn bộ, lỗi của A sẽ làm B bị chậm không cần thiết.

Thiết kế nên có:

- Rate limiter/bucket riêng theo tenant hoặc workspace và method.
- next_attempt_at riêng cho từng delivery.
- Worker chọn job đủ điều kiện từ nhiều tenant, tránh một tenant lấp đầy batch.
- Giới hạn số job đang chạy đồng thời cho từng tenant.
- Backoff có jitter trong phạm vi Retry-After cho phép.
- Dead-letter và alert theo tenant để một cấu hình lỗi không làm backlog vô hạn.

Ví dụ, khi A nhận 429, chỉ đặt thời điểm retry cho bucket A/method tương ứng. Worker vẫn có thể xử lý job hợp lệ của B. Nếu Slack hoặc hạ tầng trả về giới hạn toàn app, áp dụng thêm bucket cấp app nhưng vẫn giữ fairness cấp tenant.

### Quota nội bộ minh họa

| Quota | Mục đích | Cách áp dụng |
|---|---|---|
| Notification/phút/tenant | Giới hạn lượng message do tenant tạo | Token bucket theo tenant |
| Concurrent deliveries/tenant | Ngăn một tenant chiếm hết worker | Semaphore hoặc scheduler quota |
| Queue capacity/tenant | Giới hạn backlog của một tenant | Từ chối, coalesce hoặc cảnh báo theo policy |
| Retry budget/tenant | Ngăn retry storm | Giới hạn số lần và tổng thời gian retry |
| Max payload size | Bảo vệ bộ nhớ và giới hạn Slack | Validate trước khi enqueue/gửi |

Khi quota nội bộ bị vượt, phản hồi lỗi hoặc trạng thái throttled theo hợp đồng sản phẩm; không giả lập Slack HTTP 429 nếu đó là quyết định quota của chính ứng dụng. Phân biệt TENANT_QUOTA_EXCEEDED với slack_rate_limited trong log và metric.

## 10. OAuth token rotation và cập nhật credential an toàn

Nếu ứng dụng bật token rotation, access token có thời hạn và cần refresh bằng refresh token. Hãy lưu thời điểm hết hạn do Slack trả về, không tự giả định mọi token có cùng vòng đời.

Luồng refresh:

1. Worker hoặc client resolver phát hiện access token sắp hết hạn.
2. Acquire lock theo installation_id để chỉ một luồng refresh installation đó.
3. Đọc refresh token đã giải mã trong phạm vi ngắn.
4. Gọi OAuth token endpoint bên ngoài database transaction.
5. Mã hóa access token và refresh token mới.
6. Cập nhật cả hai token, expiry và token version atomically.
7. Vô hiệu hóa cache client cũ.
8. Retry request gửi Slack chỉ khi lỗi xác thực cho biết token hết hạn và thao tác có thể retry an toàn.

Refresh token có thể được xoay sau mỗi lần refresh. Nếu hai worker cùng refresh một installation, worker đến sau có thể dùng refresh token cũ đã bị thay thế. Dùng distributed lock hoặc optimistic version check theo installation, và cập nhật cặp token mới trong một transaction duy nhất.

Không refresh token của workspace A để phục vụ workspace B. Không lưu token plaintext trong outbox, log, exception message hoặc metric label. Khi token bị revoke, đánh dấu installation cần reauthorization thay vì retry vô hạn.

## 11. Uninstall, revoke và thay đổi quyền

Tenant isolation cần được giữ cả khi Slack app bị gỡ khỏi workspace:

- Nhận và xử lý event uninstall/revocation theo cấu hình Slack app và loại installation.
- Đánh dấu installation inactive/revoked trong database.
- Dừng các job chưa gửi dùng installation đó hoặc chuyển chúng sang trạng thái cần cấu hình lại.
- Xóa/vô hiệu hóa cache client và token plaintext trong bộ nhớ theo chính sách.
- Không tự chuyển job sang token của tenant khác.
- Giữ audit record đã redacted để biết thời điểm gỡ cài đặt và số delivery bị ảnh hưởng.
- Khi cài lại, tạo hoặc cập nhật installation theo chính sách; kiểm tra scopes và destination trước khi bật gửi.

Nếu một enterprise installation bị gỡ, xác định chính xác phạm vi workspace bị ảnh hưởng. Không vô hiệu hóa tất cả tenant thuộc cùng enterprise nếu sự kiện chỉ liên quan một workspace cụ thể.

## 12. Cấu hình và cache an toàn

Cache có thể cải thiện hiệu năng resolve cấu hình và installation, nhưng cache key phải bao gồm ranh giới tenant:

~~~text
tenant:{tenant_id}:slack-installation:{installation_id}:token-version:{version}
tenant:{tenant_id}:slack-routing:{config_version}
tenant:{tenant_id}:slack-quota
~~~

Các nguyên tắc:

- Không cache bot token plaintext lâu hơn cần thiết.
- Nếu cache MethodsClient, key phải gắn với installation và token version.
- Khi refresh, revoke, uninstall hoặc đổi scopes, invalidate client/cache tương ứng.
- Khi đổi channel routing, tăng config version hoặc publish invalidation event.
- Không dùng key chỉ có team_id nếu một tenant có thể có nhiều installation hoặc nhiều loại credential.
- Có TTL hợp lý và quyền truy cập cache phù hợp với độ nhạy dữ liệu.

Một lỗi cache nguy hiểm là dùng key slack:client cho toàn ứng dụng. Client của tenant A có thể bị tái sử dụng cho tenant B. Test phải xác nhận cache lookup của hai tenant không trả cùng credential/client khi installation khác nhau.

## 13. Logging, metrics và vận hành theo tenant

Log và metric nên giúp điều tra sự cố của một tenant mà không làm lộ dữ liệu của tenant khác.

Trường log hữu ích:

- tenant_id nội bộ và installation_id.
- team_id hoặc enterprise_id phù hợp với request.
- notification_id, event_id, API method và destination key.
- Attempt count, HTTP status, Slack error code và Retry-After.
- Config version, token version và trạng thái installation.

Không ghi access token, refresh token, signing secret, app-level token, Incoming Webhook URL hoặc response_url. Không ghi payload đầy đủ nếu có thông tin khách hàng. Nếu cần chẩn đoán payload, lưu bản đã redacted trong kho có kiểm soát truy cập.

Metric có thể theo dõi:

| Metric | Phân tích |
|---|---|
| slack_delivery_total theo outcome | Tỷ lệ thành công/thất bại theo tenant hoặc workspace |
| slack_rate_limited_total theo method | Tenant nào thường xuyên gặp 429 |
| slack_outbox_pending | Backlog của từng tenant |
| slack_oldest_pending_age | Job chờ lâu nhất |
| slack_token_refresh_failure_total | Installation cần reauthorization |
| slack_installation_inactive_total | Job đang trỏ tới installation đã gỡ |
| slack_tenant_quota_rejected_total | Quota nội bộ bị vượt |

Tránh tạo metric label có cardinality không kiểm soát nếu số tenant rất lớn. Có thể dùng log/tracing để tra cứu tenant cụ thể, còn metric tổng hợp theo nhóm hoặc top-N tenant. Dashboard và log explorer cũng phải có authorization để người quản trị tenant A không xem dữ liệu tenant B.

## 14. Kiểm thử cách ly tenant

Kiểm thử đa tenant phải chủ động chứng minh dữ liệu, token và quota không bị dùng chéo:

1. **OAuth install A và B:** callback của tenant A lưu đúng team/token A; tenant B lưu đúng team/token B.
2. **Tenant mapping:** team ID không thuộc tenant hiện tại bị từ chối trước khi đọc hoặc gửi dữ liệu.
3. **Client resolver:** gửi cho A dùng token A; gửi cho B dùng token B.
4. **Channel routing:** channel của B không được chấp nhận trong context tenant A.
5. **Database query:** repository luôn lọc tenant_id; ID record của tenant B không thể đọc từ tenant A.
6. **Unique key:** cùng idempotency key ở hai tenant không xung đột nếu nghiệp vụ cho phép hai delivery riêng.
7. **Cache:** config/client của A không được trả cho B.
8. **Async worker:** command giữ đúng tenant và installation qua queue; không dựa vào ThreadLocal cũ.
9. **Rate limit:** HTTP 429 của A không pause bucket của B.
10. **Quota:** A vượt quota không làm B bị từ chối nếu B còn quota.
11. **Token rotation:** refresh token A chỉ cập nhật installation A; concurrent refresh không ghi đè token mới.
12. **Uninstall:** gỡ installation A dừng job A nhưng không ảnh hưởng B.
13. **Enterprise install:** workspace được bao phủ phải nằm trong mapping được phép; workspace ngoài mapping bị từ chối.
14. **Secret redaction:** token, refresh token, webhook URL và response URL không xuất hiện trong log.
15. **Authorization dashboard:** quản trị viên A không xem được installation, delivery history hoặc metric chi tiết của B.

Nên có integration test với ít nhất hai workspace thử nghiệm và hai bộ credential riêng. Unit test mock Slack client chỉ xác nhận code truyền đúng token; nó không thay thế kiểm tra database scope, cache key và quyền truy cập end-to-end.

## 15. Checklist trước khi bật nhiều workspace

- Đã định nghĩa tenant nội bộ và cách ánh xạ workspace/enterprise install.
- Mọi installation có ID riêng, trạng thái riêng và scopes được lưu lại.
- Bot/user token và refresh token được mã hóa hoặc lưu bằng secret reference.
- Signing secret và app-level token được quản lý theo đúng phạm vi app.
- OAuth state gắn với phiên quản trị và tenant được phép cài đặt.
- Callback xác minh team_id, enterprise_id và loại installation trước khi lưu.
- Mỗi Web API client được resolve từ đúng installation; không dùng token global.
- Channel, routing rule, template override và quota được phân tách theo tenant.
- Mọi query/cache/object key/outbox record có tenant context.
- Async worker nhận tenant/installation ID tường minh, không mang raw token trong queue.
- Rate limit và retry bucket tách theo workspace/method; tôn trọng Retry-After.
- Quota nội bộ có trạng thái/error code riêng, không nhầm với Slack 429.
- Token rotation được khóa theo installation và cập nhật token pair atomically.
- Uninstall/revoke vô hiệu hóa đúng installation và các job liên quan.
- Có test chứng minh tenant A không đọc, gửi hoặc tiêu thụ quota của tenant B.
- Log, metric và dashboard không làm lộ credential hoặc dữ liệu chéo tenant.

Phân tách tenant trong tích hợp Slack bắt đầu từ việc xác định đúng ranh giới giữa khách hàng nội bộ, workspace và installation. Từ đó, lưu credential theo installation, cấu hình và dữ liệu theo tenant, resolve Web API client theo workspace đích, và điều phối rate limit/quota riêng. Khi OAuth, cache, database, queue và worker đều mang tenant context tường minh, ứng dụng Java/Spring có thể phục vụ nhiều workspace mà không gửi nhầm thông báo hoặc để một tenant ảnh hưởng tới tenant khác.
