# Clocks, Event Ordering, and Causality in Distributed Systems

## 1. Why Does Time Become a Problem in Microservices?

In a single process, a program usually has a single execution flow or synchronization mechanism showing which operation precedes another. In microservices, services run across multiple machines, each with its own clock, exchanging messages over networks and processing concurrently. There is no single global physical clock that every process reads with absolute precision.

Suppose an order workflow involves:

1. **Order Service** creates an order.
2. **Payment Service** records payment after receiving a request from Order.
3. **Inventory Service** reserves stock, independently of payment processing.
4. **Shipping Service** may ship goods only after both payment confirmation and stock reservation have succeeded.

The questions to answer are: which event happened before which, which events have a cause–effect relationship, and which events are truly independent? If Payment logs `10:00:00.120` while Order logs `10:00:00.180`, did Payment happen before Order? **You cannot conclude that from two timestamps alone**, because machine clocks can be skewed relative to one another.

This lesson distinguishes three concepts:

- **Physical time:** closely tied to real-world wall time; useful for schedules, reporting, SLAs, and expiration windows.
- **Ordering:** rules for sequencing events, scoped within a single process, a single aggregate, or system-wide.
- **Causality:** which events can influence other events through execution order and message exchanges.

These three concepts are related but not identical. Correct design requires choosing the type of ordering information that matches the invariants the system must uphold.

## 2. Physical Clocks: Wall Clocks, Monotonic Clocks, and Inter-Node Skew

### 2.1. Wall Clock

A wall clock represents a calendar point in time, typically stored as a UTC timestamp: e.g., `2026-11-11T03:45:12.345Z`. In Java, **`Instant.now()`** can be used for recording creation times, display timestamps, auditing, or reconciliation.

However, wall clocks on two machines need not agree:

- **Clock offset/skew:** two machines show different times at the exact same physical instant.
- **Clock drift:** clocks run at slightly different rates; skew can grow over time.
- **Time adjustments:** synchronization services like NTP may step or slew clock rates; OS handling of jumps and leap seconds varies.
- **Precision and resolution:** timestamps may be rounded, giving distinct operations identical values.
- **Network and processing delays:** send time, receive time, database write time, and transaction completion time are distinct events.

NTP/PTP reduce skew; they **do not turn timestamps into guaranteed proof of causal order** in every scenario. Infrastructure with well-synchronized clocks still needs distributed designs handling timeouts, delayed messages, and partial failures.

### 2.2. Monotonic Clock

A monotonic clock measures **elapsed durations within a single process or clock domain**; it is designed not to jump backward due to wall-clock adjustments. In Java, use **`System.nanoTime()`** to measure elapsed duration:

~~~java
long started = System.nanoTime();
try {
    processOrder();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordLatency(elapsedNanos);
}
~~~

`nanoTime` values are not Unix timestamps. **Never send machine A's `nanoTime` value to machine B and compare them directly**: the two machines share no meaningful origin for comparing order or end-to-end latency.

When tracking timeouts inside a process, calculate deadlines from a monotonic clock with explicit timeout limits. When persisting user-facing schedules, use `Instant`/UTC. Ultra-high-precision requirements demand understanding OS clock characteristics, clock skew bounds, and actual time-synchronization guarantees.

### 2.3. Illustration of Errors When Sorting by Recorded Time

Suppose Order's clock runs 150 ms ahead of Payment's clock:

| Actual Event | Locally Recorded Timestamp |
| --- | --- |
| Order creates order and sends message | Order: `12:00:00.250` |
| Payment receives message and authorizes afterward | Payment: `12:00:00.180` |

Sorting ascending by timestamp places Payment before Order, even though Payment could only act after receiving Order's message. Timestamps only reflect local observations; they do not reliably capture causality.

**Principle:** store physical time for observability and auditing, but use ordering mechanisms and business versions when correctness depends on before–after relationships.

## 3. Lamport's "Happens-Before" Relation

The notation **`a → b`** ("a happens-before b") means event `a` causally precedes `b`. It is defined by three rules:

1. **Same-process order:** if `a` occurs before `b` in the execution order of a single process, then `a → b`.
2. **Send and receive:** if `a` is the sending of a message and `b` is the receipt of that exact message, then `a → b`.
3. **Transitivity:** if `a → b` and `b → c`, then `a → c`.

If neither `a → b` nor `b → a` holds, `a` and `b` are **causally concurrent**, denoted `a ∥ b`. "Concurrent" does not mean two events occurred in the exact same millisecond; it means the model establishes no causal path of influence between them.

### 3.1. Three-Service Example

~~~text
Order Service           Payment Service         Inventory Service
     |                         |                         |
     | createOrder (a)         |                         |
     |--- OrderCreated ------->|                         |
     |                         | receive (b)             |
     |                         | authorize (c)           |
     |------ ReserveStock ------------------------------->|
     |                         |                         | reserve (d)
     |                         |                         |
~~~

We can assert `a → b → c` because `a` creates and sends `OrderCreated`, `b` receives it, and `c` executes upon receipt. Stock reservation `d` is a separate branch triggered after `a`. **You cannot assume `c → d` or `d → c`** without a message or dependency linking those two branches.

Thus, Shipping must not check "payment timestamp > reservation timestamp" to decide eligibility to ship. Shipping must know **both business preconditions have completed**, regardless of arrival order.

### 3.2. Partial Order vs. Total Order

Happens-before forms a **partial order**: it compares only events linked by causal paths. A system can build a **total order** by adding tie-breaking rules so every pair of events is comparable, such as sequence numbers paired with node IDs.

Point to remember: **constructing a total order does not mean every pair of events has a causal relationship**. Placing independent event A ahead of B is an ordering choice, not proof that A caused B.

## 4. Lamport Logical Clocks

A Lamport clock is a logical counter maintaining the property: **if `a → b`, then `L(a) < L(b)`**, where `L` is the event's logical timestamp.

Each process `i` maintains an integer `Li`:

1. Before a local event or sending a message, increment `Li` by 1 and assign the new value to the event.
2. When sending a message, attach `Li`.
3. Upon receiving a message carrying value `T`, update `Li = max(Li, T) + 1`; the receive event takes the updated value.

### 4.1. Step-by-Step Calculation Example

Suppose Order and Payment start with logical clock 0.

| Step | Process | Action | Lamport Clock |
| --- | --- | --- | --- |
| 1 | Order | Create order (local event) | 1 |
| 2 | Order | Send `OrderCreated` | 2, carries `T=2` |
| 3 | Payment | Receive `OrderCreated` | `max(0, 2)+1 = 3` |
| 4 | Payment | Authorize payment | 4 |
| 5 | Inventory | Process an independent task, starting from 0 | 1 |

Order sends at `L=2` and Payment receives at `L=3`, numbering the events consistently with send–receive causality. Inventory having `L=1` does not mean Inventory's event occurred before Payment's event in real physical time.

**Limitation:** the converse does not hold: `L(a) < L(b)` **is insufficient to conclude `a → b`**. An event in an independent process can have a smaller logical number without any causal link.

A deterministic total order can be formed using **`(Lamport timestamp, node ID)`** compared lexicographically. This remains an arbitration order when needed, not a measurement of real time.

### 4.2. Minimal Java Implementation Example

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class LamportClock {
    private final AtomicLong value = new AtomicLong(0);

    // Call for local events or immediately before sending a message.
    public long tick() {
        return value.incrementAndGet();
    }

    // Call when receiving a message with a Lamport timestamp from another node.
    public long onReceive(long remoteTimestamp) {
        return value.updateAndGet(
            current -> Math.max(current, remoteTimestamp) + 1
        );
    }

    public long current() {
        return value.get();
    }
}
~~~

Usage example:

~~~java
LamportClock orderClock = new LamportClock();
LamportClock paymentClock = new LamportClock();

long sentTimestamp = orderClock.tick();            // 1
long receivedTimestamp =
        paymentClock.onReceive(sentTimestamp);      // 2
long authorizedTimestamp = paymentClock.tick();    // 3
~~~

In practice, attach logical timestamps to message metadata and manage state properly across producer/consumer lifecycles; process restarts require durable persistence or epoch identifiers. The Java counter above illustrates only the local algorithm, without persistence, overflow handling, or production failure handling.

## 5. Vector Clocks: Detecting Causality and Concurrency

Lamport clocks ensure `a → b` implies increasing timestamps, yet cannot tell whether two events are concurrent. A **Vector clock** uses a vector of counters, one component per participating process or actor.

With two processes A and B, the vector has form `[vA, vB]`:

- Start at `[0, 0]`.
- Each local event at A increments component A; at B increments component B.
- On send, attach the current vector.
- On receive, take the **component-wise max** of the local and received vectors, then increment the receiving process's component.

### 5.1. Comparing Two Vectors

Given two vectors `X` and `Y` over the same components:

- **`X < Y`** when for all `i`, `X[i] <= Y[i]` and there exists at least one `i` with `X[i] < Y[i]`. In the standard vector clock model, event X causally precedes event Y.
- **`X = Y`** when every component matches.
- **`X` and `Y` are concurrent** if some component of X is greater than Y and another component of X is less than Y; neither vector is component-wise smaller than the other.

Example:

| Event | Vector Clock | Conclusion |
| --- | --- | --- |
| A edits profile independently | `[1, 0]` | — |
| B edits profile independently | `[0, 1]` | `[1,0]` and `[0,1]` are concurrent |
| B receives A's update then processes further | `[1, 2]` | `[1,0] < [1,2]` and `[0,1] < [1,2]` |

When A and B edit the same object while disconnected, concurrent updates may require **conflict detection and reconciliation**, rather than picking the newest wall-clock timestamp and silently losing data.

### 5.2. Cost of Vector Clocks

Vector clocks carry metadata growing with the number of actors; managing membership changes, restarts, deletions, and large scale adds complexity. Real systems often use version vectors, dotted version vectors, or specialized mechanisms. You do not need vector clocks on every API; many business flows need only monotonically increasing per-aggregate versions or single-key ordered queues.

## 6. Hybrid Logical Clocks (HLC) and Usage Boundaries

A **Hybrid Logical Clock** combines a physical time component with a logical component to provide timestamps close to wall clock while preserving causal ordering properties when nodes exchange metadata per protocol.

HLCs are often represented as pairs like **`(physical, logical)`**. When the physical clock does not advance fast enough to distinguish events or when a higher remote timestamp arrives, the logical component preserves ordering. This is useful in certain distributed databases and versioning pipelines.

Distinguish clearly:

- **Lamport clock:** simple, guarantees monotonic increase along happens-before, does not reflect wall time.
- **Vector clock:** distinguishes causality from concurrency within its modeled actor set; larger metadata.
- **HLC:** stays close to physical time while maintaining causal constraints; **does not automatically replace vector clocks** for concluding whether two updates are concurrent.
- **UTC timestamp:** suitable for schedules, audits, and display; provides no causal-ordering guarantee by itself.

Choose mechanisms by the invariants to preserve, rather than dumping all timestamps into one field and assuming identical semantics.

## 7. Ordering Scopes in Microservices

| Required Ordering Scope | Achievable Via | Key Limitations |
| --- | --- | --- |
| Within one thread or local transaction | Program order, locks, DB transactions | Does not automatically extend to other processes. |
| Within one aggregate (e.g., same `orderId`) | Monotonic version, optimistic concurrency, single writer, or key partitioning | Guarantees apply only to the defined aggregate/key. |
| Within one message log partition | Partition offsets and log order | Does not guarantee cross-partition global order; parallel consumers must preserve needed ordering. |
| Causal order across services | Message links, logical/causal metadata | Compares only causally related events; independent events remain concurrent. |
| Total order over a defined scope | Sequencer/leader, replicated log, or consensus protocol | Adds coordination, cost, and throughput/latency limits; scope and fault model must be specified. |

**"The message broker guarantees ordering" is an underspecified claim.** For example, in Apache Kafka, offset order is maintained **per partition**, not across an entire multi-partition topic. Producers, consumers, and retry pipelines must be configured and designed to preserve required business order; multithreaded consumers or side-channel retries can process messages out of receipt order.

There is no "natural total order" across all events on all machines. If total order is truly required for a shared resource, specify the ordering mechanism, commit point, and failover handling. Often, ordering **per order ID** suffices and scales far better.

## 8. Arrival Order, Processing Order, and Business Order Are Not the Same

An event may pass through several milestones:

1. Business action occurs at producer.
2. Data commits to the database.
3. Event is written to outbox or broker.
4. Broker acknowledges persistence.
5. Consumer receives event.
6. Consumer finishes processing and commits state.
7. Consumer acknowledges completion.

Each milestone has a different timestamp. A fast consumer can finish ahead of a consumer that received an earlier event. Network retries can also cause an earlier-sent event to arrive later. Name timestamp fields explicitly—such as **`occurredAt`**, **`publishedAt`**, **`ingestedAt`**, **`processedAt`**—instead of one ambiguous timestamp field.

Example state update stream:

~~~text
OrderCreated (version 1)
OrderPaid    (version 2)
OrderShipped (version 3)
~~~

If a consumer receives version 3 before version 2, do not assume the order was paid merely because version 3 has a larger timestamp. Use a state machine with versions and gap detection: apply only the next expected version, wait for missing versions, fetch a trusted snapshot, or request resynchronization.

Depending on domain rules, a consumer might ignore older events when state is already newer, but you must prove that behavior is safe. For instance, accumulating balance deltas cannot simply "ignore old events" if each event carries a delta that must be applied once.

## 9. Designing Event Metadata to Reconstruct Relationships

A minimal useful event schema might include:

~~~json
{
  "eventId": "evt_9a7c",
  "eventType": "OrderPaid",
  "aggregateType": "Order",
  "aggregateId": "order-123",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-11T10:20:30.450Z",
  "correlationId": "checkout-77",
  "causationId": "evt_9a6b",
  "producer": "payment-service",
  "payload": {
    "paymentId": "pay-456",
    "status": "AUTHORIZED"
  }
}
~~~

Key meanings:

- **`eventId`:** stable identifier for duplicate-delivery detection.
- **`aggregateId`:** business key for per-entity ordering/routing.
- **`aggregateVersion`:** change sequence issued atomically by the owning source for that aggregate.
- **`occurredAt`:** physical time for observability; never used alone to enforce causal rules.
- **`correlationId`:** ties together operations across a request or workflow for tracing.
- **`causationId`:** points to the direct event/command that triggered this event; aids application-level causal graph reconstruction.
- **`producer`:** origin service and accountability boundary.

Not every event needs every field. Never assume `correlationId` guarantees order: multiple events sharing a `correlationId` can execute concurrently. `causationId` aids tracing when set accurately by producers, yet cannot replace transactions, versions, or state transition guards.

## 10. Design Patterns for Correctly Handling Out-of-Order Events

### 10.1. Optimistic Concurrency and Per-Aggregate Versioning

For Order state, the database can verify the expected prior version before updating:

~~~sql
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion
  AND status = 'AWAITING_PAYMENT';
~~~

If zero rows are affected, read current state and decide whether it is a conflict, duplicate event, invalid state, or retryable race. Never blindly bump versions or overwrite based on timestamps from another service.

A per-aggregate version counter suffices for many use cases with **one state-owning authority**. Where multiple independent writers accept concurrent writes, stronger conflict resolution is required.

### 10.2. Transactional Outbox to Bind Data and Events

If an order update succeeds but the service crashes before publishing the event, other systems remain unaware of the change. The **transactional outbox** pattern writes business changes and the event record in **the same local transaction**. A worker or CDC pipeline then forwards the event to the broker.

Outbox closes the gap between commit and publish, yet **does not guarantee single delivery**; retries can emit duplicate events. Consumers still need idempotency or deduplication, and publishers must preserve per-aggregate order when running multiple workers. When using CDC, verify how commit order is preserved in the source log and how broker partitioning affects distribution.

### 10.3. Idempotent Consumers and Deduplication

Upon seeing an already-processed `eventId`, a consumer must avoid repeating unintended effects. One approach stores processed `eventId`s in a dedup table inside the same transaction as business updates. Another designs conditional state transitions rather than unguarded increments/decrements.

Do not confuse **idempotent** with **ordered**. Two copies of the same event are safely absorbed by deduplication, while two distinct valid events for the same aggregate still require versions to determine order.

### 10.4. Hold, Retry, or Resync When Prerequisites Are Missing

If Shipping receives `OrderShipped` before `OrderPaid` (due to network routing, retries, or upstream bugs), options include:

- Buffer the event awaiting prerequisites with bounded buffer limits and timeouts.
- Fetch authoritative state directly from the owning service.
- Reject the transition and route to controlled retry/DLQ.
- Transition the workflow to a reconciliation state if irreversible side effects already occurred.

Waiting indefinitely clogs the system; add alerts for missing events, replay tooling, and manual exception handling. Never use fixed `sleep` delays to "wait for events to arrive in order".

### 10.5. Sagas and Business Causality

Sagas coordinate cross-service transaction steps and compensating actions on failure. Sagas express **dependency order** (e.g., `PaymentAuthorized` precedes `ConfirmOrder`), yet do not turn the whole system into an ACID transaction. Compensations cannot always erase externally observed effects.

Distinguish "both Payment and Inventory succeeded" from "Payment must happen before Inventory". The first two steps can run concurrently; only Shipping depends on both outcomes.

## 11. Event Time, Processing Time, and Late Data

In stream processing, distinguish at least two notions of time:

- **Event time:** when an event supposedly occurred at its source, subject to clock skew and delivery delays.
- **Processing time:** when the stream processor receives and evaluates the event.

For example, a purchase occurs at 10:02 per source time but reaches the aggregator at 10:09 due to network loss. When counting "orders per 5-minute window" by event time, that purchase belongs to the `10:00–10:05` window even though it arrives after the window initially closed.

A **watermark** estimates event-time progress so the system knows when to close/finalize windows under a late-data tolerance policy. Watermarks do not guarantee zero older events will ever arrive afterward; decide how to handle very late data: update aggregates, emit corrections, route to side outputs, or drop per product contract.

Notably, **event-time windowing does not automatically solve causal ordering**. A revenue dashboard can tolerate retroactive adjustments; payment or inventory state requires strict invariants and guarded transitions.

## 12. End-to-End Example: Checkout with Out-of-Order Events

Suppose Order Service assigns incrementing versions per order. Payment and Inventory execute two branches concurrently; Order collects outcomes and decides.

~~~text
Order #O42:
v1: OrderCreated
      |
      +----> PaymentAuthorized ----+
      |                            |
      +----> StockReserved --------+--> OrderConfirmed (v2)
                                             |
                                             +--> ShipmentRequested
~~~

Suppose recorded timestamps are:

| Event | Originating Service Time | Key Relationship |
| --- | --- | --- |
| `OrderCreated` | `10:00:00.200` | Prerequisite for both Payment and Inventory requests. |
| `PaymentAuthorized` | `10:00:00.150` | Still happened after Payment received request; Payment's clock is slow. |
| `StockReserved` | `10:00:00.310` | Causally concurrent with `PaymentAuthorized` absent extra dependencies. |
| `OrderConfirmed` | `10:00:00.275` | Created only after knowing both Payment and Inventory succeeded; Order's clock differs. |

Timestamp order is `PaymentAuthorized → OrderCreated → OrderConfirmed → StockReserved`, yet **that is not a valid workflow order**.

Appropriate design:

1. Order owns the order state machine and increments version on every committed transition.
2. Response events carry `eventId`/`correlationId` and are deduplicated on receipt.
3. `PaymentAuthorized` and `StockReserved` may arrive in either order; Order records two independent condition flags.
4. Only once both conditions hold and the transition commits does Order emit `OrderConfirmed` via outbox.
5. Shipping handles `OrderConfirmed` idempotently with valid state checks rather than comparing timestamps.
6. Tracing uses `correlationId`/`causationId` to reconstruct the flow; UTC timestamps aid latency tracking with clock-skew caveats.

This approach models **causality through state, messages, and business preconditions**, treating physical time as supplementary observability data.

## 13. Testing Time and Ordering Assumptions

Valuable tests for microservices deliberately provoke scenarios rare in local development:

- **Clock skew:** configure services to log skewed timestamps; verify business state stays valid.
- **Reordering:** deliver event version `n+1` before `n`; verify consumers wait, retry, or resync per contract.
- **Duplicate delivery:** redeliver the same `eventId`; verify side effects occur only as designed.
- **Delayed delivery:** hold events for seconds or minutes; test timeouts and late handling.
- **Concurrent updates:** two processes modify the same aggregate simultaneously; verify optimistic locks or conflict resolution.
- **Consumer restart:** restart between database update and acknowledgment; verify no lost work and safe retry handling.
- **Partition/failover:** sever connections or switch leaders/workers; verify ordering scope and replay.
- **Late stream events:** send events belonging to past watermarked windows; verify correction or drop policy.

Crucially, test **business invariants**: e.g., "never ship before payment and stock conditions hold", "never charge a transaction twice", "a committed version is never overwritten by an older event". Checking that logs look nicely sorted by timestamp is insufficient.

## 14. Choosing a Mechanism by the Question You Need Answered

| Business / Technical Question | Mechanism to Consider |
| --- | --- |
| What date/time did a transaction occur for display or audit? | UTC timestamp with clear source and milestone definition. |
| How long did a function take to run? | Monotonic clock within the same process. |
| After receiving a message, how to ensure logical time advances? | Lamport clock or appropriate logical time mechanism. |
| Are two versions causally ordered or concurrent? | Vector clock / version vector or explicit causal dependency tracking. |
| Which Order update is newer within its owning source? | Aggregate version, optimistic concurrency, and state machine. |
| How to keep events ordered for the same `orderId`? | Partition by `orderId` and/or single writer, plus consumer version checks. |
| Need total order across all operations on a shared resource? | Sequencer, leader log, or consensus mechanism with clear scope. |
| Compute reports by when events actually occurred? | Event time, windows, watermarks, and late-data policies. |
| Reconstruct a request's path across services? | Trace context, `correlationId`, `causationId`, and timestamped logs. |

Mechanisms can be combined. For instance, Order Service uses transactions + `aggregateVersion` for correctness, Kafka partition keys by `orderId` to reduce reordering, outbox to prevent lost events, and tracing with UTC timestamps for operations.

## 15. Self-Practice Questions and Answers

### Exercise 1: Does a Smaller Timestamp Mean It Happened Earlier?

Service A sends a message when A's clock reads `15:30:10.200`. Service B receives that exact message when B's clock reads `15:30:10.150`. Which event occurred first?

**Answer:** The send action happened before the receive action under the happens-before relation. Physical timestamps are not reliable enough to overturn this conclusion; the two services' clocks may be skewed.

### Exercise 2: Are Two Vector Clocks Concurrent?

Given `X = [3, 1, 0]` and `Y = [2, 2, 0]`, what is the relationship between X and Y?

**Answer:** Concurrent. X is greater than Y in the first component (`3 > 2`) yet smaller in the second (`1 < 2`). Neither vector is component-wise smaller than the other.

### Exercise 3: Two Events with the Same `aggregateId` Arrive Out of Order

A consumer receives `OrderUpdated` version 8 before version 7. Should it sort by `occurredAt` to apply version 7 then 8?

**Answer:** No, neither necessary nor safe to rely on `occurredAt` for business order. Use the authoritative version and missing-event policy: hold version 8, wait for or fetch version 7/snapshot as appropriate, and apply transitions per invariants.

### Exercise 4: Is Global Total Order Needed for All Orders?

An e-commerce platform has millions of independent orders and only needs updates ordered correctly within **each** order. Does it need a single global sequencer across all orders?

**Answer:** Usually no. You can scope ordering by `orderId`/aggregate and partition load; a global total order adds unnecessary coordination overhead. Choose a broader total order only if a real invariant couples multiple orders together.

## 16. Summary of Core Takeaways

1. **Wall clocks give observational time**, not cross-machine proof of causality. Use monotonic clocks for measuring local intervals.
2. **Happens-before** builds on process order, message send–receive, and transitivity; many pairs of events are concurrent.
3. **Lamport clocks** guarantee causality implies increasing logical numbers; increasing logical numbers do not prove causality in reverse.
4. **Vector clocks** distinguish causal order from concurrency within their model at higher metadata cost.
5. **HLCs** balance proximity to physical time with logical ordering, yet do not automatically resolve conflicts or establish global total order.
6. **Ordering must always state its scope**: within a transaction, per aggregate, per partition, causal, or global.
7. In microservices, correctness typically stems from **state machines, aggregate versions, idempotency, outbox, and business invariants**; timestamps and tracing serve observability.

The key design question is not merely "which event has the smaller timestamp?", but **"what evidence does the system have of before–after relationships, and what kind of ordering does the business rule actually require?"**