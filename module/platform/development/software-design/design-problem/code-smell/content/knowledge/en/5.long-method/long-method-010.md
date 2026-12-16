# Choosing When to Stop Once a Function Is Readable and Easy to Change

## Learning Objectives

After this lesson, you will be able to:

- Explain why addressing **Long Function / Long Method** does not mean making every function as short as possible.
- Determine when a function is **readable enough, has clear responsibilities, is easy to test, and is easy to change** to stop refactoring.
- Recognize costs of over-extracting functions: indirection in processing flow, passing variables through layers, wrong abstractions, and increased coupling.
- Verify the stopping point using **business context, tests, change history, and metrics** without applying mechanical line thresholds.
- Write a reviewable technical conclusion—**stop, keep improving, or monitor**—along with rationale and remaining risks.

## 1. The Stopping Point Is a Design Decision

A long method can merit investigation if readers struggle to find intent, must hold too much state in memory, or if every small request touches multiple different responsibility blocks. When starting to refactor, developers often use **Extract Method** to separate steps, **Move Method** to place behavior with the right owner, or **Extract Class** when a class accumulates multiple reasons to change.

However, one question receives far less attention:

> **When should you stop, even when the function is still not the shortest possible?**

The answer is: **stop when the critical maintenance issue has been resolved to an acceptable level, behavior is protected, and splitting further yields no clear benefit over its cost.**

Length is an *initial signal*; **comprehension and safe changeability** are the goals. A 40-line function implementing a coherent algorithm can be better than a web of 12 three-line methods forcing readers to jump across files.

### "Enough" Refactoring Does Not Mean Perfection

In practice there are always trade-offs:

- Naming and extracting a business block can make **intent easier to spot**.
- Splitting a simple expression into three layers can make **intent harder to see**.
- Isolating computation from side effects can make **tests easier to write**.
- Creating too many abstractions can force **a small change to edit many places**.
- Larger structural changes require more testing and review; incremental benefit must justify the risk.

You do not need to clear every static-analysis warning to consider an improvement successful.

## 2. Defining "Good Enough" by Responsibility Instead of Line Count

Four criteria can serve as a stopping-point check. They are **diagnostic questions**, not rigid counting rules.

| Criterion | Signs You Can Stop | Signs Needing Further Investigation |
| --- | --- | --- |
| **Clear intent** | Readers grasp the function's purpose and main steps without decoding unrelated details | Function name is too generic; blocks mix business level with SQL/HTTP/formatting; state mutates far apart |
| **Cohesive responsibility** | Steps jointly serve one reason to change or one unified algorithm/workflow | Independent policies, external integrations, and presentation mixed inside one function |
| **Well-scoped changes** | Editing a rule goes to a clear owner; impact and callers are easy to find | A small request forces edits in multiple parts of the same function or duplicated rule copies |
| **Protected behavior** | Meaningful tests cover key boundaries and sensitive interactions; refactoring keeps the contract | Tests cover only happy path; missing protection for side effects, finalized data, or error branches |

The stopping point also depends on **context**: does the flow change often, is further extraction worth the cost, and does the current code cause bugs or slow the team down?

**One responsibility** does not mean one call. A checkout orchestrator can call input validation, pricing, payment capture, order saving, and notification sending. If it **only orchestrates** responsibilities encapsulated in the right places, the flow can be very readable despite having multiple steps.

## 3. Example: From an Overloaded Function to a Reasonable Stopping Point

Suppose a retail system needs to calculate subtotal, discount, shipping fee, and then collect payment. Illustrative context:

- Item data has already been validated at the start of the flow; each item has positive quantity and non-negative VND unit price.
- If a simple promotion applies, discount 10% of item subtotal, rounded down to VND.
- Free shipping if **post-discount total is 500,000 VND or more**; otherwise 30,000 VND.
- Illustrative amounts use `long` with overflow checks in key arithmetic.

These are **assumptions for learning**, not default policy for every project. Real rules must be confirmed with the business side.

### 3.1. Before Improvement: Multiple Responsibilities in One Method

The following Java snippet simplifies dependencies to focus on structure:

```java
Receipt checkout(OrderDraft draft) {
    if (draft.items().isEmpty()) {
        throw new IllegalArgumentException("Empty order");
    }

    long subtotalVnd = 0L;
    for (OrderItem item : draft.items()) {
        if (item.quantity() <= 0 || item.unitPriceVnd() < 0) {
            throw new IllegalArgumentException("Invalid item");
        }
        subtotalVnd = Math.addExact(
            subtotalVnd,
            Math.multiplyExact(item.unitPriceVnd(), item.quantity())
        );
    }

    long discountVnd = draft.hasPromotion()
        ? subtotalVnd / 10
        : 0L;
    long eligibleVnd = subtotalVnd - discountVnd;
    long shippingVnd = eligibleVnd >= 500_000L ? 0L : 30_000L;
    long payableVnd = Math.addExact(eligibleVnd, shippingVnd);

    PaymentResult payment =
        gateway.charge(draft.paymentToken(), payableVnd);
    if (!payment.approved()) {
        throw new PaymentDeclinedException();
    }

    StoredOrder saved = orders.save(draft, payableVnd, payment.id());
    notifications.sendConfirmation(saved);
    return new Receipt(saved.id(), payableVnd);
}
```

Parts that can change independently include **item validation**, **pricing policy**, **payment communication**, **transaction persistence**, and **notification sending**. You do not need LOC metrics to see that testing the shipping fee rule will have to pass through dependencies outside the pricing domain.

What deserves fixing is **responsibility boundaries**, not character count in `checkout()`.

### 3.2. After Improvement: Keeping the Orchestrator Readable

A reasonable organization might be:

```java
Receipt checkout(OrderDraft draft) {
    ValidatedOrder order = validator.validate(draft);
    Quote quote = pricing.quote(order, draft.hasPromotion());

    PaymentResult payment =
        gateway.charge(draft.paymentToken(), quote.payableVnd());
    if (!payment.approved()) {
        throw new PaymentDeclinedException();
    }

    StoredOrder saved = orders.save(order, quote, payment.id());
    notifications.sendConfirmation(saved);
    return new Receipt(saved.id(), quote.payableVnd());
}
```

This function still contains all main steps, yet each call expresses a clear purpose. We can read top to bottom: **validate → quote → charge → save → confirm → return result**.

This is an **illustrative target structure**, not a drop-in patch guaranteed to preserve behavior verbatim. In a real implementation, verify input-check order, payment outcome, exceptions, transactions, notification errors, and finalized data.

If tests show those contracts are preserved, **you can stop here**. Extracting an additional `saveOrderAndNotify()` method wrapping just two calls could help if that pair has **its own meaning and reason to change**, yet creating it solely to shave a few more lines is usually insufficient reason.

### 3.3. No Need to Split Every Calculation Yet

`pricing.quote()` can also be fairly long while remaining cohesive, for example:

```java
Quote quote(ValidatedOrder order, boolean hasPromotion) {
    long subtotalVnd = 0L;
    for (OrderItem item : order.items()) {
        long lineVnd = Math.multiplyExact(
            item.unitPriceVnd(), item.quantity()
        );
        subtotalVnd = Math.addExact(subtotalVnd, lineVnd);
    }

    long discountVnd = hasPromotion ? subtotalVnd / 10 : 0L;
    long eligibleVnd = subtotalVnd - discountVnd;
    long shippingVnd =
        eligibleVnd >= 500_000L ? 0L : 30_000L;
    long payableVnd = Math.addExact(eligibleVnd, shippingVnd);

    return new Quote(
        subtotalVnd, discountVnd, shippingVnd, payableVnd
    );
}
```

All steps serve one outcome: **the order's price breakdown**. Variables have clear names, calculation order is traceable, and the method has sufficient inputs/outputs for isolated testing.

Should you further extract `calculateDiscount()` and `calculateShipping()`? **Depends on context.** If discounts and shipping fees have separate owners, versions, conditions, and change cadences, moving them into separate **policies** can solve a real problem. If this is a simple, stable problem under one illustrative policy, splitting every one-line expression may only add extra places to read.

The stopping point is determined by **reasons to change and comprehension cost**, not by a requirement that every function stay under some line count.

## 4. When Further Splitting Makes Code Harder to Understand

Imagine someone continues dividing the quote method into a chain of methods like this:

```java
Quote quote(ValidatedOrder order, boolean hasPromotion) {
    long a = stepOne(order);
    long b = stepTwo(a, hasPromotion);
    long c = stepThree(a, b);
    long d = stepFour(c);
    long e = stepFive(c, d);
    return stepSix(a, b, d, e);
}
```

Names `stepOne`...`stepSix` express no business meaning, forcing readers to open every method just to learn which calculation occurs. Splitting into more methods **does not automatically improve design**.

Even plausible-looking names are not enough if new functions:

- Must accept many intermediate variables solely to forward them.
- Can be called in the wrong order without a clear contract.
- Hide state changes in hard-to-find places.
- Sit far apart across classes, turning a simple flow into multiple file visits.
- Create shared classes with flags like `forInvoice`, `forCheckout`, `legacyMode`.
- Turn a cohesive algorithm into tightly coupled fragments.

The structure below can also be over-split:

```java
private long getFreeShippingThreshold() {
    return 500_000L;
}

private boolean greaterThanOrEqual(long left, long right) {
    return left >= right;
}

private long zeroFee() {
    return 0L;
}
```

These tiny methods probably do not clarify **shipping rules** any better than an expression with named variables. They can even obscure the critical "at or above threshold" condition. If the threshold is real configuration, model a **policy** rather than adding meaningless wrappers.

### Good Names Must Reveal Intent and Boundaries

Compare:

- `extractPartTwo()`: name provides no information.
- `applyDiscount()`: meaningful, yet requires knowing input and discount type.
- `calculateEligibleSubtotal()`: clarifies the result is the **eligible** subtotal for shipping evaluation.
- `ShippingPolicy.feeFor(eligibleSubtotal)`: expresses rule ownership if that policy is independent.

However, do not add a `ShippingPolicy` class prematurely if the system has no configuration, testing, or variant needs yet; every abstraction carries maintenance cost.

## 5. Criteria for Stopping Long Method Refactoring

A pragmatic approach is using the following **six questions** as a checkpoint. Not every question needs a perfect answer, yet **critical risks must be understood and addressed**.

### 5.1. Can the Flow Be Retold in Business Language?

Can a new reader state in a few sentences what the function takes, produces, decides, and causes as side effects without decoding unrelated conditional blocks?

**Can stop when:** function names and main steps match domain vocabulary; main execution flow is easy to follow.

**Should not stop yet when:** readers must open multiple meaningless helpers to understand one calculation, or the function still mixes multiple abstraction levels.

### 5.2. Do Reasons to Change Have Clear Owners?

Does a shipping threshold change go straight to pricing? Does swapping the payment gateway touch discount policy?

**Can stop when:** each key rule has one clear owner; the orchestrator changes only when **the workflow** changes.

**Should not stop yet when:** one function still directly owns multiple independent policies, or rules are duplicated across checkout, invoices, and emails.

### 5.3. Is Intermediate Data Clear Enough?

Names like `subtotalVnd`, `discountVnd`, `eligibleVnd`, and `payableVnd` tell which value is used, in what unit, and at which step.

**Can stop when:** variables have compact lifetimes, are not reused for multiple meanings, and hide little state.

**Should not stop yet when:** a `total` variable repeatedly shifts from pre-discount to post-discount to charged amount, letting bugs slip past review.

### 5.4. Do Tests Protect Critical Behavior?

Refactoring clarifies structure, yet can accidentally change interaction order, exceptions, money values, rounding, or side effects.

**Can stop when:** boundary tests cover rules and integration tests cover risky flows; relevant checks pass.

**Should not stop yet when:** true specification is unknown, tests check only the happy path, or consequences of charging successfully while persistence/notification fails are unknown.

### 5.5. Has a Typical Change Become Easier?

Simulate a realistic request: "raise free shipping threshold from 500,000 VND to 700,000 VND" or "add a new payment method."

**Can stop when:** the target edit area, test scope, and blast radius are found with minimal searching and minimal cross-editing.

**Should not stop yet when:** a policy must be edited in multiple spots because the formula is scattered, even if every function is short.

### 5.6. Does Further Extraction Yield Concrete Value Outweighing Cost?

A proposal to refactor further should answer: "Which problem remaining in the current structure does this solve?" If the benefit is only "shrink from 18 lines to 12 lines," that is usually **not enough**.

**Can stop when:** further extraction only adds calls, intermediate classes, parameters, navigation cost, or behavior-preservation risk.

**Should not stop yet when:** a new responsibility, policy variant, hard-to-write test, or specific regression shows current boundaries still do not fit.

## 6. Decision Flowchart: Stop or Continue?

```mermaid
flowchart TD
    A["One Long Method refactoring pass completed"] --> B{"Behavior verified and relevant tests passing?"}
    B -->|No| C["Restore contract clarity and fix errors/tests"]
    B -->|Yes| D{"Do readers grasp flow and responsibility ownership?"}
    D -->|No| E["Improve names, structure, or split unclear responsibilities"]
    D -->|Yes| F{"Does a typical change still require wide edits?"}
    F -->|Yes| G["Investigate Duplicate Code / Shotgun Surgery / coupling"]
    F -->|No| H{"Does further splitting have observable benefit > cost?"}
    H -->|Yes| I["Make one small change, then re-verify"]
    H -->|No| J["STOP: document decision and remaining risks"]
    C --> A
    E --> A
    G --> A
    I --> A
```

The diagram helps **ask questions in order**. It does not replace evaluating actual impact. For instance, a long calculation function that is a stable algorithm with strong tests need not be split merely because a tool flags length.

## 7. Verifying the Stopping Point with Tests

### 7.1. Testing Behavior of Extracted Parts

Assuming `quote()` in section 3 is a pure function and the team has agreed on the illustrative policy, boundary cases can be tested:

| Scenario | Item Subtotal | Discount | Shipping Fee | Payable |
| --- | ---: | ---: | ---: | ---: |
| Below threshold, no promotion | 499,999 VND | 0 VND | 30,000 VND | 529,999 VND |
| Exactly at threshold, no promotion | 500,000 VND | 0 VND | 0 VND | 500,000 VND |
| Promotion drops total below threshold | 500,000 VND | 50,000 VND | 30,000 VND | 480,000 VND |
| Promotion yet still above threshold | 600,000 VND | 60,000 VND | 0 VND | 540,000 VND |

An illustrative JUnit 5 test, assuming `Pricing` has `quoteSubtotal(long subtotalVnd, boolean hasPromotion)` using **the same formula** and returning `Quote`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PricingTest {
    private final Pricing pricing = new Pricing();

    @Test
    void waivesShippingExactlyAtThreshold() {
        Quote quote = pricing.quoteSubtotal(500_000L, false);
        assertEquals(0L, quote.shippingVnd());
        assertEquals(500_000L, quote.payableVnd());
    }

    @Test
    void promotionCanChangeShippingEligibility() {
        Quote quote = pricing.quoteSubtotal(500_000L, true);
        assertEquals(50_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingVnd());
        assertEquals(480_000L, quote.payableVnd());
    }
}
```

This example describes a **test contract**, not standalone runnable test code: `Pricing` and `Quote` must be implemented in the project; `quoteSubtotal()` is a convenience variant taking only subtotal for illustration. In real integration, avoid duplicating formulas between `quote()` and `quoteSubtotal()`; have them call a shared rule owner or pick a single API.

**Do not infer "perfect design" from green tests**. Unit tests prove certain input/output pairs; responsibility-boundary quality needs additional evidence from callers, readability, and change history.

### 7.2. Testing Side Effects and Interaction Order

When refactoring an order placement method, critical checks can include:

- If payment is declined, is the order saved or email sent? Expected behavior must be confirmed.
- If saving the order fails after charging payment, what reconciliation or refund mechanism exists?
- If notification fails, does the order retain its payment/persistence result?
- Do invoice, email, and order record values share the same **finalized amount**?
- Can retries charge twice? Is there an idempotency contract or deduplication mechanism?

Never **arbitrarily alter side-effect order** simply because post-refactor code looks neater. These cases may require integration tests, contract tests with external services, or business-flow-level tests.

### 7.3. Distinguishing Behavior Protection from Structural Assessment

Two checks answer two different questions:

- **Behavioral testing:** "Does the system still behave according to specification?"
- **Design review:** "How much knowledge must developers still hold in mind, how many places must they edit, and does the function own the right responsibility?"

To decide on stopping, **both** are usually needed: tests alone cannot measure maintainability, while readable code alone does not prove zero regressions.

## 8. Which Metrics Help Evaluate the Stopping Point?

Metrics can track **before-and-after trends**, yet no universal threshold holds across all languages and teams.

| Metric / Evidence | Used to Observe | Limitation When Picking a Stopping Point |
| --- | --- | --- |
| **Function LOC** | Did the amount of code read in one place drop? | Slicing into wrappers lowers LOC yet can hurt traceability |
| **Cyclomatic / cognitive complexity** | Did branches, nesting, and control-flow load drop? | Valid algorithms can still have high complexity |
| **Simultaneously live variables** | Must readers track many intermediate states? | Clear calculations can still need several well-named variables |
| **Call depth when reading one flow** | How many places must open to understand one task? | Do not optimize for "few calls" by stuffing everything back together |
| **Dependency / coupling count** | Does the function still know unrelated system details? | An orchestrator can legitimately call multiple services |
| **Files/places edited per requirement** | Are rules placed at clear owners? | Valid API, schema, UI, and test updates can still touch multiple files |
| **Regressions / review feedback / comprehension time** | Is there real-world evidence of maintainability? | Sparse data; depends on team experience and context |

**Do not set "under 20 lines," "complexity 1," or "zero warnings" as sufficient criteria.** Good metrics are those exposing change costs the team genuinely cares about.

### Example Comparison Table of One Refactor

Values below are a **hypothetical scenario**, not measurements from a repository:

| Criterion | Before | After |
| --- | --- | --- |
| Where fee rule is implemented | Inside `checkout()` | Inside pricing component |
| Testing free shipping threshold alone | Must mock payment, repository, email | Can test pricing function independently |
| Order flow seen from top-level function | Conditions and I/O interleaved | Steps named in business terms |
| Line count of `checkout()` | 40+ | Around 10–15 |
| Remaining risks | Unclear responsibility boundaries | Still must test payment/save/notify failures |

Even with a sharp LOC drop, **the reason to stop** is clearer responsibilities and targeted tests. If the remaining gap is transaction recovery, that may be **a separate business design item** rather than forcing the Long Method refactor to drag on.

## 9. Using Change History to See If Problems Remain

After a function has been reorganized, commit and pull request history can provide additional evidence on maintenance cost:

1. Inspect recent changes touching the same flow: **where did the team edit rules**?
2. Categorize edits by reason: pricing policy, payment integration, persistence, email, or use-case sequence.
3. Look for edits touching many places for **the same decision**; distinguish them from valid multi-layer updates.
4. Read bug reports or review comments: did anyone miss conditions, make wrong edits, or struggle from jumping through too many helpers?
5. If history is short, **note insufficient data**; do not infer that design is already stable.

Data can **support stopping** when policy changes touch only the owner and callers do not duplicate logic. Data can also show continuing is warranted if consecutive PRs keep touching the same function for unrelated responsibilities.

Do not treat changed file count in a commit as a direct measure of Shotgun Surgery. Read reasons and diffs, because tests, schemas, and APIs often legitimately update together.

## 10. When Should You Continue Even When the Function Is Short?

Short functions do not guarantee risk is gone. Check these situations:

### 10.1. Rule Still Sits with the Wrong Owner — Feature Envy

```java
boolean customerCanReceiveDiscount(Customer customer) {
    return customer.getTier().equals("GOLD")
        && customer.getPoints() >= 1000
        && !customer.isSuspended();
}
```

The snippet is short, yet if discount eligibility belongs to the customer domain and is duplicated across services, consider **Move Method** or a policy with clearer ownership. However, if `Customer` is merely a DTO and moving breaks architectural boundaries, do not apply it mechanically.

### 10.2. A Short Function Called in Many Places with Duplicated Policy

If checkout, email, and invoice each have a short `shippingFee()` using its own threshold, you may still face **Duplicate Code** or **Shotgun Surgery**. Splitting small functions reduced LOC without solving **one rule decided in multiple places**.

### 10.3. Orchestrator Hiding an Overly Large Class — Large Class

After breaking up a long method, all helpers remain inside `OrderManager` holding inventory, pricing, payment, reporting, and notification logic. The main method may be short while the class still has too many reasons to change.

At this point, investigate **class** responsibilities rather than continuing to chop the orchestrator shorter.

### 10.4. A Short Branch Remains Hard to Verify

An access-control function is only 6 lines yet packs complex conditions or external state dependencies. It may need named concepts, policy extraction, or boundary tests even with low LOC.

**A stopping point closes an identified design issue**, not a claim that all surrounding software is optimal.

## 11. When Should a Long Function Be Kept As Is?

There are cases where **keeping it as is is a well-founded decision**:

### 11.1. Cohesive Algorithm

A parsing or encoding method has many branches due to algorithmic specification. If branches jointly serve one output, state variables are clearly named, case-by-case tests are thorough, and splitting breaks algorithmic readability, do not split just to create more methods.

### 11.2. Linear, Easy-to-Verify Workflow

A function describing the step sequence of a business scenario with clear call names and little embedded detail may be longer than average. If readers see inputs, order, and outputs on one screen, adding an intermediate layer can be counterproductive.

### 11.3. Auto-Generated Code or Fixed-Contract Integration

Tool-generated code or adapters matching an external standard sometimes have long, rigid structure. Editing directly can break regeneration or sync. Address it via the **generation source** or system contract, not ad-hoc Extract Method.

### 11.4. Change Risk Outweighs Expected Benefit

A rarely edited, stable function with sensitive interactions may not justify major restructuring immediately without **a concrete maintenance goal**. If future changes arise, prepare tests and a risk profile to handle it within an appropriate scope.

This does not mean ignoring technical debt. Record: **why it is kept, which risk hypotheses remain, and what conditions will trigger revisiting it**.

## 12. Stopping-Point Checklist for Pull Requests

A reviewer can quickly ask the following before accepting a stopping point:

| Check Question | Expected Concrete Evidence |
| --- | --- |
| Do readers see **intent and main flow**? | Function names, call structure, and data naming are clear |
| Does the function keep **one explainable responsibility**? | Blocks with different reasons to change have owners; orchestrator role is clear |
| Are there fewer **hidden states and abstraction-level jumps**? | Clear intermediate variables; no roundabout data passing through helpers |
| Do business changes go to **the right place**? | Rules are centrally managed or independently separated per context |
| Do needed tests **protect the contract**? | Boundary tests and critical failure/side-effect cases pass |
| Were **unnecessary dependent abstractions** created? | Meaningful names and APIs; no single-line wrappers just to cut LOC |
| Does further splitting have **concrete benefit**? | If no reduced risk or gained capability can be stated, you can stop |

**Not every row in the table must be spotless.** If an unaddressed limitation remains, assess its impact and decide explicitly: is it in scope for current refactoring, a follow-up item, or a behavior change needing separate discussion?

## 13. Technical Decision Record Template

When a team disagrees on continuing vs. stopping, a brief record shifts the discussion from personal preference to **evidence and risk**:

```text
Target:
  CheckoutService.checkout()

Initial goal:
  Separate pricing logic from payment processing for readability and testing.

Changes made:
  CheckoutService orchestrates validate → quote → charge → save → notify.
  Pricing computes amounts and returns a clearly named Quote.

Existing evidence:
  Pricing tests below/at/above threshold per spec: PASS.
  Key payment and order persistence flow tests: PASS.
  Reviewers read main flow without opening pricing details.

Unresolved items:
  Retry mechanism when notification sending fails needs separate analysis.
  Change history in the new area is not long enough to measure trends.

Recommendation:
  STOP Long Method refactoring in this scope.
  Monitor bugs/review feedback on consistency during policy changes.

Rationale:
  Responsibilities and tests are clearer; further splitting has no proven benefit.
  Retry handling could change behavior and needs separate requirements/tests.

Revisit triggers:
  A policy change forces wide edits, tests become hard to add,
  or regression bugs show current boundaries no longer fit.
```

The record is an **illustrative example**, not a claim that tests ran in a real project. When using in a real PR, replace `PASS` lines with actual verification results and specify which tests ran.

## 14. Practice Exercises

### Scenario A: Function Still 60 Lines Yet One Responsibility

`parseExpression()` is 60 lines long, handles operator precedence rules with well-named branches, and has thorough tests for expression groups and syntax error cases. Extracting 10 more helpers would force parser state through many parameters.

**Question:** Does it need to shrink below 30 lines? What evidence could make you change your decision?

**Hint:** If the algorithm is unified, flow is readable, and tests protect well, you can stop. If the team frequently introduces bugs in hard-to-read branches, consider extracting one meaningful step or restructuring parser state.

### Scenario B: 12-Line Functions Yet Fee Policy Is Duplicated

`checkoutFee()`, `invoiceFee()`, and `emailFee()` are all very short, yet each decides the free shipping threshold itself. Every policy change requires editing all three.

**Question:** Does having short functions prove you should stop? How would you inspect the source of truth, price-finalization timing, and change history?

**Hint:** Investigate Duplicate Code / Shotgun Surgery. You can centralize calculation rules for **new orders**, while places viewing **finalized orders** use saved transaction values.

### Scenario C: Flow Is Clean Yet Notification Fails After Payment

`placeOrder()` is organized into clearly named steps. Simple tests pass. A new report notes a case where payment was charged yet confirmation sending failed.

**Question:** Should you continue using Extract Method to solve this? Does this issue belong to Long Method refactoring or workflow/resilience design?

**Hint:** Investigate error-handling contracts, idempotency, and retry mechanisms to ensure consistent transaction info. Extracting more functions alone cannot solve it. You can close the Long Method item while opening a separate design change with appropriate tests.

### Self-Assessment of a Stopping Point

For a function you know well, write briefly:

1. One sentence stating the function's **primary responsibility**.
2. Two reasons to change encountered before, and whether they are independent.
3. One test protecting a critical boundary or side effect.
4. One hypothetical new requirement and **which places need editing**.
5. Concrete benefit of one more split, alongside added reading/dependency costs.
6. A **STOP / CONTINUE / MONITOR** conclusion with supporting and counter-evidence.

## Key Takeaways

**The stopping point of Long Method refactoring is not decided by line count.** Stop when the function's intent is clear, responsibilities and rule ownership make sense, changes land in the right spot, critical behavior is protected by tests, and further splitting adds no substantial benefit. When in doubt, verify with source code, change history, tests, and metrics; choose improvements for real risk rather than because a function is "not short enough yet."
