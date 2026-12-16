# Choosing Value Objects, Enums, or Other Types Based on Need

## Learning Objectives

After this lesson, you will be able to:

- Explain what **Primitive Obsession** is and why using `String`, `int`, `long`, or `boolean` is not automatically a code smell.
- Distinguish when to keep **primitives**, use an **enum**, create a **value object**, introduce a dedicated identifier type, or model multiple states with other types.
- Use **business invariants, data semantics, change scope, tests, and bug history** as design evidence.
- Recognize how data-type choices affect **Long Parameter List, Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**.
- Choose the smallest useful refactoring, verify migrations, and identify a stopping point to avoid mechanical over-abstraction.

## 1. Primitive Obsession Does Not Mean Eliminating All Primitives

**Primitive Obsession** is a design signal when a system repeatedly uses general-purpose data types to represent domain concepts **that have their own meaning and rules**, scattering validation, transformation, or decision responsibilities.

For example:

```java
void charge(
    String orderId,
    String currency,
    long amount,
    String paymentStatus
);
```

The code looks simple, yet a reader has to guess:

- Must `orderId` follow a UUID format? Could a customer ID be passed by mistake?
- Does `currency` accept `"VND"`, `"USD"`, or any arbitrary string?
- Is `amount` in **dong**, **xu**, **cents**, or the currency's minor unit?
- Which values are valid for `paymentStatus`? What happens if a new status is added?
- Where are these conditions checked, or does each place check them independently?

If every caller has to remember these rules, a small change such as adding a currency or status can force edits in many places. That signals a problem of **knowledge ownership**, not simply having many `String` variables in code.

### When Is Using Primitives Completely Reasonable?

```java
int retryCount = 0;
boolean hasNextPage = page.hasNext();
long totalItems = items.size();
String temporaryMessage = "Saved";
```

These variables are locally scoped, easy to understand, and do not need to guard a complex invariant across layers. Turning them into `RetryCountObject`, `HasNextPageValue`, or `TemporaryMessageValue` just to avoid primitives can make code harder to use.

**Key question:** "Is this general-purpose type forcing multiple places to protect the same business rule independently?"

## 2. Do Not Pick a Type Before Identifying the Need

The same string `"PAID"` can play different roles:

- Raw data received from HTTP or CSV: needs **parsing and validation**.
- Order status inside the application: belongs to **a set of valid statuses**.
- A status carrying associated data such as a transaction ID: may need **a dedicated structure**.
- An external system value open to extension: may need **a model accepting unknown values**.

Therefore, start by writing down:

1. **Meaning:** what does the data express in the business domain?
2. **Invariants:** which values are valid, and which combinations are forbidden?
3. **Behavior:** which rules always travel with the value?
4. **Identity:** do we need to track an entity over time, or are two equal values equivalent?
5. **Lifecycle:** is the value set stable and under the application's control?
6. **Boundaries:** how does the data cross APIs, databases, message queues, and external systems?
7. **Cost:** does creating a new type reduce real bugs or merely add extra conversions?

Two pieces of data with the same machine type do not necessarily share domain meaning. For instance, `OrderId` and `CustomerId` may both use `UUID`, yet **must not be interchangeable**.

## 3. Quick Decision Table

| Choice | Usually fits when | Advantages | Risk if overused |
| --- | --- | --- | --- |
| **Primitive**: `int`, `long`, `String`, `boolean` | Simple, local values with few rules and clear meaning at usage sites | Minimal boilerplate, easy library integration | Callers must remember units, value sets, formats, and invariants |
| **Enum** | **Finite, named, relatively stable** set of choices within one app version | Harder to pass wrong strings, clear `switch`, can attach metadata | Easily grows into a giant enum; awkward for new values from external systems |
| **Value object** | Value with invariants, units, operations, or behavior needing consistent use | Encapsulates validation, creates semantic APIs, compares by value | Adds types/adapters and conversion cost; wrong invariants can block business logic |
| **Dedicated identifier type** | Multiple IDs share machine representation yet belong to different entities | Prevents swapping `OrderId` and `CustomerId` | Adds wrapper classes and DB/API conversions |
| **Record / parameter object** | Multiple fields always travel together forming a concept or data request | Fewer loose parameters, names the data group | May merely hide a poorly designed parameter list |
| **Sealed hierarchy / algebraic data type** | States **carry different data**, needing valid combinations enforced | Reduces `null` and nonsensical state combinations | More complex than enum; must handle state changes and versioning |
| **Strategy / polymorphism** | **Behavior** variants evolve independently behind a shared contract | Isolates algorithms or policies | Creates unnecessary classes for a simple choice |
| **Entity / aggregate** | Object has **identity, lifecycle, and state changes** needing management | Encapsulates behavior and invariants over time | Unsuitable for wrapping every small value |

This is a **framework for choosing solutions**. There is no rule saying "whenever you see two `String`s, create a value object" or "every status must become an enum."

## 4. When to Keep Primitives

Keeping primitive types is a well-grounded decision when:

- Data lives only within a short function and does not cross responsibility boundaries.
- Variable names and context already clarify units; multiple places do not need to validate the same condition.
- Values cross technical APIs with their own contracts, such as loop counters or page offsets.
- A new abstraction would not prevent bugs, reduce duplicated logic, or improve readability.
- A domain type already wraps data at boundaries; internal algorithms can still use primitives for arithmetic.

Example:

```java
int countEligibleItems(List<Item> items) {
    int count = 0;

    for (Item item : items) {
        if (item.isEligible()) {
            count++;
        }
    }

    return count;
}
```

Here `int count` is a temporary variable with clear semantics. Creating `EligibleItemCounter` just because `int` appears can increase component count without reducing risk.

Conversely, a public parameter like `transfer(long amount)` easily causes confusion if connected systems use multiple currencies and units. **Same `long`, yet different boundary responsibilities lead to different choices.**

## 5. When to Use Enums

An **enum** is useful when the application owns a named, predictable set of options.

For example, shipping methods have three exact options under the current contract:

```java
enum ShippingMethod {
    STANDARD,
    EXPRESS,
    PICKUP
}

Quote quote(Order order, ShippingMethod method) {
    // Calculate quote based on the selected method.
    // ...
    throw new UnsupportedOperationException("Illustrative");
}
```

Compared to `quote(order, "EXPRESS")`, an enum lets the compiler prevent typos like `"EXRPESS"`. The list of options is readable right at the definition.

### Enums Fit Simple Statuses

```java
enum PaymentStatus {
    PENDING,
    AUTHORIZED,
    CAPTURED,
    FAILED
}
```

An enum guarantees internal values belong to the declared set, **yet does not enforce state-transition rules on its own**. Whether `FAILED → CAPTURED` is valid depends on business workflow—it cannot be deduced from the enum alone.

An owner of state transitions can guard invariants:

```java
final class Payment {
    private PaymentStatus status = PaymentStatus.PENDING;

    void markAuthorized() {
        if (status != PaymentStatus.PENDING) {
            throw new IllegalStateException("Cannot authorize from " + status);
        }
        status = PaymentStatus.AUTHORIZED;
    }

    PaymentStatus status() {
        return status;
    }
}
```

This is an **illustrative** transition, not a universal payment lifecycle. Real systems may involve retries, partial captures, refunds, and asynchronous webhooks.

### When an Enum Is Not Yet a Good Choice

- **Open catalogs:** partners may send a new status kind not yet deployed in this system.
- **User-configured values:** campaign names, regions, and custom tags are usually not fixed enum sets.
- **Each status requires different data:** e.g., `Paid(transactionId)` vs. `Failed(reason)`—see the polymorphic type section.
- **Multiple independently changing policies:** an enum with giant `switch` statements scattered across the app can still cause **Shotgun Surgery** when adding an option.

**Integration note:** avoid blindly calling `PaymentStatus.valueOf(raw)` on external data. New values or differing spellings from external sources can trigger unexpected exceptions. Define parsing, unknown-status handling, and raw-value persistence per the integration contract.

## 6. When to Use Value Objects

A **Value Object (VO)** represents **a value with semantics and rules**, typically featuring:

1. **No independent identity:** two VOs holding equivalent values are considered equivalent in the model.
2. **Immutability:** once created, valid values do not change; operations produce a new VO.
3. **Self-enforced validity:** critical validation logic does not have to repeat across callers.
4. **Value-bound behavior:** e.g., adding same-unit money, checking value bounds, comparing, or normalizing per confirmed rules.

A VO typically solves Primitive Obsession well when data appears across **many places sharing the same invariant**.

### 6.1. Example: Monetary Values with Explicit Units

Suppose a system stores money in the **minor unit** of each currency. A bare `long amount` does not state whether it is VND or USD cents; cross-unit addition can slip past the compiler.

We can model money in Java 17:

```java
import java.util.Objects;

enum CurrencyCode {
    VND,
    USD
}

record Money(CurrencyCode currency, long minorUnits) {
    Money {
        Objects.requireNonNull(currency, "currency");
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");

        if (currency != other.currency) {
            throw new IllegalArgumentException(
                "Cannot add different currencies"
            );
        }

        return new Money(
            currency,
            Math.addExact(minorUnits, other.minorUnits)
        );
    }
}
```

Usage:

```java
Money shipping = new Money(CurrencyCode.VND, 30_000L);
Money product = new Money(CurrencyCode.VND, 500_000L);
Money total = product.plus(shipping); // VND, 530,000 minor units

Money usd = new Money(CurrencyCode.USD, 1_500L); // 1,500 cents = 15 USD
// product.plus(usd) throws IllegalArgumentException.
```

**The invariant now lives in the data type:** money of two different currencies cannot be added directly via `plus()` without an intentional exchange-rate conversion step.

At the same time, this `Money` is **not a complete currency library**. Confirm:

- How many decimal places and minor units each currency has per contract.
- Which APIs read/write values; are amounts returned in major units as decimal strings?
- How rounding works for discounts, taxes, and conversions.
- Whether `long` can overflow when summing or multiplying.
- Whether the system accepts negative values (refunds, adjustments).

The example **does not forbid negatives** because negative money can be meaningful in refunds or accounting. If business rules require "non-negative shipping fee," create a **dedicated type or invariant for fees**, rather than forcing all monetary values to be non-negative.

### 6.2. Verifying Correctness of the Example

Several JUnit 5 tests clarify the contract:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class MoneyTest {
    @Test
    void addsAmountsInSameCurrency() {
        Money a = new Money(CurrencyCode.VND, 500_000L);
        Money b = new Money(CurrencyCode.VND, 30_000L);

        assertEquals(
            new Money(CurrencyCode.VND, 530_000L),
            a.plus(b)
        );
    }

    @Test
    void rejectsAdditionAcrossCurrencies() {
        Money vnd = new Money(CurrencyCode.VND, 1_000L);
        Money usd = new Money(CurrencyCode.USD, 1_000L);

        assertThrows(
            IllegalArgumentException.class,
            () -> vnd.plus(usd)
        );
    }

    @Test
    void rejectsOverflow() {
        Money max = new Money(CurrencyCode.VND, Long.MAX_VALUE);
        Money one = new Money(CurrencyCode.VND, 1L);

        assertThrows(
            ArithmeticException.class,
            () -> max.plus(one)
        );
    }
}
```

Tests **do not prove by themselves** that the system handles all financial rules; they verify only the invariants the type commits to.

### 6.3. A Value Object Is Not an Empty "Getter Class"

If you merely create:

```java
record Amount(long value) {}
```

without knowing what unit `value` uses, what range it belongs to, or which rules apply, you may have only wrapped a primitive in an extra layer. A VO is far more useful when its **type name and contract** clarify what previously had to be remembered by convention.

Still, even a very small wrapper can be useful **for type safety**, such as preventing two IDs from being swapped. A new type's value does not have to lie in the number of lines of logic inside it.

## 7. Dedicated Identifier Types: Same Representation, Different Meaning

Suppose both `OrderId` and `CustomerId` are UUIDs. A function taking two strings or two UUIDs of the same type can be called in the wrong order and still compile:

```java
void linkOrderToCustomer(UUID orderId, UUID customerId);

// Someone might accidentally swap the two arguments:
linkOrderToCustomer(customerUuid, orderUuid);
```

You can create dedicated identifier types:

```java
import java.util.Objects;
import java.util.UUID;

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value, "order id");
    }
}

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customer id");
    }
}

void linkOrderToCustomer(OrderId orderId, CustomerId customerId) {
    // Linking logic with IDs distinguished by type.
}
```

Passing `CustomerId` into the `OrderId` position is now a **compile-time type error**. This approach is especially worth considering when multiple IDs share a representation, cross services/repositories, or are frequently confused.

**Limitation:** creating ID wrappers does not check whether an ID exists in the database or whether the caller has access rights. Those are **context-dependent rules**, checked at the appropriate layer.

## 8. When Enums Are Not Enough: Modeling States with Data-Carrying Types

A payment state sometimes needs **different data per case**:

- Pending: no transaction ID yet.
- Succeeded: requires a transaction ID for reconciliation.
- Failed: requires a reason or error code.

If you use an enum alongside multiple nullable fields:

```java
record PaymentResult(
    PaymentStatus status,
    String transactionId,
    String failureReason
) {}
```

then the program can represent nonsensical results such as `status=CAPTURED` with no `transactionId`, yet with a `failureReason`.

In Java 17, you can use a sealed interface and records:

```java
import java.util.Objects;

sealed interface PaymentOutcome
    permits PaymentPending, PaymentCaptured, PaymentFailed {}

record PaymentPending() implements PaymentOutcome {}

record PaymentCaptured(String transactionId)
    implements PaymentOutcome {
    PaymentCaptured {
        Objects.requireNonNull(transactionId, "transactionId");
        if (transactionId.isBlank()) {
            throw new IllegalArgumentException("Blank transaction id");
        }
    }
}

record PaymentFailed(String reason)
    implements PaymentOutcome {
    PaymentFailed {
        Objects.requireNonNull(reason, "reason");
        if (reason.isBlank()) {
            throw new IllegalArgumentException("Blank failure reason");
        }
    }
}
```

This way, `PaymentCaptured` **always carries a non-blank transaction ID**, and `PaymentFailed` always carries a reason. Consumers can handle each variant with its guaranteed available data.

This fits only when cases and their attached data have **meaningful business differences**. If only three simple status labels are needed, an enum can be sufficient, easier to persist, and simpler to understand.

**Important distinction:** `PaymentOutcome` models **the result data of a single processing attempt**; it does not replace a `Payment` entity that holds identity, history, and state-transition logic.

## 9. When You Need Entities or Strategies Instead of Value Objects

Primitive Obsession sometimes hides a concept that should not be solved solely with records or enums.

### 9.1. Entities for Objects with Identity and Lifecycle

An order can change its shipping address, status, line items, or refund history while remaining **the same order**. Thus `Order` is typically an **entity** with an `OrderId`, rather than treating the whole order as a VO compared field by field.

An `OrderId` is a VO; the order it identifies has **identity and lifecycle**. Folding everything into a VO just to "remove primitives" can break the domain model.

### 9.2. Strategy for Behavior That Genuinely Varies Independently

If shipping kinds differ not just by a label, but by separate fee algorithms, eligibility conditions, and carriers that change frequently, an enum with dozens of `switch` branches can lead to **Long Method** and **Shotgun Surgery**.

Consider a policy contract:

```java
interface ShippingFeePolicy {
    Money calculate(Shipment shipment);
}
```

Each strategy must have a **real independent reason to change**. With only three simple options and a stable fee table, adding multiple Strategy classes can be overkill.

### 9.3. Parameter Objects for Data Groups Sharing Meaning

For example, a call like:

```java
registerCustomer(name, street, city, district, postalCode, country);
```

can be improved with `PostalAddress` if those fields **travel together** and share validation/display rules. Dumping every application option into a giant `RequestOptions` object, however, merely hides a **Long Parameter List** without improving responsibilities.

## 10. Direct Comparison: Same Problem, Multiple Designs

Suppose we compute shipping fees from delivery mode and eligible order subtotal. Multiple design levels exist:

### A. Primitives Suffice When Scope Is Small and Fixed

```java
long standardFeeVnd(long eligibleSubtotalVnd) {
    return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
}
```

Suitable in a local example or clearly controlled scope. If the function is exposed publicly across contexts, however, define units, thresholds, and validity rules.

### B. Enums Name a Selection

```java
enum DeliveryMode {
    STANDARD,
    EXPRESS
}
```

Prevents callers from passing `"standard"` or `"express"` arbitrarily. Yet an enum **does not decide the fee on its own**, because fees also depend on region, timing, subtotal, and active rules.

### C. Value Objects Protect Values and Units

```java
record EligibleSubtotal(Money value) {
    EligibleSubtotal {
        if (value == null || value.minorUnits() < 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }
    }
}
```

The type name expresses **eligible subtotal** while forbidding negatives per business assumption. Do not rush into this type if `EligibleSubtotal` is a computed result with complex order-dependent rules owned by a service; a VO only guards **value** invariants, not everything.

### D. Policies When a Decision Has Its Own Owner

```java
interface DeliveryFeePolicy {
    Money calculate(
        EligibleSubtotal subtotal,
        DeliveryMode mode
    );
}
```

This contract makes sense when **calculating shipping fees** is a responsibility that must be tested, configured, and changed independently. It can return `Money` instead of `long` to avoid unit mix-ups.

**Conclusion from the example:** these four approaches are not competing to be "the best." They answer **different questions**: value representation, valid choices, invariants, and decision ownership.

## 11. Boundary Between External Data and the Domain Model

Data from HTTP, databases, queues, or files can start as primitives. That is normal; the problem is **letting unvalidated data flow through every layer**.

Example order-ingestion flow:

```mermaid
flowchart TD
    A["HTTP / JSON: orderId, currency, amount, status"] --> B["Parse and validate input data"]
    B --> C["OrderId, Money, PaymentOutcome / suitable enum"]
    C --> D["Domain logic: invariants and policies"]
    D --> E["Strongly typed business result"]
    E --> F["Mapper: JSON / DB / Event"]
```

At the boundary:

1. **Parse syntax:** is the UUID string valid, are required fields present?
2. **Confirm semantics:** what unit does the amount use, is the currency supported, is the status valid in context?
3. **Construct domain model:** create enums, VOs, entities, or strongly typed results.
4. **Emit data:** map the model back to API/DB per external system contracts.

Avoid letting every controller, repository, email template, and service interpret the same status string differently.

### Design for Unknown Data

Suppose a partner sends a new status `"REVIEW_REQUIRED"` unknown to the current application version. If parsing straight into an enum via `valueOf()` fails, the system must know **whether to reject, preserve raw data, enqueue, or report a clear error**.

No single choice fits every integration. Determine compatibility requirements, extensibility, and consequences of "guessing" a status. Never silently map an unknown status to `FAILED` or `PENDING` if that distorts business truth.

## 12. What Evidence Shows Primitives Are Actually Causing Harm?

Do not create value objects out of preference. Form a **testable hypothesis**:

> "Multiple places take `String status` and compare status values directly. When adding a new status, the team has to edit many branches; typos caused bugs. I will inspect callers, tests for valid values, and change history before choosing an enum or another state model."

### 12.1. Reading Code

- Look for **magic strings/numbers** like `"PAID"`, `"VND"`, `500_000L` and where they drive decisions.
- Identify methods taking multiple same-type parameters whose positions can be swapped: `String customerId, String orderId`.
- Read callers to see **which invariants must be remembered** before every call.
- Look for branches checking the same condition across layers; this may be **rule-level Duplicate Code**.
- Check whether methods repeatedly pull raw fields from another object to run its rules instead (**Feature Envy**).
- Spot `boolean isX` parameters controlling divergent behavior, potentially tied to **Long Parameter List**.

### 12.2. Reading Tests

Useful questions:

- When passing the **wrong ID kind**, where does the compiler or test catch it?
- When sending an **unknown status**, does the system handle it per contract?
- When computing money across **different units**, do operations reject or convert transparently?
- Where are **null, empty, negative, oversized, and overflow** cases handled?
- After refactoring, do values serialized/deserialized and re-read from the database remain consistent?

Passing tests on a few inputs **do not prove** the new type model suffices: system boundaries, backward compatibility, and operations on historical data remain.

### 12.3. Reading Change History

In recent commits or PRs, check:

- Did a new requirement force edits to **multiple similar strings/constants**?
- Were there bugs from swapped arguments, unit mix-ups, wrong formats, or missed status branches?
- When adding a status kind, which places genuinely needed updates for the **same business decision**?
- Are there two policies that merely **share a number** while changing independently? If so, sharing one constant creates false coupling.

A commit touching many files is not automatically **Shotgun Surgery**. Inspect **why** files changed, not just how many.

### 12.4. Using Metrics Conditionally

| Signal / metric | Can assist investigation | Not enough to conclude |
| --- | --- | --- |
| Repetition count of magic strings/numbers | Rules may be scattered | Matching values may belong to independent policies |
| Many parameters of the same type | Risk of swapping positions, weak semantics | Parameters may be clear and stable locally |
| Number of sites checking the same invariant | Validation may belong in a shared type/boundary | Boundaries may intentionally apply different checks |
| Number of `switch` statements on status strings | May need an enum or behavior owner | Not every `switch` is wrong; may be a needed mapping |
| Co-change and regression bugs | Reveals actual cost of change | Influenced by commit habits, history, and team workflow |
| New classes / value objects count | Degree of model expansion | **Not a quality metric**; more classes is not automatically better |

## 13. Trade-Offs to Check Before Picking a Type

### 13.1. Is the Invariant Scoped Properly?

A value object should guard **invariants that certainly belong to the value**. For instance, `Money.plus()` should not implicitly add different currencies.

However, "a customer cannot place a negative-amount order" may belong to the **ordering contract**, not every `Money` value: refunds and accounting adjustments sometimes need negative amounts. Scoping an invariant too broadly forces the system to bypass the type via dangerous workarounds.

### 13.2. Does the Type Reflect a Real Concept?

Names like `StringWrapper` or `DataObject` rarely clarify the domain. Names like `OrderId`, `Money`, `EmailAddress`, or `ShippingFee` add value when they represent genuinely stable concepts.

Still, do not create `EligibleSubtotalV2`, `ValidMoneyHolder`, and `SafePriceBox` if one clear type can express the same contract.

### 13.3. Compatibility, Serialization, and ORM Costs

Moving from `String` to an enum or VO can affect:

- JSON APIs: request/response shapes.
- DB columns and migrations: status codes, money types, unit storage.
- Published messages/events: can legacy consumers still read them?
- ORM/serializers: are converters or adapters needed?
- Code outside the module: do callers still depend on old signatures?
- Config and test fixtures: is any existing data invalid under new invariants?

In Java, you can keep strong domain types in the core while converting to primitives in **DTOs/adapters**. That retains the benefits of VOs as long as conversion is centralized and tested.

### 13.4. Complexity and Performance

Many small objects can increase memory allocations or mapping overhead in high-volume data flows. Conversely, unit mix-up bugs or multi-site policy updates can cost far more.

**Do not guess performance from class count.** On performance-sensitive paths, measure before/after under representative conditions; keeping primitives inside local loops does not conflict with using VOs at domain boundaries.

## 14. Demand-Driven Refactoring Workflow

A pragmatic workflow for improving Primitive Obsession:

1. **Pick a concrete high-risk case.** For example: confused currency units, payment status compared as strings in many places, or swapped IDs.
2. **Document meaning and invariants.** Gather business requirements, decision points, and compatibility constraints.
3. **Classify the need.** Need a finite label set (enum), value with invariants/behavior (VO), identity (typed ID/entity), state-specific data (sealed type), or algorithm variants (strategy)?
4. **Protect the contract.** Test invariants, edge cases, external data mappings, unknown statuses, and key interactions.
5. **Change from the right boundary.** Add small types and adapters; migrate relevant callers incrementally, avoiding overly broad simultaneous edits.
6. **Delete replaced duplicate logic.** Once a rule has an owner, remove old checks/formulas with identical meaning if tests protect it and no callers depend on them.
7. **Re-read the impact.** Are APIs clearer? Does a policy edit still touch many places? Did confusing wrappers appear?
8. **Stop once benefits are achieved.** If remaining primitives are simple local variables, do not "wrap all primitives."

```mermaid
flowchart TD
    A["Spot primitive used across many places"] --> B{"Invariants or domain semantics to protect?"}
    B -->|No| C["Keep primitive, name clearly"]
    B -->|Yes| D{"Finite and stable list of values?"}
    D -->|Yes| E["Consider enum"]
    D -->|No| F{"Does value have dedicated rules or unit?"}
    F -->|Yes| G["Consider value object / typed ID"]
    F -->|No| H{"Do states carry different data?"}
    H -->|Yes| I["Consider sealed hierarchy"]
    H -->|No| J["Consider entity, policy, strategy, or keep primitive"]
    E --> K["Verify via tests, callers, history, integration"]
    G --> K
    I --> K
    J --> K
    C --> K
    K --> L["Evaluate benefits, costs, and stopping point"]
```

The flowchart is a **thinking guide**, not an automatic type-selection algorithm. Some cases need an enum for labels, a VO for values, and an entity to manage lifecycle.

## 15. Common Mistakes

1. **"Primitive Obsession means never using `String`/`int`."** Primitives remain appropriate for simple data, local variables, and technical boundaries.
2. **"Enums are always better than strings."** For open catalogs from partners, a closed enum can break integration when new values arrive.
3. **"A value object is just a wrapper."** A VO's value lies in consistent semantics, invariants, equality, and behavior.
4. **"Wrapping `Money` automatically makes money safe."** You still must confirm minor units, rounding, overflow, FX conversion, and negative entries.
5. **"Adding an enum gives you a state machine."** Transition rules and permissions still need an appropriate owner to enforce them.
6. **"Put all fields into one parameter object."** If fields span multiple responsibilities, a large object merely disguises Long Parameter List.
7. **"Every status needs a Strategy class."** Strategy is for **varying behavior**, not every data label.
8. **"Every duplicate value is the same rule."** Two independent policies may coincidentally share a constant today.
9. **"New types let us skip integration tests."** Serialization, DBs, APIs, and business workflows still carry risk.
10. **"More dedicated types means cleaner code."** A new type is worth adding only if its name, contract, or error-prevention brings clear value.

## 16. Practice Exercises

### Scenario A: Delivery Status

An internal API passes `String shipmentStatus` with values `"CREATED"`, `"IN_TRANSIT"`, and `"DELIVERED"`. The team repeatedly misspelled names and forgot to handle new statuses.

Answer:

1. Is an enum suitable here? Which conditions must be confirmed?
2. If statuses come from an external partner that may add arbitrary values, how should unknown statuses be parsed?
3. Who owns the transition rules from `CREATED` to `IN_TRANSIT` and `DELIVERED`?
4. Which tests verify API/DB data and branches with new statuses?

### Scenario B: Two `long` Values

A function `charge(long amount, long accountId)` is often called with `accountId` in the `amount` slot. Amounts are sometimes sent in VND, sometimes in cents.

Answer:

1. Should you consider `Money` and `AccountId`, or just rename parameters?
2. Which invariants belong to `Money`, and which belong to the transaction?
3. Must all internal calculations use objects, or can primitives stay inside algorithms?
4. Which tests prove currencies cannot be mixed and overflow cannot happen silently?

### Scenario C: Payment Outcome

The system stores `status`, `transactionId`, and `errorReason`. Many records have `status="SUCCESS"` without `transactionId`; some failed records contain both fields.

Answer:

1. Are an enum plus nullable fields enough to enforce invariants?
2. When should you pick a sealed type carrying status-specific data?
3. When is this data a **one-time processing outcome**, and when is it a **payment entity** with identity and history?
4. How do you migrate invalid historical data without losing evidence or guessing meaning?

### Capstone Exercise: Evaluating a Change

Before editing code containing `String orderId`, `String status`, `long amount`, and `boolean vip`, build a table:

| Field | Meaning to confirm | Candidate type | Required evidence |
| --- | --- | --- | --- |
| `orderId` | Order identifier; may match other ID formats | `OrderId` | Callers, swapped-ID bugs, API contract |
| `status` | Closed or open catalog; status-specific data? | Enum or sealed type | Transition rules, partner data |
| `amount` | Unit and currency; negatives/overflow/rounding | `Money` or suitable value type | Calculation tests, historical data |
| `vip` | Boolean state or multi-tier membership policy? | Keep Boolean, enum, or domain type | Business context and change likelihood |

Then choose **the single smallest change most worth making**, stating supporting evidence, counter-evidence, and how to test. You do not need to convert all four fields if only one creates significant maintenance risk.

## Key Takeaways

**Primitive Obsession should be solved with a model tailored to real need, not by wrapper count.** Keep primitives for simple values; pick enums for named, stable sets of choices; pick value objects for semantics, invariants, and operations needed consistently; use dedicated IDs, sealed types, entities, or strategies when they genuinely express important differences. Verify with context, tests, history, and metrics, then refactor just enough to cut bugs and clarify responsibilities.
