# Delivering Events in Spring with Defined Transaction Timing

In a DDD application, a business behavior can produce events for other components to react to. For instance, after an `Order` is confirmed, the system may need to update a read model, send a notification, create a shipping request, or emit an Integration Event to another system. The critical question is: when should listeners run relative to the transaction that persisted the `Order` changes?

If a listener runs before the transaction commits, it may perform external side effects even though primary data later rolls back. If a listener runs after commit, it knows the changes were saved successfully, yet failures in the listener cannot undo the already-committed transaction. If processed asynchronously, the application must also account for the process stopping after commit but before the listener finishes.

Spring provides Application Events and `@TransactionalEventListener` to tie listener execution timing to the transaction lifecycle. This lesson explains how to choose a phase, how transactions affect event delivery, the limitations of synchronous/asynchronous listeners, and when a Transactional Outbox is needed to guarantee durable event delivery.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Domain Events, Spring Application Events, and Integration Events.
- Publish events inside a transaction using `ApplicationEventPublisher`.
- Select the appropriate `TransactionPhase` for a listener.
- Understand the differences between `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.
- Know what happens when no transaction is active or when a transaction rolls back.
- Understand the impact of synchronous listeners, `@Async`, and exceptions.
- Open a new transaction when a post-commit listener needs to write data.
- Test commit/rollback behavior without relying on arbitrary wait times.
- Recognize why Spring events do not replace durable queues or an Outbox.
- Design event delivery with idempotency, observability, and recoverability.

## 1. Three Kinds of Events to Distinguish

The word "event" can refer to several different contracts. Distinguishing them clarifies who is allowed to receive them, what data is exposed, and what reliability is required.

### Domain Event

A Domain Event expresses a business fact that occurred within the domain model, such as `OrderConfirmed` or `SubscriptionCancelled`. It is typically created by an Aggregate when a valid behavior completes.

Domain Events belong to the language of their owning Bounded Context. They can contain IDs, timestamps, versions, and the data needed to describe what happened. Do not put HTTP, Kafka, or Spring annotations on Domain Event classes.

### Spring Application Event

A Spring Application Event is an in-process messaging mechanism within the same `ApplicationContext`/process. Publishers call `ApplicationEventPublisher.publishEvent(...)`; beans with matching listeners receive the event.

Application Events fit decoupling components within the same application. By themselves, they are not a message broker, have no durable storage, and do not guarantee event survival if the process stops.

A Domain Event can be translated into a Spring Application Event or published directly if the application chooses Spring as its dispatch mechanism. Either way, the domain model should remain independent of the framework.

A standard `@EventListener` is invoked when the event is published—meaning immediately in the default dispatch flow; it does not automatically wait for transaction commit. When timing must bind to a transaction, use `@TransactionalEventListener` and pick the appropriate phase.

### Integration Event

An Integration Event is a contract published across process or Bounded Context boundaries, such as `sales.order-confirmed.v1`. It needs a versioned schema, event ID, timestamp, correlation/causation metadata, and compatibility policies.

Integration Events are usually published to a broker or sent through an integration mechanism. Do not send entire internal object graphs or internal Domain Event classes directly to external consumers.

| Type | Scope | Purpose | Default Durability |
| --- | --- | --- | --- |
| Domain Event | Domain Model | Records business facts | Depends on application storage mechanism |
| Spring Application Event | Single process / `ApplicationContext` | Coordinates beans within an application | Not durable by default |
| Integration Event | Across processes / contexts | Publishes integration contracts | Depends on broker / Outbox |

## 2. Publishing Events Inside a Transaction

Suppose we have an Order confirmation use case. The Aggregate enforces rules, transitions state, and raises an event. The Application Service saves the Aggregate and publishes a Spring event within the same transaction:

```java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt
) {}

@Service
public class ConfirmOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public ConfirmOrderService(
        OrderRepository orders,
        ApplicationEventPublisher events,
        Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFound(orderId));

        Instant occurredAt = clock.instant();
        order.confirm(occurredAt);
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            order.id(),
            order.version(),
            occurredAt
        ));
    }
}
```

The event is published before the method exits and the transaction commits. That does not mean an `AFTER_COMMIT` listener runs at that exact `publishEvent` line. Spring registers the listener with the active transaction and invokes it at the selected phase when the transaction reaches that phase.

In the example, events should be immutable data carrying only the information listeners need. Avoid passing mutable Aggregates or JPA Entities directly: listeners could see further-mutated objects, accidentally trigger lazy loading, or depend on a closed persistence context.

If `aggregateVersion` is generated by the ORM on flush, do not assume the value immediately after `save` is already the final version. Use a domain-managed version or obtain the confirmed persistence version before writing the event/outbox.

### A Transaction Boundary Must Actually Exist

`@Transactional` is typically applied through Spring proxies. If one method in a bean calls another `@Transactional` method in the same bean, that internal call generally bypasses the proxy and the annotation may not start a transaction as expected.

Ensure use cases are called through the appropriate bean/proxy, a transaction manager is configured, and events are published while an active synchronous transaction exists. If an event is published outside a transaction, transactional listeners will not fire by default.

## 3. Spring's Four TransactionPhases

`@TransactionalEventListener` lets you bind a listener to a phase of the transaction lifecycle.

| Phase | Timing | When to Use |
| --- | --- | --- |
| BEFORE_COMMIT | Before the transaction commits | Need to perform local work belonging to the same commit |
| AFTER_COMMIT | After the transaction commits successfully | Reacting to committed changes |
| AFTER_ROLLBACK | After the transaction rolls back | Recording or handling post-rollback reactions |
| AFTER_COMPLETION | After the transaction finishes, whether committed or rolled back | Cleanup or observing transaction completion |

By default, `@TransactionalEventListener` uses `TransactionPhase.AFTER_COMMIT`.

### BEFORE_COMMIT

The listener runs during transaction completion before the actual commit occurs. If a synchronous listener throws an exception matching rollback rules, the error can roll back the transaction.

Use this phase when work belongs to the same transaction and must finish before commit. For example, validating or updating other local data in the same database can sit in the same transaction if it genuinely lies inside the same consistency boundary.

Do not use `BEFORE_COMMIT` to send emails, call webhooks, or publish to brokers as non-rollbackable side effects. If a message leaves the system and the transaction rolls back, external systems may act on uncommitted data.

### AFTER_COMMIT

The listener runs only when the transaction commits successfully. This fits reactions that only make sense once changes are persisted, such as invalidating caches, signaling an internal component, or kicking off follow-up work.

```java
@Component
public class OrderNotificationListener {
    private final NotificationService notifications;

    public OrderNotificationListener(
        NotificationService notifications
    ) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        notifications.notifyOrderConfirmed(event.orderId());
    }
}
```

If the transaction rolls back, this listener does not run. However, if the listener fails after commit, the `Order` change is already committed. You cannot roll back the old transaction to undo it.

With synchronous listeners, an exception thrown after commit may propagate back up the call/commit stack depending on dispatch and error handling. The caller might receive an exception even though the data committed. Therefore, never interpret "caller received an exception" as "the transaction definitely rolled back."

### AFTER_ROLLBACK

The listener runs only when the transaction rolls back. It can be useful for telemetry, logging failed attempts, or notifying an internal component that the transaction did not succeed.

```java
@Component
public class FailedOrderAttemptListener {
    private final FailureMetrics metrics;

    public FailedOrderAttemptListener(FailureMetrics metrics) {
        this.metrics = metrics;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void on(OrderConfirmationRequested event) {
        metrics.recordRollback(event.orderId());
    }
}
```

Do not use `AFTER_ROLLBACK` to compensate for a change that never committed. If the entire transaction rolled back, there is no local committed change to compensate. Nor should you rely on this listener for tasks requiring durable delivery: the process could stop before the callback executes.

### AFTER_COMPLETION

The listener runs once the transaction completes, regardless of commit or rollback. Useful for cleanup or telemetry that only needs to know the transaction finished.

If you need the specific outcome, inspect status through an appropriate abstraction or split listeners into `AFTER_COMMIT` and `AFTER_ROLLBACK`. Never assume `AFTER_COMPLETION` means commit succeeded.

## 4. How Are Listeners Handled When There Is No Transaction?

`@TransactionalEventListener` defaults to `fallbackExecution = false`. If a publisher emits an event without an active transaction, the listener is not invoked.

This preserves the meaning of the phase. An `AFTER_COMMIT` listener cannot wait for a commit if no transaction exists.

Fallback can be enabled:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
public void on(OrderConfirmed event) {
    // Runs immediately when no transaction is active.
}
```

When no transaction is active, the listener executes immediately via fallback instead of waiting for a transaction phase. Consequently, for the same event, execution timing depends on whether the publisher had a transaction.

Enable fallback only when both situations have valid semantics. Do not use it to mask a use case that ought to run inside a transaction but actually lacks one.

A safer approach is identifying explicitly which application service owns the transaction and ensuring events are published from that flow.

## 5. Choosing a Phase Based on Business Purpose

For example, the same `OrderConfirmed` event can trigger several reactions, not all needing the same phase.

| Task | Suggested Phase | Reason |
| --- | --- | --- |
| Check/update data in same transaction | BEFORE_COMMIT | Must succeed or roll back together |
| Evict cache after successful write | AFTER_COMMIT | Do not evict cache for rolled-back changes |
| Send internal signal after saving | AFTER_COMMIT | React only to committed state |
| Record metric for rolled-back attempt | AFTER_ROLLBACK | Interested only in transaction failure |
| Clean up temporary resources after any outcome | AFTER_COMPLETION | Runs after both commit and rollback |
| Send critical integration messages | Outbox | Must persist durably alongside data changes |

Phases do not replace consistency boundary design. If two changes must be atomic, place them in the same transaction on a data source supporting that transaction. When an effect leaves for an external system, callback phase only governs when it starts; it does not turn multiple systems into a distributed transaction.

## 6. Exceptions in Listeners and Their Impact on Transactions

Exception behavior depends on the phase and whether the listener is synchronous or asynchronous.

### Pre-Commit Exceptions

With `BEFORE_COMMIT`, synchronous listeners run on the commit path. Exceptions can fail the commit and roll back the transaction according to Spring's rollback rules. By default, `RuntimeException` and `Error` trigger rollback; checked exceptions require configured rollback rules if rollback is desired.

This means `BEFORE_COMMIT` listeners must be treated as part of the write operation. They need to be fast, deterministic, and free of external calls with uncontrolled latency.

### Post-Commit Exceptions

With `AFTER_COMMIT`, the primary data has already committed. A listener exception cannot convert an already-committed transaction into a rollback. If a synchronous listener throws an error, the caller may receive an error at the end of the commit path even though data was persisted.

This is dangerous if the client retries the command with a fresh idempotency key. The system could re-execute the action. Important commands need idempotency, and listeners need their own retry mechanisms if their effects must complete.

### Exceptions in Asynchronous Listeners

If a listener is dispatched via an executor, exceptions happen on a background thread. They do not return to the original transaction and cannot roll back committed transactions. Proper error handlers, retry policies, dead-letter queues, or observability are needed.

Never let an exception be silently swallowed. Log the event ID, aggregate ID, correlation ID, error type, and attempt count; avoid logging full sensitive payloads.

## 7. Writing to the Database in AFTER_COMMIT: When Is REQUIRES_NEW Needed?

After `AFTER_COMMIT`, the old transaction has already committed. Spring may still hold certain resources or persistence contexts bound to transaction synchronization until completion finishes, but additional changes will no longer commit under the old transaction.

If a listener needs to write a new record to the database, open a new transaction using `Propagation.REQUIRES_NEW`.

```java
@Service
public class NotificationAuditWriter {
    private final NotificationAuditRepository audits;

    public NotificationAuditWriter(NotificationAuditRepository audits) {
        this.audits = audits;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(UUID orderId, Instant notifiedAt) {
        audits.save(new NotificationAudit(orderId, notifiedAt));
    }
}

@Component
public class OrderAuditListener {
    private final NotificationAuditWriter writer;
    private final Clock clock;

    public OrderAuditListener(
        NotificationAuditWriter writer,
        Clock clock
    ) {
        this.writer = writer;
        this.clock = clock;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        writer.record(event.orderId(), clock.instant());
    }
}
```

Extracting the writer into a separate bean ensures the call passes through a Spring proxy. Calling a `REQUIRES_NEW` method via self-invocation inside the same bean may fail to apply the transaction proxy.

`REQUIRES_NEW` creates an independent transaction. If it fails, the original `Order` transaction remains committed. Decide whether the listener retries, records a pending state, or escalates to operational handling.

Not every `AFTER_COMMIT` listener needs `REQUIRES_NEW`. Listeners that only call external APIs or emit signals may not need a database transaction. Open a new transaction only when persistence operations require independent commit.

## 8. Synchronous vs. Asynchronous Listeners

By default, Spring Application Event listeners run synchronously on the publishing thread unless configured asynchronously. With synchronous `@TransactionalEventListener`, the listener runs at the selected phase on the thread completing the transaction.

### Synchronous Listeners

Advantages:

- Straightforward execution flow.
- Exceptions can be observed directly in the publish/commit flow depending on phase.
- No executor or internal queue management required.
- Well suited for short, local work with clear semantics.

Trade-offs:

- Slow listeners prolong response latency or transaction completion time.
- A failing `AFTER_COMMIT` listener can expose an exception to the caller even though data committed.
- One slow listener delays subsequent listeners.

### Asynchronous Listeners with @Async

You can configure an executor and annotate the listener:

```java
@Configuration
@EnableAsync
public class AsyncEventConfiguration {
    @Bean("domainEventExecutor")
    public Executor domainEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("domain-event-");
        return executor;
    }
}

@Component
public class SearchProjectionListener {
    private final SearchProjectionUpdater updater;

    public SearchProjectionListener(SearchProjectionUpdater updater) {
        this.updater = updater;
    }

    @Async("domainEventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        updater.apply(event);
    }
}
```

When the listener is invoked, the original transaction has already committed. Background threads do not inherit the publishing thread's database transaction. If `updater` needs a transaction, it must open its own per its contract.

### Async Does Not Mean Durable

An in-process executor keeps queued tasks in memory. If the application commits an `Order`, schedules the listener, and the process stops before the listener runs, the event may never be processed. Full queues or rejected tasks also need monitoring and handling.

`@Async` decouples execution timing from the request thread; it does not replace a broker or Outbox. For critical emails, payments, shipping, or Integration Events that must not be lost, consider an Outbox.

### Watch Out for Proxies and Thread Context

- `@EnableAsync` must be enabled in configuration.
- Listener invocations must go through a proxy for async interception to work.
- Self-invocation bypasses proxy interception.
- Security context, MDC, and trace context may require a `TaskDecorator` or context propagation mechanism.
- Configure queue capacity, rejection policy, graceful shutdown, and metrics for the executor.
- Do not assume execution ordering across multiple async tasks.

If per-Aggregate ordering is required, include a sequence/version in events and let consumers enforce ordering rather than relying on thread scheduling.

## 9. Event Payloads, Ordering, and Idempotency

Events should be immutable, compact, and express facts that have occurred. An integration payload typically needs:

- A unique `eventId`.
- `eventType` and `schemaVersion`.
- `aggregateId` and `aggregateVersion` or event sequence.
- `occurredAt`.
- `correlationId` and `causationId`.
- The business data consumers need to react.

Do not include passwords, tokens, or full customer records simply because a listener might want them. Consumers should fetch additional details through approved APIs when truly necessary.

### Listeners Can Receive Duplicate Events

Publishing a Spring event twice invokes listeners twice. With an Outbox, a publisher may redeliver a message after a crash. Therefore, consumers performing side effects must be idempotent.

You can use `eventId` as a deduplication key and record it in the same transaction as the consumer's data changes. If the same `eventId` arrives with a different payload, treat it as a contract or data error—never apply it silently.

### Ordering Is Not Guaranteed by @Order Alone

`@Order` can sort listeners within a single dispatch mechanism when applicable conditions hold. It does not establish global ordering across threads, executors, brokers, or multiple application instances.

If consumers need to know which event is newer, use `aggregateVersion` or an event sequence. Projections needing only the latest state can ignore events with non-newer versions. Consumers that must apply every event need sequencing and gap-handling policies.

## 10. Spring Application Events Are Not a Transactional Outbox

This is the most critical boundary when designing event delivery.

`@TransactionalEventListener(AFTER_COMMIT)` guarantees the callback runs only after the transaction commits in a live process. It does not store the event durably and does not guarantee execution after a crash.

A failure scenario:

1. Database commits `OrderConfirmed`.
2. JVM stops immediately after commit.
3. Listener has not run or has not finished.
4. Order is confirmed, yet the email or integration message was never sent.

Conversely, sending a message to a broker before commit risks the broker receiving an event for a transaction that later rolls back.

### Transactional Outbox

The Outbox closes the dual-write gap by writing business data and event records in the same database transaction.

```mermaid
sequenceDiagram
    participant App as Application Service
    participant DB as Database
    participant Relay as Outbox Relay
    participant Broker
    participant Consumer

    App->>DB: Save Order + Outbox Event
    DB-->>App: Commit
    Relay->>DB: Read pending Outbox rows
    Relay->>Broker: Publish event
    Broker-->>Relay: Acknowledge
    Relay->>DB: Mark row as published
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Deduplicate and process
```

Main steps:

1. Application Service modifies the Aggregate.
2. Within the same transaction, write an Outbox row containing `eventId`, `eventType`, `schemaVersion`, `aggregateId`, payload, and `createdAt`.
3. Commit the database transaction.
4. A relay or CDC publisher reads the Outbox and sends messages.
5. After broker acknowledgment, the publisher marks the row sent or advances a checkpoint.
6. Consumer processes idempotently.

For example, the application service can write the Outbox using the same transaction manager and database as `Order`:

```java
@Service
public class ConfirmOrderWithOutbox {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final IntegrationEventMapper mapper;

    public ConfirmOrderWithOutbox(
        OrderRepository orders,
        OutboxRepository outbox,
        IntegrationEventMapper mapper
    ) {
        this.orders = orders;
        this.outbox = outbox;
        this.mapper = mapper;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFound(orderId));

        order.confirm();
        orders.save(order);

        for (DomainEvent event : order.pullDomainEvents()) {
            outbox.append(mapper.toOutboxRecord(
                event,
                order.id(),
                order.version()
            ));
        }
    }
}
```

`OutboxRepository.append` must write inside the same database transaction as the Aggregate. If the Outbox resides in a different database or transaction manager, this code no longer guarantees atomicity. When versions are determined only upon flush, obtain the persistence-confirmed version before building the record.

### Outbox Typically Delivers At-Least-Once

A publisher can send a message successfully and crash before marking the row published. On restart, it sends the event again. Hence an Outbox generally provides at-least-once delivery; consumers must deduplicate.

Do not claim end-to-end exactly-once solely because an Outbox is used. If a consumer updates its database and calls an external API, those two effects have separate failure boundaries. Use provider idempotency keys or suitable compensating workflows.

### Combining Spring Events and Outbox

Spring `AFTER_COMMIT` can serve as a wake-up signal for an Outbox relay to lower latency. Even then, the relay still needs polling/recovery or CDC to pick up unsent rows after restarts. The committed Outbox rows are the durable source of truth, not the in-memory callback.

## 11. Designing the Boundary Between Domain Events and Integration Events

One implementation pattern is for Aggregates to record internal Domain Events; the Application Service pulls those events after saving and translates them into Integration Events or Spring Application Events as appropriate.

```java
public interface DomainEvent {
    Instant occurredAt();
}

public final class Order {
    private final List<DomainEvent> domainEvents = new ArrayList<>();

    public void confirm(Instant now) {
        // Validate invariants and change state.
        domainEvents.add(new OrderConfirmedDomainEvent(id, now));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> pending = List.copyOf(domainEvents);
        domainEvents.clear();
        return pending;
    }
}
```

Then the application layer can map to a published contract:

```java
public record OrderConfirmedIntegrationEvent(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    int schemaVersion
) {}

@Component
public class OrderEventMapper {
    public OrderConfirmedIntegrationEvent toIntegrationEvent(
        OrderConfirmedDomainEvent event,
        long aggregateVersion
    ) {
        return new OrderConfirmedIntegrationEvent(
            UUID.randomUUID(),
            event.orderId(),
            aggregateVersion,
            event.occurredAt(),
            1
        );
    }
}
```

Not every Domain Event needs to become an Integration Event. Internal events serving only projections within the same module can stay in-process. Publish only facts needed by external consumers with explicit contract ownership.

If an Integration Event must be delivered durably, write the mapped payload to the Outbox inside the same transaction. Do not wait until `AFTER_COMMIT` to create the Outbox row, as the process could crash between commit and callback.

## 12. Testing by Transaction Phase

Tests should prove listeners run at the right phase, not merely that methods can be invoked.

### Testing AFTER_COMMIT and AFTER_ROLLBACK

Use `TransactionTemplate` to control commit or rollback explicitly:

```java
@SpringBootTest
class OrderEventPhaseTest {
    @Autowired
    private TransactionTemplate transactions;

    @Autowired
    private ApplicationEventPublisher events;

    @Autowired
    private OrderEventProbe probe;

    @Test
    void afterCommitListenerRunsOnlyAfterCommit() {
        OrderConfirmed event = sampleEvent();

        transactions.execute(status -> {
            events.publishEvent(event);
            assertFalse(probe.afterCommitCalled());
            return null;
        });

        assertTrue(probe.afterCommitCalled());
    }

    @Test
    void afterCommitListenerDoesNotRunAfterRollback() {
        OrderConfirmed event = sampleEvent();

        transactions.execute(status -> {
            events.publishEvent(event);
            status.setRollbackOnly();
            return null;
        });

        assertFalse(probe.afterCommitCalled());
        assertTrue(probe.afterRollbackCalled());
    }
}
```

`OrderEventProbe` is a test bean listening to the same event across phases and recording calls. In real tests, reset the probe before each test and avoid static state shared across parallel tests.

### Testing Without a Transaction

Publish an event outside any transaction and verify default transactional listeners do not run. If a listener enables `fallbackExecution`, write a separate test proving it runs immediately when no transaction exists.

### Tests with `@Transactional` on the Test Method

Spring tests normally roll back transactions at the end of a test. Consequently, `AFTER_COMMIT` listeners may not fire as expected. Use `TransactionTemplate` to commit explicitly, or with Spring TestContext use `TestTransaction.flagForCommit()` and `TestTransaction.end()` where appropriate.

Do not overlook test transaction behavior: a passing test whose outer test transaction rolled back may never have tested the `AFTER_COMMIT` phase at all.

### Asynchronous Tests

Never use `Thread.sleep()` with arbitrary delays to wait for listeners. Use `CountDownLatch`, `Future`, or test synchronization utilities with bounded timeouts. Also test executor task rejection and listener exceptions.

### Outbox Tests

If using an Outbox, test:

- Aggregate and Outbox row commit together.
- Rollback leaves no Outbox row.
- Relay retries on broker failure.
- Crash after publish but before mark-published produces a handleable duplicate.
- Consumers deduplicate by `eventId`.
- Event schemas are versioned and consumers handle compatibility.

## 13. Observing and Operating Listeners

An event listener is part of the business workflow and must be observable. For each execution, record:

- `eventId`, `eventType`, and `schemaVersion`.
- `aggregateId` and `aggregateVersion`.
- `correlationId` and `causationId`.
- Phase or handler name.
- Queue wait time and processing duration.
- Success/failure outcome.
- Retry attempt count if applicable.
- Categorized exception type.

Do not log full sensitive payloads. Use metrics to track published event counts, listener failures, processing latency, executor queue depth, Outbox backlog, age of pending rows, and consumer lag.

Set alerts when backlog exceeds thresholds or old events remain unprocessed past business SLAs. For non-durable in-process listeners, logging errors does not create a retry mechanism; use a workflow or Outbox when missed events are unacceptable.

## 14. Common Mistakes

- **Using `@EventListener` when a transaction phase is needed:** the listener runs immediately under standard event dispatch without waiting for commit.
- **Using `BEFORE_COMMIT` to send emails or call brokers:** external side effects may happen even if the transaction rolls back.
- **Thinking `AFTER_COMMIT` can roll back the transaction:** the callback runs after data has already committed.
- **Thinking Spring events are durable:** process termination can lose pending work.
- **Enabling `fallbackExecution` casually:** listeners run even without transactions, losing phase guarantees.
- **Writing to the database in `AFTER_COMMIT` using the old transaction:** new writes may not commit; open a new transaction when needed.
- **Assuming `@Async` passes the original transaction to background threads:** thread-bound transactions are not inherited automatically.
- **Using `@Order` to guarantee ordering across instances:** the annotation does not establish global ordering.
- **Swallowing exceptions after commit:** failures get hidden while downstream effects remain incomplete.
- **Treating Outbox as exactly-once:** publishing can repeat; consumers still need idempotency.
- **Publishing entire Aggregates as payloads:** consumers couple to internal models and receive unnecessary data.
- **Writing `@Transactional` tests without committing:** `AFTER_COMMIT` listeners are never exercised.
- **Using `Thread.sleep` in async tests:** tests become flaky and fail to prove phase timing.

## 15. Workflow for Choosing an Event Delivery Mechanism

When a behavior needs to emit an event, follow this sequence:

1. **Identify the business fact.** What happened, and which context owns it?
2. **Identify consumers.** Are consumers in the same process, same database, or external systems?
3. **Define the transaction boundary.** Inside which transaction is the event published? Is an active transaction guaranteed?
4. **Choose the phase.** Does work belong in the same transaction, only after commit, only after rollback, or after any completion?
5. **Choose sync/async.** Is the work brief and immediate, or should it run in the background?
6. **Assess failure modes.** If the process stops right after commit, is losing the event acceptable?
7. **Choose Spring events vs. Outbox.** Use Spring events for in-process coordination; use Outbox/brokers for durable cross-boundary delivery.
8. **Design the payload.** Include `eventId`, aggregate version/sequence, timestamp, and correlation metadata.
9. **Protect consumers.** Enforce idempotency, ordering, and retry policies.
10. **Test phases.** Prove commit, rollback, no-transaction, async, and listener error cases.
11. **Monitor in production.** Ensure logging, metrics, backlog tracking, and recovery paths exist.

Review checklist:

- [ ] Event has an immutable name and payload reflecting a fact that occurred.
- [ ] Domain Events and Integration Events are distinguished.
- [ ] Events are published within the intended transaction boundary.
- [ ] `BEFORE_COMMIT`/`AFTER_COMMIT`/`AFTER_ROLLBACK`/`AFTER_COMPLETION` is chosen appropriately.
- [ ] Behavior when no transaction exists is explicitly defined.
- [ ] `AFTER_COMMIT` listeners do not assume they can roll back primary data.
- [ ] New post-commit writes open a new transaction when needed.
- [ ] Async executors have bounds, error handling, and metrics.
- [ ] Critical side effects do not depend on in-memory callbacks.
- [ ] Outbox and consumer idempotency are used when durable delivery is required.
- [ ] Tests actually commit and roll back to verify phases.
- [ ] Failed events can be found and processing recovered.

## Conclusion

Spring lets listeners bind to the transaction lifecycle via `@TransactionalEventListener`. `BEFORE_COMMIT` runs before commit, `AFTER_COMMIT` runs only after successful commit, `AFTER_ROLLBACK` runs only after rollback, and `AFTER_COMPLETION` runs after either outcome. Choose phases according to business meaning and consistency boundaries rather than mere annotation convenience.

Spring Application Events are an in-process dispatch mechanism. `AFTER_COMMIT` listeners avoid reacting to uncommitted data, yet they do not guarantee durable event delivery and cannot roll back committed changes if a listener fails. `@Async` separates execution onto background threads without inheriting the original transaction or making work durable. For critical events that must survive crashes, write an Outbox in the same transaction, publish with retries, and make consumers idempotent.
