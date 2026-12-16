# Managing Callback Registration and When Event Delivery Begins

Callbacks and event handlers let a component react when an event occurs without the publisher directly invoking each consumer. This communication style reduces direct coupling, yet introduces a critical design question: **when is a callback registered, when does it actually begin receiving events, and who is responsible for ending the registration?**

If a publisher emits an event before a listener is registered, an in-memory event bus may drop the event. If a callback is registered multiple times, one event can trigger the same handling logic multiple times. If a listener is not unsubscribed when the component stops, stale callbacks can keep running, retain references to expired objects, or leak resources.

In loose-coupling design, callback registration is part of a component's lifecycle and must be managed explicitly. This lesson explains how to design subscription contracts, determine readiness timing, organize startup and shutdown order, handle in-flight callbacks, and test event delivery scenarios.

## 1. Distinguishing Callback Registration from Event Reception

### 1.1. A Callback Is a Reactive Contract

A callback is a function passed to another component for that component to invoke when a condition occurs. An event handler is a callback responsible for processing an emitted event.

Example:

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
  occurredAt: string;
};

type EventHandler<T> = (event: T) => void | Promise<void>;

interface EventBus {
  subscribe<T>(
    topic: string,
    handler: EventHandler<T>,
  ): Promise<Subscription>;

  publish<T>(topic: string, event: T): Promise<void>;
}

interface Subscription {
  unsubscribe(): Promise<void>;
}
~~~

The publisher knows only the topic name and the event contract. The subscriber registers a handler to receive matching events. The publisher does not need to know concrete classes or the list of active listeners.

### 1.2. Three Distinct Moments to Separate

A subscription involves at least three distinct moments:

1. **Registration requested:** the component calls `subscribe` and provides the callback.
2. **Registered:** the event source has recorded the callback or configured the consumer.
3. **Ready to receive events:** the delivery mechanism can route events to the callback according to system guarantees.

For an in-memory event bus, these three moments often nearly coincide because listener registration can complete synchronously. For a remote broker, subscribing may involve network connections, authentication, consumer creation, joining a consumer group, or receiving partition assignments before actually being ready.

Do not treat calling `subscribe` as proof that the callback can already receive events. The contract must state clearly when registration is considered complete.

### 1.3. Registering a Callback Does Not Mean Events Are Replayed

An in-memory event bus typically delivers events only to listeners registered at the time of `publish`. If an event is emitted before the subscriber registers, the new listener may never see that event.

A persistent message broker can retain events for later consumption, yet this behavior depends on retention, consumer groups, offsets, and replay policies. Creating a new subscription does not automatically guarantee receiving all historical events.

Identify clearly what kind of event source the system uses:

- **Ephemeral pub/sub:** receives events only while the listener is active.
- **Durable subscription:** messages are persisted and the consumer can resume receiving after reconnecting.
- **Replay from offset or checkpoint:** the consumer can request re-reading part of the history.
- **Object-lifecycle internal callback:** exists only while a component or request remains active.

Never apply assumptions from one type of event source to another.

## 2. Determining When Event Reception Begins

### 2.1. Register Before Publishers Start Emitting

For an in-process event bus, startup ordering typically needs to ensure:

1. Create the event bus.
2. Create subscribers and register callbacks.
3. Wait for registration to complete.
4. Start publishers or open endpoints that receive requests capable of emitting events.

Example:

~~~ts
async function startApplication(): Promise<void> {
  const eventBus = createEventBus();

  const orderNotifications = new OrderNotificationSubscriber(eventBus);
  await orderNotifications.start();

  const orderService = createOrderService(eventBus);
  const server = createHttpServer(orderService);

  await server.listen();
}
~~~

By the time the server begins accepting requests, the subscriber is registered. If a request creates and emits `OrderConfirmed` right after the server opens its port, the in-process listener is already ready.

If registration fails, startup must handle it according to policy. If notifications are a required part of startup or business flows, the application should not silently proceed as if the listener were active.

### 2.2. Do Not Register Implicitly in Constructors

A surprising pattern is registering callbacks directly inside a constructor:

~~~ts
class OrderNotificationSubscriber {
  constructor(private readonly events: EventBus) {
    this.events.subscribe("order.confirmed", this.handle);
  }

  private handle = async (event: OrderConfirmed) => {
    // Send notification.
  };
}
~~~

Object creation simultaneously produces a side effect and registers a listener. The wiring layer struggles to tell when the listener becomes active, where initialization can fail, and who must unsubscribe.

Constructors should set up internal state and accept collaborators. Use an explicit `start`/`register` method to begin receiving events, and `stop`/`close` to end the lifecycle.

### 2.3. Separate Registration from Opening Traffic

In an HTTP application, subscribers can start before the server accepts requests. In a worker, handlers can be registered and consumer readiness awaited before marking the process healthy.

Reference sequence:

~~~mermaid
flowchart TD
    A[Create configuration and resources] --> B[Create event bus/client]
    B --> C[Register callbacks]
    C --> D{Subscription ready?}
    D -->|No| E[Fail startup or retry per policy]
    D -->|Yes| F[Mark subscriber ready]
    F --> G[Open traffic or start publishers]
    G --> H[Receive and process events]
    H --> I[Stop accepting traffic]
    I --> J[Unsubscribe and drain callbacks]
    J --> K[Close resources]
~~~

The exact order depends on the event source and business requirements. The diagram emphasizes that readiness must be established before the system accepts work that can generate events.

### 2.4. Process Readiness Differs from Subscriber Readiness

A process may already be running while a subscriber is not yet ready. If a readiness probe only checks whether the HTTP server port is open, the orchestrator can route traffic prematurely.

Track separate states if appropriate:

- `starting`: establishing connections or registering handlers.
- `ready`: subscription is operational according to the contract.
- `stopping`: not accepting new work.
- `failed`: unable to satisfy operational conditions.

In an application with multiple subscribers, readiness can depend on which subscribers are mandatory. A disabled optional subscriber need not block the whole application, whereas a subscriber mandatory for critical workflows may need to gate readiness.

## 3. Designing a Subscription Contract with a Clear Lifecycle

### 3.1. Return a Handle for Unsubscribing

A `subscribe` call should return a handle or token representing that registration. The handle allows the exact component owning the callback to unsubscribe at the end of its lifecycle.

~~~ts
interface Subscription {
  unsubscribe(): Promise<void>;
}

interface EventBus {
  subscribe<T>(
    topic: string,
    handler: EventHandler<T>,
  ): Promise<Subscription>;
}
~~~

In this contract, the Promise should resolve only once the subscription has been registered under the event source's guarantees. If an adapter needs to distinguish registration from readiness, express that explicitly with a separate method or state rather than making clients guess.

### 3.2. Define What `unsubscribe` Means

The `unsubscribe` contract should answer:

- After `unsubscribe` completes, will new events still invoke the handler?
- Do callbacks that began before `unsubscribe` continue running?
- Does `unsubscribe` wait for in-flight callbacks to finish?
- Is calling `unsubscribe` multiple times safe?
- If the event source has lost connection, how does unsubscribing behave?

A useful convention is idempotent `unsubscribe`: calling it multiple times produces a safe outcome. However, stopping new event delivery and waiting for running callbacks are two distinct requirements. If draining is needed, the contract can expose an explicit `close`/`drain` operation.

### 3.3. Example of Managing Subscriber Lifecycle

~~~ts
class OrderNotificationSubscriber {
  private subscription?: Subscription;
  private starting?: Promise<void>;

  constructor(
    private readonly events: EventBus,
    private readonly handler: OrderNotificationHandler,
  ) {}

  async start(): Promise<void> {
    if (this.subscription) {
      return;
    }

    if (this.starting) {
      return this.starting;
    }

    this.starting = this.register();

    try {
      await this.starting;
    } finally {
      this.starting = undefined;
    }
  }

  private async register(): Promise<void> {
    const subscription = await this.events.subscribe<OrderConfirmed>(
      "order.confirmed",
      (event) => this.handler.handle(event),
    );

    this.subscription = subscription;
  }

  async stop(): Promise<void> {
    if (this.starting) {
      await this.starting;
    }

    const current = this.subscription;
    this.subscription = undefined;

    await current?.unsubscribe();
  }
}
~~~

This example illustrates preventing duplicate registrations when `start` is called repeatedly and retaining the handle to unsubscribe. In production code, explicitly specify what happens if `stop` is called while `start` is pending or if `register` fails. An explicit state machine may fit better when the subscriber has multiple connection and retry states.

### 3.4. Do Not Hold Handles Outside the Callback Owner

The component registering a callback usually knows which responsibility the callback serves and when that responsibility ends. It should own the subscription handle or delegate ownership to an explicit lifecycle manager.

Do not let a global event bus register callbacks from multiple modules with no mechanism identifying who is responsible for unsubscribing. When a module unloads, a test ends, or the application shuts down, stale callbacks can linger.

## 4. Managing Duplicate Registrations and Idempotency

### 4.1. `start` May Be Called Multiple Times

Frameworks or lifecycle hooks may invoke `start` again during reload, reconnect, or error recovery. If each `start` registers a new listener, a single event will be processed multiple times.

Safeguards:

- Track current subscription state.
- Make `start` idempotent or reject invalid state transitions.
- Re-register only after the previous subscription has been cleaned up.
- Use a stable registration key if the event source supports it and the contract allows it.
- Test that calling `start` repeatedly creates only the expected number of subscriptions.

Do not rely on the broker deduplicating identical registrations unless the client library or broker explicitly guarantees it.

### 4.2. Idempotent Registration vs. Idempotent Handling

Two distinct problems are often confused:

- **Idempotent registration:** calling `start` or `subscribe` repeatedly does not create extra unintended listeners.
- **Idempotent handling:** receiving the same event multiple times does not produce duplicate business side effects.

A subscription registered only once can still receive the same event multiple times due to retries or broker delivery semantics. Therefore, handlers must be designed for actual delivery guarantees, typically using event IDs, deduplication, or idempotent writes.

### 4.3. Example of Preventing Duplicate Event Processing

~~~ts
interface ProcessedEventStore {
  hasProcessed(eventId: string): Promise<boolean>;
  markProcessed(eventId: string): Promise<void>;
}

class OrderNotificationHandler {
  constructor(
    private readonly processed: ProcessedEventStore,
    private readonly notifications: NotificationGateway,
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    if (await this.processed.hasProcessed(event.eventId)) {
      return;
    }

    await this.notifications.sendOrderConfirmed(event.orderId);
    await this.processed.markProcessed(event.eventId);
  }
}
~~~

This illustrates the concept only. In a real system, checking for duplicates, sending notifications, and recording completion may need transactions, outbox/inbox patterns, or idempotency keys to eliminate the gap if the process crashes between steps. If sending succeeds yet `markProcessed` fails, redelivering the event could send the notification again.

## 5. Managing When Publishers Start Emitting

### 5.1. Publishers Should Not Emit Before Listeners Are Ready if Events Are Ephemeral

With an in-memory event bus that does not persist events, a publisher emitting before subscribers register can lose events. The straightforward fix is ordering startup: register listeners first, then open traffic or activate publishers.

If publisher and subscriber are independent processes, global startup order cannot always be controlled. In that case, use a persistent broker, durable subscriptions, or an appropriate state/outbox mechanism.

### 5.2. Durable Subscriptions and Offsets

With a broker, "subscribed" can mean several different things:

- The consumer has established a connection.
- The consumer has joined a group.
- Partitions have been assigned.
- The consumer has started polling.
- The consumer has committed an offset or checkpoint.

The application must know which condition suffices for marking readiness. If avoiding missed events matters, understand retention, offset reset policy, subscription persistence, and how consumers resume after reconnects.

An existing consumer group can resume from its committed offset. A new group may start from `earliest` or `latest` depending on configuration. Picking the wrong policy can reprocess history or skip earlier events.

### 5.3. Outbox When Data and Events Must Stay Consistent

If a use case saves business changes and then publishes an event, the process can crash between the two steps. A transactional outbox writes business data and an outbox event record in the same database transaction; a separate publisher emits outbox records afterward.

This ensures events are not lost simply because the publisher was not running at commit time. Subscribers can start later and receive events according to storage retention. Consumers must still handle duplicates safely because the publisher may resend when uncertain whether the broker acknowledged a message.

Not every internal callback needs a broker or outbox. Choose the mechanism based on durability requirements, scale, recoverability, and process boundaries.

## 6. Handling In-Flight Callbacks When Stopping a Component

### 6.1. `unsubscribe` Does Not Automatically Cancel Running Callbacks

Suppose a callback has started processing an event, and then the application calls `unsubscribe`. Many event sources only prevent future invocations; the running callback continues. If the component closes its database connection immediately, the callback can fail mid-flight.

Distinguish:

- **Stop accepting:** accept no new events.
- **Unsubscribe:** remove the listener from the event source.
- **Drain:** wait for already-started callbacks to finish within a time limit.
- **Cancel:** ask running callbacks to stop if handlers support cancellation.
- **Dispose:** release resources after work has ended or been handled per policy.

Never assume `unsubscribe` automatically drains in-flight work. Verify and document adapter semantics.

### 6.2. Shutdown Sequence

A typical shutdown sequence:

1. Mark the component as stopping so no new work is accepted.
2. Stop publishers or stop accepting traffic that could generate new in-process events.
3. Unsubscribe listeners or pause consumers.
4. Wait for running callbacks to finish within a deadline.
5. Handle unfinished messages according to broker semantics: ack, nack, retry, or leave for redelivery.
6. Close databases, HTTP clients, and resources used by handlers.

For broker-based consumers, acknowledge messages only after work reaches its contract completion condition. If the process stops before acking, the message can be redelivered; handlers must tolerate that.

### 6.3. Using `AbortSignal` or Cancellation Tokens When Appropriate

A long-running callback may need to receive cancellation signals:

~~~ts
type EventHandler<T> = (
  event: T,
  signal: AbortSignal,
) => Promise<void>;

interface Subscription {
  unsubscribe(): Promise<void>;
  drain(deadlineMs: number): Promise<void>;
}
~~~

The event source or lifecycle manager can provide an `AbortSignal` when stopping. Handlers should check the signal at safe points and release resources properly.

Do not abort mid-write without knowing what state the transaction is in. Cancellation must coordinate with transactions, idempotency, and recovery workflows.

## 7. Error Handling and Callback Execution Order

### 7.1. Define Where Callback Errors Are Handled

A callback can throw an exception or reject a Promise. The event bus needs a clear contract:

- Are errors propagated back to the publisher or recorded separately?
- Does one failing handler prevent other handlers from running?
- Is there automatic retry?
- When is a message acknowledged or sent to a dead-letter queue?
- Is there a processing timeout?

With an in-memory event bus, the publisher might await all handlers and receive an aggregated error, or the bus might isolate failures per handler. Neither choice is universally right; what matters is unambiguous semantics.

With a broker, handlers usually must distinguish transient errors from non-retryable payload errors. Infinitely retrying a malformed message can block a partition or inflate backlogs. Bounded retries and a dead-letter queue may be needed.

### 7.2. Specify Whether Callbacks Run Sequentially or Concurrently

An event bus may invoke handlers:

- Sequentially in registration order.
- Concurrently across all handlers.
- Concurrently across partitions or keys.
- Sequentially within one consumer while concurrent across consumers.

If ordering carries business meaning, the contract must specify how ordering is guaranteed. For instance, `OrderCreated` and `OrderConfirmed` for the same order must be processed in order, or handlers must check version/state before applying updates.

Do not depend on incidental callback ordering of a library when the contract does not guarantee it. When running concurrently, avoid unsafe shared mutable state across handlers.

### 7.3. Callbacks Should Not Hold Work Longer Than Needed

Handlers should carry out a clear responsibility. If heavy processing is required, hand off work to a queue or stateful workflow. Enforce concurrency limits, timeouts, and backlog monitoring so slow callbacks do not exhaust resources.

## 8. Complete Example of a Subscriber with `start` and `stop`

The following example illustrates a subscriber that owns its handle and separates registration from its constructor. The `EventBus` contract specifies that the `subscribe` Promise resolves only once the listener is registered to receive new events.

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
};

type EventHandler<T> = (event: T) => Promise<void>;

interface Subscription {
  unsubscribe(): Promise<void>;
  drain(deadlineMs: number): Promise<void>;
}

interface EventBus {
  subscribe<T>(
    topic: string,
    handler: EventHandler<T>,
  ): Promise<Subscription>;
}

interface OrderNotificationHandler {
  handle(event: OrderConfirmed): Promise<void>;
}

class OrderConfirmedSubscriber {
  private subscription?: Subscription;
  private startPromise?: Promise<void>;
  private stopping = false;

  constructor(
    private readonly bus: EventBus,
    private readonly handler: OrderNotificationHandler,
  ) {}

  async start(): Promise<void> {
    if (this.stopping) {
      throw new Error("Subscriber is stopping");
    }

    if (this.subscription) {
      return;
    }

    if (this.startPromise) {
      return this.startPromise;
    }

    this.startPromise = this.register();

    try {
      await this.startPromise;
    } finally {
      this.startPromise = undefined;
    }
  }

  private async register(): Promise<void> {
    const subscription = await this.bus.subscribe<OrderConfirmed>(
      "order.confirmed",
      async (event) => {
        await this.handler.handle(event);
      },
    );

    if (this.stopping) {
      await subscription.unsubscribe();
      return;
    }

    this.subscription = subscription;
  }

  async stop(deadlineMs = 10_000): Promise<void> {
    this.stopping = true;

    if (this.startPromise) {
      await this.startPromise;
    }

    const current = this.subscription;
    this.subscription = undefined;

    if (!current) {
      return;
    }

    await current.unsubscribe();
    await current.drain(deadlineMs);
  }
}
~~~

Key points:

- The constructor only accepts collaborators and creates no registration side effects.
- `start` is the deliberate entry point for beginning event reception.
- `startPromise` prevents concurrent `start` calls from creating two subscriptions.
- If `stop` happens during registration, the newly created subscription is immediately unsubscribed.
- `stop` unsubscribes first and then drains running callbacks according to contract.

In production, also define behavior when `subscribe` fails, when `drain` exceeds its deadline, and for reconnects and retries. If the same instance needs to be restarted after `stop`, use an explicit state machine rather than resetting a single boolean.

## 9. Testing Registration Timing and Callback Lifecycles

### 9.1. Testing That Listeners Register Before Publishers Operate

An integration test can verify the bootstrap sequence:

- Call `start` on the subscriber.
- Wait for `start` to complete.
- Publish an event.
- Assert that the handler received the event.
- Then `stop` the subscriber.
- Publish another event and assert the handler receives no more events.

This test catches race conditions between startup and publishing.

### 9.2. Testing Duplicate Registration

Call `start` twice and verify only one active subscription is created. Call `stop` multiple times and verify safe behavior when the contract specifies idempotency.

Also test two concurrent `start` calls, since this is where async `subscribe` easily creates duplicate registrations.

### 9.3. Testing Unsubscribe and Drain

Use a handler that can be paused via a Promise to verify:

1. Publish an event and wait for the handler to begin.
2. Call `stop`.
3. Assert new events are no longer delivered.
4. Release the running handler.
5. Assert `drain` completes.
6. Assert resources close only after the handler has finished.

If the drain deadline expires, verify the policy: shutdown waits further, cancels callbacks, lets the broker redeliver messages, or records incomplete work.

### 9.4. Testing Duplicates, Ordering, and Errors

Scenarios to cover:

- The same event ID delivered twice.
- Two events for the same aggregate arriving out of order.
- Handler throwing an error or rejecting its Promise.
- Broker reconnecting and redelivering unacknowledged messages.
- Concurrent callbacks exceeding the concurrency limit.
- Events arriving while the subscriber is stopping.

Unit tests verify subscriber logic; contract tests verify adapter semantics; integration tests against real event sources or test brokers verify readiness, offsets, and delivery behavior.

## 10. Common Design Mistakes

### 10.1. Registering Callbacks in Constructors

Side effects are hidden inside object construction, obscuring startup order and cleanup ownership. Use lifecycle methods or explicit bootstrap registration instead.

### 10.2. Opening Publishers Before Listeners Are Ready

With non-persistent event sources, early events can be lost. Register listeners and wait for readiness before opening traffic or emitting events; in distributed systems, use durable delivery or an outbox when guarantees are required.

### 10.3. Failing to Unsubscribe

Stale callbacks can continue running after a module stops, leaking memory or touching closed resources. Retain subscription handles and unsubscribe according to lifecycle.

### 10.4. Assuming Subscribing Once Means Processing Exactly Once

Reconnects, retries, or broker redeliveries can deliver the same event multiple times. Registration deduplication and handler idempotency solve two different problems.

### 10.5. Not Waiting for In-Flight Callbacks on Shutdown

Closing resources too early can cause running callbacks to fail mid-flight. Separate unsubscribing from draining and enforce explicit shutdown deadlines.

### 10.6. Relying on Unguaranteed Handler Ordering

If an event bus runs handlers concurrently or does not guarantee registration order, outcomes can vary across runs. Rely on ordering only when the contract or broker actually guarantees it.

### 10.7. Using Events to Hide Mandatory Synchronous Calls

If the publisher needs an immediate result to proceed, asynchronous events can make workflows harder to understand and recover. Choose request/response for synchronous decisions; choose events when independent or asynchronous reactions make sense.

## 11. Design and Implementation Process

When adding a new callback or subscriber, follow this sequence:

1. **Define the event:** name, schema, producer, consumer, and business meaning.
2. **Select delivery semantics:** ephemeral, durable, replay, at-most-once, or at-least-once per platform capabilities.
3. **Define the subscription contract:** `subscribe` completion criteria, readiness, `unsubscribe`, and `drain`.
4. **Assign callback ownership:** which component registers, holds the handle, and handles cleanup.
5. **Design startup order:** register listeners and wait for readiness before opening publishers/traffic if required.
6. **Design shutdown:** stop new work, unsubscribe, drain, handle unacked messages, then close resources.
7. **Prevent duplicate registrations:** ensure `start`/reconnect does not create unintended listeners.
8. **Guard against duplicate handling:** use event IDs, idempotency, or deduplication when delivery semantics allow duplicates.
9. **Specify errors and ordering:** retries, dead-lettering, concurrency, and processing order.
10. **Test the lifecycle:** startup, early publish, duplicate registration, stop, drain, reconnect, and redelivery.
11. **Observe in production:** track subscription status, lag, backlog, handler errors, and processing latency.

Not every system needs an external event broker or heavy lifecycle framework. A simple internal event bus suffices when semantics and lifecycles are clearly defined.

## 12. Subscription Evaluation Checklist

- [ ] Are registration requested, registration completed, and ready-to-receive moments distinguished?
- [ ] Does the contract specify when `subscribe` is considered complete?
- [ ] Can publishers emit before listeners are ready; if so, are events persisted or replayed?
- [ ] Who owns the subscription handle and is responsible for unsubscribing?
- [ ] Do constructors avoid registering callbacks as hidden side effects?
- [ ] Does `start` prevent duplicate registrations on repeated or concurrent calls?
- [ ] Does `unsubscribe` define how new events and running callbacks are handled?
- [ ] Does shutdown stop new work, unsubscribe, and drain before closing resources?
- [ ] Can handlers tolerate duplicates and retries under actual delivery semantics?
- [ ] Are ordering and concurrency specified if business logic depends on them?
- [ ] Are callback failures, retries, ack/nack, and dead-lettering governed by clear policy?
- [ ] Are there unit, contract, and integration tests for readiness, startup, stop, and reconnect?
- [ ] Are metrics or logs available to see whether subscribers are ready, lagging, failed, or stopping?

**Conclusion:** Callback registration is part of a component's lifecycle, not just a single `subscribe` call. Define clearly when registration completes and when a subscriber is ready, start publishers or traffic in the proper order, keep handles to unsubscribe, and drain in-flight callbacks before closing resources. Also distinguish duplicate registration from duplicate event processing, specify delivery semantics, and test race conditions around startup and shutdown. When reception timing and subscription ownership are managed explicitly, components can collaborate asynchronously with predictable behavior and less temporal coupling.
