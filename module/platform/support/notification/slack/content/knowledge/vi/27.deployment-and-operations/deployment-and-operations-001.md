# Quản lý cấu hình đích gửi, bí mật và phiên bản Slack SDK theo môi trường

Một ứng dụng Java/Spring có thể chạy ở local, test, staging và production nhưng mỗi môi trường cần gửi Slack tới workspace, channel và installation khác nhau. Nếu dùng chung bot token, Incoming Webhook URL hoặc channel ID giữa các môi trường, một lần deploy thử nghiệm có thể gửi thông báo vào channel production. Nếu cấu hình bí mật nằm trong source code hoặc file YAML được commit, credential có thể bị lộ và khó xoay vòng. Nếu các module Slack SDK lệch phiên bản, lỗi tương thích có thể chỉ xuất hiện khi khởi động hoặc khi xử lý một loại payload nhất định.

Với SUPPORT_NOTIFICATION_SLACK, hãy quản lý riêng ba nhóm: cấu hình đích gửi, credential và dependency version. Dùng Spring profiles hoặc cấu hình triển khai để chọn destination theo môi trường; lấy token/webhook từ secret manager hoặc secret được inject an toàn; pin một phiên bản Slack SDK nhất quán cho các artifact liên quan. Trước khi bật gửi, xác thực cấu hình và workspace mapping, sau đó chạy smoke test có kiểm soát để chứng minh môi trường đang dùng đúng installation và channel.

## 1. Ba nhóm cấu hình cần tách

Không nên gom mọi thông tin Slack vào một chuỗi YAML duy nhất. Phân loại theo mục đích và vòng đời:

| Nhóm | Ví dụ | Nguồn phù hợp | Thay đổi khi nào? |
|---|---|---|---|
| Đích gửi | Workspace/installation, channel ID, thread policy, delivery mode | Spring configuration hoặc database tenant-scoped | Khi đổi channel, routing rule hoặc môi trường |
| Bí mật | Bot token, Incoming Webhook URL, signing secret, app-level token | Secret manager/KMS hoặc secret injection của nền tảng | Khi cài app, rotate/revoke credential |
| Phiên bản thư viện | Slack SDK, Bolt, servlet/socket adapter | Maven/Gradle dependency management | Khi nâng cấp dependency có kiểm soát |

Các giá trị như channel_id, team_id, profile name hoặc timeout thường không phải bí mật, nhưng vẫn có thể là dữ liệu cấu hình nhạy cảm về vận hành. Giới hạn quyền sửa và quyền xem chúng theo vai trò. Token và webhook URL là credential; không commit, không đưa vào log và không hiển thị trong dashboard.

## 2. Mỗi môi trường dùng đúng Slack installation

Local, test, staging và production nên được ánh xạ tới installation/workspace riêng hoặc ít nhất tới destination được kiểm soát riêng:

| Môi trường | Installation/destination | Mục tiêu |
|---|---|---|
| Local | Slack development workspace và channel thử nghiệm | Phát triển, debug payload |
| Test | Workspace/channel dành cho integration test | Kiểm tra OAuth, Web API và delivery |
| Staging | Workspace/channel staging | Kiểm tra cấu hình gần production |
| Production | Installation được quản trị và channel vận hành chính thức | Gửi cảnh báo thật |

Không chỉ dựa vào tên channel như #alerts-prod; tên có thể thay đổi hoặc trùng giữa workspace. Lưu channel ID và xác minh nó thuộc đúng team_id/installation. Với ứng dụng multi-tenant, destination phải được resolve theo tenant và installation đã xác minh, không lấy channel ID từ request tùy ý rồi gửi bằng token global.

Một nguyên tắc an toàn là không để local/staging có credential gửi tới production. Nếu cần một quy trình deploy production, secret production chỉ được inject vào workload production có quyền truy cập tương ứng.

## 3. Tổ chức Spring profiles cho destination

Spring profiles giúp chọn cấu hình không bí mật theo môi trường. Có thể giữ cấu hình chung trong application.yml, rồi override destination ở application-local.yml, application-staging.yml và application-prod.yml.

Ví dụ cấu hình chung:

~~~yaml
spring:
  application:
    name: support-notification-slack

notifications:
  slack:
    enabled: true
    connect-timeout: 3s
    request-timeout: 8s
    delivery-mode: web-api
    destinations:
      - name: operations
        team-id: ${SLACK_TEAM_ID:}
        channel-id: ${SLACK_CHANNEL_ID:}
~~~

Profile local có thể dùng channel thử nghiệm:

~~~yaml
# application-local.yml
notifications:
  slack:
    enabled: true
    destinations:
      - name: operations
        team-id: ${SLACK_LOCAL_TEAM_ID:}
        channel-id: ${SLACK_LOCAL_CHANNEL_ID:}
~~~

Profile production dùng destination production:

~~~yaml
# application-prod.yml
notifications:
  slack:
    enabled: true
    destinations:
      - name: operations
        team-id: ${SLACK_PROD_TEAM_ID:}
        channel-id: ${SLACK_PROD_CHANNEL_ID:}
~~~

Các biến trong ví dụ là placeholder; không ghi token hoặc URL bí mật vào các file profile. Cấu hình profile cần được quản lý cùng quy trình release và review. Không bật profile production trên máy local chỉ để khắc phục một lỗi gửi.

Kích hoạt profile qua biến môi trường hoặc cấu hình deployment:

~~~text
SPRING_PROFILES_ACTIVE=staging
~~~

Không để profile production được kích hoạt mặc định trong image dùng cho mọi môi trường. Nền tảng deploy cần chỉ định profile rõ ràng và có kiểm tra để workload không vô tình chạy sai môi trường.

## 4. Bind và validate cấu hình bằng @ConfigurationProperties

Không rải @Value cho từng field Slack trong nhiều service. Tạo một object cấu hình có kiểu dữ liệu, validation và một nơi để kiểm tra các điều kiện bắt buộc.

Ví dụ với Spring Boot 3:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.time.Duration;
import java.util.List;

@Validated
@ConfigurationProperties(prefix = "notifications.slack")
public record SlackProperties(
    boolean enabled,
    @NotNull Duration connectTimeout,
    @NotNull Duration requestTimeout,
    @NotBlank String deliveryMode,
    @NotNull @Valid List<Destination> destinations
) {
    public record Destination(
        @NotBlank String name,
        @NotBlank String teamId,
        @NotBlank String channelId
    ) {}
}
~~~

Đăng ký properties bằng @ConfigurationPropertiesScan hoặc @EnableConfigurationProperties(SlackProperties.class) trong cấu hình ứng dụng. Cần có dependency validation phù hợp để các annotation được thực thi khi binding.

Validation ở startup nên kiểm tra thêm quy tắc nghiệp vụ:

- Nếu enabled=false, không khởi tạo sender hoặc không claim Slack delivery job.
- Nếu enabled=true, phải có ít nhất một destination hợp lệ.
- Destination name không trùng trong cùng scope cấu hình.
- delivery-mode chỉ nhận giá trị ứng dụng hỗ trợ, ví dụ web-api hoặc incoming-webhook.
- Timeout phải lớn hơn 0 và nằm trong giới hạn vận hành cho phép.
- Destination của profile hiện tại phải thuộc workspace/installation được phép.

Không log toàn bộ object properties khi validation thất bại vì object có thể chứa credential hoặc reference nhạy cảm. Chỉ nêu tên property bị thiếu và profile đang chạy.

## 5. Tách destination khỏi credential

Một destination mô tả nơi gửi; credential chứng minh ứng dụng có quyền gửi. Hai thứ liên quan nhưng không nên dùng chung một trường:

~~~yaml
notifications:
  slack:
    delivery-mode: web-api
    destinations:
      - name: operations
        team-id: T01234567
        channel-id: C01234567
~~~

Bot token được inject từ secret store theo môi trường, ví dụ SLACK_BOT_TOKEN. Incoming Webhook URL cũng phải lấy từ secret store và gắn với đúng installation/channel. Signing secret dùng xác minh HTTP request từ Slack; app-level token dùng cho Socket Mode; không hoán đổi chúng với bot token.

Nếu dùng Web API, backend resolve MethodsClient từ bot token của installation đã xác minh. Nếu dùng Incoming Webhook, lưu webhook URL theo destination/installation và không suy ra URL từ channel ID. Một webhook URL thường gắn với cấu hình cài đặt cụ thể; khi đổi channel hoặc reinstall, cần kiểm tra lại webhook tương ứng.

Với multi-tenant, không giữ một SLACK_BOT_TOKEN global duy nhất nếu mỗi tenant có installation riêng. Dùng installation repository/secret reference để resolve credential theo tenant, workspace và destination.

## 6. Quản lý bí mật qua secret manager

Các credential thường gặp trong tích hợp Slack:

| Bí mật | Công dụng | Cách lưu |
|---|---|---|
| Bot token (xoxb-...) | Gọi Slack Web API với bot scopes | Secret manager, mã hóa và phân quyền theo installation |
| User token (xoxp-...) nếu có | Gọi API theo user authorization | Secret manager, gắn với user/installation |
| Incoming Webhook URL | Gửi message qua webhook endpoint | Secret manager; coi toàn bộ URL là credential |
| Signing secret | Xác minh chữ ký request HTTP | Secret manager cấp ứng dụng |
| App-level token (xapp-...) | Mở Socket Mode connection | Secret manager, giới hạn workload được đọc |
| OAuth client secret | Đổi authorization code/refresh token | Secret manager cấp ứng dụng |
| Refresh token | Xin access token mới khi rotation bật | Mã hóa và cập nhật atomically sau refresh |

Ưu tiên secret manager của nền tảng hoặc cloud provider, KMS, Vault hay cơ chế tương đương. Workload chỉ nên có quyền đọc secret cần thiết cho environment/tenant của nó. Dùng workload identity hoặc cơ chế xác thực máy-máy thay vì nhúng credential của secret manager vào image.

Nếu nền tảng chỉ hỗ trợ environment variable injection, hãy cấp secret ở runtime qua deployment secret, không ghi giá trị thật vào Dockerfile, Compose file được commit, Helm values công khai hoặc shell history. Hạn chế quyền đọc process environment và không dump toàn bộ environment khi debug.

Ví dụ tham chiếu secret trong cấu hình:

~~~yaml
notifications:
  slack:
    bot-token: ${SLACK_BOT_TOKEN:}
    signing-secret: ${SLACK_SIGNING_SECRET:}
    app-token: ${SLACK_APP_TOKEN:}
~~~

Các giá trị rỗng trong ví dụ khiến ứng dụng phải fail startup nếu profile yêu cầu credential đó. Nếu cấu hình dùng Secret Manager trực tiếp, bind secret reference rồi resolve bằng provider thay vì lưu secret plaintext trong application.yml.

## 7. Không để bí mật xuất hiện trong log hoặc artifact

Những nơi thường vô tình làm lộ credential:

- Log request/response HTTP có header Authorization.
- Log đầy đủ Incoming Webhook URL khi exception xảy ra.
- In SlackProperties hoặc environment variables lúc startup.
- Đưa secret vào command line, build argument hoặc Docker image layer.
- Lưu token vào file .env rồi commit.
- Đính kèm token trong exception message hoặc telemetry tag.
- Gửi response URL hoặc interactive payload đầy đủ sang hệ thống log.

Tạo redaction policy cho các field như token, authorization, secret, webhook_url, response_url và client_secret. Không dựa vào việc log level production đang là INFO để bảo vệ secret; lỗi HTTP client hoặc debug tạm thời vẫn có thể in dữ liệu.

Khi cần chẩn đoán, log installation ID, team ID đã được phép log, method, HTTP status, Slack error code và correlation ID. Không log token hay webhook URL. Có thể log một fingerprint một chiều của credential version nếu cần phân biệt lần rotate mà không tiết lộ credential.

## 8. Xoay vòng credential an toàn

Credential cần có vòng đời: tạo, phân phối, sử dụng, rotate, revoke và xóa. Với bot token hoặc webhook URL, quy trình thay đổi có thể gồm:

1. Người quản trị thực hiện reinstall/reauthorization hoặc tạo webhook mới theo cách Slack hỗ trợ.
2. Nhận credential mới qua OAuth/API response bảo mật.
3. Xác minh installation, workspace, scopes và destination.
4. Ghi credential mới vào secret manager hoặc installation store, tăng credential_version.
5. Cập nhật secret reference cho workload hoặc invalidate cache client.
6. Chạy smoke test tới channel thử nghiệm/đích đã xác nhận.
7. Chuyển traffic sang credential mới.
8. Thu hồi credential cũ khi không còn worker hoặc request nào cần nó.

Không xóa credential cũ trước khi credential mới được lưu và kiểm tra. Nếu Slack token rotation được bật, refresh token có thể bị xoay mỗi lần refresh; cập nhật access token và refresh token mới trong cùng một transaction/version change. Không dùng refresh token rotation để xin scope mới.

Nếu token bị revoke bất ngờ, đánh dấu installation cần reauthorization, dừng retry vô hạn và thông báo cho quản trị viên qua kênh vận hành phù hợp. Không tự chuyển delivery sang token của workspace khác.

## 9. Pin phiên bản Slack SDK nhất quán

Java Slack SDK có nhiều artifact có thể cùng xuất hiện trong một ứng dụng:

- com.slack.api:slack-api-client cho Web API client.
- com.slack.api:slack-api-model cho model request/response.
- com.slack.api:bolt cho Bolt framework.
- com.slack.api:bolt-servlet cho HTTP servlet adapter.
- com.slack.api:bolt-socket-mode cho Socket Mode adapter.

Chỉ thêm artifact cần dùng. Nếu dùng Bolt HTTP hoặc Socket Mode, giữ các artifact Slack SDK liên quan ở cùng một release line tương thích. Không để dependency transitive kéo một version khác vào runtime.

### Maven

Quản lý version tập trung bằng property:

~~~xml
<properties>
    <slack-sdk.version>PINNED_VERSION</slack-sdk.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>slack-api-client</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>
</dependencies>
~~~

PINNED_VERSION là placeholder; thay bằng một phiên bản đã được kiểm tra và phê duyệt. Nếu dự án dùng servlet hoặc Socket Mode, thêm đúng adapter với cùng version line. Không dùng LATEST, version range mở hoặc snapshot không kiểm soát cho production.

### Gradle

Có thể quản lý version tập trung bằng version catalog:

~~~toml
[versions]
slackSdk = "PINNED_VERSION"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slackSdk" }
slack-bolt = { module = "com.slack.api:bolt", version.ref = "slackSdk" }
~~~

Khi thêm bolt-servlet hoặc bolt-socket-mode, khai báo cùng version reference nếu artifact tương ứng được dùng. Không khai báo version lặp lại ở nhiều module vì dễ tạo lệch phiên bản khi nâng cấp.

## 10. Quy trình nâng cấp Slack SDK

Không nâng cấp dependency trực tiếp trong production mà không kiểm tra tương thích. Quy trình nên gồm:

1. Xem release notes/changelog của Slack SDK và các thay đổi breaking.
2. Kiểm tra phiên bản Java và Spring Boot mà release mới hỗ trợ.
3. Nâng đồng bộ các artifact Slack SDK có liên quan.
4. Kiểm tra dependency tree để phát hiện version bị override hoặc trùng.
5. Chạy unit test cho request builder, response parsing và error classification.
6. Chạy test Bolt event/action routing nếu ứng dụng dùng Bolt.
7. Chạy integration test với workspace Slack thử nghiệm.
8. Đóng gói image và triển khai staging.
9. Theo dõi lỗi startup, API rejection, 429, timeout và delivery latency.
10. Chỉ promote production khi smoke test và metrics đạt tiêu chí.

Lệnh kiểm tra dependency tree:

~~~bash
mvn dependency:tree -Dincludes=com.slack.api
~~~

Với Gradle:

~~~bash
./gradlew dependencyInsight --dependency slack-api-client --configuration runtimeClasspath
~~~

Đây là lệnh dành cho người vận hành/build pipeline khi kiểm tra dependency; cần dùng đúng tên configuration và artifact trong dự án. Ghi version được deploy trong build metadata/SBOM để có thể đối chiếu khi điều tra production.

## 11. Ví dụ cấu hình theo môi trường và secret injection

Một deployment có thể inject các biến cấu hình không bí mật và secret riêng:

~~~text
SPRING_PROFILES_ACTIVE=prod
SLACK_PROD_TEAM_ID=T01234567
SLACK_PROD_CHANNEL_ID=C01234567
SLACK_BOT_TOKEN=<injected-secret>
SLACK_SIGNING_SECRET=<injected-secret>
~~~

Placeholder trong ví dụ không phải giá trị thật. Secret được nền tảng lấy từ secret manager và inject khi workload khởi động. Không đưa giá trị thật vào file manifest được commit.

Nếu dùng Kubernetes, có thể tham chiếu Secret qua secretKeyRef hoặc CSI Secret Store theo chính sách của cluster. Giới hạn service account chỉ đọc secret cần thiết. Nếu dùng cloud secret manager, cấp quyền qua workload identity và chỉ resolve đúng secret path theo environment.

Với multi-tenant, cấu hình deployment chỉ chứa thông tin bootstrap; bot token và webhook URL của từng installation nên nằm trong installation store/secret vault và được resolve theo tenant/workspace. Không cố nhét tất cả tenant token vào một bộ environment variables cố định.

## 12. Kiểm tra cấu hình trước khi bật sender

Startup validation nên phát hiện sớm cấu hình thiếu hoặc sai:

- Profile đang chạy được xác định rõ.
- enabled=true nhưng không có destination: fail startup.
- Web API mode nhưng thiếu bot token/installation resolver: fail startup hoặc đánh dấu integration unavailable theo policy.
- Incoming Webhook mode nhưng thiếu webhook secret cho destination: không bật destination đó.
- HTTP Events/Interactivity mode nhưng thiếu signing secret: không nhận callback.
- Socket Mode nhưng thiếu app-level token: không khởi động Socket Mode connection.
- Channel ID không thuộc workspace/installation được cấu hình: fail health check hoặc giữ integration disabled.
- Timeout, retry và queue configuration nằm trong giới hạn hợp lệ.
- SDK artifacts không bị lệch version ngoài dự kiến.

Không kiểm tra credential bằng cách gửi message production mỗi lần ứng dụng khởi động. Có thể kiểm tra format/reference và resolve secret; kiểm tra quyền thực tế bằng health check hoặc smoke test có chủ đích, tách khỏi startup path nếu cần tránh tạo traffic.

### Health check và readiness

Phân biệt:

- **Liveness:** process còn hoạt động; không phụ thuộc Slack API đang sẵn sàng.
- **Readiness:** ứng dụng đã tải cấu hình bắt buộc, kết nối database/queue và sẵn sàng nhận công việc.
- **Slack integration health:** credential/installation/destination có khả năng gọi Slack; có thể kiểm tra theo lịch hoặc qua smoke test có kiểm soát.

Không để Slack tạm thời không truy cập được làm liveness probe thất bại và tạo vòng restart liên tục. Nếu integration chưa sẵn sàng, readiness có thể phản ánh trạng thái theo policy sản phẩm; worker nên giữ job trong queue và retry theo delivery policy.

## 13. Smoke test sau deploy

Smoke test xác nhận workload vừa deploy đang dùng đúng môi trường:

1. Đọc profile đang hoạt động và destination key đã chọn.
2. Resolve installation/credential đúng environment.
3. Xác minh team_id và channel mapping trước khi gửi.
4. Gửi một message kiểm thử có nhãn rõ ràng vào channel test/ops đã được chỉ định.
5. Kiểm tra Web API ok=true hoặc response contract thành công của Incoming Webhook.
6. Lưu message reference và kết quả vào deployment log đã redacted.
7. Xác nhận không có message thử nghiệm nào xuất hiện ở workspace/channel của môi trường khác.

Không chạy smoke test production bằng cách gửi thông báo giả tới channel người dùng nếu chưa có policy cho phép. Có thể dùng channel health-check riêng hoặc cơ chế kiểm tra quyền không tạo message nếu API phù hợp. Smoke test phải idempotent hoặc có nội dung nhận diện để người vận hành biết đây là kiểm tra deploy.

## 14. Rollback khi cấu hình hoặc SDK gây lỗi

Khi deploy mới làm delivery lỗi:

- Xác định lỗi đến từ profile, destination, credential, scope hay SDK version.
- Dừng hoặc pause sender nếu có nguy cơ gửi sai workspace/channel.
- Giữ outbox và attempt history; không xóa hàng đợi để che lỗi.
- Nếu lỗi do cấu hình, khôi phục cấu hình version trước đã biết tốt.
- Nếu lỗi do SDK, rollback artifact/image về version đã được kiểm tra.
- Nếu token đã được rotate, không khôi phục token cũ đã bị revoke; hoàn tất quy trình OAuth/credential mới.
- Invalidate cache client sau rollback hoặc token change.
- Chạy smoke test lại trong đúng environment.
- Theo dõi backlog, 429, API-level ok=false và delivery latency trước khi resume worker.

Giữ cấu hình và image version có thể rollback độc lập. Không để rollback image vô tình ghi đè secret mới hoặc khôi phục channel destination của môi trường khác.

## 15. Checklist triển khai theo môi trường

- Mỗi môi trường có profile và Slack destination được xác định rõ.
- Local/test/staging không có credential gửi tới channel production.
- Destination dùng channel ID và được xác minh thuộc đúng workspace/installation.
- Tenant/workspace mapping được kiểm tra trước khi gửi.
- Bot token, webhook URL, signing secret, app token và OAuth secret nằm trong secret manager hoặc secret injection.
- Secret không nằm trong source code, build args, image, log hoặc exception.
- Credential có owner, version và quy trình rotate/revoke.
- Spring ConfigurationProperties bind cấu hình tập trung và startup validation phát hiện thiếu/sai.
- delivery-mode và credential tương ứng được kiểm tra nhất quán.
- Slack SDK artifacts được pin và giữ cùng version line tương thích.
- Dependency tree/SBOM được kiểm tra trong quy trình build.
- Upgrade có unit test, Bolt routing test, integration test và staging smoke test.
- Liveness/readiness không gây restart loop khi Slack tạm thời lỗi.
- Smoke test xác nhận đúng workspace/channel sau deploy.
- Rollback giữ nguyên credential mới hợp lệ và không xóa outbox.
- Log/metric chỉ ghi thông tin chẩn đoán đã redacted.

Quản lý đích gửi, bí mật và phiên bản SDK theo môi trường giúp ngăn thông báo đi nhầm workspace, giảm nguy cơ lộ credential và làm cho deploy/rollback có thể dự đoán. Hãy dùng profile để chọn destination, secret manager để cấp credential đúng workload, ConfigurationProperties để validate cấu hình và một version Slack SDK được pin nhất quán. Sau mỗi thay đổi, xác minh installation/channel, chạy smoke test có kiểm soát và theo dõi delivery trước khi bật toàn bộ traffic.
