# Decoupling Slack Failures from the Primary Business Transaction Outcome

A business transaction in a Java/Spring application can succeed even when Slack is failing or unable to accept notifications. For example, the system has recorded an order and deducted inventory successfully; Slack returning an error when notifying the operations team does not make the order fail. If Slack delivery is placed in the same processing flow and network errors roll back the transaction, a secondary notification channel becomes a deciding condition for core business operations.

For the `SUPPORT_NOTIFICATION_SLACK` service, separate business outcomes from notification delivery status. The primary transaction is responsible for saving consistent business state; Slack delivery runs after commit with separate status tracking, retries, and operational alerts. For notifications requiring high reliability, the Transactional Outbox pattern writes the event to send in the same database transaction as business changes, and an independent worker delivers to Slack afterward.

## 1. Why Not Send to Slack Inside the Business Transaction?

Suppose an order creation request executes these steps:

1. Validate cart and inventory.
2. Write the order to the database.
3. Update inventory quantities.
4. Call Slack to notify the operations team.
5. Commit the transaction.

If Slack times out at step 4, the transaction may roll back even though business data is valid. Conversely, if Slack receives the notification but the database commit fails at step 5, on-call staff may see an alert for an order that does not exist. Both scenarios create inconsistent state.

Making external network calls inside a transaction also holds database connections and locks open longer. When Slack is slow or rate-limiting, other transactions may queue up, reducing throughput of the primary system.

| Implementation approach | Risk |
|---|---|
| Send to Slack before commit | Slack may receive notifications for data that later rolls back |
| Send to Slack after commit within the same request | Slack errors can make the API return an error despite committed business data; user retries may duplicate business actions |
| Send to Slack inside the transaction and catch exceptions | Transaction is still prolonged; delivery state is poorly managed if exceptions are merely swallowed |
| Separate Slack sending as a post-commit task | Slack errors do not roll back business data; must handle process termination between commit and send |
| Transactional Outbox | Writes delivery intent in the same business transaction, then processes independently with retries |

The goal is not to ignore Slack errors. The application must record errors and continue handling notifications under its own policy, while the primary transaction outcome accurately reflects committed state.

## 2. Distinguishing Three Statuses

Do not use a single status field to represent both business state and notification state.

| Status | Examples | Who decides? |
|---|---|---|
| Business outcome | `ORDER_CREATED`, `PAYMENT_DECLINED`, `INVENTORY_RESERVED` | Domain service and primary transaction |
| Notification request state | `PENDING`, `READY`, `CANCELLED` | Transaction creating the event or outbox row |
| Slack delivery state | `SENT`, `RETRY_WAIT`, `FAILED`, `UNKNOWN` | Slack delivery worker and result handler |

For example, an order can be in `CREATED` state while its Slack notification is in `RETRY_WAIT` because Slack returned HTTP 429. These two states do not contradict each other: the order was created, and the notification is waiting to be retried.

Do not flip an order to `FAILED` simply because notification delivery failed. If business logic truly depends on Slack—such as requiring operator approval before proceeding—model that approval step as an explicit business state. Do not treat successful message delivery as proof that a human approved.

## 3. Simple Approach: Sending After Transaction Commit

For notifications where rare loss is acceptable if the application stops at the exact moment, you can use Spring application events combined with `TransactionalEventListener` in the `AFTER_COMMIT` phase. The listener runs only after the publishing transaction commits successfully.

~~~java
public record OrderPlacedEvent(
    String orderId,
    String customerReference,
    String destinationKey
) {}
~~~

Publishing the event in the business service:

~~~java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public Order createOrder(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));

        events.publishEvent(new OrderPlacedEvent(
            order.getId(),
            order.getCustomerReference(),
            "order-operations"
        ));

        return order;
    }
}
~~~

Receiving the event after commit and sending asynchronously:

~~~java
@Component
public class OrderSlackNotificationListener {
    private final SlackNotificationSender sender;
    private final NotificationFailureRecorder failures;

    public OrderSlackNotificationListener(
        SlackNotificationSender sender,
        NotificationFailureRecorder failures
    ) {
        this.sender = sender;
        this.failures = failures;
    }

    @Async("slackNotificationExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderPlaced(OrderPlacedEvent event) {
        try {
            sender.sendOrderCreated(event);
        } catch (Exception ex) {
            failures.record(event.orderId(), "ORDER_CREATED", ex);
        }
    }
}
~~~

The snippet requires `@EnableAsync` configuration and a bounded executor with finite threads and queue. Do not use an unbounded executor because slow Slack responses can pile up tasks and exhaust memory. The listener method should reside in a separate bean so the Spring proxy applies `@Async`; calling an `@Async` method from another method in the same object bypasses the proxy.

### Limitations of `AFTER_COMMIT`

`AFTER_COMMIT` guarantees the listener does not run when the transaction rolls back. However, an in-memory event is not a durable queue. If the process stops after the database commit but before the listener sends, the event can be lost. Similarly, if the executor fills up or the application shuts down abruptly, unprocessed tasks may be dropped.

Therefore, this approach fits best-effort notifications, such as secondary messages that can be reconstructed from business data. For critical alerts requiring a durable record of delivery intent, use a Transactional Outbox.

## 4. Transactional Outbox: Persisting Delivery Intent in the Same Transaction

Transactional Outbox stores an event record in the same database transaction as business changes. If the transaction commits, both business data and the outbox record exist together. If it rolls back, both are discarded. A separate worker reads unprocessed records and sends to Slack afterward.

~~~mermaid
flowchart TD
    A[REST request / business event] --> B[Business service]
    B --> C[Database transaction]
    C --> D[Save business data]
    C --> E[Save notification outbox row]
    D --> F[Commit]
    E --> F
    F --> G[Outbox worker]
    G --> H[Resolve installation and destination]
    H --> I[Send Slack message]
    I --> J{Delivery result}
    J -->|Success| K[Mark SENT]
    J -->|Retryable| L[Set nextAttemptAt]
    J -->|Permanent failure| M[Mark FAILED / dead letter]
~~~

The Slack delivery worker does not participate in the order creation transaction. Thus, Slack timeouts or authentication errors cannot roll back committed orders. The outbox record remains available for retries, investigation, or dead-lettering when automatic recovery is not possible.

### Minimal Outbox Schema

An outbox table can store the following fields:

| Field | Meaning |
|---|---|
| `id` | Unique ID of the notification event |
| `event_type` | Notification type, e.g., `ORDER_CREATED` |
| `aggregate_id` | Order, incident, or business entity ID |
| `destination_key` | Internal destination key, not a token or webhook URL |
| `payload` | Data needed to build the message, stripped of unnecessary secrets |
| `status` | `PENDING`, `PROCESSING`, `SENT`, `RETRY_WAIT`, `FAILED` |
| `attempts` | Number of send attempts |
| `next_attempt_at` | Earliest timestamp eligible for retry |
| `created_at` / `sent_at` | Creation and successful delivery timestamps |
| `last_error_code` | Normalized error code, containing no credentials |

Do not store bot tokens or Incoming Webhook URLs directly in the outbox payload. The worker uses `destination_key` to look up the installation, channel, and secret reference at send time. If destinations change, define an explicit rule for whether to use current configuration or a snapshot captured when the event occurred.

### Writing Business Data and Outbox in the Same Transaction

~~~java
@Service
public class PaymentService {
    private final PaymentRepository payments;
    private final NotificationOutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public PaymentService(
        PaymentRepository payments,
        NotificationOutboxRepository outbox,
        ObjectMapper objectMapper
    ) {
        this.payments = payments;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public PaymentResult recordPayment(PaymentCommand command) {
        Payment payment = payments.save(Payment.from(command));

        PaymentFailedNotice notice = new PaymentFailedNotice(
            payment.getId(),
            payment.getReference(),
            payment.getFailureCode()
        );

        outbox.save(NotificationOutbox.pending(
            UUID.randomUUID(),
            "PAYMENT_FAILED",
            payment.getId(),
            "payment-operations",
            serialize(notice)
        ));

        return PaymentResult.from(payment);
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize outbox event", ex);
        }
    }
}
~~~

If payload serialization fails, the business transaction rolls back because the outbox event must be created atomically with that change. This is an internal event-creation failure, unlike a Slack delivery failure occurring after commit. The payload should be a small, versioned DTO containing no secret data.

### Outbox Processing Worker

The worker can run via `@Scheduled` or as a background consumer. When multiple instances run concurrently, records must be claimed safely to prevent two workers from sending the same outbox row. You can use optimistic locking, a `PROCESSING` state with a lease timeout, or locking queries such as `SELECT ... FOR UPDATE SKIP LOCKED` if supported by the database.

~~~java
@Component
public class SlackOutboxWorker {
    private final OutboxClaimService claims;
    private final SlackNotificationSender sender;
    private final OutboxResultService results;

    public SlackOutboxWorker(
        OutboxClaimService claims,
        SlackNotificationSender sender,
        OutboxResultService results
    ) {
        this.claims = claims;
        this.sender = sender;
        this.results = results;
    }

    @Scheduled(fixedDelayString = "${notifications.outbox.poll-delay:1000}")
    public void poll() {
        for (NotificationOutbox item : claims.claimBatch(20)) {
            try {
                sender.send(item);
                results.markSent(item.getId());
            } catch (RetryableSlackException ex) {
                results.scheduleRetry(item.getId(), ex.retryAfter());
            } catch (PermanentSlackException ex) {
                results.markFailed(item.getId(), ex.safeCode());
            } catch (Exception ex) {
                results.scheduleRetry(item.getId(), null);
            }
        }
    }
}
~~~

This is an illustrative skeleton; `claimBatch`, `markSent`, and `scheduleRetry` must use appropriate transactions and locking/lease mechanisms. Do not hold a database transaction open while calling Slack. Claim records in a short transaction, commit the `PROCESSING` state, perform the network call outside any transaction, and record the outcome in a separate transaction.

## 5. Classifying Slack Errors for Retry Decisions

Not all Slack delivery errors are self-healing. The sender should translate SDK/HTTP errors into clear categories so the worker applies the right policy.

| Error group | Examples | Action |
|---|---|---|
| Rate limit | HTTP 429, `Retry-After` | Set `next_attempt_at` per Slack's requested wait time |
| Transient error | HTTP 5xx, connection, DNS, or timeout error | Bounded retries with exponential backoff and jitter |
| Credential | `invalid_auth`, `token_revoked` | Stop retrying quickly; flag installation as needing re-authorization |
| Missing scope | `missing_scope` | Permanent/configuration failure until scopes are granted |
| Invalid destination | `channel_not_found`, `not_in_channel`, `is_archived` | Inspect destination, membership, and configuration; do not retry continuously |
| Invalid payload | `invalid_blocks`, `invalid_arguments` | Fix data/template; move to `FAILED` or dead-letter |
| Uncertain outcome | Timeout after Slack may have received the request | Record `UNKNOWN` and reconcile before resending if duplicates matter |

The Slack Web API can return HTTP 200 with JSON containing `ok=false`. Therefore, the sender must check both transport status and method result, such as `response.isOk()` in the Java Slack SDK. For Incoming Webhooks, check HTTP status and body per the webhook contract.

### Backoff and `Retry-After`

For transient errors, a common policy is exponential backoff with jitter—increasing wait intervals across attempts with an upper cap. When Slack returns 429, `Retry-After` is the minimum wait duration; do not resend earlier than that value. Add jitter after the permitted wait so multiple workers do not burst simultaneously.

Cap retry attempts and outbox record lifetime. Once exceeded, transition to `FAILED`/dead-letter, record a safe error code, and emit a metric or alert for operations. Do not let one failing notification clog the queue indefinitely and block other notifications.

## 6. Timeouts and Duplicate Risk

A timeout does not confirm whether Slack received the message. The request may never have reached Slack, or Slack may have posted the message while the response was lost in transit. If the worker retries immediately, recipients may see two identical notifications.

An outbox guarantees that the business event and delivery intent are stored durably and lets workers manage retries. However, an outbox does not automatically yield exactly-once delivery to Slack. The network call and database commit are not part of a distributed transaction, so an uncertainty window remains.

To reduce duplicates:

- Use a stable outbox event ID and an appropriate unique constraint tied to the business event so duplicate jobs are not created for the same event.
- Include a business reference ID in message content or metadata for reconciliation.
- Persist a `SENDING` status before calling Slack and write the outcome after receiving the response.
- For timeouts with uncertain outcome, mark `UNKNOWN`; consider history reconciliation or manual verification before retrying when duplicate notifications carry high impact.
- Do not treat recording `SENT` in the database as absolute proof Slack created only one message if the process can stop after Slack accepts the call but before updating the outbox.

Design for at-least-once delivery with deduplication-friendly content or an explicit reconciliation workflow. Do not claim exactly-once delivery without end-to-end idempotency support.

## 7. Why Not Just Use `try/catch`?

A naive approach is calling Slack inside the service and catching exceptions:

~~~java
try {
    slackSender.send(notification);
} catch (Exception ex) {
    log.warn("Slack notification failed");
}
~~~

This prevents the exception from bubbling up to the controller, but does not solve tracking or retrying. Without persisting the event or failure state, notifications can be silently lost. Excessively logging repeated Slack errors creates noise without recovering the lost notification.

If `try/catch` is used, at minimum:

- Catch only at the Slack integration boundary; never swallow business exceptions.
- Record event ID, destination key, error category, and timestamp.
- Create a retry or an investigable failure record.
- Never log tokens, webhook URLs, sensitive payloads, or customer data.
- Base the business response on the committed transaction; never report success if the business operation itself failed.

`try/catch` is an exception-handling technique, not a delivery durability mechanism. When notifications matter, use an outbox or a durable queue.

## 8. Configuring an Executor for `AFTER_COMMIT` Listeners

If choosing the best-effort event approach, configure a bounded executor. Example:

~~~java
@Configuration
@EnableAsync
public class SlackAsyncConfiguration {

    @Bean(name = "slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.CallerRunsPolicy()
        );
        executor.initialize();
        return executor;
    }
}
~~~

The numbers are illustrative; tune them for traffic, timeouts, and application resources. `CallerRunsPolicy` can force the event-publishing thread to execute the task when the queue is full; if you want to isolate request threads, pick an appropriate rejection policy and record rejected tasks. For notifications requiring durability, the executor is only the worker execution mechanism while the outbox remains the durable work store.

## 9. Observing and Operating Independently

Monitor Slack delivery as a separate pipeline. Useful metrics:

| Metric | Meaning |
|---|---|
| `outbox_pending_count` | Number of pending notifications |
| `outbox_oldest_pending_age` | Age of the oldest pending record |
| `slack_delivery_success_total` | Count of successful sends |
| `slack_delivery_failure_total` | Count of failed sends by error class |
| `slack_delivery_retry_total` | Count of retries |
| `slack_delivery_latency` | Latency of Slack calls |
| `slack_delivery_unknown_total` | Count of uncertain outcomes |
| `slack_rate_limit_total` | Count of 429 responses |

Logs should include event ID, aggregate ID, installation ID, destination key, method, attempt, and normalized error code. Do not log bot tokens, webhook URLs, signing secrets, upload URLs, or payloads containing sensitive data. Operational alerts can fire when backlog grows, oldest pending age crosses a threshold, or credential errors persist.

Separate Slack failure alerts from the very channel that is failing. If every failed Slack send generates another Slack notification, the system can create a feedback loop or noise storm. Use metrics, logs, a separate monitoring system, or a dead-letter dashboard to report delivery failures.

## 10. Testing to Guarantee Slack Errors Do Not Corrupt Business Outcomes

Tests must prove both sides: the business transaction resolves properly and notifications are tracked independently.

1. **Slack succeeds:** business transaction commits; outbox record transitions to `SENT`.
2. **Slack errors:** business transaction still commits; outbox retries or transitions to `FAILED` depending on error type.
3. **Transaction rolls back:** both business data and outbox record roll back; no false success notification is sent.
4. **`AFTER_COMMIT` listener:** listener does not run when the transaction rolls back.
5. **Process restart:** `PENDING`/`RETRY_WAIT` outbox rows remain in the database and the worker resumes processing after restart.
6. **Rate limit:** HTTP 429 honors `Retry-After` and prevents worker hammering.
7. **Permanent failure:** `missing_scope` or `channel_not_found` does not retry indefinitely.
8. **Timeout:** `UNKNOWN` outcomes are recorded and handled per reconciliation policy.
9. **Concurrency:** multiple workers do not claim the same outbox row simultaneously.
10. **Duplicate event:** application-side unique key/idempotency prevents creating multiple outbox records for the same event.
11. **Log redaction:** tokens, webhook URLs, and sensitive data never appear in logs.
12. **API contract:** Web API responses check `ok`; Incoming Webhooks check HTTP status/body.

An essential test for Transactional Outbox is simulating the sender throwing an error after the transaction has persisted the order and outbox row. Once the service completes, read the database to verify the order still exists and the outbox row was not lost. A separate rollback test should verify neither record is committed.

## 11. Choosing a Mechanism by Notification Criticality

| Need | Suitable mechanism | Trade-off |
|---|---|---|
| Secondary notification; loss tolerable if process stops | `AFTER_COMMIT` event and async executor | Easy to implement; not durable if process stops before listener runs |
| Critical notification needing retries across restarts | Transactional Outbox | Requires table, worker, claiming, retry, and backlog operations |
| System already has a durable message broker | Outbox publisher to broker, consumer sends to Slack | Adds broker dependency, but decouples load and scales consumers well |
| Notification reconstructible from current data | Periodic reconciliation or rebuild job | Works when an authoritative data source exists and latency is acceptable |

Not every notification needs the same delivery guarantee. Choose policies according to the impact of loss or duplication. Critical incident alerts and audit-related notifications generally need an outbox or durable queue; a convenience message may use `AFTER_COMMIT`.

## 12. Design Checklist

- Business transactions never call Slack directly while holding the transaction open.
- Business outcomes are never changed to `FAILED` solely because Slack rejected a message.
- Business state and delivery state are persisted separately.
- Choose `AFTER_COMMIT` for best-effort or Transactional Outbox for durable delivery.
- Outbox records are written in the same database transaction as business data.
- Workers claim records in a short transaction, call Slack outside the transaction, and record results in a separate transaction.
- Select installation, token, and destination matching the right workspace.
- Verify Web API response `ok` or Incoming Webhook HTTP status/body.
- Classify permanent vs. retryable errors; honor `Retry-After` and use backoff with jitter.
- Enforce attempt limits, dead-letter handling, backlog metrics, and `UNKNOWN` reconciliation workflows.
- Enforce keys against duplicate outbox events; do not claim exactly-once delivery without end-to-end support.
- Logs include correlation ID and safe error codes, containing no credentials.

Separating Slack failures from business transactions preserves accurate committed outcomes even during notification service outages. `AFTER_COMMIT` fits best-effort notifications; Transactional Outbox fits cases needing durable intent persistence and retries across restarts. Either way, the application must still monitor delivery status, classify errors, and guard against duplicates so alerts reach the right team without disrupting primary business flows.
