# Distinguishing Business History from Record Modification History

A system may know what state a record is currently in yet still fail to answer two important questions: **What happened in the business?** and **Who changed the stored data, and what did they change?** These two questions are related, but they are not the same.

In Domain-Driven Design (DDD), business history records events meaningful to domain operations: an order was placed, a contract was renewed, a delivery address was changed, a payment was refunded. Record modification history records a data change trail: which user or process modified which field, what the before and after values were, and when the change was recorded.

One business event can alter multiple records; one record modification may be a purely technical operation and produce no business event. A good design must identify the purpose of each type of history, what data to store, and how to query them.

After this lesson, learners can:

- Distinguish business history, audit trail, record history, and change log.
- Identify the business or auditing questions each type of history must answer.
- Model Domain Events and data change trails with appropriate structures.
- Distinguish when an event occurred, when it takes effect, and when the system recorded it.
- Understand valid time, transaction time, and bitemporal data models.
- Choose how to store history in dedicated tables, event logs, temporal tables, or audit mechanisms.
- Keep history consistent with current state and protect sensitive data.

## 1. Two Different Questions About the Past

Consider an order whose delivery address was changed after the customer placed it.

Customer support asks:

> When did the customer request to change the delivery address? Was that request approved or rejected? Which address was the order delivered to per the final decision?

This is a question about **business history**. You need to know the request, decision, actor, reason, and outcome meaningful in the workflow.

The operations or audit team asks:

> When was the `shipping_address` field in the `Order` record edited? Which account performed it? What were the old value and the new value? Did the change come from the UI, an API, or an automated job?

This is a question about **record modification history**. You need to know the concrete data operation, actor or process, source of change, and before/after values.

The two histories can be linked via a command ID, correlation ID, or business event ID, but they serve two different purposes.

| Perspective | Business History | Record Modification History |
|---|---|---|
| Primary question | What happened in the business, why, and what was the outcome? | Which data was changed, who/which systems changed it, and when? |
| Recording unit | Business event or decision | Record or field create/update/delete operation |
| Language | Domain terminology | Table, entity, field, operation, before/after |
| Example | `OrderCancelled`, `ContractRenewed` | `Order.status`: `PLACED` -> `CANCELLED` |
| Actor | Customer requesting, staff approving, system confirming | User ID, service account, batch job, database process |
| Time | Time of occurrence or business effective time | Time the change was written to the system |
| Purpose | Explaining workflows, decisions, obligations, and outcomes | Investigating data changes, access control, auditing |
| Query pattern | Timeline by customer, contract, order, or workflow | Lookup of changes by entity, field, actor, time |
| Owner | Domain/Bounded Context raising the event | Data infrastructure, application, or audit system per policy |

## 2. Business History Records What Is Meaningful to the Domain

### A business event is not just an UPDATE

Suppose an order transitions from `PLACED` to `CANCELLED`. A SQL statement can update the `status` column. Yet the business may need to record:

- The customer requested cancellation.
- Staff verified the order had not been handed over to the carrier.
- Policy permitted cancellation.
- The order was canceled at a specific time.
- The stock hold was released.
- The payment was requested to be refunded.

A single `status` UPDATE cannot express all of these facts on its own. The domain may emit `OrderCancellationRequested`, `OrderCancelled`, and `RefundRequested` at different points in time. Each event has its own meaning and may belong to different aggregates or contexts.

### Business history answers domain experts' questions

A business timeline might present:

~~~text
10:02  OrderPlaced
       Customer placed order ORD-1001.

10:05  PaymentAuthorized
       Payment authorized by bank.

10:12  CancellationRequested
       Customer requested cancellation due to selecting wrong address.

10:14  OrderCancelled
       Order canceled prior to handover to carrier.

10:15  StockReservationReleased
       Reserved inventory released.

10:16  RefundRequested
       Refund request sent to Payment Context.
~~~

This timeline does not necessarily correspond to a single table. It may aggregate events from multiple aggregates or bounded contexts. What matters is that each event has a clear identifier, semantics, and point in time.

### Business history can exist without any change to a current record

For example, a customer submits a request to reschedule delivery, but the request is rejected because the goods have already been handed over. The system still needs to record the request and the rejection decision, even though the current delivery address or schedule did not change.

Conversely, a job normalizing letter casing in data might modify thousands of records without generating a separate business event for each customer. That is a data change requiring auditing per policy, not necessarily a business event.

## 3. Record Modification History Leaves a Data Change Trail

### What components does a record change typically contain?

An audit record typically records:

- Type of object or table modified.
- Record identifier.
- Operation: `INSERT`, `UPDATE`, or `DELETE`.
- Timestamp when the system recorded the change.
- Actor: user, service account, or job.
- Source of change: API, UI, import, migration, or batch.
- Changed fields with before and after values.
- Request ID, transaction ID, or correlation ID if available.

Example:

~~~json
{
  "auditId": "aud-91",
  "entityType": "Order",
  "entityId": "ORD-1001",
  "operation": "UPDATE",
  "changedAt": "2026-11-18T10:14:22Z",
  "actor": {
    "type": "USER",
    "id": "staff-72"
  },
  "source": "admin-portal",
  "changes": {
    "status": {
      "before": "PLACED",
      "after": "CANCELLED"
    },
    "cancelReasonCode": {
      "before": null,
      "after": "CUSTOMER_REQUEST"
    }
  },
  "correlationId": "req-42"
}
~~~

This is an example of record auditing. It describes what data was updated, but does not explain the full business policy that allowed the cancellation to be accepted. To answer that question, the corresponding business event or decision record is needed.

### Audit logs are not full table copies

It is not necessary to store the entire before and after row on every update. You can store:

- Only the changed fields and before/after values.
- Full before/after snapshots when required for investigation or restoration.
- A selected subset of attributes based on sensitivity and audit requirements.

Storing full rows makes restoration and comparison easier, but increases storage size, data exposure risk, and governance cost. Storing field diffs is more economical, though it requires stable schemas and interpretation tools.

### Not every data operation is a business behavior

Changes such as:

- Fixing email formatting during a migration.
- Updating a cache or search vector column.
- Changing the technical status of a job.
- Backfilling a new field.
- Fixing data errors per operational request.

may need a record audit or deployment log, but do not necessarily generate a Domain Event. Do not name these technical operations as business events just so every change produces a message.

## 4. Business History, Domain Events, Audit Logs, and Event Sourcing

These concepts are related, yet cannot substitute for one another arbitrarily.

| Concept | Role | Example |
|---|---|---|
| Domain Event | Records a meaningful event that occurred in a bounded context | `OrderPlaced` |
| Business History | Timeline or record of business events/decisions | Order placement, cancellation, and refund history |
| Record Audit Trail | Tracks data modifications and actors | Field `status` changed from `PLACED` to `CANCELLED` |
| Application/Technical Log | Diagnoses technical operations | Request timeout, SQL error |
| Event Sourcing | Uses an event stream as the primary data source to build state | Replay `OrderPlaced`, `LineAdded`, `OrderCancelled` |

### Domain Event and Business History

A Domain Event is a structured representation of a domain event. Business History is a historical view or record built from those events, potentially enriched with decision, actor, and workflow state information.

One domain event can be handled by multiple consumers. Not every consumer needs the full timeline. Business History can be a read model aggregated for support screens or business auditing.

### Audit Trail and Technical Log

An audit trail must reliably answer who performed which change and when according to retention policies. Technical logs primarily help diagnose errors and monitor operations. Ordinary logs can be rotated, sampled, or deleted on short retention cycles; therefore, application logs should not be treated as an official audit trail without guarantees of integrity and retention.

### Event Sourcing is not a prerequisite for Business History

You can store current state in relational tables, publish Domain Events via an outbox, and store business history in a dedicated table. That approach still produces a timeline without needing Event Sourcing.

Event Sourcing fits when the event stream is truly the primary source of truth, the organization needs to reconstruct state from event sequences, and it accepts the costs of versioning, replay, projections, snapshots, and operations. If you only need to know who edited which field, an audit table is usually more appropriate.

## 5. Time in History: occurred, effective, and recorded

One reason history becomes confusing is systems using a single timestamp column for multiple meanings.

### Occurred time: when did the event happen?

Occurred time is when the event took place as defined by the domain. For instance, the customer clicked submit cancellation request at 10:12:00.

### Effective time: from when does the event take effect?

Effective time is when a fact or decision starts taking effect in the business. It can differ from when the event was recorded.

For example, a contract is renewed starting November 1, but a staff member enters the decision into the system on November 3. November 1 is the effective date; November 3 is when the system recorded it.

### Recorded time: from when did the system know it?

Recorded time is when the information was saved into the system. It is critical when explaining what the system knew at a point in the past.

Example:

| Attribute | Value |
|---|---|
| `occurredAt` | `2026-11-03T09:00:00Z` |
| `effectiveFrom` | `2026-11-01T00:00:00Z` |
| `recordedAt` | `2026-11-03T09:00:05Z` |

A business timeline relying solely on `recordedAt` may lead viewers to think the contract started on November 3. If effective timing must be reflected, store `effectiveFrom` separately.

### Do not confuse business time with database update time

`updated_at` usually only shows when a row was last updated. It does not indicate when a business event took effect, who requested the change, or prior changes.

A record can be updated many times, while `updated_at` keeps only the latest one. Therefore, it is not history.

## 6. Valid Time and Transaction Time

Temporal data modeling commonly distinguishes two time axes.

- **Valid Time**: the period during which a fact is effective in the business world.
- **Transaction Time**: the period during which the system stores and treats that fact as the recorded version.

### Example of a retroactively effective address change

On November 5, staff receive confirmation that a customer's address changed effective November 1. The system is only updated on November 5.

| Time Axis | Start |
|---|---|
| Valid time | 2026-11-01 |
| Transaction time | 2026-11-05 |

If only a single timestamp is stored, the system cannot answer both questions simultaneously:

- On November 2, what is the effective address according to current knowledge?
- On November 2, which address did the system know at that time?

The first question queries by valid time. The second queries by transaction time.

### Bitemporal: storing both axes

A bitemporal model retains both a valid-time range and a transaction-time range:

~~~text
CustomerAddressHistory
+ customer_id
+ address
+ valid_from
+ valid_to
+ recorded_from
+ recorded_to
~~~

- `valid_from`/`valid_to`: period during which the address is effective.
- `recorded_from`/`recorded_to`: period during which the system considers this version as recorded knowledge.

Example:

| Address | Valid From | Valid To | Recorded From | Recorded To |
|---|---|---|---|---|
| 12 A Street | 01/01 | infinity | 01/01 | 05/11 |
| 18 B Street | 01/11 | infinity | 05/11 | infinity |

The second row was recorded on November 5 but is effective from November 1. The first row reflects what the system had recorded prior to November 5. When querying "what did the system know on November 2?", select the version whose recorded range contains November 2. When querying "what address was effective on November 2 according to current understanding?", select the valid range containing November 2 among active versions.

Bitemporal modeling is useful for contracts, prices, policies, insurance, taxes, entitlements, or records needing to explain both business validity and recording history. It increases schema and query complexity; use it only when both temporal questions are genuinely needed.

## 7. Designing the Data Model for Business History

### Business event table

A business history table might contain:

~~~sql
CREATE TABLE business_event (
    event_id UUID PRIMARY KEY,
    subject_type VARCHAR(80) NOT NULL,
    subject_id VARCHAR(120) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    event_version INTEGER NOT NULL,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
    effective_at TIMESTAMP WITH TIME ZONE,
    recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
    actor_type VARCHAR(30),
    actor_id VARCHAR(120),
    reason_code VARCHAR(80),
    correlation_id UUID,
    causation_id UUID,
    payload JSONB NOT NULL
);

CREATE INDEX ix_business_event_subject_time
    ON business_event(subject_type, subject_id, occurred_at);
~~~

This is an illustrative PostgreSQL schema. A system can separate the event store, outbox, and business-history projection into separate tables. `subject_id` uses a string to illustrate diverse ID types; production schemas should define proper identification rules and data types.

Meaningful fields:

- `event_id`: unique identifier of the event.
- `subject_type`/`subject_id`: object or workflow the event pertains to.
- `event_type`/`event_version`: event type and schema version.
- `occurred_at`: when the event occurred.
- `effective_at`: when it takes effect if different from `occurred_at`.
- `recorded_at`: when the system recorded it.
- `actor_type`/`actor_id`: business or system actor.
- `reason_code`: stable coded reason.
- `correlation_id`/`causation_id`: links steps in a workflow.
- `payload`: data needed to explain the event.

Do not assume every event must contain full before/after state. A Domain Event describes what happened and necessary business data; field-level change details can belong in a separate audit trail.

### State transition history table

For an entity with a simple state machine, state transitions can be stored:

~~~sql
CREATE TABLE order_status_history (
    history_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    from_status VARCHAR(30),
    to_status VARCHAR(30) NOT NULL,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
    recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
    actor_id VARCHAR(120),
    reason_code VARCHAR(80),
    event_id UUID,
    sequence_no BIGINT NOT NULL,
    CONSTRAINT uq_order_status_sequence
        UNIQUE (order_id, sequence_no)
);
~~~

This table focuses on order status and can be a projection of Domain Events or written within the same transaction as `Order`. If an event store is already the primary source, do not maintain two independent histories without a synchronization rule.

### Business History does not have to be an event store

The `business_event` table in the example can simply store events needed for historical display and querying. If the system does not use Event Sourcing, current state can remain in the `orders` table. In that case, define which source is authoritative and how to recover if the history projection fails.

## 8. Designing a Record Audit Trail

### Audit table for field changes

A general schema can use `JSONB` to store diffs:

~~~sql
CREATE TABLE record_audit (
    audit_id UUID PRIMARY KEY,
    entity_type VARCHAR(100) NOT NULL,
    entity_id VARCHAR(160) NOT NULL,
    operation VARCHAR(12) NOT NULL,
    changed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    actor_type VARCHAR(30) NOT NULL,
    actor_id VARCHAR(160),
    source VARCHAR(100),
    request_id UUID,
    transaction_id UUID,
    changes JSONB NOT NULL
);

CREATE INDEX ix_record_audit_entity_time
    ON record_audit(entity_type, entity_id, changed_at DESC);

CREATE INDEX ix_record_audit_actor_time
    ON record_audit(actor_id, changed_at DESC);
~~~

Example `changes` payload:

~~~json
{
  "status": {
    "before": "PLACED",
    "after": "CANCELLED"
  },
  "cancelReasonCode": {
    "before": null,
    "after": "CUSTOMER_REQUEST"
  }
}
~~~

A record audit can be generated by the application, ORM listeners, database triggers, or a CDC pipeline. Each approach has trade-offs:

| Collection Method | Advantages | Limitations |
|---|---|---|
| Application-level audit | Knows actor, use case, and request context | Can be bypassed by other writers if not applied uniformly |
| ORM listener/callback | Automatically tracks ORM-managed entities | Bulk SQL or non-ORM writers bypass callbacks |
| Database trigger | Records DB changes regardless of which application writes | Hard to know business meaning; application actor must be passed into DB context |
| CDC | Reads changes from transaction logs, suited for pipelines | Technical data, dependent on schema and database configuration |

Multiple layers can be combined, but avoid duplicate entries or two audit sources with conflicting semantics.

### Java example of an audit diff

~~~java
public record FieldChange(
        String fieldName,
        Object before,
        Object after
) {}

public record RecordAuditEntry(
        UUID auditId,
        String entityType,
        String entityId,
        String operation,
        Instant changedAt,
        String actorId,
        String source,
        List<FieldChange> changes
) {
    public RecordAuditEntry {
        changes = List.copyOf(changes);
    }
}
~~~

This is an illustrative DTO for an audit adapter, not a Domain Entity. In a real implementation, `before`/`after` must be normalized into safely serializable types; avoid holding mutable objects or directly logging sensitive data.

## 9. Modeling Domain Events in Java

### Events carry business meaning

For example, when a customer requests to change a delivery address and the request is approved:

~~~java
public record OrderDeliveryAddressChanged(
        UUID eventId,
        UUID orderId,
        AddressSnapshot previousAddress,
        AddressSnapshot newAddress,
        Instant occurredAt,
        Instant effectiveAt,
        UUID requestedBy,
        String reasonCode
) implements DomainEvent {
}
~~~

This event answers what happened: the order's delivery address changed. `previousAddress` and `newAddress` are snapshots at decision time; `requestedBy` and `reasonCode` help explain the actor and reason. If addresses contain personal information, payloads must be minimized and protected per policy.

Not every event needs both `previousAddress` and `newAddress`. Storing only an address ID/version and a reference to a protected record can suffice if history requirements do not need full snapshots.

### Aggregates guard behavior, do not emit events from setters

~~~java
public final class Order {
    private final UUID id;
    private AddressSnapshot deliveryAddress;
    private OrderStatus status;
    private final List<DomainEvent> pendingEvents = new ArrayList<>();

    public void changeDeliveryAddress(
            AddressSnapshot newAddress,
            UUID actorId,
            Instant now,
            String reasonCode
    ) {
        if (status != OrderStatus.DRAFT && status != OrderStatus.PLACED) {
            throw new IllegalStateException("Address can no longer be changed");
        }

        Objects.requireNonNull(newAddress, "newAddress");
        AddressSnapshot previous = deliveryAddress;

        if (previous.equals(newAddress)) {
            return;
        }

        deliveryAddress = newAddress;
        pendingEvents.add(new OrderDeliveryAddressChanged(
                UUID.randomUUID(),
                id,
                previous,
                newAddress,
                now,
                now,
                actorId,
                reasonCode
        ));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> result = List.copyOf(pendingEvents);
        pendingEvents.clear();
        return result;
    }
}
~~~

This is a conceptual example. Constructors, null checks, value objects, and aggregate rehydration are omitted. Time and actor are passed from the application layer; the aggregate does not read the system clock or user session on its own. The event is only created after change preconditions are valid.

### Writing events in the same transaction as state

If `Order` changes its address but saving the event fails, business history may miss an event. If an event is sent to a broker before the transaction commits and the transaction rolls back, consumers may observe a change that never occurred.

The Transactional Outbox solves this gap:

~~~text
Application Service
       |
       v
BEGIN TRANSACTION
  - Save Order state
  - Insert Outbox event
COMMIT
       |
       v
Outbox Relay
       |
       v
Message Broker
       |
       v
Business History / Other Context
~~~

The outbox record is written inside the same transaction as the aggregate. The relay dispatches after commit and can retry. Consumers require idempotency because messages can be redelivered. If business history resides in the same database and needs immediate synchronization, projections can be written in the transaction; if it lives in a separate context, events/outbox are usually more appropriate.

## 10. Relationship Between Current State and History

A model typically has two parts:

- **Current state**: current state for fast use case processing.
- **History**: trail of prior events or versions to explain the journey.

Example:

~~~text
orders
+ order_id
+ status = CANCELLED
+ updated_at = 10:14

order_status_history
+ PLACED -> CANCELLED
+ occurred_at = 10:14
+ reason = CUSTOMER_REQUEST

record_audit
+ orders.status
+ before = PLACED
+ after = CANCELLED
+ actor = staff-72
+ changed_at = 10:14:22
~~~

The three blocks above may all describe one cancellation, yet each part answers a different question:

- `orders` tells the current status.
- `order_status_history` tells the business transition.
- `record_audit` tells the storage change and the actor who performed it.

Not every project needs all three tables. If business history and record auditing can share a single event carrying sufficient info and appropriate access policies, one recording source can feed separate projections. However, do not merge them just to reduce table counts when the two purposes have different retention, security, or semantic requirements.

## 11. Correcting Historical Mistakes: Do Not Rewrite Facts That Happened

An important rule is distinguishing **an event that happened** from **information recorded erroneously**.

For instance, on November 3 a staff member mistakenly entered a contract's effective date as November 1 instead of November 2. On November 5 the error is discovered. You should not silently edit the old event so all traces disappear if history serves auditing.

You can record a corrective event:

~~~text
ContractRenewalRecorded
    effectiveAt = 2026-11-01

ContractEffectiveDateCorrected
    previousEffectiveAt = 2026-11-01
    correctedEffectiveAt = 2026-11-02
    recordedAt = 2026-11-05
    reason = DATA_ENTRY_ERROR
~~~

The second event explains that prior data was corrected. The system can build current state per correction rules while still explaining what had been recorded before the mistake was found.

Not all data needs public correction events. Some audit fields can be corrected through a separate controlled workflow. But for business history with evidentiary value, corrections must carry a reason, actor, timestamp, and link to the corrected record.

### Correction differs from compensation

- **Correction** fixes misrecorded information, such as a mistyped effective date.
- **Compensation** creates a new business action to offset an action that already happened, such as issuing a refund after capturing payment.

Do not use correction to hide a transaction that genuinely took place. If payment was captured and later refunded, history must show both `PaymentCaptured` and `RefundIssued`.

## 12. When Are Temporal Tables or Bitemporal Tables Needed?

### Temporal tables

A temporal table stores data versions over time. Some database management systems natively support system-versioned temporal tables; others can implement them via history tables and triggers/application logic.

Temporal tables are useful when answering "what value did this record have at time T according to system storage?". They focus on row versions and do not by themselves explain the business meaning of a change.

### Bitemporal tables

Bitemporal tables are needed when the system must answer both:

1. During which period was the fact effective in the business?
2. During which period did the system record that version of the fact?

Example address table:

~~~sql
CREATE TABLE customer_address_bitemporal (
    version_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    address_text TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    recorded_from TIMESTAMP WITH TIME ZONE NOT NULL,
    recorded_to TIMESTAMP WITH TIME ZONE,
    CHECK (valid_to IS NULL OR valid_from < valid_to),
    CHECK (recorded_to IS NULL OR recorded_from < recorded_to)
);
~~~

Intervals in the example use the half-open `[from, to)` convention: the start is included, the end is excluded. This convention prevents two consecutive versions from overlapping at the boundary.

Querying the address effective on business date `D` according to knowledge recorded at system time `T` filters along both axes:

~~~sql
SELECT address_text
FROM customer_address_bitemporal
WHERE customer_id = :customer_id
  AND valid_from <= :business_date
  AND (valid_to IS NULL OR :business_date < valid_to)
  AND recorded_from <= :known_at
  AND (recorded_to IS NULL OR :known_at < recorded_to);
~~~

The minimal schema above does not automatically prevent overlapping time intervals. Production requires exclusion constraints, locks, or transaction/logic appropriate to the database and business rules. Handling of timezones, precision, and retroactive data must also be specified.

Do not use bitemporal merely because two timestamp columns exist. Both axes must have clear semantics and real query use cases.

## 13. Security, Privacy, and Retention of History

History can hold more sensitive information than current records because it retains old superseded values. For example, audit diffs of emails, addresses, phone numbers, or identity documents can expand the scope of stored personal data.

Define:

- Specific purpose of keeping history.
- Which fields genuinely need before/after recording.
- Who may view the business timeline and who may view detailed audits.
- Whether sensitive data requires encryption, tokenization, or masking.
- Retention durations by data type and applicable obligations.
- How deletion, anonymization, or access restriction requests are handled.
- Whether backups, replicas, exports, and logs contain copies of history.

Do not log passwords, access tokens, secrets, full payment card details, or sensitive payloads in audit logs. For information that must be kept to explain transactions, consider minimal snapshots or references to protected data stores.

An audit trail may require tamper-resistance controls, such as append-only write permissions, separated privilege roles, checksums, or immutable storage. However, append-only alone does not guarantee recorded info is truthful; actors and originating sources must be authenticated.

## 14. Choosing a History Collection Strategy by Goal

| Need | Usually Appropriate Approach | What to Verify |
|---|---|---|
| Timeline of business events | Domain Event + business history projection | Events have clear semantics, IDs, and ordering |
| Tracking who edited which field | Audit table or DB audit | Covers all writers, actor context, and retention |
| Viewing rows at prior versions | Temporal/history table | Point-in-time query capability and storage cost |
| Viewing retroactive facts and what the system knew | Bitemporal model | Valid time and transaction time are defined |
| Rebuilding full aggregate from events | Event Sourcing | Event stream is primary source, with replay/versioning |
| Investigating request failures | Structured application logs and traces | Correlation ID, retention, and access control |

No single mechanism fits every purpose. Choose based on the questions to answer, trust requirements, writer coverage, query capabilities, and retention policies.

## 15. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Treating `updated_at` as history | Only knows the last update, loses earlier ones | Store history/audit or temporal versions |
| Treating every `UPDATE` as a Domain Event | Timeline filled with technical ops, lacking semantics | Create events only for business occurrences |
| Using Domain Events as the sole field-diff audit | Lacks before/after or required technical actors | Add a purposeful audit trail |
| Using application logs as official audits | Logs can rotate, sample, or lack integrity | Use an audit store with clear retention and access control |
| Storing only `occurredAt` | Cannot explain retroactive or late-recorded data | Distinguish occurred/effective/recorded time |
| Editing old events to hide mistakes | Loses historical trail and explainability | Record correction/reversal events per policy |
| Using Event Sourcing solely to store history | Adds unnecessary complexity | Consider business history or audit tables |
| Storing full rows in every audit entry | Bloats storage and sensitive data exposure | Store field diffs or minimal snapshots |
| Not linking business events and record audits | Hard to trace from decision to data change | Use correlation/causation IDs or event references |
| Using one history table for all data types | Hard to enforce distinct semantics, retention, and permissions | Classify purposes before choosing schemas |
| Allowing uncontrolled audit edits/deletes | Destroys trustworthiness of the trail | Append-only or privileged controls and monitoring |

## 16. Process for Designing History for an Aggregate

1. **Identify questions to answer:** which events do domain experts need to see, and which changes must audits trace?
2. **Classify data:** business event, state transition, record audit, technical log, or temporal fact.
3. **Identify owners:** which bounded context raises the event and which system owns row auditing?
4. **Define time:** `occurredAt`, `effectiveAt`, `recordedAt`; are valid time/transaction time needed?
5. **Choose payload:** store only data needed to explain the event, snapshot, or field diff.
6. **Design linkages:** event ID, aggregate ID, request ID, correlation ID, and causation ID.
7. **Choose transaction boundary:** which history commits with current state; which is dispatched via outbox?
8. **Define queries:** timeline by aggregate, audit by field/actor, or point-in-time queries.
9. **Set retention and access policies:** who can view, how long to keep, and how masking/erasure works.
10. **Test:** valid changes, rollbacks, retries, corrections, duplicate events, and historical queries.

## 17. Review Checklist

- [ ] Are business history and record modification history recognized as serving different questions?
- [ ] Do Domain Events have clear business names and semantics?
- [ ] Do audit entries record actor, source, operation, timestamp, and necessary changes?
- [ ] Are `updated_at` and technical logs not treated as complete history?
- [ ] Are occurred time, effective time, and recorded time distinguished?
- [ ] Is it determined whether valid time, transaction time, or bitemporal is needed?
- [ ] Are current state and history written consistently within the transaction boundary?
- [ ] Are correction and compensation distinguished?
- [ ] Are correlation/causation IDs present to trace across steps?
- [ ] Is excessive sensitive data kept out of event or audit payloads?
- [ ] Are access permissions, retention, masking, and deletion/anonymization defined?
- [ ] Does the audit trail have protections against unauthorized modification/deletion?
- [ ] Is there a way to reconcile history with current state?
- [ ] Is the history storage mechanism chosen based on needs rather than defaulting to Event Sourcing?

## Conclusion

Business history and record modification history look at the past from two distinct angles. Business History explains meaningful domain events, decisions, and outcomes; Record Modification History explains how data was changed, by whom, and when. Domain Events, audit trails, temporal tables, and Event Sourcing can collaborate, yet do not replace one another. By clearly distinguishing occurred time, effective time, and recorded time, selecting minimal payloads, linking events to data changes, and managing retention properly, a system can both explain its business journey and prove data trustworthiness.
