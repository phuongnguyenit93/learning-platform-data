# Tách bí mật, dữ liệu và kết quả kiểm thử khỏi môi trường production

Một bài kiểm thử Slack notification có thể gửi message thật, làm lộ token, ghi payload có dữ liệu khách hàng vào log hoặc ghi kết quả vào dashboard production nếu môi trường kiểm thử dùng chung credential và hạ tầng. Vì vậy, kiểm thử an toàn phải cô lập đồng thời ba nhóm tài nguyên: **bí mật xác thực**, **dữ liệu và dịch vụ phụ trợ**, và **kết quả quan sát/kiểm thử**.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring có thể dùng Incoming Webhooks, Web API, Slack SDK, Block Kit, Events API và Socket Mode. Mỗi cách tích hợp có credential và bề mặt tác động riêng. Một test chỉ cần xác minh cách dựng Block Kit không nên cần Bot Token thật; một test kiểm tra HMAC có thể dùng Signing Secret giả; một integration test gọi Slack thật phải dùng Slack app, workspace và channel sandbox được cấp riêng.

Mục tiêu là để một test thất bại, một job CI bị lộ log hoặc một developer chạy nhầm profile không thể gửi message vào channel production, truy cập dữ liệu production hay làm bẩn kết quả vận hành production.

## 1. Ba ranh giới phải được cô lập

Có ba nhóm tài nguyên cần tách biệt:

| Nhóm | Ví dụ | Rủi ro khi dùng chung production |
|---|---|---|
| Bí mật | Signing Secret, Bot/User Token, App-level Token, Incoming Webhook URL, OAuth client secret | Lộ credential, gọi API với quyền production, nhận callback từ app thật |
| Dữ liệu và dịch vụ | Workspace/channel, database, queue, cache, object storage, test fixture | Gửi nhầm cảnh báo, sửa dữ liệu thật, trộn tenant hoặc xử lý event production |
| Kết quả kiểm thử | JUnit XML, coverage, log, trace, metric, screenshot, artifact CI | Làm nhiễu dashboard/SLO, lộ payload hoặc ghi đè kết quả vận hành |

Không chỉ đổi tên Spring profile là đủ. Một profile test vẫn có thể gọi production nếu biến môi trường chứa Bot Token production hoặc URL production. Tương tự, một test database riêng vẫn có thể gửi Slack message thật nếu Slack adapter dùng credential lấy từ cấu hình mặc định.

Hãy thiết kế các ranh giới theo hướng fail closed: nếu thiếu cấu hình sandbox, sai môi trường hoặc đích gửi không nằm trong allowlist, test phải dừng trước khi thực hiện network call.

## 2. Tách Slack app và workspace theo môi trường

Nên tạo Slack app riêng cho development/test/sandbox và production. Cài app test vào workspace thử nghiệm riêng, rồi tạo channel chuyên dùng như `#app-test-notifications` hoặc `#integration-test`.

Ví dụ phân chia:

| Môi trường | Slack app | Workspace | Channel |
|---|---|---|---|
| Local unit test | Không cần Slack app thật | Không kết nối Slack | Mock client |
| Local integration test | App sandbox | Workspace thử nghiệm | Channel sandbox |
| CI integration test | App CI sandbox hoặc app sandbox dùng chung có kiểm soát | Workspace thử nghiệm | Channel CI |
| Staging | App staging riêng | Workspace staging/sandbox | Channel staging |
| Production | App production | Workspace production | Channel production |

Không dùng Bot Token production chỉ vì test chỉ gửi tới một channel “ít quan trọng”. Token production vẫn có quyền của installation production; một lỗi định tuyến hoặc cấu hình có thể gửi tới channel khác.

Nếu tổ chức chỉ có một workspace Slack, hãy tạo channel sandbox riêng, giới hạn thành viên và dùng Slack app/installation có scope tối thiểu. Tuy nhiên, workspace riêng tạo ranh giới mạnh hơn vì giảm khả năng một test đọc hoặc tương tác với dữ liệu production trong cùng workspace.

Dùng app sandbox riêng cho từng môi trường cần kiểm tra các điểm sau:

- Signing Secret khác nhau.
- Bot/User OAuth Token khác nhau.
- App-level Token khác nhau nếu kiểm thử Socket Mode.
- Incoming Webhook URL khác nhau.
- OAuth client secret và installation record riêng.
- Scope chỉ đủ cho test case cần chạy.
- Bot chỉ được mời vào các channel sandbox tương ứng.
- Không tái sử dụng production installation ID hoặc token trong cấu hình test.

Tên app và channel có thể thêm hậu tố DEV, TEST, STAGING để người vận hành nhận biết. Đây là tín hiệu trực quan, không thay thế việc tách credential và quyền.

## 3. Phân loại credential trước khi cấp cho test

Các credential Slack có chức năng khác nhau. Chỉ cấp loại credential mà test cần:

| Credential | Mục đích | Test thông thường | Integration test với Slack thật |
|---|---|---|---|
| Signing Secret | Xác minh request HTTP inbound | Dùng secret giả do test tự tạo | Dùng Signing Secret của app sandbox |
| Bot/User OAuth Token | Gọi Slack Web API | Mock Slack client hoặc HTTP server giả | Dùng token sandbox có scope tối thiểu |
| App-level Token | Mở Socket Mode connection | Mock transport hoặc bỏ qua Socket Mode | Dùng app-level token sandbox |
| Incoming Webhook URL | Gửi message tới channel được cấu hình | Mock HTTP endpoint | Dùng webhook sandbox |
| OAuth client secret | Đổi authorization code trong OAuth flow | Fake OAuth server hoặc mock client | Chỉ dùng trong test installation có kiểm soát |
| `response_url` / `trigger_id` | Phản hồi interaction hoặc mở view | Fixture giả | Chỉ lấy từ interaction sandbox hợp lệ |

Không đưa credential vào test fixture, source code, file YAML đã commit, command line argument hoặc output của CI. Không ghi token vào exception message.

Tên biến môi trường nên thể hiện môi trường và loại credential, ví dụ `SLACK_TEST_SIGNING_SECRET`, `SLACK_TEST_BOT_TOKEN`, `SLACK_TEST_APP_TOKEN`. Tên biến không tự tạo ra bảo mật; giá trị phải đến từ secret store hoặc credential sandbox được quản lý.

Không dùng production secret làm fallback khi biến test bị thiếu. Một cấu hình như “nếu SLACK_TEST_BOT_TOKEN rỗng thì lấy SLACK_BOT_TOKEN” có thể khiến test âm thầm gọi production.

## 4. Dùng secret giả cho unit test

Đa số test không cần credential Slack thật:

- Test dựng Block Kit chỉ cần kiểm tra JSON blocks.
- Test format text chỉ cần dữ liệu đầu vào.
- Test routing có thể dùng fake installation repository.
- Test retry cần mock response 429, timeout hoặc lỗi API.
- Test signature verifier có thể tự tính HMAC bằng secret giả.
- Test idempotency cần database test, không cần token Slack.

Ví dụ cấu hình test:

~~~yaml
# application-test.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:55432/slack_test
    username: slack_test
    password: local-test-database-password

app:
  environment: test
  slack:
    mode: mock
    app-id: A_TEST_ONLY
    workspace-id: T_TEST_ONLY
    allow-live-slack: false
    allowed-channel-ids:
      - C_TEST_ALERTS
~~~

Các ID và password trong ví dụ là dữ liệu local giả. Profile mock không cần Signing Secret hoặc Bot Token; test HMAC dùng secret giả trong test code, còn sandbox integration test lấy credential riêng từ secret store của job. Trong hệ thống thật, password database local cũng nên được tạo riêng cho môi trường local và không được dùng chung production.

Một unit test có thể inject secret giả trực tiếp:

~~~java
class SlackSignatureVerifierTest {
    private static final String TEST_SECRET =
            "unit-test-signing-secret";

    @Test
    void acceptsValidSignatureForRawBody() {
        byte[] body = "{\"type\":\"event_callback\"}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "1797142800";

        String signature = TestSlackSignatures.sign(
                TEST_SECRET,
                timestamp,
                body);

        SlackSignatureVerifier verifier =
                new SlackSignatureVerifier(
                        () -> TEST_SECRET,
                        Clock.fixed(
                                Instant.ofEpochSecond(1797142800),
                                ZoneOffset.UTC));

        assertThat(verifier.isValid(body, timestamp, signature))
                .isTrue();
    }
}
~~~

`TestSlackSignatures` là helper chỉ nằm trong source set test. Nó dùng cùng thuật toán HMAC mà verifier mong đợi, nhưng secret là dữ liệu giả. Test này không cần kết nối Slack.

Không copy Signing Secret thật vào fixture để “test giống production”. Thuật toán xác minh không phụ thuộc secret production; dùng secret giả vẫn kiểm tra được raw body, timestamp, chữ ký sai và constant-time comparison ở mức hành vi.

## 5. Dùng Spring profiles nhưng không coi profile là ranh giới bảo mật duy nhất

Spring profile giúp chọn cấu hình theo môi trường. Hãy chọn profile rõ ràng cho test:

~~~java
@SpringBootTest
@ActiveProfiles("test")
class SlackNotificationServiceTest {
    // Test-specific dependencies and assertions.
}
~~~

Không để test phụ thuộc profile đang hoạt động từ máy developer hoặc biến môi trường bên ngoài. `@ActiveProfiles("test")` làm ý định của test rõ ràng.

Cấu hình application-test.yml nên trỏ tới database, queue và endpoint mock riêng. Nếu có cấu hình application-prod.yml, test không được import hoặc kích hoạt nó. Không để một file cấu hình chung chứa production token rồi mong profile test ghi đè đúng trong mọi tình huống.

Có thể khai báo property class để kiểm tra cấu hình:

~~~java
@ConfigurationProperties(prefix = "app.slack")
@Validated
public record SlackProperties(
        @NotBlank String mode,
        @NotBlank String appId,
        @NotBlank String workspaceId,
        boolean allowLiveSlack,
        Set<String> allowedChannelIds) {
}
~~~

Ví dụ cấu hình kiểm tra môi trường:

~~~java
@Component
public class SlackEnvironmentGuard {
    public SlackEnvironmentGuard(
            Environment environment,
            SlackProperties properties) {

        boolean testProfile =
                Arrays.asList(environment.getActiveProfiles())
                        .contains("test");

        if (testProfile && properties.allowLiveSlack()) {
            throw new IllegalStateException(
                    "Live Slack delivery is disabled in test profile");
        }

        if (testProfile && !"mock".equals(properties.mode())) {
            throw new IllegalStateException(
                    "Test profile must use the mock Slack adapter");
        }
    }
}
~~~

Đây là guard mẫu. Nếu có sandbox integration test cần gửi Slack thật, hãy dùng profile riêng như `slack-sandbox`, yêu cầu opt-in rõ ràng và xác minh workspace/channel allowlist. Không nới guard của profile test để test thường có thể dùng live Slack.

`@Profile` và property validation giúp phát hiện cấu hình sai sớm, nhưng quyền cuối cùng vẫn nằm ở credential, network policy và allowlist của môi trường.

## 6. Chặn production destination ở tầng adapter

Đừng chỉ dựa vào developer nhớ không chạy test với channel production. Slack adapter nên nhận một destination đã được resolve từ cấu hình môi trường và kiểm tra trước khi gửi.

Một kiểu cấu hình destination:

~~~java
public record SlackDestination(
        String logicalName,
        String workspaceId,
        String channelId,
        EnvironmentName environment) {
}

public enum EnvironmentName {
    LOCAL,
    TEST,
    SANDBOX,
    STAGING,
    PRODUCTION
}
~~~

Guard có thể kiểm tra môi trường và allowlist:

~~~java
@Component
public class SlackDestinationGuard {
    private final SlackProperties properties;
    private final boolean testProfile;
    private final boolean productionProfile;

    public SlackDestinationGuard(
            Environment environment,
            SlackProperties properties) {
        this.properties = properties;
        List<String> profiles =
                Arrays.asList(environment.getActiveProfiles());
        this.testProfile = profiles.contains("test")
                || profiles.contains("slack-sandbox");
        this.productionProfile = profiles.contains("prod")
                || profiles.contains("production");
    }

    public void verify(SlackDestination destination) {
        if (testProfile
                && destination.environment() != EnvironmentName.LOCAL
                && destination.environment() != EnvironmentName.TEST
                && destination.environment() != EnvironmentName.SANDBOX) {
            throw new IllegalStateException(
                    "Test profiles may target only local, test or sandbox destinations");
        }

        if (destination.environment() == EnvironmentName.PRODUCTION
                && (!productionProfile || testProfile)) {
            throw new IllegalStateException(
                    "Production destination requires the production profile");
        }

        if (testProfile
                && destination.environment() == EnvironmentName.SANDBOX
                && !properties.allowLiveSlack()) {
            throw new IllegalStateException(
                    "Live sandbox delivery requires explicit opt-in");
        }

        if (!properties.workspaceId()
                .equals(destination.workspaceId())) {
            throw new IllegalArgumentException(
                    "Destination workspace is not allowed");
        }

        if (!properties.allowedChannelIds()
                .contains(destination.channelId())) {
            throw new IllegalArgumentException(
                    "Destination channel is not allowlisted");
        }
    }
}
~~~

Ví dụ cần import `Environment`, `List`, `Arrays` và các kiểu cấu hình tương ứng. Có thể đăng ký `SlackProperties` bằng `@ConfigurationPropertiesScan` ở ứng dụng hoặc `@EnableConfigurationProperties` trong cấu hình test.

Guard phải chạy trước network call. Không lấy channel_id tùy ý từ request hoặc fixture rồi gửi bằng Bot Token. Hãy resolve logical route như `INCIDENT_ALERTS_TEST` sang workspace/channel được cấu hình cho môi trường đó.

Trong sandbox integration test, cho phép live call chỉ khi đồng thời thỏa mãn:

- Profile là `slack-sandbox`.
- `allow-live-slack=true` được bật rõ ràng.
- Workspace ID bằng workspace sandbox đã cấu hình.
- Channel ID nằm trong allowlist sandbox.
- Credential được lấy từ secret store dành cho sandbox.
- Job có nhãn test và người chạy được phép truy cập secret.

Không dùng kiểm tra tiền tố của token như `xoxb-` để xác định production hay test. Token có cùng định dạng; môi trường phải được xác định từ cấu hình và nguồn cấp credential, không đoán từ chuỗi token.

## 7. Tách Slack client để unit test không thể gọi Slack thật

Đưa thao tác gửi sau một interface. Service nghiệp vụ phụ thuộc interface này thay vì tự tạo HTTP client hoặc gọi SDK trực tiếp:

~~~java
public interface SlackMessageSender {
    SlackSendResult send(SlackMessageCommand command);
}

public record SlackSendResult(
        boolean accepted,
        String channelId,
        String messageTs,
        String errorCode) {
}
~~~

Adapter production hoặc sandbox mới thực hiện network call. Unit test cung cấp fake:

~~~java
@TestConfiguration
public class SlackTestConfiguration {
    @Bean
    @Primary
    SlackMessageSender fakeSlackMessageSender() {
        return command -> new SlackSendResult(
                true,
                "C_TEST_ALERTS",
                "1797142800.000100",
                null);
    }
}
~~~

Dùng cấu hình này trong test:

~~~java
@SpringBootTest
@ActiveProfiles("test")
@Import(SlackTestConfiguration.class)
class NotificationWorkflowTest {
    @Autowired
    NotificationService notificationService;

    @Autowired
    SlackMessageSender slackMessageSender;

    @Test
    void createsNotificationWithoutCallingSlackNetwork() {
        notificationService.notifyDeploymentCompleted();

        // Assert domain state and fake sender interactions.
    }
}
~~~

Nếu cần xác minh request HTTP thực tế do Slack adapter tạo ra, dùng WireMock hoặc MockWebServer làm endpoint giả. Test có thể kiểm tra HTTP method, path, headers, JSON payload và cách parse response mà không gửi ra internet.

Không để constructor của Slack SDK tự khởi tạo client thật trong unit test rồi chỉ mock service ở tầng trên. Dependency injection phải đảm bảo test bean thay thế được adapter network trước khi test chạy.

Bean tạo Slack HTTP client thật nên chỉ được đăng ký trong profile có chủ đích gửi ra Slack, chẳng hạn `slack-sandbox`, `staging` hoặc `production`. Trong profile `test`, không tạo bean network client; fake adapter là implementation duy nhất của interface gửi.

## 8. Mock Slack API response và các tình huống lỗi

Với Web API, tạo response giả cho các trường hợp:

| Response giả | Điều cần xác minh |
|---|---|
| HTTP 200, `ok=true` | Delivery được chấp nhận và lưu `channel`/`ts` |
| HTTP 200, `ok=false`, `error=missing_scope` | Phân loại lỗi quyền app, không đánh dấu accepted |
| HTTP 429, có `Retry-After` | Lên lịch retry đúng thời điểm, không retry ngay liên tục |
| HTTP 5xx | Áp dụng retry policy có giới hạn và backoff |
| Connect timeout trước khi gửi | Xử lý như lỗi kết nối chưa gửi được nếu client xác định chắc chắn |
| Read timeout sau khi request có thể đã tới Slack | Đánh dấu kết quả `UNKNOWN`, tránh gửi trùng mù quáng |
| Response body không parse được | Không tự kết luận accepted |
| `channel`/`ts` thiếu khi `ok=true` | Ghi diagnostic theo hợp đồng response, không tạo reference giả |

Với Incoming Webhooks, mock HTTP 200 body `ok`, lỗi HTTP, timeout và body bất thường. Không dùng response Web API để giả lập webhook vì hai giao thức có response contract khác nhau.

Ví dụ WireMock test:

~~~java
stubFor(post(urlEqualTo("/api/chat.postMessage"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "ok": true,
                      "channel": "C_TEST_ALERTS",
                      "ts": "1797142800.000100"
                    }
                    """)));
~~~

Đoạn này giả định Slack client được cấu hình trỏ tới WireMock trong test. Không thay Slack API base URL bằng WireMock trong production profile. Giữ endpoint giả trong test configuration và xác minh adapter không nhận URL production từ biến môi trường ngoài ý muốn.

## 9. Tách dữ liệu kiểm thử khỏi dữ liệu production

Dùng dữ liệu tổng hợp cho phần lớn test:

- Workspace ID và channel ID giả.
- User ID giả theo fixture.
- Message text không chứa dữ liệu khách hàng thật.
- Incident ID và ticket ID được tạo riêng.
- Timestamp cố định hoặc clock giả.
- File đính kèm mẫu không có dữ liệu cá nhân.
- OAuth state và interaction reference được tạo mới trong mỗi test.

Không copy toàn bộ database production về máy developer hoặc CI chỉ để tạo fixture. Snapshot production có thể chứa tên, email, nội dung message, file, token metadata và thông tin tổ chức.

Nếu một tình huống thật khó tái tạo bằng dữ liệu tổng hợp, cần một quy trình xuất dữ liệu được phê duyệt, giảm thiểu trường dữ liệu và khử định danh trước khi đưa vào môi trường kiểm thử. Không để raw export trong repository, test report hoặc artifact CI. Tập dữ liệu đã khử định danh vẫn cần quyền truy cập và retention rõ ràng vì có thể còn khả năng tái nhận diện.

Không dùng production Slack channel làm nguồn fixture. Event thật có thể chứa nội dung nhạy cảm và ID của thành viên thật.

## 10. Cô lập tenant, workspace và channel trong fixture

Với hệ thống đa workspace, mỗi fixture nên khai báo rõ installation và tenant mà nó đại diện:

~~~java
public record SlackTestInstallation(
        String installationKey,
        String tenantKey,
        String workspaceId,
        String appId,
        Set<String> allowedChannelIds) {
}

static SlackTestInstallation testInstallation() {
    return new SlackTestInstallation(
            "install-test-01",
            "tenant-test-01",
            "T_TEST_ONLY",
            "A_TEST_ONLY",
            Set.of("C_TEST_ALERTS", "C_TEST_EVENTS"));
}
~~~

Test routing cần xác minh:

- Tenant A không thể resolve installation của tenant B.
- Workspace test không lấy token từ production installation.
- Channel không nằm trong allowlist bị từ chối trước network call.
- Channel ID trong payload inbound không tự thay đổi destination outbound.
- Một fixture không được chia sẻ mutable installation state với test khác.
- Mỗi test run có correlation ID và dữ liệu riêng nếu chạy song song.

Đừng chỉ kiểm tra tên channel như `#general-test`. Tên có thể trùng ở workspace khác. Dùng workspace ID và channel ID đã resolve từ installation sandbox.

## 11. Tách database, queue, cache và object storage

Test không nên ghi vào cùng tài nguyên lưu trữ với production. Cần phân biệt cả endpoint lẫn namespace:

| Tài nguyên | Production | Test |
|---|---|---|
| Database | Cluster/schema production | Testcontainers hoặc database test riêng |
| Queue/topic | Topic production | Broker/container và topic test riêng |
| Dead-letter queue | DLQ production | DLQ test có tên riêng |
| Redis/cache | Cluster production | Instance hoặc namespace test riêng |
| Object storage | Bucket production | Bucket/prefix test với quyền riêng |
| Scheduler/lock | Lock namespace production | Lock namespace theo test run |
| Event inbox/outbox | Database production | Database test, record tự dọn |
| Search/index | Index production | Index test riêng |

Ví dụ naming cho queue và object storage:

~~~text
slack-notifications-test
slack-notifications-test-dlq
slack-test-artifacts/<ci-run-id>/
slack-test-uploads/<test-run-id>/
~~~

Tên namespace không đủ nếu credential vẫn có quyền ghi vào production. Hãy dùng account/role riêng và chỉ cấp quyền trên database, bucket, queue hoặc namespace test.

Với Testcontainers, khởi tạo database mới cho test suite và hủy container khi kết thúc. Nếu dùng database dùng chung trong CI, tạo schema hoặc database theo build ID và dọn đúng phạm vi đó. Không chạy lệnh TRUNCATE hoặc xóa toàn bộ queue dùng chung khi test suite chạy song song.

Scheduler có thể tự kích hoạt gửi message khi test context khởi động. Tắt scheduler tự động trong test hoặc dùng clock/job trigger giả để test chủ động điều khiển thời điểm chạy.

## 12. Tách log, metrics và trace khỏi production

Kết quả test cũng là dữ liệu. Một test gửi metric `slack_delivery_failures_total` vào Prometheus production có thể làm dashboard và alert sai lệch. Một trace test chứa raw payload có thể đưa thông tin nhạy cảm vào tracing backend production.

Tách theo các lớp:

- Log: dùng appender/index hoặc collector test riêng; không gửi log test vào production index.
- Metrics: dùng registry riêng trong test; nếu export từ CI, gắn environment và không scrape vào production Prometheus.
- Traces: dùng in-memory exporter hoặc collector sandbox; không gửi span test tới production backend.
- Alert: tắt notification production trong test; không để test failure kích hoạt on-call thật.
- Audit: ghi vào database test, không ghi audit action giả vào hệ thống production.
- Dashboard: hiển thị test telemetry ở dashboard riêng hoặc lọc môi trường một cách bắt buộc.

Ví dụ cấu hình logging test có thể giảm payload và chỉ giữ correlation metadata:

~~~yaml
logging:
  level:
    root: WARN
    com.example.slack: DEBUG

management:
  metrics:
    export:
      simple:
        enabled: true
~~~

`SimpleMeterRegistry` hoặc registry trong bộ nhớ phù hợp cho test logic. Không thêm cấu hình Prometheus production vào `application-test.yml`.

Không chỉ dựa vào tag `environment=test` nếu collector vẫn ghi chung index và dashboard không lọc. Phân vùng backend hoặc credential riêng là ranh giới tốt hơn; tag môi trường là lớp phân loại bổ sung.

## 13. Không để log và test report làm lộ credential

Test thất bại thường in request/response để debug. Nếu interceptor log toàn bộ header hoặc body, nó có thể ghi Bot Token, Signing Secret, Webhook URL, OAuth code, `response_url` hoặc `trigger_id`.

Quy tắc log:

- Che hoặc loại bỏ `Authorization`, `Cookie`, Signing Secret và token.
- Không log nguyên Incoming Webhook URL vì URL đó mang quyền gửi.
- Không log OAuth authorization code, `state`, `response_url` hoặc `trigger_id`.
- Không dump toàn bộ request body khi signature sai.
- Không in environment variables vào log CI.
- Không đưa token vào assertion failure message.
- Không lưu file HAR, HTTP transcript hoặc screenshot có secret nếu chưa lọc.
- Không đưa nội dung Slack message có PII vào JUnit XML hoặc test report.

Có thể ghi `credential_source=ci_secret_store` và `credential_kind=bot_token` để chẩn đoán nguồn cấp mà không ghi giá trị credential.

Nếu test phát hiện credential bị lộ trong log hoặc artifact, hãy coi đó là sự cố credential: thu hồi/rotate credential tương ứng, xóa hoặc hạn chế artifact theo quy trình nội bộ và kiểm tra nơi credential đã được sử dụng.

## 14. Phân quyền CI để test không thể lấy production secret

CI pipeline nên chia job theo môi trường:

| Job | Quyền cần có | Không được có |
|---|---|---|
| Unit test | Không cần Slack secret | Production token và production webhook |
| Integration test với mock server | Test DB/container, dữ liệu giả | Slack credential thật |
| Slack sandbox test | Sandbox secret, sandbox workspace/channel | Production installation/token |
| Production deploy | Credential triển khai production theo approval | Không dùng chung secret scope với test job |

Các nguyên tắc CI:

1. Không cấp production secret cho pull request hoặc fork.
2. Unit test và mock integration test chạy không cần Slack credential.
3. Sandbox secret chỉ được cấp cho protected branch hoặc job được phê duyệt.
4. Production secret chỉ xuất hiện trong deployment/runtime job cần nó.
5. Không in environment hoặc secret context ra log.
6. Dùng short-lived credential hoặc workload identity nếu hệ thống hỗ trợ.
7. Hạn chế người có quyền sửa pipeline đồng thời đọc production secret.
8. Tách service account và permission theo job.
9. Kiểm tra artifact upload chỉ gồm report đã lọc.
10. Có quy trình revoke/rotate khi credential sandbox bị lộ.

Không truyền token qua command-line argument nếu có thể tránh, vì process list hoặc log runner có thể ghi lại. Dùng secret injection được CI hỗ trợ và đảm bảo script không bật chế độ in lệnh chứa secret.

## 15. Dùng test tag để phân biệt mock test và live sandbox test

Test suite nên chia rõ:

- Unit test: không network, không credential thật.
- Component/integration test: dùng database, broker và HTTP mock.
- Slack sandbox test: gọi Slack thật bằng app sandbox, chỉ chạy khi opt-in.
- Production smoke test: nếu tổ chức có quy trình riêng, không chạy trong test suite thông thường và phải có approval/guard riêng.

Ví dụ JUnit tag:

~~~java
@Tag("slack-sandbox")
class SlackSandboxDeliveryIT {
    @Test
    void postsMessageToSandboxChannel() {
        // Uses only the sandbox installation and allowlisted channel.
    }
}
~~~

Mặc định CI có thể chạy tags unit và integration nhưng loại tag slack-sandbox. Job sandbox phải yêu cầu biến opt-in rõ ràng và kiểm tra workspace/channel trước khi tạo Slack client.

Không đặt live sandbox test trong `@SpringBootTest` chung rồi hy vọng developer không chạy nhầm. Tách test class, profile, credentials và pipeline job.

Một test sandbox gửi message nên đánh dấu nội dung `[TEST]` và chứa run ID để dễ nhận diện, nhưng không gửi tới channel production. Sau test, có thể xóa message nếu app có quyền và policy cho phép; nếu không, dùng channel có retention phù hợp.

## 16. Kiểm tra event inbound bằng payload fixture đã ký bằng secret test

Để kiểm thử Events API hoặc interactive endpoint, tạo fixture JSON không chứa dữ liệu thật và tính chữ ký bằng Signing Secret giả. Với HTTP Events API, ký đúng raw body và timestamp. Test nên bao gồm:

- Chữ ký hợp lệ với raw body nguyên vẹn.
- Body bị thay đổi sau khi ký.
- Timestamp quá cũ hoặc ở tương lai vượt cửa sổ cho phép.
- Thiếu signature header hoặc timestamp header.
- `event_id` duplicate.
- Payload thuộc app/workspace không được cấu hình.
- Payload có event type không được subscribe.
- Interactive payload có `action_id` không nhận diện.
- Actor không thuộc tenant hoặc không có quyền.
- Callback trùng `interaction_key`.
- Payload lớn hơn giới hạn endpoint.

Với Socket Mode, dùng fake envelope và fake acknowledgement transport. Không cần App-level Token thật để test logic parse envelope, dedup `event_id` hoặc ACK `envelope_id`. Chỉ sandbox integration test mới cần mở kết nối Socket Mode thực.

Không dùng payload production đã ghi từ log làm fixture. Hãy tạo fixture tổng hợp, thay ID và xóa nội dung nhạy cảm.

## 17. Kiểm soát test side effects và cleanup

Test có thể tạo notification, outbox record, file, message sandbox hoặc callback. Hãy xác định rõ tài nguyên nào được tạo và ai chịu trách nhiệm dọn:

- Database record gắn `test_run_id`.
- Queue message dùng namespace test.
- Object storage dùng prefix riêng.
- Webhook/Slack message chỉ xuất hiện trong channel sandbox.
- Test installation không được cập nhật production installation.
- Temporary credential có thời hạn và được thu hồi sau test nếu phù hợp.

Dùng cleanup theo ID của test run:

~~~sql
DELETE FROM slack_notification_ack
WHERE delivery_id IN (
    SELECT id
    FROM slack_notification_delivery
    WHERE test_run_id = :test_run_id
);

DELETE FROM slack_notification_delivery
WHERE test_run_id = :test_run_id;
~~~

Đây là ví dụ cần điều chỉnh theo schema thực tế và thứ tự foreign key. Không xóa dữ liệu chỉ dựa trên `environment=test` nếu nhiều build đang chạy cùng database. Dùng `test_run_id` hoặc schema riêng để tránh xóa nhầm dữ liệu của job khác.

Không để cleanup job có quyền xóa bảng hoặc bucket production. Giới hạn quyền xóa ở đúng database/schema/bucket test.

## 18. Giữ test artifacts riêng và có retention

Kết quả kiểm thử có thể bao gồm:

- JUnit XML và test summary.
- JaCoCo coverage.
- Log đã lọc.
- Trace và HTTP mock transcript.
- Screenshot hoặc file snapshot.
- Payload fixture và JSON assertion.
- Report dependency/security scan.

Lưu các artifact vào khu vực CI hoặc storage test có quyền truy cập giới hạn. Đặt retention theo nhu cầu debug và chính sách dữ liệu. Không upload report vào bucket production, không import metric test vào SLO production và không dùng test audit event như audit event thật.

Tên artifact có thể gồm build ID và commit SHA để truy vết. Không đưa secret, raw Slack payload hoặc dữ liệu người dùng vào tên file hoặc metadata artifact.

Khi hiển thị coverage, phân biệt coverage của unit test, integration test và sandbox test. Một lần sandbox test gửi thành công không thay thế test xác minh retry, duplicate hoặc lỗi token.

## 19. Các guardrail nên được kiểm thử như một phần của test suite

Cô lập môi trường cần test tự động, không chỉ là quy ước trong tài liệu:

| Guardrail | Test mong đợi |
|---|---|
| Test profile không cho live Slack | Khởi tạo context với `allow-live-slack=true` phải fail |
| Test profile dùng mock adapter | Không có bean network Slack client trong context test thường |
| Workspace phải đúng allowlist | Workspace khác bị từ chối trước khi gọi client |
| Channel phải đúng allowlist | Channel không hợp lệ không tạo HTTP request |
| Production installation không thể resolve trong test | Resolver trả lỗi và không fallback |
| Thiếu test secret | Test fail fast, không đọc production secret |
| DB test riêng | Test ghi dữ liệu vào database/schema test |
| Queue test riêng | Message test không xuất hiện trong production topic |
| Metrics registry riêng | Counter test không tăng trong production registry |
| Log sanitizer | Token và webhook URL không xuất hiện trong captured logs |
| Artifact filter | Report không chứa raw payload hoặc credential |
| Sandbox tag | CI job thường không chạy live Slack test |
| CI secret boundary | Pull request từ fork không nhận sandbox/prod secret |
| Cleanup scope | Cleanup chỉ xóa record có đúng `test_run_id` |

Ví dụ test guard:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(SlackProperties.class)
@Import(SlackEnvironmentGuard.class)
static class GuardTestConfiguration {
}

@Test
void testProfileRejectsLiveSlackDelivery() {
    ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withInitializer(context ->
                            context.getEnvironment().setActiveProfiles("test"))
                    .withPropertyValues(
                            "app.slack.mode=mock",
                            "app.slack.app-id=A_TEST_ONLY",
                            "app.slack.workspace-id=T_TEST_ONLY",
                            "app.slack.allowed-channel-ids[0]=C_TEST_ALERTS",
                            "app.slack.allow-live-slack=true");

    runner.withUserConfiguration(GuardTestConfiguration.class)
        .run(context -> assertThat(context)
                .hasFailed());
}
~~~

Đây là minh họa cho ý tưởng fail fast; cách đăng ký `@ConfigurationProperties` và bean trong test cần khớp cấu hình Spring Boot của dự án.

## 20. Quy trình chạy test an toàn

Một pipeline có thể thực hiện theo thứ tự:

~~~mermaid
flowchart TD
    A[Checkout source] --> B[Load test-only configuration]
    B --> C[Start isolated database and broker]
    C --> D[Run unit tests with fake Slack client]
    D --> E[Run integration tests with HTTP mock]
    E --> F{Sandbox test explicitly enabled?}
    F -->|No| H[Publish sanitized test artifacts]
    F -->|Yes| G[Validate sandbox app, workspace and channel]
    G --> I[Load sandbox-only credentials]
    I --> J[Run tagged Slack sandbox tests]
    J --> H
    H --> K[Cleanup by test run ID]
~~~

Mỗi bước phải giữ quyền tối thiểu. Job unit test không cần đọc secret Slack. Job sandbox chỉ nhận secret sandbox sau khi xác minh opt-in và protected environment. Job deploy production là luồng riêng.

Nếu một bước không xác định được môi trường hoặc credential source, pipeline nên fail. Không tự chuyển sang profile production để “hoàn tất test”.

## 21. Checklist trước khi merge và triển khai

- [ ] Unit test không cần Slack credential thật.
- [ ] Signing Secret giả được dùng để test HMAC.
- [ ] Slack app, workspace và channel sandbox được tách khỏi production.
- [ ] Bot Token, App-level Token và Webhook URL sandbox được cấp riêng.
- [ ] Không có fallback từ test secret sang production secret.
- [ ] Test profile được kích hoạt rõ ràng.
- [ ] Slack client có fake/mock adapter mặc định trong test.
- [ ] Live sandbox test có tag, opt-in và allowlist riêng.
- [ ] Workspace/channel được xác minh trước network call.
- [ ] Database, queue, cache, storage và DLQ có namespace test riêng.
- [ ] Fixture dùng dữ liệu tổng hợp hoặc đã khử định danh theo quy trình.
- [ ] Log, metrics, trace và audit test không đi vào backend production.
- [ ] Token, Signing Secret, Webhook URL và raw payload không xuất hiện trong log/report.
- [ ] CI unit test không được cấp production secret.
- [ ] Sandbox secret chỉ cấp cho protected job cần thiết.
- [ ] Test artifacts được lưu riêng và có retention.
- [ ] Cleanup giới hạn theo test run ID.
- [ ] Guardrail chặn production profile, installation và destination đã có test.
- [ ] Test thất bại không gửi alert tới on-call production.

Cô lập test không chỉ là tạo một profile test. Hãy tách credential, Slack installation, dữ liệu, database/queue, telemetry và artifacts; sau đó kiểm thử các guardrail ngăn test chạm production. Với cách đó, test có thể mô phỏng lỗi gửi, retry, callback và Block Kit một cách sát thực tế mà không dùng quyền hoặc dữ liệu production.

## Tài liệu tham khảo

- [Spring Boot externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Slack API authentication](https://docs.slack.dev/authentication/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack API testing guidance](https://docs.slack.dev/tools/java-slack-sdk/guides/)
