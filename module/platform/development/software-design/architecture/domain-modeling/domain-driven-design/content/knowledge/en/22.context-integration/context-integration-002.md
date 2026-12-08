# Translating Terms Across Contexts Without Merging Models

In a large system, multiple departments talk about the same object without necessarily understanding it in the same way. Sales views an **Order** as a purchase commitment between a customer and the business; shipping views it as an instruction to pack and ship; accounting views it as the basis for recognizing revenue or receivables. Forcing everyone to share a single `Order` class with one set of fields and one set of rules gradually fills the model with conflicting meanings.

Domain-Driven Design (DDD) solves this by letting each **Bounded Context** maintain its own model and **Ubiquitous Language**. When contexts need to communicate, they translate information across a deliberate integration boundary. Translation preserves the meaning needed by the receiver without forcing both sides to merge their models.

The goal is not merely renaming a field from `salesOrderId` to `orderId`. The goal is to understand what concept each side is talking about, which rules apply, and what information can be handed over. One context can emit events or data contracts; the other context interprets them into its own concepts.

## 1. Why Does Each Bounded Context Need Its Own Language?

A **Bounded Context** is the boundary within which a consistent model and language apply. A term can carry different meanings in different contexts without anything being wrong.

Example in an e-commerce business:

| Term | Sales Context | Shipping Context | Accounting Context |
|---|---|---|---|
| Order | A purchase request accepted under sales policies | A request requiring packing and delivery | A document or basis for recording financial transactions |
| Customer | The person or organization buying goods | May not be the parcel recipient | The party responsible for payment or the contract counterparty |
| Address | Billing address or delivery address chosen by the buyer | Verified delivery drop-off point with access instructions | Legal address or invoicing address |
| Completed | Order finished according to the sales workflow | Parcel successfully delivered | Accounting recognition conditions have been met |
| Cancelled | Sales transaction cancelled under policy | Delivery request halted or recalled | Ledger entries may require separate reversal or adjustment |

A textually identical term does not prove two contexts share the same concept. Conversely, two different terms may describe the same event or equivalent piece of information.

### 1.1. A Shared Language Scoped to a Context

Ubiquitous Language helps domain experts and developers within a context use the same terminology in discussions, code, and tests. It does not require the entire enterprise to use a single dictionary for every model.

When Sales says "order confirmed," Shipping may only need to know that a "delivery request has been created" with a valid shipping address. Shipping does not necessarily need every concept about promotional pricing, return policies, or credit limits. It needs a message tailored to shipping responsibilities.

Keeping separate languages helps:

- Each context model only the rules it owns.
- Changes in one context propagate less frequently to other contexts.
- Avoid a massive model containing fields meaningful only to a few departments.
- Clarify who is responsible for data and decisions.
- Turn integration into a testable contract rather than sharing internal objects.

### 1.2. Integration Does Not Mean Identical Models

Two contexts can exchange information without sharing entities, aggregates, or database schemas. The sending context is responsible for stating what happened or providing a published contract. The receiving context is responsible for translating that information into its own model.

For example, Sales has `SalesOrder` while Shipping has `Shipment`. A `SalesOrder` is not a `Shipment`; confirming an order may trigger a request to create a shipment, but the two objects have different lifecycles and rules.

```mermaid
flowchart LR
    subgraph SALES[Sales Context]
        SO[SalesOrder]
        SE[OrderConfirmed event]
        SO --> SE
    end
    subgraph BOUNDARY[Integration Boundary]
        CONTRACT[Published Contract]
        MAP[Translator / ACL]
        CONTRACT --> MAP
    end
    subgraph SHIPPING[Shipping Context]
        SR[ShipmentRequest]
        SH[Shipment]
        SR --> SH
    end
    SE --> CONTRACT
    MAP --> SR
```

This diagram illustrates the direction of concept translation. It does not require every system to use a message broker or deploy an ACL as a separate microservice.

## 2. Translating Terms Means Translating Semantics

An integration boundary must translate both data and meaning. Renaming fields is only a small part.

Suppose Sales sends:

```json
{
  "salesOrderId": "SO-1042",
  "status": "CONFIRMED",
  "buyerId": "CUS-77",
  "deliveryAddress": {
    "line1": "12 Nguyen Hue",
    "city": "Ho Chi Minh City"
  },
  "items": [
    { "sku": "SKU-9", "quantity": 2 }
  ]
}
```

Shipping needs to decide whether a delivery request can be created. It may need:

- The sales order reference for traceability.
- The recipient and delivery contact details, not necessarily the buyer.
- The delivery address normalized according to Shipping's address rules.
- The items to deliver, quantities, and special handling requirements.
- Expected delivery window or committed service level.
- A deduplication key.

Shipping can model this differently:

```java
public record ShipmentRequest(
    SalesReference salesReference,
    Recipient recipient,
    DeliveryAddress destination,
    List<ParcelLine> lines,
    DeliveryServiceLevel serviceLevel,
    Instant requestedAt
) {}
```

`ShipmentRequest` does not copy the entire `SalesOrder`. It expresses the subset of information Shipping needs to start its own workflow. `SalesReference` is a reference to the origin, without turning `SalesOrder` into an aggregate inside Shipping.

### 2.1. Questions to Answer When Translating

For each concept crossing a boundary, ask:

1. What does the concept actually mean in the sending context?
2. What decision or action does the receiving context need to take?
3. What information is necessary for that decision?
4. Which rules apply only in the sending context and should not cross over to the receiver?
5. Which data must be transformed, enriched, normalized, or rejected?
6. If exact mapping is not possible, what will the system do?
7. Who owns the definition and changes to the contract?

A good translation may drop irrelevant fields, reshape structures, split one concept into multiple values, or aggregate multiple sources into a new concept. What must be preserved is sufficient meaning for the receiving context's behavior.

### 2.2. Do Not Carry Entire Internal Models Across the Boundary

Avoid directly sending JPA entities, aggregate objects, internal domain event objects, or DTOs coupled to the source context's packages. If the receiver imports internal classes of the sender, the two contexts are coupled at the source-code level even if they have separate databases.

Publish deliberate contracts such as API schemas, message schemas, or a Published Language. The contract is the managed communication surface; the internal domain model remains owned by the source context.

## 3. Context Maps and Relationships Between Contexts

A **Context Map** describes Bounded Contexts and the integration relationships between them. It helps teams understand which context supplies data, which consumes it, who holds authority over the contract, and the degree of dependency between parties.

Common relationships in DDD:

| Pattern | Meaning | Implication for Translation |
|---|---|---|
| Customer-Supplier | Upstream supplies capabilities to downstream; both can coordinate requirements | Requires a contract and change-negotiation mechanism; downstream can build a translator |
| Anti-Corruption Layer (ACL) | Downstream builds a translation layer to shield its model from an external model | Translates semantics, data, and errors at the boundary |
| Conformist | Downstream adopts the upstream model and language | Less translation, though downstream is impacted when upstream changes |
| Published Language | Parties communicate using a documented, published language/contract | Schemas must have clear semantics, versioning, and a change process |
| Shared Kernel | A small piece of model or code shared and co-evolved by two contexts | Share only truly stable parts; avoid turning the whole model into a shared library |
| Open Host Service | Upstream provides a public interface for multiple downstreams to integrate with | Interface must be stable, documented, and semantically clear |

These patterns describe organizational and integration relationships. They are not mutually exclusive choices; a context map can combine Published Language with an ACL, or a downstream may act as Conformist toward one upstream while protecting itself from another context with an ACL.

### 3.1. Upstream and Downstream

Upstream is the context that influences the data or contract used by another context. Downstream is the context that depends on that information or capability. This is a dependency relationship, not a judgment of hierarchy or team importance.

For example, Sales emits `OrderConfirmed`; Shipping consumes the event to create a shipment request. Sales is upstream with respect to this event contract, and Shipping is downstream. Shipping still owns its `Shipment` model and rules for carrier assignment, packing, and delivery.

### 3.2. Context Maps Help Determine Where Translators Live

A translator usually sits on the side that needs to protect its model from how another context expresses concepts. With an ACL, the downstream controls the translation layer and decides how external information is understood in its domain.

A translator does not always need to live in a standalone service. It can be:

- An adapter in the downstream's application/infrastructure layer.
- A separate integration module within the same codebase.
- A consumer/anti-corruption component adjacent to a message broker.
- A gateway translating between an API and an internal model.

Choose the placement based on model ownership, deployment, and operational needs. What matters is a clear boundary where the receiving context's domain model does not depend directly on the sending context's internal data types.

## 4. Anti-Corruption Layer (ACL)

An **Anti-Corruption Layer** is a translation layer that protects a context's model and language from unwanted influence from another context or legacy system. The ACL receives external interfaces, interprets the data, and translates it into commands, value objects, or domain concepts of the internal context.

An ACL is especially useful when:

- Upstream uses terms or structures ill-suited to the downstream's domain.
- A legacy system has a complex or inconsistent data model.
- External APIs change on an independent schedule outside downstream control.
- Downstream must preserve its own rules and refuses to import partner models.
- An external contract contains many details irrelevant to internal use cases.

### 4.1. Typical Components of an ACL

An ACL may include several components, though not all are mandatory:

- **External client/adapter:** communicates with APIs, message brokers, or legacy systems.
- **Contract DTO:** represents the external payload.
- **Translator/mapper:** converts structures and meanings into the internal model.
- **Anti-corruption policy:** decides how to handle unsupported values, unknown statuses, or missing information.
- **Error translator:** converts communication errors into outcomes or errors suited to downstream.
- **Observability:** records versions, correlation IDs, mapping failures, and operational diagnostics.

Do not make domain objects parse JSON, make HTTP calls, or understand provider error codes. Those responsibilities belong to the adapter/ACL.

### 4.2. Example Sales-to-Shipping Translator

Contract received from Sales:

```java
public record OrderConfirmedV1(
    String eventId,
    String salesOrderId,
    String buyerId,
    String buyerName,
    AddressPayload deliveryAddress,
    List<ConfirmedLinePayload> lines,
    String deliveryPromise,
    Instant confirmedAt
) {}
```

Shipping model:

```java
public record Recipient(String name, ContactDetails contact) {}

public record DeliveryAddress(
    String street,
    String locality,
    String postalCode,
    CountryCode country
) {}

public record ParcelLine(Sku sku, PositiveQuantity quantity) {}

public record ShipmentRequest(
    SalesReference salesReference,
    Recipient recipient,
    DeliveryAddress destination,
    List<ParcelLine> lines,
    DeliveryServiceLevel serviceLevel
) {}
```

Translator converting between them:

```java
public final class SalesOrderTranslator {
    public ShipmentRequest toShipmentRequest(OrderConfirmedV1 event) {
        Recipient recipient = new Recipient(
            event.buyerName(),
            ContactDetails.fromBuyerReference(event.buyerId())
        );

        DeliveryAddress destination = DeliveryAddress.fromExternal(
            event.deliveryAddress().streetLine(),
            event.deliveryAddress().cityName(),
            event.deliveryAddress().postalCode(),
            event.deliveryAddress().countryCode()
        );

        List<ParcelLine> lines = event.lines().stream()
            .map(line -> new ParcelLine(
                Sku.from(line.sku()),
                PositiveQuantity.of(line.quantity())
            ))
            .toList();

        return new ShipmentRequest(
            SalesReference.from(event.salesOrderId()),
            recipient,
            destination,
            lines,
            DeliveryServiceLevel.fromSalesPromise(event.deliveryPromise())
        );
    }
}
```

This is pseudo-code illustrating translation responsibility; in a real system, contact details might be sent in the event or retrieved via a dedicated port. Do not default to using the buyer as the recipient if Sales lets buyers specify a different recipient. The example shows that a translator must map by meaning, not merely rename fields.

### 4.3. Mapping Failures Must Be Handled Deliberately

Suppose Sales sends `deliveryPromise = "SAME_DAY_PLUS"`, which Shipping does not yet support. Several options exist:

- Reject the event and send it to dead-letter/quarantine for handling if a shipment cannot be safely created.
- Map to a more general service level, only when domain experts confirm equivalent semantics.
- Create a `NEEDS_MANUAL_REVIEW` state if the business permits holding requests pending resolution.
- Add the new capability in Shipping before enabling the new value in Sales.

Do not silently map unknown values to `STANDARD` just to avoid errors. That can violate delivery commitments. Unknown values require an explicit policy, logging, and observability.

## 5. Translating Easily Confused Terms

### 5.1. Order Is Not Necessarily a Single Shared Concept

In Sales, `SalesOrder` may contain:

- Buyer, prices, discounts, and taxes.
- Line items from the sales catalog.
- Payment terms.
- Confirmation and cancellation states under sales policy.

In Shipping, `Shipment` may contain:

- Recipient and delivery address.
- Parcels, weight, and dimensions.
- Carrier, service level, and tracking number.
- Pickup, in-transit, delivery-failed, and delivered statuses.

A sales order may produce one or more shipments. A single shipment may consolidate items from multiple orders if fulfillment policy allows. Therefore, the `SalesOrder -> Shipment` mapping is not necessarily one-to-one.

### 5.2. Customer, Buyer, Recipient, and Payer

One person can play multiple roles, yet those roles are not identical:

| Concept | Meaning in Corresponding Context |
|---|---|
| Buyer | The person placing the purchase |
| Recipient | The person receiving the parcel |
| Payer | The party responsible for payment |
| Account Holder | The entity owning the account or contractual relationship |
| Customer | A term defined by each context; must examine which specific role is meant |

If an event only sends `customerId`, Shipping should not assume that is the recipient. The contract must carry recipient details or a reference Shipping can resolve under agreed rules.

### 5.3. Address Can Carry Different Semantics

Billing address, legal address, and delivery address may all contain street, city, and country, yet have different validation rules and purposes.

- Billing Address may require a legal entity name and postal code for invoicing.
- Legal Address may require a registered statutory address.
- Delivery Address may require drop-off instructions, receiving hours, gate access, or coordinates.

Avoid creating a system-wide `Address` with dozens of optional fields when contexts have different rules. Keep `BillingAddress`, `LegalAddress`, and `DeliveryAddress` in their owning contexts, then translate across contracts.

### 5.4. Statuses Should Not Be Mapped Mechanically by Name

`COMPLETED` in Sales may not equate to `DELIVERED` in Shipping or `POSTED` in Accounting. An explicit mapping might look like:

| Sales Event/Status | Shipping Interpretation | Accounting Interpretation |
|---|---|---|
| `ORDER_CONFIRMED` | Create shipment request if data is sufficient | Record order status per accounting workflow |
| `ORDER_CANCELLED` | Request shipment cancellation if not yet delivered; otherwise trigger exception/return workflow | Evaluate refund or adjustment entry |
| `ORDER_COMPLETED` | Do not infer shipment was delivered unless the contract guarantees it | Do not infer all recognition conditions are fulfilled |

Status mapping must be based on business events and conditions, not simply comparing enum names.

## 6. Published Language and Integration Contracts

**Published Language** is a documented, published language or contract used for communication across contexts or external systems. It can be a REST API schema, message schema, event contract, or standardized data model for a specific purpose.

Published Language is not the upstream's entire domain model. It is the communication interface designed for others to understand and evolve under contract governance.

### 6.1. Contracts Should Clearly Express Events or Intent

An event should use past tense to express what has occurred, such as `OrderConfirmed`, `PaymentCaptured`, `ShipmentDelivered`. A command expresses an intent asking the receiver to act, such as `RequestShipment`, `CancelShipment`.

Do not confuse events with commands:

- Event: Sales has confirmed the order; consumers may react.
- Command: asks Shipping to create a shipment; Shipping may accept or reject.

If Sales only emits `OrderConfirmed`, Shipping should not interpret that as a shipment already having been created. It has simply received information to decide on creating a delivery request under its own rules.

### 6.2. Contract DTOs Are Not Domain Entities

Contract DTOs are designed for communication compatibility. They may contain:

- Version or schema version fields.
- Event identifiers and correlation IDs.
- Occurrence timestamps and source producer.
- Extensible enum values with expansion rules.
- Clearly defined optional fields and defaults.
- Metadata for tracing or tenant scope.

Domain entities have identity, behavior, invariants, and lifecycles. Do not use contract DTOs as entities merely to reduce mapping.

### 6.3. Schema Evolution

Integration contracts evolve. When adding fields, changing enums, or shifting semantics, evaluate compatibility:

- **Backward compatible:** old consumers can still read new messages under agreed conventions.
- **Forward compatible:** new consumers can read old messages and handle missing fields.
- **Breaking change:** consumers must change to understand the new contract or changed semantics.

Some guidelines:

- Adding optional fields with clear defaults is usually safer than changing the meaning of existing fields.
- Consumers should handle unknown enum values according to a designed policy.
- Never change units of measure or currency without versioning/redefining the contract.
- Never repurpose an existing field with new semantics.
- Version the contract when changes cannot remain backward compatible.
- Maintain a transition period and deprecation plan for old versions.

### 6.4. Avoid Prematurely Creating a Global Canonical Data Model

A single canonical data model shared across every context may reduce mappings initially, yet easily degrades into a compromise model. It tends to accumulate fields with conflicting semantics, forcing every context to understand irrelevant parts.

Published Language can standardize a specific contract, such as the `OrderConfirmedV1` event, without standardizing the enterprise's entire `Order`. Standardize communication contracts where clear value exists while keeping internal domain models independent.

## 7. ACL, Conformist, and Shared Kernel: Choosing an Integration Approach

Not every relationship needs an ACL. Choose a pattern based on control, model divergence, and maintenance cost.

### 7.1. When to Use an ACL

An ACL fits when downstream must protect its model from incompatible semantics, legacy data, or unstable contracts. It is particularly useful when upstream cannot change to fit downstream needs.

ACL costs include mapping code, contract testing, error monitoring, and version management. If two contexts exchange only a tiny contract, a simple adapter may suffice; do not build a generalized translation framework.

### 7.2. When Conformist Is Acceptable

Conformist is an option when downstream adopts the upstream model because translation costs outweigh benefits, or upstream is an established standard downstream must follow.

This does not mean downstream's domain must import every internal class. Downstream can still use an adapter to map the published contract into minimal internal types. Conformist is about accepting upstream semantics, not necessarily sharing the same object graph or database.

### 7.3. Shared Kernel Must Stay Very Small

A Shared Kernel is a small subset of a model or code shared by two contexts that must coordinate changes. It can work for a truly stable set of concepts understood identically by both sides.

Risk arises when a shared kernel expands into a shared domain library for everything. A change in one context then forces multiple contexts to release simultaneously; each party's language gets locked into a single shared model.

If you only need to share primitive types or communication schemas, consider Published Language or a contract library instead of sharing entities/aggregates. Even with a shared kernel, keep context-specific rules out of the shared part.

## 8. Integration via Synchronous API vs. Domain Events

There are two common integration styles. Both require semantic translation at the boundary.

### 8.1. Synchronous API

The receiving context calls the providing context's API to retrieve data or request an action. For example, Shipping calls Sales to query order details before creating a shipment.

Advantages:

- Can obtain the result immediately within the same processing flow.
- Suitable when the use case truly requires fresh data at decision time.
- Request/response contracts are easy to specify for a single operation.

Limitations:

- Introduces availability and latency coupling between the two contexts.
- Upstream failures can cause downstream use cases to fail.
- Sequential API calls can prolong transactions or requests.
- Can turn downstream into a pass-through query proxy of upstream if needs are not clarified.

Avoid keeping a downstream database transaction open while waiting on an external API whenever possible. Load required data beforehand or model the workflow asynchronously.

### 8.2. Domain Event / Integration Event

A context emits an event after a business change has been accepted. Consumers receive the event, translate it into their own model, and execute corresponding behavior.

Example:

```text
Sales: OrderConfirmed
       |
       v
Integration Event Contract
       |
       v
Shipping ACL / Translator
       |
       v
Shipping: Create ShipmentRequest
```

Advantages:

- Reduces synchronous coupling.
- Consumers can process at their own pace.
- One event can serve multiple consumers with separate models.
- Makes event-driven business process expansion easier.

Limitations:

- Consumers may receive events late or as duplicates.
- Event ordering must be defined per aggregate/partition when significant.
- Event contracts must be version-managed.
- Downstream state may be eventually consistent rather than immediate.

Consumers should be idempotent, using `eventId` or business keys to avoid creating duplicate shipments. If event publishing must align atomically with the source transaction, consider a transactional outbox.

### 8.3. An Event Is Not a Dump of the Entire Aggregate

Do not emit an event containing every aggregate field merely for consumer convenience. Send enough data for consumers to process the published contract. If a consumer needs extra data, consider a query API or another deliberate event.

Oversized payloads containing internal details make upstream hard to evolve, couple downstream to irrelevant structures, and increase data exposure risk.

## 9. Handling Data That Cannot Be Mapped Directly

In real integrations, contracts may contain missing, invalid, unsupported, or differently meant data.

### 9.1. Missing Fields

If Shipping requires a delivery address yet the event omits it, the system must have a clear policy:

- Reject shipment creation and ask Sales to supply it.
- Create a shipment request in a pending-details status if the business allows.
- Look up the address via a published API if authorized and an appropriate source exists.

Do not substitute the billing address as the delivery address without an explicit confirmed rule.

### 9.2. Unknown Enum Values

A JSON enum may expand in the future. Consumers should handle unknown values semantically:

- If the value does not affect decisions, retain it as an opaque string or ignore per contract.
- If the value governs a safety-critical behavior, reject or route to manual processing.
- If a default mapping exists, that default must be approved by the domain owner.

Avoid deserializing directly into a closed enum that crashes the consumer without a dead-letter policy. Also avoid silently mapping every unknown value to a default state.

### 9.3. Units of Measure and Currency

`weight = 2` could be kilograms or pounds; `amount = 100` could be USD or VND. Contracts must state units and currency explicitly. Translators must convert using confirmed rules rather than guessing.

When converting units, specify precision and rounding rules. If exchange rates are needed, record the rate and effective timestamp so decisions are reproducible.

### 9.4. Time and Timezones

Contexts may use local time or UTC. Contracts should distinguish instants from local dates/times, timezones, and effective dates. For instance, "deliver before 17:00 tomorrow" requires the delivery location's timezone, not just a contextless timestamp.

## 10. Error Handling Across Context Boundaries

Upstream errors should not be propagated verbatim as internal downstream exceptions. The ACL should classify and translate them:

| External Error | Downstream Interpretation |
|---|---|
| HTTP 404 for SalesOrder | Source order reference missing; shipment creation use case may reject or wait for sync |
| HTTP 429 / rate limit | Transient dependency error; retry with backoff per contract |
| HTTP 5xx / timeout | Upstream could not confirm; do not infer the order does not exist |
| Unknown status in event | Unsupported mapping; quarantine/manual review or approved policy |
| Missing required delivery address | Contract/data quality error; do not infer another address |
| Duplicate event | Ignore or return already-processed outcome based on idempotency key |

Distinguish "upstream did not respond" from "upstream confirmed nonexistence." A timeout is not a not-found error. Turning a timeout into `OrderNotFound` can drive incorrect behavior and mask incidents.

### 10.1. Retries Must Be Semantic-Aware

Retries fit transient failures and idempotent operations. Do not retry contract errors or unmappable data indefinitely. Use retry limits, backoff, dead-letter queues, and controlled replay procedures.

### 10.2. Correlation and Tracing

Propagate necessary identifiers across boundaries such as `eventId`, `correlationId`, `causationId`, and source references. They enable tracing a decision across multiple contexts without requiring shared internal entity IDs.

## 11. Testing Translators and Integration Contracts

Translators are critical boundary components, since a wrong mapping can produce incorrect business decisions even when both services run normally.

### 11.1. Mapping Unit Tests

Verify:

- Source IDs are preserved accurately as references.
- Buyer and recipient are properly distinguished.
- Addresses map to the right address type.
- Quantities, currencies, units, and timezones are interpreted correctly.
- Statuses/events map only when semantics match.
- Missing fields or unknown values follow policy.
- Unnecessary or sensitive information is not passed through.

Example:

```java
class SalesOrderTranslatorTest {
    @Test
    void mapsConfirmedOrderToShipmentRequest() {
        OrderConfirmedV1 event = confirmedOrderEvent();

        ShipmentRequest request = new SalesOrderTranslator()
            .toShipmentRequest(event);

        assertEquals("SO-1042", request.salesReference().value());
        assertEquals("12 Nguyen Hue", request.destination().street());
        assertEquals(2, request.lines().getFirst().quantity().value());
    }
}
```

### 11.2. Contract Tests

Contract tests verify that producers emit the published schema/semantics and consumers understand that contract. Checks can include:

- Required/optional fields.
- Enum and unknown value behavior.
- Schema compatibility across versions.
- Timestamps, currencies, and units of measure.
- Realistic sample payloads accepted by consumers.
- Idempotency and event ordering rules if required by the contract.

### 11.3. Consumer-Driven Contracts

In some organizations, downstreams publish communication expectations as contract tests; upstreams run verification to see whether changes break consumers. This is useful when multiple consumers depend on the same API. However, contract tests do not replace domain experts confirming semantics. A schema can remain structurally compatible while changing the meaning of `status`.

### 11.4. Testing Mapping Failures and Operations

Beyond happy paths, test unknown enums, missing fields, unsupported currencies, invalid addresses, duplicate events, timeouts, and schema errors. Verify errors are logged, tagged with correlation IDs, and routed to appropriate retry or quarantine mechanisms.

## 12. Managing Change as a Context Evolves

A context has the right to evolve its internal model without requiring every consumer to change. When changing published contracts, however, compatibility must be managed.

A change workflow can include:

1. Domain owner defines changes in semantics or data.
2. Contract owner assesses impact on consumers.
3. Add fields/versions or create a new contract if a breaking change is needed.
4. Publish documentation, sample payloads, and transition timelines.
5. Consumers update translators and contract tests.
6. Monitor usage of the old version.
7. Retire the old version after consumers have migrated.

Do not change the meaning of an existing field while keeping the same name and version. That is a subtle breaking change because schemas still validate.

### 12.1. Consumers Are Responsible for Their Own Models

If Sales changes its internal `Address` structure, Shipping only needs to update its translator when the public contract changes. Shipping's `DeliveryAddress` domain type does not necessarily need to change. This is a key benefit of separating contracts from internal models.

### 12.2. Avoid Automatic Bidirectional Mapping

A clean inverse transformation does not always exist. `Shipment` may hold details unknown to `SalesOrder`; one `SalesOrder` may produce multiple shipments. Therefore, do not automatically build `toSalesOrder()` from `Shipment` just because `toShipmentRequest()` exists.

If a context needs to send data back, define a distinct event or command with clear semantics, such as `ShipmentDelivered` or `ReportDeliveryException`. Each integration direction can have its own contract and translator.

## 13. Organizing Code for Integration Boundaries

A possible package organization on the Shipping side:

```text
shipping
├── domain
│   ├── model
│   │   ├── Shipment.java
│   │   ├── DeliveryAddress.java
│   │   └── Recipient.java
│   └── policy
│       └── DeliveryEligibilityPolicy.java
├── application
│   └── usecase
│       └── CreateShipmentFromSalesOrder.java
└── infrastructure
    └── integration
        └── sales
            ├── OrderConfirmedV1.java
            ├── SalesOrderTranslator.java
            ├── SalesEventConsumer.java
            └── SalesContractErrorHandler.java
```

Contract DTOs and translators live at the integration/infrastructure boundary. Application receives `ShipmentRequest` or internal commands. Domain works exclusively with `DeliveryAddress`, `Recipient`, `Shipment`, and Shipping types.

In a modular monolith, modules can reside in the same process while preserving package/module boundaries. In microservices, boundaries are further reinforced by API/message contracts and data ownership. Separating processes does not automatically create proper bounded contexts; clear delineation of models and responsibilities is what matters.

## 14. When to Choose Shared Kernel, Published Language, or ACL?

| Question | Option to Consider |
|---|---|
| Do two contexts share a very small, stable model slice with truly identical meaning? | Shared Kernel with joint ownership and coordinated change process |
| Do multiple consumers need a stable communication contract published by upstream? | Published Language / Open Host Service |
| Does downstream need to shield its model from legacy or incompatible semantics? | Anti-Corruption Layer |
| Does downstream accept upstream semantics due to lack of authority or benefit in translating? | Conformist |
| Can both sides coordinate requirements and prioritize contract changes? | Customer-Supplier |

Patterns can be combined. For example, upstream provides a Published Language; downstream uses an ACL to translate that contract into its internal domain model. If two contexts co-manage a small kernel, the remaining parts can still be translated independently.

## 15. Common Mistakes

**Sharing a single entity across contexts.** A global `Order` often merges incompatible states and rules. Let each context keep its own model and share only necessary contracts.

**Only renaming fields without translating semantics.** `customerId` is not automatically a recipient ID; `COMPLETED` is not automatically `DELIVERED`. Understand the concepts and rules on both sides.

**Putting domain entities into messages/APIs.** This couples consumers to the producer's internal structure and frameworks. Use Published Language or contract DTOs.

**Creating an enterprise-wide canonical model too early.** A shared model can become a compromise forcing every context into one interpretation. Standardize contracts around concrete integration needs.

**Placing the ACL inside the source context when downstream needs protection.** The anti-corruption layer typically belongs on the downstream side because it decides how external data is ingested and translated.

**Arbitrarily mapping unknown values to defaults.** This can turn an express delivery commitment into standard shipping or misinterpret payment statuses. Reject, quarantine, or handle manually per policy.

**Treating timeouts as not-found.** Receiving no response does not mean data does not exist. Separate communication errors from business errors.

**Assuming mappings are always one-to-one and bidirectional.** One sales order can yield many shipments; a shipment can consolidate multiple orders. Model the actual cardinality.

**Failing to version contracts.** Changing semantics without compatibility management can cause consumers to make wrong decisions even while payloads still parse.

**Testing only schemas, not meaning.** A contract can be structurally valid while mapping buyer to recipient or using the wrong currency. Unit test translators and confirm domain semantics.

**Turning translators into catch-all domain services.** Translators should stay focused on the boundary; do not turn them into a home for internal Shipping or Sales rules.

## 16. Process for Designing Cross-Context Translation

1. **Identify the two Bounded Contexts.** Document each side's owner, purpose, model, and language.
2. **Identify integration needs.** What must the receiver do upon receiving information: query, create a request, update status, or react to an event?
3. **Clarify source semantics.** Consult domain experts on the meaning of terms, statuses, timestamps, and data.
4. **Define target semantics.** Which concepts, rules, and minimal data does the receiver need?
5. **Design Published Language/contract.** Choose suitable events, commands, or API schemas; do not export entire internal models.
6. **Build deliberate mappings.** Document source fields, target concepts, transformations, units, defaults, and unmappable cases.
7. **Select Context Map patterns.** ACL, Conformist, Customer-Supplier, Shared Kernel, or Open Host Service based on ownership and divergence.
8. **Place the translator at the boundary.** Ensure the target domain does not import source models.
9. **Design error handling and contract evolution.** Specify unknown values, retries, idempotency, versioning, and deprecation.
10. **Test semantics.** Unit test mappings, contract test producer/consumer, and integration test key workflows.
11. **Monitor operations.** Use correlation IDs, mapping failure metrics, dead-letter handling, and replay procedures.

## 17. Review Checklist

Before finalizing an integration boundary, verify:

- Does each context have a clearly described separate language and model?
- Have identical terms with different meanings been identified?
- Does the contract express events/intent rather than exposing internal entities?
- Does the receiver have its own internal model and a clear translator?
- Does the mapping accurately translate semantics, units, statuses, and roles?
- Are one-to-many or many-to-one relationships modeled properly?
- Are there policies for unknown values and missing data?
- Is the ACL placed on the side whose model needs protection?
- Does the contract have versioning and a compatible change process?
- Do events have idempotency, correlation, and appropriate retry policies?
- Are timeouts distinguished from not-found and business rejections?
- Are there mapping tests, contract tests, and operational failure tests?
- Are there metrics and procedures for handling unmappable messages?
- Are you avoiding building a shared/canonical model larger than actual needs?

## 18. Self-Check Questions

1. Why can the same term `Order` carry different meanings in Sales and Shipping?
2. Does Ubiquitous Language need to be identical across the entire enterprise? Explain.
3. How does semantic translation differ from renaming fields?
4. What does an Anti-Corruption Layer protect downstream from, and where is it typically placed?
5. How does Published Language differ from an internal domain model?
6. When can Conformist be reasonable, and what are its risks?
7. Why should you avoid creating a global canonical data model too early?
8. If one sales order can create multiple shipments, how should the mapping be designed?
9. Why must an upstream timeout not be interpreted as nonexistent data?
10. Which types of tests are needed to ensure a translator converts both structure and meaning properly?

## Conclusion

Each Bounded Context needs to maintain a model and language that accurately reflect its business responsibilities. When integrating, parties communicate through deliberate contracts and translate information into internal concepts at the boundary. Context Maps clarify relationships and ownership; Published Language specifies the contract; an Anti-Corruption Layer protects downstream from incompatible semantics; translators convert data, statuses, and roles according to confirmed rules. Keeping models separate lets each context evolve more independently while contracts and mappings are tested, versioned, and operated under control.
