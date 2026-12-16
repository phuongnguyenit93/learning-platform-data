# Avoid Moving Every Intermediate Variable into Class Fields Just to Pass Data Easily

## Learning Objectives

After this lesson, you will be able to:

- Explain why **Temporary Field** is a design signal when a field is meaningful only during a small part of an object's lifecycle or merely links data across calculation steps.
- Distinguish **local variables, parameters, return values, value objects, business state fields**, and **scratch-result fields** by lifetime and owner.
- Recognize risks of "promoting intermediate variables to fields to make helper calls easier": **hidden dependencies, invalid states, stale data, reentrancy, and cross-request races**.
- Know when to apply **Extract Method with right-sized parameters, Introduce Parameter Object, Split Variable, Replace Temp with Query, and Extract Class / Method Object**.
- Verify improvements via **behavioral tests, callers, field read/write matrices, change history, and metrics**, avoiding mechanical field deletion or wrapper creation.
- Choose a **stopping point**: intermediate data stays within a small enough scope to understand, while long-lived state retains clear owners and contracts.

## 1. What Is a Temporary Field?

A **field** is data stored inside an object (or class if `static`). A **local variable** exists solely within the execution scope of a function or block.

Example calculation:

```java
long discountVnd = subtotalVnd / 10L;
long discountedSubtotalVnd = subtotalVnd - discountVnd;
long payableVnd = discountedSubtotalVnd + shippingFeeVnd;
```

These three values carry **intermediate meaning for a single calculation**. Using local variables is completely natural.

**Temporary Field** becomes a code smell worth investigating when a designer stores values needed only for one calculation or brief phase in **fields outliving the calculation**:

```java
final class QuoteCalculator {
    private long discountVnd;
    private long discountedSubtotalVnd;
    private long shippingFeeVnd;
    private long payableVnd;

    // Fields are assigned only when computing a quote.
}
```

An object can survive for the application's lifetime, yet `discountVnd` has meaning only for **one quote request**. Before the first quote, fields hold default `0`; between two steps, they may be updated **partially**; afterward, they retain the **previous request's results**.

The question is not "Is any field used only a few times?" but:

> **Is this data genuine state of the object, or merely a temporary result of one operation whose scope was widened too far?**

### An Important Distinction

Not every field used across a few methods is a smell:

- `Order.status` represents **lifecycle state of an order** with identity and valid transitions.
- `Parser.cursor` can represent the **current read position in a parsing session with a clear lifecycle**.
- `ShoppingCart.lines` can represent the **editable cart contents** owned by the cart.
- `QuoteCalculator.discountVnd` exists only so another helper reads the current calculation's output, even though there is no reason to retain it after returning the result.

The first three can be necessary; the last deserves scrutiny.

## 2. Why Do Developers Often Create Temporary Fields?

A common motive is **wanting to split a Long Method into multiple methods without passing data via parameters**.

Before splitting:

```java
Quote quote(QuoteRequest request) {
    long discountVnd = calculateDiscount(request);
    long discountedSubtotalVnd = request.subtotalVnd() - discountVnd;
    long shippingFeeVnd =
        calculateShippingFee(discountedSubtotalVnd, request.zone());
    long payableVnd = discountedSubtotalVnd + shippingFeeVnd;

    return new Quote(discountVnd, shippingFeeVnd, payableVnd);
}
```

A hasty refactoring might convert locals into fields so helpers "read them automatically":

```java
private QuoteRequest request;
private long discountVnd;
private long discountedSubtotalVnd;
private long shippingFeeVnd;

void calculateDiscount() {
    discountVnd = /* read request */;
}

void calculateShippingFee() {
    shippingFeeVnd = /* read discountedSubtotalVnd and request */;
}
```

On the surface, parameterless helpers look "tidy". Yet to understand `calculateShippingFee()`, readers must know **callers already assigned `request` and ran `calculateDiscount()` beforehand**.

The design traded **data dependencies visible in signatures** for **hidden dependencies on operation order and object state**.

### Signs "A Field Exists Only to Shuttle Data"

- Field is assigned in step A and read in step B, with no meaning after the task finishes.
- A getter works only after calling `prepare()` or `calculate()`.
- A field named `temp`, `currentValue`, `workingTotal`, or `result` **lacks a lifecycle contract**.
- Methods must reset several fields to `null` or `0` before running.
- Several helpers take no parameters solely because they share access to a mutable field set.
- Tests must call methods in an exact order to avoid `NullPointerException` or reading stale data.

These signs are **starting points**, not proof that every field should become a local. Read semantics and ownership first.

## 3. Wider Variable Scope Brings Greater Obligations

The same value can live in many scopes. Each widening exposes it to more code and more points in time.

| Storage Location | Typical Lifetime | Who Can Read/Write? | Verification Question |
| --- | --- | --- | --- |
| **Local variable** in a function | One call, one block | Code inside scope | Does it need to exist outside the calculation? |
| **Parameters and return values** | Across one call boundary | Caller/callee per contract | Is the right required data passed? |
| **Immutable value object** | Within a workflow or longer | Can be shared for reading | Do fields share meaning and immutability? |
| **Instance field** | Object lifetime | Methods and aliases to object | Is field real state or scratch data? |
| **Field on shared object** | Across multiple requests | Threads holding same reference | Are there reentrancy or race conditions? |
| **`static` mutable field** | Classloader/process lifetime | Many objects and tests | Who owns it, who writes, and when? |
| **Database/shared service** | Across processes/transactions | Multiple workers or systems | What transactions, versions, idempotency are needed? |

**Narrowing scope** reduces how much code can depend on a value. Yet do not push everything into locals: state with identity, lifespan, and invariants still needs an appropriate owner.

### Two Analytical Questions

1. **Should it exist after the method returns?** If not, locals or a short-lived calculation object are worth considering.
2. **Are two concurrent calculations permitted on the same instance?** If yes, per-call intermediate fields are especially hazardous.

## 4. Running Example: Quote Calculation Steps Turned into Fields

Suppose a system has *illustrative* rules:

- Loyalty members receive **10% off** the merchandise subtotal.
- Discount is computed by **integer division by 10**, rounded down to integer VND.
- Shipping fee depends on the **post-discount subtotal**.
- Post-discount subtotal of **500,000 VND or more** gets free shipping.
- Below free shipping: **LOCAL** zone costs **20,000 VND**, **OTHER** zone costs **35,000 VND**.
- Input subtotal is non-negative; no taxes or other fees apply.

Numbers serve the lesson, not a general policy. Real systems must confirm discount rules, lock-in timing, zone definitions, and tax formulas.

### 4.1. Defining Inputs and Outputs

These types clarify semantics (Java 17):

```java
import java.util.Objects;

enum DeliveryZone {
    LOCAL,
    OTHER
}

record QuoteRequest(
    long subtotalVnd,
    boolean loyaltyMember,
    DeliveryZone zone
) {
    QuoteRequest {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(zone, "zone");
    }
}

record QuoteResult(
    long subtotalVnd,
    long discountVnd,
    long shippingFeeVnd,
    long payableVnd
) {}
```

Here `loyaltyMember` is **membership data**, not a flag telling a function to execute two unrelated actions. If loyalty has multiple tiers and rules, the model may need adjustment.

### 4.2. Design Before: Intermediate Fields on `QuoteCalculator`

```java
final class QuoteCalculator {
    private QuoteRequest currentRequest;
    private long discountVnd;
    private long discountedSubtotalVnd;
    private long shippingFeeVnd;
    private long payableVnd;

    QuoteResult quote(QuoteRequest request) {
        currentRequest = request;

        calculateDiscount();
        calculateDiscountedSubtotal();
        calculateShippingFee();
        calculatePayable();

        return new QuoteResult(
            currentRequest.subtotalVnd(),
            discountVnd,
            shippingFeeVnd,
            payableVnd
        );
    }

    private void calculateDiscount() {
        discountVnd = currentRequest.loyaltyMember()
            ? currentRequest.subtotalVnd() / 10L
            : 0L;
    }

    private void calculateDiscountedSubtotal() {
        discountedSubtotalVnd =
            currentRequest.subtotalVnd() - discountVnd;
    }

    private void calculateShippingFee() {
        if (discountedSubtotalVnd >= 500_000L) {
            shippingFeeVnd = 0L;
        } else {
            shippingFeeVnd = currentRequest.zone() == DeliveryZone.LOCAL
                ? 20_000L
                : 35_000L;
        }
    }

    private void calculatePayable() {
        payableVnd = Math.addExact(
            discountedSubtotalVnd,
            shippingFeeVnd
        );
    }
}
```

**Why is this suboptimal?**

1. `currentRequest`, `discountVnd`, `discountedSubtotalVnd`, `shippingFeeVnd`, and `payableVnd` are needed only during **one call to `quote()`**, yet live on the object.
2. `calculateShippingFee()` lists no parameters; understanding its output requires knowing it reads **`discountedSubtotalVnd` of the active calculation**.
3. Helpers have a **mandatory call order**. Calling `calculateShippingFee()` before `calculateDiscountedSubtotal()` can read old values.
4. If an exception hits mid-way, the object may retain **some fields from the new request and some from the old request**.
5. If one instance handles concurrent or reentrant requests, calls' data can interleave.

Note: this code can produce **right results when a single call completes cleanly on one thread**. A code smell does not imply a guaranteed existing bug; risk surfaces when object scope and reuse outgrow assumptions.

### 4.3. Matrix: "Who Writes and Who Reads Each Field?"

| Field | Where Assigned | Where Read | Needed After `quote()` Returns? |
| --- | --- | --- | --- |
| `currentRequest` | Start of `quote()` | Every helper, at return | No |
| `discountVnd` | `calculateDiscount()` | `calculateDiscountedSubtotal()`, result | No |
| `discountedSubtotalVnd` | `calculateDiscountedSubtotal()` | `calculateShippingFee()`, `calculatePayable()` | No |
| `shippingFeeVnd` | `calculateShippingFee()` | `calculatePayable()`, result | No |
| `payableVnd` | `calculatePayable()` | At return | No |

In this example, the matrix is **direct evidence from the code** showing the fields may be just "scratch state" of the calculation.

In a real repository, search further for getters, reflection, framework wiring, or other callers before removing fields. Never assume a field is unused elsewhere without checking.

## 5. Reentrancy and Concurrency: When Scratch Fields Are Shared

Consider two calls using the **same `QuoteCalculator` instance**:

- Request A quotes **100,000 VND**, non-member, LOCAL zone.
- Request B quotes **600,000 VND**, loyalty member, OTHER zone.

If interleaved:

1. A assigns `currentRequest = A`.
2. A computes `discountVnd = 0`.
3. B assigns `currentRequest = B`.
4. B computes `discountVnd = 60,000` and `discountedSubtotalVnd = 540,000`.
5. A proceeds to `calculateDiscountedSubtotal()` yet reads `currentRequest = B` and `discountVnd = 60,000`.

Now A **no longer has its own independent data**. Outputs can mix; exact interleaving dictates the symptom.

This is a **conceptually valid interleaving example** when operations on the same object are unsynchronized, not a measurement from production.

```mermaid
sequenceDiagram
    participant A as Request A
    participant Q as Shared QuoteCalculator
    participant B as Request B
    A->>Q: quote(A) sets currentRequest=A
    A->>Q: computes discount for A
    B->>Q: quote(B) sets currentRequest=B
    B->>Q: updates discount and subtotal for B
    A->>Q: continues calculating from current fields
    Note over A,Q: A can read B's data and produce wrong output
```

### Why `private` and `volatile` Do Not Fix the Root Cause

- `private` restricts access per **Java language rules**; two invocations on the same object still share the field.
- `volatile` aids single-field visibility yet **does not turn the multi-step quote sequence into an atomic operation**.
- `synchronized quote(...)` blocks two concurrent calls into the method on one instance, yet preserves **hidden state and helper-order dependencies**, and does not automatically fit async/reentrant environments.
- Instantiating a fresh object per request reduces sharing, yet if the fields themselves have no reason to live outside the call, **moving to locals** expresses the design more clearly with fewer lifecycle assumptions.

**Do not assume every calculation object is shared.** Check **DI scope, object pools, singletons, threads, callbacks, and call sites** in the actual system.

## 6. Right-Sized Refactoring: Return Data Instead of Writing Temporary Fields

If each quote is an independent calculation, intermediate variables can stay inside the **`quote()` invocation**. Helpers receive the exact inputs they need and **return results**.

### 6.1. Design After: Stateless Calculator

```java
import java.util.Objects;

final class QuoteCalculator {
    QuoteResult quote(QuoteRequest request) {
        Objects.requireNonNull(request, "request");

        long discountVnd = discountFor(
            request.subtotalVnd(),
            request.loyaltyMember()
        );

        long discountedSubtotalVnd =
            request.subtotalVnd() - discountVnd;

        long shippingFeeVnd = shippingFeeFor(
            discountedSubtotalVnd,
            request.zone()
        );

        long payableVnd = Math.addExact(
            discountedSubtotalVnd,
            shippingFeeVnd
        );

        return new QuoteResult(
            request.subtotalVnd(),
            discountVnd,
            shippingFeeVnd,
            payableVnd
        );
    }

    private long discountFor(
            long subtotalVnd,
            boolean loyaltyMember
    ) {
        return loyaltyMember ? subtotalVnd / 10L : 0L;
    }

    private long shippingFeeFor(
            long discountedSubtotalVnd,
            DeliveryZone zone
    ) {
        if (discountedSubtotalVnd >= 500_000L) {
            return 0L;
        }
        return zone == DeliveryZone.LOCAL
            ? 20_000L
            : 35_000L;
    }
}
```

In the example, `QuoteRequest` is a record whose constructor checks `subtotalVnd` and `zone`. `quote()` also verifies the request object is non-null before accessing it.

**What changed in the design:**

- Not a single field retains temporary values across the calculator.
- Intermediate variables live strictly within one call.
- `discountFor()` and `shippingFeeFor()` have **explicit inputs/outputs**, free from hidden field-assignment ordering.
- Outputs are packaged into `QuoteResult` for callers to read.
- An instance holds no **mutable working state**, so it can serve concurrent calculations safely assuming any collaborators it uses are also safe.

**What must not change arbitrarily:** the 10% discount rate, 500,000 VND threshold, 20,000/35,000 VND fees, floor rounding, and input preconditions all follow specification. Changing policies is a **separate behavior change**.

### 6.2. Making Data Flow Explicit

```mermaid
flowchart TD
    A["QuoteRequest"] --> B["discountFor(subtotal, member)"]
    A --> C["QuoteCalculator.quote()"]
    B --> D["discountVnd: local"]
    D --> E["discountedSubtotalVnd: local"]
    E --> F["shippingFeeFor(discountedSubtotal, zone)"]
    F --> G["shippingFeeVnd: local"]
    D --> H["Assemble result"]
    G --> H
    H --> I["QuoteResult: returned to caller"]
```

The diagram does not insist every step must be a separate method. If an expression is tiny and extracting further forces readers to jump across files, keeping locals inline inside one clear function is fine.

## 7. Verifying with Tests: Right Behavior and Independence from Prior Calls

Testing aims to **protect business decisions** and verify that a quote does not depend on whatever quote the service calculated beforehand.

### 7.1. Boundary Case Table

| Input | Discount | Post-Discount Subtotal | Shipping Fee | Payable Total |
| --- | ---: | ---: | ---: | ---: |
| 100,000 VND, non-member, LOCAL | 0 VND | 100,000 VND | 20,000 VND | 120,000 VND |
| 100,000 VND, non-member, OTHER | 0 VND | 100,000 VND | 35,000 VND | 135,000 VND |
| 500,000 VND, non-member, LOCAL | 0 VND | 500,000 VND | 0 VND | 500,000 VND |
| 500,000 VND, member, LOCAL | 50,000 VND | 450,000 VND | 20,000 VND | 470,000 VND |
| 600,000 VND, member, OTHER | 60,000 VND | 540,000 VND | 0 VND | 540,000 VND |
| 0 VND, non-member, OTHER | 0 VND | 0 VND | 35,000 VND | 35,000 VND |

**Why might 500,000 VND not get free shipping for a member?** In the **illustrative specification**, the threshold applies to the **post-discount subtotal**, not the initial subtotal. This is a business assumption to clarify before refactoring; the two interpretations produce different behavior.

### 7.2. JUnit 5 Unit Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class QuoteCalculatorTest {
    private final QuoteCalculator calculator = new QuoteCalculator();

    @Test
    void appliesLoyaltyDiscountBeforeFreeShippingThreshold() {
        QuoteResult actual = calculator.quote(
            new QuoteRequest(500_000L, true, DeliveryZone.LOCAL)
        );

        assertEquals(50_000L, actual.discountVnd());
        assertEquals(20_000L, actual.shippingFeeVnd());
        assertEquals(470_000L, actual.payableVnd());
    }

    @Test
    void waivesShippingExactlyAtThresholdWithoutDiscount() {
        QuoteResult actual = calculator.quote(
            new QuoteRequest(500_000L, false, DeliveryZone.OTHER)
        );

        assertEquals(0L, actual.discountVnd());
        assertEquals(0L, actual.shippingFeeVnd());
        assertEquals(500_000L, actual.payableVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new QuoteRequest(-1L, false, DeliveryZone.LOCAL)
        );
    }

    @Test
    void oneCallDoesNotDependOnPreviousQuote() {
        QuoteRequest first =
            new QuoteRequest(100_000L, false, DeliveryZone.LOCAL);
        QuoteRequest second =
            new QuoteRequest(600_000L, true, DeliveryZone.OTHER);

        QuoteResult before = calculator.quote(first);
        calculator.quote(second);
        QuoteResult after = calculator.quote(first);

        assertEquals(before, after);
        assertEquals(120_000L, after.payableVnd());
    }
}
```

The final test demonstrates **independence from prior calls** on chosen cases. It can catch unreset fields in some situations, yet **does not prove a field-based implementation always races or an arbitrary implementation is thread-safe**.

### 7.3. Testing Concurrency Appropriately

When `QuoteCalculator` is used as a singleton or shared service, you can run parallel calls with distinct inputs and compare outputs. However:

- A stress test passing repeatedly **does not prove absence of races**.
- A test with `Thread.sleep()` relies on OS scheduling and struggles to reproduce bugs deterministically.
- Barriers/hooks can be used in test environments to force controlled interleaving, yet never ship hooks into production just to "prove" a smell.
- Most importantly, inspect **which mutable fields are shared** and the **thread-safety contract** of every dependency used.

In the refactored version, the calculator holds no per-call state, so the risk of **overwriting working state between two calls** is eliminated structurally. That does not automatically guarantee external services and databases are concurrency-safe.

## 8. Extract Method Does Not Mean Creating Parameterless Helpers

A common mistake when addressing **Long Method** is splitting long code into helpers while turning all inputs into fields.

### Before: Data Dependencies Hidden

```java
private long subtotalAfterDiscountVnd;
private long shippingFeeVnd;

private void calculateShipping() {
    shippingFeeVnd = subtotalAfterDiscountVnd >= 500_000L
        ? 0L
        : 30_000L;
}
```

To call `calculateShipping()` properly, callers must know `subtotalAfterDiscountVnd` was already set. The method signature says nothing about that.

### After: Helper States Required Data Explicitly

```java
private long calculateShippingFee(long subtotalAfterDiscountVnd) {
    return subtotalAfterDiscountVnd >= 500_000L
        ? 0L
        : 30_000L;
}
```

Now the output is a return value with no side effect writing to a field. Readers can understand the helper without knowing the object's full internal state.

### Naming by Business Meaning

A method like `calculateStep2()` still hides its role. Names like `shippingFeeFor(...)` or `discountFor(...)` help readers grasp the decision being extracted.

Conversely, avoid extracting an obvious one-liner into a `SimpleCalculationHelper` class just for "clean code". Extract when you **get a helpful name, lower complexity, or create a clear place to verify/edit a rule**.

## 9. When Multiple Intermediate Variables Must Travel Together

Passing three or four values is not always wrong. Yet when several values form **one meaningful concept**, a small data type is worth considering.

### 9.1. Returning a Record for Structured Results

Suppose a discount step needs to return both the **discount amount** and the **discounted subtotal**:

```java
record DiscountBreakdown(
    long discountVnd,
    long discountedSubtotalVnd
) {}

private DiscountBreakdown applyLoyaltyDiscount(
        long subtotalVnd,
        boolean loyaltyMember
) {
    long discountVnd = loyaltyMember ? subtotalVnd / 10L : 0L;
    return new DiscountBreakdown(
        discountVnd,
        subtotalVnd - discountVnd
    );
}
```

Such a record helps when:

- Two values are always consumed together as **one clearly defined calculation step**.
- The group name expresses a business outcome.
- It avoids "output parameters" or writing to temporary fields just to return two values.
- Tests and callers become easier to read.

However, if the two values are used only in **one short, readable function**, adding `DiscountBreakdown` may not pay off. Two local variables may be fine.

### 9.2. Do Not Create a Giant `CalculationContext`

An easy misstep is creating:

```java
final class PricingContext {
    long subtotalVnd;
    long discountVnd;
    long shippingFeeVnd;
    long taxVnd;
    long payableVnd;
    boolean isVip;
    boolean isPreview;
    // Every step reads and writes freely.
}
```

If this is merely a mutable bag of data traveling across services, you have **moved temporary fields from one class to another** without resolving ownership or lifetime.

Distinguish:

- **Value object**: holds meaningful, immutable data with clear contracts.
- **Request DTO**: describes inputs of a use case; does not need every intermediate value.
- **Local calculation result**: represents one step's outcome, usually immutable.
- **Mutable context**: can fit inside a complex algorithm with an explicit owner and short lifetime, yet write access must stay controlled.

A "context" object lacking invariants that anyone can write to **is not automatically better than the original temporary fields**.

## 10. When to Use Method Object / Extract Class?

Some methods are genuinely long, with many truly interdependent intermediates. Passing ten arguments to every helper hurts API readability; then a **Method Object** (one object per execution) or **Extract Class** with dedicated responsibility is worth weighing.

### 10.1. Method Object Idea: One Instance per Calculation

Unlike a long-lived `QuoteCalculator` keeping fields across requests, a method object can be instantiated **exclusively for one calculation** and never shared with other calls:

```java
final class QuoteComputation {
    private final QuoteRequest request;

    QuoteComputation(QuoteRequest request) {
        this.request = java.util.Objects.requireNonNull(request);
    }

    QuoteResult compute() {
        long discountVnd = request.loyaltyMember()
            ? request.subtotalVnd() / 10L
            : 0L;

        long discountedSubtotalVnd =
            request.subtotalVnd() - discountVnd;

        long shippingFeeVnd =
            discountedSubtotalVnd >= 500_000L
                ? 0L
                : (request.zone() == DeliveryZone.LOCAL
                    ? 20_000L
                    : 35_000L);

        return new QuoteResult(
            request.subtotalVnd(),
            discountVnd,
            shippingFeeVnd,
            Math.addExact(discountedSubtotalVnd, shippingFeeVnd)
        );
    }
}
```

This object holds **immutable input** while intermediates stay inside `compute()`. It merely illustrates isolating a single computation, **not a recommendation to create a new class for this simple formula**.

Method Object can pay off if:

- The algorithm is genuinely long with many coordinated steps, and a dedicated class clarifies responsibility.
- Multiple helpers need shared access to data **whose lifetime is exactly one calculation**.
- Instances are never shared or reused unsafely.
- Tests and contracts cover the create → compute → return cycle.
- The cost of an extra class is lower than gains in responsibility clarity and readability.

**Note:** Even a Method Object with temporary fields can become hard to maintain if `compute()` can be called repeatedly, exposes invalid state, or sits inside a singleton. The name "method object" does not grant immunity from ownership rules.

### 10.2. Extract Class for Responsibilities with Distinct Lifetimes

A `ShippingFeePolicy` class owning **fee rules** differs from a class merely holding `temp1, temp2`. It has a clear responsibility and reason to change.

If discounting, shipping fees, and taxes follow independent policies, extract corresponding policies. Never create a class for every line of math just to avoid passing local variables.

### 10.3. Do Not Merge Independent Rules Just Because They Share a Number

Two policies might both use a 10% rate today yet be owned by different business teams. Merging them into one shared helper without checking **reasons to change** can introduce coupling and **Shotgun Surgery** when one policy shifts.

Conversely, steps that genuinely share **one unified rule** should not be duplicated merely because an old Method Object was removed.

## 11. Which States Should Truly Be Fields?

A field is appropriate when **it belongs to state with a clear lifecycle and responsibility**.

| Case | Why a Field May Be Reasonable | What Must Be Protected |
| --- | --- | --- |
| `ShoppingCart.lines` | Cart owns the lines being edited | Mutate only via valid actions, do not expose mutable collections |
| `Order.status` | Order has lifecycle and state transitions | Disallow arbitrary status assignment by callers |
| `Parser.cursor` | Parsing session tracks read position across steps | Single-session lifetime, no improper sharing |
| `Builder.items` | Builder accumulates data prior to completing config | Pre/post-build rules, no arbitrary sharing |
| Keyed/versioned cache | Recomputing is expensive and cache has an owner | Invalidation, thread safety, capacity bounds |
| Session/transaction state | State must persist across a sequence of actions | Scope, cleanup, rollback, access control |
| Per-call `QuoteCalculator.discountVnd` | Usually **unneeded** outside the call | Consider locals or immutable results |

Caution: a stateful parser is **not automatically thread-safe**. If a framework shares a parser across requests, verify how it is used; usually one parser instance per parsing session is far easier to reason about.

### Caches Are Not Storage for Ownerless Temporary Data

A `cachedSubtotalVnd` field may be necessary when summing is costly, yet it requires **update/invalidation rules**; it must not become a slot to "leave the last run's result around for next time".

Caching is a design with **consistency and lifetime contracts**. Naming a temporary field "cache" is not proof that it belongs.

## 12. Replace Temp with Query: Use Conditionally

Another refactoring technique replaces a temporary variable with a named pure query:

```java
long subtotalAfterDiscountVnd() {
    return subtotalVnd - discountVnd;
}
```

However, on an object holding `subtotalVnd` and `discountVnd` fields, this method can still depend on hidden state. **Replace Temp with Query does not fix Temporary Field** if the query merely wraps two hard-to-track mutable fields.

Pure parameterized version:

```java
long subtotalAfterDiscountVnd(
        long subtotalVnd,
        long discountVnd
) {
    return subtotalVnd - discountVnd;
}
```

This can be easier to reason about when the same computation appears in multiple places with identical meaning. In a short function, direct subtraction and two local variables may be clearer than a one-line helper.

### Risks of Recomputing

Do not mechanically replace every local with a query if the query:

- Is CPU-expensive or triggers I/O queries.
- Has side effects, or depends on time, randomness, or external state.
- Can return different values across calls.
- Participates in a calculation requiring **one consistent snapshot**.

In those cases, keeping **one precomputed local** or an immutable snapshot is safer.

Example:

```java
long rateAtQuoteTime = exchangeRateProvider.currentRate();
// Use the same rateAtQuoteTime throughout the calculation per contract.
```

Replacing the local with repeated `currentRate()` calls can alter behavior if exchange rates update mid-calculation.

**The goal is reducing unnecessary state, not eliminating every intermediate variable.**

## 13. Concurrency Is Not the Only Reason

Many people treat Temporary Field as a problem only when services are shared across threads. In fact, **even on a single thread**, temporary fields create confusion.

### 13.1. Partial Initialization

```java
void calculate(boolean includeShipping) {
    discountVnd = calculateDiscount();
    if (includeShipping) {
        shippingFeeVnd = calculateShipping();
    }
    payableVnd = subtotalVnd - discountVnd + shippingFeeVnd;
}
```

If `shippingFeeVnd` is not reset when `includeShipping=false`, a new call can read **the old fee**. Switching to explicit local variables assigned along every path eliminates the bug.

### 13.2. Order Dependencies

A helper `calculatePayable()` reading `discountedSubtotalVnd` and `shippingFeeVnd` cannot express the precondition that both values were updated. When someone calls it out of order, the compiler stays silent.

Replacing with:

```java
long payableVnd = Math.addExact(
    discountedSubtotalVnd,
    shippingFeeVnd
);
```

makes data requirements visible in the same scope. If using a helper, pass the values explicitly.

### 13.3. Wrong Class Holding Responsibility

An `OrderController` might hold a temporary `currentDiscount` field just to pass it conveniently to `PaymentService`. If discount rules belong to pricing policy, the controller has the wrong reason to change.

The solution may be returning a `PricingResult` from the policy and passing the verified result to payment—not just shifting the field from controller to payment service.

### 13.4. Retaining Sensitive Data Too Long

A field holding tokens, temporary passwords, or payment details can outlive actual need and linger in heap, logs, or dumps. Narrower scope **can** reduce exposure surface, though it does not mean Java wipes sensitive memory immediately upon leaving scope.

Never claim local variables are a complete security control. Follow proper data-protection contracts and secrets management practices.

## 14. Distinguishing "Passing Data" from "Passing Dependencies"

An intermediate variable like `discountVnd` is **calculation data**. A `ShippingFeePolicy` is a **dependency the component uses to decide rules**. The two should not necessarily be passed the same way.

Example:

```java
final class QuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    QuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = shippingFeePolicy;
    }

    QuoteResult quote(QuoteRequest request) {
        // discount/total/shippingFee variables are local per call.
        // ShippingFeePolicy is a stable dependency of the service.
        throw new UnsupportedOperationException("Structure illustration");
    }
}
```

**Constructor injection** fits when a policy is a stable dependency of the service across its lifetime. Meanwhile, `subtotalVnd` or `discountVnd` vary per request, so **do not put them into singleton fields just for helpers to read**.

Practical options:

| Need | Passing Mechanism to Consider |
| --- | --- |
| One step needs one or two temporary values | **Function parameters + return value** |
| Multiple values together form one named outcome | **Returned record/value object** |
| A use case has cohesive inputs | **Request/parameter object** |
| Stable policy/dependency in a service | **Constructor injection** |
| Context varying per request/tenant | **Method argument or request-scoped object** |
| Large algorithm with single-run state | Lifecycle-bounded **Method Object** |
| Business state with identity and transitions | **Entity/aggregate** with owner |
| Genuinely shared state across workers/processes | Appropriate **owner + transaction/snapshot/version** |

Avoid both extremes:

- **Everything as fields:** creates hidden dependencies and overly broad scope.
- **Everything as parameters on every function:** leads to **Long Parameter List** and threading unrelated data through layers.

Give **each component exactly what it needs**, and introduce grouping types only when a real concept exists.

## 15. Evidence from Source Code, Tests, History, and Metrics

A useful diagnosis needs a testable hypothesis:

> "`QuoteCalculator` stores five values used only within a single `quote()` call as fields. Helpers depend on assignment order, while instances can be DI-managed and shared. I will inspect instantiation sites, every field read/write site, test error paths, and verify state across two calls before switching to locals and parameterized helpers."

### 15.1. Reading Code and Callers

Investigate:

1. Is the field **initialized at object construction** or only when a method runs?
2. Are there phases where the field is `null` or holds stale results?
3. How many methods assign/read the field, and what order is required?
4. Does the field name tie to **a business entity persisting over time**, or merely a calculation step?
5. Are objects created **per request, per task, per transaction**, or singleton/shared?
6. Are there error paths, callbacks, or recursion allowing re-entry before the first run ends?
7. Is the field accessed by frameworks, reflection, serialization, or external APIs?
8. If moved to locals, how many helpers must receive it, and would signatures bloat?

Do not search only for `private long`: temporary fields can be `String`, `List`, `Map`, DTOs, `boolean` states, object references, or a `QuoteRequest` itself parked in a field.

### 15.2. Field Matrix to Reveal True Lifetimes

Record for each field:

| Suspect Field | When Valid | Writing Method | Reading Method | Proposed Owner and Scope |
| --- | --- | --- | --- | --- |
| `currentRequest` | Start of each `quote()` | `quote()` | Helpers and return | Parameter of `quote()` |
| `discountVnd` | After discount step | `calculateDiscount()` | Downstream steps | Local or return value |
| `discountedSubtotalVnd` | After subtotal step | Subtotal helper | Fee and final total helpers | Local |
| `shippingFeeVnd` | After fee step | Fee helper | Total helper, return | Local |
| `payableVnd` | After final total step | Total helper | Return | Local |
| `ShoppingCart.lines` | Throughout cart lifecycle | Cart actions | Cart and snapshots | Cart field if invariants hold |

The table helps separate **computation scope** from **state needing to survive across calls**.

### 15.3. Before and After Tests

The test suite should examine:

- Business rules with boundary inputs.
- Two consecutive calls with differing requests.
- Mid-calculation failure followed by processing a new request.
- Behavior on branches that skip computing certain temporary values.
- Reusing the same instance matching real DI scope.
- When thread-sharing is possible: appropriate tests plus structural inspection of shared state.

Especially, **regression tests for existing behavior** must not be deleted just because an algorithm became pure functions. If refactoring accidentally alters fees or rounding, catch it explicitly.

### 15.4. Change History

Review commits/PRs and bug reports:

- When was the temporary field added? Was it right after an Extract Method?
- Did previous fixes miss resetting a field, corrupting the next call's output?
- Were there flaky bugs under multiple concurrent requests or parallel tests?
- Did changing one formula force edits across multiple helpers due to shared state?
- Was the field kept for a framework contract or measured performance?

**Do not guess from field names alone.** A field like `currentPosition` can be completely right on a parser, yet suspect inside a stateless calculator.

### 15.5. Metrics to Prioritize, Not Judge Mechanically

| Metric / Signal | Hint | Limitation |
| --- | --- | --- |
| Number of fields used in only one workflow method | May be scratch state | A parser/session also has valid phased workflows |
| Methods reading field before guaranteed assignment | Order dependency and uninitialized state risk | Must trace real code paths, not just getter counts |
| Number of write sites for one field | May lack a clear owner | An entity can have several valid transitions |
| Parameterless helpers reading multiple fields | Hidden input dependencies | Entity methods naturally access fields |
| DI scope and threads touching instance | Race/reentrancy risk | Single-threaded scope avoids races without fixing coupling |
| Order-dependent or reset-heavy tests | Stale data risk | Test fixtures might deliberately test phased lifecycles |
| Cyclomatic/cognitive complexity, LOC | Hard-to-read areas needing review | Does not prove temporary fields are the cause |
| State-related bugs / co-change | Possible real maintenance cost | Depends on sample size, commit reasons, and investigation scope |

There is no threshold like "delete if used in only two helpers" or "create Method Object at three intermediates". **Proof lies in lifecycle, responsibility, and verifiable behavior.**

## 16. Relationships with Other Code Smells

Temporary Field frequently arises when a team treats another smell with an **ill-fitting refactoring**.

| Code Smell | Relationship to Note |
| --- | --- |
| **Long Method** | Splitting a long function by turning all variables into fields creates Temporary Fields and order dependencies |
| **Large Class** | Multiple workflows storing working fields in one class inflate responsibilities and confuse states |
| **Duplicate Code** | Removing fields must not duplicate the same business formula across callers |
| **Feature Envy** | Helpers may manipulate another object's data instead of delegating decisions to the right owner |
| **Shotgun Surgery** | One rule implemented across state-coupled helpers becomes hard to update in sync |
| **Mutable Data** | Long-lived mutable intermediate fields breed dirty state, aliasing, races, and hidden side effects |
| **Global Data** | `static` scratch fields have even wider scope; multiple requests can interfere |
| **Long Parameter List** | Avoiding temporary fields by passing everything through every helper can bloat signatures |
| **Data Clumps** | A group of inputs genuinely belonging together can form a value object; avoid bundling meaningless scratch variables |
| **Lazy Class / Premature Generalization** | Too many one-line helpers/DTOs add complexity even without fields |
| **Comments masking problems** | Comments saying "must call step A before B" may be hiding unclear state dependencies |

One signal does not automatically prove every other smell. Identify **reasons to change and real risks** before picking refactoring scope.

## 17. Safe Refactoring Process

Eight steps to follow:

1. **Scope down to the exact calculation or workflow.** State inputs, outputs, side effects, policies, and when data is valid.
2. **Build a field read/write matrix.** Distinguish values meaningful only in one call from real state needing retention.
3. **Inspect callers and object lifecycle.** Is the instance dedicated or shared; are there reflection, serialization, or framework contracts?
4. **Protect behavior.** Test boundaries, call order, errors, consecutive calls, integrations, and concurrency where relevant.
5. **Move temporary variables to locals.** Helpers accept exact parameters and return values; keep temporary results from escaping scope unnecessarily.
6. **Introduce small types only for clear concepts.** Return records, value objects, policies, or single-calculation Method Objects when readability improves.
7. **Migrate callers and verify.** Re-read code, tests, and contracts; avoid mixing structural edits with business rule changes.
8. **Evaluate stopping point.** Data flow is clear, helpers have no hidden state dependencies, owners make sense, and there is no overengineering.

### Decision Diagram

```mermaid
flowchart TD
    A["Spot field assigned only in certain methods"] --> B{"Has state meaning beyond one call?"}
    B -->|"Yes"| C["Keep field if owner, invariants, and lifecycle are clear"]
    B -->|"No"| D{"Do helpers read field for intermediate data?"}
    D -->|"Yes"| E["Try locals + parameters/return"]
    D -->|"No"| F["Investigate usage and contract further"]
    E --> G{"Too much data traveling together?"}
    G -->|"No"| H["Use locals and clearly named helpers"]
    G -->|"Yes, real concept"| I["Consider record/value object"]
    G -->|"Yes, complex algorithm"| J["Consider single-use Method Object"]
    H --> K["Test behavior, state isolation, runtime"]
    I --> K
    J --> K
    C --> K
    F --> K
    K --> L{"Clearer and behavior correct?"}
    L -->|"Yes"| M["Stop, note remaining risks"]
    L -->|"No"| N["Re-examine cause, do not refactor mechanically"]
```

Not every branch in the diagram needs execution. For a simple local variable, **leaving it as-is** is usually best.

## 18. Misconceptions to Avoid

1. **"To Extract Method, all variables must become fields."** You can pass parameters and return results cleanly.
2. **"Parameterless helpers are clean code."** If helpers read a pile of temporary fields, real dependencies are merely hidden.
3. **"Private fields cannot race."** Two invocations on the same instance still share that field.
4. **"`volatile` prevents data mixing across requests."** Single-field visibility does not protect an entire calculation sequence.
5. **"Adding `synchronized` eliminates Temporary Field."** It may prevent some interleaving yet retains coupling, confusing lifecycles, and hidden side effects.
6. **"Creating a new object per request is always good enough."** Safer, yet still check contracts, allocation cost, and algorithm clarity.
7. **"Just create a `CalculationContext`."** A shared mutable bag may simply shift the smell to another class.
8. **"Every field used once is redundant."** Fields serving frameworks, parsers, builders, or state machines can be valid.
9. **"Replacing locals with queries is always better."** Queries can be expensive, side-effecting, or return different values over time.
10. **"Records are always deeply immutable."** Records are shallowly immutable per component reference; if holding a mutable `List`, contents can still change.
11. **"An A–B–A call test proves thread safety."** It verifies inter-call state cleanup, not all concurrent schedules.
12. **"Removing fields is a chance to tweak money formulas."** Separate refactoring from business changes and verify rounding.
13. **"Every variable should become a parameter of every step."** Causes Long Parameter List and leaks unrelated data.
14. **"Every line of calculation needs a class."** Tiny structures without real responsibility add reading overhead.
15. **"A `cachedTotal` field is automatically a valid cache."** Requires refresh policies, consistency, measured gains, and ownership.
16. **"Fewer fields always means better design."** An entity must store real state; aim for proper ownership and scope.

## 19. Applied Exercises

### Scenario A — Extract Method into Four Helpers

```java
final class FeeCalculator {
    private long subtotal;
    private long discount;
    private long shipping;

    long calculate(long input, boolean member) {
        subtotal = input;
        calculateDiscount(member);
        calculateShipping();
        return subtotal - discount + shipping;
    }

    private void calculateDiscount(boolean member) {
        discount = member ? subtotal / 10L : 0L;
    }

    private void calculateShipping() {
        shipping = subtotal - discount >= 500_000L
            ? 0L : 30_000L;
    }
}
```

Questions:

1. Which fields serve only a single call?
2. If two requests share the calculator, which data can interleave?
3. How would you change the signatures of `calculateDiscount` and `calculateShipping`?
4. Which tests protect the exact threshold and discount-application order?
5. If code is always invoked once on a fresh object, is the smell still worth fixing? Why?

**Hint:** turn helpers into functions receiving the **exact data needed** and returning values, then evaluate whether the outer class is still needed.

### Scenario B — Parser with `cursor` Field

```java
final class CsvParser {
    private int cursor;
    private String input;

    void begin(String raw) {
        input = raw;
        cursor = 0;
    }

    String nextToken() {
        // Read from cursor and advance position.
        return "...";
    }
}
```

Questions:

1. Is `cursor` a Temporary Field simply because it is unused outside a parsing session?
2. Is the parser's lifecycle clearly described?
3. If the same parser is shared across two threads or two nested parses, what risks arise?
4. When should a state machine stay, vs using `parse(String)` returning a result to avoid cross-call state?

**Hint:** a field existing only within **a session with an explicit contract** can be sound design; the key lies in actual ownership and scope.

### Scenario C — Temporary Field Forgotten During Reset

```java
void price(boolean includeTax) {
    discountedTotalVnd = subtotalVnd - discountVnd;
    if (includeTax) {
        taxVnd = computeTax(discountedTotalVnd);
    }
    payableVnd = discountedTotalVnd + taxVnd;
}
```

Questions:

1. What happens if the previous call had `includeTax=true` and the next has `false`?
2. What is the minimal fix within one function?
3. Should `taxVnd` become a local assigned on every path?
4. Could any contract require keeping finalized tax for historical invoices?
5. How do you separate refactoring from fixing the tax-calculation bug?

**Hint:** per-call locals assigned across all paths eliminate dependence on prior runs; however, changing behavior on a previously buggy case must be documented and tested separately.

### Scenario D — Method Object with Dedicated Lifecycle

A document processor has over ten steps and many intermediates, yet each document is processed by a freshly constructed `DocumentComputation` instance discarded after returning the result.

Questions:

1. What evidence indicates this is a **valid Method Object**, rather than a class holding pointless temporary fields?
2. Which invariants must hold between steps?
3. If you discover instances can be re-invoked or run in parallel, what must change?
4. When should small immutable results replace mutable fields?
5. If splitting further obscures the algorithm, where is the stopping point?

### Scenario E — Total Amount Cache

A shopping cart has many lines and summing is noticeably expensive. The team wants to cache `subtotalVnd` as a field.

Questions:

1. Who is permitted to modify line items?
2. Where is the cache refreshed or invalidated?
3. If callers receive a mutable list and mutate it themselves, is the cache still trustworthy?
4. Should performance be measured before caching?
5. How do you distinguish a **contracted derived cache** from a **temporary field used to pass data**?

### Synthesis Exercise: Building an Investigation Dossier for a Field

Pick a field currently used to pass a value between two helpers and fill out the table:

| Question | Content to Record |
| --- | --- |
| Suspect field | Name, type, definition site |
| Lifetime | When first assigned, when it loses meaning |
| Readers/writers | Which methods read and write, under what conditions |
| Owner | Real object state or single-execution temporary data |
| Callers and DI scope | Dedicated instance or shared across requests/threads |
| Invariants | Which values must stay consistent with each other |
| Needed tests | Boundaries, two consecutive calls, error paths, concurrency if any |
| Counter-evidence | Why the field might be a valid parser/session/cache |
| Proposal | Local + return, parameter object, Method Object, or keep field |
| Cost | More parameters/helpers/classes? Performance/contract impact? |
| Stopping point | Clear data flow, right behavior, sensible owner |

Write a conclusion **KEEP FIELD / MOVE TO LOCAL / EXTRACT LIFECYCLE OBJECT / NEED MORE EVIDENCE**, accompanied by two or three concrete reasons.

Concluding **keep field** is completely valid if the field is genuine state with a clear owner and introduces no unnecessary hidden dependencies.

## Key Takeaways

**Do not turn every intermediate variable into a field just so helpers can access it easily.** Temporary variables of a calculation belong in a reasonably small scope, while helpers should accept **exact inputs and return exact results**. Use fields only when data genuinely belongs to object state or a processing session with clear lifecycle, ownership, and invariants. When data needs grouping, prefer named concepts with contracts over a shared mutable `CalculationContext`. Verify via callers, tests, history, metrics, and concurrency conditions; refactor for **readability, modifiability, and avoiding hidden state**, not to minimize field counts at any cost.
