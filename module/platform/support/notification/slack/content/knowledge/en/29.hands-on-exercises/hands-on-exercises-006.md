# Building a Spring Boot Sender with Outbox, Retries, Deduplication, and Rate Limiting

In this hands-on exercise, you will build a Slack notification sender service using Java/Spring Boot. The service receives a business event, creates a delivery record in the same transaction as the business change, and uses a background worker to send via the Slack Web API. The worker must prevent duplicate deliveries, stop two instances from sending the same job concurrently, retry transient errors on a durable schedule, and honor HTTP 429 along with the `Retry-After` header.

The `SUPPORT_NOTIFICATION_SLACK` module covers Incoming Webhooks, Web API, Slack SDK, and Block Kit; this exercise selects the `chat.postMessage` Web API as the primary transport because its response provides `ok`, `channel`, and `ts`, making result persistence and reconciliation straightforward. Incoming Webhooks can be added as an extension once the core requirements are complete.

## 1. Expected Outcomes

When complete, the system must execute the following flow:

1. Receive a business event requesting a notification.
2. Create the notification and delivery inside a database transaction with a stable idempotency key.
3. Have a worker atomically claim the delivery so only one worker owns the job at a time.
4. Check the rate-limit bucket before calling Slack.
5. Send via the Web API and distinguish HTTP status from the JSON `ok` field.
6. On transient failures, store `next_attempt_at` to retry later; do not hold worker threads with `sleep`.
7. On HTTP 429, read `Retry-After`, update the bucket, and do not send requests earlier than Slack permits.
8. On a timeout after the request may have been sent, record `UNKNOWN` for reconciliation before replaying.
9. Persist attempt history, message references, and metrics sufficient for investigation.

**Expected deliverable:** a Spring Boot application runnable locally and in tests that can process the same event multiple times without creating extra deliveries, run multiple workers without double-claiming, simulate Slack 429/5xx/timeouts, and prove retries are scheduled accurately.

## 2. Business Context and Rules

Suppose the support system transitions an incident to `OPEN`. The application needs to send an alert to the operations Slack channel of the corresponding installation. One incident must create only one `opened` notification per destination. If the event is redelivered, the existing delivery must be reused.

If the same notification needs to be sent to two valid destinations, the system creates two separate deliveries. Retries of a delivery retain the same `delivery_id` and idempotency key; they never create a new delivery.

Mandatory rules:

- Each delivery belongs to a specific tenant, installation, and destination.
- The channel ID is resolved from verified configuration; never accept an arbitrary channel ID from a public payload.
- The bot token is resolved per installation from a secret store or test secret provider.
- Never write tokens, `Authorization` headers, or webhook URLs to logs.
- Never call Slack inside the transaction updating the incident or outbox.
- Never mark `ACCEPTED` solely because the HTTP status is 200; for the Web API, check `ok=true`.
- Never blindly retry a timed-out attempt that may have already created a message.
- Never hardcode a single Slack quota across all methods or workspaces; use responses and configurable policies.

## 3. Target Architecture

Separate event ingestion, delivery persistence, worker execution, and transport:

~~~mermaid
flowchart TD
    A[Business event] --> B[Incident service]
    B --> C[(Database transaction)]
    C --> D[Incident update]
    C --> E[Slack delivery outbox]
    E --> F[Worker scheduler]
    F --> G[Atomic claim and lease]
    G --> H[Rate limiter]
    H -->|Permit| I[Slack Web API adapter]
    H -->|Blocked| J[Schedule next attempt]
    I --> K{Slack result}
    K -->|ok true| L[Store channel and ts]
    K -->|429| M[Update bucket and retry time]
    K -->|5xx or safe transient| N[Backoff and retry]
    K -->|Timeout after send| O[UNKNOWN and reconciliation]
    K -->|Permanent API error| P[FAILED or reauthorization]
    L --> Q[(Attempt history and metrics)]
    M --> Q
    N --> Q
    O --> Q
    P --> Q
~~~

Components:

| Component | Responsibility |
|---|---|
| `IncidentService` | Updates business state and creates the delivery in one transaction |
| `DeliveryRepository` | Idempotent insert, claim, lease renewal, and status updates |
| `DeliveryWorker` | Orchestrates claiming, rate limiting, sending, and result handling |
| `SlackTransport` | Calls the Slack Web API; does not decide retry policy |
| `SlackRateLimiter` | Controls requests by bucket and Slack-permitted cooldown time |
| `RetryPolicy` | Error classification, backoff, jitter, retry budget, and deadline |
| `AttemptRepository` | Records every send attempt and outcome |
| `SlackMetrics` | Records requests, retries, 429s, backlog, and delivery outcomes |

Do not let controllers call Slack directly. Controllers only accept business requests; workers handle delivery.

## 4. Preparing the Spring Boot Project

Create a Java 17+ project with a Spring Boot version aligned with your platform. Add the required dependencies:

- Spring Web to receive business events or trigger APIs.
- Spring JDBC or Spring Data JDBC/JPA to persist incidents, outbox rows, and attempts.
- Bean Validation to validate configuration and requests.
- Spring Boot Actuator and Micrometer for observability.
- PostgreSQL driver for the database.
- Java Slack SDK artifact `slack-api-client` for the Web API; pin the version centrally and inspect the dependency tree.
- JUnit 5, Mockito, and Spring Boot Test.
- Testcontainers for PostgreSQL tests; WireMock or `MockWebServer` to stub Slack HTTP responses.

Only add Bolt or Socket Mode if extending the exercise to receive events or actions from Slack. Sending notifications here does not require starting Socket Mode.

Suggested package layout:

~~~text
src/main/java/com/example/notification/slack/
  config/
    SlackProperties.java
    SlackClientConfiguration.java
  incident/
    IncidentService.java
  delivery/
    SlackDelivery.java
    DeliveryRepository.java
    DeliveryWorker.java
    RetryPolicy.java
    DeliveryState.java
  rate/
    SlackRateLimiter.java
    RateLimitStore.java
  transport/
    SlackTransport.java
    SlackWebApiTransport.java
    SlackCallResult.java
  observability/
    SlackMetrics.java
~~~

Package names can be adjusted to fit your project. Keep clear boundaries between business logic, persistence, transport, and retries so each layer can be tested independently.

## 5. Defining Delivery States

Minimum required states:

| Status | Meaning |
|---|---|
| `PENDING` | Delivery recorded, not yet claimed |
| `IN_FLIGHT` | Worker has claimed and is processing |
| `RETRY_WAIT` | Waiting until `next_attempt_at` |
| `ACCEPTED` | Slack confirmed the method succeeded (`ok=true`) |
| `UNKNOWN` | Request may have reached Slack, but the application lost the result |
| `FAILED_PERMANENT` | Error requiring payload, credential, scope, or destination fixes |
| `EXPIRED` | Passed the notification's useful deadline |
| `DEAD_LETTER` | Retries exhausted; requires investigation or controlled replay |

Main transitions:

~~~text
PENDING -> IN_FLIGHT
RETRY_WAIT -> IN_FLIGHT
IN_FLIGHT -> ACCEPTED
IN_FLIGHT -> RETRY_WAIT
IN_FLIGHT -> FAILED_PERMANENT
IN_FLIGHT -> UNKNOWN
UNKNOWN -> ACCEPTED (after reconciliation)
UNKNOWN -> MANUAL_REVIEW or RETRY_WAIT per policy
RETRY_WAIT -> EXPIRED or DEAD_LETTER
~~~

Lease expiration on `IN_FLIGHT` does not prove the request was never sent. If the worker may have started the network call, transition the status to `UNKNOWN` for reconciliation; only retry directly when there is proof the request never left the client.

## 6. Designing the Database

In this exercise, use PostgreSQL and treat the delivery table as a transactional outbox for sending to a single destination. Separate attempt history to preserve evidence of each attempt.

~~~sql
CREATE TABLE incident (
    tenant_id UUID NOT NULL,
    incident_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, incident_id)
);

CREATE TABLE processed_event (
    tenant_id UUID NOT NULL,
    source_event_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, source_event_id)
);

CREATE TABLE slack_delivery (
    tenant_id UUID NOT NULL,
    delivery_id UUID NOT NULL,
    notification_id UUID NOT NULL,
    installation_id UUID NOT NULL,
    destination_key VARCHAR(120) NOT NULL,
    team_id VARCHAR(40) NOT NULL,
    channel_id VARCHAR(40) NOT NULL,
    idempotency_key VARCHAR(250) NOT NULL,
    status VARCHAR(30) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    attempt_id UUID,
    lease_owner VARCHAR(120),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ,
    useful_until TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    slack_message_ts VARCHAR(40),
    accepted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, delivery_id),
    UNIQUE (tenant_id, installation_id, destination_key, idempotency_key)
);

CREATE INDEX idx_slack_delivery_due
    ON slack_delivery (status, next_attempt_at, created_at);

CREATE TABLE slack_delivery_attempt (
    tenant_id UUID NOT NULL,
    attempt_id UUID NOT NULL,
    delivery_id UUID NOT NULL,
    worker_id VARCHAR(120) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    outcome VARCHAR(30) NOT NULL,
    http_status INTEGER,
    slack_error_code VARCHAR(120),
    retry_after_seconds INTEGER,
    channel_id VARCHAR(40),
    message_ts VARCHAR(40),
    PRIMARY KEY (tenant_id, attempt_id)
);

CREATE TABLE slack_rate_limit_bucket (
    bucket_key VARCHAR(300) PRIMARY KEY,
    blocked_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

This schema is a starting point for the exercise; you can add foreign keys, check constraints, partitioning, and retention policies. Ensure `destination_key` is meaningful within the installation scope. If a tenant has multiple workspaces, do not omit `installation_id` from the unique constraint.

The idempotency key should be constructed from tenant, business event ID, notification type, and destination key. Example:

~~~text
tenant-42:incident-1042:opened:operations
~~~

Retries must retain the same key and `delivery_id`. A notification sent to two destinations produces two deliveries with two distinct keys.

## 7. Creating the Delivery in the Business Transaction

In `IncidentService`, process event receipt, update the incident, and create the delivery within the same transaction. Unique constraints protect against two concurrent requests.

Java flow example:

~~~java
@Service
public class IncidentService {
    private final IncidentRepository incidents;
    private final ProcessedEventRepository events;
    private final DeliveryRepository deliveries;
    private final DestinationResolver destinations;

    @Transactional
    public void openIncident(OpenIncidentCommand command) {
        boolean firstReceipt = events.insertIfAbsent(
            command.tenantId(),
            command.eventId()
        );
        if (!firstReceipt) {
            return;
        }

        incidents.markOpen(command.tenantId(), command.incidentId());

        var destination = destinations.resolve(
            command.tenantId(),
            "operations"
        );
        String key = command.tenantId()
            + ":" + command.incidentId()
            + ":opened:" + destination.key();

        deliveries.insertIfAbsent(
            SlackDelivery.pending(
                command.tenantId(),
                command.notificationId(),
                destination,
                key,
                command.usefulUntil()
            )
        );
    }
}
~~~

This is a skeleton; the repositories and command are interfaces/models for you to implement. `insertIfAbsent` must rely on unique constraints or atomic inserts, never an unguarded `SELECT`-then-`INSERT` pattern. If the event receipt already exists, do not update business state or create side effects again.

Do not perform network calls inside `@Transactional` methods. Workers read the delivery after the transaction commits.

## 8. Atomically Claiming Jobs

Implement `claimBatch(workerId, batchSize, leaseDuration)` in a short transaction. On PostgreSQL, use `FOR UPDATE SKIP LOCKED` so multiple workers pick up distinct rows:

~~~sql
WITH candidates AS (
    SELECT tenant_id, delivery_id
    FROM slack_delivery
    WHERE status IN ('PENDING', 'RETRY_WAIT')
      AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
      AND (useful_until IS NULL OR useful_until > CURRENT_TIMESTAMP)
    ORDER BY COALESCE(next_attempt_at, created_at), created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_delivery d
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_token = gen_random_uuid(),
    lease_until = CURRENT_TIMESTAMP + (:lease_seconds * INTERVAL '1 second'),
    updated_at = CURRENT_TIMESTAMP
FROM candidates c
WHERE d.tenant_id = c.tenant_id
  AND d.delivery_id = c.delivery_id
RETURNING d.*;
~~~

The example takes lease seconds so PostgreSQL computes the interval cleanly. Commit the transaction after claiming; call Slack outside any transaction or in separate transactions. Once the rate limiter grants a permit, generate an `attempt_id` and record the attempt in a short transaction while incrementing `attempt_count` right before calling the transport. A claim blocked by rate limiting must not count as a Slack call attempt. When updating the result, the condition must check `delivery_id`, `attempt_id`, `lease_token`, and `status = 'IN_FLIGHT'`, so an old worker cannot overwrite a newer attempt.

Never claim a batch larger than the number of jobs the worker can start before the lease expires. If a worker crashes after claiming, a reaper inspects expired leases; any delivery that may have already been sent must transition to `UNKNOWN` rather than automatically reverting to `PENDING`.

Once the rate limiter grants a permit, the worker generates an attempt ID and records the attempt before the network call. Attaching the attempt must verify the lease token still belongs to this worker:

~~~sql
UPDATE slack_delivery
SET attempt_id = :attempt_id,
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND delivery_id = :delivery_id
  AND status = 'IN_FLIGHT'
  AND lease_token = :lease_token;
~~~

Only if the update affects exactly one row does the worker insert the attempt history row and call Slack. Otherwise, the worker has lost its lease and must stop. Update the delivery and insert attempt history within the same transaction.

## 9. Defining Transport Independent of Retries

Create a port so the worker does not depend on Java Slack SDK details:

~~~java
public interface SlackTransport {
    SlackCallResult postMessage(
        SlackInstallation installation,
        String channelId,
        String text
    );
}

public enum SlackOutcome {
    ACCEPTED,
    API_REJECTED,
    RATE_LIMITED,
    RETRYABLE_HTTP_ERROR,
    PERMANENT_HTTP_ERROR,
    UNKNOWN
}

public record SlackCallResult(
    SlackOutcome outcome,
    String errorCode,
    Integer httpStatus,
    Integer retryAfterSeconds,
    String channelId,
    String messageTs
) {}
~~~

`SlackWebApiTransport` uses `MethodsClient` or the appropriate Slack SDK API client. After calling `chat.postMessage`, return `ACCEPTED` only when `response.isOk() == true`; if `isOk() == false`, return `API_REJECTED` and preserve the error code. Transport exceptions should be classified by phase: pre-send connect failures can be retried; post-send read timeouts should become `UNKNOWN`.

Do not let `SlackTransport` sleep or retry multiple times inside a single invocation. One transport call corresponds to one attempt; the worker and retry scheduler manage subsequent retry scheduling.

## 10. Building the Retry Policy

Classify outcomes before retrying:

| Outcome | Action |
|---|---|
| HTTP 2xx and Web API `ok=true` | Save `ACCEPTED`, `channel`, and `ts` |
| HTTP 200 and `ok=false` | Classify error code; do not treat as success |
| HTTP 429 | Read `Retry-After`, block bucket, and schedule retry |
| HTTP 5xx | Retry within limits using exponential backoff and jitter |
| Pre-send connect failure | Retry within limits |
| Post-send read timeout | `UNKNOWN`, reconcile before replaying |
| `missing_scope`, `invalid_auth`, `channel_not_found`, `invalid_blocks` | Configuration/permission/payload error; do not retry continuously |

Suggested backoff:

~~~text
backoff = min(base_delay * 2^(attempt_count - 1), max_backoff)
candidate_retry_at = now + backoff_with_jitter
retry_at = max(candidate_retry_at, now + retry_after)
~~~

For 429, `Retry-After` is the minimum wait duration. Jitter may push the retry timestamp later, never earlier than Slack's instruction. If `retry_at` exceeds `useful_until`, transition to `EXPIRED` rather than sending a stale alert.

Cap retries by both attempt count and total elapsed time. When the budget is exhausted, move to `DEAD_LETTER` or `FAILED_PERMANENT` depending on the cause. Never retry `ok=false` errors indefinitely.

## 11. Rate Limiting by Installation and API Method

Slack rate limits depend on the API method and enforcement scope. Do not hardcode a single shared quota for all methods or workspaces. Start with a bucket key containing installation and method; add destination/channel if the method's policy requires it:

~~~text
slack:{installation_id}:{api_method}:{destination_id}
~~~

Design `SlackRateLimiter` with two operations:

~~~java
public interface SlackRateLimiter {
    boolean tryAcquire(String bucketKey);

    void blockUntil(String bucketKey, Instant retryAt);
}
~~~

`tryAcquire` must be atomic across workers and perform both checks: checking `blocked_until` and reserving a permit from the token bucket/sliding window per configured policy. The `slack_rate_limit_bucket` table in the sample schema stores `Retry-After` cooldowns; token/refill state can live in Redis or additional columns/tables if you choose the database. In single-process unit tests, an in-memory implementation suffices. Across multiple instances, use a Redis script, database row locks, or an equivalent distributed rate limiter; do not rely on a local `ConcurrentHashMap` to enforce cluster-wide quotas.

When Slack returns 429:

1. Parse `Retry-After` into seconds.
2. Compute `retryAt` from the current clock plus the wait duration.
3. Update the bucket's `blocked_until` using `max` so older responses never shorten a newer block duration.
4. Schedule the delivery back to `RETRY_WAIT` with `next_attempt_at` no earlier than `retryAt`.
5. Other deliveries sharing the same bucket must not call Slack before `blocked_until`.
6. Deliveries belonging to independent buckets can proceed if the limiter permits.

If the header is missing or unparseable, apply a bounded fallback backoff and emit a metric for abnormal headers. Do not extrapolate production quotas from a single test example.

## 12. Orchestrating the Worker

Workers can run via `@Scheduled` polling the outbox or via a queue listener. On each cycle:

1. Claim a small batch.
2. For each delivery, check the useful deadline and confirm the installation is still active.
3. Build the bucket key and call `tryAcquire`.
4. If the bucket is blocked or denies a permit, save `RETRY_WAIT`, `next_attempt_at`, and release the lease.
5. If permitted, create `attempt_id`, insert the attempt record, and call the transport exactly once.
6. Normalize the result and update the delivery using a conditional update.
7. Record metrics and redacted logs.

Never hold a database transaction open while calling Slack. Never use `Thread.sleep` to wait out a 429. When using `@Scheduled`, ensure multiple application instances still perform atomic claims via the database; a single scheduler annotation does not replace distributed locks or claims.

If a worker no longer owns the lease or the conditional update affects 0 rows, do not overwrite the state. Record a stale completion for investigation; if the response indicates Slack received the message, route that information to reconciliation rather than resending.

## 13. Spring Boot Configuration

Bind operational values using `@ConfigurationProperties`, for example:

~~~yaml
notifications:
  slack:
    enabled: true
    worker:
      batch-size: 10
      poll-interval: 2s
      lease-duration: 45s
      request-timeout: 8s
    retry:
      max-attempts: 6
      base-delay: 2s
      max-backoff: 5m
    rate-limit:
      fallback-delay: 30s
    destination:
      key: operations
      team-id: T_TEST
      channel-id: C_TEST
~~~

These IDs are placeholders for a test workspace. The bot token must be resolved from a secret provider per installation; never place tokens in YAML or committed files. Ensure `request-timeout` is shorter than `lease-duration` and configure retries with a useful deadline.

If `enabled=false`, workers do not claim new deliveries. If a required destination or credential is missing, fail startup or mark the integration unavailable under a clear policy; never fall back to an undefined default destination.

## 14. Handling UNKNOWN and Reconciliation

If a read timeout occurs after sending the request, Slack may have already created the message. Store attempt outcome `UNKNOWN` instead of reverting the delivery straight back to `PENDING`.

With the Web API, when holding appropriate history read permissions, you can search for the message in the channel/thread using:

- Stored workspace and channel ID.
- The attempt's time window.
- Bot/app sender identity.
- A stable correlation marker in the message or Block Kit context.

If exactly one message is found, save `channel` and `ts` and transition to `ACCEPTED`. If multiple messages are found, record a duplicate. If none is found while permissions, history, or pagination are insufficient, the result remains inconclusive; keep `UNKNOWN` or move to `MANUAL_REVIEW`.

With Incoming Webhooks, responses typically do not return `channel` or `ts`, reducing reconciliation capability. That is why this exercise uses the Web API as its primary transport.

## 15. Mandatory Testing

Write tests across multiple layers. Unit tests verify policies; integration tests verify transactions, unique constraints, and locking; contract tests stub Slack responses.

| Test case | Scenario setup | Mandatory result |
|---|---|---|
| First event receipt | New `event_id` | One incident update and one delivery |
| Redelivered same event | Same `event_id` | Does not create a second delivery |
| Two concurrent requests | Same event/key across two threads | Unique constraint permits only one delivery |
| Two destinations | Same notification, two destinations | Two separate deliveries |
| Two workers claiming | Two workers polling simultaneously | Cannot claim the same delivery |
| Web API success | HTTP 200, `ok=true` | `ACCEPTED`, stores `channel` and `ts` |
| API rejection | HTTP 200, `ok=false` | Never marked accepted |
| Rate limited | HTTP 429, `Retry-After: 30` | Bucket blocked and retry no earlier than 30 seconds |
| Missing header | HTTP 429 without header | Fallback delay and missing-header metric |
| Server error | HTTP 503 | Retried with bounded backoff |
| Permanent error | `missing_scope` or `invalid_blocks` | Does not retry indefinitely |
| Connect failure | Connection failed before sending | Retried within limits |
| Read timeout | Timeout after sending request | `UNKNOWN`, no blind retry |
| Lease expired | Worker dies after claim | Reaper moves `IN_FLIGHT` to `UNKNOWN` |
| Stale completion | Old worker returns after new worker | Conditional update prevents overwrite |
| Useful deadline | `retry_at` past deadline | `EXPIRED` |
| Secret redaction | Log a failed request | No token or webhook URL appears |

Example unit test for `Retry-After` should use a mocked clock:

~~~java
@Test
void retryIsNeverScheduledBeforeRetryAfter() {
    Instant now = Instant.parse("2026-12-13T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    RetryPolicy policy = new RetryPolicy(clock);

    Instant retryAt = policy.retryAt(
        2,
        Duration.ofSeconds(5),
        30,
        Duration.ZERO
    );

    assertEquals(
        Instant.parse("2026-12-13T10:00:30Z"),
        retryAt
    );
}
~~~

The test above sets jitter to zero to confirm the minimum bound. Add a test with positive jitter to prove the scheduled time can be later than, but never earlier than, the header value.

For claim concurrency, use PostgreSQL Testcontainers and two real transactions. Mocking the repository does not prove unique constraints or `FOR UPDATE SKIP LOCKED` work correctly.

## 16. Phased Implementation Plan

**Phase A — Persistence and idempotency**

- Create schemas for incident, processed event, delivery/outbox, and attempts.
- Write `openIncident` with a business transaction.
- Build a stable idempotency key.
- Prove duplicate events do not create duplicate deliveries.

**Phase B — Worker and atomic claiming**

- Write the claim query with leases and attempt IDs.
- Run two concurrent workers.
- Implement conditional completion.
- Transition expired leases to `UNKNOWN`.

**Phase C — Slack Web API transport**

- Create `SlackTransport` and an adapter using the Java Slack SDK.
- Inspect `response.isOk()` and error codes.
- Persist `channel`/`ts` on success.
- Mock HTTP 200 `ok=false`, 429, and 5xx.

**Phase D — Retries and rate limiting**

- Write `RetryPolicy` with max attempts, max backoff, jitter, and useful deadline.
- Write an atomic `SlackRateLimiter` per bucket.
- Honor `Retry-After`.
- Persist `next_attempt_at`; never sleep in workers.

**Phase E — Reconciliation and observability**

- Handle read timeouts with `UNKNOWN`.
- Add Web API reconciliation if history permissions exist.
- Add metrics, structured logs, and redaction.
- Run the full suite of concurrency and crash-window tests.

## 17. Acceptance Criteria

The exercise is complete when all of the following are demonstrated:

- A business event creates only one delivery per tenant, installation, and destination.
- Sending the same notification to a different destination still creates a separate delivery.
- Two workers cannot claim the same delivery in concurrency tests.
- Network calls execute outside business transactions.
- Web API deliveries are marked `ACCEPTED` only when `ok=true`.
- HTTP 429 reads and honors `Retry-After`; buckets are scoped appropriately.
- Retries are durably scheduled via `next_attempt_at` without `sleep`.
- Retries enforce max attempts, backoff, jitter, and a useful deadline.
- Ambiguous timeouts transition to `UNKNOWN`; expired leases do not automatically revert to `PENDING`.
- Stale workers cannot overwrite results of newer attempts.
- Attempt history explains every send attempt.
- Logs and metrics contain no tokens, `Authorization` headers, or webhook URLs.
- Tests use real PostgreSQL for unique constraints/claims and a mock server for Slack responses.

## 18. Post-Completion Self-Assessment

Answer using your own design and tests:

1. Why must the unique constraint include the installation/destination scope?
2. What happens if the event receipt commits while the delivery insert is outside the same transaction?
3. Why must `FOR UPDATE SKIP LOCKED` run inside a short transaction?
4. What do leases and fencing tokens protect in the database state, and what can they not protect on Slack's side?
5. When can a timeout be safely retried, and when must it transition to `UNKNOWN`?
6. Why must HTTP 200 with `ok=false` not count as success?
7. Why must `Retry-After` serve as a minimum wait time?
8. Why is an in-memory rate limiter insufficient across multiple application instances?
9. When can message history be used for reconciliation, and when does the result remain inconclusive?
10. Does your system provide at-most-once, at-least-once, or a reconciled workflow? State the remaining risks explicitly.

## 19. Post-Exercise Extensions

After meeting the core criteria, choose one or more extensions:

- Add an Incoming Webhook adapter storing channel/workspace metadata and a secret reference.
- Support versioned Block Kit templates and payload validation.
- Post replies using `thread_ts` while distinguishing root messages from thread deliveries.
- Add per-tenant fairness and concurrency limits per installation.
- Add audited dead-letter replay with `UNKNOWN` state checks.
- Update incident messages using `chat.update` when status changes.
- Add a Spring Boot Actuator dashboard and alerts for 429s, backlog age, `UNKNOWN`, and detected duplicates.
- Run integration tests against a test Slack workspace with tokens retrieved from a secret store.

Never use a production workspace to inject faults or trigger retry storms. A mock server and PostgreSQL Testcontainers cover most behavior; run only controlled smoke tests in a test workspace when validating real credentials, scopes, and destinations.

Upon finishing this exercise, you have a Slack sender foundation resilient against failures, resistant to duplicate deliveries, and rate-limited within bounded scopes. The key takeaways are persisting delivery intent before calling Slack, claiming deliveries atomically, storing durable retry schedules, and separating definitive rejections from ambiguous outcomes. These principles keep workers reliable under multi-instance scaling, Slack rate limits, and process restarts.
