# Observer for Distributing Notifications and Managing Dependent Subscriptions

## Lesson Objectives

A component often needs to notify other components when its state or a business event changes. If the component producing the change calls each consumer directly, it must know the list of consumers, how to obtain them, and the call order. Every new consumer can force the change producer to be modified as well.

The **Observer** pattern decouples the notification publisher from receivers via subscription and unsubscription mechanisms. The publisher maintains a list of interested observers; when a relevant change occurs, it notifies registered observers.

In Loose Coupling design, Observer can reduce direct dependencies between publishers and consumers while establishing a clear collaboration contract. After this lesson, you can:

- Identify the roles of Subject/Publisher, Observer/Subscriber, and the notification contract.
- Design APIs for subscribing, unsubscribing, and dispatching notifications.
- Distinguish push notifications from pull notifications.
- Manage subscription lifecycles to avoid memory leaks and out-of-scope notifications.
- Choose appropriate ordering, error, synchronous, and asynchronous policies.
- Distinguish direct Observer from broker-based Publish-Subscribe.
- Test subscription, unsubscription, and notification delivery at the boundary.

## 1. The Problem: One Change Needs to Notify Multiple Parties

Suppose when an order is paid, the system needs to update the UI, record an audit entry, and send a receipt to the customer. A direct implementation looks like:

```typescript
class CheckoutService {
  constructor(
    private readonly orderRepository: OrderRepository,
    private readonly dashboard: Dashboard,
    private readonly audit: AuditLog,
    private readonly email: EmailSender,
  ) {}

  async pay(order: Order): Promise<void> {
    await this.orderRepository.markPaid(order.id);
    this.dashboard.refreshOrder(order.id);
    this.audit.recordPayment(order.id);
    await this.email.sendPaymentReceipt(order);
  }
}
```

`CheckoutService` knows every consumer and how to call each one. When adding a consumer such as revenue analytics or CRM sync, the service must change. It also has to decide call ordering, handle errors, and know each service's lifecycle.

Observer replaces a hardcoded list of calls with a notification contract. Interested parties subscribe themselves; the publisher emits notifications to the current observer list.

## 2. Roles in Observer

The Observer pattern typically involves these roles:

| Role | Responsibility | Example in Order Domain |
|---|---|---|
| Subject/Publisher | Manages the subscriber list and emits notifications on change. | `OrderPaidPublisher` |
| Observer/Subscriber | Registers interest and handles incoming notifications. | `ReceiptNotifier`, `SalesDashboard` |
| Event/Notification | Data describing the notified change or event. | `OrderPaid` |
| Subscription | Represents one registration and provides a way to unsubscribe. | `unsubscribe()` or `dispose()` |

General flow:

```mermaid
flowchart TD
    P[Publisher / Subject]
    E[Event / Notification]
    S1[Observer A]
    S2[Observer B]
    S3[Observer C]
    S1 -->|subscribe| P
    S2 -->|subscribe| P
    S3 -->|subscribe| P
    P -->|notify| E
    E --> S1
    E --> S2
    E --> S3
```

The publisher needs to know the observer contract and manage subscriptions. It does not need to know the implementation details of individual observers. Observers only receive published data and handle it according to their own responsibilities.

## 3. Minimal Observer Contract

A simple contract can consist of subscribe and unsubscribe methods:

```typescript
type Unsubscribe = () => void;

interface Observer<T> {
  update(notification: T): void;
}

interface Subject<T> {
  subscribe(observer: Observer<T>): Unsubscribe;
}
```

`subscribe()` returns an unsubscribe function. This allows subscribers to manage their lifecycle without calling an internal method directly on the publisher.

Example publisher:

```typescript
class InMemorySubject<T> implements Subject<T> {
  private readonly observers = new Set<Observer<T>>();

  subscribe(observer: Observer<T>): Unsubscribe {
    this.observers.add(observer);
    return () => {
      this.observers.delete(observer);
    };
  }

  publish(notification: T): void {
    for (const observer of [...this.observers]) {
      observer.update(notification);
    }
  }
}
```

The publisher stores observers in a `Set` to avoid duplicate subscriptions of the same object. When dispatching, it iterates over a snapshot of the subscription set. This prevents changes to the subscription list during callbacks from unexpectedly mutating the active iteration set.

An observer can be an object with an `update()` method or a callback function. Choosing between them depends on contract complexity and subscription management needs.

## 4. Complete Example: Notifying When an Order Is Paid

### 4.1. Define an Immutable Event

A notification should describe what happened and carry only the data consumers need:

```typescript
type OrderPaid = Readonly<{
  orderId: string;
  customerId: string;
  paidAmount: number;
  currency: string;
  occurredAt: string;
}>;
```

Do not pass an entire mutable `Order` aggregate if consumers only need a few values. Sending an immutable snapshot prevents observers from accidentally mutating order state and avoids coupling them to the aggregate's full internal structure.

### 4.2. Define the Publisher

```typescript
type OrderPaidHandler = (event: OrderPaid) => void;

class OrderPaidPublisher {
  private readonly handlers = new Set<OrderPaidHandler>();

  subscribe(handler: OrderPaidHandler): Unsubscribe {
    this.handlers.add(handler);
    let active = true;

    return () => {
      if (!active) return;
      active = false;
      this.handlers.delete(handler);
    };
  }

  publish(event: OrderPaid): void {
    for (const handler of [...this.handlers]) {
      handler(event);
    }
  }
}
```

The unsubscribe function can be called multiple times safely without side effects. This is helpful when multiple cleanup branches can be triggered.

### 4.3. Subscribing Observers

```typescript
const publisher = new OrderPaidPublisher();

const unsubscribeReceipt = publisher.subscribe((event) => {
  receiptNotifier.sendReceipt(event.orderId, event.customerId);
});

const unsubscribeDashboard = publisher.subscribe((event) => {
  dashboard.incrementPaidOrders(event.paidAmount, event.currency);
});
```

When an order is paid:

```typescript
publisher.publish({
  orderId: "ORD-2048",
  customerId: "CUS-100",
  paidAmount: 1250000,
  currency: "VND",
  occurredAt: new Date().toISOString(),
});
```

The publisher does not know whether an observer is an email service or a dashboard. It only emits an event conforming to the `OrderPaid` contract.

### 4.4. Unsubscribing When No Longer Needed

When a screen closes or a module ends its lifecycle, cancel its subscriptions:

```typescript
function disposeCheckoutScreen(): void {
  unsubscribeReceipt();
  unsubscribeDashboard();
}
```

In real applications, screen subscriptions typically tie to component lifecycles; subscriptions for application-wide services can be managed by the composition root or a lifecycle manager.

## 5. Push vs. Pull Notifications

Observers can receive data in two ways.

### 5.1. Push Model

The publisher sends the required data directly inside the notification:

```typescript
observer.update({
  orderId: "ORD-2048",
  status: "PAID",
  paidAmount: 1250000,
});
```

Advantages:

- Observers receive enough data to process without calling back into the publisher.
- Easy to test because observer inputs are explicit.
- Can use immutable event snapshots to avoid sharing mutable state.

Considerations:

- If the publisher sends too many fields, observers become coupled to a wide schema.
- If observers need vastly different data, the event can bloat or carry unnecessary information.
- Event data must be versioned and managed for compatibility when there are many consumers.

### 5.2. Pull Model

The publisher only announces that a change occurred; observers query the data they need:

```typescript
interface OrderChanged {
  orderId: string;
}

class OrderDetailsObserver {
  constructor(private readonly orders: OrderQuery) {}

  async update(event: OrderChanged): Promise<void> {
    const order = await this.orders.getById(event.orderId);
    this.refreshView(order);
  }
}
```

Advantages:

- Small events with minimal coupling to detailed data structures.
- Each observer chooses which data to read.
- The publisher does not need to know each observer's data needs.

Considerations:

- Observers generate extra calls to the data source.
- Data read later may have changed since the event was emitted.
- Observers gain a dependency on a query service or repository.

### 5.3. Choosing Push or Pull

| Criterion | Push | Pull |
|---|---|---|
| Data | Publisher sends snapshot/values in the event | Publisher sends a signal or identifier |
| Coupling | Consumers depend on event schema | Consumers depend on query API |
| Point-in-time consistency | Can preserve state at emission time | May observe state newer than emission time |
| Processing cost | Fewer follow-up queries | May trigger queries per observer |
| Best fit | Consumers need the same event data | Consumers need different views or the latest data |

Neither choice is universally superior. Decide based on event semantics, data volume, latency, and consistency requirements.

## 6. Managing Subscription Lifecycles

Subscription management is a vital part of Observer. If an observer finishes its lifecycle while the publisher still holds a reference to it, the publisher can keep invoking it and retain memory unnecessarily.

### 6.1. Memory Leaks from Forgetting to Unsubscribe

For instance, a UI component subscribes to updates:

```typescript
class OrderPanel {
  private readonly unsubscribe: Unsubscribe;

  constructor(publisher: OrderPaidPublisher) {
    this.unsubscribe = publisher.subscribe((event) => {
      this.showPaidStatus(event.orderId);
    });
  }

  dispose(): void {
    this.unsubscribe();
  }
}
```

If `dispose()` does not call the unsubscribe function, the publisher continues holding the callback. The callback may indirectly retain references to the panel, its data, or expired resources.

### 6.2. Tying Subscriptions to Lifecycle

Useful practical guidelines:

- Subscribe observers when a component is created or a use case starts.
- Unsubscribe when the component is destroyed, the request scope ends, or the module unloads.
- For application-lifetime subscriptions, the composition root or lifecycle manager is responsible for releasing them at shutdown.
- If an observer needs to re-subscribe, ensure it does not unintentionally create duplicate subscriptions.

Multiple cleanup functions can be grouped into a manager object:

```typescript
class SubscriptionGroup {
  private readonly cleanups: Unsubscribe[] = [];

  add(unsubscribe: Unsubscribe): void {
    this.cleanups.push(unsubscribe);
  }

  dispose(): void {
    for (const cleanup of this.cleanups.splice(0).reverse()) {
      cleanup();
    }
  }
}
```

A subscription group lets a component release all of its registrations at one clear point. Calling `dispose()` again leaves no cleanups left to run.

### 6.3. Duplicate Registrations and Unsubscription

Specify clearly:

- whether registering the same observer twice counts as one or two subscriptions;
- whether unsubscribing once cancels all or just one registration;
- whether calling unsubscribe multiple times is safe;
- if unsubscription happens during `publish()`, whether the observer can still receive the current event;
- whether a new registration during `publish()` receives the active event or only subsequent ones.

A publisher using a `Set` typically treats the same callback as a single subscription. If multiple independent subscriptions for the same callback are needed, assign distinct subscription IDs rather than relying on function identity.

## 7. Delivery Ordering and Modifying the Observer List

If processing order has business significance, the publisher must publish clear rules. JavaScript's `Set` preserves insertion order, but you should not rely on that implementation detail as a business contract if ordering must be guaranteed long term.

Common options:

- **Registration order:** simple, suitable when order does not matter or is already controlled.
- **By priority:** each subscription has an explicit priority; the publisher sorts before dispatching.
- **Unordered / no guarantee:** suitable when observers are independent and processing order is irrelevant.
- **Sequential async:** the next observer runs only after the previous observer completes.
- **Parallel:** independent observers run concurrently, with non-fixed completion order and timing.

Snapshotting the observer list before iterating defines clear behavior when subscribing/unsubscribing inside callbacks:

```typescript
publish(event: OrderPaid): void {
  const currentObservers = [...this.observers];
  for (const observer of currentObservers) {
    observer.update(event);
  }
}
```

With this approach, an observer added during `publish` receives notifications on the next publish. An observer removed mid-loop may still exist in the current snapshot. If unsubscription must take effect even within the current snapshot, check each subscription's active flag before invoking it.

## 8. Handling Observer Errors

An observer may throw an exception, time out, or fail while processing a notification. If the publisher does not define an error policy, one failing observer can prevent other observers from receiving the notification.

### 8.1. Synchronous Errors

In a direct loop, if the first observer throws and the publisher does not catch it, the loop aborts. Subsequent observers are never called.

An error-isolation policy might look like:

```typescript
publish(event: OrderPaid): void {
  for (const observer of [...this.observers]) {
    try {
      observer.update(event);
    } catch (error) {
      this.errorHandler.report(error, observer, event);
    }
  }
}
```

This policy lets other observers continue. However, it also means the publisher does not propagate observer handling errors back to the caller. That behavior must be documented and backed by error reporting.

### 8.2. Asynchronous Errors

If observers return Promises, the contract must clarify whether the publisher awaits results or only triggers execution:

```typescript
type AsyncObserver<T> = (event: T) => Promise<void>;

class AsyncPublisher<T> {
  private readonly observers = new Set<AsyncObserver<T>>();

  subscribe(observer: AsyncObserver<T>): Unsubscribe {
    this.observers.add(observer);
    return () => this.observers.delete(observer);
  }

  async publishSequential(event: T): Promise<void> {
    for (const observer of [...this.observers]) {
      await observer(event);
    }
  }

  async publishParallel(event: T): Promise<void> {
    await Promise.all([...this.observers].map((observer) => observer(event)));
  }
}
```

`publishSequential()` preserves completion order, but a slow observer delays subsequent ones. `publishParallel()` runs concurrently, though `Promise.all()` rejects as soon as one promise rejects while other tasks may still be running. If per-observer error isolation is required, use `Promise.allSettled()` and aggregate results.

### 8.3. Choosing a Policy Based on Semantics

| Policy | Behavior | Best Fit |
|---|---|---|
| Fail-fast | Stop on the first failing observer | All observers are mandatory and failures must return to the caller |
| Continue-on-error | Record the error and proceed to remaining observers | Independent observers; one failing consumer should not block others |
| Sequential async | Await each observer in order | Ordering dependencies or resource limits exist |
| Parallel async | Run concurrently and aggregate outcomes | Independent observers, prioritizing low latency |
| Durable queue | Persist notification for later retry | Reliability needed, cross-process handling, or eventual consistency accepted |

Never silently swallow errors. If notifications carry critical business meaning such as payments, invoicing, or compliance, define retries, dead-letter handling, idempotency, and processing observability.

## 9. Synchronous vs. Asynchronous Observer

In-process observers are often invoked synchronously or through an internal event emitter. This is simple, but publisher and observer remain tied to the same process, lifecycle, and failure mechanism.

For asynchronous notifications, specify:

- whether the publisher awaits observer completion;
- whether the event is durably persisted before reporting success;
- whether retries can cause duplicate processing;
- whether event ordering for the same aggregate is preserved;
- whether consumers can handle replayed stale events;
- how event schemas evolve across versions.

If notifications must survive process crashes, an in-memory observer list is insufficient. You may need a message broker, transactional outbox, or durable queue. An in-memory Observer pattern does not inherently provide durable delivery guarantees.

## 10. Distinguishing Observer from Publish-Subscribe

Both models let one party emit notifications and many parties receive them, but the degree of coupling differs.

| Criterion | Observer | Publish-Subscribe |
|---|---|---|
| Relationship | Subject usually holds direct references to observers or callbacks | Publisher sends to a channel/topic; a broker or event bus routes to subscribers |
| Scope | Usually within the same process and object graph | Can be in-process or across network/multiple services |
| Registration | Call `subscribe()` on the subject | Register with broker/topic or subscription manager |
| Lifecycle | Usually tied to objects or components | Can be durable, per consumer group, or per broker config |
| Delivery | Usually direct via calls | May queue, retry, persist durably, and redeliver depending on platform |
| Coupling | Publisher does not know concrete business logic, yet still manages observers directly | Publisher may not know subscribers exist; broker manages routing |

Observer typically fits internal updates within an application. Publish-Subscribe is useful when decoupling producers and consumers across channels, processes, or independent services.

Not every event bus guarantees durable delivery. Check the actual semantics of the library or broker: storage, retries, ordering, duplicates, retention, and consumer acknowledgements.

## 11. Managing Event Contracts and Data Dependencies

Observer reduces dependencies on concrete consumers, but publisher and observers still share a dependency on the notification contract. If an event contains entire internal objects, consumers become coupled to the publisher's structure.

Prefer events describing business facts and carrying minimal required data:

```typescript
type OrderPaid = Readonly<{
  eventId: string;
  orderId: string;
  paidAmount: number;
  currency: string;
  occurredAt: string;
  version: 1;
}>;
```

The contract should clarify:

- event name and meaning;
- unique identifier for duplicate detection;
- timestamp when the event occurred;
- snapshot data at emission time;
- schema version and compatibility rules;
- which fields are required and which may be absent;
- which guarantees consumers can rely on.

If consumers need the latest state, the event can carry just an identifier and consumers query an appropriate API. If consumers need the exact state at the time the event occurred, send a semantically complete snapshot.

## 12. Dependency Injection and Subscription Management

Observers often need their own dependencies to handle notifications, such as repositories, loggers, or API clients. Inject them via constructor rather than letting observers instantiate concrete services themselves:

```typescript
class ReceiptObserver {
  constructor(
    private readonly receipts: ReceiptSender,
    private readonly logger: Logger,
  ) {}

  update(event: OrderPaid): void {
    void this.receipts.send(event).catch((error) => {
      this.logger.error("Unable to send receipt", { orderId: event.orderId, error });
    });
  }
}
```

The composition root constructs the publisher and observers and wires subscriptions:

```typescript
const publisher = new OrderPaidPublisher();
const receiptObserver = new ReceiptObserver(receiptSender, logger);
const unsubscribeReceipt = publisher.subscribe((event) => receiptObserver.update(event));
```

For application-lifetime observers, the composition root holds and invokes the unsubscribe function on shutdown. For per-request or per-component observers, the owning scope holds subscriptions and cancels them when the scope ends.

Do not let the publisher become a service locator. The publisher only manages dispatching notifications and subscriptions; creating observers and supplying dependencies belong to the composition root or lifecycle manager.

## 13. Observer Design Process

### Step 1: Identify the Event or Change to Notify

Choose a meaningful event, such as `OrderPaid`, `InventoryChanged`, or `DocumentPublished`. Avoid generic notifications like `SomethingChanged` when consumers need clear semantics.

### Step 2: Identify Publisher and Observers

The publisher is the component authorized to emit the event or owning the source of change. Observers are components that need to react. Avoid letting an unrelated consumer re-emit events on behalf of the owner if that blurs ownership.

### Step 3: Design the Notification Contract

Choose push or pull, define data types, emission timing, versioning, and guarantees. Prefer immutable data and avoid exposing internal entities.

### Step 4: Design the Subscription API

Specify how to subscribe, unsubscribe, handle duplicate registrations, and behave when subscriptions change during notification. Return a cleanup handle so subscribers can manage their lifecycle.

### Step 5: Choose Delivery Semantics

Specify ordering, sync/async, sequential/parallel execution, and error policy. If durability is needed, choose a queue/broker mechanism rather than relying on an in-memory observer list.

### Step 6: Wire and Manage Lifecycles

Use DI to supply dependencies to observers. The composition root or lifecycle manager is responsible for subscribing and unsubscribing within the right scope.

### Step 7: Test Contracts and Edge Cases

Verify that subscribers receive the right events, unsubscription takes effect, errors do not drop notifications for other observers per policy, and schema changes do not unintentionally break consumers.

## 14. Testing Observer

Key tests to include:

| Test | What to Verify |
|---|---|
| Subscription | Registered observer receives appropriate notifications. |
| Multiple observers | All subscribed observers receive notifications once per chosen semantics. |
| Unsubscription | Observer receives no further notifications after unsubscribe takes effect. |
| Repeated unsubscribe | Calling unsubscribe repeatedly causes no errors or accidental removal of other subscriptions. |
| Subscribe during notify | New observer receives or skips the current event according to published rules. |
| Unsubscribe during notify | Behavior for the current snapshot and subsequent emissions is well defined. |
| Observer failure | Remaining observers are handled according to error policy. |
| Asynchronous | Publisher awaits, runs concurrently, or records errors with correct semantics. |
| Lifecycle | Completed component is no longer retained by publisher subscriptions. |
| Contract/version | Consumers remain compatible with published event schemas. |

Example subscription and unsubscription test:

```typescript
it("stops notifying an observer after unsubscribe", () => {
  const publisher = new OrderPaidPublisher();
  const received: OrderPaid[] = [];
  const unsubscribe = publisher.subscribe((event) => received.push(event));

  publisher.publish(firstEvent);
  unsubscribe();
  publisher.publish(secondEvent);

  expect(received).toEqual([firstEvent]);
});
```

Tests should verify observable behavior through the contract. Avoid locking tests to the publisher's internal collection structure if that structure is not part of the public API.

## 15. Common Pitfalls

- **Forgetting to unsubscribe:** publisher keeps holding callbacks or observers after a component's lifecycle ends, causing memory leaks and out-of-scope updates.
- **Sending mutable aggregates:** observers depend on internal structure and may mutate publisher state.
- **Leaving ordering unspecified:** consumers rely on implicit insertion order while the publisher later changes collections or dispatch mechanisms.
- **No error isolation:** one failing observer prevents remaining observers from receiving notifications.
- **Ignoring Promises:** publisher calls async observers without awaiting or catching rejections.
- **Running in parallel despite dependencies:** a downstream observer needs an upstream observer's result while the publisher dispatches concurrently.
- **Duplicate subscriptions:** the same callback is added multiple times and handles one event repeatedly by mistake.
- **Using in-memory Observer for durable delivery:** process termination loses unprocessed notifications stored only in memory.
- **Confusing Observer with Pub-Sub:** brokers/topics decouple processes and route messages; direct subjects typically hold observers inside the same object graph.
- **Letting the publisher instantiate concrete consumers:** the publisher ends up knowing how to construct every observer, eroding decoupling benefits.
- **Not defining event semantics:** consumers misinterpret when the event occurred or what state the notification reflects.

## 16. Self-Review Checklist

- [ ] Does the publisher have clear responsibility for emitting notifications?
- [ ] Do observers depend only on the notification contract they need?
- [ ] Do events have concrete semantics and minimal required data?
- [ ] Is transmitted data immutable or a safe snapshot?
- [ ] Does the `subscribe` API return a handle for unsubscribing?
- [ ] Are subscription lifecycles tied to the proper component/request/application scope?
- [ ] Are rules for duplicate registrations and mid-notify subscription changes clear?
- [ ] Are ordering, sync/async behavior, and error policies documented?
- [ ] Is a broker or durable queue needed instead of an in-memory Observer?
- [ ] Do observers receive dependencies via DI and get wired at the composition root?
- [ ] Do unit/contract/integration tests cover subscription, unsubscription, failures, and lifecycles?

Observer enables a publisher to notify interested components without directly invoking each consumer. That benefit lasts only when notification contracts are clear, subscription lifecycles are managed, and delivery semantics are explicitly defined. Choose Observer for appropriate direct collaboration inside an application; when durable delivery or cross-network service decoupling is required, consider Publish-Subscribe and a broker with explicitly designed guarantees.
