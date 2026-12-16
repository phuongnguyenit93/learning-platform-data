# Recognizing Global Event Buses That Hide Dependency Graphs

## Learning Objectives

After this lesson, you will be able to:

- Explain why a global event bus reduces direct references yet can obscure the actual collaboration graph.
- Distinguish an in-process event bus from a message broker and event-driven architecture.
- Spot hidden dependencies via topic strings, wildcard subscriptions, reflection, global singletons, and service locators.
- Analyze coupling across contracts, timing, ordering, lifecycle, transactions, and side effects between publishers and subscribers.
- Design event contracts with clear owners, schemas, semantics, and usage scopes.
- Use catalogs, architecture tests, contract tests, and distributed tracing to make event graphs observable.
- Migrate an overly broad event bus to scoped ports, event channels, or explicit subscriptions while preserving needed asynchrony.

## 1. How Does a Global Event Bus Appear to Reduce Coupling?

In direct communication, a publisher calls a specific collaborator:

~~~java
orderService.confirm(orderId);
inventoryService.reserve(orderId, lines);
notificationService.sendOrderConfirmed(orderId);
~~~

The publisher knows the name and API of each service. When adding a consumer, the publisher typically acquires another dependency or call step.

An event bus replaces direct calls with emitting an event:

~~~java
eventBus.publish(new OrderConfirmed(orderId));
~~~

Subscribers register for the event elsewhere:

~~~java
eventBus.subscribe(OrderConfirmed.class, inventoryHandler::onConfirmed);
eventBus.subscribe(OrderConfirmed.class, notificationHandler::onConfirmed);
~~~

The publisher does not need to import InventoryHandler or NotificationHandler. This is a real benefit: producers can publish an event without knowing each consumer.

Yet consumers still exist and still form collaboration relationships. They are simply resolved through registries, configs, topics, annotations, or runtime discovery instead of visible calls in source code.

~~~mermaid
flowchart LR
    P[Order Service] -->|publish OrderConfirmed| B[Global Event Bus]
    B --> I[Inventory Handler]
    B --> N[Notification Handler]
    B --> A[Analytics Handler]
    B --> F[Fraud Monitor]
~~~

If a developer reads only Order Service, they see a single publish statement and might assume the use case is finished. Yet that event can trigger numerous side effects across multiple modules without appearing at the call site.

This is the core issue with a global event bus: **it reduces direct coupling while potentially making the dependency graph hard to see, govern, and change**.

## 2. Dependency Graphs Do Not Disappear When Calls Become Events

A dependency graph describes which components require data or behavior from which other components. With event-driven communication, those relationships still exist:

- Publishers depend on event schemas and semantics.
- Subscribers depend on event schemas, meanings, and emission timing.
- Subscribers may depend on event ordering or on another subscriber existing.
- Workflows depend on whether all critical handlers have completed.
- Operations depend on brokers, retry policies, dead-letter handling, and monitoring.

Thus, an event bus only changes how dependencies are represented and executed. Without documenting who emits an event, who listens, who owns the contract, and which side effects occur, the dependency graph becomes implicit.

### 2.1. Direct Coupling vs. Hidden Coupling

| Collaboration Style | Visible Relationship | Knowledge Consumer/Provider Must Share |
| --- | --- | --- |
| Direct service call | Imports, constructor injection, or method call | API names, input/output types, and collaborator lifecycle. |
| Scoped, declared event bus | Event types, publisher ports, and explicitly wired subscriptions | Event contract, declared consumers, and processing semantics. |
| Global event bus with topic strings | Only publishing a string or generic payload | Must inspect registries, scan annotations, or check runtime config to find subscribers. |
| Broker using wildcard subscriptions | Publisher sees topics; subscribers can auto-receive many topics | Must understand routing patterns and schema registries to see fan-out. |

Events can reduce compile-time references while still creating semantic, timing, and side-effect coupling. A loosely coupled system must keep these relationships understandable and verifiable.

### 2.2. Distinguishing Dependency Graphs from Call Graphs

A call graph shows which methods invoke which methods. A dependency graph is broader: it also includes data types, contracts, configurations, events, shared data, and lifecycles.

An event subscriber may not be directly invoked by the publisher, yet the publisher still depends on the event being defined and emitted meaningfully. Subscribers depend on the contract and emission preconditions. That is a dependency relationship even without a direct call edge.

## 3. What Is a Global Event Bus?

An event bus is a mechanism that receives events from publishers and routes them to one or more subscribers. An event bus is considered global when many modules or the entire application access the same shared registry/instance and register or emit events without clear boundary constraints.

Common warning signs:

- A static singleton accessible from anywhere.
- One shared EventBus or EventPublisher across all domains.
- Free-form topic strings like `order.created` or `user.updated`.
- Subscribers auto-discovered via annotations or classpath scanning.
- Wildcard subscriptions catching many event types.
- Generic payloads such as Map, Object, or untyped JSON without clear contracts.
- No catalog showing publishers, subscribers, owners, and side effects.

Not every shared event bus is bad. In a small application, a clearly scoped registry with solid event contracts can simplify communication. Risk grows when the bus becomes a global channel for every module without ownership, subscription rules, or observability.

## 4. Distinguishing In-Process Event Buses from Message Brokers

Systems use the same term "event bus" for mechanisms with very different semantics.

| Characteristic | In-Process Event Bus | Message Broker |
| --- | --- | --- |
| Scope | One process or application context | Cross-process/service communication, usually over network |
| Delivery | Implementation-dependent; synchronous or asynchronous | Configured by broker, subscription, and delivery settings |
| Durability | Typically lost across process restarts if in-memory only | Can be durable with appropriate persistence configuration |
| Retries | Handled by the bus or application code | Can support retries, redeliveries, and dead-letter queues |
| Ordering | Depends on threads/executors and dispatch mechanics | Depends on partitions, keys, queues, and broker semantics |
| Transactions | Usually in-process; not automatically atomic with databases | Requires outbox/inbox or matching integration mechanisms |
| Failures | Failing handler can impact publisher or executor | Failures can be retried, redelivered, or routed to dead-letter |

Spring's `ApplicationEventPublisher` is commonly used for events within the same `ApplicationContext`. Synchronous listeners are common default behavior unless an async executor is configured; `@Async` or alternative listener mechanisms alter that. In-memory application events do not automatically provide durable delivery and do not replace a message broker when cross-process messaging or restart recovery is needed.

A message broker can separate deployments and scaling, yet it does not automatically eliminate coupling. Producers and consumers must still agree on event schemas, semantics, versioning, ordering, and retries.

## 5. Mechanisms That Hide the Dependency Graph

### 5.1. Global Singletons or Static Event Buses

Example:

~~~java
public final class GlobalEvents {
    public static final EventBus BUS = new EventBus();
}

class OrderService {
    void confirm(Order order) {
        order.confirm();
        GlobalEvents.BUS.publish("order.confirmed", order);
    }
}
~~~

Any class can publish or subscribe without declaring dependencies in its constructor. Reading `OrderService` reveals neither its dependency on the global event system nor which modules will react.

Static global state also hurts test isolation: subscriptions from earlier tests can linger, test execution order changes outcomes, and registries can retain references to expired objects.

### 5.2. Free-Form Topic Strings and Event Names

Example:

~~~java
eventBus.publish("order.confirmed", payload);
~~~

Producers and subscribers must match exact strings. The compiler cannot catch typos, renames, or schema mismatches. A topic string can be emitted from multiple files with no single owner.

Topic strings can also carry vague semantics. `order.updated` might mean address updates, status changes, payment changes, or note edits. Subscribers must guess which cases they need to handle.

### 5.3. Wildcards and Catch-All Subscriptions

Example:

~~~java
eventBus.subscribe("order.*", handler);
eventBus.subscribe("*", auditHandler);
~~~

Wildcards make fan-out unpredictable. When a team introduces a new event, existing handlers may automatically receive it without compatibility or side-effect reviews.

Catch-all handlers are especially risky when they parse generic payloads and act based on topic names. A change to an unrelated event can crash the handler or trigger unintended side effects.

### 5.4. Reflection and Auto-Discovery

Frameworks can find every `@EventListener` method or register subscribers via classpath scanning. This is convenient, yet publisher-subscriber links are not always visible at wiring sites.

Adding a module to the classpath can automatically introduce new subscribers and alter fan-out. A deployment can change a workflow even when the producer was untouched.

Auto-discovery works well if catalogs and analysis tools reveal actual subscriptions. Otherwise, it turns the dependency graph into a runtime-only property.

### 5.5. Generic Payloads and Ownerless Schemas

Example:

~~~java
eventBus.publish("domain.event", Map.of(
    "type", "order.confirmed",
    "id", order.id(),
    "status", order.status().name()
));
~~~

Generic Maps or Objects express no clear contract. Consumers can depend on unchecked keys, runtime types, optional fields, and serialization quirks.

Without a schema owner, producers and subscribers can alter payloads incompatibly. Failures surface only at runtime when a code branch encounters new data.

## 6. Coupling Types That an Event Bus Does Not Automatically Remove

### 6.1. Contract Coupling

Producers and subscribers both depend on event names, schemas, and semantics. Changing fields, enums, or event meaning can break consumers.

For instance, `OrderConfirmed` previously fired only after payment capture. Later, the producer changes it to fire on order creation before payment. Shipping subscribers may create shipments prematurely even though the schema stayed identical.

### 6.2. Temporal Coupling

Consumers may assume events arrive within a certain time window or state.

For example, a UI displays "stock reserved" immediately after emitting `OrderSubmitted`, before `InventoryReserved` arrives. Relying on emission timing rather than confirmed results creates temporal coupling.

### 6.3. Ordering Coupling

A subscriber may require `OrderCreated` to arrive before `OrderConfirmed`. If the bus or broker does not guarantee ordering within the required scope, consumers can receive states out of sequence.

Do not assume global ordering. Define the ordering scope explicitly: by aggregate ID, partition, key, or workflow.

### 6.4. Lifecycle Coupling

A subscriber may need to register before the publisher emits its first event. If registration happens late after startup or drops on context reload, events can be lost on non-durable buses.

### 6.5. Transaction Coupling

A producer can commit the database and fail to publish the event, or publish successfully while the database rolls back. An in-memory event bus does not close this gap on its own.

For events tied to business transactions, transactional outbox stores business changes and outbox records in the same local transaction; publishers can retry later. Consumers typically still need idempotency because messages can be redelivered.

### 6.6. Operational Coupling

A slow or failing subscriber can grow queues, exhaust threads, or affect the publisher depending on dispatch mechanics. If a global bus shares one executor, one heavy handler can delay unrelated handlers.

### 6.7. Security Coupling

Event payloads may contain data not every subscriber needs or is authorized to view. A global bus with overly broad payloads expands data sharing unnecessarily.

Event contracts should follow data minimization: include only data subscribers need, avoid unnecessary secrets and PII, and enforce subscribe permissions at proper boundaries.

## 7. An Event Name Is Not a Complete Contract

Event names should describe an occurred fact, typically in past tense like `OrderSubmitted` or `PaymentCaptured`. Yet a good name alone is not enough for consumers to interpret correctly.

An event contract should specify:

- Owning team and bounded context emitting the event.
- Business conditions triggering emission.
- Which fact and point in time the event represents.
- Event ID, aggregate ID, and version.
- Schema and semantics of every field.
- Which fields are required, optional, or extensible.
- Versioning and compatibility rules.
- Scopes of ordering and delivery guarantees.
- What subscribers may do or must not infer from the event.
- Sensitive data handling and retention policies.

Example:

~~~java
public record OrderSubmitted(
    UUID eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt,
    List<OrderLineSnapshot> lines
) {}

public record OrderLineSnapshot(
    String sku,
    int quantity
) {}
~~~

This event states that an order was submitted into the workflow. It does not assert that inventory was reserved, payment succeeded, or a shipment was created.

Consumers must respect exact semantics. If stock reservation is needed, wait for `InventoryReserved` or call an explicit capability rather than inferring from `OrderSubmitted`.

## 8. How Global Event Buses Create Unintended Fan-Out

Suppose `OrderConfirmed` originally had two subscribers: `InventoryHandler` and `NotificationHandler`. In a later release, an `Analytics` module is added to the classpath and automatically registers an `OrderConfirmedListener`. One publish call now triggers an additional side effect.

~~~mermaid
flowchart TD
    P[OrderConfirmed publisher] --> B[Global bus]
    B --> I[Inventory reservation]
    B --> N[Customer notification]
    B --> A[Analytics projection]
    B --> S[Shipping request]
    B --> R[Risk review]
~~~

The publisher does not realize consumer count grew from two to five. Adding subscribers can:

- Increase latency if dispatched synchronously.
- Increase queue or thread pressure if dispatched asynchronously.
- Introduce extra side effects like emails or shipments.
- Alter processing order or retry counts.
- Expose data to modules that do not need it.
- Create new dependencies on schema and timing.

Large fan-out is not inherently wrong. Events can be designed for many independent reactions. The requirement is that fan-out must be intentional, documented, and tested.

## 9. Feedback Loops and Event Cycles

An event bus can create feedback loops even with zero import cycles:

~~~mermaid
flowchart LR
    A[Order handler] -->|OrderUpdated| B[Inventory handler]
    B -->|InventoryAdjusted| C[Order handler]
    C -->|OrderUpdated| A
~~~

Example:

1. `OrderUpdated` triggers Inventory recalculation.
2. `InventoryAdjusted` causes Order to update status.
3. Order emits `OrderUpdated` again.
4. The loop continues without stopping conditions or distinct event semantics.

Common causes:

- Handlers re-emit the same event without checking whether real state changed.
- Events carry current state and consumers rewrite that same state.
- Missing causation IDs or workflow state.
- Consumers process duplicate events as brand-new changes.
- Wildcard subscribers listen to events they themselves emit.

### 9.1. Controlling Feedback Loops

- Distinguish commands (action requests) from events (occurred facts).
- Give every event a stable event ID.
- Use causation IDs and correlation IDs to trace origins.
- Build idempotent consumers storing processed message markers.
- Emit new events only when genuine state transitions happen.
- Define clear ownership per state and avoid multiple consumers writing to the same source of truth.
- Use versions to reject stale events or invalid updates.

Do not add a global boolean flag to suppress repeated events without understanding the cycle's source. Identify the loop and the business rules causing it.

## 10. Making the Publisher-Subscriber Graph Visible

A system using an event bus needs quick answers to:

- Who emits each event?
- Who subscribes to it?
- Which process runs each subscriber?
- What side effects does each subscriber trigger?
- Is the event handled synchronously or asynchronously?
- What ordering guarantees exist?
- How are retries, dead-letters, and duplicates handled?
- Who owns the schema and approves changes?

### 10.1. Event Catalogs

An event catalog inventories contracts and subscriptions. It can live in architecture docs or automatically verified metadata.

| Event | Producer/Owner | Subscriber | Primary Effect | Notes |
| --- | --- | --- | --- | --- |
| OrderSubmitted | Order | Inventory | Creates reservation request | Does not mean stock is already reserved. |
| InventoryReserved | Inventory | Order workflow | Updates progress | Carries order ID and version. |
| PaymentCaptured | Payment | Order, Ledger | Updates payment and ledger | Emitted only after capture confirmation. |
| OrderCancelled | Order | Inventory, Notification | Releases reservation and notifies | Consumers must be idempotent. |

Catalogs should reflect actual subscribers, not just intended ones. If auto-discovery is used, generate lists from runtime registries and diff them against reviewed catalogs.

### 10.2. Explicit Subscription Declarations

Instead of letting subscribers self-register anywhere, declare subscriptions clearly in module wiring or the composition root:

~~~java
@Configuration
class OrderEventConfiguration {

    @Bean
    ApplicationListener<OrderSubmitted> inventorySubscription(
        InventoryReservationHandler handler
    ) {
        return handler::onOrderSubmitted;
    }
}
~~~

This illustrates declaring a listener explicitly. Actual configuration varies by framework and bus type. The goal is letting reviewers see which module receives which event and what dependencies are injected.

### 10.3. Bounded Event Channels

If multiple domains share a global bus, consider scoping channels by context or capability:

- `OrderEvents` for order-lifecycle events.
- `InventoryEvents` for stock events.
- `PaymentEvents` for payment events.

Scoped channels clarify ownership and bound subscriptions. However, renaming a global bus into multiple interfaces is insufficient if the underlying implementation still permits unchecked wildcard subscriptions across modules.

### 10.4. Subscription Inventories in CI

Add checks or reports verifying:

- Event contracts have owners and versions.
- New subscribers are declared in module wiring.
- Modules do not subscribe to unauthorized events.
- No wildcard subscriptions exist outside approved exceptions.
- Schema changes trigger contract tests or compatibility checks.

The goal is making changes to the subscriber graph reviewable in pull requests.

## 11. When to Use Explicit Ports Instead of an Event Bus?

Events fit when a publisher announces an occurrence and multiple consumers can react independently. However, if a consumer needs an immediate result to decide whether to continue or stop, a synchronous port is usually clearer.

| Need | Better-Suited Mechanism | Reason |
| --- | --- | --- |
| Immediate result needed to finish a use case | Explicit port / method call | Caller knows who is invoked and gets a direct answer. |
| Multiple independent consumers react after an occurrence | Event contract | Producer does not orchestrate individual consumers. |
| Long-running workflow across multiple services | Saga / orchestrator or event workflow | Requires durable state, timeouts, and compensations. |
| Internal notification within one module | Scoped in-process event | Keeps scope small and easily testable. |
| Cross-process messaging or durability needed | Message broker with outbox/inbox | Supports delivery guarantees and crash recovery. |
| Consumer needs to read current data | Query port / read model | Events do not replace query APIs. |

Do not adopt an event bus merely to remove constructor dependencies. An explicit dependency is usually easier to understand and test than a hidden subscriber when the use case truly requires that collaborator's result.

## 12. Example Refactoring from Global Bus to Scoped Contracts

### 12.1. Initial Design

~~~java
public final class GlobalBus {
    private static final Map<String, List<Consumer<Object>>> HANDLERS =
        new ConcurrentHashMap<>();

    public static void subscribe(
        String topic,
        Consumer<Object> handler
    ) {
        HANDLERS.computeIfAbsent(topic, key -> new CopyOnWriteArrayList<>())
            .add(handler);
    }

    public static void publish(String topic, Object payload) {
        HANDLERS.getOrDefault(topic, List.of())
            .forEach(handler -> handler.accept(payload));
    }
}
~~~

Producer:

~~~java
GlobalBus.publish("order.confirmed", order);
~~~

Subscriber:

~~~java
GlobalBus.subscribe("order.confirmed", payload -> {
    Order order = (Order) payload;
    inventory.reserve(order.getId(), order.getLines());
});
~~~

Problems:

- Topics are raw strings and payloads are `Object`.
- No compile-time contract.
- Global static state makes test subscription isolation hard.
- Consumers receive mutable entities and access internals.
- Subscriptions are invisible in producer constructors or wiring.
- Unclear whether handlers can throw, block, or emit further events.

### 12.2. Create an Explicit Event Contract

~~~java
public record OrderSubmitted(
    UUID eventId,
    String orderId,
    long version,
    Instant occurredAt,
    List<OrderLineSnapshot> lines
) {}

public record OrderLineSnapshot(String sku, int quantity) {}
~~~

The event carries the minimal snapshot required by subscribers rather than the full `Order` aggregate.

### 12.3. Use a Scoped Publisher Port

~~~java
public interface OrderEventPublisher {
    void publish(OrderSubmitted event);
}
~~~

The application use case depends on an Order-scoped event-publishing capability:

~~~java
class OrderApplicationService {
    private final OrderRepository orders;
    private final OrderEventPublisher events;

    OrderApplicationService(
        OrderRepository orders,
        OrderEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    void submit(String orderId) {
        Order order = orders.getRequired(orderId);
        order.submit();
        orders.save(order);

        events.publish(toSubmittedEvent(order));
    }
}
~~~

In systems requiring no lost events after commit, the `OrderEventPublisher` implementation can write to an outbox in the same transaction instead of publishing directly into an in-memory bus.

### 12.4. Declare Subscribers at the Boundary

~~~java
class InventoryOrderSubmittedHandler {
    private final InventoryReservation reservation;

    InventoryOrderSubmittedHandler(InventoryReservation reservation) {
        this.reservation = reservation;
    }

    void on(OrderSubmitted event) {
        reservation.reserve(
            new ReserveInventoryCommand(event.orderId(), event.lines())
        );
    }
}
~~~

The handler depends only on the event contract and Inventory capability. Handler registration should be declared in the composition root or module integration layer so the publisher-subscriber graph is reviewable.

### 12.5. Transaction Considerations

Calling `publish` right after `orders.save()` only illustrates the flow. If saving and publishing are not coordinated under a single transactional mechanism, two failures can happen:

- Order commits, yet the event is never published.
- The event publishes, yet the Order transaction rolls back.

For durable events, write the event to an outbox in Order's transaction and have a background publisher relay it. Consumers need inbox/idempotency to handle duplicates.

## 13. Testing Event Buses and Dependency Graphs

### 13.1. Publisher Contract Tests

Verify producers emit the right event if and only if business conditions hold:

- `OrderSubmitted` emits only after a valid transition.
- Event contains order ID, version, and event ID.
- No event emits when the transaction rolls back.
- Payload excludes unnecessary sensitive information.

### 13.2. Independent Subscriber Tests

Verify handlers:

- Process valid events.
- Ignore or reject unsupported events per contract.
- Are idempotent on duplicate deliveries.
- Handle stale or lower-version events properly.
- Do not trigger unintended feedback loops.
- Handle errors and retries per policy.

### 13.3. Contract Compatibility Tests

When schemas evolve, verify producers and consumers:

- Required fields are not removed without migration.
- Older consumers tolerate new fields if backward compatibility is promised.
- New enum values or statuses have safe fallbacks.
- Schema versions and event versions are interpreted properly.

### 13.4. Fan-Out Tests

An integration test can assert that only declared subscribers register for an event:

- Event X triggers only declared handlers.
- Unauthorized modules do not silently pick up events via wildcards.
- Adding a subscriber updates the catalog and undergoes review.
- Events are never misrouted due to colliding string names.

### 13.5. Lifecycle and Isolation Tests

For in-process buses:

- Subscriptions register and unregister cleanly per lifecycle.
- Test contexts do not leak handlers from prior tests.
- Handlers run synchronously or asynchronously as configured.
- Handler exceptions have well-defined semantics.
- Queues or executors are bounded and shut down cleanly.

## 14. Observing and Operating Event Graphs

Understanding an event's impact requires tracing both producers and subscribers.

Useful fields:

- Event ID: identifies a single emission.
- Correlation ID: links multiple events in one workflow.
- Causation ID: identifies which event or command triggered the current event.
- Aggregate ID and version: tracks state changes on an entity.
- Producer name and schema version.
- Consumer name and handler result.
- Publish time, consume time, and processing duration.

Metrics to monitor:

- Events emitted by type.
- Actual active subscriber count per event.
- Event processing lag.
- Handler error and retry counts.
- Duplicate deliveries.
- Dead-letter counts.
- Queue depth or executor saturation.
- Workflows stuck waiting for events.

For in-process buses, logs and traces can record publisher, handler, and duration. For brokers, use distributed tracing to link producer spans with consumer spans via message headers or trace context.

Do not log full payloads if they contain PII, tokens, or payment data. Use event IDs, correlation IDs, and approved fields for investigations.

## 15. Process for Evaluating and Refactoring a Global Event Bus

1. **Locate all publish sites:** find global singletons, topic strings, event publishers, annotations, and dynamic registrations.
2. **Inventory actual subscribers:** inspect source, config, runtime registries, and classpath scans.
3. **Draw the graph:** document producers, events, subscribers, side effects, and downstream dependencies.
4. **Assign owners:** which module owns each event schema, data, and state?
5. **Assess fan-out:** which subscribers are required, optional, or purely analytical?
6. **Verify semantics:** under what preconditions does each event fire, and what ordering/durability applies?
7. **Find feedback loops:** could any subscriber emit events that re-trigger the originating producer?
8. **Classify communication:** what needs explicit ports, what belongs in events, and what needs a broker?
9. **Create event contracts:** types, IDs, versions, timestamps, minimal payloads, and semantics.
10. **Declare subscriptions:** move registrations into module wiring / composition root and update the catalog.
11. **Add tests:** contracts, fan-out, duplicates, ordering, lifecycle, and failure modes.
12. **Migrate gradually:** replace global topics with scoped contracts per publisher/subscriber; run parallel paths carefully if needed.
13. **Remove old paths:** only after confirming no subscribers or publishers remain on the global bus.
14. **Monitor runtime:** compare event counts, lag, retries, and side effects before and after refactoring.

Do not swap an entire bus in one shot if many modules depend on it. Migrate by event family while avoiding dual-publishing both paths in ways that duplicate side effects.

## 16. When Is a Global Event Bus Still Acceptable?

A shared bus can make sense when:

- The application is small with a single deployment unit.
- Events are simple internal notifications without complex workflows.
- Subscriber count is small and explicitly declared.
- Payloads are typed with clear owners.
- Durable delivery or crash recovery is not required.
- Tests verify subscriptions, lifecycle, and failure semantics.

As the system grows into multiple bounded contexts or independently deployed teams, scope event channels and ownership more strictly. Never let a global bus become a dumping ground where every module sends arbitrary uncontracted messages.

## 17. Common Mistakes

**Assuming an event bus eliminates dependencies.** It removes some direct calls, yet contract, timing, ordering, and side-effect dependencies remain. Document the publisher-subscriber graph.

**Using ownerless topic strings.** Typos and schema mismatches evade the compiler. Use versioned event types/schemas and catalogs.

**Allowing arbitrary wildcard subscriptions.** Fan-out shifts silently when new events appear. Declare subscriptions explicitly and guard changes in CI.

**Using Object payloads or mutable entities.** Consumers couple to internal object graphs and mutable state. Use immutable, minimal event DTOs.

**Treating in-process events like durable messages.** Process restarts drop in-memory events. Use an outbox and broker when durable delivery is needed.

**Assuming handlers run synchronously or in order.** Semantics depend on implementation and executors. Document and test timing/ordering.

**Ignoring duplicates or feedback loops.** Events can replay or trigger cyclic cascades. Use event IDs, causation IDs, versions, and idempotency.

**Letting one global subscriber do too much.** The handler becomes a hub of side effects and coupling. Split capabilities by owner and purpose.

**Hiding dependencies behind auto-discovery without an inventory.** Adding to the classpath quietly adds consumers. Generate subscription catalogs and review fan-out.

**Turning every method call into an event.** When callers need immediate results, events obscure use cases and hinder recovery. Use explicit ports for synchronous requests.

## 18. Review Checklist

- Is the bus a singleton/global registry accessible to every module?
- Do publishers define clear event types and semantics?
- Where are subscribers declared, and can all of them be listed completely?
- Do wildcards, catch-alls, or auto-discovery make fan-out unpredictable?
- Do event schemas have owners, versions, event IDs, and semantics?
- Do payloads leak entities, object graphs, or unnecessary sensitive data?
- Do subscribers depend on timing, ordering, or side effects of other subscribers?
- Is an in-process bus being confused with a durable message broker?
- Are transactional outbox/inbox patterns needed to prevent lost or duplicated events?
- Are there any feedback loops or event cycles?
- Do correlation IDs, causation IDs, and aggregate versions support tracing?
- Do contract, fan-out, lifecycle, and failure tests guard the boundary?
- Should parts of the flow use explicit ports instead of an event bus?
- Are subscriber changes visible and reviewed in CI?

A global event bus may hide consumers from producers, yet it never makes collaboration relationships vanish. Without explicit subscriptions, schemas, timing, and side effects, the system merely moves dependencies from source code into a runtime registry. Keep event contracts owned, make fan-out visible, scope channels cleanly, and test both publishers and subscribers. Use events for independent reactions and explicit ports for clear synchronous answers; choosing rightly reduces direct references while keeping the dependency graph understandable, operable, and safe to evolve.
