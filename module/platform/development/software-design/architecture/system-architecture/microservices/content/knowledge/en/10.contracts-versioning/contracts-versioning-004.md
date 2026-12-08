# Backward Compatibility, Forward Compatibility, and Breaking Changes

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Contracts and Versioning

## 1. Why Does Contract Compatibility Determine Independent Deployability?

In a microservices architecture, services are rarely updated simultaneously. An API may be called by an un-upgraded mobile app, an older backend version, a scheduled batch job, and an external partner. A producer may emit new events while a consumer still runs old code; events stored months ago may also be replayed after the system has changed.

If a contract change prevents these versions from communicating properly, teams must release in lockstep or take the system offline to migrate. When that happens, a primary goal of microservices—**relatively independent deployment and evolution**—is undermined.

For example, `PaymentService` changes the `amount` field from an integer in minor units to a decimal number in major units while keeping the field name and JSON number type. Old clients still parse it without error, yet may pay the wrong amount. This is a **semantic breaking change** even though the data structure remains valid.

This lesson answers:

1. What are backward compatibility and forward compatibility?
2. How should communication directions be analyzed between producer/consumer or client/server?
3. Which changes can be syntactically safe yet behaviorally dangerous?
4. How can HTTP APIs, gRPC/Protobuf, and asynchronous events evolve without forcing all services to deploy together?
5. When a breaking change is truly necessary, how should migration, monitoring, and end-of-support be planned?

**Guiding principle:** Never evaluate "compatibility" solely by version names. State explicitly **who creates the data, who reads the data, which versions are running, and which business meaning must be preserved**.

## 2. Contracts Have Multiple Layers, Not Just JSON or Schemas

A communication contract can encompass multiple types of commitments:

| Contract Layer | Example | Consequence When Changed |
| --- | --- | --- |
| Data structure | `orderId` is a string, `items` is an array | Clients fail to decode, data is lost |
| Semantics | What `CONFIRMED` means regarding order acceptance conditions | Consumers misprocess despite valid schema |
| API behavior | HTTP `202` means accepted only, not yet completed | Clients assume payment succeeded |
| Errors | `404`, `409`, `429`, gRPC status, or error codes | Wrong retries or hidden business errors |
| Timing | Deadlines, event ordering, data staleness | Uncertain state or acting at the wrong time |
| Processing semantics | Idempotency, at-least-once, replay | Duplicate invoices or duplicate transactions |
| Security | Scopes, authorization, field visibility | Data leaks or valid clients rejected |
| Versioning | `/v1` path, Protobuf package, schema ID | Versions no longer understand each other |

Two structures may match completely while the contract is still broken if meaning changes. For instance, keeping the `totalAmount` integer field while the new version excludes shipping fees. Conversely, renaming a property in an internal model does not necessarily alter the public contract if the DTO mapping layer preserves the external structure.

**Database entities, ORM classes, internal DTOs, and public contracts are distinct concepts.** Never treat direct entity serialization as the way to define APIs or integration events.

## 3. Backward and Forward Compatibility: Subject-Aware Definitions

The terms backward/forward are sometimes framed from different viewpoints, which can cause confusion. A consistent convention for data formats is:

- **Backward compatibility:** a **new** version can still read or use data/contracts created by an **old** version.
- **Forward compatibility:** an **old** version can still read or accept data/contracts created by a **new** version.

General form:

    Backward:
      Old writer  ---- old data ----> New reader

    Forward:
      New writer  ---- new data ----> Old reader

This explains compatibility from the **data writer/reader** perspective. For request–response APIs, writer and reader roles reverse between request and response; calling an API "backward compatible" without stating which client/server is upgraded can lead to wrong conclusions.

### 3.1. Four Concrete Tests Matter More Than Terminology

| Scenario | Data Writer | Data Reader | Question |
| --- | --- | --- | --- |
| Old client → new server | Old client writes request | New server reads request | Does the new API still accept old calls? |
| New client → old server | New client writes request | Old server reads request | Does the new client rely on fields/features the old server does not yet understand? |
| New server → old client | New server writes response | Old client reads response | Can the old client handle added or changed responses? |
| Old server → new client | Old server writes response | New client reads response | Does the new client require a field the old server does not yet provide? |

An endpoint can pass test 1 while failing test 3. For example, the new server accepts all old requests yet returns a new enum value unknown to the old client. **Bidirectional compatibility requires checking both requests and responses**, not just input schemas.

For events:

    New producer --> Old consumer: must tolerate new events
    Old producer --> New consumer: must understand old events
    Historical event --> New consumer: must handle replays

These pairs frequently coexist during canary rollouts, rolling updates, blue/green deploys, or when brokers retain events long term.

### 3.2. Full Compatibility Is Not an Infinite Promise

When a system or schema registry supports bidirectional compatibility mode, its scope must be tied to **the versions compared**. A policy checking the new version only against the immediately preceding version does not mean it is compatible with every version since system inception. If long-term history must be replayed, examine transitive policies or test across all supported schemas/records.

## 4. Technical Compatibility vs. Business Compatibility

There are at least five distinct questions:

1. **Wire compatibility:** can bytes or JSON be read by a decoder of another version?
2. **Schema compatibility:** do new/old payloads pass schema type and required-field rules?
3. **Source compatibility:** does client code still compile when regenerated or upgrading the SDK?
4. **Behavioral/semantic compatibility:** does the same action still produce outcomes with the committed meaning?
5. **Operational compatibility:** can parties interoperate under current timeouts, retries, auth, rate limits, and deployments?

For example, renaming a Protobuf field while keeping its field number preserves wire compatibility for binary encoding, yet changes generated accessors and breaks compilation when clients upgrade the library. An API changing currency units while keeping `type: number` preserves schema compatibility while breaking semantic compatibility. An event adding an optional field when a strict consumer rejects unknown properties breaks runtime compatibility.

**A change is safe only when it protects the commitments consumers depend on**, not merely because a linter reports a valid schema.

## 5. Classifying Changes: Additions, Modifications, Removals, and Meaning Shifts

| Type of Change | When It Can Be Compatible | Primary Risk |
| --- | --- | --- |
| Add optional field to response | Old clients ignore unknown fields; new clients have defaults | Old clients parse strictly or disallow extra fields |
| Add optional field to request | Old servers ignore extra fields or clients send only to supporting servers | Old servers reject new requests |
| Add required field to request | Only if all relevant clients support it or a new interface is used | Old clients lacking the field get rejected |
| Add required field to response | New consumers still read old responses via proper fallback | New consumers fail against old servers or historical data |
| Remove/rename field | All consumers have stopped using it, or parallel support exists | Old clients cannot read/write |
| Change field type | Verified conversion rules exist for all pairs | Decoder errors or lost/wrong values |
| Add enum value | Readers have a strategy for unknown values | Old clients have exhaustive switches or unsafe defaults |
| Rename endpoint, RPC, topic | Aliases/dual routing exist during transition | Consumers calling old addresses fail |
| Change error/status semantics | Only when clients do not depend on old behavior | Wrong retries, broken UX, duplicate side effects |
| Change field meaning while keeping type | Almost always breaking if meaning was published | Silent business errors |
| Change permissions or scopes | Client and authorization migration plan exists | Valid old clients rejected or privilege leaks |

The "when compatible" column is always conditional. **"Adding a field is safe" is not a universal truth.** An old consumer might use a JSON validator with `additionalProperties: false`, a client might have a switch lacking a default branch, or a service might enforce exact response matching.

## 6. Practical Example: Adding a Field to an HTTP Response

Initially the Catalog API returns:

```json
{
  "productId": "sku-17",
  "name": "Keyboard",
  "priceMinor": 490000,
  "currency": "VND"
}
```

The new version adds:

```json
{
  "productId": "sku-17",
  "name": "Keyboard",
  "priceMinor": 490000,
  "currency": "VND",
  "promotionBadge": "Weekly Deal"
}
```

If old clients only read `productId`, `name`, `priceMinor`, and `currency` and ignore unknown properties, the new response typically works. However, if an old client uses a strict decoder rejecting any field absent from its DTO, it can fail. That is why compatibility must be tested **against real consumers**, not just from the provider side.

Conversely, a new client wanting to display `promotionBadge` must tolerate an old server omitting that property during a rolling deployment. If the new client treats the field as required and renders an error, ordered server/client rollouts can run into trouble.

Sensible rules:

- New display fields should usually be optional initially.
- New clients need explicit behavior when the field is absent or `null`.
- Providers never silently change `priceMinor` from minor units to decimal amounts.
- A feature unsupported by old servers should be feature-gated, capability-detected, or intentionally split into a separate contract.

## 7. Adding a Required Field to a Request: Example of Breaking Backward Compatibility

Suppose initially the order-creation endpoint accepts:

```http
POST /orders
Content-Type: application/json

{"customerId":"cust-7","items":[{"sku":"sku-17","quantity":1}]}
```

The Ordering team needs to add `salesChannel` to apply channel-specific policies. If the new server immediately requires `salesChannel` on every request, active old clients receive `400` and cannot place orders. This is a breaking change for **old client → new server**.

A safer path:

1. The new server accepts both requests without `salesChannel` and requests with the new field.
2. When absent, apply a meaningful transition rule—such as `UNKNOWN` or inferring reliably from client type; never assign a value that alters pricing or permissions incorrectly.
3. Publish the new schema with `salesChannel` marked optional during the transition period.
4. Upgrade clients cohort by cohort and measure the share of requests sending the new field.
5. Once remaining clients are handled or upgraded, consider moving to a new contract requiring the field.
6. If no accurate business default exists, choose a new endpoint/version or return a planned migration error rather than faking compatibility.

**Note:** A syntactically optional field can still be business-required in certain contexts. Document validity conditions clearly; "optional" does not replace business validation.

## 8. Small Changes Can Still Break HTTP Contracts

### 8.1. Changing HTTP Status Codes

A job-processing API previously returned `200` with the completed result; now it returns `202` with a pending job ID. Both responses may be valid JSON, yet their meaning differs. Old clients treating any `2xx` as complete will display a nonexistent report or trigger subsequent steps too early.

When shifting to asynchronous processing, define a status lookup endpoint and client policy; a new version or parallel support period may be needed.

### 8.2. Changing Pagination Policy

An API previously returned the full list; now it returns only the first page when `pageSize` is omitted. Every JSON field retains its type, yet old clients silently miss data. This is a contract-breaking behavioral change, not merely a "performance optimization."

### 8.3. Tightening Validation

The server used to accept `customerRef` with hyphens, but after an update only allows alphanumeric characters. If valid old clients send hyphenated values, the contract has been broken even without obvious request schema changes.

### 8.4. Changing the Meaning of `null` vs. Absent

In a `PATCH` request, "omitting a field" may mean "keep unchanged," whereas sending `null` means "clear value." If the new server treats both cases identically, data may be wiped unintentionally. Schemas and contracts must clearly define absent, `null`, and defaults.

### 8.5. Changing Authentication Schemes

An endpoint previously accepted scope `orders:read`, and now requires `orders:admin`. Existing clients get `403` even though request/response shapes are unchanged. Auth changes break previously authorized consumers; define new permissions and an upgrade path.

## 9. Protobuf: Field Numbers Determine Wire Compatibility

With Protocol Buffers, field names serve human readers and generated code, whereas **field numbers** are a critical part of the binary wire data. Example:

```protobuf
syntax = "proto3";

package orders.v1;

message OrderSummary {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;
}
```

To add an optional field, use an unused number:

```protobuf
message OrderSummary {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;
  optional string promotion_code = 4;
}
```

Old consumers can generally skip field `4` when reading binary messages if libraries and contracts are implemented properly. New consumers reading old binary messages see field `4` as absent and use presence semantics to distinguish it. Still, check actual clients and their mappings rather than relying purely on general rules.

### 9.1. Never Reuse Removed Tags

Suppose an old schema had `string internal_reference = 5;`. After retiring it, never assign field `5` to a new `customer_id`. Historical data may contain tag `5` with the old meaning and get decoded as the new meaning.

A safeguard:

```protobuf
message OrderSummary {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;

  reserved 5;
  reserved "internal_reference";

  optional string promotion_code = 6;
}
```

The `reserved` mechanism prevents reusing retired numbers and names, though it does not fix already corrupted data or guarantee every consumer is compatible. Field type changes must be checked against specific wire compatibility rules; never assume "both are numbers" means always safe.

### 9.2. Source Compatibility Differs from Wire Compatibility

Renaming `order_id` to `order_reference` while keeping tag `1` may leave low-level Protobuf binary decoding unchanged. However, generated accessors in Java/Go/Python will change, causing compile errors when clients update schemas or contract libraries. Under Protobuf JSON mapping, field names also affect JSON serialization.

Therefore, inspect every real path: Protobuf binary, Protobuf JSON, generated code, and domain mapping. Never mark a change "non-breaking" just because a binary round-trip test passes.

### 9.3. Proto3 Defaults and Presence

For a scalar without explicit presence enabled, missing data is represented by its default value. For example, an absent `int32 quantity = 4;` is normally read as `0` via standard generated APIs. If `0` carries a different business meaning than "not sent," use a presence mechanism like `optional` or an appropriate wrapper/message design.

When adding a new field, never assume zero/empty is a safe default. An enum should reserve `0` for `UNSPECIFIED` instead of `PAID` or `SUCCESS`.

### 9.4. New Enum Values Need Explicit Handling

```protobuf
enum PaymentStatus {
  PAYMENT_STATUS_UNSPECIFIED = 0;
  PAYMENT_STATUS_PENDING = 1;
  PAYMENT_STATUS_CAPTURED = 2;
  PAYMENT_STATUS_FAILED = 3;
}
```

If a new producer adds `PAYMENT_STATUS_REQUIRES_ACTION = 4`, an old consumer may receive an unknown value according to its language library's behavior. It must never treat an unknown status as `CAPTURED` or `FAILED`. In monetary workflows, the safe response is typically holding an unknown state, avoiding side effects, and requesting status lookup/reconciliation.

### 9.5. Split Package Versions for Genuine Breaking Changes

You can declare `orders.v1`, `orders.v2`, or new service methods when a model cannot evolve compatibly. However, do not bump major versions for every optional field addition. New versions must come with a plan for old clients and a defined parallel-support duration.

## 10. Event Schemas: Bidirectional Compatibility and Stored Data

Asynchronous communication adds another challenge: messages are not necessarily consumed immediately and may be replayed multiple times. New consumers must understand old events already stored by the system.

Suppose event v1:

```json
{
  "eventType": "order.confirmed",
  "schemaVersion": 1,
  "eventId": "evt-19",
  "data": {
    "orderId": "ord-19",
    "confirmedAt": "2026-11-11T09:00:00Z"
  }
}
```

Event v2 adds the confirmed total amount:

```json
{
  "eventType": "order.confirmed",
  "schemaVersion": 2,
  "eventId": "evt-20",
  "data": {
    "orderId": "ord-20",
    "confirmedAt": "2026-11-11T09:01:00Z",
    "confirmedTotalMinor": 245000,
    "currency": "VND"
  }
}
```

Tests needed:

- **Consumer v1 reads event v2:** Can it ignore the new fields? Will a strict parser fail? If it does not recognize schema v2, can it distinguish skippable records from required ones?
- **Consumer v2 reads event v1:** Does it handle historical events lacking `confirmedTotalMinor`? It must not default to `0` if `0` means "free order."
- **Consumer v2 processes v1 and v2 in the same stream:** Does it look up the right schema by version/registry ID? Does it persist a consistent projection?
- **Current consumer replays full history:** Does it demand data never recorded earlier? Does it substitute current prices for confirmation-time prices, corrupting historical records?

### 10.1. Event Envelope Versions Differ from Business Versions

An event may carry `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `aggregateId`, `aggregateVersion`, `correlationId`, and `data`.

- `schemaVersion`: structural/contract version.
- `aggregateVersion`: state-change sequence of an aggregate if the domain increments versions.
- `serviceRelease`: deployment artifact version.

Never use `schemaVersion=2` to infer an event is newer in an order's history. A v1 event may occur after a v2 event during mixed rollouts. When business ordering is needed, include appropriate keys and sequence numbers.

### 10.2. Event-Carried State Transfer and Data Coupling

A consumer maintaining a read projection may need events carrying select published state fields to avoid calling back to the producer on every event. That is reasonable if payloads are cleanly designed and security-compliant.

However, emitting raw database entities onto a broker to "prevent breaking changes" backfires: every ORM/schema change accidentally becomes a contract change for many consumers. Integration events should publish **business facts or deliberately curated data**, not uncontrolled copies of internals.

### 10.3. Events Do Not Guarantee Exactly-Once via Schemas Alone

Defining JSON Schema/Avro/Protobuf does not create an exactly-once guarantee for business side effects. Consumers must tolerate redelivery and replay; producers should prevent losing events after commit, such as via a transactional outbox suited to the environment. Replaying an old event must not resend emails or create duplicate payments when prohibited.

Contract compatibility must encompass **behavior when re-receiving old data**, not just parsing it.

## 11. Schema Registries and Compatibility Check Levels

Systems using Avro, Protobuf, or JSON Schema can integrate a **schema registry** to store schemas, assign IDs, distribute them to producers/consumers, and enforce structural compatibility rules.

Common policy terms:

| Mode | Intuition | What to Verify |
| --- | --- | --- |
| Backward | New reader reads old writer data | Can historical data/events still be read? |
| Forward | Old reader reads new writer data | Can un-upgraded consumers still process messages? |
| Full | Requires both directions | Can old/new producers and consumers coexist? |
| Transitive | Checks against multiple historical versions | How far back does the supported version span extend? |
| None | Does not automatically block structural changes | Must manage risk via other processes/tests |

These labels are **general concepts**. Each registry and schema format enforces specific rules; do not apply identical assumptions across JSON Schema, Protobuf, and Avro.

For example, in Avro, adding a field with an appropriate default enables new readers to read old records. In JSON Schema, `required`, `additionalProperties`, `oneOf`, or validation rules behave differently. In Protobuf, field numbers, wire types, and schema evolution rules are central. Use the validator matching your deployed ecosystem.

**Schema registries typically cannot detect semantic changes.** Changing an integer field's definition from "gross amount" to "net amount" can pass compatibility checks while breaking business reports.

## 12. Defining Breaking Changes by Consumer Behavior, Not Intuition

A change is **breaking** for a specific set of consumers if a valid consumer using the prior contract can no longer achieve its committed outcome after the change, without an appropriate conversion rule or migration window.

Breaking changes appear in three ways:

### 12.1. Explicit Structural Breaks

- Removing a required field from a response.
- Changing a JSON array into an object.
- Dropping a gRPC method or incompatibly changing its signature.
- Reusing a Protobuf tag with a different meaning.
- Renaming an event/topic without supporting old consumers.

This category is usually easy for schema diffs or contract tests to catch.

### 12.2. Semantic Breaks Without Parser Failures

- `amount` remains a number but switches from minor units to major units.
- `OrderConfirmed` previously meant stock was reserved; now it means the request was merely received.
- `isActive=true` previously granted usage; now it only means the account exists.
- `expiresAt` shifts from UTC timestamp to local time without a timezone indicator.
- Reordering or changing precedence among business rules while keeping the endpoint intact.

This category is dangerous because responses may still return `200`, type-only tests still pass, and corruption surfaces downstream in data or actions.

### 12.3. Operational Breaks

- Dropping a rate limit from 2,000 to 100 requests/minute unannounced.
- Requiring a new token/scope that old clients cannot obtain.
- Lowering server timeouts so previously completing jobs always fail.
- Disabling retries or changing idempotency key semantics.
- Shortening event retention so slow consumers cannot replay in time.

These are also contract changes if those behaviors were committed or essential for valid consumers to operate.

## 13. Expand → Migrate → Contract: Avoiding Version Lock-In

A common evolution pattern is **expand → migrate → contract**. Instead of changing the contract across the entire system at once, first expand to accept both old and new, migrate consumers, and only then remove the old form.

### 13.1. Step 1 — Expand: Let the New Version Coexist

Suppose Payment API needs to move from `amount` to `amountMinor`:

- The new server accepts both old and new requests for a period.
- Conversion rules are defined by the domain owner; never blindly multiply by `100` for every currency.
- Responses may include both fields during transition, ensuring they never contradict each other.
- OpenAPI or schemas are updated with the new field, deprecation notices, and semantic descriptions.
- Old consumers can continue using the prior contract.

If accurate conversion is impossible, **do not fake compatibility**. You may need `/v2` with a distinct contract, or a temporary adapter service.

### 13.2. Step 2 — Migrate: Transition Consumers Incrementally

- Upgrade SDKs/clients, workers, or consumers to understand both old and new.
- Deploy consumers able to read new data **before** producers start emitting incompatible new formats.
- Track traffic per version, requests missing new fields, and parse errors.
- For retained messages, upgrade consumers to read historical events before triggering replays.
- Test rolling updates and canaries, not just all-new-version setups.

### 13.3. Step 3 — Contract: Remove Old Behavior Under Control

- Remove old fields/endpoints/topics only once relevant consumers have stopped using them or the announced support window has elapsed.
- For mobile apps or external partners hard to force-upgrade, v1 may need longer maintenance.
- For event stores with long-term replay, stopping emitting v1 **does not mean** you can delete the v1 decoder.
- Gather telemetry before disabling and maintain a rollback plan if dependent consumers surface.

Not every change needs a complex three-phase rollout; a simple optional field can be straightforward. Yet for true breaking changes, this safety framework avoids requiring "deploy everything at once."

## 14. Rollout Order Differs for Requests and Responses

Suppose Server `S` and Client `C` are both upgrading from v1 to v2.

### 14.1. Request Changes

If a new client sends an additional field unknown to the old server, **upgrading the server first** is usually right. The new server accepts both old and new requests; only afterward do clients enable sending the new field.

However, if the old server ignores unknown fields and the field is unimportant, a new client might run without syntax errors yet misread whether the server acted on it. Never equate "ignores unknown field" with proof the new feature executed.

### 14.2. Response Changes

If a new server sends a new enum value, **upgrade clients to understand the new state before** the server starts emitting it. A new server can gate the feature behind a feature flag until consumers are ready.

An endpoint changing both request and response may require a multi-step rollout:

    S_v1 + C_v1
       |
       | Deploy server supporting both old/new contracts
       v
    S_compatible + C_v1
       |
       | Deploy clients capable of reading both response styles
       v
    S_compatible + C_compatible
       |
       | Enable producer/server to emit new style
       v
    S_v2 + C_compatible
       |
       | When conditions are met, drop old support
       v
    S_v2 + C_v2

This is a conceptual diagram, not the sole mandatory sequence. Some changes cannot use dual formats or have security requirements disallowing old behavior; those require parallel versions, adapters, or different transition plans.

## 15. Enum Changes: A Commonly Underestimated Example

Consider order statuses:

    CREATED
    CONFIRMED
    CANCELLED

The producer adds:

    REQUIRES_MANUAL_REVIEW

An old consumer has this logic:

    switch (status) {
      case "CREATED": ...
      case "CONFIRMED": releaseToWarehouse();
      case "CANCELLED": ...
      default: throw new Error("Unknown status");
    }

Receiving the new status throws an error. If another client had replaced `default` with `releaseToWarehouse()`, the system could ship goods improperly. Handling unknown enums is therefore not just fixing a parser. **The fallback must be semantically safe.**

For read views, displaying "Processing" and retaining existing data may suffice if the contract allows. For spending money or shipping goods, you may need to pause decisions and query the authoritative state. Define unknown branches in contracts and tests.

## 16. `null`, Optional, Default, and "No Data" Are Different

Suppose a `PaymentAuthorized` v1 event lacks `capturedAt`; v2 adds this field.

Different values carry different meanings:

- Field **absent**: old version did not know about this info or producer did not publish it.
- Field `null`: producer explicitly provided no value / value does not exist, depending on contract.
- Field `""`: empty string, potentially invalid data.
- Field with timestamp: an event occurred at that instant.
- Field defaulted by decoder: not necessarily a business fact.

Consumers must not deduce that an old event missing `capturedAt` means "never captured." The old event simply did not record it. For historical calculations, use an `UNKNOWN` state, schema upcasters, verified data migrations, or reconciliation. **Never fabricate historical values from current data.**

The same applies to money: if `discountMinor` was never sent, defaulting to `0` is valid only if the contract truly guarantees "absent means no discount"; otherwise `0` distorts reports.

## 17. Versioning: Not Every Breaking Change Needs a URL Change

Common strategies:

| Strategy | When It May Fit | Cost |
| --- | --- | --- |
| Compatible evolution within same endpoint | Adding optional fields, non-breaking improvements | Requires consumer and semantic verification |
| API path `/v1`, `/v2` | Two genuinely different contracts needing parallel operation | Operating two versions, deprecation |
| Header/media type versioning | Need to keep resource URI, select representation | More complex gateway/client/tooling |
| RPC method/package v2 | Incompatible Protobuf interface changes | Maintaining namespaces and mappings |
| New topic/event type | Major business meaning or schema changes | Consumer migration, dual publication |
| Adapter/anti-corruption layer | Isolating legacy systems/partners | Translation and maintenance cost |

**Changing `/v1` to `/v2` does not automatically make a system compatible.** It merely creates a new contract surface; you must still decide who uses v1, when v1 stops, how data moves between versions, and how un-upgradable clients are handled.

Conversely, bumping `info.version` in OpenAPI from `1.2` to `1.3` is not necessarily a breaking change. Documentation versions, service build versions, and API major versions should be managed separately.

## 18. Migrating Event Schemas Differs from Migrating HTTP APIs

HTTP responses are short-lived and clients generally call the live server. Events can be retained long term and consumed late, creating three forms of coexistence:

1. **Old and new producers emitting simultaneously** during rolling deployments.
2. **Old and new consumers running together** or using separate consumer groups/partitions.
3. **Old records remaining in the broker or event store** and replayed later.

A v1 → v2 event plan can include:

- Defining v2 with clear schema and semantics.
- New consumers understanding both v1 and v2; handling missing fields on old events via optionals/upcasters without inventing meaning.
- Producers emitting v2 only once authorized consumers can read v2.
- If dual-publishing v1 and v2, designing correlation and deduplication so the same business fact is not counted twice.
- When stopping v1 emission, keeping the v1 decoder as long as the event store can replay v1.
- Monitoring consumer lag, schema errors, DLQs, and replay success rates.

**Dual-publishing requires controlling side effects.** If a consumer accidentally subscribes to both topics and treats v1/v2 as independent business events, it may double-count revenue or send two emails. Event identity/business idempotency must reflect the single underlying fact, not just each emitted record's technical ID.

## 19. Designing Contract Tests Around a Version Matrix

A test suite running only `C_v2` against `S_v2` misses upgrade-window failures. Model the combinations that can actually occur.

| Client/Consumer | Server/Producer | Test Objective |
| --- | --- | --- |
| v1 | v1 | Currently committed baseline behavior |
| v1 | v2 | New server still serves old clients; new producer does not break old consumers |
| v2 | v1 | New clients fall back cleanly against old server; new consumers read old events |
| v2 | v2 | New features work properly |
| v2 | Historical v1 events | Replay and projection rebuild work when new fields are absent |

Not every system needs all four runtime pairs simultaneously. A specific upgrade direction may be enforced while blocking unsupported combinations. What matters is **documenting what is supported and testing according to the rollout plan**, rather than assuming different versions always interoperate.

### 19.1. Schema Diffs and Static Checks

- OpenAPI: check changes to paths/methods, required request fields, response fields, status codes, and security schemes.
- Protobuf: check field numbers, reserved fields, wire types, enums, and service methods.
- JSON Schema/Avro/events: check types, defaults, required properties, unknown-field policies, and compatibility against supported schemas.
- Define deprecation and versioning per system conventions.

Automated checks catch structural breaking changes, though they cannot fully grasp business meaning.

### 19.2. Provider and Consumer Contract Tests

Providers must prove real implementations honor published contracts. Consumers can record their specific expectations: which statuses are valid, which fields are used, and how errors are handled.

For instance, consumer `InvoiceService` relies on amount and `currency` from `PaymentCaptured`. Contract tests must catch if the producer drops `currency`, changes monetary units, or emits `PaymentAuthorized` instead of `PaymentCaptured`. Unit changes require behavioral/fixture tests because schema type checks see no difference.

### 19.3. Integration Tests Under Mixed-Version Rollouts

- New server receives requests from old client.
- New client receives responses missing new fields while old server still runs.
- Old consumer receives events from new producer.
- New consumer replays v1 events.
- Protobuf binary and JSON mapping verified over real transport paths.
- Enum changes, `null`/absent fields, and error codes behave safely.
- Retries, redelivery, and idempotency do not produce duplicate side effects.
- Canaries encounter both dependency versions during rolling deployments.

Not every test needs to be a massive end-to-end suite; combine schema checks, component tests, consumer contract tests, and targeted integration tests to cover distinct risks.

## 20. Practical Problem: Moving from Decimal Money to Minor Units

A system has Ordering, Pricing, Payment, and Reporting. The v1 contract uses:

```json
{"orderId":"ord-52","amount":99.95,"currency":"USD"}
```

The team wants to migrate to:

```json
{"orderId":"ord-52","amountMinor":9995,"currency":"USD"}
```

### 20.1. Why Is a Direct Swap a Breaking Change?

- Client v1 still sends `amount`, while server v2 requires `amountMinor`.
- Client v2 might send `amountMinor` to server v1, which does not understand the field.
- Reporting reads `amount`, which disappears in new events.
- Reusing the name `amount` while changing units won't trip parsers, yet amounts become off by 100x.
- With currencies having different decimal places, you cannot apply a blanket multiply-by-100 rule to every `currency`.
- Historical events lack `amountMinor`; new consumers must know how to read old versions and calculate accurately from snapshots.

### 20.2. Suggested Migration Path

**Expand phase:** Provider accepts old and new contracts under unambiguous rules; add `amountMinor` with explicit units and disallow conflicting values in the same request.

**Consumer phase:** Upgrade Reporting to read v1 and v2 events, Payment to accept both request shapes if allowed, and mapping layers converting contracts into internal domain money types.

**Producer phase:** Upgrade Ordering/Pricing to emit new data; if dual responses are needed, define one single computation source so the two fields never diverge.

**Contract/retirement phase:** Check telemetry, partner agreements, scheduled jobs, event retention, and un-upgraded clients before removing `amount`.

**Case to consider:** If old `amount` was stored in floating-point and already suffered precision loss, a simple formula cannot necessarily recover exact original values. Reconciling stored data under a domain-owner-approved policy may be required.

## 21. Observing Compatibility in Production

Metrics answering "is it safe to retire v1?" include:

- Request share by API version, route, and permitted client identifier.
- Share of requests still using old fields or omitting new fields.
- Responses containing new enum/status values and corresponding client errors.
- Deserialization/decoding errors by schema version on consumers.
- Consumer lag, retries, DLQs, poison messages, and replay errors.
- Volume of v1/v2 events emitted during rollout; consumers still requiring old decoders.
- `4xx`/`5xx` rates caused by validation, auth, or version incompatibility.
- Business mismatches: falsely rejected orders, duplicate transactions, wrong amounts, skewed reports.
- Offline/legacy clients not directly measurable; require support policies beyond live telemetry.

For external APIs, not every partner surfaces version metrics or upgrades on your schedule. Retiring v1 should rest on support contracts and notification commitments, not merely "no requests in the last 7 days."

During canaries, monitor both technical errors and business behavior: rising `200 OK` counts do not prove money, inventory, or business states are right.

## 22. Checklist Before Approving a Change

### Identify Boundaries

- Who owns the contract? Who is producer/provider and who is consumer?
- Are we changing HTTP requests, HTTP responses, RPC messages, events, or operational behavior?
- Are there mobile clients, batch jobs, partners, or historical events that cannot upgrade simultaneously?
- Is the changing field a business value, metadata, or internal detail?
- Are there invariants on money, permissions, state, or ordering to protect?

### Check Compatibility Directions

- Can old clients send requests to the new server?
- Can new clients talk to the old server during rolling deployments?
- Can old clients read the new response?
- Can old consumers process the new event?
- Can new consumers decode old events and replay history?
- How are unknown fields, enums, `null`, defaults, and missing fields handled?

### Decide the Transition Plan

- Can the contract be expanded before forcing consumers to change?
- Is a new endpoint, RPC method, topic, or schema version needed?
- If dual-writing/dual-publishing, is there a risk of processing the same business fact twice?
- When is the old version retired, based on what evidence and policy?
- If the server rolls back after new clients deploy, do new clients keep working?
- Is there a test suite covering critical version pairs and business fixtures?

A change lacking answers to these core questions does not qualify as non-breaking merely because a serialization library says it is compatible.

## 23. Case Exercises: Classify and Propose a Migration Path

Consider a system with Catalog, Ordering, Payment, and Notification.

**Scenario 1.** Catalog adds `thumbnailUrl` to a JSON response, yet an old mobile app rejects unknown properties. Is this a breaking change? How can the client or response policy adapt while the old app has not upgraded?

**Scenario 2.** Ordering adds a required `deliveryWindow` to the order-creation request. The new server deploys before clients. What problems do old clients encounter? Can a new contract or sensible business default be used?

**Scenario 3.** Payment changes the meaning of `AUTHORIZED` to "funds captured." Generated Protobuf code and the schema registry report no errors. Why is this still a breaking change?

**Scenario 4.** A producer adds enum value `REQUIRES_ACTION`, and an old consumer maps any unknown value to `SUCCESS`. What consequences could occur, and how should a safe business fallback be defined?

**Scenario 5.** Event `OrderConfirmed` v2 adds `confirmedTotalMinor`, while the system retains v1 data replayed at every month-end. May consumer v2 default the total amount to `0` when the field is missing? What options exist?

**Scenario 6.** A gRPC team removes field tag `6` and immediately reuses tag `6` for a different field of the same wire type. Why is this still dangerous? What role does `reserved` play?

**Scenario 7.** An API previously returned `200` after completion and now returns `202` after merely queuing. How must clients update their understanding of success?

**Scenario 8.** A producer dual-publishes v1/v2 events to two topics, and a consumer subscribes to both. What mechanism prevents generating two invoices for the same transaction?

**Scenario 9.** A team wants to shut off `/v1` because dashboards show zero requests for a month. However, a partner running quarterly batches still holds usage rights. Which data and commitments must be checked before shutting down?

**Scenario 10.** A ticket describes a change as "backward compatible." Rewrite it as concrete verifiable statements specifying writer, reader, versions, and expected behavior.

### Directional Answers

For each scenario, first identify **who reads data created by whom**. Next check structure, meaning, and behavior; only then pick a rollout order. If old consumers cannot understand new data, upgrade consumers first, withhold emitting the new shape on the producer, or provide a separate version. If new consumers cannot read old data, retain old decoders/fallbacks or perform verified historical data migration.

## 24. Misconceptions to Avoid

1. **"Adding a field is always non-breaking."** False if clients parse strictly, the new field alters meaning, or producer/client deploy in the wrong order.
2. **"Keeping the type unchanged means compatible."** False if currency units, statuses, timezones, or business invariants change.
3. **"Having v2 solves everything."** New versions still require supporting old consumers, migrations, telemetry, and deprecation.
4. **"Protobuf guarantees all compatibility automatically."** It supports wire evolution rules; source, JSON mapping, semantic, and RPC behavior still need verification.
5. **"Schema registry PASS means business logic is right."** Registries do not know whether money was captured or merely authorized.
6. **"New consumers only need to read new events."** Replays, lag, or rolling deployments can force reading historical events.
7. **"Old clients read the new field, so the new feature works."** Ignoring an unknown field does not mean an old server understood a new requirement.
8. **"You can change an event type simply by renaming."** Two names may reflect two different facts; changing meaning changes the contract.
9. **"All clients will upgrade in one deploy."** Mobile apps, partners, batch jobs, and rolling updates usually forbid that assumption.
10. **"Adding a default of 0 to pass validation is enough."** A technically valid value can represent a false business fact.
11. **"Rollback just means putting the old server back up."** New clients or newly written data may be incompatible with the rolled-back server.
12. **"Breaking only means deleting an endpoint/field."** Behavioral bugs, security policies, status codes, and delivery semantics can also break consumers.

## 25. Practical Summary

- **Backward compatibility** from a data perspective: new readers can read data created by old writers.
- **Forward compatibility** from a data perspective: old readers can read data created by new writers.
- For request–response, always spell out **old client/new server**, **new client/old server**, **new server/old client**, and **old server/new client** pairs; avoid vague backward/forward labels.
- A change can pass schema checks yet be **semantically incompatible**; this is a major risk for money, state, permissions, and timing.
- HTTP APIs, Protobuf/gRPC, and event streams each have distinct nuances: unknown fields, tags, enums, status codes, event replays, and consumer lag.
- **Expand → migrate → contract** upgrades versions incrementally without lockstep deployments.
- Tests must cover **multiple coexisting versions**, historical data, and business behavior—not only new code talking to new code.
- Retiring an old version requires usage evidence, support commitments, and recovery plans—never guess from silent logs.

In microservices, contract compatibility is not simply "no deserialization errors." It is the ability for parties to evolve at different times while preserving **meaning, correctness, and operational expectations**. Clear contract design, bounded public surfaces, and phased rollouts are the foundation of true service independence.
