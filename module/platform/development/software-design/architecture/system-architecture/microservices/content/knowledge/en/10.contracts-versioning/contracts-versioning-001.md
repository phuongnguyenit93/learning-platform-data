# API and Message Contracts as Coordination Boundaries Between Teams

## 1. Why Are Contracts More Important Than Arrow Diagrams?

In a microservices system, multiple teams can develop and deploy different capabilities: Order, Payment, Inventory, Customer, Notification, and Reporting. Each team has its own repository, release schedule, database, and work priorities. When one service calls another over HTTP or receives events via a message broker, **the real dependency point is not just a network address or topic name, but a contract of observable behavior**.

If Order needs Payment to return a transaction status, the Order team should not have to read Payment's source code to guess what each status value means. If Inventory emits a `StockReserved` event, the Notification team needs to know when the event is emitted, whether it can be delivered as a duplicate, and which fields are guaranteed to exist. If Payment renames a JSON field and forces all consumers to fix it within a day, the teams do not yet have a stable coordination boundary even though the software has been split into multiple services.

**API and message contracts are coordination boundaries between teams** because they specify what the provider commits to and what the consumer is allowed to depend on. Internal implementation details can change; other parties continue to work as long as behavior stays within the published contract.

Objectives:
- Distinguish a contract from an endpoint, schema, source code, and internal documentation.
- Identify ownership and obligations of providers and consumers.
- Design synchronous APIs and asynchronous messages with clear business semantics.
- Define compatibility, versioning, and change processes that do not require lockstep deployments.
- Apply contract testing, catalogs, operational observability, and cross-team coordination mechanisms.
- Practice with an e-commerce example and real-world contract migration scenarios.

**Core principle:** A good contract lets the provider change its implementation without breaking consumers; it lets consumers build features on verifiable commitments rather than implicit assumptions.

## 2. What Is a Contract and What Is It Not?

An integration contract describes **valid interactions and observable outcomes** between parties. For an API, it typically includes paths, methods, request/response structures, statuses, errors, authorization, idempotency, timeouts, and business semantics. For messages, it also includes message type, envelope, payload, emission timing, ordering, routing keys, redelivery rules, replayability, and schema evolution rules.

An OpenAPI, AsyncAPI, JSON Schema, Avro schema, or Protobuf file defines an important part of a contract. However, **a valid schema does not prove correct business behavior**.

For example, an API returns:

~~~json
{
  "paymentId": "pay-77",
  "status": "SUCCESS"
}
~~~

Two teams might interpret this differently:
- Team A understands `SUCCESS` to mean the provider has collected the funds and the transaction is recorded as effective.
- Team B understands `SUCCESS` only to mean the payment request has been queued for processing.

The JSON is identical, but the business contract is different. Without semantic documentation, a consumer could confirm an order when Payment has not yet completed.

### 2.1. Public Surface vs. Internal Details

**Allowed to depend on under the contract:**
- Command, endpoint, or event names and their published semantics.
- Required fields, types, and units.
- Retry rules, errors, statuses, and documented operational guarantees.
- Committed version transition/deprecation schedules.

**Must not be treated as part of the contract unless explicitly published:**
- Internal table names, column names, or database relationships of another service.
- JPA class structures, domain entities, or private methods.
- Ordering of internal implementation functions or framework names.
- How the provider organizes containers, internal queues, or caches.
- A field that happens to appear in a response but is not part of the supported contract.

When consumers rely on internal details, a reasonable provider change becomes a cross-team change, breaking release independence.

### 2.2. A Contract Does Not Mean an API Is Frozen Forever

Contracts can evolve. What matters is that changes are **classified, announced, compatibility-checked, and rolled out in phases**. Having "version v1" is not enough if v1's semantics silently change on every release.

## 3. A Contract Is an Organizational and Responsibility Boundary

When teams work independently, it must be clear who decides, who implements, and who is impacted.

| Role | Primary Responsibilities |
|---|---|
| **Provider / producer** | Owns behavior and source data, publishes APIs/events, maintains commitments, evaluates changes |
| **Consumer** | Uses the contract as defined, makes required assumptions explicit, tolerates scenarios permitted by the contract |
| **Domain owner / product owner** | Resolves business meaning and critical invariants |
| **Platform team** | Provides API gateway, broker, schema registry, observability, and pipeline infrastructure; does not claim ownership of business decisions |
| **Security/compliance** | Defines authorization, sensitive data, security, and appropriate retention requirements |
| **Architecture review / technical lead** | Helps oversee cross-domain dependencies, risks, and evolution plans when impact is broad |

One team may hold multiple roles. The key is that **each contract has one ultimate owner** to clarify meaning, approve changes, and handle incidents.

### 3.1. Responsibility Does Not Lie Only with the Provider

The provider must keep its promises, but the consumer must also behave according to the contract.

For example, if an API states that `middleName` is optional, the consumer must not assume it always has a value and crash on `null`. If an event has at-least-once delivery, the consumer must not assume it is received only once. If an API declares an extensible enum, the consumer should not hardcode an exhaustive switch without an unknown-value branch when the contract requires tolerating it.

Conversely, a provider must not use "consumers should be flexible" to justify removing a required field that is currently in use.

### 3.2. Team Autonomy Is Measured by the Ability to Change

A practical question:

> If Payment switches from one payment provider to another, do Order and Notification need code changes?

If Order depends only on `ChargePayment`, `PaymentCaptured`, and the published business statuses, internal changes typically do not require consumer edits. If Order depends directly on the old provider's `gatewayTransactionCode`, the contract boundary has leaked.

Similarly, if Inventory migrates from PostgreSQL to another datastore and only swaps its internal repository, consumers should not have to edit DTOs or scripts that directly query Inventory data.

## 4. Designing Contracts from Domain Language

The starting point of a contract should not be "what columns are in the database." Ask:
- Which **behavior** does the consumer want to request?
- What facts does the provider have authority to confirm?
- What constitutes success, business rejection, and an indeterminate outcome?
- Which data truly needs to cross the boundary?
- Which statuses is the consumer allowed to base decisions on?

For example, in an e-commerce system, meaningful phrases include:
- `ReserveStock`: request Inventory to reserve stock.
- `StockReserved`: Inventory confirms that stock reservation has occurred.
- `CapturePayment`: request Payment to capture funds according to policy.
- `PaymentCaptured`: Payment confirms the capture has taken effect.
- `OrderConfirmed`: Order confirms the order meets business conditions.

Avoid vague names like `UpdateStatus` that hide an important decision. A command **request** and an event **that has already happened** are not interchangeable.

### 4.1. Avoid Exposing Internal Models

Suppose Payment uses an internal enum:

    GATEWAY_APPROVAL_PENDING
    PROVIDER_AUTHORIZED_3DS
    SETTLEMENT_QUEUE_WAITING
    CAPTURED
    PROVIDER_RETRY_LATER

Order does not necessarily need to understand every provider-specific state detail. The contract between Order and Payment can publish:

    PENDING
    CAPTURED
    DECLINED
    NEEDS_RECONCILIATION

Payment translates from internal states to domain concepts sufficient for Order. If the payment provider changes, Payment updates its adapter without forcing Order to absorb all gateway knowledge.

### 4.2. Anti-Corruption Layer

When integrating with legacy systems or domains with different terminology, a translation layer can:
- Map external data to the internal model.
- Translate statuses according to agreed semantics.
- Convert currency units, time zones, or identifiers.
- Protect invariants at the owning boundary.

This layer should not become a dumping ground for all business rules; its responsibility is protecting the model boundary, not duplicating decision authority.

## 5. Synchronous API Contracts: More Than HTTP Methods

An API contract typically needs to describe at a minimum:

1. **Operation:** business purpose and authorized callers.
2. **Request:** path, method, headers, body, types, constraints, and meaning of missing values.
3. **Response:** status codes, body, meaning of each status, and when the result takes effect.
4. **Errors:** distinguishing invalid data, business rejection, conflicts, transient errors, and uncertain outcomes.
5. **Security:** authentication and authorization by tenant/resource/scope.
6. **Idempotency:** does resending the same request create a second side effect?
7. **Timing:** timeouts, deadlines, and how late results are handled.
8. **Operational behavior:** rate limits, pagination, sorting, retry hints, and read consistency level when committed.
9. **Versioning:** what can change and the deprecation policy.
10. **Observability:** `requestId`, `correlationId`, and traces for user support.

### 5.1. Example of a Semantic Command

~~~http
POST /inventory/reservations
Authorization: Bearer <token>
Idempotency-Key: reserve-order-123
Content-Type: application/json

{
  "orderId": "ord-123",
  "items": [
    {"sku": "SKU-7", "quantity": 2}
  ]
}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /inventory/reservations/res-456
Content-Type: application/json

{
  "reservationId": "res-456",
  "orderId": "ord-123",
  "status": "RESERVED",
  "expiresAt": "2026-11-12T10:00:00Z",
  "version": 1
}
~~~

What the contract must make explicit:
- `RESERVED` means Inventory has checked conditions and recorded an effective reservation according to policy.
- The `expiresAt` deadline is calculated using Inventory's clock and rules, not decided by the client.
- The same `Idempotency-Key` with the same payload represents a single intent; retries do not create additional independent reservations within the defined key retention window.
- The same key with a different payload will be rejected or report a conflict according to policy.
- The client must not directly modify reserved quantity by running an `UPDATE` on Inventory's table.

This is one design option; not every API must use `201`. If the command is only accepted for later processing, `202 Accepted` and an `operationId` often reflect the semantics more accurately.

### 5.2. Error Codes Must Be Sufficiently Distinct

| Scenario | Contract Meaning | How the Consumer Should Behave |
|---|---|---|
| 400 or validation error | Invalid request | Fix the data; do not retry verbatim |
| 401/403 | Missing authentication or unauthorized | Handle identity/permissions; do not attempt to bypass |
| Business rejection | Checked, but rejected by business rules | Display valid reason; optionally offer alternatives |
| 409 Conflict | State/version or idempotency key conflict | Re-read or handle according to rules |
| 429 Too Many Requests | Load limit reached | Respect `Retry-After` when provided; retry with control |
| 503 | Temporarily unavailable | Retry when safe, with backoff and deadline |
| Timeout/connection lost | Outcome could not be observed within deadline | Query status if the operation has side effects |

Not every business rejection maps uniquely to a standard HTTP status; meaningful business error codes should be defined. Do not expose SQL errors or stack traces as part of a normal contract.

### 5.3. Read Contracts Must Specify Freshness

`GET /orders/{id}/summary` may read from an asynchronous projection. In that case:
- The response may not immediately reflect a recently accepted command.
- `sourceVersion`, `projectionUpdatedAt`, or read-your-writes rules can be published if supported.
- Consumers must not use stale data from the summary to approve refunds if Payment is the authoritative source.

A fast query is not automatically strong enough for invariant-bearing decisions. The contract must state **what purposes the data is allowed to be used for**.

## 6. Asynchronous Message Contracts

Messages are typically sent via Kafka, RabbitMQ, other brokers, or an event platform. With asynchronous communication, sender and receiver do not have to be online at the same time. This reduces real-time coupling but increases the need to define lifecycles and delivery guarantees.

Distinguish between:
- **Command message:** requests a component to perform an action. The receiver may accept or reject it.
- **Event message:** announces a fact that has occurred under the emitter's authority.
- **Integration event:** represents a fact for teams outside the bounded context to understand and use; not necessarily identical to an internal domain event.
- **Notification message:** information about a state/event, not necessarily creating a business obligation on the receiver.
- **Snapshot/update message:** data for synchronizing projections, which may require clear versions and merge rules.

### 6.1. Example Event Envelope

~~~json
{
  "eventId": "evt-inv-9921",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "aggregateId": "res-456",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-12T09:57:00Z",
  "correlationId": "checkout-123",
  "data": {
    "reservationId": "res-456",
    "orderId": "ord-123",
    "expiresAt": "2026-11-12T10:00:00Z"
  }
}
~~~

Meanings to agree on:
- Inventory is the authoritative party confirming the reservation.
- `eventId` is the event identifier, helping consumers detect replays.
- `aggregateId`/`aggregateVersion` support ordering and state handling for the same object.
- `occurredAt` describes when the event was determined per published semantics; consumer timestamps should not be used as evidence of global business order.
- `correlationId` is for tracing; it does not replace a command's idempotency key.
- `data` is the contract payload, not a raw copy of an internal table.

### 6.2. Messages Need a Delivery Contract

A valid schema cannot answer:
- Can the broker redeliver the same message?
- Is ordering guaranteed within a partition/key, or not guaranteed at all?
- Can a consumer receive version 5 before version 4?
- How long are messages retained and replayable?
- When a schema is unreadable or a consumer fails, where does the message go?
- If the producer sends successfully and crashes before marking progress, could it resend?
- If the consumer finishes applying changes and crashes before ACK, how is reprocessing handled?

Many application systems use **at-least-once delivery**, so consumers must be designed to handle duplicates. A platform's "exactly-once" may apply only within a bounded scope; do not assume it automatically guarantees an external payment call happens only once.

### 6.3. Versioning and Ordering Rules

Suppose a consumer receives:

    OrderStatusChanged(order=123, version=8, status=PAID)
    OrderStatusChanged(order=123, version=7, status=PENDING)

Blindly updating in arrival order will regress the projection state.

One solution is a version guard when the event carries full state:

~~~sql
UPDATE order_projection
SET status = :incomingStatus,
    source_version = :incomingVersion
WHERE order_id = :orderId
  AND source_version < :incomingVersion;
~~~

For delta events (e.g., `QuantityAdded +1`), missing versions cannot simply be skipped because the full sequence is needed to compute the correct result. In that case, the consumer must replay, wait for missing parts, or refresh from the authoritative source. The contract must state whether an event is a **snapshot** or a **delta**.

### 6.4. Never Emit an Event Before the Fact Takes Effect

A producer should not emit `PaymentCaptured` first and then commit Payment in the datastore assuming everything will succeed together. If the transaction rolls back after the event has been consumed, teams may act on a fact that never took effect.

A common mechanism is the **transactional outbox**: state changes and the outbox record are committed in the same local transaction. A publisher dispatches the event afterward; consumers must still tolerate duplicates when the publisher retries.

Outbox ensures the link between source state and intent to publish a message, without turning multiple services into a single shared ACID transaction.

## 7. How Do API Contracts and Message Contracts Differ?

| Aspect | Synchronous API | Asynchronous Message |
|---|---|---|
| Interaction timing | Caller usually waits for a response within a deadline | Producer/consumer do not need to be online simultaneously |
| Outcome | Response/error observed immediately if connection succeeds | Outcome may arrive later via events, state queries, or workflows |
| Availability dependency | Provider unavailability can cause immediate request failure | Brokers and buffers decouple timing but do not remove recovery requirements |
| Error semantics | HTTP/gRPC status, timeout, retry | ACK, redelivery, DLQ, replay, poison message |
| Ordering | Per call and specific guarantees | Depends on partition, key, and protocol |
| Versioning | Path/header/media type or chosen model | Event type, schema version, registry, compatibility rules |
| Duplicate data | Client command retries | Broker redelivery, replay, and producer retries |
| Observability | Per-request latency/response status | Lag, backlog, convergence time, consumer status |
| Common pitfalls | Deep synchronous call chains and unclear timeouts | Semantically poor event schemas, non-idempotent consumers |

**Neither option is always better.** Synchronous APIs fit when the consumer needs an immediate answer. Events fit when parties can react later or need to reduce availability coupling. A system often uses both; contracts must document their respective boundaries.

## 8. Choosing Which Data to Publish in a Contract

### 8.1. Only Publish Information External Parties Are Entitled to Depend On

If Inventory has a `stock` table with columns `internal_shard`, `supplier_priority`, `reservation_lock_version`, and `warehouse_legacy_key`, do not automatically include every column in the `StockReserved` event. Every published field can become a long-term compatibility obligation.

Publish the values consumers need for approved use cases: `reservationId`, `orderId`, effective status, expiration time, version, and minimal relevant details.

### 8.2. Avoid Ambiguous References

Questions the schema must answer:
- Are amounts in minor units or decimal numbers? How is currency represented?
- Does time use UTC and which specific format? Does time zone have business significance?
- Are IDs globally unique or scoped to a tenant?
- How does a `null` field differ from an absent field?
- For an empty collection, does it mean zero items or unloaded data?
- Are enums closed or do they accept future values?
- Does a boolean `archived` represent soft deletion or another business state?

A silent switch from `amount = 12.50 USD` to `amount = 1250 cents` can break business logic even though both sides still see a number.

### 8.3. Do Not Send Unnecessary Sensitive Data

Messages may be accessed by multiple consumers, storage systems, dashboards, or monitoring services. Only publish data appropriate for the purpose and permissions, and define retention limits and deletion policies where required. Do not treat an internal network or private broker as an excuse to send card details, secret tokens, or unnecessary personal data.

When a field must be removed for security or legal requirements, a change plan is needed that prioritizes data protection and assesses consumer impact; security requirements may force a breaking contract change and require an appropriate emergency process.

## 9. Compatibility: Designing for Two Versions to Coexist

A microservices system must not assume all services deploy at the exact same moment. During a rollout, you can have:
- New producer, old consumer.
- Old producer, new consumer.
- Multiple provider replicas running two versions in parallel.
- Old messages replayed after a consumer has updated its code.
- Mobile clients that remain un-upgraded for weeks.

Therefore, **compatibility direction** must be explicit.

### 9.1. Compatibility with Old Data and New Data

- **Backward compatibility** is commonly used to mean a new reader version can still read data created by an older writer; however, some tools define the term in a specific producer/consumer context.
- **Forward compatibility** typically means an older reader can still read/understand data from a newer writer within the supported scope.
- **Full compatibility** targets both directions under the system's ruleset.

When using a schema registry, read the exact definition of `BACKWARD`/`FORWARD`/`FULL` modes and the version scope checked (against the latest version vs. entire history). Do not infer business semantics merely from the mode name.

### 9.2. Changes That Are Usually Lower Risk

Depending on format and consumer parser behavior:
- Adding a truly optional field with a clear default.
- Adding a new endpoint alongside the old endpoint.
- Publishing a new event type while keeping the old event type during a transition period.
- Expanding query capabilities without changing the meaning of existing queries.
- Adding metadata values that consumers are contractually required to ignore if unknown.

**Never assume adding a field/enum is always compatible.** A consumer using a strict JSON parser may reject unknown fields; an exhaustive switch may fail on a new enum value; a field optional in the schema may become effectively required in a business flow. Compatibility must be verified against running consumers.

### 9.3. Changes That Can Be Breaking

| Change | Why It Is Dangerous |
|---|---|
| Removing or renaming a field in use | Consumers cannot read it or misinterpret it |
| Changing type from string to number | Parsers and logic may break |
| Changing amount units | Monetary errors without schema errors |
| Changing status meaning | Consumers make wrong decisions even though the response parses |
| Adding an enum value when consumers do not support extensibility | May crash or be treated as the wrong state |
| Turning an idempotent command into non-idempotent | Retries create duplicate effects |
| Changing event ordering for the same aggregate | Projections may become incorrect |
| Changing the definition of an occurred event | Orchestration and analytics logic may change meaning |
| Changing from synchronous result to async acceptance | Callers may treat `202` as completed |
| Removing an endpoint or lowering SLA outside agreement | Consumers can no longer meet their SLOs |

### 9.4. Schema Compatibility Differs from Semantic Compatibility

Adding a `providerRef` field to a `PaymentCaptured` message may be structurally compatible. However, if the producer starts emitting `PaymentCaptured` when the payment is only authorized (not yet captured), that is a critical semantic breaking change.

**Behavioral tests, business examples, and field interpretation rules** are required—not just schema validators.

## 10. API Versioning: Choosing a Maintainable Strategy

Common options:
- Versioning in the URL: `/v1/orders`, `/v2/orders`.
- Header or media type versioning.
- Field or resource type versioning when genuinely needed.
- Compatible evolution without changing the major version for minor adjustments.

There is no single strategy right for every organization. Pick one clear, consistent approach with tooling support and consumer guidelines.

### 10.1. When Should a Major Version Be Created?

Usually when the old semantics that consumers depend on cannot be preserved:
- Changing the meaning of an operation.
- Removing fields/structures that are no longer needed but still used by old consumers.
- Switching a synchronous model to asynchronous with markedly different observable behavior.
- Changing units, authorization rules, or statuses in a way that cannot be hidden behind compatibility.

A major version is only useful when v1 and v2 have support policies, transition deadlines, and a way to measure consumer adoption. If v2 is released and v1 is shut off immediately without agreement, teams are still forced into lockstep deployments.

### 10.2. How Does SemVer Help?

Semantic Versioning communicates **compatible vs. breaking** changes by version number. However, SemVer for libraries does not by itself solve runtime compatibility for APIs or broker-stored events. You must specify the version scope: schema version, client artifact, API endpoint, event type, or behavior contract.

`"2.1.0"` does not tell you whether historical data can be replayed, whether HTTP error meanings changed, or until what date old consumers remain supported unless the organization defines additional policy.

## 11. Versioning and Schema Registry for Messages

A message ecosystem can store schemas by subject/event type, check compatibility, and attach schema IDs/versions during serialization. Options like Avro, Protobuf, and JSON Schema have different evolution rules.

### 11.1. With JSON

If consumers parse JSON flexibly, clear rules are needed for unknown fields, nullability, optionals, and enums. Adding a field may be safe for one consumer while breaking a strict consumer.

### 11.2. With Protobuf

Protobuf field numbers play a critical role in wire compatibility. When removing a field, reserved numbers and names must be managed per format rules to avoid accidental reuse for a different meaning. Adding fields must also consider defaults/absence and whether business logic interprets them accurately.

### 11.3. With Avro

Avro has writer/reader schema rules and default values. The compatibility mode in use must be checked carefully, especially when adding/removing fields or changing types. Do not assume that a "successfully registered" schema means the entire event is semantically compatible.

### 11.4. Specify Message Retention and Replay

A new consumer may read events emitted six months earlier. Checking a new consumer only against the current producer is therefore insufficient if the system supports replaying old data. Version compatibility must cover the committed retention/replay window, or provide controlled upcasters/migrations.

## 12. Contract Change Process: Expand, Migrate, Contract

A practical process for changes that risk impacting multiple teams:

### Phase A — Expand

The provider expands capabilities while keeping the old path:
- Add new fields or endpoints.
- When changing events, optionally dual-emit old and new events for a period.
- Write schemas/examples and document the new meaning.
- Add compatibility contract tests.
- Measure which consumers are still using the old path.

### Phase B — Migrate

Consumers update gradually:
- Run the new consumer against both old and new data.
- Roll out via canary or by traffic cohort.
- Compare outcomes on real cases.
- Monitor errors, DLQ, lag, and shifts in business metrics.
- Agree on the timeline for consumers to switch over.

### Phase C — Contract

Only when prerequisites are met:
- Retire the old portion of the contract.
- Remove fields/endpoints/topics that are no longer supported.
- Update the catalog, announcements, runbooks, and schema registry.
- Record evidence that consumers have migrated to the required extent.

**Never reverse the order:** removing a field first and telling consumers to fix their code the same day turns a contract boundary into a release dependency.

### 12.1. Example: Splitting Customer Name Information

Old contract:

~~~json
{"customerId":"cus-123","fullName":"Nguyen Van A"}
~~~

New contract wanting to split:

~~~json
{
  "customerId": "cus-123",
  "givenName": "A",
  "familyName": "Nguyen Van",
  "fullName": "Nguyen Van A"
}
~~~

In the expand phase, retain `fullName` during the support window; ensure the new fields have clear meanings and handle international names or structures that do not fit a naive split. Consumers migrate to the new data; only later consider removing `fullName` if truly necessary and compatibility has been agreed upon.

**Note:** This example only illustrates the contract process; do not assume all names can be accurately split into `givenName`/`familyName` via simple string splitting.

## 13. Consumer-Driven Contract Testing

**Consumer-driven contract tests** allow consumers to express the interactions they actually need; the provider verifies that accepted interactions still work. This catches breaking changes before deployment.

An Order consumer might require:
- `ReserveStock` with valid quantity returns `reservationId` and `status`.
- Insufficient stock returns a clear business error.
- Same idempotency key and payload are treated as the same intent.
- Required response fields retain the right semantics.
- If a status API exists, a reservation can be queried by ID.

### 13.1. Contract Tests Are Not Provider Unit Tests

Unit tests verify internal implementation and business rules. Contract tests verify the **observable interface** between provider and consumer. End-to-end integration tests verify deployment paths, environments, and dependencies, though they are typically slower and harder to diagnose.

Test types complement one another:
- Schema validation: structure is valid.
- Provider/consumer contract: promised interactions hold.
- Domain behavior tests: business rules are correct.
- Integration tests: infrastructure, serialization, auth, and networking work.
- Resilience tests: retries, timeouts, redelivery, and failover are safe.

### 13.2. Do Not Hardcode Assertions on Every Unrelated Field

If a consumer only uses `orderId` and `status`, a test comparing the entire JSON including constantly changing metadata creates brittle false dependencies. Tests should assert **what the consumer needs and the provider commits to**, while checking remaining fields against general schema rules.

However, do not use the "test only a subset" principle to skip `amount`/`currency`/`authorization` or fields carrying critical invariants.

### 13.3. Event Contract Testing

Event consumers should verify:
- Event type, schema, and required fields.
- Appropriate IDs and versions.
- Handling of unknown optional fields.
- Handling of duplicates and out-of-order messages.
- Replay of historical events.
- No reliance on unpublished data.
- Sensitive fields restricted per contract.

Consumer-driven contracts can verify schema and parts of semantics, but real-broker integration tests are still needed when ordering, partitions, and ACK/redelivery matter.

## 14. Contracts and Cross-Team CI/CD

A pipeline can automate:
1. Validate OpenAPI/AsyncAPI/schemas.
2. Analyze diffs between the new branch and currently supported versions.
3. Check for breaking changes according to format rules.
4. Run provider tests and published consumer contracts.
5. Verify examples and generated clients when code generation is used.
6. Publish versioned contract artifacts.
7. Run canaries and monitor production errors and metrics.
8. Allow retiring old contracts only after migration conditions are met.

### 14.1. Generated Clients Help but Do Not Eliminate Semantic Responsibility

Generating SDKs from OpenAPI/Protobuf avoids type errors and reduces boilerplate. However, an SDK does not automatically know that:
- A `ChargePayment` timeout may have already collected funds.
- A `status` field may come from a lagging read model.
- An event may be redelivered.
- A new enum value may require unknown handling.
- A refund must obey business invariants.

SDKs should accurately reflect the contract and expose clear statuses/errors to consumers, without hiding uncertain outcomes behind unsafe automatic retries.

### 14.2. Contract Artifacts Are Versioned Outputs

Schemas can live in the provider repository or a shared catalog. What matters:
- The provider retains authority over behavior.
- Artifacts are versioned and traceable to releases.
- Consumers have a way to retrieve supported versions.
- Never silently mutate an artifact published as immutable if the process promises artifact immutability.
- Maintain change history and notifications.

A shared repository holding schemas does not mean every team must release code together; it is simply a contract publishing mechanism.

## 15. Cross-Team Coordination Process Before Major Changes

For changes impacting multiple capabilities, a **contract change proposal** should include:

- Name, owner, system, and business objective.
- Current API/event and currently committed behavior.
- Problem to solve, change options, and rationale.
- Compatible vs. breaking aspects.
- Known consumers and potential scope of unknown consumers.
- Expand/migrate/contract plan.
- Milestones and end-of-support criteria.
- Security, personal data, and compliance considerations.
- Rollout/rollback plan including historical data.
- Verification tests and metrics.
- Contact mechanism if a consumer cannot upgrade in time.

Reviews should focus on **contract impact**, without requiring external teams to weigh in on every implementation detail. Appropriately scoped coordination is an architectural benefit.

### 15.1. Lightweight RACI for a Change

| Activity | Provider | Consumer | Platform | Product/domain |
|---|---|---|---|---|
| Clarify business semantics | Accountable within service scope | States needs | Supports | Co-decides cross-domain rules |
| Design request/event schema | Leads | Contributes needs | Guides standards | Validates domain impact |
| Assess breaking changes | Leads | Confirms expectations | Provides checking tools | Assesses experience risks |
| Implement and roll out | Provider manages its side | Consumer manages its side | Supports pipeline | Approves product changes if needed |
| Monitor and handle errors | Monitors provider contract | Monitors consumer impact | Monitors infrastructure | Handles business consequences |

This table is an example assignment; organizations should designate a single final accountable owner fitting reality, avoiding situations where multiple people are "jointly responsible" and nobody decides.

## 16. Choosing Communication Channels as Part of the Contract

A synchronous API and an asynchronous event may both describe the same capability, but consumers must not assume they are equivalent.

For example:
- `ReserveStock` is a command requiring an accepted or rejected outcome.
- `InventoryReserved` is an event stating the reservation has taken effect.
- `GET /reservations/{id}` allows querying state.
- `InventoryReservationExpired` announces a reservation is no longer valid per policy.

The contract must explain timing relationships:
- After HTTP `202`, the event may not have appeared yet.
- After receiving `InventoryReserved`, the consumer has evidence of reservation at that version.
- When an expiration event arrives, version and state must be checked to avoid an old event corrupting a newer state.
- Never treat a delayed event as proof that the producer has not processed it.

### 16.1. Avoid Overly Long Synchronous Call Chains

If Order calls Pricing, Pricing calls Customer, Customer calls Loyalty, and Loyalty calls Promotion to return a price, a small issue at one party can affect the latency and availability of the entire chain.

A semantically rich `QuotePrice` contract can hide Pricing's internal orchestration or consolidate rules needing a single decision. Not every dependency should be replaced with events; what matters is defining boundaries for **who is responsible for returning the result** and **the consequences when a dependency is slow**.

### 16.2. Avoid Disguised Commands as Events

If a `PaymentCaptured` event expects Inventory to unconditionally release stock, business errors can occur. Inventory needs an explicit `ReleaseReservation` **command** with sufficient information to decide, or a defined saga for cancellation/completion.

Do not emit an event named `"DoPaymentNow"` and treat it as a fact that already happened. Contracts must distinguish intent from fact.

## 17. End-to-End Example: Order and Payment

Suppose Order creates orders and Payment processes transactions via an external provider.

### 17.1. Command Contract from Order to Payment

~~~http
POST /payments/operations
Idempotency-Key: charge-order-123-v1
Content-Type: application/json

{
  "orderId": "ord-123",
  "amountMinor": 500000,
  "currency": "VND"
}
~~~

Response when only accepted for processing:

~~~http
HTTP/1.1 202 Accepted
Location: /payments/operations/pay-op-777
Content-Type: application/json

{
  "operationId": "pay-op-777",
  "status": "PROCESSING"
}
~~~

The contract should specify:
- Only Payment determines whether the charge is confirmed per policy.
- Order must not mark itself `PAID` merely upon receiving HTTP `202`.
- A timeout can occur after Payment has received or processed the request.
- Same `Idempotency-Key` and payload must be recognized as the same intent.
- Operations can be queried by ID or a published lookup key.
- Final outcomes may be `CAPTURED`, `DECLINED`, or `NEEDS_RECONCILIATION`; each status needs clear semantics.

### 17.2. Event from Payment

~~~json
{
  "eventId": "evt-pay-777",
  "eventType": "PaymentCaptured",
  "schemaVersion": 1,
  "aggregateId": "pay-op-777",
  "aggregateVersion": 5,
  "occurredAt": "2026-11-12T10:02:15Z",
  "data": {
    "operationId": "pay-op-777",
    "orderId": "ord-123",
    "amountMinor": 500000,
    "currency": "VND"
  }
}
~~~

Order can consume the event to transition its state machine. However, it must verify `orderId`, the relevant `paymentAttempt`, version, and Order's business conditions. An old `PaymentCaptured` should not re-confirm an already cancelled order per policy; when needed, a refund or reconciliation workflow can be opened.

### 17.3. How Can the Two Teams Release Independently?

Payment can change providers, add retry logic, alter internal schemas, and improve observability without modifying the external contract. Order can change its UI or add waiting states without modifying Payment as long as it uses the published contract outcomes.

When Payment needs to add a `PaymentRefunded` event type, the Payment team must publish its purpose, schema, duplicate/ordering behavior, and effective timing. Order only needs to upgrade if it wants to handle the new feature or if an existing agreed feature is affected; existing flows do not force every consumer to upgrade just to keep working.

## 18. Uncertain Outcomes and Idempotency Are Part of the Contract

In distributed systems, a timeout does not prove the receiver failed. For example, Order calls `ChargePayment`, Payment captures funds successfully, but the response is lost.

If the contract only describes two outcomes—success/failure—and has no `operationId`, consumers will struggle to handle it properly. A contract should have:
- A stable idempotency key for the same intent.
- Rules for same-key/same-payload handling.
- `PENDING`/`UNKNOWN` states when an outcome cannot yet be concluded.
- Ways to query operations and reconcile.
- Safe retry, timeout, and retry-count policies.
- Behavior when an operation has committed but the caller missed the response.

This is especially critical for payments, refunds, ticketing, bookings, and APIs producing irreversible or hard-to-reverse side effects.

### 18.1. Do Not Confuse `correlationId` with an Idempotency Key

A correlation ID is for tracing a processing chain. An idempotency key identifies an **actionable intent**. A retry may carry a new trace/span while keeping the same idempotency key if it represents the same business intent.

### 18.2. Cancelling a Request Differs from Cancelling an Effect

A client stopping its wait does not mean Payment can roll back a provider charge. Once a charge takes effect, reversing it may require `RefundPayment`, a separate business operation with its own permissions and contract.

## 19. Operational Contracts and SLOs

Beyond structure and semantics, consumer teams need to know which operational characteristics they can rely on:
- Availability levels and latency targets per operation type.
- Rate limits, bursts, quotas, and overload response behavior.
- `Retry-After`, error classification, and retry limits.
- Data freshness of read endpoints or projections if committed.
- Event retention duration, replay capability, expected lag, and support boundaries.
- Contact points, incident support, and deprecation schedules.
- Scope of security assurances and data handling.

**Distinguish SLOs from absolute guarantees.** For instance, "API latency p99 under 500 ms" is a target measured under defined conditions, not a guarantee that every request returns under 500 ms. A consumer should not build business rules relying solely on p99 without timeout handling.

### 19.1. Timeouts and Deadlines

If Checkout has a 2-second budget, consumers should propagate remaining time when calling dependencies as appropriate; providers need their own reliable bounds. Not every hop gets to grant itself another two seconds. When a caller times out, the receiver may still complete the side effect; the contract must state how indeterminate states are resolved.

### 19.2. Bulkhead, Circuit Breaker, and Fallback

Consumers can protect themselves from slow dependencies with timeouts, concurrency limits, and circuit breakers. Fallbacks fit non-critical data like product recommendations. Never fall back to "Payment succeeded" or "Inventory reserved" without evidence from the authoritative owner.

## 20. Publishing and Discovering Contracts

As the number of services grows, relying on word of mouth or chat becomes brittle. A contract catalog can record:
- Service/event name, bounded context, and owner.
- Purpose and supported versions.
- Links to OpenAPI/AsyncAPI/JSON Schema/Protobuf files.
- Example requests/responses and events.
- Registered consumers and contact details.
- SLOs, auth, rate limits, and data policies.
- Breaking change notices and end-of-support deadlines.
- Dashboards, runbooks, and test/sandbox environments.

A catalog does not need to become a heavy approval gate for every commit. It should be a trusted discovery source updated automatically from pipelines where possible.

### 20.1. Who Are the Consumers?

A topic may have consumers from multiple teams, data warehouses, batch jobs, or experimental services. If a producer does not know who depends on an event, changes can cause unexpected failures.

You can combine:
- Consumer and owner registration in the catalog.
- Subscription/consumer group metrics where appropriate.
- Contract tests from consumers.
- Announcements on shared change channels.
- Early-published end-of-support policies.

Do not rely solely on consumer group metrics to conclude no one uses the data, especially when external connections, exports, or systems reading from archives exist.

## 21. Common Cross-Team Coordination Mistakes

**Mistake 1 — Using a shared database as an API.** Consumers read or modify the provider's tables, so column changes force multiple teams to edit simultaneously. Solution: APIs/events with clear ownership and phased migrations.

**Mistake 2 — Exposing internal ORM entities as DTOs.** Consumers depend on storage layout and accidentally serialized fields. Separate contract DTOs from persistence models.

**Mistake 3 — Judging compatibility solely by JSON parsing.** The provider changes status meanings or currency units while schema checkers report nothing. Add behavioral examples and tests.

**Mistake 4 — Creating v2 and immediately shutting down v1.** A new version does not help consumers that have not migrated yet. Support windows and migration plans are required.

**Mistake 5 — Producers emitting an entire table in an event.** Risks leaking sensitive data and creating schema coupling. Publish minimally for the intended purpose.

**Mistake 6 — Consumers assuming events arrive once.** Redelivery and replay cause duplicate effects. Use `eventId`, local transactions, idempotency, and version rules.

**Mistake 7 — Sharing one enum across all domains.** A term like `PAID` may mean different things in Payment vs. Order. Separate semantics by bounded context and translate across contracts.

**Mistake 8 — Having a schema registry without an owner.** Format checking tools do not resolve disputes over meaning or error responsibility.

**Mistake 9 — Consumer-driven tests locking down every field.** Changes to unimportant metadata get flagged as breaking changes. Assert only relevant commitments without skipping critical invariants.

**Mistake 10 — APIs with only SUCCESS/FAILED.** Timeouts and async work require `PENDING`/`UNKNOWN` or status queries; otherwise consumers may retry and cause duplicate effects.

**Mistake 11 — Treating every message as an event.** Action commands and announcements of occurred facts get mixed up, confusing responsibility.

**Mistake 12 — Removing fields before consumers upgrade.** The provider forces teams to deploy on the same day, losing independence.

**Mistake 13 — Ignoring retention and replay.** New consumers fail to read old messages or encounter deleted schemas. Align version policies with data history.

**Mistake 14 — Ignoring permissions and tenant boundaries.** Consumers assume data on an internal broker is safe to use anywhere. Security and authorization contracts still apply.

## 22. Process for Designing a New Contract

### Step 1 — Define Goal and Consumers

Write one sentence: "Order needs to request Inventory to reserve stock for an order; Inventory has the authority to accept or reject." Do not start from table names.

### Step 2 — Identify Authority

Who holds decision authority? Who owns source data? Who emits confirmation events? If the answers differ, clarify boundaries and workflows.

### Step 3 — Define States and Outcomes

Explicitly specify success, rejection, conflict, pending, timeout, and unknown outcomes. For events, state what fact occurred and when it is considered effective.

### Step 4 — Design Minimal Data

Define IDs, required/optional fields, units, timestamps, enums, nullability, versions, and sensitive data. Do not default to internal entities as contracts.

### Step 5 — Define Delivery Mechanics

For APIs: auth, idempotency, retries, timeouts, rate limits. For events: `eventId`, ordering, partition key, delivery semantics, DLQ, replay, retention, and how consumers handle duplicates.

### Step 6 — Plan for Evolution

Document compatibility rules, versioning, deprecation windows, and parallel-running plans. Verify what old consumers will do when the new provider deploys.

### Step 7 — Publish and Test

Add schemas to the catalog, publish examples, run provider/consumer contract tests and key integration tests; assign an owner to manage changes.

### Step 8 — Monitor and Evolve by Evidence

Track parse errors, unknown enums, timeouts, lag, DLQs, version adoption, and business metrics. Retire old support only when migration criteria are genuinely met.

## 23. Exercise: Evolving a Payment API and Events

An organization has three teams:
- **Order Team:** creates orders and displays statuses.
- **Payment Team:** manages captures/refunds and swaps providers when needed.
- **Notification Team:** sends transaction confirmations.

Current Payment contract:

~~~http
POST /v1/payments
{"orderId":"ord-7","amount":250000}
~~~

~~~json
{"paymentId":"pay-7","status":"SUCCESS"}
~~~

An old event:

~~~json
{
  "eventType": "PaymentChanged",
  "orderId": "ord-7",
  "status": "SUCCESS"
}
~~~

The Payment Team wants to:
- Switch `amount` to `amountMinor` and add `currency`.
- Distinguish `AUTHORISED`, `CAPTURED`, `DECLINED`, `PENDING`.
- Replace `PaymentChanged` with `PaymentCaptured` and `PaymentDeclined`.
- Swap providers and deploy independently from the Order Team.
- Use event replay to rebuild read models.

**Tasks:**
1. List ambiguities in the old contract: `amount`, `status`, timeout outcomes, provider authority, and event emission timing.
2. Identify the owners of payment state, order state, and email-sending behavior.
3. Propose a new API contract with `operationId`, idempotency key, `amountMinor`, `currency`, and clear response statuses.
4. Write a new event envelope with `eventId`, `schemaVersion`, `aggregateId`/`version`, `occurredAt`, and minimal payload.
5. Classify which changes can be compatible and which break semantics, even if JSON still parses.
6. Design an expand–migrate–contract plan for Order and Notification still running old versions.
7. Describe how to handle `PaymentCaptured` delivered twice and a late-arriving `PaymentDeclined`.
8. Propose at least four consumer-driven contract tests and two broker integration tests.
9. Identify metrics to detect remaining v1 consumers, events sent to DLQ, and projection lag.
10. Write a change announcement for the teams including owner, migration deadline, and rollback plan if rollout fails.

### Reference Guidance

Payment should own transaction validity and publish outcomes. Order owns the order lifecycle based on evidence provided by Payment and Inventory. Notification sends alerts but must not independently assert a transaction succeeded. Changing `SUCCESS` to `CAPTURED` is a **semantic** change requiring explicit planning. If the new API uses `amountMinor`, the contract must specify units and `currency` rather than letting consumers assume defaults.

A safe strategy is running v1 and v2 in parallel during the transition period, or providing a bounded compatibility mapping layer. Historical events must be handled within replay/retention policies. Payment can swap providers internally without altering the external interface as long as business commitments hold.

## 24. ADR Template and Contract Handoff Checklist

~~~text
ADR: Contract <API / Event / Command> between <Provider> and <Consumer>

Business context and problem:
Provider / domain owner:
Known consumers:
Command, Query, or Event:
Published states and invariants:
Schema, examples, and field rules:
  - IDs, timestamps, units, nullability, enums:
  - Sensitive data and access policy:
  - Meaning of errors / statuses / unknown outcomes:
API path or topic/event type:
Auth, tenant, rate limit, timeout, deadline:
Idempotency and retries:
Delivery guarantee, ordering, replay, retention:
Source of truth, data freshness, and commit point:
Versioning and compatibility:
Expand/migrate/contract plan:
Old support window and consumer adoption tracking:
Provider and consumer contract tests:
Integration/resilience tests:
Metrics, alerts, DLQ, and reconciliation:
Incident owner:
Alternatives and risks:
Review triggers:
~~~

### Handoff Questions

- Can consumers describe **when** a command takes effect?
- Are there any fields whose unit or meaning consumers have to guess?
- Can a timeout be handled without creating duplicate transactions?
- Can events be redelivered, arrive out of order, or be replayed?
- Do old consumers keep running when the provider upgrades?
- What process governs breaking changes and who approves them?
- Is there a way to find the owner, running versions, dashboards, and deprecation schedule?
- Are access controls and published data appropriate for the intended purpose?

## 25. Conclusion

1. **Contracts are coordination boundaries**, not just URLs, topics, or schema files.
2. **Providers own authoritative behavior and published promises**; consumers are responsible for using those commitments properly.
3. **APIs and events require business semantics**, especially statuses, errors, idempotency, effective timing, and decision authority.
4. **Schema compatibility is not enough**: changing units, statuses, or event meaning can break business logic without triggering parser errors.
5. **Designing for multiple versions to coexist** enables independent team deployments; expand–migrate–contract reduces the risk of abrupt changes.
6. **Contract tests, catalogs, and consumer tracking** turn cross-team coordination into a verifiable process instead of relying on verbal communication.
7. **Asynchronous messaging does not eliminate coupling**; it shifts part of the dependency to schemas, ordering, delivery, and convergence.
8. **A good boundary lets you swap internal storage, providers, or infrastructure without forcing external teams to change**, as long as public commitments are upheld.
