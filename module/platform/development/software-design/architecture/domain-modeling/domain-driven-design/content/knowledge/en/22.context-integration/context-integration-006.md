# Distinguishing Internal Identifiers from Exchanged Identifiers

In Domain-Driven Design (DDD), an Entity is recognized by a stable identity throughout its lifecycle. However, a system typically has multiple Bounded Contexts, each with its own model, language, and data ownership. Therefore, an identifier used inside one context does not necessarily have to be the identifier published to other contexts, public APIs, or partners.

Using a single ID for every purpose without defining clear semantics easily causes mismatched data, coupling to internal storage structures, and friction when integrating. A customer code in CRM may differ from a customer code in Billing; an internal order ID may differ from the order number displayed to buyers and the order code issued by a shipping partner.

This lesson explains how to distinguish internal identifiers, business identifiers, and exchanged identifiers; how to map IDs across Bounded Contexts; how to design APIs and Domain Events to reference entities accurately; and how to distinguish Entity IDs from event IDs, correlation IDs, and idempotency keys. The goal is to preserve model ownership in each context while exchanging data clearly, reliably, and controllably.

## 1. Identifiers in the Domain Model

### 1.1. Entities Are Identified by Identity

An Entity is an object with its own identity that may change state throughout its lifecycle. Two Entities with identical attributes are not necessarily the same Entity.

For example, two orders with the same customer, products, and total amount remain two distinct orders if created as two separate transactions. Order ID lets the system recognize each order across creation, confirmation, shipping, and cancellation.

An Entity's identifier should have properties suited to the business:

- Stable throughout the Entity's lifecycle.
- Distinguishes Entities within the managed scope.
- Independent of mutable attributes such as name or address.
- Usable to reference the Entity without transmitting all of its data.

### 1.2. An Identifier Always Has a Scope

An ID only has meaning when you know the scope within which it is unique.

Examples:

- `CustomerId` is unique within Customer Context.
- `AccountId` is unique within Account Context.
- `PartnerOrderId` is unique within a partner's system.
- `OrderNumber` is unique according to a company's or sales channel's order numbering rules.

Two systems may both generate the string `12345`, yet that string does not necessarily refer to the same object. Without knowing the issuing system or scope, exchanging IDs can lead to wrong associations.

### 1.3. An ID Is Not the Whole Meaning of an Entity

An ID indicates which object is being referenced, but does not by itself describe:

- Which Bounded Context the object belongs to.
- Who owns the data.
- What state the object is currently in.
- Whether the receiver is authorized to read or modify it.
- Which integration contracts the ID may be used in.

Never treat an ID as proof of authentication or access permission. Knowing an `OrderId` does not mean the caller is allowed to view the order. Authorization must still be checked separately.

## 2. Common Types of Identifiers

In a DDD system, multiple kinds of codes can appear on a single Entity. They serve different purposes and should not be conflated.

| Identifier Type | Purpose | Example |
|---|---|---|
| Internal ID | Identifies an Entity within its owning context | `SalesOrderId` |
| Business ID / Business Number | Code meaningful in business workflows or communication | `SO-2026-00125` |
| Public ID | Identifies a resource in public APIs | `ord_8f3a...` |
| External ID | Code issued by another system or partner | `CarrierShipmentId` |
| Event ID | Identifies a specific event message | `EventId` |
| Correlation ID | Links multiple messages within the same workflow | `CorrelationId` |
| Idempotency Key | Identifies a request that must be safely retried | `IdempotencyKey` |

A system can deliberately use the same value for multiple roles, yet those roles still have distinct contracts and lifecycles. When designing, name fields by their meaning rather than using a generic `id` field for every type of identifier.

### 2.1. Internal ID

An Internal ID is created and managed inside the Bounded Context that owns the Entity. It may be a UUID, auto-increment integer, or specialized ID type.

Example:

~~~java
public record SalesOrderId(UUID value) {
    public SalesOrderId {
        Objects.requireNonNull(value);
    }

    public static SalesOrderId generate() {
        return new SalesOrderId(UUID.randomUUID());
    }
}
~~~

An Internal ID can serve as a database primary key, though the two concepts do not have to match. A system can use an internal database sequence while using a separate ID as the domain model's identifier.

You do not need to change an ID solely because it is an auto-increment number. Evaluate whether publishing that ID exposes unwanted information, creates coupling to storage structure, or complicates integration contracts.

### 2.2. Business ID or Business Number

A Business ID is a code used by humans or business processes—for example, order number `SO-2026-00125`, contract code, or case number.

A Business ID may have a readable format and specific numbering rules. It is often useful on invoices, customer support screens, or official documents.

However, a Business ID is not automatically a good primary key. Some codes may be reissued, change by year, be unique only per branch, or embed information that can be adjusted.

If a business number is part of the ubiquitous language, model it as a Value Object and explicitly define its uniqueness scope.

~~~java
public record OrderNumber(String value) {
    public OrderNumber {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Order number is required"
            );
        }
    }
}
~~~

### 2.3. Public ID

A Public ID is exposed over external APIs or interfaces. It can match the Internal ID if the business accepts that and the contract is clearly governed.

A separate Public ID can help the system:

- Avoid coupling directly to database key types.
- Keep URLs stable across persistence changes.
- Avoid exposing sequences that reveal record volume.
- Separate public resources from internal keys.
- Provide an identifier namespace suited to multiple resource types.

A Public ID does not replace access control checks. An unguessable string only reduces enumeration risk; it is not an authorization mechanism.

### 2.4. External ID

An External ID is issued by another system. For example, a carrier system issues a `ShipmentId`, a payment gateway issues a `PaymentReference`, or a marketplace assigns its own order code.

An External ID is unique only within the scope defined by the issuing system. Therefore, an External ID usually needs to be paired with the source system name, tenant, partner, or resource type.

Example:

~~~java
public record ExternalOrderReference(
    String sourceSystem,
    String value
) {
    public ExternalOrderReference {
        if (sourceSystem == null || sourceSystem.isBlank()) {
            throw new IllegalArgumentException(
                "Source system is required"
            );
        }

        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "External order reference is required"
            );
        }
    }
}
~~~

Do not store only `externalId = 123` if the same string `123` can arrive from multiple partners. The identifier scope must be part of the mapping key.

## 3. Why Avoid Sharing Internal IDs Across Bounded Contexts by Default?

### 3.1. Each Bounded Context Owns Its Own Model

DDD views a Bounded Context as the boundary within which a model and language have consistent meaning. The same concept across two contexts can have different structures and lifecycles.

Examples:

- Sales Context manages commercial orders and buyers.
- Fulfillment Context manages picking, packing, and shipping work.
- Billing Context manages invoices, receivables, and accounting documents.

Sales may have `SalesOrderId`. Fulfillment may have `FulfillmentOrderId`. Billing may have `InvoiceId`. One commercial order may produce multiple fulfillment jobs and multiple invoices or related documents.

Forcing all contexts to share a single `Order` class and internal ID easily couples their models to each other's data organization. A change in Sales could force Fulfillment and Billing to change even though their business semantics have not changed.

### 3.2. The Same Business Entity Can Have Multiple Representations

An order in Sales may be viewed as:

- An order confirmed by the customer.
- A request requiring inventory fulfillment in Fulfillment.
- The basis for issuing an invoice in Billing.

Contexts can reference the same originating transaction without necessarily using the same Entity or internal key. The receiving side can store the sender-issued ID as an External Reference and generate its own ID for its own Aggregate.

### 3.3. Sharing IDs Can Still Be Right as a Deliberate Architectural Decision

There is no absolute rule that every Bounded Context must have different IDs. An organization may have a Party Context or Identity Context owning an enterprise-wide identifier. Other contexts can use that identifier when they genuinely refer to the same agreed-upon concept.

What must be avoided is accidentally sharing database keys or reusing IDs purely for convenience. If an ID is part of an inter-context contract, define:

- Which context issues and owns the ID.
- Whether the ID stays stable across system changes.
- Which contexts are permitted to reference it.
- Rules when records are merged, split, or deleted.
- Who is responsible for maintaining uniqueness and mappings.

## 4. Example: Sales and Fulfillment Using Separate Identifiers

Suppose a customer places an order in Sales Context. When confirmed, Sales emits `SalesOrderConfirmed`. Fulfillment receives the event and creates delivery processing work.

The two contexts have separate models:

~~~text
Sales Context
    SalesOrder
        SalesOrderId
        OrderNumber
        CustomerId
        Lines
        Status

             |
             | SalesOrderConfirmed
             v

Fulfillment Context
    FulfillmentOrder
        FulfillmentOrderId
        SourceSalesOrderId
        PickingTasks
        DeliveryStatus
~~~

Sales owns `SalesOrderId`. Fulfillment owns `FulfillmentOrderId`. Fulfillment stores `SourceSalesOrderId` to know which order originated its work.

If one Sales order creates two shipments or multiple fulfillment orders per warehouse, you cannot assume one `SalesOrderId` corresponds to exactly one `FulfillmentOrderId`. One-to-many cardinality must be reflected in the integration model.

### 4.1. Distinct ID Types in Java

~~~java
public record SalesOrderId(UUID value) {
    public SalesOrderId {
        Objects.requireNonNull(value);
    }
}

public record FulfillmentOrderId(UUID value) {
    public FulfillmentOrderId {
        Objects.requireNonNull(value);
    }
}
~~~

Even though both use `UUID`, wrapper types help the compiler and readers distinguish meaning clearly, preventing accidentally passing `FulfillmentOrderId` into a method expecting `SalesOrderId`.

### 4.2. Events Carry the Publishing Context's Identifier

~~~java
public record SalesOrderConfirmed(
    UUID eventId,
    SalesOrderId salesOrderId,
    OrderNumber orderNumber,
    Instant occurredAt,
    int schemaVersion
) {
}
~~~

The event describes what happened in Sales Context. `salesOrderId` is the order ID owned by Sales. The event does not need to carry the full `SalesOrder` Entity or share Sales's domain classes with Fulfillment.

Selected fields must suffice for the consumer's contract. If Fulfillment needs line-item details, publish the necessary snapshot or expose an appropriate API; never force consumers to access Sales's database directly.

### 4.3. Fulfillment Creates Its Own Internal ID

~~~java
public final class FulfillmentOrder {

    private final FulfillmentOrderId id;
    private final SalesOrderId sourceSalesOrderId;

    public FulfillmentOrder(
        FulfillmentOrderId id,
        SalesOrderId sourceSalesOrderId
    ) {
        this.id = Objects.requireNonNull(id);
        this.sourceSalesOrderId =
            Objects.requireNonNull(sourceSalesOrderId);
    }

    public FulfillmentOrderId id() {
        return id;
    }

    public SalesOrderId sourceSalesOrderId() {
        return sourceSalesOrderId;
    }
}
~~~

Inside Fulfillment, `sourceSalesOrderId` is a reference to the origin. It does not make `SalesOrder` part of the Fulfillment Aggregate.

## 5. Mapping Tables from External ID to Internal ID

### 5.1. When Is a Mapping Table Needed?

A mapping table is useful when a context receives an ID from another system and needs to link it to an internal Entity.

Example:

| Source system | External order ID | Internal fulfillment ID |
|---|---|---|
| SALES | SO-1001 | FUL-9001 |
| SALES | SO-1002 | FUL-9002 |
| PARTNER-A | A-7788 | FUL-9003 |

This table helps Fulfillment look up its Aggregate when receiving messages or callbacks from external sources.

### 5.2. Uniqueness Scope of External IDs

A simple schema could be:

~~~sql
CREATE TABLE external_order_mapping (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_system VARCHAR(80) NOT NULL,
    external_order_id VARCHAR(160) NOT NULL,
    fulfillment_order_id UUID NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_external_order_source
        UNIQUE (
            source_system,
            external_order_id,
            fulfillment_order_id
        ),
    CONSTRAINT uq_fulfillment_order
        UNIQUE (fulfillment_order_id)
);
~~~

The unique constraint on `(source_system, external_order_id, fulfillment_order_id)` prevents duplicate link records. This schema allows one external order to produce multiple Fulfillment Orders, while the unique constraint on `fulfillment_order_id` reflects the assumption in this example that each Fulfillment Order has only one source order.

If the business requires a one-to-one relationship, add a unique constraint on `(source_system, external_order_id)`. If one Fulfillment Order can be created from multiple sources, remove or adjust the unique constraint on `fulfillment_order_id`. The schema must reflect actual cardinality.

### 5.3. Do Not Concatenate IDs as Arbitrary Strings

Avoid constructing keys like:

~~~java
String key = sourceSystem + "-" + externalId;
~~~

If components contain delimiters or differing escaping rules, concatenated keys become ambiguous. Use a two-field composite key or a dedicated Value Object.

~~~java
public record ExternalOrderKey(
    SourceSystem sourceSystem,
    String externalOrderId
) {
    public ExternalOrderKey {
        Objects.requireNonNull(sourceSystem);

        if (externalOrderId == null
            || externalOrderId.isBlank()) {
            throw new IllegalArgumentException(
                "External order id is required"
            );
        }
    }
}
~~~

### 5.4. Mappings Need Lifecycles and Policies

Do not delete a mapping immediately when an Aggregate finishes if callbacks, reconciliations, or support requests may still reference the old ID.

Decide:

- How long is a mapping retained?
- Can the target of a mapping change?
- If a partner changes a code, store an alias or create a new mapping?
- If two records are merged, how is mapping history preserved?
- When a source sends a previously used ID with different contents, how does the system handle it?

Integration identifiers are critical operational data, not merely an auxiliary join column.

## 6. Anti-Corruption Layer Translates Identifiers and Models

### 6.1. Role of the Anti-Corruption Layer

An Anti-Corruption Layer (ACL) protects a Bounded Context's model from external systems' languages and structures. The ACL receives messages, validates structure, and translates data and identifiers into the internal model.

For example, a shipping partner sends:

~~~json
{
  "partnerCode": "CARRIER-A",
  "shipmentRef": "SHIP-77881",
  "merchantOrderRef": "SO-1001",
  "status": "DELIVERED"
}
~~~

Fulfillment should not pass these raw strings into every domain Entity. The adapter can translate them into meaningful types:

~~~java
public record CarrierShipmentId(String value) {
    public CarrierShipmentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Carrier shipment id is required"
            );
        }
    }
}

public record CarrierOrderReference(
    String carrierCode,
    String value
) {
}
~~~

The ACL looks up the mapping from `merchantOrderRef` and `carrierCode`, then invokes behavior on the corresponding internal Aggregate.

### 6.2. Translate at the Boundary, Not Across the Domain Model

If every Entity knows partner ID formats, partner API changes can ripple through the entire domain model. Centralize parsing, validation, and translation in the integration adapter or ACL.

The Domain Model should receive `FulfillmentOrderId`, `CarrierShipmentId`, or validated domain types rather than handling raw JSON and unverified strings.

### 6.3. Do Not Use an ACL to Hide Ambiguous Data

If an external ID matches multiple records, the ACL must not arbitrarily pick the first one. It should reject the message or route it to an error-handling workflow for human or reconciliation resolution.

If a mapping does not yet exist, determine whether to create a new one or wait for another event. Never deduce an Internal ID by casting or string concatenation.

## 7. Identifiers in Public APIs

### 7.1. APIs Should Expose Identifiers with Clear Contracts

An API may return:

~~~json
{
  "id": "ord_01J8Y2WQ4K8...",
  "orderNumber": "SO-2026-00125",
  "status": "CONFIRMED"
}
~~~

Where:

- `id` is the Public ID used to address the resource again.
- `orderNumber` is the human-readable order number.
- `status` is the status exposed by the API.

These two identifiers can differ and serve different purposes. The API must document uniqueness scope, stability, and usage rules for each field.

### 7.2. Do Not Use Mutable Data as Resource IDs

Customer names, emails, phone numbers, or addresses can change. Using them as IDs often causes unstable URLs, complicated rename handling, and personal data exposure risks.

If the business has an immutable, unique, well-governed natural code, it may work as a business identifier. However, verify those properties rather than assuming them.

### 7.3. Public IDs Are Not Secrets

Unguessable IDs do not replace authorization. APIs must still verify the caller has access to the specific resource by tenant, owner, and authorization policy.

Likewise, do not expose an Internal ID merely assuming a UUID cannot be guessed. Decisions about publishing IDs should rest on contracts and ownership boundaries, not unpredictability.

### 7.4. Keep API Contracts Independent of Database Keys

If an API exposes raw sequence keys, migrating databases or changing key-generation strategies can break clients. Stable Public IDs decouple API contracts from persistence details.

Once an ID is published, manage format changes, aliases, and reverse lookups during compatibility windows. Never reuse an old ID for a new resource.

## 8. Identifiers in Domain Events and Messages

### 8.1. Distinguish Entity IDs from Event IDs

An Entity can emit multiple events across its lifecycle:

- `SalesOrderCreated`.
- `SalesOrderConfirmed`.
- `SalesOrderCancelled`.
- `SalesOrderShipped`.

All events may carry the same `SalesOrderId`, yet each event needs its own `EventId` to identify that specific emission.

~~~java
public record EventEnvelope<T>(
    UUID eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    String sourceContext,
    String correlationId,
    String causationId,
    T payload
) {
}
~~~

`eventId` identifies the message; `payload.salesOrderId` identifies the Entity the event describes. Never use the two interchangeably.

### 8.2. Correlation ID and Causation ID

A Correlation ID links multiple messages belonging to the same workflow. For example, an order triggers stock reservation, payment, shipping, and their corresponding responses—all sharing a Correlation ID.

A Causation ID points to the specific message or action that directly caused the current event. It is helpful when tracing causal chains.

Neither is an Entity ID. One correlation can span multiple Entities and multiple Events.

### 8.3. Event Envelope Example

~~~json
{
  "eventId": "evt-91a2",
  "eventType": "SalesOrderConfirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-18T03:00:00Z",
  "sourceContext": "sales",
  "correlationId": "corr-7c11",
  "causationId": "cmd-5521",
  "payload": {
    "salesOrderId": "sales-order-1001",
    "orderNumber": "SO-2026-00125"
  }
}
~~~

Consumers need to know which ID belongs to the issuing source, which identifies the message, and which is used for tracing. Do not collapse all of them into a generic `id` field.

### 8.4. Events Should Carry the Source's Stable Identifier

When a consumer receives an event, `salesOrderId` remains an identifier issued by Sales. The consumer can:

- Store it as a source reference.
- Create a mapping to an internal ID.
- Use it as a lookup key scoped by source.
- Translate it through an ACL before invoking domain behavior.

Consumers should not assume that string is their own database primary key.

## 9. Idempotency Keys Are Neither Entity IDs Nor Event IDs

### 9.1. Why Are Idempotency Keys Needed?

A client may retry the same request due to timeouts, network drops, or missing responses. If every retry creates a new order, the system can generate duplicate transactions.

An Idempotency Key lets the system recognize retries of the same request intent within a defined scope.

Example request:

~~~http
POST /orders
Idempotency-Key: checkout-req-7f91
Content-Type: application/json
~~~

When the client resends the same key within the validity window, the server can return the saved result instead of creating another Order.

### 9.2. Scope of an Idempotency Key

A key should be defined within an explicit scope, such as:

- Client or API credential.
- Tenant.
- Operation or endpoint.
- Retention window.

Using the same key across two different customers must not accidentally collide on one idempotency record unless the scope explicitly permits it.

### 9.3. Storing the Key Alongside a Request Fingerprint

A common implementation:

~~~sql
CREATE TABLE idempotency_record (
    tenant_id VARCHAR(80) NOT NULL,
    operation VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    response_status INTEGER,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_idempotency_scope
        UNIQUE (
            tenant_id,
            operation,
            idempotency_key
        )
);
~~~

`request_hash` detects when a client accidentally reuses the same key for different payload contents. If the key exists with a different `request_hash`, the server should return a contract error rather than returning the cached result for a different request.

### 9.4. Event Deduplication Has a Different Scope

Consumers typically store processed `EventId` values to avoid reprocessing the same message under at-least-once broker delivery. That is message deduplication.

A command's Idempotency Key identifies a client's request intent. An Entity ID identifies an object. An Event ID identifies an event. These three may relate, yet they cannot replace one another.

## 10. Designing Strong Identifier Types in Java

### 10.1. Use Wrapper Types to Prevent Mixing Up IDs

If every ID is a `String` or `UUID`, the compiler cannot catch swapped arguments:

~~~java
void shipOrder(UUID orderId, UUID shipmentId) {
    // ...
}
~~~

Callers can accidentally reverse the two parameters. Wrapper types clarify intent:

~~~java
public record SalesOrderId(UUID value) {
    public SalesOrderId {
        Objects.requireNonNull(value);
    }
}

public record ShipmentId(UUID value) {
    public ShipmentId {
        Objects.requireNonNull(value);
    }
}

void shipOrder(
    SalesOrderId orderId,
    ShipmentId shipmentId
) {
    // ...
}
~~~

The compiler will reject passing `ShipmentId` where `SalesOrderId` is expected.

### 10.2. Do Not Force All IDs into One Interface If Meaning Is Lost

You can create a common marker interface for IDs if it helps a framework or library work. However, do not turn all IDs into an indistinguishable type inside domain APIs.

Type names should reflect context and ownership. `CustomerId` in CRM and `BillingCustomerId` can be distinct types even when both wrap a `UUID`.

### 10.3. Validate Nulls and Formats at the Boundary

When receiving IDs from HTTP or messages, adapters should parse and validate formats before constructing domain types. If an identifier is invalid, return a clear protocol or validation error.

Do not let arbitrary raw strings travel deep into the Domain Model only to fail later in an obscure database query.

## 11. Handling Changes, Merges, and Identifier Lifecycles

### 11.1. Never Reuse IDs

After an Entity is deleted or deactivated, its old ID must not be reused for another Entity. Events, logs, documents, and integrated systems may still reference the old ID.

If data deletion is required, distinguish erasing personal data from reusing identifiers. Tombstones, aliases, or minimal reference records may be needed per retention policies.

### 11.2. When Two Entities Are Merged

For example, two customer profiles are determined to be the same person and must be merged. Do not arbitrarily rewrite every previously published ID.

A workflow can choose one Entity as the surviving canonical record, record an alias from the old ID to the canonical ID, and emit a `CustomerMerged` event. Consuming contexts update their mappings or relationships per policy.

If a context does not need immediate synchronization, define retention windows and how legacy references are handled.

### 11.3. When an External Source Changes an ID

If a partner issues a new code for the same resource, determine whether the new code is an alias for the old resource or represents a distinct resource.

Multiple External References may map to the same Internal ID if the contract permits. Maintain effective statuses, start/end timestamps, or verification sources when reconciliation is needed.

### 11.4. Do Not Use Names or Emails as Default Cross-Context Keys

Names, emails, phone numbers, and addresses can change, collide, or require complex normalization rules. They work well as search or matching attributes, yet should not serve as long-term join keys by default.

If the business genuinely uses a natural code like a tax ID or registration number, verify its uniqueness, scope, ownership, and change rules before adopting it as a business identifier.

## 12. Security and Privacy of Identifiers

### 12.1. IDs Can Leak Information

Sequential IDs can roughly expose record counts or growth rates. An ID embedding customer codes, regions, or timestamps can reveal internal information.

Public identifiers should avoid embedding sensitive data unless a clear business reason requires it.

### 12.2. Unguessable IDs Are Not a Security Mechanism

UUIDs or random strings make resource guessing harder, yet they do not replace:

- Authentication.
- Authorization.
- Tenant checks.
- Ownership checks.
- Audit logs.

APIs must enforce access control per resource. Never assume that knowing an ID grants permission to use it.

### 12.3. Avoid Embedding Personal Data in IDs

Do not encode emails, phone numbers, names, or birth dates into public IDs. Hashing personal data does not automatically anonymize it either; if the input space is small, common inputs can be brute-forced.

Use random or opaque identifiers free of personal meaning, and store identifying data in properly protected fields.

### 12.4. Limit Data in Logs and Events

Logs and events may be retained long-term or replicated across multiple systems. Include only identifiers and attributes needed for processing. Do not add personal data merely for debugging convenience.

## 13. Testing Identifier Contracts and Mappings

### 13.1. Unit Tests for ID Types

Verify:

- Required IDs are non-null.
- Blank values are rejected when policy requires.
- Two distinct ID types cannot be passed interchangeably.
- Wrapper equality works by value as expected.

### 13.2. Integration Tests for Mappings

For external mapping tables, verify:

- The same source and external ID resolve to the exact Internal ID.
- Identical external IDs from two different sources are kept distinct.
- The same source and external ID cannot map to two records if uniqueness is required.
- Missing mappings return an explicit not-found result.
- Callbacks arriving before the mapping-creation event follow policy.
- Mappings are retained after Aggregate completion if needed for reconciliation.

### 13.3. Test Consumers with Duplicate Events

Consumers should receive the same Event ID twice and apply the business side effect only once. Recording processed status must align atomically with Aggregate updates to avoid marking an event processed while business changes fail to commit.

### 13.4. Test Schema and Issuer Changes

If a partner changes ID formats or event versions, contract tests and adapter tests must confirm parsing and mapping still succeed. Never allow field-name or type changes to leak into the consumer's Domain Model.

## 14. Common Mistakes

### Using One `id` Field for Every Kind of Code

This blurs issuing sources and meanings. Use explicit names such as `salesOrderId`, `externalOrderId`, `eventId`, and `idempotencyKey`.

### Using Database Keys as Inter-Context Contracts

Consumers couple to the producer's storage design. Publish a stable contract identifier, or let consumers map source IDs to internal IDs.

### Assuming Identical IDs Mean the Same Entity

Two contexts may share identical ID strings yet manage different concepts. Always identify source context and uniqueness scope.

### Using Emails or Names as Keys

These attributes can change or collide. Use stable identifiers and keep emails/names as domain attributes.

### Letting External IDs Penetrate Every Domain Layer

This couples internal models to partner formats. Translate at the ACL or adapter.

### Omitting Unique Constraints on Mappings

Checking duplicates in application code fails under concurrent message delivery. The database must enforce uniqueness within the defined scope.

### Confusing Event ID with Aggregate ID

An Aggregate emits many events. Using Aggregate ID as the deduplication key causes consumers to drop valid subsequent events for the same Aggregate.

### Confusing Idempotency Key with Event ID

One command can produce multiple events; one event can be delivered multiple times. The two keys protect different boundaries.

### Treating Public IDs as Secrets

IDs do not replace authorization. Always verify resource and tenant permissions.

### Sharing Global IDs Without an Owner

A global ID needs an issuing context, uniqueness rules, and lifecycle governance. Otherwise, it becomes hidden coupling across contexts.

## 15. Practice Exercise: Integrating Orders with Shipping Partners

An e-commerce platform integrates with two shipping partners. Sales issues `SalesOrderId` and `OrderNumber`. Fulfillment generates `FulfillmentOrderId`. Each partner issues its own `CarrierShipmentId` and sends delivery status callbacks.

Carry out the following:

1. Identify all ID types across Sales, Fulfillment, and partner systems.
2. Decide which IDs are published in the platform's API.
3. Design the `SalesOrderConfirmed` event with source identifiers and needed metadata.
4. Design a mapping table for `SalesOrderId` and `CarrierShipmentId`.
5. Define the uniqueness scope of external IDs per partner.
6. Design an ACL translating partner callbacks into Fulfillment domain commands.
7. Distinguish Event ID, Correlation ID, and Idempotency Key.
8. Write tests for duplicate callbacks, missing external IDs, and identical codes from two partners.
9. Define how to handle a partner changing a shipment code or sending late callbacks.

### 15.1. Suggested Mapping Model

~~~java
public record CarrierShipmentReference(
    String carrierCode,
    String externalShipmentId
) {
    public CarrierShipmentReference {
        if (carrierCode == null || carrierCode.isBlank()) {
            throw new IllegalArgumentException(
                "Carrier code is required"
            );
        }

        if (externalShipmentId == null
            || externalShipmentId.isBlank()) {
            throw new IllegalArgumentException(
                "External shipment id is required"
            );
        }
    }
}
~~~

A mapping can store:

| Field | Meaning |
|---|---|
| `carrier_code` | Issuing source of the ID |
| `external_shipment_id` | Shipment code assigned by the partner |
| `fulfillment_order_id` | Internal Aggregate to resolve |
| `created_at` | Timestamp when mapping was created |
| `status` | Active status if alias management is needed |

If one Fulfillment Order has multiple shipments, the mapping must reflect one-to-many cardinality. If an external shipment can be relinked after reconciliation, define explicit update and audit rules.

## 16. Cross-Context Identifier Design Checklist

Before publishing or accepting an ID, check:

- Is the Entity or resource identified by the ID clearly defined?
- Are the issuing and owning contexts identified?
- Is the uniqueness scope explicitly defined?
- Are Internal IDs distinguished from business numbers and external IDs?
- Does the Public ID have a stable contract independent of database keys?
- Do consumers avoid treating external IDs as their own internal keys?
- Do mappings include source/tenant scope and suitable unique constraints?
- Does an ACL translate formats and language at the integration boundary?
- Do Event ID, Aggregate ID, Correlation ID, and Idempotency Key have distinct purposes?
- Are duplicate callbacks or messages handled idempotently?
- Are merge, alias, code-change, and mapping retention rules clear?
- Are IDs free of unnecessary personal data?
- Is authorization checked separately rather than relying on possessing an ID?
- Are there unit and integration tests for parsing, mapping, uniqueness, and deduplication?

## Conclusion

Internal identifiers help a Bounded Context manage Entities within its own model and lifecycle. Exchanged identifiers are part of an integration contract and require explicit issuing sources, uniqueness scopes, semantics, and lifecycle policies. The two identifiers may share values if designed deliberately, yet they should never be assumed identical by default.

When contexts have distinct models, let the owning context issue Internal IDs and let consumers store External References or map them to their own internal IDs. An ACL handles data and identifier translation at the boundary. Event IDs, Correlation IDs, and Idempotency Keys must stay distinct from Entity IDs to handle messaging, tracing, and retries properly.

Good identifier design enables Bounded Contexts to collaborate without sharing storage keys or coupling to each other's internals. Always answer clearly: who issues the ID, where is it unique, who owns it, and how must receivers use it?
