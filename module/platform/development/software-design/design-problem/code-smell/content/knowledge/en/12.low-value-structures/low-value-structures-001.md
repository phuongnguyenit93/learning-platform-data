# Identifying Low-Value Classes or Components (Lazy Class / Lazy Element)

## Learning Objectives

After this lesson, you will be able to:

- Explain **Lazy Class** and **Lazy Element** as structural signs that do not contribute enough value to justify their maintenance cost.
- Distinguish a **thin component with a clear role** from a component that only acts as an unnecessary intermediary.
- Inspect callers, dependencies, and change history to determine whether **an independent responsibility, contract, or reason to change actually exists**.
- Evaluate the downsides of merging: making **Long Method**, **Large Class**, **Feature Envy**, **Duplicate Code**, or **Shotgun Surgery** worse.
- Choose **Inline Class, Inline Method, Move Method, Collapse Hierarchy**, or keep the existing structure based on tests, context, and practical maintenance benefits.

## 1. What Are Lazy Class and Lazy Element?

In software design, every class, function, or abstraction layer introduces some **cognitive and maintenance cost**: readers must find the definition, understand the contract, trace calls, and update dependencies when changes occur. That cost is justified when the component provides sufficiently clear value, for example:

- Hiding a business decision or an algorithm that can change independently.
- Protecting data invariants, units of measurement, or identifier types.
- Limiting dependencies between the business layer and external services.
- Defining a shared contract or an extension point that is actually needed.
- Making the steps of a workflow easier to understand and easier to test.

**Lazy Class** is the suspicion that an existing class has **too little responsibility or independent value compared to the cost of its existence**. **Lazy Element** is the broader view: a method, class, abstraction, inheritance layer, or other element may also no longer be needed.

The word "lazy" here **does not refer to a developer's attitude**; it is the name of a group of code smells related to **structural usefulness**.

> The right question is not "How few lines does this class have?" but **"If we remove or merge this component, what important thing will be lost?"**

If the answer is "no significant contract, invariant, extensibility, or separation is lost," the component may be a candidate for simplification. Conversely, a class with only a few lines can still prevent serious bugs.

### Distinguishing from a Functional Bug

A class that forwards calls does not necessarily cause a bug today. However, it can force modifying a method to go through multiple layers, create unnecessary mock tests, or make the architecture harder to read. Therefore, **Lazy Class is a hypothesis about maintainability**, not a conclusion that the code produces wrong results.

## 2. What Costs Does a Structure Have, and How Is Value Measured?

Each new component can bring the following kinds of costs:

| Cost | Common Manifestation | Benefit That Can Justify It |
| --- | --- | --- |
| **Code navigation** | Having to open three files to see if a call does anything besides forwarding | Each step expresses a decision or contract worth understanding |
| **Dependencies and configuration** | Adding constructors, DI registration, mocks, and wiring for a class with no separate role | Separating system boundaries, resource lifecycles, or needed variants |
| **API changes** | Changing one method requires updating nearly identical wrappers | A stable wrapper protects callers from changing external APIs |
| **Testing** | Testing multiple classes just to verify forwarding to another method | Testing a valuable invariant, contract, or input/output transformation |
| **Operations** | Extra layers can obscure where an error occurred | An adapter handles real retries, tracing, transactions, or authorization |
| **Long-term maintenance** | A change in one place drags along updates across multiple intermediate classes | The component can evolve independently or protect the architecture |

**Fewer classes is not automatically better.** If deleting a small class couples a pricing policy tightly to an HTTP client, future costs can rise sharply.

To evaluate value, ask: does the component have **a named and verifiable role**? Or does it only exist because someone previously planned to extend it, yet that need no longer exists?

## 3. Signs Worth Investigating

No single sign is enough to decide to delete a class. Combine multiple observations.

### 3.1. A Method That Only Forwards Without Transforming Anything

```java
final class ShippingFeeBridge {
    private final ShippingFeePolicy policy;

    ShippingFeeBridge(ShippingFeePolicy policy) {
        this.policy = policy;
    }

    long feeVnd(long eligibleSubtotalVnd) {
        return policy.feeVnd(eligibleSubtotalVnd);
    }
}
```

This class only receives a number and calls a single method with the same parameter and same result. **If** it has no independent contract, error handling, dependency protection, or real need for extension, it is a Lazy Class candidate.

However, a similar wrapper may be necessary if it serves as a **public stable API**, a place to add controlled logging, a transaction boundary, a partner adapter, or an implementation swap point. You cannot conclude from the method body alone.

### 3.2. A Class or Method Existing Only for a Single Use

A class with only one caller may look suspicious. However, **having one caller does not prove separation is unnecessary**. A value object, an invariant-protecting class, or a complex parser can still be valuable even when used in only one place.

Check: if we inline the logic into the caller, does the caller become easier to understand? Or will it create a **Long Method** or force the caller to know details outside its responsibility?

### 3.3. An Inheritance Layer Contributing No Behavior

```java
class ReportFormatter {
    String format(Report report) {
        return report.title();
    }
}

class DefaultReportFormatter extends ReportFormatter {
    // Adds no state, behavior, or different contract.
}
```

If the subclass no longer represents a distinct entity kind, extension point, or policy, this inheritance layer may increase navigation cost. **Collapse Hierarchy** is an option to consider.

However, if a framework requires a subtype for annotations, proxies, authorization, configuration, or serialization contracts, merging could alter behavior. Usage sites and runtime mechanisms must be verified.

### 3.4. Abstractions With Only Generic Names

Names like `CommonProcessor`, `BaseHelper`, `GenericManager`, or `DataHandler` sometimes indicate that the designer has not identified a concrete responsibility. If the class just delegates to another class without adding any decision, reading the system can become harder.

A generic name **is not sufficient proof**; a valid integration port or facade can have a short name and minimal behavior.

### 3.5. "Not Needed Yet, Maybe Needed Later"

A class created solely because "we will probably add multiple implementations later," "in case we need multiple types," or "every step must have an interface" may be related to **Speculative Generality**: abstracting for variations without evidence.

This does not mean removing every protective seam. In a system with clear testing requirements or vendor-swapping needs, a small interface can be a **real architectural boundary**, even when there is currently only one implementation.

## 4. Main Example: A Forwarding Layer With No Independent Responsibility

Suppose a delivery quoting application has a flat shipping fee policy:

- An eligible subtotal of **500,000 VND** or more qualifies for free shipping.
- Below that threshold, the shipping fee is **30,000 VND**.
- Valid subtotals are non-negative integer VND amounts.

This is only an **illustrative policy**. In a real project, you must confirm pre-/post-discount subtotals, delivery zones, fee lock-in timing, and rounding rules.

### 4.1. Before Refactoring: Multiple Call Steps With Few Decisions

```java
import java.util.Objects;

final class ShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}

final class ShippingFeeBridge {
    private final ShippingFeePolicy policy;

    ShippingFeeBridge(ShippingFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    long feeVnd(long eligibleSubtotalVnd) {
        return policy.feeVnd(eligibleSubtotalVnd);
    }
}

record Quote(long subtotalVnd, long shippingFeeVnd, long payableVnd) {}

final class CheckoutQuoteService {
    private final ShippingFeeBridge bridge;

    CheckoutQuoteService(ShippingFeeBridge bridge) {
        this.bridge = Objects.requireNonNull(bridge);
    }

    Quote quote(long eligibleSubtotalVnd) {
        long fee = bridge.feeVnd(eligibleSubtotalVnd);
        long payable = Math.addExact(eligibleSubtotalVnd, fee);
        return new Quote(eligibleSubtotalVnd, fee, payable);
    }
}
```

We see the call flow:

```mermaid
flowchart LR
    A["CheckoutQuoteService"] --> B["ShippingFeeBridge"]
    B --> C["ShippingFeePolicy"]
    C --> D["Shipping fee rule"]
```

In this scoped example, `ShippingFeeBridge` does nothing extra: it does not transform data, does not name a new business decision, and adds no invariant or isolation from external technology. To find out how the fee is calculated, the reader must go through a class that only forwards.

**Hypothesis:** `ShippingFeeBridge` may be a Lazy Class, and having `CheckoutQuoteService` use `ShippingFeePolicy` directly will remove an unnecessary layer.

### 4.2. Before Merging, Check Callers and Contracts

Even for a very thin class, confirm:

1. How many callers use `ShippingFeeBridge`? Do those callers rely on the same contract?
2. Is the class used at a **module boundary**, forming a public API, DI configuration, proxy mechanism, or serialization contract?
3. Are logging, caching, transaction, retry, or error-handling rules configured **outside** the class body?
4. Are there tests or contracts ensuring it behaves differently from `ShippingFeePolicy`?
5. If callers switch to `ShippingFeePolicy`, will UI or business layers become coupled to infrastructure details?

If all evidence shows the class is **just a detour**, you can try **Inline Class** or remove one forwarding layer in the smallest possible way.

### 4.3. After Refactoring: Go Directly to the Rule Owner

```java
import java.util.Objects;

final class CheckoutQuoteService {
    private final ShippingFeePolicy policy;

    CheckoutQuoteService(ShippingFeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    Quote quote(long eligibleSubtotalVnd) {
        long fee = policy.feeVnd(eligibleSubtotalVnd);
        long payable = Math.addExact(eligibleSubtotalVnd, fee);
        return new Quote(eligibleSubtotalVnd, fee, payable);
    }
}
```

The `ShippingFeePolicy` class **still exists** because it owns a clear business decision; `CheckoutQuoteService` **still exists** because it produces a quote result for the use case. Only the `ShippingFeeBridge` layer, which in this hypothetical context has no independent role, is removed.

Flow after improvement:

```mermaid
flowchart LR
    A["CheckoutQuoteService: create Quote"] --> B["ShippingFeePolicy: fee decision"]
```

The goal is not to minimize class count at all costs. The goal is that **each remaining component has an easily explainable reason to exist**.

### 4.4. Things That Must Not Change When Inlining

For the same valid input, the output of `quote()` must remain unchanged; for negative input, error handling must remain equivalent according to the contract. In addition, in a real project, check:

- Whether public APIs or external plugins still reference the old class.
- Whether DI scopes, interceptors, annotations, and runtime configurations change.
- Whether resource creation and disposal depend on the old layer.
- Whether observable exceptions, logging, metrics, or traces differ.
- Whether calculations are invoked extra/repeated times, or side effects are reordered.

**Refactoring** is changing structure while preserving observable behavior under the confirmed contract. You should not take this opportunity to change the free-shipping threshold or alter quoting logic; that is a **business change** that needs separate verification.

## 5. Why Can a Small Class Still Be Very Valuable?

A class of a few lines is not automatically a Lazy Class. There are roles where **the existence of the type itself** is part of the value.

### 5.1. Value Objects Prevent Identity Mix-Ups

```java
import java.util.Objects;
import java.util.UUID;

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value, "orderId");
    }
}

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customerId");
    }
}
```

These two types are only a few lines long, yet they let the compiler distinguish `OrderId` from `CustomerId`. If replaced by the same raw `UUID`, passing arguments in the wrong order could become type-valid.

**Value of the class:** semantics and type safety, not lines of logic.

### 5.2. Value Objects Protect Business Invariants

A `Money` type can prevent adding amounts in different currencies, guarantee rounding behavior, or check for overflow. Even with just a constructor and a few methods, it can centralize a rule previously duplicated across callers.

If you eliminate classes just to reduce type count, you may introduce **Primitive Obsession** or **Duplicate Code**.

### 5.3. Adapters Isolate the Domain From External APIs

```java
interface PaymentGateway {
    PaymentReceipt charge(PaymentCommand command);
}
```

The interface above has only one method, yet it can serve as a **port** keeping the business layer unaware of a specific payment SDK. The adapter handles data mapping, exception translation, or retry policies according to the contract.

If you remove the port and call the SDK directly inside the domain, you may increase coupling and force changes across many classes when switching providers. Look at real architectural boundaries—do not delete an interface just because it has a single method.

### 5.4. Public Contracts and Compatibility

A thin facade is sometimes a **stable API** for multiple modules or clients. It allows changing the underlying implementation without forcing callers to know internal structure. The cost of keeping the class can be smaller than the cost of breaking the API.

Do not merge if you do not yet know whether external consumers outside the repository, library versions, plugins, or reflection mechanisms depend on the current name and signature.

### 5.5. Security, Transactions, Permissions, and Layer Boundaries

A small method may mark a security or transaction boundary through annotations or a framework:

```java
@RequirePermission("INVOICE_ISSUE")
Invoice issueInvoice(InvoiceDraft draft) {
    return invoiceIssuer.issue(draft);
}
```

This is **illustrative pseudocode with a sample annotation**; `RequirePermission` is not a standard Java annotation. If the runtime actually uses this annotation to check permissions, inlining could **drop the security check**, even though the method body is a single call.

Likewise, interceptors, proxies, transaction boundaries, or framework hooks can create behavior not visible inside the method body. Inspect the runtime and appropriate tests before concluding "the class does nothing."

### 5.6. A Small Class Representing a Responsibility That Needs Separate Evolution

A validator with only one condition today can still be the right home for a confirmed rule, especially when used across multiple flows with its own contract. However, simply saying "it might grow in the future" **is not enough**; it is better to point to a current need or evidence of real change.

## 6. Lazy Element Can Be a Method, Layer, or Abstraction

The "low value" issue does not happen only at the class level.

### 6.1. A Method Wrapping a Single Call

```java
private long getShippingFee(long subtotalVnd) {
    return shippingFeePolicy.feeVnd(subtotalVnd);
}
```

If the method has only one caller in the same class, its name does not clarify intent better than the original API, and it does not represent a distinct step, **Inline Method** can be considered.

However, a one-line method like `ensureAuthorized()` can preserve an important contract or encapsulate verification at an appropriate abstraction level. Ask **whether the reader understands more or less** when it is inlined.

### 6.2. An Inheritance Layer Adding No Value

If a subclass adds no invariants, behavior, business category, or runtime contract, **Collapse Hierarchy** can be considered. Check polymorphism, reflection, frameworks, serialization, dependency injection, and compatibility before deleting a subtype.

### 6.3. An Interface Without Variants or a Clear Boundary

An interface created just to have an `IThing` and `ThingImpl` pair, while all callers are stable internal code with no contract to decouple, may be a redundant abstraction.

However, **the current number of implementations** does not determine whether an interface is useful. A single implementation behind an interface can still maintain domain–infrastructure separation, improve contract testability, and reduce dependencies.

### 6.4. A Config or Wrapper That Merely Renames Data

A class containing only a getter/setter for a primitive sometimes only lengthens the call path. Yet a small typed ID still creates a **type boundary**, so getter count cannot be the sole metric.

**Principle:** evaluate **contracts and responsibilities**, not the line count of a class.

## 7. Distinguishing Lazy Class From Neighboring Code Smells

The same structure can raise multiple suspicions, and asking the right question helps choose the refactoring.

| Smell | Diagnostic Question | Key Distinction |
| --- | --- | --- |
| **Lazy Class** | Does this class carry enough independent value? | Focus is the class's *cost of existence vs. value* |
| **Lazy Element** | Is this function, class, or abstraction layer still needed? | Covers many element types beyond classes |
| **Middle Man** | Does the object mainly act as an intermediary forwarding requests? | Focus is *excessive delegation*; many cases overlap Lazy Class |
| **Speculative Generality** | Was the abstraction built for unverified future needs? | Focus is *predicted extensibility* rather than current value |
| **Data Class** | Does the class hold only data while related behavior is scattered elsewhere? | A DTO/value object may be valid; check where behavior belongs |
| **Long Method** | Does the function mix multiple responsibilities or become hard to follow? | Over-inlining can create Long Method |
| **Large Class** | Does the class have too many reasons to change? | Merging multiple Lazy Classes into the wrong place can create Large Class |
| **Feature Envy** | Does the logic depend excessively on another object's data? | Move Method must respect ownership and architectural boundaries |
| **Duplicate Code** | Is the same decision implemented in multiple places? | Removing a shared abstraction improperly can cause logic duplication |
| **Shotgun Surgery** | Does one small requirement force edits across many places due to scattered responsibilities? | Removing a forwarding layer can reduce signature propagation, though it does not fix every co-change |

For example, a "redundant" wrapper and a "proper" facade can **both just forward a single call**. Distinguishing them requires knowing **their role at the boundary and the consequences of change**, not just looking at the method body.

## 8. How to Gather Evidence Before Merging

Formulate a testable hypothesis:

> "`ShippingFeeBridge` only forwards `feeVnd` to `ShippingFeePolicy`. If we remove the bridge, callers can use the policy directly without changing results, contracts, or module boundaries. I will inspect all bridge usages, runtime configuration, tests, and change history to verify this."

### 8.1. Evidence From Source Code

Trace from the **suspected class outward to callers and dependencies**, rather than reading only the class body:

1. **Public API:** Are the class and methods called from other modules or external systems?
2. **What actually happens:** Is it pure forwarding, or does it also validate, transform, cache, retry, log, manage transactions, or enforce permissions?
3. **Existence of a contract:** Does an interface serve as a port or implementation swap point?
4. **Where decisions live:** Which class actually enforces invariants and decides outcomes?
5. **If merged:** Will callers have to know more details or depend on the wrong layer?
6. **API changes:** Do constructors, factories, serializers, or frameworks depend on the old class name?
7. **Duplication risk:** Will deleting the class force multiple callers to duplicate logic previously protected in one place?

### 8.2. Evidence From Tests

Tests should verify **behavior and contracts**, not merely assert "called once":

- Given the same input, are results and errors equivalent before and after?
- Were any invariants or side effects previously enforced at the removed layer?
- Do key integration tests (API, DI, serialization, transaction, authorization) continue to pass?
- Do callers now have to assemble more infrastructure dependencies?
- Does removing a layer make testing the use case more direct, or does it remove a seam for controlling external dependencies?

Green unit tests **do not prove** that runtime proxies, plugins, or external consumers still work. Choose tests that match the blast radius.

### 8.3. Evidence From Change History

Inspect commits/PRs (if sufficient history is available):

- What problem was the class created to solve? Does that problem still exist?
- In recent changes, has the class gained its own invariants, behavior, or error handling?
- Have multiple API changes occurred solely to pass the same signature through the middle class?
- Are there bugs or architectural decisions showing this layer is important?
- Is there a documented compatibility contract, even if only one implementation currently exists?

**A rarely modified class does not automatically prove it is useless**: a stable boundary is often exactly what you want. Conversely, a frequently modified class might be a wrapper forced to track an underlying dependency, or it might be doing legitimate integration work.

### 8.4. Metrics to Prioritize Investigation

| Signal / Metric | May Suggest | Does Not Prove on Its Own |
| --- | --- | --- |
| **LOC, number of methods/fields** | Very small classes worth reviewing | Small classes are not necessarily low value |
| **Ratio of forwarding-only calls** | Possibly many layers making no decisions | Adapters/facades can also forward intentionally |
| **Layers to open to understand one use case** | Navigation and code comprehension cost | Fewer layers do not guarantee right boundaries |
| **Number of implementations of an interface** | Potential speculative abstraction | One implementation can still be an architectural port |
| **Configuration / wiring sites** | Cost of adding layers and dependency injection | Cost may be justified by security, transactions, or substitutability |
| **Co-changing signatures** | Sign of an intermediate layer spreading edits | Co-change can also come from valid contract updates |
| **Tests only verifying forwarding** | May indicate little independent behavior | A boundary test still protects a contract |
| **Regressions from wrong layer placement** | May indicate the architecture hurts maintainability | A single bug cannot establish root cause alone |

There is no universal threshold such as "under 10 lines is a Lazy Class" or "one implementation means a redundant interface." **Metrics help locate candidates; conclusions require context.**

## 9. Choosing a Refactoring Technique by Root Cause

### 9.1. Inline Class — Merge a Class Without an Independent Responsibility

When a class only wraps another component without protecting a separate contract, you can move needed fields/methods to the appropriate place, point callers directly to the behavior owner, and remove the old class **after checking compatibility**.

In the `ShippingFeeBridge` example, having `CheckoutQuoteService` use `ShippingFeePolicy` directly can clarify the flow. However, you should not inline `ShippingFeePolicy` into `CheckoutQuoteService`, because the policy has a **named rule** and may be used in multiple places.

### 9.2. Inline Method — Remove a Call Layer That Adds No Intent

```java
long shippingFee(long totalVnd) {
    return policy.feeVnd(totalVnd);
}
```

If the method has only one call site and its name adds no clarity, you can replace the call site with `policy.feeVnd(totalVnd)`. However, if the method name forms a stable API or hides a transactional decision, keep it.

### 9.3. Collapse Hierarchy — Remove an Inheritance Layer Without a Distinct Contract

Apply when a subclass or superclass is maintained yet no longer provides useful classification, behavior, state, or seams. Check reflection, serialization, frameworks, and public APIs—do not inspect inheritance by eye alone.

### 9.4. Move Method/Field — Return Behavior to Its Rightful Owner

If a small class actually just coordinates a rule belonging to another class, you can move that small logic to the right object or policy. Do not move behavior across architectural boundaries just to delete a class: a domain entity should not be forced to depend on an external SDK just to have fewer classes.

### 9.5. Keep As-Is — When Separation Has Value

Keep the class if it:

- Protects invariants, units, or meaningful identifiers.
- Serves as a port/adapter enabling dependency inversion or external system integration.
- Marks a transaction boundary, permission check, error-handling boundary, or tested contract.
- Preserves a stable API for external consumers.
- Has an independent responsibility, even if its current code is minimal.

**A well-justified decision to keep the structure is also a good diagnostic outcome.**

## 10. Testing Before and After Refactoring: Java/JUnit Example

For the illustrative policy in section 4, key behaviors must be protected:

| Input `eligibleSubtotalVnd` | Expected Fee | Quote Payable Total | Test Purpose |
| ---: | ---: | ---: | --- |
| 0 VND | 30,000 VND | 30,000 VND | Smallest valid input |
| 499,999 VND | 30,000 VND | 529,999 VND | Just below threshold |
| 500,000 VND | 0 VND | 500,000 VND | **Exact threshold** |
| 500,001 VND | 0 VND | 500,001 VND | Just above threshold |
| -1 VND | Exception | No quote created | Enforce validity precondition |

Test for the structure **after** removing the bridge:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CheckoutQuoteServiceTest {
    private final CheckoutQuoteService service =
        new CheckoutQuoteService(new ShippingFeePolicy());

    @Test
    void chargesFeeBelowThreshold() {
        Quote quote = service.quote(499_999L);

        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(529_999L, quote.payableVnd());
    }

    @Test
    void waivesFeeAtThreshold() {
        Quote quote = service.quote(500_000L);

        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(500_000L, quote.payableVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(-1L)
        );
    }
}
```

**What the test proves:** for the selected scenarios, fee calculation and quoting match the business assumptions. If similar tests existed before refactoring, they help compare the behavior of the two structures.

**What the test does not yet prove:** that the old API has no external consumers; that application DI setup has no errors; that proxies/annotations are working; or that all side-effecting flows are equivalent. Those parts must be verified with appropriate tests.

### Why Not Write Tests Only for the Bridge?

A test like `verify(policy).feeVnd(total)` may prove forwarding works, but says little about **business value**. Prioritize testing the fee decision and quoting contract; add forwarding tests if the class is truly a boundary with a contract to preserve.

### Verify Structural Changes Without Changing Policy

If you simultaneously change the free-shipping threshold from 500,000 VND to 700,000 VND, that is a business behavior change. To know where errors come from, verify separately:

1. Refactor to remove the forwarding layer, **keeping** the threshold and expected values unchanged.
2. Apply the approved policy change, updating tests and baseline data to match the new requirement.

Do not treat "tests passing" after changing both as proof that removing the class had no impact.

## 11. Beware of "Merging for Neatness" Causing Other Smells

A decision to delete a Lazy Class can be right in one place and harmful in another.

### 11.1. Merging Into a Long Method

If you inline dozens of small, well-named methods into one orchestrating function, readers may have to track many branches and infrastructure details in a single body. Inline only methods that **do not contribute meaningful abstraction**.

### 11.2. Merging Into a Large Class

If you put all email, payment, shipping, and reporting handling into `OrderManager` to delete small classes, you can create a class with **multiple independent reasons to change**.

File count drops, while maintenance cost increases. A class boundary is worth keeping if it corresponds to a real responsibility.

### 11.3. Creating Feature Envy

Moving a method from a small service into an entity simply because "the data is there" can force the entity to call external APIs or understand high-level architecture. Identify true ownership and proper dependency direction.

### 11.4. Replicating Duplicate Code

If you delete a shared policy and every caller reimplements the formula on its own, the system ends up with multiple owners of the same decision. This can be **Duplicate Code** at the business level even if the snippets are not identical.

### 11.5. Causing Shotgun Surgery

An intermediate layer can spread signature changes across wrappers; removing it properly reduces edit sites. However, if those wrappers are independent API gateways needing compatibility, deleting them can cause an external change to impact a wave of callers.

**Trade-off principle:** reduce meaningless layers without **losing boundaries that allow responsibilities to change independently**.

## 12. Diagnosis and Decision Workflow

You can apply a six-step workflow:

1. **Isolate the suspected structure.** Record the class/method/layer name, callers, dependencies, and intended design role.
2. **Look for independent value.** Does it have invariants, a public contract, a policy, a boundary, or runtime behavior? If it only forwards, is that truly meaningless?
3. **State a testable hypothesis.** "If we remove this class, the reading flow is shorter and behavior stays unchanged because it has no independent responsibility."
4. **Gather evidence.** Inspect callers, DI configuration, tests, PR/commit history, and common change types.
5. **Try the smallest option.** Inline Method, Inline Class, Collapse Hierarchy, Move Method, or **keep as-is**; note impacts on dependency layers and public APIs.
6. **Evaluate after the change.** Is it easier for readers to find where decisions live? Do tests and contracts pass? Did Long Method, Large Class, Duplicate Code, or coupling increase?

### Decision Diagram

```mermaid
flowchart TD
    A["A very thin class/method"] --> B{"Has independent invariant, contract, boundary, or behavior?"}
    B -->|"Yes"| C["Keep and clarify role if needed"]
    B -->|"Unknown"| D["Inspect callers, runtime, tests, history"]
    D --> B
    B -->|"No"| E{"Would inlining violate layers or inflate caller responsibilities?"}
    E -->|"Yes"| F["Revisit ownership or keep the abstraction"]
    E -->|"No"| G["Try small-scope Inline / Collapse / Move"]
    G --> H{"Behavior & contract verified?"}
    H -->|"No"| I["Investigate differences, adjust, or revert"]
    H -->|"Yes"| J["Re-read flow & change cost"]
    J --> K["Stop when structure is clear and risk is acceptable"]
```

This diagram is not an algorithm replacing an engineer. When a framework adds behavior outside the method body, "just forwarding" in code is not enough to jump straight to inlining.

## 13. When to Stop Instead of Deleting More Classes?

You can stop when:

- Each remaining component has a **concise, verifiable reason to exist**.
- The main flow is easy to follow without unexplained forwarding layers.
- A business change goes straight to the **right owner**.
- Necessary tests protect outcomes and impact boundaries.
- No infrastructure dependencies or unrelated data appear in the business layer.
- Merging further would save only a few lines while losing domain naming, invariants, compatibility, or justified extensibility.

Do not set a goal of "no classes under 10 lines." **The stopping point is readability and safe change**, not total class count in the project.

### Decision Record Template

```text
Suspicion:
  ShippingFeeBridge is a Lazy Class.

Observations:
  Only forwards feeVnd, does not alter data or behavior in source.
  Has some internal callers (needs verification via actual usage search).

Evidence to confirm:
  No public consumers outside the module.
  No annotations/proxies/transactions/authorization on the bridge.
  No versioning requirements or independent contract.
  feeVnd/Quote tests and appropriate DI configuration all pass.

Possible counter-evidence:
  The bridge is a stable API or a boundary that must be preserved.

Proposal:
  If all checks pass, remove the bridge and have QuoteService use policy.
  Otherwise, keep the class and document its role clearly.

Stopping point:
  Clear call flow, behavior preserved, no wrong-layer coupling introduced.
```

This record is **illustrative only**. Do not fill in "confirmed" or "tests PASS" without actually inspecting the project.

## 14. Common Misconceptions

1. **"A class under 20 lines is definitely a Lazy Class."** A few-line typed ID can still prevent identifier mix-up bugs.
2. **"One implementation means a redundant interface."** A single-implementation port can maintain an important domain–infrastructure boundary.
3. **"A forwarding class is always useless."** Adapters, facades, transactions, or security checks can have behavior outside the method body.
4. **"Delete as many classes as possible."** That can create Long Method, Large Class, and wrong-layer dependencies.
5. **"If a class has few commits, it isn't needed."** A stable contract may change rarely precisely because it is well designed.
6. **"Matching signatures across layers means Shotgun Surgery."** You must distinguish redundant forwarding from valid contract updates.
7. **"Green unit tests mean removing the boundary is safe."** DI, proxies, serialization, and external consumers still need verification.
8. **"Merge all small classes into one Utils."** That merely turns ambiguity into a single class with many unrelated responsibilities.
9. **"Deleting wrappers eliminates Duplicate Code."** If callers must repeat the rule themselves, maintenance bugs can increase.
10. **"Create classes because the future will surely need them."** Speculative needs must be weighed as a cost; keep only when backed by real demand or an intentional contract.

## 15. Practice Exercises

### Scenario A — A Two-Line Value Object

```java
record CustomerId(long value) {}
```

Methods in the system also use `OrderId` as a `long`.

**Question:** Is `CustomerId` a Lazy Class just because it is two lines? How would you verify ID mix-up risks, parsing, and validation rules?

**Hint:** A dedicated identifier type can be very valuable for **type safety**. It may also need invariants added, yet not every wrapper is redundant.

### Scenario B — A Forwarding Service With a Security Annotation

```java
@RequirePermission("REFUND")
RefundReceipt refund(RefundRequest request) {
    return refundEngine.refund(request);
}
```

**Question:** Can you inline and delete this method immediately? What runtime evidence and integration tests are needed first?

**Hint:** The snippet assumes the annotation is enforced by the framework. If removing the method drops the permission check, the change is no longer behavior-preserving refactoring.

### Scenario C — Two Thin Classes at an Integration Boundary

A system has a single-method `PaymentGateway` interface and an adapter translating an external payment API. Both are quite short; there is only one provider.

**Question:** What contract are these two components protecting? If you remove the interface and let the domain call the SDK directly, what kinds of changes will ripple through the system?

**Hint:** Consider coupling, testing, provider swapping, error handling, and dependency direction. Implementation count is not a sufficient criterion.

### Scenario D — An Inheritance Layer Contributing Nothing

```java
class BaseReportPrinter {
    void print(Report report) {
        // Print according to current contract.
    }
}

class RegularReportPrinter extends BaseReportPrinter {}
```

**Question:** Should you apply Collapse Hierarchy? What places could depend on the `RegularReportPrinter` type, such as DI, serializers, public APIs, or factories?

**Hint:** If there is no separate contract or technical need, merging may make sense. If the runtime uses the subtype name, migrate safely.

### Synthesis Exercise — Evidence-Based Proposal

A project has `OrderFeeFacade` calling `FeeCoordinator`, which then calls `ShippingFeePolicy`. The first two classes have only a few forwarding methods. Build a table:

| Component | Actual Value Contributed | Evidence to Gather | Tentative Decision |
| --- | --- | --- | --- |
| `OrderFeeFacade` | ? | Public callers, contracts, configuration | Keep / inline / investigate further |
| `FeeCoordinator` | ? | Coordination logic, transformations, side effects | Keep / inline / investigate further |
| `ShippingFeePolicy` | ? | Business rules, tests, history | Keep / split / investigate further |

Then describe a small change (e.g., changing the free-shipping threshold) before and after simplification. Prove that **fewer layers do not lose a necessary decision or boundary**, and clearly state what condition would make you **not** delete the class.

## Key Takeaways

**Lazy Class / Lazy Element is a question about a structure's value relative to its maintenance cost, not an error for having few lines.** A forwarding class with no separate contract can be inlined, yet a very small class protecting invariants, data types, access control, or integration boundaries is still worth keeping. Inspect callers, tests, runtime configuration, and change history before choosing **Inline Class, Inline Method, Collapse Hierarchy, Move Method**, or keeping the structure as-is. The goal is clear responsibilities, maintainability, and fewer meaningless dependencies—not deleting the maximum number of classes.
