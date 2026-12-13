# Bảo vệ bot token, webhook URL, signing secret và OAuth client secret

## 1. Vì sao mỗi loại secret cần được bảo vệ riêng?

Tích hợp Slack sử dụng nhiều loại thông tin xác thực. Chúng không có cùng mục đích và không thể thay thế cho nhau. Bot token cho phép ứng dụng gọi Web API dưới danh nghĩa bot; Incoming Webhook URL cho phép đăng message vào đích đã gắn với URL; Signing Secret dùng để xác minh request do Slack gửi tới backend; OAuth client secret bảo vệ quy trình đổi authorization code lấy token. Socket Mode còn sử dụng app-level token để mở kết nối.

Nếu lưu tất cả các giá trị này trong cùng một file cấu hình, log hoặc biến môi trường dùng chung mà không phân biệt quyền, một sự cố có thể làm lộ nhiều khả năng hơn mức cần thiết. Lộ webhook URL có thể cho phép đăng message trái phép vào channel được liên kết; lộ bot token có thể cho phép gọi API trong phạm vi scope đã cấp; lộ Signing Secret có thể cho phép giả mạo callback nếu backend không có lớp bảo vệ bổ sung.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi thông báo. Bảo mật tích hợp phải bao phủ cả credential outbound lẫn bí mật dùng xác minh inbound request, cùng vòng đời OAuth, quyền truy cập, lưu trữ, luân chuyển và phản ứng khi secret bị lộ.

## 2. Phân biệt các loại credential Slack

Trước khi thiết kế nơi lưu trữ, hãy xác định từng secret dùng cho việc gì:

| Loại | Dạng thường gặp | Mục đích | Không dùng để |
| --- | --- | --- | --- |
| Bot token | Thường có tiền tố xoxb- | Gọi Slack Web API dưới danh nghĩa bot, trong phạm vi bot scopes đã được cấp. | Xác minh chữ ký Events API hoặc Interaction callback. |
| User token | Thường có tiền tố xoxp- | Gọi API dưới danh nghĩa người dùng đã ủy quyền, trong phạm vi user scopes. | Thay thế bot token một cách tùy ý. |
| App-level token | Thường có tiền tố xapp- | Mở kết nối Socket Mode hoặc gọi API cấp app được hỗ trợ. | Gọi Web API yêu cầu bot/user token. |
| Incoming Webhook URL | URL HTTPS trên host webhook của Slack | Đăng message vào channel được gắn với webhook. | Xác thực Web API hoặc xác minh callback inbound. |
| Signing Secret | Chuỗi bí mật trong cấu hình app | Tính và kiểm tra HMAC signature của request Slack gửi tới endpoint. | Gọi Web API hoặc đăng message. |
| OAuth client secret | Secret của Slack app | Bảo vệ bước OAuth server-side, đặc biệt khi đổi authorization code hoặc refresh theo flow được hỗ trợ. | Làm bot token hoặc webhook URL. |
| OAuth refresh token | Token do OAuth flow cấp khi bật token rotation | Xin access token mới theo quy trình refresh của Slack. | Dùng trực tiếp thay access token trong mọi Web API call. |

Tiền tố chỉ là dấu hiệu nhận diện, không phải cơ chế xác minh an toàn. Không quyết định quyền chỉ dựa vào chuỗi bắt đầu bằng xoxb-, xoxp- hay xapp-. Hãy lưu loại credential, app ID, team/workspace ID, installation ID và mục đích sử dụng trong metadata an toàn.

## 3. Áp dụng nguyên tắc least privilege

Chỉ yêu cầu OAuth scopes cần cho tính năng hiện tại. Một backend chỉ đăng cảnh báo vào channel có thể chỉ cần bot scope ghi message hoặc Incoming Webhook phù hợp. Không xin quyền đọc lịch sử, quản lý workspace hoặc truy cập file nếu luồng gửi không cần.

- Ưu tiên bot token cho thông báo tự động dưới danh nghĩa bot.
- Chỉ dùng user token khi nghiệp vụ thực sự cần hành động dưới danh nghĩa người dùng đã ủy quyền.
- Chỉ cấp app-level token và scope connections:write nếu dùng Socket Mode.
- Chỉ bật Incoming Webhooks nếu ứng dụng thật sự dùng transport này.
- Tách scope đọc event khỏi scope gửi message.
- Tách scope đọc file khỏi scope upload file.
- Rà soát scope khi tính năng bị xóa hoặc không còn sử dụng.

Scope càng rộng thì tác động khi token bị lộ càng lớn. Tuy nhiên, scope không thay thế quyền tài nguyên: bot vẫn cần truy cập channel phù hợp, và private channel cần membership/permission tương ứng.

## 4. Không hard-code secret trong source code hoặc cấu hình được commit

Không đặt token, webhook URL, Signing Secret hoặc OAuth client secret trực tiếp trong Java source, YAML, Dockerfile, manifest Kubernetes hay file cấu hình được commit.

Không an toàn:

~~~java
String botToken = obtainBotTokenFromSecretStore();
String webhookUrl = obtainWebhookUrlFromSecretStore();
~~~

Cấu hình chỉ nên tham chiếu tới secret được inject lúc runtime. Ví dụ YAML dưới đây dùng tên placeholder minh họa, không chứa giá trị credential:

~~~yaml
slack:
  app-id: SLACK_APP_ID_FROM_RUNTIME
  bot-token: SLACK_BOT_TOKEN_FROM_SECRET_STORE
  signing-secret: SLACK_SIGNING_SECRET_FROM_SECRET_STORE
  oauth-client-id: SLACK_OAUTH_CLIENT_ID
  oauth-client-secret: SLACK_OAUTH_CLIENT_SECRET_FROM_SECRET_STORE
~~~

Không commit file .env chứa giá trị thật. Nếu dùng local development, cấp secret thử nghiệm riêng và giữ file local ngoài Git bằng ignore rule; không sao chép token production vào máy cá nhân hoặc tài liệu hướng dẫn.

Biến môi trường là một cách truyền secret vào process, không nhất thiết là kho lưu trữ lâu dài. Trong production, ưu tiên secret manager hoặc workload identity để ứng dụng lấy secret đúng quyền và đúng thời điểm.

## 5. Dùng secret manager và mã hóa khi lưu trữ

Các lựa chọn phổ biến gồm HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager hoặc dịch vụ quản lý secret của nền tảng triển khai. Hệ thống nên lấy secret lúc khởi động hoặc theo cơ chế refresh có kiểm soát, thay vì ghi secret vào repository.

Nếu ứng dụng lưu OAuth installation trong database, token nên được mã hóa ở tầng ứng dụng hoặc dùng envelope encryption với KMS. Database chỉ lưu ciphertext và metadata cần thiết. Khóa mã hóa phải được quản lý riêng, giới hạn quyền truy cập và có quy trình xoay vòng.

Một bản ghi installation có thể lưu:

| Trường | Nội dung |
| --- | --- |
| installation_id | ID nội bộ của installation. |
| app_id | Slack app tương ứng. |
| team_id | Workspace đã cài app. |
| enterprise_id | Organization ID nếu có và cần thiết. |
| bot_user_id | Bot user ID nếu đã xác định. |
| credential_ref | Tham chiếu tới secret manager hoặc bản ghi mã hóa. |
| granted_scopes | Danh sách scope đã được cấp, không phải secret. |
| token_type | BOT hoặc USER. |
| status | ACTIVE, REVOKED, DISABLED hoặc trạng thái nội bộ tương ứng. |
| updated_at | Thời điểm cập nhật credential. |

Không lưu plaintext token vào cột database chỉ vì database đã có authentication. Hạn chế quyền đọc credential ở cả database, secret manager, backup, log và công cụ vận hành.

## 6. Giới hạn quyền truy cập secret

Ứng dụng chỉ nên đọc secret mà chức năng của nó cần:

- Notification sender cần bot token hoặc webhook credential của installation được chọn.
- Interaction endpoint cần Signing Secret để xác minh callback.
- OAuth callback handler cần client secret để đổi code theo flow server-side.
- Socket Mode connector cần app-level token.
- Job refresh token cần access/refresh token của installation tương ứng.

Không cấp quyền đọc toàn bộ secret namespace cho mọi service. Dùng workload identity, IAM role, Vault policy hoặc service account riêng cho từng workload. Nếu có nhiều môi trường, tách secret dev, staging và production; không tái sử dụng cùng credential cho tất cả.

Với hệ thống multi-tenant, request của tenant A không được phép lấy credential của tenant B bằng cách truyền installation ID không được xác minh. Backend phải resolve tenant và installation từ ngữ cảnh đã xác thực, sau đó mới lấy credential tương ứng.

## 7. Bảo vệ Incoming Webhook URL

Incoming Webhook URL là một secret dạng capability: ai có URL đều có thể thử gửi message tới đích gắn với webhook trong phạm vi Slack cho phép. Vì vậy, coi URL này tương đương credential và không đưa vào nơi công khai.

- Không ghi webhook URL vào log, trace, exception, metric label hoặc ticket hỗ trợ.
- Không đặt URL trong frontend, mobile app, HTML, JavaScript hoặc ứng dụng desktop phân phối cho người dùng.
- Không gửi URL trong Slack message hoặc email.
- Không nhận webhook URL tùy ý từ request của người dùng rồi POST tới đó.
- Lưu credential_ref trong destination configuration và lấy URL từ secret manager khi gửi.
- Hạn chế quyền đọc và cập nhật webhook secret theo channel/team owner.
- Khi nghi ngờ bị lộ, thu hồi hoặc tạo lại webhook theo quy trình quản lý app rồi cập nhật secret runtime.

Không dùng Incoming Webhook URL như một URL đích tùy chọn. Nếu backend cho phép người dùng cung cấp URL, endpoint có thể bị lợi dụng làm SSRF proxy hoặc gửi dữ liệu ra ngoài tổ chức. Hãy nhận recipientKey/destination ID đã được phê duyệt rồi ánh xạ nội bộ tới webhook secret.

## 8. Bảo vệ bot token, user token và app-level token

Bot token có thể gọi các API mà bot scopes cho phép. User token hoạt động dưới danh nghĩa người dùng đã ủy quyền và có thể mở rộng tác động tới dữ liệu của người đó. App-level token có quyền và mục đích khác, ví dụ mở Socket Mode. Không dùng chung một biến cấu hình mơ hồ như SLACK_TOKEN cho tất cả loại credential.

Đặt tên cấu hình theo mục đích:

~~~text
SLACK_BOT_TOKEN
SLACK_USER_TOKEN
SLACK_APP_LEVEL_TOKEN
SLACK_SIGNING_SECRET
SLACK_OAUTH_CLIENT_SECRET
SLACK_INCOMING_WEBHOOK_URL
~~~

Trong hệ thống nhiều installation, không nên chỉ có một SLACK_BOT_TOKEN toàn cục. Dùng token resolver dựa trên app, tenant, team ID và installation. Khi nhận token, xác minh danh tính/workspace theo quy trình phù hợp, ví dụ auth.test cho bot/user token khi cần; không gọi auth.test bằng webhook URL hoặc app-level token.

Không gửi token qua query string. Dùng Authorization header theo cơ chế của Slack SDK/API và để HTTP client xử lý header; không log request headers. Không chuyển bot token tới host upload URL hoặc host không thuộc Slack API.

## 9. Bảo vệ Signing Secret và xác minh request inbound

Signing Secret dùng để xác minh request Slack gửi tới Events API hoặc Interactivity endpoint. Backend cần giữ bí mật này và tính HMAC-SHA256 trên raw request body cùng timestamp theo định dạng Slack quy định.

Quy trình xác minh:

1. Đọc raw body nguyên vẹn trước khi parse hoặc deserialize.
2. Lấy X-Slack-Request-Timestamp và X-Slack-Signature.
3. Từ chối request thiếu header, timestamp sai định dạng hoặc quá cũ.
4. Dùng cửa sổ thời gian ngắn, thường là 5 phút, để giảm replay.
5. Tạo base string theo định dạng v0:{timestamp}:{raw_body}.
6. Tính HMAC-SHA256 bằng Signing Secret.
7. So sánh chữ ký theo cách constant-time.
8. Chỉ parse payload và xử lý nghiệp vụ sau khi chữ ký hợp lệ.

Ví dụ Java:

~~~java
public boolean verify(
        String signingSecret,
        String timestamp,
        String signature,
        byte[] rawBody,
        Clock clock) throws GeneralSecurityException {

    if (timestamp == null || signature == null || rawBody == null) {
        return false;
    }

    final long requestTime;
    try {
        requestTime = Long.parseLong(timestamp);
    } catch (NumberFormatException ex) {
        return false;
    }

    long now = clock.instant().getEpochSecond();
    if (requestTime < now - 300 || requestTime > now + 300) {
        return false;
    }

    String base = "v0:" + timestamp + ":"
        + new String(rawBody, StandardCharsets.UTF_8);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(
        signingSecret.getBytes(StandardCharsets.UTF_8),
        "HmacSHA256"
    ));

    byte[] digest = mac.doFinal(base.getBytes(StandardCharsets.UTF_8));
    String expected = "v0=" + HexFormat.of().formatHex(digest);

    return MessageDigest.isEqual(
        expected.getBytes(StandardCharsets.UTF_8),
        signature.getBytes(StandardCharsets.UTF_8)
    );
}
~~~

Ví dụ dùng HexFormat yêu cầu Java 17 trở lên. Trong production, xử lý ngoại lệ cấu hình/crypto riêng, giới hạn kích thước body, đồng bộ đồng hồ bằng NTP và kiểm tra đúng app/installation sau khi chữ ký hợp lệ. Không parse JSON rồi serialize lại trước khi tính chữ ký vì raw body đã thay đổi.

Socket Mode có mô hình kết nối WebSocket và envelope ACK riêng; không áp dụng máy móc bước xác minh HTTP signature của Request URL cho payload Socket Mode. App-level token bảo vệ việc mở kết nối Socket Mode; bot/user token vẫn được dùng cho Web API theo scope.

## 10. Bảo vệ OAuth client secret và OAuth flow

OAuth client secret thuộc Slack app, được dùng ở backend trong các bước OAuth server-side theo flow Slack hỗ trợ. Không gửi client secret tới trình duyệt hoặc ứng dụng frontend. Authorization code phải được đổi ở server và chỉ sau khi xác minh callback thuộc phiên OAuth mà ứng dụng đã khởi tạo.

Một flow an toàn cần:

- Tạo state ngẫu nhiên, khó đoán và có thời hạn ngắn trước khi redirect người dùng tới Slack.
- Lưu state gắn với phiên hoặc giao dịch OAuth; kiểm tra một lần khi callback quay về để chống CSRF.
- Kiểm tra redirect URI khớp với cấu hình đã đăng ký.
- Chỉ đổi authorization code sau khi state hợp lệ.
- Gửi client secret từ backend tới Slack qua TLS; không ghi code, secret hoặc token vào log.
- Kiểm tra app ID, team/workspace và thông tin installation trong response.
- Lưu token vào secret manager hoặc database mã hóa.
- Nếu OAuth flow có refresh token, quản lý refresh theo đúng token rotation policy đang bật.

Không coi state là secret dài hạn; nó là nonce một lần cho giao dịch OAuth. Không đưa access token vào URL redirect về frontend. Nếu frontend cần biết installation đã hoàn tất, backend chỉ trả trạng thái hoặc session reference nội bộ.

## 11. Quản lý OAuth token rotation và refresh token

Nếu Slack app bật token rotation, access token và refresh token có vòng đời riêng. Backend phải dùng flow refresh token được Slack hỗ trợ và lưu lại credential mới. Không giả định refresh token có thể tái sử dụng vô hạn hoặc access token luôn tồn tại lâu dài.

Một quy trình refresh an toàn:

1. Worker kiểm tra access token sắp hết hạn hoặc nhận tín hiệu cần refresh theo chính sách.
2. Claim khóa refresh cho installation để chỉ một worker thực hiện.
3. Lấy refresh token hiện tại từ kho secret.
4. Gọi OAuth token endpoint qua TLS với client ID, client secret và refresh token theo flow Slack.
5. Xác minh response và installation/workspace.
6. Ghi access token mới, refresh token mới, expiry và version trong một thao tác nguyên tử.
7. Chỉ sau khi lưu thành công mới cho worker khác sử dụng credential mới.
8. Nếu refresh thất bại, phân loại lỗi và yêu cầu re-authorization khi cần.

Nếu nhiều worker đồng thời refresh cùng một installation, có thể xảy ra race khiến một worker dùng refresh token đã bị thay thế. Dùng distributed lock hoặc compare-and-set theo version. Không log request/response OAuth đầy đủ; redaction phải áp dụng cả HTTP client logger lẫn tracing middleware.

## 12. Cấu hình Spring Boot mà không làm lộ secret

Có thể bind secret từ môi trường hoặc secret manager bằng @ConfigurationProperties, nhưng không dùng Lombok @Data hoặc record có toString tự động in toàn bộ trường nhạy cảm.

Ví dụ class cấu hình có toString đã redacted:

~~~java
@ConfigurationProperties(prefix = "integrations.slack")
public class SlackSecretProperties {
    private String botToken;
    private String signingSecret;
    private String oauthClientId;
    private String oauthClientSecret;

    public String getBotToken() {
        return botToken;
    }

    public void setBotToken(String botToken) {
        this.botToken = botToken;
    }

    public String getSigningSecret() {
        return signingSecret;
    }

    public void setSigningSecret(String signingSecret) {
        this.signingSecret = signingSecret;
    }

    public String getOauthClientId() {
        return oauthClientId;
    }

    public void setOauthClientId(String oauthClientId) {
        this.oauthClientId = oauthClientId;
    }

    public String getOauthClientSecret() {
        return oauthClientSecret;
    }

    public void setOauthClientSecret(String oauthClientSecret) {
        this.oauthClientSecret = oauthClientSecret;
    }

    @Override
    public String toString() {
        return "SlackSecretProperties[botToken=REDACTED,"
            + " signingSecret=REDACTED,"
            + " oauthClientId=" + oauthClientId
            + ", oauthClientSecret=REDACTED]";
    }
}
~~~

Ví dụ này minh họa redaction; class thật cần đăng ký configuration properties và validate trường bắt buộc theo từng profile. Không serialize object cấu hình này ra JSON hoặc đưa vào exception. Nếu thư viện hoặc framework tự introspect bean, giới hạn actuator endpoints và bảo đảm config props không bị công khai.

## 13. Bảo vệ secret trong log, trace và monitoring

Nhiều vụ lộ credential không đến từ source code mà từ log request, debug trace, exception hoặc hệ thống giám sát. Một HTTP client logger có thể in Authorization header; một exception có thể chứa URL đầy đủ; một cấu hình debug có thể hiển thị toàn bộ environment.

Thiết lập redaction ở nhiều lớp:

- Che các header Authorization, Cookie và mọi header nội bộ chứa secret.
- Redact webhook URL, Signing Secret, OAuth client secret, access token và refresh token.
- Không log query/body OAuth token exchange.
- Không log response_url, trigger_id hoặc URL upload có tính chất ngắn hạn.
- Không ghi toàn bộ interaction/event payload nếu có dữ liệu cá nhân.
- Không đưa secret vào metric labels, span attributes hoặc error tracking breadcrumbs.
- Hạn chế quyền truy cập log và đặt thời hạn lưu giữ phù hợp.
- Dùng mã credential reference hoặc fingerprint nội bộ để đối chiếu mà không lộ giá trị.

Tránh bật wire logging ở production. Nếu cần điều tra request, log method, status, duration, Slack error code, team ID, installation ID và notification ID; bỏ header/body nhạy cảm.

## 14. Bảo vệ destination resolver và ngăn SSRF

Không cho caller truyền channel ID, webhook URL hoặc API endpoint tùy ý mà không xác minh. Một API nội bộ như /send-to-slack?url=... có thể bị lợi dụng để gửi dữ liệu tới endpoint do kẻ tấn công kiểm soát hoặc truy cập mạng nội bộ.

Thay vào đó:

1. Caller cung cấp recipient key hoặc destination ID.
2. Backend xác thực tenant và quyền gọi.
3. Destination resolver tra cứu channel/webhook đã được phê duyệt cho installation.
4. Credential resolver lấy secret tương ứng.
5. Transport chỉ gọi endpoint Slack cố định hoặc URL webhook đã được lưu/kiểm soát.
6. Ghi audit về tenant, destination và notification ID.

Không ghép URL từ dữ liệu người dùng. Nếu cần hỗ trợ nhiều vùng Slack hoặc môi trường đặc biệt, dùng allowlist host được cấu hình và kiểm soát chặt. Không follow redirect tùy ý khi gửi secret-bearing request; không chuyển Authorization header qua redirect sang host khác.

## 15. Bảo vệ secret trong CI/CD và môi trường triển khai

Secret có thể bị lộ trong build log, pipeline variable, artifact, container image hoặc manifest.

- Không truyền secret qua build argument để đóng gói vào image layer.
- Dùng secret store của CI/CD và chỉ cấp cho job cần thiết.
- Không in environment hoặc command line chứa token trong pipeline.
- Không đưa file secret vào artifact, cache hoặc source map.
- Không chia sẻ cùng một secret giữa dev, staging và production.
- Cấu hình Kubernetes Secret cần được bảo vệ bằng encryption at rest, RBAC chặt và hạn chế quyền đọc; base64 encoding tự nó không phải mã hóa.
- Ưu tiên external secret store/workload identity khi nền tảng hỗ trợ.
- Quét repository và lịch sử Git để phát hiện secret vô tình commit.
- Chặn merge/deploy khi secret scanner phát hiện credential có khả năng thật.

Nếu secret từng được commit, xóa dòng khỏi file mới không làm credential cũ an toàn. Cần rotate/revoke giá trị đó và xử lý lịch sử repository theo chính sách tổ chức.

## 16. Luân chuyển secret không gây gián đoạn

Mỗi loại secret có quy trình rotate khác nhau. Không thay tất cả secret cùng lúc nếu không cần, vì sẽ khó xác định thành phần nào gây lỗi.

| Secret | Hành động luân chuyển | Kiểm tra sau rotate |
| --- | --- | --- |
| Bot/user access token | Dùng OAuth/reinstallation hoặc token rotation flow theo cấu hình app. | Xác minh token mới thuộc đúng installation và gọi method cần thiết. |
| Refresh token | Dùng refresh flow; lưu token mới và version một cách nguyên tử. | Kiểm tra không có worker dùng token cũ. |
| Incoming Webhook URL | Tạo/cấp lại webhook theo quy trình Slack app rồi cập nhật secret reference. | Gửi message thử vào channel test và thu hồi URL cũ khi phù hợp. |
| Signing Secret | Thực hiện rotation theo cơ chế Slack cung cấp cho app và cập nhật verifier ở backend có phối hợp. | Xác minh chữ ký theo cửa sổ chuyển đổi được Slack hỗ trợ. |
| OAuth client secret | Rotate theo trang cấu hình app và flow Slack hiện hành. | Kiểm tra OAuth exchange/refresh trên installation thử nghiệm. |
| App-level token | Tạo hoặc rotate token theo cấu hình Socket Mode/app-level API. | Xác minh WebSocket kết nối lại và ACK event hoạt động. |

Một kế hoạch rotate thường gồm tạo phiên bản mới, cấp quyền cho workload, triển khai, kiểm tra health/identity, chuyển traffic, thu hồi phiên bản cũ và audit. Nếu Slack không hỗ trợ giai đoạn overlap cho loại secret cụ thể, cần phối hợp thời điểm thay đổi để tránh downtime; không tự giả định hai secret cũ/mới cùng hợp lệ.

## 17. Xử lý khi secret bị lộ hoặc nghi bị lộ

Khi phát hiện secret xuất hiện trong Git, log, ticket, chat hoặc ảnh chụp màn hình, coi credential đã bị xâm phạm. Không chờ có bằng chứng sử dụng trái phép mới xử lý.

1. Xác định loại secret, app, workspace, installation và phạm vi ảnh hưởng.
2. Thu hồi hoặc rotate credential theo cơ chế Slack tương ứng.
3. Cập nhật secret manager và triển khai workload dùng phiên bản mới.
4. Vô hiệu hóa installation hoặc webhook không còn tin cậy nếu cần.
5. Kiểm tra audit log và hoạt động Slack bất thường trong khoảng thời gian có thể bị ảnh hưởng.
6. Kiểm tra log, CI/CD, repository, artifact và backup để xác định đường rò rỉ.
7. Xóa hoặc hạn chế quyền truy cập vào bản ghi có secret theo quy trình nội bộ; nhớ rằng xóa log không thay thế rotate.
8. Ghi nhận incident, thời điểm phát hiện, hành động thu hồi và xác minh sau khắc phục.

Không dán lại secret bị lộ vào ticket để chỉ rõ giá trị nào. Dùng credential reference hoặc fingerprint an toàn. Không gửi thông báo sự cố bằng chính webhook đang bị nghi ngờ xâm phạm.

## 18. Kiểm thử bảo mật cho Slack integration

Các kiểm thử nên xác minh cả cách secret được sử dụng lẫn những nơi secret không được phép xuất hiện:

- Source scan: không có token, webhook URL, Signing Secret hoặc client secret trong repository.
- Config test: profile dev/test dùng credential riêng; production lấy secret từ provider được phê duyệt.
- Log test: log và exception không chứa giá trị secret hoặc Authorization header.
- Signature test: chữ ký hợp lệ được chấp nhận; chữ ký sai, thiếu header và timestamp cũ bị từ chối.
- Replay test: cùng callback được gửi lại không thực hiện nghiệp vụ hai lần.
- OAuth test: state sai/hết hạn bị từ chối; client secret không xuất hiện ở frontend hoặc redirect URL.
- Tenant isolation: tenant A không thể chọn installation hoặc webhook của tenant B.
- Destination test: request không thể truyền URL tùy ý để tạo SSRF.
- Rotation test: workload nhận secret version mới và ngừng dùng phiên bản cũ sau khi chuyển đổi.
- Revocation test: token bị thu hồi làm integration chuyển trạng thái lỗi rõ ràng, không retry vô hạn.
- Socket Mode test: app-level token chỉ dùng cho kết nối; bot token được dùng cho Web API theo scope.

Dùng Slack app và workspace thử nghiệm. Không kiểm thử bằng cách thu hồi token production hoặc đưa secret thật vào test fixture.

## 19. Checklist bảo vệ credential trước production

- [ ] Đã phân biệt bot token, user token, app-level token, webhook URL, Signing Secret và OAuth client secret.
- [ ] Mỗi secret chỉ được cấp cho workload cần dùng.
- [ ] OAuth scopes theo nguyên tắc least privilege.
- [ ] Không có secret trong source code, Git, image, artifact hoặc file cấu hình được commit.
- [ ] Secret production được lấy từ secret manager hoặc cơ chế cấp phát runtime an toàn.
- [ ] Token trong database được mã hóa và khóa mã hóa được quản lý riêng.
- [ ] Installation được phân tách theo app, tenant và workspace.
- [ ] Webhook URL được coi là secret và không nhận URL tùy ý từ caller.
- [ ] Signing Secret được dùng để xác minh HMAC trên raw body; timestamp được kiểm tra.
- [ ] OAuth client secret chỉ tồn tại ở backend; state chống CSRF được kiểm tra.
- [ ] Refresh token được xử lý đồng bộ và lưu phiên bản mới nguyên tử.
- [ ] Log, trace, metrics và exception có redaction.
- [ ] CI/CD không in environment hoặc đóng gói secret vào image.
- [ ] Có kế hoạch rotate, revoke và phản ứng khi lộ secret.
- [ ] Có test tenant isolation, signature, replay, SSRF và secret leakage.

## 20. Nguyên tắc cần ghi nhớ

Bot token, user token, app-level token, Incoming Webhook URL, Signing Secret và OAuth client secret là những credential khác nhau. Hãy đặt đúng credential vào đúng luồng: token gọi API, webhook URL đăng message vào channel đã gắn, Signing Secret xác minh request inbound, client secret bảo vệ OAuth server-side và app-level token mở Socket Mode. Không dùng tiền tố token làm cơ chế phân quyền và không chia sẻ một biến SLACK_TOKEN cho mọi loại secret.

Lưu secret trong secret manager hoặc kho mã hóa, giới hạn quyền đọc theo workload/installation, không hard-code và không log. Áp dụng OAuth scope tối thiểu, xác minh chữ ký trên raw body, kiểm tra state trong OAuth, bảo vệ destination resolver khỏi URL tùy ý, quản lý token rotation và chuẩn bị quy trình revoke khi có rò rỉ. Với hệ thống Java/Spring chạy nhiều tenant, việc gắn credential với đúng app, workspace và installation cũng quan trọng như việc giữ giá trị secret kín.
