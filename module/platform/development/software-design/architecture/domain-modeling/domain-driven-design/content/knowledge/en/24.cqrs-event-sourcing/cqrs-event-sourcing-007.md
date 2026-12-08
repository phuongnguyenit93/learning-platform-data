# Costs of Changing History, Rebuilding Projections, and Operations

CQRS and Event Sourcing can help a system represent business history clearly, build multiple read models, and reconstruct state from events that occurred. Yet those capabilities carry long-term costs. Once an event has been written and becomes authoritative data, its structure and meaning may be used by multiple application versions, projections, and consumers for many years. Changing a rule or schema is therefore not as simple as editing a class and redeploying.

An Event Sourcing system must resolve questions such as: how are old events read by new code, when are upcasting or migrations needed, are snapshots truly necessary, how long does a projection rebuild take, will replay cause emails to be sent or payments charged again, under what policy is personal data in history stored and deleted, and how do operations detect a corrupted event stream?

This lesson focuses on the **costs of changing history, rebuilding projections, and operations**. The goal is to help you evaluate total lifecycle cost before choosing Event Sourcing, design a data-evolution path, and prepare recovery procedures. An Event Store is not just another database; it becomes a critical part of the system's business contract and operational capability.

## After This Lesson

You will be able to:

- Distinguish CQRS from Event Sourcing and recognize when only one is needed.
- Explain why already-written events must not be arbitrarily edited or deleted.
- Choose an event schema evolution strategy: backward compatibility, upcasting, or migration.
- Understand the role and limitations of snapshots.
- Rebuild projections safely with checkpoints and zero-downtime cutovers.
- Prevent replay from re-triggering side effects such as sending emails, charging payments, or emitting Integration Events.
- Design idempotency, event ordering, and stream version handling.
- Evaluate storage, querying, backup, restore, privacy, and retention costs.
- Monitor event stores, projection lag, dead-letters, and recovery readiness.
- Decide whether to adopt Event Sourcing based on business value and cost of ownership.

## 1. CQRS and Event Sourcing Solve Two Different Problems

The two concepts are frequently implemented together, yet they are not synonymous.

**CQRS (Command Query Responsibility Segregation)** separates the responsibilities of handling changes and querying. The command side handles intents to change state; the query side returns data tailored to read needs. Both sides can share the same database, the same application, and the same storage model.

**Event Sourcing** stores events that occurred as an aggregate's authoritative data source. Current state is reconstructed by applying the event sequence in order. A write typically appends new events to a stream instead of overwriting the entire current state.

| Question | CQRS | Event Sourcing |
| --- | --- | --- |
| Separates reads and writes? | Yes, that is the focus. | Not mandatory. |
| Persists change history? | Not mandatory. | Yes, the event stream is the source of truth. |
| Can use a regular relational database? | Yes. | Yes, if a suitable append-only event store can be designed. |
| Needs projections? | Possibly yes. | Usually yes to serve queries, though not every query needs a separate read database. |
| Needs replay? | Not necessarily. | Can replay events to rebuild state or projections. |
| Main cost | Separating handlers, mappings, and potentially read models. | Adds event schema evolution, replay, snapshots, event-store operations, and data governance. |

You can use CQRS without Event Sourcing: command handlers update aggregates in current-state tables, and query handlers read projections. You can also use Event Sourcing without separating read and write services into two distinct systems.

### Do Not Choose Event Sourcing Just to Have an Audit Log

If the goal is solely knowing who modified certain fields and when, an audit table or change log may suffice. Event Sourcing is better suited when a history of business-meaningful events is needed, state can be reconstructed, decisions need to be reviewed over time, or multiple independent projections are needed.

Technical event logs and business event streams also differ. Logs record diagnostic information; business events must have clear names, semantics, identities, and evolution rules.

## 2. Event History Becomes Authoritative Data

In a traditional state-based storage model, an Order record might be updated from ACCEPTED to CONFIRMED. The prior value may no longer exist in the main table. With Event Sourcing, the system appends events such as OrderPlaced, StockReserved, and OrderConfirmed. Current state is built from that history.

Example of a stream:

~~~text
Order-1042
  version 1: OrderPlaced
  version 2: AddressChanged
  version 3: StockReserved
  version 4: OrderConfirmed
~~~

An event stream has identity and order. Version usually increments with each event in the stream. Appending typically requires an expected version to prevent two commands from writing simultaneously based on the same stale state.

### Why Should History Not Be Arbitrarily Modified?

An event describes a recorded fact. Modifying payloads or deleting old events without a proper process can:

- Destroy evidence of decisions that occurred.
- Cause new projections to compute different results than old projections without explanation.
- Corrupt data already processed by external consumers.
- Break reproducibility for audits, reports, and reconciliations.
- Cause snapshots to fall out of sync with the stream.

If a prior event was erroneous, normally write an adjusting or compensating event expressing the new fact. For instance, if PaymentCaptured was recorded with the wrong amount, the business may need PaymentRefunded or PaymentAdjustmentRecorded under an approved process. Do not alter history as if the erroneous charge never happened.

### Event Sourcing Does Not Mean Everything Is Strictly Immutable Forever

Systems still must address retention, personal data, legal requirements, recording mistakes, and migrations. However, modifying recorded events must be a controlled, audited process that assesses impact on consumers, projections, snapshots, and backups. "Append-only" is a design principle for business history, not an excuse to ignore data governance obligations.

## 3. Costs of Changing Business Rules

Suppose version 1 of the system only allowed confirming an order once. Later, the business adds partial confirmations, or allows canceling a single line item after other lines have already been delivered.

With a current-state database, you can add columns, tables, or update write rules. With Event Sourcing, you must determine:

- Do old events still carry accurate meaning?
- Can the new aggregate replay the old event sequence?
- Do the new rules require new event types or only changes to command handling?
- Do old projections need recalculating?
- Do integration consumers understand the new events?
- Are old snapshots still usable?
- Should historical reports reflect rules in effect at the time of occurrence or current rules?

### Do Not Blindly Apply Current Rules to the Past

An event records a fact under the context and policy in effect at that time. If a refund policy changes from 30 days to 14 days, replaying an OrderPlaced event from two years ago should not reinterpret refund eligibility under current rules and retroactively alter history.

Distinguish between:

- **Historical facts:** what happened and which data was recorded.
- **Current rules:** new commands evaluated under current policy.
- **History-interpretation rules:** how projections or reports read old events.
- **Adjustment rules:** how discrepancies discovered later are corrected.

If an outcome depends on the policy at transaction time, the event may need to store the policy version, rate, finalized values, or key inputs. Do not store only a reference to current configuration and expect to reproduce past decisions.

## 4. Event Schema Evolution

An event schema (event structure) is a contract between current code and stored history. When a schema changes, the system must continue reading old events or have an explicit conversion process.

Initial version example:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "orderId": "ORD-1042",
  "total": 1200000
}
~~~

Later, the business needs to store currency:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 2,
  "orderId": "ORD-1042",
  "total": {
    "amount": "1200000",
    "currency": "VND"
  }
}
~~~

Changing total from a simple number to a Money object breaks the schema and can break code reading old versions.

### Strategy 1: Adding Compatible Fields

Where possible, add optional fields with clearly meaningful defaults while preserving old field meanings. This is usually the lowest-risk option, though not every change is compatible.

Do not add arbitrary defaults. For instance, missing currency does not always mean VND if the system previously supported multiple currencies. If the right value cannot be determined, migrate or handle old events under a confirmed policy.

### Strategy 2: Upcasting

An upcaster converts old events into a new representation on read without modifying original bytes/events in the event store. Example:

~~~java
public OrderPlacedV2 upcast(OrderPlacedV1 oldEvent) {
    return new OrderPlacedV2(
        oldEvent.orderId(),
        new Money(oldEvent.total(), Currency.VND)
    );
}
~~~

This example is only valid if the business confirms all V1 events used VND. An upcaster must identify the version and meaning of old data; it must never guess missing values.

Advantages:

- Preserves physical history untouched.
- New consumers can work with a standardized representation.
- Can be deployed incrementally without modifying the event store immediately.

Costs:

- Must maintain and test upcaster chains.
- Reading streams may require multiple conversion steps.
- A bug in an upcaster can affect every aggregate/projection reading old events.
- Many schema versions increase operational complexity.

### Strategy 3: Event Store Migration

Some cases require transforming physically stored data. This migration carries higher risk because it can impact snapshots, backups, consumers, and systems actively reading history.

Before migrating:

1. Identify affected event types/versions and record counts.
2. Define transformation semantics and non-inferable data.
3. Test on a representative data copy.
4. Retain backups and a rollback/restore plan.
5. Define synchronization while the system still accepts writes.
6. Verify snapshots, projections, and consumers.
7. Produce before-and-after reconciliation reports.

Do not use physical migrations just to avoid writing upcasters if the benefits do not outweigh the risks.

### Comparing Evolution Strategies

| Strategy | When Suitable | Cost/Risk |
| --- | --- | --- |
| Compatible changes | Adding optional fields or metadata with certain defaults | Does not solve major semantic changes. |
| Upcasting | Need to read multiple old versions under a new model | Accumulated conversion chains, replay and testing costs. |
| Physical migration | Need to standardize stored data or retire old formats | High risk; requires backups, cutover, and reconciliation. |
| New event type/version | New semantics differ significantly and require clear distinction | Consumers must support multiple event types or use translation adapters. |

## 5. Versioning Events and Aggregate Streams

Do not confuse types of versions:

- **Event schema version:** structural version of an event type.
- **Stream version/sequence:** position of an event within an aggregate's stream.
- **Aggregate model version:** logic version of the code model if the team has its own convention.
- **Projection version:** structural or logic version of a read model.

An event at schema version 2 can still be the 17th event in an aggregate's stream. The two numbers serve different purposes.

### Expected Version Protects Concurrent Writes

When loading an aggregate, the system knows the stream is at version 12. After handling a command, it appends the new event on condition that the expected version is still 12. If another request has already appended event 13, the append operation must fail with a conflict.

~~~text
Load stream at version 12
Apply command
Append event with expectedVersion = 12
  -> success if current version is still 12
  -> conflict if another writer has advanced the stream
~~~

The application can reload the stream, re-evaluate the command, and retry if safe. Do not automatically apply events computed from stale state onto the newer stream without re-running business logic.

### An Aggregate Stream Needs Clear Ordering

Events in a stream must be applied in the recorded business order. If an event store partitions by aggregate ID or stream ID, sequence order within the stream must not be inverted. Global ordering across all aggregates is not necessarily required; ordering requirements should be determined by consistency boundaries.

## 6. Snapshots: Speeding Up Aggregate Recovery

If an aggregate has tens of thousands of events, each load may require replaying the entire stream. A snapshot stores the built state at a given version to reduce the number of events read.

Example:

~~~text
Event stream:
  v1 ... v10000

Snapshot:
  state at version 9500

Rehydrate:
  load snapshot at v9500
  apply events v9501 ... v10000
  -> current aggregate state
~~~

### Snapshots Do Not Replace Event History

A snapshot is derived data for acceleration. The event stream remains the authoritative history. If a snapshot is corrupted or incompatible, it can be discarded and regenerated from event history.

Do not treat snapshots as the sole backup. Snapshots usually lack full history, reasons, and data needed to build other projections.

### When Are Snapshots Needed?

Snapshots can be useful when:

- An aggregate's stream is long and frequently loaded.
- Replaying from the start causes significant latency.
- Commands loading aggregates have strict latency requirements.
- Event-reading costs exceed acceptable operational thresholds.

Not every aggregate needs snapshots. Short streams or rarely loaded aggregates are simpler to replay directly.

### Snapshots Must Be Tied to Version and Schema

Snapshots should store:

- Aggregate/stream ID.
- Applied stream version.
- Snapshot schema/model version.
- State payload.
- Creation timestamp and required metadata.

On load, the system must verify the snapshot is compatible with the current model. If not, upcast/migrate the snapshot or discard it and replay from event history.

### Snapshots Cannot Fix Projections

Aggregate snapshots speed up reconstructing one aggregate. They do not automatically replace input data for rebuilding every read projection. Projections may aggregate across multiple aggregates and must process events under their own rules. Rebuilding projections typically requires reading relevant event history or another complete data source.

## 7. Projections Are Derived Data

A projection is a read model created from events or another data source. Examples:

- OrderSummary for order list screens.
- CustomerOrderHistory for customer profiles.
- DailySalesTotals for revenue reports.
- InventoryAvailabilityView for stock lookup pages.

One event can update multiple projections. Each projection serves a different read question and can have its own structure.

~~~mermaid
flowchart TD
    E[Event Store]
    P1[Order Summary Projector]
    P2[Customer History Projector]
    P3[Daily Sales Projector]
    R1[(Order Read Store)]
    R2[(Customer Read Store)]
    R3[(Analytics Store)]
    E --> P1 --> R1
    E --> P2 --> R2
    E --> P3 --> R3
~~~

Projections are not the source of truth. If a projection is wrong or its schema changes, it can be rebuilt from event history if events still retain enough data and conversion logic is controlled.

### Projections Can Be Built in Two Ways

**Inline projections** update in the same write flow or transaction. This can lower latency, yet couples the write path to the projection.

**Async projections** consume events after commit. This decouples read/write loads and enables independent retries, yet introduces eventual consistency and requires monitoring lag.

Do not assume every projection must be async. Choose based on latency requirements, fault tolerance, and desired independence.

## 8. Why Must Projections Be Rebuilt?

Projections may need to be rebuilt when:

- Calculation logic had a bug that was fixed.
- Fields are added or the read model structure changes.
- A new screen or report is needed.
- Projection data is corrupted or lost.
- Aggregation rules change.
- History needs to be re-verified under an approved logic version.

Rebuilding is an important capability of Event Sourcing, yet it is not free. When event history is large, projections require substantial read time, CPU, network, and data writes. During rebuilds, the system must also keep processing new events so it does not fall behind indefinitely.

### Separating Projection-Building Replay from Side Effects

A projector should only update read models and checkpoints. Replays must not send emails, charge money, call partner APIs, or emit Integration Events as if business facts just happened.

If an event handler both updates a projection and calls external services, a rebuild can trigger thousands of duplicate actions. Separate:

- Projection handlers: compute derived data; safely re-runnable.
- Domain/application workflows: handle new commands and real side effects.
- Integration publishers: send durably recorded events via outbox along the live flow.

### Replays Must Clearly Define Source and Scope

Before rebuilding, determine:

- Which event store/stream is the authoritative data source?
- Do all streams need replay or only a group of aggregates?
- Are event type or time filters needed?
- Which events are skipped and why?
- Which projection logic version is being used?
- Which data must be kept to reconcile against the current projection?

Do not arbitrarily run a partial replay if the projection depends on ordering or global aggregations where remaining events are insufficient to calculate accurately.

## 9. Checkpoints and Duplicate Event Handling

Projectors usually store a checkpoint to track how far they have processed. A checkpoint can be the event store's global position, a partition offset, or a stream version depending on the mechanism.

Crucially, projection updates and checkpoint updates must remain consistent. If the checkpoint is saved before the projection commits, events may be skipped after a restart. If the projection commits yet the checkpoint fails to update, events may be reprocessed.

### Idempotent Projections

A projector should be able to apply duplicate events without corrupting data. You can use:

- Processed event IDs.
- Aggregate stream versions.
- Upserts by business key.
- Updating projection and checkpoint in the same transaction.
- Recomputing values from events instead of blindly incrementing.

Projector example:

~~~java
public void apply(OrderConfirmed event) {
    transaction.required(() -> {
        if (processedEvents.exists(event.eventId())) {
            return;
        }

        orderSummary.upsertConfirmed(
            event.orderId(),
            event.confirmedAt()
        );
        processedEvents.markProcessed(event.eventId());
        checkpoint.advance(event.globalPosition());
    });
}
~~~

This is an illustrative example. All three updates—projection, event marker, and checkpoint—must share a transactional boundary if stored in the same database. If checkpoints reside in a separate broker, design ack/commit and deduplication accordingly.

### Out-of-Order Events

If a projection receives version 8 before version 7, handling depends on the projection:

- If strict per-aggregate ordering is needed, park or retry event 8 until version 7 is applied.
- If events carry sufficient state to upsert and version is higher, you can apply only newer versions.
- If the projection is cumulative addition, skipping event 7 will corrupt totals; handle gaps or rebuild.

No single strategy fits every projection. Determine projection properties and ordering requirements.

## 10. Safe Rebuilds with Blue-Green Projections

Do not delete an active user-facing projection and rebuild in place if the process takes a long time. A common strategy is building a new projection version in parallel.

~~~mermaid
flowchart TD
    A[Live Event Stream]
    B[Projection V1 - currently serving]
    C[Projection V2 - rebuilding]
    D[Replay history into V2]
    E[Catch up new events]
    F{Has V2 caught up and reconciled?}
    G[Switch read traffic to V2]
    H[Keep V1 temporarily for rollback]
    A --> B
    A --> C
    D --> C
    A --> E --> C
    C --> F
    F -->|Yes| G --> H
    F -->|Not yet| E
~~~

A deployment workflow can include:

1. Create a V2 read store or projection namespace.
2. Pin an event position as the starting mark.
3. Replay history up to that mark into V2.
4. Simultaneously store or consume events occurring after the mark.
5. Catch V2 up near the live head.
6. Reconcile counts, totals, and projection invariants.
7. Switch read traffic to V2 via controlled configuration/alias.
8. Monitor errors and lag after cutover.
9. Retain V1 for the defined rollback window before cleaning up.

Details of synchronizing live events depend on the event store and broker. Avoid gaps between the replay mark and the live stream, as well as non-idempotent duplicate application.

### Rebuilding Projections Must Not Impact the Write Path

Replays can create heavy read load. Rate-limit, run in batches, prioritize resources for the command path, and monitor databases/brokers. If rebuilding slows down critical writes, throttle or run against an appropriate data replica.

### Reconcile Before Cutover

Do not compare only row counts. Compare key business metrics:

- Total orders by status.
- Total amounts by currency and period.
- Number of customers with transactions.
- Total open reservations.
- Number of processed events and final checkpoint.
- A sample set of aggregates recalculated independently.

If V1 and V2 differ, verify whether it is an old bug being fixed, a business definition change, or a new bug. Do not switch traffic merely because the rebuild reached the end of the stream.

## 11. Projection Versioning and Logic Changes

When a read model's structure or calculation changes, identify the projection version. For example, OrderSummaryV1 has a total field, while V2 splits subtotal, tax, and shippingFee.

Do not overwrite the active projection before identifying which consumers depend on the old schema. You can:

- Create a V2 table/namespace and switch traffic after rebuilding.
- Maintain V1/V2 in parallel during the transition.
- Use an adapter converting between internal projections and API DTOs.
- Version API responses if external contracts genuinely change.

### Changes in Business Definitions Must Be Explained

Suppose a "daily revenue" report previously counted revenue at order placement time, and later changed to payment capture time. Rebuilding the projection will yield different figures. This is not merely a schema migration; it is a metric definition change.

Store the projection logic version, metric definition documentation, and effective date. Historical reports may need to distinguish figures calculated under old rules from new rules.

## 12. Side Effects and Safe Replay

Replay runs events through a portion of logic again. If that logic has side effects, replay can repeat impacts.

Dangerous examples:

- Replaying OrderPlaced and sending confirmation emails again.
- Replaying PaymentCaptured and calling the payment provider to capture again.
- Replaying ShipmentRequested and creating a new shipment at the partner.
- Replaying CustomerRegistered and granting welcome rewards again.

### Separating Handlers by Purpose

One organization:

| Handler | Purpose | Should Run During Rebuild? |
| --- | --- | --- |
| Aggregate rehydration | Reconstruct aggregate state from event stream | Yes |
| Projection handler | Build read models/checkpoints | Yes |
| Audit/report projection | Compute derived data | Yes, if replay is controlled |
| Email/notification handler | Send real notifications | Not automatically |
| Payment/shipping integration handler | Call external systems | Not automatically |
| Live process manager | Coordinate new commands and next steps | Run only in workflow mode; do not enable side effects during projection rebuild |

### Replay Mode Must Be Explicit

Do not pass a boolean replayMode flag everywhere and hope every handler checks it properly. Better to separate pipelines and execution permissions:

- Projection rebuilds run via consumers/handlers authorized only to write to the read store.
- Live integration workflows run via workers authorized to send commands or call external systems.
- Replay jobs do not possess credentials to charge payments or send notifications.
- If Integration Events must be re-emitted, use a dedicated replay process with approval, idempotency, and specific scope.

### Replaying Events Does Not Mean Re-Emitting Every Integration Event

An already-published Integration Event may have been processed by external consumers. Rebuilding internal projections must not re-publish that event. If a new consumer needs history, provide a dedicated event archive/replay channel or a versioned snapshot/export and communicate semantics clearly to consumers.

## 13. Storage and Querying Costs of an Event Store

Event Stores typically grow with event count, not merely current aggregate count. A long-lived active aggregate can have a long stream; a high-volume transaction system can generate massive daily event volume.

Costs to account for:

- Payload and metadata storage size.
- Indexes by stream ID, event type, global position, and time.
- Replication, backup, and restore costs.
- Stream read costs to reconstruct aggregates.
- Projection and replay execution costs.
- Schema storage, upcasters, and compatibility tooling costs.
- Operations, alerting, error handling, and reconciliation costs.

### Not Every Technical Change Needs to Be a Domain Event

If a cache field, heartbeat, or telemetry changes continuously without business meaning, do not put it in the event stream just because the system uses Event Sourcing. Events must express valuable business facts with clear lifecycles.

### Partitioning and Querying

Event Stores are usually optimized for reading streams by aggregate ID and appending events in order. Queries like "find all orders of customer X with status Y" may not suit a pure event store. Read models/projections are designed for those queries.

Do not treat the event store as a general reporting database. Scanning full event history for every screen increases latency and load.

### Long Streams and Hot Aggregates

Overly long streams make loading aggregates slow. An aggregate with very high write frequency can become a hotspot because commands serialize on stream version. Snapshots reduce read cost, yet do not solve write contention.

If an aggregate suffers constant concurrent writes, review consistency boundaries, responsibility splitting, or command design. Do not simply add snapshots to solve a write problem.

## 14. Backup, Restore, and Disaster Recovery

Because the Event Store is an authoritative data source, backups and recovery must be tested thoroughly.

A plan needs to define:

- Backing up the event store, metadata, schema registry, and related configuration.
- Replication level and protected failure domains.
- Recovery Point Objective (RPO): what is the maximum acceptable loss of committed data?
- Recovery Time Objective (RTO): how fast must the system recover?
- How projector checkpoints are restored.
- How stream sequences are verified free of gaps or duplicates.
- How projections are rebuilt after restore.
- How outbox, brokers, and consumer offsets are coordinated.

### Restoring Event Stores and Projections

If the event store is restored to time T while the read store or broker offset sits at time T+1, out-of-sync states can appear. Determine which source is authoritative and how to align projections/checkpoints to a compatible position.

A safe approach is restoring the event store, verifying streams, building new projections from the restored source, catching up on new events, and switching traffic. Exact procedures depend on RPO/RTO and storage architecture.

### Backups Must Be Tested via Restores

A successful backup does not prove recoverability. Run periodic restore drills, measure duration, verify checksums/sequences, and reconcile sample aggregates/projections.

## 15. Privacy, Retention, and Data Deletion Requirements

Event history can contain personal or sensitive data. Because events are typically kept long-term and replicated across backups, brokers, projections, and logs, deleting data later is more complex than in a regular CRUD table.

From initial design, ensure:

- Record only data truly necessary to reproduce business facts.
- Limit placing sensitive information directly into event payloads.
- Use references to separately managed profiles when appropriate.
- Define retention per event type and legal obligations.
- Control read access to the event store and logs.
- Encrypt data at rest and in transit.
- Have procedures for deletion/anonymization requests under applicable laws and policies.

### Separating Identifying Data from Events When Possible

Instead of storing name, email, and phone number in every event, events can contain CustomerId. Personal profiles live in a context with authority to manage them and dedicated deletion policies. However, this works only if events can still be interpreted properly after the profile is erased or anonymized.

### Crypto-Shredding and Its Limitations

Some systems encrypt personal data sections using per-subject/per-customer keys. When deletion is required by policy, the key can be destroyed so encrypted data can no longer be decrypted. This technique can support privacy, yet must be designed from the start and reviewed legally and for security.

Crypto-shredding does not automatically remove plaintext copies, logs, caches, exports, or already-decrypted backups. Also check whether metadata can still identify individuals. Do not treat it as a complete substitute for retention and data deletion policies.

### Tombstones or Erasure Events

Events such as CustomerPersonalDataErased can be recorded so projections and consumers know to delete/anonymize related data. This event does not necessarily erase all historical events; handling must comply with legal obligations and retention policies. Certain transaction data may need to be kept for accounting/legal reasons while contact information may need deletion.

### Backups and Copies

Deletion policies must account for backups, replicas, event archives, data warehouses, message retention, and dead-letter queues. Define how long data takes to age out of backups under the backup lifecycle and how to prevent erased data from being resurrected after deletion requests are fulfilled.

## 16. Operating Event Stores and Projections

Event Sourcing increases the number of components requiring observability. Beyond the database, the system may include an event store, projection workers, checkpoint stores, schema registries, outboxes/inboxes, brokers, and read databases.

### Metrics to Monitor

| Area | Metrics / Observations | What to Detect |
| --- | --- | --- |
| Event Store | Append latency, read latency, expected-version errors, stream growth | Slow writes, rising conflicts, abnormal streams. |
| Projection | Lag, processing rate, errors by event type, checkpoint age | Read models lagging or stalled. |
| Replay | Processed event count, rate, ETA, upcast errors | Rebuilds stalled or overloaded. |
| Outbox | Pending message count and oldest message age | Events not yet published. |
| Inbox/consumer | Duplicate count, retries, dead-letters | Failing consumers or invalid messages. |
| Storage | Capacity, growth, indexes, backup age | Running out of space or failing retention. |
| Workflow | Overdue pending processes, failed compensations | Cross-context workflows stuck. |

Do not measure only events per second. Measure end-to-end latency from when an event occurs to when read models or workflows complete, as that is what users and the business experience.

### Alerts Must Be Actionable

A useful alert should specify:

- Which projection is lagging and what is its last checkpoint?
- Which event type is causing errors?
- How many messages are in the dead-letter queue?
- Which stream/aggregate is hitting abnormal expected-version conflicts?
- Which batch is the rebuild job currently on?
- Which business workflow is pending past its deadline?
- Who owns the context that needs action?

An alert merely reporting "consumer lag high" without a runbook or owner makes recovery difficult for the team.

## 17. Runbook for Replay and Rebuild

A rebuild process can be standardized:

1. Identify the goal: bug fix, schema change, or new read model.
2. Identify the projection version and scope of events to replay.
3. Verify event history, upcasters, and snapshot compatibility.
4. Estimate storage, duration, and read/write load.
5. Create a new projection store or dedicated namespace.
6. Choose the starting event position and save the initial checkpoint.
7. Run replay in resource-bounded batches.
8. Monitor event errors, duplicates, lag, and processing rate.
9. Catch up on new events during replay.
10. Reconcile metrics and data samples.
11. Shift traffic via controlled cutover.
12. Keep the old projection for the rollback window.
13. Document results, logic version, and reconciled discrepancies.

### When Replay Fails Mid-Way

You do not need to restart from scratch if the projector has reliable checkpoints and idempotent operations. You can resume from the last committed position. However, if projector logic changed or bad data was written, create a new namespace or wipe/rebuild within a safe scope; do not simply resume an old checkpoint with new logic without evaluation.

### When Partial Replay Is Needed

Replaying a single aggregate stream can work for inspecting or reconstructing an aggregate. Projections aggregating multiple aggregates may require all related events. Understand projection dependencies before selecting a scope.

## 18. Development and Testing Costs

Event Sourcing demands capabilities beyond writing aggregates:

- Event contracts and versioning.
- Event store adapters and concurrency control.
- Aggregate rehydration and snapshots.
- Upcasters and testing old history.
- Projection handlers and checkpoints.
- Outbox/inbox, retries, and dead-letters.
- Replay tooling and reconciliation.
- Backup/restore, retention, and privacy.
- Monitoring, alerting, and runbooks.

Every new event type can become a long-lived contract. The team must review event names, payloads, semantics, versions, and consumers before writing events to production.

### Test Suite Should Include

- Unit tests for command decisions and aggregate invariants.
- Rehydration tests from streams containing old events.
- Upcaster tests for every supported schema version.
- Snapshot tests across multiple stream versions.
- Projection replay and idempotency tests.
- Crash tests between updating projections and checkpoints.
- Duplicate and out-of-order event tests.
- Tests verifying side effects do not run during replay.
- Parallel rebuild and cutover tests.
- Backup/restore and reconciliation tests.
- Policy tests for retention, masking, or data deletion.

Do not test only the latest command flow on an empty database. Bugs often surface when reading multi-year history or replaying across differing event versions.

## 19. When Is Event Sourcing Not Worth the Cost?

Event Sourcing has value when business history is a vital asset that needs explaining, reconstructing, or mining in multiple ways. Yet not every system needs it.

| Condition | Event Sourcing May Fit | CRUD/Audit Log May Suffice |
| --- | --- | --- |
| Need complete, meaningful business history | Very suitable | Audit logs may lack semantics to reconstruct. |
| Need multiple projections from the same history | Suitable | Can use CDC or query projections if requirements are simple. |
| Need to reconstruct state at an earlier point in time | Suitable if events hold sufficient data and stable semantics | Can use temporal tables/version history. |
| Rules and schemas change frequently | High versioning/replay cost | CRUD is usually easier to migrate. |
| Team lacks capacity to operate an event store | High risk | Start with transactional databases and appropriate auditing. |
| Data is simple CRUD configuration | Usually unnecessary | Simple CRUD fits well. |
| Complex side effects and distributed workflows | Can help if events are business facts | Outbox + current state can also satisfy this. |

### Calculate Total Cost of Ownership

Do not count only initial implementation cost. Count:

- Developing event schemas and upcasters.
- Storing and backing up history.
- Rebuilding projections and recovering.
- Testing multi-version compatibility.
- Supporting privacy/retention.
- Operating consumers, dead-letters, and reconciliation.
- Onboarding costs for the team to understand semantics and processes.

If audit/replay/projection benefits do not offset these costs, a current-state model paired with an audit log may be the better choice.

## 20. End-to-End Example: Changing How Revenue Is Calculated

Suppose the system initially counted revenue when an order was confirmed. Later, the business decides to count revenue only when payment is captured, while also separating tax and shipping fees.

### Event History

~~~text
OrderPlaced
OrderConfirmed
PaymentCaptured
OrderCancelled
PaymentRefunded
~~~

### Projection V1

V1 adds total upon receiving OrderConfirmed. V2 only recognizes revenue upon PaymentCaptured, subtracts refunds, and separates tax/shipping using data present in the events.

The team must verify:

1. Do old PaymentCaptured events contain sufficient amount, currency, and timestamps?
2. Do refund events reference the original capture?
3. Does historical event data include tax/shipping breakdowns, or must it come from another snapshot?
4. Is revenue recognized by capture timestamp or accounting date?
5. Should historical reports stay unchanged or be replaced with the new definition?

If old data is insufficient to compute V2 accurately, do not guess. You may need migration/backfill from an authoritative source, marking incomplete data, or maintaining both report definitions.

### Rebuilding V2

1. Create a separate SalesRevenueProjectionV2.
2. Replay event history with projector V2.
3. Use upcasters if old event schemas can be converted safely.
4. Catch up on new events during replay.
5. Reconcile against the authoritative payment ledger data.
6. Analyze discrepancies and document their causes.
7. Switch dashboards to V2 after business owner sign-off.
8. Keep V1 as long as needed for comparison or rollback.

This example shows that changing a projection can be a change in business definition, not merely adding a database column.

## 21. Common Mistakes

- **Treating event history like a freely updatable table:** destroys historical explainability.
- **Using Event Sourcing solely for auditing:** introduces unnecessary replay/versioning costs.
- **Confusing CQRS with Event Sourcing:** separating reads/writes does not require storing events as the source of truth.
- **Changing schemas without versioning:** new code may fail to read old history.
- **Upcasting with guessed defaults:** corrupts historical data.
- **Replay handlers having side effects:** resends emails, charges money, or creates shipments unintentionally.
- **Replacing event history with snapshots:** snapshots are insufficient to rebuild all projections or audits.
- **Not tying snapshots to stream version/schema:** restores state from the wrong model version.
- **Rebuilding active projections in-place:** causes downtime or half-old, half-new data.
- **Not syncing checkpoints with projections:** drops or double-applies events after crashes.
- **Not handling out-of-order events:** aggregated projections can be wrong even when each event is valid.
- **Replaying entire history without throttling:** impacts the command path and databases.
- **No rehearsed backup/restore:** event stores may be unrecoverable during incidents.
- **Writing excessive personal data into events:** makes retention and deletion hard to satisfy.
- **No reconciliation:** projection or workflow drift persists undetected.
- **Not versioning metric definitions:** historical reports change without explanation.
- **Ignoring operational costs:** teams look only at initial technical benefits while overlooking lifecycle costs.

## 22. Process for Designing Evolvability and Operations

When adopting Event Sourcing or changing a system using it, follow these steps:

1. **Confirm business value:** why are event history and replayability needed?
2. **Identify authoritative sources:** which stream owns truth and which aggregate writes events?
3. **Define event contracts:** names, semantics, identity, schema version, and metadata.
4. **Establish evolution rules:** compatible changes, upcasting, or migration; who approves?
5. **Design rehydration:** how do aggregates read old events and snapshots by version?
6. **Design projections:** each read model has a clear purpose, schema version, and owner.
7. **Design safe replay:** projectors trigger no side effects; checkpoints and idempotency are protected.
8. **Design rebuild/cutover:** run in parallel, catch up, reconcile, and roll back.
9. **Assess data governance:** retention, PII, encryption, backup, archiving, and deletion.
10. **Assess operational capacity:** event-store growth, replay capacity, monitoring, and runbooks.
11. **Test history:** multi-version events, old snapshots, duplicates, ordering, and crash recovery.
12. **Calculate total cost of ownership:** compare against CRUD, audit logs, or outbox before expanding.

## Review Checklist

- [ ] Business reasons for needing Event Sourcing are clearly defined.
- [ ] CQRS is not confused with Event Sourcing.
- [ ] Event history is treated as authoritative data and not arbitrarily altered.
- [ ] Events have clear semantics, identity, and schema versions.
- [ ] A strategy exists for compatibility, upcasting, or migration of old events.
- [ ] Current rules are not applied retroactively to the past without a policy.
- [ ] Snapshots include stream version and schema version; they are discardable and regenerable.
- [ ] Projections have clear versions, owners, and rebuild sources.
- [ ] Replay does not trigger unintended side effects or Integration Events.
- [ ] Projection updates and checkpoints have a consistency mechanism.
- [ ] Consumers/projectors are idempotent and handle out-of-order events per semantics.
- [ ] Rebuilds use a new namespace, catch-up, reconciliation, and controlled cutover.
- [ ] Resource throttling prevents replay from impacting the write path.
- [ ] Backup/restore has been rehearsed with defined RPO/RTO.
- [ ] Privacy, retention, deletion, and backup copies are managed.
- [ ] Monitoring covers event store, projection lag, outbox, dead-letters, and workflows.
- [ ] Runbooks exist for replay, rebuild, reconciliation, and recovery.
- [ ] Total lifecycle cost has been compared against simpler alternatives.

## Conclusion

Event Sourcing delivers reconstructible business history and supports multiple projections, yet that history becomes a long-lived data contract. Changing events requires compatibility, upcasting, or migration strategies; snapshots only accelerate rehydration and do not replace event history; projections need checkpoints, idempotency, safe replay, and reconciled rebuild workflows. Operations also encompass backup/restore, privacy, retention, monitoring, and runbooks. Adopt Event Sourcing only when the value of history and reconstructibility is large enough to offset development and operational costs across the entire system lifecycle.
