# Thay đổi scopes, cài đặt lại và cập nhật token tương ứng

Khi ứng dụng Slack cần thêm quyền để đọc event, gửi message hoặc truy cập một loại conversation mới, chỉ sửa danh sách scope trong source code là chưa đủ. Workspace đã cài ứng dụng cần cấp quyền mới thông qua quy trình OAuth/ủy quyền lại phù hợp. Sau khi người quản trị chấp thuận, backend phải xác minh installation, lưu đúng token và danh sách scope Slack thực sự cấp, rồi cập nhật client và worker đang dùng credential đó.

Với SUPPORT_NOTIFICATION_SLACK trên Java/Spring, cần phân biệt **thay đổi scope và cài đặt lại** với **refresh token rotation**. Reauthorization/reinstall là luồng xin hoặc cập nhật quyền mà người quản trị cần chấp thuận; refresh token chỉ đổi access token hết hạn trong phạm vi grant đã có. Không thể dùng refresh token để tự thêm scope mà workspace chưa cấp.

## 1. Khi nào cần thay đổi scopes?

Scope là quyền Slack cấp cho app hoặc user token. Scope cần thiết phụ thuộc API method, loại token và tính năng ứng dụng sử dụng. Ví dụ:

| Nhu cầu | Scope thường cần xem xét | Lưu ý |
|---|---|---|
| Gửi message bằng bot token | chat:write | Chỉ cấp quyền gửi khi tính năng cần |
| Gửi vào public channel mà bot chưa tham gia | chat:write.public trong trường hợp phù hợp | Vẫn cần kiểm tra chính sách channel và quyền của app |
| Đọc message trong public channel | channels:history | Chỉ xin nếu ứng dụng thực sự cần đọc nội dung |
| Đọc message trong private channel | groups:history | Bot phải có quyền truy cập conversation |
| Nhận mention của app | app_mentions:read | Cần cấu hình Events API subscription tương ứng |
| Đọc dữ liệu user thay mặt người dùng | User scope phù hợp | User token và bot token có grant riêng |

Tên scope ở đây là ví dụ cho các nhu cầu thường gặp, không phải danh sách đầy đủ. Đối chiếu tài liệu của method và loại token cụ thể trước khi yêu cầu quyền. Đừng xin một scope rộng chỉ để tránh phải xử lý một lỗi cấu hình.

Có thể cần thay đổi quyền khi:

- Thêm tính năng mới dùng Slack API method chưa được cấp scope.
- Chuyển từ chỉ gửi message sang đọc event hoặc lịch sử conversation.
- Thêm Events API subscription yêu cầu quyền mới.
- Bật tương tác hoặc chức năng cần user token thay vì bot token.
- Người quản trị thu hẹp quyền hoặc cài lại app sau khi thay đổi cấu hình.
- Slack trả missing_scope cho một method dù token vẫn còn hiệu lực.

Scope là một phần của authorization grant đã được Slack chấp thuận. Thay đổi danh sách trong source code, environment variable hoặc manifest của ứng dụng không tự cập nhật token đang được lưu.

## 2. Phân biệt bot scopes, user scopes và event subscriptions

Slack OAuth v2 tách quyền cho bot token và user token:

- Tham số scope trong authorization request dùng để yêu cầu bot scopes.
- Tham số user_scope dùng để yêu cầu user scopes nếu ứng dụng có chức năng cần user token.
- scope và authed_user.scope trong response OAuth cho biết các quyền tương ứng Slack trả về.

Không đưa user scopes vào danh sách bot scopes hoặc ngược lại. Nếu ứng dụng chỉ gửi thông báo bằng bot token, không xin user scopes chỉ vì chúng xuất hiện trong ví dụ OAuth của một tính năng khác.

Event subscription cũng là cấu hình riêng trong Slack app. Muốn nhận event, cần cấu hình loại event trong Event Subscriptions và bảo đảm app có scope cần thiết. Chỉ thêm scope mà không subscribe event thì Slack không tự gửi event đó; subscribe event nhưng thiếu quyền cũng có thể khiến luồng hoạt động không đúng.

| Thành phần | Vai trò | Cần kiểm tra khi thay đổi |
|---|---|---|
| Bot scopes | Quyền của bot token | scope được yêu cầu và scope Slack trả về |
| User scopes | Quyền của user token | user_scope, authed_user.scope và user token |
| Event subscriptions | Loại event Slack gửi tới app | Danh sách event, request URL/Socket Mode và scope tương ứng |
| Interactivity settings | Cho phép button, modal, shortcut gửi payload | Request URL hoặc Socket Mode và callback handler |
| App manifest | Khai báo cấu hình app có thể quản lý bằng file | Manifest đã deploy và cấu hình thực tế trên Slack |

## 3. Reauthorization/reinstall khác refresh token rotation

Hai quy trình này có mục đích khác nhau:

| Tiêu chí | Reauthorization / cài đặt lại | Refresh token rotation |
|---|---|---|
| Mục tiêu | Xin người quản trị chấp thuận quyền hoặc cập nhật installation | Đổi access token sắp hết hạn |
| Có thể cấp scope mới? | Có, nếu người quản trị chấp thuận scope được yêu cầu | Không |
| Cần authorization code? | Có trong OAuth authorization flow | Không; dùng refresh token |
| Cần người quản trị tương tác? | Thường có khi quyền cần được cấp/chấp thuận lại | Không, worker có thể tự refresh |
| Kết quả cần lưu | Installation/token và grant mới Slack trả về | Access token, refresh token mới và expiry |
| Lỗi thường gặp | invalid_code, state không hợp lệ, admin không chấp thuận, thiếu scope | Refresh token hết hạn/revoke, token cũ đã bị xoay |

Không dùng refresh token để khắc phục missing_scope khi scope chưa được cấp. Ngược lại, không bắt người quản trị cài lại app chỉ vì access token sắp hết hạn nếu token rotation đang hoạt động bình thường.

## 4. Chuẩn bị trước khi yêu cầu quyền mới

Trước khi mở OAuth flow, cập nhật cấu hình và code để app sẵn sàng dùng quyền mới:

1. Xác định API method hoặc event mới và scope tối thiểu cần thiết.
2. Cập nhật OAuth scopes trong app configuration hoặc manifest.
3. Nếu cần event mới, cập nhật Event Subscriptions và kiểm tra handler tương ứng đã được triển khai.
4. Deploy backend có khả năng xử lý response/payload mới trước khi bật tính năng cho tenant.
5. Cập nhật UI quản trị để giải thích quyền mới và lý do cần quyền đó.
6. Tạo luồng “Cập nhật quyền Slack” để quản trị viên đúng tenant có thể bắt đầu OAuth.
7. Sau khi grant được cập nhật, chỉ bật tính năng mới khi kiểm tra scope thực tế thành công.

Không bật tính năng chỉ dựa vào cấu hình mong muốn. Nếu người quản trị hủy màn hình consent hoặc không cấp đủ quyền, tenant phải tiếp tục ở trạng thái cần cập nhật quyền; các tính năng cũ vẫn có thể hoạt động nếu grant cũ còn hợp lệ.

## 5. Tạo OAuth authorization request có state

Khi quản trị viên chọn cập nhật quyền, backend tạo state ngẫu nhiên, dùng một lần và gắn với:

- Người quản trị đã đăng nhập.
- tenant_id mà người đó được phép quản lý.
- installation_id đang cập nhật.
- Workspace/enterprise dự kiến.
- Scope bot và user cần yêu cầu.
- Thời điểm hết hạn và trạng thái đã sử dụng hay chưa.

Sau đó redirect tới Slack OAuth v2 authorization endpoint. Ví dụ URL logic:

~~~text
https://slack.com/oauth/v2/authorize
  ?client_id=YOUR_CLIENT_ID
  &scope=chat:write,app_mentions:read
  &user_scope=
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fslack%2Foauth%2Fcallback
  &state=RANDOM_ONE_TIME_STATE
~~~

Ví dụ trên minh họa bot scopes; nếu ứng dụng cần user scopes, điền user_scope với danh sách tối thiểu. URL thực tế phải được URL-encode đúng cách. Không đưa bot token, refresh token, signing secret hoặc tenant ID bí mật vào URL.

state chống CSRF và liên kết callback với đúng phiên quản trị. Nó phải được sinh bằng nguồn ngẫu nhiên mật mã, lưu phía server, có TTL ngắn, so sánh an toàn và consume một lần. Không dùng tenant_id làm state hoặc chỉ mã hóa tenant ID rồi xem đó là state an toàn.

## 6. Xử lý OAuth callback và xác minh installation

Slack redirect về callback với authorization code và state. Backend cần:

1. Xác thực người dùng nội bộ vẫn đăng nhập và có quyền quản trị tenant.
2. Tìm state, kiểm tra chưa hết hạn/chưa dùng và consume atomically.
3. Xác nhận state gắn với installation đang cập nhật.
4. Đổi authorization code qua Slack OAuth v2 access endpoint.
5. Kiểm tra response ok, bot token, team/enterprise identity, loại installation và scopes được cấp.
6. So sánh identity Slack trả về với workspace/enterprise mà state dự kiến.
7. Kiểm tra các scope bắt buộc đã thực sự được cấp.
8. Mã hóa credential và cập nhật installation theo transaction.
9. Invalidate cache và chạy health check trước khi bật tính năng mới.

Không giữ database transaction mở trong lúc gọi Slack OAuth endpoint. Code OAuth có thời hạn ngắn và chỉ được sử dụng theo luồng exchange; không retry mù quáng một code sau timeout. Nếu không xác định được exchange đã thành công hay chưa, đối soát trạng thái callback/state và khởi động một authorization flow mới khi cần.

### Kiểm tra identity trước khi lưu

Không tin team_id hoặc enterprise_id từ query string của callback. Dùng identity trong response OAuth sau khi exchange thành công:

- Workspace installation phải khớp team_id đã được state dự kiến.
- Enterprise installation phải khớp enterprise context và mapping workspace mà sản phẩm cho phép.
- Không tự gắn installation mới vào tenant chỉ vì tên workspace giống nhau.
- Nếu response thuộc tenant hoặc workspace khác, dừng callback và ghi audit event đã redacted.

Nếu team_id không có trong response do loại enterprise installation, không tự suy ra một team ID. Xác minh enterprise identity và mapping workspace theo cơ chế cài đặt mà ứng dụng hỗ trợ.

## 7. Đọc scope thực tế Slack trả về

Danh sách scope được yêu cầu không phải bằng chứng scope đã được cấp. Sau oauth.v2.access, kiểm tra các trường scope tương ứng:

- scope: bot scopes được cấp cho bot token.
- authed_user.scope: user scopes được cấp cho user token, nếu response có user authorization.
- authed_user.access_token: user token nếu ứng dụng yêu cầu và Slack trả về.
- access_token: bot access token trong installation response.
- refresh_token và expires_in: thông tin rotation nếu app/token grant đang dùng token rotation.
- team, enterprise và is_enterprise_install: identity/context của installation.

Response có thể khác theo loại installation, token và cấu hình OAuth. Hãy parse theo schema thực tế, chấp nhận trường tùy chọn vắng mặt và kiểm tra token type mà tính năng cần. Không giả định mọi response đều có user token hoặc refresh token.

Ví dụ hàm kiểm tra scope:

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

public final class SlackScopePolicy {
    private SlackScopePolicy() {}

    public static Set<String> parseScopes(String scopeValue) {
        if (scopeValue == null || scopeValue.isBlank()) {
            return Set.of();
        }
        return Arrays.stream(scopeValue.split(","))
            .map(String::trim)
            .filter(value -> !value.isEmpty())
            .collect(Collectors.toUnmodifiableSet());
    }

    public static Set<String> missing(
        Set<String> required,
        Set<String> granted
    ) {
        return required.stream()
            .filter(scope -> !granted.contains(scope))
            .collect(Collectors.toUnmodifiableSet());
    }
}
~~~

Ví dụ kiểm tra:

~~~java
Set<String> requiredBotScopes = Set.of("chat:write", "app_mentions:read");
Set<String> grantedBotScopes =
    SlackScopePolicy.parseScopes(oauthResponse.scope());

Set<String> missing =
    SlackScopePolicy.missing(requiredBotScopes, grantedBotScopes);

if (!missing.isEmpty()) {
    throw new MissingSlackScopesException(missing);
}
~~~

Đây là validation minh họa cho bot scopes. Với user scopes, đọc trường user authorization riêng và so sánh với danh sách user scope cần thiết. Không gộp hai tập hợp thành một danh sách không phân biệt token owner.

## 8. Cập nhật token và scope một cách nguyên tử

Sau khi OAuth exchange thành công và identity/scope hợp lệ, backend cần cập nhật installation. Một record có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| installation_id | Định danh bản cài đặt nội bộ ổn định |
| tenant_id | Tenant sở hữu installation |
| team_id, enterprise_id | Identity Slack đã xác minh |
| bot_access_token_ciphertext | Bot token đã mã hóa |
| bot_refresh_token_ciphertext | Refresh token đã mã hóa nếu có |
| bot_expires_at | Thời điểm access token hết hạn theo expires_in |
| granted_bot_scopes | Bot scopes Slack thực sự trả về |
| user_access_token_ciphertext | User token đã mã hóa nếu có |
| granted_user_scopes | User scopes Slack thực sự trả về |
| token_version | Phiên bản credential để invalidate cache |
| status | ACTIVE, REAUTH_REQUIRED, SCOPE_MISMATCH hoặc trạng thái tương ứng |

Không thay token đang hoạt động trước khi response mới được xác minh. Quy trình an toàn:

1. Exchange code và validate response ngoài transaction.
2. Mã hóa token mới trong bộ nhớ ứng dụng.
3. Mở transaction ngắn, khóa installation hoặc kiểm tra version.
4. Xác nhận installation vẫn thuộc tenant/workspace dự kiến và chưa bị revoke.
5. Cập nhật token, refresh token, expiry, scopes và token version cùng nhau.
6. Commit transaction.
7. Invalidate cache/client cũ và thông báo cho worker dùng version mới.

Nếu lưu token mới thất bại, giữ trạng thái cũ theo chính sách và không báo đã cập nhật quyền thành công. Nếu scope bắt buộc chưa được cấp, lưu trạng thái SCOPE_MISMATCH hoặc REAUTH_REQUIRED mà không bật tính năng mới.

### Ví dụ service cập nhật installation

Đoạn code dưới đây minh họa ranh giới giữa OAuth client, policy và repository. Các interface là thành phần nội bộ; adapter Slack SDK phải ánh xạ response thực tế của phiên bản đang dùng:

~~~java
public class SlackReauthorizationService {
    private final OAuthCodeExchanger oauth;
    private final OAuthStateStore states;
    private final TenantAuthorization authorization;
    private final InstallationRepository installations;
    private final CredentialEncryptor encryptor;
    private final SlackScopePolicyService scopePolicy;
    private final SlackClientCache clientCache;

    public void complete(
        AuthenticatedAdmin admin,
        String code,
        String state
    ) {
        OAuthState saved = states.consumeValid(state);
        authorization.requireCanManageInstallation(
            admin.userId(),
            saved.tenantId(),
            saved.installationId()
        );

        SlackOAuthResult result = oauth.exchange(code);
        validateExpectedSlackIdentity(saved, result);
        scopePolicy.requireGrantedScopes(result, saved.requestedScopes());

        EncryptedTokenSet tokens = encryptor.encrypt(result.tokenSet());

        installations.replaceCredentialsAtomically(
            saved.tenantId(),
            saved.installationId(),
            saved.expectedInstallationVersion(),
            result.identity(),
            tokens,
            result.grantedScopes(),
            result.expiresAt()
        );

        clientCache.evict(saved.installationId());
    }

    private void validateExpectedSlackIdentity(
        OAuthState state,
        SlackOAuthResult result
    ) {
        if (!state.matchesSlackIdentity(result.identity())) {
            throw new IllegalStateException(
                "Slack OAuth response does not match the expected installation"
            );
        }
    }
}
~~~

replaceCredentialsAtomically nên dùng optimistic locking hoặc row lock để tránh callback cũ ghi đè credential mới hơn. Không truyền token plaintext vào log hoặc exception. Nếu Slack trả về webhook credential mới, cập nhật riêng theo installation và channel đích sau khi xác minh response.

## 9. Token rotation là một luồng riêng

Nếu bật token rotation, access token có thời hạn và Slack trả về expires_in cùng refresh token. Khi access token gần hết hạn, worker hoặc client resolver dùng refresh token để xin access token mới. Đây không phải bước cấp thêm quyền.

Luồng refresh khái quát:

1. Đọc installation đang active và kiểm tra bot_expires_at.
2. Acquire lock theo installation_id để chỉ một worker refresh installation đó.
3. Đọc refresh token hiện tại trong phạm vi ngắn.
4. Gọi OAuth v2 access endpoint với grant_type=refresh_token, client credentials và refresh token.
5. Kiểm tra response thành công và identity/token owner phù hợp.
6. Mã hóa access token mới và refresh token mới.
7. Cập nhật cả hai cùng expiry và token_version trong một transaction.
8. Invalidate client cache và giải phóng lock.

Slack có thể xoay refresh token khi refresh thành công. Vì vậy, không chỉ cập nhật access token rồi giữ refresh token cũ. Nếu hai worker cùng dùng một refresh token, một luồng có thể làm refresh token của luồng còn lại mất hiệu lực. Dùng distributed lock hoặc optimistic version check và chỉ commit token pair thuộc cùng response.

Không hardcode tuổi thọ token. Dùng expires_in trong response để tính expires_at, có khoảng đệm trước khi hết hạn và xử lý trường hợp refresh bị revoke hoặc hết hạn bằng trạng thái cần reauthorization.

### Ví dụ service refresh token

~~~java
public class SlackTokenRefreshService {
    private final InstallationRepository installations;
    private final InstallationLock lock;
    private final SlackOAuthClient oauth;
    private final CredentialDecryptor decryptor;
    private final CredentialEncryptor encryptor;
    private final SlackClientCache clientCache;

    public void refreshIfNeeded(InstallationId installationId) {
        lock.withLock(installationId, () -> {
            SlackInstallation current = installations
                .findActive(installationId)
                .orElseThrow();

            if (!current.needsRefresh()) {
                return;
            }

            String refreshToken =
                decryptor.decrypt(current.refreshTokenCiphertext());
            SlackTokenResponse response = oauth.refresh(refreshToken);

            EncryptedTokenSet nextTokens = encryptor.encrypt(
                response.accessToken(),
                response.refreshToken()
            );

            installations.replaceTokenPair(
                installationId,
                current.tokenVersion(),
                nextTokens,
                response.expiresAt()
            );
            clientCache.evict(installationId);
        });
    }
}
~~~

Ví dụ giả định oauth.refresh đã gọi đúng OAuth endpoint và kiểm tra response. Nếu token version thay đổi trước khi commit, repository phải từ chối ghi đè và service cần đọc lại trạng thái mới. Không retry vô hạn một refresh token đã bị Slack từ chối.

## 10. Xử lý scope bị thiếu sau khi cập nhật

Nếu API vẫn trả missing_scope sau khi quản trị viên hoàn tất reauthorization, kiểm tra theo thứ tự:

1. Method đang gọi yêu cầu scope nào theo tài liệu hiện hành?
2. Request đang dùng bot token hay user token?
3. Scope được lưu thuộc đúng loại token chưa?
4. OAuth response mới có chứa scope đó không?
5. Client resolver có đang dùng token version mới hay cache cũ?
6. Request có dùng đúng workspace/enterprise installation không?
7. Người quản trị có hoàn tất consent và Slack có trả đủ quyền không?
8. Event subscription hoặc cấu hình tương ứng đã được bật chưa?

Không chỉ sửa danh sách scope trong database để làm mất lỗi. Database phải phản ánh grant Slack thực sự trả về. Nếu quyền chưa được cấp, giữ tính năng ở trạng thái disabled hoặc degraded và hướng dẫn quản trị viên thực hiện lại authorization.

## 11. Thu hẹp hoặc thu hồi scope không còn cần

Bỏ một scope khỏi manifest hoặc danh sách yêu cầu mới không tự chứng minh token cũ đã mất quyền đó. Việc thu hẹp quyền phải được thực hiện qua quy trình quản lý app/installation phù hợp của Slack và được xác minh bằng grant/token thực tế.

Các bước an toàn:

- Xác định scope không còn được dùng và loại bỏ khỏi cấu hình yêu cầu mới.
- Kiểm tra code, event subscription và method nào đang phụ thuộc scope đó.
- Thực hiện permission update/reinstall theo luồng Slack phù hợp và có sự chấp thuận của người quản trị.
- Xác minh lại scopes Slack trả về và trạng thái token cũ.
- Nếu cần thu hồi token cũ, dùng quy trình revoke phù hợp sau khi token mới đã hoạt động và không còn phụ thuộc.
- Xóa hoặc vô hiệu hóa dữ liệu credential cũ theo retention policy; không xóa audit record cần thiết.

Không gọi auth.revoke như thể nó chỉ gỡ một scope: revoke token có thể làm token đó không còn dùng được. Nếu cần thu hồi toàn bộ credential, lập kế hoạch cho các worker đang chạy, cache và job đang chờ trước khi thực hiện.

## 12. Ảnh hưởng tới worker, cache và delivery đang chờ

Khi installation được cập nhật, worker có thể đang giữ MethodsClient cũ hoặc job có thể đang chờ trong outbox. Cần có chính sách chuyển đổi:

- Mỗi installation có token_version hoặc credential version tăng sau khi cập nhật.
- Cache key gắn với installation và token version.
- Sau commit, publish invalidation event hoặc xóa cache tương ứng.
- Worker resolve credential mới khi bắt đầu delivery; không lưu raw token trong job.
- Job cần scope mới chỉ được chạy khi scope đã được xác minh.
- Job không cần scope mới có thể tiếp tục nếu token/grant hiện tại vẫn hợp lệ.
- Nếu installation bị revoke hoặc đổi tenant mapping, dừng job liên quan và yêu cầu cấu hình lại.
- Không gửi lại một notification chỉ vì token được cập nhật; giữ idempotency key và delivery state.

Nếu một request đang in-flight lúc token được thay, response có thể đến sau transaction cập nhật. Ghi nhận kết quả theo notification_id và attempt ID, không để worker cũ ghi đè token version hoặc trạng thái installation mới.

## 13. Trạng thái cài đặt và xử lý lỗi OAuth

Một state machine nhỏ giúp giao diện quản trị và worker hiểu installation đang ở giai đoạn nào:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| ACTIVE | Credential hợp lệ và scope cần thiết đã được cấp | Cho phép tính năng được cấp quyền |
| SCOPE_UPDATE_REQUIRED | Cấu hình mới cần scope bổ sung | Hướng dẫn admin cập nhật quyền |
| AUTHORIZATION_PENDING | Đang chờ callback OAuth | Chưa thay token hiện hành |
| SCOPE_MISMATCH | Slack trả về thiếu scope bắt buộc | Không bật tính năng mới |
| TOKEN_REFRESH_REQUIRED | Access token gần hết hạn hoặc refresh lỗi có thể phục hồi | Thực hiện refresh theo policy |
| REAUTH_REQUIRED | Refresh token bị revoke/hết hạn hoặc grant không còn hợp lệ | Yêu cầu admin authorize lại |
| REVOKED | Token/installation đã bị thu hồi hoặc app bị gỡ | Dừng delivery dùng installation |

Lỗi cần phân loại:

| Lỗi | Xử lý |
|---|---|
| invalid_code hoặc code hết hạn/đã dùng | Khởi động OAuth flow mới; không replay code vô hạn |
| State sai, hết hạn hoặc đã dùng | Từ chối callback và ghi security audit |
| Admin hủy consent | Giữ token cũ nếu còn hợp lệ; không bật scope mới |
| Workspace/enterprise không khớp | Từ chối lưu credential và cảnh báo quản trị |
| missing_scope | Kiểm tra token type, scope grant và client cache |
| Refresh token bị từ chối | Chuyển REAUTH_REQUIRED; không retry liên tục |
| Lỗi mạng khi exchange/refresh | Đối soát trạng thái; không ghi credential chưa xác minh |
| Lưu database thất bại sau OAuth exchange | Giữ trạng thái cũ, ghi nhận callback chưa hoàn tất và xử lý lại theo state/idempotency |

Không để lỗi cập nhật scope làm hỏng các notification đang hoạt động nếu chúng vẫn có thể gửi bằng grant cũ. Có thể tạm tắt riêng tính năng mới và giữ các tính năng cũ ở trạng thái ACTIVE theo policy.

## 14. Logging, audit và quan sát cập nhật quyền

Ghi audit event khi quyền hoặc credential thay đổi:

- Tenant và installation ID.
- Người quản trị thực hiện thay đổi.
- Scope bot/user trước và sau, đã loại bỏ dữ liệu nhạy cảm.
- Thời điểm bắt đầu OAuth, callback thành công hoặc thất bại.
- Token version cũ/mới, không ghi token.
- Trạng thái health check và tính năng được bật/tắt.
- Lý do reauthorization, revoke hoặc reinstall.

Không log authorization code, state, client secret, access token, refresh token, signing secret hoặc response URL. Không đưa token vào metric label hay exception message.

Metric hữu ích:

| Metric | Mục đích |
|---|---|
| slack_oauth_reauthorization_total | Theo dõi số lần cập nhật quyền thành công/thất bại |
| slack_scope_mismatch_total | Phát hiện installation chưa được cấp đủ quyền |
| slack_token_refresh_total | Theo dõi refresh success/failure |
| slack_token_refresh_lock_conflict_total | Phát hiện nhiều worker cùng refresh |
| slack_installation_reauth_required | Đếm installation cần quản trị viên can thiệp |
| slack_client_cache_invalidation_total | Xác nhận client cache được làm mới sau thay đổi |

Dashboard chỉ hiển thị chi tiết installation cho người có quyền quản trị tenant tương ứng. Với nhiều tenant, không để admin của tenant này xem scope hoặc lịch sử cài đặt của tenant khác.

## 15. Kiểm thử thay đổi scope và cập nhật token

Các test cần bao phủ cả OAuth flow lẫn hoạt động delivery sau cập nhật:

1. **State hợp lệ:** callback chỉ được chấp nhận khi state gắn đúng phiên admin, tenant và installation.
2. **State replay:** callback lặp với state đã consume bị từ chối.
3. **Admin không đủ quyền:** không được cập nhật installation.
4. **Workspace mismatch:** OAuth response có team_id khác state thì không lưu token.
5. **Enterprise install:** kiểm tra enterprise identity và workspace mapping theo loại installation.
6. **Scope đầy đủ:** bot scopes Slack trả về bao gồm toàn bộ scope bắt buộc.
7. **Scope thiếu:** chuyển SCOPE_MISMATCH, không bật tính năng mới.
8. **Bot/user scope riêng:** không dùng user scope để thỏa điều kiện bot token.
9. **Token swap:** token mới và scope mới được cập nhật atomically.
10. **OAuth exchange timeout:** không ghi token chưa xác minh hoặc replay code mù quáng.
11. **Refresh rotation:** access token, refresh token và expiry mới được lưu cùng nhau.
12. **Concurrent refresh:** chỉ một refresh thắng; worker cũ không ghi đè token version mới.
13. **Cache invalidation:** client sau cập nhật dùng token version mới.
14. **Revoke/uninstall:** installation bị vô hiệu hóa và job mới không dùng credential đó.
15. **Scope removal:** không giả định bỏ scope khỏi manifest đã thu hồi grant/token cũ.
16. **Backward compatibility:** tính năng cũ vẫn hoạt động nếu grant cũ còn hợp lệ và policy cho phép.
17. **Secret redaction:** log không chứa code, state, token hoặc client secret.
18. **Tenant isolation:** cập nhật installation A không làm thay đổi credential/cache của B.

Dùng OAuth client giả lập để kiểm tra callback, token exchange và refresh response. Dùng repository test để xác nhận cập nhật atomically và optimistic version. Integration test trong Slack workspace thử nghiệm mới xác nhận consent và scope grant thực tế; không thử thu hồi token production để kiểm tra.

## 16. Checklist trước khi phát hành thay đổi quyền

- Đã xác định method/event mới và scope tối thiểu cần thiết.
- Bot scopes, user scopes và event subscriptions được phân biệt rõ.
- Backend đã deploy handler cần thiết trước khi bật tính năng mới.
- UI quản trị giải thích lý do cần quyền và yêu cầu đúng admin.
- OAuth state ngẫu nhiên, có TTL, gắn tenant/installation và chỉ dùng một lần.
- Callback xác minh admin, state, workspace/enterprise identity và response OAuth.
- Scope được kiểm tra từ grant Slack trả về, không lấy danh sách yêu cầu làm bằng chứng.
- Token mới, refresh token, expiry và scope được lưu nguyên tử.
- Credential được mã hóa; cache/client cũ được invalidate sau commit.
- Refresh token rotation được xử lý riêng, có lock và cập nhật token pair.
- Worker không mang raw token trong queue và resolve đúng installation.
- Job cần quyền chưa cấp được giữ lại hoặc dừng theo trạng thái rõ ràng.
- Revoke/uninstall dừng đúng installation; không ảnh hưởng tenant khác.
- Có test state replay, missing scope, concurrent refresh, cache và tenant isolation.
- Audit/metric không chứa secret hoặc token.

Thay đổi scope là một lần cập nhật authorization grant cần người quản trị chấp thuận; refresh token rotation chỉ duy trì access token trong grant hiện có. Hãy yêu cầu đúng bot/user scopes, xác minh identity và scope Slack thực sự trả về, rồi cập nhật credential, expiry, token version và cache một cách nguyên tử. Khi tách rõ hai luồng, ứng dụng Java/Spring có thể thêm quyền đúng workspace, duy trì các notification đang hoạt động và tránh dùng token cũ hoặc quyền của tenant khác.
