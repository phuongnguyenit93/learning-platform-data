# Choosing Business Messages Instead of Copying Entire Internal Data

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Asynchronous Communication

## 1. The Problem: What Should One Service Announce to Another?

In a microservices system, business capabilities typically own their own data and rules. When an important state changes, other capabilities may need to react: send notifications when an order is placed, issue an invoice when payment completes, refresh a search index when a product updates.

One asynchronous communication approach is emitting messages through a broker or event system. However, how **message contents** are designed determines the degree of coupling between services.

For instance, `OrderService` just confirmed an order. There are two ways to publish a message:

- **Copying internal data:** dumping the entire order object, all line items, customer records, addresses, database layout, technical state, and nested relationships onto the broker.
- **Expressing a business event:** announcing that a specific order was confirmed, accompanied by identifiers, timestamp, contract version, and only the public attributes genuinely needed by recipients.

The first approach looks convenient because consumers immediately get lots of data, yet quickly turns events into **direct mirrors of the storage model**. Whenever `OrderService` changes entities, schemas, or representations, unrelated consumers can break. This increases coupling, exposes sensitive data, bloats messages, and erodes ownership boundaries.

The second approach centers on the question: **what business-meaningful event occurred?** Consumers subscribe to that event and decide their own reactions within the capabilities they own.

Equally important is avoiding the extreme of "events must only ever carry an ID." Overly sparse events force every consumer to call back synchronously to the source, creating **event-triggered API chattiness**. Good design balances business meaning, stability, security, data freshness, and practical consumption needs.

## 2. Distinguishing Internal Data, Public Contracts, and Business Messages

These three structures may contain similar-looking fields while serving distinct responsibilities.

| Artifact | Purpose | Who Owns It? | Should It Be Sent Verbatim Over the Broker? |
| --- | --- | --- | --- |
| Database schema/entity | Internal persistence and business processing | Service owning the data | Usually no |
| Internal DTO/view | Passing data across internal service layers | Internal service | Not by default |
| Integration event | Announcing a business fact externally | Producer owns contract; consumers depend on published contract | Yes, once explicitly designed |
| Command message | Requesting a party to perform an action | Caller and receiver share an explicit contract | Yes, if async channel fits |
| Read projection | Data copy optimized for reading | Consumer or team assigned projection ownership | Can be updated from integration events |

**An entity is an implementation model**—it can contain foreign keys, technical flags, temporary fields, cache hints, or values never meant for exposure. **An integration event is an inter-system contract**, designed to evolve independently.

Refactors like splitting `orders` into `orders` and `order_items`, renaming Java properties, or adding cache keys should not automatically force the `OrderConfirmed` event to change.

## 3. Domain Events, Integration Events, and Commands

### 3.1. Domain Event: What Happened Inside a Bounded Context

A domain event is named in the past tense and expresses a fact in the ubiquitous business language, such as:

- `OrderConfirmed`
- `PaymentAuthorized`
- `InventoryReservationExpired`
- `CustomerAddressVerified`

Domain events can be used **internally** within the same bounded context to coordinate behavior. Not every internal domain event needs publishing to a broker. Many fine-grained events reflect internal implementation mechanics and hold no value as cross-system contracts.

### 3.2. Integration Event: A Fact Published Across Boundaries

An integration event represents an occurrence meaningful to external systems. It carries its own schema, semantics, compatibility policy, and operational guarantees.

For instance, `OrderService` might process multiple small domain events inside one transaction yet publish only `OrderConfirmed` once the confirmation invariant is secured. Consumers do not need to know how many internal steps `OrderService` ran to reach that state.

A domain event can be mapped into an integration event; avoid automatically serializing every internal domain event as a public contract.

### 3.3. Command: Requesting a Capability to Perform Work

For example, `GenerateInvoiceForOrder` is an execution request, not an announcement that "an invoice was created." A command can travel over a queue for background execution, yet requires a clear **responsible recipient**, intake acknowledgment, and status reporting.

Comparison:

| Statement | Message Kind | Who Decides the Action? |
| --- | --- | --- |
| "Order 8042 was confirmed" | Event `OrderConfirmed` | Each consumer decides its reaction |
| "Please issue an invoice for order 8042" | Command `IssueInvoice` | `InvoiceService` is responsible for handling |
| "Invoice INV-33 was issued" | Event `InvoiceIssued` | Interested consumers are notified |
| "Return status of invoice 8042" | Query | Data holder returns result |

Naming a message "event" does not magically turn a command into an event. If the producer must know every consumer and instruct what they do, the model still carries command coupling.

## 4. Example: Do Not Publish the Raw `OrderEntity` Object

Suppose `OrderService`'s storage structure holds order info, payment state, addresses, processing history, foreign keys, update timestamps, and technical metadata.

### 4.1. Message Risking Exposure of Internal Models

Illustrative example **not to use as a stable integration contract**:

```json
{
  "type": "OrderEntityUpdated",
  "order": {
    "databaseId": 8042,
    "entityVersion": 13,
    "internalStatusCode": 7,
    "customer": {
      "customerId": 921,
      "email": "customer@example.test",
      "phone": "0000000000",
      "internalRiskScore": 0.81
    },
    "payment": {
      "providerMetadata": {"rawResponse": "..."},
      "internalRetryCounter": 3
    },
    "items": [
      {
        "productId": "SKU-17",
        "dbRowId": 1928,
        "warehouseJoinKey": 823,
        "costBasis": 18.4
      }
    ],
    "hibernateMetadata": "...",
    "lastModifiedByJob": "worker-7"
  }
}
```

This example mixes business facts, sensitive data, and implementation details. Consumers must guess what `internalStatusCode=7` means, might couple to `dbRowId`, or accidentally store `internalRiskScore` without authorization. Changing ORMs, adding columns, splitting tables, or changing enums causes cascading failures.

Fields like risk scores, partner metadata, and addresses also create over-privileged access risks. Do not broadcast them to every consumer merely because they happen to sit on the entity.

### 4.2. Message Explicitly Stating the Business Fact

A public integration event might look like:

```json
{
  "eventId": "e7d7b8bf-cc55-4cb4-bfad-6b0c8a6978ef",
  "eventType": "order.confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-11T09:15:00Z",
  "producer": "ordering",
  "correlationId": "checkout-8042",
  "aggregateId": "order-8042",
  "aggregateVersion": 13,
  "data": {
    "orderId": "order-8042",
    "confirmedAt": "2026-11-11T09:15:00Z",
    "salesChannel": "WEB"
  }
}
```

Values are illustrative. Field meanings must be documented in the contract. `aggregateVersion` helps detect stale or reordered events per aggregate, though only when the producer maintains a well-defined monotonic version.

Key differences:

- `eventType` states a **business fact that happened**, instead of "entity changed."
- `orderId` is a **stable business identifier**, independent of internal join keys.
- `confirmedAt` defines when the event took effect per convention.
- `schemaVersion` governs contract evolution.
- `eventId` provides a deduplication key for consumers.
- `correlationId` links the event to a journey without putting sensitive data into logs.

This exact event does not fit every use case. If consumers need currency or total **at confirmation time**, publishing an approved business-contract field makes sense. There is no reason to force every consumer into synchronous API calls just to fetch one small, stable, safe attribute.

## 5. Payload Design: Meaningful Minimum, Not Absolute Minimum

A useful rule:

> Publish only what external parties genuinely need to understand or react to the event, at a level of stability the producer commits to maintaining as a contract.

A field-selection approach:

1. **Start from the event name:** What happened, when, and to which business entity?
2. **List expected consumers:** Notification, Analytics, Shipping, Loyalty, etc., and each party's reaction.
3. **Mark mandatory data:** identifiers, timestamps, meaningful business values, fields distinguishing one event from another.
4. **Classify sensitive fields:** does it contain PII, payment data, secrets, or access-restricted info?
5. **Assess stability:** does a field depend on DB structure, internal enum ordinals, or implementation algorithms?
6. **Assess freshness:** do consumers need a point-in-time snapshot or current data at processing time?
7. **Define evolution:** are optional additions compatible; who breaks if fields are removed or redefined?
8. **Finalize failure and dedup policies:** which consumers may receive duplicates, late events, or replay history?

### 5.1. Commonly Useful Field Groups

| Group | Examples | Why Needed |
| --- | --- | --- |
| Message identity | `eventId`, `eventType` | Routing, identification, deduplication |
| Contract version | `schemaVersion` | Deserialization and schema evolution |
| Timestamps | `occurredAt` | Knowing when the fact happened |
| Business identifiers | `orderId`, `paymentId` | Correlating the right entity |
| Causality | `correlationId`, `causationId` | Tracing processing journeys |
| Per-entity ordering | `aggregateVersion`, sequence | Detecting stale/reordered events when supported |
| Published business values | `currency`, `confirmedTotal` | Consumers needing valid point-in-time snapshots |
| Source | `producer` | Observability, ownership, contracts |

Not every event requires every field. Systems may place metadata in broker headers instead of the body. What matters is agreeing on meaning and access between producer and consumers.

### 5.2. Fields Usually Excluded from Public Events

- Surrogate primary/foreign keys, join keys, table names, ORM proxies, and navigation properties.
- Stack traces, retry counters, maintenance flags, cache values, and internal debug info.
- Tokens, secrets, sensitive PII, card data, or risk scores consumers lack authority to see.
- Deep nested object graphs included solely because entity serialization was easy.
- Numeric enums whose meaning exists only in producer source code.

A field sharing a name with internal data is **not automatically wrong**. What matters is whether it holds stable business meaning intentionally approved for the contract rather than leaking accidentally from persistence structures.

## 6. Event Notification vs. Event-Carried State Transfer

Two common patterns exist for carrying information in events. Both are valid when matched to requirements.

### 6.1. Event Notification: Announcing a Change

Example:

```json
{
  "eventType": "product.price-changed",
  "data": {
    "productId": "sku-17",
    "priceVersion": 41
  }
}
```

Consumers learn the price changed, then decide whether to fetch fresh data from the owning source.

**Pros:** tiny payloads; producer avoids guessing every read need. **Trade-off:** consumers may need callbacks; if thousands of events arrive together or the source API goes down, systems risk N+1 calls, thundering herds, and runtime coupling.

### 6.2. Event-Carried State Transfer: Carrying Approved Published State

Example:

```json
{
  "eventType": "product.price-changed",
  "data": {
    "productId": "sku-17",
    "priceVersion": 41,
    "newPrice": {
      "amount": "249000",
      "currency": "VND"
    },
    "effectiveAt": "2026-11-11T09:00:00Z"
  }
}
```

Consumers update read models without calling back to the producer per event. However, price and effective-time fields become a **stable contract**; producers must manage authorization, regional/customer scoping, future-dated prices, and currencies.

**Do not equate state transfer with serializing entire entities.** State transfer is deliberately curated for state distribution, with an explicit public schema and scope.

### 6.3. Choosing by Requirement

| Question | Notification Often Fits | Selective State Transfer Often Fits |
| --- | --- | --- |
| Consumers need little data and low event volume? | Yes | Not necessarily needed |
| Consumers maintain local read projections? | Possible, but requires callbacks | Usually more convenient |
| Can the source handle read spikes triggered by events? | Must evaluate | Reduces callback read load |
| Sensitive data with varied access levels? | Small payloads help | Must strictly control distribution scope |
| Consumers need exact snapshot at event time? | Querying current state may miss it | Versioned snapshot fits well |
| Producer wants minimal public data contracts? | Fewer fields overall | More fields must stay stable |

These two options are not mutually exclusive. Emit business events with essential attributes while offering query APIs for specialized needs or access-restricted fields.

## 7. What Are Consumers Allowed to Know, and Who Owns the Truth?

Suppose capabilities have clear boundaries:

    Ordering    : order confirmation, order lifecycle
    Payment     : transactions, payment status
    Inventory   : stock levels, reservations
    Notification: sending alerts
    Analytics   : metrics and reporting

Ordering should not broadcast an entire `PaymentEntity` merely because Ordering's database caches a payment snapshot. Payment is the authoritative owner of payment state. When Ordering emits `OrderConfirmed`, it commits only to the meaning of "order confirmed" within its own bounded context.

For instance, an Analytics consumer receiving `OrderConfirmed` must not assume "payment captured successfully" unless the `OrderConfirmed` contract explicitly guarantees that. If revenue is recognized only after payment capture, Analytics may need `PaymentCaptured` or a dedicated business event reflecting revenue recognition.

**Business language matters more than field names.** Two services can both use the word "status" with different definitions. A good contract states both what triggers an event and what the event does not guarantee.

### 7.1. Avoid Sharing Internal Enums

A service might define:

    enum InternalOrderState {
        CREATED, WAITING_FOR_PAYMENT, RESERVED, CONFIRMED, ARCHIVED
    }

If messages emit numeric enum ordinals (`0, 1, 2...`), reordering the enum breaks consumers. Instead, publish explicit events like `OrderConfirmed`, or documented public string states when genuinely needed, paired with compatibility rules.

### 7.2. Do Not Use Events to Bypass Data Ownership

If a consumer stores a copy from events and treats it as authoritative for **strong-consistency decisions**, stale events lead to wrong decisions. For example, Inventory must not approve reservations based on Analytics' delayed stock projection.

Projections are derived data with different freshness and accountability from authoritative state. For critical decisions, define explicitly when projections are permitted versus when the invariant-owning service must decide.

## 8. Running Example: Order Confirmation and Notifications

Consider the checkout completion flow:

1. Ordering checks order-creation preconditions and persists appropriate state.
2. Once the order is genuinely confirmed, Ordering creates integration event `OrderConfirmed`.
3. Notification reads the event and sends alerts.
4. Analytics reads the event to count confirmed orders.
5. Loyalty may award points per its rules; if eligibility requires captured payment, Loyalty needs the corresponding Payment event or an explicitly modeled workflow.

### 8.1. Sufficient Public Payload

```json
{
  "eventId": "7fd05b23-881b-4193-9882-3a10ae3f8723",
  "eventType": "order.confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-11T10:05:00Z",
  "producer": "ordering",
  "aggregateId": "ord-1205",
  "data": {
    "orderId": "ord-1205",
    "customerRef": "cust-381",
    "confirmedAt": "2026-11-11T10:05:00Z",
    "salesChannel": "WEB",
    "currency": "VND",
    "confirmedTotal": "385000"
  }
}
```

In this example, `confirmedTotal` is the amount at confirmation time as defined by Ordering. Field names and monetary conventions must be documented: major vs. minor units or string decimals; whether taxes/shipping are included; and whether it represents captured funds or not.

If Notification needs an email address, it can resolve `customerRef` via an authorized contact service, or use an access-controlled channel for approved data. Broadcasting emails and phone numbers to every consumer should not be the default.

### 8.2. Independent Reactions

    Ordering
       |
       | OrderConfirmed
       v
    Message broker
       |----------------> Notification
       |----------------> Analytics
       '----------------> Reporting projection

Each consumer deploys independently. If Notification goes down temporarily, durably retained events per broker config can process once it recovers. However, this holds only within explicitly defined retention, delivery semantics, and limits; never assume brokers store messages forever.

### 8.3. Separate Business Data from Orchestration Metadata

Events can include `eventId`, `correlationId`, `occurredAt`, and schema metadata for operations. Do not pack thread IDs, producer class names, stack traces, connection strings, or job retry counters into public payloads.

For tracing, `correlationId` can ride in message headers alongside standard trace context. Consumers should open processing spans and propagate context onward while keeping secrets out of observability metadata.

## 9. Designing Event Schemas as Long-Lived APIs

Broker messages are **asynchronous APIs**. Consumers may run older versions while producers emit newer ones; stored events may be replayed days or months later.

Therefore, event schemas must be governed like public API contracts.

### 9.1. Compatible Evolution

Changes stay more compatible when you:

- Add optional fields with clear defaults and meanings.
- Preserve existing field names and semantics.
- Avoid surprising data-type changes.
- Avoid removing public enum values while older consumers depend on them.
- Maintain readability of prior versions during transition windows.
- Write schema and contract tests catching consumer-breaking changes.

Changing `orderId` from a string to an object, reusing `OrderConfirmed` to mean "order draft created," or deleting required fields are breaking changes.

### 9.2. Deliberate Versioning

Use envelope versions, schema registry subjects, or new event names per platform strategy—for instance `order.confirmed` v1 and v2. Decide:

- Will producers emit one or dual versions during migration?
- Which consumers can upgrade independently?
- How will previously stored history replay?
- If a new event drops old attributes, can older consumers still run?
- When can the old version retire?

Not every structural addition needs `OrderConfirmedV2`; yet changing business meaning often warrants **a new event**, rather than silently mutating an existing event's contract.

### 9.3. Schema Registries Do Not Replace Semantic Contracts

Avro, Protobuf, JSON Schema, or schema registries enforce types and structural compatibility. They do not answer "Does Confirmed imply payment captured?" or "Does Total include refunds?" Document those business rules separately with concrete examples.

## 10. Ensuring Events Match Committed Changes

A dangerous bug:

    1. Ordering updates the order in DB.
    2. DB commit succeeds.
    3. Publishing OrderConfirmed to broker fails.

Consumers never learn about the confirmed order.

The reverse bug:

    1. Publishing OrderConfirmed to broker succeeds.
    2. DB transaction fails/rolls back.

Consumers act on a fact that was never officially persisted.

**Transactional outbox** is a standard solution when DB and broker do not share a distributed transaction:

    DB Transaction:
      UPDATE orders SET status = 'CONFIRMED' WHERE ...
      INSERT INTO outbox(event_id, event_type, payload, created_at)
      COMMIT

    Outbox publisher:
      read unpublished outbox rows
      publish to broker
      record publish progress
      retry safely when necessary

State updates and outbox writes happen in **the same DB transaction**. A separate publisher forwards events to the broker. Understand that outbox typically achieves **at-least-once delivery**: if publishing succeeds yet progress recording fails, the event may republish. Consumers must therefore handle duplicates safely.

CDC can stream outbox rows to the broker. **Raw CDC on business tables does not automatically produce domain events**: column/row mutations do not necessarily carry clean business intent. The outbox pattern stays valuable because the producer explicitly writes well-defined integration events.

## 11. Handling Duplicate, Late, and Out-of-Order Messages

Asynchronous messaging faces redeliveries, consumer restarts, network partitions, and partition shifts.

### 11.1. Idempotent Consumers

Consumers should use `eventId` or business idempotency keys to avoid repeating side effects. Simple pattern:

    BEGIN TRANSACTION
      IF eventId already in processed_messages:
          COMMIT; ACK
          return

      apply consumer data updates
      INSERT processed_messages(eventId)
    COMMIT
    ACK

Here, the dedup record and database mutation share **one transaction**. For external side effects like emails or payments, this DB transaction cannot span the outside call. Enforce external idempotency keys, state tracking, or reconciliation.

Consumers must define whether processing an event creates once, updates by version, or records repeatable facts. `eventId` identifies a single publication, whereas business keys identify distinct business operations.

### 11.2. Late or Out-of-Order Events

For example, `OrderConfirmed` and `OrderCancelled` may arrive out of business order due to partitions, retries, or replays. Mitigations:

- Partition by `orderId` when the broker guarantees per-partition ordering.
- Attach meaningful monotonic `aggregateVersion` so consumers reject stale updates.
- Design projections to re-sync/reconcile with the source on version gaps.
- Enforce state machines guarding valid transitions rather than treating "last message arrived" as truth.

Never assume global ordering across topics or multiple producers. Nor does a larger timestamp always indicate a newer state across every context.

### 11.3. Poison Messages and Incompatible Schemas

If a consumer cannot deserialize a payload or fails validation, infinite retries block partitions/queues. Distinguish transient from permanent errors, enforce dead-letter/quarantine policies, alert, and enable controlled reprocessing. Schema changes breaking consumers must be caught before rollout.

## 12. Security and Privacy in Messages

Brokers can serve many consumers, service accounts, and retention/replay mechanisms. A sensitive field published to a shared topic spreads into logs, DLQs, projections, backups, and analytics environments.

Before adding any field:

1. Which consumers actually need this field for an authorized action?
2. Do topics/queues enforce separate read and write ACLs?
3. Does the message contain PII, tokens, secrets, or payment details?
4. How long is it retained, who can replay it, and do data deletion rules apply?
5. Can it be replaced by a business ID, pseudonymous ID, or access-controlled reference?
6. Should public events be separated from restricted messages meant only for higher-privilege consumers?

**Example:** Notification needs an email address to send messages, whereas Analytics does not need emails to count orders. Rather than putting emails on a shared `OrderConfirmed` topic, Notification can look up contacts via an authorized API or receive a restricted data-governed message. Fetching at processing time might see a newer address than order time; choose based on business rules and privacy policy.

Never dump raw PII payloads into logs/traces for debugging. Logs may record authorized `eventId`, `eventType`, `orderId`, status, and error codes; redact or restrict sensitive attributes.

## 13. When Is Selective Data Replication Intentional and Right?

Some needs genuinely **require** propagating state rather than just an ID:

- `SearchIndex` needs names, descriptions, and searchable attributes.
- Reporting needs point-in-time transaction snapshots.
- Composite UI read models combine fields from multiple bounded contexts.
- Isolated network zones must keep functioning while sources are temporarily unreachable.

In such cases, design integration events carrying published state or dedicated data products under clear conditions:

- Explicitly designate the **authoritative producer** and define public fields.
- Curate fields for known needs instead of accidentally dumping entire entities.
- Enforce versioning and compatibility rules.
- Include identity, ordering, and projection rebuild strategies.
- Define handling for lost, late, duplicate, and replayed events.
- Enforce access controls and data retention limits.
- Document consistency expectations: typical projection lag and when stale copies must not drive business decisions.

**Trade-off:** richer payloads cut direct callbacks yet widen contract surface area and replicated data. Leaner payloads minimize schema exposure yet raise runtime coupling when consumers constantly call back. Pick the payload level using domain rules and real metrics.

## 14. Notable Anti-Patterns

### 14.1. Serializing Whole Entities as Events

For example, `objectMapper.writeValueAsString(orderJpaEntity)` and publishing it. This couples consumers to ORM internals, lazy/eager relations, database tables, and unreviewed field edits.

**Improvement:** map entity/domain state to an independent integration-event DTO backed by schemas, docs, and contract tests.

### 14.2. Emitting `EntityUpdated` for Every Change

Generic events like `OrderUpdated` with `oldValue/newValue` fail to state what meaningful business action occurred. Consumers end up guessing intent by diffing before/after states, leaking domain logic everywhere.

**Improvement:** emit meaningful facts like `OrderConfirmed` and `OrderCancelled` corresponding to real domain events. For technical synchronization like CDC/search, use a dedicated data-change feed with explicit contracts and scope.

### 14.3. Designing Events Around a Single Consumer

For example, `OrderEmailPayloadReady` carrying full HTML and templates from Ordering for Notification to send. Ordering knows far too much about Notification's presentation layer. If it is an **explicitly owned command**, define it as a command; if a business event, describe what occurred and let consumers own their reactions.

### 14.4. Forcing Every Consumer to Fetch Everything

Events carry only `orderId`, causing every consumer to call Ordering immediately for 50 fields and extra queries. Schema coupling turns into runtime dependency, causing fan-out storms and undermining async benefits.

**Improvement:** publish a stable, safe set of fields covering primary reactions, or provide dedicated read models/feeds for synchronization.

### 14.5. Misleading Event Names

`PaymentSucceeded` is valid only when "succeeded" is strictly defined. If the producer merely sent a request to a partner, name it `PaymentRequested` or `PaymentAuthorizationStarted` per domain language. Consumers must never ship goods or book revenue based on ambiguous event names.

### 14.6. Unversioned JSON Because "The Broker Stores Messages"

Brokers store bytes without guaranteeing new consumers parse old formats. Schemas need evolution and replay strategies. Even with a schema registry, semantic rules must be governed separately.

## 15. Process for Designing an Integration Event

A design session can follow these steps:

**Step 1 — State the business fact.** Write one concise domain sentence: "An order is confirmed after satisfying conditions X." Specify triggers and invariants.

**Step 2 — Identify the authoritative producer.** Which service owns that truth and has authority to publish it? Avoid intermediaries emitting states they only inferred.

**Step 3 — List consumers and expected reactions.** Notification sends email, Analytics updates metrics, Loyalty evaluates points. Never add fields "just in case someone needs them."

**Step 4 — Choose semantics and payload.** Past-tense event name, stable business IDs, timestamps, and attributes needed to react. Separate snapshots from mutable current data.

**Step 5 — Define the event envelope.** Event ID, type, schema version, producer, correlation/causation IDs, and ordering fields when needed.

**Step 6 — Classify data.** Strip implementation details, secrets, and unnecessary PII. If restricted data is mandatory, isolate topics/permissions or use dedicated lookup channels.

**Step 7 — Lock down failure contracts.** Messages can duplicate, arrive late, or fail; producers/consumers need matching outbox, idempotency, retries, DLQs, and reconciliation.

**Step 8 — Plan schema evolution.** Document optional additions, deprecations, v1/v2 transitions, and replay handling.

**Step 9 — Measure live operations.** Track publish lag, consumer lag, DLQ rates, duplicates, unparseable events, callback API calls, broker load, and projection convergence delay.

**Step 10 — Revisit as domains evolve.** When new consumers need substantially different data, consider a new event, separate projection, or query API rather than bloating old events.

## 16. Message Contract Review Checklist

| Question | Expectation |
| --- | --- |
| Does the name express a clear business fact or command? | Free of ORM/DB terminology |
| Does the producer own the published fact? | Clean bounded context boundaries |
| Do consumers know when the event fires? | Triggers and invariants documented |
| Does the payload contain internal implementation fields? | Removed or kept out of public contracts |
| Does it expose PII, secrets, or unnecessary data? | Minimal scope aligned with access rights |
| Are identities and timestamps meaningful? | `eventId`, business IDs, `occurredAt` by convention |
| Is schema compatibility addressed? | Versioning, contract tests, transition windows |
| Is duplicate processing prevented? | Idempotency scoped to side effects |
| Are errors and delays handled? | Retries, DLQs, replay, reconciliation |
| Can projections rebuild accurately? | Snapshots, ordering, versions, staleness understood |
| Is observability built in? | Tracing/correlation, lag, error metrics |
| Is post-event API chattiness avoided? | Payload/projection/query balanced properly |

This checklist guides **design and operations** rather than forcing every field onto every event. `PriceChanged` has a different payload than `OrderConfirmed`, and a one-off command has a different contract than an event replayed for years.

## 17. Case-Study Exercise

A system comprises `OrderService`, `PaymentService`, `ShippingService`, and `NotificationService`. Currently, whenever an order changes state, `OrderService` emits `OrderEntityUpdated` containing the full object graph: order status, shipping address, email, payment info, every line item, retry flags, audit logs, and database foreign keys.

Teams report: every entity refactor breaks consumers; payloads are huge; Notification occasionally sends duplicate emails on redelivery; Shipping reads `paymentStatus` from `OrderService`'s copy and sometimes sees stale values.

Answer:

1. In the current event, which fields are implementation details, which are PII, and which hold genuine business meaning?
2. Which specific business events should replace `OrderEntityUpdated`? What triggers each one?
3. Does Ordering own authoritative payment status? If not, which event from `PaymentService` should be used?
4. How can Notification fetch contact info without broadcasting emails on shared topics?
5. To display order history, should the system rely on checkout-time snapshots, read projections, or live queries?
6. How should `eventId` prevent duplicate emails? If the email provider lacks idempotency, what limitation remains?
7. If a Shipment is created yet `OrderConfirmed` arrives out of order relative to another event, how should projections handle ordering?
8. How can `OrderService` avoid committing a confirmed order while completely losing its outbound event?
9. While old consumers and new producers run simultaneously, what schema evolution plan prevents errors during transition?
10. Which metrics prove the new design reduced coupling without triggering excessive callback API traffic to the producer?

### Design Hints

One possible interaction map:

    Ordering
      |-- OrderConfirmed -----------------> Notification
      |                                  -> Analytics
      |
    Payment
      '-- PaymentCaptured ---------------> Accounting/Reporting
      |
    Shipping
      '-- ShipmentDispatched ------------> Tracking/Notification

Define each event's business contract, correlation via `orderId`, and data access rules upfront. Diagrams merely illustrate responsibility boundaries; actual flows depend on accepted business ordering and payment rules.

## 18. Key Takeaways

1. **Business messages describe what occurred or what is requested**, not serialized internal tables or classes.
2. **Integration events are public contracts** with clear ownership, semantics, schema evolution, versioning, and emission conditions.
3. **Payloads should be sufficient and intentional.** Too many fields leak models and data; too few create API coupling and extra load.
4. **Domain events, integration events, commands, and data-change feeds are distinct.** Choose based on interaction role.
5. **Selective data replication is valid** for projections, analytics, or caches when ownership, consistency, and security are defined.
6. **Brokers do not guarantee business correctness.** Outbox, idempotency, scoped ordering, retries, DLQs, and reconciliation are still needed where appropriate.
7. **Protect service boundaries:** services emit events for truths they own; consumers never infer another domain's truth from incidental fields.
8. **Measure both design and runtime coupling:** do entity refactors still break consumers, are events replayable, and do consumers over-call source APIs?

In microservices, good design is neither broadcasting giant objects nor tiny IDs alone. It is **publishing the right business facts, with the necessary data, through a stable and secure contract** so capabilities evolve independently.