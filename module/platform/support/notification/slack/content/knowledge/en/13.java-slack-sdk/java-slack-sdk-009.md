# Configuring Timeouts, Proxies, and HTTP Client Behavior

## 1. Role of the HTTP Client in the Java Slack SDK

`slack-api-client` sends requests to the Slack Web API over an HTTP client. In a Java/Spring application, HTTP client configuration directly affects connectivity, latency, error handling, and how many requests can be sent concurrently.

When building `SUPPORT_NOTIFICATION_SLACK`, three configuration groups must be clearly defined:

- **Timeouts:** How long the application waits to connect or waits for Slack to respond before treating the request as failed.
- **Proxy and TLS:** How requests traverse the internal network, which proxy is used, and how server certificates are verified.
- **Client behavior:** Whether requests run synchronously or asynchronously, whether there is a rate-limit throttling queue, and which errors are retried.

These are related concerns, not identical ones. For example, HTTP 429 is a rate-limit response from Slack; a timeout is a state where the request did not finish within the deadline; `missing_scope` is a business response indicating the token lacks permissions. Each case requires different handling.

## 2. Initializing the Slack Client Once at Application Startup

The Java Slack SDK provides the `Slack` facade. From this object, the application creates `MethodsClient` for synchronous requests or `AsyncMethodsClient` for asynchronous requests.

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.MethodsClient;

public class SlackClientFactory {

    public Slack createSlack(String proxyUrl) {
        SlackConfig config = new SlackConfig();

        if (proxyUrl != null && !proxyUrl.isBlank()) {
            config.setProxyUrl(proxyUrl.trim());
        }

        return Slack.getInstance(config);
    }

    public MethodsClient createMethodsClient(Slack slack, String botToken) {
        return slack.methods(botToken);
    }
}
```

In Spring, register `Slack` and required clients as singleton beans, then inject them into notification services. Never create a new Slack instance for every message. Reusing clients avoids repeatedly initializing HTTP resources, reduces new connections, and keeps configuration uniform throughout the application's lifecycle.

Example externalized configuration:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  proxy-url: ${SLACK_HTTP_PROXY_URL:}
```

`SLACK_BOT_TOKEN` and `SLACK_HTTP_PROXY_URL` are illustrative environment variables. Tokens must be provisioned from a secret manager or the runtime environment's secret store. Never commit tokens or proxy credentials to Git.

## 3. Configuring a Proxy with `SlackConfig`

In current Java Slack SDK documentation, `SlackConfig` provides `proxyUrl` to route outbound Slack requests through a proxy. The value must be an absolute URL, for example:

```java
SlackConfig config = new SlackConfig();
config.setProxyUrl("http://proxy.internal.example:8080");

Slack slack = Slack.getInstance(config);
```

If no proxy is used, `proxyUrl` can remain `null` and the SDK uses the environment's default network path. Configure the proxy before creating API clients so all requests share the same network policy.

### Proxies in Enterprise Networks

An HTTP proxy may require the application to connect to the proxy first and then establish an HTTPS tunnel via CONNECT to Slack. Before deploying, confirm:

- The proxy host and port are reachable from the container or machine running Spring Boot.
- The proxy permits HTTPS connections to the Slack endpoints the application needs.
- DNS for the proxy and relevant targets resolves properly.
- Firewalls allow outbound traffic on port 443.
- If uploading files, the network allows access to Slack's upload endpoints in addition to standard Web API endpoints.
- Proxy TLS inspection policies do not cause the application to reject valid certificates.

If the proxy performs TLS inspection, the JVM must trust the organization-approved internal CA. Configure the trust store according to the platform's security policy. Never disable hostname verification, never use a trust manager that accepts all certificates, and never bypass TLS errors just to make connections work.

### Proxies Requiring Authentication

The `proxyUrl` option is documented by the SDK as a proxy URL. If the environment requires proxy authentication, verify the capabilities of your exact SDK version and the authentication mechanism provided by the network team. Do not embed username/password directly in URLs or log URLs containing credentials. When complex proxy authentication is needed, a separately application-managed transport may be required.

Do not assume environment variables such as `HTTP_PROXY`, `HTTPS_PROXY`, or `NO_PROXY` apply identically across every SDK version. Configure `proxyUrl` explicitly or verify the runtime behavior in your deployment environment.

## 4. Distinguishing Timeout Types

Timeouts should be chosen according to the phases of a request:

| Timeout Type | Meaning | When Expired |
|---|---|---|
| Connect timeout | Maximum time to establish a connection to the server or proxy | Connection could not be established within the deadline |
| Read timeout | Time waiting for response data after the request is sent | Client did not receive further data within the deadline |
| Write timeout | Maximum time to send the request body | Client could not transmit data fast enough |
| Call / request timeout | Total time limit for an entire call, potentially spanning connect, send, and response read | Entire request exceeded the deadline |

For example, a short connect timeout helps detect unreachable proxies or network paths quickly. A read timeout limits how long to wait for Slack to reply. A call timeout protects workers from being held too long when multiple phases are slow.

Do not set timeouts too short just to fail fast. When a timeout occurs after Slack has already received and processed `chat.postMessage`, the application may not know whether the message was created. Resending immediately can create duplicate notifications. Combine timeouts with delivery states, internal event IDs, and a reconciliation workflow.

## 5. Timeout Configuration Limits of `SlackConfig`

Current `SlackConfig` documentation lists `proxyUrl` along with options such as endpoint prefixes, response handlers, and logging. Published configuration tables do not expose separate setters for configuring connect, read, or write timeouts.

Therefore, do not guess and call methods such as `setConnectTimeout(...)`, `setReadTimeout(...)`, or `setHttpClientTimeoutMillis(...)` if they do not exist in your project's dependency version. Check the Javadoc and source of the exact `slack-api-client` version in use before relying on a configuration API.

When the SDK does not provide the level of timeout control the system requires, there are two paths:

1. Keep the SDK's `MethodsClient` and accept the HTTP client behavior provided by that version, while setting deadlines at the job or worker layer to bound business execution time.
2. Use an application-managed HTTP client for Web API calls requiring explicit timeouts. When choosing this path, the application must handle request serialization, Bearer token headers, `ok` response parsing, `Retry-After`, error classification, and retry management itself.

Do not put a timeout on `Future.get(...)` and treat it as a network timeout. `get(timeout)` only limits how long the thread waits for the result; the underlying request may continue running. If actual request cancellation is needed, use timeouts or cancellation supported by the transport.

## 6. Example Setting a Proxy for the Slack SDK in Spring Boot

The following example creates a Slack instance and MethodsClient once when Spring starts:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackSdkConfiguration {

    @Bean
    Slack slack(
            @Value("${slack.proxy-url:}") String proxyUrl) {
        SlackConfig config = new SlackConfig();

        if (proxyUrl != null && !proxyUrl.isBlank()) {
            config.setProxyUrl(proxyUrl.trim());
        }

        return Slack.getInstance(config);
    }

    @Bean
    MethodsClient slackMethods(
            Slack slack,
            @Value("${slack.bot-token}") String botToken) {
        return slack.methods(botToken);
    }
}
```

In production configuration, tokens and proxy URLs must be supplied by a secret manager or controlled environment variables. Do not enable logging of full configuration beans, as this can expose sensitive information.

Example notification service using the client:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public void send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack API returned: " + response.getError()
            );
        }
    }
}
```

`MethodsClient` is a synchronous client. Calls block the thread until a result or transport error arrives. For requests inside Spring MVC HTTP threads, account for blocking duration and bound worker counts. In WebFlux applications, never call the synchronous client directly on an event-loop thread.

## 7. Using an Application-Managed HTTP Client When Explicit Deadlines Are Needed

The following example illustrates Java 11+ `HttpClient`. `connectTimeout` bounds the connection phase; `HttpRequest.timeout` sets a deadline for the request. This calls the Web API directly without using the Slack SDK's `MethodsClient`.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Map;

public class SlackHttpApiClient {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String botToken;

    public SlackHttpApiClient(
            String botToken,
            String proxyHost,
            int proxyPort) {
        this.botToken = botToken;
        this.objectMapper = new ObjectMapper();

        HttpClient.Builder builder = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3));

        if (proxyHost != null && !proxyHost.isBlank()) {
            builder.proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)
            ));
        }

        this.httpClient = builder.build();
    }

    public JsonNode postMessage(String channelId, String text)
            throws IOException {
        String json = objectMapper.writeValueAsString(Map.of(
            "channel", channelId,
            "text", text
        ));

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://slack.com/api/chat.postMessage"))
            .timeout(Duration.ofSeconds(15))
            .header("Authorization", "Bearer " + botToken)
            .header("Content-Type", "application/json; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(json))
            .build();

        try {
            HttpResponse<String> response = httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );

            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IOException(
                    "Slack HTTP status: " + response.statusCode()
                );
            }

            JsonNode body = objectMapper.readTree(response.body());
            if (!body.path("ok").asBoolean(false)) {
                throw new IOException(
                    "Slack API error: " + body.path("error").asText("unknown_error")
                );
            }

            return body;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Slack request was interrupted", interrupted);
        }
    }
}
```

This snippet only illustrates configuring connections and deadlines. `HttpRequest.timeout` applies to the entire request, not just read timeout. JDK `HttpClient` does not expose the exact same set of connect/read/write/call timeouts as some other HTTP libraries. If phase-by-phase control is required, choose a transport supporting those settings and pin the dependency version explicitly.

When calling the Web API yourself, add the remaining production pieces: classifying HTTP 429 and reading `Retry-After`, parsing `ok: false`, handling auth and scope errors, bounding retries, safe logging, and saving `channel` and `ts` on success. Do not use this direct client alongside `MethodsClient` for the same event without deduplication.

## 8. Synchronous vs. Asynchronous: `MethodsClient` vs. `AsyncMethodsClient`

The Java Slack SDK provides two main client types for the Web API:

| Client | Behavior | Best Fit |
|---|---|---|
| `MethodsClient` | Synchronous calls; calling thread waits for response; sends requests directly | Low-volume background tasks or flows where blocking is acceptable |
| `AsyncMethodsClient` | Returns `CompletableFuture`; includes queuing and metrics-based throttling | High-volume notification systems needing non-blocking business threads and burst management |

Example creating an async client:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

AsyncMethodsClient asyncMethods = slack.methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> result =
    asyncMethods.chatPostMessage(request -> request
        .channel(channelId)
        .text("Notification from background worker"));

result.whenComplete((response, failure) -> {
    if (failure != null) {
        // Record error and update event delivery status.
        return;
    }

    if (response.isOk()) {
        // Save channel and ts to track message/thread.
    } else {
        // Classify response.getError(); do not retry all errors identically.
    }
});
```

Async does not mean requests always finish immediately. The SDK may enqueue and delay requests to reduce rate-limit risk. Consequently, `CompletableFuture` completion time includes both queue wait time and network latency.

Do not call `join()` or `get()` immediately after creating the future on the same request thread if the goal is avoiding blocking. Handle outcomes via callbacks or offload delivery to an application worker/background queue.

## 9. HTTP 429 Behavior and Retries in the Async Client

Per Java Slack SDK documentation, `AsyncMethodsClient` includes queuing by default and automatically retries HTTP 429 responses according to Slack's requested wait interval. Synchronous `MethodsClient` has no comparable throttling queue and sends requests directly.

If you want the application to handle HTTP 429 itself instead of letting the async client retry, configure this before creating the Slack instance:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
```

When `rejectRateLimitedCalls` is enabled, an HTTP 429 causes the future to complete exceptionally. The exception wraps `SlackApiException`; you can read the response status and `Retry-After` header to schedule resending.

This option changes 429 retry behavior for `methodsAsync`. It does not make all HTTP errors or `ok: false` responses auto-retry, nor does it alter synchronous `MethodsClient` behavior. If left disabled, the async client's default behavior continues retrying 429s automatically.

When running multiple application instances, keep in mind that the default metrics datastore lives in JVM memory. Each replica may not see traffic generated by other replicas. SDK documentation describes configuring node counts or using a shared datastore such as Redis for multi-node environments.

## 10. Classifying Errors Before Retrying

A Web API request can produce three outcome categories:

| Result | Typical SDK Representation | Handling |
|---|---|---|
| HTTP 2xx and `ok: true` | Response object with `isOk() == true` | Store results, such as `channel` and `ts` |
| HTTP 2xx and `ok: false` | Response object with `isOk() == false`, with `error` | Fix token, scopes, channel, or arguments per error code; do not retry infinitely |
| Unsuccessful HTTP or network error | `SlackApiException` or `IOException` | Inspect status, response, and cause; retry only transient errors per policy |

Errors like `missing_scope`, `invalid_auth`, or `channel_not_found` typically require fixing configuration or permissions. Retrying continuously will not grant the token new scopes or make a nonexistent channel appear.

`IOException` can occur on connection failures, cancelled requests, or timeouts. With `chat.postMessage`, a timeout can occur after Slack processed the request but before the application received the response. Store `event_id`, attempt status, and send timestamp; avoid automatically creating a new parent message when the previous outcome is unknown.

For HTTP 429, honor `Retry-After`. For transient network errors or certain server errors, use exponential backoff, jitter, and a finite retry count. Do not let retries monopolize the worker pool or trigger a burst loop when Slack is slow.

## 11. Connection Reuse and Client Lifecycle Management

An application sending many notifications should reuse the Slack instance and created API clients. Creating a new client for every message increases TCP/TLS handshakes, puts extra pressure on proxies, and reduces connection reuse efficiency.

Operational guidelines:

- Create the Slack instance at Spring context startup and inject it into consuming services.
- Never re-initialize the client on every `sendAlert` call.
- Never create a new `ExecutorService` per notification.
- Set concurrency limits and queues at the application layer to control bursts.
- Monitor latency, queue size, active in-flight requests, and error rates.
- When rotating tokens or proxies, update configuration through deployment workflows; never mutate global configuration variables arbitrarily while requests are running.

HTTP connection pooling and keep-alive are managed by the SDK's transport. If the application needs to tune connection counts, idle timeouts, or dedicated pools, check the public API of your exact SDK version. Do not rely on internal classes or reflection to modify pools, as dependency upgrades can change implementation details.

## 12. TLS, Certificates, and Protecting Credentials

Requests to Slack must use HTTPS and verify server certificates. In enterprise environments, TLS errors often appear when proxy inspection uses an internal CA not yet trusted by the JVM.

Resolve in order:

1. Determine whether the failure lies in DNS, proxy connectivity, TLS handshake, or hostname verification.
2. Inspect the certificate chain returned by the proxy or Slack.
3. If the organization uses an internal CA for TLS inspection, add the approved CA to the JVM trust store through administrative procedures.
4. Restart the application and test connectivity from the actual deployment container or host.
5. Verify that requests still target the right Slack hostname and certificates are verified.

Never use a trust-all manager, disable hostname verification, or downgrade TLS to bypass connection errors. Doing so disables server authentication and can expose tokens to a spoofed endpoint.

Never log Bearer tokens, `Authorization` headers, proxy passwords, cookies, or URLs containing credentials. If request/response logging is enabled, strip sensitive headers and limit logged content.

## 13. Logging and Response Handlers

`SlackConfig` supports response handlers to execute logic after receiving responses. The `prettyResponseLoggingEnabled` option prints full JSON responses in a readable format. This is helpful when debugging in development, but should not be enabled indiscriminately in production because responses can contain data that should not be written to logs.

Operational logs should focus on metadata:

| Log Field | Purpose |
|---|---|
| `event_id` | Correlate with the business event |
| `slack_method` | Identify which API was called, e.g., `chat.postMessage` |
| `duration_ms` | Track total latency |
| `http_status` | Classify HTTP errors if any |
| `slack_error` | Error code from `ok: false` responses |
| `attempt` | Delivery attempt number |
| `outcome` | `SUCCESS`, `API_ERROR`, `TIMEOUT`, `NETWORK_ERROR`, or appropriate status |

Do not log tokens, full message contents, file bytes, or proxy credentials. Channel IDs and incident IDs should be logged only as permitted by the organization's logging policy.

## 14. Choosing Timeouts and Concurrency by Notification Type

Not every notification type needs the same deadline. They can be grouped as follows:

| Notification Type | Characteristics | Recommended Handling |
|---|---|---|
| Urgent production alerts | Need prompt delivery, may occur in bursts | Dedicated worker, bounded concurrency, reasonable deadlines, controlled retries |
| Incident progress updates | Can group multiple updates into a thread | Use a queue to avoid blocking business requests; rate-limit frequency |
| Scheduled reports or large files | May take longer | Run in background, size/upload-aware timeouts, persist step-by-step state |
| Low-priority notifications | Can tolerate delays | Place in a bounded queue and process after load subsides |

If timeouts are too short, requests may be aborted while Slack has already received the data. If timeouts are too long, workers stay occupied and queues back up. Measure actual latency, define business deadlines, and test under load before picking values.

A timed-out worker does not mean Slack did not receive the message. For notifications creating new messages, use an internal event key and `UNKNOWN` status to reconcile before retrying. For thread replies, retain `channel_id` and `root_ts` to avoid posting updates into the wrong thread.

## 15. Testing Proxy and HTTP Client Behavior

Tests should run from an environment close to production, because proxies, DNS, trust stores, and firewalls may differ from developer workstations.

| Test Scenario | What to Verify |
|---|---|
| No proxy configured | Application connects directly per network policy |
| Valid proxy | Requests route through the right proxy and reach Slack |
| Unreachable proxy | Application receives a clear connection error, does not retry infinitely |
| Proxy returns HTTP 407 | Proxy authentication error identified and escalated to network admins |
| TLS-inspecting proxy | JVM properly validates certificate chain and hostname |
| Slow connection | Connect timeout or request deadline triggers as designed |
| Slack returns HTTP 429 | Async client handles by default or fails so app retries per configuration |
| Slack returns HTTP 200 with `ok: false` | Application classifies as API error instead of treating as success |
| Timeout after sending message | Delivery status marked unknown without immediately creating duplicate messages |
| High concurrent requests | Queues and worker pools do not grow unbounded |

You can use an HTTP mock server like MockWebServer or WireMock to simulate slow responses, HTTP 429, HTTP 5xx, and `ok: false` responses. Testing against real Slack should use a test workspace and channel, minimal-scope tokens, and non-sensitive content.

## 16. Complete Configuration Example for a Notification Service

Suppose `support-api` detects multiple incidents in a short period. Spring initializes a Slack instance with a proxy, creates an async client, and uses a business queue to send notifications. Each event has an `event_id`, routed channel, and sanitized content.

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

public class SlackAsyncSender {
    private final AsyncMethodsClient methods;

    public SlackAsyncSender(Slack slack, String botToken) {
        this.methods = slack.methodsAsync(botToken);
    }

    public CompletableFuture<ChatPostMessageResponse> send(
            String channelId,
            String text) {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text));
    }
}
```

The Slack instance is created at the configuration layer:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.setProxyUrl("http://proxy.internal.example:8080");

Slack slack = Slack.getInstance(config);
SlackAsyncSender sender = new SlackAsyncSender(slack, botToken);
```

Business processing flow:

1. Receive event and generate a unique `event_id`.
2. Select channel ID from approved routing configuration.
3. Persist `PENDING` status before sending.
4. Send via the async client and observe the `CompletableFuture`.
5. If `ok: true`, save `channel` and `ts`, then mark `SENT`.
6. If `ok: false`, classify the error code and route to configuration or permission handling.
7. If the future fails due to network or timeout, mark `UNKNOWN` or an equivalent status to reconcile before resending.
8. On HTTP 429, rely on the SDK's default retry behavior or enable `rejectRateLimitedCalls` so the application handles `Retry-After` itself.

## 17. Common Configuration and Operational Pitfalls

- **Creating a Slack client per request:** Increases connection setup overhead and complicates configuration management; initialize the client once at application startup.
- **Calling nonexistent timeout setters:** Check the Javadoc of your exact version; do not guess API names.
- **Confusing request timeout with connect timeout:** A total deadline does not tell you which phase is slow.
- **Treating `Future.get(timeout)` as request cancellation:** The thread stops waiting, but the background request may keep running.
- **Skipping proxy settings in production:** Requests can fail due to egress policies even if they worked on a local machine.
- **Embedding passwords in proxy URLs:** Risks exposure via configuration, logs, or exceptions.
- **Ignoring internal CA certificates:** TLS handshakes fail when proxy inspection is enabled.
- **Disabling TLS verification:** Weakens protection for tokens and data in transit.
- **Calling synchronous `MethodsClient` on an event loop:** Can block the entire reactive processing thread.
- **Assuming the async client is never rate-limited:** The SDK provides queuing and 429 retries, but load control and error handling are still required.
- **Retrying every `IOException`:** Can create duplicate messages if Slack already received the request before the connection dropped.
- **Enabling pretty response logging in production:** Can write unnecessary full responses into logs.
- **Not checking `ok`:** HTTP 2xx does not mean the Slack operation succeeded.

## 18. References

- [Slack Java SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/) — initializing the Slack client, `SlackConfig`, proxies, async client, rate limits, and error handling.
- [Java Slack SDK `SlackConfig` Javadoc](https://javadoc.io/doc/com.slack.api/slack-api-client/latest/com/slack/api/SlackConfig.html) — checking configuration options per SDK version.
- [Java `HttpClient` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — configuring connections, proxies, and the JDK HTTP client.
- [Java `HttpRequest.Builder` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — configuring request timeouts and request bodies.
