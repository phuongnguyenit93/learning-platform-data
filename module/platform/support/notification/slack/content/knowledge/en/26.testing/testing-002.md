# Mocking HTTP with WireMock or MockWebServer instead of sending real requests in automated tests

## Testing Slack via simulated HTTP

Java/Spring applications send Slack notifications over HTTP. An automated test does not need to post messages to a real workspace to verify that the application builds the right request, targets the right channel, formats valid Block Kit, or handles error responses. You can spin up a local HTTP server using **WireMock** or **MockWebServer**, configure it to return predefined responses, and inspect the requests the application actually sends.

This keeps tests stable in CI without depending on Internet connectivity, a Slack workspace, production bot tokens, or channel state. It also lets you intentionally reproduce scenarios that are hard to trigger on real Slack, such as HTTP 429, timeouts, connection resets, malformed JSON responses, and errors occurring after a request has already been sent.

```mermaid
flowchart LR
    A[JUnit test] --> B[Notification service]
    B --> C[Slack HTTP adapter]
    C -->|HTTP localhost| D[WireMock / MockWebServer]
    D -->|Response fixture| C
    C --> E[Result handler]
    E --> F[Assertions: request, state, retry]
```

The principle is to test the HTTP contract at the application boundary: verify method, path, headers, body, response mapping, and transport-failure behavior. Real Slack is only needed for a small set of controlled smoke tests in a staging workspace; it should not be a dependency for unit or integration tests running on every commit.

## Choosing the right testing layer

Not every test needs an HTTP server. Choose the tool based on what you need to verify:

| Test type | Scope | Suitable tools | Calls real Slack? |
|---|---|---|---|
| Formatter unit test | Building text, mrkdwn, Block Kit, and destination | JUnit, AssertJ | No |
| Business service unit test | Event classification, channel selection, priority, idempotency | Mockito or fake gateway | No |
| HTTP adapter contract test | HTTP method/path/headers/body and response mapping | WireMock or MockWebServer | No |
| Spring integration test | Wiring, configuration, serialization, repository, and HTTP adapter | `@SpringBootTest` + WireMock/MockWebServer + test DB | No |
| End-to-end staging smoke test | App installation, scopes, membership, real message | Staging workspace | Yes, limited |

Mocking the gateway with Mockito is useful when you only need to check that the business service calls the right interface. However, mocking `slackGateway.send()` does not prove the HTTP adapter builds the right URL, `Authorization` header, or JSON. Use an HTTP mock server when verifying the real communication contract at the HTTP layer.

Do not call tests that hit a staging workspace "unit tests". Those tests can be affected by rate limits, permissions, networking, channel archiving, or external configuration changes.

## Establishing a clear HTTP boundary in the application

The notification service should call a gateway interface. The gateway is responsible for serializing requests, attaching headers, calling Slack, and translating responses into internal results. Business services should not construct URLs or perform HTTP operations in multiple places.

Interface example:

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

The business service can receive `SlackGateway` via constructor injection. In unit tests, pass a fake gateway or Mockito mock; in HTTP contract tests, instantiate the real gateway implementation configured with a base URL pointing to the mock server.

### Configuring endpoints per environment

Do not hardcode `https://slack.com/api` across classes. Externalize the API base URL in configuration so tests can replace it with a localhost URL:

```yaml
slack:
  api-base-url: https://slack.com/api
```

In tests, configure a value such as `http://127.0.0.1:9090/api`. Do not swap the URL by editing global production configuration or relying on personal environment variables that could be committed by mistake.

For Incoming Webhooks, the URL is typically unique per webhook with its own path structure. Inject the endpoint into the adapter via test configuration, and do not place real webhook URLs in fixtures. You can verify the request body and HTTP response using a mock server just like the Web API.

## Example HTTP adapter with Spring `RestClient`

To demonstrate HTTP testing, an adapter can use Spring `RestClient`. If the project uses the Slack SDK for Java, maintain an equivalent gateway boundary; configure the mock endpoint according to the pinned SDK version's capabilities, or use a test double at the SDK layer when the endpoint cannot be overridden safely.

Simplified adapter example:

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

This is an illustrative adapter, not a requirement to replace the Slack SDK with `RestClient`. By default, `retrieve()` converts HTTP 4xx/5xx into Spring exceptions; if you need to map 429 and `Retry-After`, configure `onStatus(...)` or use `exchange(...)` to read the status/headers before translating into an internal error. Production code also needs timeouts, malformed JSON handling, and `ok=false` response handling; validate `channel`/`ts` when `ok=true`. Never expose tokens in exceptions or logs. If using the Slack SDK, follow the same principle: business code calls the gateway, and the SDK adapter is configured so tests cannot send traffic to the Internet.

## WireMock: setting up stub endpoints and verifying requests

WireMock lets you define stubs by HTTP method, path, headers, and body, then verify the requests that reached the server. It fits well when writing readable contract tests or reusing response fixtures.

### JUnit 5 dependency

With Maven, add WireMock JUnit Jupiter in test scope. Pin a version compatible with your Java version and project dependency policy:

```xml
<dependency>
  <groupId>org.wiremock</groupId>
  <artifactId>wiremock-standalone</artifactId>
  <version>${wiremock.version}</version>
  <scope>test</scope>
</dependency>
```

If your project uses WireMock's separate JUnit Jupiter artifact, use the right artifact/version according to current WireMock documentation. Do not add multiple WireMock distributions with overlapping classes at the same time.

### Testing a successful `chat.postMessage`

The example below uses the extension with a dynamic port so it does not depend on a fixed port:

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
            .withRequestBody(matchingJsonPath("$.text", equalTo("Ticket SUP-42 needs attention")))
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
            new SlackMessage("C_TEST", "Ticket SUP-42 needs attention", List.of())
        );

        assertThat(result.ok()).isTrue();
        assertThat(result.channelId()).isEqualTo("C_TEST");
        assertThat(result.messageTs()).isEqualTo("1734000000.000100");

        slackServer.verify(1, postRequestedFor(urlEqualTo("/api/chat.postMessage")));
    }
}
```

Imports/packages may vary depending on the chosen WireMock version. The snippet assumes the adapter uses a base URL ending in `/api` and a method URI of `/chat.postMessage`. The test token is a dummy string, not a valid token; it is only used to verify that the header is attached.

This test confirms:

- The request uses the right method and path.
- The Authorization header carries the expected mock credential type.
- The JSON body contains the expected channel and text.
- The adapter maps `ok`, `channel`, and `ts` from the response.
- Real Slack is not called.

### Verifying Block Kit and payloads

WireMock supports JSONPath matchers. You can verify that `blocks` contains the expected block types and action IDs without comparing raw JSON strings by key order:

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

If you need to verify the full payload, parse the request body as JSON in assertions and inspect specific fields. Avoid raw JSON string comparison if key ordering or whitespace is not part of the contract.

## MockWebServer: inspecting requests and simulating transport

OkHttp's MockWebServer provides a response queue and lets you retrieve `RecordedRequest`. It fits well when you want to inspect the actual request and simulate responses in sequence.

### Dependency

Add MockWebServer in test scope using the same version as the project's OkHttp version:

```xml
<dependency>
  <groupId>com.squareup.okhttp3</groupId>
  <artifactId>mockwebserver</artifactId>
  <version>${okhttp.version}</version>
  <scope>test</scope>
</dependency>
```

Even if the adapter uses `RestClient`, MockWebServer still serves as an HTTP-client-independent local server. You do not need to switch production code to OkHttp just to use MockWebServer.

### Inspecting requests via `RecordedRequest`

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

This snippet is a skeleton example; import `MockWebServer`, `MockResponse`, `RecordedRequest`, JUnit, and AssertJ. In `@AfterEach`, shut down the server even when assertions fail; a JUnit extension or `try/finally` can guarantee cleanup. For parallel tests, each test should have its own server/port.

### Choosing WireMock or MockWebServer

| Criterion | WireMock | MockWebServer |
|---|---|---|
| Stubbing by path/header/body | Very convenient with matcher DSL | Uses response queue or Dispatcher |
| Request verification | Has `verify` and request journal | Reads `RecordedRequest` |
| Simulating sequential responses | Supports scenarios/state and stubbing | `enqueue` in order |
| Simulating network faults | Has fault/delay options | Has socket policies and response delay |
| HTTP contract focus | Suitable | Suitable |
| Integration with OkHttp stack | Client-independent | Convenient as part of the OkHttp ecosystem |

Choose one tool that fits your project's test stack. There is no need to install both unless they provide distinct value. WireMock is often convenient with many endpoints and matchers; MockWebServer is compact when testing sequential request/response flows.

## Simulating Slack error responses

Slack Web API can return HTTP `200` with JSON `ok:false`. This is an important case to test because code that only checks HTTP status will falsely mark delivery as successful.

WireMock stub example:

```java
slackServer.stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .willReturn(okJson("""
        {
          "ok": false,
          "error": "not_in_channel"
        }
        """)));
```

Expectations:

- The adapter returns a failure result or throws a defined domain exception.
- Delivery does not transition to `SLACK_ACCEPTED`/`SENT`.
- The error is classified as a configuration or membership error as appropriate.
- It does not keep retrying with the same token/channel while the root cause has not changed.

### Testing HTTP 429 and `Retry-After`

Rate limiting is an HTTP response, usually accompanied by a `Retry-After` header. Tests must verify the adapter/handler reads the status and header, then schedules the delivery for an appropriate retry time.

```java
server.enqueue(new MockResponse()
    .setResponseCode(429)
    .setHeader("Retry-After", "30")
    .setHeader("Content-Type", "application/json")
    .setBody("{\"ok\":false,\"error\":\"ratelimited\"}"));
```

Do not use `Thread.sleep(30_000)` in tests. Inject a `Clock`, scheduler, or retry policy to assert `nextAttemptAt` with fake time. Tests confirm the second request is not sent before the cooldown expires and is allowed to run afterward per policy.

### Testing 5xx errors, malformed responses, and timeouts

Scenarios to simulate locally:

- HTTP `500` or `503` with error JSON.
- HTTP `200` whose body is not valid JSON.
- Empty body or truncated response.
- Connection reset after the server receives the request.
- Server returns no response within the timeout window.
- Response arrives slower than the client timeout.

With WireMock, use faults and fixed delays. With MockWebServer, use socket policies such as `DISCONNECT_AFTER_REQUEST` or `NO_RESPONSE` and response delays. Exact enum/API names follow the library version.

The key point is distinguishing errors guaranteed to happen before the request is sent from uncertain outcomes after the server may have received the request. If a timeout occurs after a Slack side effect, the delivery may need to transition to `UNKNOWN` and undergo reconciliation before retrying to avoid duplicates.

## Testing Incoming Webhooks without posting real messages

An Incoming Webhook is an HTTP POST to a dedicated URL, yet it can still be tested completely with a mock server. In tests, configure the webhook endpoint to point to WireMock or MockWebServer and return a mock response body such as `ok`.

Recommended assertions:

- Method is POST.
- Body is valid JSON containing `text`/`blocks` per contract.
- No bot token is added to headers if the webhook contract does not require it.
- The webhook URL is not logged or written into fixtures.
- HTTP status/body maps accurately to the delivery outcome.
- Do not fabricate `channel` or `ts` if the webhook response does not provide them.

Example response body:

```text
HTTP/1.1 200 OK
Content-Type: text/plain

ok
```

If the application supports both Web API and webhooks, maintain separate contract tests for each transport. Do not reuse Web API JSON response fixtures `{ "ok": true, "channel": ..., "ts": ... }` for Incoming Webhooks if real webhook responses do not have that structure.

## Testing retries without waiting in real time

Retry policy should be decoupled from the HTTP adapter. The adapter reports structured outcomes such as `RATE_LIMITED`, `TRANSIENT_FAILURE`, `PERMANENT_FAILURE`, or `UNKNOWN`; the retry scheduler decides `nextAttemptAt` based on policy and headers.

Example error result:

```java
public record SlackHttpFailure(
    int statusCode,
    String slackError,
    Duration retryAfter,
    boolean outcomeUnknown
) {}
```

In tests:

1. Use `Clock.fixed` or `Clock.offset` to freeze time.
2. Stub HTTP 429 with `Retry-After: 30`.
3. Call the service once and verify the delivery is in `RETRY_WAIT`.
4. Assert `nextAttemptAt` equals current time plus 30 seconds per policy.
5. Advance the fake clock past that timestamp and trigger the scheduler directly.
6. Verify the actual request count and attempt count.

Do not write tests that depend on `sleep`, real timers, or non-deterministic thread ordering. For exponential backoff, inject a controllable random/jitter source so boundary and retry-limit tests are repeatable.

## Integrating WireMock with Spring Boot

In Spring integration tests, ensure the HTTP client bean receives WireMock's base URL. You can start the server on a dynamic port and register the property before the context creates beans.

Conceptual example with `@DynamicPropertySource`:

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

This is a skeleton; ensure the WireMock server lifecycle spans the Spring context and does not restart between tests sharing the context. In large projects, using a JUnit extension or Spring bean lifecycle can be cleaner. The test property must override the exact property used by the production bean.

A valuable integration test flows through the controller/service, persists delivery state into the test repository, calls the real gateway in the application, and receives responses from WireMock. That verifies wiring, serialization, transactions, and status mapping without real Slack.

## Preventing tests from accidentally calling real Slack

This is a critical safety requirement for automated tests. A misconfiguration can cause tests to post messages into production channels or leak credentials in CI.

Defensive measures:

- Use dummy credentials like `test-bot-credential`; never read production tokens from environment variables in the test profile.
- Configure the default test endpoint to loopback/dynamic port.
- Fail fast if the test profile detects hostnames like `slack.com` or real webhook domains.
- Never allow fallback to production endpoints when mock properties are missing.
- Never use `@TestPropertySource` containing real webhook URLs.
- Do not run staging tests inside the regular unit-test pipeline.
- Do not log Authorization headers or webhook URLs on test failures.
- Use CI network policies to restrict outbound Internet access for unit-test jobs where appropriate.

Simple guard example:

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

This guard is a basic example. If the test server uses a dedicated hostname/container network, allowlist the exact configured test host. Do not allow arbitrary hostnames just because they do not contain `slack.com`; the goal is to permit only controlled mock endpoints.

## Essential response and error tests

A contract test suite for the Slack adapter should cover at least:

| Scenario | Simulated response | Outcome to verify |
|---|---|---|
| Message sent successfully | HTTP 200, `ok:true`, `channel`, `ts` | Store the right resource identifiers |
| Membership error | HTTP 200, `ok:false`, `not_in_channel` | Do not mark sent; wait for membership fix |
| Channel missing/inaccessible | HTTP 200, `ok:false`, `channel_not_found` | Block destination config; do not blindly retry |
| Invalid Block Kit payload | HTTP 200, `ok:false`, `invalid_blocks` | Classify as payload error |
| Rate limit | HTTP 429, `Retry-After` | Schedule retry at the proper time |
| Temporary Slack error | HTTP 500/503 | Bounded retry or mark unknown depending on side-effect timing |
| Timeout | No response | Do not assume Slack has not processed the request |
| Malformed JSON | HTTP 200, unparseable body | Report protocol error, do not record success |
| Empty response | HTTP 204 or unexpected empty body | Do not infer `ok:true` |
| Webhook accepted | HTTP 200, body `ok` | Record acknowledgment; do not fabricate `ts` |
| Webhook rejected | HTTP 4xx/error body | Classify config/credential error |
| Upload URL/complete | Step-by-step success/failure responses | Store `file_id` and per-stage status |

Also test JSON responses with extra fields to ensure the parser does not break when Slack adds non-impacting metadata. For missing required fields, the adapter must handle them explicitly rather than silently persisting empty values.

## Fixtures and test data

Fixtures should be small, representative, and free of production data. Sample JSON responses can live in `src/test/resources`, strictly scoped to project tests and never containing real tokens or capability URLs.

Response fixture example:

```json
{
  "ok": true,
  "channel": "C_TEST",
  "ts": "1734000000.000100"
}
```

For Block Kit fixtures, use fake channel IDs, fake ticket IDs, and non-sensitive content. For uploads, use small synthetic byte arrays and fake `file_id`s. Do not copy raw production responses into the repository because they may contain user names, ticket content, file metadata, or capability URLs.

When fixtures need updating for a Slack API version, document the fixture's purpose and test the parser. Do not use one giant fixture as an oracle for every test; separate success responses, API errors, 429s, malformed responses, and upload lifecycle fixtures.

## When is calling real Slack necessary?

Mock servers verify that the application obeys the simulated HTTP contract. They do not prove that a real Slack workspace has the app installed properly, that the token has the required scopes, that the bot has been invited to the channel, or that Slack accepts all latest schemas.

A few controlled smoke tests against a staging workspace remain useful to verify:

- OAuth installation and token scopes.
- Bot membership in staging channels.
- Block Kit rendering in Slack clients.
- Thread replies, file sharing, and message updates working with real app configuration.
- Events API and Interactivity Request URLs receiving real requests.

Keep these smoke tests separate from automated tests run on every commit. Use staging channels, synthetic content, least-privilege credentials, post-test cleanup, and low rate limits. Do not use a production workspace as the default test environment.

## Pre-release checklist

- [ ] Business services call through `SlackGateway` or an equivalent adapter boundary.
- [ ] API base URL and webhook endpoint are configurable to localhost in tests.
- [ ] WireMock or MockWebServer is declared in test scope with a pinned version.
- [ ] Tests verify method, path, headers, and JSON body.
- [ ] Tests check `ok:false` even when HTTP status is 200.
- [ ] Tests cover 429/`Retry-After`, 5xx, timeouts, resets, and malformed responses.
- [ ] Retries use a fake Clock/scheduler; no long `Thread.sleep()`.
- [ ] Incoming Webhook tests use a separate contract from Web API.
- [ ] File upload tests distinguish URL reservation, byte upload, and completion.
- [ ] Test tokens are fake; no production credentials are read.
- [ ] Automated tests fail fast if the endpoint is not an allowed local mock.
- [ ] Logs and assertions do not expose Authorization headers or capability URLs.
- [ ] Fixtures contain no production payloads or personal data.
- [ ] Staging workspace smoke tests are isolated and include cleanup.

## Conclusion

WireMock and MockWebServer let you test the Slack HTTP contract without sending real messages. Use them to verify methods, paths, headers, JSON bodies, response mapping, and failure modes such as `ok:false`, 429, 5xx, timeouts, or malformed responses. Keep business services behind a gateway boundary, point the base URL to localhost in tests, use dummy tokens, and fail fast if tests risk calling real Slack endpoints. Retries should be tested with a fake clock/scheduler so tests stay fast and repeatable. Reserve a staging workspace for a small, separate set of smoke tests verifying installation, scopes, membership, and Slack client rendering; never make those tests a dependency for the entire CI suite.
