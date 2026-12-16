# Managing Enums, Status Codes, and Special Values Through Contracts

When components exchange data, values such as enums, status codes, and special values often carry more meaning than the data types representing them. A string `"PAID"`, an integer `3`, or a `null` value can determine how a service processes an order, displays a result, or continues a workflow. If the sender and receiver interpret those values differently, the collaboration contract ceases to be clear and bugs can spread across multiple components.

Loose coupling design requires exchanged values to have stable meanings, be defined at boundaries, and have handling rules when unknown values are encountered. The receiver needs to understand the published contract rather than relying on enum declaration order, private constants, or implicit conventions of the sender.

This lesson focuses on how to represent, transmit, validate, and evolve enums, status codes, and special values so components can change independently while still understanding the same data.

## 1. Data Values Are Part of the Contract

A data contract does not only define field names and data types. It must also define the value domain and the meaning of each value.

For example, an API returns:

```json
{
  "orderId": "ORD-1001",
  "status": "PAID"
}
```

The receiver needs to know:

- Which business state `PAID` represents.
- Which other statuses may appear.
- Whether statuses are case-sensitive.
- How the receiver should behave when encountering a new, unknown value.
- Whether this value is a current state, the result of an operation, or an error code.

If those rules exist only in one service's source code, other components have to guess or duplicate conventions. In that case, a change on the sender side can break the receiver even when the JSON structure has not changed.

A good contract publishes the meaning of values, validation rules, and how unknown cases are handled. Each component can use its own internal types, but when exchanging across boundaries, they must follow the same published representation.

## 2. Using Enums to Represent Meaningful Sets of Values

An enum fits when a field only accepts a named set of choices with defined meanings. For example:

```java
enum OrderStatus {
    PENDING,
    CONFIRMED,
    PAID,
    SHIPPED,
    CANCELLED
}
```

Compared to arbitrary strings, enums make source code more readable and reduce typos. The compiler can also assist in checking handling branches.

However, an enum inside a program and a value transferred over an API are two different things. You should not assume that enum declaration order or internal enum names are stable communication formats.

### Do Not Use Ordinals as Communication Codes

Some languages allow retrieving an enum constant's position, such as Java's `ordinal()`. This creates a dependency on declaration order:

```java
enum OrderStatus {
    PENDING,    // ordinal = 0
    PAID,       // ordinal = 1
    SHIPPED     // ordinal = 2
}
```

If a new value is inserted in the middle, subsequent ordinals shift. Stored data or older clients may misinterpret the numeric codes.

Do not use enum element positions as codes in APIs, databases, message queues, or interchange files. Define explicit, stable codes independent of source code order.

### Use Explicit Representation Codes

```java
enum OrderStatus {
    PENDING("PENDING"),
    CONFIRMED("CONFIRMED"),
    PAID("PAID"),
    SHIPPED("SHIPPED"),
    CANCELLED("CANCELLED");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

When serializing, the system uses `code()` as the contract value. If the internal constant needs to be renamed from `PAID` to `PAYMENT_COMPLETED`, the wire code can still stay `PAID` so existing clients are unaffected.

Published codes must be treated as part of the API: do not reuse old codes for new meanings, do not arbitrarily change casing, and do not depend on how classes or variables are named in the implementation.

## 3. Handling Enums When Unknown Values Appear

An important issue when contracts evolve is that a sender may emit a new value before every receiver is upgraded.

For example, the first version of a delivery service only returns:

```text
CREATED
IN_TRANSIT
DELIVERED
CANCELLED
```

Later, the provider adds a status:

```text
RETURNED
```

An older client using a closed enum might fail to parse `RETURNED`, or might throw an error when hitting an unhandled branch. Therefore, the contract needs to define how clients handle unknown values.

There are two common approaches:

- **Reject unknown values:** suitable when the value domain must be strictly controlled and not understanding the value makes further processing unsafe. The receiver returns a clear error or quarantines the message per policy.
- **Accept and preserve unknown values:** suitable when the client can safely continue processing, such as displaying a generic status or forwarding the message without altering its content.

Do not map every new value into a known business status such as `PENDING`. That loses meaning and can cause the system to make wrong decisions. If a fallback branch is needed, clearly distinguish `UNKNOWN` from actual business statuses.

### Preserve the Raw Code to Avoid Losing Information

A safe implementation is to keep the received string intact while providing a way to check whether that code belongs to the current enum set:

```java
enum KnownOrderStatus {
    PENDING("PENDING"),
    CONFIRMED("CONFIRMED"),
    PAID("PAID"),
    SHIPPED("SHIPPED"),
    CANCELLED("CANCELLED");

    private final String code;

    KnownOrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static Optional<KnownOrderStatus> fromCode(String code) {
        return Arrays.stream(values())
                .filter(status -> status.code.equals(code))
                .findFirst();
    }
}

record OrderStatusValue(String rawCode) {
    public Optional<KnownOrderStatus> knownStatus() {
        return KnownOrderStatus.fromCode(rawCode);
    }
}
```

Upon receiving `RETURNED`, `OrderStatusValue` still preserves the string `"RETURNED"`, while `knownStatus()` indicates the current client does not recognize that code. If the component only displays it, it can show a generic label alongside the raw code. If it needs to make financial decisions or state transitions, it must apply a safe policy instead of guessing meaning.

Preserving the raw code is especially useful for gateways, proxies, or message-forwarding consumers. An intermediary component might not understand a new value yet still forward it intact to another component capable of handling it.

## 4. Distinguishing Statuses, Operation Results, and Error Codes

Values that look similar in form can have different roles. Do not share a single enum for all of them just because they are all strings or numeric codes.

| Value Kind | Question Answered | Examples |
|---|---|---|
| Business status | What state is the object currently in? | `PAID`, `SHIPPED`, `CANCELLED` |
| Operation result | What was the outcome of the operation just executed? | `ACCEPTED`, `REJECTED`, `RETRY_LATER` |
| Error code | Why did the request fail to complete? | `PAYMENT_DECLINED`, `INSUFFICIENT_STOCK` |
| Protocol code | How does the protocol or transport layer express the result? | HTTP status codes or message broker response codes |

For instance, `PAYMENT_DECLINED` is the reason a payment failed, whereas `PENDING` may be the current status of the order. Do not overwrite the order status with an error code or treat every rejection outcome as a final status.

A response can separate these aspects:

```json
{
  "orderId": "ORD-1001",
  "status": "PENDING",
  "operation": {
    "result": "REJECTED",
    "errorCode": "PAYMENT_DECLINED"
  }
}
```

In this example, the order remains in `PENDING` status, the payment operation was rejected, and the error code explains why. A separated structure helps the receiver handle each aspect in its proper role.

Published error codes must be stable and documented. Do not let clients depend on free-form error message text, internal exception names, or stack traces. Those details can change with language and implementation.

## 5. Managing State Transitions via Contracts

A status enum only has full meaning when the contract defines valid transitions. If every component guesses which status can transition to which status, business rules become scattered.

For example, an order may have a flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED
    PENDING --> CANCELLED
    CONFIRMED --> PAID
    CONFIRMED --> CANCELLED
    PAID --> SHIPPED
    SHIPPED --> DELIVERED
```

This diagram illustrates only a simple workflow; a real system must clearly define intermediate states, refunds, failed deliveries, and returns if supported by the business.

A state transition contract should clarify:

- Which current statuses allow an operation to execute.
- Which operation produces the next status.
- Which cases are rejected and their corresponding error codes.
- Whether the operation is safe to repeat.
- Which events or side effects are emitted after a successful transition.

For example, instead of letting callers set `status = "SHIPPED"` directly, provide a `ship()` or `markShipped(shipmentId)` operation. The order-owning component itself verifies whether the order has been paid and is eligible for shipping.

```java
class Order {
    private OrderStatus status;

    public void ship(String shipmentId) {
        if (status != OrderStatus.PAID) {
            throw new InvalidOrderTransitionException(
                    "Only paid orders can be shipped");
        }

        if (shipmentId == null || shipmentId.isBlank()) {
            throw new IllegalArgumentException("Shipment ID is required");
        }

        status = OrderStatus.SHIPPED;
    }
}
```

The caller requests a business action; the object controls the state transition and protects invariants. When rules change, only the state-owning component and related contracts need to be reviewed.

## 6. Special Values Must Have Explicit Meaning

In many systems, certain values are used to represent special situations:

- `null`: absent value, not provided, or unspecified.
- Empty string `""`: a string is present but has zero characters.
- Number `0`: zero value, which may be completely valid.
- Number `-1`: sometimes used as an error or not-found indicator.
- String `"UNKNOWN"`: undetermined or unclassified value.
- String `"N/A"`: not applicable in the current context.

These representations are not interchangeable. If the contract does not define them clearly, sender and receiver may interpret them differently.

### Do Not Use Arbitrary Sentinels

Suppose a quantity lookup function returns `-1` when an item is not found:

```java
int quantity = inventory.findQuantity(sku);

if (quantity == -1) {
    // Not found
}
```

This can cause bugs if another component does not know the convention and treats `-1` as a valid quantity, or if the data domain later permits that value. It also forces every caller to remember an implicit convention.

Represent absence with an explicit result type:

```java
Optional<Integer> quantity = inventory.findQuantity(sku);

if (quantity.isPresent()) {
    display(quantity.get());
} else {
    showNotFound();
}
```

If multiple situations must be distinguished—such as not found, unauthorized, and data not ready—use a result type with named cases instead of packing everything into a sentinel.

### Distinguish Missing, Empty, and Unknown

For a string field, a contract may need to distinguish:

| Representation | Meaning to Define |
|---|---|
| Field omitted | Client did not supply a value or does not know this field |
| `null` | Value explicitly sent as null, if permitted by the protocol |
| `""` | Empty string |
| `"UNKNOWN"` | A published code meaning undetermined |
| `"N/A"` | Field does not apply in this context |

If the business needs to distinguish those cases, model them explicitly. Do not silently convert all cases into empty strings or `null`.

For example, an approval state can be represented by named cases:

```java
sealed interface ApprovalDecision {
    record Approved(String approverId) implements ApprovalDecision {}
    record Rejected(String reasonCode) implements ApprovalDecision {}
    record Pending() implements ApprovalDecision {}
    record NotApplicable() implements ApprovalDecision {}
}
```

This data type expresses different situations with named cases. It helps readers and the compiler identify handling branches rather than inferring from a special string or number.

## 7. Designing Contracts for Unsupplied Values

For requests with optional fields, define the difference between omitting a field, sending `null`, sending a default value, and sending an invalid value.

For example, an address update API has a `phoneNumber` field. Semantics could be:

- Field absent: keep the current phone number.
- Field present with `null`: clear the phone number if the contract permits.
- Field present with a valid string: update the phone number.
- Field present with an empty string: reject or normalize according to published rules.

This is an example of a PATCH-style update contract. For another API, semantics may differ; what is essential is publishing them clearly.

Do not use a plain Java type with `null` if the deserialization layer discards whether the field was omitted or explicitly sent as null. When those two situations need different meanings, use a presence-tracking type or a request structure capable of distinguishing them.

For numeric data, do not use `0` to stand for "unknown" if lacking a number is a different state from zero. For dates/times, do not use a fake date like `1970-01-01` as a marker for "no date yet" unless that is genuinely a business convention defined and enforced in the contract.

## 8. Standardize Published Codes and Avoid Leaking Internal Details

A component may use its own internal enums, exceptions, or numeric codes. When communicating with other components, map them to stable contract codes.

For example, a payment adapter may receive various codes from a provider:

```text
DECLINED
INSUFFICIENT_FUNDS
CARD_EXPIRED
TEMPORARY_UNAVAILABLE
```

Business logic should not depend directly on a specific provider's strings. The adapter can map them to stable internal codes:

| Provider Code | Published Business Code |
|---|---|
| `DECLINED` | `PAYMENT_DECLINED` |
| `INSUFFICIENT_FUNDS` | `PAYMENT_INSUFFICIENT_FUNDS` |
| `CARD_EXPIRED` | `PAYMENT_METHOD_EXPIRED` |
| `TEMPORARY_UNAVAILABLE` | `PAYMENT_PROVIDER_UNAVAILABLE` |

When the provider changes how it names codes, only the adapter needs adjustment if business meaning has not changed. Other components still receive the published codes.

Do not pass raw internal exceptions or provider error messages straight out through an API if they contain unstable details or technical information not meant for clients. Contracts should provide meaningful codes, safe descriptions, and enough information for callers to decide their next step.

## 9. Evolving Enums and Status Codes Safely

Value sets can change over time. When adding new values, evaluate the impact on producers, consumers, stored data, and code generators.

Several principles:

1. **Use explicit, stable codes:** do not rely on ordinals, element positions, or internal class names.
2. **Never reuse codes:** published codes must retain the same meaning throughout the contract's lifecycle.
3. **Define how unknown values are handled:** reject safely, store raw codes, or use an appropriate fallback branch.
4. **Design extensible consumers:** avoid assuming an enum set will never gain new values if producers can evolve independently.
5. **Preserve readability of old data:** new consumers must handle values or fields that can appear in historical data.
6. **Do not silently change default meanings:** absent fields or old codes must continue to be interpreted as committed in the contract.
7. **Publish breaking changes:** if an old value is removed or changes meaning, provide a version or migration path.

For systems storing enums in a database, consider existing records as well. Renaming a constant in source code can be safe if the stored code is independent and unchanged. However, if the ORM stores the enum name directly, renaming can make old data unreadable. Similarly, storing ordinals causes inserting or reordering enum values to alter the meaning of existing data.

## 10. Contract Testing for Enums and Special Values

Tests must verify both known values and edge scenarios. For a status field, you can test:

- Each published code maps to the expected internal meaning.
- Codes differing in casing or whitespace are handled according to published normalization rules.
- Unknown values do not crash the application unexpectedly.
- Raw codes are preserved if the component needs to forward unknown data.
- Absent values, null, empty strings, and default values are distinguished accurately.
- Published error codes do not depend on internal exception names.
- Invalid state transitions are rejected per contract.
- Adding a new enum value does not cause older consumers to make wrong business decisions.

Example test for enum codes:

```java
@Test
void knownCodeMapsToExpectedStatus() {
    assertEquals(
            Optional.of(KnownOrderStatus.PAID),
            KnownOrderStatus.fromCode("PAID"));
}

@Test
void unknownCodeIsPreserved() {
    OrderStatusValue value = new OrderStatusValue("RETURNED");

    assertTrue(value.knownStatus().isEmpty());
    assertEquals("RETURNED", value.rawCode());
}
```

This test verifies that known codes map accurately and unknown codes are preserved. If the application chooses a rejection policy, tests must verify that the right error type is returned and business state remains unchanged.

For APIs and messages, add contract tests for old payloads, new payloads, missing fields, and unknown enum values. That helps uncover mismatches between provider serialization and consumer deserialization.

## 11. Common Mistakes

- **Using ordinals as communication codes:** adding or reordering enums can alter the meaning of stored codes.
- **Using internal enum names as contracts unintentionally:** renaming classes or constants can break clients and historical data compatibility.
- **Assuming an enum will never gain new values:** older consumers may fail when encountering new codes.
- **Mapping unknown values into a known status:** loses meaning and can cause wrong decisions.
- **Using `null`, empty strings, or `-1` without a convention:** parties interpret them differently and create hard-to-detect failure paths.
- **Mixing statuses with error codes:** callers cannot distinguish current state from why an operation failed.
- **Using provider codes directly in business logic:** external integration changes ripple into other modules.
- **Reusing old codes for new meanings:** historical data gets misinterpreted.
- **Not testing absent fields and special values:** bugs surface only when old clients or legacy data pass through the new system.

## 12. Process for Designing and Reviewing Value Contracts

When a component publishes enums, status codes, or special values, follow these steps:

1. **Identify the concept:** does this field describe a state, an operation outcome, a data kind, or an error code?
2. **List the value domain:** explicitly document each code, its meaning, and conditions for appearing.
3. **Choose stable representations:** use explicit strings or codes; avoid ordinals and implicit conventions.
4. **Specify unknown-value handling:** define whether receivers reject, preserve the raw code, or use a specific fallback branch.
5. **Specify special fields:** distinguish missing, null, empty, zero, unknown, and not applicable where needed by the business.
6. **Map at boundaries:** translate provider or external system codes into stable business codes.
7. **Protect state transitions:** let the state-owning component validate and execute valid operations.
8. **Test evolution:** test old values, new values, historical data, and un-upgraded consumers.

## 13. Checklist

- [ ] Every enum and status code has its meaning defined in the contract.
- [ ] Communication codes are stable, independent of declaration order or ordinals.
- [ ] Published codes are never reused for different meanings.
- [ ] There is a clear policy for unknown values.
- [ ] Raw codes can be preserved when unknown data must be forwarded.
- [ ] Statuses, operation outcomes, and error codes are distinguished.
- [ ] Missing, null, empty, zero, and sentinel values have explicit semantics.
- [ ] Provider-specific codes are mapped at adapters.
- [ ] Valid state transitions and errors are enforced at the state-owning component.
- [ ] Contract tests cover known values, unknown values, and legacy data.

Managing enums, status codes, and special values through contracts helps components agree on data interpretation without depending on each other's internal conventions. When codes are stably defined, unknown values have handling policies, statuses are separated from errors, and special cases have clear meanings, a system can evolve component by component with lower risk of cascading failures.
