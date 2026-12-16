# Interactions fail due to slow acknowledgment or Request URL configuration

When users click a button in Slack and see "Something went wrong", when Slack fails to verify a Request URL, or when the Events API continuously retries, the root cause usually falls into one of two groups: the endpoint is not receiving requests properly, or the application fails to respond within the required deadline.

A request may reach the right Spring Boot service and still fail because a reverse proxy rewrites the path incorrectly, the TLS certificate is invalid, middleware redirects to a login page, signature verification uses the wrong Signing Secret, or the handler does too much work before ACKing. Conversely, an endpoint may return HTTP 200 quickly yet echo the wrong challenge or ACK before durably persisting the event, causing Slack to reject configuration or the application to lose data.

This lesson guides diagnosing and resolving interaction failures caused by slow ACKs or Request URL configuration in a Java/Spring Slack notification system. It covers the Events API, Interactivity, slash commands, URL verification challenges, proxies/TLS, signatures, retries, measuring ACK latency, asynchronous processing, and safely migrating Request URLs across environments.

## 1. Identify the exact symptom before changing configuration

Not every "Slack cannot reach the app" error shares the same cause. Start by identifying which step failed.

| Symptom | Area to inspect first |
|---|---|
| Slack cannot verify the Events API Request URL | HTTPS, DNS, route, challenge response |
| Clicking a button makes Slack report the action failed | Interactivity Request URL, ACK deadline, response body |
| Slash command spins or reports an error | Command Request URL, form parser, ACK |
| Events API receives the same event multiple times | HTTP status, timeouts, retry headers, idempotency |
| Request reaches proxy but not Spring | Routing, upstream, firewall, ingress |
| Spring returns 401/403 | Signing Secret, raw body, auth middleware, WAF |
| Spring returns 404/405 | Path, HTTP method, context path, deployment |
| Spring returns 413 | Body-size limits at proxy or server |
| Signatures fail only behind a proxy | Body/headers mutated or clock skew |
| Slack receives 200 yet business logic does not run | Event parsing, durable receipt, queue/outbox, worker |

Record the timestamp, endpoint type, HTTP status, request ID, and correlation ID before changing any configuration. Looking only at the error banner in the Slack UI easily leads to fixing the wrong layer.

## 2. Distinguish the three types of Request URLs

A Slack app can have multiple independent inbound URLs. Configuring one URL correctly does not automatically configure the others.

| Slack app settings | Request URL receives | Primary payload |
|---|---|---|
| Event Subscriptions | Events API endpoint | JSON event callbacks and URL verification |
| Interactivity & Shortcuts | Interactivity endpoint | Form-urlencoded body with a `payload` field |
| Slash Commands | URL configured per command | Form-urlencoded body containing command, text, user, channel |

For example, a Spring application may expose:

~~~text
https://notify.example.com/slack/events
https://notify.example.com/slack/interactions
https://notify.example.com/slack/commands/deploy
~~~

These URLs are examples. They must point to the actual host, path, and running environment.

Do not point all three features to a single URL assuming a controller will magically understand every payload. They can share a host and service, but should use distinct routes to validate content types, signatures, schemas, ACK responses, and metrics per request type.

### 2.1. Verify the right Slack app and environment

Organizations typically have separate development, staging, and production apps. Each app has its own Signing Secret, tokens, scopes, and Request URLs.

Verify:

- You are viewing the right Slack app in the dashboard.
- The test workspace has the right test app installed.
- The Request URL points to the host for the matching environment.
- The Spring service uses the Signing Secret of that exact app.
- A production Signing Secret is not being used to verify requests from a staging app.
- Event subscriptions and interactive features are enabled in app settings.
- If bot/user scopes changed, the installation was updated via the appropriate OAuth flow.

A production endpoint can work completely fine while the staging app still points to a stale host. Always cross-check app ID, workspace ID, and environment key in safe logs.

## 3. Events API URL verification challenge

When configuring an Events API Request URL, Slack sends a verification request containing a `challenge`. The endpoint must echo the challenge back in Slack's required response format.

Condensed payload:

~~~json
{
  "type": "url_verification",
  "challenge": "sample-challenge-value"
}
~~~

JSON response:

~~~json
{
  "challenge": "sample-challenge-value"
}
~~~

Key checks:

1. Request reaches the right Events API path.
2. Endpoint accepts `POST` and JSON content type.
3. Request signature is verified over the raw body before processing the payload.
4. The application recognizes `type` as `url_verification`.
5. The response echoes the exact `challenge` value in the expected JSON shape.
6. The response finishes quickly without waiting on databases or workers.
7. No redirects occur to a login page or another hostname.

The URL verification challenge belongs to the Events API. Do not expect the same challenge on Interactivity Request URLs or Slash Commands URLs; those features have their own verification and request payloads.

Never hardcode a challenge or return a static string. Echo the received value after verifying the request.

### 3.1. Controller handling challenge and event callbacks

Condensed Spring controller example:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackEventsController {
    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventIntake eventIntake;

    public SlackEventsController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            SlackEventIntake eventIntake
    ) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.eventIntake = eventIntake;
    }

    @PostMapping(
        value = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
            @RequestHeader("X-Slack-Request-Timestamp")
            String timestamp,
            @RequestHeader("X-Slack-Signature")
            String signature,
            @RequestBody byte[] rawBody
    ) throws IOException {
        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        JsonNode payload = objectMapper.readTree(rawBody);
        String type = payload.path("type").asText();

        if ("url_verification".equals(type)) {
            String challenge = payload.path("challenge").asText(null);
            if (challenge == null || challenge.isBlank()) {
                return ResponseEntity.badRequest().build();
            }
            return ResponseEntity.ok(Map.of("challenge", challenge));
        }

        if ("event_callback".equals(type)) {
            eventIntake.persistIfNew(payload);
            return ResponseEntity.ok().build();
        }

        return ResponseEntity.ok().build();
    }
}
~~~

This is a structural example; add body-size limits, schema validation, exception handling, and durable transactions. `persistIfNew` must durably store the receipt/outbox or detect a duplicate event before returning 2xx. Never execute lengthy business handlers inside the controller.

## 4. What is an ACK and why does Slack enforce a deadline?

An ACK (acknowledgment) is the response telling Slack that the application received and handled the request at the protocol level.

Many request types—including Events API callbacks, interactive components, and slash commands—must be answered within roughly 3 seconds. If a handler runs too long, Slack considers the request unacknowledged on time. Depending on the request type, users may see an error in the client or Slack may retry delivery.

An ACK does not mean all business work is finished. In asynchronous architectures, the ACK confirms the event/action was safely persisted; a worker performs the downstream business logic afterwards.

Distinction:

| Request | Meaning of a successful ACK |
|---|---|
| Events API `event_callback` | Event was durably persisted or previously received |
| Events API `url_verification` | Challenge was echoed accurately |
| Button/block action | Interaction was acknowledged and any required UI response was sent |
| Slash command | Command was accepted; may return a short response or processing confirmation |
| View submission | Form was accepted or returned validation errors per interaction protocol |

Never return 200 the instant bytes arrive on a socket if the application has not persisted the event and could lose data on a crash. Conversely, never wait to post follow-up Slack messages, call external business APIs, or run long queries before ACKing.

## 5. Why do ACKs become slow?

Common causes:

- Controller invokes synchronous business services directly.
- Handler calls the Slack Web API to post a message before ACKing the interaction.
- Slow database queries or exhausted connection pools.
- Worker queue fills up and ingress blocks waiting for workers to finish.
- Hanging DNS lookups or outbound HTTP calls.
- Servlet threads blocked by synchronous code or locks.
- Heavy JSON parsing or CPU-intensive validation.
- Synchronous logging writing huge payloads.
- JVM pauses from garbage collection or memory pressure.
- Reverse proxy buffering or upstream timeouts.
- A slow internal dependency stalling the request.
- Concurrent requests contending on the same lock or transaction.

Never raise timeouts to 30 or 60 seconds to hide the bug. Slack still enforces a short ACK deadline; long server timeouts only hold threads and connections open longer.

## 6. Fast-ACK pipeline and asynchronous processing

An appropriate ingress flow:

~~~text
Slack HTTP request
       |
       v
Proxy body/time limit
       |
       v
Verify timestamp + signature
       |
       v
Parse minimal envelope
       |
       v
Resolve app/workspace
       |
       v
Persist event receipt + outbox
       |
       v
Return ACK / 2xx
       |
       v
Async worker
       |
       v
Authorize and execute business logic
       |
       v
Send follow-up through Slack sender
~~~

The synchronous path should do only the work needed to authenticate, identify, and durably accept the request. Workers handle long-running logic after the ACK.

For the Events API, the transaction should persist both the event receipt and the outbox job together. If `event_id` already exists, treat it as a duplicate and ACK without repeating side effects.

For interactions, persist the interaction receipt and command/outbox keyed by a business idempotency key. If a button is clicked twice, the second click must not close the incident or trigger an escalation a second time.

If the database fails to persist the receipt and no other durable queue exists, never ACK success and drop the request. Return an error so the request can be retried per Slack semantics, and emit a persistence failure metric.

### 6.1. Intake service example

~~~java
@Service
public class SlackEventIntake {
    private final SlackEventReceiptRepository receipts;
    private final SlackOutboxRepository outbox;

    @Transactional
    public void persistIfNew(JsonNode payload) {
        String eventId = payload.path("event_id").asText();

        if (eventId == null || eventId.isBlank()) {
            throw new InvalidSlackEventException();
        }

        boolean inserted = receipts.insertIfAbsent(
            eventId,
            payload.path("team_id").asText(),
            "RECEIVED"
        );

        if (!inserted) {
            return;
        }

        outbox.save(SlackOutboxJob.from(payload));
    }
}
~~~

`insertIfAbsent` must be backed by a unique constraint or atomic insert statement. Never check `exists` and then `insert` separately, as two concurrent requests can both pass the check.

Do not store raw payloads containing sensitive data unless necessary. If worker processing requires storing payloads, apply appropriate retention, encryption, and read access controls.

## 7. ACK responses by interaction type

Not every interaction should return the exact same body.

### 7.1. Buttons and block actions

For standard actions, the application can ACK quickly with an empty response or an appropriate response per the Slack interaction protocol, then execute business logic asynchronously and update the message via the Web API.

Never wait for a worker to finish closing an incident before ACKing a button. If immediate feedback is helpful, ACK with a short response such as "Request received; processing," and let the worker update the final state later.

### 7.2. Slash commands

Slash commands must be ACKed within the required deadline. You can return a short ephemeral message or receipt confirmation. Never run deployments, migrations, or long system queries on the request thread.

If a command triggers long-running work, create a job with an idempotency key, ACK immediately after persisting the job, and post updates later through the appropriate response mechanism or Web API.

### 7.3. View submissions and modals

View submissions may need to return validation errors or a `response_action` to update or close the modal. Returning an empty HTTP 200 when Slack expects a response action can leave the UI in an unexpected state.

Run minimal validation synchronously to return the right modal response. Heavy persistence or downstream workflows can run asynchronously once the submission is validated.

### 7.4. Opening a modal from an interaction

Opening a modal requires a short-lived `trigger_id`. When an interaction must open a modal, invoke the modal-opening method per Slack and SDK flow before `trigger_id` expires while still meeting ACK deadlines. Never push the entire `trigger_id`-dependent flow onto a slow queue expecting a worker to use `trigger_id` later.

Exact APIs and response shapes depend on the interaction type and SDK version; verify the relevant method documentation.

## 8. Bolt for Java and handler ACKs

When using Bolt for Java, the framework provides abstractions for requests, contexts, and ACKs. Use the ACK mechanism of your exact SDK version rather than crafting non-conforming raw responses.

Conceptual example:

~~~java
app.blockAction("ack_incident", (req, ctx) -> {
    SlackInteraction interaction = mapInteraction(req);

    interactionIntake.persistIfNew(interaction);

    return ctx.ack();
});
~~~

This is illustrative pseudo-code; check handler signatures and response types against your Bolt for Java version. Never assume every handler type shares the same `ack` overload.

For operations requiring a response body or modal validation, pass the appropriate response object to `ack` rather than always calling an empty `ack()`. Offload lengthy business logic to services/workers after persisting the interaction.

If using the Java Slack SDK Web API without Bolt, your controller is responsible for status codes, response bodies, signature verification, idempotency, and timeouts.

## 9. Check Request URLs from the outside in

When Slack cannot reach an endpoint, inspect layers in order to locate the first failing point.

### Step 1: Hostname and DNS

- Does the hostname in Slack app settings match the target environment?
- Do DNS A/AAAA records point to the current load balancer/ingress?
- Are stale records pointing to decommissioned IPs?
- Does DNS resolve differently between IPv4 and IPv6?
- Is the hostname reachable from the public Internet?

An endpoint reachable only over VPN or a private network is unsuitable as a public Slack Request URL unless dedicated connectivity architecture allows Slack to reach it.

### Step 2: TLS certificate

- Is the certificate unexpired?
- Does the SAN list include the exact hostname?
- Is the intermediate certificate chain complete?
- Does the TLS handshake succeed?
- Does the load balancer serve the right certificate for SNI?
- Is a proxy performing TLS inspection or certificate substitution?

Run TLS checks from a machine outside the internal network. Never include Signing Secrets or bot tokens in TLS diagnostic commands.

### Step 3: HTTP path and method

- Does the path in Slack settings match the controller mapping?
- Does a reverse proxy strip or prepend a path prefix?
- Does Spring's context path align with the configuration?
- Does the endpoint accept `POST`?
- Are there 301/302 redirects to another path or a login page?
- Does a WAF/API gateway block Slack's request body or headers?

### Step 4: Response

- What is the status code?
- Does the response finish before the deadline?
- Is `Content-Type` correct?
- Is the Events API challenge echoed verbatim?
- Are exceptions thrown after the response commits?
- Does a proxy alter the response body or inject an HTML error page?

### Step 5: Application

- Does the request reach the right controller?
- Does the signature verifier execute?
- Does the Signing Secret belong to the right Slack app?
- Does the parser handle JSON vs. `form-urlencoded` properly?
- Are receipts/outbox rows persisted?
- Do workers pick up the jobs?

Never hit a health endpoint and conclude the Request URL works. Health checks prove the process is up; they do not verify Slack routes, signatures, challenges, or ACK responses.

## 10. Check reverse proxies and TLS termination

A proxy can accept a request yet route it to the wrong upstream or alter headers/bodies.

Common misconfiguration examples:

| Misconfiguration | Symptom |
|---|---|
| Proxy strips `/slack` while controller still maps `/slack/events` | 404 |
| Proxy prepends prefix twice | 404 |
| Allows `GET` only, blocks `POST` | 405 |
| Auth middleware redirects to login | 302 or HTML response |
| WAF strips `X-Slack-Signature` header | Signature verification fails |
| Middleware parses and re-serializes JSON | Signature mismatch |
| Unbounded request body buffering | Memory pressure |
| Upstream timeout too short | 502/504 |
| Backend directly reachable from the Internet | Proxy trust boundary bypassed |

In proxy logs, record path, method, upstream status, request time, upstream response time, and request ID. Never log raw bodies, signatures, or credentials.

For signature verification, proxies must preserve raw body bytes unchanged. If middleware handles compression/decompression or charset conversion, inspect middleware ordering and ensure the application sees the exact raw bytes Slack signed.

## 11. Signature verification failures after changing URLs

When moving a Request URL from an old environment to a new one, common errors include:

- App settings point to a different app than the injected Signing Secret.
- Secret manager has not updated the secret for the new deployment.
- An older pod is still running with an older secret.
- Signature headers were stripped by a proxy/WAF.
- Raw body was altered by a request wrapper.
- Server clock drift is too large.
- Endpoint parses form parameters before verifying the signature.
- Verifier assumes JSON while Interactivity sends `form-urlencoded`.

For diagnostics, log reason codes like `missing_signature_header`, `timestamp_out_of_window`, `signature_mismatch`, or `secret_not_configured` without logging signatures or secrets.

When running multiple pods, verify secret version and deployment version per instance. Never print raw secret values to compare them; compare secret references/versions or securely managed fingerprints.

## 12. HTTP status codes and how to interpret them

| Status | Common possibilities | Action needed |
|---|---|---|
| 200 | Request ACKed at HTTP layer | Still verify challenge, response body, and durable intake |
| 301/302 | URL redirect, login, or canonical host | Configure Request URL directly to the final HTTPS endpoint |
| 400 | Bad body/schema, missing challenge, form parse error | Inspect content type and payload |
| 401 | Missing or invalid signature | Check Signing Secret, raw body, headers, and clock |
| 403 | WAF or policy denial | Check edge policies and authorization |
| 404 | Wrong path or deployment mapping | Align Slack URL, proxy rewrites, and controller |
| 405 | Method not allowed | Enable `POST` on the target endpoint |
| 413 | Body exceeds size limit | Tune limits for valid payloads rather than removing limits |
| 415 | Unsupported content type | Separate JSON and `form-urlencoded` endpoints |
| 429 | Rate limiter or gateway throttling | Tune quotas/backpressure and retry policies |
| 500 | Unhandled exception in controller/service | Inspect redacted stack traces and correlation ID |
| 502/503/504 | Proxy/upstream/service overloaded or timed out | Inspect upstream health, pools, timeouts, and deployment |

HTTP 200 does not by itself prove business logic completed. For the Events API, Slack needs a timely ACK and the application must ensure durable persistence. For interactions, the response body can directly affect the UI.

## 13. Distinguish Events API retries from interaction failures

The Events API retries when Slack does not receive a timely success ACK. Retried requests may carry headers:

- `X-Slack-Retry-Num`
- `X-Slack-Retry-Reason`

Record these headers to recognize redeliveries and retry reasons. Still use `event_id` as the idempotency key; never mint a new key per retry.

Interactive components or slash commands may display errors directly to users when ACKs are too slow or responses are invalid. Do not assume they share the Events API retry schedule. Diagnose per request type using the corresponding endpoint logs.

Some Events API errors can trigger multiple deliveries even after the business worker finished. A unique receipt constraint allows ACKing retries without re-running side effects.

## 14. Measure ACK latency separately from total processing time

Break request timing into distinct milestones:

~~~text
t0: request accepted by proxy
t1: request entered Spring
t2: signature verification completed
t3: minimal parsing + workspace resolve completed
t4: receipt/outbox persisted
t5: ACK written
t6: async worker started
t7: business processing completed
t8: follow-up message sent
~~~

ACK latency is `t5 - t1` (or `t5 - t0` end-to-end across the proxy). Total business latency is `t7 - t1`. Never merge these two measurements into a single metric.

Recommended metrics:

| Metric | Purpose |
|---|---|
| `slack_request_received_total` | Total requests by endpoint type |
| `slack_request_ack_latency_seconds` | Latency from ingress to ACK |
| `slack_request_ack_timeout_risk_total` | Requests approaching or exceeding the deadline |
| `slack_request_signature_failure_total` | Signature failures |
| `slack_request_url_challenge_total` | URL verification challenges |
| `slack_request_retry_total` | Events API retry deliveries |
| `slack_request_persistence_latency_seconds` | Latency to persist receipt/outbox |
| `slack_outbox_queue_age_seconds` | Age of queued outbox jobs |
| `slack_interaction_ack_error_total` | Interaction ACK errors |
| `slack_worker_processing_seconds` | Business handler duration |

Track p50, p95, p99, and max. If p99 approaches 3 seconds, treat it as an impending incident even when averages look low.

## 15. Useful logging without leaking data

Logs should include:

- Request ID and correlation ID.
- Endpoint type: `events`, `interactivity`, or `command`.
- Verified Slack app ID and workspace ID.
- HTTP status and response latency.
- Signature verification result/reason code.
- Event ID or interaction receipt ID.
- Retry number/reason if present.
- Receipt/outbox persistence outcome.
- ACK timestamp and worker start timestamp.

Do not log:

- Signing Secret.
- Bot/user/app-level tokens.
- Incoming Webhook URLs.
- `Authorization` headers.
- Full raw request bodies.
- Full `response_url`.
- Private message content or unnecessary personal data.

To correlate requests between proxy and Spring, pass a proxy-generated request ID or internal correlation ID. Never trust arbitrary client-supplied values as correlation identities if they could inject malicious data.

## 16. Endpoint and controller structure in Spring

Separate controllers or endpoints by request type:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackEndpointController {

    @PostMapping(
        value = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> events(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
    ) {
        // Verify signature, handle url_verification,
        // persist event receipt/outbox, then ACK.
        return ResponseEntity.ok().build();
    }

    @PostMapping(
        value = "/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<?> interactions(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
    ) {
        // Verify raw form body before decoding payload.
        // Persist interaction and return protocol-appropriate ACK.
        return ResponseEntity.ok().build();
    }

    @PostMapping(
        value = "/commands/deploy",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<?> deployCommand(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature
    ) {
        // Verify, parse command, authorize, persist job, ACK quickly.
        return ResponseEntity.ok().build();
    }
}
~~~

This is an illustrative skeleton. For `form-urlencoded`, verify signatures on raw byte bodies before decoding. Never bind `@RequestParam` ahead of the verifier if the framework parses the body early and discards the exact raw bytes.

When using a Servlet filter or request wrapper, verify the body can be re-read once after signature verification. Enforce body-size limits before reading the entire body into memory.

## 17. Diagnostic procedure when Slack fails to verify a Request URL

Follow in sequence:

1. Open the right Slack app and the Event Subscriptions configuration section.
2. Copy the saved Request URL and compare it with the deployed endpoint.
3. Verify DNS and TLS from an external network.
4. Check load-balancer access logs: did Slack's request reach the edge?
5. Check upstream logs: did the proxy forward the right method and path?
6. Check Spring logs: did the request reach the right controller?
7. Verify signature headers arrived intact.
8. Verify the Signing Secret belongs to the right app/environment.
9. Verify the raw body remained unaltered.
10. Confirm the controller returns the exact JSON challenge value.
11. Check response status, `Content-Type`, and latency.
12. Once passing, save settings and trigger a controlled test event.

If requests never reach the edge, investigate DNS, firewalls, certificates, or public reachability. If they reach the edge but not Spring, investigate proxies/upstreams. If they reach the controller and signature fails, check secret, body, and headers. If signature passes yet Slack still fails verification, inspect challenge response shape and status.

## 18. Diagnostic procedure when clicking a button fails

When a user clicks a button:

1. Confirm Interactivity is enabled in Slack app settings.
2. Confirm the Interactivity Request URL points to `/slack/interactions`.
3. Find the request in proxy logs around the click timestamp.
4. Confirm `POST` reached the right Spring controller.
5. Verify signature over the raw `form-urlencoded` body.
6. Confirm the parser extracts the `payload` field.
7. Measure time to ACK.
8. Confirm the response body matches the action type.
9. Check authorization and business workers post-ACK.
10. If the UI received ACK yet business work did not run, inspect receipt/outbox and workers.

If no request appears in proxy logs, inspect Slack app settings and network. If the proxy logged it but the controller missed it, inspect routing. If the controller received it yet ACKed slowly, extract synchronous work. If ACK was fast yet modal/button state broke, inspect the response body against the interaction type.

## 19. Move Request URLs across environments or versions

When migrating from an old host to a new host, never switch the URL before the new endpoint is ready.

Safe cutover workflow:

1. Deploy the new endpoint with its own health check.
2. Verify DNS, TLS, path, `POST`, and body limits.
3. Test signatures using test-app fixtures.
4. Test the URL verification challenge with the test Slack app.
5. Test Interactivity and corresponding slash commands.
6. Verify ACK latency and persistence.
7. Update the Request URL in Slack app settings for the right environment.
8. Confirm Slack verification or smoke tests succeed.
9. Monitor proxy/application logs and retry metrics.
10. Keep the old endpoint running for the defined rollback window.
11. Decommission the old route only once valid traffic stops and the rollback window closes.

Never point a production app to a staging host for testing. Each environment requires its own app, Signing Secret, tokens, workspace installations, and destinations.

### 19.1. Versioned endpoints

You can use versioned paths:

~~~text
/slack/v1/events
/slack/v1/interactions
/slack/v1/commands/deploy
~~~

When changing parsers or contracts, deploy a new route alongside the old one for compatibility. Never alter semantics of a live endpoint without verifying app settings and consumers.

Never allow two routes to process the same request and emit two receipts or two side effects. If a proxy keeps an old route forwarding during migration, both routes must share the idempotency store or one route must forward cleanly in a controlled fashion.

## 20. Test slow ACKs and misconfigured Request URLs

A test suite should reproduce both endpoint failures and processing failures:

| Scenario | How to simulate | Expected outcome |
|---|---|---|
| Valid challenge | Valid `url_verification` payload | Fast JSON challenge echo |
| Missing challenge | Payload omits `challenge` | 400; never returns a dummy challenge |
| Wrong Request URL path | Configure path with no controller | 404, caught in smoke tests |
| `POST` blocked | Proxy allows `GET` only | 405, fix method config |
| Login redirect | Security middleware redirects | Test catches 302 |
| Bad TLS cert | Expired cert/mismatched hostname on staging | TLS check fails |
| Wrong Signing Secret | Use another app's secret | 401, no side effects |
| Proxy alters body | Alter whitespace/encoding | Signature mismatch |
| Slow DB | Inject persistence latency | ACK latency metric rises |
| Slow worker | Delay business handler | ACK stays fast after durable persistence |
| DB write failure | Transaction fails | Must not ACK success without persistence |
| Event retry | Resend same `event_id` | ACK duplicate without creating a second job |
| Interaction double-click | Send same business action twice | Only one side effect |
| Modal validation | Send invalid view submission | Return protocol-compliant validation errors |
| Button action | Send valid action | Fast ACK; worker executes afterwards |
| Full queue | Block enqueue capacity | Backpressure, never silent drop |
| Stripped header | Proxy drops `X-Slack-Signature` | Request rejected with reason code |

Use mock clocks, mock databases, and controllable executors to test timeouts. Never intentionally slow down production endpoints or flood real workspaces with synthetic payloads.

## 21. Common implementation mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Single URL with JSON-only parser | Interactivity form bodies fail to parse | Split routes or parsers by content type |
| Returning 200 before persisting the event | Process crash loses events | Persist receipt/outbox, then ACK |
| Waiting for business handler before ACK | Slack timeouts, interaction errors, or event retries | Move long work to workers |
| Calling Slack Web API before ACK | Higher latency and outbound API coupling | ACK first, post follow-ups async |
| Not handling `url_verification` | Slack rejects Events API URL | Echo `challenge` in proper JSON |
| Expecting Interactivity to send an Events API challenge | Misdiagnosis | Check actual requests per feature |
| Using wrong environment Signing Secret | Signature mismatch | Map secrets per app/environment |
| Parsing form before signature check | Raw body mutated | Verify raw bytes before parsing |
| Redirecting Request URL | Slack receives unexpected response | Point directly to final HTTPS URL |
| Checking only health endpoint | Slack routes may still be broken | Run challenge and signed smoke tests |
| Omitting `event_id` idempotency | Retries cause duplicates | Enforce unique receipts and outbox |
| Raising timeouts to hide slow handlers | Threads/connections held longer | Measure ACK latency and decouple async |

## 22. Pre-launch Request URL checklist

- [ ] Right Slack app and right environment.
- [ ] Events API, Interactivity, and Slash Commands have distinct URLs or clearly separated routes.
- [ ] Public URL uses HTTPS with a valid certificate.
- [ ] DNS points to the active load balancer/ingress.
- [ ] `POST` hits the exact path without redirects.
- [ ] Proxy preserves raw body and Slack signature headers.
- [ ] Signing Secret matches the app/environment.
- [ ] Events API URL verification echoes `challenge` verbatim.
- [ ] Interactivity and command parsers handle `form-urlencoded`.
- [ ] Request body size and timeouts are bounded.
- [ ] Signature verification runs before parsing and side effects.
- [ ] ACK p95/p99 stays safely below the deadline.
- [ ] Receipt/outbox is persisted before ACK.
- [ ] Event retries are deduplicated by `event_id`.
- [ ] Interactions enforce idempotency per business action.
- [ ] Modal/view responses conform to the interaction protocol.
- [ ] Worker queues enforce capacity limits and backpressure.
- [ ] Proxy logs, application logs, and correlation IDs are in place.
- [ ] Signed payload smoke tests exist on staging.
- [ ] Rollback plan is ready when changing Request URLs.

## 23. Guiding principles

When Slack reports interaction errors or fails to verify a Request URL, trace exactly where the request stops: DNS/TLS, proxy, routing, signature, parser, ACK, or worker. The Events API requires echoing `challenge` during URL verification and ACKing event callbacks on time. Interactivity and slash commands require protocol-compliant responses, typically within roughly 3 seconds; never block ACKs on long business logic.

Enforce request bounds at both proxy and application, preserve raw bytes for signature verification, use environment-matched Signing Secrets, and durably persist receipts/outbox before ACKing. Offload heavy work to workers, deduplicate retries, track ACK p95/p99, and test each Request URL independently. When migrating endpoints, deploy and verify the new URL first, update Slack app settings second, and retain a controlled rollback path.

## 24. Official references

- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [Using HTTP request URLs](https://docs.slack.dev/apis/events-api/using-http-request-urls/)
- [Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Implementing slash commands](https://docs.slack.dev/interactivity/implementing-slash-commands/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
- [Bolt for Java](https://docs.slack.dev/tools/java-slack-sdk/guides/bolt-basics/)
