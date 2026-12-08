# Handling Reference Data and Local Copies of External Information

In Domain-Driven Design (DDD), each Bounded Context owns its own model and business rules. A context may need information managed by another context or external system: customer name and status, product descriptions, delivery zones, currencies, tax codes, or shipment statuses. The design question is not merely how to fetch that data, but also **which context holds decision authority, which context only consumes, and how reliably a copy may be used**.

A context can keep reference data or a local copy to serve its own needs. Copies reduce coupling to external response times and availability while letting the context model data in its own internal language. However, a copy does not automatically become an authoritative source of data. If a business rule must make a decision on the latest state, the consuming context must query the owning context or send a command so the owning context executes the decision.

This lesson focuses on data ownership across Bounded Contexts, referencing by identity, local replicas/projections, historical snapshots, synchronization strategies, freshness, handling duplicate or out-of-order events, and policies when external data is unavailable.

## 1. Why Does a Context Need External Data?

A Bounded Context may need a subset of information owned by another context to complete its use cases.

Example in an e-commerce system:

- Sales needs a customer's display name and account status.
- Order needs product descriptions and prices at placement time.
- Shipping needs the delivery address and service zone.
- Billing needs tax IDs and invoicing details.
- Customer Management owns customer profiles and statuses.
- Product Catalog owns product catalog information.
- Inventory owns reservable stock quantities.
- Shipping owns delivery progress.

Not every context needs to load another context's full model. Shipping does not need Customer's full purchase history; Order does not need to know how Product Catalog organizes its internal category tree.

Each context should receive only the data needed for the decisions or experiences it owns.

### Example Ownership Boundaries

| Data | Authoritative Context | Contexts That May Consume |
|---|---|---|
| Customer profile | Customer Management | Sales, Order, Support |
| Product description and classification | Product Catalog | Sales, Order, Search |
| Active selling price | Pricing | Sales, Quotation |
| Stock levels and reservations | Inventory | Order, Fulfillment |
| Address and delivery progress | Shipping | Order, Customer Support |
| Invoices and payment obligations | Billing | Order, Finance |

This table is illustrative. In another system, ownership may be divided differently. What matters is that teams agree on who holds authority to mutate data and who merely uses it.

## 2. Distinguishing Authoritative Sources, References, and Local Copies

Three concepts are often conflated:

- **Authoritative source / System of Record:** the place with authority to decide the official value of data.
- **Reference:** an identity or code pointing to a concept managed by another context.
- **Local copy / Replica / Projection:** a subset of data copied to a consuming context to support local queries or processing.

For example, Customer Management is the authoritative source for account status. Order can keep `CustomerId` to know which customer owns an order. Sales can keep a copy of display name and membership tier for fast search.

Sales keeping a copy of name and tier does not grant Sales authority to change membership tiers. When a customer is upgraded, Customer Management still makes that decision; Sales receives the change and updates its projection.

### Ownership Does Not Transfer with Copies

A common design mistake is assuming that whichever context stores data owns that data. In reality, ownership is determined by business semantics and decision-making responsibility, not by the physical location of a record.

    Customer Management
       owns Customer status
              |
              | publishes changes
              v
       Sales local projection
       - customerId
       - displayName
       - membershipTier
       - sourceVersion

Sales can read its projection to display customer lists. Yet to suspend an account, Sales must send a request to Customer Management. Sales must not update the status column in its local copy and treat that as the official decision.

## 3. Four Types of Data to Distinguish

Not all external data shares the same requirements for freshness and history. It can be grouped as follows.

| Data Type | Example | Typical Usage | Key Requirement |
|---|---|---|---|
| Rarely changing reference data | Countries, units of measure, currency codes | Lookup, structural validation | Stability, versioning |
| External master/profile data | Customer name, product description | Display, search, filtering | Appropriate freshness |
| Decision-critical data | Credit limit, reservable stock | Transaction decisions | Must be confirmed by authoritative source |
| Historical snapshot | Unit price at order time, shipping address at delivery | Reproducing past transactions | Immutable as of recording time |

One field can belong to multiple categories depending on semantics. For example, a customer's current address is profile data; the finalized address on an order is a historical snapshot.

### Reference Data

Reference data typically has a relatively stable curated value set, such as country codes, currencies, units of measure, or standard status codes. It can be loaded on a schedule or packaged by version.

### External Master/Profile Data

This is data owned by another context of which the current context needs a portion—for example, Sales keeping customer display name and membership tier.

### Decision-Critical Data

This is data that directly affects business decisions carrying risk if stale—for example, reservable stock quantity, remaining credit limit, or payment status. Copies may support display or preliminary screening, yet should not decide on behalf of the authoritative source.

### Historical Snapshot

A snapshot stores values accepted at the time a business action occurred. It is not a cache to be refreshed automatically. For example, a placed order must preserve unit price and shipping address from placement time even if catalog prices or profile addresses change later.

## 4. When Is Referencing by ID Enough?

If a context only needs to know which related object is involved, it can store the external Aggregate Root's identity rather than copying the entire object.

Example:

    public final class Order {
        private final OrderId id;
        private final CustomerId customerId;
    }

`Order` holds `CustomerId` to identify the customer owning the order. It does not embed a full `Customer` entity inside the `Order` Aggregate.

Advantages:

- Keeps Aggregate boundaries clean.
- Avoids unnecessary data duplication.
- Avoids holding mutable object graphs owned by another context.
- Reduces coupling to the owning context's internal model structure.
- Simplifies coordination when calling APIs or sending commands to the owning context.

However, storing only an ID may fall short for use cases needing display or decision support while the owning context is temporarily unavailable. In such cases, a minimal local copy may be warranted.

### Do Not Treat an ID as an Automatic Remote Access Trigger

Having a `CustomerId` does not mean `Order` can fetch `Customer` by making network calls from inside the Aggregate. When data is needed, the Application Service or domain service coordinated at the appropriate layer fetches data via a suitable port and passes it into domain behavior.

Domain Entities must not depend directly on HTTP clients, message brokers, or another context's repositories.

## 5. When Should You Create a Local Copy?

A local copy is useful when the consuming context needs external data for one or more of these reasons:

- Displaying and searching without calling the owning system on every request.
- Building reports or projections structured for internal needs.
- Reducing UI or query latency.
- Continuing partial service when the source system experiences brief outages.
- Reducing synchronous calls across bounded contexts.
- Retaining a slice of data for asynchronous processing.

For instance, Sales may need to search customers by name, email, and membership tier. Calling Customer Management for every row in search results causes N+1 network calls. A local projection makes querying efficient.

However, a local copy should contain only genuinely needed fields. Copying the entire `Customer` aggregate into Sales increases coupling, data exposure risk, and sync cost.

### Copies for Reading vs. Copies for Decisions

Clarify what the copy is used for:

- **Read projection:** display, search, filtering, reporting.
- **Decision support:** preliminary evaluation of a condition.
- **Operational replica:** enables local processing while the source may be temporarily unavailable.
- **Historical snapshot:** records finalized data for a transaction.

Do not use a read projection as final proof for an invariant owned by another context.

## 6. Do Not Copy Data Just Because You Can

Every copied field introduces ongoing responsibilities:

- Who updates it?
- How fresh must the copy stay?
- What happens when events arrive late?
- Is history needed?
- When data is deleted at the source, how does the copy handle it?
- Is sensitive data included that should not be stored?
- If synchronization fails, which use cases are affected?

A copy lacking clear sync and error-handling policies turns into inaccurate data over time.

Before copying, ask:

1. Does the use case actually need this value?
2. Can we store only the ID and fetch data when needed?
3. Do we need the latest data or only the data at transaction time?
4. What is the maximum acceptable sync lag?
5. If the source is unavailable, can processing continue?
6. Can the copy inform business decisions or only serve reads?
7. Who is responsible for fixing discrepancies?

## 7. Choosing an Appropriate Synchronization Mechanism

There are multiple ways to move data from an authoritative source to a consuming context. No single mechanism fits all data.

| Mechanism | How It Works | Advantages | Trade-offs |
|---|---|---|---|
| Synchronous API lookup | Calls source when data is needed | Can retrieve fresh value at call time | Latency and availability coupling |
| Asynchronous integration event | Source emits events, consumer updates copy | Reduces temporal coupling, scales well | Eventual consistency |
| Scheduled batch sync | Pulls changes on a schedule | Simple for slowly changing data | Copy may be stale between runs |
| Change Data Capture (CDC) | Reads changes from database logs | Near real-time change capture | Easily couples to schema/storage without a contract |
| Cache with TTL | Temporarily stores read results | Reduces load and latency | Must tolerate or manage stale data |

### Synchronous API Lookup

Suitable when:

- Data is queried infrequently.
- Fresh answers are needed at processing time.
- The source has an adequate SLA.
- The use case tolerates response-time dependency.

For example, before approving a credit transaction, Billing calls Credit Management to request a limit decision. If no answer arrives, Billing may halt the transaction per policy.

Avoid calling synchronous APIs for every field on every screen when data can be pre-synchronized.

### Asynchronous Integration Events

The source emits events when data changes. Consumers receive events, map them into local models, and update projections.

Suitable when:

- The consuming context queries data frequently.
- Seconds or minutes of lag are acceptable.
- Eventual consistency can be handled.
- Direct calls to the source on every request should be avoided.

### Scheduled Batch Sync

Suitable for slowly changing data, high volumes, or sources offering only scheduled file exports. For instance, geographic region catalogs can sync nightly.

Batches require checkpoints, versions, or watermarks so changes are not missed. If one run fails, the next run must resume or reconcile cleanly.

### CDC

CDC can help capture near-real-time changes from legacy systems. However, reading another context's database log directly easily couples consumers to internal tables, columns, and schemas. When using CDC, translate changes into a stable contract inside an adapter rather than letting database schemas bleed into the consuming domain.

### Cache

Caching optimizes reads, yet caching alone does not solve ownership or consistency. Define TTLs, invalidation, stale fallbacks, and behavior when the source changes.

## 8. Synchronous Lookup or Local Replica?

Choose by evaluating freshness criticality and tolerance for source dependency.

| Question | Favors Synchronous Lookup | Favors Local Replica |
|---|---|---|
| Need the latest value right at decision time? | Yes | No, lag is acceptable |
| High read frequency? | Low or moderate | High |
| Does source have strong SLA and low latency? | Yes | Not strictly required |
| Need bulk search or filtering? | Poor fit | Good fit |
| Can continue during source outages? | Usually no | Possible per policy |
| Does data change frequently? | Can fit | Needs events and freshness SLAs |
| High-risk decision? | May require source confirmation | Replica supports only, never decides |

An architecture can combine both. For example, Sales uses a local projection to display and filter customers, while sending commands to Customer Management when account status must change.

## 9. Integration Events and Local Projections

Suppose Customer Management owns customer profiles. When display name or membership tier changes, it emits an integration event:

    CustomerProfileChanged

Payload may include:

    eventId
    customerId
    sourceVersion
    displayName
    membershipTier
    occurredAt

Sales receives the event and updates its projection:

    CustomerReference
      customerId
      displayName
      membershipTier
      sourceVersion
      sourceUpdatedAt
      receivedAt

The projection contains only data Sales needs. It can use Sales's own field names or enums in Sales's language.

### Do Not Broadcast Internal Domain Objects

Do not serialize JPA entities or the `Customer` Aggregate directly onto a message broker. That couples external contracts to Customer Management's persistence layout and internal model.

Instead, the source creates an integration event with a stable schema containing only shareable data. Consumers use an Anti-Corruption Layer to map events into local models.

### Events Must Have Identity and Version

An event should carry sufficient metadata for consumers to:

- Identify already-processed events.
- Identify the source aggregate or entity.
- Distinguish change versions.
- Track occurrence timestamps.
- Correlate with a workflow if needed.

Example:

    public record CustomerProfileChangedV1(
            UUID eventId,
            String customerId,
            long sourceVersion,
            String displayName,
            String membershipTier,
            Instant occurredAt
    ) {}

Versions must increase monotonically per source entity if consumers use them to discard stale updates. Event version does not need to be a global system-wide sequence.

## 10. Handling Duplicate and Out-of-Order Events

Message brokers provide at-least-once delivery in many configurations. Consumers may receive the same event multiple times, or a newer event version may arrive before an older one.

Never assume every event is delivered exactly once and strictly in order.

### Idempotent Consumers

Consumers should be able to process the same event multiple times without duplicating final outcomes.

One approach is recording processed `eventId` values in an inbox table inside the same transaction that updates the local projection.

    @Transactional
    public void handle(CustomerProfileChangedV1 event) {
        if (inboxRepository.exists(event.eventId())) {
            return;
        }

        CustomerId id = new CustomerId(event.customerId());
        CustomerReference current =
                customerReferenceRepository.findById(id).orElse(null);

        if (current != null
                && current.sourceVersion() >= event.sourceVersion()) {
            inboxRepository.markProcessed(event.eventId());
            return;
        }

        CustomerReference reference = new CustomerReference(
                id,
                event.displayName(),
                event.membershipTier(),
                event.sourceVersion(),
                event.occurredAt(),
                clock.instant()
        );

        customerReferenceRepository.upsert(reference);
        inboxRepository.markProcessed(event.eventId());
    }

In practice, inbox inserts need a unique constraint to handle concurrent deliveries. Writing the inbox record and updating the projection must share the same local transaction. If the transaction rolls back, both roll back so the event can be retried.

### Ignoring Stale Events

Suppose the consumer receives version 12 and later receives version 11. If the event carries a full entity snapshot, the consumer can ignore version 11 when the local projection already holds version 12.

    if (event.sourceVersion() <= current.sourceVersion()) {
        return;
    }

This check is safe only when versions are comparable per entity and the event conveys the complete state needed for updates.

### Delta Events Differ from Snapshot Events

- **Snapshot event:** carries complete required state at version N. Newer versions can be applied and older ones skipped if the contract allows.
- **Delta event:** describes only a change, such as adding 100 loyalty points. Skipping an intermediate event loses data. Consumers need ordering, sequences, or gap-detection and state recovery.

For example, `CustomerProfileChanged` may carry full `displayName` and `membershipTier`. Conversely, `LoyaltyPointsEarned` carries only the points delta; skipping one event makes total points wrong.

When detecting a gap in delta events, the consumer should pause processing for that entity, fetch a fresh snapshot from the source, or request replay from an appropriate offset—never silently continue as though data were complete.

## 11. Freshness: How Stale Can a Copy Safely Be?

A local copy always lags behind its source. The key is defining acceptable lag per use case.

At least three timestamps can be tracked:

- `sourceUpdatedAt`: when the source indicates the data was updated.
- `occurredAt`: when the business event occurred.
- `receivedAt`: when the consumer received the event.

From these, event lag or copy age can be computed. Never rely solely on consumer receipt time as proof of data freshness, since an event may have sat in a queue long before delivery.

### Freshness SLA

Examples:

| Use Case | Acceptable Freshness | Behavior When Exceeded |
|---|---|---|
| Searching customer names | A few minutes | Display current data, optionally indicate updating |
| Displaying product descriptions | A few minutes | Use latest available copy |
| Displaying stock levels | A few seconds | Show quantity with last-updated timestamp |
| Reserving actual stock | Must confirm at Inventory | Send reserve command |
| Checking credit limits | Per risk policy | Call authoritative source or temporarily reject |
| Unit price locked on order | As of placement time | Preserve snapshot, never refresh |

There is no single TTL or freshness SLA for all data. Acceptable bounds stem from the consequences of deciding on stale data.

### Stale Data Policy

When a copy becomes too stale, a use case can:

- Proceed with the copy while marking it as reference-only data.
- Call the authoritative source to verify.
- Pause sensitive actions.
- Reject the request and ask to retry.
- Route to a manual intervention workflow.

Never blindly default to fail-open or fail-closed everywhere. The decision depends on business risk.

## 12. Do Not Use a Copy to Enforce Another Context's Invariants

Suppose Sales has a stock copy showing 5 units available. Two customers simultaneously order 4 units each.

Both requests could read the same copy and see sufficient stock. If Sales deducts from its copy and confirms both orders, the system promises 8 units when the warehouse only has 5.

Inventory owns stock counts and reservations. Sales or Order must send a command:

    ReserveStock(productId, quantity, reservationId)

Inventory checks current state and decides whether the reservation is valid. Results return synchronously or via events depending on the design.

Local stock projections remain helpful for showing estimated availability, sorting products, or warnings. However, they cannot replace authoritative reservations.

The same principle applies to:

- Credit limits.
- Payment status.
- Membership eligibility.
- Shipping capacity.
- Unique account names.
- Contended quotas or resources.

If another context owns the invariant, let that context enforce the decision.

## 13. Historical Snapshots Differ from Local Replicas

A local replica updates whenever the source changes. A historical snapshot captures values at a business moment and generally does not update on subsequent changes.

Order placement example:

    OrderLine
      productId
      productNameAtPurchase
      unitPriceAtPurchase
      currency

    Order
      customerId
      deliveryAddressAtConfirmation
      placedAt

Product Catalog may rename the product and Pricing may change its price the next day. Placed orders still need to display the name and price locked at purchase time.

Likewise, `Order` can store the confirmed delivery address. If `Customer` updates their profile address later, old orders do not automatically change.

### Choosing What Is a Reference, Replica, or Snapshot

| Question | Reference by ID | Local Replica | Historical Snapshot |
|---|---|---|---|
| Need to identify source object? | Yes | Usually yes | Possibly |
| Need to display current info? | Must query | Yes | Not necessarily |
| Updates when source changes? | Does not store values | Yes, per sync policy | No |
| Purpose | Link identity | Optimize reads and processing | Reproduce historical decisions |
| Example | `CustomerId` on Order | Customer search projection | Customer name and address at order placement |

An Aggregate can keep both `CustomerId` and snapshots of finalized values. The ID indicates provenance; the snapshot preserves historical meaning.

## 14. Batch Synchronization and Checkpoints

For reference data or legacy systems, event streams may not exist. A scheduled sync job pulls changed records.

A batch process should:

1. Define the data scope to sync.
2. Read the watermark or cursor from the prior run.
3. Fetch records changed after the watermark.
4. Normalize data through an adapter.
5. Upsert into the local projection.
6. Persist the checkpoint after successful processing.
7. Log failures and allow retries.
8. Run reconciliation to detect discrepancies.

Advance the checkpoint only after corresponding records are persisted successfully. Updating the checkpoint before saving data risks skipping records on reruns.

### Full Sync and Incremental Sync

- **Full sync:** loads the entire dataset and replaces or reconciles projections. Fits small datasets or recovery.
- **Incremental sync:** loads only changes since the watermark. More efficient for large datasets.
- **Hybrid:** daily incremental syncs paired with periodic full reconciliation.

Handle records deleted at the source. If the source returns only active records, consumers cannot distinguish a deleted record from one missing due to pagination. Contracts need tombstones, deleted flags, or full-snapshot mechanisms for reconciliation.

## 15. Data Deletion and Tombstones

When source data is deleted, local copies need explicit policies.

Possible scenarios:

- Entity is physically deleted.
- Entity is deactivated yet still needs referencing.
- Personal data must be erased or anonymized under policy.
- Entity is merged into another identity.
- Record was deleted by mistake and must be restored.

A tombstone is a message or marker indicating an identity was deleted/deactivated. It lets consumers update copies without guessing from absence in a batch feed.

Examples:

    CustomerDeactivated
    CustomerDeleted
    CustomerMerged

These events do not need to carry full personal data. Consumers receive only what they need to update projections and related references.

Do not delete every copy immediately if retention or audit obligations require keeping it. Conversely, never retain personal data indefinitely merely for reporting convenience. Establish retention and deletion policies suited to the domain and applicable regulations.

## 16. Schema Evolution and Integration Contracts

Integration events or API contracts form part of context boundaries. When sources change schemas, older consumers may not understand new payloads.

A stable contract needs:

- Clear event name or type.
- Schema version.
- Event ID.
- Source aggregate/entity ID.
- Source version or sequence if needed.
- Timestamp with clear semantics.
- Explicitly defined required and optional fields.
- Policy for unknown enums or values.
- Backward compatibility rules.

### Never Assume Enums Are Closed Forever

A source may add a new membership tier such as `DIAMOND`. Older consumers only know `BASIC`, `SILVER`, `GOLD`, and `PLATINUM`.

If a mapper parses enums directly and throws exceptions, one new event can repeatedly crash the consumer.

Options:

- Use an explicit `UNKNOWN` value.
- Store raw codes in the integration layer and map per policy.
- Route unsupported events to a dead-letter queue if they cannot be handled safely.
- Update contracts and consumers before the source emits new values.

Do not silently map an unknown status to another meaningful status. If semantics cannot be understood, reject or quarantine the event and alert operations.

### Anti-Corruption Layer

The ACL translates external models into internal language:

    External Contract
          |
          v
    Integration Adapter
          |
          | validate, normalize, translate
          v
    Local Reference Model
          |
          v
    Local Application / Domain

The ACL can rename fields, normalize codes, map enums, handle versions, and strip unnecessary data, preventing source changes from penetrating the consuming domain.

## 17. Do Not Share Databases or Entity Classes Across Contexts

A common shortcut is letting two bounded contexts read/write the same database table or share a single JPA Entity class.

This creates coupling:

- One context changing a column breaks another context.
- Validation rules of one context affect the other.
- Both contexts write the same data without agreed ownership.
- Migrations become difficult to coordinate.
- Both contexts' domain models are forced into alignment.

When data must be shared, share contracts or integration events. Each context maps them to a local model suited to its own language and use cases.

Technical libraries such as serializers, clients, or schema tooling can be shared, yet a shared domain model should not be used to assume two contexts share identical semantics.

## 18. Handling Unavailable Data Sources

A context depending on external APIs or event streams must define behavior when the source fails.

### For Synchronous Lookups

Include:

- Short timeouts matched to the use case.
- Bounded retries for transient failures.
- Circuit breakers to avoid cascading load.
- Fallbacks when permitted by the business.
- Telemetry and correlation IDs.
- Distinguishing timeouts from business rejections.

Do not retry all errors. HTTP 400 or business rejections rarely succeed upon resending. Timeouts can also occur after the source processed a command; writes require idempotency keys.

### For Asynchronous Replicas

Include:

- Retries on transient consumer failures.
- Dead-letter queues or quarantine for unprocessable messages.
- Replay mechanisms.
- Idempotent consumers.
- Version/gap detection.
- Periodic reconciliation.
- Alerts when consumer lag exceeds SLA.

### Deciding Fallbacks Per Use Case

Examples:

| Use Case | Source Outage | Possible Behavior |
|---|---|---|
| Display customer name | Customer API unresponsive | Use latest local copy and mark data stale |
| Place order | Pricing cannot confirm price | Pause or ask to retry |
| Reserve stock | Inventory unresponsive | Do not treat local stock copy as a successful reservation |
| Look up country code | Reference dataset available | Continue using versioned dataset |
| Approve credit | Credit service unresponsive | Temporarily reject or route to pending workflow per policy |

Fallbacks must be approved by domain experts. Never let a catch-all exception handler silently serve stale data for every decision.

## 19. Reconciliation: Detecting and Repairing Discrepancies

Even with events, data can drift due to consumer bugs, mapping errors, lost messages, or inconsistent migrations. Reconciliation compares copies against authoritative sources and detects drift.

A reconciliation workflow can:

1. Select a batch of identities or a partition.
2. Fetch snapshots from the source.
3. Compare `sourceVersion` and `localVersion`.
4. Detect missing, stale, or deleted records.
5. Update copies under safe rules.
6. Record audit logs and metrics.
7. Generate a list of cases needing manual handling.

Reconciliation should never automatically overwrite the source from a copy. When a copy diverges from the source, the authoritative source typically governs. If the source itself is found wrong, execute a corrective use case in the owning context.

## 20. Observing Synchronization Health

A local replica may exist yet be stale or missing data. Observe both the data and the sync pipeline.

Useful metrics:

| Metric | Meaning |
|---|---|
| Consumer lag | Messages waiting to be processed |
| Oldest event age | Age of the oldest unprocessed event |
| Last successful sync | Most recent successful sync time |
| Source/local version gap | Version difference between source and copy |
| Duplicate event count | Number of events received more than once |
| Out-of-order event count | Number of events arriving out of sequence |
| Dead-letter count | Number of unprocessable messages |
| Reconciliation mismatch | Number of records differing from source |
| Projection update latency | Time from source change to local update |

Logs should include source entity ID, event ID, source version, correlation ID, and processing outcome. Avoid logging full payloads containing personal data unnecessarily.

Alerts should align with each use case's freshness SLA. Five minutes of consumer lag may be harmless for country codes, yet unacceptable for near-real-time operational data.

## 21. Java Example: Updating a Customer Reference Projection

Sales needs a subset of customer info for search. Customer Management emits events carrying shareable profile snapshots.

Local model:

    public record CustomerReference(
            CustomerId customerId,
            String displayName,
            String membershipTier,
            long sourceVersion,
            Instant sourceUpdatedAt,
            Instant receivedAt
    ) {}

Integration event:

    public record CustomerProfileChangedV1(
            UUID eventId,
            String customerId,
            String displayName,
            String membershipTier,
            long sourceVersion,
            Instant occurredAt
    ) {}

Consumer:

    @Transactional
    public void handle(CustomerProfileChangedV1 event) {
        if (inboxRepository.exists(event.eventId())) {
            return;
        }

        CustomerId id = new CustomerId(event.customerId());
        CustomerReference current =
                customerReferenceRepository.findById(id).orElse(null);

        if (current != null
                && current.sourceVersion() >= event.sourceVersion()) {
            inboxRepository.markProcessed(event.eventId());
            return;
        }

        CustomerReference reference = new CustomerReference(
                id,
                event.displayName(),
                event.membershipTier(),
                event.sourceVersion(),
                event.occurredAt(),
                clock.instant()
        );

        customerReferenceRepository.upsertIfNewer(reference);
        inboxRepository.markProcessed(event.eventId());
    }

This example illustrates the concept. The inbox requires a unique constraint on event ID. `upsertIfNewer` must perform the version check and update atomically in the database, such as a conditional upsert requiring the stored `sourceVersion` to be less than the incoming version. Reading the version and writing in two separate operations still leaves a race condition if two consumers update the same customer concurrently. For snapshot events, versions lower than or equal to the current copy can be skipped. For delta events, consumers must detect gaps and never skip intermediate changes.

This projection serves only Sales's needs. If Sales wants to change membership tier, it must send a command to Customer Management rather than updating `CustomerReference` as an official source.

## 22. Example: Order Storing Snapshots from Other Contexts

When a customer places an order, Order may need information from Product Catalog, Pricing, and Customer Management.

Before creating the Order, the Application layer can gather required facts:

    productId
    productName
    unitPrice
    currency
    customerId
    deliveryAddress

Once confirmed, Order stores snapshots:

    OrderLine
      productId
      productNameAtPurchase
      unitPriceAtPurchase
      currency

    Order
      customerId
      deliveryAddressAtConfirmation
      placedAt

These snapshots preserve transaction history. If Product Catalog renames a product or the customer updates their address after ordering, older Orders continue reflecting the facts locked at placement.

However, if prices must be guaranteed for a window or confirmed with Pricing at checkout, the application needs a quote or pricing decision with an explicit version/expiry. Never read a stale local copy and treat that price as approved.

## 23. Common Mistakes

### Treating Local Copies as Authoritative Sources

The consuming context edits its copy and uses it to govern data owned by another context, creating multiple conflicting sources of truth.

### Copying Entire External Aggregates

Increases coupling, stores excessive data, and ties the consuming context's model to the source's internal structure.

### Using Stale Copies for Critical Decisions

Inventory, credit limits, or payment statuses change concurrently. Confirm at the owning context.

### Failing to Distinguish Snapshots from Replicas

Historical snapshots refreshed with current data corrupt the meaning of past transactions.

### Not Handling Duplicate Events

Consumers may add loyalty points, send notifications, or create records multiple times.

### Not Handling Out-of-Order Events

Copies can be overwritten by stale events. Require versions or sequences.

### Skipping Missing Delta Events

A skipped intermediate delta can permanently corrupt state. Detect gaps and replay or reconcile.

### Sharing Databases or JPA Entities

One context's schema change breaks another context, and data ownership blurs.

### Lacking a Freshness SLA

No one knows how stale a copy is allowed to get or when to raise alerts.

### Syncing Without Checkpoints or Tombstones

Batches may miss updates or fail to recognize deleted records.

### Retrying Write Commands Without Idempotency

Timeouts can cause the same request to execute twice.

### Skipping Reconciliation

A pipeline may look healthy while copies silently miss or drift from source records for long periods.

## 24. Process for Designing Local Copies

When a context needs external data, follow these steps:

1. **Identify the owner:** which context holds authority to decide and mutate the data?
2. **Identify the consuming use case:** is the data needed for display, search, decision-making, or historical recording?
3. **Select the form:** ID reference, local replica, read projection, or historical snapshot?
4. **Minimize fields:** copy only the data needed for the use case.
5. **Define freshness:** how stale is the copy permitted to be?
6. **Choose sync mechanism:** synchronous API, events, batch, CDC, or caching.
7. **Define contracts:** identity, version, timestamp, schema evolution, and unknown values.
8. **Design the consumer:** idempotency, ordering, gap detection, retries, and dead-lettering.
9. **Define stale policies:** continue, query source, pause, or route to manual handling.
10. **Design deletion and retention:** tombstones, merges, deletions, and sensitive data.
11. **Design reconciliation:** detect and fix drift against the authoritative source.
12. **Observe operations:** freshness, lag, errors, version gaps, and mismatches.
13. **Test:** duplicates, out-of-order delivery, replay, source unavailability, and schema compatibility.

## 25. Reference Data Integration Checklist

Before introducing a local copy into a Bounded Context, verify:

- Has the authoritative source been identified?
- Does the consuming context recognize it is only a consumer?
- Can only an ID be stored instead of copying data?
- Is the needed data reference data, a profile copy, decision input, or a historical snapshot?
- Are only necessary fields copied?
- Is the local model independent of the source's internal Entities/schemas?
- Does the sync mechanism match freshness requirements?
- Are `sourceVersion` and timestamps sufficient to detect stale data?
- Is the consumer idempotent?
- Are out-of-order or missing events detected?
- Do delta events have sequence/gap recovery mechanisms?
- Do deleted or merged records have tombstones?
- Is a stale data policy defined for each use case?
- Are critical decisions confirmed at the owning context?
- Are retries, dead-lettering, replay, and reconciliation in place?
- Are metrics and alerts configured for freshness and consumer lag?
- Is sensitive data minimized and governed by a retention policy?
- Does the contract have versioning and compatibility tests?

## 26. Conclusion

Reference data and local copies allow a Bounded Context to use external information without depending on direct calls for everything. Yet a copy is merely a representation serving the consuming context's needs; ownership and decision authority stay with the authoritative context.

Choose among ID references, local replicas, read projections, and historical snapshots based on use-case goals. For changing data, define freshness SLAs and sync mechanisms; for events, handle duplicates, out-of-order delivery, and gaps; for critical decisions, confirm at the owning source; for past transactions, preserve snapshots as finalized at the time.

When ownership boundaries, contracts, and sync policies are clarified, contexts can exchange data without sharing internal models while preserving each bounded context's autonomy and business meaning.
