# Designing Projections for Queries and Accepting Lag

In Domain-Driven Design (DDD), the write model must protect business rules and Aggregate consistency. However, an application's read needs are often more diverse: list screens need filtering and pagination, dashboards need aggregated figures, and tracking pages need to combine order status with payment and shipping. A model well-designed for writing is not necessarily convenient for every query.

CQRS (Command Query Responsibility Segregation) separates the responsibility of handling state-changing commands from serving queries. In this architecture, a **projection** is the process of transforming recorded events or changes into a read model organized for query needs. A projection can create an order summary table, a search index, or a read model aggregated from multiple sources.

When a projection is updated asynchronously, read data can lag behind the write model for a period of time. This is a consistency trade-off: the system can serve queries faster and more independently, yet users sometimes see stale state right after an action. The development team must explicitly design acceptable lag, backlog observability, error handling, and the user experience when data has not caught up.

This article presents how to choose and design projections, build projectors capable of replay and handling duplicate/out-of-order events, measure lag, support read-your-writes, and test read models. The goal is to select the right consistency level per use case rather than assuming every query must immediately see new data.

## 1. Why Are Projections Needed in CQRS?

An Aggregate is organized to protect invariants at a consistency boundary. For example, Order manages ordering status, order lines, addresses, and state-transition rules. This organization suits commands such as placing an order, canceling an order, or changing quantities.

However, an order list screen typically needs a different data shape:

- Filter by customer, status, and date range.
- Sort by creation time or total amount.
- Display customer name, line count, and total amount.
- Paginate through thousands or millions of orders.
- Combine shipping or payment information.

If every query loads full Aggregates and joins data in memory, the application can over-fetch data, issue many queries, and become coupled to the write model structure. Projections allow pre-preparing data in the shape queries commonly use.

### 1.1. Distinguishing Command Model and Query Model

| Component | Goal | Example |
|---|---|---|
| Command Model / Write Model | Execute changes and protect invariants | Order Aggregate |
| Query Model / Read Model | Return data according to read needs | OrderSummaryProjection |
| Projector | Transform events or changes into read models | OrderProjectionHandler |
| Query Service | Query the read model and return results | SearchOrdersQueryService |

The write model focuses on business correctness. The read model focuses on data retrieval and presentation. The two models can share a database or use separate databases; CQRS does not mandate two separate database management systems.

### 1.2. A Projection Is Not a Verbatim Copy of an Aggregate

A projection should contain the data needed for one or a group of queries. For instance, an order list read model might store:

- Order ID.
- Customer ID and customer name at the time needed for display.
- Order status.
- Total amount and currency.
- Order line count.
- Created and placed timestamps.
- Aggregated shipping status if the screen requires it.

A projection can flatten data from multiple Aggregates, rename fields to match query language, or store aggregated values. It does not need to retain the Aggregate's full behaviors, methods, or object graph.

### 1.3. CQRS Does Not Mean Event Sourcing

CQRS and Event Sourcing are often used together, but they are two distinct architectural decisions:

- CQRS separates write and read responsibilities.
- Event Sourcing stores business state as a sequence of events as the source of truth.
- Projections can be built from an Event Sourcing event log, but they can also be built from Domain Events, Integration Events, a transactional outbox, or CDC in a system using regular state storage.

A system can use CQRS with relational tables as the write store and events/outbox to update read models. Another system can use Event Sourcing while still having multiple projections for different queries. You do not need to implement Event Sourcing just to have projections.

## 2. How Is a Projection Formed?

A projection typically has three parts:

1. Change source: committed events or change records.
2. Projector: component that reads changes, applies transformation rules, and updates the read model.
3. Read store: storage where data optimized for querying is kept.

Typical asynchronous flow:

```mermaid
flowchart LR
    C["Command"] --> U["Application Use Case"]
    U --> A["Aggregate"]
    U --> W[("Write Store")]
    U --> O[("Outbox")]
    O --> B["Event Publisher"]
    B --> T["Event Broker"]
    T --> P["Projector"]
    P --> R[("Read Store / Projection")]
    Q["Query Service"] --> R
    R --> V["API / View"]
```

In this model, the write store and outbox are written in the same transaction. The publisher forwards events from the outbox to the broker; the projector receives events and updates the read store. The Query Service reads the projection to serve clients.

Not every architecture needs a broker. A small application can use an outbox table and a background worker. A system can use CDC to detect database changes. Whichever mechanism is chosen, ensure the projector only processes durably committed data.

### 2.1. When Is an Event Created?

An event such as OrderPlaced should describe a fact that has occurred, not an unconfirmed intent. The event must be recorded within the same transaction that modifies Order or through an equivalent guarantee.

If the application publishes a message before the database transaction commits, the projector may update the read model while the write transaction later rolls back. The read model would then reflect something that never actually happened.

Transactional Outbox is a common way to avoid this problem:

- Update the Aggregate.
- Write the outbox record in the same transaction.
- Commit the transaction.
- The publisher reads the outbox and emits the message.
- The projector receives the message and updates the projection.

Outbox does not by itself guarantee exactly-once message delivery. The publisher may resend if a failure occurs after the broker receives the message but before the outbox record is marked sent. Therefore, projectors still need to handle idempotency.

### 2.2. Domain Events, Integration Events, and Projection Events

Not every event is suitable for feeding directly into a public read model.

- A Domain Event expresses a fact within the internal model of a Bounded Context.
- An Integration Event is a stable contract published to other contexts or systems.
- A projection event is an event or record that a projector consumes to update a specific read model.

A projector in the same context can read internal Domain Events. A projector in another context should depend on Integration Events or published contracts, not on the internal classes of the source context.

### 2.3. What Data Should an Event Carry?

A projector needs enough data to update the projection. There are two common approaches:

- The event carries a snapshot of the values needed at the time the event occurred.
- The event carries only an ID and the projector queries additional data from another source.

Data-rich events reduce the need for projectors to call back to the write model and avoid cases where current data already differs from when the event occurred. However, large payloads increase storage, transmission, and versioning costs.

ID-only events have smaller payloads, yet projectors must query a data source. If the Aggregate has changed multiple times before the projector reads it, querying current state may fail to reconstruct the state at the time of the event.

Choose based on semantics. If a projection needs exact historical state per change, events must carry enough historical data. If a projection only needs the latest state, the projector can fetch the current snapshot and must have a mechanism to prevent older events from overwriting newer state.

## 3. Choosing Projections Based on Actual Queries

Do not create projections just because an Aggregate has many fields. Start from the queries users or the system need to run.

For example, an order management system has the following queries:

| Need | Required Data | Potentially Suitable Projection |
|---|---|---|
| Customer's order list | Status, created date, total amount | CustomerOrderList |
| Delivery tracking | Order status, payment, shipment | OrderTrackingView |
| Operations dashboard | Order counts by status and day | DailyOrderMetrics |
| Order search | Order code, customer, keywords, timestamp | OrderSearchIndex |
| Revenue report | Total amount by day, channel, and currency | RevenueByDay |

One projection can serve multiple queries if they share a similar structure and lifecycle. However, if two screens have significantly different data requirements, update frequencies, or access policies, separating projections can simplify things.

### 3.1. Designing Around Access Patterns

Determine upfront:

- Which fields do users filter by?
- Which fields need sorting?
- Is offset pagination or cursor pagination needed?
- Is full-text search needed?
- Does data need aggregation by day or group?
- What lag level is acceptable?
- Does data need filtering by tenant or access permissions?

For example, if the order list always filters by customer ID and sorts by createdAt descending, the read store can have a matching index. If a dashboard needs daily order counts, the projector can maintain a counter instead of scanning all orders on every query.

### 3.2. Do Not Create One Giant Projection for Every Screen

A single read model containing every field from Order, Customer, Payment, Shipment, and Inventory can become a hard-to-maintain model. Each context can evolve at its own pace, whereas a giant projection forces the projector to understand too many concepts.

Split according to query needs and data ownership. An aggregated screen can have its own read model, but you must identify which data source is authoritative for each field.

### 3.3. Projections Are Derived Data

Read models can be recreated from the source of truth if the event history or change source remains available. Therefore, do not treat a projection as the sole storage of critical business data if the architecture has not explicitly designated it as a source of truth.

If a projection is deleted, the system needs a rebuild plan. If a projection cannot be recreated from remaining sources, that data may actually be primary data and should be managed as a write model or dedicated data source.

## 4. Designing Read Model Structure

A read model must reflect queries while retaining clear semantics to avoid wrong data or hard upgrades.

For example, a projection for the order list:

```java
public record OrderSummaryProjection(
    String orderId,
    String customerId,
    String customerName,
    String status,
    BigDecimal totalAmount,
    String currency,
    int lineCount,
    Instant createdAt,
    Instant placedAt,
    long aggregateVersion
) {}
```

This is a read structure. It can be stored as a document, a table row, or a record in a search index.

### 4.1. Choosing the Projection Key

Typically, a projection per Aggregate can use the Aggregate ID as its key:

```sql
CREATE TABLE order_summary (
    order_id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    customer_name VARCHAR(200),
    status VARCHAR(32) NOT NULL,
    total_amount DECIMAL(19, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    line_count INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL,
    placed_at TIMESTAMP NULL,
    aggregate_version BIGINT NOT NULL
);
```

A stable key lets the projector update a row via upsert. If the projection holds aggregated metrics, the key can be a composite such as date, store, and currency.

### 4.2. Intentional Denormalization

A projection can store customerName instead of only customerId to avoid joins every time the list is displayed. This is denormalization: selectively duplicating data for faster queries.

In return, when a customer's name changes, the projection must be updated according to a defined policy. You must determine whether the displayed name is:

- The current name from the Customer Context.
- A snapshot of the name at the time the order was placed.
- The most recently synchronized name.

These three meanings differ. For instance, invoices or transaction histories usually need a snapshot at transaction time; a customer profile list may need the current name.

### 4.3. Clearly Define Nulls, Deletions, and Invalidated Data

A projection must specify:

- Which fields may be null.
- Whether an Aggregate deletion event deletes the projection or marks a tombstone.
- How data hidden or erased due to privacy requests is handled.
- Whether the projection keeps historical records or only current state.
- Whether a late-arriving event could resurrect already-deleted data.

If a projection is physically deleted, a late older event could recreate the record. A tombstone or version control helps the projector recognize that the Aggregate was deleted at a newer version.

### 4.4. Storing Metadata for Synchronization

Projections typically need some technical metadata:

- Aggregate ID.
- Aggregate version or sequence number.
- Processed Event ID.
- Timestamp when the event occurred.
- Timestamp when the projection was updated.
- Schema version if payload conversion is needed.

This metadata helps the projector detect duplicate events, stale events, and measure lag. Do not expose all internal metadata in API responses if clients do not need it.

## 5. Building Idempotent Projectors

In asynchronous messaging systems, an event may be delivered multiple times. Brokers or publishers may retry when they do not receive an acknowledgement. Projectors must therefore tolerate receiving the same event again.

**Idempotent** means that processing the same event multiple times does not corrupt the read model or double-count results.

For example, if OrderPlaced is delivered twice, the projection must not add the total amount twice or increment the order count twice.

### 5.1. Using Event ID to Identify Processed Messages

An inbox table can store event IDs:

```sql
CREATE TABLE processed_event (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Within the same transaction that updates the projection, the projector records the event ID in this table. If the event ID already exists, it skips processing.

Conceptual flow:

1. Start a read store transaction.
2. Check or insert the event ID into the inbox.
3. If the event has already been processed, exit without updating the projection.
4. If it is a new event, update the read model.
5. Commit both the projection and the inbox.
6. Acknowledge the message only after the transaction succeeds.

If the inbox and projection live in two databases that cannot share a transaction, another strategy is required to prevent one side succeeding while the other fails. You can use idempotent upserts, per-partition checkpoints, or store processing state inside the same read store.

### 5.2. Updating Projections by Aggregate Version

Event ID identifies exact duplicates, but it does not by itself resolve out-of-order events.

Suppose Order emits:

- Version 5: OrderPlaced.
- Version 6: AddressChanged.
- Version 7: OrderCancelled.

If the projector receives version 7 before version 6, it must not let the older event overwrite the newer state.

A basic rule is to apply an event only if its version is greater than the projection's current version:

```java
if (event.aggregateVersion() <= projection.aggregateVersion()) {
    return;
}

apply(event, projection);
projection.setAggregateVersion(event.aggregateVersion());
```

This rule works when each event carries enough data to bring the projection to the corresponding state or when only the latest state is needed. If events are deltas that must be applied sequentially, skipping a missing version can corrupt data. In that case, the projector must detect the gap and wait, retry, or load a fresh snapshot.

### 5.3. Distinguishing Snapshot Events and Delta Events

A snapshot event carries state or fields sufficient for a direct update:

```java
public record OrderPlaced(
    UUID eventId,
    String orderId,
    long aggregateVersion,
    String customerId,
    BigDecimal totalAmount,
    String currency,
    Instant occurredAt
) {}
```

A delta event only describes a change:

```java
public record OrderLineQuantityChanged(
    UUID eventId,
    String orderId,
    long aggregateVersion,
    UUID lineId,
    int newQuantity,
    Instant occurredAt
) {}
```

With delta events, the projector needs the prior state and must process them in the right order. With snapshot events, the projector can replace part or all of the read state with a newer snapshot.

Do not use a simple version check to skip delta events if the projection must apply every intermediate change, such as adding/subtracting balances or maintaining history. Determine event semantics before choosing the algorithm.

## 6. Handling Event Ordering and Concurrent Updates

Event brokers usually guarantee ordering only within a limited scope, such as a partition. If events from the same Aggregate can traverse different partitions, the projector can receive them out of order.

### 6.1. Use Aggregate ID as Partition Key When Ordering Is Needed

If all events of the same Order must be processed sequentially, Order ID can be used as the partition key. This helps the broker preserve ordering within the corresponding partition, provided the publisher emits events in order.

However, broker ordering does not replace version checks. Retries, multiple publishers, or replays can still create situations where stale events must be detected.

### 6.2. Do Not Use Timestamps for Absolute Ordering

Timestamps can collide, suffer clock skew, or reflect emission time rather than commit order. Aggregate version or sequence number is generally more reliable for determining change order within an Aggregate.

If a projection aggregates across multiple Aggregates, there is no single natural global version. Per-partition or per-source checkpoints may be needed depending on how data is read.

### 6.3. Avoiding Lost Updates When Multiple Projectors Update One Projection

If multiple events from different Aggregates update the same summary row, two projectors could read the same value and overwrite each other's result.

For example, two concurrently placed orders both increment the daily order count. If both read the counter as 10 and both write 11, the final result will be wrong.

Possible solutions include:

- Using atomic increments in the database.
- Using transactions and appropriate locks.
- Sharding counters into buckets and aggregating on read.
- Serializing processing by aggregation key.
- Recomputing metrics from the source dataset instead of mutating counters directly.

The choice depends on throughput, accuracy, and allowable lag.

## 7. Accepting and Managing Consistency Lag

When a projector runs asynchronously, the write model may have committed while the read model has not yet updated. This is eventual consistency: if no new changes occur and the system successfully processes pending events, the read model will eventually converge with the source data according to projection rules.

Eventual consistency does not mean data will automatically be accurate after a fixed interval. Projector bugs, stuck events, incompatible schemas, or skipped events can prevent a projection from ever catching up without detection and recovery mechanisms.

### 7.1. Where Does Projection Lag Come From?

Common causes:

- Slow outbox polling by the publisher.
- Growing broker backlog.
- Insufficient consumer resources or worker count.
- Projector taking too long to process an event.
- Slow read store or lock contention.
- Continuous retries due to malformed payloads or schema mismatches.
- One partition receiving more events than others.
- Projection rebuilds competing for resources with live event processing.

Distinguish publisher, broker, and projector lag to pinpoint the true bottleneck.

### 7.2. Measuring Projection Lag

Useful metrics:

| Metric | Meaning |
|---|---|
| Event age | Age of the oldest unprocessed event |
| End-to-end projection lag | Time from when an event is recorded to when the projection updates |
| Consumer lag | Distance between consumer position and the latest broker position |
| Processing duration | Time taken to process an event |
| Retry count | Number of times events had to be retried |
| Dead-letter count | Number of events that could not be processed normally |
| Projection checkpoint | Most recently processed position or version |

If an event carries occurredAt, the projector can record projectedAt and compute the difference. Keep in mind clocks across machines can drift; measuring with timestamps from multiple systems requires clock synchronization or also recording event-receipt time on the same component.

### 7.3. Setting Lag SLOs per Use Case

Not every projection needs the same freshness.

Illustrative examples:

- An order tracking page might tolerate updates within a few seconds.
- An operations dashboard might tolerate one minute of lag.
- End-of-day summary reports can update in batches.
- Checking credit limits or inventory before accepting a command may need to read an authoritative source rather than relying on a lagging projection.

Specific numbers must be based on business needs and operational capability. Define SLOs as percentiles or lag thresholds, such as 95% of events reflected within 3 seconds and alerting when the oldest event exceeds 30 seconds. That is an example configuration, not a default value for every system.

### 7.4. Lag Is Not Only a Technical Issue

A user may place an order, navigate back to the list page, and not see the new order yet. If the UI does not explain this, they might click multiple times or assume the operation failed.

Product design needs to define how state is communicated:

- Display command results immediately after the write model commits.
- Show an "Updating" badge when the read model has not caught up.
- Temporarily hold the newly created item on the client until it appears in the projection.
- Auto-refresh for a bounded duration.
- Allow users to continue working even when the list is not yet synchronized.

Do not hide lag by pretending read data is already up to date.

## 8. Read-Your-Writes Strategies

Read-your-writes is the expectation that after a user performs a successful write, they can see the result of that very operation. Asynchronous projections require handling this expectation deliberately.

### 8.1. Return Results from the Write Use Case

After a command succeeds, the use case can return the Order ID, status, and confirmation data from the write model. The client displays the result immediately without having to query the projection right away.

This is simple when the screen only needs confirmation of the action just taken. For a fuller response, the application can construct a DTO from the use case result or the modified Aggregate.

### 8.2. Hold Newly Written Data on the Client

The client can add the command result to the current UI as a temporary item. Once the projection updates, data from the read API replaces the temporary item.

This is useful for order lists, comments, or resource-creation flows. You must handle cases where the command fails or the eventual server data differs from the temporary data.

### 8.3. Use a Causal Token or Version to Wait for the Projection

The command response can return the Aggregate version or a token representing the committed event position. The client sends that token in the subsequent query; the Query Service only responds once the projection has processed up to that position, or indicates that data is still synchronizing.

Contract example:

```json
{
  "orderId": "ORD-2048",
  "acceptedVersion": 12,
  "projectionStatus": "PENDING"
}
```

The client can call a sync-status endpoint or query with a minVersion parameter equal to 12. The read side checks whether the projection has reached the requested version.

This approach requires a reliable relationship between command commit and event/checkpoint. An Aggregate's version is meaningful only within that Aggregate; for projections aggregating multiple sources, per-partition tokens or a dedicated watermark mechanism may be needed.

### 8.4. Wait Synchronously Within a Time Limit

An API can wait for the projection to update for a short window before returning the response. If the timeout is exceeded, the API returns command success along with a pending projection status.

Never wait indefinitely. Synchronous waiting increases latency and holds request resources. If the projection has a backlog, many waiting requests can further overload the system.

### 8.5. Read the Write Model Directly for Certain Queries

For queries requiring immediate consistency right after a command, you can read directly from the write store or Aggregate for a short window. This is an intentional trade-off.

For example, after updating a delivery address, the confirmation screen can take the address from the use case result. History pages or dashboards still read projections.

Do not route all queries to the write model just to avoid a few seconds of lag, as doing so loses the benefits of separation and can put heavy read load on the write database.

## 9. Projector Error Handling and Recovery

Projections are derived data, yet they still require operational reliability. A halted or buggy projector can cause queries to return stale results for a long time.

### 9.1. Retrying Transient Errors

Temporary read-store connection errors, timeouts, or broker glitches can be retried with backoff and jitter. Cap the number of retries within a time window to avoid hot retry loops.

If a projector committed the read model but failed to acknowledge the event, the broker may redeliver it. Idempotency protects against applying it a second time.

### 9.2. Dead-Letter Queue for Unprocessable Events

An event with a bad schema or one that violates projector assumptions can fail repeatedly. After a configured number of retries, the event can be moved to a dead-letter queue (DLQ) along with error details and necessary metadata.

A DLQ needs an operational process:

- Alert when new events arrive.
- Record event ID, aggregate ID, version, and exception.
- Triage whether it is a data bug, code bug, or infrastructure issue.
- Fix the projector or transform the data.
- Replay events after remediation.
- Monitor whether the projection catches up after replay.

Never silently drop failing events. If an event is skipped, the read model may remain permanently wrong while lag dashboards still look normal.

### 9.3. Checkpoints Must Be Updated Together with Projection Data

If a projector saves the checkpoint first and then writes the read model, a crash between the two steps can mark the event as processed even though the projection was never updated.

If the projection is written first and saving the checkpoint fails, the event will be reprocessed. That is safe when the projector is idempotent.

Ideally, if the same database can hold both the projection and the checkpoint, update them in the same transaction. If the checkpoint lives in a broker or another system, design for at-least-once delivery and rely on idempotency.

### 9.4. Reconciliation to Detect Drift

Beyond lag, there should be ways to reconcile the read model against the source data:

- Count source Aggregates and projection records within a scope.
- Compare total amounts or quantities by group.
- Verify that the latest Aggregates have corresponding projections.
- Sample records and compare key fields.
- Detect projection versions staying lower than source versions for too long.

Reconciliation does not need to run continuously over all data. It can run periodically or over critical scopes. When drift is detected, you must know whether you can rebuild the full projection or only a subset.

## 10. Rebuilding and Versioning Projections

When changing a read model's structure or fixing a projector bug, you may need to rebuild the projection from event history or a replayable data source.

### 10.1. When Is a Rebuild Needed?

Common situations:

- Adding new fields to a read model.
- Changing aggregation or grouping logic.
- Fixing a projector bug that wrote wrong data.
- Changing schemas or indexes.
- Creating a new projection for a new query.
- Recovering after read-store data loss.

Rebuild capability depends on the data source. If only current events exist without full history, snapshots or re-reading the write store may be needed to build current state.

### 10.2. Rebuilding In-Place Can Disrupt Queries

If you delete an active projection and replay millions of events, clients may see empty or very stale data during the rebuild.

A safer approach is creating a new projection version:

1. Create a new read store or table, e.g., order_summary_v2.
2. Replay events or snapshots into v2.
3. Continue applying new events to v2.
4. Verify metrics, versions, and lag on v2.
5. Switch queries to v2.
6. Keep v1 for an appropriate rollback window before deleting it.

Implementation can use parallel tables, new collections, new indexes, or blue-green read models.

### 10.3. Replays Must Be Safe with Live Events

During a rebuild, new events continue to be produced. You must identify the replay start point and how to catch up on events arriving after that point.

One strategy:

- Capture the offset or watermark at the start time.
- Replay history up to the watermark.
- Continue consuming events after the watermark.
- Once lag is low and data is reconciled, switch traffic to the new projection.

If replay and live consumers write to the same projection, version checks and idempotency are needed so older events do not overwrite newer ones.

### 10.4. Event and Projection Schema Versioning

Events can outlive a single application version. Projectors need to know how to read older schemas.

You can use:

- Schema version in the event envelope.
- Upcasters or adapters converting old payloads to the new internal structure.
- Dedicated versions for projections.
- Compatibility policies when adding fields, changing enums, or shifting semantics.

Do not change the meaning of an old field without versioning or a conversion step. Stored events are historical data; new code must remain able to understand them.

## 11. Java Example: Projector Updating Order Summary

Suppose the system emits OrderPlaced and OrderCancelled events. The read model only needs current status, total amount, and placed timestamp.

### 11.1. Event Contract

```java
public record OrderPlaced(
    UUID eventId,
    String orderId,
    String customerId,
    String customerName,
    BigDecimal totalAmount,
    String currency,
    int lineCount,
    long aggregateVersion,
    Instant occurredAt
) {}

public record OrderCancelled(
    UUID eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt
) {}
```

The event carries enough data to update the summary without reloading Order. If customerName is a snapshot at order placement, it remains unchanged in order history even if the customer profile changes its name.

### 11.2. Projection Record

```java
public record OrderSummary(
    String orderId,
    String customerId,
    String customerName,
    String status,
    BigDecimal totalAmount,
    String currency,
    int lineCount,
    Instant placedAt,
    long aggregateVersion
) {}
```

The read store can persist this record in a table or document. In this example, the projection repository exposes read and write operations:

```java
public interface OrderSummaryStore {
    Optional<OrderSummary> findById(String orderId);
    void upsert(OrderSummary summary);
    boolean markEventProcessed(UUID eventId);
}
```

In a real implementation, marking the event processed and performing the upsert must be in the same transaction if both share a database.

### 11.3. Projector for OrderPlaced

```java
public final class OrderPlacedProjector {
    private final OrderSummaryStore store;

    public OrderPlacedProjector(OrderSummaryStore store) {
        this.store = store;
    }

    public void handle(OrderPlaced event) {
        if (!store.markEventProcessed(event.eventId())) {
            return;
        }

        OrderSummary current = store.findById(event.orderId())
            .orElse(null);

        if (current != null &&
            current.aggregateVersion() >= event.aggregateVersion()) {
            return;
        }

        OrderSummary updated = new OrderSummary(
            event.orderId(),
            event.customerId(),
            event.customerName(),
            "PLACED",
            event.totalAmount(),
            event.currency(),
            event.lineCount(),
            event.occurredAt(),
            event.aggregateVersion()
        );

        store.upsert(updated);
    }
}
```

This code illustrates the flow. In production, checking processed events and upserting must be atomic. Also consider recording the event ID before detecting a stale version: if a stale event is intentionally skipped, marking it processed makes sense; if a prior version is missing, do not mark it complete when waiting for the missing event.

### 11.4. Projector for Cancelled Status

```java
public final class OrderCancelledProjector {
    private final OrderSummaryStore store;

    public OrderCancelledProjector(OrderSummaryStore store) {
        this.store = store;
    }

    public void handle(OrderCancelled event) {
        OrderSummary current = store.findById(event.orderId())
            .orElseThrow(() ->
                new ProjectionDataMissingException(event.orderId())
            );

        if (event.aggregateVersion() <= current.aggregateVersion()) {
            return;
        }

        OrderSummary updated = new OrderSummary(
            current.orderId(),
            current.customerId(),
            current.customerName(),
            "CANCELLED",
            current.totalAmount(),
            current.currency(),
            current.lineCount(),
            current.placedAt(),
            event.aggregateVersion()
        );

        store.upsert(updated);
    }
}
```

This example shows that delta events need to read the current projection and preserve unchanged fields. If OrderCancelled arrives before OrderPlaced, the projector should not fabricate a record with missing data or blindly mark it complete. It needs to retry, park the pending event, or load a snapshot at a sufficiently new version.

### 11.5. Query Service Reading the Projection

```java
public final class SearchOrdersQueryService {
    private final OrderSummaryQueryRepository summaries;

    public SearchOrdersQueryService(
            OrderSummaryQueryRepository summaries) {
        this.summaries = summaries;
    }

    public Page<OrderSummaryResponse> handle(
            SearchOrdersQuery query) {

        Page<OrderSummary> page = summaries.search(
            query.customerId(),
            query.status(),
            query.from(),
            query.to(),
            query.pageable()
        );

        return page.map(order -> new OrderSummaryResponse(
            order.orderId(),
            order.customerName(),
            order.status(),
            order.totalAmount(),
            order.currency(),
            order.placedAt()
        ));
    }
}
```

The Query Service does not load the Order Aggregate to run behaviors. It reads a model optimized for search and maps it to a response DTO.

## 12. Testing Projections

Projections must be tested at multiple levels because bugs can appear in transformation logic, event ordering, transactions, or replay mechanisms.

### 12.1. Unit Tests for Projectors

Verify that an event creates or updates the projection properly:

- OrderPlaced event creates a summary with status Placed.
- Total amount, currency, and line count are mapped correctly.
- Duplicate events do not increment metrics a second time.
- Events with an older version do not overwrite newer state.
- Invalid events are handled according to error policy.

If the projector uses a repository abstraction, a fake can be used to test transformation rules.

### 12.2. Integration Tests for Atomicity

Verify that the event ID and projection are written in the same transaction. Simulate a failure after one write succeeds but before the transaction ends; after rollback, both must remain in a consistent state.

If using a broker, verify acknowledgement occurs only after the read store commits. This prevents losing events if a consumer stops unexpectedly.

### 12.3. Testing Duplicate and Out-of-Order Events

Create an event sequence:

- Version 4: OrderPlaced.
- Version 5: AddressChanged.
- Version 6: OrderCancelled.

Then deliver them in order 4, 6, 5 and verify the projection does not revert to an older state. Expected behavior depends on whether the events are snapshots or deltas. With deltas, serialization or gap detection is needed; you cannot simply ignore any event with a lower version if that event contains cumulative changes.

### 12.4. Replay Tests

Run the same set of events twice and verify the final projection is not duplicated or skewed. If the projector is designed to rebuild from scratch, tests can create an empty read store, replay all events, and compare against expected state.

### 12.5. Testing Lag and Recovery

Do not only test the final outcome. Also test:

- Projector stopped while events continue arriving.
- Read store temporarily unreachable.
- Events routed to DLQ.
- Consumer restarting from checkpoint.
- Lag rising and then draining after scaling workers.
- A new projection rebuilding while new events are still produced.

These tests confirm the system can converge again after disruptions.

## 13. Choosing Consistency Levels per Use Case

Not every query needs the newest data at the exact same moment. Classify based on business consequences if users see stale data.

| Use Case | Usually Suitable Consistency Level | Reason |
|---|---|---|
| Confirming a command just executed | Direct result from write use case | User needs to know the action committed |
| Order list | Eventual consistency with lag SLO | Short lag is usually acceptable |
| Summary dashboard | Eventual consistency or batch | Prioritizes aggregation and fast queries |
| Checking limits before accepting a command | Authoritative source or strong consistency | Stale data can cause wrong decisions |
| Shipment tracking | Eventual consistency from partner updates | External source already updates periodically |
| Historical reports | Read model or analytics store | Can prioritize aggregation capabilities |

A projection may be suitable for a read screen yet unsuitable as the basis for critical write decisions. For example, inventory counts in a read model may lag behind the Inventory Aggregate. Do not rely on it to confirm reservations if rules require immediate quantity protection.

### 13.1. Setting Lag Bounds Based on Impact

Ask domain experts:

- How long can users wait before seeing a change?
- If data is stale, how wrong can the next decision be?
- Can a synchronizing indicator be shown?
- Can the command result be used directly for a period of time?
- Must subsequent actions be locked or rejected until the projection updates?

The answers help decide between eventual consistency, read-your-writes, reading the write store, or a stronger transaction.

### 13.2. Do Not Promise Fixed Latency If the System Cannot Guarantee It

If the architecture only provides best-effort asynchronous processing, do not state in product documentation that projections always update within two seconds. Define SLOs, alerts, and breach-handling procedures. An SLO is a measurable operational target, not an absolute guarantee that every event finishes on time.

## 14. Common Mistakes

**Treating projections as the primary data source.** Projections are derived data in common models. Know the source of truth and how to rebuild.

**Assuming CQRS requires Event Sourcing.** The two patterns solve different problems. Projections can be updated from outbox or CDC.

**Using one giant projection for every screen.** The read model accumulates too many responsibilities and dependencies. Design around related access patterns.

**Publishing events before the write transaction commits.** The read model can reflect changes that do not exist. Use Outbox or an equivalent guarantee.

**Assuming brokers deliver only once.** Retries and redeliveries are normal. Projectors need idempotency.

**Using only timestamps for ordering.** Timestamps can collide or drift. Use Aggregate version or sequence within an appropriate scope.

**Ignoring older events without understanding semantics.** With snapshot events you can pick the newer state; with delta events skipping a missing event can corrupt results.

**Marking checkpoints before writing projections.** A crash can lose changes. Update checkpoints in the same transaction or design safe at-least-once processing.

**Not monitoring projection lag.** Users may see stale data without the system alerting. Measure event age, consumer lag, processing duration, and DLQ.

**Waiting indefinitely for projections in HTTP requests.** This ties up resources and can amplify backlogs. Bound the wait or return a pending status.

**Using lagging projections for sensitive business decisions.** Inventory, credit limits, or state needing immediate protection must read the authoritative source or use an appropriate consistency mechanism.

**Rebuilding by deleting the active read store.** Clients may see empty data. Consider a new projection version and switch over after reconciliation.

**Not testing replays and duplicates.** A projector may work on a single event yet fail on redelivery or recovery. Test realistic event sequences.

## 15. Projection and Lag Design Checklist

**Query Needs**

- Which query or screen does the projection serve?
- Are fields, filters, sorts, and pagination defined?
- Is aggregation or denormalization needed?
- Is the projection accumulating too many responsibilities?
- What is the authoritative source for each field?

**Event Source and Projector**

- Are events emitted only after the write transaction commits?
- Is Outbox or an equivalent guarantee used?
- Do events have IDs, Aggregate IDs, and versions/sequences?
- Are payloads snapshots or deltas?
- Is the projector idempotent when receiving duplicate events?
- How are out-of-order events or missing versions handled?
- Are projections and checkpoints updated atomically?

**Lag and User Experience**

- How much lag can the use case tolerate?
- Is there an SLO for projection lag?
- Are event age, consumer lag, processing duration, and DLQ measured?
- Does the client display synchronizing status?
- Is there a read-your-writes strategy?
- Is waiting for projections bounded by a timeout?
- Which queries must read the authoritative source?

**Recovery and Evolution**

- Can the projection be rebuilt from remaining sources?
- Is replay idempotent?
- How are older event schemas supported?
- Can a new projection version be rebuilt in parallel?
- Is there reconciliation to detect drift?
- Is there a process for handling and replaying DLQ items?

**Testing**

- Do unit tests verify event mapping and projection rules?
- Are duplicate, out-of-order, and version-gap cases tested?
- Do integration tests verify transactions/checkpoints?
- Do replay tests verify the final state?
- Have projector stops, retries, and lag recovery been tested?

## 16. Conclusion

Projections let you organize read data around query needs without forcing the write model to carry every access pattern. In CQRS, the write model protects invariants and processes commands; projectors transform recorded changes into read models; the Query Service reads projections to serve APIs or UIs.

When projections update asynchronously, lag is part of the operational contract and user experience. Define acceptable lag per use case, measure lag, handle duplicates and out-of-order events, keep checkpoints consistent, and maintain retry/DLQ and rebuild mechanisms. For operations needing read-your-writes, return results from the write use case, hold temporary results on the client, use causal tokens, or read the authoritative source within an appropriate scope.

Not every query needs a projection, and not every projection is fresh enough for business decisions. Good design starts from access patterns and the consequences of stale data, then selects the read model, synchronization strategy, and consistency level that fit those exact needs.
