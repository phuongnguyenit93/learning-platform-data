# Testing rate limits, Retry-After, and retry policies

A Slack notification system may run smoothly under normal load and still fail when multiple workers send concurrently, Slack returns HTTP 429, or a request times out after a message may already have been created. Rate-limit and retry testing must prove three things: the application respects Slack's requested wait times, layers do not retry redundantly on top of one another, and delivery state is persisted accurately across errors, restarts, or multiple replicas.

This lesson belongs to the **Testing** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module guides building a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, the Slack SDK, and Block Kit; covering channel or thread routing, token protection, rate-limit handling, retries, delivery failures, and testing. The focus here is building tests for rate limits, `Retry-After`, retry budgets, backoff, timeouts, the SDK, and workers, ensuring alerts are delivered reliably without causing bursts or duplicate messages.

After this lesson, you will be able to:

- Design a test pyramid for the rate limiter, Slack API adapter, and outbox worker.
- Test HTTP 429 and verify no retry occurs before `Retry-After`.
- Distinguish HTTP 200 with `ok:false`, transient errors, permanent errors, and unknown outcomes.
- Use a fake clock and deterministic jitter to test timing without `Thread.sleep`.
- Test retry ownership between the Slack Java SDK and the worker.
- Verify limits by app/workspace/method and channel-level posting rules.
- Test retry budgets, leases, dead-lettering, and the `UNKNOWN` state.
- Use JUnit 5, Mockito, WireMock, and database tests to verify end-to-end behavior.

## 1. What must tests prove?

Rate limiting is not just an `if (status == 429)` branch. A delivery passes through the worker, SDK, HTTP client, proxy, and Slack. If every layer retries on its own, one logical attempt can generate multiple HTTP requests. If a worker retries before `Retry-After`, Slack continues returning 429. If a POST reaches Slack but the response is lost, blind retries can create duplicate messages.

A good test suite must verify:

1. Upon receiving HTTP 429, the system reads `Retry-After` and does not resend before that timestamp.
2. Tokens belonging to the same app in the same workspace share a bucket for the same method.
3. Rate limiting one method does not accidentally block other methods or other workspaces.
4. `chat.postMessage` enforces per-channel pacing and overall workspace limits.
5. Only one layer owns HTTP 429 retries: either the SDK or the worker.
6. HTTP 200 with JSON `ok:false` is classified by Slack error, not treated as a successful delivery.
7. Timeouts after sending a request can produce an `UNKNOWN` state rather than auto-retrying as if the request definitely never reached Slack.
8. Retry budgets, leases, and deadlines prevent infinite retries or concurrent processing by two workers.
9. Errors and states are observable via metrics/logs without exposing tokens or sensitive content.

## 2. Distinguishing types of rate limits to test

Slack Web API typically applies buckets per app, workspace, and method. When a method is rate-limited, Slack returns HTTP 429 with `Retry-After`; all tokens of the same app in that workspace share the wait window for that method. Other methods or other workspaces are not automatically locked.

`chat.postMessage` has Special rules: typically about one message per second per channel alongside a workspace-wide total limit. Incoming Webhooks also have their own pacing. Therefore, tests must verify multiple dimensions:

| Scope | Suggested test key | Behavior to verify |
|---|---|---|
| Regular Web API method | `(appId, workspaceId, method)` | One method getting 429 does not block another method |
| Tokens in the same installation | `(appId, workspaceId, method)` | Bot token and user token of the same app do not create separate buckets |
| Different workspaces | `(appId, workspaceId, method)` | Workspace B can still be called when workspace A gets 429 |
| Per-channel messaging | `(appId, workspaceId, channelId)` | Two messages to the same channel are spaced per policy |
| Workspace message total | `(appId, workspaceId, chat.postMessage)` | Multiple channels do not exceed the overall budget |
| Incoming Webhook | Webhook installation/destination | Retries and rate limits are governed separately per webhook config |

Do not write tests relying on an unpublished burst limit from Slack. Use a configurable internal policy, then test that the application adheres to that policy. Published tiers are baselines, not guarantees that Slack will accept arbitrary bursts.

## 3. Test pyramid for Slack delivery

You do not need to call real Slack in every test. Most behavior can be verified with unit tests and a fake clock; only select integration tests require a mock HTTP server or sandbox workspace.

| Test layer | Tools | What to prove |
|---|---|---|
| Unit | JUnit 5, AssertJ, Mockito | Error classification, `Retry-After` parsing, backoff, jitter, retry budget, and state transitions |
| Component | Spring Boot Test, fake repositories, fake clock | Worker, outbox, lease, rate-limit store, and transactions coordinate properly |
| HTTP contract | WireMock or MockWebServer | Request method/path/headers/body, 429 responses, `Retry-After`, `ok:false`, timeouts, and 5xx |
| Database integration | Testcontainers PostgreSQL/Redis | Unique constraints, atomic updates, concurrent claims, and shared limiters |
| SDK contract | Pinned Slack Java SDK version + local stub server if endpoint config supports it | SDK retries or rejects 429 accurately per configuration |
| Sandbox smoke | Test Slack workspace | Scopes, membership, real rate limits, and response format on Slack |

Unit tests are fast and deterministic, so they should cover most branches. HTTP contract tests verify the adapter interprets responses accurately. Sandbox workspaces are reserved for differences mocks cannot reproduce—never for heavy load or rate-limit storms on production.

## 4. Building a fake clock to test timing

Do not use `Thread.sleep(5_000)` to wait for `Retry-After`. Such tests are slow and become flaky under high CI load. Inject `java.time.Clock` into the retry planner, limiter, and worker so tests control time deterministically.

Simple fake clock example:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial) {
        this(new AtomicReference<>(initial), ZoneOffset.UTC);
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    public void advance(Duration duration) {
        current.updateAndGet(instant -> instant.plus(duration));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

Tests can set an initial timestamp, run the worker, assert the job is not yet due, then call `clock.advance(Duration.ofSeconds(30))` and run the worker again. No real waiting is required.

For jitter, inject a random interface or `LongUnaryOperator` so tests supply a fixed value. Production uses a random generator; tests use known values. This verifies precisely that jitter never makes a retry occur earlier than `Retry-After`.

## 5. Classifying responses before scheduling retries

A Slack API response has two result layers:

- HTTP transport: status code, headers, timeout, and connection errors.
- Slack API body: `ok` and `error` fields.

HTTP 200 does not imply the operation succeeded. For instance, `chat.postMessage` can return HTTP 200 with `ok:false` and `error=not_in_channel`. Tests must verify both layers.

| Scenario | Classification | Expected test behavior |
|---|---|---|
| HTTP 200, `ok:true`, with `channel` and `ts` | `SENT` | Persist result and do not retry |
| HTTP 200, `ok:false`, `missing_scope` | Permanent/configuration failure | Do not retry continuously |
| HTTP 200, `ok:false`, `not_in_channel` | Route/membership failure | Do not retry until root cause is fixed |
| HTTP 429, with `Retry-After` | `RATE_LIMITED` | Persist `next_attempt_at` per header |
| Connect failure before sending request | Transient, if proven request was not sent | Bounded retry with backoff |
| Read timeout after sending body | `UNKNOWN` | Do not immediately replay message |
| HTTP 5xx from `chat.postMessage` | Potentially `UNKNOWN` | Reconcile before retrying if uncertain whether Slack processed it |
| Invalid payload or invalid channel | Permanent | Dead-letter or require data fix |

Never write a single `catch (Exception) { retry(); }` for all errors. Error classification is part of the contract and must be tested separately.

## 6. Parsing Retry-After safely

Slack returns HTTP 429 with a `Retry-After` header representing the number of seconds to wait before calling the rate-limited method again. Workers must wait at least this duration. If the header is missing or invalid, use a configured conservative fallback and record a metric; never retry immediately.

Parser example:

```java
import java.time.Duration;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Duration parseSeconds(
            String headerValue,
            Duration fallback) {

        if (headerValue == null || headerValue.isBlank()) {
            return fallback;
        }

        try {
            long seconds = Long.parseLong(headerValue.trim());
            if (seconds < 0) {
                return fallback;
            }
            return Duration.ofSeconds(seconds);
        } catch (NumberFormatException invalid) {
            return fallback;
        } catch (ArithmeticException overflow) {
            return fallback;
        }
    }
}
```

Do not clamp a valid `Retry-After` down to a smaller maximum, because doing so could cause the worker to send earlier than Slack specified. If the wait duration exceeds the system's operational limit, transition the job to a long-wait or manual-review state; do not shorten the wait. In production code, also return statuses like `HEADER_MISSING` or `HEADER_INVALID` so metrics distinguish fallback from valid headers.

Parser tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private static final Duration FALLBACK = Duration.ofSeconds(60);

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "1, 1",
        "30, 30",
        " 45 , 45"
    })
    void parsesSeconds(String header, long expectedSeconds) {
        assertEquals(Duration.ofSeconds(expectedSeconds),
                RetryAfterParser.parseSeconds(header, FALLBACK));
    }

    @Test
    void usesFallbackForMissingOrInvalidHeader() {
        assertEquals(FALLBACK,
                RetryAfterParser.parseSeconds(null, FALLBACK));
        assertEquals(FALLBACK,
                RetryAfterParser.parseSeconds("soon", FALLBACK));
        assertEquals(FALLBACK,
                RetryAfterParser.parseSeconds("-5", FALLBACK));
    }
}
```

Tests should cover lowercase/uppercase headers when reading from the HTTP library, empty values, negative numbers, non-numeric strings, and numbers exceeding representation limits. HTTP header names are case-insensitive; use the HTTP client's header API instead of manual string comparison on header names.

## 7. Verifying retry delays and jitter

For safely retryable transient errors, exponential backoff with full jitter helps prevent multiple workers from retrying simultaneously:

\[
delay_n = U(0, \min(cap, base \times 2^{n-1}))
\]

For HTTP 429, `Retry-After` is the minimum wait. Jitter is only added on top:

\[
delay_{429} = retryAfter + U(0, jitterWindow)
\]

Policy example with an injected random source:

```java
import java.time.Duration;
import java.util.function.LongUnaryOperator;

public final class RetryDelayPolicy {
    private final LongUnaryOperator randomInclusive;

    public RetryDelayPolicy(LongUnaryOperator randomInclusive) {
        this.randomInclusive = randomInclusive;
    }

    public Duration afterRateLimit(
            Duration retryAfter,
            Duration jitterWindow) {
        long maxJitter = Math.max(0, jitterWindow.toMillis());
        long jitter = randomInclusive.applyAsLong(maxJitter);
        if (jitter < 0 || jitter > maxJitter) {
            throw new IllegalStateException("Random source returned an invalid value");
        }
        return retryAfter.plusMillis(jitter);
    }
}
```

Tests can inject `max -> max` for maximum jitter or `max -> 0` for zero jitter. For all values, the key assertion is:

```java
assertTrue(actualDelay.compareTo(retryAfter) >= 0);
```

Do not apply full jitter starting from 0 for HTTP 429 because the result could be smaller than `Retry-After`. If Slack asks to wait 30 seconds, retrying after 5 seconds is wrong even if the application's exponential backoff calculates 5 seconds.

## 8. Testing the retry planner with a fake clock

The retry planner should compute `next_attempt_at` from the current time, `Retry-After`, or backoff. It should not call Slack itself or sleep on the thread.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class RetryPlanner {
    private final Clock clock;
    private final RetryDelayPolicy delayPolicy;

    public RetryPlanner(Clock clock, RetryDelayPolicy delayPolicy) {
        this.clock = clock;
        this.delayPolicy = delayPolicy;
    }

    public Instant nextAfterRateLimit(
            Duration retryAfter,
            Duration jitterWindow) {
        return clock.instant().plus(
                delayPolicy.afterRateLimit(retryAfter, jitterWindow));
    }
}
```

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryPlannerTest {
    @Test
    void neverSchedulesRateLimitRetryBeforeRetryAfter() {
        MutableClock clock = new MutableClock(
                Instant.parse("2026-12-13T10:00:00Z"));
        RetryDelayPolicy delay = new RetryDelayPolicy(max -> 0);
        RetryPlanner planner = new RetryPlanner(clock, delay);

        Instant next = planner.nextAfterRateLimit(
                Duration.ofSeconds(30), Duration.ofSeconds(5));

        assertEquals(Instant.parse("2026-12-13T10:00:30Z"), next);
    }
}
```

Add a test with maximum jitter to verify the timestamp is pushed later, never earlier. Test the exact `next_attempt_at` boundary: before that timestamp the worker does not claim the job; at or after that timestamp the worker can claim it if lease and budget allow.

## 9. Testing rate-limit keys and bucket isolation

Do not lump every request of an app into one bucket. Use keys with full context:

```java
public record MethodRateLimitKey(
        String appId,
        String workspaceId,
        String methodName) {
}

public record MessageRateLimitKey(
        String appId,
        String workspaceId,
        String channelId) {
}
```

Important tests:

- Two different tokens belonging to the same app/workspace/method must see the same `blockedUntil`.
- The same app and workspace with a different method must not be blocked by the rate-limited method's key.
- The same app and method in a different workspace have separate buckets.
- Two different channels have separate message-sending buckets.
- Per-channel buckets must still respect the workspace-wide total budget if the application enforces one.

Key equality unit test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import org.junit.jupiter.api.Test;

class RateLimitKeyTest {
    @Test
    void tokensDoNotCreateSeparateMethodBuckets() {
        MethodRateLimitKey first = new MethodRateLimitKey(
                "A123", "T_ACME", "conversations.history");
        MethodRateLimitKey second = new MethodRateLimitKey(
                "A123", "T_ACME", "conversations.history");

        assertEquals(first, second);
    }

    @Test
    void methodAndWorkspaceHaveIndependentBuckets() {
        MethodRateLimitKey history = new MethodRateLimitKey(
                "A123", "T_ACME", "conversations.history");
        MethodRateLimitKey users = new MethodRateLimitKey(
                "A123", "T_ACME", "users.list");
        MethodRateLimitKey otherWorkspace = new MethodRateLimitKey(
                "A123", "T_BETA", "conversations.history");

        assertNotEquals(history, users);
        assertNotEquals(history, otherWorkspace);
    }
}
```

Key equality is only the first step. Component tests need a real rate-limit store or a fake with atomic behavior to prove multiple workers reading/writing the same bucket do not exceed limits.

## 10. Testing atomic rate-limit stores with multiple workers

If the app runs multiple replicas, a per-JVM `ConcurrentHashMap` is insufficient. Replicas must share Redis/database or a coordination service. Updating `blockedUntil` must be atomic; if two workers receive 429 concurrently, a longer wait timestamp must not be overwritten by a shorter one.

Invariant to test:

\[
blockedUntil_{new} = \max(blockedUntil_{current}, now + retryAfter)
\]

For example, two workers receive `Retry-After` of 30 seconds and 60 seconds nearly simultaneously. The resulting bucket must block for at least 60 seconds. Concurrency tests should use a barrier so both transactions start together, then verify the final stored value.

With Redis, use Testcontainers to run real Redis and verify Lua scripts or atomic operations. With PostgreSQL, use `INSERT ... ON CONFLICT DO UPDATE` with `GREATEST(existing.blocked_until, excluded.blocked_until)` or row locks. Never test distributed coordination solely with two independent limiter objects in the same JVM.

## 11. Testing the outbox state machine

Workers/outboxes typically have states such as `PENDING`, `PROCESSING`, `RETRY`, `SENT`, `DEAD`, and `UNKNOWN`. Tests must verify both states and retry timestamps.

| Send result | Post-processing state | Next condition |
|---|---|---|
| Slack returns `ok:true` | `SENT` | Store channel and `ts`; do not retry |
| HTTP 429 | `RETRY` | `next_attempt_at` no earlier than `Retry-After` |
| Connect failure before sending request | `RETRY` | Bounded backoff |
| Scope/channel/payload error | `DEAD` or fix-required state | Do not auto-retry continuously |
| Timeout after sending body | `UNKNOWN` | Reconcile before redelivery |
| Exceeded max attempts or max age | `DEAD`/manual review | Do not reclaim as a normal job |
| Lease expired when worker died | Reclaimable via lock token | Old worker cannot overwrite new worker's outcome |

A test should verify that `SENT` is terminal for the same delivery, `DEAD` never transitions back to `PENDING` on its own, and `UNKNOWN` is not treated as a normal `RETRY` by pollers. If manual replay exists, replay must create an audit record and adhere to idempotency.

## 12. Testing HTTP 429 with WireMock

HTTP contract tests should spin up a mock server returning 429, the `Retry-After` header, and a Slack-API-shaped response body. Then verify the adapter returns `RATE_LIMITED` and the worker persists the retry timestamp.

WireMock stub example:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

stubFor(post(urlEqualTo("/api/chat.postMessage"))
        .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "7")
                .withHeader("Content-Type", "application/json")
                .withBody("{\"ok\":false,\"error\":\"ratelimited\"}")));
```

In tests, configure the adapter or HTTP client to call WireMock's base URL. How endpoints are overridden depends on the pinned Slack Java SDK version and transport; do not assume every version exposes the same setter. If the SDK adapter does not support a custom endpoint, unit-test `SlackMessagePort` with mocks and test HTTP transport separately via an adapter with an injectable base URL.

Test flow:

1. Fake clock at `10:00:00`.
2. Worker claims a delivery and calls `chat.postMessage`.
3. WireMock returns 429 with `Retry-After: 7`.
4. Verify outbox is in `RETRY` and `next_attempt_at >= 10:00:07`.
5. Run worker again at `10:00:06`; job is not claimed and WireMock still has received only one request.
6. Run worker at `10:00:07`; next stubbed response returns `ok:true`.
7. Verify job becomes `SENT` and total request count equals two.

Do not use `Thread.sleep(7_000)` to perform steps 5–6. Advance the fake clock and invoke the scheduler/worker directly so tests stay fast and deterministic.

## 13. Testing HTTP 200 with `ok:false`

The Slack Web API can return HTTP 200 with a body containing `ok:false`. Tests must ensure the sender does not mark `SENT` based solely on status code.

Body example:

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

Test cases:

| Body/error | Expected result |
|---|---|
| `ok=true`, with `channel` and `ts` | `SENT` |
| `ok=false`, `missing_scope` | Permanent/configuration failure |
| `ok=false`, `not_in_channel` | Permanent until bot is added to the channel |
| `ok=false`, `channel_not_found` | Permanent/route failure; no blind retry |
| `ok=false`, `invalid_auth` | Mark installation as needing reauthorization |
| Unparseable body | Protocol error; classify by whether request may have been processed, do not assume unsent |

Tests must also verify the error code is stored in the delivery record and metrics, while tokens, sensitive response bodies, or full payloads are not logged.

## 14. Testing timeouts and the UNKNOWN outcome

A POST to `chat.postMessage` has side effects. If the client sends the request body and then encounters a read timeout, Slack may have created the message while the response never reached the application. Never write tests assuming every timeout is safe to retry.

Create two separate tests:

- **Connect failure before sending:** transport proves the request was not sent; worker can schedule a retry with backoff.
- **Read timeout after sending:** mock server records the request and then delays the response until the client times out; delivery must become `UNKNOWN` or a state requiring reconciliation.

For example, the mock server can accept the request and withhold the response past timeout. After the test, assert request count is one, state is not `SENT`, and the worker does not issue a second request on the next poll. Reconciliation or an operational workflow decides whether to mark `SENT` or schedule a retry once evidence is available.

HTTP 5xx also requires caution on message-creating POSTs. If it is unknown whether Slack processed the request, use `UNKNOWN`. For side-effect-free read APIs, retrying 5xx is generally safer, though still subject to budgets and backoff.

## 15. Testing retry budgets and max delivery age

Retry budgets cap resources spent on a single delivery. Test separately:

- `max_delivery_attempts`: maximum worker dispatches.
- `max_delivery_age`: maximum age of a delivery.
- `max_sdk_wait`: maximum time a future may wait in the SDK queue.
- `connect_timeout`, `read_timeout`, and overall call deadline.
- `lease_duration` and heartbeat.

Budget test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class RetryBudgetTest {
    @Test
    void stopsSchedulingWhenAttemptLimitIsReached() {
        RetryBudget budget = new RetryBudget(3, Duration.ofMinutes(10));

        assertTrue(budget.canRetry(1, Duration.ofMinutes(1)));
        assertTrue(budget.canRetry(2, Duration.ofMinutes(2)));
        assertFalse(budget.canRetry(3, Duration.ofMinutes(3)));
    }

    @Test
    void stopsSchedulingWhenDeliveryIsTooOld() {
        RetryBudget budget = new RetryBudget(10, Duration.ofMinutes(10));

        assertFalse(budget.canRetry(2, Duration.ofMinutes(11)));
    }
}
```

`RetryBudget` is an illustrative domain policy; in real code, clarify whether attempt number represents completed attempts or the upcoming attempt. Avoid off-by-one bugs causing more attempts than configured. Test boundaries at `max_attempts - 1`, `max_attempts`, and exact `max_delivery_age`.

## 16. Testing leases and concurrent worker claims

With multiple workers, a delivery may have only one valid lease owner at a time. Component tests with PostgreSQL should launch two concurrent worker transactions:

1. Both look for due `PENDING` or `RETRY` jobs.
2. Both attempt to claim using `FOR UPDATE SKIP LOCKED` or an atomic claim statement.
3. Only one worker receives the row and a new lock token.
4. The other worker must not send a request.
5. If the lease expires, a new worker can reclaim per recovery rules.
6. The old worker using the stale lock token cannot write `SENT` or `RETRY` onto a row now owned by the new worker.

This test requires a real database via Testcontainers; mocked repositories cannot prove row locking and transaction isolation.

If the SDK holds the request in an internal queue during 429, the lease must be long enough or heartbeated while the future is pending. If the worker owns 429, the worker can persist `next_attempt_at`, release the lease, and finish the current dispatch. Tests must prove no second worker claims the same job while the SDK might still send the request.

## 17. Testing Slack Java SDK retry ownership

`AsyncMethodsClient` has built-in queueing/rate-limit mechanisms. By default, the SDK can automatically reschedule requests after HTTP 429 based on `Retry-After`. When `rejectRateLimitedCalls=true` is enabled, the SDK returns the rate-limit error to the application so the worker handles it.

Pick one mode and write corresponding tests:

| Mode | Configuration | Assertion |
|---|---|---|
| SDK owns 429 | `rejectRateLimitedCalls=false` | Worker does not create a new retry job for each internal 429; one logical dispatch awaits future completion |
| Worker owns 429 | `rejectRateLimitedCalls=true` | Future returns 429 error; worker saves `Retry-After`, releases lease, and schedules durable retry |

Example configuration where the worker owns 429:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

AsyncMethodsClient methods = Slack.getInstance(config)
        .methodsAsync(botToken);
```

Run contract tests against the pinned SDK version. Use a local stub server or HTTP transport test to return 429 multiple times followed by success; count HTTP requests, worker dispatches, and outbox attempts separately. Do not assume HTTP request count always equals `delivery_attempt`.

If the SDK owns 429, tests must set deadlines and leases so the worker does not mark a job stale while the SDK is still waiting. If the worker owns 429, tests must confirm the SDK does not silently retry the same response underneath. Never let the SDK, worker, HTTP client, and service mesh all replay a POST without a total budget.

## 18. Testing distributed limiters and clock skew

Distributed rate-limit stores must be tested for multi-replica scenarios:

- Replica A receives 429 and writes `blockedUntil`.
- Replica B preparing to call the same method/workspace sees the blocked state.
- A late update with a shorter delay must not overwrite a longer block timestamp.
- Other workspaces remain unblocked.
- Once the block expires, one worker is permitted to claim the next slot via an atomic operation.
- If node clocks drift, use Redis/server time or a consistent clock strategy; do not let individual JVMs compute conflicting retry times independently.

Clock-skew tests can simulate two workers with different clocks and prove the store uses server-side time or normalized instant comparisons. If using Redis TTLs, check both key expiry and the stored `blockedUntil` value; never test only an in-memory local cache.

## 19. Testing retries for Incoming Webhooks and Web API

Incoming Webhooks and Web API are both outbound HTTP, but have distinct adapters, credentials, and response formats. Do not share the same response parser for both when their contracts differ.

| Item | Web API | Incoming Webhook |
|---|---|---|
| Credential | Bot/user token in Authorization header | Secret Webhook URL |
| Endpoint | Method-specific API endpoint | URL issued for the webhook |
| Success response | JSON typically with `ok:true`, channel, and timestamp per method | Typically HTTP 200 with body `ok` |
| Rate limit | Per method/workspace and Special limits | Webhook-specific pacing; handle 429 if Slack returns it |
| Retry after timeout | Can create duplicate messages | Can create duplicate messages |
| Routing | Channel/conversation ID in request | Channel bound to webhook configuration |

Webhook tests must confirm the URL is never logged, never appears in exception messages, and is never sent to untrusted hosts. For both adapters, timeouts after sending a request must be treated as unknown outcomes unless proven otherwise.

## 20. Testing that the scheduler never retries early

Worker queries typically include conditions such as `next_attempt_at <= now()` and status `RETRY`. Test the scheduler with a fake clock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

@Test
void doesNotClaimDeliveryBeforeNextAttemptAt() {
    Instant retryAt = Instant.parse("2026-12-13T10:00:30Z");
    MutableClock clock = new MutableClock(
            Instant.parse("2026-12-13T10:00:29Z"));

    outbox.scheduleRetry(deliveryId, retryAt);

    assertTrue(worker.pollOnce().isEmpty());
    clock.advance(Duration.ofSeconds(1));
    assertEquals(1, worker.pollOnce().size());
}
```

The example uses `outbox` and `worker` test fixtures; in integration tests, the repository must execute real queries against the database. Check the exact boundary at retry time to avoid `<` instead of `<=` when policy expects due jobs to be claimed immediately.

## 21. Testing metrics and logging

Observability also needs assertions to prevent hidden retries. Track separately:

| Metric | Meaning |
|---|---|
| `slack_delivery_attempt_total` | Number of logical worker dispatches |
| `slack_http_request_total` | Actual HTTP requests by method/status |
| `slack_rate_limit_total` | Number of 429 responses by app/workspace/method |
| `slack_retry_scheduled_total` | Number of retries scheduled by the worker |
| `slack_sdk_rate_limit_retry_total` | Number of internal SDK rate-limit retries if measurable |
| `slack_delivery_unknown_total` | Number of deliveries awaiting reconciliation |
| `slack_delivery_age_seconds` | Delivery age from creation to final outcome |
| `slack_rate_limit_block_seconds` | Duration a bucket stays blocked |

Do not use tokens, user IDs, channel IDs, or event IDs as high-cardinality metric labels. Use method, status class, error category, and environment. Detailed IDs belong in sanitized logs/traces.

Log tests must confirm outputs contain no `xoxb-`, `xoxp-`, webhook URLs, refresh tokens, or full payloads. Recording `event_id`, delivery ID, attempt, and error category suffices for debugging without exposing credentials.

## 22. Comprehensive test matrix

| # | Scenario | Required outcome |
|---:|---|---|
| 1 | HTTP 429, `Retry-After: 30` | `next_attempt_at` no earlier than 30 seconds |
| 2 | HTTP 429, missing header | Use conservative fallback, metric reports missing header |
| 3 | HTTP 429, malformed header | Do not retry immediately; fallback and invalid-header metric |
| 4 | HTTP 429, header larger than operational limit | Wait full duration or route to manual review; do not shorten |
| 5 | HTTP 200, `ok:true` | `SENT`, store `channel` and `ts` |
| 6 | HTTP 200, `ok:false` | Classify error, do not mark `SENT` |
| 7 | Connect failure before request body | Bounded retry if proven unsent |
| 8 | Read timeout after request body | `UNKNOWN`, no blind retry |
| 9 | HTTP 5xx for message POST | Reconcile when outcome is unclear |
| 10 | Two tokens for same app/workspace/method | Share rate-limit bucket |
| 11 | Different method in same workspace | Not mistakenly blocked |
| 12 | Same method in different workspace | Independent bucket |
| 13 | Two workers both receive 429 | `blockedUntil` equals maximum timestamp |
| 14 | Worker polls before `next_attempt_at` | Does not claim job |
| 15 | Worker polls at exact `next_attempt_at` | Can claim once |
| 16 | Two workers claim same delivery | Only one valid lease owner |
| 17 | Old lease expires, new worker claims | Old worker cannot overwrite result |
| 18 | SDK owns 429 | Worker does not create duplicate retry jobs |
| 19 | Worker owns 429 | SDK rejects, worker persists retry schedule |
| 20 | Exhausted max attempts/max age | Transition to `DEAD` or manual review |
| 21 | Incoming Webhook timeout | Do not assume retry is safe |
| 22 | Metrics/logging | No leaked tokens or webhook URLs |
| 23 | Multiple replicas using shared limiter | Do not exceed internal policy |
| 24 | Rate-limit bucket expires | Subsequent request is paced properly |

## 23. Sandbox testing with real Slack

After unit and integration tests, run a smoke test in a sandbox workspace:

1. Install the app with the right scopes and add the bot to a test channel.
2. Send a simple message via `chat.postMessage` and record `channel`/`ts`.
3. Call a paginated read method to confirm token and scopes.
4. Send a small, paced batch to the test channel to confirm the limiter operates smoothly.
5. Inspect response headers/status, metrics, and logs.
6. Verify the app does not emit large bursts or affect real channels.

Never intentionally fire thousands of requests to force Slack to return 429 in production. HTTP 429 should be simulated with WireMock or a controlled sandbox. The sandbox workspace only confirms real integration—it is not a rate-limit benchmarking tool.

## 24. Common testing mistakes

**Using `Thread.sleep` in unit tests.** Slow and flaky; inject a fake clock and invoke the worker directly.

**Asserting only HTTP status.** Slack can return HTTP 200 with `ok:false`; inspect the response body.

**Counting only worker attempts.** The SDK or proxy may retry internally; measure HTTP attempts separately.

**Retrying before `Retry-After`.** Assertions must compare actual send timestamps against the timestamp Slack allowed.

**Clamping `Retry-After` to a retry cap.** Internal caps must never trigger a retry earlier than the header specifies.

**Mocking the entire repository and claiming concurrency is tested.** Use real PostgreSQL/Redis in component tests for locks and atomic updates.

**Retrying every timeout.** For message-creating POSTs, timeouts after sending the body may have created the message; use `UNKNOWN` and reconciliation.

**Letting both SDK and worker retry 429.** Pick one owner and test actual HTTP request counts.

**Using a production workspace to test a rate-limit storm.** Use a mock server or controlled sandbox.

**Logging tokens for debugging.** Test log redaction and log only needed IDs/error categories.

## References

- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack Java SDK: Async Web API client](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [WireMock: Stubbing](https://wiremock.org/docs/stubbing/)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Java: `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html)

## Conclusion

Rate-limit and retry testing must verify timing, request counts, and delivery state across all layers. Use a fake clock to prove workers never send before `Retry-After`, test buckets by app/workspace/method and per channel for messages, and distinguish `ok:false`, permanent errors, and unknown outcomes. Clearly designate either the SDK or the worker as the owner of 429 retries; test leases, retry budgets, atomic limiters, and the outbox against an appropriate database. For side-effecting POSTs, timeouts after sending a request must be reconciled before retrying. Such a test suite keeps alert delivery controlled, prevents bursts, and reduces duplicate message risk.
