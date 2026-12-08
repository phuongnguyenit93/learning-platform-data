# Data Ownership and Avoiding Direct Access to Another Context's Internal Data

In Domain-Driven Design (DDD), each **Bounded Context** owns a domain model and is responsible for the rules associated with that model. This ownership includes defining data semantics, creating and modifying data, protecting invariants, managing lifecycles, and deciding how information is published to other contexts.

Another context may need customer information, payment status, or delivery status, yet that need does not grant it permission to read the owning context's internal tables, repositories, ORM entities, or databases directly. Integration should go through published contracts such as APIs, commands, queries, integration events, or read models designed for consumers. This keeps each context free to change its internal model without forcing other contexts to change along with it.

## 1. Data Ownership in a Bounded Context

A Bounded Context defines the scope within which a business model and language have consistent meaning. The context owning the data holds authority to decide:

- Which business concept the data represents and what each field means.
- Which rules allow creating, modifying, cancelling, or transitioning states.
- Which data is the official source of truth for a business fact.
- How identifiers are generated and managed.
- Who is allowed to read or request changes to the data.
- Which information is published externally and under what contract.

Example in a sales system:

| Bounded Context | Owned Data and Responsibilities |
| --- | --- |
| Customer Management | Customer profile, contact details, segmentation, and profile status |
| Order Management | Orders, order lines, order status, and finalized prices on the order |
| Payment | Payment transactions, authorization, capture, refunds, and reconciliation |
| Inventory | Available stock, reservations, and stock hold/release rules |
| Fulfillment | Picking orders, packing, shipping, and delivery status |

A person may be recognized across multiple contexts, yet each context may have a different representation and purpose. Customer Management manages the customer profile; Order Management only needs facts sufficient to place and process an order; Payment may require payer details for distinct compliance requirements. Do not force everyone to share one `Customer` object containing every field and behavior.

## 2. Source of Truth and Data Copies

The source of truth is the final authority for a specific business fact. That does not mean only a single copy of data may exist across the entire system.

Another context may store a copy or projection to serve its own workflows and queries. For instance, Order Management may store the display name and shipping address at the time an order is placed. This is a snapshot meaningful within the order's context, not a full copy of the customer profile owned by Customer Management.

Distinguish between:

- **Master data:** the owning context holds authority to decide and update.
- **Reference data:** an identifier used to link to an object in another context.
- **Snapshot:** values recorded at a point in time to preserve the meaning of a transaction.
- **Projection/read model:** data copied or aggregated to optimize queries in a consuming context.

For example, a confirmed order may retain `customerId`, recipient name, and finalized shipping address. When the customer later changes their profile address, old orders still need to keep the address used at purchase time. If a screen needs the current address, the application can query Customer Management or use an event-updated projection. The two pieces of data answer two different questions.

## 3. Why Avoid Direct Database Access to Another Context?

Suppose Order Management runs SQL directly against the `customers` table managed by Customer Management. Initially the query may work, yet it creates coupling to:

- Table names, column names, data types, and internal relationships.
- Filtering rules, soft-delete states, or null interpretations of the owning context.
- Authorization structures and data encryption schemes.
- How the context executes migrations or schema changes.
- Transaction strategies, locking, and internal consistency rules.

If Customer Management replaces `phone_number` with a multi-contact structure, alters address storage rules, or splits tables, Order Management can break even though Customer Management's business contract has not changed. An internal migration becomes a system-wide coordinated change.

Direct access also bypasses the owning context's behavior. An `UPDATE customers SET status = ...` statement can skip verification, auditing, Domain Events, data sync, or invariants enforced only by the Aggregate Root.

```mermaid
flowchart LR
    subgraph Bad["Direct coupling to internals"]
        O1["Order Management"] -->|"SQL / ORM / internal tables"| CDB[("Customer DB")]
        C["Customer Management"] --> CDB
    end
    subgraph Good["Contract-based integration"]
        O2["Order Management"] -->|"API / Query / Event"| Contract["Published Contract"]
        Contract --> C2["Customer Management"]
        C2 --> CDB2[("Customer DB")]
    end
```

A published contract establishes a more stable boundary. The owning context remains free to change tables, indexes, ORMs, or Aggregate structure as long as it preserves compatibility with its committed contract.

## 4. Do Not Share ORM Entities or Repositories Across Contexts

An ORM entity typically reflects both an object model and persistence details. If Order Management imports `CustomerEntity` from Customer Management's module, it may inadvertently depend on:

- ORM annotations and relationship mappings.
- Lazy loading, proxies, and persistence context lifecycles.
- Mutable setters or collections not belonging to the business contract.
- Internal fields subject to change or disallowed from publication.

Likewise, do not call another context's internal `CustomerRepository` as though it were an integration API. A Repository in DDD loads and persists Aggregates belonging to its owning context; it is not a default public interface for every other application.

Instead, the owning context can publish an application interface or API contract:

```java
public interface CustomerProfileQuery {
    Optional<CustomerProfileView> findProfile(CustomerId customerId);
}

public record CustomerProfileView(
    CustomerId customerId,
    String displayName,
    CustomerStatus status
) {}
```

This is a read contract designed for a consumer's specific needs. The implementation may call an application service, a query model, or an internal database; the caller neither knows nor needs to know those details.

## 5. Reference by Identifier Instead of Holding Another Context's Objects

Across Aggregates or Bounded Contexts, it is generally better to store an identifier rather than holding a direct reference to a mutable object owned elsewhere.

For example, Order Management can model:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;

    // Order behavior and invariants.
}
```

`Order` holds only `CustomerId`. It does not hold a `Customer` object to modify addresses, customer tiers, or profile statuses itself. When facts are needed, the application service calls Customer Management's contract and converts required information into appropriate domain values.

Using IDs does not mean every piece of information must be queried remotely each time. If an order needs to store the shipping address at placement time, that address can be a Value Object owned by Order Management inside the `Order` Aggregate—facts intentionally copied with their own meaning in the order context.

## 6. Synchronous Integration via API or Query Contract

When an immediate answer is needed in a processing flow, the consuming context can call an API or query contract provided by the owning context.

For example, before accepting an order, Order Management needs to know whether the customer is currently permitted to place orders. It can call:

```java
public interface CustomerEligibilityQuery {
    CustomerEligibility checkOrderEligibility(CustomerId customerId);
}

public record CustomerEligibility(
    CustomerId customerId,
    boolean canPlaceOrder,
    String reasonCode
) {}
```

Application service orchestration:

```java
public OrderSubmissionResult submit(SubmitOrder command) {
    CustomerEligibility eligibility =
        customerEligibilityQuery.checkOrderEligibility(command.customerId());

    if (!eligibility.canPlaceOrder()) {
        return OrderSubmissionResult.rejected(eligibility.reasonCode());
    }

    Order order = orders.findById(command.orderId())
        .orElseThrow(() -> new OrderNotFound(command.orderId()));

    order.submit(command.occurredAt());
    orders.save(order);
    return OrderSubmissionResult.accepted(order.id());
}
```

This example illustrates only the call boundary and orchestration; transactions, events, and error handling must be designed appropriately. Order Management uses the business outcome `CustomerEligibility`, without reading tables or using Customer Management's internal Entities.

Synchronous APIs fit when decisions require immediate answers, yet they create latency and availability coupling. If Customer Management goes down, order placement flows may be affected. Define timeouts, bounded retries, circuit breakers, and fallback behavior when verification fails. Never default a timeout to mean the customer is ineligible.

## 7. Asynchronous Integration via Integration Events

If the consuming context does not need an immediate response, the owning context can publish Integration Events when data changes. Other contexts subscribe and update their own models.

For example, Customer Management publishes:

```java
public record CustomerProfileChanged(
    UUID eventId,
    CustomerId customerId,
    String displayName,
    CustomerStatus status,
    Instant occurredAt,
    long schemaVersion
) {}
```

Order Management can receive the event and update a projection for search or display. It does not need to access customer tables to know the updated name.

An Integration Event needs:

- A name and payload using the publishing context's published language.
- Only facts permitted for sharing and meaningful to consumers.
- An event identifier for deduplication.
- Versioning or contract metadata where needed.
- A business occurrence timestamp, distinct from receipt/processing time.
- A schema compatibility policy and consumer support lifecycle.

Internal Domain Events and Integration Events do not have to be identical. Domain Events reflect facts inside the internal model; an adapter can convert them into an appropriate integration contract, stripping internal details and adapting phrasing for receivers.

## 8. Updating Local Projections Instead of Querying Remote Databases

A context may need fast searches across attributes belonging to another context. Calling an API per result row can cause many network round-trips. One solution is consuming Integration Events and maintaining a local projection.

For example, Order Management maintains a `customer_summary` table containing only:

| Field | Purpose in Order Management |
| --- | --- |
| `customer_id` | Links orders to the customer |
| `display_name` | Displays customer name on order lists |
| `customer_status` | Filters or warns based on published status |
| `source_version` | Detects stale or duplicate event versions |
| `updated_at` | Tracks when the projection was updated |

This projection is owned by Order Management for its reading needs. Customer Management remains the official source of customer profiles. If the projection is lost, it can be rebuilt from event history, snapshots, or a sync API published by the producer.

Projections can lag behind the official source. UIs and workflows must tolerate or indicate that lag. For critical decisions requiring the latest data, call a verification API or design an appropriate synchronous check rather than relying on an eventually consistent projection.

## 9. Anti-Corruption Layer Protects the Consuming Context's Model

When integrating with another context or external system, the other party's model and terminology may not fit the internal domain. An **Anti-Corruption Layer (ACL)** translates external contracts into a model the consuming context understands.

For example, a legacy CRM sends customer statuses using codes `A`, `S`, `B`. Order Management should not let those codes leak into its domain model. The ACL can map them:

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    BLOCKED,
    UNKNOWN
}

public final class LegacyCustomerStatusTranslator {
    public CustomerStatus translate(String legacyCode) {
        return switch (legacyCode) {
            case "A" -> CustomerStatus.ACTIVE;
            case "S" -> CustomerStatus.SUSPENDED;
            case "B" -> CustomerStatus.BLOCKED;
            default -> CustomerStatus.UNKNOWN;
        };
    }
}
```

Mappings must be grounded in confirmed contracts and meanings. Never silently convert unrecognized codes into `ACTIVE`; unknown values must be handled explicitly—rejected, quarantined, or flagged for mapping updates.

An ACL can also convert units of measure, currencies, identifiers, nested structures, statuses, and terminology, keeping the internal model from being shaped by external schemas or languages.

## 10. Published Language and Integration Contracts

When multiple contexts need stable communication, parties can agree on a **Published Language**: a published exchange model with clear names, structures, and meanings.

An integration contract should define:

- Message, command, or event names and business meanings.
- Identifiers and formatting rules.
- Units of measure, currencies, timezones, and time conventions.
- Required fields, optional fields, and semantics when omitted.
- Versioning and backward compatibility rules.
- Handling of duplicate, late, or out-of-order messages.
- Access permissions, data classification, and retention policies.
- How changes or deprecations of old versions are communicated.

Do not publish database schemas or entire Domain Entities as contracts. Contracts should reflect information external parties are permitted to know and the producer commits to maintaining.

## 11. Sharing Data Does Not Mean Sharing Ownership

There can be multiple copies of data while only one context holds official authority for each business fact. For example:

- Customer Management owns customer profile status.
- Order Management owns recipient snapshots and finalized prices on an order.
- Payment owns payment transaction status.
- Fulfillment owns packing and delivery status.

If Order Management stores `customerStatus` for search, it must recognize that field as a projection updated from Customer Management that may lag. It must not modify that field on its own to alter a customer's profile status.

A context can own a transformed copy of data for its own purposes. That copy must have clear naming, responsibilities, and update rules to avoid confusion with master data.

## 12. Physical Databases Can Be Shared, but Write Authority Must Stay Clear

Data ownership boundaries are first and foremost logical and business boundaries. Two contexts might temporarily share a database server or even a single physical database for operational reasons. That does not automatically merge them into one Bounded Context.

However, if multiple contexts directly read/write each other's internal tables, ownership boundaries have broken down. A transitional path can be:

- Each context has a clearly governed schema or set of tables.
- Only the owning context has write access to those tables.
- Other contexts use APIs, events, or published read-only projections.
- Migrations are managed by the owner, and contract changes are communicated.
- Database permissions are scoped appropriately to curb unauthorized write paths.

This can be an interim step when physical database separation is not yet feasible. The goal is to keep write authority and business rules centralized in the owner while reducing coupling to internal schemas.

## 13. Orchestrating Processes Across Multiple Contexts

A workflow may require participation from multiple contexts. For instance, confirming an order requires checking customer eligibility, reserving stock in Inventory, and authorizing payment in Payment.

Do not let Order Management open a transaction and directly update tables across all three contexts. Instead, an application service or process manager coordinates through contracts:

```mermaid
sequenceDiagram
    participant O as Order Management
    participant C as Customer Management
    participant I as Inventory
    participant P as Payment
    O->>C: CheckOrderEligibility(customerId)
    C-->>O: CustomerEligible
    O->>I: ReserveInventory(orderId, lines)
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment(orderId, amount)
    P-->>O: PaymentAuthorized
    O->>O: Confirm Order
    O-->>I: ReservationCommitted (optional contract)
```

Each context protects its own Aggregates and transactions. The overall workflow becomes consistent over time rather than forming a single ACID transaction across services.

If a step fails after a prior step succeeded, the workflow needs to model pending states, retries, and compensating actions. For instance, if stock reservation succeeded yet payment was declined, Order Management can ask Inventory to release the reservation. That is a command over a contract—never directly editing reservation records in Inventory's database.

## 14. Eventual Consistency and Using Lagging Data

When data is replicated via events, consumers typically update projections after the producer. During that gap, two contexts may observe different values. This is **eventual consistency**.

Determine:

- Which workflows tolerate data lagging by seconds or minutes.
- Which workflows require synchronous verification before making decisions.
- Whether the UI needs to display "syncing" or a last-updated timestamp.
- Whether failed events are retried and routed to a dead-letter queue.
- How projections can be rebuilt and reconciled.
- How stale or out-of-order events are detected via versions/sequences.

Avoid using lagging projections for irreversible decisions if the business requires the latest data. For example, profile status for viewing history can tolerate lag; blocking a high-risk transaction may require a direct verification API or stronger synchronization mechanism.

## 15. Keeping Messages and Integration Data Consistent

If a context updates database data and then publishes an event in a separate operation, two problems can occur:

- The database commit succeeds yet publishing fails, leaving consumers unaware of the change.
- The event is published first yet the database transaction rolls back, giving consumers unconfirmed information.

The Transactional Outbox stores Aggregate changes and outgoing messages within the same database transaction. A separate publisher reads the outbox and sends messages; consumers need idempotency since messages may be delivered repeatedly.

On the consumer side, processed `eventId` values can be stored or an inbox/deduplication table used. If events carry `aggregateVersion`, consumers can detect duplicate or stale events. Retries, dead-letter queues, and projection replay procedures are needed when messages fail processing.

Do not assume a broker guarantees end-to-end exactly-once execution for all side effects. Designs generally must accept at-least-once delivery and make consumer processing safe on retries.

## 16. Security and Limiting Published Data

Data ownership is also the responsibility of controlling information. The owning context must decide which fields may be published to each consumer, which uses are permitted, and what retention periods apply.

For example, a `CustomerProfileChanged` event used for order display may only need `customerId`, `displayName`, and shareable status. It should not carry full identity documents, payment credentials, or unrelated internal fields.

Consider:

- Authenticating and authorizing consumers per API or topic.
- Publishing only fields necessary for the integration purpose.
- Excluding secrets, tokens, credentials, or unnecessary sensitive data from events.
- Encrypting and controlling access per system requirements.
- Having workflows to delete, anonymize, or update projections when source data must be removed under retention policies.
- Logging access and tracking which consumers use which contracts.

A local copy does not absolve the consuming context of data protection responsibilities. Consumers must adhere to agreed usage purposes and retention limits.

## 17. When Can a Piece of a Model Be Shared?

DDD includes the **Shared Kernel** concept for a small slice of a model that two contexts or teams agree to share and co-evolve responsibly. This is a deliberate exception, not an excuse to share all Entities, Repositories, or schemas.

A Shared Kernel should contain only truly stable concepts with unified semantics. Both sides need a coordinated change process, versioning, and compatibility testing. If each context needs to interpret a concept differently, use separate contracts and mappings instead of forcing sharing.

Universal value types such as currency formats or standard identifiers can be shared in a technical library if their semantics carry no context-specific rules. However, `Money` in Pricing and `Money` in Accounting may still differ in rounding rules, precision, or meaning; check before sharing.

## 18. Common Mistakes in Data Integration

**Reading another context's tables directly.** Creates coupling to schemas, migrations, and internal rules. Use published APIs, events, or projections.

**Writing directly to data owned by another context.** Bypasses Aggregate Roots, validation, and Domain Events. Send commands through the owner's contract.

**Sharing ORM Entities or Repositories across contexts.** Leaks persistence models and ORM lifecycles. Publish DTOs, query contracts, or integration messages.

**Using one Customer model across all contexts.** Each context has its own purpose and language. Use IDs, snapshots, and appropriate local models.

**Confusing projections with the source of truth.** Copies can lag and serve a specific purpose. Clearly document owners and data freshness.

**Calling synchronous APIs for every query.** Adds latency and availability dependencies. Consider local projections if the business tolerates eventual consistency.

**Emitting internal events as public contracts without filtering.** Consumers couple to domain model details. Design dedicated Integration Events and Published Languages when needed.

**Lacking versioning and replay rules.** Consumers break on schema changes or projections cannot be rebuilt. Manage versions, idempotency, and resync procedures.

**Trying to enforce distributed transactions across every workflow.** Tightly couples contexts together. Define consistency boundaries and use process managers/sagas with compensating actions where appropriate.

## 19. Process for Defining Ownership and Integration

1. **Identify the business fact:** describe what the data represents, who holds authority to change it, and who needs to use it.
2. **Select the owning Bounded Context:** place rules, lifecycle, and source of truth in the right context.
3. **Distinguish master data from copies:** determine which fields are master, references, snapshots, or projections.
4. **Identify consumer needs:** immediate reads, change notifications, or local projections?
5. **Choose the contract:** API/query for synchronous requests; commands to ask the owner to make changes; Integration Events to announce facts that occurred.
6. **Design mappings/ACL:** translate external terms, IDs, statuses, units, and structures into the internal model.
7. **Specify consistency:** define acceptable lag, versions, ordering, retries, and reconciliation methods.
8. **Protect transactions and messages:** use outbox/inbox or equivalent mechanisms where consistency and deduplication are needed.
9. **Restrict access:** forbid consumers from writing internal tables; publish only necessary data.
10. **Manage contract lifecycles:** versioning, compatibility, deprecation notices, and consumer testing.

## 20. Data Ownership Review Checklist

- Which context is the authoritative owner of this business fact?
- Who is permitted to create, update, or delete master data?
- Are other contexts storing IDs, snapshots, or projections?
- Is anything directly reading another context's internal tables, internal views, or ORM entities?
- Is anything writing another context's data while bypassing the owner's behavior?
- Do API/event contracts publish only necessary facts with stable semantics?
- Is there an ACL protecting internal models from external terms or schemas?
- Do consumers know that projection data can lag?
- Do events have appropriate versioning, event IDs, idempotency, and replay procedures?
- Do multi-context workflows model failure states, retries, and compensation?
- Are access permissions and published fields scoped to their intended purpose?
- Can the owner change its internal schema without forcing consumers to change?

## 21. Principles to Remember

Each Bounded Context should own its data, model, and the rules for creating or changing data within its boundary. Other contexts can reference by ID, store snapshots, or maintain projections, while remaining clear on which data is the source of truth and which copies may lag.

Integrate through published contracts such as APIs, commands, Integration Events, or read models; use an Anti-Corruption Layer to translate models when necessary. Avoid directly accessing another context's databases, ORM Entities, or internal Repositories, as that exposes schemas and bypasses owner rules. When ownership and contracts are clearly defined, each context can evolve more independently while the overall system still collaborates effectively.
