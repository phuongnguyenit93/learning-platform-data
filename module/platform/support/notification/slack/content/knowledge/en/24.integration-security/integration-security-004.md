# Checking Timestamps and Preventing Replay Attacks on HTTP Endpoints

Slack sends Events API, slash command, and interactive payloads to an application's HTTP endpoints. Endpoints must verify that a request was genuinely signed by Slack before reading or processing data. Verification consists of two closely linked steps: verifying the HMAC signature over the exact original request body and checking the timestamp to reject requests that are too old or too far in the future.

Timestamp freshness limits how long a captured request can be replayed. However, a valid request can still be resent within the allowed time window. Therefore, Java/Spring systems also require idempotency and durable inbox storage so a business action is never executed multiple times.

## 1. Risks When Endpoints Trust Every Incoming Request

A public endpoint can receive requests from any client with network access. If it merely parses JSON and trusts fields like workspace, user, channel, or command, an attacker can spoof a Slack event and trigger business logic.

Key risks:

- **Forged requests:** sending self-crafted JSON to impersonate an event from Slack.
- **In-transit tampering:** altering the body or timestamp if the application does not verify signatures.
- **Request replay:** resending a captured valid request to trigger an action again.
- **Stale requests:** replaying an old valid signature long after permissions or business state have changed.
- **Resource abuse:** sending oversized bodies, request floods, or expensive-to-parse payloads to exhaust CPU and database resources.

Slack signs requests using the app's dedicated signing secret. The application must verify the signature before parsing the payload into business objects, writing to an inbox, or calling the Web API.

## 2. Two Headers Used for Request Verification

Slack sends two essential HTTP headers:

| Header | Meaning |
|---|---|
| **X-Slack-Request-Timestamp** | Unix timestamp in seconds indicating when Slack generated the request |
| **X-Slack-Signature** | Version-prefixed HMAC-SHA256 signature, currently formatted as **v0=...** |

The signing secret is displayed in the Slack app configuration. It is the secret used to verify signatures, not a **xoxb-** bot token, **xapp-** app-level token, or webhook URL.

Illustrative header example:

~~~http
X-Slack-Request-Timestamp: 1797161400
X-Slack-Signature: v0=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
Content-Type: application/json
~~~

The signature value in this example is an illustrative string, not a valid signature. Never write the signing secret or full signature values into production logs.

## 3. Slack Generates Signatures from the Timestamp and Raw Body

Slack uses the HMAC-SHA256 algorithm. The base string is concatenated in exact order:

~~~text
v0:{timestamp}:{raw_request_body}
~~~

Where:

- **v0:** is the signature version prefix.
- **{timestamp}** is the literal content of the **X-Slack-Request-Timestamp** header.
- **{raw_request_body}** is the exact request body as sent by Slack.

The application computes HMAC-SHA256 over the base string using the signing secret, hex-encodes the digest, and prepends **v0=**. It then compares the result with the **X-Slack-Signature** header.

Do not normalize JSON yourself before computing the signature. Two JSON payloads with the same semantic meaning but differing in whitespace, field order, escaping, or Unicode representation will produce different byte sequences and the signature will no longer match.

Example of two bodies representing the same data that do not share the same signature:

~~~json
{"type":"event_callback","event_id":"Ev123"}
~~~

~~~json
{
  "type": "event_callback",
  "event_id": "Ev123"
}
~~~

You must use the exact raw body received from the HTTP request; never deserialize and re-serialize it for verification.

## 4. Why Must Timestamps Be Checked Within a Five-Minute Window?

Slack recommends that applications accept only requests whose timestamp lies within five minutes of the server's current time. If the timestamp is too old or too far in the future, reject the request before processing.

Rule:

**now - 300 <= requestTimestamp <= now + 300**

All values are Unix time in seconds. Use the server's UTC clock; never compare using local time or user timezones.

Example:

| Server Time | Slack Timestamp | Result |
|---|---:|---|
| 12:00:00 UTC | 11:58:00 UTC | Accepted for freshness |
| 12:00:00 UTC | 11:54:00 UTC | Rejected as too old |
| 12:00:00 UTC | 12:04:00 UTC | Accepted for freshness |
| 12:00:00 UTC | 12:06:00 UTC | Rejected as too far in the future |

This only illustrates the time check. The request must also have a valid signature and pass remaining checks.

Do not widen the window to hours to work around clock drift. If a server's time is skewed, fix clock synchronization using NTP or infrastructure time synchronization services. An overly wide window increases the duration during which a stolen request can be replayed.

## 5. Checking Signatures and Timestamps in the Right Order

A verifier should perform these steps:

1. Verify both headers exist and each has a single valid value.
2. Verify the timestamp is a non-empty numeric Unix time string in seconds within format limits.
3. Compare the timestamp against current UTC time, rejecting requests outside the 300-second window.
4. Check that the signature matches the **v0=** version prefix and hexadecimal digest format.
5. Compute HMAC-SHA256 from the signing secret, timestamp, and raw body.
6. Compare signatures using a constant-time comparison.
7. Only after all steps above succeed, parse the payload and process it.

Do not return details telling the caller which header failed or what the expected digest is. You may log internal reason codes such as **MISSING_HEADER**, **INVALID_TIMESTAMP**, **STALE_TIMESTAMP**, or **SIGNATURE_MISMATCH**, without logging the secret, raw body, or full signature.

## 6. Java Verifier Example

The example below uses **Mac** to compute HMAC-SHA256 and **MessageDigest.isEqual** to compare byte arrays. Create a new **Mac** instance per verification because **Mac** objects are stateful and not safe to share across threads.

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class SlackRequestVerifier {
    private static final long MAX_CLOCK_SKEW_SECONDS = 300;
    private static final Pattern TIMESTAMP_PATTERN =
        Pattern.compile("[0-9]{1,12}");
    private static final Pattern SIGNATURE_PATTERN =
        Pattern.compile("v0=[0-9a-f]{64}");

    private final byte[] signingSecret;
    private final Clock clock;

    public SlackRequestVerifier(String signingSecret, Clock clock) {
        if (signingSecret == null || signingSecret.isBlank()) {
            throw new IllegalArgumentException("Signing secret is required");
        }
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            String timestampHeader,
            String signatureHeader,
            byte[] rawBody) {

        if (timestampHeader == null
                || signatureHeader == null
                || rawBody == null) {
            return false;
        }

        if (!TIMESTAMP_PATTERN.matcher(timestampHeader).matches()
                || !SIGNATURE_PATTERN.matcher(signatureHeader).matches()) {
            return false;
        }

        final long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException invalidTimestamp) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (requestTimestamp <= 0
                || requestTimestamp < now - MAX_CLOCK_SKEW_SECONDS
                || requestTimestamp > now + MAX_CLOCK_SKEW_SECONDS) {
            return false;
        }

        byte[] expected = calculateSignature(timestampHeader, rawBody);
        byte[] provided = signatureHeader.getBytes(StandardCharsets.US_ASCII);
        return MessageDigest.isEqual(expected, provided);
    }

    private byte[] calculateSignature(String timestamp, byte[] rawBody) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            mac.update("v0:".getBytes(StandardCharsets.US_ASCII));
            mac.update(timestamp.getBytes(StandardCharsets.US_ASCII));
            mac.update((byte) ':');
            mac.update(rawBody);

            String digest = HexFormat.of().formatHex(mac.doFinal());
            return ("v0=" + digest).getBytes(StandardCharsets.US_ASCII);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException("Cannot calculate Slack signature", error);
        }
    }
}
~~~

Passing **Clock** to the constructor enables testing with fixed times and avoids depending on the JVM default timezone. In production, inject **Clock.systemUTC()**. The example restricts timestamps to at most 12 digits to reject malformed headers before parsing; adjust the limit based on the Unix time format your system supports.

This method accepts the raw body as **byte[]** and feeds those bytes directly into HMAC after the prefix. Never decode and re-encode the body before computing the digest. If the signing secret changes, update it via the secret manager and deploy according to a governed credential rotation workflow.

## 7. Using the Raw Body in Spring MVC

For Events API endpoints receiving JSON, accept the body as **byte[]**, verify first, and then parse with Jackson:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import com.fasterxml.jackson.databind.ObjectMapper;

@RestController
public class SlackEventsController {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final SlackRequestVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackInboxRepository inboxRepository;

    public SlackEventsController(
            SlackRequestVerifier verifier,
            ObjectMapper objectMapper,
            SlackInboxRepository inboxRepository) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inboxRepository = inboxRepository;
    }

    @PostMapping(
        path = "/slack/events",
        consumes = "application/json"
    )
    public ResponseEntity<?> receive(
            @RequestHeader(
                name = "X-Slack-Request-Timestamp",
                required = false
            ) String timestamp,
            @RequestHeader(
                name = "X-Slack-Signature",
                required = false
            ) String signature,
            @RequestBody byte[] rawBody) throws Exception {

        if (rawBody.length > MAX_BODY_BYTES) {
            return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE).build();
        }

        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        SlackEventEnvelope event =
            objectMapper.readValue(rawBody, SlackEventEnvelope.class);

        if (event.isUrlVerification()) {
            return ResponseEntity.ok(
                java.util.Map.of("challenge", event.challenge())
            );
        }

        inboxRepository.persistIfAbsent(event);
        return ResponseEntity.ok().build();
    }
}
~~~

**SlackEventEnvelope** and **SlackInboxRepository** are application-defined types/repositories. Also enforce body limits at the reverse proxy and servlet container, because checking **rawBody.length** inside the controller occurs after the framework has already read the body. If inbox persistence fails, let the request return a server error so Slack can retry; only return 2xx after the event is durably saved.

URL verification challenges must also undergo signature verification before echoing the challenge. Do not create a separate challenge endpoint that bypasses signature checks.

## 8. Do Not Read or Transform the Body Before Verification

A common Spring mistake is a filter or middleware reading the request body before the controller runs. A servlet input stream can usually be read only once; if a filter consumes the body, the verifier may see an empty body or the controller may have no data left to parse.

Principles:

- Read the body once into a size-bounded byte array.
- Use the same byte array for signature verification and subsequent parsing.
- Do not parse JSON and re-serialize it to construct the HMAC string.
- Do not normalize whitespace, line endings, or character encodings before verification.
- If verifying in a filter, use a request wrapper capable of replaying the body to the controller.
- Do not allow middleware to automatically decompress or transform the body before the verifier receives the original data.

**ContentCachingRequestWrapper** only caches data as downstream reads the stream; it does not automatically make every request body arbitrarily replayable. If you must read the body in a filter and forward it, implement a wrapper that retains the byte array and re-exposes **ServletInputStream**/**getInputStream()** for downstream processing.

## 9. Handling Form-Encoded Interactive Payloads and Slash Commands

Not all requests from Slack have **Content-Type: application/json**. Interactive components and slash commands typically send URL-encoded forms where the **payload** field contains encoded JSON. The signature must be computed over the raw form body received, before decoding the form or parsing the JSON inside **payload**.

Illustrative raw body example:

~~~text
payload=%7B%22type%22%3A%22block_actions%22%2C%22user%22%3A...
~~~

Processing flow:

1. Accept the raw form body as bytes.
2. Verify timestamp and signature against that exact raw body.
3. Only if the signature is valid, URL-decode the form fields.
4. Extract the **payload** field and parse the JSON against the corresponding schema.
5. Verify user, team, channel, and business permissions.
6. ACK within the request type's deadline and handle heavy work asynchronously.

Do not verify the signature against the JSON string inside **payload**, because Slack signs the entire HTTP body sent, including **payload=** and percent-encoding.

Use separate endpoints or parsers per content type to avoid mixing up Events API JSON and form payloads. Even when sharing a verifier, the raw body must be preserved intact from receipt.

## 10. Freshness Alone Is Not Enough to Prevent All Replays

Checking timestamps within a five-minute window prevents an old request from being replayed after the window expires. However, if someone captures a valid request and resends it immediately within that window, the HMAC remains valid. Therefore, freshness does not replace idempotency.

Distinguish the protection layers:

| Protection Layer | What Does It Block? | How It Is Implemented |
|---|---|---|
| Signature verification | Forged requests or tampered bodies | HMAC-SHA256 with signing secret |
| Timestamp freshness | Validly signed requests that are too old or too far in the future | Maximum time window of ±300 seconds |
| Idempotency | A valid event being delivered or processed multiple times | Durable unique key per event/action |
| Business authorization | Valid users who lack permission to perform an action | Permission checks by user, workspace, channel, and resource |

Do not reject every request merely because its body resembles an earlier request. Two legitimate actions can share identical content; for example, a user intentionally running the same slash command twice. Idempotency keys must reflect the identity of the business action, not merely compare content.

## 11. Using event_id and Durable Idempotency Keys

For Events API event callbacks, Slack provides **event_id**. Use the event ID as a deduplication key within the appropriate app/installation scope and enforce a unique constraint in the database.

Example inbox table:

| Field | Purpose |
|---|---|
| **id** | Internal primary key |
| **api_app_id** | App receiving the event |
| **team_id** | Associated workspace if present |
| **event_id** | Event ID used for deduplication |
| **request_timestamp** | Verified header timestamp |
| **received_at** | Server receipt timestamp |
| **payload_type** | Request type |
| **status** | RECEIVED, PROCESSING, PROCESSED, or FAILED |

The unique constraint can be **(api_app_id, event_id)** or an installation scope matching the data model. When receiving a retry with the same event ID:

1. Verify signature and timestamp as usual.
2. Attempt to insert the inbox record.
3. If the unique constraint indicates the event already exists, do not enqueue business work again.
4. Return 2xx because the event is already persisted and the system has accepted responsibility for processing it.

Do not use **X-Slack-Request-Timestamp** as a unique key. Multiple valid requests can arrive within the same second. Do not use **X-Slack-Signature** as a general business idempotency key; a signature authenticates a request, not the meaning of an action.

## 12. Idempotency for Interactive Payloads and Slash Commands

Interactive payloads do not always have an **event_id** like Events API events. Determine the key based on the action type and stable identifiers provided by the payload.

Examples of components that can contribute to the key:

- **api_app_id** or workspace/team.
- User ID performing the action.
- **action_id**, **block_id**, **view.id**, or appropriate callback/action identifier.
- Action timestamp if provided by the payload.
- Business resource ID such as ticket, approval, or deployment.
- Internal operation ID issued by the application when initiating the prompt.

Do not concatenate arbitrary fields into a string and assume it is always unique. Choose keys based on semantics: a retried button click must be processed once, yet a user should be able to click a new action after state has changed.

For high-impact actions such as approvals, refunds, or permission changes, use transactions and unique constraints at the business layer. For example, allow only one approval decision per approval request and state version. Slack request deduplication is an ingress guard; the business database must still protect the final invariant.

## 13. Slack Retries Are Not Always Attacks

Slack may retry Events API deliveries when an endpoint times out, drops the connection, or returns an HTTP error. Retried requests must still pass signature verification and timestamp freshness. Afterward, the application uses **event_id** to recognize the same event stored earlier.

Common retry headers:

| Header | Meaning |
|---|---|
| **x-slack-retry-num** | Retry attempt number |
| **x-slack-retry-reason** | Reason Slack resent the request |

These are diagnostic metadata. Never use retry headers instead of HMAC signatures or as sole proof to allow/skip a request. Signatures verify body and timestamp; idempotency determines whether an event has already been received.

If the event was durably persisted on the first attempt, subsequent retries can receive 2xx immediately after verification and duplicate detection. If the first attempt failed to commit the inbox, the retry must be able to insert and process the event normally.

## 14. Do Not Let Database Errors Cause Lost Events

Returning 2xx before durably saving an event can lose events if the process stops after acknowledgement. Conversely, if the database is failing, returning 2xx just to stop Slack from retrying strips the system of natural recovery.

Appropriate HTTP flow:

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Enforce body limit and read raw bytes"]
    B --> C["Check timestamp"]
    C --> D{"Within 5-minute window?"}
    D -->|No| X["Reject 401"]
    D -->|Yes| E["Compute and compare HMAC"]
    E --> F{"Valid signature?"}
    F -->|No| X
    F -->|Yes| G["Parse payload"]
    G --> H["Insert into durable inbox by idempotency key"]
    H --> I{"Committed or event already exists?"}
    I -->|Yes| J["Return 2xx within deadline"]
    I -->|No, store error| K["Return server error so Slack retries"]
    J --> L["Worker processes asynchronously"]
~~~

When the database fails, a server error response allows the delivery to be retried under Slack's retry policy. Bound internal retries, monitor backlog, and alert if endpoints cannot write to the inbox for an extended period.

## 15. Clock Synchronization and Server Configuration

Timestamp freshness depends on the receiving machine's clock. If a pod runs fast or slow by several minutes, valid requests can be rejected.

Measures:

- Synchronize time on nodes/container hosts using NTP or the platform's time service.
- Use UTC and Unix epoch seconds for comparisons.
- Monitor clock offset across nodes.
- Use an injected **Clock** to unit test boundary cases.
- Do not add several extra minutes to the freshness window to mask clock errors.
- Set alerts if **STALE_TIMESTAMP** rates spike suddenly on a single instance.

Test both boundaries: timestamps equal to **now - 300** and **now + 300** are accepted under an inclusive policy; values one second lower or higher are rejected. If a stricter rule is implemented, document it clearly and keep it consistent across instances.

## 16. Reverse Proxies, Gateways, and Middleware

In production, requests may traverse load balancers, WAFs, ingress controllers, or API gateways before reaching Spring. These layers must preserve the request body and both Slack verification headers intact.

Verify that:

- Proxies do not parse and re-serialize JSON.
- Body line endings, whitespace, or character encodings are not altered.
- **X-Slack-Request-Timestamp** and **X-Slack-Signature** are not stripped or overwritten.
- Ambiguous multiple signature/timestamp header values are rejected.
- Body size limits are configured consistently across proxies and the application.
- TLS is enabled on public endpoints.
- **X-Forwarded-*** headers are trusted only from configured trusted proxies.

An IP allowlist can serve as an attack-surface-reduction layer if infrastructure supports it, but it never replaces HMAC signatures. Source IPs can change, and requests originating from allowed networks still require signature verification.

## 17. Integrating with Spring Security

Slack endpoints do not typically use browser user session cookies. If Spring Security's CSRF protection blocks POST requests, you may exempt the specific webhook paths after verifying signatures with the Slack signing secret.

Do not disable CSRF globally just to make Slack endpoints work. Keep CSRF enabled for regular browser forms/sessions and configure a narrow matcher for Slack endpoints. HMAC verification must execute before controllers handle payloads; CSRF exemption does not replace request signature verification.

If verifying in a filter, ensure the filter does not consume the body before the controller. You can place the verifier in a controller accepting raw bytes or build a replayable request wrapper. Choose a single verification point to avoid duplicated logic and discrepancies across endpoints.

## 18. Protecting the Signing Secret and Diagnostic Information

If exposed, a signing secret can produce valid signatures for forged requests. Manage the secret like a production credential:

- Store in a secret manager or platform secret management mechanism.
- Never commit to Git, sample config files, container images, or CI logs.
- Grant read permissions only to service accounts that verify requests.
- Do not include the secret in exception messages, traces, metric labels, or debug endpoints.
- Rotate via app administration procedures and update instances in coordination.
- Do not allow callers to pick a workspace signing secret using arbitrary values from the request.

For applications serving multiple Slack apps, select the verifier via server-configured route/host mappings, or check a small allowlisted set of secrets and confirm the app ID after the signature validates. Never read **api_app_id** from an unverified body to access an arbitrary secret. After successful verification, verify that the app ID in the payload matches the app configured for the endpoint.

Logs should record the reason code, instance ID, endpoint, content length, app/installation identified post-verification, and sanitized event ID. Do not log raw bodies, signing secrets, or full signatures. For unverified requests, log only minimal metadata because both the body and headers are controlled by the sender.

## 19. Testing the Verifier with a Fixed Clock

The verifier needs unit tests independent of live Slack. Use a test signing secret and generate signatures using the same algorithm to verify:

1. A valid signature and current timestamp are accepted.
2. Modifying one byte in the body causes signature verification to fail.
3. Modifying the timestamp while keeping the old signature causes signature failure or freshness rejection.
4. Timestamps older than 300 seconds are rejected.
5. Timestamps more than 300 seconds in the future are rejected.
6. Timestamps right on the ±300-second boundaries conform to the defined policy.
7. Missing, empty, wrong-version, or wrong-length headers are rejected.
8. Empty bodies are verified against the empty-body signature; the parser decides payload validity.
9. Two requests in the same second with different bodies do not share the timestamp as an idempotency key.
10. Retried requests with the same event ID do not create duplicate business work.
11. Database insert failures do not return a false 2xx.
12. The endpoint does not parse JSON before the verifier runs.
13. Requests exceeding the body size limit are rejected.
14. Signature mismatches do not leak the signing secret or expected digest in logs.

Example signature generation in tests:

~~~java
static String signForTest(
        String secret,
        String timestamp,
        byte[] rawBody) throws Exception {

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(
        secret.getBytes(StandardCharsets.UTF_8),
        "HmacSHA256"
    ));
    mac.update("v0:".getBytes(StandardCharsets.US_ASCII));
    mac.update(timestamp.getBytes(StandardCharsets.US_ASCII));
    mac.update((byte) ':');
    mac.update(rawBody);
    return "v0=" + HexFormat.of().formatHex(mac.doFinal());
}
~~~

Tests must use the exact raw bytes fed into the verifier. Do not compute a signature from a JSON object and then serialize it with a different configuration than the body sent to the controller.

## 20. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking signature only, skipping timestamp | Signed requests can be replayed for a long time | Enforce a ±300-second freshness window |
| Checking timestamp only, skipping HMAC | Attackers can craft arbitrary bodies and timestamps | Verify HMAC with the signing secret |
| Parsing then re-serializing JSON before HMAC | Signature mismatch or verifier checks wrong data | Compute HMAC over the raw body |
| Comparing strings with equals | No constant-time guarantee | Use **MessageDigest.isEqual** on byte arrays |
| Using bot token instead of signing secret | Cannot verify Slack signatures | Use the signing secret of the right app |
| Using local time or skewed clocks | Valid requests rejected or stale requests accepted | Use UTC, NTP, and **Clock** |
| Acking before saving to inbox | Events can be lost if the process stops | Commit durable inbox before returning 2xx |
| Using timestamp as idempotency key | Multiple events in the same second collide | Use event ID or business action key |
| Trusting retry headers instead of signatures | Forged requests can claim to be retries | Verify HMAC first; use retry headers only for diagnostics |
| Logging raw bodies or secrets | Data and credential leakage | Log reason codes and minimal metadata |

## 21. HTTP Endpoint Protection Checklist

- [ ] Read **X-Slack-Request-Timestamp** and **X-Slack-Signature** accurately.
- [ ] Use the signing secret of the right Slack app.
- [ ] Compute HMAC-SHA256 over **v0:{timestamp}:{raw_body}**.
- [ ] Keep the raw body intact from the HTTP request.
- [ ] Compare signatures using constant-time comparison.
- [ ] Reject timestamps outside the ±300-second window.
- [ ] Synchronize server clocks with NTP/time service.
- [ ] Parse payloads only after signature and timestamp are valid.
- [ ] Verify both Events API JSON and raw form bodies of interactive/command endpoints.
- [ ] Use event IDs or business idempotency keys to prevent duplicate processing.
- [ ] Persist to a durable inbox before returning 2xx.
- [ ] Enforce body size limits at proxies and the application.
- [ ] Preserve bodies/headers across gateways and middleware.
- [ ] Do not disable CSRF globally; configure narrow exemptions only if needed.
- [ ] Never log signing secrets, full signatures, or raw payloads.
- [ ] Tested invalid signatures, stale/future timestamps, retries, and database failures.

A secure HTTP endpoint must verify both request identity and creation time. HMAC proves the body matches the signing secret, the timestamp bounds request age, and idempotency prevents a single valid event from causing multiple business side effects. Enforce these three layers before passing Events API or interactive payloads into Java/Spring processing.

## References

- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: The Events API](https://docs.slack.dev/apis/events-api/)
- [Slack: Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Java Mac API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html)
- [Java MessageDigest API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
