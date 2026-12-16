# Choosing Small, Verifiable Changes Instead of Full Rewrites

When encountering hard-to-read code with many branches or edits scattered across multiple places, a common reaction is: “Rewrite it cleanly from scratch.” That path can feel appealing because it allows designing a clean new structure, yet at the same time it forces the team to prove far too many assumptions about behavior, data, integrations, and business rules all at once.

In the **Diagnostic Mindset** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, the goal is to recognize signs such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to assess risks around responsibilities and maintainability. From there, learners should **observe and verify before selecting refactoring techniques**, instead of mechanically editing code simply because it looks “smelly.”

Principle of this lesson: **choose the smallest unit of change that delivers a worthwhile improvement and has enough evidence to confirm it is safe**. “Small” refers to **the scope of behavior, dependencies, and risk that must be verified**, not merely the number of lines in a diff.

## 1. Why Are Full Rewrites Usually Hard to Verify?

Suppose an order-processing class is 1,200 lines long and calculates prices, applies coupons, computes shipping fees, writes to the database, and publishes events. That class exhibits *Large Class* and several *Long Method* signs. There are two approaches:

| Approach | Scope | Verifiability | Common risks |
| --- | --- | --- | --- |
| Rewrite the entire class and switch every flow to the new class at once | Multiple rules, callers, and side effects change together | Hard to tell which change caused a discrepancy; many cases must be re-tested | Missing undocumented behavior, altered event ordering, data bugs, longer review and rollback times |
| Isolate one responsibility, create baseline tests, then extract incrementally | One clear rule or boundary per step | Before/after comparison per specific case; easy to pinpoint faults | Requires watching target architecture; over-splitting can create needless middleman classes |

Refactoring in small steps generally helps:

- **Reduce the number of hypotheses tested at once.** Extracting only the item-subtotal calculation lets you focus on its inputs, outputs, and effects.
- **Simplify code reviews.** Reviewers see the intent of the diff and spot unintended behavior changes.
- **Make recovery easier.** An independent step is usually far easier to revert than swapping multiple flows simultaneously.
- **Allow stopping at the right time.** Once maintenance goals are met, there is no need to keep abstracting “while I'm already in here.”
- **Produce data to decide the next step.** Tests, change history, and metrics can confirm or refute the initial hypothesis.

That **does not mean every change must fit in one file or a tiny commit**. Separating a responsibility may require updating a few callers and integration tests. The right unit is one that **can be explained, verified, and deployed safely**, regardless of line count.

## 2. Diagnostic Mindset: From “Code Smell” to Falsifiable Hypothesis

A code smell is a **risk signal**, not proof that the program is wrong or every line needs rewriting. Before editing, frame the issue along this chain:

> **Observation → Risk → Evidence → Hypothesis → Minimal Change → Verification.**

Example:

| Element | Illustrated with order pricing |
| --- | --- |
| Observation | Pricing method contains multiple steps: summing items, member discount, coupon code, shipping fee. |
| Risk | Changing one rule could affect discount ordering or free-shipping eligibility. |
| Evidence to look for | Pricing specs, existing tests, recent bug data, active execution branches, callers using the result. |
| Hypothesis | Extracting item-subtotal calculation into a pure function clarifies responsibilities without changing the computed total. |
| Small change | *Extract Function* only for item subtotal summation; leave everything else untouched. |
| Verification | Run boundary tests, compare before/after outputs, inspect diff; evaluate readability. |

A good hypothesis must be **falsifiable**. For example: “After extraction, the total for a member order with a coupon changed” is evidence that the refactoring step failed to preserve behavior. “The code looks prettier” is not enough to prove safety.

### Identifying the Contract to Preserve

Before refactoring, know **what behavior is committed**. Depending on the system, this may include:

- Return values, rounding rules, promotion application order, boundary-value behavior.
- API exceptions or errors, compatibility with callers.
- Database writes, event emission counts, external service call ordering, and retryability.
- Stability under missing data, duplicate data, or concurrency scenarios.
- Performance limits or processing deadlines if part of the operational contract.

**Characterization tests** (*tests recording current behavior*) provide a baseline when specs are missing. However, if current behavior violates confirmed requirements, you must add **spec-driven tests** and fix the bug in a separate step. Do not keep bugs intact just to keep refactoring tests “green.”

## 3. Step-by-Step Example: Extracting a Small Calculation from a Pricing Method

Suppose an e-commerce system has the current rules:

1. Item subtotal equals the sum of `unitPrice × quantity` across line items.
2. `gold` members get 5% off the item subtotal, rounded down to whole VND.
3. Coupon code, if present, applies to the amount **after member discount**; again rounded down.
4. After discounts, if the remaining amount is at least 500,000 VND, shipping is free; otherwise add 30,000 VND.
5. Valid inputs: unit prices and quantities are non-negative integers, coupon percent is an integer from 0 to 100. Validation happens at the caller boundary.

The following TypeScript snippet describes the existing logic:

```ts
type Membership = "regular" | "gold";

type LineItem = {
  unitPriceVnd: number;
  quantity: number;
};

type Cart = {
  items: readonly LineItem[];
  membership: Membership;
  couponPercent?: number;
};

function calculateTotalVnd(cart: Cart): number {
  let subtotal = 0;
  for (const item of cart.items) {
    subtotal += item.unitPriceVnd * item.quantity;
  }

  let afterDiscount = subtotal;
  if (cart.membership === "gold") {
    afterDiscount -= Math.floor(subtotal * 0.05);
  }
  if (cart.couponPercent) {
    afterDiscount -= Math.floor(afterDiscount * cart.couponPercent / 100);
  }

  const shippingFee = afterDiscount >= 500_000 ? 0 : 30_000;
  return afterDiscount + shippingFee;
}
```

This method is not necessarily a severe *Long Method*: it is fairly short and expresses a concrete flow. Yet if in a real system it also mixed inventory checks, logging, API calls, and promotion types, item summation might be a **reasonable first boundary to extract**. Verify that the boundary helps instead of automatically splitting every line into a function.

### Step A — Turn the Specification into Test Cases

Before altering structure, establish baselines for behaviors most likely to break. Example using Vitest:

```ts
import { expect, it } from "vitest";
import { calculateTotalVnd } from "./pricing";

function totalFor(
  amount: number,
  membership: "regular" | "gold" = "regular",
  couponPercent?: number
): number {
  return calculateTotalVnd({
    items: [{ unitPriceVnd: amount, quantity: 1 }],
    membership,
    couponPercent,
  });
}

it("preserves post-discount free shipping threshold", () => {
  expect(totalFor(499_999)).toBe(529_999);
  expect(totalFor(500_000)).toBe(500_000);
  expect(totalFor(500_000, "gold")).toBe(505_000);
  expect(totalFor(500_000, "regular", 10)).toBe(480_000);
});

it("preserves rounding down discounts to whole VND", () => {
  expect(totalFor(101, "regular", 1)).toBe(30_100);
});

it("calculates multi-line and empty carts accurately", () => {
  expect(calculateTotalVnd({
    items: [
      { unitPriceVnd: 200_000, quantity: 2 },
      { unitPriceVnd: 100_000, quantity: 1 },
    ],
    membership: "regular",
  })).toBe(500_000);

  expect(calculateTotalVnd({
    items: [],
    membership: "regular",
  })).toBe(30_000);
});
```

Expectations are calculated from the **example's hypothetical rules**. In a real project, verify them against active requirements; never copy expectations solely because old code returns them.

This test group covers the **499,999/500,000 VND threshold, discount ordering, rounding, multiple line items, and empty cart**. Protecting a larger system also requires checking invalid inputs, side effects, payment integration, and past incident cases.

### Step B — Perform Exactly One Structural Change

The hypothesis for this step is solely: “Extracting item subtotal calculation makes responsibilities clearer without changing outputs.” Apply **Extract Function** without modifying discount formulas or shipping thresholds.

Core diff:

```diff
+function subtotalOf(items: readonly LineItem[]): number {
+  let subtotal = 0;
+  for (const item of items) {
+    subtotal += item.unitPriceVnd * item.quantity;
+  }
+  return subtotal;
+}
+
 function calculateTotalVnd(cart: Cart): number {
-  let subtotal = 0;
-  for (const item of cart.items) {
-    subtotal += item.unitPriceVnd * item.quantity;
-  }
+  const subtotal = subtotalOf(cart.items);

   let afterDiscount = subtotal;
   // Discount and shipping steps remain unchanged.
```

After the change, `calculateTotalVnd` still uses the **exact same subtotal**, discount order, rounding, and free-shipping condition as before. The new function `subtotalOf` accepts only the data needed for one responsibility; it does not mutate external state, make network calls, or rely on global configuration.

This is a **small, verifiable step** because we can answer precisely: “What changed?” — how item summation is organized. “What must remain unchanged?” — all total values and external effects. If tests fail, the investigation area is very narrow.

### Step C — Verify Equivalence and Check for Real Improvement

After changing:

1. Run existing tests, especially boundary cases and related integrations.
2. Inspect the diff to ensure `>= 500_000`, `Math.floor`, or discount order was not accidentally altered.
3. Cross-check before/after outputs using a representative dataset; where suitable, compare via regression datasets or property-based tests.
4. Assess whether the name `subtotalOf` and its placement clarify responsibilities or merely introduce an unhelpful layer of indirection.
5. Proceed with another extraction step only if a concrete risk still merits solving.

Green tests **do not automatically prove complete equivalence**: tests cover only selected cases. Combine contract understanding, diff inspection, boundary tests, and integration tests where side effects exist.

### Step D — If a Bug or New Requirement Appears, Handle It as a Separate Goal

Suppose the business says: “The free-shipping threshold must evaluate on item subtotal **before any discounts**.” Changing:

```diff
-const shippingFee = afterDiscount >= 500_000 ? 0 : 30_000;
+const shippingFee = subtotal >= 500_000 ? 0 : 30_000;
```

is **not pure refactoring**, because, for example, a `gold` member order with a 500,000 VND item subtotal changes from a 30,000 VND fee to free shipping. If the “pre-discount” rule already existed and code implemented it wrongly, this is a **bug fix**; if the rule just changed, this is a **requirement change**. New business tests and an explicit effective-date decision are required.

Therefore, when the initial goal is extracting item summation, **do not silently adjust the shipping condition at the same time**. Multiple goals can ship in one development cycle, yet each goal needs separate tracking and verification.

## 4. Choosing the Change “Slice” by Impact Scope

Line count does not fully predict risk. A one-line edit in a function shared system-wide can be riskier than extracting 50 lines of pure logic with a single caller.

When picking a refactoring step, evaluate five questions:

| Question | A step tends to be safer when... | When to narrow scope or add protection |
| --- | --- | --- |
| **Which responsibility needs clarifying?** | There is one clearly nameable calculation, branch, or rule. | Proposed step redesigns multiple business flows at once. |
| **Who depends on it?** | Callers and integration points are known, contracts are stable. | There are public APIs, external consumers, callbacks, events, or shared data. |
| **Is there a verification baseline?** | Tests exist or characterization tests can cover key inputs/outputs. | Current behavior cannot be reproduced, especially with I/O and state. |
| **Can it release or revert independently?** | Change step is self-contained without synchronizing incompatible versions. | Involves data migrations, multi-service handoffs, or timing constraints. |
| **What is the measurable/observable benefit?** | Reduces real duplication, clarifies responsibility, makes tests easier to write. | Only adding abstraction to make code look “textbook” without concrete need. |

A well-formed testable hypothesis reads:

> “Extract subtotal calculation from `calculateTotalVnd` to reduce the function's responsibilities; results for empty orders, multiple line items, `gold` members, coupons, and both sides of the free-shipping threshold must remain identical.”

This phrasing links **design goal** to **evidence to collect**. It also sets limits: do not change discount order, do not invent a new pricing engine, and do not alter external contracts in that step.

## 5. Applying This by Code Smell Type

Common smells have different “cut points.” There is no mandatory formula forcing one technique across every case.

| Sign | Small step to try | Priority verification | Avoid doing immediately |
| --- | --- | --- | --- |
| **Long Method** | *Extract Function* for one business step with clear inputs/outputs. | Preserve execution order, exceptions, return value, and side effects. | Splitting every few lines into a function, making control flow hard to follow. |
| **Large Class** | Move one cohesive responsibility group to a dedicated class across a stable boundary. | Callers, shared state, object lifecycle, transactions. | Rewriting the entire class before identifying actual responsibilities. |
| **Duplicate Code** | Extract shared logic for **two blocks with identical semantics**, tested on both sides. | Check hidden business differences, boundary rules at each caller. | Merging two similar-looking policies that evolve independently. |
| **Feature Envy** | Try *Move Method* for a calculation clearly belonging to one data object. | Invariants, data ownership, coupling, cross-boundary call count. | Moving behavior across remote services just to cut field access counts. |
| **Shotgun Surgery** | Consolidate one rule into a single owner, migrating callers under a unified contract. | Result parity across callers, ability to run old/new versions concurrently. | Changing all consumers and business policies in one pass without verification. |

Example for **Duplicate Code**: two screens both apply a 5% discount, yet one uses `Math.floor` and the other uses `Math.round`. Before merging, find out whether this is an **inconsistency bug** or **two intentionally different rules**. Until known, extracting a single shared function cannot be concluded safe.

Example for **Shotgun Surgery**: changing a fee requires edits in checkout, invoice, and email. A sensible trial step is creating a single source for determining the fee and migrating **one flow** first while running contract tests comparing results against the old system. Once behavior is verified and compatibility boundaries are clear, migrate the remaining flows.

## 6. Practical Workflow: Every Step Has a Hypothesis and Stopping Criteria

```mermaid
flowchart TD
    A["Observe code smell or maintenance friction"] --> B["Determine behavior and impact scope"]
    B --> C["Choose specific improvement hypothesis"]
    C --> D["Establish suitable tests and baseline"]
    D --> E["Execute one verifiable step"]
    E --> F{"Tests, diff, and contracts all pass?"}
    F -- "No" --> G["Revert or fix within current step scope"]
    G --> D
    F -- "Yes" --> H{"Design goal achieved?"}
    H -- "Yes" --> I["Stop and record outcome"]
    H -- "No" --> C
```

### Before Editing: Gather Useful Context

1. **Read behavior and users of the snippet.** Identify callers, data sources, side effects, error cases, and current rules.
2. **Look for risk evidence.** Bug history, how often the same rule was updated, files changing together, test writing cost; metrics like branch count or function length help guide inspection.
3. **State a hypothesis.** Name one specific difficulty and why the proposed change resolves it.
4. **Pick a verification baseline.** Unit tests, integration tests, contract tests, output log comparisons, latency metrics, or ability to test in isolation.

### During Editing: Protect Behavior

5. **Slice along behavioral boundaries.** Prefer pure calculations, seams with clean interfaces, or logic backed by reliable tests; avoid mixing code moves with policy edits.
6. **Run checks after each meaningful step.** If a diff becomes hard to explain or tests fail, pinpoint why before expanding the change further.
7. **Check indirect effects.** A refactoring that appears to preserve return values might still alter database write order, how errors are thrown, or service call counts.

### After Editing: Evaluate, Then Stop or Continue

8. **Compare against the initial goal.** Are responsibilities clearer? Can the extracted part be tested independently? Did edit points for a future change drop?
9. **Check new costs.** Did it add confusing abstractions, pass-through layers, circular dependencies, memory overhead, or latency?
10. **Document results for review.** The PR should state rationale, scope, what was preserved, tests run, and remaining limitations. Proceed to a next step only when a specific risk remains worth fixing.

**Stopping criteria** matter just as much as starting criteria. Refactoring without a target easily turns into a chain of scope-creeping edits that raise testing cost without clearly helping maintenance.

## 7. How to Pick Small Steps Without Existing Tests?

Legacy code often has few tests, heavy coupling, or cannot run in isolation. You can still move step by step:

- **Bracket current behavior.** Identify typical inputs and outputs, boundary data, database/event effects, and error behavior; record what is confirmed vs. uncertain.
- **Add characterization tests at stable seams.** For instance, test pricing results for a standard order and a discounted order; use API or integration tests if logic relies on side effects.
- **Introduce dependency seams.** For clocks, randomness, external APIs, or dynamic data, pass dependencies via small parameters/adapters to enable repeatable checks. That seam itself needs testing since it is a change.
- **Pick low-state changes first.** Renaming, extracting pure calculations, and deduplicating clear data logic are usually easier to prove than splitting a multi-step transaction.
- **Compare against real outputs where appropriate.** Use scrubbed data or representative synthetic fixtures, record baselines, and compare deltas; never copy personal data into tests.

If critical behavior cannot be verified, **narrow the scope further** or invest first in observability/tests before making deep edits. Deferring an under-evidenced refactoring can be wiser than rewriting an entire class on intuition.

## 8. When Is a Large Change Still Reasonable?

“Prefer small changes” does not mean “never rewrite.” Cases exist where substantial replacement is warranted: legacy technology is end-of-life, current architecture cannot satisfy mandatory requirements, or maintaining compatibility in the old structure costs more than building anew.

Even then, a **large replacement decision still needs a verification plan**:

| Question | Evidence to prepare |
| --- | --- |
| Why can small refactoring steps not meet the goal? | Analysis of current constraints, options tried or ruled out, and relative costs. |
| Which behaviors must remain, and which may change? | API contracts, acceptance criteria, data policies, performance standards. |
| Can migration happen incrementally? | Module boundaries, adapters, contract tests, running two versions in parallel, or rolling out by user cohorts. |
| How will discrepancies be detected? | Output comparison between both versions, canary/feature flags when appropriate, metrics and alerts. |
| How do we back out if rollout fails? | Rollback plan, handling migrated data, compatibility across versions during transition. |

For systems touching payments or critical data, a “big bang” cutover may be unsuitable even when new code is cleanly designed. The new core can be built yet rolled out **per observable flow**, preserving step-by-step verification.

## 9. Mistakes When Applying “Small Steps”

**Measuring smallness solely by line count.** Changing one condition in a widely shared function can impact dozens of flows. Look at caller count, contracts, side effects, and rollback capability.

**Extracting a function while also “cleaning up” business logic.** That mixes refactoring with bug fixes or requirement changes. If behavior needs fixing, write spec-based tests and track it as a separate goal.

**Treating green tests as an absolute certificate.** Green tests prove only what was tested. For logic involving transactions or cross-system calls, assess side effects, failures, concurrency, and real data too.

**Splitting too many functions/classes without improving clarity.** One-line functions merely forwarding to another function sometimes force readers to hop across many files to understand a rule. Measure value by clear responsibility and independence, not new function count.

**Demanding every smell be removed before release.** Not every smell creates meaningful risk. Prioritize parts changing often, causing bugs, or hard to verify, rather than touching rarely edited code just to hit a tool threshold.

**Extending refactoring endlessly with no stopping point.** Every step should have success criteria and a reason for the next step. If marginal benefit is low or risk climbs, stop and save capacity for higher-value work.

## 10. Self-Practice: Picking a Small, Verifiable Change

An ordering service exhibits these signs:

- `OrderService` exceeds 1,000 lines; `placeOrder` calculates prices, reserves inventory, writes orders, and emits events.
- Shipping fees appear in three processing branches, sometimes requiring edits to all three when policy changes.
- Current tests check only one normal order; coupon and payment-failure cases are missing.
- The team wants to rewrite all of `OrderService` in one PR to “wipe out code smells.”

**Question 1:** Which of the items above are merely observations, and what must be verified before modifying?

**Question 2:** Propose a first step with a sufficiently small scope, clear hypothesis, tests, and stopping criteria.

**Question 3:** If tomorrow's shipping rule shifts from a 500,000 VND threshold to 600,000 VND, should that change be bundled into the first PR?

### Suggested Solution Direction

**Question 1:** *Large Class*, *Long Method*, *Duplicate Code*, and potential *Shotgun Surgery* are signs worth examining, not enough to prove the entire class is wrong. Determine where bugs recur, transaction boundaries, side-effect ordering, whether fee calculation is uniform or varies by order type, callers, and test coverage.

**Question 2:** For example, choose to **isolate shipping fee calculation** if the rule genuinely matches across the branches. First write characterization/contract tests for all three branches, especially both sides of the free-shipping threshold and coupon orders. Hypothesis: “Using one shared shipping fee function reduces three edit sites to one while keeping outcomes and side effects equivalent.” Extract and migrate one branch first if the system supports it; check tests and compare outcomes. Stop if branches have unconfirmed policy differences or refactoring violates contracts.

**Question 3:** Changing the threshold is a **requirement change** once approved; it warrants its own acceptance criteria, effective date, and tests. Centralizing shipping fee logic is **refactoring**. Both can be planned sequentially, yet should not be silently mixed in the first step.

## 11. Checklist Before Submitting a Change

Before opening a PR or moving to the next refactoring step, ask yourself:

1. Which **concrete risk** in the code am I addressing, and do I have evidence for it?
2. Have I written a **verifiable hypothesis** instead of a vague goal like “clean up code”?
3. Can the change scope be explained by **one responsibility or one behavioral boundary**?
4. Have current contracts been identified, especially boundary outputs, errors, state, and side effects?
5. Are there sufficient tests or baselines to compare before/after at the highest-risk spots?
6. Did I mix business changes, bug fixes, or performance tuning into refactoring; if so, are they explicitly noted and verified separately?
7. Do the diff, test outcomes, and readability demonstrate **real benefit**?
8. Have **stopping criteria**, rollback capability, and a conditional next step (only if truly needed) been defined?

**Takeaway:** Effective refactoring begins with diagnosis. A small change is valuable when it targets the right risk, preserves committed contracts, and gives reviewers clear evidence. The goal is not rewriting the most code or reaching an ideal design overnight, but **steadily lowering the cost of change under controlled risk**.
