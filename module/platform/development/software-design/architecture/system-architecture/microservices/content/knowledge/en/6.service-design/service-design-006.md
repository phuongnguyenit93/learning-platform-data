# Limiting Library Dependencies and Shared Domain Models in Microservices

> **Context:** Software Design Architecture → System Architecture → Microservices → Service Design.
>
> **Goal:** understand why sharing libraries and domain models can tightly couple microservices; distinguish platform libraries, public contracts, and internal business models; and design dependencies, versioning, contracts, and translation layers so services can genuinely change, test, and deploy independently.

## 1. Why Does “Sharing Code” Become an Architectural Decision?

In a monolithic application, reusing classes is usually convenient. Multiple modules reference one library and are built, tested, and released inside a single artifact. When a model changes, the team can update every caller in one deployment.

In microservices, each service may own its own data model, business rules, and release schedule. If Order Service, Payment Service, and Billing Service all import a single JAR containing internal entities, enums, and service interfaces, a seemingly minor change can force all three services to bump versions, modify code, run integration tests, and release together on a shared schedule. The system then has multiple deployments yet remains **one tightly coupled unit of change**.

Example of a shared library:

~~~text
shared-domain.jar
  ├─ CustomerEntity
  ├─ OrderEntity
  ├─ PaymentEntity
  ├─ PaymentStatus
  ├─ InventoryReservation
  ├─ CustomerRepository
  └─ BusinessRules
          |
          +--> Order Service
          +--> Payment Service
          +--> Billing Service
          +--> Notification Service
~~~

If Payment needs to add an `AUTHORIZE_PENDING` status, every consumer relying on the enum, serialization, or exhaustive switches may have to update. A change belonging strictly to Payment leaks into unrelated business domains. If services share JPA entities, mapping or schema changes can break both compilation and runtime behavior.

The lesson is not **“ban every shared library.”** Shared libraries have value when they hold stable, domain-agnostic capabilities or well-governed public contracts. The goal is to **control the scope, dependency direction, compatibility commitments, and release lifecycle** of what is shared.

## 2. Three Concepts That Must Not Be Merged

### 2.1. Shared Technical Library

Contains utilities or mechanisms used across multiple services, such as:

- Standardized tracing and metrics collection.
- Structured logging, correlation IDs, and sensitive-data masking rules.
- Baseline HTTP client middleware for timeouts, bounded retries, and authentication.
- Well-scoped serialization or schema validation utilities.
- Baseline configurations for OpenTelemetry, health checks, or token verification.

A good technical library does not decide what “paid order,” “valid customer,” or “available stock” means. Nor does it silently call multiple other services to enforce business policy. A technical library should provide **mechanisms**, while applying those mechanisms to a domain remains the responsibility of the consuming service.

### 2.2. Public Contract

This is the information that **the API or event owner explicitly commits to consumers**:

- API routes, methods, requests, responses, HTTP statuses, and error semantics.
- Integration event schemas, event names and meanings, identifiers, and versions.
- ID formats, time formats, idempotency rules, and consistency guarantees.
- Compatibility policies, deprecation windows, and how consumers detect changes.

Contracts can be described using OpenAPI, AsyncAPI, JSON Schema, Protobuf/Avro, or suitable schema specifications. Portions of DTO or client code can be **generated** from published contracts.

A contract is not a mirror of every internal class. The provider stays free to change databases, entities, algorithms, and aggregates without breaking its committed contract. Consumers only need to understand what is **externally observable and supported**.

### 2.3. Internal Domain Model — The Business Model of One Bounded Context

A domain model holds entities, value objects, aggregates, domain services, state machines, invariants, and ubiquitous language within a business boundary.

For example, inside Payment:

~~~text
Payment Context
  PaymentAggregate
  PaymentAttempt
  Authorization
  Capture
  Refund
  PaymentPolicy
  PaymentRepository
~~~

These types help Payment protect its own rules. Order should not import `PaymentAggregate` to check whether an order has been paid. Instead, Order can consume a **public business outcome**, such as `PaymentAuthorized`, or query a status API with clear semantics.

A safe boundary looks like this:

~~~text
    Payment Service                                  Order Service
+-------------------------+                    +----------------------+
| Internal domain         |                    | Internal domain      |
| Aggregate, policy       |                    | Order, order state   |
| Repository, JPA entity  |                    +-----------^----------+
+------------+------------+                                |
             |                                             |
             v                                             |
+-------------------------+                    +-----------+----------+
| Contract-publishing     |--- API/Event ----->| Consumer ACL/adapter |
| adapter                 |                    | Maps into Order      |
| Public DTO, schema      |                    +----------------------+
+-------------------------+

No direct imports from Order into Payment's domain/persistence.
~~~

**Crucial dividing line:** sharing *public data shapes* can be reasonable; sharing *internal models and decision-making authority* usually creates dangerous coupling.

## 3. Forms of Coupling Created by Shared Libraries

Inspecting the dependency list in Gradle or Maven alone is not enough. One shared library can create multiple kinds of coupling.

### 3.1. Compile-Time Coupling

Consumers directly import classes, methods, or enums from the library. When the provider changes a method signature or type, consumer builds fail.

For example:

~~~java
// Shared domain model: example to avoid
public enum PaymentStatus {
    NEW, AUTHORIZED, CAPTURED, FAILED
}
~~~

If a consumer writes an exhaustive `switch` expression over all values and the library adds a new value, the consumer may have to modify code even though its own business logic only cares “may the order be finalized yet?” Sharing an internal enum turns Payment's internal details into an implicit commitment across every service.

### 3.2. Semantic Coupling

Code still compiles, yet the meaning of the data shifts. For example, the provider changes the meaning of `PAID` from “authorized” to “settled.” Although the JSON string is still `PAID`, Order may transition state incorrectly because it relies on the old semantics.

Semantic coupling also happens when an `amount` field changes from VND to cents, a timezone silently changes, or `null` starts meaning “unknown” instead of “absent.”

**Syntactic compatibility is not enough**: the contract must clearly state meanings and invariants consumers are allowed to rely on.

### 3.3. Release Coupling

When upgrading one shared JAR forces multiple services to release simultaneously, independent deployment erodes. Consequences include:

- Release windows become tied to multiple teams.
- Providers must maintain compatibility for un-upgraded consumers.
- Small releases trigger system-wide testing.
- Rollbacks become difficult once a newer service writes data older versions cannot read.

### 3.4. Transitive-Dependency Coupling

A shared library can drag along Spring Data, JPA providers, JSON libraries, HTTP clients, web frameworks, and unnecessary components. Two services using different versions of a transitive dependency can hit classpath, serialization, or runtime failures.

For instance, a library intended only to share a `Money` DTO ends up importing an entire database and auth module. Then a dependency bump or vulnerability in an unrelated module ripples to services that only wanted one data type.

### 3.5. Hidden Data/Transaction Coupling

Shared entities and repositories often lead to multiple services accessing the same database schema and mutating each other's tables directly. At that point, data ownership boundaries break down even if each service deploys separately.

A shared JPA entity is never a safe inter-service data contract. It carries internal mappings, lifecycles, lazy loading, cascades, and transaction assumptions that external consumers should never know about.

### 3.6. Operational Coupling

A shared library may silently spin up thread pools, broker connections, global caches, high-cardinality metrics, or unbounded retries. Upgrading its version can alter load profiles or failure modes across many services at once.

For platform libraries, explicitly publish runtime behavior: pools, timeouts, retries, resource usage, telemetry, security, and feature-disable toggles. “Sharing a library” also means **sharing operational risk**.

## 4. Why Are Shared Domain Models Usually Dangerous?

### 4.1. The Same Word Can Mean Different Things

In Domain-Driven Design, a **bounded context** defines where a model maintains consistent language and rules. A noun appearing in multiple places does not imply it should share one class.

Consider the word “Customer”:

| Context | What Does Customer Mean? | Core Information |
| --- | --- | --- |
| CRM | Person or organization under outreach | Contact info, interaction channels, lead status |
| Billing | Financially liable party | Legal entity, billing address, tax ID |
| Delivery | Physical recipient | Recipient name, shipping address, delivery instructions |
| Identity | Principal able to sign in | Identifier, credentials, access permissions |

A `UniversalCustomer` packed with dozens of fields, validations, and shared enums will change for many unrelated reasons. Every context is forced to carry all fields even when it only needs a tiny slice. An address edited in CRM might violate Billing rules; forcing one shared class cannot reconcile semantic differences.

**Better approach:** each bounded context owns its own model, exchanging purposeful identifiers and messages that each consumer maps into its own internal model.

### 4.2. Same Name Does Not Mean Same Invariants

`Product` in Catalog represents the current listing. `ProductSnapshot` in Order captures what was agreed when the customer placed the order; it must never retroactively change whenever Catalog edits descriptions. `InventorySku` tracks sellable stock and reservations, which do not necessarily share `Product`'s lifecycle.

If all three share one `ProductEntity`, a Catalog description edit risks looking like an edit to historical orders, while stock-calculation logic leaks into display-only models.

~~~text
Catalog: ProductDetails (current catalog record)
       |
       +-- PublishedProductInfo --> Order: PurchasedItemSnapshot
       |
       +-- ProductReference -----> Inventory: StockItem/SKU

Data is exchanged via contract.
Each context decides its own internal representation.
~~~

### 4.3. Shared Domain Models Can Blur Ownership

If Payment and Order reference the same `Payment` class and both can modify its status, “who decides a transaction succeeded?” becomes ambiguous. Sharing a class neither creates a distributed transaction nor keeps copies synchronized.

Determine:

- Which service is the **source of truth**?
- Which service is allowed to write and confirm status?
- Which snapshots or caches are other services allowed to retain?
- What lag is acceptable?
- When conflicts or out-of-order deliveries occur, who holds final authority?
- If the provider goes down, may the consumer decide on its own or must it wait?

When ownership boundaries are clear, two DTOs may look similar while still representing **two distinct responsibilities**. A little mapping code is a worthwhile price for autonomy.

## 5. Guidelines for What Should and Should Not Be Shared

| Component | Default Recommendation | Rationale |
| --- | --- | --- |
| Logging/tracing primitives | Can use a small platform library | Repetitive mechanisms, relatively stable |
| Auth/token validation helpers | Can share under strict security and version governance | Avoids divergent, non-standard security implementations |
| HTTP client retry/timeout middleware | Share mechanism; each service sets policy | Retry safety depends on business idempotency |
| Published OpenAPI/AsyncAPI/schemas | Maintain clear contract source; can generate code | Separates public API from implementation |
| Provider's public DTOs | Controlled sharing or per-provider generation | Consumers depend only on the exact contract needed |
| Domain entities, aggregates, repositories | Never place in cross-service shared libraries | Coupled to owner, persistence, and invariants |
| JPA entities / ORM mappings | Never use as public APIs | Exposes DB structure and internal lifecycle |
| Internal service interfaces | Never use as default distributed contracts | In-process interfaces do not model timeouts or network failures |
| Business policies and workflow state machines | Keep inside the owning context | Prevents multiple places from deciding the same rule |
| Overly broad common utilities | Avoid; split cleanly by responsibility | Easily pulls unwanted dependencies and release coupling |
| Internal test fixtures | Keep per service; publish contract fixtures separately | Prevents consumers from depending on internal structures |
| Common error wire format | Can standardize a basic envelope | Error codes, causes, and recovery remain owned by the API owner |
| Identifiers/Time/Currency primitives | Share only if semantics are truly identical and standardized | Same type name does not prove identical semantics |

“Default recommendation” never replaces real judgment. An organization might intentionally maintain a shared domain kernel across **a couple of tightly collaborating bounded contexts**. That decision must be actively governed as a co-owned boundary with coordinated schedules and shared tests. When independent deployment is the goal, the more domain behavior you share, the higher the coordination cost.

## 6. Designing Properly Scoped Shared Technical Libraries

### 6.1. Small and Crisp Responsibilities

A good library solves **one cohesive set of mechanisms**:

~~~text
platform-telemetry
  - trace propagation
  - metrics registration
  - structured log correlation

platform-http
  - baseline client configuration
  - connection pooling / deadline primitives
  - hooks for caller-chosen retry policies

platform-security
  - organization-standard token parsing/verification
  - standardized technical errors
~~~

Avoid a `"common-core"` artifact bundling `CustomerEntity`, `OrderService`, `PaymentState`, and email helpers. When a consumer only wants correlation IDs and ends up pulling the entire database stack, the library has crossed responsibility boundaries.

### 6.2. Never Decide Business Policies on Behalf of Consumers

An HTTP library can offer exponential backoff and jitter. However, it **must not automatically retry every `POST`** because that could charge a customer twice. The Payment Client must decide when retries are safe and which idempotency key to send.

A cache library can provide TTLs and invalidation APIs, yet it must not dictate “inventory may be stale by 30 seconds.” Inventory and Order must choose freshness based on invariants.

A token-verification library can validate signatures, issuers, and audiences; however, “who may issue refunds above the threshold?” belongs to the Billing/Payment owner, not a domain-blind utility.

### 6.3. Keep the Public API Minimal and Hide Implementation

Expose small interfaces and genuinely needed extension points. Avoid exporting internal classes or unstable public configurations. A library is easy to upgrade when:

- Its public API is small, well-documented, and governed by a compatibility policy.
- Default behaviors evolve in controlled ways.
- Heavy dependencies are isolated in optional modules.
- Services are not forced onto a single framework version just for one small helper.
- Releases ship with release notes, migration guides, and version-support windows.
- Tests verify real published behaviors, not merely class presence.

### 6.4. Control Transitive Dependencies

In Gradle, distinguish dependencies used purely internally from types exposed on the public API. Only when a dependency's type genuinely appears in the library's public signatures should it enter the library's API surface. Otherwise, keep implementation details tightly scoped.

Illustrative Java library example:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    // Consumers do not need to see this implementation detail.
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'

    // Use api(...) only if the underlying types genuinely appear
    // in the library's public signatures.
}
~~~

The version above is illustrative; production projects must use supported versions and dependency-governance policies. Never copy sample versions into production without checking compatibility and security patches.

**Dependency constraints / BOMs / version catalogs** align dependency versions across an organization, yet they must not turn business domains into shared libraries. A BOM coordinates platform dependencies; business model ownership stays with each service.

## 7. Constraining Dependency Direction Between Services

### 7.1. Depend on Contracts, Not Implementations

Design toward:

~~~text
 Order Service
    |
    +--> Public Payment Contract (schema/DTO)
    |            ^
    |            |
    |       Payment Service
    |
    +--> Platform Telemetry

Never:
 Order Service --> PaymentServiceImpl
 Order Service --> PaymentRepository
 Order Service --> PaymentEntity
 Order Service --> PaymentInternalConfiguration
~~~

Achieve this by publishing standalone schemas or standalone contract artifacts while keeping domains and persistence completely out of those artifacts.

### 7.2. Do Not Turn a Monorepo into a Cross-Service Compile-Time Graph

Multiple services sharing one repository **does not mean** they should import each other's Gradle projects. For example, Order must not depend directly on the Payment implementation module just to grab a DTO.

~~~groovy
// Avoid if payment-service is another full application:
dependencies {
    implementation project(':payment-service')
}
~~~

That dependency pulls in controllers, domain classes, repositories, configuration, and transitive dependencies. It prevents Order from building independently and obscures runtime boundaries.

A more controlled alternative:

~~~groovy
// Small contract artifact, published and versioned independently.
dependencies {
    implementation 'com.example.contracts:payment-api:2.3.1'
    implementation 'com.example.platform:telemetry:1.5.0'
}
~~~

Another option is skipping shared DTO JARs altogether and generating clients from OpenAPI/Protobuf schemas published by Payment. What matters is not “JAR vs. no JAR,” but that **the artifact contains only a supported contract with an explicit release lifecycle**.

### 7.3. Domain Layers Must Not Depend on Infrastructure or Other Services' Models

Even inside a service, enforce dependency direction:

~~~text
HTTP Controller / Message Consumer
          |
          v
 Application Use Case
          |
          v
 Domain Model + Domain Policies
          ^
          |
 Infrastructure Adapter (implements ports)

Integration Adapter -> External Contract -> Other Service
~~~

Order's domain model should operate on Order concepts rather than referencing Payment DTOs or HTTP annotations directly. The adapter receives Payment DTOs, maps them into a result meaningful to Order, and lets the application service apply state transitions.

As a result, changing the communication mechanism (REST to messaging, or provider A to provider B) does not force rewriting core domain logic.

## 8. Java Example: Shared JPA Entities Are an Anti-Pattern

Consider an inappropriate design:

~~~java
// Shared library imported by both Order and Payment:
package com.example.shared.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "payments")
public class PaymentEntity {
    @Id
    private String id;
    private String orderId;
    private String status;

    // Getters/setters and persistence mappings belonging to Payment...
}
~~~

~~~java
// Inside Order Service — coupled to Payment's implementation.
package com.example.order;

import com.example.shared.domain.PaymentEntity;

public class OrderPaymentDecision {
    public boolean mayConfirm(PaymentEntity payment) {
        return "CAPTURED".equals(payment.getStatus());
    }
}
~~~

Here Order knows Payment's table name and internal entity layout. The shared class carries persistence annotations, tying consumers to database schemas. If Payment evolves to multiple payment attempts, renames statuses, or splits tables, Order risks breaking even though Order's job has not changed.

A better design separates the contract from the domain entity.

~~~java
// Payment publishes a contract response DTO.
package com.example.payment.api;

import java.time.Instant;

public record PaymentDecisionResponse(
    String paymentId,
    String orderId,
    String result,
    Instant decidedAt
) {}
~~~

This is strictly a **public API** DTO; internally Payment can use different aggregates, enums, and entities.

~~~java
// Order owns its own business representation.
package com.example.order.domain;

public enum PaymentOutcome {
    APPROVED,
    DECLINED,
    UNRESOLVED
}
~~~

~~~java
// Translation layer lives in Order's adapter.
package com.example.order.integration;

import com.example.order.domain.PaymentOutcome;
import com.example.payment.api.PaymentDecisionResponse;

public final class PaymentOutcomeMapper {
    public PaymentOutcome map(PaymentDecisionResponse response) {
        return switch (response.result()) {
            case "AUTHORIZED" -> PaymentOutcome.APPROVED;
            case "DECLINED" -> PaymentOutcome.DECLINED;
            default -> PaymentOutcome.UNRESOLVED;
        };
    }
}
~~~

This example illustrates the translation rule—not a claim that every business confirms orders upon `AUTHORIZED`; each application defines its own commitment point. What matters is that Order **owns Order's business decision** and keeps Payment's internal enums/entities out of Order's domain.

If Payment adds a `REVIEWING` status, Order can temporarily map it to `UNRESOLVED` and display `PENDING` per contract while mixed versions run concurrently. Even so, the provider must still publish new statuses explicitly with compatibility commitments; a `default` branch never replaces clear semantic communication.

### 8.1. Anti-Corruption Layer (ACL)

In DDD, an **anti-corruption layer** shields a consumer's domain language from an external provider's model. It can include:

- HTTP/gRPC/message adapters and schema parsing.
- Mappers from external DTOs to internal types/concepts.
- Conversions of currency units, timezones, identifiers, and statuses.
- Rules for interpreting errors, timeouts, missing data, or unfamiliar versions.
- Safeguards preventing an internal provider field from becoming a direct constraint on the consumer.

An ACL is not a separate microservice you must deploy. Usually it is simply **code inside the consumer**. Building a “global mapping service” for all domains often adds unnecessary network coupling and a shared single point of failure.

## 9. Contract DTOs: How Much Should Be Shared?

### 9.1. Small, Use-Case-Appropriate Contracts

A public response should express what consumers need and what the provider commits to supporting—never serialize an entity's entire object graph.

For instance, Order only needs to know whether a payment was authorized for a given order, not secret tokens, internal gateway attempt states, or retry histories.

~~~json
{
  "paymentId": "pay-482",
  "orderId": "ord-912",
  "decision": "AUTHORIZED",
  "decisionVersion": 4,
  "decidedAt": "2026-11-11T08:00:00Z"
}
~~~

The contract must state clearly what **`AUTHORIZED`** means, how long it stays valid, who holds decision authority, and what the consumer must do for unknown statuses.

### 9.2. Do Not Give Every Service a Bloated `GlobalDomainTypes` Package

A package holding `Customer`, `Product`, `Order`, `Payment`, `Stock`, `Shipment`, and every enum under a `global-contract` banner forces all services onto one giant shared version. Every time any provider updates a contract, unrelated consumers face forced upgrades.

Split contracts by **provider or published capability**, for example:

~~~text
contracts/
  payment-api
  inventory-api
  order-events
  customer-identity-api
~~~

Each consumer depends only on what it actually uses. Contracts can still live in a shared repository for convenience, as long as they are versioned and released according to change scope rather than bumping every service automatically.

### 9.3. Shared DTOs vs. Schema-First: Two Different Choices

**Shared DTO JAR:** convenient in homogeneous Java stacks, type-safe, fast builds; demands discipline to keep implementations out of the artifact and avoid cascading dependency upgrades.

**Schema-first + generated clients:** reduces language lock-in and makes contracts inspectable via OpenAPI/Protobuf/AsyncAPI; still introduces wire-protocol and semantic coupling alongside code-generation, compatibility, and toolchain management.

**Manual DTOs in the consumer:** eliminates compile-time dependency on provider libraries, letting each service model incoming payloads independently; fits small contracts or strict artifact isolation, though tests are needed to catch schema drift.

No single formula fits every organization. Choose based on consumer count, programming languages, schema governance maturity, release velocity, and synchronization cost.

## 10. Contract Compatibility and Version Evolution

### 10.1. Behavioral Compatibility, Not Just Type Compatibility

Suppose Payment returns:

~~~json
{
  "paymentId": "pay-482",
  "decision": "AUTHORIZED"
}
~~~

A newer release adds an optional field:

~~~json
{
  "paymentId": "pay-482",
  "decision": "AUTHORIZED",
  "reasonCode": null
}
~~~

If consumers ignore unknown fields and existing semantics stay intact, this can be an additive change. However, strict decoders reject unfamiliar fields: providers must **test with real consumers**, rather than assuming JSON is “always flexible.”

Changes likely to break consumers:

- Renaming or removing fields used by older clients.
- Changing numbers to strings or changing units from VND to cents without updating the contract.
- Changing the meaning of `AUTHORIZE`/`CAPTURE`/`PAID` while keeping identical enum names.
- Adding enum values when consumers use exhaustive switches lacking unknown handling.
- Turning an optional field into required for legacy requests.
- Changing idempotency, timeout semantics, or error shapes consumers depend on.
- Removing events or changing message partitioning keys.
- Altering null, empty, or absent rules unannounced.

**SemVer** communicates change magnitude when teams adhere to conventions, yet bumping a major version does not automatically keep consumers compatible or prove semantics remained stable. Regression tests and migration plans remain essential.

### 10.2. Expand → Migrate → Contract

An interface evolution strategy:

1. **Expand:** the provider supports both old and new forms, adding new fields or endpoints while keeping the old contract working.
2. **Migrate:** consumers upgrade to understand the new form, deploying independently during the compatibility window.
3. **Contract:** only after verifying no consumers remain on the old form and the support window closes are old fields/endpoints removed.

Apply the same approach to internal provider database migrations: expand the schema, backfill data, support dual reads/writes during mixed-version periods, and only then drop old structures. Never treat internal tables as contracts deployed simultaneously across services.

### 10.3. Versioning Integration Events

A public event is a **declaration that a business fact occurred**. Consumers may process late or replay days later. Document:

- Event ID, event type, and schema/version.
- Aggregate/entity identifier, timestamp, and producer.
- Field meanings, data types, timezones, and units.
- Possibility of late, duplicate, or out-of-order deliveries.
- Upcasting/conversion rules when consumers upgrade versions.
- Deprecation policies and retention/replay windows.

Example:

~~~json
{
  "eventId": "evt-101",
  "eventType": "PaymentAuthorized",
  "schemaVersion": 2,
  "paymentId": "pay-482",
  "orderId": "ord-912",
  "occurredAt": "2026-11-11T08:00:00Z"
}
~~~

Never publish an entire serialized `PaymentAggregate` as a catch-all event for every consumer. If the internal aggregate gains states or reorganizes child entities, consumers will not be forced to change.

### 10.4. One API May Serve Multiple Consumer Versions Simultaneously

During rolling or canary deployments, provider v2 may serve Order v1 and Order v2 at the same time:

~~~text
Provider Payment v2
  ├─ Consumer Order v1
  ├─ Consumer Order v2
  └─ Consumer Billing v1
~~~

To deploy independently, verify contracts against **all currently supported consumer versions**, not solely the latest `main` branch. Consumer-driven contract tests and producer compatibility checks catch accidental breakage of already-deployed clients.

## 11. Avoiding Overly Broad Shared Enums, Exceptions, and State Machines

### 11.1. Shared Enums

A shared `PaymentStatus` enum often degenerates into a list of every internal Payment state. Consumers switch exhaustively over all values and break whenever the provider adds a state for a new gateway.

When a contract exposes a `decision` field, define an **API-committed set of statuses** along with rules for future values. Consumers should react safely to unfamiliar statuses—such as treating them as `UNKNOWN`/`PENDING` when business rules allow.

### 11.2. Shared Exceptions

Internal Java exceptions from a provider do not travel natively across HTTP or messaging boundaries. Sharing a `PaymentTimeoutException` class across services misleads consumers into treating remote calls like in-process exception semantics.

Distinguish clearly:

- Network/timeout errors where it is **uncertain whether the request was processed**.
- Authentication/authorization failures.
- Business rejections (e.g., insufficient funds).
- Request validation errors.
- Transient failures safe to retry per contract.

Public error codes must be documented clearly; consumers map them into their own domain states inside their ACL.

### 11.3. Shared State Machines

Payment's state machine differs from Order's state machine. An Order in `CONFIRMED` does not necessarily equate to Payment in `CAPTURED`; stock reservations and shipping policies may also factor in.

Sharing one `UniversalTransactionState` class across both causes a payment-gateway change to ripple into the order lifecycle. Better: each context defines its own states, and **events/contracts communicate conditions allowing the other context to transition**.

## 12. Avoiding Shared `BusinessUtils` and Shared Domain Services

Sometimes teams extract business rules into a library to eliminate duplication:

~~~text
common-business.jar
  calculateDiscount
  reserveInventory
  validateRefund
  changeOrderStatus
  verifyCustomerLimit
~~~

At first glance it looks convenient: “one place to edit.” Yet who owns the policy? If Discounts change for marketing campaigns and Refunds change for finance rules, the two policies evolve on different lifecycles. When multiple services call these functions directly, the library centralizes invariants without a clear runtime owner.

Remediation:

- Discount rules belong to Pricing/Promotion; APIs or published quotes expose outcomes.
- Refunds belong to Payment/Billing; callers send commands per contract.
- Inventory protects stock invariants; other services never compute reservations themselves.
- Technical utilities like canonical JSON encoding or trace propagation can be shared if genuinely domain-agnostic.

**A few duplicated adapter lines across two services can reflect deliberate decoupling.** DRY (Don't Repeat Yourself) does not mean “every similar snippet belongs in one JAR.” Business knowledge belongs to a clear owner as the single decision authority; distinct representations across bounded contexts are allowed to coexist.

## 13. Governing Shared Library Versions

Even when a library holds strictly technical utilities, it still needs its own release lifecycle.

### 13.1. Version Pinning and Dependency Management

Use reproducible versions in each service and govern updates via pull requests or equivalent reviews. Never let a common library silently shift to new behavior just because pipelines resolve `latest`.

Version governance can leverage BOMs, Gradle version catalogs, dependency locking, and vulnerability scanners. Responsibilities include:

1. Knowing which version each service runs.
2. Knowing what public APIs and runtime behaviors changed in each release.
3. Having tests confirming new versions do not break key use cases.
4. Having a clear rollback or roll-forward path.
5. Having a vulnerability-patching plan that avoids unnecessary coordinated releases.

Do not lock every service onto one exact JAR version merely to tidy up a dependency matrix. If services cannot upgrade independently when contracts remain compatible, the architecture suffers from significant release coupling.

### 13.2. Small with Few Dependencies

For a pure DTO/schema contract artifact, avoid dragging in database drivers, servlet containers, message broker runtimes, or entire Spring application starters. A lean DTO library should need only standard language types and genuinely necessary schema runtimes.

If code generation introduces heavy dependencies, publish schemas as the contract source and run generation inside each consumer to contain transitive dependencies.

### 13.3. Security and Supply Chain

Widely imported shared JARs carry high blast radius when bugs or CVEs hit. Pay attention to dependency inventories/SBOMs, artifact provenance, vulnerability scanning, artifact repository controls, publish permissions, and reviews of sensitive changes.

A shared logging library should never log tokens, access keys, payment details, or PII by default. Security libraries require dedicated owners and priority patching cycles; a shared domain library carrying sensitive data never simplifies compliance.

### 13.4. Governance Without Destroying Autonomy

A platform team can provide standard logging/tracing/CI libraries while each product team chooses when to upgrade within a support window. Good design **intentionally supports multiple concurrent versions** and supplies migration guides rather than demanding same-day upgrades across every service.

Major contract shifts may warrant notifying or coordinating with consumers. Planned coordination is normal; a red flag is when **every minor tweak requires coordination even though other services have no business reason to care**.

## 14. Testing Dependency and Contract Boundaries

### 14.1. Checking the Dependency Graph

In CI, enforce that no service holds a compile or runtime dependency on another service's implementation module:

~~~text
Allowed:
  order-service -> order-domain
  order-service -> payment-api-contract
  order-service -> telemetry-core

Forbidden:
  order-service -> payment-service
  order-service -> payment-persistence
  order-service -> shared-jpa-all
~~~

Use Gradle dependency insights/reports or dependency-graph checks. In a monorepo, apply identical rules to project dependencies to prevent accidental imports.

### 14.2. Checking Import and Package Boundaries

In Java, ArchUnit can catch package-dependency violations. Illustrative example:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

class OrderBoundaryTest {

    @Test
    void domainMustNotDependOnPaymentInternals() {
        JavaClasses classes =
            new ClassFileImporter().importPackages("com.example.order");

        noClasses()
            .that().resideInAPackage("..order.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..payment.persistence..",
                "..payment.domain.internal.."
            )
            .check(classes);
    }
}
~~~

This check guards only code imports; if coupling hides in JSON semantics, shared databases, or lockstep releases, ArchUnit cannot see it. Enforce boundaries at multiple levels.

### 14.3. Contract Tests

Providers must prove responses, statuses, errors, and events conform to published contracts. Consumers must prove mappers/adapters handle:

- Valid values, missing/optional fields, and unknown enums where allowed by contract.
- Network timeouts, lost responses after commit, `4xx`/`5xx` errors.
- Mixed old/new payloads during rolling upgrades.
- Duplicate, out-of-order, and replayed events.
- Behavioral semantic shifts, not just syntax parsing.
- Safe fallback to `UNKNOWN`/`PENDING` when evidence is incomplete.

Consumer-driven contract tests excel when a provider serves many clients. Still, running contract tests solely against the latest consumer version can still break older active consumers.

### 14.4. Tests for Shared Technical Libraries

A shared retry library must test expired deadlines, backoff, jitter, cancellation, max attempts, and idempotency preconditions. A serialization library must test schemas, encodings, and unknown fields. A security library must test token variants and access denials.

Do not stop at verifying the library builds; validate its **published behavioral commitments**. For new library releases, run at least integration checks on heavily impacted services.

### 14.5. Independent Testing as a Boundary Gauge

If Order's unit or component tests require spinning up Payment's database and payment JPA entities, Order is likely coupled too tightly. With clean contracts, Order can test its domain using a fake `PaymentPort` or adapter stub, leaving full integration tests to a higher tier.

This does not eliminate integration or E2E tests, yet it removes the need to boot the entire system for every small change.

## 15. Real-World Scenario: Order, Payment, and Billing

Suppose an e-commerce platform has three bounded contexts:

- **Order:** order lifecycle, locked-in checkout totals, cancellation/completion status.
- **Payment:** payment requests, authorize/capture/refund, gateway integration.
- **Billing:** invoicing, taxes, invoice adjustments, financial obligations.

### 15.1. Overly Coupled Design

~~~text
shared-commerce-model.jar
  CustomerEntity
  OrderEntity
  PaymentEntity
  InvoiceEntity
  PaymentStatusEnum
  TaxPolicy
  RefundPolicy
  RepositoryInterfaces

Order ----+
Payment --+--> shared-commerce-model.jar
Billing --+
~~~

An invoicing requirement adding `ISSUED_CORRECTED` bumps the shared library version. Billing upgrades, Payment is forced to upgrade because of the shared artifact, and Order risks runtime mismatches despite having nothing to do with invoices. Sharing JPA entities makes database changes break coupling even deeper.

### 15.2. Design with Clear Owners and Contracts

~~~text
Order Service
  Domain: OrderAggregate, OrderLineSnapshot
  Public: OrderConfirmed event

Payment Service
  Domain: PaymentAggregate, Attempt, Refund
  Public: AuthorizePayment API, PaymentAuthorized event

Billing Service
  Domain: InvoiceAggregate, TaxPolicy
  Public: IssueInvoice command, InvoiceIssued event

Shared platform:
  telemetry library
  security primitives
  schema registry / contract tooling

No shared Order/Payment/Invoice entities.
~~~

Order receives payment status through a public contract and updates Order per its own rules. Billing generates invoices from authoritative records or contract-aligned immutable snapshots. Payment need not know how Billing calculates taxes as long as integration contracts hold.

### 15.3. How Business Changes Stay Isolated

**Change 1 — Payment gateway adds multi-attempt support.** Payment modifies internal entities/aggregates. As long as the public contract reports `AUTHORIZE_PENDING`, `AUTHORIZED`, `DECLINED` with stable semantics, Order needs no edits.

**Change 2 — Billing adds credit memos/adjustment documents.** Billing updates its schema and rules; a public `InvoiceAdjusted` event can be added per versioning rules. Payment never imports `InvoiceAdjustmentEntity`.

**Change 3 — Order displays “verifying payment.”** Order's mapper translates `PENDING` from the contract; Order's owner decides UI/status text. The provider does not rewrite internal `PaymentState` merely to share an enum with Order.

**Change 4 — Payment switches database frameworks.** Other services do not bump JPA/Hibernate dependencies when Payment exposes only persistence-free APIs/events.

### 15.4. Coordination Still Remains Necessary

Cross-domain business workflows do not disappear:

~~~text
1. Order creates PENDING order.
2. Order asks Payment to authorize with an idempotency key.
3. Payment confirms outcome with evidence.
4. Order transitions to appropriate state.
5. Billing receives event confirming invoice eligibility.
6. Notification sends notice after commit.
~~~

Coordination points are contracts, `PENDING`/`UNKNOWN` states, retries, outboxes, idempotency, and reconciliation. When Payment times out after charging successfully, Order queries/reconciles by stable ID rather than blindly issuing a fresh transaction.

Clean boundaries do not mean **zero communication**; they mean communication flows across public protocols, clear ownership, and controlled failure handling.

## 16. Special Case: Shared Kernel in DDD

DDD defines a **Shared Kernel**: a subset of the model co-owned and shared by two bounded contexts. It can be appropriate when two contexts collaborate closely, share identical semantics, and both teams accept coordinating changes to the shared slice.

Still, distinguish:

- **Intentional Shared Kernel:** a small, highly stable set of concepts/values jointly governed and tested by co-owners.
- **Accidental Global Domain Model:** every service importing one shared entity bundle out of convenience without clear boundaries or governance.

If adopting a Shared Kernel, document explicitly:

1. Which types/rules it contains and why they cannot stay separate?
2. Which contexts and consumers are permitted to depend on it?
3. Who approves semantic changes?
4. How compatibility with consumers is verified?
5. Versioning and deprecation policies?
6. What is the split plan if the domains diverge later?

For instance, some organizations maintain a very stable core business identifier model across two subsystems. Yet **even `Money`** demands caution: Billing may round per tax law; Pricing calculates promotions at different precision; Payment operates in minor units required by gateways. Sharing `BigDecimal` plus currency code does not guarantee identical semantics everywhere.

## 17. Decision Checklist Before Creating a Shared Library

Whenever someone suggests “let's put this in `common`,” ask in order:

**1. Is this domain knowledge or a technical mechanism?** If it is a business decision with a clear owner, keep it inside the bounded context. If it is a domain-agnostic mechanism, sharing may fit.

**2. Do they truly share one meaning?** Same name (`Customer`/`Status`/`Money`) is insufficient. Compare invariants, lifecycles, units, data, and decision authority.

**3. Who holds change authority?** If a routine change on one team forces multiple teams to bump versions, the library creates release coupling. Is there a compatibility plan?

**4. How much of it does the consumer actually need?** If using one DTO pulls in an ORM/framework/database stack, shrink the artifact or switch to schema generation.

**5. Can a public contract replace it?** Instead of sharing repositories/entities, expose intent-based APIs/events. Instead of sharing business rules, let the owner return outcomes.

**6. What risks do version upgrades carry?** Watch transitive dependencies, behavioral defaults, deserialization, unknown values, security, and rollbacks.

**7. Can a small adapter snippet simply be duplicated?** If duplication is just thin mapping in two consumers, keeping code separate lowers overall coupling.

**8. Can boundaries be enforced?** Dependency rules, package/module boundaries, code reviews, contract tests, and documentation must prove services do not import each other's implementations.

**9. What happens when a service goes down?** Shared code does not solve network failures. Timeouts, idempotency, partial success, and stale data still require explicit design.

**10. What if one service is rewritten in another language later?** Public schemas and semantics must stand independently of Java JARs; if the “contract” only exists as a JPA entity, boundaries are not clear enough.

Record the decision in an ADR or design note so future engineers understand why sharing was chosen and when to revisit it.

## 18. Concise ADR Template for a Shared Library

~~~markdown
# ADR: Should we use a shared payment-contract?

Context:
- Order needs to read authorization outcomes from Payment.
- Payment owns its domain entities, gateway adapters, and state machine.

Decision:
- Payment owns the OpenAPI schema for the payment decision endpoint.
- The public contract exposes only paymentId, orderId, decision, decidedAt.
- Order maps responses into its internal PaymentOutcome.
- Do not share PaymentEntity or PaymentRepository.

Dependency rules:
- Order may use a generated client or payment-api-contract.
- Order must not import payment-service implementations.
- The contract artifact contains no JPA/Spring Data/database drivers.

Compatibility:
- Additive changes within support windows, tested against older consumers.
- New status codes must have fallback behavior and documented semantics.
- Breaking changes require a migration/deprecation plan.

Evidence:
- Independent builds, contract tests, dependency scans.
- No coordinated deployments needed for internal entity changes.

Consequences:
- Must maintain adapter/mapper code and contract releases.
- Gains lower compile-time, schema, and release coupling.
~~~

An ADR need not be lengthy; what matters is clearly recording **the decision, forbidden boundaries, compatibility rules, and consequences**.

## 19. Step-by-Step Cleanup for a System Abusing Shared Domain Models

For an existing system with a widely imported `shared-model.jar`, decouple incrementally under control.

### Step 1 — Map Current Dependencies

Record which services import which types, and whether they are used in public APIs, domains, persistence, or tests only. Classify types into:

- Pure technical utilities.
- Genuine public contracts.
- Owned domain models.
- Persistence/framework implementations.
- Test-only fixtures.
- Shared policies lacking clear ownership.

Identify recent changes that forced multi-service upgrades and any serialization/version incidents.

### Step 2 — Assign Data Ownership and Responsibilities

For each key entity and rule, pick an authoritative owner. `PaymentEntity` belongs to Payment; `InvoiceEntity` belongs to Billing; `StockReservation` belongs to Inventory. If one type serves multiple owners with divergent meanings, separate the languages even if field names match.

### Step 3 — Publish Contracts Before Changing Consumers

Create owner-managed APIs/events/schemas documenting state and failure semantics. When migrating from shared entities to public DTOs, first have the provider support the new contract while older consumers remain active.

### Step 4 — Build ACLs and Consumer-Owned Models

Replace entity imports with adapters/mappers, internal domain types, or owned snapshots. Consumers do not need a big-bang rewrite: migrate one use case at a time and track migration progress.

### Step 5 — Sever Artifact Dependencies

Split telemetry/security utilities and contracts into small artifacts. Remove references to implementation modules, ORMs, and database packages as consumers migrate. Version per service rather than forcing simultaneous upgrades.

### Step 6 — Test Compatibility and Deploy in Phases

Run unit/component tests, contract compatibility tests, and critical-path integration tests; deploy providers and consumers in compatible sequence. Verify mixed rolling versions and rollback safety.

### Step 7 — Remove the Old Shared Domain Model Once Unused

Delete legacy entities/enums/utilities only after confirming zero active consumers and no stored events/data requiring legacy decoders. For event replay or long-lived archives, legacy schemas and upcasters may need to outlive old code.

This migration **need not rewrite the entire system at once**. Focus on decoupling the highest-churn workflows and most critical invariants first.

## 20. Common Mistakes

### 20.1. “All Services Use Java, Let's Share Entities for Type Safety”

Compiler type safety does not guarantee semantic compatibility across the network. Shared JPA entities expose schemas and lifecycles, while compile-time dependencies block independent releases. Type-safe public DTOs can help if the artifact holds strictly contracts under clear versioning policies.

### 20.2. “Every Similar Piece of Logic Must Go into `common` per DRY”

Two contexts may happen to share a formula today while diverging in policy tomorrow. Merging them into `common` risks breaking one context when the other's business rules evolve. Share **truly generic, stable mechanisms**; keep business decisions with their owners.

### 20.3. “SemVer Means Zero Coordination Needed”

SemVer signals version intent; it never replaces behavioral compatibility tests. A provider might add an enum value that older consumers fail to handle, or shift the meaning of a status without changing the JSON schema. Always test against actively deployed contracts.

### 20.4. “Replacing Libraries with REST Eliminates Coupling”

A system can drop shared JARs only to introduce dozens of synchronous API calls, mirror detailed data models, or deploy in lockstep. Coupling simply moved from compile time to network/runtime. You still need coarse-grained business APIs, data ownership, and failure handling.

### 20.5. “Drop Contract Artifacts and Copy All DTOs for Autonomy”

Copying public schemas without a contract owner and tests breeds drift. True autonomy needs **one authoritative public contract source**, while consumers keep private DTOs/mappers tested for compatibility against that source.

### 20.6. “Shared Technical Libraries Cannot Affect Business Correctness”

A library that retries all `POST`s by default, changes serialization timezones, or logs sensitive fields directly impacts correctness, security, and operational cost. Public behavior of technical libraries must be governed like any shared product.

### 20.7. “Every Entity Change Forces Releasing All Services”

That is a symptom of an entity silently becoming an implicit contract. Internal persistence changes should stay isolated behind public APIs/events, expand–contract migrations, and compatibility windows.

### 20.8. “Sharing `Money`/`Customer`/`Product` Is Always Safe Since Names Match”

Shared identifiers or field names do not prove shared semantics, invariants, or lifecycles. Validate bounded contexts and contract mappings before choosing a shared value object or shared kernel.

### 20.9. “Each Microservice Must Live in Its Own Repo to Be Independent”

A shared repo can still enforce module boundaries, independent builds, and clear releases/versions. Separate repos will not save independence if services share a domain JAR or database. **Dependency direction and ownership matter more than repository count.**

### 20.10. “Zero Shared Libraries Allowed”

An absolute ban forces every service to reinvent authentication, logging, schema validation, and technical error handling with uneven quality. Controlled sharing helps when boundaries are small, change infrequently, and carry low coordination cost.

## 21. Practical Exercises

### Exercise 1 — Classify Shared Components

A team proposes a `platform-common` library containing:

~~~text
JwtVerifier
TraceContext
PaymentEntity
CustomerEntity
Money
CurrencyCode
HttpRetryExecutor
DiscountPolicy
PaymentStatus
ErrorEnvelope
JsonMapper
InventoryReservation
~~~

Classify each as: shareable technical utility; governed public contract; owner-held domain model; or needs deeper analysis due to context-dependent semantics. Explain based on invariants, rate of change, and transitive dependencies.

Hint: `JwtVerifier` and `TraceContext` lean toward mechanisms; `PaymentEntity` and `InventoryReservation` lean toward domain/persistence; `Money`, `CurrencyCode`, and `ErrorEnvelope` require checking semantics and public scope before deciding.

### Exercise 2 — Handling an Incompatible Change

Payment API previously returned only `AUTHORIZED` or `DECLINED`. The provider wants to add `REVIEWING`. Order v1 has an exhaustive switch expression; Order v2 already handles `PENDING`. Plan how to deploy provider v2 while Order v1 is still running:

1. Which contract expands, and how do older consumers handle unknown values?
2. If Order v1 cannot process the new status, what translation or compatibility window can the provider maintain?
3. Across which versions must contract tests run?
4. When may the legacy compatibility path be removed?
5. What should be shown to users while payment outcome remains uncertain?

### Exercise 3 — Refactoring a Shared JPA Entity

Order currently imports `PaymentEntity` and checks its `status` column. Payment is migrating from a single `PaymentEntity` to a `PaymentAggregate` containing multiple `PaymentAttempt`s. Propose:

- A public API or event sufficient for Order.
- Order's domain type and ACL mapping.
- Rules for timeouts or duplicate events.
- Dependencies to remove from Gradle.
- Contract tests and deployment order to avoid disrupting checkout.

### Exercise 4 — Evaluating a Shared Kernel

CRM and Billing want to share `Customer`. Write two models showing different semantics, identify any genuinely stable intersection, and decide whether a shared kernel is justified. Explain who owns billing address, contact address, legal identifiers, and address changes over time.

### Exercise 5 — Auditing “Independent Deployment”

Suppose a PR modifying the internal Payment DB schema forces Order and Billing to upgrade a library and redeploy. Diagnose possible causes:

- Shared entity or repository?
- Public DTO carrying persistence types?
- Overly broad versioned artifact?
- Consumer coupled to internal enums/state machines?
- Contract lacking a compatibility window?

Propose at least one change so the next database modification **requires deploying only Payment** when public behavior stays unchanged.

## 22. Self-Check Questions

1. Distinguish shared technical libraries, public contracts, and internal domain models. Why do all three have different lifecycles?
2. Why can sharing a JPA entity across services break data ownership?
3. How do compile-time, semantic, transitive, release, and runtime coupling differ?
4. Why is `Customer` in CRM not necessarily identical to `Customer` in Billing?
5. When is a contract DTO JAR useful, and when should schema-first/generated clients be preferred?
6. Why do shared internal enums easily couple consumers to provider details?
7. Is “an additive change in JSON is always backward compatible” true or false? Why?
8. If a retry library automatically resends payment `POST`s, what is the risk and who owns the retry policy?
9. Why does a shared domain model not guarantee transactions across multiple services?
10. How does an intentional Shared Kernel differ from an accidental global domain model?
11. If each service sits in its own repository yet all share one database schema, have you achieved architectural independence?
12. What can contract tests prove, and which tests can they never replace?
13. Why do consumers need an ACL when integrating with another service's API?
14. Is “never duplicate code” an absolute rule in microservices design?
15. When dismantling an existing `shared-model.jar`, why publish contracts and migrate consumers before deleting the old model?

## 23. Key Takeaways

- **A shared library is an architectural dependency**, not merely a utility to save lines of code. Evaluate changeability, upgrades, and failure propagation.
- **Keep domain entities, aggregates, repositories, and invariants inside their owning context.** Never let a shared JAR become the business owner for the whole system.
- **Publish APIs/events tailored to business capabilities**, sharing only narrowly scoped public schemas/DTOs with clear versions and semantics. Consumers map payloads into their own models via ACLs.
- **Share genuinely stable technical mechanisms** such as tracing or token verification when clear value exists, while leaving retry policies, data freshness, and business decisions to each service.
- **Reduce compile-time, data, runtime, release, and operational coupling.** Dropping a shared JAR only to add dozens of synchronous calls may not be an improvement.
- **Control transitive dependencies, security, version pinning, and contract compatibility.** Provider changes must remain compatible with running consumers throughout published support windows.
- **Tolerate small representation duplication when bounded contexts carry different meanings.** Over-sharing often costs more than maintaining a few separate mappings/DTOs.
- **A clean boundary lets providers change internal implementations and schemas without forcing consumer updates**, provided public contract commitments and semantics remain intact.
- **Measure effectiveness through real changes and releases:** does an internal Payment change force Order or Billing to edit and redeploy? If yes, trace back the dependency and fix that boundary.

**Final question:** *If tomorrow a service replaced its entire database, framework, or internal algorithm without changing its public outcomes, would other services need to know and bump versions?* The answer clearly reveals the quality of your library and shared-model boundaries.
