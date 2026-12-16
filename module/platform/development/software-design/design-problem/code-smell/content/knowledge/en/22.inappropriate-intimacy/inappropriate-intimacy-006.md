# Evaluating Object Composition Instead of Detail-Exposing Inheritance

## Lesson Objectives

After this lesson, you will be able to:

- Identify **Inappropriate Intimacy** (excessive dependence on internal details) between a subclass and superclass, especially when the subclass accesses or mutates `protected` fields, depends on base-method call ordering, or relies on undocumented invariants.
- Distinguish **inheritance expressing an "is-a" relationship** from **inheritance used solely for code reuse**; evaluate *substitutability* by contract, not just `extends` syntax.
- Sketch designs using **object composition and delegation**: an object uses a collaborator through a clear contract rather than inheriting another class's state and implementation methods.
- Identify what belongs in **entities/value objects**, what belongs in **policies**, and what is the **orchestration** duty of a service.
- Verify changes with **tests, boundary data, change history, runtime config, public APIs, and dependency metrics**, avoiding mechanical refactorings that break behavior.
- Know when to **keep inheritance** due to true classification contracts, frameworks, or confirmed extension points, and when composition only adds an unnecessary layer.

## 1. The Nature of Inappropriate Intimacy in Inheritance

A class can become overly coupled to another class when it knows and manipulates many **implementation details** that the other class ought to protect itself. With inheritance, this commonly happens when a subclass uses the superclass's `protected` fields or helpers as part of its own computation.

Example:

```java
class BaseShippingCalculator {
    protected long baseFeeVnd;
    protected long feePerKgVnd;
}

class ExpressShippingCalculator extends BaseShippingCalculator {
    ExpressShippingCalculator() {
        baseFeeVnd = 40_000L;
        feePerKgVnd = 13_000L;
    }
}
```

The subclass knows **two specific fields** of the superclass and how they participate in the calculation. If the superclass changes how rates are stored, groups both fields into an immutable type, or adds a new condition, the subclass may break or have to change too.

This manifests **Inappropriate Intimacy**: code reuse ties the subclass to **internal structure** instead of a stable contract.

> The important question is not "Is `extends` used?" but **"How much must the subclass know about *how* the superclass works, rather than *what* the superclass promises?"**

Not every `protected` member or `override` is a smell. A framework may intentionally provide stable hooks for subclasses to extend. What warrants investigation is the **scope of internal knowledge, level of dependence, and impact when one side changes**.

## 2. How Do Inheritance and Object Composition Differ?

### 2.1. Inheritance: a subclass is a specialized type of the superclass

In Java:

```java
class Child extends Parent {
    // May override permitted methods.
}
```

The subclass takes on a type relationship with `Parent` and can inherit behavior. This fits best when:

- The subclass genuinely satisfies **the parent type's contract**.
- Callers expecting `Parent` can still use `Child` without violating contract assumptions.
- Extension points are clearly designed and stable.
- Changes to the superclass have an understandable and controllable blast radius.

Inheritance is not merely "a way to reuse methods without copying code." It establishes a **type and substitutability commitment**.

### 2.2. Composition: an object has and uses another object

```java
final class DeliveryQuoteService {
    private final ShippingFeePolicy policy;

    DeliveryQuoteService(ShippingFeePolicy policy) {
        this.policy = policy;
    }

    long feeVnd(ShippingBatch batch) {
        return policy.feeVnd(batch);
    }
}
```

Here `DeliveryQuoteService` **has a dependency** on `ShippingFeePolicy`; it is not a subtype of policy. The service only needs to know the **promised method**, and does not inherit the policy's fields, constructors, helpers, or implementation lifecycle.

Potential benefits:

- Swap policy implementations without editing orchestration code.
- Isolate fee rules from a list of `protected` fields.
- Test policies and coordination independently.
- Select implementations where dependencies are wired (*composition root*).
- Limit coupling between the service's lifecycle and the policy's internal state.

Yet composition has costs too: extra objects, dependency injection, navigating across more classes, and sometimes an unnecessary forwarding layer. **Do not replace every `extends` with an interface + factory + registry.**

### 2.3. Brief comparison

| Criterion | Inheritance | Composition |
| --- | --- | --- |
| Primary relationship | **is-a**: subclass is a subtype | **has-a/uses-a**: an object uses a collaborator |
| Reuse | Inherit/override implementation | Call through another object's methods or contract |
| Dependence on internal structure | Can increase if using `protected` fields/hooks | Can decrease with narrow interfaces and good encapsulation |
| Changing variants at runtime | Usually fixed by instance type | Can pick or supply policies by lifecycle |
| Substitutability contract | Must consider parent type expectations | Consider dependency's contract |
| Cost | Can create hard-to-change hierarchies | Can add extra collaborators/forwarders |
| When appropriate | True taxonomies, stable framework extensions | Policies, algorithms, or dependencies changing independently |

**Composition and polymorphism are not mutually exclusive**: an interface with multiple implementations can be used *via composition* inside a service.

## 3. Signs a Subclass Knows Too Much

Read the superclass, subclass, and callers together. Common signals include:

### 3.1. Subclass mutates multiple `protected` fields

```java
class ExpressCalculator extends StandardCalculator {
    ExpressCalculator() {
        this.baseFeeVnd = 40_000L;
        this.perKgVnd = 13_000L;
        this.roundingMode = 1;
    }
}
```

The subclass must understand what each field represents, whether fields relate to one another, and when to assign them. If the superclass adds an invariant "per-kg fee cannot be negative," the subclass can bypass that invariant via direct field assignment.

Still, a `protected` field is a sign **worth reviewing**, not automatically a bug. Inspect the superclass's extension contract.

### 3.2. Overrides depend on `super` call ordering

```java
@Override
long calculate() {
    super.prepareWeight();
    long weight = cachedWeightGrams;
    return calculateExpressFee(weight);
}
```

This is **sketch code**. The subclass must know `prepareWeight()` writes into `cachedWeightGrams` before fees can be computed. If the superclass changes its caching mechanism or when weight is recalculated, the subclass may read stale data.

A hook with a clear contract like `protected calculateFee(BillableWeight weight)` can be better than relying on helper side effects.

### 3.3. Overriding nearly the entire algorithm

If a subclass overrides most of the superclass's methods to avoid unsuitable logic, inheritance may be used **merely to reuse a few lines**. Consider extracting the shared part into a collaborator instead.

### 3.4. Superclass edits force multiple subclasses to change

One change to data structures, caching, or call ordering in the superclass forces simultaneous edits across many subclasses, even though **their business rules have not changed**. This can be the cost of a **fragile base class** and connects to **Shotgun Surgery**.

Yet changing together does not prove bad design by itself: if a shared contract genuinely changes, valid subtypes must update too.

### 3.5. Subclass accesses internals deeply via getters or aliases

Even when every field is `private`, a superclass might return a mutable collection via a getter, letting subclasses mutate elements:

```java
List<Parcel> parcels = base.internalParcels();
parcels.clear();
```

If a getter returns internal data directly, changing `protected` to `private` **is not enough**; determine how to protect ownership and prevent aliasing.

### 3.6. Inheriting to "borrow code" without an is-a type relationship

An **EXPRESS** fee calculation is not necessarily a version of **STANDARD**. Using `extends StandardShippingCalculator` solely to inherit `base + kilograms × rate` can misrepresent the domain model.

Similarly, `CsvExporter extends PdfExporter` just to reuse file-writing code can signal a wrong relationship, even though both export reports.

## 4. Running Example: Express Inheriting from Standard

Suppose an application calculates shipping fees for a shipment/package, with these **illustrative rules**:

- Each `Parcel` has a positive integer weight in **grams** and a `fragile` flag.
- A shipment request must contain at least one parcel.
- Billable weight equals **total grams across all parcels rounded up to whole kilograms**.
- **STANDARD** delivery: **20,000 VND** base fee, plus **7,000 VND per billable kg**.
- **EXPRESS** delivery: **40,000 VND** base fee, plus **13,000 VND per billable kg**.
- If the shipment has at least one fragile parcel, **EXPRESS** adds **15,000 VND**, whereas STANDARD does not.
- Arithmetic uses `long` with overflow checks; there are no discounts, taxes, delivery zones, or insurance in this example.

This is a **practice specification for refactoring**, not real carrier pricing rules. When applying to a real system, confirm rounding rules, volumetric weight, tariff effective dates, and exception handling.

### 4.1. Data type for a parcel

Example in Java 17:

```java
record Parcel(long weightGrams, boolean fragile) {
    Parcel {
        if (weightGrams <= 0L) {
            throw new IllegalArgumentException(
                "Parcel weight must be positive"
            );
        }
    }
}
```

The record contains only primitives, so a validly constructed parcel **cannot be mutated directly** through mutable fields.

### 4.2. Before: standard class holds both data and algorithm

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

class LegacyStandardShippingFee {
    protected final List<Parcel> parcels = new ArrayList<>();
    protected long baseFeeVnd = 20_000L;
    protected long feePerKgVnd = 7_000L;

    void addParcel(Parcel parcel) {
        parcels.add(Objects.requireNonNull(parcel, "parcel"));
    }

    long quoteVnd() {
        if (parcels.isEmpty()) {
            throw new IllegalArgumentException("Empty shipment");
        }

        long totalGrams = 0L;
        for (Parcel parcel : parcels) {
            totalGrams = Math.addExact(
                totalGrams, parcel.weightGrams()
            );
        }

        long kilograms = totalGrams / 1_000L
            + (totalGrams % 1_000L == 0L ? 0L : 1L);

        return Math.addExact(
            baseFeeVnd,
            Math.multiplyExact(kilograms, feePerKgVnd)
        );
    }
}
```

This class bundles unrelated roles:

1. A mutable parcel list.
2. The STANDARD tariff.
3. Total weight and rounding formulas.
4. Weight-based pricing logic.

As long as only STANDARD exists, this design may run fine in some contexts. Yet exposing `protected` fields creates an avenue for subtypes to intervene.

### 4.3. EXPRESS class modifies STANDARD's fields

```java
class LegacyExpressShippingFee extends LegacyStandardShippingFee {
    LegacyExpressShippingFee() {
        baseFeeVnd = 40_000L;
        feePerKgVnd = 13_000L;
    }

    @Override
    long quoteVnd() {
        long fee = super.quoteVnd();

        boolean hasFragileParcel = parcels.stream()
            .anyMatch(Parcel::fragile);

        return hasFragileParcel
            ? Math.addExact(fee, 15_000L)
            : fee;
    }
}
```

Why is this a candidate for **Inappropriate Intimacy**?

- `LegacyExpressShippingFee` **knows the names and meanings** of STANDARD's two tariff fields.
- It **directly mutates** the fee state the superclass uses to calculate.
- It must rely on `super.quoteVnd()` using those fields.
- It **directly reads** the `parcels` list managed by the superclass.
- If the superclass changes parcel storage, caching, or fee formulas, EXPRESS can break without any EXPRESS requirement changing.

Plus a modeling question: **is express shipping really a kind of standard shipping, or simply another fee policy?**

### 4.4. Results under illustrative requirements

A batch with two parcels:

- Parcel A: 750 grams, not fragile.
- Parcel B: 1,300 grams, fragile.
- Total: **2,050 grams**, rounded up to **3 billable kg**.

Results:

| Delivery mode | Formula | Fee |
| --- | --- | ---: |
| STANDARD | 20,000 + 3 × 7,000 | **41,000 VND** |
| EXPRESS | 40,000 + 3 × 13,000 + 15,000 | **94,000 VND** |

Numerically, the before-refactoring code calculates accurately. The code smell lies in **structural coupling and change risk**, not necessarily in the current arithmetic.

## 5. Does the Inheritance Relationship Fit the Contract?

Before altering the design, answer two groups of questions: **is-a** and **substitutability**.

### 5.1. Is "EXPRESS is a STANDARD" semantically true?

If a method takes `LegacyStandardShippingFee` under a contract "always applies the standard tariff," passing `LegacyExpressShippingFee` violates caller assumptions:

```java
long standardFeeForOneKg(LegacyStandardShippingFee calculator) {
    calculator.addParcel(new Parcel(1_000L, false));
    return calculator.quoteVnd();
}
```

The caller may expect **27,000 VND** under STANDARD rates, yet passing an EXPRESS subclass returns **53,000 VND**.

That violates substitutability **if** the parent type promised the STANDARD tariff. If the parent type only promised "returns a fee according to an implementation-chosen tariff," different numbers could still be valid. You must inspect the **actual contract**, not guess from class names or price differences alone.

### 5.2. Liskov Substitution Principle (LSP) as a practical question

The substitution principle suggests:

> When callers operate through a parent type, substituting a subtype instance must not break valid expectations regarding **preconditions, postconditions, and invariants**.

In the example, ask:

- Did the parent type promise a specific standard tariff?
- Is having at least one parcel before quoting a precondition for every implementation?
- Is `quoteVnd()` a read-only operation, or can it mutate state?
- Is the fee always non-negative and calculated from a snapshot of the parcels?
- If the parent permits adding parcels after quoting, must subtypes preserve that behavior?
- Do external consumers rely on `ExpressShippingFee` being a `StandardShippingFee`?

**Do not diagnose LSP merely because a subclass overrides a method.** You can evaluate it only when you know the contracts of the parent type and callers.

### 5.3. Independent responsibilities often suit composition

In the example, **tariff selection rules** vary independently from **shipment contents** and **quote creation**. A design with `ShippingBatch`, `ShippingFeePolicy`, and `DeliveryQuoteService` can express those boundaries more clearly.

## 6. Separating the Data Source: Shipment Owns the Parcel List

The first step is not creating dozens of interfaces; determine **who owns the data**.

```java
import java.util.List;
import java.util.Objects;

record ShippingBatch(List<Parcel> parcels) {
    ShippingBatch {
        Objects.requireNonNull(parcels, "parcels");
        if (parcels.isEmpty()) {
            throw new IllegalArgumentException("Empty shipment");
        }
        parcels = List.copyOf(parcels);
    }

    long totalWeightGrams() {
        long grams = 0L;
        for (Parcel parcel : parcels) {
            grams = Math.addExact(grams, parcel.weightGrams());
        }
        return grams;
    }

    long billableKilograms() {
        long grams = totalWeightGrams();

        long whole = grams / 1_000L;
        long extra = grams % 1_000L == 0L ? 0L : 1L;

        return Math.addExact(whole, extra);
    }

    boolean hasFragileParcel() {
        return parcels.stream().anyMatch(Parcel::fragile);
    }
}
```

A `ShippingBatch`:

- Accepts only non-empty parcel lists.
- Holds a list snapshot unmodifiable through the `List` API.
- Holds immutable `Parcel` elements, so it exposes no mutable element objects in the example.
- Has clear domain-named methods: `totalWeightGrams()`, `billableKilograms()`, `hasFragileParcel()`.
- Owns summing weight and rounding kg, **not pricing policies**.

**Note:** `List.copyOf` is a **shallow** copy. This design is safe here because `Parcel` is immutable. If elements held mutable arrays or collections, element protection would require further care.

**Performance note:** these queries may traverse the list multiple times. For huge batches or latency-sensitive paths, measure and consider owner-managed caching or an immutable `WeightFacts` snapshot. Do not optimize without evidence.

## 7. Extracting Fee Policies: Small Contracts, No Exposed Fields

When STANDARD and EXPRESS are genuinely two supported variants, we can define a named contract:

```java
interface ShippingFeePolicy {
    long feeVnd(ShippingBatch batch);
}
```

Meaning of the contract:

- Input is a validly constructed shipment batch.
- Output is the VND fee under the specific policy.
- Policies do not mutate the batch's parcel list.
- Arithmetic errors or invalid data must be handled per defined contract.
- Callers do not need to know how base fees or per-kg rates are stored.

### 7.1. STANDARD policy

```java
import java.util.Objects;

final class StandardShippingFeePolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(ShippingBatch batch) {
        Objects.requireNonNull(batch, "batch");

        long kilograms = batch.billableKilograms();

        return Math.addExact(
            20_000L,
            Math.multiplyExact(kilograms, 7_000L)
        );
    }
}
```

### 7.2. EXPRESS policy

```java
import java.util.Objects;

final class ExpressShippingFeePolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(ShippingBatch batch) {
        Objects.requireNonNull(batch, "batch");

        long kilograms = batch.billableKilograms();

        long fee = Math.addExact(
            40_000L,
            Math.multiplyExact(kilograms, 13_000L)
        );

        return batch.hasFragileParcel()
            ? Math.addExact(fee, 15_000L)
            : fee;
    }
}
```

Compared to the old subclass:

- EXPRESS does not mutate STANDARD's `baseFeeVnd` or `feePerKgVnd`.
- EXPRESS does not know STANDARD's `ArrayList` exists or what its field is named.
- Both policies call **meaningful public queries** on `ShippingBatch`.
- Neither batch is a subtype of policy, nor is policy a subtype of the orchestrating service.

There is minor repetition between the two fee formulas: `base + kilograms × rate`. **Is this Duplicate Code that must be extracted right away?** Not necessarily. If multiple policies share the exact same mathematical rule for the same reason, you can extract a pure helper. With just two clear lines whose tariffs change independently, adding a hierarchy or framework to avoid two `Math.addExact` calls could be **Premature Generalization**.

### 7.3. When a shared formula is worth extracting

If multiple policies are confirmed to share the `base + kg × rate` calculation, you may choose a pure helper:

```java
final class WeightBasedFeeFormula {
    private WeightBasedFeeFormula() {}

    static long calculateVnd(
            long baseFeeVnd,
            long feePerKilogramVnd,
            long kilograms
    ) {
        if (baseFeeVnd < 0 || feePerKilogramVnd < 0 || kilograms <= 0) {
            throw new IllegalArgumentException("Invalid fee inputs");
        }

        return Math.addExact(
            baseFeeVnd,
            Math.multiplyExact(feePerKilogramVnd, kilograms)
        );
    }
}
```

This is an **optional choice**, not required in the main example while both formulas remain simple. The shared helper accepts **values via parameters**, never forcing EXPRESS to inherit STANDARD's fields.

Do not fold the fragile surcharge into an option-flagged `UniversalShippingEngine` without a clear need. The aim is **sharing the right rules**, not sharing every implementation detail.

## 8. Composing Policies into an Orchestrating Service

```java
import java.util.Objects;

record ShippingQuote(long totalWeightGrams, long feeVnd) {}

final class DeliveryQuoteService {
    private final ShippingFeePolicy feePolicy;

    DeliveryQuoteService(ShippingFeePolicy feePolicy) {
        this.feePolicy =
            Objects.requireNonNull(feePolicy, "feePolicy");
    }

    ShippingQuote quote(ShippingBatch batch) {
        Objects.requireNonNull(batch, "batch");

        return new ShippingQuote(
            batch.totalWeightGrams(),
            feePolicy.feeVnd(batch)
        );
    }
}
```

Wiring where the service is selected (composition root):

```java
import java.util.List;

ShippingBatch batch = new ShippingBatch(
    List.of(
        new Parcel(750L, false),
        new Parcel(1_300L, true)
    )
);

DeliveryQuoteService standard = new DeliveryQuoteService(
    new StandardShippingFeePolicy()
);

DeliveryQuoteService express = new DeliveryQuoteService(
    new ExpressShippingFeePolicy()
);

ShippingQuote standardQuote = standard.quote(batch); // 41_000 VND
ShippingQuote expressQuote = express.quote(batch);   // 94_000 VND
```

**Who is responsible for what?**

| Component | Responsibility | Does not need to know |
| --- | --- | --- |
| `Parcel` | Single-parcel data and weight invariant | STANDARD/EXPRESS fees |
| `ShippingBatch` | Shipment contents, total grams, billable kg, fragile flag | Tariffs or where quotes are sent |
| `ShippingFeePolicy` | Contract for deciding the fee | `protected` field structure of another policy |
| `StandardShippingFeePolicy` | STANDARD tariff | EXPRESS storage details |
| `ExpressShippingFeePolicy` | EXPRESS tariff and fragile surcharge | STANDARD internal fields |
| `DeliveryQuoteService` | Coordinates inputs and policy to build quote | Policy's internal algorithm |

What became clearer is **ownership boundaries for data and rules**, not fewer classes. In the post-refactor example, class count may be **higher**, yet dependencies among variants are **far less sensitive to internal changes**.

## 9. Before and After Dependency Diagrams

```mermaid
flowchart TD
    subgraph Before["Before: EXPRESS inherits STANDARD"]
        E1["LegacyExpressShippingFee"] -->|"extends"| S1["LegacyStandardShippingFee"]
        E1 -. "reads protected parcels" .-> P1["parcels"]
        E1 -. "sets protected baseFee/perKg" .-> R1["tariff fields"]
        S1 --> P1
        S1 --> R1
    end
    subgraph After["After: two independent policies"]
        Q["DeliveryQuoteService"] -->|"has a"| I["ShippingFeePolicy"]
        I --> STD["StandardShippingFeePolicy"]
        I --> EXP["ExpressShippingFeePolicy"]
        STD -->|"calls public queries"| B["ShippingBatch"]
        EXP -->|"calls public queries"| B
    end
```

The arrows between the interface and implementations in the second diagram show a **shared contract** relationship—not that the service instantiates or uses both simultaneously. At runtime, a service instance receives **one selected implementation**.

In short:

- **Before:** EXPRESS knew how STANDARD was implemented.
- **After:** EXPRESS knows only the batch data and **its own rules**.

## 10. Verifying Behavior with JUnit 5

Structural refactoring requires protecting business-meaningful cases before touching the hierarchy.

### 10.1. Boundary-case table

| Input data | Billable kg | STANDARD | EXPRESS | Why test? |
| --- | ---: | ---: | ---: | --- |
| 1,000 g, not fragile | 1 | 27,000 VND | 53,000 VND | Exact kg boundary |
| 1,001 g, not fragile | 2 | 34,000 VND | 66,000 VND | Just past kg boundary |
| 750 g + 1,300 g, second fragile | 3 | 41,000 VND | 94,000 VND | Sum before rounding, surcharge |
| 2,000 g, fragile | 2 | 34,000 VND | 81,000 VND | Surcharge applies only to EXPRESS |
| Empty list | N/A | Exception | Exception | Invalid input |
| Weight 0 or negative | N/A | Exception on Parcel creation | Exception on Parcel creation | Data invariant |
| Total grams overflows `long` | N/A | ArithmeticException | ArithmeticException | Do not wrap into wrong fee |

At 2,000 g fragile, EXPRESS = 40,000 + 2 × 13,000 + 15,000 = **81,000 VND**. This test catches forgetting the surcharge or applying it to the wrong shipping type.

### 10.2. Testing the new policies

The tests below use the Java 17 classes from Sections 4–8:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy standard =
        new StandardShippingFeePolicy();
    private final ShippingFeePolicy express =
        new ExpressShippingFeePolicy();

    private ShippingBatch batch(long grams, boolean fragile) {
        return new ShippingBatch(
            List.of(new Parcel(grams, fragile))
        );
    }

    @Test
    void oneKilogramUsesOneBillableKilogram() {
        assertEquals(27_000L, standard.feeVnd(batch(1_000L, false)));
        assertEquals(53_000L, express.feeVnd(batch(1_000L, false)));
    }

    @Test
    void oneExtraGramRoundsUpToTwoKilograms() {
        assertEquals(34_000L, standard.feeVnd(batch(1_001L, false)));
        assertEquals(66_000L, express.feeVnd(batch(1_001L, false)));
    }

    @Test
    void sumsParcelWeightsBeforeRounding() {
        ShippingBatch shipment = new ShippingBatch(
            List.of(
                new Parcel(750L, false),
                new Parcel(1_300L, true)
            )
        );

        assertEquals(2_050L, shipment.totalWeightGrams());
        assertEquals(3L, shipment.billableKilograms());
        assertEquals(41_000L, standard.feeVnd(shipment));
        assertEquals(94_000L, express.feeVnd(shipment));
    }

    @Test
    void fragileSurchargeOnlyAppliesToExpress() {
        ShippingBatch shipment = batch(2_000L, true);

        assertEquals(34_000L, standard.feeVnd(shipment));
        assertEquals(81_000L, express.feeVnd(shipment));
    }

    @Test
    void rejectsEmptyBatchAndNonPositiveParcelWeight() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingBatch(List.of())
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new Parcel(0L, false)
        );
    }

    @Test
    void failsOnOverflowInsteadOfWrapping() {
        ShippingBatch shipment = new ShippingBatch(
            List.of(
                new Parcel(Long.MAX_VALUE, false),
                new Parcel(1L, false)
            )
        );

        assertThrows(
            ArithmeticException.class,
            shipment::totalWeightGrams
        );
    }
}
```

These tests describe the **example's contract**; they do not prove a real system has been fully tested or that fee rules are valid across all regions.

### 10.3. Testing independence and encapsulation

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShippingBatchIsolationTest {
    @Test
    void externalListChangesDoNotModifyBatch() {
        List<Parcel> original = new ArrayList<>();
        original.add(new Parcel(1_000L, false));

        ShippingBatch batch = new ShippingBatch(original);
        original.add(new Parcel(2_000L, true));

        assertEquals(1_000L, batch.totalWeightGrams());
        assertEquals(1L, batch.billableKilograms());

        assertThrows(
            UnsupportedOperationException.class,
            () -> batch.parcels().add(new Parcel(100L, false))
        );
    }

    @Test
    void servicesUseTheirOwnPolicyWithoutSharedRateFields() {
        ShippingBatch batch = new ShippingBatch(
            List.of(new Parcel(1_000L, false))
        );

        DeliveryQuoteService standard =
            new DeliveryQuoteService(new StandardShippingFeePolicy());
        DeliveryQuoteService express =
            new DeliveryQuoteService(new ExpressShippingFeePolicy());

        assertEquals(27_000L, standard.quote(batch).feeVnd());
        assertEquals(53_000L, express.quote(batch).feeVnd());
        assertEquals(27_000L, standard.quote(batch).feeVnd());
    }
}
```

The second test shows both policies can run without mutating a shared `baseFee/perKg` pair, though it **does not automatically prove system-wide concurrency safety**. External dependencies or databases still need separate verification.

### 10.4. What tests are needed beyond unit tests?

If the legacy class is used in real APIs, frameworks, or operations, verify additionally:

- Does DI registration select the right implementation for STANDARD and EXPRESS?
- Are consumers still calling legacy constructors, `addParcel()`, or `quoteVnd()`?
- Does out-of-repo code reference EXPRESS via the STANDARD parent type?
- Do reflection, serialization, plugins, or frameworks rely on **class names or hierarchies**?
- When are quotes computed, and are locked fees persisted so they do not shift when tariffs change?
- Do unusual payloads or amounts cause overflow, double charges, or inconsistent state?

**Green unit tests are not enough to declare removing inheritance safe at all boundaries.**

## 11. Composition Does Not Cure Coupling If Internals Stay Exposed

Beware a refactoring that swaps `extends` for a field while continuing to poke deeply into the collaborator's state:

```java
final class ExpressQuoteService {
    private final LegacyStandardShippingFee standard;

    ExpressQuoteService(LegacyStandardShippingFee standard) {
        this.standard = standard;
    }

    long quoteVnd() {
        // Suppose such an API existed: this is still deep coupling.
        standard.setBaseFeeVnd(40_000L);
        standard.setFeePerKgVnd(13_000L);
        return standard.quoteVnd();
    }
}
```

This is **sketch code for a hypothetical API**, not directly compatible with the earlier class because the earlier one defined no setters. The lesson is: **formal composition while still mutating fields through wide setters** does not reduce Inappropriate Intimacy.

It can even be dangerous if two services share a reference to one mutable calculator and overwrite its tariff concurrently.

### Change the contract, not just the syntax

A better design should:

- Let collaborators own **their own invariants and state**.
- Expose methods expressing **meaningful results/actions**, such as `feeVnd(batch)`.
- Avoid letting external code overwrite internal fields to "configure a mode."
- Extract meaningful configuration into value objects if a policy truly accepts config.
- Avoid returning mutable references that callers can silently alter.

**Composition pays off only when dependencies narrow down to a stable contract.**

## 12. Inheritance Can Still Be the Right Choice

"Prefer composition over inheritance" is a guiding principle, not a prohibition.

### 12.1. A genuine taxonomy

Example result type:

```java
sealed interface PaymentOutcome
    permits Approved, Declined {}

record Approved(String authorizationCode)
    implements PaymentOutcome {}

record Declined(String reasonCode)
    implements PaymentOutcome {}
```

Both types are **valid variants of a shared contract**. Type inheritance via interfaces classifies accurately and safely compared to an object packed with optional flags/fields.

This is **subtyping**, not implementation inheritance with `protected` mutable fields. Composition can still be used in another class receiving `PaymentOutcome`.

### 12.2. Frameworks providing hooks designed for overriding

A framework or library may intentionally define:

```java
abstract class ExportPipeline {
    final byte[] export(Document document) {
        validate(document);
        return encode(document);
    }

    protected void validate(Document document) {
        // A base check with a stable contract.
    }

    protected abstract byte[] encode(Document document);
}
```

This is a **structural skeleton example**, assuming `Document` is a domain type. If `export()` guarantees invariants and `encode()` is an explicit hook, subclasses may override only the **published extension point**.

Check:

- What guarantees does the hook make on inputs and outputs?
- Are overrides allowed to weaken postconditions?
- Do framework updates preserve the hook's contract?
- Must overrides touch `protected` state directly?
- Do shared contract tests run across all implementations?

When a framework mandates subclassing and consumers depend on the hierarchy, switching to composition can break contracts without commensurate gain.

### 12.3. A genuinely substitutable subtype

A subclass may add behavior without weakening preconditions, breaking caller-relied outputs, or knowing parent internals. In that case, inheritance can be simpler and clearer than building delegation layers just to avoid the `extends` keyword.

**Do not judge by syntax:** how contracts, invariants, and changeability are structured is the criterion.

## 13. Decision Workflow: Keep Inheritance or Switch to Composition?

Do not decide using a single checklist; walk through questions in order.

### 13.1. Is the is-a relationship real?

Can a subtype be used through its parent type **according to all behavioral promises**? Or did it merely "borrow" parent methods because two algorithms share a step?

If it only reuses a formula, you can extract a **pure function or collaborator**.

### 13.2. How much does the subclass know about the parent's internals?

Inspect:

- Number of `protected` fields read/written.
- Number of hooks depending on call order and side effects.
- Does it mutate data structures owned by the parent directly?
- Must overrides call `super` before/after in an undocumented sequence?
- If the parent makes a field private and changes implementation, can the child still work via the public contract?

If changing parent internals breaks subclasses en masse, intimacy may be too deep.

### 13.3. Are axes of variation independent or coupled?

In the shipping example:

- Batches vary by parcel count and weight.
- STANDARD/EXPRESS tariffs vary by shipping policy.
- Creating a `ShippingQuote` is the coordination step.

These three axes evolve independently. Composition expresses those boundaries better than an "EXPRESS extends STANDARD" hierarchy.

### 13.4. Must public contracts be preserved?

If the code is purely internal, switching is relatively straightforward. If a library already published parent/child classes, verify:

- Constructor and method signatures.
- `instanceof` checks, casts, or subtype parameters in APIs.
- Frameworks, DI, serializers, and plugin metadata.
- Customer-provided tests or extensions.
- Versioning and deprecation policies.

Changing structure can **alter ABI/API**, no longer being a behavior-preserving internal refactoring.

### 13.5. Is the cost of composition justified?

If there is only one stable behavior, building multi-layer interfaces/registries/factories may bring no benefit. When multiple policies truly vary independently, composition can shrink coupling significantly.

Assess **cognitive cost**, not just class counts and LOC.

## 14. Suggested Decision Table

| Evidence | Favors inheritance | Favors composition |
| --- | --- | --- |
| Genuine subtype relationship exists | Yes, if LSP is verified | Optional |
| Only wants to share a calculation | Weak justification | Pure function/collaborator is usually clearer |
| Subclass writes many `protected` fields | High risk | Opportunity to encapsulate state and policy |
| Stable framework-published hook exists | Can be reasonable | Needs an adapter if switching while keeping compatibility |
| Multiple independent policy variants exist | Can use subtypes of an interface | Policies via composition are usually easier to swap |
| Parent has public consumers and external plugins | Changing hierarchy is risky | Switch only along a compatibility path |
| Only one stable internal implementation exists | Hierarchy may be unnecessary | Can use the concrete class directly |
| Need to swap policy by config/runtime | Inheritance struggles to change created objects | Composition via DI/factory is convenient |
| Subclasses must know internal helper ordering | Fragile base class sign | Clear data contract can lower coupling |
| Tests must set up a complex inheritance tree | Prompt to review | Policy/unit tests can be clearer |
| Composition creates dozens of forwarders | Inheritance or simpler design may fit better | Revisit extension points, avoid Middle Man |

Do not treat the matrix as a numeric scorecard. **A single critical compatibility constraint or invariant** can outweigh many minor advantages.

## 15. Dependency Map and "Change Evidence"

To demonstrate that a subclass depends on internals, write a short map.

| Component | Reads what? | Writes what? | Knows which details of others? |
| --- | --- | --- | --- |
| `LegacyStandardShippingFee` | `parcels`, `baseFeeVnd`, `feePerKgVnd` | Parcel list via `addParcel()` | General rules mixed with STANDARD |
| `LegacyExpressShippingFee` | `parcels` and `super.quoteVnd()` result | Parent's two tariff fields | Fee structure and list storage of STANDARD |
| `ShippingBatch` | Its own parcels | Immutable after creation | Unaware of policies |
| `StandardShippingFeePolicy` | Billable weight via batch API | None | Knows only `ShippingBatch` contract |
| `ExpressShippingFeePolicy` | Weight and fragile flag via batch API | None | Unaware of STANDARD implementation |
| `DeliveryQuoteService` | Total grams and policy result | No mutable working fields | Knows `ShippingFeePolicy.feeVnd`, unaware of rate structure |

Add a grounded change experiment:

> "If STANDARD adds a regional surcharge while EXPRESS stays unchanged, does EXPRESS have to change or get unintentionally affected?"

In the old hierarchy, adding a regional fee into `LegacyStandardShippingFee.quoteVnd()` causes `LegacyExpressShippingFee.quoteVnd()`—which calls `super.quoteVnd()`—to **potentially pick up a fee violating EXPRESS's contract**.

In the new design, `StandardShippingFeePolicy` changes independently, and EXPRESS does not call STANDARD's code. However, if both policies share a new formula helper, altering that helper still requires checking its usage scope.

**Composition reduces coupling along certain axes; it does not grant immunity from all shared changes.**

## 16. Testing Change Scenarios Before Refactoring

A *change scenario* is a design test against a concrete requirement. You do not need to invent far-fetched hypotheticals.

### Scenario A — Only STANDARD changes base fee

New spec for STANDARD: base fee 25,000 VND, per-kg stays 7,000 VND; EXPRESS unchanged.

Observe:

- In the old code, does changing defaults in the superclass affect EXPRESS?
- Does the subclass override values safely, or depend on old field names?
- In the composition design, can you edit one policy while EXPRESS tests stay green?

**What to verify:** the STANDARD decision has a separate owner.

### Scenario B — EXPRESS changes fragile surcharge

New spec: fragile surcharge increases from 15,000 to 20,000 VND.

If editing only the EXPRESS policy leaves STANDARD untouched, composition fits the need.

Yet **do not change policy numbers inside the refactoring itself**: separate business changes after verifying the structural shift succeeded.

### Scenario C — Adding Same-Day Delivery with a different algorithm

A `SAME_DAY` mode genuinely arrives, priced by time slot and distance.

- If inheriting `StandardShippingFee`, the subclass must override nearly the whole algorithm and has no use for per-kg fields.
- With composition, you can add a new policy implementation under a fitting contract.
- However, if `ShippingBatch` lacks distance/time, do not cram optional fields into every object just for the new policy. You may need a different quote-request value object matching the confirmed contract.

**Key point:** composition enables evolution, yet does not guarantee an initial interface fits every future problem.

### Scenario D — Framework requires subclassing

A legacy library lets users write:

```java
class CustomShippingFee extends LegacyStandardShippingFee {
    // Extension under the documented public contract.
}
```

If the library class is public API, deleting `extends` breaks existing plugins. You need a compatibility/deprecation and migration plan rather than relying on internal unit tests as sufficient proof.

## 17. Safe Path from Inheritance to Composition

A large refactoring should be broken into verifiable steps.

1. **Bound the current contract.** List outputs, errors, constructors, methods, calculation order, and parent/child extension points.
2. **Map `protected` accesses.** Find which fields/hooks subclasses read/write and their real purpose.
3. **Check is-a/LSP.** Ask what callers expect through the parent type; document assumptions that could break.
4. **Add characterization tests.** Guard STANDARD/EXPRESS, rounding, surcharges, bad inputs, overflow, and state across multiple calls.
5. **Separate data from policy.** Introduce `ShippingBatch` or a value object with clear owner and invariants, without changing tariffs.
6. **Extract a contract for swappable calculations.** Create concrete policies or a narrow interface when multiple variants genuinely exist.
7. **Migrate callers in batches.** Wire policies at the right boundary, stopping callers from setting `protected` fields.
8. **Check APIs and runtime.** DI, plugins, reflection, serialization, public consumers, config, and historical data per impact scope.
9. **Keep compatibility where needed.** A temporary adapter or deprecation may make sense; avoid keeping two permanent sources of truth.
10. **Remove redundant hierarchy once eligible.** When callers have migrated and contracts allow, drop old paths; do not delete hooks still used by consumers.
11. **Re-read the structure after changes.** Has knowledge of internals dropped? Did Middle Man, Long Parameter List, or premature generalization appear?
12. **Stop once the goal is met.** Do not keep splitting tiny helpers that add no verifiable value.

### Why might a forwarding adapter still be needed?

During migration, a legacy class may preserve `addParcel()` / `quoteVnd()` APIs while delegating calculation to the new policy.

That can be a **justified compatibility shim**, even if its body only delegates. However, if external consumers rely on the subtype relationship, you must preserve the **type relationship**, not merely method names. A standalone adapter does not automatically replace an old `extends` relation.

Do not mark inheritance removal complete until compatibility constraints are handled or an approved breaking-change decision exists.

## 18. Specific Risks When Restructuring

### 18.1. Changing when errors are detected

Before refactoring, a mutable object might allow construction first and adding parcels later, throwing only when `quoteVnd()` runs on an empty list. After refactoring, `ShippingBatch` rejects empty lists **right in the constructor**.

For **valid quote paths**, outputs may match. Yet the **API and error timing** differ. If old callers relied on creating an empty calculator and adding parcels over time, switching to an immutable batch is a structural contract change that must be handled.

Do not describe this as a "100% externally behavior-preserving refactoring."

### 18.2. Consistency within a single quote

An immutable `ShippingBatch` prevents callers from mutating parcels under a policy in the example. Yet if tariff rules come from a runtime-updated provider, you must also pin **one tariff version** for the entire quote.

If base rates and surcharges update separately, a quote could mix two inconsistent versions. Composition does not replace snapshot/version design.

### 18.3. Concurrency and shared state

The old calculator held a mutable `ArrayList`, making unsynchronized concurrent `addParcel()` or `quoteVnd()` calls on the same instance unsafe.

The new design with an immutable batch and stateless policies reduces risk of mixing data across calls. Still:

- A real policy may call caches, databases, or external services.
- The same request might be retried, causing side effects at another layer.
- Tariff versions across multiple JVMs require explicit contracts.

Do not conclude "composition automatically makes the system thread-safe."

### 18.4. Performance and object allocation

Composition can introduce extra objects or virtual calls. In most business flows this overhead is acceptable, though there is no absolute rule.

If a hot path prices millions of batches, measure real **profiling, allocations, GC, and latency**. Never preserve a deeply coupled hierarchy out of guessing an interface call is slow; nor ignore measured performance requirements.

### 18.5. Authorization, transactions, and framework mechanisms

An overridden method with annotations or special proxies may be the enforcement point for permissions, transactions, or logging. Moving calls to a collaborator changes **the path through proxies**.

Check:

- Where do annotations take effect?
- Are invocations going through proxies or self-invocations within the same object?
- Does DI scope change?
- Does the framework scan subclasses or method names?
- Which integration tests verify permissions, transactions, and interceptors?

Do not read only a method body and assume relocating it is safe.

### 18.6. Testing ordering and errors when side effects exist

If fee calculation in production calls a carrier service, moving it into a policy must preserve **call order**, retries, and error handling. You can keep the policy pure and place the external partner adapter in the orchestration layer.

Choosing where fees are calculated must not accidentally alter when **orders are saved, inventory reserved, payments captured, or events emitted**.

## 19. Links to Other Code Smells in the Module

| Code smell | How it relates to inheritance vs. composition |
| --- | --- |
| **Feature Envy / Misplaced Behavior** | Subclass or service reads too much data belonging elsewhere; review behavior ownership |
| **Inappropriate Intimacy** | Subclass knows fields, hooks, call ordering, and implementation invariants of superclass |
| **Shotgun Surgery** | Editing parent implementation forces changes across children or callers even when only one policy changed |
| **Duplicate Code** | Extracting shared formulas must rest on shared rules, not combining independent policies by syntax |
| **Large Class** | Superclass holds logic and state for all variants with multiple reasons to change |
| **Long Method** | A giant `quote()` handles validation, weight, fees, external calls, and logging |
| **Lazy Class / Middle Man** | Composition creates too many forwarding classes without protecting real contracts or boundaries |
| **Primitive Obsession** | Using raw `long`/`String` without units or semantics; may need `Weight`/`Money`/`DeliveryMode` |
| **Data Clumps** | Co-traveling `baseFee`/`perKg` pairs may form a value object if they share invariants |
| **Mutable Data / Global Data** | `protected` mutable fields or global configs edited from multiple sites obscure ownership |
| **Premature Generalization** | Building registries, abstract factories, and plugin interfaces for unproven variants |
| **Comments masking problems** | Comments like "must call super.prepare first" may mask a fragile internal protocol |

These smells are not synonymous. Separate **symptoms** from **design causes** and refactor only to the scope needed.

## 20. Evidence from Code, Tests, History, and Metrics

A convincing assessment reads as a hypothesis:

> "`LegacyExpressShippingFee` inherits `LegacyStandardShippingFee` solely to reuse `base + kg × rate`. It mutates two `protected` fields and reads `parcels`, so internal changes to STANDARD can affect EXPRESS. I will confirm subtype relations, all callers, and external contracts; test both tariffs' behaviors; then try separating data and policies to verify whether coupling decreases while preserving results."

### 20.1. Reading source code and callers

Investigate:

- How many subclasses exist and which methods do they override?
- How many `protected` field accesses are reads, writes, or both?
- Do subclasses invoke `super` in an undocumented order?
- Must any subtype disable or invert base behavior?
- Is the parent used as a **concrete business type** or a general interface?
- Do callers cast, check `instanceof`, or rely on reflection, serialization, or registries tied to the hierarchy?
- Which responsibilities belong to data, policy, orchestration, or infrastructure?
- Is there a simpler option like **parameterizing a pure function**?

### 20.2. Required tests

- Fee results per mode on boundary inputs.
- Multi-parcel batches and total-gram rounding.
- Surcharges applied only to the right delivery mode.
- Empty, null, invalid-weight, and overflow inputs.
- Callers consuming policies via the shared contract.
- Independence between STANDARD and EXPRESS when one side changes.
- Framework/integration interactions and API compatibility if applicable.
- Contract guaranteeing no unintended input mutation.

**Green tests on the policy layer do not prove public callers stay unbroken when the hierarchy disappears.**

### 20.3. Change history

Inspect commits/PRs and incidents:

- Every time STANDARD adds a calculation step, does EXPRESS need edits?
- Have bugs occurred from subclasses bypassing invariants or overriding in the wrong order?
- Why was inheritance chosen originally: is-a or code reuse?
- Are framework or customer extensions relying on `protected` hooks?
- Were rates for different modes ever requested to change independently?
- Are copies of the formula appearing in multiple classes to avoid inheritance?

Do not infer Shotgun Surgery from one commit editing two files; confirm **which business rule actually changed**.

### 20.4. Metrics for locating candidates

| Signal / Metric | Helps observe | Does not prove on its own |
| --- | --- | --- |
| `protected` fields read/written by subclasses | Degree of knowing parent implementation details | Framework hooks can be validly designed |
| Hierarchy depth | Cost of tracking overrides and constructors | Deep hierarchies are not wrong if contracts are clear |
| Ratio of overridden methods | Subclass may gain little from base behavior | High override ratios are sometimes needed for frameworks |
| Ordered `super.method()` call requirements | Lifecycle coupling, temporal coupling | Template methods with clear hooks remain fine |
| Commits modifying parent and child together | Can reveal fragile base class | Changing together for a contract update is valid |
| Places edited when adding a variant | Extensibility and coupling | Adding a real feature validly changes API/UI/tests |
| LOC/complexity/cognitive complexity | Hard-to-read areas needing close inspection | Does not identify owners via a numeric threshold |
| Test setup needing multiple parent/child classes | Cost of testing hierarchy | A framework test fixture may legitimately need setup |
| Regression bugs from subclasses | Maintenance-impact evidence | Requires checking concrete causes |
| Runtime cost of delegation | Performance trade-off | Must measure on real workloads, not guess |

**There are no mechanical thresholds** like "two `protected` accesses requires composition" or "any three-level hierarchy is wrong."

## 21. Decision Flowchart for Choosing Improvements

```mermaid
flowchart TD
    A["Subclass depends on superclass internal details"] --> B{"True is-a and real subtype contract?"}
    B -->|"Unclear"| C["Read callers, LSP, frameworks, history"]
    C --> B
    B -->|"Yes"| D{"Do internal hooks/fields have a stable extension contract?"}
    D -->|"Yes"| E["Consider keeping inheritance, improve hook API"]
    D -->|"No"| F["Encapsulate state, narrow protected access"]
    B -->|"No; code reuse only"| G["Try separating data + policy + composition"]
    F --> G
    G --> H["Write characterization and contract tests"]
    E --> H
    H --> I{"Behavior, APIs, and boundaries still correct?"}
    I -->|"No"| J["Revisit owner, compatibility, or revert"]
    I -->|"Yes"| K{"Coupling reduced at reasonable cost?"}
    K -->|"No"| L["Keep simpler design, avoid pointless wrappers"]
    K -->|"Yes"| M["Stop, document future extension conditions"]
```

This decision framework intentionally avoids forcing every branch to composition. A valid subtype can **keep its hierarchy** and simply improve its extension API to stop exposing mutable fields.

## 22. Common Misconceptions

1. **"Inheritance is always bad, composition is always good."** Evaluate subtype contracts, boundaries, and actual costs.
2. **"Using `extends` means Inappropriate Intimacy."** The smell is deep dependence on internals, not inheritance syntax.
3. **"Making all `protected` fields `private` fixes it."** Subclasses might still mutate state via getters/setters or rely on undocumented hooks.
4. **"Wrapping the superclass as a field turns it into composition."** Assigning wide setters and reading internals still leaves coupling intact.
5. **"EXPRESS is definitely a subtype of STANDARD."** Check the contract; "two shipping modes" does not make one a specialization of the other.
6. **"Having two policies requires building a plugin registry."** A small interface and composition root may suffice; sometimes a clear switch is better.
7. **"Removing inheritance eliminates Duplicate Code."** It can expose copied formulas; check whether they share business knowledge or just syntax.
8. **"Pull every shared line into a base class."** The base class can become a Large Class or force unrelated variants to change together.
9. **"Fee unit tests are green, so the parent API can be deleted."** Consumers, DI, frameworks, reflection, and plugins may still rely on the hierarchy.
10. **"A `protected final` field has no risk."** A final reference to a mutable collection still lets subclasses alter its contents.
11. **"Composition makes things thread-safe."** Mutable collaborators or external I/O still carry sharing and contention risks.
12. **"While moving code, go ahead and update fee policies too."** Separate structural refactorings from business changes for clear verification.
13. **"Calling `Math.multiplyExact` in both means shared responsibility."** Two policies can use the same math while needing to change independently.
14. **"Fewer classes means better design."** A model with more classes but clear owners can be easier to maintain than a tangled hierarchy.
15. **"No bugs seen means no need to check coupling."** A code smell can be a latent maintenance risk—or genuinely not worth refactoring if benefits are unclear.
16. **"Every caller must know concrete policies."** Policies are usually chosen at the composition root; use-case callers only know the contract.
17. **"Adding a new policy never changes input data."** Real variants may need different inputs; revisit contracts rather than stuffing optional fields upfront.
18. **"Using only public APIs means zero coupling."** An overly broad API letting callers manipulate detailed state still creates unnecessary coupling.

## 23. Applied Exercises

### Scenario A — Express inherits from Standard

```java
class StandardRate {
    protected long base = 20_000L;
    protected long perKg = 7_000L;

    long fee(long kg) {
        return base + kg * perKg;
    }
}

class ExpressRate extends StandardRate {
    ExpressRate() {
        base = 40_000L;
        perKg = 13_000L;
    }
}
```

**Questions:**

1. Which details of `StandardRate` does `ExpressRate` know?
2. Is there a clear is-a relationship, or is it just formula reuse?
3. If StandardRate adds a separate handling fee, how could Express be affected?
4. Could this be replaced by a pure formula function taking `base/perKg`, or two independent policies?
5. When migrating, how should arithmetic, overflow, and caller contracts be tested?

**Hint:** this is a stripped-down example; remember regular `+`/`*` behave differently from `Math.addExact`/`multiplyExact` on overflow.

### Scenario B — Hook with a clear contract

A reporting framework has `AbstractReportExporter.export()` declared `final` calling `protected abstract encode()`. Subclasses only override `encode()` per contract without reading mutable parent fields.

**Questions:**

1. Why might inheritance be reasonable here?
2. Which contract tests should run across all implementations?
3. If the framework allowed `encode()` to rely on an uninitialized cache, what issue would arise?
4. When is composition still useful even while keeping a base class for the framework?

### Scenario C — Composition still mutating internals

A `FastInvoiceService` holds an `InvoiceCalculator calculator` field, yet to calculate it must call `calculator.setDiscountRate(...)`, `setTaxMode(...)`, `setCurrency(...)`, and then `calculate()`.

**Questions:**

1. Has this truly reduced Inappropriate Intimacy?
2. If the same calculator serves two requests, what risk appears?
3. Could a value object like `InvoiceCalculationRequest` or a clearly contracted policy help?
4. Where do tax and exchange-rate rules belong?
5. When should transaction state be retained instead of making everything stateless?

### Scenario D — Public inheritance API

A published library exposes `BaseParser` with `protected readToken()`, and many customer plugins extend it. The team wants to delete the base class because the hierarchy is deep.

**Questions:**

1. Why might editing only internal source code be insufficient?
2. Which APIs/hooks and behaviors do external callers depend on?
3. How can a new composition API be added in parallel while deprecating the old API?
4. When does an approved breaking change permit dropping the subtype relationship?
5. What must compatibility tests guard beyond parse results?

### Scenario E — Value object data leaked via alias

A `ShippingBatch` has `private final List<Parcel> parcels` whose getter returns the mutable list directly; the EXPRESS policy calls `clear()` to strip unsupported parcels before pricing.

**Questions:**

1. Why is merely replacing `extends` with a policy insufficient?
2. Who has authority to exclude parcels from a batch, and must that behavior be confirmed?
3. Where should a snapshot or named command live?
4. If `Parcel` has mutable fields, is `List.copyOf` safe enough?
5. Which test verifies that policies do not mutate caller inputs?

### Capstone Exercise — Inheritance/Composition Decision Record

Choose an inheritance relationship in a hypothetical project and complete the table:

| Item to record | Evidence question |
| --- | --- |
| Superclass / subclass | Type relationship and actual responsibilities |
| Is-a contract | Substitutable from callers' perspective? |
| Internal access | Which `protected` fields/hooks are read or mutated? |
| State and invariants | What is protected, and when is it valid? |
| Axes of change | Do business variants change independently or together? |
| Callers and public API | Are frameworks, plugins, serialization, or reflection involved? |
| Behaviors to preserve | Fees, errors, side effects, evaluation timing, arithmetic |
| Tests | Boundaries, regressions, contracts, integration, concurrency if any |
| Option | Keep inheritance, improve hooks, extract helper, composition/policy |
| Cost | Extra layers, wiring, performance, compatibility |
| Counter-evidence | Valid reasons to preserve the hierarchy |
| Stopping criterion | Clear owners, reduced coupling, right behavior, reasonable risk |

Deliver a verdict: **KEEP INHERITANCE / IMPROVE EXTENSION CONTRACT / SWITCH TO COMPOSITION / INSUFFICIENT EVIDENCE**. Justify with **at least one testable change scenario**, not just a design slogan.

## Key Takeaways

**Object composition often reduces Inappropriate Intimacy when a subclass inherits solely for code reuse and must know too much about the superclass's fields, hooks, or internal operation ordering.** Yet composition helps only if collaborators communicate through **clear contracts with encapsulated responsibilities and invariants**; replacing `extends` with a field while still mutating internals solves nothing. Verify **is-a/LSP** relationships, data ownership, independently changing policies, callers, and compatibility boundaries before choosing **to keep inheritance, improve hooks, extract shared functions, or move to composition**. The goal is **correct behavior, controllable coupling, and safe changeability**, not deleting all inheritance relationships.
