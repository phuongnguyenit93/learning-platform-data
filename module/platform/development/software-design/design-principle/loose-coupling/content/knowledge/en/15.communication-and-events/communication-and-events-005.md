# Choosing Sufficient Event Data Without Exposing Internal Details

## Learning Objectives

After this lesson, you will be able to:

- Explain why an event payload is part of the contract between producer and consumer.
- Choose minimal data that is still sufficient for consumers to perform their responsibilities accurately.
- Distinguish events carrying only identifiers from events carrying data snapshots at emission time.
- Distinguish internal domain events from public integration events across boundaries.
- Avoid leaking aggregate structure, storage models, personal data, and implementation details.
- Design evolvable schemas and contract-test events with multiple consumers.

## 1. Event Payloads Are Collaboration Contracts

An event announces that something has happened. The producer emits the event after a business or technical occurrence is recorded; consumers receive that information to update state, send notifications, generate reports, or trigger another workflow.

When an event crosses a module, process, or system boundary, its payload becomes part of a collaboration contract. Consumers rely on the event name, data fields, data types, and their semantics to decide how to act. If the payload changes along with the producer's internal structure, consumers get dragged along every time the producer refactors.

For example, an order aggregate might contain:

- Buyer information, shipping address, and internal notes.
- Line items, pricing, discounts, and tax calculation rules.
- Payment status and payment gateway reference codes.
- Fraud-check results and operational data.
- Change history, storage metadata, and technical fields.

When the order is confirmed, an email consumer may only need the order ID, recipient display name, locale, and summary information to include in the message. A warehouse consumer may need the shipping address and line items to prepare. No consumer needs the entire aggregate or every database field by default.

Payload design must balance two requirements:

- **Sufficiency:** consumers have enough information to fulfill their contracted responsibilities without guessing or depending on unguaranteed queries.
- **Controlled exposure:** the producer exposes only necessary data with stable semantics that is permitted to cross that boundary.

Too little payload can force consumers to call back to the producer repeatedly or create a race between event emission and querying. Too much payload increases coupling, privacy risk, message size, and schema evolution costs.

## 2. Distinguishing Domain Events and Integration Events

Not every internal event should be emitted verbatim to other systems.

### 2.1. Domain Events

A domain event describes an occurrence meaningful within the business model of a domain or aggregate. It can contain semantically rich types, value objects, or references to internal entities to support workflows within the same domain.

Example:

~~~ts
type OrderLine = {
  productId: string;
  quantity: number;
  unitPrice: Money;
};

class OrderConfirmed {
  constructor(
    readonly order: Order,
    readonly confirmedBy: UserId,
  ) {}
}
~~~

A domain event can reference an aggregate or internal domain types if consumers live inside the same boundary and are permitted to understand that model. However, that does not make such a payload suitable for serialization into a public message.

### 2.2. Integration Events

An integration event is designed to communicate across module or system boundaries. It needs a schema and semantics independent of the producer's internal structure.

Example:

~~~ts
type OrderConfirmedV1 = {
  eventId: string;
  eventType: "sales.order-confirmed";
  schemaVersion: 1;
  occurredAt: string;
  orderId: string;
  customerReference: string;
  currency: string;
  totalMinorUnits: string;
};
~~~

An integration event describes what happened and provides the data consumers need. It does not need to carry the entire Order object, database row, or ORM entity.

### 2.3. Converting at the Boundary

A common structure:

~~~mermaid
flowchart LR
    A[Order aggregate] --> B[Domain event]
    B --> C[Event mapper]
    C --> D[Integration event contract]
    D --> E[Message broker]
    E --> F[Consumer A]
    E --> G[Consumer B]
~~~

The mapper translates from domain language and structure into the integration contract. When the aggregate changes internal fields, the mapper can be updated while consumers continue receiving a stable schema.

The translation boundary is also where data-sharing permissions are checked, formats are normalized, schema versions are attached, and unnecessary information is stripped.

## 3. Choosing Data Based on Consumer Responsibilities

Do not start by asking "what fields does the aggregate have?". Start by asking "what does the consumer need to know to do its job accurately?".

### 3.1. List Consumers and Actions

Suppose the OrderConfirmed event is used by three consumers:

| Consumer | Action | Data Potentially Needed |
| --- | --- | --- |
| Notification | Send order confirmation. | Order ID, permitted contact info, locale, total amount and currency if shown in the message. |
| Fulfillment | Prepare and ship items. | Order ID, shipping address, line items, quantities, and shipping instructions. |
| Analytics | Aggregate sales metrics. | Order ID, confirmation time, total amount, currency, sales channel, and permitted product categories. |

Consumers may have different needs. A shared payload can contain the intersection sufficient for multiple parties, but should not turn into a full aggregate copy just to satisfy one special consumer.

If needs diverge significantly, consider:

- An integration event carrying stable core data plus specialized events for specific capabilities.
- A public event carrying identifiers so authorized consumers query additional data.
- Consumer-specific projections or messages when access rights and semantics truly differ.

Do not create a separate event for every screen or individual consumer if data and semantics are the same. The number of schemas is also a cost to manage.

### 3.2. Include Only Necessary Fields in the Contract

An order-confirmation event might look like:

~~~json
{
  "eventId": "evt_01J8M4",
  "eventType": "sales.order-confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T09:30:00Z",
  "orderId": "ord_7421",
  "customerReference": "cus_318",
  "locale": "vi-VN",
  "total": {
    "minorUnits": "1250000",
    "currency": "VND"
  }
}
~~~

This payload may suffice for a simple notification consumer. If the email needs the recipient's name or email address, decide whether the event should carry them or whether the consumer should fetch them from an authorized capability. There is no universal answer for every system; the choice must weigh access rights, notification requirements, latency, and data retention rules.

The event omits:

- Entire customer and order entities.
- Payment tokens or credentials.
- Internal fraud-scoring results.
- Private staff notes.
- Database fields, foreign keys, or ORM metadata.
- Temporary flags used solely by implementation algorithms.

This is a deliberate contract. Consumers learn what happened and receive published fields, without automatically gaining access to everything the producer stores.

## 4. Choosing Between IDs and Data Snapshots

An important decision is whether an event carries only identifiers for consumers to query further, or carries a snapshot of data at the moment the event occurred.

### 4.1. Identifier-Only Events

Example:

~~~json
{
  "eventType": "sales.order-confirmed",
  "schemaVersion": 1,
  "eventId": "evt_01J8M4",
  "orderId": "ord_7421"
}
~~~

The consumer uses `orderId` to call an API or query a published read model.

Advantages:

- Small payload.
- Less data replicated into brokers and logs.
- Producer can enforce access control when the consumer queries.
- No need to publish many fields if consumers only need a few.

Trade-offs:

- Consumer depends on the producer's API or query capability.
- Producer must still be available to return data when the consumer processes the event.
- State may have changed after the event occurred.
- Consumer may be unable to reproduce the exact conditions at event time.
- Processing may require additional network calls, adding latency and failure points.

ID-only fits when consumers need current state, data is large, or sensitive data should not be replicated. Query APIs, authorization, consistency, and data retention windows must be defined.

### 4.2. Sufficient Snapshots

A snapshot carries the values a consumer needs as of the moment the event occurred:

~~~json
{
  "eventType": "sales.order-confirmed",
  "schemaVersion": 1,
  "eventId": "evt_01J8M4",
  "orderId": "ord_7421",
  "confirmedAt": "2026-12-11T09:30:00Z",
  "currency": "VND",
  "totalMinorUnits": "1250000"
}
~~~

Advantages:

- Consumers can process without calling back to the producer.
- Preserves values as they existed when the event was emitted.
- Reduces dependency on the producer's current state.
- Better supports replay and asynchronous processing when the payload is self-contained.

Trade-offs:

- Data is duplicated and may persist long-term in brokers, logs, dead-letter queues, or consumer systems.
- Larger payloads and schemas requiring management.
- Consumers might rely on a stale snapshot when current state is actually needed.
- Producer must clearly define which snapshot is committed and when it was captured.

Snapshots fit when consumers need the fact at the moment the event occurred, such as the locked-in price when an order was confirmed. If a consumer needs the current price, a snapshot may not be the right source.

### 4.3. Combining IDs and Snapshots

In many systems, a strong choice is carrying an ID alongside a minimal set of snapshot fields. The ID supports tracing or fetching details when needed; the snapshot supplies key data so consumers handle historical events accurately.

For instance, an order confirmation event can carry `orderId`, `confirmedAt`, `currency`, and `totalAtConfirmation`. Consumers do not need to call the producer just to learn the confirmed total, yet they can still query details if authorized and needed.

Do not stuff all data into an event just because an ID is present. Every field needs a reason tied to consumer responsibilities or published traceability needs.

## 5. Events Are Facts at Occurrence Time, Not Copies of Current State

An event typically represents an occurrence in the past. Temporal semantics must be clear so consumers do not confuse values at emission time with current values.

For example, `OrderConfirmed` may carry:

- `totalAtConfirmation`: the total locked in when the order was confirmed.
- `confirmedAt`: confirmation timestamp.
- `customerReference`: customer identifier in the producer system.

If the customer later changes their name or the order is adjusted through another workflow, the older event still reflects the fact that happened. A historical revenue analytics consumer should not query the current total and overwrite the confirmed value.

Conversely, a consumer sending a delivery reminder might need the current address under customer update policies. In that case, it can use the ID to retrieve the latest information from the appropriate capability. Clearly determine whether the business requires a historical snapshot or current state.

Avoid ambiguous field names like `total`, `date`, or `status` if they could be interpreted relative to multiple points in time. Names like `totalAtConfirmation`, `occurredAt`, and `statusAtDispatch` clarify semantics where needed.

## 6. Do Not Expose the Producer's Internal Structure

Public payloads should describe business language or capabilities consumers need, rather than directly mirroring storage structure.

### 6.1. Avoid Serializing Entire Aggregates

A seemingly convenient approach:

~~~ts
await eventBus.publish({
  type: "OrderConfirmed",
  payload: order
});
~~~

This can expose:

- Private properties or attributes meant solely for internal logic.
- Entity relationships and deeply nested object graphs.
- ORM fields, navigation properties, or database metadata.
- Intermediate states meaningless to consumers.
- Information added to the aggregate in the future without event-contract review.

Directly serializing aggregates also causes the message schema to shift with every model refactor. An internal change like renaming `customer` to `buyerProfile` can break consumers even though the business behavior did not change.

### 6.2. Create Dedicated Integration Events

Define a purposeful message type:

~~~ts
type OrderConfirmedIntegrationEvent = {
  eventId: string;
  eventType: "sales.order-confirmed";
  schemaVersion: 1;
  occurredAt: string;
  orderId: string;
  totalAtConfirmation: {
    minorUnits: string;
    currency: string;
  };
};

function toIntegrationEvent(
  order: Order,
  eventId: string,
  occurredAt: Date,
): OrderConfirmedIntegrationEvent {
  return {
    eventId,
    eventType: "sales.order-confirmed",
    schemaVersion: 1,
    occurredAt: occurredAt.toISOString(),
    orderId: order.id,
    totalAtConfirmation: {
      minorUnits: order.total.minorUnits.toString(),
      currency: order.total.currency,
    },
  };
}
~~~

The mapper is where published fields are explicitly chosen. When the aggregate changes, the team only updates the mapper if the integration event's meaning remains intact.

### 6.3. Avoid Exposing Table Names and Storage Relations

Fields like `orders_v2_row_id`, `customer_fk`, `payment_join_key`, or `is_deleted_flag` reflect storage schemas. Consumers should not need to know them to perform business logic.

Use meaningful identifiers and terms in the contract, such as `orderId`, `customerReference`, `cancelledAt`. If the database changes, the producer can preserve the message contract.

## 7. Limiting Personal Data and Sensitive Data

Events can be stored in brokers, logs, traces, dead-letter queues, analytics systems, and consumer copies. A field included in a payload may persist across many locations and outlive the original record's lifecycle.

Before publishing data, ask:

- Which consumer genuinely needs this field?
- Can the processing purpose be achieved using an ID or de-identified data?
- Does the data include personal info, authentication secrets, payment details, or restricted internal data?
- Are consumers and intermediaries authorized to receive, store, and process that data?
- Are retention periods, deletion, encryption, and auditing defined?
- When data must be deleted or corrected, how are copies in event stores and consumer systems handled?

### 7.1. Avoid Putting Secrets in Events

Never include passwords, access tokens, refresh tokens, API keys, session secrets, or payment credentials in messages. If a consumer must act on a protected resource, pass a controlled reference and let the consumer obtain authorization via its own authentication mechanism.

### 7.2. Share PII Only with a Clear Purpose

Email addresses, phone numbers, home addresses, and full names are personally identifiable data. One consumer might need an email to send a notification, whereas an analytics consumer might only need a pseudonymized customer ID or a segment classification.

Do not publish a single event containing all PII and rely on each consumer to ignore unneeded fields. Once data passes through brokers and logs, revoking copies is much harder.

### 7.3. Separate Access Rights from Message Visibility

Receiving an event does not automatically authorize a consumer to access all data referenced by that event. Follow-up query APIs must enforce authentication and authorization by tenant, purpose, and role. Hard-to-guess IDs do not replace access control.

### 7.4. Minimize Data and Limit Retention

If a consumer only needs a result like `isEligible`, there is no need to publish all inputs used to compute eligibility. If only regional analytics are required, use a region code or geographic bucket rather than a detailed street address.

Minimizing event data reduces blast radius if logs or copies are accessed improperly, while keeping consumers from inadvertently coupling to private details.

## 8. Event Schemas Need Controlled Evolution

Integration events can be consumed by multiple consumers running different deployed versions. Producers and consumers do not necessarily deploy at the same time. Therefore, schema changes need a compatibility policy.

### 8.1. Generally More Compatible Changes

- Adding an optional field that older consumers can ignore.
- Adding a new event type that unsubscribed consumers are unaffected by.
- Adding metadata that does not alter the meaning of existing fields.
- Extending an enum only when consumers are designed to handle unknown values.

Even adding a field requires checking whether serializers, schema registries, and consumers reject unrecognized fields.

### 8.2. Changes That Risk Breaking the Contract

- Deleting or renaming a required field.
- Changing data types or units.
- Changing field semantics while keeping the same name.
- Switching from snapshot to ID-only without guaranteeing an equivalent query API.
- Changing time zone, rounding rules, or null semantics.
- Adding an enum value when older consumers assume a closed set.

If an incompatible change is required, consider a new version or new event type, a consumer migration plan, and a support window for the older version.

### 8.3. Optional Fields Must Have Clear Meaning

Optional fields should not be used to mask semantic changes. If `shippingAddress` can be absent because an order does not yet require shipping, document that clearly. If a field is absent because the producer stopped supplying the data, that is a different contract change.

Distinguish:

- Field omitted: producer did not provide it or the schema does not require it.
- `null`: producer confirms there is no value under the defined semantics.
- Empty string or `0`: a concrete value, not automatically equivalent to missing or null.

## 9. Metadata Aids Consumer Processing and Tracing

Beyond business data, events often need metadata for identification, ordering, and tracing. Metadata should also be limited to fields with clear purposes.

Commonly useful fields:

| Field | Purpose |
| --- | --- |
| eventId | Unique identifier for deduplication and tracing. |
| eventType | Distinguishes event category with a stable name. |
| schemaVersion | Identifies the schema or contract version. |
| occurredAt | Timestamp when the business event occurred. |
| publishedAt | Timestamp when the producer emitted the message if different from occurrence time. |
| correlationId | Links steps belonging to the same workflow. |
| causationId | Indicates the command or event that directly led to this event. |
| aggregateId | Aggregate identifier when consumers need correlation or partitioning. |

Do not stuff full request headers, access tokens, stack traces, or context objects into metadata. Trace context should be propagated through appropriate observability mechanisms with secrets stripped.

`occurredAt` and `publishedAt` are not the same. An event may occur when a transaction commits yet only be published when an outbox worker processes it. Consumers must know which timestamp serves business logic and which serves latency measurement.

## 10. Payload Size and Performance

Large payloads increase serialization, network transmission, storage, replication, and reprocessing costs. If events carry large documents, images, or full detail lists, brokers can hit message size limits or suffer higher latency.

Approaches:

- Include only necessary data in the payload.
- For large content, store it in object storage and emit a controlled reference.
- Split messages along appropriate business units if consumers can process parts independently.
- Avoid repeating large immutable data across every event when a suitable lookup capability exists.
- Set size limits and measure real payload sizes in production.

If using a reference to a file or object, the contract must specify availability window, access permissions, checksum/version, and behavior if the object no longer exists. References without a clear lifecycle merely turn a large-payload problem into future data-access errors.

## 11. Ordering, Completeness, and Emission Timing

A payload with sufficient fields can still be insufficient for consumers to process accurately if emitted at the wrong time or lacking ordering guarantees.

### 11.1. Emit After Business Commit

If an event declares `OrderConfirmed`, consumers generally expect the order to already be in confirmed state per contract. Emitting before transaction commit can cause consumers to query missing data or receive an event for an operation that ultimately rolled back.

A transactional outbox is commonly used to persist the business change and event record in the same transaction. A worker publishes messages after commit. Consumers still need idempotency because redeliveries can occur.

### 11.2. Do Not Assume Global Broker Ordering

A broker may guarantee ordering only within a partition or by key. If per-order ordering matters, use `orderId` as the partition/ordering key per platform capabilities and design consumers to tolerate late or duplicate messages.

### 11.3. Payloads Must Allow Independent Interpretation

If an event only carries `status = "3"`, consumers have to know what code `3` means and whether it changes across versions. Use event types and statuses with clear semantics. If statuses depend on an internal lookup table, translate them into public terms at the mapper.

## 12. Design Scenario: Order Confirmed

An order may contain dozens of internal fields. Three consumers need different data:

- Notification sends a confirmation email.
- Fulfillment creates a picking request.
- Analytics records revenue at confirmation time.

Define the contract step by step:

1. **What happened?** The order was confirmed, not merely updated in a status column.
2. **Which consumers need to know?** Notification, Fulfillment, and Analytics each have distinct responsibilities.
3. **What shared data is sufficient?** `eventId`, `orderId`, `occurredAt`, `currency`, and total amount at confirmation time.
4. **What specific data is additionally needed?** Fulfillment may need shipping address and line items; Notification may need contact info if no suitable query capability exists.
5. **What data stays private?** Payment tokens, fraud scores, staff notes, internal database IDs, and operation history.
6. **Snapshot or ID?** Total at confirmation time needs a snapshot for Analytics; current contact info can be queried under Notification's permissions.
7. **When to emit?** After the confirmed state is committed.
8. **How are duplicates handled?** Consumers use `eventId` or a business key to avoid duplicate emails or fulfillment orders.
9. **How does schema evolve?** New fields are added compatibly; unit or semantic changes require a new version and consumer migration plan.

A single payload does not have to contain every field for all three consumers. You can emit a core event and a fulfillment-specific event if delivery data has separate access controls or lifecycles. Base this decision on consumer count, reusability, and schema management cost.

## 13. Testing Event Contracts

Event contracts should be tested across producer, mapper, and consumer.

### 13.1. Producer Contract Tests

Verify:

- Event type and schema version are correct.
- Required fields are always present with correct data types.
- Snapshot values accurately reflect the business moment.
- No internal fields or unauthorized sensitive data are emitted.
- Events are emitted only after committed preconditions hold.

### 13.2. Consumer Contract Tests

Test consumers with valid payloads, minimal payloads, and missing optional fields. Verify consumers do not rely on uncontracted fields or assume an enum contains only currently known values if the schema allows extension.

### 13.3. Schema Compatibility Tests

Test new schemas against older consumers or fixtures from released versions. Verify required fields, data types, nullability, and semantics have not silently changed.

### 13.4. Privacy Assertions

You can use an allowlist of publishable fields or assert that sensitive fields never appear. These tests help catch new aggregate fields accidentally serialized into events.

### 13.5. Integration Tests

Test actual serialization, broker, outbox, retries, dead-letter handling, and authorization when consumers query additional data. Mapper unit tests alone cannot prove the full messaging flow works properly.

## 14. Process for Selecting Event Payloads

When designing a new event, follow this sequence:

1. **Identify the business fact:** what happened and at what point in time?
2. **List consumers:** what will each consumer do with the event?
3. **Determine minimal data:** which fields are required to complete contracted actions?
4. **Choose ID or snapshot:** does the consumer need current state or the fact at event time?
5. **Separate internal models:** create a dedicated integration event rather than directly serializing aggregates or entities.
6. **Audit sensitive data:** remove unneeded fields, secrets, and PII without clear justification.
7. **Define metadata:** event ID, type, version, timestamp, and correlation if needed.
8. **Define semantics:** ordering, delivery, duplicates, retries, consistency, and commit timing.
9. **Plan schema evolution:** define compatible changes and how breaking changes are versioned.
10. **Test contracts:** producer, mapper, consumer, privacy, and integration.
11. **Measure size and frequency:** verify broker limits, storage cost, and latency.

## 15. Common Mistakes

**Serializing entire aggregates.** Consumers receive more data than needed and couple to domain structure. Create dedicated integration events with intentional fields.

**Sending only IDs in all cases.** Consumers may have to call back repeatedly or lose the ability to reproduce historical facts. Choose snapshots for data that must reflect event time.

**Putting all data into events to avoid queries.** Payloads bloat, privacy risk grows, and consumers couple to unneeded fields. Add fields only when there is a clear consumer and purpose.

**Using internal data types or enums.** Consumers must understand how the producer stores state. Translate to public terms in the mapper.

**Changing semantics while keeping field names.** Older consumers still parse successfully yet misprocess data. Use a new version or event type for incompatible changes.

**Publishing events before transaction commit.** Consumers may observe an event that does not exist in final durable state. Use an outbox or equivalent commit-time safeguard.

**Including PII and secrets out of convenience.** Brokers, logs, and dead-letter queues create extra copies. Minimize data and use controlled queries when needed.

**Assuming events are delivered only once.** Retries and redeliveries can create duplicates. Identify events and design idempotent consumers.

**Not testing schemas against older consumers.** Small changes can break independently deployed consumers. Use contract tests and compatibility checks.

## 16. Review Checklist

- Does the event clearly describe the business fact and occurrence time?
- Have all consumers and their respective actions been listed?
- Does each payload field serve a concrete purpose for at least one consumer or valid traceability need?
- Does the payload avoid containing aggregates, ORM entities, or internal database fields?
- Do consumers need a historical snapshot or current state?
- If only IDs are sent, do follow-up query APIs have clear authorization, consistency, and lifecycles?
- Have PII, secrets, and restricted data been removed or justified with clear sharing rules?
- Do event type, schema version, event ID, and timestamp have stable semantics?
- Are ordering, duplicates, retries, and commit timing defined?
- Do schema changes have compatibility and versioning policies?
- Do producer, mapper, and consumer have appropriate contract tests?
- Are payload size and retention periods controlled?

An event payload is a public contract between producer and consumer. Selecting the right data lets consumers handle events independently and accurately while leaving producers free to change internal models. Start from consumer responsibilities, decide clearly between IDs and snapshots, map at boundaries, and strip unnecessary data. When schemas, timing, access controls, and evolvability are clear, events enable collaboration without turning the producer's entire internals into a public API.
