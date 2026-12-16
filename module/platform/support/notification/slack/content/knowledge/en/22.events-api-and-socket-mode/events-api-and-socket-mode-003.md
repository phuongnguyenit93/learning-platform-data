# HTTP Request URL, `url_verification`, and Signature Verification

## Request URL Is the Application's Events API Entry Point

Slack's Events API delivers events to an HTTP endpoint configured by the application under **Event Subscriptions** in the Slack app. This endpoint is commonly called the Request URL. For a Java/Spring application, this is a public HTTPS route capable of receiving POST requests from Slack, verifying the sender, confirming configuration, and ingesting events for processing.

The Request URL must satisfy basic requirements:

- Has a stable public hostname and a valid TLS certificate.
- Can receive HTTP POST requests from Slack's infrastructure over the Internet.
- Does not require user login cookies or browser sessions.
- Does not redirect to another URL when Slack sends a challenge or event.
- Can respond quickly; the Events API requires endpoint acknowledgment within about **3 seconds**.
- Verifies the Slack signature before trusting the request content.

A Request URL is an event-receiving endpoint, not an Incoming Webhook URL. An Incoming Webhook is used to send messages into Slack; a Request URL is used to receive events from Slack. The two communication directions have different credentials, payloads, and purposes.

```mermaid
flowchart LR
    A[Slack Events API] -->|HTTPS POST| B[Spring Request URL]
    B --> C[Read raw body and headers]
    C --> D[Verify signature]
    D --> E{Valid request?}
    E -->|No| F[401/403]
    E -->|Yes| G{Payload type}
    G -->|url_verification| H[Return challenge]
    G -->|event_callback| I[Persist event durably]
    I --> J[HTTP 200 acknowledgment]
    I --> K[Worker processes event]
```

With the `SUPPORT_NOTIFICATION_SLACK` module, the Request URL is the boundary for receiving events from Slack into the backend. The backend must keep the ingestion part short, authenticate the request, and persist the event durably enough before acknowledging receipt.

## Configuring the Request URL in the Slack App

In the Slack app management portal:

1. Open **Event Subscriptions**.
2. Toggle **Enable Events** on.
3. Enter the Request URL, for example `https://api.example.com/integrations/slack/events`.
4. Slack sends a URL verification request containing `type: "url_verification"` and a `challenge` value.
5. The backend returns the exact `challenge` value in the response format Slack expects.
6. Once Slack verifies the endpoint, proceed to configure the events to subscribe to under bot events or user events based on requirements and corresponding scopes.
7. Save the app configuration and install/re-authorize the workspace if subscription changes require a re-authorization flow.

Do not subscribe to every event just for testing. Select the exact events needed, grant minimal scopes, and restrict which workspaces/channels the application is allowed to process. For bot events, the bot must be installed in the workspace and have access to the relevant conversations.

### Request URL Must Be Externally Reachable

Slack needs to call the endpoint from its infrastructure. A route only reachable via `localhost`, a container hostname, or an internal network will fail URL verification. During local development, an organization-approved HTTPS tunnel can be used to forward requests to the development environment; do not use temporary tunnels as a production Request URL.

Check additionally:

- DNS resolves the hostname accurately.
- The certificate and TLS certificate chain are valid.
- Reverse proxies do not block POST requests or alter the request body.
- WAF/API gateways do not require login, CAPTCHAs, or interactive redirects.
- Proxy timeouts are sufficient for the endpoint to respond within Slack's SLA.
- Request bodies have a reasonable size limit to avoid ingesting oversized payloads.

Do not rely solely on an IP allowlist to authenticate Slack because source addresses can change. Request signatures based on the Signing Secret are the primary verification mechanism to implement.

## Handling `url_verification` and Returning the Challenge

When Slack checks the Request URL, it sends JSON of the form:

```json
{
  "token": "legacy-verification-token",
  "challenge": "3eZbrw...",
  "type": "url_verification"
}
```

The verification request has `type` equal to `url_verification` and includes `challenge`. The endpoint must return the same challenge value in a JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "challenge": "3eZbrw..."
}
```

Do not generate a new challenge, add prefixes/suffixes, or return a challenge that has been escaped or re-encoded into a different value. Slack compares the returned value against the challenge it sent.

The `token` field appearing in some legacy payloads is not an authentication mechanism to use for new implementations. Verify `X-Slack-Signature` and `X-Slack-Request-Timestamp` with the Signing Secret before trusting any request, including `url_verification` requests.

`url_verification` only confirms that the endpoint can receive requests and return the challenge. It is not a business event, should not be placed onto a ticket-processing queue, and must not be counted as a user interaction.

### Distinguishing Challenge from Event Callback

| Request Type | `type` | Endpoint Handling |
|---|---|---|
| Request URL verification | `url_verification` | Verify signature, return JSON containing `challenge` |
| Actual event | `event_callback` | Verify signature, persist event durably, return HTTP 200 then process in background |
| Unsupported payload | Other or missing value | Reject or record per endpoint contract; do not treat as a valid event |

Do not return the entire body of `url_verification` as an event callback. Also do not return a challenge for every request just because the body has a field of the same name; check `type` properly after signature verification.

## Signing Secret and Request Signatures

Slack signs requests with the Slack app's dedicated **Signing Secret**. Requests sent to the Request URL carry two important headers:

- `X-Slack-Signature`: HMAC signature generated by Slack.
- `X-Slack-Request-Timestamp`: Unix timestamp in seconds when Slack created the request.

The backend uses the Signing Secret to compute the signature itself from the timestamp and raw request body, then compares it with the header. This verifies that the request was genuinely created by a party holding the Signing Secret and that the content was not altered in transit.

The Signing Secret differs from other credentials:

| Credential | What Is It Used For? |
|---|---|
| Signing Secret | Verifying requests coming from Slack |
| Bot token (`xoxb-...`) | Calling the Slack Web API under the bot's identity |
| User token (`xoxp-...`) | Calling the Web API under an authorized user's permissions |
| Incoming Webhook URL | Sending messages to a configured webhook destination |

Do not use a bot token to verify signatures. Do not use the Signing Secret as a Bearer token to call APIs. Each credential must be stored and scoped separately.

### How Slack Generates the Signature

Slack constructs the base string in the format:

```text
v0:{timestamp}:{raw_request_body}
```

Slack then computes HMAC-SHA256 using the Signing Secret. The signature sent in the header has the form:

```text
v0=<hex_digest>
```

The backend must use the exact timestamp header and the exact bytes of the received raw body. If you parse JSON and then re-serialize it, whitespace, field ordering, or escape sequences may change, causing the recomputed signature to no longer match.

### Verification Workflow

1. Read `X-Slack-Signature` and `X-Slack-Request-Timestamp`.
2. Reject if headers are missing, the timestamp is invalid, or the signature does not have the expected `v0=` format.
3. Verify the timestamp falls within an acceptable time window. Slack recommends limiting clock skew to about **5 minutes** to reduce replay risk.
4. Construct the prefix `v0:{timestamp}:` and concatenate it with the intact raw request body.
5. Compute HMAC-SHA256 using the Signing Secret.
6. Convert the digest to a hex string and prepend `v0=`.
7. Compare the computed signature with the header using constant-time comparison.
8. Only when valid, parse the JSON and process `type`/event.

Do not compare signatures with standard string equality operators when constant-time comparison is available. Do not log the Signing Secret or full signatures alongside sensitive payloads.

## Signature Verification Example in Java

The following example uses `Mac` with `HmacSHA256`, preserves the raw body as bytes, and uses `MessageDigest.isEqual` for comparison:

```java
@Component
public class SlackSignatureVerifier {
    private static final String VERSION = "v0";
    private static final Duration MAX_CLOCK_SKEW = Duration.ofMinutes(5);

    private final String signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(
            @Value("${slack.signing-secret}") String signingSecret,
            Clock clock) {
        this.signingSecret = signingSecret;
        this.clock = clock;
    }

    public void verify(byte[] rawBody, String timestamp, String signature) {
        if (rawBody == null || timestamp == null || signature == null) {
            throw new InvalidSlackSignatureException("Missing signature headers");
        }

        long epochSeconds;
        try {
            epochSeconds = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            throw new InvalidSlackSignatureException("Invalid request timestamp");
        }

        Instant requestTime;
        try {
            requestTime = Instant.ofEpochSecond(epochSeconds);
        } catch (DateTimeException ex) {
            throw new InvalidSlackSignatureException("Request timestamp is out of range");
        }
        Duration skew = Duration.between(requestTime, clock.instant()).abs();
        if (skew.compareTo(MAX_CLOCK_SKEW) > 0) {
            throw new InvalidSlackSignatureException("Stale request timestamp");
        }

        if (!signature.startsWith(VERSION + "=")) {
            throw new InvalidSlackSignatureException("Unsupported signature version");
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            SecretKeySpec key = new SecretKeySpec(
                signingSecret.getBytes(StandardCharsets.UTF_8),
                "HmacSHA256"
            );
            mac.init(key);
            mac.update((VERSION + ":" + timestamp + ":")
                .getBytes(StandardCharsets.UTF_8));
            byte[] digest = mac.doFinal(rawBody);

            String expected = VERSION + "=" + HexFormat.of().formatHex(digest);
            boolean matches = MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signature.getBytes(StandardCharsets.US_ASCII)
            );

            if (!matches) {
                throw new InvalidSlackSignatureException("Signature mismatch");
            }
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot calculate Slack signature", ex);
        }
    }
}
```

This is an illustrative example for modern Java with `HexFormat`. For older Java versions, use a compatible hex encoder. `InvalidSlackSignatureException` is an application-specific exception and should map to HTTP `401` or `403` without leaking secrets.

Implementation points to note:

- Inject `Clock` to test valid, stale, and future timestamps.
- Do not parse and re-serialize the body before computing HMAC.
- Use raw bytes to avoid altering encoding or whitespace.
- Do not read the Signing Secret from the request or query parameters.
- If the endpoint serves multiple Slack apps, select the secret from trusted route/installation configuration before verification; after verification, check that `api_app_id` in the body matches the expected app. Do not use an unverified `api_app_id` to look up arbitrary secrets.
- Synchronize system time using NTP so timestamp checks do not falsely reject valid requests.

## Spring Endpoint Receiving Challenge and Event Callbacks

The Events API sends JSON as `application/json`. Unlike Slack Interactivity, which typically sends form-urlencoded data with a `payload` field, do not share the same body parser between the two endpoint types.

Spring MVC controller example:

```java
@RestController
@RequestMapping("/integrations/slack")
public class SlackEventsController {
    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventOutbox outbox;

    public SlackEventsController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            SlackEventOutbox outbox) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.outbox = outbox;
    }

    @PostMapping(
        path = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp) throws IOException {

        verifier.verify(rawBody, timestamp, signature);
        JsonNode root = objectMapper.readTree(rawBody);
        String type = root.path("type").asText();

        if ("url_verification".equals(type)) {
            String challenge = root.path("challenge").asText(null);
            if (challenge == null || challenge.isBlank()) {
                return ResponseEntity.badRequest().build();
            }
            return ResponseEntity.ok(Map.of("challenge", challenge));
        }

        if (!"event_callback".equals(type)) {
            return ResponseEntity.badRequest().build();
        }

        String eventId = root.path("event_id").asText(null);
        String teamId = root.path("team_id").asText(null);
        if (eventId == null || eventId.isBlank() || teamId == null || teamId.isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        outbox.storeIfAbsent(eventId, teamId, rawBody);
        return ResponseEntity.ok().build();
    }
}
```

`storeIfAbsent` must persist the event to a durable store with a unique constraint on `event_id` or an equivalent key. If Slack redelivers the same event, the method recognizes the event is already saved and still returns HTTP 200 without creating a new business task. If the database/outbox fails to store a new event, return an appropriate server error so Slack has a chance to retry; do not return 200 and drop the event in memory.

The example above uses `@RequestBody byte[]` to keep the body intact. Ensure filters, middleware, or reverse proxies do not read and alter the body before the verifier. In a multi-app application, the route or configuration must identify the right Signing Secret before processing.

### Responding to `url_verification`

For `url_verification` requests, the controller returns JSON containing `challenge` and does not store the event in the outbox. This response must be generated after signature verification, without calling the Slack Web API or running business logic.

### Ingesting `event_callback`

An event callback may contain fields such as `team_id`, `api_app_id`, `event_id`, `event_time`, and an `event` object. Store `event_id` to prevent duplicate processing. A worker reads events from the outbox after the endpoint has acknowledged receipt.

Do not use `event_time` or `event.ts` as the sole deduplication key. One message can trigger multiple different event types; `event_id` identifies a specific event delivery from Slack.

## 3-Second Acknowledgment and Asynchronous Event Processing

Slack requires endpoints to respond to events within about **3 seconds**. If the backend does too much work during the request, such as calling a ticketing system, downloading files, sending other Slack messages, or running long workflows, the endpoint may exceed the deadline.

Appropriate ingestion pattern:

1. Verify the signature and timestamp.
2. Parse the envelope and validate `event_id`, `team_id`, and supported event types.
3. Write the event to a durable outbox or queue.
4. Return HTTP 200 immediately after persistence succeeds.
5. Workers process business logic after acknowledgment.

Do not return 200 before the event is persisted if the application needs to guarantee zero event loss. If using a broker instead of a database outbox, know exactly when the broker confirms a durable publish; only then can you safely acknowledge.

### Retry Headers and Duplicate Events

When Slack resends an event, the request may include headers:

- `X-Slack-Retry-Num`: retry attempt number.
- `X-Slack-Retry-Reason`: retry reason provided by Slack.

These headers are useful for logging and diagnostics, but do not replace idempotency. The backend must still use `event_id` and a unique constraint to avoid processing an event multiple times. A valid retry event still needs to be acknowledged if it was previously persisted.

If the event already exists in the outbox, return HTTP 200 so Slack stops retrying that delivery. If the event could not be persisted due to a database error, return 5xx so Slack has a chance to redeliver according to the Events API retry policy. Slack has a limit on retry attempts; do not rely entirely on Slack retries as long-term event storage.

### Avoiding Heavy Processing in the Controller

Do not call `chat.postMessage`, `conversations.history`, CRM systems, or ticketing services synchronously inside the event-receiving controller. These calls can be slow, rate-limited, or time out. Hand off the event to a worker and apply retries, timeouts, and idempotency in the background processing layer.

## Protecting the Request URL and Signing Secret

The Request URL is typically exposed on the public Internet, so the endpoint must be protected with signatures and input limits.

Required measures:

- Accept only HTTPS and POST on the Events API route.
- Verify the signature on every request, including `url_verification`.
- Check timestamps to reduce replay risk; synchronize server clocks.
- Limit body size, timeouts, and concurrent requests.
- Parse JSON after signature verification and validate the schema/allowed event types.
- Verify `api_app_id` and `team_id` after verification if the endpoint serves multiple apps/workspaces.
- Store the Signing Secret in a secret manager or protected secret configuration; never commit it to Git.
- Do not log raw bodies, the Signing Secret, bot tokens, or unnecessary personal data.
- Have a process for rotating the Signing Secret and updating the secret in sync with the app configuration.
- Exclude only the Events API route from browser CSRF if needed; rely on Slack signature verification rather than disabling CSRF application-wide.

The timestamp window reduces replay risk but does not replace idempotency. A valid request can be resent within the valid window or due to retries; `event_id` must still be checked.

### Selecting a Secret When One Endpoint Serves Multiple Slack Apps

If a service receives events from multiple Slack apps, do not blindly try every secret on every request. Separate routes per app or use an internal registry mapping routes to secret references. Verify the signature using the selected secret, then parse the body and confirm `api_app_id` matches the expected app. Do not read an unverified app ID from the JSON to choose a secret and immediately trust that body.

When rotating secrets, establish a clear transition procedure so the endpoint and Slack app use the matching secret during verification. Do not leave old secrets in logs or unprotected configuration files.

## Distinguishing Events API from Interactivity

Both Events API and Slack Interactivity can call the application's HTTPS endpoint and both use the Signing Secret to verify requests, but their body formats differ.

| Aspect | Events API | Interactivity |
|---|---|---|
| Common content type | `application/json` | `application/x-www-form-urlencoded` |
| Payload | JSON envelope with `type`, `event_id`, `event`, or `challenge` | Form with a `payload` field containing interaction JSON |
| Request URL | Configured under Event Subscriptions | Configured under Interactivity & Shortcuts |
| Acknowledgment | HTTP 2xx within about 3 seconds | HTTP 2xx/ack within about 3 seconds |
| Challenge handling | `url_verification` and return `challenge` | Does not use the Events API challenge flow as an event callback |
| Deduplication | Based on `event_id` | Based on interaction/action identity and business idempotency |

You can share the `SlackSignatureVerifier` class if the verifier receives the raw body and headers properly. However, use separate controllers/parsers for Events API and Interactivity to avoid misparsing form payloads as JSON envelopes or missing required fields.

## Testing the Request URL and Signatures

Tests should cover challenges, signatures, timestamps, event callbacks, and retries.

| Scenario | Expected Result |
|---|---|
| Slack sends `url_verification` with a valid signature | HTTP 200 and JSON returns the exact `challenge` |
| Missing or empty challenge | Reject invalid payload; do not create a business event |
| Signature matches raw body | Verifier accepts request |
| Altering a single body byte after signing | Signature mismatches and request is rejected |
| Missing signature header or wrong version | Request is rejected |
| Timestamp older than 5 minutes | Request is rejected per replay protection |
| Valid timestamp and unaltered body | Verifier accepts |
| Valid `event_callback` | Event is persisted durably before HTTP 200 |
| Event ID already exists | Do not create duplicate command; still return HTTP 200 |
| Database/outbox error while saving a new event | Do not acknowledge success; return an appropriate server error |
| Slack retries with `X-Slack-Retry-Num` | Log retry metadata; idempotency remains based on event ID |
| Worker processes events slowly | Request URL still acknowledges quickly after durable save |
| `api_app_id` does not match configured app | Reject after signature verification |
| Request body exceeds limit | Blocked at server/proxy layer before consuming excessive resources |
| Request URL redirects or has TLS errors | Configuration check detects non-compliant endpoint |

In verifier unit tests, use a mock Signing Secret and compute valid signatures per the algorithm to test both valid and invalid cases. Use `Clock.fixed` to test stale/fresh timestamps without depending on the system clock. Integration tests against a staging Slack app verify real challenges, event callbacks, and retry headers.

Do not place production Signing Secrets into test fixtures or logs. Do not use forged requests whose bodies contain real customer data.

## Checklist Before Putting a Request URL into Production

- [ ] Request URL is public HTTPS, has a valid certificate, and does not redirect.
- [ ] Dedicated POST JSON route exists for the Events API.
- [ ] Slack has verified the URL via `url_verification`.
- [ ] Endpoint returns the exact `challenge` in JSON and does not enqueue the challenge.
- [ ] Every request verifies `X-Slack-Signature` and `X-Slack-Request-Timestamp`.
- [ ] HMAC-SHA256 is computed over the intact raw body with the Signing Secret.
- [ ] Timestamps are checked within roughly a 5-minute window and clocks are synchronized.
- [ ] Signatures are compared in constant time.
- [ ] Legacy verification token or bot token is not used instead of the Signing Secret.
- [ ] Event callbacks are persisted durably before HTTP 200.
- [ ] A unique key exists on `event_id` to prevent duplicate retry processing.
- [ ] Endpoint acknowledges within roughly 3 seconds; business processing runs in the background.
- [ ] `X-Slack-Retry-Num`/`X-Slack-Retry-Reason` are logged safely.
- [ ] Signing Secret resides in a secret manager and has a rotation process.
- [ ] Raw bodies, secrets, tokens, or sensitive data are not logged.
- [ ] Events API parser and Interactivity parser are separated by content type.
- [ ] Verifier unit tests and staging Slack app integration tests exist.

## Conclusion

A Request URL is the HTTPS endpoint receiving POST events from Slack. When configuring Event Subscriptions, Slack sends `url_verification`; the backend must verify the signature and then return the exact `challenge` in JSON. For every request, compute HMAC-SHA256 over `v0:{timestamp}:{raw_body}` with the Signing Secret, validate the timestamp within roughly 5 minutes, and compare signatures in constant time before parsing the payload. For `event_callback`, persist the event durably and deduplicate with `event_id`, then return HTTP 200 within the ~3-second SLA so workers process in the background. Distinguish the Request URL from Incoming Webhooks and Interactivity, keep the Signing Secret safe, and test challenges, signatures, retries, and resilience before deployment.
