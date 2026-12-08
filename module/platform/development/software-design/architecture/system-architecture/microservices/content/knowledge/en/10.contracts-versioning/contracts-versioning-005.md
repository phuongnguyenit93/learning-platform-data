# Evolving Data Fields, Enums, and Operation Semantics

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Contracts and Versioning  
> **Focus:** Safely evolving API and message contracts when clients, providers, and services do not upgrade at the same time.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why a **contract** is not just endpoint names and JSON schemas, but also includes field meanings, enum values, validation rules, error codes, and operation effects.
- Distinguish **backward compatibility**, **forward compatibility**, **wire/schema compatibility**, and **behavioral/semantic compatibility** in a microservices system.
- Assess risks when adding, removing, renaming, changing types, changing meanings, or changing requiredness of a field in requests, responses, or events.
- Handle enums with new values without silently turning an unknown state into a dangerous business state.
- Design the evolution of HTTP operation or message command semantics, including idempotency, errors, preconditions, transitions, and side effects.
- Execute an **expand → migrate → contract** path with observability, contract testing, mixed-version testing, and rollback plans.
- Write straightforward examples using JSON/OpenAPI, Java/Spring Boot, and scenarios requiring data exchange across multiple versions.

## 2. The Problem: A Service Changes Before All Consumers Update

Suppose Order Service publishes an API:

~~~http
GET /v1/orders/ord-1001 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "id": "ord-1001",
  "status": "PENDING",
  "totalAmount": 340000
}
~~~

There are at least three consumers:

- Web frontend displaying the order.
- Mobile app that may stay on an older version for weeks because users have not upgraded.
- Fulfillment Service reading order status to decide whether to create a packing task.

The Order team wants to make changes:

1. Add a **currency** field.
2. Split **totalAmount** into **amountMinorUnits**.
3. Add order status **AWAITING_PAYMENT_REVIEW**.
4. Change the meaning of **CONFIRMED** from "paid" to "order request received."
5. Change the order-creation endpoint to return **202 Accepted** instead of **201 Created** with a confirmed order.

These changes **are not equivalent**. Adding a field is typically easier to keep compatible if consumers ignore unknown fields. Renaming or changing data types can prevent consumers from decoding. Adding an enum can crash a Java client if a `switch` does not handle the new value. Changing the meaning of `CONFIRMED` is even more dangerous: the JSON schema stays unchanged, yet Fulfillment might ship goods before conditions are met.

**Foundational principle:** compatibility is determined by **the behavior of the new provider with old consumers and the old provider with new consumers**, not merely by whether an OpenAPI file still compiles.

### 2.1. Why Does This Stand Out in Microservices?

Teams can deploy services independently, yet at any moment:

~~~text
                Versions Coexisting Simultaneously

Web v5  -------+
Mobile v2 -----+---> Order API v3
Mobile v4 -----+
Fulfillment v7-+

Order v2 event ------> Consumer v5 processing old backlog
Order v3 event ------> Consumer v6 in another partition
~~~

An upgraded provider does not guarantee all consumers, workers, and queued broker events have upgraded. In practice, there can be:

- Rolling deployments: multiple versions running simultaneously for minutes or longer.
- Mobile apps and partner clients upgrading outside direct control.
- Consumers reading events stored days earlier.
- Caches/CDNs holding old responses.
- Blue–green or canary deployments routing traffic to different versions.
- Services receiving changes on separate release schedules.

Contracts must therefore tolerate a **mixed-version window** and declare clearly when a change is truly breaking.

## 3. Contracts Consist of Multiple Layers

An API/event contract can be broken into layers:

| Layer | Example | What Must Stay Stable or Have Changes Announced |
| --- | --- | --- |
| **Transport** | HTTP, HTTPS, Kafka, gRPC | Connection type, content type, timeouts, message delivery |
| **Shape/schema** | Field names, types, requiredness, enums | Allowed payloads and how consumers decode them |
| **Validation** | `quantity > 0`, bounded amounts, valid date strings | Conditions under which requests are accepted |
| **Semantics** | What `CONFIRMED` means; which unit `totalAmount` uses | Business meaning, not just syntax |
| **Operation** | Does `POST` create an order or only enqueue work? | Preconditions, side effects, idempotency, outcomes |
| **Error** | `400`, `409`, `422`, `429`; business error codes | How callers classify and recover |
| **Temporal** | When events appear, finality of outcomes | Ordering, latency, timeouts, eventual consistency |
| **Security** | Scopes, resource permissions, sensitive fields | Who may access; whether changes tighten/relax permissions |
| **Operational** | Rate limits, pagination, field sizes, retention | Whether consumers must adjust traffic or query patterns |

**Schema-compatible** means the format can be accepted/read under a given ruleset; **semantically compatible** requires that the meaning and behavior consumers rely on remain intact. A change can pass schema checks yet violate business logic.

### 3.1. Two Directions of Compatibility

- **Backward compatibility:** old consumers continue working properly with data/behavior from the new provider within the promised contract scope.
- **Forward compatibility:** new consumers continue working properly when encountering data/behavior from the old provider, such as during rollouts or backlog reads.

Terminology is sometimes defined by reader/writer schema direction in specific serialization platforms. In practical discussions, always state **who is writer/provider, who is reader/consumer, and which versions interact** to avoid confusion.

~~~text
                  Provider v1     Provider v2
Consumer v1       Baseline         Backward-compat concern
Consumer v2       Forward concern  New baseline
~~~

Not every system needs all four combinations operating. However, any combination possible under the deployment schedule must be contract-tested.

### 3.2. Tolerant Readers Have Limits

Many JSON consumers are designed to **ignore unknown fields**. This makes adding fields to responses less breaking. Still, do not turn "tolerant reader" into swallowing every error:

- Ignoring harmless extra fields is usually acceptable.
- Ignoring a field required by the task for safety can cause business errors.
- Mapping an unknown enum to `UNKNOWN` requires proper handling, never defaulting to `SUCCEEDED`.
- Never coerce wrong types or currencies into an arbitrary default.

A safe consumer must be **selectively tolerant** and fail clearly when semantics cannot be preserved.

## 4. Classifying Data Field Changes

### 4.1. Adding a Field to a Response

Provider v1:

~~~json
{
  "id": "ord-1001",
  "totalAmount": 340000
}
~~~

Provider v2:

~~~json
{
  "id": "ord-1001",
  "totalAmount": 340000,
  "currency": "VND"
}
~~~

This change **can** be compatible with old consumers if:

- Consumers can ignore unknown fields.
- No strict schema check rejects unlisted properties.
- The added field does not alter the meaning of existing fields.
- Payload size or security requirements do not cause unintended impact.

Never claim "adding a field is always backward-compatible," because consumers may use strict DTOs/deserializers, schema validators, or payload-wide signatures/canonicalization.

### 4.2. Adding a Field to a Request

Suppose v1 creates an order via:

~~~json
{
  "productId": "book-01",
  "quantity": 2
}
~~~

V2 adds:

~~~json
{
  "productId": "book-01",
  "quantity": 2,
  "couponCode": "FALLSALE"
}
~~~

The new field should be **optional while old consumers exist**. If v2 requires `couponCode` on every request, previously valid v1 clients get rejected. To make a new field required, you need an upgrade path, a safe default, or a new API version with a clear contract.

Nullable/optional fields do not necessarily share identical meaning across systems. For instance, omitting `couponCode` may mean no coupon applied, whereas `couponCode = null` may mean remove the coupon. Document this clearly.

### 4.3. Missing, `null`, Empty Values, and Defaults

Consider four requests:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

~~~json
{"nickname": "Lan"}
~~~

They can carry four distinct meanings:

| Form | Possible Interpretation | Risk When Changed |
| --- | --- | --- |
| Field absent | Do not update or use contract default | New provider changes default, altering old client behavior |
| Field = `null` | Clear value or indicate "unknown," per contract | Decoded as missing, losing intent |
| Field = empty string | Valid empty value or rejected by validation | Provider tightens constraints, breaking old requests |
| Field has value | Update to value | Changing format/range breaks consumer compatibility |

In **PATCH**, the distinction between missing and `null` is especially critical: depending on the patch format, missing means leave unchanged while `null` may clear the field. However, JSON Patch and JSON Merge Patch have different semantics; do not apply one rule to every `PATCH`. Contracts must specify format and transformation semantics.

### 4.4. Renaming a Field: Do Not Remove Immediately

Renaming `totalAmount` to `amountMinorUnits` should not be deployed by removing the old field on the provider before consumers upgrade.

Illustrative path:

~~~text
v1:
  totalAmount

Expand phase:
  totalAmount
  amountMinorUnits

Migrate phase:
  new clients read amountMinorUnits;
  old clients still read totalAmount

Contract phase:
  after confirming no consumers still need totalAmount,
  remove this field per deprecation/version policy.
~~~

While both fields coexist:

- Designate **one source of truth** to compute both representations so they never drift apart.
- If a client sends both fields, define precedence rules or reject conflicting inputs.
- Monitor usage to know when support can be retired.
- Never assume "all clients are updated" just because the main repository bumped versions.

If the new field also changes units or meaning, document that fully rather than calling it just a rename.

### 4.5. Changing Data Types

| Change | Risk |
| --- | --- |
| `number` → `string` | Consumers using numeric DTOs may fail deserialization |
| `integer` → `decimal` | Precision loss, calculation errors, or different serialization |
| `scalar` → `array` | Consumers expecting a single value break |
| `string` → `object` | Old clients do not understand the new structure |
| `date string` → `timestamp number` | Changes units, timezone, precision |
| `enum string` → `integer` | Wrong mapping, causing dangerous state transitions |
| `int32` → `int64` | JS/DB/serializer clients may hit limits and precision differences |

Example total amount:

~~~json
{"totalAmount": 340000}
~~~

If the old value implicitly meant "whole VND units," a new provider cannot silently switch it to "minor units of any currency" without publishing the rule. For currencies with differing decimal places, users may see wrong prices even though JSON still contains a number.

A safer direction:

~~~json
{
  "price": {
    "amountMinorUnits": "340000",
    "currency": "VND"
  }
}
~~~

Using strings for large integers can preserve precision across languages, though **this is an illustrative contract**; systems may use integers or decimals depending on bounds and chosen standards. Units, rounding, currency, and range must be documented in writing.

### 4.6. Adding Validation Constraints Can Also Break Compatibility

A field that previously allowed `quantity = 0` but forbids it in v2 will reject old clients' requests even though the schema still states `integer`. Changing regexes, min/max lengths, currency units, timezones, defaults, or uniqueness rules also changes the contract.

**Approach:** analyze current consumer usage, announce deprecation, observe traffic matching the old pattern, and transition incrementally. If the new rule is a mandatory safety requirement, coordinate and communicate clearly since a breaking change may be unavoidable.

## 5. Enums Are Business State Interfaces, Not Just Lists of Constants

Suppose the Payment API publishes:

~~~json
{
  "paymentId": "pay-91",
  "status": "PENDING"
}
~~~

Initial values: `PENDING`, `SUCCEEDED`, `FAILED`.

Later Payment adds `REQUIRES_ACTION` to describe cases where the user must complete 3-D Secure or another verification step.

An old client has logic:

~~~java
switch (status) {
    case PENDING -> showWaiting();
    case SUCCEEDED -> showSuccess();
    case FAILED -> showFailure();
}
~~~

If `status` deserializes directly into a Java enum that disallows unknown values, deserialization may throw an exception before reaching `switch`. If a client has a `default` branch treating unknown as `FAILED`, users may be shown failure even when the transaction can still complete.

### 5.1. Open Enums vs. Closed Enums

**Closed enum:** the contract guarantees a bounded list and value changes require explicit versioning/coordination. Used when values strictly drive sensitive logic and no safe unknown handling exists.

**Open/extensible enum:** consumers are required to accept future values, maintain an unknown branch, and handle them per business-preserving rules.

You cannot arbitrarily add enum values while expecting all old clients to act correctly if a new value alters a business decision clients cannot predict.

### 5.2. Safe Behavior Upon Encountering Unknown Enums

| Scenario | Safer Strategy |
| --- | --- |
| Unrecognized payment status | Display "Verifying" or report unsupported; do not conclude funds were/weren't collected |
| New fulfillment status | Do not release goods without evidence of met conditions |
| Non-critical notification type | May ignore per contract and log telemetry |
| New access permission value | Deny by default when scope/permission is unknown |
| New fee type affecting totals | Never assume fee is `0`; reject or require upgrade |
| Low-sensitivity UI status | Display fallback label if no business rules are violated |

**Unknown does not mean Failed, Pending, Allowed, or Success.** Fallback semantics must be defined per domain. Usually it is best to store the **raw value** for observability and later handling.

### 5.3. Java/Jackson: Handling New Enums

One way using an explicit fallback:

~~~java
public enum PaymentStatus {
    PENDING,
    REQUIRES_ACTION,
    SUCCEEDED,
    FAILED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

Configure Jackson used by the application to read unknown enum values as the default value:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
    .build();
~~~

**Caution:** this example shows a possible mechanism, not that adding `UNKNOWN` solves everything. If `UNKNOWN` is used to decide shipping or refunds, business branches still need strict control. Depending on your framework and `ObjectMapper` configuration, verify with a test request using a new value.

Another approach keeps raw status as a `String` and maps it to a domain model having an `Unknown(rawValue)` variant, preserving the original value. This suits consumers needing to log or categorize out-of-list enums.

### 5.4. Never Silently Change the Meaning of an Old Enum

Suppose `CONFIRMED` previously meant "order confirmed after payment." Changing it to "order just received" leaves old Fulfillment consumers treating `CONFIRMED` as eligible for shipping.

This is a **breaking semantic change** even though the string `CONFIRMED` and schema remain unchanged. Safer options include:

- Keep the old value's semantics unchanged.
- Publish a new status such as `ACCEPTED` or `PAYMENT_PENDING`.
- Transition cleanly to `CONFIRMED` only when old business conditions hold, or
- Release a new contract/version if old semantics cannot be preserved.

Do not reuse the same event/status name to report two distinct business events.

### 5.5. Never Reuse Retired Enum Values

A retired enum like `REFUNDED` must not be reused for a completely different meaning just to "save names." Consumers may hold historical records in databases, caches, or backlogs and decode them under the old meaning. The same applies to numeric enums: **never reuse old numeric identifiers for new meanings**.

## 6. Evolving Operation Semantics: The Most Dangerous Changes Often Lie Outside JSON

### 6.1. Does `create` Return an Immediate Outcome or an Async Job?

Contract v1:

~~~http
POST /v1/orders
Content-Type: application/json

{"cartId": "cart-88"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-1001
Content-Type: application/json

{"orderId": "ord-1001", "status": "CONFIRMED"}
~~~

If contract v1 promises `CONFIRMED` means all defined order conditions are complete, clients can immediately trigger label printing or customer confirmation. Changing the provider to return:

~~~http
HTTP/1.1 202 Accepted
Location: /v2/order-operations/op-99

{"operationId": "op-99", "status": "PROCESSING"}
~~~

changes **completion timing and response semantics**. Even if clients parse the new JSON, behavior is incompatible.

A proper migration provides a new contract or compatibility layer for old clients, explicitly defining request acceptance, in-progress states, polling endpoints, final outcomes, and business deadlines.

### 6.2. `GET`, `POST`, `PUT`, `PATCH`, and Idempotency

| Operation | Expected Semantics | Change Requiring Caution |
| --- | --- | --- |
| `GET` | Retrieve resource representation without business side effects per safe HTTP semantics | Putting charge or order-confirm commands inside `GET` |
| `POST` | Process action/create resource per contract; not inherently idempotent | Starting automatic retries without an operation key |
| `PUT` | Replace or set resource state to published representation; idempotent semantics | Changing from "set quantity = 2" to "increment quantity by 2" |
| `PATCH` | Apply partial change per media type/contract; may or may not be idempotent | Switching JSON Patch to JSON Merge Patch unannounced |
| `DELETE` | Request resource deletion/cancellation per contract, usually idempotent on desired end state | Changing from canceling draft to refunding/voiding transaction without separate definition |

HTTP methods convey part of semantics, yet **business rules, end states, and side effects** must still be defined by the contract. A `PUT` can be implemented wrongly, and a `POST` can be idempotent with proper idempotency mechanisms.

### 6.3. Example: Silently Changing Quantity Increment Semantics

V1:

~~~http
PUT /v1/carts/cart-7/items/book-01

{"quantity": 2}
~~~

Means **set line-item quantity to 2**.

If v2 silently changes the same endpoint to **add 2 more copies**, a retry after timeout unintentionally inflates quantity. JSON is unchanged, route is unchanged, yet operation semantics are broken. Create a distinct operation like `AddItemQuantity` or preserve the old contract and introduce a new version.

### 6.4. Preconditions and Valid State Transitions

Suppose `CancelOrder` initially only accepted `PENDING` orders. If the provider expands it to automatically refund `PAID` orders, behavior can impact real money, SLAs, audits, and UX. Even if many clients welcome the feature, this side-effect change must be documented explicitly.

A command contract should describe:

- Which states permit invocation.
- Caller permissions and business owner authority.
- What is durably persisted and when commit occurs.
- Primary and secondary side effects: reservations, payments, emails, events.
- Outcome when requests repeat or arrive late.
- Timeout/retry policies and how to look up uncertain outcomes.
- Possible business error codes.
- Finality of states and valid transitions.

### 6.5. Idempotency Is Semantic, Not Just a Header

~~~http
POST /v1/payments
Idempotency-Key: order-1001-payment-v1
Content-Type: application/json

{
  "orderId": "ord-1001",
  "amountMinorUnits": "340000",
  "currency": "VND"
}
~~~

The provider must define key scope, TTL, concurrent duplicate request handling, differing payloads with the same key, and behavior while the first attempt is still `PROCESSING`.

If retrying with the same key previously returned the same transaction, changing the implementation so each call creates a new payment attempt is a severe semantic breaking change despite unchanged routes and schemas.

When a client times out, it **cannot be sure the provider did not perform the side effect**. Never send a new `POST` with a new key unless business conditions have been verified.

## 7. Changing Error Contracts and HTTP Statuses

Error codes are not just for displaying toasts; many consumers branch on them to decide whether to retry, fix inputs, or terminate workflows.

Example response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stock-conflict",
  "title": "Cannot reserve stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "detail": "Requested quantity is unavailable"
}
~~~

This is an illustrative structure with an extension `code` field inspired by Problem Details; not all APIs share the exact format. Contracts must clarify:

- Are **machine-readable codes** stable?
- What do HTTP statuses mean; is retry appropriate?
- Which errors stem from input, permissions, conflicts, rate limits, or dependencies?
- How should consumers handle unrecognized codes?
- Can error details be masked for security?

### 7.1. Changes That Easily Break Consumers

- Renaming `INSUFFICIENT_STOCK` to `OUT_OF_STOCK` without an alias or version.
- Turning a `400` validation error into `500`; old clients will retry inappropriately.
- Adding `429` without clients respecting `Retry-After`, continuing to generate load.
- Returning `200` with an error payload for operations that previously returned `4xx`; monitoring and retry logic break.
- Replacing "unauthorized" with "resource not found" may make sense for security policy, yet requires reviewing consumers and observability contracts.

Do not promise every status/code stays fixed forever; instead define **error categories**, deprecation notices, unknown handling, and versioning strategies.

### 7.2. Adding New Error Values Resembles Adding Enums

If error codes are modeled as closed enums in an SDK, adding a new code can break deserialization. SDKs should include an unknown branch, preserve the raw code, and pick a safe behavior. For sensitive operations, an unknown code should not be treated as a transient error to retry indefinitely.

## 8. Compatibility Differs Across Responses, Requests, and Events

### 8.1. Adding Fields to Responses

Usually only requires old consumers to ignore extra fields, **if** the contract allows extensions. Still, adding large image/file fields or sensitive data can impact performance/security.

### 8.2. Adding Fields to Requests

The new provider must continue accepting old requests for backward compatibility. New fields cannot become required immediately without defaults or valid migration.

Conversely, if a new client sends a field an old provider does not understand, verify whether the old provider **ignores the field** or **rejects the request**. Never treat both behaviors as equivalent: ignoring an important field like `discountPolicy` can produce wrong monetary totals.

### 8.3. Adding Fields to Events

Example `OrderPlaced` v1 event:

~~~json
{
  "eventId": "evt-1",
  "eventType": "OrderPlaced",
  "orderId": "ord-1001",
  "occurredAt": "2026-01-01T10:00:00Z"
}
~~~

V2 adds:

~~~json
{
  "eventId": "evt-1",
  "eventType": "OrderPlaced",
  "orderId": "ord-1001",
  "occurredAt": "2026-01-01T10:00:00Z",
  "orderTotal": {
    "amountMinorUnits": "340000",
    "currency": "VND"
  }
}
~~~

Old consumers can ignore `orderTotal`, yet if the producer later stops sending `orderId`, old consumers break. Events persist in brokers or archives longer than deploy windows; **replays** can expose new consumers to payloads across multiple versions.

### 8.4. Never Redefine an Already-Occurred Event

If `OrderPlaced` originally meant "Order persisted" and you now want an event for "order paid," create another event such as `OrderConfirmed`/`PaymentCompleted` matching the domain owner. Do not alter the semantics of the old event expecting all consumers to figure it out.

### 8.5. Event Versions and Event Schemas

Some systems version event names (`OrderPlacedV2`), some put `schemaVersion` in the envelope, and some use a schema registry. Whichever you pick, answer:

- Do old consumers still need to process new data?
- How far back must new consumers replay old data?
- How many producers/consumers exist and who owns the roadmap?
- On replay, has the business semantics of the event changed?
- Do ordering, partition keys, idempotency, and event identities stay intact?

Schema versioning classifies representation; it **does not automatically translate business meaning** if domain semantics changed.

## 9. JSON, OpenAPI, and Protobuf: Differences to Understand

### 9.1. JSON/OpenAPI

With JSON Schema/OpenAPI, you describe field names, types, requiredness, nullability, enums, formats, and constraints. Yet:

- Depending on the parser, extra fields may be ignored or rejected.
- Declaring `required` in a response differs from `required` in a request.
- JSON `null` and absent fields can differ.
- Formats like `date-time` do not replace timezone/precision rules.
- A closed enum in a schema can cause code-generated clients to reject new values.

Illustrative OpenAPI snippet:

~~~yaml
components:
  schemas:
    OrderView:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          description: >
            Consumers must handle unrecognized status values.
            Never default them to CONFIRMED.
        currency:
          type: string
          description: Currency code per active contract.
        totalAmount:
          type: integer
          format: int64
          deprecated: true
        amountMinorUnits:
          type: string
          description: Minor units expressed as a decimal integer string.
~~~

If using a closed enum property, OpenAPI generators may emit a closed Java enum; evaluate how clients tolerate new states depending on tooling and versioning policies.

### 9.2. Protobuf/gRPC

In Protobuf, fields have **field numbers** and wire types. Core schema evolution principles:

- Never change or reuse a released field's number for a different meaning.
- Never reuse old numeric enum values with new meanings.
- When removing a field, **reserve** both the number and name to prevent accidental reuse.
- Adding a new field with an unused number is usually the extension path, yet semantics and generated client code must still be checked.
- Field presence, default values, unknown enums, and `optional` rules can vary by Protobuf version/syntax/runtime.
- Changing types is safe only if Protobuf compatibility rules and all involved readers/writers permit it; never infer from type names alone.

Illustrative example:

~~~proto
syntax = "proto3";

message OrderView {
  string id = 1;
  string status = 2;
  int64 total_amount_legacy = 3 [deprecated = true];
  string currency = 4;
  string amount_minor_units = 5;

  reserved 6, 7;
  reserved "removed_old_field";
}
~~~

This illustrates field number organization, not advice that every system must use Protobuf. If `status` is represented as a numeric enum, verify specifically that old consumers preserve unknown values and check their handling branches.

### 9.3. Do Not Equate Codegen Compatibility with Business Compatibility

A change that compiles in Java, TypeScript, and Go does not guarantee:

- No duplicate charges occur.
- Order shipment timing remains unchanged.
- Fees/discounts are not dropped from total calculations.
- Access permissions are not opened up.
- Data is not wiped on `null` fields.
- Late old messages do not corrupt state.

Schema checkers are a necessary layer of defense, not the final verification of a contract.

## 10. Safe Path: Expand → Migrate → Contract

This is the standard pattern when shifting representations or endpoints used by multiple consumers.

### 10.1. Expand: Add the New Capability While Keeping the Old Way

Suppose we want to rename `totalAmount` to `amountMinorUnits`.

1. Provider adds the new field to the response while retaining the old field.
2. Both fields are computed from **the same source value**.
3. API documentation states units, currency, rounding, and their relationship.
4. Contract tests confirm old consumers still read the response.
5. Instrumentation records old consumer share and parsing errors (when observable).

~~~json
{
  "id": "ord-1001",
  "totalAmount": 340000,
  "amountMinorUnits": "340000",
  "currency": "VND"
}
~~~

### 10.2. Migrate: Update Consumers in Phases

1. New consumers begin reading `amountMinorUnits`, keeping a controlled fallback if old providers still run.
2. Deploy and test with mixed versions.
3. Verify behavior for rounding, `null`, currency, and large numbers.
4. Confirm external consumers, mobile apps, and backlog workers are handled.
5. Monitor contract usage, error rates, support tickets, and rollbacks.

If a consumer cannot update yet, maintain a **compatibility adapter** or versioned endpoint for the committed window.

### 10.3. Contract: Remove the Old Form Only With Sufficient Evidence

Only remove the old field when:

- Deprecation and support end dates have been announced.
- Evidence confirms no consumers still require the field, or an older version continues to be supported.
- Rollbacks of related releases still have valid paths.
- Historical events/snapshots remain readable/replayable by new consumers if needed.
- Dashboards and breaking-change alert tests are in place.

**Do not delete a field merely because internal codebases have merged.** Installed device clients or third-party integrations may still rely on the old contract.

### 10.4. Illustrative Timeline

~~~text
T0  Provider v1: totalAmount only
T1  Provider v2: totalAmount + amountMinorUnits
T2  Client v2: prefers amountMinorUnits, governed fallback
T3  Mobile/partners upgrade as able
T4  Monitor usage and announce end-of-support for old field
T5  Provider v3 or new API version: drop totalAmount
~~~

The gap from T1 to T5 has no fixed duration; it depends on compatibility policy, consumer types, and real evidence.

## 11. When Is a New API Version Needed?

Not every change warrants `/v2`, yet some changes cannot safely preserve the old contract.

A new version may be needed when:

- Changing the meaning of an old field in ways old consumers cannot deduce.
- Changing invariants or preconditions affecting business decisions.
- Shifting from synchronous resource creation to an async workflow that old consumers cannot track.
- Changing payment, rounding, pricing, or shipping eligibility models.
- Requiring new input data that old consumers cannot supply.
- Removing endpoints/fields committed to consumers.
- Changing authorization or error models enough to alter workflows.

Versioning options include:

| Approach | Example | Trade-off |
| --- | --- | --- |
| URI path | `/v1/orders`, `/v2/orders` | Visible and easy to route; multiple routes exist |
| Media type | `Accept: application/vnd.example.order-v2+json` | Versioned per representation; needs client/proxy/tooling support |
| Custom header | `API-Version: 2026-01` | Separates path and version; needs clear cache/logging rules |
| New contract/event type | `OrderPlacedV2` or `PaymentAuthorized` | Easy to distinguish events; increases topics/schemas or handlers |
| Capability/feature negotiation | Client declares supported capabilities | Flexible but complex and requires real testing |

There is no universal mandate requiring path versioning for every API. What matters is that **support lifecycles, routing, contracts/docs, testing, and deprecation** are published and operated.

### 11.1. Versions Differ from Feature Flags

Feature flags help roll out new behavior gradually to subsets of callers. However, if a flag changes the meaning of the same endpoint unpredictably, consumers cannot reason reliably. Flags should pair with explicit contracts/capabilities, observable cohorts, and rollbacks—not replace versioning when semantics become incompatible.

## 12. Java/Spring Boot Examples: Reading Unknown Fields and Preserving Semantics

### 12.1. DTO with Extra Fields

Illustrative DTO:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderView(
    String id,
    String status,
    Long totalAmount,
    String amountMinorUnits,
    String currency
) {}
~~~

Ignoring unknown properties fits when **the contract allows responses to expand**. This DTO does not prove business correctness; controllers/services must still validate required fields and valid states before executing side effects.

For example, if `status` is a raw `String`:

~~~java
public boolean canRequestFulfillment(OrderView order) {
    return "CONFIRMED".equals(order.status());
}
~~~

This condition is safe only if the contract preserves the meaning of `CONFIRMED` and Order owns the confirmed decision. If a new enum denotes an equivalent state or changed semantics, the consumer must be upgraded per the new contract.

### 12.2. Keeping `null` Distinct from Missing in `PATCH`

For APIs requiring distinguishing the two, a Java record with a plain nullable `String` may fall short. You can inspect the JSON tree or use a presence-tracking type:

~~~java
JsonNode root = objectMapper.readTree(body);

if (!root.has("displayName")) {
    // Per contract: do not update displayName.
} else if (root.get("displayName").isNull()) {
    // Per contract: clear displayName, if permitted.
} else if (root.get("displayName").isTextual()) {
    // Per contract: update displayName.
} else {
    // Return validation error.
}
~~~

This illustrates logic for a **custom PATCH contract**, not imposed on JSON Patch or JSON Merge Patch. Document whichever format the API uses.

### 12.3. Unknown Enums and Safe Branches

~~~java
public enum ExternalPaymentStatus {
    PENDING,
    SUCCEEDED,
    FAILED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

If the consumer enables the corresponding Jackson feature, new statuses map to `UNKNOWN`. The domain branch can do:

~~~java
public PaymentDecision decide(ExternalPaymentStatus status) {
    return switch (status) {
        case SUCCEEDED -> PaymentDecision.CONTINUE;
        case FAILED -> PaymentDecision.STOP;
        case PENDING, UNKNOWN -> PaymentDecision.VERIFY;
    };
}
~~~

Never treat `UNKNOWN` as paid to proceed with shipping. If verification is infeasible, stop safely and surface a compatibility error rather than guessing the outcome.

### 12.4. Notes on SDK Generated Code

OpenAPI/Protobuf code generation can alter types, enums, and serialization across library versions. Therefore:

- Run **contract tests against the actual SDK artifacts** clients use.
- Test payloads with unknown fields, `null` fields, unknown enums, and boundary numbers.
- Do not run unit tests solely against current server DTOs.
- Maintain mixed-version tests and historical event replay tests.

## 13. Contract Testing: Schemas Must Pair with Behavior

### 13.1. Testing Layers

| Layer | What It Verifies | Example |
| --- | --- | --- |
| Schema compatibility | Writers/readers accept fields and types per rules | Adding `currency` does not break old JSON clients |
| Consumer contract | Provider preserves fields/behavior consumer relies on | Mobile v1 still receives `totalAmount` and old status |
| Provider behavior | Validation, preconditions, side effects preserve meaning | `CancelOrder` does not refund outside contract |
| Mixed-version integration | v1/v2 coexist during rollout | Order v2 serves Fulfillment v1 |
| Negative tests | Bad requests and unknown enums handled safely | `UNKNOWN` payment does not ship goods |
| Idempotency/retry | Duplicate requests do not repeat side effects | Retrying `POST /payments` does not double charge |
| Event replay | New consumers read old payloads | Replaying `OrderPlaced` v1 after v2 deploys |
| E2E business | Cross-service business correctness | Order reaches `CONFIRMED` only under published invariants |

Consumer-driven contract tests (CDC, e.g., Pact) help providers see which consumers use which API parts. Yet contract tests reflect only declared/tested expectations; they do not replace managing external consumers or testing business invariants.

### 13.2. Essential Test Data Sets

For a new field:

- Request/response missing the field.
- Field = `null`.
- Field with valid and boundary values.
- Extra field unknown to consumer.
- Overly long strings / very large numbers.
- Wrong field type or format.
- Old consumer receiving new payload.
- New consumer receiving old payload.

For enums:

- Every published value.
- An unknown value.
- `null` or missing field if contract permits.
- Similar values differing in letter case if API specifies case-sensitivity.
- Deprecated values still present in historical data.

For operations:

- Valid requests and business errors.
- Timeout after provider has committed.
- Retries with the same idempotency key.
- Two concurrent requests with the same key.
- Duplicate or out-of-order events.
- Mismatched provider and consumer versions.
- Request with critical side effects whose response is lost.

### 13.3. A Given–When–Then Scenario

~~~text
Given:
  Mobile v1 knows only status PENDING, SUCCEEDED, FAILED.
  Payment v2 may return REQUIRES_ACTION.

When:
  Mobile v1 calls GET /payments/pay-91.
  Provider returns status REQUIRES_ACTION.

Then:
  Mobile v1 does not crash on deserialization if contract/SDK supports unknown.
  Mobile v1 does not falsely show SUCCEEDED or FAILED.
  Mobile v1 displays an unsupported/verifying state per policy.
  Telemetry records that the user needs an upgrade or support.
~~~

If mobile v1 cannot handle unknown values, treat `REQUIRES_ACTION` as a breaking change for that client and use versioning/adapters or capability-gated rollouts.

## 14. Contract Change Workflow in a Microservices Team

### Step 1 — Describe the Business Requirement

For example, `REQUIRES_ACTION` is needed because the payment gateway introduced a new verification step. Never start with "edit the Java enum."

### Step 2 — List Consumers and Versions

Inventory web, mobile, partners, batch jobs, services, message consumers, and queued broker data. Distinguish teams whose rollout you control from external parties you cannot force-upgrade immediately.

### Step 3 — Classify the Change

Tag as:

- additive schema change;
- breaking shape/type;
- validation change;
- enum extension;
- semantic operation change;
- authorization/security change;
- historical event compatibility.

One change may fall into multiple categories.

### Step 4 — Choose a Strategy

- Expand fields and maintain old ones?
- Is adding an enum with safe fallback genuinely viable?
- Is a new endpoint/event version required?
- Is a compatibility adapter needed for old clients?
- Is dual-read/dual-write with a single source of truth needed?
- Are intermediate workflow states and reconciliation mechanisms required?

### Step 5 — Write Contract and Evidence

Update OpenAPI/AsyncAPI/Protobuf, describe field semantics, statuses/errors, idempotency, examples, and migration plan. Record an ADR for major changes.

### Step 6 — Test Before Deployment

Run schema checks, consumer contracts, business tests, replays, and mixed-version tests. You can use golden payloads derived from valid per-version data, properly sanitized/anonymized.

### Step 7 — Roll Out in Compatible Order

Usually deploy providers **supporting both old and new first**, then upgrade consumers—though never apply this mechanically: some consumers must upgrade to gain safe handling before producers start emitting new enum values.

### Step 8 — Observe and Verify

Monitor parse errors, unknown enums, `4xx`/`5xx` rates, consumer versions, request formats, deprecated usage, retries, and real side effects. Canaries/feature flags need explicit stop conditions.

### Step 9 — Contract / Retire

Remove old support only after committed windows expire and evidence confirms readiness, including backlogs and historical records. Announce end-of-support dates and recovery options.

## 15. Illustrative Migration Plan

Context: Order Service needs to change `totalAmount` to `amountMinorUnits`, add `currency`, and add status `AWAITING_PAYMENT_REVIEW`.

| Phase | Provider | Consumer | Risks to Monitor |
| --- | --- | --- | --- |
| 0. Baseline | Only `totalAmount`; `status=PENDING/CONFIRMED/CANCELLED` | Old web/mobile/fulfillment | Document current semantics |
| 1. Expand fields | Return both amount fields and `currency` | Old still runs; new has fallback | Divergent representations; missing/`null` |
| 2. Prepare enum | Support schema/adapter for new status without emitting to incompatible consumers | New SDK supports `UNKNOWN`/`REVIEW` | Old clients crashing or misinterpreting |
| 3. Migrate clients | Keep old and new forms | Web/mobile/fulfillment migrate incrementally | Permissions/UX and rounding |
| 4. Activate status | Emit new status to capable consumers, or via API v2 | New consumers have exact branch | Premature shipping before payment |
| 5. Deprecate | Attach notices and old-field metrics | Remaining clients supported per commitment | Slow mobile/partner upgrades |
| 6. Contract | Remove old field in new version when ready | No old consumers on new contract | Replays/cached payloads/rollbacks |

### 15.1. Questions That Must Not Be Skipped

- How long must old events remain replayable?
- What is the oldest supported mobile client version?
- Who is the source of truth for amount and currency?
- Does any language use integers smaller than 64-bit?
- Can the new status cause an old consumer to take an unsafe action?
- If the provider rolls back, does the new consumer still work with old responses?
- Is there a process for orders/transactions created while both versions coexist?

## 16. Observing Changes with Metrics and Logs

High `200` rates on a dashboard are insufficient. A contract change can cause business errors without raising `5xx`.

Signals to consider:

| Signal | Purpose |
| --- | --- |
| Client/consumer version distribution | Identify remaining old consumers |
| Deserialization/validation errors | Detect schema or data-type failures |
| Unknown enum encounters | Detect new values exceeding consumer capability |
| Deprecated field usage | Measure when old fields can be retired |
| Unexpected `4xx`/`409`/`422` | Spot validation/semantic shifts |
| Idempotency conflicts and duplicate attempts | Catch improperly retried operations |
| Event parse failures, DLQs, and lag | Track old/new event consumers |
| Business invariants | Catch wrong shipments, wrong amounts, duplicate charges |
| Rollback/canary metrics | Prove ability to return to prior version |
| Support incidents by contract version | Surface bugs invisible in HTTP metrics |

Do not attach per-request `paymentId`/`orderId` as unbounded-cardinality metric labels. Detailed IDs belong in traces/logs with appropriate security policies. Avoid logging PII or raw tokens in telemetry.

### 16.1. Measuring Usage Is Not Always Easy

Servers generally know which endpoint was called, not which response fields a client reads. Before removing an old field, you may need client telemetry, a contract registry, SDK release tracking, deprecation headers, or partner confirmation. Without evidence, never assume a field is unused simply because server logs do not mention its name.

## 17. Common Anti-Patterns

**"Adding a field is always non-breaking."**  
False if consumers use strict parsers, JSON canonicalization, DTO codegen, or the new field increases payload/security impact outside the contract.

**"Optional means consumers can use it freely without checking null."**  
False. Missing and `null` can differ semantically. Defaults are safe only when published and stable.

**"Same-meaning field change is just a rename."**  
Not necessarily. Changing units, types, rounding, or pricing timing can be a major business change.

**"Add a new enum and old clients will just ignore it."**  
Not always. Clients may crash or make wrong decisions; safe fallback or new versions are needed.

**"Changing the definition of CONFIRMED isn't breaking because the schema didn't change."**  
False. Semantic shifts can cause consumers to execute wrong side effects.

**"Every POST can be retried after a timeout."**  
No. The provider may have committed. Retry only per appropriate idempotency/operation contracts.

**"Having `/v2` automatically ensures compatibility."**  
False. Versions need routing, policies, documentation, testing, and support lifecycles. They do not automatically fix event replays or overlapping data sources.

**"Passing OpenAPI schema checks is enough."**  
No. Schema checks miss bugs in invariants, permissions, final states, and payment capture behavior.

**"Remove the field once the main frontend updates."**  
Risky if mobile apps, partners, batch workers, or historical events still rely on it.

**"Map unknown enums to an old value."**  
Potentially catastrophic. Handle unknowns according to business safety—usually waiting for verification, rejecting, or version adaptation.

**"Changing a default doesn't break the contract because the field didn't change."**  
False. Old clients omitting the field can receive new outcomes without altering their payloads.

## 18. Practice Exercises

### Exercise 1 — Classify Changes

A Product API returns `price=120000`, `currency="VND"`, `status="ACTIVE"`. The team plans to:

1. Add field `description`.
2. Change `price` from integer to string.
3. Add `status="PREORDER"`.
4. Change `status` `ACTIVE` from "available for sale" to "visible on catalog."
5. Change `currency` from optional to required.

**Task:** identify which changes can be additive, which are breaking, and what evidence/consumer handling must be checked.

**Hint:** (1) is usually additive if readers tolerate extra fields; (2), (4), (5) carry clear risks; (3) depends on whether the enum is open or closed and how `PREORDER` affects purchasing behavior.

### Exercise 2 — Missing vs. `null` in `PATCH`

An API supports profile edits. The `PATCH` body is custom JSON where missing = no change, `null` = clear, string = update.

**Task:** write three test cases for `displayName`; show how Java reads the distinction properly.

**Hint:** use `JsonNode.has()` to check existence and check `isNull()` before reading text; do not deserialize into a plain nullable `String` and treat missing and `null` identically.

### Exercise 3 — New Payment Enum

Payment API adds `REQUIRES_ACTION`. Old clients only know `PENDING`, `SUCCEEDED`, `FAILED` and map any unknown enum to `SUCCEEDED`.

**Task:** point out the risk and propose a migration.

**Hint:** that mapping can trigger premature shipping or false payment recognition. Switch clients to safe unknown handling before the provider emits the new value, or isolate un-upgraded clients behind a version/adapter.

### Exercise 4 — Changing `PUT` Semantics

V1: `PUT /cart/items/{sku}` with `quantity=2` sets quantity to `2`. V2 plans to keep the route while interpreting it as adding `2`.

**Task:** explain why this is breaking even though JSON is unchanged, and propose two safe ways to implement the new behavior.

**Hint:** preserve old `PUT` semantics and add `POST /cart/items/{sku}/add` with idempotency, or introduce a distinct API version with clear contracts and a consumer migration plan.

### Exercise 5 — Protobuf Field Numbers

A released message uses field number `5` for `customer_id`. The team wants to remove `customer_id` and reuse number `5` for `coupon_code`.

**Task:** analyze risks when reading historical data and explain how to fix it.

**Hint:** never reuse field numbers for different meanings; `reserved` the old number and name where appropriate, assign a new number, and plan migration.

### Exercise 6 — Changing a Synchronous Order Contract

Old `POST /orders` returns `201` with `status=CONFIRMED`; the team wants to return `202` with `operationId` due to async payment.

**Task:** build a plan for web, mobile, and legacy partners; state when versioning is required instead of silently changing the response.

**Hint:** since completion semantics changed, a new endpoint/version or compatibility layer preserving old expectations is needed, alongside operation lookup, final states, idempotency, and deprecation notices.

### Exercise 7 — Mixed-Version Test Matrix

Provider Order v1/v2 and Consumer Fulfillment v1/v2 can coexist.

**Task:** build a four-combination matrix; select at least six payloads/statuses to test, including new fields, unknown enums, timeouts, old events, and validation errors.

**Hint:** do not measure parse success alone; assert Fulfillment ships goods only when business conditions hold.

## 19. Lightweight Contract Change Assessment Template (Lightweight ADR)

~~~markdown
# Contract Change Proposal

## Scope
- Provider:
- Endpoint / event:
- Current contract version:
- Proposed contract version:

## Business Motivation
- Why is this change needed?
- Which business invariants are affected?

## Proposed Changes
- Fields added / removed / renamed / retyped:
- Enums added / changed / deprecated:
- Operation semantics changed:
- Error/authorization/timeout changes:

## Affected Consumers
- Web:
- Mobile:
- Internal services:
- Partners:
- Batch/replay:

## Compatibility Classification
- New provider with old consumer:
- New consumer with old provider:
- Historical events with new consumer:
- Schema compatibility:
- Semantic compatibility:

## Migration Strategy
- Expand:
- Migrate:
- Contract/deprecation:
- Version/adapter if needed:
- Rollback:

## Testing and Signals
- Schema/CDC:
- Mixed-version:
- Business invariants:
- Retry/idempotency:
- Metrics/unknown enums/errors:

## Decision
- Accepted / Rejected / Needs evidence:
- Rationale:
- Owner and review trigger:
~~~

This template surfaces **which consumers actively use the contract** and **what changes in meaning**, rather than blindly approving pull requests that edit JSON classes.

## 20. Summary

| Component | Core Principle |
| --- | --- |
| **Fields** | Adding fields can be compatible if consumers permit; renames/type/required/default changes need migration plans. |
| **Null and missing** | Do not conflate; define explicitly in the contract, especially for `PATCH`. |
| **Enums** | New values can crash old clients or cause wrong decisions; handle unknowns safely or version separately. |
| **Operations** | Meaning, side effects, preconditions, idempotency, and finality are part of the contract. |
| **Errors** | HTTP statuses and business error codes drive retries/UX; changes need announcement and testing. |
| **Events** | Consumers may read old backlogs; never alter the meaning of already-emitted events. |
| **Schemas/codegen** | A format validation layer, not a substitute for business correctness testing. |
| **Versioning** | Choose mechanisms matching consumer lifecycles, not just adding version numbers to URIs. |
| **Migration** | Expand → migrate → contract, keep clear ownership, monitor adoption, and plan rollbacks. |

**The most important question before editing a contract:** "How will an un-upgraded consumer **interpret** the new data and what will it **do** with it?" If the answer is crash, data loss, bad retries, privilege leaks, or dangerous side effects, the change cannot be considered compatible—even if the JSON payload remains valid.

A well-evolved contract enables components to deploy independently **without silently shifting meaning**. In microservices, preserving semantics and invariants across versions matters more than preserving schema shape alone.
