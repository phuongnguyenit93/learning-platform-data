# Analyzing Application Events, Transactions, and Execution Order

This lesson belongs to module SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING, in the **Java and Spring** chapter. The module guides designing loosely coupled components to reduce cascading impact when implementations change while keeping collaboration contracts clear. Learners identify tight coupling and use encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson analyzes how application events interact with transactions and execution order in Spring, helping pick the right processing timing, preserve data consistency, and avoid implicit reliance on listener ordering.

## 1. What Does an Application Event Represent?

An application event is a message describing something that has happened in the application. Examples:

- An order was created.
- Inventory successfully reserved stock.
- Payment was confirmed.
- A customer profile was updated.
- A document was approved.

Events are usually named in the past tense because they describe a fact that has occurred, such as OrderPlaced or PaymentAuthorized. Consumers can react to events by sending notifications, updating read models, recording audits, or initiating follow-up workflows.

Events allow producers to avoid calling each consumer directly. The producer publishes an event per a contract; interested listeners can subscribe to handle it. This reduces direct coupling, yet introduces new questions about emission timing, transactions, errors, and processing order.

Events do not automatically guarantee asynchronicity, durability, or exactly-once delivery. Those properties depend on the publisher, event multicaster, transaction boundary, broker, and consumer design.

## 2. Distinguishing Commands, Queries, and Events

These three concepts serve different purposes:

| Type | Meaning | Who decides handling? | Example |
| --- | --- | --- | --- |
| Command | Request that an action be performed | An authorized receiver may accept or reject | PlaceOrder, SendInvoice |
| Query | Request to read data | Query handler returns result | GetOrderDetails |
| Event | Notification of a fact that occurred | Zero or more interested consumers | OrderPlaced |

A command usually has one logical owner and can be rejected due to validation or business rules. An event describes what happened; consumers should not alter the meaning of an already published event.

Avoid naming events like future imperatives. OrderShouldBeCreated sounds more like a command than OrderCreated. Clear distinction helps callers understand whether a message is a request to process or a committed fact.

## 3. Application Events and Domain Events

Domain events describe occurrences meaningful within the business model, such as OrderPlaced or CreditLimitExceeded. Application events can be broader, coordinating parts of the application, such as ReportExportRequested or CacheRefreshScheduled.

The two concepts may overlap in small systems, yet ownership should stay distinct:

- The domain model decides which business events occurred.
- The application layer coordinates saving aggregates and publishing events.
- Infrastructure adapters decide whether events travel via Spring's event bus, an outbox, a broker, or another mechanism.

Do not make domain entities depend directly on ApplicationEventPublisher or Spring annotations. The domain can record domain events as plain data; the application layer collects those events and forwards them to the delivery mechanism.

## 4. Designing Clear Event Contracts

An event should contain the data consumers need to understand it without reading the producer's internal state. Example:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    String customerId
) {}
~~~

Commonly useful fields:

- A unique Event ID for identification and deduplication.
- Aggregate ID or business key to identify the business subject.
- Aggregate version or sequence to detect ordering.
- Timestamp of when the event occurred, per a defined clock.
- Minimal payload sufficient for consumers to fulfill their contracts.
- Correlation ID or causation ID if tracing action chains is required.

Avoid placing entire entities or ORM objects inside events. Entities may contain lazy proxies, mutable state, circular references, or sensitive data. Events should be immutable payloads independent of persistence mappings.

Do not rely on event objects to pass references to transactions, EntityManagers, request contexts, or service beans. Those objects are not event data and are unsafe when events are processed asynchronously.

## 5. Transaction Boundaries Determine Whether Events Are Reliable

Suppose a use case creates an order and then emits OrderPlaced. Two operations must be coordinated:

1. Persist the order state.
2. Publish the event so consumers send emails or update other systems.

If the event is emitted before the transaction commits, consumers may observe the event while the order ultimately rolls back. If waiting to emit after commit, the process may crash after commit yet before sending the event, leaving the order persisted while consumers never receive the notification.

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant E as Event listener
    U->>DB: Save order
    U->>E: Publish OrderPlaced
    Note over U,DB: Transaction still open
    U->>DB: Commit
    E->>E: Perform follow-up work
~~~

The diagram depicts where event publication and commit occur; exact listener behavior depends on the listener type. Regular Spring listeners can run immediately on publish, whereas transactional event listeners register execution at a chosen phase.

You must determine whether the event represents:

- A change already durably persisted.
- An intent about to be executed.
- An in-progress step not yet committed.

If an event says OrderPlaced, consumers usually expect the order to be committed. Execution timing must therefore match those semantics.

## 6. Spring ApplicationEventPublisher Does Not Imply Async by Default

ApplicationEventPublisher.publishEvent() dispatches events to the Spring event multicaster. Under typical default configuration, listeners are invoked synchronously on the publishing thread. The publishEvent call generally does not return until synchronous listeners complete.

This has an important consequence: if publishEvent() is called inside a @Transactional method, regular synchronous listeners can run before the transaction commits. If a listener calls the database, it may join the current transaction; if it makes an HTTP call or sends an email, external side effects can occur before a transaction rollback.

The word "event" does not imply a message broker, background job, or fire-and-forget. Verify whether the event multicaster has an executor and whether listeners use @Async before drawing conclusions about execution order or threads.

## 7. Transactional Event Listeners and Phases

Spring provides @TransactionalEventListener to bind listeners to the transaction lifecycle. Primary phases:

| Phase | Timing | Use case |
| --- | --- | --- |
| BEFORE_COMMIT | Right before the transaction commits | Validation or writes that must join the current transaction |
| AFTER_COMMIT | After the transaction commits successfully | Reacting to committed changes |
| AFTER_ROLLBACK | After the transaction rolls back | Auditing or handling rollback consequences |
| AFTER_COMPLETION | After the transaction finishes, whether committed or rolled back | Cleanup or observing completion outcomes |

If no phase is specified, the default is AFTER_COMMIT. The listener triggers only when an active transaction is bound to the event publication. Without a transaction, the listener does not run by default; the fallbackExecution attribute can alter this behavior, though this must be decided deliberately since its semantics differ from transaction-bound listeners.

Do not choose a phase solely by name. Check whether the listener needs to mutate data within the current transaction, react only after commit, or run after both commit and rollback.

## 8. Example Publishing Events in a Use Case

An application service saves an order and publishes an event within the same transaction:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public PlaceOrderService(
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public OrderId place(PlaceOrder command) {
        Order order = Order.place(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
            order.eventId(),
            order.id().value(),
            order.version(),
            order.placedAt(),
            order.customerId().value()
        ));

        return order.id();
    }
}
~~~

In this example, the publisher merely emits an in-process event object. It does not yet guarantee durable storage of the event. Listeners using @TransactionalEventListener can defer processing to the corresponding phase.

If the transaction rolls back, AFTER_COMMIT listeners will not be invoked. Yet if the process stops after commit before the callback runs, the in-memory event can be lost. When zero event loss is required, a durable mechanism like a transactional outbox is needed.

## 9. AFTER_COMMIT for Side Effects Based on Committed Data

Example of a listener requesting a notification after an order commits:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderNotificationListener {
    private final NotificationService notifications;

    public OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        notifications.requestOrderConfirmation(event.orderId());
    }
}
~~~

The listener runs only after a successful commit. This fits when side effects make sense only if the source data has committed.

However, AFTER_COMMIT does not turn the callback into a durable message. If the application crashes right between commit and callback execution, the event may go unhandled. If sending email fails, the order-creation transaction has already committed and cannot be rolled back merely by throwing an exception from the listener.

Therefore, use AFTER_COMMIT for tasks that can accept best-effort delivery or have separate retry/reconciliation mechanisms. For reliable event delivery requirements, consider an outbox.

## 10. Writing Data in AFTER_COMMIT Requires a New Transaction

After a transaction commits, transaction resources may still be accessible during the callback, yet additional write operations are not guaranteed to commit as a new transaction. If a listener needs to write delivery status, audit logs, or notification requests, invoke a separate service bean with its own transaction.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationRequestService {
    private final NotificationRequestRepository requests;

    public NotificationRequestService(NotificationRequestRepository requests) {
        this.requests = requests;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(OrderPlaced event) {
        requests.save(NotificationRequest.pending(event.eventId(), event.orderId()));
    }
}
~~~

The listener invokes this bean through a Spring proxy:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    notificationRequestService.record(event);
}
~~~

REQUIRES_NEW requests an independent new transaction. Placing the transactional method on a separate bean ensures the call goes through the proxy. Calling another REQUIRES_NEW method on the same object via self-invocation usually bypasses proxy interception, and propagation may not apply as expected.

## 11. BEFORE_COMMIT and Its Impact on Transactions

BEFORE_COMMIT fits work that must complete before transaction commit and can join the current transaction, such as additional invariant checks or writing a secondary record in the same database transaction.

~~~java
@Component
public class OrderInvariantListener {
    private final OrderAuditRepository audit;

    public OrderInvariantListener(OrderAuditRepository audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    public void beforeCommit(OrderPlaced event) {
        audit.recordOrderPlaced(event.orderId(), event.aggregateVersion());
    }
}
~~~

If the listener throws an exception before commit, the transaction can roll back. This is useful when the audit record is a mandatory part of the same data change.

Do not use BEFORE_COMMIT to call an external system without compensation. If an HTTP request succeeds yet the database commit fails, the external system has already received the side effect while the source transaction does not exist. Writing to an outbox inside the transaction and dispatching after commit is usually safer.

## 12. AFTER_ROLLBACK and AFTER_COMPLETION

AFTER_ROLLBACK is invoked when the transaction rolls back. It can be used to record metrics, audit failures, or release secondary resources. It should not be used to emit a success event such as OrderPlaced.

AFTER_COMPLETION runs after the transaction finishes, regardless of commit or rollback. Listeners can inspect completion status if they need to distinguish outcomes.

These phases do not replace exception handling. If a use case throws an exception, callers still need to receive or handle the error per contract. An AFTER_ROLLBACK listener is only a transaction lifecycle hook, not the sole place to log errors or perform business recovery.

## 13. Execution Order of Multiple Listeners

If multiple listeners subscribe to the same event, execution order can affect outcomes when they have data dependencies or side effects.

Spring supports @Order to sort listener invocation within the same dispatch mechanism:

~~~java
import org.springframework.core.annotation.Order;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class FirstOrderListener {
    @Order(10)
    @EventListener
    public void on(OrderPlaced event) {
        // runs before listeners with higher order values
    }
}

@Component
public class SecondOrderListener {
    @Order(20)
    @EventListener
    public void on(OrderPlaced event) {
        // runs after listeners with lower order values
    }
}
~~~

@Order controls listener invocation order within the corresponding dispatch mechanism; it does not guarantee completion order if listeners run asynchronously. If two listeners are independent, it is better to keep them order-independent. If business logic requires one step to happen before another, model that dependency as an explicit workflow/use case rather than relying on bean registration order.

Do not use @Order as a distributed orchestration mechanism. It creates no shared transaction across listeners, guarantees no rollback of already executed side effects, and controls no ordering across multiple service instances.

## 14. Synchronous Listeners vs. Asynchronous Listeners

Synchronous listeners typically run on the thread calling publishEvent. This means:

- The producer may wait for listeners to finish.
- Exceptions from synchronous listeners can propagate back to the caller, depending on phase and dispatch path.
- Listeners can share the same transaction if invoked while the transaction is open.
- Use case latency can increase by listener duration.

Asynchronous listeners run on a different executor, for example using @Async:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {
    @Bean
    ThreadPoolTaskExecutor applicationEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("application-event-");
        return executor;
    }
}
~~~

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class SearchIndexListener {
    @Async("applicationEventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        // update search index
    }
}
~~~

Async frees the caller from waiting for listener processing to finish, yet adds queue/executor management, concurrency, and failure handling. When a listener runs on a different thread, the publishing thread's imperative transaction does not propagate automatically to the listener thread. If the listener needs to write data, it must define its own transaction boundary.

Executors must be configured with bounded queues and an overload policy. An unbounded executor can accumulate tasks indefinitely when consumers slow down. Track metrics for active threads, queue depth, rejected tasks, and task duration.

## 15. Async Does Not Guarantee Completion Order

Suppose two events E1 and E2 are published in order. An executor may finish running the listener for E2 before the listener for E1 completes. With multiple workers, completion order can differ from submission order.

Even if listeners are scheduled in order, varying execution times still alter completion order. Therefore:

- Do not rely on @Order to guarantee completion order of @Async listeners.
- Do not assume multiple events for the same aggregate are processed sequentially if an executor has multiple workers.
- If ordering is required, partition by aggregate ID or use a serial executor/ordered queue.
- Include aggregate version/sequence in events so consumers detect out-of-order arrivals.
- Design consumers to be idempotent and capable of handling duplicates.

If work must be strictly sequential, a workflow or message broker with key-based ordering guarantees is usually clearer than building async listener chains in-process.

## 16. Transactional Outbox Closes the Commit-and-Publish Gap

An AFTER_COMMIT listener leaves a gap: the database has committed, yet the event has not reached the broker. If the process crashes during this window, the event can be lost.

A transactional outbox writes business changes and the event record in the same database transaction:

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant O as Outbox dispatcher
    participant B as Broker
    U->>DB: Insert order
    U->>DB: Insert outbox event
    U->>DB: Commit both
    O->>DB: Read pending outbox rows
    O->>B: Publish event
    O->>DB: Mark row as sent
~~~

If the transaction rolls back, both the order and the outbox row roll back. If commit succeeds, the outbox row remains so the dispatcher can send it after process recovery.

Example writing to an outbox:

~~~java
@Transactional
public OrderId place(PlaceOrder command) {
    Order order = Order.place(command);
    orders.save(order);

    OrderPlaced event = OrderPlaced.from(order);
    outbox.save(OutboxMessage.pending(event));

    return order.id();
}
~~~

The dispatcher reads unsent rows and publishes them to the broker. Marking rows as sent must be designed carefully because broker publishing and database updates do not share a distributed transaction. If publishing succeeds yet the process crashes before marking sent, the dispatcher may resend. Consequently, outboxes typically provide at-least-once delivery; consumers must be idempotent.

Never mark sent before publishing, because crashing after marking yet before publishing can lose events. Leases/locks, retries, dead-lettering, or error states are needed so the dispatcher does not stall on a row forever.

## 17. Consumer Idempotency and Duplicate Events

In distributed systems, duplicates can happen when a broker redelivers messages, a dispatcher resends after a crash, or a consumer finishes processing yet crashes before acknowledging.

Consumers can use eventId as an idempotency key:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void handle(OrderPlaced event) {
    if (processedEvents.exists(event.eventId())) {
        return;
    }

    notificationRequests.createIfAbsent(event.eventId(), event.orderId());
    processedEvents.record(event.eventId());
}
~~~

Both creating the request and recording the processed event must occur in the same local transaction so no gap exists. If the consumer calls an external system, use a provider-supported idempotency key or write a subsequent command/outbox entry.

Do not store eventId solely in memory or a cache that loses state on restart when durable deduplication is required. The processed-event table needs a unique constraint on eventId; when two concurrent consumers process the same event, the database must guard the write and the consumer should treat the corresponding duplicate-key error as an already-processed event. This is more robust than relying solely on a prior exists check, because two transactions can both observe the record as absent.

## 18. Ordering Across Events of the Same Aggregate

If OrderPlaced version 1 and OrderCancelled version 2 are emitted for the same order, consumers may need to process them in order. Events carrying aggregateVersion help detect gaps or out-of-order arrivals.

Strategies:

- Broker partition key by aggregate ID so events for the same aggregate go to the same partition.
- Sequential consumer processing within a partition if the broker guarantees delivery order.
- Store the last processed version and reject or defer events whose version exceeds the expected version.
- Use snapshots or replay to recover when events are missing.

Ordering guarantees typically apply within a limited scope, such as one partition or one producer session. Do not assume global ordering across aggregates or across topics.

If events are independent, do not force ordering. Creating a global sequence can reduce throughput and introduce an unnecessary bottleneck.

## 19. Transaction Propagation and Event Listeners

Transaction propagation governs whether a method joins an existing transaction or creates a new one:

| Propagation | Common behavior | Notes |
| --- | --- | --- |
| REQUIRED | Joins existing transaction; creates new one if none exists | Typical default for use cases |
| REQUIRES_NEW | Suspends current transaction and creates a new one | Useful for independent writes after commit; has its own cost and semantics |
| SUPPORTS | Joins if present; otherwise runs non-transactionally | Be cautious with code assuming an active transaction |
| MANDATORY | Requires caller to have an active transaction | Throws error if no transaction exists |
| NOT_SUPPORTED | Suspends current transaction and runs non-transactionally | Used when operation should not hold a transaction |

With AFTER_COMMIT listeners, the original transaction has already completed. If the listener calls a default REQUIRED @Transactional service, understand that there is no active transaction to join; prior resources may still be bound to the callback during completion. When a clear new write transaction is needed, use REQUIRES_NEW on a bean invoked through a proxy.

Do not place transaction annotations and assume they always apply. Spring proxies typically intercept only calls passing through the proxy; self-invocation within the same bean can bypass interception. Integration tests must verify real boundaries.

## 20. Exceptions and Failures in Each Phase

Failure behavior depends on phase and sync/async mode:

| Listener | If an exception is thrown | Source transaction |
| --- | --- | --- |
| Synchronous @EventListener when published in a transaction | Can propagate exception to caller | Can roll back if exception escapes transaction boundary |
| @TransactionalEventListener BEFORE_COMMIT | Failure occurs before commit | Can cause transaction rollback |
| @TransactionalEventListener AFTER_COMMIT | Failure occurs after commit | Cannot roll back already committed changes |
| @TransactionalEventListener AFTER_ROLLBACK | Failure occurs after rollback | Does not restore rolled-back transaction |
| Async listener | Failure on a different thread/executor | Does not propagate back to roll back source transaction |

Do not rely on an AFTER_COMMIT exception to decide whether order creation succeeded. The order is already committed; if sending email fails, handle it via retries/reconciliation or record a failed notification status.

For async listeners, configure an AsyncUncaughtExceptionHandler or task failure observation mechanism. If returning Future/CompletableFuture, callers must track completion per contract. Never swallow exceptions so tasks fail silently without metrics or retries.

## 21. Testing Phases and Execution Order

Testing events/transactions must verify timing, not merely whether a listener was called:

- On successful commit, AFTER_COMMIT listeners run.
- On rollback, AFTER_COMMIT listeners do not run.
- BEFORE_COMMIT runs before commit and exceptions can roll back the transaction.
- AFTER_ROLLBACK runs only on rollback.
- Without a transaction, transactional listeners do not run by default when fallbackExecution=false.
- Async listeners must not be assumed to share transactions or completion order with the publisher.
- Duplicate events do not create duplicate side effects.
- Outbox rows and aggregates commit/roll back together.

Example testing with TransactionTemplate:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.transaction.support.TransactionTemplate;

AtomicInteger handled = new AtomicInteger();

TransactionTemplate tx = new TransactionTemplate(transactionManager);
tx.executeWithoutResult(status -> {
    eventPublisher.publishEvent(new OrderPlaced(
        UUID.randomUUID(), orderId, 1L, Instant.now(), customerId
    ));
    assertEquals(0, handled.get());
});

assertEquals(1, handled.get());
~~~

The snippet assumes an AFTER_COMMIT listener increments handled and a transaction manager is configured. A separate rollback test can call status.setRollbackOnly() and confirm handled does not increment.

With async listeners, use CountDownLatch, Awaitility, or completion handles with deadlines to synchronize tests. Avoid fixed Thread.sleep calls because they do not prove task completion and frequently cause flaky tests.

## 22. Testing the Outbox and Crash Windows

Outboxes need integration testing against a compatible database:

1. Save the aggregate and outbox row in the same transaction and commit.
2. Force a transaction rollback and confirm neither exists.
3. Publish the event successfully while simulating a dispatcher crash before marking sent; confirm the event can be redelivered.
4. Redeliver the same eventId and confirm the consumer produces no duplicate side effects.
5. Test leases/locks so two dispatchers do not process the same row outside allowed semantics.
6. Test retries, dead-lettering, and alerts when rows remain pending too long.

Tests with fake repositories can verify mapping logic, yet cannot prove database transaction atomicity. Integration tests with a real transaction manager and database or compatible environment are required.

## 23. Reactive Transactions Differ from Imperative Transactions

In Spring imperative transactions, context is typically bound to a thread. In reactive transactions, context propagates through Reactor Context rather than relying on ordinary ThreadLocal. Therefore, do not switch reactive work onto arbitrary threads expecting the transaction context to remain intact.

In reactive flows, keep the Publisher chain within the pipeline and use appropriate reactive transaction operators. When publishing transactional events inside reactive transactions, use the context-aware mechanism supported by your Spring version, such as TransactionalEventPublisher where appropriate. Do not assume that ApplicationEventPublisher usage in imperative transactions applies identically to reactive transactions.

This point must be checked against the specific Spring version and transaction manager. If the application does not use reactive transactions, do not add reactive abstractions to the design merely because event listeners can be async.

## 24. Choosing a Mechanism Based on Reliability Requirements

| Requirement | Suitable mechanism | Limitations to understand |
| --- | --- | --- |
| Lightweight internal listener acceptable on the same thread | @EventListener | Can run before commit |
| Process only after commit within the same process | @TransactionalEventListener(AFTER_COMMIT) | Callbacks are not durable across crashes |
| Independent work without caller waiting | Async listener/executor | No default ordering/completion guarantee |
| No message loss after data commits | Transactional outbox + dispatcher | Typically at-least-once; requires idempotency |
| Multi-step workflows with long-lived state | Durable workflow/message broker | Needs retry, timeout, compensation, and observability management |

Do not use an in-process event bus to replace a message broker when independent services need to communicate. Spring application events are typically an in-process mechanism within a single ApplicationContext, not automatically providing durability, replay, partition ordering, or delivery acknowledgments.

## 25. Common Anti-Patterns

**Assuming publishEvent is async:** default listeners usually run synchronously. Verify the multicaster and executor.

**Emitting success events before commit and making HTTP calls:** side effects can happen even when the transaction rolls back. Use AFTER_COMMIT or an outbox per reliability needs.

**Assuming AFTER_COMMIT cannot lose events:** the process can crash after commit before the callback runs. Use an outbox when durability is required.

**Writing to the database in AFTER_COMMIT without a new transaction:** writes may fail to commit as intended. Invoke a REQUIRES_NEW service through a proxy when needed.

**Relying on @Order to orchestrate business logic:** listener invocation order does not guarantee async completion order or side-effect rollback. Use explicit workflows.

**Assuming events are delivered exactly once:** retries and crashes can create duplicates. Use event IDs and consumer idempotency.

**Omitting version/sequence:** consumers struggle to detect out-of-order or missing events. Add aggregate versions when ordering matters.

**Using mutable entities as event payloads:** consumers can see changing data or persistence proxies. Use immutable event DTOs.

**Using an unbounded executor:** backlogs grow infinitely when consumers slow down. Bound threads, queues, and overload policies.

**Swallowing async listener exceptions:** tasks fail silently with no signal. Provide retries, logging, metrics, or dead-lettering per contract.

## 26. Process for Analyzing Events, Transactions, and Execution Order

When designing an event flow, follow this sequence:

1. **Define semantics:** which occurred fact does the event describe, and who owns the contract?
2. **Identify the authoritative data source:** which aggregate or transaction makes the event true?
3. **Draw the timeline:** record the order of save, publish, commit, listener invocation, and external side effects.
4. **Choose the phase:** BEFORE_COMMIT, AFTER_COMMIT, AFTER_ROLLBACK, or AFTER_COMPLETION per semantics.
5. **Choose execution mode:** synchronous or asynchronous; document threads and transaction contexts.
6. **Define ordering:** do events need to be sequential per aggregate or workflow?
7. **Assess failure windows:** where can process crashes, listener exceptions, timeouts, duplicates, or rollbacks occur?
8. **Choose durability:** are in-process listeners enough, or is a transactional outbox/broker needed?
9. **Design idempotency:** specify event IDs, unique keys, and how consumers record processed events.
10. **Test:** commit/rollback phases, ordering, async completion, duplicates, and outbox atomicity.
11. **Observe operations:** monitor listener duration, failures, queue depth, outbox age, and retry counts.

At each step, explicitly document what is guaranteed versus what is best-effort. Never leave callers guessing from annotation names.

## 27. Self-Assessment Checklist

Before releasing an event flow, confirm:

- [ ] Events describe something that already happened and have immutable contracts.
- [ ] Commands, queries, and events are properly distinguished.
- [ ] The domain does not depend directly on Spring's event publisher.
- [ ] Events include IDs and aggregate versions when deduplication/ordering is needed.
- [ ] Payloads contain no entities/ORM proxies or unnecessary secrets.
- [ ] Transaction boundaries and commit points are identified.
- [ ] Transactional listener phases match semantics.
- [ ] Synchronous vs. async execution and executing threads are understood.
- [ ] @Order is not relied upon for async completion order.
- [ ] Post-commit data writes use a new transaction when needed.
- [ ] External side effects do not execute before commit without compensation.
- [ ] An outbox is used when events must not be lost after commit.
- [ ] Consumers are idempotent and handle duplicates.
- [ ] Per-aggregate ordering has versions/partitions or appropriate mechanisms.
- [ ] Exceptions, retries, dead-letters, and task rejections are observable.
- [ ] Tests cover commit, rollback, phases, async, duplicates, and crash windows.

## 28. Conclusion

Application events let producers and consumers collaborate through a contract instead of calling each other directly, yet events do not automatically govern transactions, durability, or execution order. In Spring, publishEvent usually dispatches synchronously under default configuration; @TransactionalEventListener binds processing to transaction phases; @Async moves work onto an executor without carrying imperative transactions or guaranteeing completion order.

Choose phases based on semantics: BEFORE_COMMIT for work belonging to the current transaction, AFTER_COMMIT for reacting to committed data, and AFTER_ROLLBACK/AFTER_COMPLETION for post-transaction handling. When events must be delivered durably, a transactional outbox paired with idempotent consumers is far more reliable than in-memory callbacks. Explicitly document timelines, ordering guarantees, retries, and failure windows, and test them at the right boundaries so implementation changes do not unexpectedly alter collaboration behavior.
