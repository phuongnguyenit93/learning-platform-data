# Mock HTTP bằng WireMock hoặc MockWebServer thay cho gửi thật trong kiểm thử tự động

## Kiểm thử Slack qua HTTP giả lập

Ứng dụng Java/Spring gửi thông báo Slack qua HTTP. Một bài test tự động không cần đăng message vào workspace thật để xác minh ứng dụng tạo đúng request, gửi đúng channel, định dạng Block Kit hợp lệ hoặc xử lý response lỗi. Có thể dựng HTTP server cục bộ bằng **WireMock** hoặc **MockWebServer**, cho server trả response đã định trước rồi kiểm tra request mà ứng dụng thực sự gửi.

Cách này giúp test chạy ổn định trong CI, không phụ thuộc mạng Internet, Slack workspace, bot token production hay trạng thái channel. Nó cũng cho phép chủ động tái hiện các tình huống khó tạo trên Slack thật như HTTP 429, timeout, connection reset, response JSON sai định dạng và lỗi xảy ra sau khi request đã được gửi.

```mermaid
flowchart LR
    A[JUnit test] --> B[Notification service]
    B --> C[Slack HTTP adapter]
    C -->|HTTP localhost| D[WireMock / MockWebServer]
    D -->|Response fixture| C
    C --> E[Result handler]
    E --> F[Assertions: request, state, retry]
```

Nguyên tắc là test HTTP contract ở ranh giới của ứng dụng: kiểm tra method, path, headers, body, response mapping và hành vi khi transport lỗi. Slack thật chỉ cần thiết cho một số smoke test có kiểm soát trên workspace staging; không nên dùng làm dependency cho toàn bộ unit test hoặc integration test chạy mỗi commit.

## Chọn đúng lớp kiểm thử

Không phải mọi test đều cần dựng HTTP server. Chọn công cụ theo điều cần xác minh:

| Loại test | Phạm vi | Công cụ phù hợp | Có gọi Slack thật? |
|---|---|---|---|
| Unit test formatter | Tạo text, mrkdwn, Block Kit và destination | JUnit, AssertJ | Không |
| Unit test business service | Phân loại sự kiện, chọn channel, priority, idempotency | Mockito hoặc fake gateway | Không |
| HTTP adapter contract test | HTTP method/path/header/body và response mapping | WireMock hoặc MockWebServer | Không |
| Spring integration test | Wiring, configuration, serialization, repository và HTTP adapter | `@SpringBootTest` + WireMock/MockWebServer + DB test | Không |
| End-to-end staging smoke test | App installation, scope, membership, message thực tế | Workspace staging | Có, có giới hạn |

Mock gateway bằng Mockito hữu ích khi chỉ cần kiểm tra business service gọi đúng interface. Nhưng mock method `slackGateway.send()` không chứng minh HTTP adapter tạo đúng URL, `Authorization` header hoặc JSON. Dùng HTTP mock server khi cần kiểm tra hợp đồng giao tiếp thật ở tầng HTTP.

Không gọi test dùng workspace staging là “unit test”. Test đó có thể bị ảnh hưởng bởi rate limit, permission, network, channel archive hoặc thay đổi cấu hình bên ngoài.

## Đặt một ranh giới HTTP rõ ràng trong ứng dụng

Notification service nên gọi một interface gateway. Gateway chịu trách nhiệm serialize request, gắn header, gọi Slack và chuyển response thành kết quả nội bộ. Business service không nên tự tạo URL hoặc thao tác HTTP ở nhiều nơi.

Ví dụ interface:

```java
public interface SlackGateway {
    SlackSendResult postMessage(SlackMessage message);
}

public record SlackMessage(
    String channelId,
    String text,
    List<Map<String, Object>> blocks
) {}

public record SlackSendResult(
    boolean ok,
    String channelId,
    String messageTs,
    String error
) {}
```

Business service có thể nhận `SlackGateway` qua constructor injection. Trong unit test, truyền fake gateway hoặc Mockito mock; trong HTTP contract test, tạo implementation thật của gateway nhưng cấu hình base URL trỏ tới server giả lập.

### Cấu hình endpoint theo môi trường

Đừng hard-code `https://slack.com/api` trong mọi lớp. Đưa API base URL vào cấu hình để test thay bằng URL localhost:

```yaml
slack:
  api-base-url: https://slack.com/api
```

Trong test, cấu hình giá trị như `http://127.0.0.1:9090/api`. Không thay URL bằng cách sửa production configuration toàn cục hoặc dùng một biến môi trường cá nhân có thể bị commit nhầm.

Với Incoming Webhooks, URL thường là URL riêng cho từng webhook và có dạng path riêng. Hãy inject endpoint vào adapter qua cấu hình test, không dùng webhook URL thật trong fixture. Có thể kiểm tra phần body và HTTP response bằng server giả lập tương tự Web API.

## Ví dụ HTTP adapter bằng Spring `RestClient`

Để minh họa cách kiểm tra HTTP, adapter có thể dùng Spring `RestClient`. Nếu dự án dùng Slack SDK for Java, vẫn giữ một gateway boundary tương đương; cấu hình endpoint mock theo khả năng của phiên bản SDK đã pin hoặc dùng test double ở tầng SDK khi không thể thay endpoint một cách an toàn.

Ví dụ adapter rút gọn:

```java
public class SlackHttpGateway implements SlackGateway {
    private final RestClient client;

    public SlackHttpGateway(
            RestClient.Builder builder,
            URI apiBaseUrl,
            String botToken) {
        this.client = builder
            .baseUrl(apiBaseUrl.toString())
            .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
            .defaultHeader(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }

    @Override
    public SlackSendResult postMessage(SlackMessage message) {
        Map<String, Object> body = new HashMap<>();
        body.put("channel", message.channelId());
        body.put("text", message.text());
        if (message.blocks() != null && !message.blocks().isEmpty()) {
            body.put("blocks", message.blocks());
        }

        SlackApiResponse response = client.post()
            .uri("/chat.postMessage")
            .body(body)
            .retrieve()
            .body(SlackApiResponse.class);

        if (response == null) {
            throw new SlackTransportException("Empty Slack response");
        }

        return new SlackSendResult(
            response.ok(),
            response.channel(),
            response.ts(),
            response.error()
        );
    }
}

public record SlackApiResponse(
    boolean ok,
    String channel,
    String ts,
    String error
) {}
```

Đây là adapter minh họa, không phải yêu cầu thay Slack SDK bằng `RestClient`. `retrieve()` mặc định chuyển HTTP 4xx/5xx thành exception của Spring; nếu cần ánh xạ 429 và `Retry-After`, hãy cài `onStatus(...)` hoặc dùng `exchange(...)` để đọc status/header trước khi chuyển thành lỗi nội bộ. Production code cũng cần timeout, xử lý JSON lỗi và response `ok=false`; kiểm tra `channel`/`ts` khi `ok=true`. Không để token xuất hiện trong exception hoặc log. Nếu dùng Slack SDK, giữ cùng nguyên tắc: business code gọi gateway, adapter SDK được cấu hình để test không thể gửi ra Internet.

## WireMock: dựng endpoint giả lập và kiểm tra request

WireMock cho phép định nghĩa stub theo HTTP method, path, header và body, sau đó kiểm tra request đã tới server. Nó phù hợp khi muốn viết contract test dễ đọc hoặc tái sử dụng fixture response.

### Dependency cho JUnit 5

Với Maven, thêm WireMock JUnit Jupiter ở test scope. Pin version tương thích với Java và dependency policy của dự án:

```xml
<dependency>
  <groupId>org.wiremock</groupId>
  <artifactId>wiremock-standalone</artifactId>
  <version>${wiremock.version}</version>
  <scope>test</scope>
</dependency>
```

Nếu dự án dùng artifact JUnit Jupiter riêng của WireMock, dùng đúng artifact/version theo tài liệu WireMock hiện hành. Không thêm đồng thời nhiều distribution WireMock có class trùng nhau.

### Test `chat.postMessage` thành công

Ví dụ dưới đây dùng extension với dynamic port để không phụ thuộc port cố định:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;

import com.github.tomakehurst.wiremock.junit5.WireMockExtension;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;

class SlackHttpGatewayTest {
    @RegisterExtension
    static WireMockExtension slackServer = WireMockExtension.newInstance()
        .options(wireMockConfig().dynamicPort())
        .build();

    @Test
    void postsMessageAndStoresSlackIdentifiers() {
        slackServer.stubFor(post(urlEqualTo("/api/chat.postMessage"))
            .withHeader("Authorization", equalTo("Bearer test-bot-credential"))
            .withHeader("Content-Type", containing("application/json"))
            .withRequestBody(matchingJsonPath("$.channel", equalTo("C_TEST")))
            .withRequestBody(matchingJsonPath("$.text", equalTo("Ticket SUP-42 cần xử lý")))
            .willReturn(okJson("""
                {
                  "ok": true,
                  "channel": "C_TEST",
                  "ts": "1734000000.000100"
                }
                """)));

        SlackHttpGateway gateway = new SlackHttpGateway(
            RestClient.builder(),
            URI.create(slackServer.baseUrl() + "/api"),
            "test-bot-credential"
        );

        SlackSendResult result = gateway.postMessage(
            new SlackMessage("C_TEST", "Ticket SUP-42 cần xử lý", List.of())
        );

        assertThat(result.ok()).isTrue();
        assertThat(result.channelId()).isEqualTo("C_TEST");
        assertThat(result.messageTs()).isEqualTo("1734000000.000100");

        slackServer.verify(1, postRequestedFor(urlEqualTo("/api/chat.postMessage")));
    }
}
```

Các import/package có thể thay đổi theo WireMock version được chọn. Đoạn code giả định adapter dùng base URL kết thúc bằng `/api` và URI method là `/chat.postMessage`. Test token là chuỗi giả, không phải token hợp lệ; nó chỉ dùng để xác minh header đã được gắn.

Test này xác nhận:

- Request đi đúng method/path.
- Header Authorization có đúng loại credential giả lập.
- Body JSON chứa channel và text mong đợi.
- Adapter ánh xạ `ok`, `channel`, `ts` từ response.
- Không cần gọi Slack thật.

### Kiểm tra Block Kit và payload

WireMock hỗ trợ JSONPath matcher. Có thể kiểm tra `blocks` chứa đúng loại block và action ID mà không so sánh nguyên chuỗi JSON theo thứ tự key:

```java
slackServer.stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .withRequestBody(matchingJsonPath("$.blocks[0].type", equalTo("header")))
    .withRequestBody(matchingJsonPath(
        "$..action_id",
        containing("ticket_acknowledge")
    ))
    .willReturn(okJson("""
        {"ok":true,"channel":"C_TEST","ts":"1734000000.000101"}
        """)));
```

Nếu cần xác minh đầy đủ payload, parse request body thành JSON trong assertion và kiểm tra các field cụ thể. Tránh so sánh JSON raw string nếu thứ tự key hoặc khoảng trắng không thuộc hợp đồng.

## MockWebServer: kiểm tra request và mô phỏng transport

MockWebServer của OkHttp cung cấp hàng đợi response và cho phép lấy lại `RecordedRequest`. Nó rất phù hợp khi muốn kiểm tra request thực tế và mô phỏng response theo thứ tự.

### Dependency

Thêm MockWebServer ở test scope, dùng cùng version với OkHttp mà dự án đã chọn:

```xml
<dependency>
  <groupId>com.squareup.okhttp3</groupId>
  <artifactId>mockwebserver</artifactId>
  <version>${okhttp.version}</version>
  <scope>test</scope>
</dependency>
```

Nếu adapter dùng `RestClient`, MockWebServer vẫn có thể làm HTTP server cục bộ độc lập với HTTP client. Không cần đổi production code sang OkHttp chỉ để sử dụng MockWebServer.

### Kiểm tra request bằng `RecordedRequest`

```java
class SlackMockWebServerTest {
    private MockWebServer server;
    private SlackGateway gateway;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();
        gateway = new SlackHttpGateway(
            RestClient.builder(),
            server.url("/api").uri(),
            "test-bot-credential"
        );
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }

    @Test
    void sendsExpectedHttpRequest() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"ok":true,"channel":"C_TEST","ts":"1734000000.000100"}
                """));

        SlackSendResult result = gateway.postMessage(
            new SlackMessage("C_TEST", "Hello from test", List.of())
        );

        RecordedRequest request = server.takeRequest(1, TimeUnit.SECONDS);
        assertThat(request).isNotNull();
        assertThat(request.getMethod()).isEqualTo("POST");
        assertThat(request.getPath()).isEqualTo("/api/chat.postMessage");
        assertThat(request.getHeader("Authorization"))
            .isEqualTo("Bearer test-bot-credential");
        assertThat(request.getBody().readUtf8()).contains("\"channel\":\"C_TEST\"");
        assertThat(result.ok()).isTrue();
    }
}
```

Đoạn code là ví dụ khung; cần import `MockWebServer`, `MockResponse`, `RecordedRequest`, JUnit và AssertJ. Trong `@AfterEach`, đóng server ngay cả khi assertion thất bại; có thể dùng JUnit extension hoặc `try/finally` để bảo đảm cleanup. Với test song song, mỗi test nên có server/port riêng.

### Chọn WireMock hay MockWebServer?

| Tiêu chí | WireMock | MockWebServer |
|---|---|---|
| Stub theo path/header/body | Rất thuận tiện với matcher DSL | Dùng response queue hoặc Dispatcher |
| Verify request | Có `verify` và request journal | Đọc `RecordedRequest` |
| Mô phỏng nhiều response theo thứ tự | Có scenario/state và stubbing | `enqueue` theo thứ tự |
| Mô phỏng network fault | Có fault/delay options | Có socket policy và response delay |
| Tập trung HTTP contract | Phù hợp | Phù hợp |
| Dễ kết hợp OkHttp stack | Độc lập client | Thuận tiện vì cùng hệ sinh thái OkHttp |

Chọn một công cụ phù hợp với test stack của dự án. Không cần cài cả hai nếu chúng không mang lại giá trị riêng. WireMock thường tiện khi có nhiều endpoint và matcher; MockWebServer gọn khi muốn kiểm tra request/response tuần tự.

## Mô phỏng response lỗi của Slack

Slack Web API có thể trả HTTP `200` nhưng JSON `ok:false`. Đây là trường hợp quan trọng cần test vì code chỉ kiểm tra HTTP status sẽ đánh dấu gửi thành công sai.

Ví dụ WireMock stub:

```java
slackServer.stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .willReturn(okJson("""
        {
          "ok": false,
          "error": "not_in_channel"
        }
        """)));
```

Kỳ vọng:

- Adapter trả kết quả thất bại hoặc ném exception domain đã định nghĩa.
- Delivery không chuyển sang `SLACK_ACCEPTED`/`SENT`.
- Lỗi được phân loại thành lỗi cấu hình hoặc membership phù hợp.
- Không retry liên tục cùng token/channel khi nguyên nhân chưa thay đổi.

### Test HTTP 429 và `Retry-After`

Rate limit là phản hồi HTTP, thường có header `Retry-After`. Test cần xác minh adapter/handler đọc được status và header, sau đó đưa delivery về thời điểm retry phù hợp.

```java
server.enqueue(new MockResponse()
    .setResponseCode(429)
    .setHeader("Retry-After", "30")
    .setHeader("Content-Type", "application/json")
    .setBody("{\"ok\":false,\"error\":\"ratelimited\"}"));
```

Không dùng `Thread.sleep(30_000)` trong test. Inject `Clock`, scheduler hoặc retry policy để kiểm tra `nextAttemptAt` bằng thời gian giả. Test xác nhận request thứ hai không được gửi trước thời điểm cooldown và được phép chạy sau thời điểm đó theo policy.

### Test lỗi 5xx, response hỏng và timeout

Các kịch bản nên được dựng cục bộ:

- HTTP `500` hoặc `503` với JSON lỗi.
- HTTP `200` nhưng body không phải JSON hợp lệ.
- Body rỗng hoặc response bị cắt giữa chừng.
- Connection reset sau khi server nhận request.
- Server không trả response trong thời gian timeout.
- Response đến chậm hơn timeout của client.

Với WireMock, có thể dùng fault và fixed delay. Với MockWebServer, có thể dùng socket policy như `DISCONNECT_AFTER_REQUEST` hoặc `NO_RESPONSE` và response delay. Tên enum/API cần theo phiên bản thư viện.

Điểm quan trọng là phân biệt lỗi chắc chắn trước khi request được gửi với kết quả chưa xác định sau khi server có thể đã nhận request. Nếu timeout xảy ra sau side effect Slack, delivery có thể phải chuyển `UNKNOWN` và reconciliation trước khi retry để tránh duplicate.

## Test Incoming Webhooks mà không đăng message thật

Incoming Webhook là một HTTP POST tới URL riêng, nhưng vẫn có thể kiểm tra hoàn toàn bằng server giả lập. Trong test, cấu hình webhook endpoint trỏ về WireMock hoặc MockWebServer và dùng body response giả như `ok`.

Các assertion nên gồm:

- Method là POST.
- Body là JSON hợp lệ và có `text`/`blocks` theo hợp đồng.
- Không gửi thêm bot token vào header nếu webhook contract không yêu cầu.
- Không log URL webhook hoặc ghi nó vào fixture.
- HTTP status/body được ánh xạ đúng sang kết quả delivery.
- Không tự tạo `channel` hoặc `ts` nếu response webhook không cung cấp.

Ví dụ body response:

```text
HTTP/1.1 200 OK
Content-Type: text/plain

ok
```

Nếu ứng dụng hỗ trợ cả Web API và webhook, nên có test contract riêng cho mỗi transport. Không tái sử dụng fixture response Web API JSON `{ "ok": true, "channel": ..., "ts": ... }` cho Incoming Webhook nếu response thật của webhook không có cấu trúc đó.

## Kiểm thử retry mà không chờ thời gian thật

Retry policy nên được tách khỏi HTTP adapter. Adapter báo lỗi có cấu trúc như `RATE_LIMITED`, `TRANSIENT_FAILURE`, `PERMANENT_FAILURE` hoặc `UNKNOWN`; retry scheduler quyết định `nextAttemptAt` dựa trên policy và header.

Ví dụ một kết quả lỗi:

```java
public record SlackHttpFailure(
    int statusCode,
    String slackError,
    Duration retryAfter,
    boolean outcomeUnknown
) {}
```

Trong test:

1. Dùng `Clock.fixed` hoặc `Clock.offset` để cố định thời gian.
2. Stub HTTP 429 với `Retry-After: 30`.
3. Gọi service một lần và kiểm tra delivery ở `RETRY_WAIT`.
4. Xác nhận `nextAttemptAt` bằng thời gian hiện tại cộng 30 giây theo policy.
5. Di chuyển clock giả qua mốc đó và kích hoạt scheduler một cách trực tiếp.
6. Kiểm tra số request thực tế và attempt count.

Không tạo test phụ thuộc vào `sleep`, timer thật hoặc thứ tự thread không xác định. Với exponential backoff, inject random/jitter source có thể kiểm soát được để test biên và giới hạn retry một cách lặp lại.

## Tích hợp WireMock với Spring Boot

Trong Spring integration test, cần đảm bảo bean HTTP client nhận base URL của WireMock. Có thể khởi động server trên dynamic port rồi đăng ký property trước khi context tạo bean.

Ví dụ ý tưởng với `@DynamicPropertySource`:

```java
@SpringBootTest
class SlackNotificationIntegrationTest {
    static final WireMockServer wireMock = new WireMockServer(
        wireMockConfig().dynamicPort()
    );

    static {
        wireMock.start();
    }

    @DynamicPropertySource
    static void slackProperties(DynamicPropertyRegistry registry) {
        registry.add("slack.api-base-url", wireMock::baseUrl);
        registry.add("slack.bot-token", () -> "test-bot-credential");
    }

    @AfterAll
    static void stopWireMock() {
        wireMock.stop();
    }
}
```

Đây là skeleton; cần đảm bảo lifecycle của WireMock server bao trùm Spring context và không khởi động lại server giữa các test dùng chung context. Trong dự án lớn, dùng JUnit extension hoặc Spring bean lifecycle có thể sạch hơn. Test property phải ghi đè đúng property được production bean sử dụng.

Một kiểm thử tích hợp hữu ích đi qua controller/service, lưu delivery vào repository test, gọi gateway thật trong ứng dụng và nhận response từ WireMock. Như vậy có thể xác minh wiring, serialization, transaction và status mapping mà không cần Slack thật.

## Ngăn test vô tình gọi Slack thật

Đây là yêu cầu an toàn quan trọng của test tự động. Một cấu hình sai có thể khiến test gửi message vào channel production hoặc làm lộ credential trong CI.

Các biện pháp phòng vệ:

- Dùng credential giả như `test-bot-credential`, không lấy token production từ environment trong test profile.
- Cấu hình endpoint mặc định của test là loopback/dynamic port.
- Fail fast nếu test profile phát hiện hostname là `slack.com` hoặc webhook domain thật.
- Không cho phép fallback sang production endpoint khi property mock bị thiếu.
- Không dùng `@TestPropertySource` chứa webhook URL thật.
- Không chạy test staging trong pipeline unit-test thông thường.
- Không log header Authorization hoặc webhook URL khi test thất bại.
- Dùng network policy của CI để hạn chế outbound Internet cho job unit test nếu phù hợp.

Ví dụ guard đơn giản:

```java
static void assertLocalTestEndpoint(URI endpoint) {
    String host = endpoint.getHost();
    boolean local = "localhost".equals(host)
        || "127.0.0.1".equals(host)
        || "::1".equals(host);

    if (!local) {
        throw new IllegalStateException(
            "Automated Slack tests must use a local mock endpoint"
        );
    }
}
```

Guard này là ví dụ cơ bản. Nếu test server dùng hostname/container network riêng, hãy allowlist đúng host test đã cấu hình. Không cho phép mọi hostname chỉ vì chúng không chứa `slack.com`; mục tiêu là chỉ chấp nhận endpoint mock được kiểm soát.

## Test các response và lỗi cần có

Một bộ contract test cho Slack adapter nên bao phủ tối thiểu:

| Tình huống | Response giả lập | Kết quả cần xác minh |
|---|---|---|
| Gửi message thành công | HTTP 200, `ok:true`, `channel`, `ts` | Lưu đúng định danh resource |
| Lỗi membership | HTTP 200, `ok:false`, `not_in_channel` | Không đánh dấu sent; chờ sửa membership |
| Channel không tồn tại/không truy cập được | HTTP 200, `ok:false`, `channel_not_found` | Chặn cấu hình đích; không retry mù |
| Payload Block Kit sai | HTTP 200, `ok:false`, `invalid_blocks` | Phân loại lỗi payload |
| Rate limit | HTTP 429, `Retry-After` | Lên lịch retry đúng thời điểm |
| Slack tạm lỗi | HTTP 500/503 | Retry có giới hạn hoặc đánh dấu unknown tùy thời điểm side effect |
| Timeout | Không có response | Không giả định request chưa được Slack xử lý |
| JSON hỏng | HTTP 200, body không parse được | Báo lỗi protocol, không ghi success |
| Response rỗng | HTTP 204 hoặc body rỗng không theo contract | Không tự suy ra `ok:true` |
| Webhook accepted | HTTP 200, body `ok` | Lưu acknowledgment; không tạo `ts` giả |
| Webhook bị từ chối | HTTP 4xx/body lỗi | Phân loại lỗi cấu hình/credential |
| Upload URL/complete | Response từng bước thành công/thất bại | Lưu `file_id` và trạng thái từng giai đoạn |

Test thêm trường hợp JSON có field thừa để bảo đảm parser không hỏng khi Slack bổ sung metadata không ảnh hưởng tới ứng dụng. Với field bắt buộc bị thiếu, adapter phải xử lý rõ ràng thay vì âm thầm ghi giá trị rỗng.

## Fixture và dữ liệu test

Fixture nên nhỏ, có tính đại diện và không chứa dữ liệu production. Có thể lưu JSON response mẫu trong `src/test/resources`, nhưng chỉ trong phạm vi test của dự án và không tạo fixture chứa token hoặc URL capability thật.

Ví dụ response fixture:

```json
{
  "ok": true,
  "channel": "C_TEST",
  "ts": "1734000000.000100"
}
```

Với fixture Block Kit, dùng channel ID giả, ticket ID giả và nội dung không nhạy cảm. Với upload, dùng file bytes tổng hợp nhỏ và `file_id` giả. Không sao chép nguyên response production vào repository vì response có thể chứa tên người dùng, nội dung ticket, file metadata hoặc URL có quyền truy cập.

Khi fixture cần thay đổi theo Slack API version, ghi rõ mục đích fixture và test parser. Không dùng một fixture khổng lồ làm oracle cho mọi test; tách response success, API error, 429, malformed response và upload lifecycle.

## Khi nào cần gọi Slack thật?

Mock server kiểm tra ứng dụng tuân thủ HTTP contract đã mô phỏng. Nó không chứng minh Slack workspace thực tế đã cài app đúng, token có scope cần thiết, bot đã được mời vào channel hoặc Slack chấp nhận mọi schema mới nhất.

Một số smoke test có kiểm soát trên workspace staging vẫn hữu ích để xác minh:

- OAuth installation và token scope.
- Bot membership trong channel staging.
- Block Kit hiển thị đúng trên Slack client.
- Thread reply, file sharing và message update hoạt động với cấu hình app thật.
- Events API và Interactivity Request URL nhận được request thật.

Giữ các smoke test này riêng khỏi test tự động chạy mỗi commit. Dùng channel staging, nội dung thử nghiệm, credential giới hạn quyền, cleanup sau test và rate limit thấp. Không dùng workspace production làm môi trường test mặc định.

## Checklist trước khi phát hành

- [ ] Business service gọi qua `SlackGateway` hoặc ranh giới adapter tương đương.
- [ ] API base URL và webhook endpoint có thể cấu hình sang localhost trong test.
- [ ] WireMock hoặc MockWebServer được khai báo ở test scope và có version được pin.
- [ ] Test xác minh method, path, headers và JSON body.
- [ ] Test kiểm tra `ok:false` dù HTTP status là 200.
- [ ] Test bao phủ 429/`Retry-After`, 5xx, timeout, reset và malformed response.
- [ ] Retry dùng Clock/scheduler giả; không `Thread.sleep()` dài.
- [ ] Test Incoming Webhook có contract riêng với Web API.
- [ ] Test file upload phân biệt cấp URL, upload bytes và complete.
- [ ] Token trong test là giả; không đọc credential production.
- [ ] Automated test fail fast nếu endpoint không phải mock local được phép.
- [ ] Log và assertion không làm lộ Authorization header hoặc capability URL.
- [ ] Fixture không chứa payload production hoặc dữ liệu cá nhân.
- [ ] Smoke test workspace staging được tách riêng và có cleanup.

## Kết luận

WireMock và MockWebServer cho phép kiểm thử Slack HTTP contract mà không gửi message thật. Dùng chúng để xác minh method, path, header, JSON body, response mapping và các lỗi như `ok:false`, 429, 5xx, timeout hoặc response hỏng. Giữ business service sau một gateway boundary, cấu hình base URL về localhost trong test, dùng token giả và fail fast nếu test có nguy cơ gọi endpoint Slack thật. Retry nên được kiểm tra bằng clock/scheduler giả để test nhanh và lặp lại. Chỉ dùng workspace staging cho một nhóm smoke test riêng nhằm xác minh installation, scope, membership và cách Slack client hiển thị; không để test đó trở thành dependency của toàn bộ CI.
