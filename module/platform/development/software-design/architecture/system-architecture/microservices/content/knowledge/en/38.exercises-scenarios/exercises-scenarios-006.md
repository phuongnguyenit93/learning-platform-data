# Handling Late, Duplicate, or Out-of-Order Inventory Events

In a microservices architecture, Inventory Service commonly receives reservation commands from Order Service and emits events so other services can update their states. Events such as `StockReceived`, `InventoryReserved`, `ReservationReleased`, or `StockAdjusted` can pass through brokers, retries, consumer groups, and multiple deployment zones. Because message brokers commonly provide at-least-once delivery in standard configurations, consumers can receive the same event multiple times. With retries, consumer restarts, multiple partitions, or parallel processing, events can also arrive late or be processed out of business order.

A simple example:

    v10: StockReceived +10
    v11: InventoryReserved -3
    v12: ReservationReleased +3

    Consumer receives in order:
      v12, v10, v11, v11

If a consumer blindly adds/subtracts quantities upon receiving a message without checking event identity, version, and business state, inventory can be miscalculated, reservations duplicated, or displayed data misaligned with the source of truth.

**Handling late, duplicate, or out-of-order inventory events** requires clearly establishing the inventory owner, data model, event semantics, identity keys, sequence/version numbers, idempotency, concurrency control, and reconciliation workflows. It cannot be solved merely by enabling broker ordering or discarding messages with older timestamps.

This lesson uses a retail platform with Order Service, Inventory Service, a message broker, and read models. It focuses on designing safe consumers, detecting gaps, recovering from snapshots/event logs, controlling reservations, and building tests for duplicate, late, and out-of-order delivery.

## 1. Business Context and Responsibility Boundaries

Suppose a warehouse network holds SKUs across multiple warehouses. Order Service creates orders and asks Inventory Service to reserve quantities. Inventory Service owns inventory positions and reservation state.

A basic flow:

    Customer
       |
       v
    Order Service
       |
       | ReserveInventory command
       v
    Inventory Service
       |
       +--> Inventory DB
       |
       +--> Outbox
                |
                v
             Broker
                |
       +--------+---------+
       v                  v
    Order consumer     Analytics consumer
    updates state      builds read model

Distinguish clearly:

- **Inventory Service** decides whether stock can be reserved and enforces quantity invariants.
- **Order Service** owns the order lifecycle; it never directly mutates stock quantities in the Inventory database.
- **The Broker** transports events; it is not the source of truth for stock quantities.
- **Read models** in Search, Analytics, or Dashboards may lag; they never replace canonical inventory state.
- **Warehouse/fulfillment systems** can originate stock movements, but must pass through contracts validated by the Inventory owner.

If multiple services directly add/subtract quantities, no single source of truth exists. When events arrive late or duplicated, no component can determine the true final state.

## 2. Scenarios to Handle

### 2.1. Duplicate Events

The same event is delivered multiple times:

    event_id = E-100
    type = InventoryReserved
    sku = SKU-1
    quantity = 2

Consumer receives `E-100` twice. If each delivery subtracts 2 from available quantity, the system holds 4 units even though the business requested 2.

Duplicates can arise from:

- Relay publishes successfully but crashes before marking published.
- Consumer commits DB but crashes before acking the message.
- Kafka offset not yet committed, causing record redelivery.
- RabbitMQ redelivery after consumer restart or `nack`.
- Retry topic/DLQ replays.
- Producer retries a command and accidentally creates a new event for the same logical operation.
- An operator replays a previously processed time window.

Distinguish duplicates sharing the same `event_id` from two events with different IDs representing the same business command. An Inbox keyed by `event_id` solves the former; idempotency/business uniqueness solves the latter.

### 2.2. Late Events

An event generated earlier arrives late at the consumer:

    10:00:00 InventoryReserved v21 created
    10:00:01 Broker/consumer experiences outage
    10:05:00 InventoryReleased v22 created and processed
    10:07:00 Reservation v21 finally delivered to consumer

A late event is not necessarily an invalid event. It can be a legitimate prior change delayed by transit or consumer backlog.

If `v22` has already been applied, the consumer must not blindly apply `v21` as the latest state. Sequence/version checks and state transition rules are required.

### 2.3. Out-of-Order Events

Events are produced in one order, yet processed in another:

    Source order: v30 -> v31 -> v32
    Consumer order: v32 -> v30 -> v31

Causes:

- Multiple consumer instances processing in parallel.
- Messages for the same aggregate routed across multiple partitions/queues.
- Retries causing an older event to reappear after a newer event.
- Consumer routing a failed message to a retry topic while continuing with the next message.
- One event having a larger payload or slower processing than the next.
- Republishing or replaying from multiple sources.
- Lacking a stable partition/routing key per SKU and warehouse.

Out-of-order delivery corrupts projections, and can even corrupt business state if consumers apply deltas without checking sequence numbers.

## 3. Inventory Quantity Model and Invariants

Before processing events, define what inventory means. A simple model:

    on_hand = recorded physical quantity
    reserved = quantity held for uncompleted orders
    available = on_hand - reserved

Real systems often track additional buckets:

- `incoming`: ordered goods not yet received.
- `damaged`: damaged goods.
- `quarantined`: goods awaiting inspection.
- `allocated`: goods assigned to an order or fulfillment wave.
- `safety_stock`: buffer stock not permitted for sale.
- `backordered`: quantity on orders awaiting replenishment.

One formula might be:

    sellable_available =
        on_hand
        - reserved
        - damaged
        - quarantined
        - safety_stock

Exact formulas depend on business rules and bucket definitions. Never lump all states into a single quantity field and hope consumers interpret it accurately.

### 3.1. Critical Invariants

Examples:

1. Never reserve beyond `sellable_available`.
2. Never create duplicate reservations for the same order line.
3. A reservation may only be released or consumed from a valid state.
4. A `CONSUMED` reservation must never be released back to stock.
5. Stock adjustments require a business reference and audit trail.
6. An older event must never overwrite a newer state.
7. Total active reservations must reconcile with reservation records per definition.
8. Tenant, warehouse, and SKU scoping must hold.
9. Every confirmed command must be traceable.
10. Message replays must not repeat business side effects.

Invariants must be enforced inside Inventory Service via transactions, constraints, conditional updates, or appropriate locking. Downstream consumers cannot enforce invariants on behalf of the owner.

## 4. Distinguishing Commands, Events, and State Snapshots

Three message types carry different semantics:

**Command:** requests an action, e.g., `ReserveInventory` or `ReleaseReservation`. Commands can be rejected and require outcomes per contract.

**Event:** announces a confirmed change, e.g., `InventoryReserved` or `ReservationReleased`. Events describe facts committed by the owner.

**Snapshot:** describes full state at a specific version or point in time, e.g., `InventorySnapshot` with `on_hand=100`, `reserved=18`, `version=42`.

Never treat commands like events. Upon receiving `ReserveInventory`, check preconditions and create a reservation if valid. Upon receiving `InventoryReserved`, update projections or execute post-confirmation reactions.

Snapshots are not deltas either. If a payload states `available=80`, do not add 80 to current state; replace the projection if the snapshot version is newer.

## 5. Designing the Event Envelope

An event should carry sufficient metadata for deduplication, ordering, tracing, and replay.

Example:

    {
      "eventId": "evt-1001",
      "eventType": "InventoryReserved",
      "schemaVersion": 2,
      "aggregateType": "InventoryPosition",
      "aggregateId": "warehouse-7:SKU-1",
      "aggregateVersion": 42,
      "eventSequence": 105,
      "occurredAt": "2026-11-12T02:10:00Z",
      "publishedAt": "2026-11-12T02:10:01Z",
      "tenantId": "tenant-7",
      "correlationId": "order-flow-123",
      "causationId": "cmd-reserve-456",
      "payload": {
        "orderId": "order-123",
        "reservationId": "reservation-456",
        "quantity": 2,
        "warehouseId": "warehouse-7",
        "sku": "SKU-1"
      }
    }

Key fields:

- `eventId`: uniquely identifies one logical event, stable across retries.
- `eventType`: change semantics.
- `schemaVersion`: payload structure version.
- `aggregateId`: identifies the entity requiring ordering.
- `aggregateVersion`/`eventSequence`: establishes business change order.
- `occurredAt`: business occurrence timestamp, useful for audits.
- `publishedAt`: relay publish timestamp, useful for operations.
- `tenantId`: verified data scope.
- `correlationId`: links workflow steps.
- `causationId`: traces the command/event that triggered this event.
- `payload`: minimal content needed by consumers.

Not every system needs both `aggregateVersion` and `eventSequence`. Define the exact semantics of each. If one transaction emits multiple events for the same aggregate, `eventSequence` can order them within the same `aggregateVersion`.

**Never rely on timestamps as the sole ordering key.** Node clocks skew, timestamp precision is finite, and transactions may commit in a different order than wall-clock timestamps recorded in code.

## 6. Event ID, Command ID, Aggregate Version, and Correlation ID

These identifiers are not interchangeable:

| Identifier | Purpose | Example |
| --- | --- | --- |
| `eventId` | Deduplicate the same event | `evt-1001` |
| `commandId`/`idempotencyKey` | Deduplicate a business request | `reserve-order-123-line-1` |
| `aggregateId` | Group changes for the same entity | `warehouse-7:SKU-1` |
| `aggregateVersion` | State version of the aggregate | `42` |
| `eventSequence` | Event sequence within the aggregate | `105` |
| `correlationId` | Link multi-service workflow | `order-flow-123` |
| `causationId` | Direct cause | `cmd-reserve-456` |

A client might send `ReserveInventory` twice due to a timeout. If the producer generates a new event ID each time, consumer inboxes will not recognize them as the same command. Inventory Service needs an idempotency key or unique business constraint per order line reservation.

Conversely, when a relay resends the same `eventId` multiple times, consumers must recognize it as the same event.

## 7. Idempotency: The Foundation for Handling Duplicates

An **idempotent consumer** ensures processing the same event multiple times causes no additional business effect beyond the first success.

An inbox table:

    create table processed_events (
        consumer_name varchar(120) not null,
        event_id uuid not null,
        processed_at timestamptz not null default now(),
        primary key (consumer_name, event_id)
    );

The consumer processes inside one transaction:

    BEGIN
      INSERT processed_events(consumer_name, event_id)
        ON CONFLICT DO NOTHING

      If insert added no row:
        this is a duplicate, skip business update.

      If insert added a row:
        update projection/business state.
    COMMIT

The inbox record and local business update must commit or roll back together. If the inbox insert commits separately and the inventory update fails, future redeliveries will be skipped even though business state never updated.

### 7.1. Atomic Insert Instead of `SELECT` Then `INSERT`

Error-prone design:

    SELECT event_id FROM processed_events WHERE event_id = ?
    If not found:
        INSERT event_id
        UPDATE inventory

Two consumer instances can concurrently `SELECT` nothing and proceed. A unique constraint causes one insert to fail, so the business update must occur only after the insert wins ownership.

Use `INSERT ... ON CONFLICT DO NOTHING` or an equivalent atomic operation, relying on database unique constraints for concurrency coordination.

### 7.2. Inbox Scope

The key typically combines `consumer_name` + `event_id` because two independent consumers need to process the same event once each. If multiple handlers inside one service produce distinct business effects, scope consumer identity per idempotency unit.

Do not reuse `eventId` as the idempotency key for a downstream command spawned by the event if that command has its own lifecycle.

## 8. Idempotency at the Inventory Command Boundary

Example client reservation request for an order line:

    POST /inventory/reservations
    Idempotency-Key: order-123-line-1-reserve-v1

Inventory Service stores command key, tenant scope, request hash, and outcome:

    create table inventory_commands (
        tenant_id uuid not null,
        idempotency_key varchar(200) not null,
        request_hash varchar(128) not null,
        status varchar(30) not null,
        reservation_id uuid,
        response_payload jsonb,
        created_at timestamptz not null default now(),
        primary key (tenant_id, idempotency_key)
    );

If the same key arrives with the same payload, return the saved result or in-progress status. If the same key arrives with a different payload, return a conflict. If a client genuinely creates a new reservation after a release, it must supply a new logical command key per policy.

Beyond idempotency keys, a business unique constraint like `(tenant_id, order_id, order_line_id, reservation_attempt)` may prevent duplicate reservations for the same line.

## 9. Version Guards to Ignore Stale Events

Inbox prevents duplicates with the same event ID. It does not prevent an older event with a different ID from overwriting newer state.

Example:

    v41: InventoryPosition available=10
    v42: InventoryPosition available=8
    v43: InventoryPosition available=12

Consumer receives `v43` then `v42`. An unconditional update regresses the projection back to `available=8`.

Use a version guard:

    UPDATE inventory_projection
       SET available = :incoming_available,
           aggregate_version = :incoming_version
     WHERE aggregate_id = :aggregate_id
       AND aggregate_version < :incoming_version;

If affected rows = 0, distinguish why:
- Event already applied or stale.
- Projection does not exist yet.
- Version gap exists.
- Same version with different payload.
- Wrong aggregate ID.

Never silently treat every zero-row update as a benign duplicate.

### 9.1. State Snapshots vs. Delta Events

For **snapshot events**, a version guard is usually enough to keep the latest state if snapshots are self-contained and versions are ordered.

For **delta events**, such as `StockReceived +10` or `InventoryReserved -2`, skipping an older event solely by version can drop a valid change if earlier events were never applied.

Suppose a consumer receives sequence 15 then sequence 13. Applying 15 and dropping 13 because it looks old—while 14 was also missed—leaves the final quantity wrong. Delta events require gap detection and contiguous sequence processing, or rebuilding from the canonical source.

## 10. Gap Detection: Detecting Missing Events

Suppose a consumer has applied sequence 100 and receives sequence 103. Sequences 101 and 102 may be missing.

Not every system requires processing every sequence; however, if delta events depend on the full chain, detect gaps.

Workflow:

1. Read `last_applied_sequence` for the aggregate.
2. Compare incoming sequence to `expected = last + 1`.
3. If `incoming == expected`, process and advance checkpoint.
4. If `incoming <= last`, check duplicate/stale via inbox/version.
5. If `incoming > expected`, do not blindly apply the delta; buffer or flag a gap.
6. Fetch missing events, replay, or load a fresh snapshot.
7. Once continuity is restored, process buffered events.

Checkpoint table:

    create table consumer_offsets_by_aggregate (
        consumer_name varchar(120) not null,
        aggregate_id varchar(240) not null,
        last_sequence bigint not null,
        updated_at timestamptz not null,
        primary key (consumer_name, aggregate_id)
    );

This is a business checkpoint per aggregate, distinct from Kafka partition offsets. A Kafka offset tracks how far a consumer read in a partition; an aggregate sequence tracks how far changes for a specific `InventoryPosition` have been applied.

## 11. Three Strategies for Handling Out-of-Order Events

### 11.1. Buffer Events on Gaps

When receiving sequence 103 while last sequence is 100, store 103 in a pending table or retry store. Wait for 101 and 102, then apply in order.

Pros:
- Preserves delta semantics.
- Does not skip transitions.

Trade-offs:
- Requires bounded buffers and timeouts.
- A persistent gap can stall that aggregate.
- Requires caps on buffered events, retry attempts, and alerts.
- Permanent gaps require snapshots/replays.

Never buffer unboundedly; databases or queues can grow without limit.

### 11.2. Fetch a Canonical Snapshot

If consumers only need current state, call the Inventory API or consume the latest `InventorySnapshot`.

Workflow:
- Detect gap.
- Mark projection stale.
- Fetch snapshot from owner.
- Verify aggregate ID and version.
- Replace projection only if snapshot is newer than current state.
- Record snapshot checkpoint/version.
- Discard deltas older than the snapshot if semantics allow.
- Resume from sequences after the snapshot.

Snapshots must be generated consistently with a version/sequence. A snapshot without a version marker cannot prove which events it includes.

### 11.3. Use Commutative Operations Where Valid

Simple addition is mathematically commutative:

    +5 + (-2) = -2 + 5

However, reservation workflows are not simple addition/subtraction. Reserving must check non-negative `available`; releasing is valid only if the reservation is active; consuming is valid only if stock was reserved. State transitions cannot be treated as independent deltas.

Adopt commutative/CRDT models only when operations and invariants truly satisfy their properties. Never use integer addition as an excuse to ignore business state ordering.

## 12. Designing the Inventory Ledger and Reservation State Machine

A safe pattern records stock movements and reservation states separately.

Movement types:

- `RECEIPT`: receiving goods increases `on_hand`.
- `RESERVE`: holding stock increases `reserved`.
- `RELEASE`: freeing a reservation decreases `reserved`.
- `CONSUME`: shipping reserved goods decreases `on_hand` and `reserved`.
- `ADJUSTMENT`: reasoned/audited adjustment.
- `RETURN`: returned goods, depending on inspection status.
- `DAMAGE`: moves stock to an unsellable bucket.

Each movement carries a unique `movement_id`, business reference, SKU, warehouse, quantity, `occurred_at`, and version/sequence.

Reservation state machine:

    REQUESTED
       |
       v
    RESERVED
       | \
       |  \--> EXPIRED
       |
       +-----> RELEASED
       |
       +-----> CONSUMED

Transitions must be explicitly guarded:
- `RESERVED → RELEASED` once only.
- `RESERVED → CONSUMED` once only.
- `RELEASED` cannot return to `CONSUMED` without creating a new reservation.
- `EXPIRED` must not be released a second time if expiry already freed the stock.
- Duplicate commands return the prior outcome.

Use optimistic locking or row locks so concurrent commands never exceed available stock.

## 13. Atomic Reservation and Preventing Overselling

PostgreSQL conditional update example:

    UPDATE inventory_positions
       SET reserved = reserved + :quantity,
           version = version + 1
     WHERE tenant_id = :tenant_id
       AND warehouse_id = :warehouse_id
       AND sku = :sku
       AND on_hand - reserved - safety_stock >= :quantity;

If affected rows = 1, the reservation succeeded. If = 0, stock is insufficient or the record is missing per policy; distinguish using appropriate queries/contracts.

Updates must share the transaction with:
- Reservation record.
- Idempotency/command record.
- `InventoryReserved` outbox event.

Never perform an unlocked `SELECT` of `available` followed by a separate `UPDATE`, as two requests can both read `available=5` and both reserve 4.

For multi-SKU orders, define an atomicity policy: all-or-nothing across lines, or partial reservations with explicit state representation. Across multiple warehouses, transactions grow more complex; enforce deterministic lock ordering or sagas with compensation.

## 14. Late Events Are Not Necessarily Stale Events

Distinguish three timestamps:

- **`occurredAt`:** when the business change happened.
- **`publishedAt`:** when the producer/relay emitted the event.
- **`consumedAt`:** when the consumer processed the event.

An event with an older `occurredAt` but a higher version than the consumer's current state is a valid delayed event. Conversely, an event arriving later with a lower version is stale.

Example:

    Consumer currently at version 50.
    Receives event version 48, older occurredAt.
    => stale by version; do not reapply.

    Consumer currently at version 50.
    Receives event version 52, occurredAt earlier than receipt time.
    => newer to the consumer; arrived late.
       Handle gap for 51 if using delta sequences.

Never drop events using `occurredAt < now`. Never decide event recency from arrival timestamp.

## 15. Snapshot Events and Delta Events Have Different Policies

| Type | Example Payload | Handling When Late |
| --- | --- | --- |
| Full snapshot | `on_hand=100`, `reserved=20`, `version=42` | Apply if version is newer |
| Delta movement | `RECEIPT +10`, `sequence=42` | Ensure prior sequences applied or ledger handles cleanly |
| State transition | `ReservationReleased`, `version=42` | Check reservation state and version |
| Notification fact | `StockThresholdReached` | Deduplicate by event ID/business key |
| Command | Reserve SKU 2 units | Check idempotency, availability, and domain rules |

Do not funnel every event into one consumer handler that simply adds/subtracts quantities. Event type governs semantics and protected invariants.

## 16. Ordering in Kafka and RabbitMQ

### 16.1. Kafka

Kafka preserves record order within a partition. To order events for the same `InventoryPosition`, use a stable key such as:

    key = tenantId + warehouseId + sku

Considerations:
- Events sharing a key route to the same partition per partitioner/configuration.
- No ordering is guaranteed across partitions.
- Multiple consumers in a group process different partitions concurrently.
- Intra-partition consumer concurrency must preserve order if handlers run asynchronously.
- Increasing partition counts can remap keys to different partitions; assess impact on existing data and ordering.
- Retry topics can reintroduce failed older events behind newer ones.
- Offset commits must align with business transactions.

Kafka partition ordering reduces out-of-order occurrences within scope, but never replaces sequence/version guards and idempotency.

### 16.2. RabbitMQ

RabbitMQ queues deliver messages in enqueue order under certain configurations, yet multiple consumers, prefetch, redeliveries, requeues, and retries can alter completion order relative to receipt order.

Required practices:
- Aggregate-based routing keys when partitioning flows.
- Single active consumer or serial lanes per aggregate where strictly required.
- Bounded prefetch to limit in-flight unacked messages.
- Retry/DLX designs that prevent older events from overwriting newer ones without version checks.
- Idempotent, sequence-aware consumers.

Never assume Kafka and RabbitMQ share identical ordering/acknowledgement semantics. Exact broker configuration and topology dictate behavior.

## 17. Consumer Concurrency and Parallel Processing

If multiple events arrive concurrently for one SKU/warehouse, two handlers could read the same version and attempt simultaneous updates.

Options:

**Serial per aggregate:** process one `InventoryPosition` at a time. Simple to reason about, though throughput on hot keys is capped.

**Optimistic concurrency:** update gated by prior version; on conflict, reload and retry per business rules.

**Pessimistic row locking:** `SELECT FOR UPDATE` serializes updates on the row. Keep transactions short and lock ordering deterministic.

**Partitioning:** route identical aggregate keys to the same lane/partition.

**Append-only ledger:** record movements by unique movement/event ID, then build projections via sequential processor or replay.

Avoid global database locks when only one SKU/warehouse requires serialization. Avoid unbounded thread pools; align concurrency with DB connection pools and downstream capacity.

## 18. Transactional Inbox and Updating Projections Together

A projection consumer can:

1. Begin DB transaction.
2. Insert `eventId` into inbox.
3. If duplicate, finish cleanly without altering state.
4. Check aggregate version/sequence.
5. If sequence matches, update projection and checkpoint.
6. Commit.
7. Acknowledge message / commit offset after commit per config.

SQL example:

    BEGIN;

    INSERT INTO processed_events(consumer_name, event_id)
    VALUES (:consumer, :event_id)
    ON CONFLICT DO NOTHING;

    -- Proceed only if insert succeeded.
    UPDATE inventory_projection
       SET on_hand = :on_hand,
           reserved = :reserved,
           version = :version
     WHERE aggregate_id = :aggregate_id
       AND version < :version;

    UPDATE consumer_offsets_by_aggregate
       SET last_sequence = :sequence,
           updated_at = now()
     WHERE consumer_name = :consumer
       AND aggregate_id = :aggregate_id;

    COMMIT;

Illustrative SQL; handle initial checkpoint insertion for new aggregates and check gaps/staleness before updating. Never run `UPDATE projection` if the inbox insert conflicted.

## 19. Java/Spring: Idempotent Event Handler

Conceptual handler:

    @Service
    public class InventoryProjectionHandler {
        private final JdbcTemplate jdbc;

        public InventoryProjectionHandler(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        @Transactional
        public void handle(InventorySnapshot event) {
            int inserted = jdbc.update(
                """
                insert into processed_events(
                    consumer_name, event_id
                )
                values (?, ?)
                on conflict do nothing
                """,
                "inventory-read-model",
                event.eventId()
            );

            if (inserted == 0) {
                return;
            }

            int updated = jdbc.update(
                """
                update inventory_projection
                   set on_hand = ?,
                       reserved = ?,
                       aggregate_version = ?,
                       updated_at = now()
                 where aggregate_id = ?
                   and aggregate_version < ?
                """,
                event.onHand(),
                event.reserved(),
                event.aggregateVersion(),
                event.aggregateId(),
                event.aggregateVersion()
            );

            // If projection does not exist yet, create per policy.
            // If a version gap or payload conflict occurs,
            // do not silently ignore; record for reconciliation.
        }
    }

Records/DTOs are illustrative and omit full handling for missing projections, version gaps, or concurrent inserts. Production code must bind inbox inserts and projection updates under the same transaction manager. Stale events may be marked processed once proven unnecessary; gapped events must be retained for follow-up.

### 19.1. Never Ack Before Transaction Commit

If a listener acks before committing and the DB transaction rolls back, the broker will not redeliver and the projection misses the update. If DB commits and the process crashes before ack, the broker redelivers and inbox deduplicates.

In Kafka, offset commits must never advance past uncommitted records per consumer semantics. In RabbitMQ, use manual ack after commit. Integration-test container modes and async listeners thoroughly.

## 20. Handling Version Gaps With a Pending Table

A pending table stores early arrivals:

    create table pending_inventory_events (
        consumer_name varchar(120) not null,
        aggregate_id varchar(240) not null,
        sequence bigint not null,
        event_id uuid not null,
        payload jsonb not null,
        received_at timestamptz not null default now(),
        primary key (consumer_name, aggregate_id, sequence),
        unique (consumer_name, event_id)
    );

When sequence 103 arrives while `last_applied` is 100:
- Store event 103 in pending.
- Detect missing 101 and 102.
- Request replay or wait within a bounded window.
- Once 101 applies, attempt 102, then 103.
- If the gap times out, mark the aggregate degraded and load a snapshot/rebuild.

Never leave broker messages unacked indefinitely waiting for a missing sequence if that stalls the partition/queue. Persist to the pending store and ack per policy, provided the pending store enforces retries, retention, alerts, and recovery paths.

## 21. When to Fetch a Snapshot From the Inventory Owner

Snapshot recovery fits when:
- Consumers only need current state.
- Event history is no longer complete.
- Gaps cannot be recovered within budget.
- A bug corrupted the projection and it needs rebuilding.
- A new consumer needs bootstrapping.

Snapshots require:
- Aggregate ID and tenant scope.
- Version/sequence at capture time.
- Complete projection fields.
- Clear semantics specifying up to which sequence the snapshot includes.
- Atomic application preventing older snapshots from overwriting newer state.
- Checkpoints to resume deltas strictly after the snapshot sequence.

Workflow:

    1. Mark projection STALE.
    2. Request snapshot from Inventory owner.
    3. Receive snapshot version=120.
    4. Atomically replace projection if version is newer.
    5. Set last_sequence=120.
    6. Replay/apply events sequence >120.
    7. Mark projection CURRENT after catch-up.

Never load a snapshot and blindly delete pending events. Discard only events covered by the snapshot or already processed with verified sequence evidence.

## 22. Reconciliation: Cross-Checking Against the Source of Truth

Event consumers can lose messages, misprocess records, or suffer transformation bugs. Schedule periodic reconciliation jobs.

Checks:

- Compare projection `available`/`on_hand`/`reserved` against the Inventory API or canonical snapshot.
- Compare sum of active reservations against reservation records.
- Find reservations lacking corresponding orders or belonging to cancelled orders while still active.
- Detect event sequence gaps.
- Compare ledger movements against aggregated projections.
- Verify SKU/warehouse/tenant mappings.
- Check for negative `available` or invalid states.
- Check for duplicate business references.
- Reconcile fulfilled orders against consumed reservations.

Never patch canonical inventory based on a corrupted projection. If a projection drifts, rebuild it from the source/ledger. If canonical state is wrong, issue an audited business adjustment with explicit justification.

### 22.1. How Does Reconciliation Fix Issues?

- **Projection drift:** fetch snapshots and replay events.
- **Missing consumer events:** replay from event logs or outbox/archives.
- **Duplicate movements:** deduplicate via movement/event ID and business uniqueness.
- **Canonical stock mismatch:** issue an approved adjustment command; never run unaudited direct updates on quantity columns.
- **Reservation mismatch:** cross-check order/payment states and execute release/consume transitions per state machine.

Reconciliation must be idempotent and audited; rerunning it must never create duplicate adjustments.

## 23. Reservation Lifecycle and Late Events

Suppose an order creates reservation `R1`:

    ReservationCreated R1
    ReservationExpired R1
    PaymentAuthorized order-123
    ReservationCreated R1 (stale redelivery)

The last event is duplicate or stale. Consumers must never resurrect a reservation upon receiving a delayed `ReservationCreated`.

Persist state per reservation ID:

| Current State | Event/Command | Valid Result |
| --- | --- | --- |
| `REQUESTED` | Reserve accepted | `RESERVED` |
| `RESERVED` | Release | `RELEASED` |
| `RESERVED` | Consume/fulfill | `CONSUMED` |
| `RESERVED` | Expire | `EXPIRED`/`RELEASED` per policy |
| `RELEASED` | Release again | Idempotent no-op |
| `CONSUMED` | Release | Reject or separate compensation |
| `EXPIRED` | Consume | Reject; needs new workflow |
| `RELEASED` | Stale Reserve event | Do not resurrect |

Resolve races between `PaymentAuthorized` and `ReservationExpired` using deadlines, versions, and workflow coordinators—never consumer arrival timestamps.

## 24. Races Between Release, Expiry, and Consume

A reservation may expire just as a fulfillment worker attempts to consume it.

Two concurrent commands:
- Expiry worker wants `RESERVED → RELEASED`.
- Fulfillment wants `RESERVED → CONSUMED`.

Only one transition may succeed. Use conditional updates:

    UPDATE reservations
       SET status = 'CONSUMED',
           version = version + 1
     WHERE reservation_id = :id
       AND status = 'RESERVED';

If affected rows = 0, read current state and handle per policy. The expiry worker likewise guards on `status='RESERVED'`. DB transactions ensure both transitions cannot succeed simultaneously.

Upon successful transition, write movement/outbox rows in the same transaction. Failed transitions must emit no events.

## 25. Inventory Adjustments and Controlling Deltas

A `StockAdjusted` event may carry a relative delta (`+/-`) or an absolute snapshot. Contracts must state which.

Delta:

    quantityDelta = -3
    movementId = adjustment-100
    sequence = 51

Snapshot:

    onHand = 97
    aggregateVersion = 51

Receiving the same delta twice changes the total twice unless deduplicated. Receiving a snapshot twice becomes a no-op via version guards.

Never mix both semantics under one ambiguous event type or quantity field. With a movement ledger, each movement has a unique ID and can be aggregated; snapshots support bootstrapping and recovery.

## 26. Partition Keys and Aggregate Boundaries

Pick broker partition keys matching the unit requiring ordering. For inventory, this is typically:

    tenantId + warehouseId + sku

If quantities are tracked per lot or bin, aggregate keys may be finer:
- warehouse + SKU.
- warehouse + SKU + lot.
- warehouse + SKU + bin.

Overly coarse keys reduce parallelism; overly narrow keys break invariants if multiple bins contribute to one overall reservation. Align aggregate boundaries with where invariants are enforced.

A multi-SKU order touches multiple independent inventory aggregates. No global ordering exists across SKUs in different partitions. If all-or-nothing reservation is required, Inventory Service must coordinate the transaction/workflow rather than relying on cross-partition message ordering.

## 27. Retries, DLQ, and Backpressure

Classify consumer errors:

**Transient:** temporary DB outage, network reset, throttling. Retry with backoff, jitter, and budget.

**Ordering gap:** not a payload defect; persist to pending store or request replay/snapshot.

**Permanent/schema:** unparseable payload, unsupported event version. Route to quarantine/DLQ, alert, and resolve schema/consumer mismatch.

**Business conflict:** reservation already released/consumed. Return outcome per state machine without infinite retries.

**Unknown external outcome:** provider may have executed side effects. Query/reconcile before retrying new commands.

Set bounds on:
- Retry counts and message age.
- Pending events per aggregate.
- Total queue depth and oldest message age.
- Consumer concurrency.
- Database connection pools.
- Post-outage replay rates.

Backpressure prevents consumers from pulling more work than they can process. Immediate retries create hot loops that block healthy messages.

### 27.1. DLQ and Replay

DLQs require owners and runbooks documenting:
- Reason for DLQ routing.
- Event ID, aggregate ID, sequence.
- Privacy-compliant payload protection.
- Failing consumer/schema version.
- Remediation steps and replay permissions.
- How ordering is preserved during replay.
- How deduplication works if the event was previously processed.

Never mint a new event ID when replaying an existing event. If a new business correction is required, create a genuinely new event with causation/correlation links and auditing.

## 28. Kafka Offsets and RabbitMQ Acknowledgments

### Kafka

Kafka offsets record where a consumer group has committed in a partition, not aggregate versions. If DB commits and the process crashes before offset commit, records redeliver and inbox dedup protects business updates.

If offsets commit before DB commits and the DB rolls back, messages are skipped. Choose ack/commit modes and batch semantics so offsets never advance ahead of uncommitted processing.

### RabbitMQ

With manual ack, acknowledge only after business transactions commit. If a consumer crashes pre-ack, the broker redelivers and inbox handles duplicates. Prefetch caps unacked in-flight messages. Immediate requeue on permanent errors creates infinite loops.

Never apply identical defaults across both brokers. Test exact container modes, concurrency, retry topologies, and failure behaviors.

## 29. Java/Spring: Inbox and Version Guard

Example snapshot projection handler:

    @Service
    public class InventorySnapshotHandler {
        private final JdbcTemplate jdbc;

        public InventorySnapshotHandler(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        @Transactional
        public void handle(InventorySnapshot event) {
            int inserted = jdbc.update(
                """
                insert into processed_events(
                    consumer_name, event_id
                )
                values (?, ?)
                on conflict do nothing
                """,
                "inventory-dashboard",
                event.eventId()
            );

            if (inserted == 0) {
                return;
            }

            jdbc.update(
                """
                insert into inventory_projection(
                    aggregate_id, on_hand, reserved,
                    aggregate_version
                )
                values (?, ?, ?, ?)
                on conflict (aggregate_id)
                do update set
                    on_hand = excluded.on_hand,
                    reserved = excluded.reserved,
                    aggregate_version = excluded.aggregate_version
                where inventory_projection.aggregate_version
                      < excluded.aggregate_version
                """,
                event.aggregateId(),
                event.onHand(),
                event.reserved(),
                event.aggregateVersion()
            );
        }
    }

Illustrative example. Production code must handle missing projections, tenant keys, snapshot staleness, version conflicts, and auditing, with one transaction manager governing both inbox and projection.

Snapshots can safely skip older versions when they carry complete state at their version. Delta events require gap handling rather than blindly applying the statement above.

## 30. Java/Spring: Atomic Reservation With Idempotency

Conceptual transaction:

    @Transactional
    public ReservationResult reserve(ReserveCommand command) {
        var previous = commandRepository.find(
            command.tenantId(), command.idempotencyKey()
        );

        if (previous.isPresent()) {
            return previous.get().sameRequest(command)
                ? previous.get().result()
                : throwConflict();
        }

        int updated = jdbc.update(
            """
            update inventory_positions
               set reserved = reserved + ?,
                   version = version + 1
             where tenant_id = ?
               and warehouse_id = ?
               and sku = ?
               and on_hand - reserved - safety_stock >= ?
            """,
            command.quantity(),
            command.tenantId(),
            command.warehouseId(),
            command.sku(),
            command.quantity()
        );

        if (updated != 1) {
            throw new InsufficientStockException();
        }

        Reservation reservation = reservationRepository.create(command);
        commandRepository.saveSuccess(command, reservation);
        outboxRepository.save(
            InventoryReservedEvent.from(reservation)
        );

        return ReservationResult.from(reservation);
    }

Pseudocode illustrating transaction boundaries, not a complete class. Idempotency checks need unique constraints and race handling for concurrent identical keys; a lone `SELECT` before `INSERT` is insufficient. Prefer claiming keys via atomic insert/unique constraint inside the transaction.

For multi-SKU reservations, enforce order-level atomicity and deterministic lock ordering to prevent deadlocks. On rollback, reservation, stock update, command outcome, and outbox event must all roll back together.

## 31. Rebuilding Projections From the Ledger

A corrupted projection can be rebuilt from complete ledger/event history.

Procedure:

1. Create a new projection or staging table.
2. Select a canonical snapshot/checkpoint.
3. Replay movements/events from sequences after the snapshot.
4. Deduplicate by movement/event ID.
5. Verify sequences and business invariants.
6. Reconcile against the Inventory owner.
7. Cut over readers to the new projection cleanly.
8. Retain the old projection for a recovery window before cleanup.

Never rebuild a live production table in place if intermediate states will leak to queries. Use staging tables, versioned projections, or shadow rebuilds, then switch aliases/routing after verification.

If event history is incomplete, canonical snapshots form the starting point. Never assume broker retention acts as a permanent event store.

## 32. Observability: Detecting Late, Duplicate, and Out-of-Order Events

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `inventory_consumer_received_total` | Total events received |
| `inventory_consumer_processed_total` | New events processed |
| `inventory_consumer_duplicate_total` | Events caught by inbox deduplication |
| `inventory_consumer_stale_total` | Old events rejected by version guard |
| `inventory_sequence_gap_total` | Sequence gaps detected |
| `inventory_pending_event_count` | Events awaiting gap resolution |
| `inventory_oldest_pending_age_seconds` | Age of oldest pending event |
| `inventory_event_lag_seconds` | `consumedAt - publishedAt` |
| `inventory_event_processing_seconds` | Processing duration |
| `inventory_dlq_total` | Events routed to DLQ |
| `inventory_reconcile_mismatch_total` | Projection vs. canonical mismatches |
| `inventory_reservation_conflict_total` | State transition conflicts |
| `inventory_available_negative_total` | Invariant violations if model forbids negative stock |

Metric names are illustrative. Avoid unbounded high-cardinality labels like `sku`, `orderId`, or `tenantId`. Use warehouse/shard/service/event type on metrics, and access-controlled logs/traces for detailed drilldowns.

### 32.1. Distinguishing Event Lag From Business Lateness

- Broker consumer lag measures how far behind the broker the consumer is.
- Processing delay measures time from publish to processing.
- Business lateness compares `occurredAt` with `consumedAt`, subject to clock synchronization, and never dictates canonical order.
- Sequence gaps indicate missing changes in the business chain.
- Duplicate rates reflect redelivery/replay rates.

A low-lag consumer can still process out of order with multiple workers; a high-lag consumer can still preserve strict order if processed sequentially.

### 32.2. Alerts and Runbooks

Alert when:
- Sequence gaps persist too long.
- Pending event age breaches deadlines.
- Duplicate rates spike suddenly.
- DLQ grows.
- Inventory projections diverge from canonical state beyond thresholds.
- Active reservations mismatch orders/payments.
- Consumer lag grows continuously.
- Available stock goes negative or movements apply twice.
- Consumer schema/version errors occur.

Runbooks must specify when to replay, when to rebuild from snapshot, when to pause consumers, and who is authorized to issue canonical adjustments.

## 33. Security and Multi-Tenancy

Inventory events carry order IDs, SKUs, warehouses, tenants, and sensitive commercial information.

Controls:
- Authenticate producer identities.
- Enforce tenant ownership inside Inventory Service.
- Never trust `tenantId` in a message from an unauthorized producer.
- Publish only fields consumers need.
- Secure brokers, DLQs, pending stores, and event archives.
- Avoid logging unnecessary PII payloads.
- Audit replay and adjustment actions.
- Authorize consumers by topic/event type.
- Guard against oversized or malformed payloads.
- Enforce retention and deletion policies.

Processing an event for the wrong tenant is a data-isolation breach, not a mere projection bug. Halt affected flows and investigate mapping/authorization immediately.

## 34. Failure Matrix

| Scenario | Incorrect Behavior | Correct Handling |
| --- | --- | --- |
| Same event ID arrives twice | Deducts stock twice | Unique inbox + transaction |
| Different event IDs for same command | Creates two reservations | Idempotency key/business uniqueness |
| `v12` arrives before `v11` | State regresses | Sequence/version gap handling |
| Old snapshot arrives after new snapshot | Overwrites newer state | Monotonic version guard |
| Delta `v15` arrives while `v14` missing | Wrong quantity total | Buffer/replay/snapshot |
| Consumer commits DB then crashes pre-ack | Event redelivered | Inbox deduplication |
| Ack before DB commit | Lost update | Ack after commit |
| Reservation released twice | Increases available twice | Conditional state transition |
| Consume after expiry | Wrongly deducts stock | Reservation state machine |
| Relay publishes then crashes pre-mark | Duplicate publish | Stable event ID + inbox |
| Retry topic returns old event after new event | Out-of-order corruption | Sequence guard/replay lane |
| Consumer backlog grows huge | Events processed very late | Backpressure, scaling, prioritization |
| Corrupted projection | Patching canonical to match projection | Rebuild projection from owner/ledger |
| Canonical stock error | Direct unaudited quantity edits | Audited adjustment command |

## 35. Required Test Suite

### Duplicates

- Same event ID received twice sequentially.
- Same event ID received concurrently across two consumer instances.
- Relay publishes successfully then crashes before marking.
- Consumer commits DB then crashes before ack.
- DLQ replay of previously processed event.

Expected: a single business effect.

### Late and Out-of-Order Events

- Sequence 12 arrives before 11.
- Sequence 12 arrives before 10 and 11.
- Event 10 arrives after snapshot version 12.
- Stale event arrives after delete/release.
- Retried old event arrives after newer event processed.
- One event permanently missing.
- Snapshot fetched while newer deltas continue arriving.

Expected: no state regression; gaps detected; recovery loses no valid movements.

### Concurrency and Reservations

- Two concurrent requests reserve the last remaining stock.
- Concurrent reserve and release.
- Concurrent expire and consume.
- Two orders competing for the same SKU/warehouse.
- Command retry with identical idempotency key.
- Same key with different payload.
- Multi-SKU order where one SKU lacks sufficient stock.

Expected: invariants preserved; reservation states consistent.

### Broker and Persistence

- Kafka partition rebalances.
- RabbitMQ redeliveries.
- Consumer restarts.
- Database failovers.
- Retry queues/DLQs.
- Pending store reaching capacity.
- Old/new event schemas.
- Replay from checkpoints.

Expected: no committed events lost, no duplicate side effects, and alerts raised when manual recovery is needed.

## 36. Case Exercise 1: Late Event After Reservation Release

An order reserves 3 units of `SKU-1` at warehouse `W1`. Later the customer cancels, and Inventory Service releases the reservation. Due to retries, the dashboard consumer receives the stale `InventoryReserved` after `InventoryReleased`.

Assumed data:

    Reservation R1:
      created event sequence 40
      released event sequence 41

    Dashboard last applied sequence = 41
    Late event sequence = 40

Questions:
1. Is event 40 duplicate or stale? Should you rely on event ID, sequence, or both?
2. Should `reserved` be incremented by 3?
3. If the dashboard only processes deltas and has not yet received sequence 41, what must it do?
4. If canonical reservation state is `RELEASED`, how does the consumer projection recover?
5. Which test proves stale events cannot resurrect reservations?

Guidance: if last applied sequence is already 41, event 40 must not be reapplied. If the chain is incomplete, never guess from current state; detect the gap, replay, or fetch a versioned canonical snapshot. The reservation state machine must prevent `RELEASED` from reverting to `RESERVED` on old events.

## 37. Case Exercise 2: Two Consumers Receive Duplicates Concurrently

A relay publishes `InventoryReserved`. Consumers A and B both receive it due to group/queue settings or replay. Both update read models and issue downstream commands.

Questions:
1. Which fields belong in the inbox unique key?
2. Why does `SELECT` then `INSERT` race?
3. Which transaction must enclose inbox and projection updates?
4. If a downstream API already succeeded before DB commit failed, how do you recover?
5. Should distinct consumer groups share `consumer_name`?

Guidance: deduplicate by consumer identity + event ID per business effect. Atomic insert with a unique constraint decides the winner. Local business state and inbox share a transaction. External side effects need idempotency keys or outbound outbox/reconciliation. Two independent consumers legitimately need to process the same event once each.

## 38. Case Exercise 3: Missing Delta Event

Projection processed sequence 100. Consumer receives 103, while 101 and 102 never arrive due to connector/broker retention.

Questions:
1. Should 103 be applied and checkpoint set to 103?
2. How do you check whether events 101/102 still exist?
3. When should you replay versus fetch a snapshot?
4. Which metadata must a snapshot include to prove which events it covers?
5. How should pending events be handled after applying a snapshot?

Guidance: if deltas are sequence-dependent, never apply 103 as if the chain were intact. Check source logs/outbox/archives and replay. If missing permanently, fetch a canonical snapshot with explicit version/sequence, atomically replace the projection, and apply only deltas strictly after the snapshot. Never purge pending events blindly.

## 39. Case Exercise 4: Overselling Under Concurrent Requests

Stock has 5 units. Two concurrent orders each request reserving 4 units. Both run `SELECT available=5` before `UPDATE`.

Questions:
1. Why does separate `SELECT` then `UPDATE` race?
2. How does a conditional update protect the invariant?
3. When reserving multiple SKUs, what transaction/locking policy is required?
4. When should `InventoryReserved` be recorded?
5. If the client times out after the reservation committed, how do retries work?

Guidance: perform conditional updates inside a database transaction so only one request matches the row condition. Reservation record, command idempotency outcome, and outbox event commit together. Retries with the same key return the stored result without reserving additional stock.

## 40. Case Exercise 5: New Snapshot and Late Old Event

Consumer loaded `InventorySnapshot` version 80. Afterward, delta event sequence 75 arrives.

Questions:
1. Can event 75 be discarded?
2. What proves the snapshot already includes event 75?
3. If snapshot version 80 lacks sequence mapping, how do you handle it?
4. If event 81 arrives while the snapshot is being applied, how do you avoid races?

Guidance: discard old events only when snapshot contracts guarantee inclusion of all changes up to the corresponding sequence. Apply snapshot and checkpoint atomically; coordinate with consumers or use staging/cutover so event 81 is not lost. Without adequate metadata, fetch a properly versioned snapshot or replay from a safe checkpoint.

## 41. Capstone Exercise: Designing an Inventory Event Consumer

A platform consists of:
- Inventory Service owning stock and reservations.
- Order Service issuing `ReserveInventory` commands.
- Kafka topic `inventory.events` providing at-least-once delivery.
- Dashboard Service building read projections.
- Warehouse adapters sending `StockReceived` and `StockAdjusted`.
- One SKU may reside in multiple warehouses.
- Consumers run multiple replicas, and events may retry/replay from DLQ.

Requirements:
1. Define aggregate boundaries and partition keys.
2. Design the event envelope with `eventId`, `aggregateVersion`, `eventSequence`, `occurredAt`, and `causationId`.
3. Define event types and snapshot vs. delta semantics.
4. Design idempotency keys for `ReserveInventory`.
5. Design Inboxes for Dashboard and other consumers.
6. Decide which events need strict ordering vs. latest snapshots.
7. Define gap detection and pending-event policies.
8. Design snapshot recovery and replays.
9. Design the reservation state machine and atomic stock updates.
10. Handle expire/release/consume races.
11. Define retries, backoff, DLQ, and replay permissions.
12. Build reconciliation across ledger, reservations, and projections.
13. Design metrics and alerts.
14. Write integration tests for duplicate/out-of-order/late events.
15. Define recovery when the canonical Inventory DB is corrupted or loses data.

Reference solution outline: `InventoryPosition` keys by tenant/warehouse/SKU; Inventory Service is the sole writer. Reservation commands use idempotency keys and unique business constraints. Stock movements/outbox commit in the same transaction. Events carry IDs and sequences. Dashboard uses an inbox and version-aware projections. Delta gaps trigger buffering/replay or versioned snapshots. Reservation transitions are conditional. Reconciliation compares projections against the canonical ledger rather than patching canonical from projections.

## 42. Common Misconceptions

**"The broker guarantees exactly-once, so consumers need no deduplication."** Broker delivery and database side effects are separate boundaries.

**"Just drop events with older timestamps."** Clock skew and event-time semantics make timestamps unsuitable as canonical ordering.

**"Later-arriving events are always newer."** Late arrivals can be retries of older events.

**"Event-ID inbox solves all duplicates."** Two different event IDs can represent the same command; business idempotency is also required.

**"Version guards work identically for snapshots and deltas."** Snapshots replace state; deltas require unbroken sequences or replay.

**"Kafka partition keys are enough."** Retry topics, consumer concurrency, partition resharding, and multiple topics still require version/gap handling.

**"RabbitMQ preserves order, so sequences aren't needed."** Redeliveries, multiple consumers, and retries alter completion order.

**"Increasing consumer concurrency always scales throughput safely."** It can break ordering, worsen DB contention, and exceed capacity.

**"Retry immediately on failure."** Hot loops worsen backlogs and overload.

**"DLQs can be ignored."** Failed messages may represent unapplied business movements.

**"If a projection is wrong, fix quantities directly."** Rebuilds must come from sources; canonical fixes require audited adjustments.

**"Reservations are just subtracting numbers."** They are state machines covering reserve, release, expire, and consume transitions.

**"Timeouts mean reservation failed."** Inventory may have committed before the response was lost.

**"Snapshots don't need versions."** Without a version/sequence, you cannot tell which events a snapshot covers.

**"Reconciliation only needs to compare total quantities."** Offsetting errors cancel out; reconcile by aggregate, movement, reservation, and invariants.

## 43. Implementation Checklist

### Event Contracts
- Unique event IDs stable across retries?
- Clear aggregate ID/tenant/warehouse/SKU?
- Schema version separated from business version?
- Event types distinguish commands, events, snapshots, and deltas?
- `occurredAt`/`publishedAt`/`consumedAt` used appropriately?
- Sequence semantics and scope explicitly defined?

### Consumer Correctness
- Unique, atomic Inbox?
- Inbox + business updates in the same transaction?
- Acks/offsets committed after DB commit?
- Business idempotency keys prevent duplicate commands?
- Distinct policies for snapshots vs. deltas?
- Gap detection, buffering/replay/snapshots?
- Reservation state machine and conditional transitions?
- Concurrency/partition keys aligned with aggregates?

### Recovery and Operations
- Bounded retries with backoff/jitter?
- DLQ owners, alerts, and replay procedures?
- Bounded pending events with timeouts?
- Reconciliation against canonical sources?
- Versioned/sequenced snapshots applied atomically?
- Metrics for duplicates, stale events, gaps, lag, and mismatches?
- Tests for crash after commit before ack?
- Tests for duplicate/late/out-of-order events and reservation races?
- PII, tenant isolation, and replay authorization protected?

---

**Core Takeaway:** Late, duplicate, or out-of-order inventory events are normal operating conditions to design for in distributed systems. Event IDs and Inboxes handle duplicate events; idempotency keys and business constraints guard repeated commands; aggregate versions/sequences detect stale events and gaps; snapshots, replays, and reconciliation restore projections; state machines and transactional/conditional updates protect reservations and stock quantities. Broker ordering narrows the problem space without replacing consumer correctness. The Inventory owner remains the ultimate guardian of invariants, while every other consumer must safely reprocess messages without repeating business side effects.