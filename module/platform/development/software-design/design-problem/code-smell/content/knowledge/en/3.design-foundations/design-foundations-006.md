# Distinguishing Code Reuse from Sharing a Single Business Rule

## Learning Objectives

After this lesson, you can:

- Distinguish **code reuse** from **sharing a single business rule** in software design.
- Explain why **two similar code snippets should not always be merged**, and why **two different code snippets may still be duplicating the same business decision**.
- Identify risks associated with **Duplicate Code**, **Shotgun Surgery**, **Feature Envy**, **Long Method**, and **Large Class** when dividing responsibilities.
- Verify sharing decisions using **business context, tests, change history, and metrics**, rather than applying mechanical refactorings.
- Choose rule ownership, design usage boundaries, and protect behavior as rules evolve over time.

## 1. Two Kinds of "Sharing" Often Conflated

When encountering **Duplicate Code**, a common reflex is spotting similar lines and extracting a function. That approach is sometimes right, yet you must first distinguish:

- **Code reuse:** multiple places reuse the same implementation, utility function, algorithm, or technical component to reduce repeated code.
- **Sharing a single business rule:** multiple flows follow **one business decision**, defined and modified by one accountable owner. The system needs one authoritative source to know which rule is active and what outcome it yields.

The two concepts are related yet **not identical**. One shared function can serve multiple independent policies; conversely, a single policy can be implemented in multiple places in very different syntactic forms.

Examples:

- Two discount departments both multiply by 10% today, yet each owns **its own policy**: sharing an arithmetic formula does not prove the two policies should be merged.
- Checkout writes `subtotal >= 500_000`, while email reads a config and derives "free from 500,000 VND": syntactically different, yet if both decide shipping fees for the same order, they may be **duplicating the same domain knowledge**.

The core point of **DRY (Don't Repeat Yourself)** in design is avoiding multiple independent sources that must be updated to express **the same piece of knowledge or decision**. DRY does not mean "every identical-looking string of code must be abstracted."

### Comparison Table

| Aspect | Code Reuse | Sharing a Single Business Rule |
| --- | --- | --- |
| Central question | "Can we reuse this implementation?" | "Who has authority to decide this business outcome?" |
| Unit of sharing | Functions, algorithms, libraries, technical components | Policies, eligibility criteria, business formulas, versioned decisions |
| Motivation | Reduce implementation duplication, effort, and technical bugs | Ensure consistency, simplify changing a policy, control ownership |
| Signals to inspect | Code shares structure, parameters, algorithm | Places share **the same reason to change**, owner, scope, and effective timing |
| Risk of wrong sharing | Clunky abstractions, excessive coupling | Two independent policies forced to change together |
| Example | Reusing a monetary rounding function | Consistently applying "eligible orders from 500,000 VND get free shipping" |

You can simultaneously **share calculation mechanics** while **keeping policies separate**. Conversely, keeping multiple flows consistent with one policy sometimes requires sharing **a finalized result or a decision service**, rather than simply sharing a function.

## 2. Four Cases to Distinguish Before Refactoring

Evaluate along two dimensions: **does the code look alike?** and **is the business meaning genuinely the same?**

| Code Form | Business Rule | Interpretation | Action to Consider |
| --- | --- | --- | --- |
| Similar | Same rule | Likely duplicate copies of one source of truth | Centralize rule after verifying scope and effective timing |
| Different | Same rule | One decision expressed in multiple places | Standardize decision-making or share finalized results |
| Similar | Two independent rules | Coincidental formula match at this point in time | Keep policies separate; reuse only pure technical utilities if helpful |
| Different | Two independent rules | Likely a completely sound design | Do not merge merely to reduce function/class count |

One cannot conclude from line similarity alone. **Future change** is often the clearest test: "If one policy changes, must the other change with it?"

## 3. Similar Code, Independent Policies: Do Not Merge Too Early

An e-commerce system currently has two programs:

- **Coupon promotion:** marketing currently sets a 10% discount.
- **Loyalty benefit:** customer care also currently sets a 10% discount.

Two classes might have identical-looking code:

```java
final class CouponDiscountPolicy {
    long discountVnd(long eligibleAmountVnd) {
        return eligibleAmountVnd / 10; // 10% off, rounded down to VND.
    }
}

final class LoyaltyDiscountPolicy {
    long discountVnd(long eligibleAmountVnd) {
        return eligibleAmountVnd / 10; // Also 10% off currently.
    }
}
```

On the surface, clone-detection tools may warn about **Duplicate Code**. However, ask:

- Who approves changes to each program?
- Can coupons change to 15% while loyalty stays at 10%?
- Do the two policies differ in eligibility criteria, caps, expiration, rounding, or stackability?
- Should a coupon change require rerunning all loyalty tests?

If **policies can evolve independently**, forcing both through one "common discount policy" creates **false business coupling**.

### Example of Wrong Abstraction

```java
final class CommonDiscountPolicy {
    static long discountVnd(long eligibleAmountVnd) {
        return eligibleAmountVnd / 10;
    }
}

// Coupon and Loyalty both call CommonDiscountPolicy.discountVnd(...).
```

Today the code looks tidier. Tomorrow marketing raises coupons to 15% while loyalty stays 10%. Editing `CommonDiscountPolicy` unintentionally alters both programs. Adding parameters like `programType` and `if` branches causes the "shared" class to bloat into a **Long Method** or **Large Class**.

**Reasonable direction:** each policy owns its rate, eligibility criteria, and reason to change. If there truly is shared technical arithmetic (such as rounding currency under an agreed convention), extract **calculation mechanics** without merging **rate decisions**.

Illustrative example:

```java
final class PercentageMath {
    // Example: integer percent, non-negative amount, round down to VND.
    static long percentOf(long amountVnd, long percent) {
        if (amountVnd < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid percentage input");
        }
        return Math.multiplyExact(amountVnd, percent) / 100;
    }
}

final class CouponPolicy {
    long discountVnd(long amountVnd) {
        return PercentageMath.percentOf(amountVnd, 10);
    }
}

final class LoyaltyPolicy {
    long discountVnd(long amountVnd) {
        return PercentageMath.percentOf(amountVnd, 10);
    }
}
```

Here, `PercentageMath` shares only the **assumed-shared math and rounding rule**; `CouponPolicy` and `LoyaltyPolicy` still decide their own percentages. If rounding differs between the two programs, even that math operation must be reconsidered before sharing.

> **Lesson:** Code duplication is a signal to investigate. If *reasons to change* differ, keeping two pieces of code separate can be the better design decision.

## 4. Different Code, Same Rule: Risk of Duplicating Knowledge

Consider a store with this policy:

> Orders with an eligible subtotal **of 500,000 VND or more** get free shipping; other valid orders incur a flat fee of **30,000 VND**.

Suppose two places implement the rule with different structures:

```java
// In CheckoutCalculator:
long fee = eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;

// In confirmation email builder:
long fee = shippingConfig.standardFeeVnd();
if (eligibleSubtotalVnd >= shippingConfig.freeThresholdVnd()) {
    fee = 0L;
}
```

Syntactic clone detectors may **not treat these as the same code**. Yet if email and checkout must use the same rule for the same order, the system has **two places expressing one decision**.

When the free threshold changes to 700,000 VND, developers risk updating only one place. This is the intersection of:

- **Duplicate Code** at the *business knowledge* level, despite different syntax.
- **Shotgun Surgery** if changing one policy forces editing multiple classes and locations.
- **Feature Envy** if a presentation class digs into order internals to compute a domain decision.
- **Long Method** or **Large Class** if policy logic is stuffed inside an orchestrating function/class handling multiple concerns.

Proper identification does not stop at searching for `500_000`. Inspect **subtotal semantics**, **eligibility criteria**, **when the policy takes effect**, and **who is permitted to make the decision**.

### One Owner for Fee Calculation

The policy can be extracted into a dedicated component:

```java
final class ShippingPolicy {
    private final long freeFromVnd;
    private final long standardFeeVnd;

    ShippingPolicy(long freeFromVnd, long standardFeeVnd) {
        if (freeFromVnd < 0 || standardFeeVnd < 0) {
            throw new IllegalArgumentException("Policy values must be non-negative");
        }
        this.freeFromVnd = freeFromVnd;
        this.standardFeeVnd = standardFeeVnd;
    }

    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return eligibleSubtotalVnd >= freeFromVnd ? 0L : standardFeeVnd;
    }
}
```

This component accepts **semantically defined input** (`eligibleSubtotalVnd`) and has one clear duty: compute the fee under the supplied policy.

Usage in a quoting flow:

```java
ShippingPolicy policy = new ShippingPolicy(500_000L, 30_000L);
long shippingFeeVnd = policy.feeVnd(600_000L);
// shippingFeeVnd == 0L
```

When the business owner changes the policy, the configuration/instantiation site updates the active values. Other places consume results from the **accountable source** rather than re-expressing the condition themselves.

**Note:** sharing the same class does not guarantee consistency if each flow instantiates it with different configuration. You must know **who manages policy configuration versions** and how flows agree on effective timing.

## 5. Sharing a Rule Does Not Mean Always Recalculating

Business rules often **change over time**, while past transactions must preserve their confirmed amounts.

Suppose:

- On June 1, the free-shipping threshold is 500,000 VND.
- A customer places a 600,000 VND order; the locked shipping fee is 0 VND.
- On July 1, a new policy raises the threshold to 700,000 VND.
- On July 3, the customer re-downloads the invoice for the June 1 order.

**Historical invoices must not suddenly show a 30,000 VND fee** merely from recalculating under current policy, unless a contract or regulation genuinely requires recalculation.

Thus, a suitable design flow may look like:

```mermaid
flowchart TD
    A["New order"] --> B["Active shipping policy"]
    B --> C["Calculate and lock fee"]
    C --> D["Persist fee snapshot / policy version"]
    D --> E["Invoice"]
    D --> F["Confirmation email"]
    D --> G["Historical transaction report"]
```

**A single source of truth** can have two aspects:

1. **Decision source for new transactions:** the component/unit owning current active rules.
2. **Source of truth for finalized transactions:** the persisted amount or snapshot captured at transaction time, plus policy version/evidence if auditability is needed.

This is the difference between **sharing a calculation function** and **sharing an already-made decision**. Simply extracting a function and having every historical view re-invoke it can still create business bugs despite "removing duplicate code."

### Timing Decisions Must Be Explicit

For each rule, confirm:

- Does the rule take effect at **quoting, order creation, payment confirmation, or invoicing**?
- Must we store the **policy version**, locked fee, calculation basis, and rounding method?
- When policy changes, do in-flight transactions use the old or new version?
- Are there refund, cancellation, or invoice adjustment cases requiring recalculation?

If these questions are unanswered, "centralizing into one shared service" can mask temporal consistency bugs.

## 6. Five Questions to Verify Whether Two Places Share the Same Rule

Interview domain owners and inspect docs, code, tests, or change history using a matrix:

| Question | If "Yes" | If "No" |
| --- | --- | --- |
| **1. Same meaning?** Do both places make the same decision on the same input concepts? | Basis exists to compare outcomes | Stop merging rules; identify differences |
| **2. Same owner?** Is one person/team accountable for defining both? | Easy to identify authoritative source | Likely two independent policies |
| **3. Same reason to change?** When a requirement changes, must both change together? | Strong signal to centralize knowledge | Avoid coupling the lifecycles of two policies |
| **4. Same scope and exceptions?** Are input conditions, applicability, rounding, regions, channels compatible? | Can use the same policy with well-defined inputs | Must model differences or keep separate |
| **5. Same effective timing?** Must both use the policy from the same point in time/version? | Can share finalized result or decision source | Need snapshots, versioning, or separate historical behavior |

No single criterion is an "automatic vote." For instance, **same owner** is not enough if two programs have different contracts and effective dates. Conversely, multiple channels owned by different engineering teams may still have to obey one rule issued by a central business team.

### An Important Falsification Question

Try posing a concrete hypothetical change:

> "If rule A changes next week, *must* rule B change too? Is there any valid scenario where A and B yield different results?"

If **they are allowed to differ**, the shared abstraction should be reconsidered. If **they are not allowed to differ** for the same input and point in time, keeping multiple independent calculations is a consistency risk.

## 7. Gathering Evidence Before Deciding

When suspecting code has a smell, formulate a hypothesis like:

> "Checkout and email each calculate the same shipping fee policy. If the threshold changes, multiple places must be edited and risk displaying mismatched fees. I will cross-check callers, boundary tests, and recent policy changes."

### 7.1. Inspecting Code and Call Flows

Locate related calculations, constants, configs, and function names. Read both **callers** and consumers of **results**. Observe:

- How many places **make the decision**, not merely how many call an API?
- Do all places treat `total` or `eligibleSubtotal` with the same semantics?
- Which flows recalculate, and which read persisted decisions?
- Does the rule live in the domain or inside presentation/email-sending classes?
- Would centralizing the rule make low-level layers depend on high-level layers?

A clone-detection tool can flag similar snippets. Yet clone counts only **suggest where to read**, never proving they belong to the same policy.

### 7.2. Writing and Reading Tests Against Business Contracts

For the shipping fee policy example above, test boundaries and stability across consuming flows:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    private final ShippingPolicy policy =
        new ShippingPolicy(500_000L, 30_000L);

    @Test
    void chargesFeeBelowThreshold() {
        assertEquals(30_000L, policy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0L, policy.feeVnd(500_000L));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0L, policy.feeVnd(500_001L));
    }

    @Test
    void changingThresholdChangesOnlyNewQuotes() {
        ShippingPolicy newPolicy = new ShippingPolicy(700_000L, 30_000L);
        assertEquals(30_000L, newPolicy.feeVnd(600_000L));
        // Finalized order fees must be verified separately via persisted data/snapshots.
    }
}
```

This is a JUnit 5 example; using integer VND and simplified rounding is assumed. In a real system, tests must match definitions of eligible subtotal, discounts, regions, service types, lock-in timing, and data contracts.

**Tests prove only what they assert.** Two places both returning 0 VND do not prove both are right; both could be wrong if the true spec requires 30,000 VND. Beyond policy unit tests, integration tests should verify that invoices/emails read the same **locked fee** of the transaction.

For two **independent** discount programs, tests should also demonstrate independent evolution: changing the coupon rate does not force changing the loyalty rate. That is part of the design contract.

### 7.3. Checking Change History

Reliable evidence comes from past cases where a single **business request** forced the team to edit multiple implementations and occasionally miss one. For instance, find commits changing the shipping threshold and compare:

- Which files changed **formulas**, and which changed only **tests, APIs, UI, or data**?
- Did two policies ever have **independent** changes?
- Were there bug-fix PRs because checkout and invoicing used different configurations?
- When one file changed, did it force other files to change **due to the same decision**?

File pairs frequently appearing together in commits (**co-change**) do not by themselves prove Shotgun Surgery. Updating schema/API alongside tests is normal. Look at **the reason for changing together**, not just file counts.

### 7.4. Using Metrics with Clear Limits

| Evidence / Metric | What Is It Useful For? | Limitations |
| --- | --- | --- |
| Duplicate blocks, duplication ratio | Locating places that might share algorithms or rules | Syntactic duplication does not imply semantic duplication |
| Number of sites calculating a policy | Estimating risk of decision drift | Must confirm they genuinely share the same rule |
| Co-change across commits/PRs | Checking whether changes routinely ripple across places | Multiple layers updating together can still be legitimate |
| Bugs caused by config/policy mismatch | Evaluating real-world impact | Absence of logged bugs does not prove absence of risk |
| LOC, complexity, coupling | Finding Long Methods/Large Classes or hard-to-manage dependencies | No universal threshold; must read responsibilities |
| Test coverage | Rough view of executed code | Does not verify assertions or rule correctness |

Never adopt rules like "two duplicates require extracting a function" or "a change touching five files is Shotgun Surgery." Use metrics to **ask questions**, then verify with code, tests, and context.

## 8. Choosing Refactorings by Root Cause

| Investigation Result | Appropriate Design Direction | What to Avoid |
| --- | --- | --- |
| A **technical algorithm** genuinely shared | Extract Method, utility module, or small library with a clear contract | Putting business decisions inside hard-to-govern helpers |
| A **business rule** computed in multiple places | Extract Class/Move Method into an owned policy/domain service; callers share the decision source | Letting every caller instantiate policy with arbitrary config |
| Multiple channels need **the outcome of the same transaction** | Calculate/lock once; persist and pass snapshot or confirmed value | Recalculating under current policy when viewing old transactions |
| Two **independent policies** share a similar formula | Keep two separate policies; share only pure technical math if needed | Creating `CommonBusinessPolicy` that couples both policies' edits |
| A "shared" class has endless parameters, flags, and branches | Re-examine responsibility boundaries; split policies or strategies per real rule | Keeping a "god class" solely to minimize duplicated lines |
| A rule spans multiple independently deployed services/apps | Define owner, contract/versioning, and decision distribution mechanism | Assuming a shared library alone guarantees runtime consistency |

**Extract Method** improves a code block's structure, yet **does not automatically solve** multiple owners holding the same decision. Conversely, **Move Method/Extract Class** is right only when the receiving class is genuinely the right owner. **Feature Envy** analysis is very helpful here.

### Sharing Across Applications or Services

If checkout, billing, and notifications are independently deployed services, "one source of rules" does not mandate linking one shared library everywhere. Several patterns exist:

- **Call a policy service** when a fresh decision is needed, with clear effective timing and error handling.
- **Consume finalized business outcomes via events/APIs**, persisting them for invoices, emails, and reports.
- **Distribute versioned policy artifacts** when local evaluation is needed, with sync and compatibility checks.

The choice depends on latency, offline resilience, auditability, and consistency needs. Whichever pattern you pick, be explicit about **who is allowed to change the policy** and **which version consumers rely on**.

## 9. Safe Practice Workflow

When suspecting duplicated code is hurting maintainability:

1. **Name the business decision.** For example: "shipping fee for new orders," "coupon discount rate," rather than "similar `if` blocks."
2. **Confirm owner, reason to change, and effective timing.** Distinguish independent rules from multiple instances of one rule.
3. **List producers and consumers of the result.** Inspect callers, stored data, configs, and look for copies.
4. **Build test evidence.** Confirm contracts, write boundary tests, divergence tests, and historical transaction checks if relevant.
5. **Cross-check real changes.** Inspect commits/PRs to see whether copies were always edited together or evolved independently.
6. **Pick the minimal refactoring boundary.** Extract a technical utility, create a dedicated policy, move a method, or persist a finalized outcome.
7. **Edit incrementally and run tests.** Keep behavior aligned with specs during refactoring; when changing business rules, verify behavior changes separately.
8. **Evaluate results.** For a new policy request, how many places must edit the same decision? Can independent policies still change independently?

A brief decision note helps future maintainers:

```text
Rule:             Free shipping for eligible orders.
Owner:            Operations / shipping policy team.
Effective timing: When locking order total.
Calculation:      ShippingPolicy and versioned configuration.
Historical data:  Persist locked fee on the order.
Usage:            Checkout gets decision; invoice/email read persisted data.
Tests:            Below/at/above threshold; policy change does not alter old orders.
Decision:         Centralize rule; do not recalculate in email.
```

These fields are **an illustrative template**, to be replaced with verified facts from the real system.

## 10. Misconceptions to Avoid

1. **"DRY means never having two similar lines."** Keeping a few similar lines is fine when responsibilities are independent, or when abstraction would make code harder to understand.
2. **"Sharing one function guarantees one source of truth."** If callers pass different thresholds or recalculate at different times, outcomes can still diverge.
3. **"Two policies both yielding 10% must be merged."** Merge only if they genuinely belong to the same business decision and change lifecycle.
4. **"If clone detection reports nothing, no knowledge is duplicated."** One rule can be expressed via different conditionals, configs, SQL queries, or service calls.
5. **"More shared abstractions always make a system more maintainable."** An oversized shared utility increases coupling, control flags, and reasons to change.
6. **"Once a shared policy exists, every screen should call it."** Past transactions usually need finalized outcomes, not fresh decisions under current configuration.
7. **"Green tests prove both flows are right."** Tests may lack edge cases or merely verify that two flows agree with each other; verify against business requirements.
8. **"Touching many files means there is a smell."** Updating API, schema, UI, and tests across layers can be reasonable; check where the same decision is being re-implemented.

## 11. Practice Exercise

A platform has three places involving a 5% rate:

- `CouponPromotion`: 5% discount for a marketing campaign.
- `LoyaltyReward`: 5% reward for loyal customers.
- `RefundCalculator`: 5% processing fee per partner contract.

Today all three calculate `amount * 5 / 100`.

**Answer:**

1. Based on the formula alone, is there enough evidence to create a `CommonFivePercentPolicy`? Why or why not?
2. If marketing changes coupons to 7% tomorrow, must the other two rules change with it?
3. Should they share a **percentage and rounding calculation** function? What conditions must you verify first?
4. If `RefundCalculator` needs a different rounding rule, how would you organize the code to avoid false coupling?
5. If someone proposes merging all three classes to "eliminate Duplicate Code," what evidence would you demand from context, tests, and commit history?

**Hint:** A small arithmetic helper can be shared if numeric conventions genuinely match, while keeping **three separate policies and three separate reasons to change**. When one business rule is genuinely shared across places, centralize **that decision** and protect how results are consumed over time.

## Key Takeaways

**Code reuse is a decision about implementation mechanics; sharing a business rule is a decision about knowledge ownership and consistency under change.** When facing Duplicate Code or Shotgun Surgery, do not look only at syntactic similarity. Ask **whether meaning, decision-maker, reason to change, conditions, and effective timing match**. Verify with context, tests, and change history before choosing an appropriate refactoring technique.
