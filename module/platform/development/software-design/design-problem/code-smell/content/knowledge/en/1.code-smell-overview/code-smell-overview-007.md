# What Is Refactoring and the Requirement to Preserve Behavior

During software development, some pieces of code still work properly yet become increasingly hard to understand, test, and change. A function that is too long, a class bearing too many responsibilities, or the same rule copied in multiple places may be a **code smell**: a signal needing investigation into design quality. **Refactoring** is the way to improve code structure once sufficient grounds exist, while preserving what the system commits to exposing externally.

This lesson belongs to **Code Smell Overview**. The goal is to understand refactoring and behavior preservation accurately, distinguish it from bug fixing or adding features, and use context, tests, and metrics to decide when to refactor. Code smells such as *Long Method, Large Class, Duplicate Code, Feature Envy*, and *Shotgun Surgery* serve as recurring examples; the mere appearance of a smell is not enough to conclude an immediate edit is required.

## 1. What Is Refactoring?

**Refactoring** is changing the internal organization of software to make code easier to read, understand, test, or maintain, **without intentionally altering observable behavior under the active contract**.

For example: extracting a pricing block in a long function into clearly named smaller functions; moving a method operating primarily on another class's data to the class owning that data; or consolidating duplicated code that genuinely represents the same rule into one place. Consumers of the feature still receive the same results and committed effects.

Distinguish three types of work that are often conflated:

| Activity | Primary purpose | Expected behavior |
| --- | --- | --- |
| **Refactoring** | Improve structure, responsibilities, and modifiability | Preserved under the active contract |
| **Bug fixing** | Fix behavior deviating from requirements | Behavior changes in the buggy case |
| **Feature development** | Add or change business requirements | Behavior added or changed per new specification |

All three can occur during the same development cycle, yet should be separated into easily verifiable changes. Changing both structure and pricing calculation simultaneously makes it hard to tell which change caused a failing test.

## 2. What Exactly Does "Preserving Behavior" Preserve?

Behavior is what a user, integrating system, or calling component can **observe and rely on** within the scope of the contract. Given the same valid inputs and relevant conditions, the versions before and after refactoring must exhibit equivalent outcomes.

This goal can be expressed in notation:

\[
\operatorname{Obs}(P, x, e) = \operatorname{Obs}(P', x, e)
\]

Where \(P\) is the code before editing, \(P'\) is the code after editing, \(x\) is an input within the supported domain, \(e\) represents relevant environmental conditions, and \(\operatorname{Obs}\) is the portion of behavior exposed by the contract for observation. This is a **design goal**, not something a handful of automated tests can prove absolutely.

Depending on the system, behavior to preserve includes:

- **Return values:** calculation results, API response payloads, rounding rules, element order when order matters, date/time formatting, and serialized data.
- **State and side effects:** data persisted to the database, write counts, emitted events, sent notifications, transactions, or state updates.
- **Error conditions:** acceptance/rejection of inputs, error types, HTTP status codes, error messages if external callers depend on them, and timing of failures when meaningful to the contract.
- **Interaction interface:** names, signatures, visibility, and usage of public APIs; calls from other components must continue working.
- **Committed operational characteristics:** such as transaction atomicity, access permissions, event ordering, or time limits if these factors are part of the requirements.

Local variable names, file layout, line counts, private function structure, or internal call counts do not necessarily need to stay identical. Those are usually implementation details that refactoring may alter. Conversely, never assume logs, query order, or concurrent execution outcomes are "internal": if users or monitoring systems rely on them, clarify the contract before editing.

**Scope note:** "preserving behavior" does not mean every execution must have identical millisecond timing. However, a refactoring that breaches committed latency thresholds, breaks compatibility, or alters outcomes under concurrency cannot be deemed safe just because simple output tests stay green.

## 3. Example: Splitting a Long Function Without Changing Pricing Rules

Suppose a system calculates the payable amount for a shopping cart. The current rule sums `unitPrice * quantity` in cart-line order, discounts 10% with code `SAVE10` when the pre-discount subtotal reaches at least 500,000, and rounds **once at the end** using `Math.round`.

### Before Refactoring

```ts
type CartLine = {
  unitPrice: number;
  quantity: number;
};

type DiscountCode = "NONE" | "SAVE10";

export function calculatePayable(
  lines: readonly CartLine[],
  code: DiscountCode
): number {
  let subtotal = 0;
  for (const line of lines) {
    subtotal += line.unitPrice * line.quantity;
  }

  const discount =
    code === "SAVE10" && subtotal >= 500_000
      ? subtotal * 0.1
      : 0;

  return Math.round(subtotal - discount);
}
```

The function is still short, yet already contains three distinct operations: summing prices, calculating discount, and computing the payable total. If the logic grows more complex later, this is a sensible place to consider **Extract Function**. There is no need to split solely because a function hits a line threshold; the decision depends on comprehension and actual change frequency.

### After Refactoring

```ts
type CartLine = {
  unitPrice: number;
  quantity: number;
};

type DiscountCode = "NONE" | "SAVE10";

function calculateSubtotal(lines: readonly CartLine[]): number {
  let subtotal = 0;
  for (const line of lines) {
    subtotal += line.unitPrice * line.quantity;
  }
  return subtotal;
}

function calculateDiscount(
  subtotal: number,
  code: DiscountCode
): number {
  return code === "SAVE10" && subtotal >= 500_000
    ? subtotal * 0.1
    : 0;
}

export function calculatePayable(
  lines: readonly CartLine[],
  code: DiscountCode
): number {
  const subtotal = calculateSubtotal(lines);
  const discount = calculateDiscount(subtotal, code);
  return Math.round(subtotal - discount);
}
```

The two new functions clearly express two sub-rules. The updated version preserves `calculatePayable`'s public signature, summation order, 500,000 threshold, 10% rate, and final rounding point. Splitting the function aims to clarify responsibilities; it adds no new discount policies.

### Verifying with Behavioral Tests

With Vitest, tests can be written before moving code and rerun untouched after every change:

```ts
import { describe, expect, it } from "vitest";
import { calculatePayable } from "./cart";

describe("calculatePayable", () => {
  it("applies no discount below threshold", () => {
    expect(
      calculatePayable([{ unitPrice: 199_990, quantity: 2 }], "SAVE10")
    ).toBe(399_980);
  });

  it("applies 10% discount right at 500,000 threshold", () => {
    expect(
      calculatePayable([{ unitPrice: 250_000, quantity: 2 }], "SAVE10")
    ).toBe(450_000);
  });

  it("applies no discount when code is NONE", () => {
    expect(
      calculatePayable([{ unitPrice: 500_000, quantity: 1 }], "NONE")
    ).toBe(500_000);
  });

  it("preserves rounding at the final step", () => {
    expect(
      calculatePayable([{ unitPrice: 500_005, quantity: 1 }], "SAVE10")
    ).toBe(450_005);
  });

  it("handles empty cart", () => {
    expect(calculatePayable([], "SAVE10")).toBe(0);
  });
});
```

These tests verify important rule cases: near the threshold, at the threshold, without discount code, rounding, and empty input. Real systems need additional tests for the **supported input domain**, such as large quantities, currency precision, invalid inputs, or external service interactions if any. This example uses `number` to stay focused on refactoring technique; do not infer that floating-point numbers suit all financial applications.

### Which Changes in This Example Would No Longer Be Pure Refactoring?

| Operation | Impact | Conclusion |
| --- | --- | --- |
| Extracting addition into `calculateSubtotal` while preserving calculation and order | Output per rule unchanged | Refactoring |
| Lowering threshold from `500_000` to `400_000` | Carts from 400,000 up to below 500,000 newly receive a discount | Business change |
| Changing `Math.round` to `Math.floor` | Cases with fractional parts can yield different amounts | Behavior change |
| Rounding each line item before summing | Can produce a different sum than rounding once at the end | Behavior change |

A change can be a valid business improvement yet still **not** be refactoring if it alters behavior. Label and test each change type accurately so reviewers know what was permitted to differ.

## 4. Recognizing Code Smells to Guide Refactoring Direction

In the code smell module, design indicators help pose questions: *where is a responsibility misplaced, what makes changing it hazardous, and what evidence shows it needs editing?* The table below lists hypotheses to test, not formulas to apply mechanically.

| Code smell | Signs to verify in context | Techniques to consider | Behavior-preservation risks to watch |
| --- | --- | --- | --- |
| **Long Method** | A function performs many hard-to-name steps; editing one rule requires reading unrelated branches | **Extract Function**, separating computation from side effects | Execution order, early `return`, exception handling, and shared mutable variables |
| **Large Class** | A class bears multiple reasons to change; loosely related method groups are edited together inside one class | **Extract Class**, dividing responsibilities | Public API, object lifecycle, shared state, and interactions between methods |
| **Duplicate Code** | The same rule appears in multiple places and frequently requires synchronized edits | **Extract Function**, unifying logic with shared meaning | Two snippets that look similar on the surface yet differ in boundary conditions or business policy |
| **Feature Envy** | A method uses another object's data more than its own | **Move Method**, placing behavior with the right owner | Access permissions, object invariants, dependencies, and side-effect ordering |
| **Shotgun Surgery** | A small requirement routinely triggers edits across scattered files/classes | Consolidate rules, **Move Method**, or redesign module boundaries | Inter-component contracts, event flows, API versions, and transaction scopes |

For instance, two syntactically similar access-control checks applied to two roles with distinct regulations are not necessarily **Duplicate Code** to merge right away. Similarly, a long class caused by auto-generated data types does not necessarily have the same responsibility issue as a *Large Class* continuously modified alongside multiple feature groups.

Before deciding, ask: how often does this code change; which bugs have occurred; which components depend on it; which behaviors do tests cover; will the planned split clarify responsibility boundaries? **A smell is a signal to investigate, not proof that the design is definitely flawed.**

## 5. Safe Refactoring Workflow

1. **Define a specific goal.** For example: extract discount calculation from the order-processing function because the two rules have different change lifecycles. Avoid vague goals like "make code cleaner."
2. **Establish a baseline.** Read requirements, callers, and contracts; note existing tests, critical behaviors, known bugs, and metrics to compare. For legacy code lacking tests, write *characterization tests* capturing actual behavior before altering structure.
3. **Scope the impact.** List inputs, outputs, written state, exceptions, transactions, dependencies, and public APIs. Identify what may vary internally and what must stay unchanged.
4. **Pick one small transformation.** For example: only Extract Function to separate a calculation, without simultaneously altering data structures or optimizing algorithms. Use IDE refactoring tools when helpful, yet still review the result.
5. **Run checks immediately after each step.** Prioritize unit tests close to logic; add integration/contract tests for databases, APIs, events, and cross-component flows. Compare before/after outputs on the same input suite when needed.
6. **Evaluate benefits and commit traceable changes.** Check whether design goals improved, tests remain green, and diffs are easy to review; if there is no clear gain or risk increased, consider reverting or choosing another path.

The practical loop typically looks like:

```text
Observe smell + verify problem
               ↓
Identify contract and current behavior
               ↓
       Reliable baseline tests
               ↓
     One small refactoring step
               ↓
        Run tests + review
               ↓
  Goal met? ── No ──> Revisit or revert
               │
              Yes
               ↓
   Save step, continue if needed
```

For software lacking tests, characterization tests reduce risk yet can accidentally "freeze" an existing bug. If a bug is discovered, record current behavior and handle the bug fix as a separate change with new expected specs. Pure refactoring does not automatically validate or fix pre-existing bugs.

## 6. What Evidence Confirms Behavior Was Preserved?

No single test or code-quality metric suffices to guarantee all behavior stayed unchanged. Combine multiple verification layers proportionate to the risk of the change.

| Verification method | Question it answers | Limits to understand |
| --- | --- | --- |
| **Unit tests** with typical and boundary cases | Do function/class rules still return expected results? | Can miss external dependencies and unthought-of cases |
| **Integration/contract tests** | Do DB, HTTP, message broker, serializer, and API interactions stay accurate? | Costly to set up and still cannot cover all state combinations |
| **Characterization/golden-master tests** | For the same inputs, do before and after outputs match? | May record bugs too; overly broad snapshots are brittle and hard to explain |
| **Diff review, static analysis, type checks** | Were signatures, branches, calculation order, or dependencies changed accidentally? | Does not prove runtime behavioral equivalence |
| **Operational metrics and post-deploy observation** | Did latency, errors, resource use, or transactions shift abnormally? | Supplementary evidence only; requires comparison under equivalent load and environment |

High test coverage shows many lines/branches executed, **not** that assertions are right or all bugs were caught. Tests need meaningful assertions, boundary data, and checks on truly important side effects. For money, dates/times, authorization, or concurrency logic, boundary cases matter more than mechanically inflating test counts.

To evaluate *design benefit*, track branch complexity (cyclomatic complexity), method/class size, duplication level, coupling, number of areas modified per business change, and comprehension/edit time. These are **indicators for discussion**, not metrics to optimize at all costs: splitting one function into dozens of tiny fragments can reduce each function's length while making control flow harder to trace.

## 7. Common Pitfalls

**Changing policy while refactoring.** For instance, restructuring discount checks and "while at it" changing thresholds, rounding, or error responses. Whenever that happens, record it as a behavior change and create matching tests, ideally in a separate step.

**Merging code solely for textual similarity.** Two branches looking alike today may represent two independent policies. Merging too early creates coupling where editing one rule changes the other. Verify they truly share responsibility and tend to change together.

**Moving logic with side effects while ignoring order.** Moving DB writes, event emissions, or permission checks into new functions can shift error timing, execution order, or transaction atomicity. Check execution flow and test at integration boundaries.

**Trusting green tests blindly.** A test suite may lack boundary cases, invalid inputs, race conditions, or external API consumers outside the repository. Choose verification depth proportional to risk; consider monitored rollouts for critical components.

**Measuring success by lines removed.** Writing shorter code does not automatically improve maintainability. Refactoring success means clearer responsibilities, safer business changes, lower blast radius, and improved system comprehensibility.

## 8. Self-Check Scenario

A `createOrder` function currently validates the cart, calculates pricing, deducts inventory, persists the order, and emits an event. The team wants to split it into smaller functions. Answer for yourself:

1. Which outputs, errors, and side effects must be documented before splitting?
2. If previously a failed order save prevented emitting the event, which split risks breaking this rule?
3. Are unit tests checking total price sufficient? What integration checks are needed for inventory, transactions, and events?
4. If the team also wants to fix an incorrect discount rule, how should that change be organized for easy review and fault localization?

**Comparison hint:** define the order-creation contract, atomicity of inventory/order persistence, event emission conditions, errors, and observable states. Total-price tests are necessary but insufficient: verify results and side effects both on success and on mid-flow failure. Fixing the discount rule is a bug fix or requirement change, so it should have tests expressing the new behavior and stay cleanly separated from moving code.

## Takeaways

- Refactoring improves **internal structure** while preserving **committed behavior**; business output changes or bug fixes must be identified separately.
- Code smells like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery indicate **where to investigate**, not automatic orders to apply a specific technique.
- Understand contracts, add appropriate tests, take small incremental steps, and check both **outputs and side effects** to lower risk.
- Design metrics and tests supply evidence, yet the final refactoring decision must rest on context and practical maintainability.
