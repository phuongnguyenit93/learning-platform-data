# Open Host Service and Published Language: Publishing How to Integrate

In Domain-Driven Design (DDD), each **bounded context** owns a distinct domain model and language. When contexts need to exchange information, they must agree on how to send requests, publish events, and interpret data. If each party guesses the other's internal structure, a minor change in one model can break many integrations.

Two Context Mapping patterns that address this problem are **Open Host Service (OHS)** and **Published Language (PL)**. An Open Host Service publishes an intentional interface or protocol for multiple other systems to use. A Published Language provides a clearly defined and documented exchange language so parties interpret information consistently. They are often used together: OHS provides access, while PL defines the form and meaning of exchanged information.

These two patterns are especially useful when a bounded context serves multiple consumers, when integration becomes a shared capability, or when the organization wants to reduce dependency on a system's internal structure. This lesson explains how to distinguish, design, govern, and apply them in a Context Map.

## 1. Background: Why Publish How to Integrate?

Suppose an inventory management system needs to supply stock information to sales, e-commerce, customer care, and planning systems. If each consumer queries the database directly or calls ad-hoc APIs lacking common conventions, problems emerge:

- Each consumer interprets inventory statuses in its own way.
- A single column rename or table change breaks multiple systems.
- APIs return the same concept with differing units, rounding, or meanings.
- Consumers must know too much about how the provider stores and processes data.
- The provider does not know who uses which contract and cannot change safely.
- Translation rules get duplicated in multiple places and gradually diverge.

The root problem is that boundaries between bounded contexts are unprotected by a clear integration contract. OHS and PL help the provider publish an intentional communication interface so consumers depend on that contract rather than implementation details.

## 2. What Is an Open Host Service?

An **Open Host Service** is a Context Mapping pattern in which a bounded context provides a well-defined interface or set of protocols so other contexts or systems can access its capabilities. "Open" here means the interface is published for authorized consumers to use under contract; it does not mean anyone can access it without authentication.

An OHS typically has these traits:

- Clear business purpose and scope.
- Designed for multiple consumers or multiple usage scenarios.
- Hides the provider's internal model and storage details.
- Publishes protocols, data structures, errors, and usage rules.
- Has change management and compatibility mechanisms.
- Has an owner accountable for quality, security, and operations.

An OHS can be implemented via HTTP APIs, RPC, message brokers, event streams, or another suitable protocol. This pattern is not synonymous with microservices, an API Gateway, or a specific technology product. It is a decision about how a bounded context exposes capabilities to other parties.

### 2.1. OHS Serves Business Capabilities

A good OHS exposes operations or information consumers need in the language of the integration contract. For instance, the Inventory Context can provide:

- Looking up sellable stock quantities at a location.
- Creating a stock reservation request for an order.
- Cancelling a reservation request.
- Publishing events when stock is reserved or released.

Consumers do not need to know which tables the provider uses, how internal allocation algorithms work, or how aggregates are persisted. The provider can change implementation internals as long as contract meaning and commitments hold.

### 2.2. An OHS Can Have Multiple Communication Channels

A context may expose multiple communication styles for different needs:

| Channel | Example | When Suitable |
|---|---|---|
| Synchronous API | `GET /availability` or `POST /reservations` | Consumer needs an immediate response to continue interaction |
| Message command | `ReserveStock` | Consumer sends a request for asynchronous processing |
| Domain/integration event | `StockReserved`, `ReservationExpired` | Consumer needs to know an event occurred to update its own model |
| Batch/file exchange | Scheduled reconciliation file | Batch integration, large datasets, or partner systems limited on real-time protocols |

Each channel must have clear contracts and semantics. Avoid creating an API or topic merely because technology supports it; start from business needs and required synchronicity.

## 3. What Is a Published Language?

A **Published Language** is a defined, published, and documented exchange language allowing bounded contexts to communicate without depending directly on each other's internal models.

A Published Language may include:

- Names and definitions of exchanged concepts.
- Message structures, fields, data types, and units of measure.
- Meanings of statuses, result codes, and enum values.
- Required, optional, default, and validation rules.
- Representations of time, currency, identifiers, and quantities.
- Error, versioning, and compatibility rules.
- Valid and invalid message examples.

Published Language is more than a JSON file or API field names. Two parties can send identical JSON yet interpret `availableQuantity`, `confirmedAt`, or `cancelled` differently. A published language must explain both structure and semantics.

### 3.1. Example of an Exchange Language

Suppose Inventory Context publishes a message about stock reservation:

```json
{
  "eventId": "evt-8f21",
  "eventType": "StockReserved",
  "occurredAt": "2026-11-18T02:15:30Z",
  "reservationId": "res-1042",
  "orderReference": "ord-7821",
  "warehouseId": "wh-hcm-01",
  "items": [
    {
      "sku": "SKU-RED-42",
      "quantity": 2,
      "unit": "piece"
    }
  ]
}
```

Published Language documentation must further clarify:

- `eventId` is the unique identifier of the event emission; consumers can use it for deduplication.
- `occurredAt` is when the business event occurred in UTC, not when the consumer received the message.
- `reservationId` identifies the reservation request within Inventory Context.
- `orderReference` is a caller-provided reference ID; it does not transfer order ownership to Inventory Context.
- `quantity` is an integer quantity per `unit`; unit representation must be explicitly specified.
- `StockReserved` is emitted only after the provider confirms successful reservation under its rules.

Without these definitions, consumers can misinterpret timing, ownership, or statuses even when JSON structure is valid.

### 3.2. Technologies Supporting Published Language

Common formats and tools include:

| Tool/Format | Role It Can Fulfill |
|---|---|
| OpenAPI | Describes HTTP endpoints, requests, responses, auth, and error codes |
| JSON Schema | Describes JSON structure, data types, and constraints |
| Protocol Buffers | Defines typed message schemas, commonly used in RPC or messaging |
| Avro | Defines message schemas, commonly used in event/data streaming systems |
| AsyncAPI | Describes asynchronous APIs, channels, messages, and operations |
| Glossary and example docs | Explains business meaning, terms, and usage |

These tools help validate and share structure, yet do not automatically create a shared business language. Teams must still align on definitions, units, lifecycles, ownership, and message semantics.

## 4. Distinguishing Open Host Service and Published Language

The two patterns solve different dimensions of integration:

| Perspective | Open Host Service | Published Language |
|---|---|---|
| Core question | How do consumers access provider capabilities? | How do parties represent and understand exchanged information? |
| Focus | Interfaces, protocols, access points, and service commitments | Terms, schemas, structures, and message semantics |
| Published content | Endpoints, operations, topics, access rules, errors, limits | Fields, data types, meanings, units, statuses, examples |
| Value | Multiple consumers get stable access paths | Multiple consumers interpret data consistently |
| Risk if missing | Consumers build ad-hoc integrations, depend on internals | Same schema interpreted differently, mapping bugs |

An OHS can use a Published Language to describe requests, responses, and events. Yet a Published Language can also be used via file exchanges or integrations lacking an API-style OHS. Hence, the two patterns complement each other without being the same concept.

## 5. Combining OHS and Published Language

When a context serves multiple consumers, a common combination works as follows:

1. Provider identifies business capabilities and responsibilities it owns.
2. Provider exposes an OHS with needed operations or channels.
3. Provider defines a Published Language for requests, responses, and events.
4. Consumers read the contract and translate information into their own models as needed.
5. Provider manages versioning, compatibility, operations, and change notifications.

Conceptual diagram:

```mermaid
flowchart LR
    subgraph PROVIDER[Inventory Bounded Context]
        MODEL[Inventory Domain Model]
        OHS[Open Host Service]
        PL[Published Language]
        MODEL --> OHS
        OHS --- PL
    end
    SALES[Sales Context] -->|Request / Response| OHS
    WEB[Web Shop Context] -->|Request / Response| OHS
    PLAN[Planning Context] -->|Published Events| PL
```

The provider retains control of its internal model. Consumers depend on the published contract and can translate it into their own models. If a consumer has differing language or rules, an Anti-Corruption Layer (ACL) can protect the consumer-side model.

## 6. Designing OHS from Business Needs

### 6.1. Identify Consumers and Use Cases

Before designing endpoints or topics, list consumers and what they need to do:

- Who needs to query information?
- Who needs to ask the provider to perform an action?
- Who needs to know an event occurred?
- Do they need immediate responses or can they process asynchronously?
- What are target volume, frequency, and latency?
- Does the action require idempotency or retryability?
- Do consumers require different access permissions or data scopes?

Do not start by copying an entire model or database into APIs. Design operations around consumer business intent and commitments the provider can uphold.

### 6.2. Publish a Stable Contract

An OHS should describe at least:

- List of operations or channels and their usage purposes.
- Request, response, and message structures.
- Error codes, rejection conditions, and possible statuses.
- Authentication, authorization, and data scopes.
- Timeouts, retries, rate limits, and payload size limits.
- Idempotency rules for mutating operations.
- Availability, latency, and operational support commitments if applicable.
- Versioning policies and change notifications.

Contracts must specify behavior on both success and failure. For example, `ReserveStock` needs to define outcomes on insufficient stock, retried identical requests, expired reservations, and indeterminate provider responses.

### 6.3. Do Not Mechanically Expose Internal Models

A common mistake is generating APIs directly from entities or database tables. That ties the public contract to internal structures:

```json
{
  "inventoryRowId": 98123,
  "qty_on_hand": 12,
  "qty_allocated": 3,
  "row_status": 1,
  "last_updated_by_job": "nightly-sync"
}
```

Consumers must understand internal columns and statuses to deduce sellable quantities. If the provider changes calculation or storage methods, consumers can break.

A business-oriented contract might publish:

```json
{
  "sku": "SKU-RED-42",
  "locationId": "wh-hcm-01",
  "availableToPromise": 9,
  "unit": "piece",
  "asOf": "2026-11-18T02:15:30Z"
}
```

The provider owns defining `availableToPromise` and how it is calculated. Consumers do not need internal columns or algorithms to use the result.

### 6.4. Distinguish Queries, Commands, and Events

Do not use a single message category for every purpose:

- **Query:** asks for existing information without requesting business state changes.
- **Command:** asks the provider to perform an action; the provider may accept or reject.
- **Event:** notifies that an event occurred; an event states recorded fact, not a request for action.

Example:

| Type | Example Name | Meaning |
|---|---|---|
| Query | `GetAvailability` | Look up available quantity |
| Command | `ReserveStock` | Request holding stock for an order reference |
| Event | `StockReserved` | Notify that stock reservation was confirmed |
| Event | `ReservationExpired` | Notify that reservation expired |

Do not name an event like an imperative command (`ReserveStock`) if it is merely a notification. Distinguishing requests from events clarifies whether the provider already performed an action or only received a proposal.

## 7. Designing Published Language with Clear Semantics

### 7.1. Align on Terms and Definitions

For each published concept, answer:

- Which business concept does it represent?
- Which context owns it and holds authority to change it?
- How does it differ from similar concepts?
- Do values carry units, time zones, currencies, or rounding rules?
- What statuses can appear and how do they transition?
- Which fields are required, optional, nullable, or have defaults?
- Does timing reflect occurrence time, recording time, or sync time?

For example, `createdAt` and `occurredAt` may both be timestamps yet hold different meanings. `occurredAt` is when the business event happened; `publishedAt` is when the provider put the message on the channel; `receivedAt` is when the consumer received it. Do not overload one field when these timestamps mean different things.

### 7.2. Define Units and Representation Rules

Data types need explicit definitions:

- Money: currency, decimal places, rounding method, and meaning of negative values.
- Quantities: unit of measure, precision, conversion rules, and limits.
- Time: UTC vs. local time zone, timestamp vs. business date, precision.
- Identifiers: uniqueness scope, issuer, and lifespan.
- Statuses: valid value set, meanings, and state transition conditions.
- Missing values: distinguishing unknown, not applicable, not yet present, and empty.

If a provider publishes monetary value `100000`, consumers need to know whether that is VND, minor units, or another unit convention. A schema stating only `integer` cannot convey meaning.

### 7.3. Design Messages Around Needs, Not Entities

An event should carry enough info for consumers to understand the event within their scope, without exposing entire aggregates. Use reference IDs and needed attributes instead of dumping internal objects.

For example, `OrderAccepted` can publish order ID, acceptance timestamp, agreed total amount, and required customer reference. Avoid sending auth details, internal notes, or unrelated personal data simply because they reside on the entity.

### 7.4. Document with Examples

Each key message should include:

- A minimal valid example.
- A full example with optional fields.
- Error or rejection examples.
- Explanations of fields and enum values.
- Compatibility rules for adding, removing, or modifying fields.
- Per-version examples during transitions.

Examples help consumers spot differing interpretations faster than type-only schemas.

## 8. Consumers Adapting to Published Language

The provider publishing a shared language does not mean every consumer must use it as its internal domain model. Each bounded context retains ownership of its own model.

For example, Inventory Context publishes `StockReserved`. Sales Context might treat it as a step in the order lifecycle; Planning Context might care only about allocated stock volume; Reporting Context might use the event to aggregate metrics. Each consumer can translate messages into a model tailored to its purpose.

### 8.1. When Is an Anti-Corruption Layer Needed?

An ACL helps when:

- The published language differs significantly from the consumer's language.
- The consumer must shield its model from unsuitable concepts.
- The provider is an external or legacy system with a hard-to-change contract.
- Translation involves rules, checks, or error handling complex enough to merit a separate layer.

An ACL translates from contract to internal model and can translate back when sending requests. It is more than a simple DTO mapper if it also interprets statuses, units, identifiers, or business rules.

### 8.2. When Can a Consumer Use Published Language Directly?

If the published language already fits the consumer's purpose, structure is stable, and it leaks no unsuitable internal model, the consumer may use exchange types directly at the integration layer. Still, avoid letting external schemas permeate the entire domain model if that creates hard-to-control coupling.

## 9. Versioning and Compatibility Management

An OHS serving many consumers evolves over time. Without version management, the provider can inadvertently break consumer systems when modifying a field or changing semantics.

### 9.1. Distinguishing Compatible vs. Incompatible Changes

| Change | Typical Risk Level | Notes |
|---|---|---|
| Adding an optional field | Often compatible if consumers ignore unknown fields | Consumers and parsers must tolerate unknown fields |
| Adding an enum value | Can break consumers assuming a closed value set | Consumers should handle unknown values |
| Renaming or deleting a field | Incompatible | Requires versioning or transition period |
| Changing data type | Usually incompatible | Requires mapping or new version |
| Changing unit or semantics | Very high risk even with unchanged schema | Must treat as contract change and announce clearly |
| Changing status meaning | Can cause wrong business decisions | Requires impact analysis across all consumers |
| Changing event order or emission timing | Can impact consumers relying on sequence | Explicitly define ordering and consistency guarantees |

Not every field addition is safe. If consumers reject unknown fields, or the new field alters message meaning, errors can still occur. Compatibility must be evaluated structurally and semantically.

### 9.2. Versioning Policy

A versioning policy should answer:

- Is the version expressed in URL, header, schema registry, or message metadata?
- Which versions does the provider maintain concurrently?
- How long are legacy versions supported?
- How are consumers notified and how do they test new versions?
- What conditions permit retiring an old version?
- Who approves breaking changes?

Versioning does not replace change governance. Bumping versions for every trivial tweak creates burden. Conversely, keeping one version while shifting semantics causes silent failures. Distinguish compatible changes from changes requiring migration.

### 9.3. Deprecation Process

When removing an operation or field:

1. Publish replacement elements and migration guides.
2. Mark old elements as deprecated in docs and schemas.
3. Notify active consumers.
4. Monitor traffic or messages to identify remaining active consumers.
5. Support the agreed transition window.
6. Retire the old element once criteria are met and a plan exists for stragglers.

Do not delete a contract merely because the provider deployed a new version. Verify consumers have migrated or agreed to deprecation.

## 10. Contract Testing and Integration Quality

Published contracts need tests to keep implementations and documentation aligned.

### 10.1. Provider-Side Testing

The provider can verify:

- Responses and messages conform to published schemas.
- Operations fulfill contract meanings and conditions.
- Returned error codes and statuses are accurate.
- Auth, permissions, and rate limits are enforced.
- New versions do not break supported consumers.
- Events are emitted only when business events actually occurred.

### 10.2. Consumer-Side Testing

Consumers must verify:

- Valid messages parse and unknown fields are handled if policy permits.
- Unknown enum values are handled safely.
- Units, times, identifiers, and statuses map accurately.
- Deduplication prevents repeated processing of identical events.
- Timeouts, retries, out-of-order messages, and transient errors are handled.
- Provider responses are never assumed to always be complete or successful.

### 10.3. Consumer-Driven Contract Testing

Consumer-driven contract testing lets consumers express the slice of the contract they actually use. The provider runs tests to verify its changes still satisfy those expectations.

This helps when an OHS serves many consumers with varying needs. Still, contract tests do not replace formal specifications or business semantic testing. They prove specific expectations, not that every provider behavior is right.

### 10.4. Testing Asynchronous Events

For messages or events, test:

- Duplicate messages.
- Delayed or out-of-order messages.
- Consumers going down and later catching up on backlogged messages.
- New schemas appearing while older consumers still run.
- Provider emitting events that consumers fail to process.
- Events re-emitted after provider recovery.

If consumers must process events once in terms of business side effects, design idempotency and processing logs. Do not rely on network or broker assumptions of exact once delivery.

## 11. Security and Operations for OHS

An OHS is a contact point between bounded contexts and therefore must be operated like an internal or partner product contract.

### 11.1. Authentication and Authorization

Identify which consumers may call which operations, on which data scopes, and for what purpose. Use service identity, OAuth2, mTLS, or infrastructure-appropriate mechanisms. Do not put sensitive data in messages merely because a consumer has access to the OHS.

Authorization must also account for tenant, organization, location, account, or business scope. Permission to view stock in warehouse A does not automatically grant access to warehouse B.

### 11.2. Rate Limits and Service Protection

An OHS should publish or manage:

- Per-consumer rate limits and quotas.
- Timeouts and request/response size limits.
- Pagination or streaming for large datasets.
- Retry and backoff policies.
- Abuse prevention and malformed payload protection.
- Rules for storing, masking, and auditing sensitive data.

### 11.3. Observability and Operational Support

Monitor availability, latency, error rates, throttled requests, message backlogs, and event consumption lag. Logs need correlation IDs or trace IDs to trace cross-context workflows. Avoid logging tokens, credentials, or unnecessary personal data.

The provider needs channels for incident notices, maintenance, contract changes, and troubleshooting guides. An OHS with many consumers requires clear stewardship akin to a platform product.

## 12. End-to-End Example: Inventory Context Publishing an Inventory Service

Suppose a retail platform has these bounded contexts:

- **Inventory Context:** owns stock, reservations, and hold/release rules.
- **Sales Context:** owns orders and order acceptance decisions.
- **Web Shop Context:** provides online shopping experience.
- **Planning Context:** analyzes demand and suggests replenishment.

Inventory Context needs to serve multiple consumers. The team decides to publish an OHS for lookup and reservation requests, alongside a Published Language for requests, responses, and events.

### 12.1. Designing the Public Interface

An illustrative contract might include:

| Operation/Message | Purpose | Outcome or Semantics |
|---|---|---|
| `GetAvailability` | Look up fulfillable stock quantity | Returns quantity, unit, location, and calculation timestamp |
| `ReserveStock` | Request stock reservation for an order ref | Returns accepted reservation or rejection reason |
| `ReleaseReservation` | Request releasing a reservation | Returns processing status and reservation ID |
| `StockReserved` | Notify successful reservation | Event that occurred, not a reservation request |
| `ReservationReleased` | Notify reservation was released | Event that occurred |
| `ReservationExpired` | Notify reservation expired | Consumers can update their workflows |

### 12.2. Request and Response Example

`ReserveStock` request:

```json
{
  "requestId": "req-9912",
  "orderReference": "ord-7821",
  "locationId": "wh-hcm-01",
  "items": [
    { "sku": "SKU-RED-42", "quantity": 2, "unit": "piece" }
  ],
  "expiresAt": "2026-11-18T02:25:00Z"
}
```

Response when accepted:

```json
{
  "requestId": "req-9912",
  "reservationId": "res-1042",
  "status": "ACCEPTED",
  "acceptedAt": "2026-11-18T02:15:30Z",
  "expiresAt": "2026-11-18T02:25:00Z"
}
```

The contract must clarify who sets `expiresAt`, whether the provider can adjust or reject it, and what happens when a request is retried with the same `requestId`. If the provider sets hold durations, consumers can submit a requested duration while the provider returns the effective expiration.

### 12.3. Integration Flow

```mermaid
sequenceDiagram
    participant Web as Web Shop
    participant Sales as Sales Context
    participant Inv as Inventory OHS
    participant Plan as Planning Context
    Web->>Sales: SubmitOrder
    Sales->>Inv: ReserveStock (Published Language)
    Inv-->>Sales: ReservationAccepted
    Inv-->>Plan: StockReserved event
    Sales-->>Web: OrderAccepted
    Note over Inv,Plan: Planning updates inventory model from event
```

The diagram shows a hypothetical flow. In reality, Sales Context must define when an order is accepted, how to handle reservation failure, and how to recover if the response is lost after the provider created the reservation. Never assume a failed network call means the business action did not happen.

### 12.4. Consumers Translating to Own Models

Sales Context can map the `ReservationAccepted` response to an internal status like `OrderInventoryConfirmed`. Planning Context can consume `StockReserved` to update allocated volumes. Neither consumer needs to share entities or statuses with Inventory Context.

If Inventory's Published Language uses terms ill-suited to Sales's business, Sales can put an ACL at the integration layer to translate. This keeps each context's model reflecting its own responsibilities.

## 13. Process for Building and Publishing Contracts

A practical process may include:

1. **Identify capabilities:** describe capabilities the provider owns and why consumers need them.
2. **Explore consumers:** list use cases, data, synchronicity, volume, and operational needs.
3. **Design language:** align on terms, schemas, units, statuses, and examples.
4. **Design OHS:** select operations/channels, protocols, security, errors, retries, and limits.
5. **Validate with consumers:** test the contract with real examples and contract tests.
6. **Publish documentation:** store schemas, semantic descriptions, guides, versions, and contacts.
7. **Deploy and observe:** monitor traffic, errors, latency, and consumer behavior.
8. **Manage changes:** assess compatibility, notify, support migration, and deprecate.

Assign owners for both the contract and the language. Without someone accountable for keeping glossaries, schemas, and examples current, Published Language rapidly drifts away from implementation.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating OHS as just an API endpoint | Lacks operational, error, security, and consumer management contracts | Design full capabilities and service commitments |
| Exposing database schemas | Consumers couple to internal structures | Publish an exchange model aligned with business needs |
| Thinking JSON Schema alone creates Published Language | Schema has structure yet lacks semantics | Supplement with glossaries, units, statuses, and examples |
| Forcing every context to share a domain model | Loses distinct meaning of each model | Share only needed exchange language; keep internal models separate |
| Failing to manage versions | Provider changes break consumers | Establish compatibility, notification, and deprecation policies |
| Changing semantics while keeping schema intact | Silent business bugs, hard to detect | Treat semantic changes as contract changes |
| Naming events like commands | Consumers mistake requests for completed facts | Separate commands, queries, and events |
| Assuming messages arrive exactly once | Side effects get duplicated | Use event IDs, idempotency, and reconciliation |
| Skipping security because integration is internal | Excessive data and capability exposure | Authenticate, authorize, and audit per consumer |
| Lacking a contract owner | Docs, schemas, and implementation diverge | Assign an owner and change process |

## 15. Checklist for Reviewing OHS and Published Language

Before publishing or changing a contract, teams can check:

- [ ] Provider and consumers are clearly identified.
- [ ] Published capabilities fall within the provider's accountability.
- [ ] Operations and channels reflect use cases without leaking internal storage structures.
- [ ] Requests, responses, and events have distinct semantics and accurate names.
- [ ] Fields have definitions, types, units, time zones, and nullability rules.
- [ ] Statuses, errors, timeouts, retries, and idempotency are described.
- [ ] Valid, invalid, and boundary examples exist.
- [ ] Policies exist for auth, permissions, quotas, and data protection.
- [ ] Rules exist for versioning, compatibility, and deprecation.
- [ ] Provider and consumers have appropriate contract tests.
- [ ] Owner, announcement channels, and operational support mechanisms exist.
- [ ] Consumers can translate into their own models without depending on the provider's internal domain model.

## 16. Connection to Other Context Mapping Patterns

OHS and Published Language commonly appear in relationships where one context provides capabilities to many consumers. Still, how consumers use the contract depends on the relationship between parties.

- With **Customer-Supplier**, provider and consumers can collaborate to publish contracts meeting downstream needs.
- With **Conformist**, consumers may accept upstream's Published Language without ability to influence design.
- With **Anti-Corruption Layer**, consumers translate the published language into internal models to protect domain models.
- With **Shared Kernel**, two teams may share part of a model or schema yet must tightly govern change authority.
- With **Separate Ways**, two contexts may choose not to integrate if coordination costs exceed received value.

Do not pick OHS solely because there are many consumers if actual needs call for a different relationship. Consider contract influence, coupling levels, and each party's translation responsibilities.

## 17. Conclusion

Open Host Service helps a bounded context expose access to its capabilities through intentional interfaces and protocols. Published Language enables parties to exchange information using agreed, documented structures and semantics. Combined, they form a stable integration boundary allowing the provider to evolve its internal model while consumers accurately understand received information.

The value of these two patterns does not lie in the count of APIs or schemas created. Value lies in protecting model ownership, reducing unnecessary coupling, clarifying semantics, and enabling bounded contexts to coordinate in a controlled manner. Good contracts should be designed with domain experts, tested with consumers, versioned, and operated like an owned product.