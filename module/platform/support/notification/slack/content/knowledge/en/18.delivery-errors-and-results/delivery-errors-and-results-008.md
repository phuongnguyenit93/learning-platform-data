# Distinguishing DNS, TLS, proxy, connect timeout, and response reading errors

In module `SUPPORT_NOTIFICATION_SLACK`, Java/Spring applications send alerts to Slack via Incoming Webhooks or the Slack Web API using the Slack Java SDK or an HTTP client. A failed send call can originate at several layers: domain name resolution, TCP connection setup, TLS handshake, corporate proxy, timeouts, or Slack's response content. Lumping all of these into a single "failed to send Slack" error makes it hard for operations to tell whether to fix DNS, networking, certificates, proxy settings, or payloads.

It is critical to distinguish **failures before an HTTP response** from **error HTTP responses**. DNS, TLS, and connect timeouts typically occur before a request reaches the Slack API. Read timeouts can occur after the request was already sent, leaving the delivery outcome undetermined. Once an HTTP response is received, read both the status code and the body: the Slack Web API can return HTTP `200` with JSON containing `ok: false`.

## Looking at a request by layer

An HTTPS request from Java/Spring to Slack typically passes through these steps:

```text
Java/Spring Application
        |
        v
   DNS resolution
        |
        v
 TCP connection (Slack or proxy)
        |
        v
 Proxy CONNECT (if using HTTPS proxy)
        |
        v
 TLS handshake + certificate validation
        |
        v
 HTTP request sent
        |
        v
 HTTP status + headers + response body
        |
        v
 Slack API result (ok/error) or webhook result
```

Steps may be performed differently by the client or proxy. For example, when using a proxy, Java may resolve only the proxy hostname while the proxy itself resolves the Slack hostname. In that case, a DNS failure at the proxy will not necessarily surface as an `UnknownHostException` on the application host. Identify whether requests go directly or via a proxy before concluding which DNS failed.

## Quick distinction of error types

| Error group | Typical signals in Java | Did request reach Slack? | First area to investigate |
| --- | --- | --- | --- |
| DNS | `UnknownHostException`, hostname resolution failure | Usually no | Slack or proxy hostname, DNS resolver, network/VPN |
| TLS | `SSLHandshakeException`, `SSLPeerUnverifiedException`, `CertificateException` | HTTPS connection not completed | Certificate chain, hostname/SAN, CA, TLS interception |
| Proxy | HTTP `407`, CONNECT failure, proxy returning `502`/`503`/`504` | May not have reached Slack | Proxy host/port, auth, allowlist, and HTTPS tunnel |
| Connect timeout | `HttpConnectTimeoutException`, `ConnectException` | Usually TCP connection not established | Firewall, routing, NAT, unresponsive proxy, or blocked port |
| Read/response timeout | `HttpTimeoutException`, `SocketTimeoutException`, or body read error | Request may have been sent and processed by Slack | Slack latency, proxy timeout, interrupted response; assess duplicate risk |
| HTTP/API error | `HttpResponse` or typed SDK response received | Response received from an HTTP endpoint | Status, headers, body, and Slack `ok`/`error` fields |

Exception names depend on the HTTP client and SDK version. `RestTemplate` often wraps I/O errors in `ResourceAccessException`; WebClient may wrap connection errors in `WebClientRequestException`; the Slack SDK may raise `IOException`, `SlackApiException`, or return an unsuccessful API response. Inspect the `cause` chain and response metadata rather than relying solely on the outermost exception name.

## DNS errors: unable to resolve hostname

DNS translates a hostname into an IP address so the client knows where to connect. If a hostname cannot be resolved, Java may throw `UnknownHostException` before establishing a TCP connection.

Common causes:

- The machine or container DNS resolver is down.
- The workload is not connected to the required VPN or internal network.
- DNS policies block external lookups or fail to resolve the proxy hostname.
- Hostname configuration is wrong, missing, or contains extra characters.
- Through a proxy, the proxy fails to resolve Slack's hostname even though the app host resolves the proxy.

Distinguish which hostname is failing:

- Direct connection: the application usually must resolve Slack's API or webhook hostname.
- Via HTTP proxy: the application must resolve the proxy hostname; the proxy may resolve Slack's hostname after receiving CONNECT/request.

Verify from the actual application runtime environment, such as inside the same container or VM:

```powershell
Resolve-DnsName slack.com
Resolve-DnsName proxy.corp.example
```

These commands are examples; use the actual Slack endpoint or proxy hostname from your deployed configuration. Checking DNS from a laptop is not enough to prove DNS behaves the same in a Kubernetes pod, container, or production server.

Never apply a long-term fix by hard-coding Slack's IP in the hosts file. Service IPs can change, CDNs/load balancers return multiple IPs, and TLS still needs the proper hostname to verify certificates. Fix the DNS resolver, search domain, network policy, or proxy config in the target environment.

## TLS errors: TCP may be open, yet HTTPS failed to establish

After opening a TCP connection, client and server perform a TLS handshake. The client validates the server certificate, CA chain, validity period, hostname, and TLS parameters. If verification fails, no HTTP request is sent over that HTTPS connection.

Common signals:

- `SSLHandshakeException`: handshake failed; inspect nested exceptions for the specific cause.
- `PKIX path building failed`: Java could not build a certificate chain to a trusted CA.
- `CertificateExpiredException`: the certificate has expired.
- `No subject alternative DNS name matching ...`: hostname does not match SAN in the certificate.
- `SSLPeerUnverifiedException`: peer identity could not be verified per client configuration.

Causes may include a JVM truststore missing a CA, missing intermediate certificates, skewed system clock, hostname/SNI mismatch, or a corporate proxy performing TLS inspection with an internal CA not yet installed in the workload's truststore.

Handling approach:

1. Identify the actual hostname in the URL the client connects to.
2. Check system date/time and certificate expiration.
3. Check the certificate chain and CAs trusted by the JVM.
4. If the organization uses TLS inspection, obtain the internal CA from a trusted administrative channel and configure a dedicated truststore for the application.
5. Check hostname/SNI and proxy tunnel settings.

Never disable hostname verification, never use a trust manager that accepts all certificates, and never enable `TrustAllStrategy` in production. Doing so turns a configuration issue into an endpoint spoofing vulnerability that can leak bot tokens or webhook URLs. If a custom `SSLContext` is required, add only organization-approved CAs to the truststore while keeping hostname verification enabled.

## Proxy errors: requests do not go directly to Slack

In corporate networks, applications often must send HTTPS via a proxy. With an HTTPS proxy, the client typically opens a TCP connection to the proxy and requests a tunnel via HTTP `CONNECT` to the target host and port. Once the tunnel is established, the TLS handshake runs through that tunnel.

Signals to recognize:

| Signal | Possible meaning | Action |
| --- | --- | --- |
| `407 Proxy Authentication Required` | Proxy requires authentication or credentials are invalid | Check proxy auth mechanism and credentials provisioned for the workload |
| `CONNECT` rejected | Proxy denies tunneling to target host/port | Check hostname allowlist, HTTPS port, and proxy policy |
| Proxy returns `502`, `503`, or `504` | Proxy cannot reach upstream or upstream timed out | Check proxy logs, proxy-side DNS, and outbound Internet path |
| `UnknownHostException` for proxy host | Application host cannot resolve proxy hostname | Check internal DNS and proxy host configuration |
| TLS certificate issued by internal CA | Proxy may be performing TLS inspection | Verify TLS inspection policy and install internal CA properly |

In Java, proxies can be configured via `ProxySelector`, HTTP client configuration, or JVM system properties like `https.proxyHost` and `https.proxyPort`, depending on the library. Do not assume every HTTP client automatically reads `HTTP_PROXY`/`HTTPS_PROXY` environment variables; verify the behavior of the actual client in use.

Java 11 `HttpClient` example using an HTTP proxy:

```java
ProxySelector proxySelector = ProxySelector.of(
    new InetSocketAddress("proxy.corp.example", 8080));

HttpClient client = HttpClient.newBuilder()
    .proxy(proxySelector)
    .connectTimeout(Duration.ofSeconds(4))
    .build();
```

If the proxy requires authentication, configure an `Authenticator` matching the proxy mechanism and retrieve username/password from a secret store. Never log `Proxy-Authorization`, passwords, webhook URLs, or bot tokens. Proxy configuration syntax in the Slack Java SDK may depend on version and HTTP transport; verify documentation for your exact version before assuming JVM properties apply automatically.

## Connect timeout: failed to establish connection within allowed time

A connect timeout occurs when the client cannot complete opening a TCP connection within the configured deadline. When routing via a proxy, the first TCP connection is to the proxy; failure may mean the proxy is unresponsive even when Slack endpoints are healthy.

Common causes:

- Firewall or network policy blocks the destination port.
- Routing, NAT, or egress gateway is down.
- Proxy is overloaded or unreachable.
- Target host refuses connections or the network drops packets.
- Configured timeout is too short for actual network conditions.

Java HTTP Client's `HttpConnectTimeoutException` is a clear signal for connect timeouts. `ConnectException` may indicate connection refused or other TCP errors. Some libraries surface only `SocketTimeoutException` or `ResourceAccessException`; inspect the cause chain.

Connect timeout differs from read timeout. On a connect timeout, the client did not establish a connection to send the HTTP request. On a read timeout, the connection was established and the request may have reached Slack. Therefore, retry policies may differ.

## Read timeout and response reading errors

After the request is sent, the client waits for status, headers, and body. If Slack or a proxy fails to return data within the configured window, the client may throw `HttpTimeoutException`, `SocketTimeoutException`, or a stream read error.

This is the category requiring the most caution when sending notifications. Slack may have processed the request successfully while the response was lost or delayed. Retrying immediately can deliver duplicate messages to the channel.

Distinguish several cases:

- **Response headers not yet received:** unclear whether Slack processed the request.
- **Status/headers received, body truncated:** the endpoint responded, yet the application did not read enough content to determine the API outcome.
- **Body read, JSON parsing failed:** an HTTP response arrived; the issue lies in response content or parser, not DNS/TCP.
- **Slack Web API returns `ok: false`:** the request reached the API and the API returned a business error; not a read timeout.

With Java `HttpClient`, `HttpRequest.timeout(...)` sets the request timeout. `connectTimeout(...)` on `HttpClient.Builder` controls connection setup duration. There is no single unified read-timeout API across all HTTP clients; if using Apache HttpClient, OkHttp, RestTemplate, or WebClient, configure timeouts per your specific transport and version.

Java 11 example setting connect timeout and request timeout:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder(webhookUri)
    .timeout(Duration.ofSeconds(8))
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(json))
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

These numbers are illustrative only. Choose timeouts based on SLAs, network latency, payload size, and notification deadlines. `BodyHandlers.ofString` suits small JSON responses; bound response sizes if reading from less trusted endpoints. For large files, use streaming and manage stream read timeouts per HTTP client.

## Reading HTTP responses differs from reading Slack business results

When a response arrives, inspect in order:

1. HTTP status code.
2. Relevant headers such as `Retry-After`, `Content-Type`, and request/correlation ID if present.
3. Response body per the endpoint's format.
4. Slack API business fields, especially `ok` and `error`.

The Slack Web API normally returns JSON—for example, HTTP `200`, yet the body may be:

```json
{
  "ok": false,
  "error": "channel_not_found"
}
```

The HTTP request reached the Slack API and received an HTTP-level success response, yet the business operation was rejected. With the Slack Java SDK, check `response.isOk()` and `response.getError()`; do not equate the absence of an exception with success.

Incoming Webhooks normally return HTTP `200` with body `ok` when Slack accepts the payload. Check status and body per the webhook contract. If receiving `invalid_payload`, `no_text`, or another error, fix the payload/config before retrying.

Some HTTP status groups:

| Status | Interpretation | Handling |
| --- | --- | --- |
| `2xx` | HTTP endpoint responded successfully at transport layer | Still inspect body and `ok` per API |
| `400` | Invalid request or payload | Check parameters, JSON, and schema; do not retry unchanged |
| `401`/`403` | Authentication or authorization denied | Check token, scope, installation, and policy |
| `404` | Endpoint or resource not found | Check URL, channel ID, and workspace context |
| `407` | Proxy requires authentication | Check proxy credentials |
| `429` | Rate limit | Honor `Retry-After` and throttle cluster-wide |
| `5xx` | Endpoint or proxy server error | Bounded retry with backoff and jitter; treat outcome as undetermined if request was sent |

Proxies can also return `502`/`504`; where possible, inspect response headers and logs to distinguish proxy errors from Slack errors. Never assume every `5xx` came from Slack.

## Classifying exceptions in Java without losing root causes

A high-level exception can wrap the root cause across multiple layers. For diagnosis, record the root exception type and relevant causes, while never logging full requests or URIs containing secrets.

Helper example to find root cause:

```java
static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while (current.getCause() != null && current.getCause() != current) {
        current = current.getCause();
    }
    return current;
}
```

I/O error classification example:

```java
try {
    HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    return slackResponseParser.parse(response);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new SlackDeliveryException("Slack request interrupted", e);
} catch (IOException e) {
    Throwable cause = rootCause(e);

    if (cause instanceof HttpConnectTimeoutException) {
        throw new SlackConnectTimeoutException(e);
    }
    if (cause instanceof HttpTimeoutException || cause instanceof SocketTimeoutException) {
        throw new SlackResponseTimeoutException(e);
    }
    if (cause instanceof UnknownHostException) {
        throw new SlackDnsException(e);
    }
    if (cause instanceof SSLException) {
        throw new SlackTlsException(e);
    }
    if (cause instanceof ConnectException) {
        throw new SlackConnectionException(e);
    }

    throw new SlackTransportException(e);
}
```

The `Slack...Exception` exceptions in this example are internal types. Depending on the HTTP client, errors may be wrapped or have root causes other than those above; walk the entire cause chain rather than inspecting only a single root cause when exact classification is needed. Do not turn every `IOException` into a DNS or timeout error. Preserve the cause for investigation while sanitizing sensitive details before logging.

## Retry policy by error type

Do not retry all errors the same way. Reference policy:

| Error type | Should retry? | Notes |
| --- | --- | --- |
| Temporary DNS | Possibly, with backoff and bounded attempts | If hostname is wrong or DNS policy blocks permanently, retries will not help |
| TLS certificate/hostname validation | Do not retry continuously | Fix truststore, hostname, or proxy inspection first |
| Proxy `407` or policy-rejected CONNECT | Do not retry unchanged | Fix authentication or allowlist |
| Connect timeout | Bounded retry allowed | Usually request was not sent, yet verify transport path |
| Read timeout after send | Retry per duplicate policy | Outcome may be undetermined; reconcile or accept at-least-once |
| HTTP `429` | Yes, after `Retry-After` | Shared limiter must update cooldown |
| HTTP `5xx` | Possibly, with backoff/jitter | Do not retry infinitely; consider whether endpoint processed request |
| Slack `ok: false` due to scope/channel/payload | Usually do not retry unchanged | Fix permissions, route, or payload |
| Unparseable JSON response | Do not resend immediately | Save sanitized response, check SDK/parser/version; request may already have been processed |

For any failure after a request may have left the application, distinguish **safe retry** from **retry with duplicate risk**. Slack does not provide a universal idempotency key for all message-sending commands. Use notification ID/correlation ID, record attempts, and where appropriate reconcile message history before redriving.

## Logging and telemetry to pinpoint the failing layer

Each send attempt should record non-sensitive fields:

- Notification ID, correlation ID, and attempt ID.
- Delivery mechanism: Web API or Incoming Webhook.
- Normalized destination hostname, excluding secret webhook paths/queries.
- Whether a proxy was used and a sanitized proxy alias.
- Root exception class and DNS/connect/request timings if exposed by the client.
- HTTP status, Slack error code, `Retry-After`, and processing duration.
- Route key, workspace context, and final status.

Never log bot tokens, `Authorization` headers, `Proxy-Authorization`, full webhook URLs, signing secrets, or payloads containing sensitive data. For Incoming Webhooks, the URL path normally contains secrets; log only the hostname or an internal configuration ID.

You can define separate metrics for `dns_failure`, `tls_failure`, `proxy_failure`, `connect_timeout`, `response_timeout`, `http_429`, `slack_api_error`, and `response_parse_error`. Use low-cardinality labels such as delivery mode, exception class, and route group; never use tokens, URLs, notification IDs, or message contents as metric labels.

## Practical diagnostic workflow

When an alert fails to reach Slack, narrow down the cause in order:

1. Determine whether the request uses the Web API or an Incoming Webhook and capture the sanitized target hostname.
2. Determine whether the app connects directly or via a proxy; note the proxy alias and runtime environment.
3. Test DNS for the exact hostname requiring resolution from the right container/host.
4. Check TCP connectivity to Slack or the proxy, including firewalls, routing, and ports.
5. Check proxy authentication, CONNECT tunneling, and allowlists if applicable.
6. Check TLS certificate chain, hostname, CAs, and system clock.
7. Distinguish connect timeouts from timeouts waiting for/reading the response.
8. If an HTTP response arrived, read status, headers, and body; for Web API check `ok`/`error`.
9. Choose appropriate config fixes or retries; update notification state and avoid blind retries.

Do not run tests from a laptop and assume production shares the same behavior. DNS, proxies, truststores, and firewalls often differ across personal machines, containers, Kubernetes nodes, and servers.

## Testing network and response failures

Test the HTTP adapter using a mock server or test transport, then run integration tests from a production-like environment:

| Scenario | Expected outcome |
| --- | --- |
| Hostname cannot resolve | Classified as DNS; no tokens/secret URLs logged |
| Proxy hostname cannot resolve | Failure attributed to proxy endpoint |
| TCP connection refused | Classified as connection failure; check routing/firewall |
| Connect timeout | Recorded as connect timeout separately from response timeout |
| Untrusted TLS certificate | Classified as TLS; certificate validation remains enabled |
| Hostname mismatch on certificate | Hostname verification error reported |
| Proxy returns `407` | Classified as proxy authentication |
| Proxy denies CONNECT | Classified as tunnel/policy failure |
| Slack fails to respond within timeout | Recorded as undetermined outcome with duplicate control on retry |
| Truncated response body or invalid JSON | Classified as response read/parse, not confused with DNS/TLS |
| Web API returns HTTP `200`, `ok=false` | Marked API failure per `error` code |
| Webhook returns HTTP `200`, body `ok` | Marked delivered successfully |
| Slack returns HTTP `429` | Honors `Retry-After` and shared cooldown |
| Slack/proxy returns `5xx` | Bounded retry with backoff |

Mock servers produce deterministic statuses and bodies. Real DNS, TLS, and proxy failures should be tested in controlled network test environments; never ship dummy certificates or trust-all configs to production. For timeouts, verify the sender does not immediately mark `FAILED` if Slack may have received the request.

## Implementation principles

- Classify DNS, TLS, proxy, connect timeout, response timeout, and HTTP/API errors into separate categories.
- Test from the exact host/container and network path used by the application.
- With proxies, verify proxy connectivity, authentication, CONNECT, and proxy-side DNS.
- Keep TLS certificate and hostname verification enabled; add only trusted CAs to the truststore.
- Configure finite connect and request/response timeouts per SLA.
- Read HTTP status, headers, and body; for Slack Web API always check `isOk()` or the `ok` field.
- Do not retry fixed configuration errors; honor `Retry-After` for HTTP `429`.
- Treat read timeouts after sending as potentially undetermined outcomes and evaluate duplicate risk.
- Log sanitized exception class, status, and correlation ID; never log tokens, proxy credentials, or webhook URLs.
- Test network failures and response handling separately.

Distinguishing DNS, TLS, proxy, connect timeout, and response reading errors helps operations identify the exact failing layer. When Java/Spring accurately records root causes, inspects responses per Slack's contract, and retries according to request certainty, notification systems recover cleanly without leaking credentials or creating duplicate alerts.
