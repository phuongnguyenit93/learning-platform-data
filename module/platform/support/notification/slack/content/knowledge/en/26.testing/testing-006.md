# Simulating response loss after server acceptance to test duplicate delivery

When a Java/Spring application sends a Slack message, Slack may receive and create the message while the response never reaches the application. For example, Slack processes `chat.postMessage`, and then the TCP connection drops before the client can read the `ok: true` JSON. From the application's perspective, the request simply looks like a timeout or connection error; the application has no idea whether the message appeared in the channel.

If it retries unconditionally, the same notification can be posted twice. This is one of the most important scenarios to simulate when testing delivery reliability: **the server committed the side effect, and the client lost the response**. This article walks through building an HTTP test server that records the request as accepted by Slack and then actively closes the socket, measuring the messages actually accepted, verifying retry policy, and confirming how the application handles the `UNKNOWN` state.

## 1. Understanding the failure boundary: request received but response lost

A Slack Web API send can unfold in this sequence:

1. Worker picks up a notification job and sends an HTTP POST to `chat.postMessage`.
2. Slack receives the request, validates the token, checks the payload, and creates the message in the channel.
3. Slack builds a JSON response containing `ok: true`, `channel`, and `ts`.
4. The network connection closes or the response is lost before the application finishes reading the data.
5. The HTTP client throws a timeout/connection exception even though the Slack side effect already occurred.
6. The retry worker resends the request and Slack may create a second message.

```mermaid
sequenceDiagram
    participant W as Java worker
    participant S as Slack/API test server
    participant C as Channel/message store
    W->>S: POST chat.postMessage (eventId=evt-42)
    S->>C: Create message
    C-->>S: Message recorded
    S--xW: Response lost / socket closed
    W->>W: Outcome UNKNOWN
    Note over W,S: If blindly retried:
    W->>S: Resend POST eventId=evt-42
    S->>C: May create second message
    C-->>S: Duplicate message
    S-->>W: ok=true
```

The crucial point is that the client cannot infer "Slack did not receive the request" merely from not receiving a response. Connection errors before sending a request and errors after the server has received the body have very different meanings, even though some HTTP clients surface them via similar exceptions.

For `SUPPORT_NOTIFICATION_SLACK`, tests must track at least three counts separately:

- **Attempt count:** how many times the application sent a request.
- **Accepted count:** how many side effects the test server recorded as accepted.
- **Confirmed count:** how many times the application received a successful response and recorded `SENT`.

In a response-loss-after-acceptance scenario, `accepted count` can be 1 while `confirmed count` is 0. That discrepancy is the evidence of an unknown delivery state.

## 2. Why a plain mocked 500 response is not enough

A test that merely returns HTTP `500` simulates a server returning an explicit error. It does not necessarily prove a side effect was committed before the failure occurred. If the test server does not record the message prior to failing, the test can miss duplicate risk.

The test needs a simulated commit point:

1. Read the full request body.
2. Write the notification into a message ledger in the test fixture, representing Slack having created the message.
3. After writing the ledger, close the socket without sending an HTTP response.
4. Let the HTTP client observe the connection or timeout error.
5. Assert the ledger still contains the message even though the client received no response.

This ordering matters. If the socket closes before the fixture writes the ledger, the test only simulates an unreceived request. If it returns HTTP 500 after writing the ledger, the client receives an explicit response and may classify it differently from receiving no response.

## 3. Test server model and message ledger

You can use OkHttp `MockWebServer` as a mock HTTP server. A `Dispatcher` reads the request, stores the payload in a ledger, and returns `SocketPolicy.DISCONNECT_AFTER_REQUEST`. This policy closes the connection after the request has been read, before any response is written to the client.

In the test, the ledger represents where Slack stores messages. It is not Slack's real database; it is an observable commit point for reproducing failures occurring after the server receives the request.

Gradle example:

```kotlin
dependencies {
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}
```

Keep the MockWebServer version aligned with the OkHttp version used by your project; if the project uses a version catalog or dependency platform, declare it via the catalog instead of hardcoding versions in multiple places.

An accepted message record in the fixture:

```java
record AcceptedSlackMessage(
    String channel,
    String eventId,
    String payload
) {}
```

`eventId` is a stable business reference generated by the test. It helps identify two messages with the same delivery intent; do not assume Slack deduplicates automatically based on this field.

## 4. Building a server that accepts requests and then closes the connection

The following dispatcher simulates Slack accepting `chat.postMessage`. It writes the request to the ledger before returning a response whose socket policy drops the connection:

```java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

final class AcceptThenDropDispatcher extends Dispatcher {
    private final List<AcceptedSlackMessage> accepted =
        new CopyOnWriteArrayList<>();

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (!"POST".equals(request.getMethod())
            || request.getPath() == null
            || !request.getPath().startsWith("/api/chat.postMessage")) {
            return new MockResponse().setResponseCode(404);
        }

        String payload = request.getBody().readUtf8();
        String channel = readJsonField(payload, "channel");
        String eventId = readEventId(payload);

        // Simulated commit point: server created the message before response loss.
        accepted.add(new AcceptedSlackMessage(channel, eventId, payload));

        // Close socket after request is dispatched, sending no response to client.
        return new MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST);
    }

    List<AcceptedSlackMessage> acceptedMessages() {
        return List.copyOf(accepted);
    }

    private String readJsonField(String json, String field) {
        try {
            return new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(json).path(field).asText();
        } catch (Exception exception) {
            throw new IllegalArgumentException("Invalid test payload", exception);
        }
    }

    private String readEventId(String json) {
        try {
            return new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(json)
                .path("metadata")
                .path("event_payload")
                .path("event_id")
                .asText();
        } catch (Exception exception) {
            throw new IllegalArgumentException("Invalid test payload", exception);
        }
    }
}
```

This snippet is an illustrative fixture. In real tests, inject a shared `ObjectMapper` instead of instantiating one per request, and optionally deserialize into a DTO. The example uses `metadata.event_payload.event_id` to store a correlation reference matching Slack's message metadata structure; if the application does not use message metadata, extract the reference from test content. The fixture's goal is recording the side effect before closing the socket.

## 5. Pointing the Slack HTTP adapter to the test server

Do not let tests call a real Slack workspace. The adapter must allow configuring the base URL in tests so requests target `MockWebServer`.

Minimal client example using Spring `WebClient`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

final class SlackHttpTestClient {
    private final WebClient webClient;
    private final String botToken;

    SlackHttpTestClient(String baseUrl, String botToken) {
        this.webClient = WebClient.builder()
            .baseUrl(baseUrl)
            .build();
        this.botToken = botToken;
    }

    Mono<String> postMessage(String payloadJson) {
        return webClient.post()
            .uri("/api/chat.postMessage")
            .headers(headers -> headers.setBearerAuth(botToken))
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payloadJson)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

In production, the Slack Web API base URL is `https://slack.com/api`; tests swap the base URL with `server.url("/").toString()`. If using the Slack Java SDK `MethodsClient`, provide an HTTP transport whose endpoint is configurable in tests or wrap the SDK behind an adapter interface to test delivery services without altering business code.

Do not place real `botToken` values in tests. Use a dummy string like `xoxb-test-token`; the test server does not validate tokens because this lesson tests the response-loss boundary, not OAuth.

## 6. Verifying the server received the message despite client failure

The first test proves the core scenario: the request is recorded in the ledger, yet the client receives no success response.

```java
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

class SlackResponseLossTest {
    @Test
    void serverAcceptsMessageButClientLosesResponse() throws Exception {
        MockWebServer server = new MockWebServer();
        AcceptThenDropDispatcher dispatcher = new AcceptThenDropDispatcher();
        server.setDispatcher(dispatcher);
        server.start();

        try {
            SlackHttpTestClient client = new SlackHttpTestClient(
                server.url("/").toString(),
                "xoxb-test-token"
            );

            String payload = """
                {"channel":"C_TEST","text":"Disk pressure","metadata":{"event_type":"support_notification","event_payload":{"event_id":"evt-42"}}}
                """;

            assertThrows(RuntimeException.class,
                () -> client.postMessage(payload).block(Duration.ofSeconds(3)));

            assertEquals(1, dispatcher.acceptedMessages().size());
            assertEquals("evt-42", dispatcher.acceptedMessages().get(0).eventId());
        } finally {
            server.shutdown();
        }
    }
}
```

The exact exception type depends on the HTTP connector and Spring/Reactor version; the test only asserts the client did not receive a successful response. You do not need to pin a single exception class if the transport wraps socket failures in multiple ways.

Expected results:

- Client receives a connection/closed-response error.
- Test server ledger contains one `evt-42` message.
- Application must not conclude on its own that Slack did not create the message.

This test is more meaningful than merely mocking `WebClient` to throw an exception, because it proves the side effect occurred prior to response loss.

## 7. Proving blind retries create duplicates

Next, attempt to resend the same payload when the first attempt ended without a response. Because the fixture records each request as a message, two POSTs create two records:

```java
@Test
void blindRetryCanCreateDuplicateMessage() throws Exception {
    MockWebServer server = new MockWebServer();
    AcceptThenDropDispatcher dispatcher = new AcceptThenDropDispatcher();
    server.setDispatcher(dispatcher);
    server.start();

    try {
        SlackHttpTestClient client = new SlackHttpTestClient(
            server.url("/").toString(), "xoxb-test-token");
        String payload = """
            {"channel":"C_TEST","text":"Disk pressure","metadata":{"event_type":"support_notification","event_payload":{"event_id":"evt-42"}}}
            """;

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                client.postMessage(payload).block(Duration.ofSeconds(3));
            } catch (RuntimeException expectedForThisFixture) {
                // Fixture always closes the socket after recording the message.
            }
        }

        assertEquals(2, dispatcher.acceptedMessages().size());
        assertTrue(dispatcher.acceptedMessages().stream()
            .allMatch(message -> "evt-42".equals(message.eventId())));
    } finally {
        server.shutdown();
    }
}
```

This test intentionally simulates an unsafe retry. Both requests carry the same `eventId`, yet the fixture still records two messages because the server has no deduplication mechanism. That is the takeaway: a stable event identifier in the payload helps humans and reconciliation systems spot duplicates, but by itself does not cause Slack to create only one message.

In real tests, do not broadly swallow `RuntimeException` if the test needs to catch unexpected failures. Filter specifically for transport exceptions normalized by your adapter into `DeliveryOutcome.UNKNOWN`, letting programming bugs or payload errors fail the test.

## 8. Simulating delayed responses exceeding read timeout

Not every response loss is a socket reset. Another scenario occurs when the server records the message but holds the response longer than the client's timeout. The client times out while the server may continue and eventually write the response.

With `MockWebServer`, configure a delay on headers or body. The dispatcher still writes to the ledger before returning `MockResponse`:

```java
return new MockResponse()
    .setHeadersDelay(5, TimeUnit.SECONDS)
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody("{\"ok\":true,\"channel\":\"C_TEST\",\"ts\":\"1700000000.000001\"}");
```

Set WebClient's response timeout shorter than 5 seconds in the test. Once the client times out, verify the ledger contains the message. Even if the test client cancels the request upon timeout, the fixture must preserve the record committed before delaying the response. This simulates a server accepting the request but responding slower than the application's deadline.

Maintain two separate tests:

- **Socket reset after accept:** server closes the connection immediately after the commit point.
- **Slow response after accept:** server holds the response past read timeout.

Both cases yield an unknown outcome on the client, yet testing both catches differences in how the HTTP connector handles connection closes versus timeouts.

## 9. Classifying failures before deciding to retry

Not every exception means Slack did not receive the message. The sender should return an internal result reflecting what the application actually knows:

| Outcome | Evidence | Handling direction |
| --- | --- | --- |
| `CONFIRMED_SENT` | Valid response received, Web API `ok: true` with required `channel`/`ts` | Persist `SENT`, store message ID |
| `REJECTED_RATE_LIMIT` | HTTP 429 received with `ratelimited`/`Retry-After` | Schedule retry after Slack's requested timestamp |
| `REJECTED_PERMANENT` | Explicit authentication, scope, channel, or payload rejection | Stop retrying and fix root cause |
| `NOT_SENT` | Evidence that request never left client or never reached server | Retry possible per policy |
| `UNKNOWN` | Request may have reached server but full response was not received | Reconcile or apply intentional duplicate policy |

HTTP clients sometimes do not reveal exactly how many bytes were sent or how far the server progressed. When you cannot prove the request was not accepted, classify conservatively as `UNKNOWN`. Never convert every `WebClientRequestException`, timeout, or connection reset into `NOT_SENT`.

With HTTP 429, the application receives an explicit rate-limit response and must obey `Retry-After`. With a timeout after sending `chat.postMessage`, no confirmation response exists, so the outcome cannot be inferred from the exception alone.

The same failure boundary exists for Incoming Webhooks. A webhook may post the message and prepare to return HTTP `200` with body `ok`, only for the connection to drop before the application reads the response. Retrying the same webhook request can post a second message. Webhooks typically do not return `channel` and `ts` like `chat.postMessage`, giving the application less information for automated reconciliation. Test both adapters if your product supports both Web API and Incoming Webhooks.

For `chat.update`, when the application already knows `channel` and `ts`, resending the same update snapshot usually does not create a new message the way `chat.postMessage` does, yet the publisher must still serialize by message key so stale snapshots do not overwrite newer state. Do not apply one identical retry policy to `postMessage`, Incoming Webhooks, and `update` without considering each API's side effects.

## 10. Persisting the `UNKNOWN` state on notification jobs

The delivery state machine should represent unknown outcomes:

```text
QUEUED -> SENDING -> SENT
                  -> RETRY_WAIT
                  -> FAILED
                  -> UNKNOWN -> RECONCILING
                            -> SENT
                            -> RETRY_WAIT
                            -> MANUAL_REVIEW
```

Meanings:

- `QUEUED`: notification awaiting a worker.
- `SENDING`: worker claimed the job and began sending.
- `SENT`: Slack returned confirmation of success and the application persisted it.
- `RETRY_WAIT`: failure classified as safely retryable or accompanied by retry instructions.
- `FAILED`: permanent failure or exhausted retry budget.
- `UNKNOWN`: request may have created a side effect, but the application received no confirmation response.
- `RECONCILING`: actively reconciling the message or checking delivery evidence.
- `MANUAL_REVIEW`: insufficient evidence to decide automatically without risking duplicates.

Never transition `UNKNOWN` straight back to `QUEUED` simply because a worker lease expired. A new worker must know the previous worker may have sent the request before its process stopped. Lease expiry allows taking over the job, not assuming no side effect occurred.

Attempt table example:

```sql
CREATE TABLE notification_delivery_attempt (
    id UUID PRIMARY KEY,
    notification_id UUID NOT NULL,
    attempt_number INTEGER NOT NULL,
    request_started_at TIMESTAMPTZ NOT NULL,
    request_finished_at TIMESTAMPTZ,
    outcome VARCHAR(32) NOT NULL,
    http_status INTEGER,
    error_code VARCHAR(120),
    slack_channel_id VARCHAR(80),
    slack_message_ts VARCHAR(40),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (notification_id, attempt_number)
);
```

Recording attempts separately aids delivery-history investigation and avoids overwriting prior failure details on new tries. Never store bot tokens, Authorization headers, or full sensitive payloads.

## 11. Testing a no-blind-retry policy

When a notification enters `UNKNOWN`, policy may dictate reconciliation or operator confirmation before resending. Tests must confirm the sender does not automatically issue a second request simply upon catching an exception:

```java
@Test
void ambiguousResponseMovesJobToUnknownWithoutBlindRetry() throws Exception {
    MockWebServer server = new MockWebServer();
    AcceptThenDropDispatcher dispatcher = new AcceptThenDropDispatcher();
    server.setDispatcher(dispatcher);
    server.start();

    try {
        SlackHttpTestClient client = new SlackHttpTestClient(
            server.url("/").toString(), "xoxb-test-token");
        FakeNotificationRepository repository = new FakeNotificationRepository();
        SlackNotificationWorker worker = new SlackNotificationWorker(client, repository);

        worker.deliver(job("evt-42", "C_TEST"));

        assertEquals(NotificationStatus.UNKNOWN,
            repository.find("evt-42").orElseThrow().status());
        assertEquals(1, dispatcher.acceptedMessages().size());
        assertEquals(1, repository.attemptCount("evt-42"));
    } finally {
        server.shutdown();
    }
}
```

`SlackNotificationWorker`, `FakeNotificationRepository`, and `job(...)` are test suite abstractions. The worker must normalize transport errors into `UNKNOWN`, persist the attempt, and avoid repeating `chat.postMessage` within the same processing cycle. If the system adopts an at-least-once policy, write a dedicated test showing duplicates are an accepted possibility and carry identifying metrics/IDs.

## 12. Testing reconciliation and controlled retries

Not every system can automatically determine whether Slack received a message after losing a response. If the application has a reliable reconciliation source within its API/scopes, the worker can check before deciding to retry. Without clear evidence, move to `MANUAL_REVIEW` or apply the business-approved at-least-once policy.

Reconciliation can use signals such as:

- A stable `eventId` reference embedded in message content or metadata for operators to spot.
- `channelId` and send time window to search candidate messages if the app has permission to read channel history.
- Internal event/response logs from Slack if the architecture subscribes to a suitable confirmation source.
- Known incident or thread state if the message updates an existing root message with `ts`.

These signals are not always sufficient to prove uniquely which message belongs to an attempt. For instance, finding identical text in a channel does not guarantee it came from the timed-out attempt. Stable correlation IDs and clear reconciliation rules are required.

If you decide to retry after reconciliation, record the reason and evidence. If the message is not found, eventual consistency or restricted read permissions may still apply; never treat "not found" as absolute proof Slack did not create the message.

## 13. Distinguishing at-least-once and at-most-once strategies

Without idempotency guarantees from the receiving system, applications must pick a trade-off:

| Strategy | How `UNKNOWN` is handled | Pros | Risks |
| --- | --- | --- | --- |
| At-least-once | Retry after backoff/reconciliation | Reduces risk of lost notifications | May create duplicate messages |
| At-most-once | Do not retry when outcome is unknown | Reduces duplicate risk | Message may not have been created and alert is lost |
| Reconcile-first | Hold in `UNKNOWN`, look for evidence before retrying | Balances both risks | Complex, may need read scopes or operators |

No option guarantees exactly-once delivery between an application database and Slack when the two systems do not share a single transaction and the receiving API lacks a strong idempotency contract. A transactional outbox ensures the send intent is persisted durably, but does not by itself solve Slack committing while the response is lost.

For `CRITICAL` alerts, organizations may prefer at-least-once because missing an alert is worse than a duplicate message. For digests or informational updates, reconcile-first or at-most-once may be preferred to avoid noise. This decision should be configurable by severity and notification type, not silently applied identically across everything.

## 14. Using message references to help spot duplicates

When posting a new message via `chat.postMessage`, a successful response returns `channel` and `ts`. If the response is lost, the application lacks `ts` to update that message. You can include a stable reference in the content:

```text
*CRITICAL — payment-api cannot connect to database*
Incident: INC-4821
Notification reference: `evt-42`
Action: check runbook and acknowledge the incident.
```

The reference does not prevent Slack from creating duplicates, but helps on-call engineers recognize two messages belonging to the same notification. It can be placed in Block Kit context or metadata per the active API contract. Never put secrets or personal data into references.

If a message already has `channel` and `ts`, updating the same message with `chat.update` avoids creating a new message per status change. However, on an initial post whose response was lost, `ts` is lost too; you cannot assume a message ID is always available to update. When updating known messages, serialize updates by message key and render the latest snapshot so older content does not overwrite newer state.

Never claim that an `eventId`, `metadata`, or `client_msg_id` field automatically gives Slack-side exactly-once deduplication unless the Slack API contract in use explicitly documents that guarantee. Use these fields for correlation and reconciliation per actual documentation, not as a replacement for the `UNKNOWN` state.

## 15. Testing process crashes after Slack accepts the request

A harder variant occurs when Slack succeeds on the request and the worker process is killed before writing `SENT` to the database. Tests should reproduce the gap between the remote side effect and local commit:

1. Worker claims the job and records attempt `SENDING`.
2. Test server writes the message into the accepted ledger.
3. Fixture blocks the worker right after the server records the ledger.
4. Test simulates the process/worker stopping before updating job state.
5. Lease expires and a new worker takes over.
6. New worker reads the old attempt and sees an unknown outcome.
7. Worker does not blindly resend; moves `UNKNOWN` to reconciliation or manual review per policy.

You can use a `CountDownLatch` in the fake server/worker to control the exact pause point. Avoid long `Thread.sleep()` calls hoping a race condition occurs; barriers/latches make tests deterministic.

Tests must verify:

- The accepted ledger contains exactly one message.
- The local job is not marked `SENT` without a confirmed success response.
- The old attempt is preserved for investigation.
- The new worker does not automatically start a second send attempt when policy requires reconcile-first.
- If at-least-once policy is active, the second attempt is recorded separately and duplicates are measured.

## 16. Essential test scenarios

| Scenario | Test server behavior | Expected application outcome |
| --- | --- | --- |
| Failure before server reads body | Close connection before dispatch/ledger write | `NOT_SENT` if transport proves it; safe retry |
| Server accepts and commits, then resets socket | Write ledger, then `DISCONNECT_AFTER_REQUEST` | `UNKNOWN`; no blind retry under reconcile-first policy |
| Server accepts and commits, slow response | Write ledger, delay headers/body past read timeout | Client timeout; `UNKNOWN` |
| Server accepts and returns full 200 | Write ledger, return JSON `ok: true` | `SENT`, persist channel/ts |
| Server returns 429 | Do not write ledger, return `Retry-After` | `RETRY_WAIT` per header duration |
| Server returns 400 payload error | Do not write ledger | `FAILED` or fix payload; do not retry same request |
| Blind retry after reset | Each request writes ledger then resets | Two accepted messages; test demonstrates duplicate |
| Reconcile before retry | First attempt commits but response lost; reconciliation finds reference | Mark sent/found with evidence, do not create new message |
| Unable to reconcile | First attempt commits without identifying signal | `MANUAL_REVIEW` or explicit at-least-once policy |
| Worker crash before persisting result | Server committed, database still `SENDING` | New worker recognizes ambiguous attempt and does not resend unconditionally |
| Two workers claim same job | Concurrent attempt to send one notification | Lease/claim ensures only one worker sends a new attempt |
| Duplicate job from outbox | Same event replayed | Unique event/job key prevents creating two independent send intents |

## 17. Measuring duplicates and delivery outcomes

In test fixtures, count server-received requests and unique messages by business reference separately:

```java
long acceptedAttempts = dispatcher.acceptedMessages().size();

long distinctEvents = dispatcher.acceptedMessages().stream()
    .map(AcceptedSlackMessage::eventId)
    .distinct()
    .count();

long duplicateAcceptances = acceptedAttempts - distinctEvents;
```

If the same event is accepted twice, `acceptedAttempts = 2`, `distinctEvents = 1`, and `duplicateAcceptances = 1`. This measurement lives in the fixture; production needs equivalent metrics derived from delivery attempts and reconciliation, since Slack's internal database cannot be observed directly.

Useful metrics include:

- Send attempts per notification ID/event ID.
- Confirmed successful responses.
- `UNKNOWN` outcomes by API method and transport cause.
- Duplicates detected via correlation references.
- Jobs reconciled to `SENT`, retried, or sent to manual review.
- Time from `UNKNOWN` to resolution.
- Share of `CRITICAL` notifications stuck in `UNKNOWN` beyond SLA.
- Worker takeovers after lease expiry where the prior attempt had an unknown outcome.

Do not use high-cardinality event IDs or notification IDs directly as labels in standard metrics systems. Put IDs into structured logs/traces, while metrics aggregate by severity, API method, outcome, and service.

## 18. Implementation principles

- Simulate the right order: server reads request, records side effect, and only then closes the socket or delays the response.
- Count attempts, accepted side effects, and confirmed successes separately.
- Never treat timeouts or connection resets as proof Slack did not receive a message.
- Use `UNKNOWN` when a request may have been accepted but the response never reached the client.
- Do not automatically retry `chat.postMessage` in `UNKNOWN` without an explicit duplicate policy.
- Use MockWebServer or a test server with an observable commit point; simply mocking an exception does not prove a side effect happened.
- Test socket resets, delayed responses, HTTP 429, 4xx/5xx errors, and process crashes.
- Use stable event references for correlation; do not assume references provide Slack-side idempotency.
- Choose at-least-once, at-most-once, or reconcile-first according to severity and the impact of duplicates vs. lost alerts.
- Preserve attempt history, outbox, and lease state so recovering workers do not blindly resend duplicates.
- Monitor `UNKNOWN` counts, duplicate rates, reconciliation latency, and unconfirmed critical alerts.

Testing response loss after server acceptance uncovers a class of bugs that ordinary HTTP 500 mocks easily miss: the side effect happened, yet the client has no proof. When test fixtures record the message before dropping the connection, engineering teams can measure the exact consequences of retries, verify the `UNKNOWN` state, and choose the right delivery policy for Java/Spring applications sending to Slack.
