# Testing outboxes, leases, and multiple workers processing the same task

When multiple workers send Slack notifications concurrently, the system must guarantee that each notification is claimed by only one worker at a time, that a dead worker does not leave a job stuck forever, and that a stale worker cannot overwrite the result of a worker holding a newer lease. This is a coordination problem across the database, queue, and HTTP calls to Slack.

With Java/Spring, a practical design commonly uses a **transactional outbox** to record notifications in the same business transaction, a **lease** for temporary worker ownership, and a **fencing token** to identify which worker still holds update rights. Sending to Slack happens outside the database transaction. Because Slack does not provide a universal idempotency mechanism for every message send mode, delivery typically has **at-least-once** semantics: the system may retry and occasionally must handle potential duplicate messages.

## 1. The problem when multiple workers read the same queue

Suppose a notification is waiting in a pending state. Two workers A and B poll the database nearly simultaneously. If both simply run an ordinary SELECT, both can read the same row and both send the message. Recipients will see two identical alerts.

Other scenarios must also be handled:

- A worker claims a job and its process is killed before sending.
- A worker sends the request but times out before receiving a response.
- A worker succeeds on Slack but crashes before updating the database.
- Worker A's lease expires while A is still processing; worker B reclaims the job.
- Worker A receives a late response after B has acquired a new lease.
- Multiple pods start or scale concurrently and poll the same queue.

These scenarios cannot be solved with a boolean flag in JVM memory. Each pod has its own memory; claim decisions must be coordinated by a database or broker with atomic claim mechanisms.

## 2. Transactional outbox ensures events are not lost between business logic and Slack

A common bug is updating business data in the database and calling Slack directly within the same request. If the database commit succeeds and Slack fails, the notification is lost. If Slack succeeds and the database rolls back, recipients receive an alert for an uncommitted change.

A transactional outbox resolves this boundary by writing business data and the notification outbox in the same transaction:

1. The business transaction updates the aggregate.
2. The same transaction inserts a notification record into the outbox.
3. The database commits both or rolls back both.
4. An independent worker reads the outbox and sends the message to Slack.
5. The worker records the delivery outcome and retry schedule in the database.

~~~mermaid
flowchart LR
    A["Business request"] --> B["DB transaction"]
    B --> C["Update business data"]
    B --> D["Insert notification outbox"]
    C --> E["Commit"]
    D --> E
    E --> F["Worker claims outbox row"]
    F --> G["Send to Slack"]
    G --> H["Update delivery state"]
~~~

An outbox does not make the Slack call part of the database transaction. It guarantees the send intent is durably stored alongside the business change; delivery itself still requires retries, idempotency, and handling unknown outcomes.

## 3. Writing the outbox inside the same Spring transaction

Example service updating payment state and creating a notification:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentService {
    private final PaymentRepository paymentRepository;
    private final NotificationOutboxRepository outboxRepository;

    public PaymentService(
            PaymentRepository paymentRepository,
            NotificationOutboxRepository outboxRepository) {
        this.paymentRepository = paymentRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public void markFailed(String paymentId, String eventId) {
        Payment payment = paymentRepository.findByIdForUpdate(paymentId)
            .orElseThrow();

        payment.markFailed();
        paymentRepository.save(payment);

        outboxRepository.insert(
            NotificationOutbox.pending(
                "payment-failed",
                eventId,
                paymentId,
                "payments-oncall"
            )
        );
    }
}
~~~

The repository and factory in this example are application components. What matters is that updating the payment and inserting the outbox execute under the same transaction manager and database transaction. If the outbox insert fails, the payment change must roll back as well.

Do not call the Slack Web API or an Incoming Webhook inside this transactional method. HTTP requests can take seconds, time out, or get rate-limited; holding a transaction open during network I/O holds row locks longer, increases contention, and reduces throughput.

## 4. Designing the outbox and delivery attempt tables

A schema can separate notification state, lease metadata, and attempt history:

~~~sql
CREATE TABLE notification_outbox (
    id                  UUID PRIMARY KEY,
    app_id              VARCHAR(64) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    notification_type   VARCHAR(80) NOT NULL,
    destination_key     VARCHAR(100) NOT NULL,
    payload              JSONB NOT NULL,
    status               VARCHAR(24) NOT NULL,
    priority             INTEGER NOT NULL DEFAULT 0,
    available_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at           TIMESTAMPTZ,
    lease_owner          VARCHAR(120),
    lease_until          TIMESTAMPTZ,
    lease_token          BIGINT NOT NULL DEFAULT 0,
    claim_count          INTEGER NOT NULL DEFAULT 0,
    send_attempt_count   INTEGER NOT NULL DEFAULT 0,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at              TIMESTAMPTZ,
    last_error_category  VARCHAR(40),
    CONSTRAINT ck_notification_status CHECK (
        status IN (
            'PENDING', 'PROCESSING', 'RETRY_WAIT',
            'SENT', 'FAILED', 'EXPIRED'
        )
    ),
    CONSTRAINT uq_notification_event UNIQUE (app_id, event_id)
);

CREATE INDEX ix_notification_ready
    ON notification_outbox (priority DESC, available_at, created_at)
    WHERE status IN ('PENDING', 'RETRY_WAIT');

CREATE INDEX ix_notification_expired_lease
    ON notification_outbox (lease_until)
    WHERE status = 'PROCESSING';

CREATE TABLE notification_send_attempt (
    id                  UUID PRIMARY KEY,
    notification_id     UUID NOT NULL REFERENCES notification_outbox(id),
    lease_token         BIGINT NOT NULL,
    attempt_number      INTEGER NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    outcome             VARCHAR(32),
    http_status         INTEGER,
    error_category      VARCHAR(40),
    CONSTRAINT uq_notification_attempt
        UNIQUE (notification_id, attempt_number)
);
~~~

Each column plays a distinct role:

| Column | Meaning |
|---|---|
| **status** | Notification lifecycle state |
| **available_at** | Earliest timestamp allowed for sending or retrying |
| **expires_at** | Deadline after which the notification is no longer useful |
| **lease_owner** | Worker instance currently holding processing rights |
| **lease_until** | Timestamp when the lease expires |
| **lease_token** | Monotonically increasing number per claim, used as a fencing token |
| **claim_count** | Number of times the job has been claimed by workers |
| **send_attempt_count** | Number of times a Slack call actually began |

Separate `claim_count` from `send_attempt_count` so a worker crashing after claiming but before calling Slack is not mistakenly counted as having sent a request. The attempt table records each call's outcome for investigating timeouts, 429s, and retries.

The unique constraint on **(app_id, event_id)** prevents one event from creating multiple logical notifications. For multi-workspace systems or multiple notification types from a single event, the key scope must reflect actual business semantics—for example, adding notification type or destination key if one event legitimately produces multiple distinct notifications.

## 5. Claiming jobs with SELECT FOR UPDATE SKIP LOCKED

With PostgreSQL, **FOR UPDATE SKIP LOCKED** allows multiple workers to scan for jobs while skipping rows already locked by another worker. Selecting rows and updating leases must occur in the same short transaction.

Batch claim example:

~~~sql
WITH candidates AS (
    SELECT id
    FROM notification_outbox
    WHERE
        (
            status IN ('PENDING', 'RETRY_WAIT')
            AND available_at <= now()
            AND (lease_until IS NULL OR lease_until < now())
            AND (expires_at IS NULL OR expires_at > now())
        )
        OR
        (
            status = 'PROCESSING'
            AND lease_until < now()
            AND (expires_at IS NULL OR expires_at > now())
        )
    ORDER BY priority DESC, available_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE notification_outbox AS n
SET status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_until = now() + (:lease_seconds * interval '1 second'),
    lease_token = n.lease_token + 1,
    claim_count = n.claim_count + 1,
    updated_at = now()
FROM candidates AS c
WHERE n.id = c.id
RETURNING n.*;
~~~

Each row is locked while in the candidate set. Another worker running the same query skips locked rows and picks other rows. Once the transaction commits, the row holds the new lease and the worker can process it outside the transaction.

Reclaiming a **PROCESSING** row is permitted only when the previous lease has expired. **PENDING** or **RETRY_WAIT** jobs must also have reached **available_at** before being claimed. The sample query uses PostgreSQL syntax; if using MySQL or another database, verify the corresponding locking syntax, isolation level, and SKIP LOCKED behavior.

Do not run a SELECT followed by an UPDATE in a separate transaction. The gap between the two statements creates a race condition: multiple workers can select the same ID before any worker marks it as processing.

## 6. Claiming inside a short Spring transaction

You can use **JdbcTemplate** to execute the native SQL claim. Keep the claim method on a dedicated Spring bean so the transaction proxy commits before the dispatcher calls Slack:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.UUID;

@Repository
public class OutboxClaimRepository {
    private final JdbcTemplate jdbcTemplate;

    public OutboxClaimRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public List<ClaimedNotification> claimBatch(
            String workerId,
            int batchSize,
            int leaseSeconds) {

        return jdbcTemplate.query(
            CLAIM_SQL,
            (rs, rowNum) -> new ClaimedNotification(
                UUID.fromString(rs.getString("id")),
                rs.getString("destination_key"),
                rs.getString("payload"),
                rs.getLong("lease_token"),
                workerId
            ),
            batchSize,
            workerId,
            leaseSeconds
        );
    }

    private static final String CLAIM_SQL = """
        WITH candidates AS (
            SELECT id
            FROM notification_outbox
            WHERE
                (
                    status IN ('PENDING', 'RETRY_WAIT')
                    AND available_at <= now()
                    AND (lease_until IS NULL OR lease_until < now())
                    AND (expires_at IS NULL OR expires_at > now())
                )
                OR
                (
                    status = 'PROCESSING'
                    AND lease_until < now()
                    AND (expires_at IS NULL OR expires_at > now())
                )
            ORDER BY priority DESC, available_at, created_at
            FOR UPDATE SKIP LOCKED
            LIMIT ?
        )
        UPDATE notification_outbox AS n
        SET status = 'PROCESSING',
            lease_owner = ?,
            lease_until = now() + (? * interval '1 second'),
            lease_token = n.lease_token + 1,
            claim_count = n.claim_count + 1,
            updated_at = now()
        FROM candidates AS c
        WHERE n.id = c.id
        RETURNING n.id, n.destination_key, n.payload, n.lease_token
        """;
}
~~~

**ClaimedNotification** is an application-defined record. Depending on the PostgreSQL driver and parameter binding, you may need to adjust UUID/JSONB types when mapping results. The SQL in the repository must match the actual schema and database.

The dispatcher calls **claimBatch** on the repository bean and only then calls the Slack sender. Placing claim and send inside the same transactional method can keep the transaction open across the HTTP request. Avoid self-invocation between methods in the same bean because internal calls may bypass the transaction proxy.

## 7. Do not hold database locks while calling Slack

The proper flow has two parts:

~~~text
Transaction A:
  lock candidate rows
  assign lease + fencing token
  commit

Outside transaction:
  create attempt record
  call Slack

Transaction B:
  update outcome only if lease token still matches
  commit
~~~

Never hold row locks or an open transaction while calling an Incoming Webhook or **chat.postMessage**. A slow network request can prolong locks, block other workers, exhaust the connection pool, and cause transaction timeouts.

Leases replace long-held locks: the database locks the row only during claim; after commit, the worker has temporary processing ownership until **lease_until**. If the worker dies, another worker can reclaim the row after lease expiry.

## 8. Lease owner, lease expiry, and fencing token

The three lease fields solve three distinct problems:

- **lease_owner** identifies the instance holding the job. Use a unique worker ID per process incarnation, such as hostname/pod name combined with a startup UUID.
- **lease_until** specifies when current claim ownership expires.
- **lease_token** increments on every claim, distinguishing the current worker from a stale worker even if the same worker ID or pod name is reused.

Example:

| Event | Owner | Lease token |
|---|---|---:|
| Worker A claims | worker-A | 41 |
| Lease A expires, worker B reclaims | worker-B | 42 |
| Worker A receives late response | worker-A | 41 |
| Worker A tries to write result | Rejected because token 41 is stale | 41 |

The fencing token must increment atomically in the database. Do not generate tokens from local timestamps or in-JVM counters because instances do not share state and clocks can drift.

## 9. Renewing leases during long processing

If a job takes longer than the lease duration, the worker must renew before the lease expires. For example, a 60-second lease with a heartbeat every 20 seconds:

~~~sql
UPDATE notification_outbox
SET lease_until = now() + interval '60 seconds',
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token;
~~~

If the updated row count is 0, the worker has lost ownership or the job changed state. The worker must halt further processing steps and must not write a terminal result using the stale lease.

Heartbeats should have timeouts, metrics, and logged reasons. If the database is unreachable, do not assume the lease was renewed. Stop any work that can be stopped safely; if the Slack request was already sent, the outcome must be recorded as unknown or reconciled.

For Slack calls with finite timeouts, choose a lease longer than the maximum total request time plus result handling and a safety margin. For multi-step tasks, renew the lease between steps. Do not set a lease shorter than the HTTP timeout hoping the worker will always heartbeat in time.

## 10. Fencing when writing delivery outcomes

When Slack returns a result, the worker updates the notification using a condition matching ID, status, owner, and fencing token:

~~~sql
UPDATE notification_outbox
SET status = 'SENT',
    sent_at = now(),
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token;
~~~

Only when the update count equals 1 does the worker know it succeeded in recording the outcome. If the update count is 0, the lease was superseded or state changed; the stale worker must not overwrite the newer state.

For retries:

~~~sql
UPDATE notification_outbox
SET status = 'RETRY_WAIT',
    available_at = :next_attempt_at,
    lease_owner = NULL,
    lease_until = NULL,
    last_error_category = :error_category,
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token;
~~~

For permanent failures, update to **FAILED** with the same fencing predicate. For jobs that expire before starting a new attempt, transitioning to **EXPIRED** must also use a conditional update so only one worker wins.

### Handling expires_at and expired jobs

Notifications often have **expires_at** or **max_age**. Claim queries must exclude expired rows; a separate expiry sweeper transitions waiting jobs to a terminal state:

- If a **PENDING** or **RETRY_WAIT** job is past expiration, transition it to **EXPIRED** with a conditional update.
- If the job is still valid, a new worker may claim it and start an attempt.
- Do not reclaim an expired **PROCESSING** row to resend it.
- For a **PROCESSING** row with an expired lease, inspect attempt history: if no send attempt started, it can transition to **EXPIRED**; if a request already started with no definitive result, keep a state awaiting reconciliation or mark **UNKNOWN** per your data model.

The condition **expires_at IS NULL OR expires_at > now()** in the claim query prevents new workers from starting stale notifications. The expiry sweeper must never mark an in-flight request as definitely unsent; preserve the possibility that Slack received the request while the response was lost.

Do not use the expiry sweeper to call Slack or replace the claim transaction. The sweeper only performs expiration state transitions and records audits. Claims/reclaims must still be atomic so multiple workers never receive the same row.

## 11. Limitations of fencing tokens when calling external services

A fencing token prevents an old worker from overwriting the database after a lease is reassigned. It cannot by itself stop the old worker from sending an HTTP request to Slack after its token becomes stale, because Slack does not know your database's internal fencing token.

For instance, worker A sends a request and then pauses. Its lease expires; worker B reclaims and resends. Later A resumes and A's request also reaches Slack. Both messages can get posted, even though only B has permission to write the final state.

Reduce the likelihood of this:

- Set short HTTP timeouts and sufficiently long lease durations.
- Renew leases during long-running work.
- Check that lease/token remain valid right before starting the HTTP request.
- Do not claim batches larger than concurrent processing capacity; avoid jobs sitting in memory until their leases expire.
- Use idempotency keys and deduplication at the business layer.
- Mark timeouts after a request may have reached Slack as **UNKNOWN**, not as guaranteed failures by default.

Even when checking the lease right before sending, a tiny race window still exists between the check and the actual request. Because Slack lacks a universal idempotency key for all message sends, do not promise exactly-once delivery based on leases alone.

## 12. Recording attempts before sending and handling unknown timeouts

When a worker begins calling Slack, write an attempt record containing notification ID, attempt number, and lease token. You can increment **send_attempt_count** via a conditional update so the attempt is bound to the current lease.

~~~sql
UPDATE notification_outbox
SET send_attempt_count = send_attempt_count + 1,
    updated_at = now()
WHERE id = :notification_id
  AND status = 'PROCESSING'
  AND lease_owner = :worker_id
  AND lease_token = :lease_token
RETURNING send_attempt_count;
~~~

If no row is returned, the worker no longer holds a valid lease and must not start the request. If a row is returned, use the returned count as the attempt number to insert a record into the attempt history table.

Execute the counter update and the **notification_send_attempt** insert in the same short transaction. If inserting the attempt history fails, roll back both; only after commit should the worker make the HTTP call to Slack.

Timeouts carry two possibilities: the request never reached Slack, or Slack received it and the response was lost. Record outcome **UNKNOWN** or **timeout_unknown**; include a correlation/event ID in message content if appropriate so reconciliation can inspect logs/Slack conversations. When redriving, accept that duplicate messages are possible.

Do not immediately transition timeouts to **FAILED** if policy still permits retries. Neither mark **SENT** without a confirmed response. An intermediate state or attempt audit helps operators distinguish unknown outcomes from definite errors.

## 13. Worker dispatcher in Java/Spring

The dispatcher should claim in the repository bean, send via a separate sender, and update outcomes using the fencing token:

~~~java
import org.springframework.stereotype.Component;

@Component
public class NotificationDispatcher {
    private final OutboxClaimRepository claimRepository;
    private final SlackNotificationSender sender;
    private final OutboxResultRepository resultRepository;
    private final String workerId;

    public NotificationDispatcher(
            OutboxClaimRepository claimRepository,
            SlackNotificationSender sender,
            OutboxResultRepository resultRepository,
            WorkerIdentity workerIdentity) {
        this.claimRepository = claimRepository;
        this.sender = sender;
        this.resultRepository = resultRepository;
        this.workerId = workerIdentity.id();
    }

    public void dispatchBatch() {
        var jobs = claimRepository.claimBatch(workerId, 10, 90);

        for (ClaimedNotification job : jobs) {
            if (!resultRepository.beginAttempt(job)) {
                continue;
            }

            try {
                SlackSendResult result = sender.send(job);
                resultRepository.recordResult(job, result);
            } catch (Exception error) {
                resultRepository.recordTransportFailure(job, error);
            }
        }
    }
}
~~~

The repositories update state using conditional fencing SQL. **SlackNotificationSender** knows nothing about the lease implementation; it simply delivers the payload to Slack and returns a normalized result. **recordTransportFailure** must classify timeouts, network errors, and permanent errors; never place full exception messages into logs or metric labels.

Using batch size 10 and a 90-second lease in the example is purely illustrative. Choose batch size based on how many worker threads can actually send concurrently. If a worker claims 100 jobs while only processing 5 at a time, jobs at the tail of the batch may expire their leases before even being sent.

## 14. Controlling batch size and worker concurrency

A queue may have multiple worker threads per pod and multiple pods in a cluster. Total concurrency is the number of workers actively able to send concurrently, not just replica count.

Example:

| Pod | Concurrent sending worker threads | Total |
|---|---:|---:|
| pod-A | 4 | 4 |
| pod-B | 4 | 4 |
| pod-C | 4 | 4 |
| **Total** |  | **12** |

If the claimed batch exceeds concurrency, some leased jobs sit idle in memory. That forces longer leases and reduces other workers' ability to pick up work. Claim batches close to available slots, or claim one job/small group at a time.

With Slack rate limits, increasing concurrency does not always increase throughput. Sending too fast causes Slack to return HTTP 429, forcing workers to wait for **Retry-After**. Coordinate concurrency limits with an appropriate per-workspace/method/destination rate limiter; never use an unbounded worker pool.

## 15. Lease duration, heartbeats, and clocks

Lease duration must be long enough for one attempt without being so long that a dead worker stalls jobs indefinitely:

- Lease too short: worker is still sending when the lease expires, another worker reclaims and sends a duplicate.
- Lease too long: a dead worker leaves jobs waiting too long before reclaim.
- Heartbeat too infrequent: the database does not know the worker is alive before lease expiry.
- Heartbeat too frequent: creates unnecessary database load and lock contention.

Use database time such as **now()** during claim and renew so all instances share a single clock source. Never compute lease expiry using a pod's local clock and write inconsistent timestamps. System clock sync is still needed for logs and tracing, but lease ownership should rely on the database clock.

A reasonable starting point is a lease duration exceeding the HTTP request timeout plus a processing buffer, with heartbeats around one-third of the lease duration. Measure actual request latency and tune to p95/p99; do not treat illustrative numbers as universal defaults for all workloads.

## 16. Recovering dead workers and expired leases

When a worker dies, its row remains **PROCESSING** while its lease expires. Pollers can reclaim the row via the claim query. During reclaim:

1. Lock rows with no valid lease.
2. Increment **lease_token**.
3. Assign the new owner and new `lease_until`.
4. Increment claim count.
5. Commit.
6. The new worker starts an attempt per policy.

If the old worker crashed before sending, reclaiming is generally safe. If the old worker may have called Slack, reclaiming can cause a duplicate. Retain the attempt record and **UNKNOWN** outcome for reconciliation when needed.

Do not delete **PROCESSING** rows simply because a worker missed heartbeats. Reclaiming via leases preserves notifications and history. A scheduled reaper can detect overdue leases, yet the claim operation itself must remain atomic; the reaper should not send messages directly.

## 17. Backoff, dead-lettering, and retry limits

Retries should be persisted in the outbox via **available_at**, not solely by sleeping inside a worker. If a worker sleeps on a thread after HTTP 429, the thread stays occupied and a pod restart loses the retry schedule.

Sample policy:

| Failure | Action |
|---|---|
| HTTP 429 | Schedule per **Retry-After** |
| HTTP 5xx | Exponential backoff with jitter |
| Timeout/network error | Bounded retry; record UNKNOWN if send outcome is unclear |
| Invalid payload | Move to FAILED or fix template and create a new attempt |
| Revoked token/permissions | Pause destination and require config fix |
| Channel archived/not found | Block destination until mapping is corrected |
| Expired TTL | Move to EXPIRED, do not send stale message |

When max attempts or retry deadlines are exceeded, transition the job to **FAILED** or dead-letter per policy. Store error category, attempt count, and correlation info; never store tokens or webhook URLs.

## 18. Using a broker instead of database polling

A transactional outbox can also publish to a broker such as Kafka or RabbitMQ. A relay reads the outbox and publishes events; consumer workers receive messages and send to Slack.

Even when the broker supports competing consumers, preserve these principles:

- Outbox records must be written in the same business transaction.
- The relay must handle publish/mark-published per broker semantics.
- Consumers must be idempotent because messages can be redelivered.
- Consumers must ack the broker only after work is durably persisted/completed as designed.
- Retries and dead-letters must be stored durably.

Do not assume publishing to a broker and updating the outbox form a single transaction without an explicit transaction coordinator. Typically a relay can publish successfully and crash before marking published; the broker receives the message again. Consumer idempotency is mandatory.

## 19. Testing multiple workers with real PostgreSQL

Locking and **SKIP LOCKED** differ across database engines. H2 may not faithfully reproduce PostgreSQL behavior; therefore, concurrency integration tests should run against PostgreSQL Testcontainers or the real database engine used in production.

Essential tests:

1. Two workers claiming concurrently never receive the same notification ID.
2. When one worker claims a batch, another worker still picks other rows instead of waiting on the locked row.
3. Worker A claims, lease expires, worker B reclaims with a new fencing token.
4. Stale worker A cannot write results after B reclaims.
5. Worker crashes after claim before send; job is reclaimed after lease expiry.
6. Worker succeeds sending then crashes before updating SENT; system accounts for duplicate possibility on reclaim.
7. Lease renewal succeeds only for the current owner/token.
8. A worker cannot renew a lease after its token has been superseded.
9. Expired notifications are not claimed for sending.
10. Unique event ID prevents enqueuing two identical logical notifications.
11. Two workers updating a terminal state concurrently produce only one successful transition.
12. HTTP sending happens outside the claim transaction.
13. HTTP 429 persists **available_at** per Retry-After and releases the lease.
14. Permanent failures do not enter a retry loop.
15. Batch size does not exceed configured worker slots.

## 20. Integration test example for concurrent claims

The following example illustrates structuring a test with PostgreSQL Testcontainers. **OutboxClaimRepository** is the repository from earlier; fixtures insert a pending row before two threads claim concurrently.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
class OutboxConcurrentClaimIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    OutboxClaimRepository claimRepository;

    @Autowired
    OutboxFixtureRepository fixtures;

    @Test
    void twoWorkersNeverClaimTheSameRow() throws Exception {
        var notificationId = fixtures.insertPending();
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        try {
            var first = pool.submit(() -> {
                start.await();
                return claimRepository.claimBatch("worker-A", 1, 60);
            });
            var second = pool.submit(() -> {
                start.await();
                return claimRepository.claimBatch("worker-B", 1, 60);
            });

            start.countDown();

            var firstClaims = first.get(5, TimeUnit.SECONDS);
            var secondClaims = second.get(5, TimeUnit.SECONDS);

            var allIds = java.util.stream.Stream
                .concat(firstClaims.stream(), secondClaims.stream())
                .map(ClaimedNotification::id)
                .toList();

            assertEquals(1, allIds.size());
            assertEquals(notificationId, allIds.get(0));
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

**OutboxFixtureRepository** is a test helper to insert rows and **ClaimedNotification** is an application record. In a real test suite, run schema migrations before tests and clean data between tests. This example uses a JDK supporting **Stream.toList()**; substitute the appropriate collector on older JDKs.

This test verifies that one row is claimed by at most one worker under contention. Add a test with at least two rows to prove the second worker skips the locked row and retrieves the other row.

## 21. Testing fencing tokens and stale workers

Scenario:

1. Worker A claims a notification with token 10.
2. Expire lease A in the test database.
3. Worker B reclaims the same notification; token becomes 11.
4. Worker A tries to update SENT with token 10.
5. A's update must return row count 0.
6. Worker B updates SENT with token 11; update must return row count 1.

This can be tested directly:

~~~java
int staleUpdate = resultRepository.markSent(
    notificationId, "worker-A", 10L
);
assertEquals(0, staleUpdate);

int currentUpdate = resultRepository.markSent(
    notificationId, "worker-B", 11L
);
assertEquals(1, currentUpdate);
~~~

Tests must use a real database for reclaim/locking. You can set **lease_until** to a past timestamp directly in fixtures rather than waiting in real time. That keeps tests fast and reliably repeatable.

## 22. Testing crashes at critical boundaries

Simulate process crashes by halting execution at each point:

| Crash point | Expected state | What to verify |
|---|---|---|
| Before business + outbox commit | No business change or outbox record | Transaction rolls back both |
| After commit, before claim | Outbox remains PENDING | Another worker can claim |
| After claim, before send | PROCESSING with lease | Reclaimable after lease expiry |
| After Slack receives, before SENT update | Outcome may be UNKNOWN | Retry may produce duplicate |
| After SENT update | Durable SENT | Not resent on worker restart |
| After scheduling retry | RETRY_WAIT and available_at | Not sent before retry timestamp |

You do not need production Slack to test crashes. A mock sender can simulate success responses, timeouts before the request leaves the client, or timeouts after the simulated server recorded the request. That final test helps prove why timeouts do not always mean Slack missed the message.

## 23. Testing lease renewal and lease expiry

Verify the following conditions:

- Current owner and token renew successfully.
- A different owner cannot renew.
- A stale token cannot renew after the job is reclaimed.
- An expired lease allows a new worker to claim.
- An active lease prevents other workers from claiming.
- An old worker cannot write FAILED/SENT/RETRY_WAIT once a new token is issued.
- A worker losing its database connection never assumes heartbeat succeeded.

Use the database clock in SQL for claim/renew. In integration tests, set lease timestamps into the past or future directly via fixtures. Never rely on real-time sleeping because tests become slow and flaky.

## 24. Testing outbox atomicity and idempotency

Test business transactions:

1. When outbox insert succeeds, business change and notification commit together.
2. When outbox insert fails, business change rolls back.
3. When business update fails, outbox row does not exist.
4. Enqueuing the same **app_id/event_id** twice creates only one row.
5. One event can produce two distinct notification types if idempotency scope includes notification type.
6. Transaction retries do not create unintended duplicate outbox rows.

For consumers/relays:

- Publishing successfully and crashing before mark-published can republish.
- A consumer receiving the same message twice creates only one business notification.
- Broker ack happens only after the consumer durably saves work as designed.
- Dead-letter records retain event ID and error category for investigation.

## 25. Observing queues and leases in test environments

Beyond assertions, record metrics and logs to spot race conditions:

| Metric/log | What to observe |
|---|---|
| Claim success count | Rows actually claimed |
| Claim conflict/empty count | Workers finding no eligible rows or hitting contention |
| Active lease count | Jobs currently holding leases |
| Lease expired total | Jobs reclaimed after lease expiration |
| Stale completion rejected total | Stale workers rejected by fencing |
| Lease renewal failure total | Heartbeats failing to renew |
| Outbox oldest age | Longest-waiting job |
| Send attempt outcome | success, timeout, 429, server error, permanent error |

Do not use arbitrary notification IDs or worker IDs as Prometheus labels. Those IDs belong in structured logs/traces. Metric labels should be bounded values such as outcome, error category, and transport.

## 26. Design mistakes to avoid

| Mistake | Consequence | Fix |
|---|---|---|
| SELECT then UPDATE in two transactions | Two workers claim the same row | Atomic claim in one transaction |
| Holding row locks while calling Slack | Long locks, exhausted connection pool | Commit lease before sending |
| No lease expiry | Jobs stuck forever if worker dies | Bounded lease and reclaim |
| No fencing token | Old worker overwrites newer outcome | Conditional update with token |
| Claiming oversized batches | Leases expire before worker reaches tail jobs | Batch size near free slots |
| Using local clocks for leases | Clock-skewed instances compete for ownership | Use database clock |
| Treating timeouts as guaranteed unsent | Retries can create duplicate messages | Record UNKNOWN and reconcile |
| Promising exactly-once solely via outbox | Ignores database/Slack boundary | Design at-least-once and idempotency |
| Retrying by sleeping in worker | Occupies worker thread and loses schedule on restart | Persist available_at durably |
| Not testing on production-compatible DB | Tests fail to reproduce real locking | Testcontainers with matching DB engine |

## 27. Checklist before running multiple workers

- [ ] Business change and outbox insert execute in the same transaction.
- [ ] Outbox has an appropriate unique idempotency key.
- [ ] Claims use atomic locking, such as **FOR UPDATE SKIP LOCKED**.
- [ ] Claim transaction commits before calling Slack.
- [ ] Leases include owner, expiry, and fencing token.
- [ ] Worker ID is unique per process incarnation.
- [ ] Lease renewal succeeds only for the current owner/token.
- [ ] All outcome updates use conditional updates checked against the fencing token.
- [ ] HTTP timeout is shorter than lease duration with an appropriate margin.
- [ ] Batch size does not exceed concurrent processing capacity.
- [ ] Retries are persisted via `available_at` without sleeping on worker threads.
- [ ] Timeouts are treated as unknown outcomes whenever Slack may have received the request.
- [ ] Dashboards monitor expired leases, stale completions, and queue age.
- [ ] Integration tests run against the database engine used in production.
- [ ] Concurrent dual-worker claims, crashes, reclaims, and duplicate boundaries are tested.

The outbox ensures notification intents are never decoupled from business transactions; leases let workers recover from crashes; fencing tokens prevent stale workers from overwriting newer states. These three mechanisms coordinate so multiple workers process queues safely. Because Slack calls occur outside transactions without a universal exactly-once guarantee, design for at-least-once, maintain application-layer idempotency, and test crash boundaries where duplicates can arise.

## References

- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html)
- [PostgreSQL: SELECT locking clause](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)
- [PostgreSQL: Explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [Spring Framework: Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Slack: Sending messages](https://docs.slack.dev/messaging/sending-messages/)
