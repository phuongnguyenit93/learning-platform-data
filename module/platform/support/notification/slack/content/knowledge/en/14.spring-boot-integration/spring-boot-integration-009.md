# Post-Commit Events and Failure Windows Before Delivery

A Java/Spring application often updates business data inside a transaction and then sends a Slack notification to report the result. If Slack is called before the transaction commits, recipients may receive an alert for a change that ultimately rolls back. If the application only waits until the transaction commits and then sends, it can still crash after commit but before the request reaches Slack; the data is persisted, yet the notification is lost.

For `SUPPORT_NOTIFICATION_SLACK`, two goals must be distinguished: sending after commit to avoid false alerts, and durably persisting delivery intent to recover when a process stops. `@TransactionalEventListener(phase = AFTER_COMMIT)` solves ordering within the transaction lifecycle. A transactional outbox closes the gap between database commit and Slack delivery.

## 1. Why Not Send to Slack Inside the Business Transaction?

Suppose a service processes a payment transaction:

1. Read and update the payment record.
2. Send a `Payment failed` notification to Slack.
3. The transaction hits a write error and rolls back.

Slack has already received the alert while the database stores no matching result. On-call engineers may start investigating a business incident that never actually committed. Furthermore, making HTTP calls inside a transaction holds database connections and locks longer, increasing transaction duration, timeout risk, and connection pool pressure.

Therefore, do not perform network calls to Slack inside a business-data write transaction. Establish a clear boundary after a successful commit before sending notifications. However, merely moving the call after commit does not guarantee zero lost notifications; examine the failure window in the next section.

## 2. The Gap Between Commit and Send

Suppose the application uses a post-commit callback:

1. The database commits the business change successfully.
2. Spring invokes the post-commit listener.
3. The process is killed, the host loses power, or the container restarts before the listener sends the Slack request.

Result: business state was saved, but Slack never received the notification. The database and Slack are two independent systems; a database transaction cannot roll back or automatically replay an unsent HTTP request.

```mermaid
sequenceDiagram
    participant A as Spring service
    participant DB as Database
    participant L as AFTER_COMMIT listener
    participant S as Slack
    A->>DB: Write business change
    DB-->>A: COMMIT succeeded
    A->>L: Run post-commit callback
    Note over A,L: Process may stop here
    L->>S: Send Slack message
    S-->>L: Response
```

`AFTER_COMMIT` ensures the listener only runs after a transaction commits successfully when an active transaction exists and the listener is properly registered. It does not turn an in-memory callback into a durable queue. If the process stops before the callback finishes, no durable record exists to automatically remind the system to resend.

## 3. Using `@TransactionalEventListener` When Running After Commit

Spring provides `@TransactionalEventListener` to bind a listener to a transaction phase. Common phases:

| Phase | Execution timing | Use case |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the transaction commits | Validation or work that must complete before commit; do not use to send external notifications as if commit were guaranteed |
| `AFTER_COMMIT` | After successful commit | Emit signals or run side effects that should happen only once data is committed |
| `AFTER_ROLLBACK` | After rollback | Record or handle consequences of a failed transaction |
| `AFTER_COMPLETION` | After the transaction finishes, whether commit or rollback | Clean up resources or perform actions independent of commit outcome |

Example event declaration:

```java
public record PaymentFailedEvent(
    String eventId,
    String paymentReference,
    String reason,
    String channelId
) {}
```

Service publishing the event inside a transaction:

```java
@Service
public class PaymentService {
    private final ApplicationEventPublisher events;
    private final PaymentRepository payments;

    public PaymentService(
        ApplicationEventPublisher events,
        PaymentRepository payments
    ) {
        this.events = events;
        this.payments = payments;
    }

    @Transactional
    public void markFailed(String paymentId, String reason) {
        Payment payment = payments.findById(paymentId).orElseThrow();
        payment.markFailed(reason);

        events.publishEvent(new PaymentFailedEvent(
            payment.getEventId(),
            payment.getSafeReference(),
            reason,
            "C_PAYMENTS_ALERTS"
        ));
    }
}
```

Listener sending after commit:

```java
@Component
public class PaymentSlackListener {
    private final NotificationSender sender;

    public PaymentSlackListener(NotificationSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPaymentFailed(PaymentFailedEvent event) {
        sender.send(new NotificationMessage(
            event.eventId(),
            event.channelId(),
            "Payment failed: " + event.paymentReference()
                + ". Reason: " + event.reason()
        ));
    }
}
```

The example above illustrates a post-commit callback for best-effort notifications. In production, `channelId` should come from a route resolver and be validated per environment/event. Do not include card data, personal information, or secrets in events and Slack messages.

### Conditions to Keep in Mind

- By default, `@TransactionalEventListener` binds the listener only to an active transaction. If an event is published outside a transaction, the listener does not run by default.
- `fallbackExecution = true` allows the listener to run when no transaction is active. With this option enabled, you cannot assume the event came from a committed business transaction.
- `AFTER_COMMIT` runs only after a successful commit; if the transaction rolls back, the listener does not run.
- If the listener calls Slack synchronously, delivery time can delay the request's completion path even though the database has committed.
- Errors in a post-commit listener cannot roll back already-committed data. Handle delivery errors separately so callers are not misled into thinking the business operation was not saved.

Another consideration: immediately after commit, Spring may still hold transactional resources such as connections in a synchronization state until callbacks finish. If the listener needs to write additional delivery state or logs to the database, do not assume those writes will commit with the just-completed transaction. Use a separate service with `@Transactional(propagation = Propagation.REQUIRES_NEW)` for new records, or better yet, use an outbox written inside the original business transaction. Do not place critical database writes in a post-commit listener without defining transaction boundaries clearly.

## 4. Limitations of Synchronous Listeners and `@Async`

Spring application events are processed synchronously on the publishing thread by default, unless an executor or asynchronous listener is configured. With `AFTER_COMMIT`, a synchronous listener runs once the transaction commits. Calling Slack directly can force the business request to wait for Slack's network response.

You can use `@Async` to offload sending to an executor:

```java
@EnableAsync
@Configuration
class AsyncConfiguration {}

@Component
public class AsyncPaymentSlackListener {
    private final NotificationSender sender;

    public AsyncPaymentSlackListener(NotificationSender sender) {
        this.sender = sender;
    }

    @Async("notificationExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPaymentFailed(PaymentFailedEvent event) {
        sender.send(new NotificationMessage(
            event.eventId(), event.channelId(),
            "Payment failed: " + event.paymentReference()
        ));
    }
}
```

The executor must be configured with appropriate thread bounds, queue capacity, rejection policy, and monitoring. `@Async` reduces wait time on the business thread, but tasks sit in an in-process queue. If the process stops before the executor finishes, in-memory tasks can be lost. Therefore, `@Async` is not a durable delivery guarantee.

Additionally, exceptions thrown inside an `@Async` method are not thrown back to the caller like normal synchronous calls. Configure exception handling for async tasks, persist failure status, and provide a retry mechanism. Without durable storage, retries live only for the lifetime of the process.

## 5. Transactional Outbox Closes the Failure Window

Transactional outbox persists notification delivery intent in the same database transaction as business changes. After the transaction commits, a separate worker reads the outbox and delivers to Slack.

Two writes are committed together:

- The business record is updated.
- An outbox record describing the notification to send is created.

If the transaction rolls back, both the business change and the outbox record roll back. If the transaction commits and the process stops, the outbox record remains in the database; a worker can send it after the application restarts.

```mermaid
flowchart TD
    A[Business service] --> B[Database transaction]
    B --> C[Update business data]
    B --> D[Insert outbox event]
    C --> E{Commit?}
    D --> E
    E -->|Rollback| F[No business change and no outbox row]
    E -->|Commit| G[Durable outbox row]
    G --> H[Dispatcher / worker]
    H --> I[Slack Web API]
    I --> J[Mark delivered or schedule retry]
```

An outbox narrows the gap between commit and delivery because the event to send is saved atomically in the same transaction. It does not put the database and Slack into a distributed transaction; the worker must still handle retries and uncertain outcomes.

## 6. Creating an Outbox Record in the Same Transaction

Simple PostgreSQL schema example:

```sql
CREATE TABLE notification_outbox (
    id UUID PRIMARY KEY,
    event_type VARCHAR(120) NOT NULL,
    aggregate_id VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    locked_by VARCHAR(120),
    locked_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX idx_notification_outbox_ready
    ON notification_outbox (status, next_attempt_at, created_at);
```

The payload should be a minimal snapshot sufficient to build the message—such as event ID, event type, service, environment, severity, channel route key, and safe reference code. Never store bot tokens, webhook URLs, or sensitive payment data in the outbox.

In the business service, write to the outbox using the same transaction manager and database:

```java
@Service
public class PaymentService {
    private final PaymentRepository payments;
    private final NotificationOutboxRepository outbox;

    @Transactional
    public void markFailed(String paymentId, String reason) {
        Payment payment = payments.findById(paymentId).orElseThrow();
        payment.markFailed(reason);

        var event = new PaymentFailedNotification(
            UUID.randomUUID().toString(),
            payment.getId(),
            payment.getSafeReference(),
            reason
        );

        outbox.save(NotificationOutbox.pending(
            UUID.fromString(event.eventId()),
            "PAYMENT_FAILED",
            payment.getId(),
            serialize(event)
        ));
    }
}
```

`serialize` in the example represents converting the DTO to JSON and handling serialization failures. Generate a stable event ID from business data or a new UUID for the specific event, ensuring retries always reuse the same event ID. `PaymentRepository` and `NotificationOutboxRepository` must participate in the same transaction manager; writing across two separate databases loses the atomicity shown in the example.

Do not wait until `AFTER_COMMIT` to insert the outbox record. By then, the business change has already committed; the process can stop before writing the outbox, leaving the failure window open. Insert the outbox row inside the business transaction itself.

## 7. Worker Reading the Outbox and Sending to Slack

A scheduled dispatcher or separate consumer can fetch due records, claim them, commit ownership, and call Slack outside any transaction. Never hold row locks or database transactions open across an HTTP request.

With PostgreSQL, one way to claim a batch is using `FOR UPDATE SKIP LOCKED` in a short transaction:

```sql
WITH candidates AS (
    SELECT id
    FROM notification_outbox
    WHERE (
        status IN ('PENDING', 'RETRY_WAIT')
        AND next_attempt_at <= CURRENT_TIMESTAMP
    ) OR (
        status = 'SENDING'
        AND locked_until < CURRENT_TIMESTAMP
    )
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE notification_outbox AS o
SET status = 'SENDING',
    attempts = attempts + 1,
    locked_by = :worker_id,
    locked_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds'
FROM candidates
WHERE o.id = candidates.id
RETURNING o.*;
```

After the claim transaction commits, the worker sends each message via the Slack adapter. When Slack reports success (`ok: true` for Web API), the worker updates `status = 'SENT'`, `sent_at`, clears the lease, and stores `channel`/message timestamp if needed. On transient errors, transition to `RETRY_WAIT`, compute `next_attempt_at`, and record a sanitized error code. Unrecoverable errors after max attempts or configuration errors should move to `DEAD`/dead-letter for operator handling.

`locked_until` acts as a lease so another worker can take over if the current worker crashes. Lease duration must exceed normal delivery time and can be renewed for long batches. If a request outlives the lease and another worker claims the same record, duplicate delivery can happen; bound HTTP timeouts, renew leases, or verify ownership before writing results.

## 8. Retries, Timeouts, and Duplicate Risk

An outbox prevents losing delivery intent, but cannot guarantee exactly-once delivery between the database and Slack. Consider this scenario:

1. Worker sends `chat.postMessage`.
2. Slack creates the message successfully.
3. The response is lost or the worker dies before updating the outbox to `SENT`.
4. The lease expires; another worker resends the same event.

Slack may receive two messages because the first send succeeded without the database knowing. This is normal in HTTP integrations when results are lost between two systems. An outbox typically provides an **at-least-once attempt** model; the application must tolerate or mitigate duplicates.

Measures to reduce duplicates:

- Use a stable event ID and include a short reference code in the message so operators can recognize retries of the same event.
- Record attempt history, responses, `channel`, and `ts` when received.
- For updates targeting the same original message (`chat.update`), create versioned snapshots and retry only the latest snapshot; avoid sending stale states.
- Do not assume the Slack Web API deduplicates requests merely because the application sends the same event ID; rely only on idempotency mechanisms actually supported by the API, if any.
- On timeouts, mark the outcome uncertain or hold the attempt for reconciliation before retrying according to business policy.

Error classification for retry decisions:

| Result | Handling |
| --- | --- |
| Slack returns `ok: true` | Mark `SENT` and store `channel`/`ts` |
| HTTP 429 | Read `Retry-After` and schedule retry after the requested wait |
| HTTP 5xx or transient network error | Bounded backoff with jitter; account for possibility that the prior call was already processed by Slack |
| Timeout or connection reset | Uncertain outcome; weigh duplicate risk before resending |
| `missing_scope`, `invalid_auth`, `channel_not_found` | Configuration/permission error; do not retry continuously, raise operational alert |
| Invalid payload | Mark unrecoverable until payload is fixed |

## 9. How to Combine `AFTER_COMMIT` with an Outbox

Transactional outbox does not strictly require `@TransactionalEventListener`. Workers can poll the database on a schedule. If lower latency is desired, the application can emit a post-commit Spring event to wake up the dispatcher while keeping the outbox as the durable source:

1. Write business data and outbox row in the same transaction.
2. After commit, emit an in-process signal so the dispatcher checks the outbox sooner.
3. If the signal is lost due to process termination, scheduled polling still discovers the unsent row.
4. The dispatcher claims the record, sends to Slack, and updates the result.

The post-commit signal is purely a latency optimization, not the sole source of truth. For example, a listener may simply call `outboxWakeup.signal()` to wake the worker, while the worker still reads records from the database. Without the wakeup, scheduled polling keeps working.

Do not place the entire payload solely inside an in-memory Spring event and rely on `@Async` to process it. Persist the outbox payload before commit so workers can recover after restarts.

## 10. Separating Business Status and Notification Status

A Slack delivery failure must not alter the committed business outcome. Track two separate lifecycles:

| Business lifecycle | Notification lifecycle |
| --- | --- |
| `PAYMENT_FAILED` | `PENDING` |
| `DEPLOYMENT_SUCCEEDED` | `SENDING` |
| `ORDER_CANCELLED` | `SENT` or `RETRY_WAIT` |
| Business outcome completed | `DEAD` if delivery is unrecoverable |

Do not roll back a payment or deployment just because Slack did not respond. Instead, keep the outbox record and surface the delivery failure on an operational dashboard. If alerting is mandatory by process, provide a fallback channel or independent escalation; never make Slack a commit condition for core business logic.

## 11. Testing the Failure Window

The most critical test is proving notifications still get processed after transaction commit even if the process stops before the worker sends.

| Scenario | Expected result |
| --- | --- |
| Business transaction commits | Business row and outbox row coexist |
| Transaction rolls back | Neither business update nor outbox event exists |
| Process stops right after commit | Outbox row survives restart and worker can send it |
| `AFTER_COMMIT` listener on rollback | Listener is not invoked |
| Event published outside transaction with default listener | Listener does not run without a transaction |
| Worker dies after claiming | Lease expires and another worker can take over |
| Slack returns `ok: true`, worker writes `SENT` | Outbox is marked delivered |
| Slack receives message but response is lost | System records potential duplicate and handles per policy |
| Slack returns 429 | Honors `Retry-After`, does not retry early |
| Slack missing scope or bad channel | Moves configuration error to dead-letter/investigation |
| Two workers poll batch simultaneously | Do not claim the same record concurrently while lease is active |

In integration tests, use a real database or Testcontainers to verify transactions and locking; mock the Slack Web API to simulate responses, timeouts, and 429s. Add a dispatcher restart/recovery test: create an outbox row, stop the worker before sending, restart the worker, and verify the row gets processed. Do not test only that a listener is called within a live process.

## 12. Monitoring Queues and Operations

The outbox is part of production infrastructure and needs observability:

- Counts of `PENDING`, `RETRY_WAIT`, `SENDING`, and `DEAD` records.
- Age of the oldest unsent record (oldest pending age).
- Average attempt counts and records exceeding retry thresholds.
- Rates of Slack API `429`, `5xx`, permission, or channel errors.
- Time from transaction commit until Slack accepts the message.
- Expired leases and records taken over by other workers.

Alert when backlog grows abnormally or oldest pending age breaches SLA. Maintain a procedure to replay dead-letter records after configuration fixes while preserving event IDs and attempt history. Clean up delivered records per retention and audit policy; never purge unprocessed or actively leased records.

Outbox payloads may contain business data. Store only minimal fields, encrypt or restrict access per security requirements, apply appropriate retention windows, and never store Slack credentials. If storing rendered message content, strip personal data and secrets before writing.

## 13. Guiding Principles

- Never call Slack inside a business transaction.
- Use `@TransactionalEventListener(AFTER_COMMIT)` for post-commit callbacks when best-effort semantics and in-memory event limits are acceptable.
- Never treat `@Async` as a durable queue; tasks can be lost when the process stops.
- For notifications that must recover across restarts, write an outbox row in the same transaction as business changes.
- Workers claim outbox rows via lease/locking, call Slack outside database transactions, and update outcomes afterward.
- Handle retries by error category, respect `Retry-After`, and route configuration errors to dead-letter.
- Design for at-least-once delivery; manage duplicates via event IDs, attempt history, and reconciliation policies.
- Track business status and Slack delivery status separately.
- Monitor backlog, oldest pending age, retries, and terminal failures.

`AFTER_COMMIT` ensures notifications fire only after business data is committed. Transactional outbox supplies the missing piece: durably persisting delivery intent in the same transaction so workers can resume after process crashes. Combining both mechanisms in their proper roles helps Java/Spring systems reduce false alerts, avoid lost notifications during failure windows, and operate controlled retries.
