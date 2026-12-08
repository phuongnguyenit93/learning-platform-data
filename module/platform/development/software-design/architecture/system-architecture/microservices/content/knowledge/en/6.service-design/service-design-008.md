# Documenting Service Inputs, Outputs, and Guarantees

## 1. Lesson Objectives

In a microservices architecture, a service is not merely a program with endpoints. It is an **accountable unit** for a business capability that publishes how other components may interact with it. When teams deploy independently, what keeps the overall system stable is a **service contract** that can be understood, tested, and evolved safely.

Service documentation must answer three groups of questions:

1. **Inputs:** Who may call? Where do they call? What fields, data types, value ranges, preconditions, and authentication mechanisms are required?
2. **Outputs:** What results does the caller receive? How are status codes, schemas, errors, events, business effects, and correlation metadata represented?
3. **Guarantees:** Once a call is accepted or completed, what does the service promise regarding correctness, state, idempotency, consistency, latency, availability, and compatibility?

**Core takeaway:** consumers of a service must know what *is guaranteed* and what *can happen*, even when networks drop or data updates asynchronously. Guarantees must be precise enough to be testable.

This lesson aims to produce documentation sufficient for design, implementation, code review, integration, operations, and incident response. The running example uses an **Inventory Reservation** service in an e-commerce platform; all names, durations, error codes, and operational thresholds are **illustrative assumptions**, not universal defaults.

## 2. What Layers Comprise a Service Contract?

A contract is more than a list of URLs. It consists of complementary layers:

| Contract Layer | Content to Publish | Audience |
|---|---|---|
| Capabilities and responsibilities | Which behaviors, data, and invariants the service owns | Architects, domain experts, integration teams |
| Synchronous interface | HTTP/gRPC methods, paths, requests, responses, error codes | Clients, frontends, consuming services |
| Asynchronous interface | Events/commands, topics, schemas, emission conditions, delivery semantics | Consumers, platform teams |
| Business semantics | Preconditions, postconditions, states, conflict handling | Product Owners, QA, developers |
| Data guarantees | Atomicity, consistency, idempotency, ordering, sync lag | Developers, DBAs, integration teams |
| Operational guarantees | SLOs, timeouts, load limits, retries, circuit breaking, quotas | SREs, on-call teams, clients |
| Security and access | Authentication, authorization, tenant isolation, sensitive data | Security, platform, consumers |
| Evolution and compatibility | Versioning, deprecated fields, migrations, contract tests | Independently deploying teams |

Not every system needs lengthy documentation. Still, any details that **could mislead clients or cause data loss** must be explicit: who is the source of truth, when an operation counts as succeeded, whether retries are safe, and which outcomes may arrive late.

Key terms to distinguish:

- **API specification** describes protocol shape and schemas—such as OpenAPI for HTTP and AsyncAPI for messaging.
- **Business contract** describes behaviors and invariants, such as “one unit of stock cannot be reserved twice.”
- **SLO** is an internal quality target measured over a time window; **SLA** is a formal agreement with consumers that may carry penalties.
- **Runbook** documents operational procedures, incident handling, and responses when guarantees are threatened.

## 3. Start with a Service Overview Card

Before documenting individual endpoints, write a one-page overview:

```yaml
service:
  name: inventory-reservation
  purpose: "Temporarily reserve inventory for orders prior to confirmation"
  owner_team: "Inventory Team"
  business_capability: "Inventory allocation"
  source_of_truth:
    - "reservation records"
    - "available-to-promise quantity"
  does_not_own:
    - "checkout order"
    - "payment transaction"
  public_interfaces:
    http: "/v1/reservations"
    events:
      - "inventory.reservation.created.v1"
      - "inventory.reservation.expired.v1"
  critical_invariant:
    - "Never issue two valid reservations for the same unit of inventory"
  support:
    runbook: "<runbook link>"
    metrics: "<dashboard link>"
```

The paths in this template are placeholders to fill in, not live endpoints.

Specifically document **what the service does not own**. For instance, Reservation can accept an `orderId` for business correlation yet has no authority to alter Order state owned by Checkout. That prevents service boundaries from eroding into a shared database or “every service mutating every piece of data.”

## 4. Documenting Inputs

### 4.1. Operation Identity and Invocation Rules

Each operation should document:

- Business name and purpose; who is authorized to invoke it.
- Protocol, method, URL/topic, version, content type, and encoding.
- Authentication (e.g., OAuth2 access token or mTLS) and authorization permissions.
- Request body, path/query/header parameters, and required vs. optional fields.
- Data types, units, formats, lengths, valid ranges, and default values.
- Cross-field validation rules and required current states.
- Idempotency keys, correlation/request IDs, and context propagation mechanisms.
- Request size limits, deadlines, and rate limits where applicable.

**Example request to create a stock reservation:**

```http
POST /v1/reservations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-8472-line-1

{
  "orderId": "ord_8472",
  "sku": "SKU-RED-42",
  "quantity": 2
}
```

Values above are illustrative. In multi-tenant systems, the tenant must be derived from verified identity or a trusted mechanism—never blindly trust an arbitrary client-supplied `tenantId`.

### 4.2. Input Contract Table

| Field | Type | Required | Constraints | Meaning |
|---|---|---|---|---|
| `orderId` | string | Yes | Non-empty ID within authorized scope | Order requesting stock reservation |
| `sku` | string | Yes | Supported SKU | Product SKU to reserve |
| `quantity` | integer | Yes | 1–100 in this example | Number of units |
| `Authorization` | header | Yes | Valid Bearer token with required scope | Caller identity/permissions |
| `Idempotency-Key` | header | Yes | Non-empty, unique per caller and operation within retention window | Identifies logical operation on retry |
| `X-Correlation-Id` | header | No | Must match allowed format if provided | Cross-service tracing |

Thresholds such as 1–100 should appear only when backed by a business decision and enforced uniformly. If docs state “positive quantity” yet the server accepts `0` or negatives, the contract loses credibility.

### 4.3. Preconditions

Conditions that must hold before the operation takes effect:

1. Caller is authenticated and authorized to reserve inventory for that order.
2. SKU exists, allows reservations, and quantity is valid.
3. Request does not violate business caps or anti-abuse policies.
4. Authoritative service determines sufficient stock is available to reserve.
5. Idempotency key is not reused for **different content** within the same key scope.

Distinguish **syntax checks** from **business preconditions**. `quantity = -3` is invalid input; `quantity = 3` when only two units remain is a business conflict. The two cases may require different error codes and client actions.

## 5. Documenting Outputs

### 5.1. Success Results

In this example, `201 Created` means: **the reservation record has been created and committed in Reservation's authoritative store**. If the operation merely enqueues work without allocating stock yet, use semantics like `202 Accepted` with a status-lookup mechanism; never claim “reserved successfully” upon mere receipt.

```http
HTTP/1.1 201 Created
Location: /v1/reservations/rsv_9c41
Content-Type: application/json

{
  "reservationId": "rsv_9c41",
  "orderId": "ord_8472",
  "sku": "SKU-RED-42",
  "quantity": 2,
  "status": "ACTIVE",
  "createdAt": "2026-11-11T08:00:00Z",
  "expiresAt": "2026-11-11T08:15:00Z"
}
```

Documentation must clarify the meaning of every field:

| Output Field | Meaning and Guarantee |
|---|---|
| `reservationId` | Reservation identifier; immutable across the record's lifecycle |
| `orderId` | Associated order; does not imply the Order is paid |
| `sku`, `quantity` | Approved reservation content |
| `status` | Business state per published lifecycle model |
| `createdAt` | Timestamp when the service recorded the reservation |
| `expiresAt` | Expiration timestamp by server clock; UTC ISO 8601 |
| `Location` | URI to query authoritative status |

For each field, specify nullability, mutability, units/time/timezone, and sensitivity. **A syntactically valid response schema is not enough** if clients do not know which statuses are terminal.

### 5.2. States and State Transitions

Illustrative lifecycle:

```text
        POST /reservations
               |
               v
             ACTIVE
           /    |    \
   confirm      |      release
        v       |          v
     CONFIRMED  |       RELEASED
                |
             expires
                v
             EXPIRED
```

Clear documentation distinguishes operations exposed in the current API from internal workflows or separate APIs. If only `POST` and `GET` are published, do not mislead clients into thinking `confirm` or `release` have public endpoints.

Example expiration guarantee: after `expiresAt`, the system rejects any attempt to confirm the reservation even if a cleanup job has not run yet. Updating the displayed status to `EXPIRED` may happen asynchronously if the contract specifies so. State clearly which status is observable post-expiry and how effective status is read.

### 5.3. Machine- and Human-Readable Errors

Design a consistent **error envelope**:

```json
{
  "code": "STOCK_NOT_AVAILABLE",
  "message": "Insufficient available stock to reserve the requested quantity",
  "correlationId": "req_ab12",
  "retryable": false
}
```

Clients should never branch logic on the `message` string; `code` is the stable documented identifier. `correlationId` aids tracing without exposing tokens or sensitive data.

| HTTP Status | Example Error Code | Cause | Client Action |
|---|---|---|---|
| 400 | `MALFORMED_REQUEST` | Unparseable JSON | Fix request structure |
| 401 | `UNAUTHENTICATED` | Missing or invalid credentials | Obtain valid token |
| 403 | `FORBIDDEN` | Insufficient permissions | Do not retry identically |
| 404 | `SKU_NOT_FOUND` | SKU missing or inaccessible | Verify SKU per permissions |
| 409 | `STOCK_NOT_AVAILABLE` | Cannot satisfy requested reservation quantity | Adjust quantity or report out of stock |
| 409 | `IDEMPOTENCY_KEY_REUSED` | Same key used with different payload | Do not reuse keys across distinct requests |
| 422 | `INVALID_QUANTITY` | Quantity outside business rules | Fix input field |
| 429 | `RATE_LIMITED` | Published rate limit exceeded | Wait per `Retry-After` if provided |
| 500 | `INTERNAL_ERROR` | Unexpected failure | May query status before retrying |
| 503 | `SERVICE_UNAVAILABLE` | Service temporarily unavailable | Backoff, bounded retries, check status |

HTTP statuses and error codes are design examples and must align with actual API standards. Never return stack traces, SQL, or system secrets to callers. Avoid leaking cross-tenant resource existence when choosing between `403` and `404`.

## 6. Documenting Business Guarantees

This section answers the hardest question: **what can consumers rely on after each observed outcome?**

### 6.1. Preconditions, Postconditions, and Invariants

- **Preconditions:** valid request, authorized caller, sufficient available stock.
- **Postconditions on success:** an `ACTIVE` reservation exists for the exact SKU and requested quantity; remaining available-to-allocate stock has decreased accordingly in the authoritative store.
- **Invariant:** total sold/active-reserved units never exceed allocatable inventory within the service's defined scope.
- **On business failure:** if `STOCK_NOT_AVAILABLE` is returned prior to allocation, no active reservation is created for this request.

This is an **example of an intended contract**, not something inferred automatically from an endpoint. Invariants must be backed by transactions, optimistic locking, atomic conditional updates, or equivalent datastore guarantees.

Document limits of guarantees: if external systems can still mutate the same inventory rows directly while bypassing Reservation, the service **cannot alone** guarantee zero overselling. Write ownership is part of the architectural contract.

### 6.2. Atomicity and Transaction Scope

Specify what executes in one atomic operation versus what happens afterward:

```text
Inside Reservation:
  check + allocate reservation + write reservation record
  → same consistency boundary of the authoritative data store

Outside Reservation:
  update Order, send email, sync other systems
  → may occur later via APIs/events
```

Never promise a cross-microservice ACID transaction when the implementation relies only on local transactions and async events. For multi-step workflows, document intermediate states, error handling, compensation, and terminal outcomes.

### 6.3. Read Consistency

Questions to answer:

- After `201`, does `GET /v1/reservations/{id}` see the data immediately?
- Does `GET` read the primary store, a replica, or a projection?
- Do inventory dashboards, search indexes, or reports update immediately?
- If lag exists, does the contract commit to a lag window or simply state data may lag?

Example:

> `GET /v1/reservations/{id}` is the authoritative read point and reflects committed reservations. Aggregate inventory screens fed by events may update with delay and must not be used to decide whether more stock can be reserved.

If you lack metrics or mechanisms strong enough to guarantee 1-second updates, **never** write “eventual consistency within at most 1 second.” State measurable guarantees or disclose current limits.

## 7. Idempotency, Retries, and Timeouts

Distributed networks create an important edge case: the client sends `POST`, the server succeeds, yet the response drops in a timeout. The client **does not know whether the operation completed**. Retrying with a new key or without idempotency risks reserving stock twice.

### 7.1. Explicit Idempotency Contract

Illustrative policy:

1. Client supplies `Idempotency-Key` per logical operation.
2. Key scope is `caller + operation + key`; server stores a fingerprint of the normalized payload.
3. For **24 hours** from first receipt, repeated requests with the same key and payload must not create another reservation.
4. Once the first attempt completes, retries receive the corresponding outcome; while concurrent processing is still running, the server may return a clearly documented “in-progress” status.
5. Same key with different payload is rejected with `409 IDEMPOTENCY_KEY_REUSED`.
6. Past the 24-hour window, the server may no longer retain the key; clients **must not** treat post-window retries as safe without checking business state.

If the API returns `201` initially and `200` from cache on retry, state that explicitly in documentation. You need not promise byte-for-byte identical headers if the contract only guarantees **the same business effect**.

### 7.2. Controlled Retries

Specify which errors are retryable using the same idempotency key and exponential backoff with jitter; bound retry counts and deadlines to prevent load storms. Never infinitely retry `400`, `403`, `422`, or insufficient-stock rejections. `429` may carry `Retry-After`; `503` allows bounded retries.

A timeout does not prove failure. When outcome is unknown, clients can:

- Reuse the **same idempotency key** within the retention window.
- Query `GET` by reservation ID if an ID was received.
- Query operation status/lookup by idempotency key if the API exposes one.
- Escalate to reconciliation if the outcome remains unverifiable.

Never claim “exactly-once delivery” for regular HTTP/messaging; describe **at-least-once delivery with possible duplicates** and **effectively-once business effects** when idempotency is properly implemented.

## 8. Asynchronous Event Contracts

A microservice may return synchronous responses and emit events. Both interfaces require separate documentation.

Example emitted after creating a reservation:

```json
{
  "eventId": "evt_35ea",
  "eventType": "inventory.reservation.created.v1",
  "occurredAt": "2026-11-11T08:00:00Z",
  "aggregateId": "rsv_9c41",
  "aggregateVersion": 1,
  "correlationId": "req_ab12",
  "payload": {
    "reservationId": "rsv_9c41",
    "orderId": "ord_8472",
    "sku": "SKU-RED-42",
    "quantity": 2,
    "expiresAt": "2026-11-11T08:15:00Z"
  }
}
```

**Table to publish for every event:**

| Attribute | Example | What Must Be Guaranteed |
|---|---|---|
| Name + version | `inventory.reservation.created.v1` | Event meaning and stable schema within the version |
| Emission timing | After Reservation data commits | Consumers never receive “created” for an uncommitted record |
| Schema | JSON fields above | Required/optional, formats, nullability |
| Delivery | At least once within configured broker/producer bounds | Duplicates possible; consumers must be idempotent |
| Ordering | Per-reservation ordering only when infrastructure and partition keys support it | Never assume global topic-wide ordering |
| Retention / replay | Actual configuration and limits | Consumers know replay/dedup windows |
| Failure recovery | Retries, dead-letter queues, reprocessing procedure | When manual intervention is required |
| Sensitive data | Minimal necessary fields | Never emit tokens or unnecessary customer PII |

With a **transactional outbox**, writing the reservation record and outbox event in the same transaction eliminates the case where data commits while publish intent is lost at outbox-write time. Even so, the outbox may still publish **duplicates** when the relay retries; consumers must deduplicate using `eventId` or an appropriate business key. Nor does an outbox guarantee events reach consumers within a fixed SLA without additional monitoring and operational bounds.

Document **commands** (requests to perform work) separately from **events** (facts that occurred). For example, `ReserveInventory` is a request, whereas `InventoryReserved` reflects an accepted outcome under the producer's semantics. Consumers should not treat events as commands directly mutating the producer's data.

For messaging channels, use AsyncAPI or compatible schema registries to document payloads, topics/channels, and versions. Schemas protect data shape; prose documentation must still cover delivery, ordering, and consistency.

## 9. Example OpenAPI Sketch

An OpenAPI spec enables validation and client generation, yet must sit alongside business descriptions. The YAML below illustrates the core fields of one operation; additional responses appear in the error table above.

```yaml
openapi: 3.1.0
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/reservations:
    post:
      summary: Create an inventory reservation
      description: >
        When returning 201, the reservation has been committed in the
        authoritative data store. Reuse the same Idempotency-Key on retry.
      operationId: createReservation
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
        '409':
          description: Stock conflict or idempotency key conflict
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '422':
          description: Input violates business rules
        '503':
          description: Service temporarily unavailable
  /v1/reservations/{reservationId}:
    get:
      summary: Read authoritative reservation status
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: reservationId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Reservation found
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
      required: [reservationId, orderId, sku, quantity, status, createdAt, expiresAt]
      properties:
        reservationId: {type: string}
        orderId: {type: string}
        sku: {type: string}
        quantity: {type: integer}
        status:
          type: string
          enum: [ACTIVE, CONFIRMED, RELEASED, EXPIRED]
        createdAt: {type: string, format: date-time}
        expiresAt: {type: string, format: date-time}
    Error:
      type: object
      required: [code, message, correlationId]
      properties:
        code: {type: string}
        message: {type: string}
        correlationId: {type: string}
        retryable: {type: boolean}
```

The snippet above represents **a partial contract**, not a complete specification of all errors, quotas, timeouts, and event schemas. In real use, complete every response, security scope, example, and behavioral description, then validate the spec with OpenAPI tooling. Quote HTTP status keys in YAML.

## 10. Timing and Operational Guarantees

Valid input/output schemas mean little to consumers planning integrations if responses are chronically slow or unreliable. Explicitly document operational commitments.

### 10.1. SLI, SLO, and SLA

- **SLI (Service Level Indicator):** a measurement such as ratio of valid requests succeeding, p95 latency, or event emission time.
- **SLO (Service Level Objective):** an internal target for an SLI over a rolling window.
- **SLA (Service Level Agreement):** a binding agreement with consumers, possibly carrying support terms or penalties.

Hypothetical example:

| Metric | Illustrative Target | What Must Be Specified |
|---|---|---|
| Availability | 99.9% of valid requests served over 30 days | How “good requests” are counted and client errors excluded |
| API latency | p95 of `POST /v1/reservations` under 300 ms | Load scope and measurement point |
| Event propagation | p99 within 5 seconds when broker is healthy | Start/end measurement points; backlog behavior |
| Error budget | Allowed error ratio under the SLO | Window, exclusions, and alerting rules |
| Rate limit | Example: 100 requests/sec per client | Burst, throttling, `429`, and `Retry-After` |

These figures are **hypothetical** targets illustrating documentation format, not recommended defaults. An SLO is meaningful only if measurable; never list something as a “guarantee” without mechanisms to meet it.

### 10.2. Timeouts and Deadlines

Example: the server enforces a 2-second processing deadline, while a client sets an 800 ms timeout. When the client times out, server processing **may already have finished**. Thus idempotency contracts and status lookups are vital for side-effecting operations.

To prevent retry storms, publish:

- Recommended timeouts and deadlines per API.
- Practices for exponential backoff with jitter and max retries.
- How the server signals overload and rate limiting.
- How clients verify uncertain outcomes after timeouts.
- Circuit-breaker and queue/backpressure criteria where appropriate.

### 10.3. Fault Tolerance Scope

Never write vaguely “the system is always available.” Clarify:

- If the Payment provider is down, does Reservation still accept requests?
- If the event broker is slow, do committed REST operations still return success?
- If a zone/cluster fails, how does failover behave—is data lost or duplicated?
- Which degraded modes are valid and how do clients detect them?

These answers shape integration logic and must be cross-checked with real fault testing.

## 11. Security and Authorization Are Part of the Contract

Document at minimum:

1. **Caller identity:** token types, OAuth2 scopes, mTLS identity, or chosen mechanism.
2. **Business authorization:** whether the caller is allowed to reserve this SKU/order.
3. **Tenant isolation:** inability to read another tenant's reservation even if IDs are guessed.
4. **Sensitive data:** which fields hold PII/secrets, logging and event-publishing bounds, retention periods.
5. **Transport:** TLS, secret management, never placing credentials in URLs or error messages.
6. **Auditing:** actor, timestamp, outcome, `correlationId`, and purpose; access controls on audit logs.

Specifically document the difference between **authentication** and **authorization**. A valid token does not grant permission to mutate every reservation. Prevent clients from inferring permissions merely from being able to reach an endpoint.

## 12. Contracts and Internal Structure Are Not the Same

A service may use Java Spring Boot, PostgreSQL, Redis, and Kafka, yet those details do not belong in the public contract. Consumers need **stable semantics** for APIs and events, without coupling to JPA entities, table names, or internal domain classes.

Illustrative Java code showing the API boundary:

```java
public record CreateReservationRequest(
    String orderId,
    String sku,
    int quantity
) {}

public record ReservationResponse(
    String reservationId,
    String orderId,
    String sku,
    int quantity,
    String status,
    Instant createdAt,
    Instant expiresAt
) {}
```

API DTOs can stay separate from persistence entities and domain aggregates so altering a database column does not accidentally mutate the contract. Guarantees such as uniqueness, idempotency, and oversell prevention must be enforced in the right layers—never solely through DTO validation annotations.

The Java snippet above omits full validation, authentication, and mapping; it illustrates only where the data contract is defined.

## 13. Testing Published Guarantees

Documentation has value when critical guarantees are backed by test evidence.

| Guarantee | Recommended Test | Evidence to Retain |
|---|---|---|
| Input/output schemas | Schema validation and contract tests | Sample requests/responses, CI run logs |
| Validation | Boundary tests: missing fields, null, negatives, over-max | Stable error codes |
| Authorization | Tenant A cannot access Tenant B's reservation | `403`/`404` per policy, zero data leakage |
| No overselling | Parallel requests against scarce stock | Total active reservations never exceed `available` |
| Idempotency | Retries with same key/payload (including concurrent); same key with different payload | Single business effect, consistent errors |
| Unknown timeout outcome | Server commits then simulates lost response | Client verifies outcome; no double reserve |
| Event contract | Producer/consumer schema compatibility | Schema versions, contract CI |
| Duplicate delivery | Deliver the same event twice | Consumer produces no duplicate side effects |
| Ordering if promised | Reorder/replay events by aggregate version | Handles reordering or rejects stale data |
| Version compatibility | Older client against newer provider | Contract tests and backward-compatibility checks |
| SLOs | Load tests + windowed production telemetry | Latency/availability/error-budget dashboards |

When using consumer-driven contract tests, distinguish **interface testing** from **behavioral testing**. A provider can emit valid JSON while still breaking business invariants under concurrent updates. Therefore, invariant and integration tests always retain their own role.

### Contention Scenario Example

Suppose exactly 1 unit of a SKU remains. Two clients concurrently submit reservation requests for quantity 1 with different idempotency keys. The only valid outcome is **at most one** successful reservation unless stock is replenished concurrently. The system must never return two success responses and later “fix” the count by silently cancelling one reservation—unless the business contract explicitly documents an overbooking/provisional model.

This is a behavioral test proving a guarantee that matters far more than matching response schemas.

## 14. Evolving Contracts So Teams Can Deploy Independently

Services evolve across versions. Classify and communicate every change according to consumer impact.

**Changes usually backward-compatible**, depending on consumer parsing policies:

- Adding optional response fields when clients ignore unknown fields.
- Adding new endpoints without disturbing existing ones.
- Adding optional request values with defaults preserving prior behavior.
- Optimizing internals while keeping published semantics and SLOs intact.

**Changes likely to break compatibility:**

- Changing data types, renaming, or removing required fields.
- Turning optional fields into required ones.
- Altering the meaning of `status`, `quantity`, or error codes.
- Tightening validation so previously valid requests fail.
- Adding enum values that older consumers cannot handle (if enums are treated as closed).
- Changing idempotency mechanics, reservation TTLs, or `201` semantics.
- Changing event ordering or delivery guarantees relied on by consumers.

Never assume “adding an enum value is backward compatible”; documentation must establish whether consumers tolerate new values. Avoid changing core semantics under the same event name and version.

### Contract Change Process

1. Identify consumers using the operation/event via catalogs, telemetry, or team communication.
2. Classify the change: additive compatible, coordinated, or breaking.
3. Update OpenAPI/AsyncAPI, schema registry, semantic docs, and examples.
4. Run provider/consumer contract tests and invariant tests.
5. For breaking changes, publish a new version, transition timeline, and deprecation policy.
6. Run old and new versions in parallel throughout the migration window; monitor usage before retiring the old version.
7. Record effective date, decision owner, and rollback path.

Avoid forcing lockstep deployments across services when an **expand → migrate → contract** rollout works safely for the schema/API.

## 15. Reusable Service Contract Documentation Template

```markdown
# <Service Name> – Service Contract

## A. Purpose and Responsibilities
- Business capability:
- Owning team / support contact:
- Owned data and sources of truth:
- Capabilities/data explicitly not owned:
- Critical business invariants:

## B. Interfaces
| Operation/Event | Protocol/Channel | Version | Primary Consumers | Purpose |

## C. Inputs per Operation
- Method, path, or topic:
- AuthN/AuthZ and tenant scope:
- Headers, path/query, content type:
- Body/schema, required, nullability, ranges, units:
- Cross-field validation and preconditions:
- Idempotency key and scope:
- Valid/invalid request examples:

## D. Outputs
- Success codes and completed vs. accepted meanings:
- Response schema and examples:
- States and lifecycle:
- Error status/code/retryability:
- Correlation/request IDs:

## E. Guarantees
- Success/failure postconditions:
- Invariants and transaction boundaries:
- Authoritative data source:
- Read-after-write / eventual consistency:
- Idempotency, duplicates, ordering:
- Deadlines/timeouts and unknown-outcome handling:

## F. Asynchronous Contracts
- Events/commands and emission conditions:
- Schema/version/partition key:
- Delivery, retries, dead-letter, retention:
- Replay/dedup/ordering:
- Intermediate states consumers must handle:

## G. Operations and Security
- SLIs/SLOs/SLAs and measurement scope:
- Rate limits, quotas, max payload:
- Auth, tenant isolation, PII, and auditing:
- Runbooks, dashboards, alerts, on-call:

## H. Evolution and Verification
- Versioning and deprecation strategy:
- Contract/invariant/integration tests:
- Compatibility examples and edge cases:
- Last updated date and owner:
```

Keep this template alongside specs or in a service catalog for easy discovery. Crucially, update documentation **in the same pull request that changes behavior** so specs and implementations never diverge into conflicting sources of truth.

## 16. Pre-Publication Checklist for a Service

- [ ] Purpose, ownership boundaries, authoritative data sources, and invariants are documented.
- [ ] Every operation specifies method/path/topic, version, and access rules.
- [ ] Inputs define schemas, required/optional flags, data types, units, and validations.
- [ ] Success outputs specify states, schemas, examples, and business postconditions.
- [ ] Errors specify status codes, stable error codes, and retry/status-lookup guidance.
- [ ] Idempotency rules and unknown-outcome timeout handling are defined.
- [ ] Transaction scope, read consistency, and data-sync bounds are published.
- [ ] Events document emission conditions, schemas, delivery, ordering, retries, and deduplication.
- [ ] SLOs, deadlines, quotas, and measurement methods are clear where operational commitments apply.
- [ ] AuthN/AuthZ, tenant isolation, sensitive data handling, and auditing are specified.
- [ ] Versioning, compatibility policies, and deprecation plans exist.
- [ ] Contract tests and invariant tests cover concurrency and failure scenarios.

## 17. Practical Exercise

You are tasked with building a **Payment Authorization Service** receiving authorization requests from Checkout. Write a contract that the Checkout team can integrate against without reading Payment's code:

1. Define **three required inputs**, their constraints, and preconditions (including currency, amount, and idempotency key).
2. Design responses for three outcomes: **authorization succeeded**, **declined by provider**, and **accepted with outcome still unknown**.
3. State exact postconditions after each outcome; clearly distinguish **request accepted** from **authorized**.
4. Design an error table: which errors are retryable? How do you prevent double charges/authorizations after a timeout?
5. Choose one public event and define its schema, delivery, duplicate, and ordering guarantees.
6. Write two contract tests, two business-invariant tests, and one network-failure test.
7. Describe one breaking change and a versioning plan so Checkout need not deploy in lockstep.

Hint: `status = PENDING` may require a status-lookup endpoint; never infer a final outcome from HTTP `202 Accepted`. A solid design tells clients when the workflow may proceed and when reconciliation is required.

## 18. Key Takeaways

Documenting a service means publishing **which inputs are accepted, what outputs mean, and which guarantees hold under both normal operation and failures**. A syntactically valid OpenAPI file is only the starting point. A trustworthy contract also documents invariants, data ownership, atomicity, consistency, retries/idempotency, event delivery, timing bounds, security, and compatibility policies. Only when those guarantees are clear and tested can teams deploy independently without relying on guesswork.
