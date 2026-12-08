# OpenAPI, Protocol Buffers, and Event Schemas

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Contracts and Versioning

## 1. Why Do Microservices Need Clear Communication Contracts?

When two modules live in the same process, the compiler immediately catches many errors when a method is renamed or a data type changes. When they run as separate microservices, parties may deploy at different times and communicate over a network. Contract errors may surface only at runtime: a client sends a field the server does not understand, the server returns a new enum value the client does not yet handle, or a consumer fails to decode a message stored on a broker.

A **communication contract** is the set of public commitments between a provider and a consumer, covering both structure and meaning: what the operation or event is, what data may be sent/received, which fields are required, when the operation is considered successful, error cases, and how changes will be introduced into the system.

A good contract answers at least four questions:

1. **Syntax:** How do sender and receiver represent messages, and what data types do fields have?
2. **Semantics:** What do `CONFIRMED`, `authorizedAmount`, and `OrderPlaced` actually mean in the business domain?
3. **Behavior:** How are timeouts, retries, access permissions, idempotency, ordering, and state transitions handled?
4. **Compatibility:** Can old consumers work with new producers/servers, and vice versa?

OpenAPI, Protocol Buffers, and event schemas each help **concretize part of a contract**, serving different communication patterns. They do not replace bounded context design, data ownership, or business rules.

## 2. Distinguishing the Three Tooling Groups

| Tool / Specification Format | Primary Target | Typical Usage | What It Does Not Guarantee on Its Own |
| --- | --- | --- | --- |
| **OpenAPI** | Operations and data of an HTTP API: paths, methods, requests, responses, status codes, security schemes | Public or internal REST/HTTP APIs | Correct server implementation, idempotency, availability, business correctness |
| **Protocol Buffers (Protobuf)** | Typed data schemas, field IDs, and encoding rules; often used as message contracts for gRPC | RPC, internal service-to-service calls, event payloads, data storage/exchange | Protobuf itself does not provide RPC, routing, authorization, or exactly-once message processing |
| **Event schema** | Shape and data meaning of an emitted/consumed event | Brokers, pub/sub, streams, webhooks, event-driven integration | Event committed accurately per business rules, no loss/duplication/reordering, consumers reacting properly |

An event schema can be written in JSON Schema, Avro, or Protobuf. An HTTP API may accept/return JSON described by OpenAPI, while a gRPC API typically uses a `.proto` definition containing both service/RPC methods and message types. **Do not think of OpenAPI, Protobuf, and event schemas as mutually exclusive technologies.**

For example, the same Payment capability can:

- Publish an HTTP endpoint to initiate payment authorization using **OpenAPI**.
- Use **gRPC + Protobuf** for an internal query with explicit RPC requirements.
- Emit a `PaymentAuthorized` event to a broker, using **JSON Schema or Protobuf** so consumers can decode and validate payloads.

These three contracts relate to the same domain yet can have different lifecycles, audiences, and versioning policies.

## 3. Contracts Are Not Entities or Database Schemas

Suppose `PaymentService` has an internal class `PaymentJpaEntity` with columns `db_id`, `provider_raw_response`, `retry_count`, `risk_signal`, and `payment_state_code`.

Do not automatically turn this object into a request DTO, Protobuf message, or public event. Those fields may be storage details, partner secrets, or technical state that consumers must not depend on.

Public contracts should express stable business concepts:

| Payment Internal | Publishable Contract | Reason |
| --- | --- | --- |
| `db_id` (table key) | `paymentId` (business identifier) | Allows changing storage implementation |
| `payment_state_code=7` | `status=AUTHORIZED` | Named and documented meaning |
| `provider_raw_response` | `declineReason` or `providerReference` only when explicitly permitted | Avoids leaking partner structures and secrets |
| `retry_count` | Usually omitted from business contracts | Avoids forcing consumers to understand internal retry strategies |
| `capture_time_db` | `capturedAt` in published time format | Consumers understand the business timestamp |

For events, not every column change is a business event. `PaymentAuthorized` represents an important fact; `PaymentRowUpdated` may describe only technical churn. If using CDC to sync data, distinguish a **data change feed** from a **domain/integration event**.

## 4. OpenAPI: Describing HTTP Contracts

The **OpenAPI Specification** provides a structure to describe HTTP operations and the data they exchange. Documents are typically written in YAML or JSON, consisting of `openapi`, `info`, `servers`, `paths`, `components`, and schemas referenced via `$ref`.

Hypothetical example where `PaymentService` receives a command to initiate payment authorization. The contract can be described as follows:

```yaml
openapi: 3.1.0
info:
  title: Payment API
  version: 1.0.0
servers:
  - url: https://payments.example.test
paths:
  /payments/authorizations:
    post:
      operationId: createPaymentAuthorization
      summary: Accept a payment authorization request
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/AuthorizationRequest'
      responses:
        '202':
          description: Accepted; outcome may not be complete yet
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AuthorizationAccepted'
        '400':
          description: Invalid request
        '401':
          description: Unauthenticated
        '409':
          description: State or idempotency key conflict
        '429':
          description: Rate limited
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    AuthorizationRequest:
      type: object
      required: [orderId, amountMinor, currency]
      properties:
        orderId:
          type: string
          minLength: 1
        amountMinor:
          type: integer
          minimum: 0
          description: Amount in the currency's minor units
        currency:
          type: string
          description: Currency code per system convention
    AuthorizationAccepted:
      type: object
      required: [paymentId, status]
      properties:
        paymentId:
          type: string
        status:
          type: string
          enum: [PENDING]
```

What matters in this example is not just syntax:

- HTTP `202 Accepted` in this contract means **the request has been accepted**, not that the bank has authorized the payment.
- `Idempotency-Key` requires server behavior that prevents duplicate transactions within a published scope and key retention period.
- `amountMinor` must have clear currency conventions; individual clients should not guess rounding rules.
- If the client needs the final outcome, the contract must provide a way to read status or receive notifications. The request-creation endpoint cannot promise confirmation timing by itself.
- `security` describes the intended scheme; access control, scopes, and actual checks must still be enforced on the server.

This is **an OpenAPI 3.1 example**. Syntax like `type`, `required`, and `enum` lets tools validate structure; idempotency policies, the meaning of `PENDING`, and reconciliation workflows still require documentation and behavioral tests.

### 4.1. What Is OpenAPI Used For?

From an OpenAPI document, development teams can:

1. Render browsable API documentation and try requests.
2. Generate or update client SDKs and portions of server interfaces/stubs depending on tooling.
3. Validate requests/responses in certain tests.
4. Diff schema versions to detect client-breaking changes.
5. Discuss contracts before implementation and clarify cross-team responsibilities.

**Code generation does not guarantee correct business semantics.** If OpenAPI specifies `202` on acceptance while the real server always returns `200`, or the implementation still creates duplicate payments, a generated client cannot fix that bug.

### 4.2. Parts of HTTP Contracts Commonly Forgotten

- Status codes when data is missing, requests are invalid, permissions are insufficient, conflicts occur, or load limits are hit.
- Distinguishing technical errors from business errors; whether a stable `errorCode` exists.
- Query parameters, pagination, sorting, filtering, and item limits.
- Deadlines, retries, and rate limits, including the meaning of `Retry-After` when present.
- Idempotency of side-effecting operations; `GET` being designed as safe does not mean every implementation actually obeys it.
- Versioning and policies for changing required fields, enums, date formats, and monetary amounts.
- Security and resource-level authorization, not just having a bearer token.
- The meaning of receiving HTTP `202`, `200`, `201`, or `204`.
- Conventions for `null` fields, absent fields, and default values.

A schema that validates valid JSON can still miss critical differences between "payment pending" and "payment completed."

## 5. Protocol Buffers: Typed Contracts with Stable Field IDs

**Protocol Buffers** is a format describing data structures and a compact encoding mechanism, often paired with gRPC. A `.proto` file defines messages, enums, and optionally services/RPC methods. `protoc` and plugins generate code for supported languages.

Example of a `PaymentService` status query contract:

```protobuf
syntax = "proto3";

package payments.v1;

option java_package = "com.example.contracts.payments.v1";
option java_multiple_files = true;

service PaymentQuery {
  rpc GetPayment (GetPaymentRequest)
      returns (GetPaymentResponse);
}

message GetPaymentRequest {
  string payment_id = 1;
}

message GetPaymentResponse {
  string payment_id = 1;
  PaymentStatus status = 2;
  optional string authorized_at = 3;

  // These tags/names were previously used and must not be reused.
  reserved 9, 10;
  reserved "legacy_customer_email";
}

enum PaymentStatus {
  PAYMENT_STATUS_UNSPECIFIED = 0;
  PAYMENT_STATUS_PENDING = 1;
  PAYMENT_STATUS_AUTHORIZED = 2;
  PAYMENT_STATUS_DECLINED = 3;
}
```

This file specifies request shape, response shape, service methods, and type names. When using gRPC, `service PaymentQuery` provides the RPC definition; when using Protobuf as a message broker payload, applications may use only the `message` section without gRPC at all.

**Distinguish:**

- `Protobuf schema`: defines data structure and encoding.
- `gRPC`: RPC framework using method and message contracts, typically over HTTP/2, though operating under the deployment environment's transport configuration.
- `Service discovery`, TLS, authentication, deadlines, retries: deployment/operational concerns outside the `.proto` schema itself.

### 5.1. Why Are Field Numbers So Important?

In Protobuf's wire format, each field is tagged with its **field number** and wire type information. Names like `payment_id` make code readable, but when binary data is decoded, the number `1` is the critical identifier.

Example:

```protobuf
message PaymentResponse {
  string payment_id = 1;
  string status = 2;
}
```

If you rename `payment_id` to `payment_reference` while keeping the field number and a compatible wire type, binary decoding may remain preserved, even though accessor names in generated code or JSON mappings may change and break source compatibility. Conversely, changing the field number of an active field can prevent old consumers from decoding the intended meaning.

**Never reuse a deleted field number for a different meaning.** Use `reserved` to protect deprecated tags and names. Incompatible wire type changes or reinterpreting the same tag to mean something else must be treated as breaking changes.

### 5.2. Proto3 and Field Presence

In Proto3, many scalar fields carry default values when not transmitted. For instance, `int32 quantity = 4` may return `0` under standard accessors when absent. If business logic must distinguish "not provided" from "explicitly provided 0," use an appropriate presence mechanism such as `optional` (where supported by tooling), wrappers, or a different message design.

For example, `optional string authorized_at = 3` indicates authorization time may not yet exist. Never interpret an empty string as "authorized at empty time."

### 5.3. Enums Should Have a Clear Default State

In Proto3, enums must have a `0` element. Using `PAYMENT_STATUS_UNSPECIFIED = 0` represents an unset or unknown state. Never assign `AUTHORIZED = 0`, because a missing field could be misinterpreted as success.

Consumers must also handle unknown new enum values, such as displaying an unsupported status or withholding sensitive business decisions. Never coerce an unfamiliar value into `AUTHORIZED` just to avoid parse errors.

### 5.4. Limits of Protobuf Compatibility

Protobuf can preserve binary compatibility across many field additions, yet **wire compatibility does not mean behavioral compatibility**. If a producer changes `amount_minor` from "collected amount" to "intended amount," consumers still decode it without error but may record wrong revenue.

Compatibility dimensions that must be checked separately:

1. **Wire compatibility:** can old/new binary data be decoded?
2. **Source compatibility:** does client code generated from old/new schemas still compile?
3. **JSON interoperability:** when serializing Protobuf to JSON, do field names and representations stay compatible?
4. **Semantic compatibility:** do decoded values still carry the same business meaning?
5. **Operational compatibility:** do deadlines, errors, permissions, and deploy order remain sound?

## 6. Event Schemas: Asynchronous Contracts

An **event** is a message announcing that a business-meaningful fact has occurred. Past-tense names are typically used, such as `PaymentAuthorized`, `OrderConfirmed`, `ShipmentDispatched`. Producers own event semantics; consumers react according to their own responsibilities.

Example event from `PaymentService`:

```json
{
  "eventId": "8c40e2ca-4b69-45f4-9cc2-34028f3377b5",
  "eventType": "payment.authorized",
  "eventVersion": 1,
  "occurredAt": "2026-11-11T09:00:00Z",
  "producer": "payments",
  "aggregateId": "pay-8042",
  "correlationId": "checkout-8042",
  "data": {
    "paymentId": "pay-8042",
    "orderId": "ord-8042",
    "authorizedAmountMinor": 154000,
    "currency": "VND"
  }
}
```

Values in the example are hypothetical. `eventVersion` denotes the message contract version, **distinct** from the aggregate's state version or the number of state transitions a transaction underwent.

A simplified JSON Schema for this event:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/payment-authorized/v1",
  "type": "object",
  "required": [
    "eventId", "eventType", "eventVersion",
    "occurredAt", "aggregateId", "data"
  ],
  "properties": {
    "eventId": { "type": "string", "minLength": 1 },
    "eventType": { "const": "payment.authorized" },
    "eventVersion": { "const": 1 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "producer": { "type": "string" },
    "aggregateId": { "type": "string", "minLength": 1 },
    "correlationId": { "type": "string" },
    "data": {
      "type": "object",
      "required": [
        "paymentId", "orderId",
        "authorizedAmountMinor", "currency"
      ],
      "properties": {
        "paymentId": { "type": "string" },
        "orderId": { "type": "string" },
        "authorizedAmountMinor": {
          "type": "integer", "minimum": 0
        },
        "currency": { "type": "string" }
      }
    }
  }
}
```

This schema intentionally avoids closing every object with `additionalProperties: false`; if a consumer forces rejection of unknown extra fields, adding a field could break old consumers' ability to read. **The unknown-fields policy must be explicitly specified**, independent of how many fields a JSON example shows.

Note that the `format: date-time` keyword in JSON Schema does not guarantee every validator tool will reject invalid timestamps unless appropriate format checking is enabled. Contract tests should verify actual formatting and timezone conventions.

### 6.1. An Event Schema Is Not Just a JSON Payload

A complete event contract also requires:

| Component | Questions to Answer |
| --- | --- |
| Name and semantics | What fact occurred? What are the exact emission conditions? |
| Producer owner | Which service is the authoritative publisher? |
| Trigger | After which commit step and in which business state is the event emitted? |
| Topic/route | Which channel do consumers subscribe to? What are access permissions? |
| Schema | Payload and metadata types, required fields, unit conventions |
| Delivery | At-most-once, at-least-once, or specific platform guarantees |
| Duplicate handling | By which key do consumers detect duplicates? |
| Ordering | By which key/partition/aggregate is ordering guaranteed? |
| Retention/replay | How long are events retained, and how are replays handled? |
| Failure | Retries, backoff, dead-letter, reconciliation, and poison messages |
| Evolution | How do consumers read v1/v2 events and historical records? |

JSON Schema, Avro, and Protobuf describe **data shape**. Questions about triggers, ownership, delivery, and semantics must be supplemented in design docs or asynchronous specification tools.

### 6.2. AsyncAPI and Payload Schemas

**AsyncAPI** is a specification format for describing message-driven interfaces: channels, messages, operations, protocol bindings, and related schemas. It can reference payload schemas in JSON Schema, Avro, or Protobuf depending on integration and tooling.

- OpenAPI typically focuses on **HTTP operations**.
- AsyncAPI helps describe **message-driven interfaces**.
- Payload schemas validate the **structure of a message**.

Having an AsyncAPI document does not automatically make a consumer idempotent; having a broker does not automatically make an event semantically accurate. Treat specifications, implementations, and tests as three complementary pillars.

## 7. Choosing Contract Types by Interaction Pattern

An ordering journey can involve different interaction styles:

    Client
      |
      | POST /orders (HTTP, OpenAPI)
      v
    Ordering
      |
      | GetPaymentStatus (gRPC/Protobuf or HTTP)
      v
    Payment
      |
      | PaymentAuthorized (event schema)
      v
    Broker -----> Accounting / Notification / Analytics

This diagram illustrates roles rather than prescribing a mandatory workflow. In practice, Ordering may send a command to Payment while Payment emits an event upon completion. An HTTP API may also return `202` and process asynchronously behind the scenes.

| Need | Suggested Contract | What to Prioritize |
| --- | --- | --- |
| Users reading resource details over HTTP | OpenAPI | Path/method, responses, errors, auth, pagination |
| Internal service-to-service typed RPC calls | Protobuf + gRPC or HTTP as needed | Method signatures, deadlines, statuses, compatibility |
| Broadcasting occurred events to multiple consumers | Event schema, using JSON Schema/Avro/Protobuf | Event meaning, delivery, replay, schema evolution |
| Sending commands to background workers | Message contract, queue semantics | Responsible owner, outcomes, and retries |
| Syncing read data across bounded contexts | Event-carried state/projection contract | Freshness, stale/duplicate events, rebuilding projections |

There is no rule that "microservices must use gRPC" or "event-driven must use one specific broker product." Protocols make sense only when they fit business boundaries and operational requirements.

## 8. Forward and Backward Compatibility: Who Reads Whose Data?

A multi-service system rarely upgrades all components at the exact same second. Thus we must plan for **multiple versions running concurrently**.

Common concepts:

- **Backward compatibility:** a **new** version can still read or use data/contracts produced by an **old** version.
- **Forward compatibility:** an **old** version can still read or accept data/contracts produced by a **new** version within the designed scope (for instance, ignoring unknown extra fields).

Definitions may be phrased from either producer or consumer viewpoints, which causes confusion. The most practical approach is always writing down each pair explicitly:

1. **Old client → new server:** do old requests continue to be processed?
2. **New client → old server:** do new requests depend on features the old server does not yet understand?
3. **New producer → old consumer:** can messages be decoded and processed safely?
4. **Old producer → new consumer:** does the new consumer still understand old events, including during replay?

Testing each pair is far more valuable than a blanket claim that "the schema is compatible."

### 8.1. Common Changes

| Change | Risk | Safer Approach |
| --- | --- | --- |
| Add optional response property | Strictly parsing old clients may fail | Verify clients ignore unknown fields; roll out from producer |
| Add **required** field to request | Old clients cannot send it | Keep optional or use default/business fallback during transition |
| Remove/rename active field | Old consumers fail to understand | Deprecate, support in parallel, check usage before removal |
| Change data type, currency unit, or timezone | Both parse errors and wrong business math | Add new field; migrate in a controlled way |
| Add enum value | Old clients may fail to handle | Consumers keep an unknown branch; never treat as success |
| Change the meaning of `CONFIRMED` | Extremely dangerous even with unchanged schema | Design a new contract/event with explicit semantics |
| Change Protobuf field number | Old data becomes unknown or misread | Keep tags stable; `reserved` deleted tags |
| Change Protobuf field from singular to repeated or change wire type | May break wire or semantic compatibility | Check specific compatibility rules; add a new field when needed |
| Rename event from `OrderPlaced` to `OrderConfirmed` | These may be two distinct facts | Do not merely relabel; define triggers and migration process |
| Tighten validators/unknown-field policies | Previously valid data gets rejected | Audit producers and historical records before enforcing |

**Structural compatibility is necessary but not sufficient.** A change preserving data type while altering meaning can cause worse consequences than a parse failure.

## 9. Safely Expanding Contracts Across Multiple Deployments

Suppose the Payment API needs to add `capturePolicy` (rules for capturing funds) to the authorization creation request. A safe rollout can proceed via **expand → migrate → contract**.

### Phase 1 — Expand

- The server accepts requests with or without `capturePolicy`.
- The OpenAPI contract updates the new field as optional and clearly documents the default.
- Old clients continue operating normally.
- The server tracks usage to see which clients are sending the new field.

### Phase 2 — Migrate

- New clients begin sending `capturePolicy` when needed.
- Both old and new clients are tested against the deployed server.
- Monitor error rates, retry cases, and fallback behavior.

### Phase 3 — Contract

- Only after all relevant consumers have migrated and under a clear policy do you consider dropping old support.
- If the new field is truly business-required, a separate endpoint/contract version or proper transition mechanism may be needed.
- Avoid forcing all services to release simultaneously over a single schema change.

For events with long retention, the contract phase is harder: new consumers may need to replay old events from months prior. Stopping **emitting** v1 therefore does not mean you can immediately stop **reading** v1.

## 10. Versioning: What to Version and When?

A system may have several independent types of versions:

| Version | Example | Meaning |
| --- | --- | --- |
| API contract | `info.version: 1.2.0` in OpenAPI | Published HTTP documentation/contract version |
| URI/media type API | `/v1/payments` or media type version | Mechanism to distinguish API variants |
| Protobuf package | `payments.v1` | Namespace of types and RPC services |
| Event schema version | `eventVersion: 2` | Event contract shape |
| Aggregate version | `aggregateVersion: 17` | Change sequence of an aggregate per domain rules |
| Service build/release | `payment-service:2026.11.11` | Deployment artifact version |

**Do not conflate** these versions. A new service build can serve API v1, emit event schema v2, and read v1 data to support a migration period.

### 10.1. OpenAPI Does Not Mandate One URL Versioning Strategy

You can version in the path, header, or media type, or evolve compatibly within one API without changing URLs. The choice depends on the environment and API consumers.

- `/v1` is easy to spot and operate across parallel versions.
- Headers/media types keep URLs stable but complicate clients and gateways.
- Compatible additive changes may not need new path versions for every small field.

Every strategy still needs a deprecation policy, legacy version support, migration notices, and consumer usage tracking.

### 10.2. Protobuf Package Versioning

For example, `payments.v1` separates namespaces for major changes. However, do not create `v2` merely to add a compatible optional field. Analyze wire/source compatibility first; when genuinely breaking the contract, provide two APIs or two packages during transition.

### 10.3. Event Versioning

You can use new event names, a `schemaVersion` header, subjects in a schema registry, or separate topics depending on platform strategy. What must be clear is which types producers emit, which consumers can read, how replayed old events are handled, and when support is retired.

If business meaning changes completely, **creating a different event** is sometimes better than bumping the schema version while keeping a misleading old name.

## 11. Contract-First and Contract Governance Workflows

**Contract-first** means parties agree on the contract before or alongside implementation, letting code and tests validate against the published contract. That does not mean every feature requires a lengthy spec before experimenting; the goal is protecting interfaces that have independent consumers.

Practical workflow:

1. **Identify the contract owner.** Which service commits to and operates it? Which consumers are affected?
2. **Define the business operation/event.** Document use cases, success criteria, and error states.
3. **Choose the communication style.** HTTP/REST, RPC, events, command queues, or another option based on latency and reliability needs.
4. **Design the public schema.** Separate DTOs/messages from persistence entities and internal details.
5. **Define versioning rules.** Adding/removing fields, enums, unknown fields, deprecation, and compatibility windows.
6. **Put specs in version control.** Review schema changes alongside code changes, with clear owners and release history.
7. **Automate structural checks.** Lint OpenAPI/`.proto`/JSON Schema, and verify compatibility rules against the published version.
8. **Test behavior and consumers.** Don't just parse schemas—test statuses, errors, idempotency, data, and semantics.
9. **Roll out incrementally.** Support old/new in parallel on the producer/server when needed; monitor consumers and actual state.
10. **Manage retirement carefully.** Publish sunset schedules, migration guides, and check event retention and active clients.

### 11.1. Generated Code: Convenient but Requires Clear Ownership

Generating clients from OpenAPI or Protobuf reduces typos and keeps types synchronized. However:

- Never share generated classes as a **common domain model** across all services.
- Each service should have a mapping layer from external contracts into its internal model.
- Do not turn a shared DTO library into a reason forcing all services to deploy together.
- Manage versions of contract/generator libraries and compatibility with current versions.
- Do not assume generated validation or stubs cover business logic.

Contracts align teams at boundaries while allowing each service to organize its own internal code and data.

## 12. Three Layers of Contract Testing

### 12.1. Structural Checks

- OpenAPI: valid document, valid schema references, expected request/response shapes.
- Protobuf: `.proto` compiles, field numbers are not reused, changes comply with compatibility rules.
- Events: valid schema, valid sample payloads, producer and consumer share envelope interpretations.

Include **both valid and invalid samples**, especially for missing fields, nulls, new enum values, and unknown fields.

### 12.2. Contract Tests Between Provider and Consumer

**Provider contract tests** confirm the real server/producer satisfies its published contract. **Consumer-driven contract tests** capture specific consumer expectations and verify the provider does not break them.

For example, consumer `OrderService` expects:

- `GET /payments/{id}` returns status `AUTHORIZED` once authorized.
- For a nonexistent `paymentId`, the HTTP response matches the contract.
- A `PaymentAuthorized` event includes `paymentId`, `orderId`, `eventId`, and amount per convention.

These tests catch documented incompatibilities, yet **they do not prove every runtime behavior or unknown consumer works**. Transaction correctness, security, timeouts, and message retries still require separate testing.

### 12.3. Integration and End-to-End Tests

Scenarios to verify:

- Old client calls new server; new server returns new fields.
- New producer emits events to old consumer.
- New consumer replays old events.
- Retries cause duplicate requests or events.
- Lost response after the server has already succeeded.
- Events arrive out of order or delayed.
- API returns `202` but client assumes transaction completed.
- A field has the right type but wrong currency unit or timezone.
- Valid token lacking permission to access the requested resource.

Combining contract tests with integration tests catches bugs **at boundaries** and **in business journeys**, avoiding over-reliance on massive test suites that only run when every service releases together.

## 13. Event Compatibility and the Historical Data Problem

For HTTP APIs, requests/responses are short-lived. With a broker having retention or an event store, messages can be re-read far in the future. This creates another requirement: **can the new schema read historical data?**

Suppose `PaymentAuthorized` v1 lacked `country`, and v2 adds it. When rebuilding a read model, the new consumer must handle v1 events missing `country`.

Valid options include:

- Make `country` optional with explicit rules for the unknown state.
- Upcast v1 into the new internal format when reading, using tested transformations.
- Maintain multiple decoders/schema versions and handle each event by its version.
- Emit a new event when business meaning differs from the old version; never fabricate missing historical values.

Never take a customer's "current country" to backfill historical events if the business needs **the country at the time of payment**. Cross-version decoding must preserve event-time semantics.

### 13.1. JSON Schema and Unknown-Field Policies

If a consumer uses JSON and **rejects any property outside the schema**, adding a new field will be treated as an error. Ignoring unknown fields lets it keep running, though it risks silently ignoring a meaningful semantic change. Therefore, unknown-field rules must tie into versioning and required/optional classifications rather than being simply "always strict" or "always loose."

### 13.2. Avro and Schema Registries

Avro is often used for schema-driven data and can pair with a registry to enforce versions and read/write compatibility rules. Registries manage schema IDs and catch several structural breaks. However, questions like "what does `PaymentAuthorized` mean?", "what is the currency unit?", or "how should consumers reprocess?" remain governed by the business contract.

## 14. Message Reliability Does Not Come from Schemas

Schemas validate message shape but do not determine whether events are published consistently with state changes.

Consider this failure:

1. `PaymentService` commits status `AUTHORIZED` in the database.
2. It attempts to emit `PaymentAuthorized`, but the broker connection fails.
3. Consumers are never notified even though state changed.

A common design is the **transactional outbox**:

    Within the same DB transaction:
      - update payment status
      - write outbox_event(eventId, eventType, payload)

    After commit:
      - publisher reads outbox
      - emits event to broker
      - marks progress
      - retries with control if needed

This links a committed business fact to event publication, avoiding reliance on a post-commit network call. Yet outbox can emit duplicates if the broker receives a message before the publisher records success, so consumers need **idempotent processing**.

A consumer can store processed `eventId`s within the same transaction modifying its own data. For external side effects like sending emails or transferring funds, design dedicated deduplication/reconciliation mechanisms since internal DB transactions do not span external systems.

Also specify ordering by business key, dead-letter handling, poison messages, retries/backoff, and lag monitoring. **Faster Protobuf or richer OpenAPI does not solve these problems.**

## 15. Security and Public Data Governance

A convenient contract can also become a channel leaking too much data. Distinguish what a consumer **can decode** from what it is **authorized to access and use**.

For example:

- `OrderConfirmed` does not need card numbers, partner tokens, or full customer profiles.
- Notification may need contact addresses; Analytics may only need `orderId` and approved metrics.
- A gRPC method querying Payment must authenticate the calling service and verify permissions on `paymentId`, not merely authenticate the connection.
- HTTP clients must not treat an OpenAPI schema as proof that the server enforces authorization.
- Events in dead-letter queues, logs, or projection replicas must also consider retention and access rights.

For sensitive messages, consider dedicated topics/queues, access-controlled reference fields, transport encryption, and producer/consumer authorization policies. In logs/traces, prefer event IDs, correlation IDs, and appropriate error codes rather than logging raw sensitive payloads.

**Every published field is a data commitment and a responsibility to protect it**, not just a field-naming choice.

## 16. Example of a Contract-Breaking Change Despite a Valid Schema

`PaymentService` initially defines:

    status = AUTHORIZED
    meaning the payment gateway accepted authorization,
    but funds may not yet be captured.

In a later update, the team keeps the `AUTHORIZED` enum value, yet the new description treats it as "funds fully captured." Data types are unchanged, OpenAPI parses cleanly, Protobuf decodes fine, and event JSON Schema validates.

However, the Accounting consumer may recognize revenue too early, while Ordering may ship goods prematurely.

This bug proves **semantic contracts matter at least as much as syntax contracts**. If the business distinguishes authorization and capture, model them explicitly:

- `PaymentAuthorized`: funds authorized under published conditions.
- `PaymentCaptured`: funds captured under published conditions.
- `PaymentDeclined`: payment request declined.
- Cases still `PENDING`/`UNKNOWN` must have query and reconciliation paths.

Never alter the meaning of an existing event or enum just to "save" a contract version.

## 17. Cross-Team Coordination Strategy

An independently deploying team needs to know **what it can change without breaking other consumers**.

A useful organizational model:

- **Producer/provider** owns the contract and publishes versions, changes, and deprecation schedules.
- **Consumer** states actual expectations, maintains tests, and handles unknown states per contract.
- **Platform** provides linting tools, schema registries, CI tests, artifact distribution, and monitoring as needed.
- **Business/domain teams** align on the meaning of statuses, events, monetary values, timestamps, and invariants.
- **Operations** tracks traffic by version, decoding errors, consumer lag, DLQs, and processing latency.

Not every service needs to share one domain model library. Sharing DTOs "for convenience" can cause **lockstep releases** because modifying one class forces updates across multiple services. Public contracts are the alignment point; internal models can stay distinct.

### Information Template to Record in a Contract

| Item | Example Entry |
| --- | --- |
| Contract owner | `PaymentService` team |
| Interaction | `POST /payments/authorizations` or `payment.authorized` |
| Consumers | Ordering, Accounting, Notification |
| Business meaning | Conditions under which a transaction is authorized |
| Schema | OpenAPI path / Protobuf package / JSON Schema ID |
| Security | API call permissions or topic subscription permissions |
| Availability/latency | Deadlines, SLOs, or acceptable delay levels |
| Delivery semantics | Retries, duplicates, ordering, retention if event |
| Version policy | Compatibility level, support duration, deprecation process |
| Examples/tests | Sample requests/responses, events, errors, and contract tests |

## 18. Case Study: Changing an Order's Total Amount Contract

An e-commerce system has Ordering, Pricing, and Payment. Initially:

- Ordering calls Pricing over HTTP with `amount` as a floating-point number.
- Ordering sends the total amount to Payment via gRPC.
- Payment emits a `PaymentCaptured` JSON event to a broker.
- Analytics reads the event to build reports.

After a rounding incident, the business decides to standardize money as **integers in the currency's minor units**, accompanied by `currency`.

A risky approach is immediately changing `amount: number` to `amountMinor: integer` across every contract, deleting the old field, and deploying all services at once. Without a plan, this breaks old clients, Protobuf fields, and historical events.

A possible migration plan:

1. Clearly define `amountMinor` (currency-dependent), field names, and processing rules, with concrete currency examples.
2. Add the new field compatibly to APIs/gRPC/events where semantics allow, without reusing old Protobuf field numbers for new meanings.
3. Update servers/providers to accept both old and new requests during transition; avoid double-counting from two conflicting fields.
4. Deploy consumers capable of reading old data first, then switch producers to emit the new format.
5. Retain decoders for historical events during replay, or provide tested upcasters.
6. Once all clients and consumers have upgraded, retire the old field per policy and monitor real errors.
7. Add contract tests covering rounding edge cases, currencies with differing decimal places, and boundary values.

**Note:** If old floats already lost precision, simple multiplication cannot necessarily recover exact original values for every historical record. Reconciliation or domain-owner-approved migration rules may be needed.

This case study illustrates how OpenAPI, Protobuf, and event schemas must coordinate **without being forced to use a single format or a single unified version number**.

## 19. Practice Exercises

Imagine you own the contract between `OrderService` and `PaymentService`:

**Scenario A — OpenAPI:** A `POST /payments` API currently requires `orderId` and `amount`. The Payment team wants to add a required `currency` and return HTTP `202` because processing can take time.

- Can old clients continue sending requests?
- Can `currency` be added as optional first with safe transition rules?
- When returning `202`, what status query API or notification mechanism do clients need?
- How do you verify clients do not treat `202` as "funds captured successfully"?

**Scenario B — Protobuf:** A `PaymentStatus` message uses `string payment_id = 1` and `int32 status_code = 2`. The team wants to delete `status_code` and replace it with a clear enum.

- Should field number `2` be reused for the new enum?
- Why is `reserved 2` needed after removing the old field?
- In what order should old and new clients be deployed?
- If `status_code=0` previously meant "paid," what incidents could occur when new clients use default values?

**Scenario C — Events:** A `PaymentCaptured` v1 event has only `paymentId` and `orderId`. Consumer Analytics needs `capturedAmountMinor` and `currency` added.

- Should you emit a full copy of `PaymentEntity` or add intentional business fields?
- How can v1 events stored in the broker be replayed by new consumers?
- If a new producer emits v2 while a consumer is still on v1, what must be verified?
- If a consumer processes the same event twice, how are business side effects protected?
- Is JSON Schema validation passing enough to assert monetary values follow rules?

**Reasoning Hints:** For HTTP, protect old clients via contract expansion and migration phases. For Protobuf, keep field numbers and semantics stable, reserving retired tags. For events, publish true business facts with schema versions and handle historical/duplicate events. Across all three, the most critical step is identifying which old and new systems must interoperate across version boundaries.

## 20. Key Takeaways

- **OpenAPI** describes the shape and expected behavior of HTTP APIs: operations, requests, responses, schemas, and security schemes.
- **Protocol Buffers** defines typed messages with field numbers; paired with gRPC it defines RPC services/methods. Protobuf is not synonymous with gRPC.
- **Event schemas** define asynchronously published payloads; formats include JSON Schema, Avro, or Protobuf. A complete event contract also covers triggers, ownership, delivery, retries, idempotency, and replay.
- **Contracts are public boundaries**, not copies of entities, database schemas, or internal generated classes.
- **Compatibility must be analyzed along deployment directions**: old client with new server; new producer with old consumer; new consumer with historical events.
- **Versioning exists at multiple levels**: APIs, `.proto` packages, event schemas, aggregates, and service releases. Do not force them to bump together.
- **Valid schema is not enough for valid business logic**: currency units, status meanings, timestamps, idempotency, and access control must be verified with real behavioral examples.
- **Evolve safely via expand → migrate → contract**, monitor consumers, and preserve historical data readability when needed.

In an independently deployable microservices architecture, a communication contract is **a commitment stable enough for parties to evolve asynchronously**. Specification tools catch structural mistakes early; architectural design is responsible for ensuring those messages continue conveying accurate business meaning across versions.
