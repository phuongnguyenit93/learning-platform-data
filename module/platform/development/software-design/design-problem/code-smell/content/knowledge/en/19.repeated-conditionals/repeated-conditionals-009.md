# Verifying Default Cases, Invalid Data, and Evaluation Order

## Lesson Objectives

After this lesson, you can:

- Explain why **Repeated Conditionals** signals a business decision may be implemented in multiple places, yet **not every similar `if` or `switch` branch should be merged**.
- Distinguish three critical case categories before refactoring: **valid default cases**, **invalid or unknown data**, and **order-dependent branches**.
- Design **decision tables**, identify overlapping cases, and inspect **short-circuiting, precondition check order, exceptions, and side effects**.
- Apply techniques like **Extract Method, Decompose Conditional, Replace Magic String with Enum, Move Method, Introduce Policy, Replace Conditional with Polymorphism** based on responsibility and real evidence.
- Write JUnit tests protecting normal paths, boundary data, fallbacks, and simultaneously true conditions.
- Inspect callers, bug history, and metrics to reduce **Duplicate Code, Long Method, Large Class, Feature Envy, and Shotgun Surgery** without mechanically altering behavior.

## 1. Where Are Repeated Conditionals Suspect?

A conditional block may appear in controllers, services, report generators, emails, or multiple workflows:

```java
if (order.fraudHold()) {
    return "HOLD";
}
if (!order.paymentConfirmed()) {
    return "WAITING_PAYMENT";
}
if ("EXPRESS".equals(order.shippingMode())) {
    return "EXPRESS";
}
return "STANDARD";
```

If **the same decision** about how to handle an order is repeated in many places, rule changes can force the team to remember updating all copies. One updated site and one missed site yield conflicting outcomes.

This is a form of **Repeated Conditionals**: similar conditional expressions or the same branch tree written repeatedly. It often relates to **Duplicate Code at the business-knowledge level** and can lead to **Shotgun Surgery**.

However, before extracting a shared function, answer:

1. Do the branches express **the same rule** or merely happen to check the same conditions?
2. Does **the first matching branch win**?
3. Does **`else` or the final branch** represent a valid business case or accidentally catch malformed data?
4. How must missing data, formatting errors, unknown codes, or unsupported statuses be handled?
5. Do checks have side effects or read clocks, databases, or external partners, making **evaluation order** critical?

**Core rule:** do not merge conditionals just by looking at textually similar branches; confirm **input contracts, precedence order, unmatched behavior, and decision ownership**.

## 2. Three Dimensions to Verify Before Changing Structure

### 2.1. Default / Fallback Cases

A default branch can mean:

- A **valid business case**: paid, standard shipping, not eligible for free shipping → `PAID_STANDARD`.
- An **intentional fallback policy**: when an auxiliary service temporarily fails, use an approved backup provider.
- A **way of hiding errors**: any unrecognized shipping mode string is treated as `STANDARD`.
- A **defensive guard**: fail fast on unknown data or impossible states.

These four meanings **differ**. Converting an `if/else` chain into `switch` or Strategy without verifying defaults can alter the contract.

### 2.2. Invalid / Unknown Input

Examples include:

- `null`, empty strings, or whitespace-only strings.
- Unsupported shipping code `"DRONE"`.
- Negative totals, out-of-bounds numbers, wrong units.
- Contradictory combinations, such as shipped yet never confirmed.
- New values sent by partners that the current app version does not yet recognize.

Data that is **invalid per contract** and data that is **valid yet unsupported by the current version** sometimes require different policies. For example, an integration pipeline may store unknown values for later handling, while a payment system must refuse execution.

There is no single safe fallback for every problem.

### 2.3. Evaluation / Branch Precedence

When multiple conditions hold simultaneously, the condition checked **first** determines the result in an `if/else if` chain or `if` branches ending with `return`.

For example:

- An order is on fraud hold, while also paid and selecting express delivery.
- If **hold order** has highest priority, the result must be `HOLD`.
- If the express branch is moved ahead of it, the order could enter express shipping despite the hold.

Beyond business precedence, Java also has **short-circuiting**: `&&` and `||` may skip evaluating the right-hand side. Reordering operands can trigger `NullPointerException`, make extra external service calls, or alter side effects.

## 3. Running Example: Classifying Order Fulfillment Routes

Suppose a commerce system has a **rule classifying fulfillment routes** using:

- Delivery method: `STANDARD`, `EXPRESS`, or `PICKUP`.
- Fraud-hold flag: `fraudHold`.
- Whether payment is confirmed: `paymentConfirmed`.
- Eligible subtotal in VND: `eligibleSubtotalVnd`.

Illustrative policy:

1. Input data must be valid before the system makes a decision.
2. If the order is held for fraud → `HOLD`, **regardless of other states**.
3. If not held yet payment is unconfirmed → `WAITING_PAYMENT`.
4. If paid and store pickup selected → `PICKUP`.
5. If paid and express delivery selected → `EXPRESS`.
6. If paid and standard delivery selected with eligible subtotal **from 500,000 VND** → `FREE_STANDARD`.
7. Paid standard orders **below threshold** → `PAID_STANDARD`.

This is an **illustrative specification**, not a mandatory flow for every commerce system. In practice, cash-on-delivery, partial shipments, free shipping, fraud controls, or store pickups can have different rules. Always use specs confirmed by the business owner.

### 3.1. Two Places Copying the Same Conditionals

A component choosing the processing route:

```java
final class DispatchPlanner {
    String routeCode(
            String shippingMode,
            boolean fraudHold,
            boolean paymentConfirmed,
            long eligibleSubtotalVnd
    ) {
        if (fraudHold) return "HOLD";
        if (!paymentConfirmed) return "WAITING_PAYMENT";
        if ("PICKUP".equals(shippingMode)) return "PICKUP";
        if ("EXPRESS".equals(shippingMode)) return "EXPRESS";
        if (eligibleSubtotalVnd >= 500_000L) return "FREE_STANDARD";
        return "PAID_STANDARD";
    }
}
```

A component generating labels for UI or email:

```java
final class FulfillmentLabeler {
    String label(
            String shippingMode,
            boolean fraudHold,
            boolean paymentConfirmed,
            long eligibleSubtotalVnd
    ) {
        if (fraudHold) return "On hold for review";
        if (!paymentConfirmed) return "Awaiting payment confirmation";
        if ("PICKUP".equals(shippingMode)) return "Store pickup";
        if ("EXPRESS".equals(shippingMode)) return "Express delivery";
        if (eligibleSubtotalVnd >= 500_000L) {
            return "Free standard delivery";
        }
        return "Paid standard delivery";
    }
}
```

These methods perform **two different actions** (selecting route code and creating labels), yet both determine **the same business classification** via repeated conditionals.

If policy changes—for instance, "confirmed fraud holds always stay held"—the team must keep both sites aligned. One place might accidentally alter branch order or forget a new case.

**Yet there is also a hidden bug:** current code does not validate `shippingMode` and `eligibleSubtotalVnd` before classifying. Unknown codes, blank strings, or negative subtotals can all fall into the default branch. In particular, `fraudHold=true` skips every other check.

This is where we must separate **behavior-preserving refactoring** from **fixing validation bugs per confirmed requirements**.

## 4. Decision Table: Making Priority and Defaults Auditable Data

Do not debate "which branch looks more readable" without a case table first.

| Valid data? | fraudHold | Paid? | Method | Eligible subtotal | Expected route |
| --- | --- | --- | --- | --- | --- |
| No | Any | Any | Missing or unsupported | Any | **Reject or handle invalid data per contract**, do not route |
| No | Any | Any | Any | Negative | **Reject invalid data per contract** |
| Yes | Yes | Yes or No | Any valid | Any valid | `HOLD` |
| Yes | No | No | Any valid | Any valid | `WAITING_PAYMENT` |
| Yes | No | Yes | `PICKUP` | Any valid | `PICKUP` |
| Yes | No | Yes | `EXPRESS` | Any valid | `EXPRESS` |
| Yes | No | Yes | `STANDARD` | From 500,000 VND | `FREE_STANDARD` |
| Yes | No | Yes | `STANDARD` | Below 500,000 VND | `PAID_STANDARD` |

**Important reading note:** `HOLD` has the highest priority **within the valid data domain**. It does not mean an input missing a shipping method is accepted merely because `fraudHold` is `true`.

The table also highlights two very different cases:

- `PAID_STANDARD` is **a valid business outcome** for `STANDARD` below threshold.
- `shippingMode="DRONE"` is **an unsupported value** per the current spec, not a variant of `STANDARD`.

### 4.1. Precedence Overlap Table

| Simultaneously true situation | Winning branch per assumption | Bug if reordered |
| --- | --- | --- |
| `fraudHold=true`, `paymentConfirmed=false` | `HOLD` | May route to waiting payment, losing hold alert |
| `fraudHold=true`, `paymentConfirmed=true`, `EXPRESS` | `HOLD` | May push order into express fulfillment |
| `paymentConfirmed=false`, `PICKUP` | `WAITING_PAYMENT` | May allow pickup without payment |
| `paymentConfirmed=true`, `EXPRESS`, subtotal 900,000 | `EXPRESS` | May misclassify as free standard delivery |
| `paymentConfirmed=true`, `STANDARD`, subtotal exactly 500,000 | `FREE_STANDARD` | Wrong `>` / `>=` operator charges a fee |

Overlapping cases matter more than tests with only a single `true` condition, because they prove **precedence order** is part of the contract.

## 5. Refactoring in the Right Place: Separating Business Decision from Action

If both components truly share **the same classification**, one policy can own the decision while each consumer handles **the classified outcome**.

### 5.1. First Step: Use an Enum for Finite Options

An enum representing the application's supported methods:

```java
import java.util.Locale;

enum ShippingMode {
    STANDARD,
    EXPRESS,
    PICKUP;

    static ShippingMode parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing shipping mode");
        }

        String canonical = raw.trim().toUpperCase(Locale.ROOT);
        if (canonical.isEmpty()) {
            throw new IllegalArgumentException("Blank shipping mode");
        }

        return switch (canonical) {
            case "STANDARD" -> STANDARD;
            case "EXPRESS" -> EXPRESS;
            case "PICKUP" -> PICKUP;
            default -> throw new IllegalArgumentException(
                "Unsupported shipping mode: " + raw
            );
        };
    }
}
```

**Compatibility note:** this example deliberately accepts extra whitespace and mixed casing by normalizing. If the legacy contract **only accepted exact strings**, this is a behavior change. When refactoring a live system, verify and test existing parsing rules before adding normalization.

The positive aspect above is **not converting unknown values into `STANDARD`**. The `default` branch in parsing exists solely to report unsupported data.

### 5.2. Validating Data Before Classifying

```java
record FulfillmentInput(
    ShippingMode mode,
    boolean fraudHold,
    boolean paymentConfirmed,
    long eligibleSubtotalVnd
) {
    FulfillmentInput {
        if (mode == null) {
            throw new IllegalArgumentException("Missing shipping mode");
        }
        if (eligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException("Negative eligible subtotal");
        }
    }

    static FulfillmentInput fromRaw(
            String shippingMode,
            boolean fraudHold,
            boolean paymentConfirmed,
            long eligibleSubtotalVnd
    ) {
        return new FulfillmentInput(
            ShippingMode.parse(shippingMode),
            fraudHold,
            paymentConfirmed,
            eligibleSubtotalVnd
        );
    }
}
```

Input invariants are enforced before the policy decides a branch. No caller needs to remember "if held for fraud, mode checks are skipped".

**However:** if the legacy system previously allowed `fraudHold=true` with missing data, moving validation upfront is **an observable change**. Clarify whether that is a bug to fix or an intentional contract rather than calling it pure refactoring.

### 5.3. Defining a Named Business Outcome

```java
enum FulfillmentRoute {
    HOLD,
    WAITING_PAYMENT,
    PICKUP,
    EXPRESS,
    FREE_STANDARD,
    PAID_STANDARD
}
```

This is **the result of a decision**, not necessarily an order's persisted status. An order has its own lifecycle status (created, paid, shipped), while route is **the inferred handling path** from current conditions.

### 5.4. Moving the Conditional Tree to the Right Policy

```java
import java.util.Objects;

final class FulfillmentPolicy {
    private static final long FREE_STANDARD_FROM_VND = 500_000L;

    FulfillmentRoute decide(FulfillmentInput input) {
        Objects.requireNonNull(input, "input");

        if (input.fraudHold()) {
            return FulfillmentRoute.HOLD;
        }

        if (!input.paymentConfirmed()) {
            return FulfillmentRoute.WAITING_PAYMENT;
        }

        return switch (input.mode()) {
            case PICKUP -> FulfillmentRoute.PICKUP;
            case EXPRESS -> FulfillmentRoute.EXPRESS;
            case STANDARD -> {
                boolean freeStandard =
                    input.eligibleSubtotalVnd() >= FREE_STANDARD_FROM_VND;

                yield freeStandard
                    ? FulfillmentRoute.FREE_STANDARD
                    : FulfillmentRoute.PAID_STANDARD;
            }
        };
    }
}
```

In this code:

1. Inputs are already validated for mode and subtotal.
2. Fraud hold takes precedence over payment confirmation.
3. Payment confirmation is checked before picking delivery mode.
4. Mode branching handles only **the three known values**.
5. The free-shipping branch applies only to **STANDARD**, not EXPRESS/PICKUP.
6. The free-shipping threshold has **one owner in the illustrative policy**.

The `switch` expression syntax follows Java 17. Because the enum has three constants and all three are listed, the code needs no `default` branch swallowing strange values. If a new enum constant is added later, the code must be reviewed to decide the proper handling path.

**Do not assume:** enums and switches do not protect all preconditions automatically. `null` values or enums arriving from external sources still require parsing/validation per contract.

### 5.5. Consumers Handle Outcomes by Their Own Responsibilities

Examples for selecting a queue and generating labels:

```java
final class DispatchQueueSelector {
    String queueFor(FulfillmentRoute route) {
        return switch (route) {
            case HOLD -> "manual-review";
            case WAITING_PAYMENT -> "pending-payment";
            case PICKUP -> "store-pickup";
            case EXPRESS -> "express";
            case FREE_STANDARD, PAID_STANDARD -> "standard";
        };
    }
}

final class FulfillmentMessage {
    String labelFor(FulfillmentRoute route) {
        return switch (route) {
            case HOLD -> "On hold for review";
            case WAITING_PAYMENT -> "Awaiting payment confirmation";
            case PICKUP -> "Store pickup";
            case EXPRESS -> "Express delivery";
            case FREE_STANDARD -> "Free standard delivery";
            case PAID_STANDARD -> "Paid standard delivery";
        };
    }
}
```

Both consumers have `switch` branches over **the classified outcome**, yet **neither repeats the decisions** about fraud, payment, delivery mode, and free-shipping threshold.

This is a key point: **having two `switch` statements left does not mean refactoring failed**. They serve different responsibilities (queue selection and label presentation). If each responsibility has an independent reason to change, keeping those mappings separate makes sense.

## 6. Before and After Diagram

```mermaid
flowchart TD
    subgraph Before["Before: multiple places decide independently"]
        A["Raw data"] --> B["DispatchPlanner: own if/else"]
        A --> C["FulfillmentLabeler: own if/else"]
        B --> D["Route code"]
        C --> E["Display label"]
    end
    subgraph After["After: single classification point"]
        F["Raw data"] --> G["Parse + validate"]
        G --> H["FulfillmentPolicy.decide"]
        H --> I["FulfillmentRoute"]
        I --> J["Queue selector"]
        I --> K["Message presenter"]
    end
```

The diagram shows **decision ownership**. It does not imply every service must use identical error handling or pass through a giant intermediary layer.

If two conditional trees only **share syntax while representing two independent policies**, sharing `FulfillmentPolicy` creates fake coupling. Confirm before extracting.

## 7. Default Cases: Never Mix "Normal" with "Unknown"

The final branch is often where most behavioral shifts hide.

### 7.1. Valid Business Default

In the policy above, `PAID_STANDARD` is a valid choice when:

- Input is validated.
- Not held for fraud.
- Payment is confirmed.
- Delivery mode is strictly `STANDARD`.
- Eligible subtotal is under 500,000 VND.

This is **the "remaining" case of a constrained valid domain**, not a catch-all fallback for arbitrary data.

### 7.2. Defaults Hiding Invalid Data

Suspect code:

```java
String routeFor(String rawMode) {
    if ("EXPRESS".equals(rawMode)) {
        return "express";
    }
    if ("PICKUP".equals(rawMode)) {
        return "pickup";
    }
    return "standard";
}
```

`null`, `"DRONE"`, `""`, and `"EXPRES"` all get assigned to the standard route. If this data comes from a payment or shipping API, **guessing intent** masks bugs and leads to wrong service execution.

A better approach for a closed catalog:

```java
ShippingMode mode = ShippingMode.parse(rawMode);

return switch (mode) {
    case STANDARD -> "standard";
    case EXPRESS -> "express";
    case PICKUP -> "pickup";
};
```

This clearly separates "STANDARD is a valid value" from "out-of-catalog values are errors".

### 7.3. When Fallback for Unknown Codes Is a Valid Requirement

A system reading partner feeds may need to **avoid crashing the whole pipeline** when a new code appears. Instead of conflating an unknown code with a valid value, you can model:

- `KNOWN_STANDARD`, `KNOWN_EXPRESS`, `KNOWN_PICKUP`.
- An `UNKNOWN(rawValue)` outcome preserving the raw value for diagnostics.
- A separate policy deciding whether to reject, route to manual review, skip, or display "Unsupported".

This is an intentional **tolerant reader** choice and must match the business's safety level. A reporting pipeline may proceed in a controlled way; a live fulfillment system must never turn `UNKNOWN` into `STANDARD` if that ships by the wrong method.

### 7.4. Missing Field Differs from Invalid Field

Some APIs allow **omitting the shipping method field** and default to STANDARD by contract. In such cases, distinguish:

- **Absent** field: may apply the API-documented default.
- Field with `null`: depending on contract, may equal absent or be an error.
- Field containing `"DRONE"` or `"???"`: never treat as absent.
- Blank field: needs an explicit rule, never guessed.

When refactoring an existing API, these distinctions affect **compatibility**, serialization/deserialization tests, and historical data.

## 8. Invalid Data: Validate Before or After Priority Branches?

Suppose legacy code runs:

```java
String decideLegacy(
        String rawMode,
        boolean fraudHold,
        long subtotalVnd
) {
    if (fraudHold) {
        return "HOLD";
    }
    if (subtotalVnd < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
    if ("EXPRESS".equals(rawMode)) {
        return "EXPRESS";
    }
    return "STANDARD";
}
```

On `rawMode=null, fraudHold=true, subtotalVnd=-1`, the code returns `HOLD` without reporting malformed data.

If the refactored code validates upfront:

```java
FulfillmentInput input = FulfillmentInput.fromRaw(
    rawMode,
    fraudHold,
    true,
    subtotalVnd
);
return new FulfillmentPolicy().decide(input);
```

that input is rejected. Under Section 3's illustrative spec, the new approach **makes business sense**: every decision must rest on valid input.

Yet **that is no longer a 100% behavior-preserving refactoring** for invalid data. Determine:

1. Was legacy code accepting bad input a **bug** or a "hold order even with incomplete data" policy?
2. Do existing callers rely on that behavior?
3. What error does the API return, at which layer, and with what operational impact?
4. Should **validation changes** be separated from **consolidating the conditional tree**?
5. Which tests are **characterization tests** of old behavior vs. **acceptance tests** for the new contract?

### 8.1. Separating Two Goals When Legacy Behavior Is Suspect

**Safe refactor:** capture current behavior, centralize the conditional tree in one spot without altering existing contracted cases.

**Business bug fix:** clarify requirements that invalid data must be rejected, update contracts and tests, and ship this behavior change as an explicit decision.

Both goals can proceed within one controlled plan, yet never describe both together as mere "code cleanup" or let new tests silently overwrite old expected results.

### 8.2. Validation Order Can Also Be Part of the Contract

If both `rawMode` is invalid and `subtotalVnd` is negative, parsers and validators may throw **different exception types or messages depending on order**.

If the system must return *all input errors*, you may need aggregated validation results rather than failing on the first error. If fail-fast is wanted, decide which error takes precedence when multiple issues occur together.

Never assume **exception order** is trivial; it can affect APIs, logs, and downstream behavior.

## 9. Branch Order: Conditions Can Overlap

Look at two methods:

```java
FulfillmentRoute routeA(FulfillmentInput input) {
    if (input.fraudHold()) return FulfillmentRoute.HOLD;
    if (!input.paymentConfirmed()) {
        return FulfillmentRoute.WAITING_PAYMENT;
    }
    return FulfillmentRoute.PAID_STANDARD;
}

FulfillmentRoute routeB(FulfillmentInput input) {
    if (!input.paymentConfirmed()) {
        return FulfillmentRoute.WAITING_PAYMENT;
    }
    if (input.fraudHold()) return FulfillmentRoute.HOLD;
    return FulfillmentRoute.PAID_STANDARD;
}
```

For an order with **both fraudHold=true and paymentConfirmed=false**:

- `routeA` returns `HOLD`.
- `routeB` returns `WAITING_PAYMENT`.

Both methods have the exact same checks yet **make different decisions** because **order differs**.

**Verification technique:** for every pair of conditions that can hold simultaneously, write at least one intersecting test case to establish which condition wins. If priority rules are unclear, ask the business owner.

### 9.1. Specific Branches Must Precede General Branches

Example:

```java
if (paymentConfirmed) {
    return "PAID";
}
if (paymentConfirmed && express) {
    return "EXPRESS_PAID";
}
```

The second branch is **never reached** because every `paymentConfirmed && express` case already satisfies the first branch. This is an **unreachable branch** caused by ordering.

Reordering may be right:

```java
if (paymentConfirmed && express) {
    return "EXPRESS_PAID";
}
if (paymentConfirmed) {
    return "PAID";
}
```

Yet confirm with the business that "EXPRESS_PAID" is a prioritized special case over "PAID" rather than guessing from variable names.

### 9.2. Do Not Combine Conditionals in Ways That Break Precedence

Java expression:

```java
boolean eligible = isActive && isGold || isPlatinum;
```

is parsed as:

```java
boolean eligible = (isActive && isGold) || isPlatinum;
```

because `&&` has higher precedence than `||`.

If the requirement is "customer must be active and either GOLD or PLATINUM", the expression must be:

```java
boolean eligible = isActive && (isGold || isPlatinum);
```

The two expressions differ when `isActive=false, isPlatinum=true`. This is not just parenthesizing style; it alters business conditions.

**Before Extract Method or Consolidate Conditional Expression**, verify truth tables for easily confused cases.

## 10. Short-Circuiting: Evaluation Order Can Prevent Errors or Side Effects

In Java, `&&` and `||` evaluate left-to-right with **short-circuiting**:

- For `A && B`: if `A=false`, `B` **is not evaluated**.
- For `A || B`: if `A=true`, `B` **is not evaluated**.

### 10.1. Null Guard Is an Explicit Order Dependency

Safe:

```java
if (customer != null && customer.active()) {
    // Access customer only when non-null.
}
```

Not equivalent:

```java
if (customer.active() && customer != null) {
    // Can throw NullPointerException before the null check.
}
```

Automated tools "tidying conditionals for readability" must never swap operands just because both are booleans.

### 10.2. Checks with Side Effects

Suppose:

```java
if (account.isVerified() && fraudService.reserveReviewSlot()) {
    // Continue workflow.
}
```

Here `reserveReviewSlot()` runs only if the account is verified. If reordered:

```java
if (fraudService.reserveReviewSlot() && account.isVerified()) {
    // ...
}
```

the system may reserve a fraud-review slot **before checking verification**, even if the final boolean matches in some cases.

Side effects can include:

- HTTP calls, counter increments, DB writes, or event emissions.
- Writing logs or recording metrics.
- Acquiring locks, reserving capacity, or deducting quotas.
- Reading current time or concurrently mutated state.
- Throwing exceptions before/after another check.

**Do not treat boolean expressions as commutative** when operands have side effects or can throw.

### 10.3. When Replacing `if/else` with Eager Selection

Java example:

```java
String value = optionalValue.orElse(loadDefaultFromDatabase());
```

`Optional.orElse(...)` **evaluates its argument before being called**, so `loadDefaultFromDatabase()` still runs even when `optionalValue` is present.

If the goal is loading the fallback only when truly needed, use:

```java
String value = optionalValue.orElseGet(
    () -> loadDefaultFromDatabase()
);
```

This does not just affect performance: if the fallback has side effects or can fail, **evaluation timing** is part of behavior.

Similarly, when replacing branches with Map/Strategy, avoid eagerly computing **every branch's outcome** before selecting one. Preserve conditional evaluation when required.

### 10.4. Reading Time-Varying Values Once When Consistency Is Needed

A conditional may read `Instant.now()` or external service state multiple times:

```java
if (clock.instant().isBefore(start)) {
    return "NOT_STARTED";
}
if (!clock.instant().isBefore(endExclusive)) {
    return "FINISHED";
}
return "ACTIVE";
```

If two reads straddle a boundary, the check may observe **two different instants**. When the requirement is classifying at a single point in time, take a snapshot:

```java
java.time.Instant now = clock.instant();

if (now.isBefore(start)) return "NOT_STARTED";
if (!now.isBefore(endExclusive)) return "FINISHED";
return "ACTIVE";
```

This is a **design-significant change and can alter behavior right at time boundaries**. Confirm the contract before refactoring rather than assuming single-read is always better.

## 11. Designing Tests for the Three Risk Categories

A good test suite does more than "cover every line". It must protect:

1. **Valid default outcomes**.
2. **Missing, invalid, or unknown data**.
3. **Precedence order and short-circuiting**.

### 11.1. Classification Tests with JUnit 5

The following tests use `ShippingMode`, `FulfillmentInput`, `FulfillmentPolicy`, and `FulfillmentRoute` defined in Section 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FulfillmentPolicyTest {
    private final FulfillmentPolicy policy = new FulfillmentPolicy();

    private FulfillmentRoute decide(
            String rawMode,
            boolean hold,
            boolean paid,
            long subtotalVnd
    ) {
        FulfillmentInput input =
            FulfillmentInput.fromRaw(rawMode, hold, paid, subtotalVnd);

        return policy.decide(input);
    }

    @Test
    void defaultsToPaidStandardOnlyForValidStandardMode() {
        assertEquals(
            FulfillmentRoute.PAID_STANDARD,
            decide("STANDARD", false, true, 499_999L)
        );
    }

    @Test
    void standardBecomesFreeExactlyAtThreshold() {
        assertEquals(
            FulfillmentRoute.FREE_STANDARD,
            decide("STANDARD", false, true, 500_000L)
        );
    }

    @Test
    void expressNeverFallsThroughToFreeStandard() {
        assertEquals(
            FulfillmentRoute.EXPRESS,
            decide("EXPRESS", false, true, 900_000L)
        );
    }

    @Test
    void pickupWinsForPaidOrders() {
        assertEquals(
            FulfillmentRoute.PICKUP,
            decide("PICKUP", false, true, 900_000L)
        );
    }

    @Test
    void holdWinsOverUnpaidAndExpress() {
        assertEquals(
            FulfillmentRoute.HOLD,
            decide("EXPRESS", true, false, 900_000L)
        );
    }

    @Test
    void unpaidWinsOverPickup() {
        assertEquals(
            FulfillmentRoute.WAITING_PAYMENT,
            decide("PICKUP", false, false, 900_000L)
        );
    }

    @Test
    void rejectsUnknownModeInsteadOfUsingStandardFallback() {
        assertThrows(
            IllegalArgumentException.class,
            () -> decide("DRONE", false, true, 100_000L)
        );
    }

    @Test
    void rejectsMissingModeEvenWhenOrderIsOnHold() {
        assertThrows(
            IllegalArgumentException.class,
            () -> decide(null, true, false, 100_000L)
        );
    }

    @Test
    void rejectsNegativeSubtotalEvenWhenOrderIsOnHold() {
        assertThrows(
            IllegalArgumentException.class,
            () -> decide("STANDARD", true, false, -1L)
        );
    }

    @Test
    void parserAcceptsDocumentedCaseAndWhitespaceConvention() {
        assertEquals(
            ShippingMode.EXPRESS,
            ShippingMode.parse(" express ")
        );
    }
}
```

`rejectsMissingModeEvenWhenOrderIsOnHold` illustrates the policy of **validating before classifying**. If a system has a different contract, adjust tests per spec rather than copying mechanically.

### 11.2. Decision-Table Parameterized Tests

You can write `@ParameterizedTest` to cover many combinations:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class FulfillmentDecisionTableTest {
    private final FulfillmentPolicy policy = new FulfillmentPolicy();

    @ParameterizedTest
    @CsvSource({
        "STANDARD, false, true, 499999, PAID_STANDARD",
        "STANDARD, false, true, 500000, FREE_STANDARD",
        "STANDARD, false, true, 500001, FREE_STANDARD",
        "EXPRESS, false, true, 999999, EXPRESS",
        "PICKUP, false, true, 999999, PICKUP",
        "PICKUP, false, false, 999999, WAITING_PAYMENT",
        "EXPRESS, true, true, 999999, HOLD",
        "STANDARD, true, false, 0, HOLD"
    })
    void followsBusinessPrecedence(
            String rawMode,
            boolean hold,
            boolean paid,
            long subtotalVnd,
            String expected
    ) {
        FulfillmentInput input =
            FulfillmentInput.fromRaw(rawMode, hold, paid, subtotalVnd);

        assertEquals(
            FulfillmentRoute.valueOf(expected),
            policy.decide(input)
        );
    }
}
```

If a project uses JUnit 5, the `junit-jupiter-params` module is required to run parameterized tests; this is sample code, **not a claim that tests were executed in a repository**.

### 11.3. Testing Consumer Independence

Once classification is centralized, presentation tests only need to verify the mapping:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FulfillmentMessageTest {
    @Test
    void rendersHoldWithoutReimplementingFraudRule() {
        FulfillmentMessage message = new FulfillmentMessage();

        assertEquals(
            "On hold for review",
            message.labelFor(FulfillmentRoute.HOLD)
        );
    }

    @Test
    void rendersDifferentStandardOutcomes() {
        FulfillmentMessage message = new FulfillmentMessage();

        assertEquals(
            "Free standard delivery",
            message.labelFor(FulfillmentRoute.FREE_STANDARD)
        );
        assertEquals(
            "Paid standard delivery",
            message.labelFor(FulfillmentRoute.PAID_STANDARD)
        );
    }
}
```

This test does not repeat every fraud, payment, and threshold input. **One place tests classification, another tests using the result**, reducing duplicate tests with identical responsibilities—while representative integration tests for the real order flow remain necessary.

### 11.4. What Cannot Be Concluded from Green Tests Alone?

- Does not prove the policy matches business rules if tests were written from legacy code without a spec.
- Does not prove every consumer was migrated to the shared decision.
- Does not prove HTTP calls, events, transactions, and logs keep their exact order.
- Does not prove external APIs or partners accept the new parsing rules.
- Does not prove the system supports every future status.

Tests are scoped evidence; combine them with contract checks, runtime verification, and history.

## 12. Characterization Tests When Legacy Code Conflicts

During consolidation, you may find two places returning different results:

- `DispatchPlanner` prioritizes fraud hold before express delivery.
- `FulfillmentLabeler` prioritizes express delivery before fraud hold.

Do not "pick one copy as canonical" just because it looks shorter.

### Verification Process

1. **Capture current behavior** of each site with characterization tests, including overlapping cases and bad data.
2. **Document differences explicitly**: for which inputs do System A and System B diverge?
3. **Locate the authoritative specification**: workflow owners, risk controls, API docs, business decisions, and bug history.
4. **Distinguish bugs from intentional differences**: display labels may need different wording, yet usually should not classify differently.
5. **Establish a shared contract when confirmed**; if two rules are independent, keep two owners.
6. **Update tests per requirements** and record it as a business change if behavior was altered.
7. **Migrate callers incrementally**, monitoring errors or discrepancies across rollout scope.

### Comparison Table Helpful in Review

| Input | Old Dispatch | Old Label (meaning equivalent) | Confirmed Contract | Action |
| --- | --- | --- | --- | --- |
| Hold + EXPRESS + paid | HOLD | EXPRESS | HOLD | Fix label branch per approved decision |
| STANDARD + 499,999 | PAID_STANDARD | PAID_STANDARD | PAID_STANDARD | Keep |
| STANDARD + 500,000 | FREE_STANDARD | FREE_STANDARD | FREE_STANDARD | Keep |
| Unknown mode + paid | PAID_STANDARD | PAID_STANDARD | Reject | Separate validation change from refactor |
| `null` mode + hold | HOLD | HOLD | Reject or special decision | Need owner confirmation if unclear |

This is a **hypothetical table for practicing diagnosis**, not results collected from a real system. It emphasizes describing **differences before eliminating them**.

## 13. Side Effects and Calling Conditionals in Multiple Places

Repeated Conditionals may repeat not just **pure conditions**, but calls to a service with side effects.

Suspect example:

```java
if (paymentGateway.fetchStatus(orderId).isConfirmed()) {
    sendReceipt(orderId);
}

if (paymentGateway.fetchStatus(orderId).isConfirmed()) {
    notifyWarehouse(orderId);
}
```

Here:

- The external system may be called **twice**.
- Status may change between the two reads.
- Extra costs, timeouts, or different exceptions may occur.
- If `fetchStatus` is not strictly read-only, side effects are even worse.

One improvement **if the contract requires using a single snapshot**:

```java
PaymentStatus status = paymentGateway.fetchStatus(orderId);

if (status.isConfirmed()) {
    sendReceipt(orderId);
    notifyWarehouse(orderId);
}
```

However, do not blindly merge two calls if **business behavior requires re-checking status at the time of each task**. Clarify snapshots, confirmation timing, and consistency bounds first.

Another case: two sites share the same discount expression yet have **different effective times** (new quote vs. finalized invoice). Merging them into one function always reading the current policy can corrupt transaction history.

**Matching expressions are not enough; you need matching meaning, source of truth, and evaluation timing.**

## 14. Decision Ownership and Refactoring Directions

After defining the decision table and behaviors to preserve, pick the **smallest useful** technique.

| Confirmed signal | Technique to consider | What to protect |
| --- | --- | --- |
| A long condition repeated in a few places, same rule | **Extract Method / Decompose Conditional** | Same precedence, defaults, and invalid-data handling |
| Magic strings representing a finite option set | **Replace Type Code with Enum / value type** | API parsing, data compatibility, and unknown values |
| Multiple places making the same business decision | **Move Method / Extract Policy** to one owner | Avoid merging coincidentally similar rules |
| Multiple branches repeating identical actions | **Consolidate Conditional Expression** when consequences match | Short-circuiting, exceptions, side-effect order |
| Multiple genuine algorithm variants changing independently | **Replace Conditional with Polymorphism / Strategy** | Avoid speculative classes for two small branches |
| Invalid input branches falling into valid defaults | **Validate at Boundary / explicit fallback policy** | Do not change contracts silently; distinguish missing, invalid, unknown |
| Conditionals across classes driven by object state | **Move Method / State pattern** when ownership fits | Entity invariants, transitions, layer boundaries |
| A short `if` chain with one owner and easy tests | **Keep as-is** | Avoid over-engineering and pointless registries |

### 14.1. When Extract Method Is Enough

```java
boolean qualifiesForFreeStandard(
        ShippingMode mode,
        long eligibleSubtotalVnd
) {
    return mode == ShippingMode.STANDARD
        && eligibleSubtotalVnd >= 500_000L;
}
```

This can make sense as a **shared named rule** on validated data. Yet if `FulfillmentPolicy.decide()` already owns this decision, scattering public helpers elsewhere can fragment the rule again.

### 14.2. When an Enum Beats Strategy

If variants differ only in a few labels and one stable selection branch, an enum and a single `switch` can be clearer than an interface–factory–registry system.

Strategy or polymorphism fits better when:

- Each variant has **its own algorithms and data sources**.
- Variants change due to **independent teams or reasons**.
- Implementations must be swapped/loaded per a real contract.
- An existing `switch` is swelling into a **Long Method** with multiple responsibilities.

There is no fixed branch-count threshold forcing Strategy.

### 14.3. When You Must Not Merge

Two policies share the expression:

```java
if (amountVnd >= 500_000L) { /* ... */ }
```

yet one is **free shipping**, while the other is **risk team's manual-review limit**. Two thresholds coinciding today **do not mean they share one rule**.

Merging them into a `COMMON_THRESHOLD` constant creates fake dependency. When the risk team changes their limit, shipping fees must not change with it.

**DRY means avoiding duplicating knowledge with the same owner, not merging every line of code that looks alike.**

## 15. Verifying Refactorings with Context, History, and Metrics

A good hypothesis should be testable:

> "Dispatch and presentation both independently classify orders by hold/payment/mode/threshold. I hypothesize this is one shared decision implemented twice. I will inspect callers, default-case tables, invalid data, precedence order, tests, and change history to decide whether to move it into one FulfillmentPolicy."

### 15.1. Investigating Source Code and Callers

Examine:

1. Which functions contain the same `if/else`, `switch`, or magic strings?
2. Do they share **business outcomes** or only input data?
3. Which cases land in `else/default`? Are unknowns/invalids mixed in?
4. Are there **unreachable branches** due to an earlier general condition?
5. Can conditions hold simultaneously? Which one must win?
6. Do `&&`/`||` rely on null guards or side effects?
7. Do places parse differently—e.g., trimming in Service A but not Service B?
8. Do callers require specific exceptions, error codes, or task ordering?
9. Does this decision belong to an aggregate, policy, or application orchestrator?
10. Are there annotations, configs, or external consumers requiring a compatibility plan before changing signatures?

### 15.2. What Should Tests Protect?

- **Exact thresholds** and values adjacent to boundaries.
- **Every valid enum value**.
- **Null, blank, unknown, negative numbers, and malformed combinations**.
- **Multiple simultaneous true conditions**, especially precedence pairs.
- **Execution order** when branches have side effects.
- **Parsing and serialization** of external data.
- **Error and exception behavior** per contract.
- **Locked flows**, historical data, retries, or callbacks when relevant.

Tests covering every line of a `switch` **have not necessarily tested branch precedence**, because overlapping combinations may still be unexecuted.

### 15.3. Change History

With appropriate repository access, inspect commits/PRs and bugs:

- Did a policy change force editing multiple copies of conditionals?
- Were there bugs from **forgetting a branch**, wrong defaults, or swapped precedence?
- Was one copy created from an old version and drifted from official rules?
- Is there a business reason for two sites to keep separate logic?
- Do external users or legacy jobs rely on the current fallback?
- Have there been production incidents involving unknown statuses/modes or side-effect order?

Do not merely count modified files. A new feature can legitimately touch API, DB, UI, and tests; **Shotgun Surgery** is concerning when **one unnecessarily scattered decision** causes missed updates.

### 15.4. Metrics Are Signals, Not Verdicts

| Metric/signal | Can assist with | Limitation |
| --- | --- | --- |
| Repetitions of same conditional/branch tree | Finding places possibly sharing a rule owner | Two similar conditionals may belong to independent policies |
| Branch count and cyclomatic/cognitive complexity | Spotting hard-to-follow paths | A valid policy can genuinely have many cases |
| Default-branch hits in telemetry | Detecting unknown values or fallback hits | Logs may be incomplete, sampled, or narrow |
| Tests for overlapping cases | Showing whether precedence is protected | Test count does not replace right specs |
| Enum additions touching multiple sites | Finding Shotgun Surgery sources | Responsibility-specific mappings may validly change |
| Output discrepancies across consumers | Evidence of drift on shared decisions | Check whether differences are intentional |
| Bugs tied to unknown values/short-circuiting | Observable maintenance impact | Requires investigating root cause |
| Co-change of conditional trees | Possible duplication of one rule | Commit style and project layout skew counts |

**Never set a mechanical threshold** like "three identical `if`s require Strategy". Prioritize by business risk and actual change cost.

## 16. Safe Refactoring Workflow for Repeated Conditionals

A practical sequence:

1. **Identify the shared decision.** Record business name, usage sites, inputs, and outputs per consumer.
2. **Build a decision table.** List all valid, default, and overlapping cases; note which condition takes priority.
3. **Catalog invalid data.** Null, blank, unknown, out-of-range, negative, new enums, missing data, contradictory states.
4. **Check ordering and side effects.** Separate pure conditions from I/O or state-mutating checks; review short-circuiting and exception order.
5. **Write characterization tests for running code.** Pay special attention where two copies behave differently.
6. **Confirm contracts with owners.** Separate **consolidating code** from **fixing wrong behavior**; record fallback and precedence decisions.
7. **Create one decision owner** if truly the same rule. Use clear names, enums, policies, or state/strategy per real need.
8. **Let consumers use the classified result.** Keep separate mappings if presentation/integration responsibilities differ.
9. **Verify tests and boundaries.** Run boundary, order, serialization, caller, legacy-data, and integration tests in scope.
10. **Evaluate stopping criteria.** Fewer decision copies, consistent outcomes, no error-hiding defaults, no unneeded generic frameworks.

### Decision Flowchart

```mermaid
flowchart TD
    A["Detect similar conditional trees"] --> B{"Same business decision?"}
    B -->|"No"| C["Keep separate, avoid fake coupling"]
    B -->|"Unclear"| D["Inspect callers, owners, history, tests"]
    D --> B
    B -->|"Yes"| E["Table valid/default/invalid cases"]
    E --> F["Check overlapping branches and evaluation order"]
    F --> G{"Behavioral or contract differences?"}
    G -->|"Yes"| H["Characterization tests + business decision"]
    H --> I["Separate refactor from bugfix"]
    G -->|"No"| J["Centralize classification in one owner"]
    I --> J
    J --> K["Consumers handle outcomes per responsibility"]
    K --> L["Test boundaries, short-circuit, integration, compatibility"]
    L --> M{"Behavior correct and coupling reduced?"}
    M -->|"Yes"| N["Stop, record remaining risks"]
    M -->|"No"| O["Revisit boundaries or scope"]
```

The diagram stresses that **verifying behavior precedes choosing a technique**, never the reverse.

## 17. Common Mistakes

1. **"All similar `if`s must be merged."** They may be two independent rules with different reasons to change.
2. **"The `else` branch is always a valid default."** It may accidentally accept nulls, typos, and unsupported codes.
3. **"Just treat unrecognized data as STANDARD so the system keeps running."** That can execute wrong operations; fallbacks need a contract.
4. **"Enums solve all bad data."** Parsing and unknown policies are still needed at external data boundaries.
5. **"Reordering `if`s cannot change results since conditions are unchanged."** Overlapping branches can produce different outputs.
6. **"`A && B` is always equivalent to `B && A` in code."** Short-circuiting, exceptions, and side effects can differ.
7. **"We can replace `if/else` by evaluating all outcomes then picking one."** Eager evaluation can execute branches meant to be skipped.
8. **"One test per branch is enough."** You must test **multiple simultaneously true conditions**.
9. **"Refactoring can fix validation bugs too while still being called behavior-preserving."** Bug fixes must be distinguished from structural changes.
10. **"One classification point means everywhere shares one mapping."** Display, queues, audits, and external integration have separate responsibilities.
11. **"More Strategy classes always mean easier maintenance."** Can cause Premature Generalization when logic is simple and stable.
12. **"Merging identical magic numbers is DRY."** Two coincidentally equal thresholds do not necessarily share one rule.
13. **"Tests passing after updating all expected values proves refactoring is safe."** You need specs and old-behavior tests to catch unintended shifts.
14. **"High coverage proves precedence is right."** Coverage does not tell whether tests exercised overlapping combinations.
15. **"One commit touching multiple files is Shotgun Surgery."** Legitimate layers may need updates for a new contract.
16. **"To keep historical data consistent, just recalculate with current policy."** Policies change; follow effective-time locking contracts.

## 18. Applied Exercises

### Scenario A — Default for Unknown Payment Statuses

```java
String statusLabel(String status) {
    if ("PAID".equals(status)) return "Paid";
    if ("FAILED".equals(status)) return "Failed";
    return "Pending";
}
```

Answer:

1. How are `null`, `""`, and `"REVIEW_REQUIRED"` currently displayed?
2. Are those values **invalid data** or **valid statuses unknown to an older version**?
3. Should a reporting flow and a refund-execution flow share the same fallback?
4. Which tests would you write to prevent accidentally turning unknowns into PENDING?
5. If switching to an enum, how should parsing and API compatibility be handled?

**Hint:** unknown-value handling can differ by responsibility. What matters is **never masking discrepancies with a valid label when doing so misrepresents business facts**.

### Scenario B — Inverted Precedence Branch

```java
if (order.paymentConfirmed()) return "READY";
if (order.fraudHold()) return "HOLD";
return "WAIT";
```

Answer:

1. If both paid and on hold, what is the result?
2. If the requirement is "fraud hold always wins", how do you change it?
3. Why is changing the order a bugfix rather than mere refactoring?
4. Which characterization tests and acceptance tests are needed?

### Scenario C — Operators and Null Guards

```java
if (customer.isActive() && customer != null) {
    allow();
}
```

Answer:

1. Which expression can throw an error?
2. If changed to `customer != null && customer.isActive()`, how does behavior for `null` change?
3. If `isActive()` calls an external service, what risk arises from evaluating it twice?
4. Which cases must be tested to protect short-circuiting?

### Scenario D — Two Policies Sharing a Threshold

A system gives free shipping from 500,000 VND, and high-risk review also starts at 500,000 VND. The two expressions look identical yet belong to two business teams.

Answer:

1. Should you create a `COMMON_THRESHOLD_VND` constant?
2. If the risk team raises its threshold to 800,000 VND, should shipping policy change too?
3. Which docs, history, and owners must you consult to tell same vs. different rules?
4. Can you share a mathematical helper while keeping the policies independent?

### Scenario E — Calling APIs Inside Conditionals

```java
if (gateway.isPaid(orderId) && inventory.reserve(orderId)) {
    fulfill(orderId);
}
```

Answer:

1. What is the current evaluation order?
2. If the two operands are swapped, what new side effects occur?
3. If `reserve` succeeds yet `fulfill` fails, is this still a simple conditional refactoring problem?
4. Which tests protect ordering and failure paths?
5. Is an owned workflow/transaction or compensation mechanism needed?

**Hint:** when conditionals contain I/O and side effects, what must be preserved may be **a business workflow**, not just a boolean return value.

### Capstone Exercise: Repeated Conditionals Diagnostic Dossier

Pick a conditional group appearing in two different classes of a hypothetical project and record:

| Item | What to verify |
| --- | --- |
| Repeated sites | Method names, callers, task types |
| Truly shared rule? | Owners, reasons to change, same effective time? |
| Valid cases | Input types and expected outcomes |
| Default | Which valid case falls into default? |
| Invalid/unknown | Null, blank, typos, new codes, out-of-range data |
| Precedence | Which conditions can hold simultaneously? |
| Short-circuiting | Any I/O, exceptions, side effects, or null guards? |
| Evidence | Tests, bug history, logs/metrics, observation limits |
| Proposal | Keep, Extract Method, Policy, enum, Strategy... |
| Compatibility contract | API, database, consumers, historical data |
| Stopping criteria | Consistent classification, right default, no pointless sprawling edits |

Then conclude **KEEP SEPARATE / MERGE RULE / FIX CONTRACT FIRST / INSUFFICIENT EVIDENCE**. Explain why your decision does not rest solely on the number of repeated branches.

## Key Takeaways

**When addressing Repeated Conditionals, verify before merging: is the default a valid business outcome, how is bad data handled, and which branch has priority when multiple conditions hold at once.** Preserve short-circuiting, side-effect order, and exception contracts unless explicitly asked to change them. Centralize conditionals in one place only when they truly represent **the same decision**; consumers can still keep separate presentation or integration mappings. Use decision tables, boundary tests, characterization tests, history, and metrics to select the right refactoring, avoiding mechanical merges that introduce hidden bugs.
