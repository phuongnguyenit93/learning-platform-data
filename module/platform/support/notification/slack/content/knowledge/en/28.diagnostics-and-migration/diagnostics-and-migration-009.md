# Signature mismatch due to body transformation, wrong secret, or clock skew

Slack signs every HTTP request sent to an application's Request URL using its Signing Secret. The application verifies the signature from the `X-Slack-Signature` header, the timestamp in `X-Slack-Request-Timestamp`, and the **exact raw request body as sent by Slack**. If the body is parsed and re-serialized, form data is decoded and re-encoded, a proxy alters the payload, or the server uses the wrong Signing Secret, the HMAC verification will fail.

Another common cause is server clock drift relative to Slack. The request timestamp limits request age; Slack recommends accepting only timestamps within 5 minutes of the current time. Therefore, you must inspect the body, secret, HMAC algorithm, and clock together. Never disable signature verification just to get a webhook working again.

## 1. Which components does Slack sign?

Slack sends two critical headers:

- `X-Slack-Request-Timestamp`: Unix timestamp in seconds when Slack generated the request.
- `X-Slack-Signature`: versioned HMAC signature, currently formatted as `v0=...`.

The application constructs the signature base string in exact order:

```text
v0:{timestamp}:{raw_request_body}
```

Where:

- `v0` is the version prefix of the signature scheme.
- `timestamp` is the verbatim value of the `X-Slack-Request-Timestamp` header.
- `raw_request_body` is the entire received body, preserving exact bytes and character order.

The application uses the Slack app's Signing Secret as the HMAC-SHA256 key over the base string, encodes the digest in hexadecimal, and prepends `v0=` to compare against `X-Slack-Signature`.

Never sign a JSON object after deserialization. For example, these two bodies represent identical JSON data yet are completely different byte strings:

```json
{"type":"event_callback","team_id":"T123","event":{"type":"app_mention"}}
```

```json
{
  "type": "event_callback",
  "team_id": "T123",
  "event": { "type": "app_mention" }
}
```

Whitespace, key ordering, newlines, and encoding are all part of the raw body. A signature valid for the first body will fail for the second.

## 2. Signing Secret differs from Bot Token and Verification Token

Slack credentials serve distinct purposes:

| Credential | Purpose | Used to verify HTTP signatures? |
|---|---|---|
| Signing Secret | Computes and verifies HMAC signatures on requests from Slack | Yes |
| Bot Token (`xoxb-...`) | Calls Slack Web API with bot permissions | No |
| User Token (`xoxp-...`) | Calls Web API under granted user permissions | No |
| App-level Token (`xapp-...`) | Connects Socket Mode or app-level features with matching scopes | No |
| Legacy Verification Token | Legacy verification token inside old payloads | Never substitute for Signing Secret |

Retrieve the Signing Secret from the Basic Information page of your Slack app. Load the secret from an appropriate secret manager/environment variable rather than hardcoding it in source code or committing it to a repository.

Never compute HMAC using a Bot Token, App-level Token, Incoming Webhook URL, or Verification Token. With the wrong secret, every valid request gets rejected even when the body and timestamp are exact.

## 3. Why must the raw body remain untouched?

HMAC verifies a byte sequence, not post-parse JSON semantics. Any of the following operations can break the signature:

- Reading JSON into objects and re-serializing with different key order or whitespace.
- Decoding `application/x-www-form-urlencoded` and re-encoding with different escaping.
- Converting `+` to spaces or changing percent-encoding such as `%2F` vs. `/`.
- Changing character sets or normalizing Unicode.
- Normalizing `\r\n` line endings to `\n`.
- Middleware reading the request stream before the verification filter, leaving an empty or partial stream.
- Reverse proxies, API gateways, or WAFs rewriting the body, adding/removing bytes, or altering compression before forwarding.
- Calling `getParameter()`/`getParameterMap()` on form requests before reading raw bytes.

For the Slack Events API, the body is typically JSON. For slash commands and many interactive payloads, the body is typically `form-urlencoded` containing a `payload` parameter with encoded JSON. In both cases, HMAC is computed over **the entire original HTTP body**, not the inner decoded `payload` JSON and not a parsed parameter map.

## 4. Correct processing order in Spring

The signature verification filter must run before any component that parses or consumes the body. An appropriate HTTP pipeline:

1. Accept the request and enforce body-size limits.
2. Read both Slack headers.
3. Read the raw body into a size-bounded byte array.
4. Check that the timestamp falls within the allowed window.
5. Compute HMAC-SHA256 using the Signing Secret and raw body.
6. Compare signatures using a constant-time comparison.
7. If valid, wrap the request with a replayable body wrapper for Spring MVC/Bolt handlers.
8. Only after verification, parse JSON/form data and execute business logic.

Never place a form-parsing filter or request-body logging filter ahead of the signature filter. When using Spring Security, servlet filters, or an API gateway, verify the actual runtime filter chain order rather than assuming bean declaration order suffices.

### Note on `ContentCachingRequestWrapper`

Spring's `ContentCachingRequestWrapper` caches bytes as downstream code reads the stream; it does not automatically make the body replayable if your filter already exhausted the stream before calling `filterChain.doFilter(...)`. When a filter must read the body to verify signatures and still pass the body to controllers, use a request wrapper that stores the byte array and creates a fresh input stream from those bytes, or a tested replayable-body mechanism.

## 5. HMAC-SHA256 verification function in Java

The example below accepts the raw body as `byte[]` without pre-parsing. It checks header format, validates the 5-minute timestamp window, and performs a constant-time signature comparison.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackSignatureVerifier {
    private static final Pattern TIMESTAMP = Pattern.compile("[0-9]{1,12}");
    private static final Pattern SIGNATURE = Pattern.compile("v0=[0-9a-f]{64}");
    private static final long MAX_CLOCK_SKEW_SECONDS = 5 * 60;

    private SlackSignatureVerifier() {}

    public static boolean isValid(
            String signingSecret,
            String requestTimestamp,
            String slackSignature,
            byte[] rawBody,
            Clock clock) {

        if (signingSecret == null || signingSecret.isBlank()
                || requestTimestamp == null
                || slackSignature == null
                || rawBody == null
                || clock == null) {
            return false;
        }

        if (!TIMESTAMP.matcher(requestTimestamp).matches()
                || !SIGNATURE.matcher(slackSignature).matches()) {
            return false;
        }

        long requestEpochSeconds;
        try {
            requestEpochSeconds = Long.parseLong(requestTimestamp);
        } catch (NumberFormatException e) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (Math.abs(now - requestEpochSeconds) > MAX_CLOCK_SKEW_SECONDS) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            SecretKeySpec key = new SecretKeySpec(
                signingSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256");
            mac.init(key);

            byte[] prefix = ("v0:" + requestTimestamp + ":")
                .getBytes(StandardCharsets.UTF_8);
            mac.update(prefix);
            byte[] digest = mac.doFinal(rawBody);

            String expected = "v0=" + HexFormat.of().formatHex(digest);
            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                slackSignature.getBytes(StandardCharsets.US_ASCII));
        } catch (Exception e) {
            // Log/emit metric with redacted internal error code; never log secret or body.
            return false;
        }
    }
}
```

`HexFormat` was introduced in Java 17. On Java 8/11, replace it with a helper converting a byte array to lowercase hex. The timestamp regex bounds digit length to avoid abnormal inputs; the 5-minute window follows Slack's freshness guidance. Inject `Clock` for deterministic timestamp testing.

`Math.abs(now - requestEpochSeconds)` is safe here because the header is constrained to 12 digits; if you alter validation, guard against overflow when computing skew. In production, separate format, timestamp, and HMAC failure reasons for sharper metrics without exposing those details to unauthenticated callers.

Never use `String.equals()` or `==` to compare signatures. `MessageDigest.isEqual()` avoids early termination on the first mismatched byte. Compare signature strings only after format validation using ASCII bytes.

## 6. Handling `form-urlencoded` and JSON bodies

The signature filter does not care whether a payload is JSON or form-encoded. It only needs to preserve raw bytes and verify before parsing.

### JSON Events API

Example raw body:

```json
{"type":"event_callback","team_id":"T123","event_id":"Ev123"}
```

Sign the exact byte sequence of the entire JSON above. Never parse into `JsonNode` and re-serialize before computing HMAC.

### Slash command or interactive payload

Example raw `form-urlencoded` body:

```text
token=legacy-token&team_id=T123&command=%2Fnotify&text=hello+world
```

For interactive payloads, the body may contain `payload=%7B%22type%22%3A...`. HMAC must use the entire verbatim `form-urlencoded` body. Never extract the decoded `payload` value and sign only the inner JSON.

If a filter calls `request.getParameter("payload")` before reading the body, the servlet container may parse and consume the form body. Ensure the signature filter runs ahead of parameter parsing or uses a wrapper holding the raw bytes.

## 7. Spring Servlet filter example

The filter below illustrates processing order. `readBoundedBody` must enforce size bounds, while `CachedBodyHttpServletRequest` wraps the read byte array to serve fresh streams.

```java
@Component
public class SlackSignatureFilter extends OncePerRequestFilter {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final SlackSignatureVerifier verifier;
    private final SlackSecretProvider secretProvider;
    private final Clock clock;

    public SlackSignatureFilter(
            SlackSignatureVerifier verifier,
            SlackSecretProvider secretProvider,
            Clock clock) {
        this.verifier = verifier;
        this.secretProvider = secretProvider;
        this.clock = clock;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        if (!isSlackRequestPath(request.getRequestURI())) {
            filterChain.doFilter(request, response);
            return;
        }

        String timestamp = request.getHeader("X-Slack-Request-Timestamp");
        String signature = request.getHeader("X-Slack-Signature");
        byte[] rawBody = readBoundedBody(request.getInputStream(), MAX_BODY_BYTES);

        boolean valid = verifier.isValid(
            secretProvider.currentSigningSecret(),
            timestamp,
            signature,
            rawBody,
            clock
        );

        if (!valid) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        HttpServletRequest replayable =
            new CachedBodyHttpServletRequest(request, rawBody);
        filterChain.doFilter(replayable, response);
    }

    private boolean isSlackRequestPath(String path) {
        return path.startsWith("/slack/");
    }
}
```

`readBoundedBody`, `CachedBodyHttpServletRequest`, `SlackSecretProvider`, and bean registration must be implemented by the application. Never call unbounded `readAllBytes()` on public endpoints; checking `Content-Length` is only preliminary because requests can use chunked transfer encoding. Enforce the size limit while reading the stream.

This example targets the Servlet stack. In WebFlux, verify signatures over `DataBuffer` before body decoding and ensure buffers are not consumed in a way that starves downstream handlers. Never copy a servlet filter verbatim into WebFlux.

### Request wrapper must make the body replayable

The wrapper stores the byte array and overrides both `getInputStream()` and `getReader()` so controllers can read from the start. With Jakarta Servlet, streams wrap `ByteArrayInputStream`:

```java
public final class CachedBodyHttpServletRequest extends HttpServletRequestWrapper {
    private final byte[] body;

    public CachedBodyHttpServletRequest(HttpServletRequest request, byte[] body) {
        super(request);
        this.body = body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream input = new ByteArrayInputStream(body);
        return new ServletInputStream() {
            @Override
            public int read() {
                return input.read();
            }

            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Async non-blocking reads are not supported by this wrapper");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String encoding = getCharacterEncoding();
        Charset charset = encoding == null
            ? StandardCharsets.UTF_8
            : Charset.forName(encoding);
        return new BufferedReader(
            new InputStreamReader(getInputStream(), charset));
    }
}
```

This condensed wrapper targets synchronous Spring MVC request bodies. If your application enables Servlet async/non-blocking I/O, implement `ReadListener` per contract or use an async-tested wrapper. Never deploy this simplified snippet as a general non-blocking implementation.

## 8. Causes of body mutation in reverse proxies or middleware

When HMAC passes in unit tests yet fails in staging/production, compare bytes at the ingress boundary and inside the application. Inspect:

- Does an API gateway/WAF parse and re-serialize JSON?
- Does logging middleware consume the request body before the signature filter?
- Does a proxy alter charset, newlines, or form encoding?
- Does an earlier filter call `getParameterMap()` or `getReader()`?
- Is the request decompressed/recompressed or having its content encoding rewritten?
- Did ingress truncate or cap the body?
- Are `X-Slack-Signature` and `X-Slack-Request-Timestamp` forwarded intact?
- Is the application verifying after the framework already bound the body into an object?

In Nginx or an ingress controller, ensure Slack headers are forwarded and bodies are not rewritten by custom middleware. HTTP header names are case-insensitive, yet the header values must arrive unmodified. Never re-generate a signature header at a proxy using a different value.

Never log raw production bodies for comparison if payloads carry personal info or sensitive content. For diagnostics, use synthetic staging payloads, body length, content type, an internal keyed hash, and trace IDs. Even body hashes can link back to requests; apply proper retention controls.

## 9. Wrong Signing Secret or secret configuration

If the raw body is unchanged and the timestamp is fresh yet the signature still fails, check:

- Does the secret belong to the right Slack app ID?
- Is staging using a development app's secret or vice versa?
- Did a trailing newline, quotes, or whitespace slip in when loading from environment variables or secret files?
- Did the secret store rotate while older pods still cache the prior secret?
- Are multiple Slack apps/installations hitting one shared filter that needs per-app secrets?
- Was a Bot Token, App-level Token, or Verification Token accidentally pasted instead of the Signing Secret?

With one Signing Secret per Slack app, configure the secret per app deployment. If a single service handles multiple Slack apps, distinguish apps by dedicated routes/endpoints and select the secret from trusted configuration; never pick a secret using an unverified `api_app_id` from the payload before HMAC runs.

Never loop over every secret in the secret store until one matches. That widens the attack surface and hides routing bugs. Map each endpoint to its configured app/secret; if dual secrets are supported during rotation, bound the active secret set and audit rotations.

## 10. Clock skew and stale timestamps

Slack supplies timestamps to block replay of old requests. Applications should reject requests whose absolute clock skew exceeds 5 minutes per Slack's guidance.

Common causes:

- VM/container host lacks NTP synchronization.
- OS clock was manually adjusted or drifted.
- Cluster nodes disagree on current time.
- Application applies local timezones or parses timestamps as milliseconds instead of seconds.
- Middleware mutated the timestamp header or the app read the wrong header.
- Tests use fixed timestamps while the verifier checks the real system clock.

The timestamp header is Unix epoch seconds, never milliseconds. Compare against `Clock.instant().getEpochSecond()`; never parse into local date/time or apply a default timezone.

### Clock synchronization

- Enable NTP/chrony or your platform's time synchronization service.
- Monitor clock offset on every node/container host.
- Inject `Clock` in Java for deterministic testing and time control.
- Alert when clock offset exceeds an operational threshold well below the 5-minute window.
- After correcting clock drift, verify all replicas are synchronized.

Never widen the timestamp window to hours just to silence errors. Wide windows extend the replay window for captured requests and weaken replay protection.

## 11. A valid timestamp alone does not stop all replays

Timestamp freshness blocks requests older than the allowed window, yet a valid request can still be replayed within the same 5-minute window. Its signature remains valid because both body and timestamp are unchanged.

Therefore, after HMAC verification, the application still needs idempotency:

- For Events API, use `event_id` as the deduplication key.
- For buttons/interactivity, derive a key from team/workspace, user, `action_id`, `action_ts`, channel, and message timestamp as available in the payload.
- For slash commands, use an identifier appropriate to the command type and persist processing outcomes to prevent duplicate side effects.
- For event retries, log `X-Slack-Retry-Num` and `X-Slack-Retry-Reason` if present, without substituting them for idempotency keys.

Never deduplicate solely by timestamp, since multiple legitimate requests can arrive within the same second. Never use the signature itself as a universal business ID across request types. Signature verification answers "was this request signed with the right secret?"; idempotency answers "was this business operation already processed?"

## 12. Distinguish HTTP signature verification from Socket Mode

`X-Slack-Signature` HMAC applies to HTTP requests Slack sends to a Request URL. In Socket Mode, the application receives envelopes over a WebSocket authenticated with an App-level Token and acknowledges using an `envelope_id` response.

| Flow | Verification/ACK mechanism |
|---|---|
| Events API over HTTP | Verify HMAC-SHA256 using Signing Secret, timestamp, and raw body; then return timely HTTP response |
| Interactivity/Slash Commands over HTTP | Verify the same HMAC over raw form body before parsing; return timely HTTP response |
| Events API/Interactivity over Socket Mode | No per-envelope HTTP HMAC verification; ACK on the WebSocket via `envelope_id` |

Never apply the HTTP HMAC verifier to Socket Mode envelopes, and never drop HMAC from an HTTP endpoint just because the app also runs Socket Mode for another flow. Match the mechanism to each endpoint's transport.

## 13. Responding to invalid signatures

When headers are missing, timestamps are malformed/stale, or HMAC mismatches, never invoke business handlers. On HTTP endpoints, return an authentication failure such as `401 Unauthorized` or `403 Forbidden` per application convention and emit a safe metric. Never return the expected signature, Signing Secret, or raw body contents.

Slack may treat non-2xx responses as failed deliveries and apply retries depending on event/transport type. Even so, never accept invalidly signed requests just to suppress retries. Fix ingress, secrets, or clock configuration; once resolved, verify with fresh valid requests.

For valid requests, acknowledge only after verification and durable event/command persistence per your architecture. Never execute business logic before HMAC succeeds.

## 14. Test the verifier with a fixed `Clock`

Unit tests should compute signatures from a test secret and raw body locally without sending real network traffic to Slack.

```java
class SlackSignatureVerifierTest {
    private static final String SECRET = "test-signing-secret";
    private static final String TIMESTAMP = "1797163200";
    private static final Clock CLOCK = Clock.fixed(
        Instant.ofEpochSecond(1797163200), ZoneOffset.UTC);

    @Test
    void acceptsMatchingSignatureForExactRawBody() {
        byte[] body = "{\"type\":\"event_callback\"}"
            .getBytes(StandardCharsets.UTF_8);
        String signature = TestSlackSignature.sign(SECRET, TIMESTAMP, body);

        assertTrue(SlackSignatureVerifier.isValid(
            SECRET, TIMESTAMP, signature, body, CLOCK));
    }

    @Test
    void rejectsBodyChangedByOneByte() {
        byte[] signedBody = "{\"type\":\"event_callback\"}"
            .getBytes(StandardCharsets.UTF_8);
        String signature = TestSlackSignature.sign(SECRET, TIMESTAMP, signedBody);
        byte[] changedBody = "{\"type\": \"event_callback\"}"
            .getBytes(StandardCharsets.UTF_8);

        assertFalse(SlackSignatureVerifier.isValid(
            SECRET, TIMESTAMP, signature, changedBody, CLOCK));
    }

    @Test
    void rejectsWrongSecret() {
        byte[] body = "payload=hello+world".getBytes(StandardCharsets.UTF_8);
        String signature = TestSlackSignature.sign(SECRET, TIMESTAMP, body);

        assertFalse(SlackSignatureVerifier.isValid(
            "another-secret", TIMESTAMP, signature, body, CLOCK));
    }
}
```

`TestSlackSignature.sign` is a test helper implementing the same HMAC algorithm and must live strictly in test sources. To avoid sharing a blind spot between verifier and helper, add an independently generated test vector or verify against Slack's official verification example.

### Mandatory boundary tests

- Signature header missing or using wrong `v0=` prefix.
- Digest shorter/longer than 64 hex characters or containing invalid characters.
- Timestamp missing, non-numeric, oversized, or overflowing parsing.
- Timestamps older than 300 seconds and further than 300 seconds in the future are rejected.
- Boundary timestamps exactly at the policy window behave as specified.
- Empty raw bodies and Unicode raw bodies.
- Bodies differing only in whitespace/newlines with identical JSON semantics do not share signatures.
- `form-urlencoded` bodies with `+`, `%2F`, `%26`, and UTF-8 characters verified over raw bytes.
- Accidental trailing newline in a secret caught by configuration tests.
- Valid HMAC with an already-processed `event_id` does not re-execute side effects.

## 15. Integration tests across Spring filters and reverse proxies

Verifier unit tests cannot catch filter ordering bugs or proxy rewrites. Test the full path:

1. Build deterministic byte arrays for JSON and `form-urlencoded` request bodies.
2. Compute signatures from exact raw bytes and timestamps.
3. Send via MockMvc or a test server to verify the filter receives the exact bytes.
4. Confirm controllers can still read the body after filter verification.
5. Add a negative test filter parsing the body ahead of the verifier to prove bad ordering is caught.
6. Test through staging ingress/reverse proxy with Slack-like fixture payloads.
7. Confirm the proxy preserves raw body bytes and both Slack headers.
8. Confirm oversized request bodies are rejected before buffering huge payloads in memory.
9. Confirm requests with invalid signatures cause zero database writes or side effects.
10. Confirm valid retried requests deduplicate by event/interaction ID.

Testing controllers directly while bypassing servlet filters skips the single most error-prone part: whether the request body is consumed or mutated before HMAC runs.

## 16. Logging and metrics for signature failures

Emit structured logs without recording secrets or raw payloads.

Loggable fields:

- Endpoint/route alias.
- `api_app_id` only after the request is verified; before verification, log the route configuration alias.
- Content type and body length.
- Header presence/format check outcome.
- Timestamp skew in seconds, without logging the raw signature.
- HMAC pass/fail outcome.
- Replica/pod ID, release version, and trace ID.
- Event type/event ID after verification and parsing.
- Request retry metadata if present.

Suggested metrics:

| Metric | Purpose |
|---|---|
| `slack_signature_verification_total{result}` | Count pass/fail requests |
| `slack_signature_failure_total{reason}` | Distinguish `missing_header`, `invalid_format`, `stale_timestamp`, `mismatch` |
| `slack_request_timestamp_skew_seconds` | Track clock skew |
| `slack_request_body_bytes` | Track request body sizes |
| `slack_event_duplicate_total{event_type}` | Count valid requests already processed |

Never put raw signatures, Signing Secrets, tokens, or bodies into metric labels. If mismatches spike right after a deployment, cross-check the release, filter order, proxy config, and secret version.

## 17. Runbook when Slack signature verification fails

1. Identify the endpoint/Slack app and when failures began.
2. Verify `X-Slack-Signature` and `X-Slack-Request-Timestamp` are forwarded intact; never paste signature values into public tickets.
3. Check timestamp skew across all replicas and NTP/chrony health.
4. Verify the Signing Secret belongs to the right Slack app/environment and contains no stray newlines/whitespace.
5. Verify the verification filter runs ahead of JSON/form parsing, logging, and parameter access.
6. Check whether proxies, gateways, WAFs, or middleware modify raw bodies.
7. Send a synthetic payload with an independently signed header to compare byte length/keyed hash at ingress vs. the application.
8. Verify HMAC-SHA256 implementation, base string `v0:{timestamp}:{raw_body}`, UTF-8 encoding, and hex prefix.
9. Verify constant-time signature comparison.
10. Once verification works, verify deduplication so retried requests do not execute side effects twice.
11. Monitor signature mismatches, timestamp skew, and event deliveries after rolling out the fix.

Never disable signature verification, accept requests missing headers, or arbitrarily widen the timestamp window. To restore service during emergencies, use a controlled dedicated test path rather than stripping protection from production Slack endpoints.

## 18. Pre-deployment checklist

- [ ] Signing Secret loaded from secret store and matched to the right Slack app/environment.
- [ ] Not computing HMAC with Bot Token, App-level Token, or Verification Token.
- [ ] Reading `X-Slack-Request-Timestamp` and `X-Slack-Signature` before parsing the body.
- [ ] HMAC base string follows `v0:{timestamp}:{raw_body}` exactly.
- [ ] HMAC-SHA256, lowercase hex, and `v0=` prefix handled properly.
- [ ] Signature comparison uses a constant-time function.
- [ ] Timestamp validated within a 5-minute window; clocks synchronized.
- [ ] Raw body bytes preserved intact, including `form-urlencoded` payloads.
- [ ] Request wrapper allows downstream handlers to re-read the body.
- [ ] Filter runs before any middleware that could consume/transform the body.
- [ ] Proxies forward Slack headers and never rewrite bodies.
- [ ] Request body size is bounded.
- [ ] Idempotency/deduplication runs after signature verification.
- [ ] Invalid signatures never invoke business handlers or return success ACKs.
- [ ] Logs/metrics contain no secrets, signatures, or raw payloads.
- [ ] Unit and integration tests cover JSON, forms, timestamps, secrets, proxies, and replays.

## 19. References

- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: Signing secrets](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Spring Framework: OncePerRequestFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html)
- [Spring Framework: ContentCachingRequestWrapper](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/ContentCachingRequestWrapper.html)
- [Java: Mac](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html)
- [Java: MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D))

## 20. Key takeaways

Slack signatures are computed over `v0:{timestamp}:{raw_request_body}` using HMAC-SHA256 with the app's Signing Secret. Verify over the exact original byte sequence before parsing JSON or form data; never re-serialize the body, never substitute a Bot Token for the secret, and never compare signatures with non-constant-time equality. Enforce the 5-minute timestamp window, synchronize clocks, and use constant-time comparison.

In Spring, place the verification filter ahead of body-reading middleware, bound request sizes, and use a replayable request wrapper so controllers can read the body post-verification. Ensure proxies preserve raw bodies and Slack headers. Timestamp freshness does not replace idempotency: after verification, deduplicate by `event_id` or an appropriate interaction identifier. When mismatches occur, inspect the body, secret, filter ordering, proxies, and clocks—never disable verification as a temporary workaround. These practices ensure HTTP Slack endpoints process only authentic requests and avoid false failures introduced by infrastructure transformations.
