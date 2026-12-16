# TLS, Proxies, Input Limits, and Access Control for Interactive Endpoints

A Slack notification service does not only send outbound messages. A Java/Spring application may also receive Events API callbacks, interactive components, slash commands, options requests, or view submissions. These endpoints sit on the path from user actions to business systems. If an endpoint fails to verify the sender, a proxy alters the request body, or the application trusts client-supplied data, an attacker can forge actions, access the wrong workspace, or exhaust resources.

Endpoint protection requires multiple coordinated layers: TLS for transport, properly configured proxies, Slack request signature verification on the intact body, replay protection, request size and rate limits, workspace/user/channel/action checks, plus fast ACKs and asynchronous processing. Each layer mitigates a distinct risk; HTTPS does not replace signature verification, nor does a valid signature prove the user has permission to perform every action in the application.

This lesson focuses on implementing those protection layers for Slack integrations in Java/Spring, covering HTTP Events API, interactive endpoints, slash commands, and considerations for Socket Mode.

## 1. Identifying the Attack Surface of a Slack Integration

A Slack app can expose multiple endpoints or connection flows:

| Surface | Received Data | Key Risks |
|---|---|---|
| Events API Request URL | JSON event callbacks, URL verification | Event spoofing, replay, oversized bodies, slow processing |
| Interactivity Request URL | Button/select actions, block actions, view submissions | Unauthorized users triggering actions, forged payloads, replay |
| Slash command URL | Form-urlencoded command, text, user/channel | Command injection, spoofed commands, resource abuse |
| Options request | Search queries or dynamic selections | Enumeration, expensive queries, untrusted input |
| OAuth callback | Authorization code and state | CSRF, code injection, installing into wrong workspace |
| Outbound Web API sender | Outbound requests to Slack | Token leakage, misconfigured proxy/TLS, SSRF if URLs are uncontrolled |
| Socket Mode connection | WebSocket envelopes | App-level token leakage, insecure connections, delayed ACKs |

An endpoint receiving multiple payload types must distinguish request types after verifying signatures. Never assume every request is JSON. Events API typically sends JSON; interactive components and slash commands typically send `application/x-www-form-urlencoded`.

List all endpoints actually enabled in app settings. Unused endpoints should be disabled or left unregistered. Each endpoint needs an owner, purpose, payload type, authentication method, resource limits, and error-handling policy.

## 2. TLS for Endpoints Receiving Requests from Slack

Slack sends requests to Request URLs over HTTPS. Public endpoints must present a valid TLS certificate, a hostname matching the configured URL, and a certificate chain trusted by clients.

Principles:

- Publish only HTTPS URLs; never use HTTP endpoints to receive Slack payloads.
- Use TLS 1.2 or higher and configure cipher suites per deployment platform standards.
- Automate certificate renewal and monitor expiration dates.
- Disable legacy, unsupported TLS protocols.
- Do not forward payload- or credential-bearing requests over unprotected internal networks if those networks are untrusted.
- Never redirect HTTP POSTs to HTTPS to paper over misconfiguration; update the Request URL directly to HTTPS.
- Restrict direct access to applications behind reverse proxies when architecture requires all traffic to pass the edge layer.

A common architecture:

~~~text
Slack
  |
  | HTTPS + Slack signature
  v
Load balancer / reverse proxy
  |
  | Internal TLS or controlled private network
  v
Spring Boot application
  |
  +--> Signature verification
  +--> Input validation
  +--> Authorization
  +--> Durable event/outbox
~~~

TLS protects confidentiality and integrity in transit. It does not authenticate that a POST genuinely came from Slack. An attacker can still invoke a public HTTPS endpoint with arbitrary tools; thus the application must verify Slack signatures.

### 2.1. TLS Termination at the Load Balancer

In many systems, TLS terminates at a load balancer or ingress controller. The proxy forwards HTTP requests to Spring Boot over a private network. This can be appropriate if network boundaries are controlled.

Ensure:

- Only the proxy is permitted to connect to the application's port.
- The backend is not exposed directly to the Internet.
- If the internal network is untrusted or crosses network zones, use TLS/mTLS between the proxy and backend.
- The proxy preserves the request body byte-for-byte so signature verification remains valid.
- Content encoding, newlines, charsets, or JSON serialization are not altered before the application verifies.
- Headers identifying scheme/client IP are trusted only from allowlisted proxies.

If a proxy decompresses, normalizes, or rewrites the body, the signature computed over the body Slack sent will no longer match the body received by the application. Proxy configuration must preserve the body intact and avoid middleware modifying payloads prior to the signature verifier.

## 3. Configuring Reverse Proxies and Trusted Headers

Proxies can inject headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`. Callers can spoof these headers if the proxy fails to strip incoming values before writing trusted ones.

Minimal Nginx example:

~~~nginx
server {
    listen 443 ssl;
    server_name slack-hooks.example.internal;

    client_max_body_size 256k;
    client_body_timeout 10s;

    location /slack/ {
        proxy_pass http://notification-service;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 5s;

        proxy_request_buffering on;
    }
}
~~~

This is an illustrative configuration, not a copy-paste template for all infrastructures. Choose the 256 KiB limit and timeouts according to actual payloads, proxies, and SLAs. With multiple proxy hops, `X-Forwarded-For` configuration must accurately reflect the trusted proxy chain; never blindly append to incoming headers if initial values are unsanitized.

In Spring Boot, enable forwarded header handling only when the application sits behind identified proxies. Never trust `X-Forwarded-For` from the Internet to make access control or IP-rate-limiting decisions. Direct callers can forge that header themselves.

IP allowlisting can reduce attack surface if the organization can maintain up-to-date Slack IP ranges, yet never replaces signature verification. Source IPs can change and proxies can mask original addresses. Slack signatures remain the request verification mechanism required at the application layer.

## 4. Verifying Slack Request Signatures on the Raw Body

Slack sends these headers:

- `X-Slack-Request-Timestamp`
- `X-Slack-Signature`

The application constructs the signing base in the format:

~~~text
v0:{timestamp}:{raw_request_body}
~~~

It then computes HMAC-SHA256 using Slack's Signing Secret and compares against the received signature. The body must be the exact raw bytes of the request before JSON parsing, form decoding, whitespace normalization, or re-serialization.

Procedure:

1. Read the raw body within size limits.
2. Extract timestamp and signature from headers.
3. Validate timestamp and signature formats.
4. Reject timestamps that are too old or too far in the future; Slack recommends a 5-minute window to resist replays.
5. Build the signing base using the exact raw body.
6. Compute HMAC-SHA256.
7. Compare using a constant-time comparison.
8. Only after validation succeeds, parse and process the payload.

Never use `user_id`, `team_id`, `channel_id`, or message content from an unverified request for business logic.

### 4.1. Java Verifier Example

The example below illustrates the core signature check. The Signing Secret must be injected from a secret manager; never hard-code it in source code.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackSignatureVerifier {
    private static final Duration MAX_CLOCK_SKEW =
        Duration.ofMinutes(5);

    private final byte[] signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(
            String signingSecret,
            Clock clock
    ) {
        this.signingSecret =
            signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            String timestampHeader,
            String signatureHeader,
            byte[] rawBody
    ) {
        if (timestampHeader == null
                || signatureHeader == null
                || rawBody == null
                || !timestampHeader.matches("[0-9]{1,12}")
                || !signatureHeader.matches("v0=[0-9a-f]{64}")) {
            return false;
        }

        final long requestEpochSeconds;
        try {
            requestEpochSeconds = Long.parseLong(timestampHeader);
        } catch (NumberFormatException ex) {
            return false;
        }

        Instant requestTime =
            Instant.ofEpochSecond(requestEpochSeconds);
        Duration skew = Duration.between(requestTime, clock.instant());

        if (skew.abs().compareTo(MAX_CLOCK_SKEW) > 0) {
            return false;
        }

        try {
            byte[] prefix = (
                "v0:" + timestampHeader + ":"
            ).getBytes(StandardCharsets.UTF_8);

            byte[] signingBase = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, signingBase, 0, prefix.length);
            System.arraycopy(
                rawBody, 0, signingBase, prefix.length, rawBody.length
            );

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));

            String expected = "v0=" +
                HexFormat.of().formatHex(mac.doFinal(signingBase));

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signatureHeader.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception ex) {
            return false;
        }
    }
}
~~~

This is illustrative code; in production, handle Signing Secret configuration errors explicitly rather than swallowing every exception into a generic signature failure without safe metrics/logs. Never log secrets, raw bodies, or full signatures.

Use `Clock` to test timestamps. Hosts must synchronize time via NTP or the deployment platform's time sync service; clock skew can reject valid requests or undermine the replay window.

### 4.2. Constant-Time Comparison

Do not use `String.equals()` for signature comparison when `MessageDigest.isEqual` over byte arrays can be used. Constant-time comparison reduces timing side-channel leakage.

The verifier must reject:

- Missing timestamp.
- Missing signature.
- Signature lacking valid prefix/format.
- Unparseable timestamp.
- Timestamp too old or too far in the future.
- HMAC mismatch.
- Unconfigured Signing Secret.

If the secret is missing, that is a server configuration error and must alert; never treat requests as valid in a way that fails open.

## 5. Preserving the Raw Body in Spring

Do not deserialize payloads before verifying signatures. For example, a controller can accept `byte[]`:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackRequestController {
    private final SlackSignatureVerifier verifier;
    private final SlackRequestProcessor processor;

    public SlackRequestController(
            SlackSignatureVerifier verifier,
            SlackRequestProcessor processor
    ) {
        this.verifier = verifier;
        this.processor = processor;
    }

    @PostMapping(
        value = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<Void> events(
            @RequestHeader("X-Slack-Request-Timestamp")
            String timestamp,
            @RequestHeader("X-Slack-Signature")
            String signature,
            @RequestBody byte[] rawBody
    ) {
        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .build();
        }

        processor.acceptVerifiedEventsPayload(rawBody);
        return ResponseEntity.ok().build();
    }
}
~~~

`SlackRequestProcessor` may parse the payload only after the signature validates. This controller is an illustrative skeleton; add body size limits at the proxy and application, parse error handling, durable persistence, and ACK deadline management.

If a filter, logging middleware, or request wrapper reads the body before the controller, ensure it caches the exact original bytes without modifying content. Do not call `getParameterMap()` or parse form data before the verifier receives the raw body.

For interactivity/slash command endpoints, the body is typically form-urlencoded. Still verify the signature over the entire raw form body first before decoding the `payload` field or command parameters.

## 6. Distinguishing JSON and Form-Urlencoded Payloads

Events API typically sends JSON event callbacks. Interactivity and slash commands typically send form-urlencoded data.

Example interactive request body:

~~~text
payload=%7B%22type%22%3A%22block_actions%22%2C%22user%22%3A...
~~~

Slack's signature is computed over that URL-encoded raw body, not the JSON decoded from the `payload` field.

Correct sequence:

~~~text
HTTP request bytes
       |
       v
Enforce body size limit
       |
       v
Verify timestamp + Slack signature
       |
       v
Check content type / endpoint type
       |
       +--> application/json
       |       |
       |       v
       |    Parse Events API JSON
       |
       +--> application/x-www-form-urlencoded
               |
               v
            Parse form fields
               |
               v
            Decode payload JSON if present
               |
               v
            Validate schema and authorize action
~~~

Do not arbitrarily share one parser across every endpoint. Each URL should declare its permitted content types and expected payload shape. Reject unsuitable content types, unexpectedly empty bodies, or structurally invalid payloads.

## 7. Replay Protection and Duplicate Processing Prevention

The timestamp in Slack signatures rejects requests older than the allowed window. However, a valid request can still be resent within that window, or Slack may retry deliveries.

Replay protection and idempotency solve two different problems:

- **Timestamp check:** limits replay of stale requests.
- **Event/action idempotency:** prevents the same operation from causing multiple side effects.

For Events API, use `event_id` as the delivery idempotency key. For interactive actions, store an action receipt using stable identifying fields such as workspace, user, action ID, message timestamp, and action payload identifier if present. Never rely solely on timestamps to prevent duplicates.

Example receipt table:

~~~sql
CREATE TABLE slack_interaction_receipt (
    receipt_id BIGSERIAL PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    user_id VARCHAR(32),
    action_id VARCHAR(128),
    message_ts VARCHAR(32),
    request_fingerprint VARCHAR(128) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    processing_status VARCHAR(24) NOT NULL,
    UNIQUE (workspace_id, request_fingerprint)
);
~~~

`request_fingerprint` should be derived from stable operation identifiers; never use the raw body as a unique key if the body contains fields that vary across retries. For business actions, add a business idempotency key scoped by resource and state version.

Save the receipt and outbox in the same transaction before ACKing when processing asynchronously. Never trigger side effects twice just because Slack resent a request or a user double-clicked a button.

## 8. Limiting Request Size and Processing Time

Public endpoints can be hit with huge bodies, forms with many fields, deeply nested JSON, or slow-loris requests holding connections open. Enforce limits at both the proxy and application.

Define:

- Maximum request body bytes per endpoint.
- Maximum JSON nesting depth if supported by the parser.
- Maximum string lengths for text, action values, and metadata.
- Maximum counts of blocks, actions, options, and selected values accepted by the application.
- Maximum number of files/references processed from a single request.
- Read timeouts and request timeouts.
- Concurrency limits and queue capacities.

`client_max_body_size 256k` in the proxy example is only an illustrative starting baseline. Pick limits based on actual payloads and Slack documentation; never copy numbers without measuring. Separate endpoints can enforce different limits for Events API, interactivity, and upload endpoints if the architecture distinguishes them.

Do not trust `Content-Length` alone: requests can use chunked transfer encoding. Proxies and servers must enforce limits while reading streams, aborting early when thresholds are exceeded and never buffering unbounded bodies in memory.

### 8.1. Application-Layer Limits

Filters can read bodies through bounded streams or enforce limits at the servlet container. Logic example:

~~~java
public final class RequestBodyLimit {
    private final long maxBytes;

    public RequestBodyLimit(long maxBytes) {
        this.maxBytes = maxBytes;
    }

    public void validateContentLength(long contentLength) {
        if (contentLength > maxBytes) {
            throw new RequestTooLargeException();
        }
    }
}
~~~

This snippet checks only the `Content-Length` header, which is insufficient to protect chunked requests. Production requires a bounded stream or container/proxy limit counting actual bytes read. Upon exceeding the limit, return HTTP 413 and emit a metric; do not continue parsing remaining body data.

Apply parser and schema validation limits after signature verification. At the edge, still enforce byte limits before the verifier to prevent excessive memory/CPU consumption.

## 9. Checking Content Type, Schema, and Data Fields

After verifying the signature, check content types per endpoint:

| Endpoint | Expected Content Type |
|---|---|
| Events API | `application/json` |
| Interactivity | `application/x-www-form-urlencoded` |
| Slash commands | `application/x-www-form-urlencoded` |
| OAuth callback | Query parameters per redirect flow |
| Dedicated internal endpoints | Only designed and permitted content types |

Reject `text/plain`, XML, or arbitrary content types if the endpoint does not support them.

Schema validation should check:

- Payload `type` is in the supported list of events/actions.
- IDs have reasonable formats and lengths.
- `team_id` or `enterprise_id` resolves to an installation.
- `user.id`, `channel.id`, `message.ts` match expected types.
- Block/action structures do not exceed application bounds.
- Required fields are present for that payload type.
- Unknown events/actions are handled safely without crashing the whole parser pipeline.

Unknown fields can be ignored for forward compatibility when Slack adds new fields, yet mandatory checks for workspace, author, and authorization must never be skipped. Distinguish payloads with extra fields from invalid payloads.

Never allow a JSON parser to directly bind payloads into domain commands with side effects. Use dedicated inbound DTOs, then translate into validated internal commands.

## 10. Endpoint Access Control: Signatures Do Not Replace Authorization

A Slack signature proves the request was signed with the app's Signing Secret. It does not prove the user in the payload has permission to perform every action in your system.

After signature verification, perform contextual authorization checks:

1. Does `api_app_id` match the Slack app served by this endpoint?
2. Does `team_id` or `enterprise_id` have an active installation?
3. Does `user.id` belong to that workspace/installation?
4. Does the user hold permission to perform the action in the business system?
5. Is the channel within the allowlist or permitted scope?
6. Is `action_id` in the registered handler list?
7. Does the resource ID in the action value belong to the current tenant/workspace?
8. Is the resource still in a state permitting the operation?

For example, a Resolve Incident button must not close an incident merely because the payload carries `action_id` `resolve_incident`. The server must load the incident from the database, verify tenant, owner/on-call role, current state, and actor permissions before changing state.

Slack payloads are input data, never the source of truth for access rights.

## 11. `action_id` Allowlists and Actor Checks

Explicitly define supported actions:

~~~java
public enum SupportedSlackAction {
    ACKNOWLEDGE_INCIDENT,
    OPEN_RUNBOOK,
    REQUEST_ESCALATION,
    RESOLVE_INCIDENT
}
~~~

Adapters map `action_id` into a known enum. If the action ID is absent from the registry, return an appropriate response and record an unsupported action; never reflect action IDs into method or class names for dynamic invocation.

Policy example:

~~~java
public AuthorizationDecision authorize(
        SlackInteraction interaction,
        UserPrincipal actor,
        Incident incident
) {
    if (!interaction.workspaceId().equals(incident.workspaceId())) {
        return AuthorizationDecision.deny("workspace_mismatch");
    }

    if (!incident.isOpen()) {
        return AuthorizationDecision.deny("incident_not_open");
    }

    if (!actor.hasRole("INCIDENT_RESPONDER")) {
        return AuthorizationDecision.deny("role_required");
    }

    return AuthorizationDecision.allow();
}
~~~

These models are application-defined types. In production, roles and ownership must be read from an authoritative authorization source, never trusting a `role` field sent by a Slack request. If a user has left the workspace or had privileges revoked, policy must reflect current state commensurate with the operation's sensitivity.

For sensitive actions like closing incidents, altering configuration, or approvals, require additional confirmation in the application or verify live permissions from the source system.

## 12. Do Not Trust Action Values, URLs, or `response_url`

Values inside buttons/selects may have been created by the application yet must still be treated as untrusted input upon returning to the server. Users or clients can alter payloads or forge requests if endpoints fail to verify.

Principles:

- Pass only required reference IDs in `value`; never embed tokens or secret data.
- Verify the resource exists and belongs to the right workspace/tenant.
- Never execute SQL, shell commands, or templates from action values.
- Never extract arbitrary URLs from payloads and fetch them server-side.
- Never use URLs inside messages as proof of authorization.
- Escape user content before placing it into Slack `mrkdwn`.
- Use `plain_text` when formatting is unneeded.

`response_url` in interaction payloads is a capability URL permitting replies to a message. Treat it like a secret: never log it, never retain it longer than needed, and never pass it to untrusted clients. When the application must call this URL, allow only the HTTPS scheme and explicitly configured Slack hostnames; disable redirects or check each redirect to prevent SSRF. Whenever possible, use the Slack Web API client with managed credentials rather than fetching arbitrary URLs.

## 13. Protecting OAuth Callbacks and State

OAuth callbacks can carry authorization codes and state. Even though callbacks are not interactive actions, they are critical public endpoints.

Requirements:

- Generate a random `state` with sufficient entropy bound to the installation session.
- Store `state` server-side or sign/encrypt it per secure design.
- Validate `state` exactly once and expire it quickly.
- Bind the callback to the registered redirect URI.
- Reject redirect URIs supplied arbitrarily by requests.
- Exchange the authorization code on the backend; never send the client secret to browsers.
- Persist installations and tokens under verified workspace/Enterprise identities.
- Prevent code/state reuse.

If the application has its own web UI using cookie sessions, enforce CSRF protection for browser-originated actions. Slack signatures protect requests sent by Slack; they do not replace CSRF tokens for your own website's forms.

## 14. Rate Limiting and Resource Controls

Public Slack endpoints can be flooded with forged requests, invalid-signature requests, or repeated valid requests. Enforce limits across multiple dimensions:

| Limit Key | Purpose |
|---|---|
| Proxy-verified source IP | Mitigate floods from a single source |
| Workspace/installation | Prevent one tenant from starving all resources |
| User ID | Curb interaction spam from a single user |
| Action ID/command | Throttle expensive operations |
| Global concurrency | Protect threads, connection pools, and CPU |
| Queue capacity | Prevent unbounded backlogs |

IP is only a secondary signal since many users can share NAT and forwarding headers can be forged if proxies are untrusted. For invalid-signature requests, apply edge rate limits before computing HMAC; for valid requests, enforce workspace/user/action quotas.

Rate limiters should distinguish:

- Invalid signature: reject, emit metric, do not deep-parse payload.
- Valid request exceeding quota: return response matching endpoint semantics and retry policy.
- Valid request durably saved: ACK fast and process asynchronously.
- Duplicate action: return idempotent outcome without creating new side effects.

Avoid setting a single overly low global limit that drops events for all workspaces. Use per-tenant quotas alongside global circuit breakers.

## 15. Fast ACK and Asynchronous Processing

Slack requires interactive endpoints to respond quickly; many interactive requests must be acknowledged within roughly 3 seconds. Events API also requires endpoints to respond within a short deadline. Do not run long business queries, call external systems, or send follow-up Slack messages before ACKing if doing so risks delaying the response.

An appropriate pipeline:

~~~text
Receive HTTP request
        |
        v
Enforce byte/time limits
        |
        v
Verify Slack signature
        |
        v
Validate app/workspace + payload shape
        |
        v
Persist receipt and outbox
        |
        v
Return 2xx / interaction ACK
        |
        v
Async worker
        |
        v
Authorize actor and current resource state
        |
        v
Execute business action
        |
        v
Send follow-up via Web API if needed
~~~

For operations requiring synchronous responses such as opening a modal, the ACK can include the response matching Slack's interaction protocol. Never send an empty ACK and expect a modal to open later on its own. For long-running business work, ACK first and update via the Web API or an appropriate response mechanism after processing.

If durable receipt/outbox persistence fails, do not return a success ACK and drop the work. Log the operational error and apply response/retry policies suited to the endpoint type. Deduplication remains necessary because deliveries can repeat.

## 16. Timeouts, Connection Pools, and Queues

Endpoint protection also means protecting application resources:

- Set connection timeouts and read timeouts on reverse proxies.
- Cap concurrent requests according to worker capacity.
- Never block servlet threads waiting on long Slack Web API calls.
- Use bounded queues, never unbounded queues.
- Apply backpressure when queues near capacity.
- Separate pools for ingress and workers if load profiles differ.
- Cap retry counts and retry durations.
- Place circuit breakers on internal dependencies.
- Bound log sizes and never log raw bodies.

When a queue is full, the system needs clear behavior: reject before ACK if not yet persisted; or write to a durable backlog layer before ACKing. Never silently drop events.

## 17. Configuring Spring Security for Slack Endpoints

Slack endpoints are typically server-to-server webhooks rather than browser forms with session cookies. A dedicated security filter chain can be configured for these URLs while still enforcing signature verification at the application layer.

Illustrative example:

~~~java
@Bean
@Order(1)
SecurityFilterChain slackWebhookSecurity(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/slack/**")
        .csrf(csrf -> csrf.disable())
        .sessionManagement(session ->
            session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            )
        )
        .authorizeHttpRequests(auth ->
            auth.anyRequest().permitAll()
        )
        .build();
}
~~~

This is solely a filter chain setup for server-to-server endpoints. `permitAll` does not mean payloads are trusted: controllers/filters must still verify the Slack signature, workspace, action, and authorization before any side effects.

If the same application serves a browser UI or cookie-session endpoints, never disable CSRF globally. Restrict the exemption solely to exact Slack webhook paths; browser forms must keep CSRF protection. Never let `/slack/**` accidentally match administrative APIs.

A custom Spring Security filter can verify signatures before the controller. If doing so, ensure the filter receives intact raw body bytes, body size is bounded, and a request wrapper lets the controller re-read the exact payload.

## 18. Socket Mode and Proxies

Socket Mode uses outbound WebSocket connections from the app to Slack, avoiding the need for a public Request URL for event delivery. However, it does not eliminate connection security requirements:

- Use `wss://` and verify TLS certificates.
- Store app-level tokens with appropriate scopes in a secret manager.
- Restrict outbound proxies to allow only required Slack destinations.
- Never log WebSocket URLs or embedded tokens.
- ACK envelopes promptly per SDK guidelines.
- Persist events before ACKing if survival across restarts is required.
- Deduplicate events by `event_id`.
- Cap handler queues and concurrency.

If using an HTTP proxy for WebSockets, verify support for `Upgrade` headers, idle timeouts, and reconnect behavior. Never open public inbound ports just to receive Socket Mode events.

## 19. Logging, Auditing, and Security Monitoring

Logs must provide enough detail for investigations without leaking secrets or private payloads.

Recommended fields to log:

- Request ID/correlation ID.
- Endpoint type.
- Signature verification outcome.
- Resolved workspace/installation ID.
- Event ID or interaction receipt ID.
- Sanitized user/action IDs.
- Authorization decision and reason code.
- Body size and processing latency.
- ACK latency.
- Rate-limit decision.
- Queue/outbox status.

Never log:

- Signing Secret.
- Bot/user/app-level tokens.
- Incoming Webhook URLs.
- OAuth authorization codes or refresh tokens.
- Full `response_url`.
- Raw request bodies containing private content.
- `Authorization` headers.
- Payloads containing unnecessary personal data.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `slack_signature_valid_total` | Requests with valid signatures |
| `slack_signature_invalid_total` | Requests rejected for invalid signatures |
| `slack_replay_rejected_total` | Requests with timestamps outside window |
| `slack_request_body_rejected_total` | Bodies exceeding limits |
| `slack_interaction_unauthorized_total` | Actors/actions lacking permission |
| `slack_interaction_duplicate_total` | Interactions already processed |
| `slack_endpoint_ack_latency_seconds` | Latency until ACK |
| `slack_endpoint_rate_limited_total` | Rate-limited requests |
| `slack_endpoint_queue_depth` | Queued jobs waiting |
| `slack_endpoint_parse_failure_total` | Payloads failing parsing/validation |

Do not use raw user IDs, channel IDs, or tokens as high-cardinality metric labels. Use log/audit stores for ID lookups when authorized.

## 20. Testing TLS, Proxies, and Signature Verification

Security tests should cover both valid and rejected cases.

| Situation | Data | Expected Result |
|---|---|---|
| Valid HTTPS | Cert matches hostname, valid chain | Request traverses TLS |
| HTTP URL | Request URL configured as HTTP | Endpoint not enabled |
| Valid signature | Raw body and secret match | Pass |
| Invalid signature | Alter one byte of body | 401/403, no side effects |
| Body rewritten by proxy | Whitespace/encoding altered | Signature fails and flags proxy misconfiguration |
| Stale timestamp | Older than allowed window | Reject replay |
| Future timestamp | Skewed past limit | Reject |
| Missing header | Missing timestamp/signature | Reject |
| Wrong content type | JSON sent to form endpoint | Reject |
| Oversized body | Exceeds limit | 413, not parsed |
| Oversized chunked body | No `Content-Length`, stream exceeds threshold | Stop reading |
| Spoofed forwarding header | Caller injects `X-Forwarded-For` | Not treated as trusted IP |
| Proxy bypass | Direct call to backend from Internet | Blocked by network policy |
| Missing Signing Secret | Server config lacks secret | Fail closed, alert |
| Duplicate request | Same event/action ID | No second side effect |

Use `Clock.fixed` to test timestamp boundaries. Generate test signatures using synthetic signing secrets; never place production secrets in fixtures.

### 20.1. Testing Interaction Authorization

Tests must include:

- Valid workspace, yet user lacks role.
- Valid user, yet channel is not in allowlist.
- Unregistered action ID.
- Resource ID belongs to another workspace.
- Incident already closed, yet old button is clicked.
- User removed from workspace.
- Same action sent twice.
- Altered action value.
- Payload containing URL outside allowlist.
- Valid request signature, yet authorization denied.

Critical test: a valid signature where the actor lacks permissions must still be denied. This proves authentication and authorization are enforced independently.

## 21. Checklist Before Opening Interactive Endpoints

- [ ] All Request URLs use HTTPS with valid certificates.
- [ ] TLS termination and proxy trust boundaries are documented.
- [ ] Backend accepts traffic only from trusted proxies.
- [ ] Proxies preserve raw request bodies intact.
- [ ] Forwarding headers are trusted only from allowlisted proxies.
- [ ] Raw bodies are byte-limited before parsing.
- [ ] HMAC-SHA256 signatures are verified before any side effects.
- [ ] Timestamps are checked within the anti-replay window.
- [ ] Signatures are compared in constant time.
- [ ] Signing Secret is fetched from a secret manager and has a rotation procedure.
- [ ] Content types are verified per endpoint.
- [ ] JSON/form payloads are parsed after signature verification.
- [ ] Workspace/Enterprise installations are verified.
- [ ] Users, channels, action IDs, and resources are authorized server-side.
- [ ] Action values and URLs are treated as untrusted data.
- [ ] Idempotency receipts exist for events and interactions.
- [ ] Rate limits enforce trusted IP, workspace, user, and action quotas.
- [ ] ACKs are returned on time; long processing runs asynchronously.
- [ ] Queues enforce bounds and backpressure.
- [ ] Tokens, signing secrets, webhook URLs, and sensitive raw bodies are excluded from logs.
- [ ] Metrics exist for signature failures, replays, body rejections, unauthorized attempts, and ACK latency.
- [ ] Tests cover proxies, signatures, body limits, replays, and authorization.

## 22. Application Principles

Securing a Slack integration starts at TLS and proxy boundaries, yet does not end there. Reverse proxies must preserve raw bodies, trust forwarding headers only from controlled proxies, and cap bytes/timeouts before requests enter the application. Spring endpoints must verify HMAC signatures on raw bodies and check timestamps to resist replays before parsing JSON or form-urlencoded payloads.

A valid signature only authenticates that the request came from the Slack app; the server must still validate workspace, user, channel, action ID, resource ownership, and business state. Enforce rate/concurrency limits, persist durable receipts/outboxes, and ACK quickly to process asynchronously. Keep Signing Secrets, tokens, webhook URLs, and `response_url` out of logs; test both valid and rejected requests.

## 23. Official Reference Documentation

- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack slash commands](https://docs.slack.dev/interactivity/implementing-slash-commands/)
- [Slack Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack OAuth and scopes](https://docs.slack.dev/authentication/)
- [Spring Security](https://docs.spring.io/spring-security/reference/)
- [Spring Boot web server configuration](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
