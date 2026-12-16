# The Relationship Between Code Smells, Technical Debt, and Internal Quality

During software development, a system may function properly today yet become increasingly difficult to modify in subsequent releases. **Code smells** help spot signs worth investigating in source code; **technical debt** describes future costs or risks that current technical choices may defer; and **internal quality** reflects how well the inner structure supports understanding, testing, and changing the software.

This lesson belongs to the **Code Smell Overview** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** topic. The topic aims to identify indicators such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them using context, tests, and metrics, and select suitable refactoring approaches. Most importantly, understand **three closely related yet non-identical concepts**: spotting a code smell does not prove severe technical debt exists, and removing a code smell does not automatically improve real-world quality.

## 1. Three Concepts to Distinguish

### 1.1. Code Smell: A Signal to Investigate

A code smell is an observable characteristic in source code or code organization suggesting that the design *may* contain an issue hurting maintainability. A long method, similar logic appearing in many places, or a class frequently reading and processing another class's data can all be signals.

A code smell is **not direct proof of a defect**. A long method might describe a clear sequential process that rarely changes and has solid tests. Conversely, a very short method can still cause trouble if it hides complex dependencies or forces many components to change simultaneously.

Therefore, the proper question is: *How is this characteristic making reading, editing, testing, or changing the code difficult, and in what specific context?*

### 1.2. Technical Debt: The Cost of a Technical Choice Over Time

Technical debt is a way to conceptualize technical trade-offs that make future work costlier or riskier. For instance, a team copies a pricing rule into two processing flows to hit a launch deadline. At that moment, the decision may be reasonable; later when the rule changes, the team must locate, edit, and reconcile both copies.

The debt metaphor commonly has two parts:

- **Principal:** the estimated effort required to improve the structure, tests, or design causing friction.
- **Interest:** the extra effort, delay, or risk incurred on subsequent modifications while that obstacle persists.

This is a decision-making metaphor, not a sum measurable precisely from a single metric. Some debt is **taken on intentionally** to validate a product early; other debt accrues unintentionally due to shifting requirements, limited domain knowledge, or aging structures no longer fitting. A once-good decision can become debt as context evolves.

Not every code smell generates significant interest: code that rarely changes may incur little cost, while short code sitting on a critical payment path can pose high risk.

### 1.3. Internal Quality: The Ability to Work Sustainably with the Codebase

Internal quality consists of design and source code attributes directly experienced by the development team, such as:

- **Understandability:** execution flow and business meaning can be determined without tracing through too many places.
- **Cohesion:** elements within a module serve a clear shared purpose.
- **Appropriate coupling:** changing one place triggers few unnecessary edits elsewhere.
- **Testability:** scenarios can be constructed, results observed, and regressions detected at reasonable cost.
- **Modifiability:** new requirements can be added, bugs fixed, or implementations replaced without abnormal blast radius.

These attributes differ from **external quality** visible to users, such as correctness, stability, and performance. Software can still run accurately even while its inner structure impedes development. However, chronically weak internal quality makes external defects likelier during future changes.

| Perspective | Core question | Example evidence |
| --- | --- | --- |
| Code smell | What suspicious structural signs exist in the code? | A billing rule repeated across multiple functions; one change spans many classes |
| Technical debt | How does that sign or decision increase future cost, delay, or risk? | Every rule update requires multi-location edits and once missed one |
| Internal quality | Does current structure help or hinder comprehension, testing, and change? | Blast radius, coupling level, clarity of responsibilities, test reliability |

## 2. How Do They Connect?

A code smell can be a **symptom** of an ill-fitting design. If that symptom makes upcoming changes costlier or more error-prone, the team has grounds to describe it as an item of technical debt. When the cause lies in cohesion, coupling, or testability, the debt also indicates internal quality needs improvement.

~~~mermaid
flowchart TD
    A["Design decisions and development context"] --> B["Source code structural characteristics"]
    B --> C["Code smell detected"]
    C --> D["Cross-check context, edit history, tests, and metrics"]
    D --> E{"Significant friction or change risk?"}
    E -- "Yes" --> F["Describe concrete technical debt item"]
    E -- "No evidence yet" --> G["Monitor and re-evaluate when context changes"]
    F --> H["Consider refactoring, tests, and prioritization"]
    H --> I["Improve comprehension, testability, and modifiability"]
    I --> D
~~~

The diagram depicts an **evaluation process**; it does not claim every smell creates debt, nor that every refactoring improves all quality attributes. For example, splitting one function into 20 small functions across many files may shrink function length while making control flow harder to trace. Similarly, forcing two *incidentally* similar code blocks into one abstraction can couple independent changes together.

The relationship also runs in reverse: teams can spot technical debt from **actual cost of change**, then trace back to structural causes even when code shows no prominent flags under automated thresholds.

## 3. How Do Common Code Smells Affect Technical Debt?

| Code smell | Typical sign | Potential costs / risks | What to verify before editing |
| --- | --- | --- | --- |
| **Long Method** | One function performs many steps and contains many branches or domain concepts | Hard to understand individual rules, hard to isolate tests, easy to break unrelated behavior | Do branches serve distinct responsibilities? Do tests cover critical cases? |
| **Large Class** | One class holds multiple loosely related groups of data and behavior | Changing one feature impacts another; merge conflicts when multiple people edit the same class | Do method groups share the same reason to change? Is cohesion genuinely low? |
| **Duplicate Code** | Similar rule or algorithm maintained in multiple places | Missing a copy on edit, diverging logic, higher testing cost | Do both segments share the same meaning and change together, or just share syntax? |
| **Feature Envy** | A method continually accesses another object's data to decide behavior | Leaking representation details; changing data layout requires edits in many places | Which object truly owns the rule? Will moving behavior create dependency cycles? |
| **Shotgun Surgery** | A small business change requires scattered edits across many classes/files | Increased change scope, review time, and risk of omission | Does commit/PR history show one reason to change repeating across components? |

A system can exhibit **multiple smells simultaneously**. For example, a pricing rule sits inside a Large Class, is copied across several flows (Duplicate Code), and every price update edits many places (Shotgun Surgery). If the team only splits the class while leaving the rule scattered, the cost of change may not drop.

## 4. End-to-End Scenario: VIP Discount Rule

Suppose an e-commerce system has two flows: calculating checkout payment and displaying the invoice amount. Both apply a 10% VIP discount. Monetary values are stored in the **smallest currency unit** (e.g., cents), and discount rates are expressed in basis points (10,000 bps = 100%) to avoid storing money as floating-point numbers.

### 4.1. Before: Same Rule in Two Places

~~~ts
type Tier = "standard" | "vip";
type Order = { subtotalCents: number; tier: Tier };

function checkoutPayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    (order.subtotalCents * (10_000 - discountBps)) / 10_000
  );
}

function invoicePayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    (order.subtotalCents * (10_000 - discountBps)) / 10_000
  );
}
~~~

This is a **Duplicate Code** candidate because both functions execute the same business rule. When the VIP promotion changes, an editor might update checkout and forget invoice. If that has already happened or edit history shows repeatedly updating both places, the team gains evidence of **technical debt**: every policy update pays extra searching, synchronization, and verification costs.

However, confirm both flows **genuinely use the same rule**. If invoices must preserve the rate locked at transaction time while checkout uses the active promotional rate, mechanically merging both behaviors into one shared function will violate domain semantics. An appropriate model might instead persist the applied policy onto the transaction and separate responsibilities clearly.

### 4.2. After: One Place Owns the Calculation

Once confirmed that both flows use the same rule, **Extract Function** can define the calculation once:

~~~ts
type Tier = "standard" | "vip";
type Order = { subtotalCents: number; tier: Tier };

function payableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    (order.subtotalCents * (10_000 - discountBps)) / 10_000
  );
}

export function checkoutPayableCents(order: Order): number {
  return payableCents(order);
}

export function invoicePayableCents(order: Order): number {
  return payableCents(order);
}
~~~

Both public functions keep their distinct roles for each flow while calling one calculation. Example tests with Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  checkoutPayableCents,
  invoicePayableCents,
} from "./pricing";

describe("Current payment calculation rule", () => {
  it("applies 10% VIP discount across both flows", () => {
    const order = { subtotalCents: 10_000, tier: "vip" } as const;
    expect(checkoutPayableCents(order)).toBe(9_000);
    expect(invoicePayableCents(order)).toBe(9_000);
  });

  it("keeps full price for standard customers", () => {
    const order = { subtotalCents: 10_000, tier: "standard" } as const;
    expect(checkoutPayableCents(order)).toBe(10_000);
    expect(invoicePayableCents(order)).toBe(10_000);
  });

  it("preserves rounding rule on odd amounts", () => {
    const order = { subtotalCents: 105, tier: "vip" } as const;
    expect(checkoutPayableCents(order)).toBe(95);
    expect(invoicePayableCents(order)).toBe(95);
  });
});
~~~

**Critical boundary:** moving the calculation into a shared function while keeping the 10% discount is *refactoring* because intent preserves observable behavior. Changing the rate from 10% to 15% is a *business requirement change* needing new expected tests and should be done as a separate step. In production systems, also test invalid inputs, point-in-time policies, currency rounding rules, and integration between flows.

### 4.3. What Actually Improved?

In this example, the expected gain is not saving a few lines of code. The gain is **one reason to change having one clear management point**, lowering policy-drift risk and centralizing calculation tests. This improves modifiability, testability, and responsibility cohesion, thereby reducing the future cost viewed as technical debt "interest."

To validate effectiveness, the team should observe subsequent rule updates: do they touch fewer places, do tests catch invoice mismatches, were new dependencies introduced? Clearing a static analyzer's Duplicate Code warning is only an auxiliary signal.

## 5. From Signs to Evidence: Do Not Judge by Line Count Alone

Static analysis tools can point out areas to review, yet **numeric thresholds do not replace design judgment**. An 80-line function can be clearer than eight functions with fragmented control flow; high test coverage does not guarantee tests assert the right rules.

When reviewing a code smell, combine at least three groups of evidence:

1. **Code structure:** branch complexity, method length, duplicated blocks, dependency relationships, responsibilities, and cohesion across components. This hints *where an issue might exist*.
2. **Change history and actual work:** edit frequency, files frequently changing together, PRs updating the same rule, regression bugs, comprehension/review time. This hints *how the issue is currently imposing cost*.
3. **Behavioral verifiability:** unit tests, integration tests, edge cases, tests capturing existing behavior (characterization tests), data setup effort, and environment dependencies. This hints *whether improvements can be made safely*.

For example, a high-complexity file untouched for three years may be low priority in a stable product. Meanwhile, a short file edited weekly—accompanied by regression bugs or five-location updates—can be a hotspot worth addressing early. For components directly affecting security, payments, or data integrity, **failure severity** can also raise priority even when edit frequency is modest.

Interpret metrics in context:

| Evidence / metric | Helps answer | Limits to remember |
| --- | --- | --- |
| Cyclomatic / cognitive complexity | Is conditional flow hard to trace or test? | Does not directly measure correctness or business meaning |
| Duplication ratio, count of places with same rule | Is missing a copy on edit likely? | Syntactically similar code may not belong in one abstraction |
| Change frequency, code churn, hotspots | Which component is both complex and frequently modified? | Few commits does not mean low risk; project phase affects numbers |
| Co-changed files, change amplification | Is one requirement scattered across many components? | Some cross-module changes are legitimate, e.g., protocol updates |
| Edit/review time, regression defects, test stability | Is cost of change showing up in delivery workflow? | Affected by team skill, requirement scope, infrastructure, and process |
| Test coverage and assertion strength | Is there a safety net for refactoring? | Coverage does not prove tests detect wrong behavior |

Prefer trends and concrete cases over a single point-in-time snapshot. For example, reading two or three recent PRs involving a rule is usually far more informative than merely seeing a "method too long" alert.

## 6. When Should Technical Debt Be "Paid Down"?

Not every code smell needs fixing upon discovery. Priority depends on **likelihood of continuing to pay interest**, **consequence if a change fails**, **value of improvement**, and **execution cost/risk**.

Evaluate using four questions:

1. **How often will this area change?** Components receiving frequent new requirements are likelier to generate larger ongoing costs.
2. **What extra effort does each change currently incur?** Searching multiple locations, writing duplicate tests, long review times, or risk of missing an edit?
3. **How severe are mistakes?** Minor display glitches differ from billing errors, data loss, or business-invariant violations.
4. **Can it be improved safely?** Are there reliable tests, small edit scope, clear responsibility boundaries, and an incremental rollout path?

An *illustrative* estimate can clarify decisions: suppose each rule change currently costs 2 extra hours synchronizing copies; after refactoring it takes 0.5 hours; initial refactoring and testing cost 4 hours. Estimated savings are **1.5 hours per change**, so roughly **three future changes** break even on the initial 4 hours (excluding deployment risk and bug-reduction gains). This is a thinking aid, not a law; if no future changes are expected, time savings may never materialize.

Practically, prioritize via:

- **Address alongside related changes:** an upcoming feature edit is directly impeded by the smell; add tests, refactor one small step, then implement the requirement.
- **Schedule dedicated technical work:** strong evidence of recurring cost, high risk, or multiple impacted flows; scope and acceptance criteria should be discussed explicitly.
- **Monitor intentionally:** the smell is visible yet rarely changes, has low impact, or the right fix remains uncertain; record the hypothesis and triggers to re-evaluate.

Do not treat remaining smell count as the sole optimization target. A campaign to "zero out all warnings" easily breeds unnecessary abstractions, churns stable code needlessly, and distracts from real risks.

## 7. Evidence-Based Refactoring Workflow

**Step 1 — State the problem with a change example.** Instead of "this class is messy," record: "Changing the VIP policy requires editing both checkout and invoice; the last PR missed invoice." Specify behavior to preserve.

**Step 2 — Confirm responsibilities and business boundaries.** Ask whether code blocks share the same reason to change; inspect tests, domain experts, and decision history. Do not merge concepts that merely match by coincidence.

**Step 3 — Build a safety net.** Run existing tests, add tests for critical behaviors and edge cases. If legacy systems lack tests, start with characterization tests recording existing behavior; distinguish current behavior from required behavior.

**Step 4 — Pick the smallest technique addressing the cause.** For example, Extract Method/Extract Function for a cohesive step; Extract Class when responsibilities have independent reasons to change; Move Method when behavior belongs to another object's data; consolidate duplicated rules *after* confirming shared meaning. For Shotgun Surgery, re-establish responsibility boundaries so one reason to change lives in the right place.

**Step 5 — Preserve behavior, test, and review incrementally.** Compare outputs and side effects; run automated tests as well as needed integration checks. Especially verify APIs, persisted data, call order, exceptions, and concurrency if relevant.

**Step 6 — Observe outcomes.** Does the next change need fewer edit points, easier reviews, and fewer bugs? If not, revisit the hypothesis about the cause of technical debt rather than assuming "cleaner-looking code" is enough.

A brief note can align the team:

> **Sign:** Duplicate Code across two billing flows.  
> **Evidence:** Two PRs modified the same rule in two places; one invoice discrepancy occurred.  
> **Risk:** Mismatch between displayed amount and checkout charge when policy updates.  
> **Proposed solution:** Move calculation to the component owning pricing rules, preserve historical transaction semantics, add tests for both flows.  
> **Definition of done:** Old and new tests pass; updating active rules edits one location; past invoices still display accurately.

## 8. Common Misconceptions

**"Having a code smell means the code is buggy."** Not necessarily. A smell is a signal to examine design, whereas a bug is behavior deviating from requirements. A smell can exist long-term without incidents; a severe defect can also sit inside very tidy code.

**"Every code smell is technical debt that must be paid immediately."** Prioritize only when backed by a convincing hypothesis about cost or risk. Refactoring also carries opportunity cost and can cause regressions without a safety net.

**"Making code shorter improves quality."** Fewer lines do not automatically improve readability or reduce coupling. Quality comes from sound responsibility boundaries, verifiability, and real cost of change.

**"High coverage proves refactoring is safe."** Coverage only shows which lines/branches executed during tests; weak assertions or missing edge cases can still miss bugs. Examine test quality and integration behavior as well.

**"Since we are refactoring, we might as well change the rule too."** Mixing structural changes with business changes makes pinpointing bugs harder. Separating steps keeps reviews and verification clear.

## 9. Self-Check Your Reasoning

Consider two scenarios:

- **Scenario A:** a 120-line method handles legacy data formatting; it has comprehensive tests, barely changed in three years, and is off the critical path.
- **Scenario B:** three 15-line functions hold the same limit rule; it changes monthly and once caused a bug when one function was missed.

Going by code length alone flags A far more readily. Yet if the goal is cutting development cost and risk over coming months, **B usually merits higher investigation priority**: there is evidence of frequent change and past divergence. Even then, do not merge all three functions immediately; first verify they share one policy, check audit/history needs, and add tests. A can simply be monitored until an edit need or new risk arises.

### Takeaway

**Code smells point out where to ask questions. Technical debt explains why that friction may make the future costlier. Internal quality describes how well the structure supports safe, sustainable change.** To move from detection to action, always tie signs to context, edit history, tests, and a targeted refactoring technique.
