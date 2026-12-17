# Using a Mock Server to Control HTTP Responses and Transport Failures

A component that calls an external API needs to handle many scenarios: successful responses, HTTP errors, invalid data, dropped connections, or overly slow servers. If tests always call the real service, reproducing these scenarios reliably is very difficult. The service may be unavailable, data may change, rate limits may kick in, or a real transaction may be created by accident.

A mock server solves this problem by starting a local HTTP server during test execution. Tests actively configure the server to return specific status codes, headers, bodies, or transport failures per scenario. The application's HTTP client still sends requests over a socket and processes responses just as it would when talking to a real server. As a result, we can verify how the application constructs requests, reads responses, and handles failures without depending on an external service.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, chapter **External Communication**. The module guides Test-Driven Development practice through the Red–Green–Refactor cycle, using JUnit, test doubles, boundary testing, and dependency handling to achieve fast feedback and safe code changes.

## 1. What Is a Mock Server?

A mock server is a test server that can be configured to return on-demand responses. In HTTP testing, it typically runs either inside the test process or as a separate local process. Tests point the application's HTTP client to this server's address instead of the real service URL.

For example, a `CatalogClient` calls `GET /products/42`. A test can instruct the mock server to return:

- `200 OK` with JSON describing the product.
- `404 Not Found` when the product does not exist.
- `503 Service Unavailable` to verify how the application handles server-side errors.
- A response with malformed headers or body to verify validation and data parsing.
- No response or a dropped connection to verify timeouts and transport failures.

A mock server is a form of test double at the network boundary. It differs from a mock object in Mockito: instead of replacing a method call with an in-memory object, a mock server receives real HTTP requests over the protocol and returns HTTP responses or simulates connection failures. Consequently, tests can also verify URL construction, method, headers, body, serialization, parsing, and HTTP client behavior.

## 2. When Should You Use a Mock Server?

A mock server is especially useful when the component under test communicates with a REST API or another HTTP service and needs deterministic control over responses.

| Testing Need | How a Mock Server Helps |
|---|---|
| Verify requests are built correctly | Records method, path, query, headers, and request body |
| Verify successful responses | Returns 2xx status with sample JSON or content |
| Verify HTTP errors | Returns 4xx or 5xx with specific headers and body |
| Verify transport failures | Closes socket, sends no response, or delays responses |
| Verify timeouts | Intentionally delays headers or body longer than client timeout |
| Verify retries | Returns different responses sequentially across requests |
| Verify multiple endpoints | Dispatches responses based on method, path, or headers |

A mock server fits extended unit tests or component tests of an HTTP adapter/client. Because the test exercises sockets and the application's real HTTP stack, its scope is broader than a pure unit test while remaining lighter than an integration test against a live service.

You do not need a mock server for every test. If you are only testing a calculation function with no network I/O, call the function directly. If you need to verify SQL, transactions, or the actual contract with a provider, a mock server cannot replace the corresponding integration test.

## 3. Choosing a Tool: OkHttp MockWebServer

In the Java examples, we use **MockWebServer** from the OkHttp ecosystem. This library spins up a local HTTP server, lets you enqueue responses, configure socket policies, and inspect recorded requests. It pairs cleanly with JUnit 5 and `java.net.http.HttpClient` in JDK 11 and later.

With Gradle Kotlin DSL, add the dependencies to the test configuration:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

With Maven, declare JUnit Jupiter and MockWebServer in `test` scope:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
</dependency>
```

The versions above are an illustrative pair. Projects should manage library versions according to their existing build conventions and use versions compatible with their JDK, JUnit, and OkHttp setup.

MockWebServer automatically picks an available port when `start()` is called. Tests obtain the dynamic URL via `server.url(...)` rather than hardcoding a port like `8080`; this reduces port conflicts when multiple tests run on the same machine or in CI.

## 4. Separating the Service Address into a Configurable Dependency

The application's HTTP client needs to know the API address. Pass the base URI through its constructor or swappable configuration in tests. Do not hardcode the production URL inside the class, as that makes it hard for tests to point requests to a mock server.

Example of a small client using `java.net.http.HttpClient`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;

final class CatalogHttpClient {
    private final HttpClient httpClient;
    private final URI baseUri;
    private final Duration requestTimeout;

    CatalogHttpClient(HttpClient httpClient, URI baseUri, Duration requestTimeout) {
        this.httpClient = Objects.requireNonNull(httpClient);
        this.baseUri = Objects.requireNonNull(baseUri);
        this.requestTimeout = Objects.requireNonNull(requestTimeout);
    }

    HttpResponse<String> getProduct(String productId)
            throws IOException, InterruptedException {
        URI uri = baseUri.resolve("products/" + productId);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(requestTimeout)
                .header("Accept", "application/json")
                .GET()
                .build();

        return httpClient.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

The client receives `HttpClient`, base URI, and timeout from outside. In production, the application supplies the real service address. In tests, we supply the MockWebServer URL. The method returns `HttpResponse` so the example focuses on HTTP communication; in a complete application, an adapter would translate status codes into business domain results or exceptions per the application contract.

The path `products/` is resolved relative to a base URI ending with `/`, such as `http://127.0.0.1:port/`. In a real API, path segments and query parameters must be properly encoded rather than arbitrarily concatenated when data contains spaces, `/`, `?`, or special characters.

## 5. Starting and Cleaning Up the Mock Server in JUnit

Each test should have its own server or an explicitly reset server state. JUnit 5 provides `@BeforeEach` to start the server before each test and `@AfterEach` to release the socket after the test finishes.

```java
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;

class CatalogHttpClientTest {
    private MockWebServer server;
    private CatalogHttpClient catalogClient;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();

        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();

        catalogClient = new CatalogHttpClient(
                httpClient,
                server.url("/").uri(),
                Duration.ofSeconds(2)
        );
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }
}
```

`server.start()` starts a listener on an available port; `server.url("/").uri()` provides the corresponding base URI. `shutdown()` closes the server and socket. Skipping cleanup can leave ports open, leak resources, or cause errors in subsequent runs.

In the following examples, test methods are placed inside the `CatalogHttpClientTest` class above. Each test enqueues responses before calling the client. MockWebServer returns responses in the order requests arrive.

## 6. Controlling Successful HTTP Responses

`MockResponse` allows setting the status code, headers, and body. For example, testing that the client fetches a product successfully and sends the right request:

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void getsProduct_whenServerReturnsJson() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"42\",\"name\":\"Keyboard\"}"));

    var response = catalogClient.getProduct("42");

    assertEquals(200, response.statusCode());
    assertTrue(response.body().contains("Keyboard"));

    RecordedRequest request = server.takeRequest(1, TimeUnit.SECONDS);
    assertNotNull(request);
    assertEquals("GET", request.getMethod());
    assertEquals("/products/42", request.getPath());
    assertEquals("application/json", request.getHeader("Accept"));
}
```

The test verifies both sides of the communication:

- **Response:** the client receives status `200` and a body containing the expected data.
- **Request:** the server records method `GET`, path `/products/42`, and header `Accept`.

`takeRequest(1, TimeUnit.SECONDS)` waits for a request up to a bounded duration and returns `null` if no request arrives. Therefore, `assertNotNull` gives a clear failure message if the client fails to send a request. Use a finite wait timeout so tests do not hang indefinitely.

If the request has a JSON body, you can read `request.getBody().readUtf8()` to verify its contents. If there are query parameters, inspect `getPath()` or use an appropriate URL parser to verify each parameter. Do not check only the response body; a wrong URL or missing header is also a client integration bug.

## 7. Controlling HTTP 4xx and 5xx Errors

An HTTP error is a valid protocol response: the server received the request and returned a status code. It differs from a transport failure, where the client does not receive a complete response.

Example testing `404 Not Found`:

```java
import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void receivesNotFound_whenProductDoesNotExist() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(404)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"code\":\"PRODUCT_NOT_FOUND\"}"));

    var response = catalogClient.getProduct("missing");

    assertEquals(404, response.statusCode());
    assertTrue(response.body().contains("PRODUCT_NOT_FOUND"));
}
```

A similar approach works for `400`, `401`, `403`, `409`, `429`, `500`, or `503`, depending on the API contract. Choose statuses that are meaningful for the client:

| Status | Scenario to Test |
|---|---|
| `400 Bad Request` | Invalid request or missing required field |
| `401 Unauthorized` | Missing, expired, or invalid token |
| `403 Forbidden` | Caller is authenticated but lacks permission |
| `404 Not Found` | Resource does not exist |
| `409 Conflict` | Resource state conflicts with the operation |
| `429 Too Many Requests` | Provider is rate-limiting requests |
| `500 Internal Server Error` | Server encountered an internal error |
| `503 Service Unavailable` | Service is temporarily unavailable |

Do not assume every 4xx or 5xx status should be retried. Retries must be based on the contract, operation idempotency, `Retry-After` if present, and application policy. In particular, never automatically retry an operation that creates a transaction or charges money without a mechanism guaranteeing no duplicate side effects.

In the `CatalogHttpClient` example, `HttpClient.send` returns an `HttpResponse` even when the status is `404` or `503`. If the application wants to turn those statuses into exceptions, the translation logic must be implemented in an adapter and tested separately. Do not confuse a `503` response with an `IOException`.

## 8. Simulating Transport Failures by Dropping Connections

Transport failures occur when a request does not receive a complete HTTP response. For example: the server closes the socket abruptly, the connection is reset, or the network cannot complete the exchange.

MockWebServer provides `SocketPolicy` to control socket behavior. With `DISCONNECT_AFTER_REQUEST`, the server reads the request and then drops the connection before sending a response:

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void reportsTransportFailure_whenServerDisconnectsAfterRequest() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));

    assertThrows(IOException.class,
            () -> catalogClient.getProduct("42"));
}
```

With `java.net.http.HttpClient`, a connection dropped before receiving a response is typically represented by an `IOException`. Tests assert the error type according to the contract exposed by the adapter; if the adapter wraps `IOException` in a custom domain exception, assert on that domain exception.

Other socket policies can be used to test disconnections at different stages of the request or response. Only choose the policy the test needs, and avoid depending on socket details unrelated to the client's contract.

## 9. Simulating Timeouts with Delayed Responses

A timeout differs from an HTTP error. The server may still be functioning, yet respond slower than the limit the client accepts. MockWebServer can delay sending headers using `setHeadersDelay`.

```java
import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;

import java.net.http.HttpClient;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void timesOut_whenResponseHeadersArriveTooLate() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(2, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("{\"id\":\"42\"}"));

    CatalogHttpClient shortTimeoutClient = new CatalogHttpClient(
            HttpClient.newHttpClient(),
            server.url("/").uri(),
            Duration.ofMillis(200)
    );

    assertThrows(HttpTimeoutException.class,
            () -> shortTimeoutClient.getProduct("42"));
}
```

In this example, the client has a 200 ms timeout while the server delays headers by 2 seconds. The JDK HTTP client's `HttpRequest.timeout` limits how long to wait for a request; when it expires, the client throws `HttpTimeoutException` (a subtype of `IOException`).

Timeout tests depend on OS scheduling and CI machine load. Leave a wide gap between the timeout and the simulated delay, avoiding close values such as 100 ms and 120 ms. Do not use `Thread.sleep` inside tests to wait on the server; configure the delay on the mock server and set a finite timeout on the client. After the test, always shut down the server to release pending connections.

## 10. Returning Conditional Responses with a Dispatcher

When a test involves multiple endpoints or responses that depend on the request, sequential `enqueue` calls may not be clear enough. MockWebServer supports `Dispatcher`, allowing responses to be decided based on the `RecordedRequest`.

```java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (request != null
                && "GET".equals(request.getMethod())
                && "/health".equals(request.getPath())) {
            return new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok");
        }

        if (request != null
                && "GET".equals(request.getMethod())
                && "/products/42".equals(request.getPath())) {
            return new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"42\"}");
        }

        return new MockResponse().setResponseCode(404);
    }
});
```

A Dispatcher is useful when a client calls multiple endpoints or when responses depend on headers, query parameters, or body content. Keep dispatch conditions simple and readable. If a test only needs one response for one request, `enqueue` is usually more concise.

## 11. Testing Retries and Multiple Requests

If requirements specify that the client retries certain transient errors, you can enqueue multiple responses in sequence. For example, the first request receives `503` and the next receives `200`. After invoking the client, the test checks the final result and the number of requests sent.

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("{\"id\":\"42\"}"));

// retryingClient is the project's client with a configured retry policy.
var response = retryingClient.getProduct("42");
assertEquals(200, response.statusCode());

// After the call, verify the recorded requests.
RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("/products/42", first.getPath());
assertEquals("/products/42", second.getPath());
```

The snippet above illustrates how to observe two requests; it does not implement a retry policy itself. The client must implement and configure retries according to its own requirements. Tests should verify the maximum attempt count, backoff intervals if part of the contract, which statuses trigger retries, and stopping conditions. For non-idempotent operations like creating orders or charging payments, only retry when the API has an idempotency mechanism or the contract guarantees safety.

## 12. Distinguishing Failure Types to Write Proper Assertions

An HTTP client typically encounters at least three distinct outcome categories:

| Category | Examples | How to Mock | What to Assert |
|---|---|---|---|
| Successful HTTP response | `200`, `201`, `204` | `setResponseCode` with headers/body | Status, body, parsed data |
| Error HTTP response | `400`, `404`, `429`, `500`, `503` | Return error status and corresponding body | Error code, message, domain state, or retry policy |
| Transport failure | Disconnect, timeout, connection reset | `SocketPolicy`, delay, or no response | Network exception, timeout, fallback state, or retry |

A `503` response is still an HTTP response; the server answered. A disconnect prior to a response has no status code to assert on. Distinguishing these two categories helps design clear error-handling APIs and avoids catching all exceptions and turning them into a single generic message.

There are also content parsing errors: the server returns `200`, but the body contains invalid JSON or misses required fields. This is a successful HTTP response at the transport layer that fails at the data layer. Use malformed bodies to test the parser and verify that the adapter returns a data error according to the contract.

## 13. Combining a Mock Server with the Red–Green–Refactor Cycle

A mock server supports TDD by letting you write tests before completing the HTTP adapter:

1. **Red:** write a test for a confirmed scenario, such as the client sending `GET /products/42` and handling a `200` JSON response. Run the test to observe the missing adapter or incorrect behavior.
2. **Green:** implement the minimal code to build the request and handle the response. Use the URL provided by the mock server instead of the real service address.
3. **Refactor:** improve URI construction, timeout configuration, body parsing, or error handling while keeping tests passing.
4. **Expand cases:** add tests for 404, 503, timeouts, disconnects, malformed bodies, or missing headers per the API contract.
5. **Verify real integration at the appropriate layer:** maintain a few integration/contract tests against the provider's test environment to catch discrepancies that a mock server cannot know about.

Each cycle should focus on one behavior. Avoid writing a single giant test covering success, every error status, timeouts, and retries all at once. Small tests pinpoint exactly which scenario is failing.

## 14. Best Practices When Using a Mock Server

- **Use dynamic ports:** always obtain the URL from `server.url(...)`; never assume a fixed port.
- **Start and shut down the server cleanly:** use `@BeforeEach` and `@AfterEach`, or `try/finally` blocks to ensure shutdown even when assertions fail.
- **Keep test state independent:** create a fresh server or reset the queue/dispatcher for every test; do not let leftover responses affect the next test.
- **Set finite timeouts:** both requests and request-waiting operations like `takeRequest` need time limits.
- **Never hit production services:** tests only point to local URLs; never use real credentials or create real transactions.
- **Verify key request details:** assert on method, path, query, headers, and body when they are part of the contract.
- **Use realistic responses:** status codes, content types, body structures, and errors should match API documentation.
- **Do not blindly accept new responses:** when updating fixtures or sample JSON, review diffs and cross-check the contract.
- **Do not replace all integration tests with a mock server:** you still need to verify connectivity, authentication, TLS, proxies, mappings, and configuration against an appropriate real environment.
- **Avoid sleeping in tests:** use delays provided by the mock server and client-side timeouts to test timing deterministically.

Mock servers typically listen only on the test machine's loopback interface using an ephemeral port. Keep this configuration, and do not expose test servers on public networks or leave them running after tests finish.

## 15. Common Mistakes

| Mistake | Cause or Consequence | Fix |
|---|---|---|
| Hardcoding URLs or ports | Tests collide on ports or accidentally call real services | Inject base URI and get dynamic URL from server |
| Not shutting down the server | Leaks sockets, ports, or threads | Use `@AfterEach` and guarantee cleanup |
| Confusing `503` with connection errors | Wrong status and exception branching | Distinguish HTTP responses from transport failures |
| Tight delay/timeout margins | Tests become flaky on CI | Leave a wide margin between delay and timeout |
| Skipping request verification | Response passes, but client may send wrong path/headers/body | Read `RecordedRequest` and assert request contract |
| Using unrealistic responses | Tests pass, but adapter is incompatible | Base fixtures on API docs and verified samples |
| Replacing all integration tests with mocks | Misses TLS, auth, or real configuration bugs | Add contract/integration tests against a test environment |
| Sharing response queues across tests | Results depend on execution order | Create a fresh server or reset state per test |
| Retrying unsafe operations | Can create duplicate transactions or orders | Retry only per contract and idempotency guarantees |

## 16. Checklist Before Accepting HTTP Tests Using a Mock Server

- [ ] Does the SUT accept a base URI or endpoint config externally so it can point to a mock server?
- [ ] Does the mock server use a dynamic port and start before the client makes requests?
- [ ] Are responses explicitly configured with the status code, headers, and body under test?
- [ ] Do tests verify request method, path, query, headers, or body where needed?
- [ ] Are 4xx/5xx HTTP responses distinguished from transport failures?
- [ ] Are disconnects and timeouts simulated via server mechanisms rather than flaky network conditions?
- [ ] Do client timeouts and request-waiting calls have finite limits?
- [ ] Is each test isolated regarding response queue and server state?
- [ ] Is the server always shut down after each test?
- [ ] Are retries tested only when policy and safety have been confirmed?
- [ ] Are critical real external contracts still covered by appropriate integration or contract tests?

A mock server lets you control HTTP responses and transport failures under repeatable conditions. Combining MockWebServer with JUnit enables teams to verify both requests and responses, distinguish HTTP errors from network failures, and test timeouts and retries per the contract. These tests deliver fast feedback in the Red–Green–Refactor cycle while complementing integration tests with real services at the boundaries that require verification.
