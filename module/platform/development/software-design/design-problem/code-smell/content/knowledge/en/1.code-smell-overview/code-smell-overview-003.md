# The Relationship Between Code Smells, Design Problems, and Cost of Change

A feature may work correctly today yet be very costly to modify next month. For instance, a requirement to "change the Gold customer discount from 10% to 12%" sounds like changing a single number. However, if the same rule is copied into the checkout screen, the invoice-generation service, and the notification job, the team must find every copy, edit them consistently, test multiple flows, and handle the risk of missing one.

This scenario illustrates the relationship between **code smells (suspicious signs in code)**, **design problems**, and the **cost of change**. A code smell is the starting point for investigation rather than proof that the code is wrong on its own. The design problem lies in how responsibilities and dependencies are distributed; the cost of change is the observable consequence when a new requirement passes through that structure.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between a code smell, a design problem, and a functional bug; explain their relationship without conflating the three concepts.
- Recognize common signals such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, and articulate the design hypotheses behind them.
- Analyze why a change can consume time across reading/comprehension, editing, testing, coordination, and rework/incident resolution.
- Use business context, change history, measurements, and tests to decide when to refactor, choose an appropriate technique, and evaluate the outcome.

## 2. Three Distinct Yet Related Concepts

### 2.1. Code Smell: A Sign Worth Questioning

A **code smell** is a characteristic in code that makes a reader suspect the structure may make understanding, testing, extending, or maintaining it harder. For example, a very long method, a class handling many tasks, or multiple identical blocks of logic are all worth inspecting.

However, a smell is **not synonymous with a bug**. A long method can still produce the right output; a duplicated block of code might be intentional because two business processes must evolve independently. Looking only at line count or a smell's name is not enough to demand a code change.

### 2.2. Design Problem: A Structural Cause to Verify

A **design problem** arises when the division of responsibilities, module boundaries, data model, or dependency relationships no longer match actual reasons for change. Common symptoms include:

- **Low cohesion:** a class contains loosely related responsibilities; parts of the class change for different reasons.
- **High coupling:** modifying one rule forces multiple modules to know each other's implementation details.
- **Lack of encapsulation:** a business rule is scattered across many places instead of belonging to a clearly responsible owner.
- **Inappropriate abstraction:** splitting too granularly or bundling too much forces editors to trace through many layers to understand behavior.

Good design does not always mean the fewest classes, fewest lines, or fewest dependencies. The goal is to place parts that **share the same reason to change** close together and establish clear enough boundaries to limit ripple effects.

### 2.3. Cost of Change: What the Team Actually Spends

The **cost of change** comprises the effort and risk required to take a requirement from understanding the problem to operating safely in production. It can be broken down into:

| Cost component | Practical question |
| --- | --- |
| Comprehension and tracing | How many places must you open and how many people must you ask to find where the rule lives? |
| Editing | How many parts must change, and must they stay consistent with one another? |
| Testing and integration | How many scenarios and related systems need verification? |
| Coordination and review | Must multiple teams, owners, or deployments participate together? |
| Rework and incident handling | If an edit is missed or wrong, how large is the expected remediation cost? |

Therefore, counting modified lines of code does not fully reflect the cost. Changing one line in a shared rule may trigger many verifications; conversely, adding many lines inside an isolated module can be relatively safe.

### 2.4. How the Three Concepts Relate

~~~mermaid
flowchart TD
    A["Observed code smell"] --> B["Form design hypothesis"]
    B --> C["Verify with context, change history, and tests"]
    C --> D{"Design problem affecting change?"}
    D -->|"Yes"| E["Scattered responsibilities or improper dependencies"]
    E --> F["Higher comprehension, edit, test effort, and risk"]
    D -->|"Insufficient evidence"| G["Monitor, keep as is, or investigate further"]
    F --> H["Consider refactoring based on benefit and cost"]
~~~

The diagram is a **reasoning process**, not a law stating "whenever there is a smell, cost will rise." The reverse direction matters too: when a change repeatedly touches many places or tends to introduce bugs, look for smells as clues to see where the structure is impeding the team.

## 3. Five Common Code Smells and Design Risks

| Code smell | Easily visible sign | Hypothesis about the design problem | How cost of change may increase |
| --- | --- | --- | --- |
| **Long Method** | A method has many branches, processing steps, and temporary variables; hard to grasp the whole flow | The method bears multiple abstraction levels or multiple responsibilities | Hard to locate edit points, more branches to test, and higher risk of affecting unrelated behavior |
| **Large Class** | A class has multiple loosely related groups of fields, methods, or dependencies | Lack of responsibility boundaries; multiple reasons to change converge in one class | Multiple team members must understand the same class, complex reviews, higher chance of merge conflicts |
| **Duplicate Code** | The same logic or rule appears in multiple locations | One piece of business knowledge has multiple sources of truth | Easy to miss updating a copy; one requirement generates multiple edit and test points |
| **Feature Envy** | A method heavily accesses another object's data/behavior | Behavior may belong to the object being "queried" so often; encapsulation is suboptimal | When the other object's structure changes, many callers must be updated accordingly |
| **Shotgun Surgery** | A small business change typically requires editing multiple classes or files | One responsibility is scattered across many modules | Costly tracing, coordination, synchronization, and cross-module testing |

Smells can **co-occur and stem from the same problem**. For example, a duplicated discount rule is Duplicate Code; if every rule change requires editing five modules, the team also observes Shotgun Surgery. Attaching two labels does not mean there are two independent causes.

Conversely, **one smell can have multiple explanations**. A Long Method may be a clear sequential algorithm, or multiple mixed responsibilities. Feature Envy may indicate a method should move, or it may be an orchestrating service that must coordinate multiple objects. Reasons for change must be identified before concluding.

## 4. End-to-End Example: Changing a Discount Rule

Suppose an e-commerce system has a shared rule: Gold customers receive a 10% discount on the item subtotal. Both the checkout screen and the invoice must use the **same payable amount**. To keep the example easy to follow, monetary amounts are represented as **integer cents**, orders have non-negative subtotals, and the rounding rule is already agreed upon.

### 4.1. Before Improvement: The Rule Is Duplicated

~~~ts
// Shared data type in the example
type Order = {
  subtotalCents: number;
  customerTier: "regular" | "gold";
};

// checkout.ts
function checkoutAmount(order: Order): number {
  const discount = order.customerTier === "gold"
    ? Math.round(order.subtotalCents * 0.1)
    : 0;
  return order.subtotalCents - discount;
}

// invoice.ts
function invoiceAmount(order: Order): number {
  const discount = order.customerTier === "gold"
    ? Math.round(order.subtotalCents * 0.1)
    : 0;
  return order.subtotalCents - discount;
}
~~~

At present, both functions are correct. However, if the policy changes from 10% to 12%, the editor must know about and update both. Updating only checkout can show customers a different amount on the invoice than what they paid.

Analyzing across three layers:

1. **Observed smell:** two functions contain identical discount calculation logic (Duplicate Code); changing the policy requires editing multiple places (a sign of Shotgun Surgery).
2. **Design hypothesis:** the shared discount policy lacks a clear owner; presentation flows are re-implementing the same rule themselves.
3. **Incurred cost:** locating all copies, editing them together, reviewing related flows, and testing consistency. The risk of missing a place grows as the number of copies or teams involved increases.

Before refactoring, confirm with the business that checkout and invoicing truly **share one rule**. If one shows a provisional estimate while the other must apply different legal regulations, forcing both onto one function can create wrong coupling.

### 4.2. Suitable Refactoring: One Place Owns the Rule

Once a shared rule is confirmed, **Extract Function** can centralize the calculation. Both call sites retain their own roles while relying on a single source of truth.

~~~ts
type Order = {
  subtotalCents: number;
  customerTier: "regular" | "gold";
};

// pricing.ts: owner of the pricing policy in the example
function discountCentsFor(order: Order): number {
  if (order.customerTier !== "gold") return 0;
  return Math.round(order.subtotalCents * 0.1);
}

function payableCentsFor(order: Order): number {
  return order.subtotalCents - discountCentsFor(order);
}

// checkout.ts
function checkoutAmount(order: Order): number {
  return payableCentsFor(order);
}

// invoice.ts
function invoiceAmount(order: Order): number {
  return payableCentsFor(order);
}
~~~

In a real project, both call sites import the function from the pricing policy module; they are placed in one code block here to illustrate the dependency flow. When a requirement changes the discount rate, the edit point for the **rule** sits inside **discountCentsFor**, while checkout and invoice can still evolve their own separate responsibilities.

Behavioral tests should be written or confirmed **before** moving code:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  payableCentsFor({ subtotalCents: 10_000, customerTier: "gold" }),
  9_000
);
assert.equal(
  payableCentsFor({ subtotalCents: 10_000, customerTier: "regular" }),
  10_000
);
~~~

These two assertions only illustrate basic cases. In real applications, one should also check rounding rules, boundary values, invalid inputs if the system can receive them, and integration tests ensuring checkout and invoice continue displaying accurately. **Refactoring preserves behavior**; changing the discount rate from 10% to 12% is a separate business change with new expected tests.

### 4.3. How Did the Design Improve?

This refactoring does more than reduce duplicated lines. It clarifies that **discount policy** is an independent responsibility from **checkout display** and **invoice issuance**. Expected benefits are fewer edit points when the shared policy changes, lower risk of inconsistency, and easier policy testing at a discoverable boundary.

However, if **pricing.ts** later absorbs all kinds of taxes, shipping, coupons, and accounting rules that do not share the same reason to change, it can become a new **Large Class/Large Module**. Useful refactoring must continue respecting responsibility boundaries rather than dumping everything into a shared utility.

## 5. Why Can Smells Increase the Cost of Change?

### 5.1. Comprehension Cost and Change Impact

With **Long Method**, an editor may have to understand dozens of conditional branches before daring to change one small step. With **Feature Envy**, an editor must trace another object's state to see which conditions hold. When information and responsibility sit far from where behavior executes, the mental context required grows.

A useful concept here is **change impact**: the components that may need editing or verification due to a requirement. A large scope is not automatically bad; changing a public protocol can legitimately touch many clients. The problem arises when a change *inherently belonging to one responsibility* spreads to many places due to design.

### 5.2. Testing Cost and Regression Risk

When logic is duplicated or cross-coupled, each edit point can introduce a differing edge case. Testing depends not only on the number of modified files, but also on **potentially affected behavior**: conditions, shared data, side effects, API contracts, and execution order. A long method with many branches can increase the paths requiring coverage, though line count **does not automatically equal** testing complexity.

### 5.3. Coordination Cost and Feedback Speed

A **Large Class** or **Shotgun Surgery** can cause multiple people to edit the same area of code, leading to difficult reviews and merge conflicts. One responsibility spanning multiple teams also increases communication overhead and waiting for sign-off. Conversely, splitting into many independent modules only helps if those boundaries match how responsibilities change together.

### 5.4. A Simple Cost Model

We can use a mental model, not treating it as an exact measurement:

\[
C_{\text{change}} \approx C_{\text{understand}} + C_{\text{edit}} +
C_{\text{verify}} + C_{\text{coordinate}} + E(C_{\text{rework}})
\]

Where \(E(C_{\text{rework}})\) is the expected cost of rework or incident remediation, accounting for probability of occurrence. Quantities can be measured in person-hours, or converted to monetary cost if the team has a consistent calculation method.

A **hypothetical** example for a recurring type of change request:

| Activity | Before improvement | After improvement |
| --- | ---: | ---: |
| Finding and understanding places containing the rule | 2 hours | 1 hour |
| Editing code | 3 hours | 1 hour |
| Testing and verification | 3 hours | 2 hours |
| Review, coordination | 1 hour | 1 hour |
| **Total for one change** | **9 hours** | **5 hours** |

Thus, each change **could** save 4 hours under this assumption. Yet refactoring also carries upfront cost and risk. If refactoring and verification cost 12 hours total, it takes roughly **three similar changes** to break even under the simple model; only from the fourth change onward does net benefit begin. When the probability of future changes is low, the economic outcome can look very different.

The numbers only illustrate how to ask questions, not universal benchmarks for code smells. In real systems, one must also factor in incident severity, test reliability, time until payoff, and cost of maintaining the new abstraction.

## 6. Verifying Code Smells with Evidence

To avoid editing code based on gut feeling, turn every smell into a **testable hypothesis**. For example: "The loyalty rule is scattered, so every policy update forces the team to edit multiple modules and risks missing one." Then gather appropriate evidence.

| Evidence source | What can be observed? | Limits to keep in mind |
| --- | --- | --- |
| Requirements and business context | Which parts truly must change for the same reason; which responsibility boundaries make sense | Two similar-looking blocks of code may belong to two different policies |
| Commit/PR history | Which files are frequently edited together for the **same requirement**; follow-up fix commits | Files appearing in the same commit is insufficient to conclude bad coupling |
| Structural metrics | Method length, branch complexity, number of dependencies, code duplication level | Numeric thresholds only help prioritize inspection, not prove guilt |
| Operational and process data | Change lead time, regression bugs, review duration, rework count | Influenced by requirement size, people, process, and test quality |
| Tests and small change experiments | Whether current behavior is protected; whether splitting responsibilities reduces blast radius | Green tests do not prove all behaviors are covered |

A pragmatic investigation approach:

1. **Pick a real change scenario.** Find a recent requirement that touched many places or took a long time; clearly state which business rule is changing.
2. **Pinpoint the pain.** Separate time spent reading/understanding, editing, testing, and waiting on coordination. Specify which difficulties come from code structure.
3. **State the design hypothesis.** For example, "multiple copies of the same policy" or "the class carries three responsibilities with different change cadences."
4. **Cross-check evidence.** Read use cases and change history; verify tests protecting behavior; check if anything refutes the hypothesis.
5. **Weigh benefit against risk.** If upcoming changes exist and the new boundary makes sense, refactor incrementally; if evidence is weak, document and monitor instead of editing mechanically.

For instance, a 120-line method may not need splitting if it describes a linear, stable, readable transformation with clear tests. Conversely, a 40-line method that calls an API, prices items, and persists data may harbor multiple reasons to change and be worth closer inspection.

## 7. From Design Hypothesis to Refactoring Technique

**Refactoring** is changing internal structure so code becomes easier to understand and modify **while preserving observable behavior**. Choose a technique based on the **confirmed problem**, not merely upon seeing a smell's name.

| Once the problem is confirmed | Techniques that may fit | What to check after editing |
| --- | --- | --- |
| Long Method mixes steps with clear names and responsibilities | **Extract Method/Function**, simplify conditionals, separate steps at an appropriate abstraction level | Step names are clearer; control flow, side effects, and outputs remain unchanged |
| Large Class contains groups of responsibilities changing for different reasons | **Extract Class**, move methods/fields to the responsible object | New boundaries have good cohesion; no hard-to-trace forwarding chains created |
| Duplicate Code represents the same business knowledge | **Extract Function/Module**, share an appropriate policy or abstraction | Call sites truly share the policy; two independent business rules are not forced into one rule |
| Feature Envy due to misplaced behavior | **Move Method**, **Extract Class**, or add a meaningful domain method on the data owner | Reduced exposure of internal details; avoid dependency cycles or overloaded objects |
| Shotgun Surgery due to one scattered responsibility | **Move Method/Field**, encapsulate the rule, or reorganize modules by reason to change | The same change traverses fewer places while retaining necessary integrations |

**Extract Method** can shorten a Long Method yet fail to solve the real problem if the new methods still carry multiple responsibilities together. Similarly, extracting Duplicate Code into a broadly shared "utility" can increase cross-system coupling. The key yardstick is clarity of **behavior ownership** and the impact on subsequent changes.

### Safe Refactoring Sequence

1. Describe current behavior and invariants to preserve: inputs, outputs, exceptions, side effects, contracts with other modules.
2. Add or verify **characterization tests** for existing behavior, especially at risky branches and integration points.
3. Perform one small step such as extracting a function or moving a responsibility; avoid mixing business changes into the same step.
4. Run appropriate tests, compare behavior, review dependency flow, and continue to the next step when evidence is sufficient.
5. During subsequent changes, track edit count, comprehension time, and regression bugs to evaluate the initial hypothesis.

If tests are lacking and the system is high-risk, the first task may be **building verifiability**. There is no reason to treat every refactoring as safe merely because it is labeled "code cleanup."

## 8. When Not to Refactor Mechanically

- **Syntactic overlap with different reasons to change:** experimental discounts and contract discounts may look identical today yet evolve independently. Merging them prematurely creates false coupling.
- **Stable, rarely changing functionality:** overhauling an old, hard-to-test area may cost more than expected benefits, especially without upcoming related requirements.
- **Mandatory system-level dependencies:** changing a public API may require updating multiple consumers; bad Shotgun Surgery cannot be concluded solely from the number of changed repositories.
- **Over-splitting that breaks reading flow:** breaking a clear procedure into too many one-line functions can force readers to jump back and forth constantly.
- **Optimizing a single metric:** lowering line count or cyclomatic complexity does not guarantee shorter delivery time or fewer real defects.

Therefore, instead of setting a goal to "eliminate all smells," ask: **"Which kinds of changes does the current structure make hard, where is the evidence, and which part of the cost will the new design reduce?"**

## 9. Framework for Maintaining a Module

When encountering suspicious code, you can jot down brief notes using the template below so the team decides together:

| Question | Example with the discount policy |
| --- | --- |
| What is the observed smell? | Duplicate Code in checkout and invoice; changing the rule requires editing both |
| What is the suspected design problem? | No single owner for the shared pricing policy |
| Which kind of change is affected? | Adjusting Gold discount rates and eligibility conditions |
| What evidence supports/refutes it? | Both flows use the same rule; PR history shows both were edited together; business confirms amounts must match |
| Where does the concrete cost lie? | Finding copies, synchronized edits, multi-flow testing, risk of amount mismatch |
| What is the smallest useful solution? | Extract a shared pricing policy while keeping the interfaces of both flows |
| How do we prove behavior did not change? | Tests for payable amounts across tiers, rounding cases, and integration tests |
| How do we know the solution added value? | Future policy changes require fewer edit points and yield fewer inconsistency bugs |

There is no need to fill out this table for every function. It is especially helpful when the team is weighing a substantial refactoring, has multiple ways to organize responsibilities, or needs to explain why one smell deserves priority over others.

## 10. Takeaways

**A code smell is a signal; a design problem is a hypothesis about the cause; cost of change is the consequence to verify through real work.** Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery help direct where to investigate without supplying automatic conclusions.

When components are organized by responsibility and reasons to change, teams generally find it easier to scope, modify, and test requirements. Refactoring creates value when it clarifies that structure at a reasonable cost and risk while tests protect existing behavior. Sound decisions rely on context and evidence, not on counting smells or shortening code at all costs.
