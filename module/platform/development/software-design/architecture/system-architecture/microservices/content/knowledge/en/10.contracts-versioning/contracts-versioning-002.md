# Designing Contract-First and Code-First Based on Practical Needs

## 1. The Problem: Design the Contract First or Write Code First?

When building APIs or events between microservices, development teams typically encounter two approaches:

- **Contract-first:** define and agree on the communication contract before implementing most of the processing logic; then use the contract to design, scaffold code, mock, and test.
- **Code-first:** implement the API in source code first, using annotations, data types, and tooling to generate machine-readable documentation/contracts from the implementation.

Neither approach is always better. Contract-first fits when **multiple parties need to coordinate on a stable interface before code is ready**; code-first fits when **one team owns the interface, needs fast iteration, and has a reliable automated contract publishing pipeline**.

The practical question is not "which approach is more modern," but:

> **Given the current level of coupling, number of consumers, rate of change, stability requirements, and testing capability, which approach best keeps the contract accurate, clear, compatible, and easy to evolve?**

This lesson focuses on interface design in distributed systems: HTTP/gRPC APIs, asynchronous events, inputs/outputs, error codes, consistency, idempotency, and version control. Technical examples use OpenAPI and Java Spring; the principles still apply to other ecosystems.

## 2. "Contract" Is Broader Than Function Signatures and JSON Schemas

A **service contract** is what the producer/provider publishes so consumers can use it safely. It has multiple layers:

| Contract Layer | Example Questions | Appropriate Tooling / Description |
|---|---|---|
| Identity and responsibility | Which capability and data does the service own? | Service catalog, domain map, ADR |
| Technical interface | Which method/path, fields, data types, requests/responses? | OpenAPI, Protobuf, AsyncAPI |
| Business semantics | When returning "success," what has actually occurred? | Examples, pre/post-conditions, state machine |
| Errors and error handling | Which codes are retryable, which indicate conflicts? | Error catalog, status policy |
| Distributed guarantees | Do retries create duplicate records? Can events arrive twice? | Idempotency, consistency, delivery contract |
| Security | Who can call it? What are scopes and tenant isolation? | Security schemes, authorization policy |
| Compatibility | Do old clients work with the new server? | Version policy, compatibility tests |
| Operations | Deadlines, quotas, SLOs, and overload behavior? | API policy, runbook, observability |

A syntactically valid OpenAPI file can describe requests and responses in great detail yet **does not automatically guarantee** the endpoint is business-correct. Conversely, a working controller does not automatically become an understandable contract for other teams.

### 2.1. Example of the Difference Between Shape and Meaning

Suppose HTTP returns:

~~~json
{
  "reservationId": "rsv_003",
  "status": "ACTIVE"
}
~~~

A schema can verify both fields are strings. Yet the consumer still needs to know:

- Does **ACTIVE** mean inventory has been reserved in the source of truth, or only that the command entered a queue?
- When does the reservation expire?
- After a timeout, can the same request be retried?
- Can there be two reservations for the same order action?
- When is a reservation event emitted, and can it be duplicated or delayed?

Therefore, both contract-first and code-first must be supplemented with **semantics, boundaries, and behavioral testing**.

## 3. What Is Contract-First?

Contract-first typically follows this flow:

~~~text
Business and consumer needs
       |
       v
Design API / event contract
       |
       v
Discuss + review schema and semantics
       |
       +----> Create mocks / examples for consumers
       |
       +----> Generate models / client / server interfaces
       |
       v
Implement business logic
       |
       v
Contract tests + integration tests
       |
       v
Release compatible version
~~~

The team treats the contract—such as an OpenAPI document or Protobuf file—as a **governed design input**. Stakeholders can inspect methods, fields, errors, and statuses before a service has a complete implementation.

### 3.1. Key Benefits

- Frontend, backend, and other consumers can work in parallel against an agreed interface.
- Compatibility-breaking changes are caught **before** many consumers depend on the implementation.
- Clients, mocks, and server stubs can be generated to reduce discrepancies in field names/types.
- All consumers read the same machine-processable contract; easy to review in pull requests.
- Fits public APIs, cross-team APIs, partner contracts, and systems with strict version governance requirements.

### 3.2. Costs and Risks

- Adds a design/review step before implementation; if the process is rigid, teams may iterate slowly.
- Specs can become "fake documentation" if code is generated or written without the implementation adhering to it.
- Schema generators do not understand every business invariant; domain rules still require code and tests.
- Teams must become fluent in expressing nullability, errors, auth, and compatibility.
- Designing contracts too early when the domain is not yet understood risks locking in the wrong API.

Contract-first does not mean writing hundreds of pages of documentation before testing an idea. For small changes, a minimal spec, request/response examples, and a short review still count as contract-first.

## 4. What Is Code-First?

Code-first typically follows this flow:

~~~text
Business needs
       |
       v
Design domain / DTO / controller in code
       |
       v
Run application and test behavior
       |
       v
Generate OpenAPI / RPC descriptors from code
       |
       v
Review public contract + run diff
       |
       v
Publish spec and client if needed
~~~

In Java Spring, code-first typically builds controllers, request/response records, validation annotations, and API metadata. Integrated tooling then generates OpenAPI. Go, C#, TypeScript, or Python applications have equivalent framework mechanisms.

**Code-first does not mean "no design."** A strong code-first team still defines semantics, error cases, compatibility impact, and boundaries before or during coding. The difference lies in what is treated as the primary source for describing the technical interface.

### 4.1. Key Benefits

- Fast experimentation loop when the team is exploring the domain and interfaces are not yet stable.
- Fewer parallel edits to both spec and code if the generator extracts accurately.
- DTOs, validation, and controllers sit close to the implementation, making syntax errors easy to catch with the compiler.
- Useful for small internal APIs owned by one team with few consumers.
- Easy to adopt incrementally in an existing codebase that already has endpoints.

### 4.2. Costs and Risks

- Specs generated from code may reflect only the **current implementation state**, without explaining why the API has that shape.
- Missing annotations or misconfigured generators can cause OpenAPI to omit responses, errors, or security details.
- Refactoring classes/DTOs can accidentally alter the public contract.
- Consumers only see changes after the provider has implemented them, leading to late coordination.
- Easy to leak persistence entities or internal models into the public interface.
- A "working" API may still lack proper versioning, idempotency, deadlines, or error semantics.

Code-first requires a pipeline to publish specs and check compatibility. Without it, generating documentation only makes the API prettier to look at without making cross-team communication safer.

## 5. Running Example: Inventory Reservation Service

Suppose Checkout needs to ask Inventory Reservation to hold stock for a period of time. A request might include:

~~~json
{
  "orderId": "ord_731",
  "sku": "SKU-RED-42",
  "quantity": 2
}
~~~

Hypothetical success result:

~~~json
{
  "reservationId": "rsv_91",
  "orderId": "ord_731",
  "sku": "SKU-RED-42",
  "quantity": 2,
  "status": "ACTIVE",
  "expiresAt": "2026-11-11T08:15:00Z"
}
~~~

Before choosing contract-first or code-first, the team needs to clarify:

1. Only Inventory Reservation has authority to grant holds and decrement allocatable stock.
2. **201 Created** means the reservation has been committed, not merely queued.
3. Retrying the same logical operation with the same **Idempotency-Key** does not create additional reservations.
4. When out of stock, return a clear business error rather than hiding it in a `500`.
5. Expiration time is determined by the server; clients do not modify state directly.
6. After a timeout, the caller can look up the outcome or retry within the published idempotency window.

This is the **core semantics**. Both approaches must protect it.

## 6. Contract-First with OpenAPI

An initial OpenAPI draft can be reviewed before code runs. Condensed example using OpenAPI 3.1:

~~~yaml
openapi: 3.1.0
info:
  title: Inventory Reservation API
  version: 1.0.0
  description: API to create and query inventory reservations.

servers:
  - url: https://inventory.example.internal

paths:
  /v1/reservations:
    post:
      operationId: createReservation
      summary: Create stock reservation
      description: >
        When returning 201, the reservation is durably stored.
        Retries with the same Idempotency-Key and payload do not create
        a new reservation within the published idempotency window.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Key identifying the logical operation on retry.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateReservation'
      responses:
        '201':
          description: Reservation created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Reservation'
        '400':
          description: Syntactically invalid request
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '409':
          description: Out of stock or idempotency key conflict
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Service temporarily unavailable

  /v1/reservations/{reservationId}:
    get:
      operationId: getReservation
      summary: Query reservation
      security:
        - bearerAuth: []
      parameters:
        - name: reservationId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Reservation details
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Reservation'
        '404':
          description: Not found or not permitted to disclose

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateReservation:
      type: object
      required: [orderId, sku, quantity]
      additionalProperties: false
      properties:
        orderId:
          type: string
          minLength: 1
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 100
    Reservation:
      type: object
      required: [reservationId, orderId, sku, quantity, status, expiresAt]
      properties:
        reservationId:
          type: string
        orderId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
        status:
          type: string
          enum: [ACTIVE, CONFIRMED, RELEASED, EXPIRED]
        expiresAt:
          type: string
          format: date-time
    Error:
      type: object
      required: [code, message, correlationId]
      properties:
        code:
          type: string
        message:
          type: string
        correlationId:
          type: string
        retryable:
          type: boolean
~~~

The server URL, limits, versions, and schemas are **design examples**. In actual use, teams must publish complete responses, auth scopes, retries, optional/nullable fields, and error cases per organizational standards.

### 6.1. Reviewing the Contract Before Writing Business Logic

Reviews need at least provider and consumer perspectives:

- Does the consumer have enough data to build requests and interpret responses?
- How does **201** differ from **202**; is it committed or merely accepted?
- Is there a lookup mechanism after a timeout?
- Are error codes stable and machine-processable?
- How long and under what scope does the idempotency key apply?
- Which fields are truly required; might more be added later?
- Does anything leak data belonging to another tenant?
- Could schema changes affect strict clients?

Do not only review whether the YAML parses. A contract is the output of business decisions.

### 6.2. How Does Code Generation from Specs Help?

OpenAPI-compatible tools can generate:

- Controller/server stub interfaces.
- Request/response DTOs.
- HTTP clients and serializers.
- HTML documentation, request examples, or mock servers.
- Basic schema validators.

However, code generation **does not** generate:

- Transaction rules preventing overselling stock.
- Idempotency policies and durable deduplication keys.
- Rollback/compensation workflows in a distributed system.
- Tenant-level authorization and domain ownership.
- Concurrency, failure, and resilience tests.

Therefore, treat generated code as a **communication scaffold**, while domain models and business rules remain owned by the development team.

## 7. Code-First with Java Spring

A small team can start directly from request/response DTOs and controllers, then generate OpenAPI with appropriate integrated tooling. Example using Java records and Jakarta Validation:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import java.time.Instant;

public record CreateReservationRequest(
    @NotBlank String orderId,
    @NotBlank String sku,
    @Min(1) @Max(100) int quantity
) {}

public record ReservationResponse(
    String reservationId,
    String orderId,
    String sku,
    int quantity,
    String status,
    Instant expiresAt
) {}
~~~

Illustrative controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

@RestController
@RequestMapping("/v1/reservations")
public class ReservationController {
    private final ReservationService service;

    public ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<ReservationResponse> create(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @Valid @RequestBody CreateReservationRequest request
    ) {
        ReservationResponse result = service.create(
            idempotencyKey, request
        );
        URI location = URI.create(
            "/v1/reservations/" + result.reservationId()
        );
        return ResponseEntity.created(location).body(result);
    }

    @GetMapping("/{reservationId}")
    public ResponseEntity<ReservationResponse> get(
            @PathVariable String reservationId
    ) {
        return ResponseEntity.ok(service.get(reservationId));
    }
}
~~~

In the example, `ReservationService` is a business abstraction to be implemented; error mapping, security, API metadata, and persistence are omitted from the snippet. The code only illustrates where interfaces/DTOs are defined and does not claim production readiness.

With code-first, the team will:

1. Write controllers/DTOs and validation.
2. Write unit/integration tests for behavior and errors.
3. Use a tool like **springdoc-openapi** to extract the schema.
4. Add metadata that cannot be auto-inferred (security, error responses, descriptions, examples).
5. Export the spec at build/CI time and compare it against the currently active contract.
6. Publish the approved spec alongside the service release.

Correct annotations do not prove idempotency or consistency is correct. Behavioral descriptions and integration tests are still required.

### 7.1. Avoid Using Persistence Entities as API Responses

Never return a JPA entity directly just because it takes less code. Entities may contain internal fields, lazy-loaded relationships, states not meant for callers, or field names tightly coupled to the database.

A safer boundary:

~~~text
HTTP Request DTO
      |
Validation / Authorization
      |
Application Service
      |
Domain Model / Invariants
      |
Repository / Persistence

Domain Result
      |
Mapping
      |
HTTP Response DTO
~~~

This lets you change internal schemas without forcing clients to change, while creating a clear place to maintain the contract.

## 8. Differences in the "Source of Truth"

The most important point is not only the order of work, but **where public interface decisions are maintained**.

### Contract-First

~~~text
OpenAPI / Protobuf / AsyncAPI (authoritative)
       |
       +--> Generated interfaces / models
       |
       +--> Consumer mocks / SDKs
       |
       +--> Contract validation
       |
       v
Implementation conforms to contract
~~~

The design source is the contract. Do not manually edit generated DTOs and forget to update the original spec.

### Code-First

~~~text
Controller + DTO + annotations (authoritative)
       |
       v
Auto-generated OpenAPI
       |
       +--> Contract diff / review
       |
       +--> Published docs / SDK
~~~

The interface definition source is the code, yet the exported spec remains an **artifact that must be reviewed and compatibility-checked**. Do not edit the generated OpenAPI file only to have the next build overwrite it.

### Hybrid

~~~text
Needs + examples + consumer review
            |
            v
Design preliminary contract shape
            |
            v
Prototyping / implementation
            |
            v
Export or update canonical contract
            |
            v
Review schema diff + contract tests
~~~

Hybrid can work well when the domain is still evolving yet cross-team coordination is needed. However, you must define the **source of truth at each stage** and how they stay synchronized; if both spec and code claim to be authoritative, drift will occur.

## 9. Decision Table Based on Practical Needs

| Scenario | Contract-First Often Fits When | Code-First Often Fits When |
|---|---|---|
| **Public / partner APIs** | Many consumers whose release schedules you cannot control | Very limited trials only, still with contract review |
| **Cross-team microservices** | Multiple teams must work in parallel, critical dependencies | One team owns the full lifecycle and contracts rarely change |
| **Small internal APIs** | Spec/SDK standards already exist and consistency is needed | Fast iteration is needed, consumers are few and close |
| **gRPC interfaces** | Protobuf is usually the natural design input | Framework supports code-to-schema generation and a compatibility process |
| **Asynchronous events** | Event schemas are consumed by many consumers, version governance needed | Events are internal to one app, though a contract is needed when expanding |
| **Unclear domain** | Can start with example contracts and lightweight reviews | Prototypes uncover the real model faster |
| **Regulated systems** | Need traceability and pre-implementation change approval | Still viable if generated artifacts are reviewed, stored, and verified |
| **Multi-language SDKs** | Easy to generate clients from a governed spec | Must ensure generated specs are complete and stable |
| **Legacy APIs without specs** | Can reconstruct specs and promote them to authoritative | Generating specs from existing code is a practical standardization step |
| **High rate of breaking changes** | Detects conflict points during design | Needs strict diff gates to avoid breaking clients |

This table offers **directional guidance**, not rigid rules. A code-first team with strong contract tests can safely run multi-consumer APIs; a contract-first team that fails to verify its implementation can still ship broken APIs.

## 10. Practical, Lightweight Contract-First Process

### Step 1: Identify Business Need and Consumers

Write a short paragraph describing the capability and scope. Who needs to call the API? What are they trying to achieve? Which service owns the data and invariants?

Example:

> Checkout needs to request holding a quantity of a SKU before confirming an order. Inventory Reservation is responsible for deciding whether enough stock is available and returning a time-limited reservation ID. Checkout must not update inventory tables directly.

Do not define an API by exposing the database model directly.

### Step 2: Map Success Flows and Critical Errors

~~~text
Checkout
   |
   | POST /v1/reservations
   v
Inventory Reservation
   |
   +-- 201 Created       -> stock reserved
   +-- 409 No stock      -> insufficient stock
   +-- 400 Invalid input -> fix request
   +-- 503 Unavailable   -> controlled retry possible
   +-- Timeout           -> unknown outcome, needs lookup/idempotency
~~~

The **uncertain timeout outcome** must be part of the design, especially for side-effecting operations.

### Step 3: Agree on Schema and Semantics

Document fields, types, units, defaults, nullability, errors, security, and state transitions. Create at least one success example, one business error example, and one timeout/retry example.

### Step 4: Discuss with Consumers

Consumers may feed back that they need `expiresAt`, a stable error code, or a lookup by `orderId`. Changes here are far cheaper than after three teams have implemented against differing assumptions.

### Step 5: Approve a Minimal Contract

Store the spec in a repository/service catalog by version, with reviews and changelogs. Not every meeting is required; pull-request reviews with concrete examples often suffice for many teams.

### Step 6: Generate Mocks and Code Scaffolds If Useful

Mocks help frontend/consumers develop in parallel. However, mocks only validate interface shape—not invariants or performance. Do not use mock successes to skip testing the real server.

### Step 7: Implement and Run Contract Tests

The provider must produce schema-compliant responses, semantically accurate error codes, and protected invariants. Consumers test the capabilities they actually use.

### Step 8: Controlled Release

Publish the spec used for the release, tag the version, run compatibility diffs, track adoption, and prepare migration plans for breaking changes.

## 11. Code-First Process That Keeps Documentation Up to Date

### Step 1: Agree on Minimal Intent

Even with code-first, write a brief "service contract intent": input, output, effects, errors, idempotency, and owner. Do not start with controllers before knowing what success means.

### Step 2: Separate DTOs from Domain Logic

Consider records for DTOs, domain services for logic, and adapters for persistence. Never expose JPA entities directly in the API.

### Step 3: Write Tests for Errors and Boundaries

Test invalid inputs, duplicate requests, conflicts, concurrency, authorization, and timeouts. With code-first lacking these tests, the generated spec will look nice without guaranteeing behavior.

### Step 4: Generate OpenAPI Reproducibly

Use fixed build plugins or steps; do not rely on a developer running an IDE with personal settings. Store or publish the spec tied to the exact source commit/release.

### Step 5: Review the Generated Interface

Small DTO changes can cause big API changes. Review generated specs as public artifacts, not as unimportant side files.

### Step 6: Compare Against the Previous Version

Check for removed fields, changed types, newly required fields, tightened auth, changed response statuses, or changed enums. Classify compatibility impact against actual consumer standards.

### Step 7: Publish Alongside the Application

Documentation must reflect **the exact running version**, especially across multiple environments and parallel versions. Tag specs with release identifiers to aid incident investigation.

## 12. Both Contract-First and Code-First Need Concrete Examples

An API spec might state `quantity: integer`, yet for consumers the following questions matter greatly:

- Are `0` or negative numbers accepted?
- Is there a maximum limit?
- Does quantity represent pieces, kilograms, or packages?
- Is partial reservation of the requested quantity allowed?
- If out of stock, which error code is returned?
- If retried with the same `Idempotency-Key` but a different payload, what happens?
- Immediately after returning `201`, is the reservation visible via `GET`?

Publish **positive examples, negative examples, and edge cases**.

Example error contract:

~~~json
{
  "code": "STOCK_NOT_AVAILABLE",
  "message": "Insufficient available stock",
  "correlationId": "req_55ef",
  "retryable": false
}
~~~

Consumers should branch on **stable error codes**, not message text that can vary by locale. Publish which errors are retryable, backoff expectations, and whether an idempotency key is required when retrying.

## 13. Distinguishing Compatible Changes from Breaking Changes

A long-lived contract will evolve. When two services deploy independently, contract updates must account for **older clients still running**.

| Change | Typical Impact | How to Reduce Risk |
|---|---|---|
| Add optional response field | Usually compatible with clients ignoring unknown fields | Test strict consumers and serializers |
| Add optional request field | Usually compatible if default preserves old behavior | Document default; test old requests |
| Remove/rename response field | Easily breaks reading consumers | Deprecate, run in parallel, and migrate |
| Change string to number | Type change risks breaking | Version API or run controlled migration |
| Turn optional into required | Old requests may be rejected | Support default or new version |
| Tighten validation | Previously valid requests may fail | Measure usage and announce beforehand |
| Add enum value | May break exhaustive switches in clients | Agree on open enum/`UNKNOWN` handling and test |
| Change status `201` to `202` | Changes completion semantics | Redesign workflow; version contract |
| Change currency/monetary field meaning | Severe bug even though schema is unchanged | Specify units; version semantics |
| Change error code/retryability | Consumers may handle errors wrongly | Keep error contract stable |
| Remove access or change scopes | Previously valid clients may be blocked | Plan permission migration |
| Change event ordering | Consumers may build wrong state | Document ordering, versions, or safe transitions |

**There is no absolute rule that "adding a field is always non-breaking."** A schema-locked consumer may reject unknown fields; adding an enum value can crash clients. Compatibility depends on the real consumer set and serializer conventions.

### 13.1. Contracts Include Semantics, Not Just Shape

Suppose the response remains:

~~~json
{
  "status": "SUCCESS"
}
~~~

Previously `SUCCESS` meant Payment committed; now `SUCCESS` only means the command entered a queue. A schema diff will not catch this, yet it is a **semantic breaking change**. Post-conditions must be reviewed, versions updated, or distinct statuses like `ACCEPTED`/`PENDING` used.

### 13.2. Multiple Ways to Version APIs

- Path versioning: `/v1/reservations`, `/v2/reservations`.
- Header/media type versioning when contracts and tooling support it.
- Schema/event type versioning for asynchronous communication.
- SemVer or dedicated versioning policies for spec/SDK artifacts.

Each option has trade-offs. Choose an operationally practical policy with deprecation schedules and adoption telemetry. Path versioning does not automatically ensure backward compatibility if internal data and semantics still change unintentionally.

## 14. Contract Testing: Both Producer and Consumer

A new OpenAPI file or controller annotation is only a **statement of intent**. Contracts must be verified at runtime or in a reliable pipeline.

### 14.1. Provider Contract Tests

Verify the actual service:

- Accepts valid requests and returns expected status/schema.
- Rejects malformed requests, missing fields, and out-of-range inputs.
- Returns stable error codes without leaking sensitive data.
- Does not create two reservations when retrying with the same idempotency key.
- Behaves correctly under concurrent requests competing for limited stock.
- Enforces authentication and tenant-scoped authorization properly.
- `GET` and `POST` obey the published consistency contract.

### 14.2. Consumer-Driven Contract Tests

Consumers define the exact interactions they depend on, such as "Checkout needs `201` with `reservationId` and `expiresAt`." The provider verifies those interactions before releasing. This frames the contract from consumer needs rather than only provider assumptions.

Notes:

- Consumer-driven contract tests do not replace OpenAPI or schema registries.
- They do not replace integration tests with real brokers, databases, and transactions.
- One consumer does not cover all consumers; you must know who uses the contract.
- Mock tests do not prove the real server preserves the same invariants and side effects.

### 14.3. Semantic Contract Tests

Aspects hard for schemas to check need dedicated tests:

~~~text
Given: exactly 1 unit of SKU remains
When: two clients concurrently request to reserve 1 unit each
Then: at most 1 request creates an ACTIVE reservation successfully
And: inventory never goes negative
~~~

Add tests for timeouts after commit, retries with the same key, and duplicate events. These tests prove the business contract regardless of how the spec is produced.

## 15. Bringing Compatibility Checks into CI/CD

Regardless of method, a solid pipeline manages public artifacts.

~~~text
Pull Request
    |
    v
Build + unit tests
    |
    v
Validate API schema
    |
    v
Export / load current contract
    |
    v
Compare with last released contract
    |
    +--> Breaking change? Review / migration gate
    |
    v
Provider + consumer contract tests
    |
    v
Integration & semantic tests
    |
    v
Publish spec / SDK / service release
~~~

Illustrative pseudocode for CI steps:

~~~yaml
steps:
  - name: build-and-test
    run: ./gradlew test

  - name: produce-openapi
    run: ./scripts/export-openapi.sh

  - name: validate-spec
    run: ./scripts/validate-api-schema.sh build/openapi.yaml

  - name: check-compatibility
    run: >
      ./scripts/compare-api.sh
      contracts/last-released.yaml
      build/openapi.yaml

  - name: run-contract-tests
    run: ./gradlew contractTest
~~~

This is a **hypothetical** pipeline description: the scripts must be provided and adapted to the organization's tooling; they are not built-in command names present in every project.

### 15.1. Preventing Spec Drift

**Spec drift** happens when documentation and implementation diverge. Both approaches carry risk:

- Contract-first: the spec is edited, but code is unimplemented or implemented wrongly.
- Code-first: the code changed, but the spec is not generated/published accurately.
- Hybrid: both spec and code are edited independently without a sync step.

Ways to reduce drift:

1. Identify the authoritative artifact.
2. Generate remaining artifacts from that source where appropriate.
3. Verify the provider implements the schema and semantics accurately.
4. Diff the spec against the released version.
5. Publish the contract version/commit alongside the service version.
6. If generated artifacts are committed, check they do not differ when re-running the generator; disallow uncommitted diffs.
7. Never hand-edit generated code and treat it as the official design.

## 16. Contract-First in Asynchronous Events

HTTP has OpenAPI; events/messages can use **AsyncAPI**, Protobuf, Avro, JSON Schema, or a schema registry depending on the chosen stack.

Example `OrderPaid` event:

~~~json
{
  "eventId": "evt_91",
  "eventType": "order.paid.v1",
  "aggregateId": "ord_731",
  "aggregateVersion": 4,
  "occurredAt": "2026-11-11T09:20:00Z",
  "payload": {
    "orderId": "ord_731",
    "currency": "VND",
    "paidAmount": 240000
  }
}
~~~

Teams must agree before writing producer/consumer code:

- Events describe **what happened**, unlike commands requesting work.
- Schema and version used by consumers to decode.
- `eventId` and deduplication keys.
- Partition key and ordering boundaries.
- Can events be delivered more than once?
- How do consumers handle late, out-of-order, or replayed events?
- After which commit point does the producer emit the event?
- PII, retention, deletion rights, and projection rebuild capabilities?

### 16.1. Code-First Events Have Specific Risks

If a producer directly serializes a Java domain object, consumers may inadvertently depend on class names, internal details, and accidental serializer quirks. Internal refactoring then turns into breaking the event contract.

Even with code-first, keep **public event DTOs** and schema versions independent of persistence/domain internals. Consumers should not need the producer's Java classpath or internal JARs to understand events.

### 16.2. Delivery Contracts Are Not Generated from Schemas

AsyncAPI/schema registries can describe event shape and channels; delivery semantics, retention, idempotency, retry logic, and dead-letter handling must still be defined by the broker and actual implementation.

For example, **at-least-once** can deliver the same event multiple times. Simply having `eventId` in the schema does not mean consumers deduplicate. Idempotency and replay logic must be tested.

## 17. When Should Contract-First Be Used for Microservices?

Scenarios where it delivers clear value:

**Multiple teams developing in parallel.** Checkout and Inventory can agree on a contract and implement independently. Consumers use mocks while the provider finishes invariants, reducing wait times.

**APIs with external consumers.** Wrong changes break integrations whose clients you cannot immediately update. Pre-implementation review and compatibility gates provide high value.

**Events with many subscribers.** An event schema consumed by multiple teams has a long lifecycle; contract-first prevents producers from accidentally changing events to match internal models.

**Traceability and approval requirements.** Contracts are versioned, reviewed, and stored as evidence; easy to trace decision origins.

**Multi-language SDKs.** One spec can generate or validate SDKs for Java, TypeScript, Go, etc., though areas not fully supported by generators still require tests.

**Business-stable interfaces.** Once bounded contexts and semantics are clear, designing up front usually reduces later rework.

However, contract-first is ill-suited if a team spends weeks reviewing an API while real requirements remain unknown. Build an internal prototype, validate real data, and then "freeze" the contract for external consumers.

## 18. When Is Code-First More Practical?

**Single-team internal prototypes.** The domain changes with daily feedback; editing DTOs/controllers and generating specs accelerates discovery.

**Standardizing legacy systems.** A system already has many endpoints; generating OpenAPI from existing code can bootstrap a contract catalog, after which unrepresented semantics can be added.

**APIs with a single consumer owned by the same team.** The coordination benefit of spec-first may be lower than its process cost; minimal tests and compatibility policies are still needed.

**Frameworks/type systems already manage APIs well.** With reliable generators, separate DTOs, and CI diffs, code-first can cut overhead while still governing contracts.

**Needing to test several small alternatives.** When the design space is unclear, code-first lets you prototype, measure latency, and test data models before committing to a long-term interface.

Still, when an API gains independent consumers—especially outside the team—raise the level of contract review. Starting code-first does not require staying code-first forever.

## 19. Combining Approaches Across the Product Lifecycle

A system can shift methods as it matures:

~~~text
Stage 1: Exploration
  Code-first prototype or minimal mock contract
        |
        v
Stage 2: Real consumers appear
  Cross-team review of examples, schemas, and semantics
        |
        v
Stage 3: Stable contract
  Store versioned contracts, diffs, provider/consumer tests
        |
        v
Stage 4: Many consumers / public APIs
  Contract-first for major changes, strict migration policies
~~~

This is not a mandatory path. A practical way is choosing based on **change risk**:

- Small, internal changes with fast rollback: code-first may suffice.
- Changes affecting multiple teams or breaking compatibility: require contract review before implementation.
- Long-lived released APIs: all changes need diffs, communication, and tests, whether the spec originates from code or YAML.

## 20. Contracts, Data Boundaries, and Microservice Ownership

A good service contract hides internal details rather than merely turning in-process calls into HTTP.

Key architectural questions:

1. Which service owns the decisions and source-of-truth data?
2. Are consumers reading the provider's database tables directly?
3. Does the API describe a business capability or merely expose CRUD over internal entities?
4. When changing the database schema, is an API change forced?
5. Does a common business change require editing multiple contracts at once?
6. Can two services deploy/roll back without version lockstep?
7. Do synchronous calls require cross-service transactions, or can they become explicit workflows?
8. When the provider fails, can consumers handle published statuses, retries, and timeouts?

Contract-first **does not automatically fix broken boundaries**. A clean OpenAPI wrapping a shared database and distributed transactions can still be a distributed monolith.

Code-first **does not necessarily create high coupling** if separate DTOs, data ownership, and compatibility are protected. Business boundaries matter more than how the contract is authored.

## 21. Designing Errors, Retries, and Idempotency

Both processes need error specifications with programmable meaning:

| HTTP Status | Example Error Code | Meaning | Consumer Guidance |
|---|---|---|---|
| 400 | MALFORMED_REQUEST | Invalid syntax or format | Fix request |
| 401 | UNAUTHENTICATED | No valid credentials | Obtain appropriate token |
| 403 | FORBIDDEN | Insufficient permissions | Do not retry verbatim |
| 404 | RESERVATION_NOT_FOUND | Not found / not disclosed | Verify permissions and ID |
| 409 | STOCK_NOT_AVAILABLE | Insufficient stock | Adjust quantity or inform user |
| 409 | IDEMPOTENCY_KEY_REUSED | Same key with different payload | Do not change payload when retrying same key |
| 422 | INVALID_QUANTITY | Business constraint violated | Fix input field |
| 429 | RATE_LIMITED | Limit exceeded | Backoff; follow `Retry-After` if present |
| 503 | SERVICE_UNAVAILABLE | Temporarily unable to process | Bounded retry per policy |

Error codes are examples and should align with organizational standards. A good contract specifies:

- Which cases produce side effects even if the response is lost.
- How clients use an idempotency key for the same logical operation.
- The key's validity window and behavior after expiration.
- How to query unknown outcomes after a timeout.
- Which errors must stop and which allow controlled retries.
- Whether deadlines, retry budgets, backoff, and quotas apply.

Simply documenting "POST returns 201" without mentioning retries is insufficient for side-effecting operations.

## 22. Security Is Part of the Contract

Whether starting from YAML or controllers, document:

- Authentication method: OAuth2, bearer token, mTLS, or appropriate model.
- Authorization by scope/role **and by business entity**.
- Tenant isolation: the same ID in another tenant must not be read/modified without permission.
- Never return errors that leak the existence of resources belonging to other tenants.
- Fields containing PII, financial data, or secrets must be restricted.
- Logging, tracing, auditing rules, and what data must not appear in examples.
- User-supplied headers can be spoofed; do not blindly trust `X-Tenant-Id` or `X-User-Id` without a trust boundary.
- Rate limits and payload size policies to prevent abuse.

Code-first can express security via framework annotations; contract-first can document security schemes in OpenAPI. Both require runtime authorization testing.

## 23. Migrating Breaking Changes Without Lockstep Deployments

Suppose API v1 has:

~~~json
{
  "amount": 240000
}
~~~

However, international customers need currency. Silently changing the unit or calculation of `amount` will break old consumers. A safe strategy:

### Step 1: Expand

- Keep the old field and old semantics during the transition period.
- Add the new API/field/version, e.g., `amountMinorUnits` + `currency`.
- Provider accepts both old and new requests if safe.
- Add metrics to know which consumers use which version.

### Step 2: Migrate

- Publish migration guides with concrete examples.
- Run consumer-driven contract tests for both versions.
- Migrate consumers one by one, without forcing simultaneous deployment.
- Monitor latency, error rate, v1 request counts, and conversion errors.
- Handle historical data per stored semantics without silently reinterpreting meaning.

### Step 3: Contract

- Remove old fields/versions only after deprecation conditions are satisfied and consumers have migrated.
- Provide rollback paths or compensating measures when data rollback is impossible.
- Record end-of-support date, responsible teams, and adoption evidence.

The **expand → migrate → contract** principle fits many API and schema changes, though it does not replace dedicated plans for transactions, sensitive data, or event history.

## 24. Choosing an Approach Using Measurable Criteria

Do not decide purely by team preference. Establish a baseline and run a small experiment.

### 24.1. Observable Metrics

| Metric | What It Reveals |
|---|---|
| Breaking changes caught before merge | Early detection capability |
| Incidents caused by API contract mismatches | Integration reliability |
| Lead time from interface proposal to consumer usability | Coordination speed |
| PRs requiring edits across multiple repositories for one contract change | Change coupling |
| Percentage of releases requiring synchronized deploys | Deployment independence |
| Consumers verified compatible prior to release | Control coverage |
| APIs missing error/auth semantics | Completeness |
| Time to update documentation after code changes | Spec drift risk |
| Percentage of critical behavioral tests automated | Proof of contract compliance |

For example, try code-first with CI OpenAPI export for a small internal API; try contract-first for a partner API awaiting integration. Compare coordination cost, compatibility errors, and change turnaround time. Do not optimize for "lines of YAML" or "number of annotations" when the two approaches yield different operational outcomes.

### 24.2. Guardrails

When accelerating development speed, still maintain:

- Do not release breaking changes outside the agreed process.
- Do not weaken authorization, tenant isolation, or data protection controls.
- Do not skip idempotency/consistency tests for side-effecting commands.
- Do not publish specs that mismatch the implementation.
- Do not introduce dependencies forcing teams into lockstep deploys.

A faster process that increases incidents is rarely a good trade.

## 25. Common Pitfalls

### 25.1. "Contract-first means docs first, and code doesn't matter"

False. A spec only has value when implementation and tests prove it true. Reviews must cover business behavior, not just YAML.

### 25.2. "Code-first means no contract design is needed"

False. An implementation may run yet lack error semantics, version policies, idempotency, authorization, or post-timeout states.

### 25.3. "A generated client proves compatibility"

Insufficient. A generated client may deserialize successfully while using wrong semantics; runtime behavior, errors, and authorization require separate tests.

### 25.4. "Adding a field is definitely compatible"

Not unconditionally. Strict JSON schemas/enum handling can break old consumers. Real consumers must be checked.

### 25.5. "Allowing both YAML and annotations to be edited independently"

Easily creates two sources of truth. Designate which artifact is authoritative and which is generated, and make CI catch drift.

### 25.6. "Every API change must bump the major version"

Not necessarily. Adding an optional field with a safe default can be compatible. Conversely, changing semantics or tightening auth can be breaking even if the schema is unchanged.

### 25.7. "A schema is enough for events"

No. Events also involve delivery, ordering, deduplication, replay, retention, and side effects. A valid schema does not guarantee consumers handle duplicates correctly.

### 25.8. "Consumers should share a domain model JAR"

Sharing internal models via a common library couples services to each other's classpath versions and refactors. Share governed contracts instead of exposing internals as APIs.

### 25.9. "If mocks pass, the provider will pass"

Mocks typically return static examples without executing DB invariants. Provider contract tests and integration tests are still required.

### 25.10. "Once OpenAPI is generated, we are done"

A generated spec does not prove auth, errors, consistency, or compatibility are fully described. Public review and behavioral testing are needed.

## 26. ADR Template for Deciding Contract Design Approach

~~~markdown
# ADR: Choosing contract-first or code-first for <service>

Context:
- Service and bounded context:
- Producer/provider owner:
- Current and expected consumers:
- Domain stability:
- Rate of interface change:
- Data, security, and side-effect risks:

Options:
1. Contract-first with OpenAPI/Protobuf/AsyncAPI
2. Code-first + automated contract generation
3. Hybrid with explicit source of truth

Decision:
- Chosen option:
- Authoritative artifact:
- Why it fits:
- Review triggers:

Change Process:
- Who reviews and approves:
- How code/schemas are generated or specs updated:
- How compatibility is checked:
- How provider/consumer tests are run:
- How specs and versions are published:
- Breaking change and deprecation policy:

Risks and Trade-offs:
- Development velocity:
- Spec drift:
- Consumer coordination:
- Versioning/migration:
- Compatibility incidents and rollback:

Evaluation Metrics After Several Releases:
- Contract mismatch incidents:
- Release coordination rate:
- Lead time for API changes:
- Consumer adoption:
~~~

A good ADR records a **decision suited to current conditions**, without turning contract-first/code-first into a slogan forcing every service in the organization to be identical.

## 27. Exercise: Designing a Refund API

You are on the team building the **Refund Service**. Frontend and Payment Service from two different teams need to integrate. The API will also be used by a partner in a few months. Initial requirements:

- Create a refund request for a paid transaction.
- Allow partial refunds if total refunded amount does not exceed the paid amount.
- Return status `PENDING` when the provider has not yet confirmed.
- Ensure retries do not create two refund requests.
- Allow querying status to resolve timeouts with unknown outcomes.

**Practice tasks:**

1. List consumers and contract change risks.
2. Choose contract-first, code-first, or hybrid; justify with concrete criteria.
3. Design `POST /v1/refunds` with inputs `paymentId`, `amountMinorUnits`, `currency`, `reason`, and `Idempotency-Key`. Define required/optional, value ranges, and authorization.
4. Design responses for **accepted**, **refund succeeded**, and **rejected**. Distinguish `201` and `202` by business meaning.
5. Design `GET /v1/refunds/{refundId}` so clients can check after timeouts.
6. Propose error codes and retry rules for `PAYMENT_NOT_FOUND`, `REFUND_LIMIT_EXCEEDED`, `IDEMPOTENCY_KEY_REUSED`, `RATE_LIMITED`, and `PROVIDER_UNAVAILABLE`.
7. Given a hypothetical breaking change: changing money representation from a number to an object. Create an expand/migrate/contract plan.
8. Write two provider contract tests, one consumer-driven test, one concurrency test preventing over-refunding, and one timeout test after provider commit.
9. Sketch a pipeline to catch breaking changes before production.
10. State conditions that would require shifting from code-first to contract-first as consumers grow.

**Hint:** With multiple teams and future partners, there is a clear reason to review the contract before implementation. Still, a code-first prototype can help explore `PENDING`/`COMPLETED`/`REJECTED` semantics before locking the published version. Do not choose solely by methodology name.

## 28. Pre-Adoption Checklist

- [ ] Bounded context, owner, and primary consumers identified.
- [ ] Source of truth for the contract is clear.
- [ ] Inputs, outputs, errors, and auth are described in a testable way.
- [ ] Success and failure request/response examples exist.
- [ ] Business invariants, idempotency, and consistency are documented.
- [ ] Contract has versioning/changelog and a deprecation policy.
- [ ] CI validates specs, builds consistent artifacts, and runs diffs.
- [ ] Provider/consumer contract tests exist as needed.
- [ ] Integration tests cover transactions, concurrency, retries, and side effects.
- [ ] Persistence entities/domain internals are not unintentionally exposed in the public API.
- [ ] Coordination plan exists for breaking changes.
- [ ] Old consumers get a transition window rather than arbitrary lockstep deploys.
- [ ] Event contracts state ordering, duplication, replay, and schema evolution when using async.
- [ ] Published documentation matches the actual running version.
- [ ] Metrics track compatibility errors, coordination time, and deployment independence.

## 29. Key Takeaways

**Contract-first** establishes an agreed contract before detailed implementation, which is highly valuable when multiple consumers must coordinate and interface stability has high value. **Code-first** develops the implementation first and then generates the contract, fitting fast exploration or internal APIs with few dependencies when backed by strong quality and compatibility controls. **Hybrid** helps transition from experimentation to a stable contract but requires an explicit source of truth.

Neither method guarantees business correctness on its own. In microservices, what matters most is a **contract with clear semantics, respecting ownership boundaries, properly versioned and tested, allowing teams to deploy independently without breaking consumers**.
