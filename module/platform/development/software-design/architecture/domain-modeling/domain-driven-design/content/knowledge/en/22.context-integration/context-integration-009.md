# Contract Testing Between Providers and Consumers

In a system with multiple Bounded Contexts, contexts commonly exchange data over HTTP APIs, message brokers, events, or other integration protocols. A provider exposes a capability or data; a consumer relies on that contract to fulfill its use cases. The two sides may be developed, deployed, and modified on different schedules. A seemingly minor change on the provider—such as renaming a field, changing a status code, or altering a value's meaning—can break the consumer even while each service passes its own isolated tests.

**Contract testing** verifies that providers and consumers understand and fulfill their agreed integration contract. Testing focuses on the communication boundary: requests, responses, messages, schemas, headers, error states, and the assumptions the consumer actually relies upon. It catches breaking changes introduced by either side early, before failures surface in integration environments or production.

In Domain-Driven Design (DDD), a contract is more than JSON structure or API signatures. It also expresses the published language between Bounded Contexts, how data is interpreted, and compatibility rules over time. This lesson explains how to define contract boundaries, Consumer-Driven Contract Testing, provider verification, testing asynchronous messages, versioning, CI integration, and key limitations to keep in mind.

`DOMAIN_DRIVEN_DESIGN` uses strategic design to define Bounded Contexts and integration relationships, alongside tactical design to build each context's internal model. Contract testing sits at the boundary between contexts: each side keeps its own domain model while agreeing on data exchange and message semantics.

## 1. Why Is Contract Testing Needed?

### 1.1. Two Bounded Contexts Have Separate Models

Suppose an e-commerce system includes:

- **Catalog Context:** manages product information, list prices, and sellability status.
- **Order Context:** accepts orders, locks prices at placement time, and manages order lifecycles.
- **Inventory Context:** manages stock quantities and reservations.

Catalog may model a product as `Product`; Order may represent a purchased item as `OrderLine`; Inventory may manage `StockItem`. These concepts relate yet are not necessarily the same class or lifecycle.

When Order calls Catalog to retrieve product details, both contexts must agree on a contract. Order needs the product identifier, currency, unit price, and sellable status. Catalog may maintain descriptions, images, SEO attributes, or internal properties that Order does not use.

The contract should reflect the exchange genuinely required between the two contexts. It does not force both sides to share a domain model or database schema.

### 1.2. Isolated Unit Tests Do Not Catch Integration Failures

Catalog may pass unit tests because its service returns `unitPrice`. Order may also pass unit tests because its mock returns the exact object Order expects. Yet if the live API changes to `price`, the two services still fail to communicate.

```text
Order Context (consumer)             Catalog Context (provider)
-----------------------              --------------------------
OrderProductClient                   GET /products/{id}
expects: unitPrice                   returns: price
        |                                      |
        +--------------- X --------------------+
                 contract mismatch
```

Mocks in unit tests only confirm that consumer code works with mocks defined by the test itself. They do not prove the real provider still supplies that data.

### 1.3. Contract Tests Catch Failures at the Boundary

Contract tests verify communication assumptions independently of the full system. When a provider changes a response or a consumer changes how it calls an API, contract tests pinpoint the exact interaction that is no longer compatible.

Contract testing is especially valuable when:

- Services deploy independently.
- Multiple consumers share a provider.
- APIs or event schemas change frequently.
- Teams work on independent schedules.
- The system uses asynchronous messaging.
- You want to reduce reliance on large, brittle end-to-end environments.

## 2. What Is a Contract?

### 2.1. Contracts Describe Interactions

A contract describes what one side may request and what the other commits to providing. For an HTTP API, a contract may include:

- HTTP method and path.
- Query parameters, path parameters, and request body.
- Required headers, content type, and protocol-level authentication scheme.
- Status codes and response headers.
- Response body structure and data types.
- Required fields, optional fields, and nullability.
- Possible errors and their meanings.
- Preconditions or provider states required for the interaction to be valid.

For messages/events, a contract may include:

- Event name and schema/version.
- Message key, headers, and metadata.
- Payload structure and data types.
- Meaning of each field.
- Conditions under which the event is emitted.
- Compatibility guarantees and how consumers handle unknown versions.

### 2.2. A Contract Is More Than a Schema

A schema can verify that `amount` is a number and `currency` is a string. Yet a schema does not state on its own whether `amount` is in single units or thousands, pre-tax or post-tax, or whether it represents the price locked at order placement.

Contracts must express both structure and semantics:

| Aspect | Question |
|---|---|
| Structure | Which fields exist, with what types, required or optional? |
| Semantics | What do values mean, in what units, at what point in time? |
| Behavior | Given specific input states, what result does the provider return? |
| Errors | When not found or unauthorized, what does the consumer receive? |
| Compatibility | Which changes can existing consumers tolerate? |
| Ownership | Who holds authority to change the contract and who must be notified? |

A contract checking only JSON shape without verifying business meaning can still allow both sides to misinterpret data.

### 2.3. A Contract Is a Boundary Commitment, Not a Domain Model Copy

Do not serialize entire Entities or Aggregates directly into APIs. Domain Models evolve internally; integration contracts must be more stable and expose only necessary data.

For example, Order may use `Money`, `ProductId`, and `OrderStatus` internally. Catalog's API may return:

```json
{
  "productId": "SKU-42",
  "displayName": "Insulated bottle",
  "unitPrice": {
    "amount": "125000.00",
    "currency": "VND"
  },
  "sellable": true
}
```

This is a representation designed for communication. Order converts it into internal types via a client/adapter or Anti-Corruption Layer. Both sides sharing a single `Money` class is not a requirement for a valid contract.

## 3. Responsibilities of Consumers and Providers

### 3.1. Provider

The provider owns the published capability and is responsible for fulfilling the contract. For instance, Catalog exposes a product lookup endpoint. The provider must ensure the real endpoint returns responses matching all accepted contracts.

The provider must:

- Publish contracts and usage guidelines.
- Maintain compatibility for supported consumers.
- Set up repeatable test data states.
- Run provider verification against the real implementation.
- Announce and manage breaking changes.
- Avoid relying on mocks in place of verifying real endpoints.

### 3.2. Consumer

The consumer uses the contract to call the provider. Order Context is a consumer of Catalog when Order calls Catalog to retrieve product info.

The consumer must:

- Depend only on fields and behaviors it actually uses.
- Write expectations based on how the real client sends requests and reads responses.
- Test key interactions, including meaningful error cases.
- Publish contracts so providers can verify them.
- Avoid overly broad expectations that lock the provider into unnecessary details.

### 3.3. Roles Can Flip Per Interaction

One Bounded Context can be both a provider and a consumer. Order Context can provide `OrderPlaced` to Fulfillment while consuming `ProductPriceChanged` from Catalog.

Identify roles per integration flow rather than pinning a static provider/consumer label to an entire service.

## 4. Approaches to Contract Testing

### 4.1. Consumer-Driven Contract Testing (CDC)

In CDC, the consumer specifies the interactions it needs from the provider. Consumer tests run against a mock server or mock provider configured from the contract. The tests verify that the consumer's client sends valid requests and handles expected responses. The contract is published so the provider runs verification against its real implementation.

Basic flow:

```mermaid
flowchart TD
    A[Consumer writes interaction expectations] --> B[Consumer tests run against mock provider]
    B --> C[Contract is generated and published]
    C --> D[Provider fetches contract]
    D --> E[Provider sets up provider state]
    E --> F[Provider verification runs on real implementation]
    F --> G{All contracts satisfied?}
    G -->|Yes| H[Mark provider version compatible]
    G -->|No| I[Report violated interaction and resolve]
```

CDC anchors contracts in actual consumer needs. Providers do not need to satisfy every internal field; they must satisfy committed interactions.

### 4.2. Provider-Defined Contracts or Schema-First Testing

In some systems, the provider publishes OpenAPI, AsyncAPI, JSON Schema, Protobuf, or Avro schemas first. Consumers and providers both validate implementations against the published schema.

This fits when:

- Public APIs serve many consumers that cannot coordinate directly.
- The organization wants a canonical schema as the contract source.
- A schema registry and compatibility-checking pipeline exist.
- The provider owns designing the Published Language.

Schema-first alone does not prove consumers use only right fields or handle semantics accurately. Pair it with client and provider tests, especially for critical interactions.

### 4.3. Synchronous and Asynchronous Contract Testing

| Integration Type | What Contracts Typically Verify |
|---|---|
| REST/HTTP | Requests, responses, headers, status codes, and error bodies |
| gRPC | Service methods, request/response messages, statuses, and metadata |
| Event broker | Event types, schemas, metadata, keys, and versions |
| Message queue | Message payloads, routing metadata, and ack/error semantics |
| File exchange | File formats, encodings, columns, naming, and batch semantics |
| Webhook | Outbound provider requests and consumer responses |

Not every contract needs the same framework. Choose tools based on protocols and how teams publish and verify agreements.

## 5. Defining Contract Boundaries Between Bounded Contexts

### 5.1. Start from the Context Map and Business Flows

The Context Map shows how Bounded Contexts depend on and interact with one another. Contract tests should focus on integration paths carrying real risk.

Example:

```mermaid
flowchart LR
    C[Catalog Context] -->|Product API| O[Order Context]
    O -->|OrderPlaced Event| F[Fulfillment Context]
    I[Inventory Context] -->|Reservation Result| O
    P[Payment Context] -->|Payment Captured Event| O
```

Each arrow is a contract boundary to specify:

- Who owns the data and schema?
- Who initiates the interaction?
- Is the protocol synchronous or asynchronous?
- Which data or behaviors does the consumer require?
- Which changes could impact the consumer?
- Is there an Anti-Corruption Layer or adapter translating language?

### 5.2. Published Language

Published Language is a documented language or representation enabling contexts to exchange data. It may be a REST resource, event schema, Protobuf message, or contract specification.

Published Language should use clear, stable terminology with a designated owner. Never let a consumer couple to provider database column names or internal classes.

### 5.3. Anti-Corruption Layer

Consumers can use an adapter to translate Published Language into their internal model:

```text
Catalog API Contract
        |
        v
HTTP Client / ACL
        |
        v
CatalogProduct DTO
        |
        v
Order Product Snapshot
        |
        v
Order Domain Model
```

Contract tests verify communication at the adapter edge. Separate unit tests verify translating DTOs into the domain model. Consequently, internal Catalog changes do not leak straight into Order Aggregates.

### 5.4. Do Not Create Contracts for Every Internal Method

Contract testing carries overhead: managing artifacts, provider states, verification, versioning, and pipelines. Do not create contracts for private methods, internal repositories, or classes that never cross deployment/context boundaries.

Prioritize interactions with independent consumers, independent change cadences, and clear consequences if incompatible.

## 6. Example: Order Context Consuming Catalog API

### 6.1. Consumer Needs

When a customer adds an item to a cart or places an order, Order Context queries Catalog for essential details. Suppose the consumer needs:

- `productId`: product identifier.
- `displayName`: display name when adding to the order or capturing a snapshot.
- `unitPrice.amount`: decimal monetary value.
- `unitPrice.currency`: currency code.
- `sellable`: whether the product is permitted for sale.

Order does not need fields such as SEO descriptions, image galleries, or internal merchandising ranks if its use cases do not use them.

### 6.2. Illustrative Contract Interaction

Consumer sends:

```http
GET /products/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: test-correlation-1
```

Provider returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "productId": "SKU-42",
  "displayName": "Insulated bottle",
  "unitPrice": {
    "amount": "125000.00",
    "currency": "VND"
  },
  "sellable": true
}
```

The contract can also specify not-found responses:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example/problems/product-not-found",
  "title": "Product not found",
  "status": 404,
  "code": "PRODUCT_NOT_FOUND"
}
```

The consumer must know that 404 means the product does not exist or is not published. It should not assume every failure is 404; timeouts, 401, 403, 429, and 5xx require distinct handling.

### 6.3. Consumer Test

The consumer test runs Order Context's real HTTP client against a mock provider configured from the interaction. Java pseudocode example:

```java
@Test
void readsSellableProductFromCatalog() {
    // Arrange: mock provider has interaction:
    // GET /products/SKU-42 -> 200 with productId, displayName,
    // unitPrice.amount, unitPrice.currency, and sellable.
    CatalogClient client = catalogClientFor(mockProvider.url());

    // Act
    CatalogProduct product = client.findProduct("SKU-42");

    // Assert: client sends expected request and parses contract accurately.
    assertEquals("SKU-42", product.productId());
    assertEquals("125000.00", product.unitPrice().amount());
    assertEquals("VND", product.unitPrice().currency());
    assertTrue(product.sellable());
}
```

This illustrates the testing flow, not a specific library API. With Pact, Spring Cloud Contract, or other tools, the DSL and mock provider setup will differ.

Consumer tests should exercise the real client/adapter used by the application. If a test constructs custom requests instead of calling the production client, it may verify an interaction unlike real runtime behavior.

### 6.4. Provider Verification

The provider fetches the contract published by Order, sets up data state, and executes requests against the real Catalog endpoint in a test environment.

Example provider state:

```text
Given: a sellable product exists
  productId = SKU-42
  price = 125000.00 VND
```

Provider verification needs to:

1. Start the Catalog application with test configuration.
2. Prepare deterministic product state isolated from shared environments.
3. Replay requests defined in the contract.
4. Compare status, headers, and body against expectations.
5. Clean up test data or use an isolated database/container.

Never let verification hit production APIs or rely on real products that users might edit or delete.

### 6.5. Can the Provider Add Fields?

If contracts specify only fields the consumer uses rather than requiring exact matching on the whole response object, providers can typically add new fields without breaking older consumers.

For example, Catalog adds `brandName` or `imageUrl`. Since Order does not use them, Order's contract does not need to change. If a consumer asserts exact equality over the entire response, tests introduce unnecessary coupling and block compatible evolution.

## 7. Provider State and Test Data

### 7.1. Provider State Describes Preconditions for an Interaction

Provider state specifies the data or system conditions required before running an interaction. Examples:

- A sellable product exists.
- A discontinued product exists.
- An order belonging to a specific tenant exists.
- A customer has no default payment method.

Provider state should not be a massive database dump. It should stay small, semantically named, and repeatable.

### 7.2. State Setup Must Be Independent and Idempotent

Each verification needs deterministic data—independent of prior tests, uncontrolled random IDs, or leftover records from previous runs.

Approaches:

- Use a dedicated database for contract verification.
- Reset and recreate namespaced fixtures.
- Use transaction rollbacks when frameworks support them cleanly.
- Use test factories to create data via domain APIs.

If provider state setup inserts raw database rows while bypassing invariants, consider using factories or fixture builders so test data reflects valid domain states.

### 7.3. Never Expose Provider State Endpoints in Production

State-setup endpoints belong strictly in test environments and must never be exposed publicly in production. Use internal hooks of the contract test framework or protected fixture APIs enabled only in test profiles.

### 7.4. Each Interaction Should Test Something Meaningful

Avoid creating hundreds of interactions differing only by ID without testing additional behavior. Prioritize cases expressing the contract:

- Sellable product found.
- Product not found.
- Product exists but is not sellable.
- Request missing or containing invalid required parameters.
- Consumer unauthorized when authentication is part of the contract.

## 8. Contract Testing for Synchronous APIs

### 8.1. Request Contract

Verify method, path, queries, headers, and body sent by the consumer. Example:

```http
POST /reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-1001
```

```json
{
  "orderId": "ORD-1001",
  "items": [
    { "productId": "SKU-42", "quantity": 2 }
  ]
}
```

If the provider requires `Idempotency-Key` yet the consumer forgets to send it, provider verification or consumer tests must catch the mismatch.

### 8.2. Response Contract

Verify status codes, content types, key headers, and fields consumed. For monetary amounts, specify format clearly: JSON number or decimal string, scale, and currency. For dates/times, specify ISO-8601, timezone, and timestamp semantics.

### 8.3. Error Contract

Errors are part of the contract too. Consumers must distinguish:

| Status | Typical Meaning | How Consumers Should Respond |
|---|---|---|
| 400 | Malformed request or invalid data | Fix request; do not blindly retry |
| 401 | Unauthenticated or invalid credentials | Refresh/re-authenticate per mechanism |
| 403 | Forbidden | Do not retry as a transient failure |
| 404 | Resource missing or unpublished | Handle per use case |
| 409 | State or idempotency conflict | Re-read state or handle conflict |
| 429 | Rate limited | Retry per `Retry-After` if present |
| 5xx | Provider error | Bounded retry with backoff if operation is safe |

Do not force consumers to depend on mutable full error prose. Use stable error codes or problem types for cases requiring differentiation.

### 8.4. Authentication and Authorization at the Contract Boundary

Contracts can verify that requests carry expected headers or token types, though real secrets must never enter artifacts. Tests verify expected statuses and behavior for valid, missing, or insufficient credentials.

Contract tests do not replace dedicated security testing such as cross-tenant access checks, token validation, or penetration testing. They verify only security behaviors codified in the contract.

### 8.5. Timeouts and Retries Do Not Always Live in Response Schemas

Timeouts, retries, and circuit breakers are typically client/runtime behaviors requiring separate testing. If a contract defines retry headers or idempotency semantics, test those interactions; never assume a response schema proves network resilience.

## 9. Contracts for Asynchronous Events and Messages

### 9.1. Event Contracts Differ from Request/Response Contracts

In event-driven integration, producers emit events without knowing which consumers will process them. Contracts must remain stable over time because consumers may deploy slowly, pause, or replay historical messages.

Example of Order Context emitting `OrderPlaced`:

```json
{
  "eventId": "evt-7d1",
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "occurredAt": "2026-11-18T08:30:00Z",
  "aggregateId": "ORD-1001",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-2001",
    "total": {
      "amount": "250000.00",
      "currency": "VND"
    }
  }
}
```

Events should separate metadata from business data. `eventId`, `eventType`, `eventVersion`, `occurredAt`, and `aggregateId` play different roles from order data inside `data`.

### 9.2. Producer Contract Tests

Producer tests verify that when a domain action occurs, the application emits events with the right type, version, metadata, and payload matching the contract. Tests must also confirm events are recorded/published within the right transaction boundaries—such as writing Outbox records atomically with Aggregates when using an Outbox.

Do not merely test that a serializer produces valid JSON. Verify the event originates from proper domain behavior and that payloads do not leak unnecessary internal data.

### 9.3. Consumer Contract Tests

Consumer tests verify that handlers can deserialize and process messages matching the published schema. Include fixtures for:

- Current version.
- Old versions still within the retention/replay window.
- Missing optional fields.
- New fields unknown to the consumer.
- Unsupported enum values.
- Duplicate or late messages where semantics require.

Consumers need clear strategies for unknown fields and unsupported versions: ignore safely, quarantine, route to dead-letter, or reject controllably. Never silently interpret unrecognized values as a different business status.

### 9.4. Schema Registries and Compatibility Modes

With Avro, Protobuf, or JSON Schema, a schema registry can check compatibility when publishing new schemas. Modes such as backward, forward, or full compatibility vary by format and registry.

Schema registries help block certain structural breaking changes, yet cannot verify semantics or handler behavior. A field can retain its type while changing from "pre-tax price" to "post-tax price"—passing schema compatibility while causing business bugs.

### 9.5. Ordering, Duplicates, and Replay

Events can be delivered duplicated, late, or reordered depending on brokers and partitions. Contracts should specify required metadata such as `eventId`, `aggregateId`, `aggregateVersion`, or sequence numbers when consumers rely on idempotency and ordering.

Consumers must test duplicate resistance when delivery guarantees are at-least-once. Having `eventId` in a schema does not prove a consumer is idempotent; test handler behavior and Inbox/business-key persistence separately.

## 10. Managing Changes and Versioning

### 10.1. Typically Compatible Changes

Certain changes can stay compatible when contracts are designed properly:

- Adding optional response fields old consumers can ignore.
- Adding metadata that does not affect consumers.
- Adding a new endpoint without altering old endpoints.
- Expanding enums when consumers handle unknown values safely.
- Adding a new event type without altering old event schemas.

No change is automatically safe simply because it is labeled additive. If a consumer deserializes enums via `Enum.valueOf` and throws on new values, adding an enum value can still break old consumers.

### 10.2. Typically Breaking Changes

- Removing or renaming required fields.
- Changing field types or number/date formats.
- Changing units of measure or business meaning.
- Changing HTTP methods/paths or routing keys.
- Changing status/error codes relied upon by consumers.
- Making an optional field required when old consumers do not send it.
- Changing event types or partition keys affecting routing/ordering.

### 10.3. Structural Compatibility vs. Semantic Compatibility

| Change | Can Pass Schema Compatibility? | Risk |
|---|---|---|
| Changing `amount` from VND to thousands of VND while staying a number | Yes | Consumers miscalculate amounts |
| Changing `occurredAt` from UTC to local time while staying a string | Yes | Wrong ordering/timing |
| Changing `status = CLOSED` meaning from "closed" to "cancelled" | Yes | Wrong business workflow |
| Removing a required field | Usually no | Consumers fail deserialization or lack data |
| Adding an optional field | Usually yes | Strict consumers may still fail |

Contracts must document semantics and maintain tests where consumers translate data into domain models.

### 10.4. Versioning Strategies

Available options:

- Version in URLs, e.g., `/v1/products` and `/v2/products`.
- Version in media types or headers.
- Schema version in message metadata.
- Registry/subject-level versioning.
- Adapters/upcasters converting older payloads into current internal representations.

Avoid bumping versions for every optional addition. When changing semantics or breaking compatibility, publish a new version with an explicit migration period.

### 10.5. Old Consumers Can Outlive Producer Expectations

With event brokers, old messages may be replayed months later. New consumers may need to read legacy event schemas far longer than typical HTTP API lifespans. Define retention, replay windows, version support, and deprecation timelines.

Never delete schemas or upcaster code while historical data that could be replayed still exists.

## 11. Consumer-Driven Contracts with Multiple Consumers

### 11.1. A Provider Serves Diverse Needs

Catalog may be consumed by Order, Search, and Recommendation. Each consumer needs only a specific slice of interactions:

| Consumer | Required Interactions |
|---|---|
| Order Context | Price, currency, and sellability at order time |
| Search Context | Name, description, categories, and search attributes |
| Recommendation Context | Product ID, categories, and behavioral signals |

CDC lets each consumer publish its own contract. Provider verification runs all supported contracts to reveal which consumers any change affects.

### 11.2. Do Not Let One Consumer Dictate Everyone's Contract

If Order needs `unitPrice` and Search needs `description`, do not force every consumer onto a single giant payload containing everything for everyone. Split contracts by interaction or suitable API resource to avoid bloated monolithic responses.

### 11.3. Managing Supported Consumers

Providers must know which contracts remain active, which consumer versions are deployed, and when support can end. Stale contracts left published can fail provider verification even after a consumer is retired; conversely, deleting contracts too early can miss live consumers.

Use a contract repository/broker or registry to track provider versions, consumer versions, verification outcomes, and deployment statuses. Removing a consumer from the compatibility matrix requires operational confirmation.

## 12. Integrating Contract Testing into CI/CD

### 12.1. Consumer Pipeline

When a consumer modifies its client or provider usage:

1. Run unit tests for mappings and business behavior.
2. Run consumer contract tests against the mock provider.
3. Generate contract artifacts.
4. Publish artifacts tagged with consumer version/branch metadata.
5. Track corresponding provider verification results.

Consumer pipelines do not need to spin up the full provider and all dependencies when the contract framework simulates interactions.

### 12.2. Provider Pipeline

When a provider modifies an API/event:

1. Fetch contracts for supported consumers.
2. Set up provider state for each interaction.
3. Run verification against the real provider implementation.
4. Publish results tied to provider version/commit.
5. Block release if required contracts fail, unless an explicit exception process applies.

Provider verification should run in an environment with equivalent configuration without real production data. Tests must clearly specify which external dependencies are stubbed and what is actually verified.

### 12.3. Pre-Deployment Compatibility Matrix

Before deploying a new provider, verify which consumer versions have passed against that provider version. A deployment safety check might ask:

```text
Can I deploy Catalog version 2.8.0?
  Order version 4.2.1      -> verified
  Search version 3.5.0     -> verified
  Recommendation 1.9.3    -> verified
Decision: safe for supported consumer versions
```

This is an illustrative example. Conclusions hold only for registered consumer/version sets and defined deployment policies. Passing contract tests does not prove compatibility for unlisted instances or unregistered consumers.

### 12.4. Branches, Pending Contracts, and WIP

During development, new contracts may be published before the provider implements them. Some contract brokers support `pending` or `WIP` statuses to avoid blocking provider pipelines while work is incomplete. Once contracts become mandatory or consumer versions deploy, verification must be enforced per policy.

Never use `pending` status to mask failing contracts of consumers already running in production.

### 12.5. Contract Tests Do Not Replace Other Test Types

| Test Type | Primary Goal |
|---|---|
| Unit test | Rules and logic within a single unit |
| Component test | Service behavior with controlled dependencies |
| Consumer contract test | Consumer builds requests and reads responses per expectations |
| Provider verification | Real provider satisfies published contracts |
| Integration test | Components genuinely collaborate inside an integrated environment |
| End-to-end test | Business workflows across multiple systems from start to finish |
| Schema compatibility test | Whether schema changes follow registry compatibility rules |

Contract testing reduces reliance on E2E tests to catch every communication bug, yet does not eliminate integration or E2E testing for critical flows.

## 13. Tools and Selection

### 13.1. Pact

Pact is a Consumer-Driven Contract Testing approach. Consumer tests generate contracts from interactions; providers pull contracts and verify them against real providers. A Pact Broker stores contracts, verification results, and supports cross-version compatibility checks.

Fits well when multiple services deploy independently and teams need consumer/provider version tracking. Requires managing provider states, contract artifacts, and consumer lifecycles.

### 13.2. Spring Cloud Contract

Spring Cloud Contract supports defining contracts and generating tests/stubs for the Spring ecosystem. It fits organizations opting for provider-first or shared contracts.

### 13.3. OpenAPI and AsyncAPI

OpenAPI describes HTTP APIs; AsyncAPI describes asynchronous communication. Schemas can validate requests/responses/messages, generate clients, or check compatibility.

Schema-first fits centralized contract publishing. Pair it with behavioral and consumer usage tests to catch schema-valid yet semantically broken changes.

### 13.4. JSON Schema, Protobuf, Avro, and Schema Registries

Schema formats specify data structures and compatibility rules. Protobuf/Avro are widely used for messages/events; JSON Schema is common for JSON APIs or events. Schema registries manage versions and verify compatibility on schema publication.

### 13.5. Choosing Tools by Need

| Need | Approach |
|---|---|
| Multiple independent consumers; provider needs impact visibility | Consumer-Driven Contracts, e.g., Pact |
| Public APIs needing standardized schemas | OpenAPI and schema validation |
| Events/messages needing version governance | AsyncAPI or schema registry with JSON Schema/Avro/Protobuf |
| Spring ecosystem needing integrated contracts and stubs | Spring Cloud Contract |
| Periodic file exchanges | Schema/format contracts and fixture file tests |

Never pick a tool solely because it generates mocks. Ensure an end-to-end path from contract artifacts to provider verification and deployment gating.

## 14. Common Mistakes When Writing Contract Tests

### 14.1. Asserting Too Many Irrelevant Fields

If a consumer uses only `productId` and `unitPrice`, requiring every field of Catalog's response hinders provider evolution. Contracts should reflect only actual consumer dependencies.

### 14.2. Asserting Too Little and Misunderstanding Semantics

Checking only that `amount` is numeric without verifying currency or unit can cause Order to miscalculate totals. Test the fields that govern behavior.

### 14.3. Using Unstable Test Data

Provider states depending on pre-existing IDs, shared data, or current wall-clock time cause flaky tests. Create deterministic fixtures isolated between runs.

### 14.4. Consumer Tests Only Testing Mocks

If tests mock responses without invoking the actual client/adapter, they do not verify requests sent by the real application. Always exercise real HTTP clients or message serializers/handlers in consumer tests.

### 14.5. Provider Verification Not Running Against Real Implementations

If provider verification hits a mock provider or fake controller, it does not prove real endpoints obey the contract. Run verification against the real provider application with controlled dependencies.

### 14.6. Contracts Coupled to Wording or Unstable Ordering

Avoid asserting exact error prose, JSON property ordering, or insignificant headers unless mandated by the contract. Rely on stable error codes, types, and field semantics.

### 14.7. Using Contract Tests to Prove Business Rules

Contract tests verify communication. They do not prove pricing algorithms, tax rules, Aggregate invariants, or internal workflows are completely right. Those require dedicated unit/component/domain tests.

### 14.8. Ignoring Errors and Edge Cases

Testing only HTTP 200 misses 404, 409, 429, or 5xx cases consumers must handle. Cover error interactions meaningful to consumer behavior.

### 14.9. Failing to Retire Decommissioned Consumers

Obsolete contracts left around can permanently block provider changes; removing them prematurely can break active consumers. Maintain contract lifecycles, owners, and deployment evidence.

### 14.10. Confusing Schema Compatibility with Deployment Safety

A schema registry can confirm structural compatibility of new fields, yet does not know whether every consumer has deployed code understanding new semantics. Combine verification with a deployment matrix.

## 15. Process for Designing and Implementing Contract Testing

```mermaid
flowchart TD
    A[Identify Bounded Contexts and integration flows] --> B[Identify provider, consumer, and protocol]
    B --> C[List interactions actually used]
    C --> D[Define structure, semantics, and error contracts]
    D --> E[Run consumer tests against mock provider]
    E --> F[Publish contract artifact]
    F --> G[Set up provider state and verify real implementation]
    G --> H{Contract compatible?}
    H -->|No| I[Analyze breaking change and adjust]
    I --> D
    H -->|Yes| J[Mark version verified]
    J --> K[Check compatibility before deploy]
    K --> L[Monitor and manage contract lifecycle]
```

Implementation steps:

1. Use the Context Map to pick an integration flow with independent consumers.
2. Identify the provider, consumer, protocol, and contract owner.
3. Inspect the real client to list requests, responses, or messages used by the consumer.
4. Define structure, semantics, error behavior, and versioning.
5. Write consumer contract tests routed through the real client/adapter.
6. Publish the contract with appropriate consumer version/branch metadata.
7. Write deterministic provider states and run verification against the real provider.
8. Integrate results into CI and run pre-deployment compatibility checks.
9. Test schema/event evolutions, errors, and still-supported legacy versions.
10. Track consumers, versions, verification results, and contract retirement plans.

## 16. Checklist

Before considering a contract test suite complete, verify:

- [ ] Provider and consumer Bounded Contexts are clearly identified.
- [ ] Contracts sit at real integration boundaries rather than internal classes.
- [ ] Requests/responses or messages reflect interactions the consumer actually uses.
- [ ] Required, optional, nullable fields, and data types are distinguished.
- [ ] Semantics of money, timestamps, statuses, and units are documented.
- [ ] Meaningful error codes/statuses are tested.
- [ ] Consumer tests exercise real clients/adapters.
- [ ] Contracts do not lock providers into fields unused by consumers.
- [ ] Provider verification executes against real provider implementations.
- [ ] Provider states are deterministic, isolated, and idempotent.
- [ ] No production data or secrets appear in contract tests.
- [ ] Message contracts include versions, event IDs, and required metadata.
- [ ] Duplicates, ordering, replay, and legacy consumers are considered for async events.
- [ ] Schema compatibility is distinguished from semantic compatibility.
- [ ] CI stores contracts and verification outcomes by version.
- [ ] Deployment checks claim safety only for tracked consumer/version sets.
- [ ] Owners, change workflows, and contract retirement procedures exist.
- [ ] Contract tests are complemented by domain, component, integration, and E2E tests.

## 17. Self-Check Questions

1. Why are separate provider and consumer unit tests insufficient to prove two sides integrate properly?
2. What steps make up Consumer-Driven Contract Testing?
3. What is the purpose of provider state, and why must it be deterministic?
4. Why should a contract not include every field from the provider's Domain Model?
5. How do contract tests for HTTP differ from contract tests for events?
6. Why does schema compatibility not guarantee semantic compatibility?
7. When a provider adds an optional response field, under what circumstances can that change still break old consumers?
8. How should consumers handle duplicate events and stale events?
9. Do contract tests replace integration tests and E2E tests?
10. When can a provider retire support for a consumer contract?

**Suggested Answers:**

- Question 1: Each side may rely on different mocks and assumptions; only boundary verification of requests/responses reveals field name, status, or semantic mismatches.
- Question 2: The consumer defines interactions, tests its client against a mock provider, and publishes the contract; the provider sets up state and verifies its real implementation.
- Question 3: It establishes prerequisite data/conditions before an interaction. Determinism ensures tests are independent, repeatable, and unaffected by shared environments.
- Question 4: Contracts should carry only data and behavior the consumer needs; exposing all internals creates coupling and hinders provider changes.
- Question 5: HTTP typically tests synchronous request/response; events test schema/message metadata and emission/consumption behavior, while addressing versioning, duplicates, ordering, and replay.
- Question 6: Schemas validate only structure/types. Meanings such as currency units, timezones, statuses, or business rules can change while schemas remain valid.
- Question 7: Consumers may deserialize strictly, rejecting unknown fields or new enum values; or the new response may alter semantics even though the added field is optional.
- Question 8: Use event/message IDs, an Inbox, or business keys for idempotency; use aggregate versions/sequences when detecting late or out-of-order events; support replay within retention windows.
- Question 9: No. Contract tests verify communication boundaries; integration/E2E tests remain necessary for cross-component business workflows and runtime behavior.
- Question 10: When the consumer has stopped deploying and is no longer supported, no legacy instances/jobs remain active, and policy/owners approve retiring the contract.

## Conclusion

Contract testing enables Bounded Contexts to evolve independently while honoring integration agreements. Consumers describe the interactions they genuinely rely on; providers verify their real implementations satisfy those interactions. Good contracts specify structure, semantics, errors, and versioning while keeping internal models hidden. For synchronous APIs, test request/response and error behavior; for asynchronous events, test schemas, metadata, versions, duplicates, ordering, and replay. Bringing consumer tests, provider verification, and deployment compatibility checks into CI catches breaking changes early, while domain, integration, and E2E tests remain essential for verifying end-to-end business behavior.
