# Cohesion and How to Identify Mixed Responsibilities

> **Chapter:** Design Foundations  
> **Scope:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells, verifying with context, tests, and metrics, and choosing appropriate refactorings.

**Cohesion** describes how closely the parts inside a software unit—a function, class, module, or component—serve **one meaningful purpose**. When the parts are tightly related by responsibility, it is usually easier to understand what the unit does, explain why it changes, and test it. When a unit collects unrelated tasks, seemingly small changes can pull in multiple logic branches and multiple kinds of regression bugs.

Evaluating cohesion is not just about length, method count, or automated measurement formulas. We need to answer: **"What is this unit responsible for, and how do its internal parts contribute to fulfilling that responsibility?"**

After this lesson, you can:

- Explain cohesion and distinguish it from coupling (the degree of dependency between units).
- Identify classes/functions with mixed responsibilities, especially when **Large Class, Long Method, Feature Envy, Divergent Change**, or **Shotgun Surgery** appears.
- Build method–data maps and reason-to-change maps; use the results as **hypotheses to verify**.
- Use tests, change history, and cohesion metrics within their proper limits.
- Perform small, behavior-preserving refactorings and avoid mechanical class splitting.

## 1. What Is Cohesion?

Suppose a `ShippingFeePolicy` class only calculates delivery fees based on address, weight, and shipping rules. Methods for zone lookup, fee calculation, and applying minimum thresholds may look quite different syntactically, yet **together they serve a single policy**. We have reason to consider this class cohesive.

Conversely, a `UtilityManager` that calculates shipping fees, sends emails, draws charts, and deletes temp files gathers barely related tasks. Placing them in the same class simply because "they are all utilities" typically yields low cohesion: there is no sufficiently specific business purpose explaining why they must live together.

A useful set of self-check questions:

1. Can the unit's responsibility be described in **one specific sentence** without listing a string of disconnected tasks?
2. Do the methods together protect a single meaningful rule, invariant, or process?
3. Do real-world changes touch multiple parts of the unit **for the same reason**?
4. If one group of methods is removed, does the remainder lose a core duty or simply become more independent?

No single question is enough to conclude; they are ways to generate design hypotheses.

### Cohesion Does Not Mean "Smaller Classes Are Always Better"

A large class can be cohesive if it handles a complex yet unified algorithm. A class with only a few methods can still have low cohesion if each method serves a different business concern. Likewise, a short method can mix authorization checks, price calculation, and external API calls. **Size only helps locate where to read more closely.**

### How Does Cohesion Differ from Coupling?

| Aspect | Cohesion | Coupling |
| --- | --- | --- |
| Question | What common goal do the **internal** parts serve? | How heavily does this unit depend on **external** units? |
| Good example | `OrderPricing` focuses on pricing policy | `OrderPricing` only needs order data and clear policies |
| Signal worth reviewing | One class handles pricing, emailing, and file export | Editing email formatting forces edits to pricing code due to unnecessary dependencies |
| Design target | Clear responsibilities, meaningful collaboration among parts | Clear boundaries and dependency contracts, minimal change propagation |

"**High cohesion, low coupling**" is a useful guideline, not an absolute formula. A cohesive class still needs to depend on other services to fulfill its feature; what matters is **the kind of dependency, dependency direction, and reasons to change**.

## 2. Commonly Referenced Forms of Cohesion

The traditional classification below provides shared vocabulary when reading code. Do not score mechanically, because a single module may exhibit multiple forms of cohesion and modern design also depends on context.

| Form of Cohesion | Parts Are Placed Together Because… | Example | Evaluation Hint |
| --- | --- | --- | --- |
| **Coincidental** | No clear relationship | `Helpers` containing date conversion, sending mail, and reading files | Usually a sign of mixed responsibilities |
| **Logical** | Same category of operation, yet performing separate tasks | A `process(mode)` function handling email, SMS, or file write via branches | May need Strategy or separate contracts if branches change independently |
| **Temporal** | Executed at the same point in time | Initializing cache, DB connection, and metrics registration at startup | May suit a lifecycle orchestrator; check where details are owned |
| **Procedural** | Steps are invoked in sequence | `prepare()` validates input, then logs and sends a notification | Same execution order does not prove shared responsibility |
| **Communicational** | Operating on the same dataset | Functions reading and updating one configuration structure | Check whether they share policies and invariants |
| **Sequential** | Output of one step is input to the next | Parse → normalize → validate data | Can be a cohesive pipeline if serving one task |
| **Functional** | Collaborating to serve a single clear task | Calculating total amount according to the order's pricing policy | Usually the level of cohesion worth aiming for |

An event handler may consist of diverse steps yet remain cohesive because all of them execute **one use case**; a class operating on the same database table is not necessarily cohesive if it bundles reporting, authorization, and billing. Therefore, use the table as a **map of questions**, not a rigid ranking chart.

## 3. How Does Cohesion Relate to Code Smells?

Cohesion is a design principle; a code smell is an **observable symptom**. A smell may suggest low cohesion, yet does not by itself prove flawed design.

| Symptom | Why Does It Suggest Mixed Responsibilities? | What Needs Further Verification? |
| --- | --- | --- |
| **Large Class** | Class contains weakly related groups of methods and state | Do the groups have independent reasons to change, or do they jointly protect one complex model? |
| **Long Method** | Function combines many steps, possibly mixing computation and I/O | Do the steps share one goal? Would splitting make data communication more complex? |
| **Feature Envy** | Method of class A constantly uses internal data of class B | Does the behavior actually belong to B, a separate policy, or valid orchestration by A? |
| **Divergent Change** | Same class must be edited for multiple unrelated business reasons | Can it be split into responsibility groups with independent tests and contracts? |
| **Shotgun Surgery** | One small rule is scattered across multiple components that must be edited together | Is there one piece of knowledge needing centralized ownership, or multiple legitimate impacts of a single feature? |
| **Duplicate Code** | Classes may each keep copies of the same rule | Do the two snippets share semantics and reasons to change? |

In particular, **Divergent Change** looks from one class outward: *one unit edited for many reasons*. **Shotgun Surgery** looks from one requirement outward: *one reason forcing edits across many units*. Both can appear together, yet neither can be inferred solely from line counts.

## 4. Case Study: Which Responsibilities Does `OrderManager` Mix?

Consider a simplified TypeScript example from a sales system. Prices here are represented as integers in the smallest currency unit to make behavior easy to observe. Assume the business has confirmed that both the confirmation email and the CSV report display **the exact same total amount** returned by the calculation function.

```ts
type OrderLine = { unitPriceCents: number; quantity: number };
type Order = { id: string; customerEmail: string; lines: OrderLine[] };

interface EmailGateway {
  send(to: string, subject: string, body: string): Promise<void>;
}

class OrderManager {
  constructor(private readonly email: EmailGateway) {}

  totalCents(order: Order): number {
    return order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }

  async emailReceipt(order: Order): Promise<void> {
    const total = this.totalCents(order);
    await this.email.send(
      order.customerEmail,
      `Receipt ${order.id}`,
      `Total: ${total} cents`
    );
  }

  exportCsv(orders: Order[]): string {
    return [
      "orderId,totalCents",
      ...orders.map(order => `${order.id},${this.totalCents(order)}`)
    ].join("\n");
  }
}
```

This class works under its assumed contract, yet three questions need clarification:

- **Pricing calculation rules** change when pricing policies or summation rules change.
- **Email content and delivery channel** change when notification requirements change.
- **CSV format** changes when integration or reporting requirements change.

All three groups share the word "order," and both `emailReceipt` and `exportCsv` call `totalCents`; **sharing a helper function does not mean they share the same responsibility**. If changing an email template forces reopening and retesting the entire pricing/reporting class, that is a lead worth investigating. If this class is actually a thin *adapter* or *facade* for a well-bounded use case, coordinating multiple operations is not inherently a smell; inspect the real code, class name, and how it changes.

### Method, Data, and Reason-to-Change Map

| Method | Primary Data / Objects Used | Decision It Owns | Possible Reasons to Change |
| --- | --- | --- | --- |
| `totalCents` | `Order.lines` | Total amount prior to additional policies | Pricing formula |
| `emailReceipt` | `customerEmail`, `id`, `EmailGateway`, `totalCents` | Notification content and delivery | Email template, delivery channel, send error handling |
| `exportCsv` | `id`, `totalCents`, CSV specification | Export data structure | Format, column order, file consumer integrations |

If you only count that all methods accept `Order`, you easily overestimate cohesion. A **reason-to-change map** helps distinguish "using the same data type" from "owning the same responsibility."

### Visualizing Impact Flows

```mermaid
flowchart LR
    P["Pricing rule changes"] --> M["OrderManager"]
    E["Email template changes"] --> M
    C["CSV format changes"] --> M
    M --> T["Calculate total"]
    M --> N["Send notification"]
    M --> X["Export report"]
```

The diagram shows **three independent reasons converging on one class**. This is a hypothesis of Divergent Change and low cohesion; change history and tests are still needed to confirm the severity of harm.

## 5. From Symptom to Controlled Refactoring

Do not split a class immediately upon seeing three method groups. First confirm the behavior to preserve: output of `totalCents`, email subject and body, CSV row/column ordering, and how mail-sending errors are propagated. If the email needs the total locked at payment time while the report needs reconciliation figures, the two flows **may not** share the current calculation; the next example only applies when their business contracts genuinely match.

When evidence shows the three responsibilities change independently, a small option is letting each component own one decision:

```ts
class OrderTotalCalculator {
  totalCents(order: Order): number {
    return order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }
}

class OrderReceiptSender {
  constructor(private readonly email: EmailGateway) {}

  async send(order: Order, totalCents: number): Promise<void> {
    await this.email.send(
      order.customerEmail,
      `Receipt ${order.id}`,
      `Total: ${totalCents} cents`
    );
  }
}

type OrderCsvRow = { orderId: string; totalCents: number };

class OrderCsvExporter {
  export(rows: OrderCsvRow[]): string {
    return [
      "orderId,totalCents",
      ...rows.map(row => `${row.orderId},${row.totalCents}`)
    ].join("\n");
  }
}
```

The application layer can **orchestrate**: call `OrderTotalCalculator` to get the amount, pass the result to `OrderReceiptSender`, or build `OrderCsvRow` items for `OrderCsvExporter`. The classes do not need to know policies outside their responsibilities. In a real product, you also need to consider CSV escaping, transaction boundaries, when prices are locked, email retry logic, and which version of an order is being read; none of those may be altered arbitrarily during a behavior-preserving refactoring.

```mermaid
flowchart TD
    U["Use case: confirm order / export report"] --> P["OrderTotalCalculator"]
    U --> R["OrderReceiptSender"]
    U --> X["OrderCsvExporter"]
    R --> G["EmailGateway"]
    P --> O["Order data"]
```

**Key evaluation point:** changing the email template is now localized to `OrderReceiptSender`, changing CSV columns to `OrderCsvExporter`, and total pricing policy to `OrderTotalCalculator`. A use-case orchestrator class can be completely cohesive if its responsibility is **coordinating the workflow**, without holding all the details of each policy.

### Preserving Behavior with Tests

Before changing anything, capture the verified behavior from old code and business requirements:

| Test | Input / Action | Behavior to Preserve |
| --- | --- | --- |
| Total calculation | Two lines: `2 × 300` and `1 × 400` (cents) | `1000` cents |
| Order with no lines | `lines = []` | `0` cents per the example contract |
| Email | Order `O-7`, email `a@example.test`, total `1000` | Sent to exact address, subject `Receipt O-7`, body `Total: 1000 cents` |
| CSV | List of two orders in a deterministic order | Header `orderId,totalCents`; row order and values preserved |
| Email error | `EmailGateway.send` rejects Promise | Error still propagates to caller, if that was pre-refactoring behavior |

Tests should combine unit tests for pricing, tests with a fake/spying gateway for email, and output formatting tests for CSV. For inputs containing commas/newlines in `orderId`, verify actual escaping rules before declaring the CSV export code complete. If you discover old behavior that violates business rules, separate the **bug fix** from the **refactoring** so each change is evaluated independently.

## 6. Process for Identifying Mixed Responsibilities in Real Code

```mermaid
flowchart TD
    A["Select class or function to inspect"] --> B["Read call flows and describe purpose"]
    B --> C["Group methods by data, policy, and side effects"]
    C --> D["List independent reasons to change"]
    D --> E["Verify against commits, bugs, tests, and domain experts"]
    E --> F{"Are mixed responsibilities causing real cost?"}
    F -- "Unclear" --> G["Document / gather more evidence / keep as-is"]
    F -- "Yes" --> H["Write contract-protecting tests"]
    H --> I["Extract / Move / separate policy step by step"]
    I --> J["Run tests and evaluate new dependencies"]
```

### Step 1: Identify One Unit and One Change Scenario

Ask: "If next month we need to change the discount formula, edit the email template, or add a CSV column, what specifically must be touched?" Instead of declaring "`OrderManager` is too big," write a concrete hypothesis: "Changing the email template forces editing the class containing pricing logic; they have independent reasons to change."

### Step 2: Draw a Responsibility Map

For each method, note **inputs, data read/written, side effects, decision rules, external systems called, and causes for change**. Group methods sharing the same invariants or policies. Be careful with orchestrator methods: they may call many collaborators and still be cohesive because all calls serve one use case.

Supporting questions:

- Does one group of methods use only one group of fields, while another group uses completely different fields?
- Which group owns business rules; which group merely transforms data or calls infrastructure?
- Is there a clear business concept explaining why everything lives in the same class?
- When one rule changes, do the other groups have a legitimate reason to change with it?

### Step 3: Cross-Check Evidence Instead of Concluding by Intuition

| Evidence Source | What Can It Confirm? | How Can It Be Misinterpreted? |
| --- | --- | --- |
| **Commits / pull requests** | Which method groups changed for different requests; which files change together | One commit may bundle multiple tasks, so "changed together" does not prove dependency |
| **Tests and isolatability** | Whether pricing policy can be tested without setting up mail/DB | Lack of tests may be testing debt, not necessarily low cohesion |
| **Dependency and data diagrams** | Whether method/field groups barely interact or have improper external dependencies | Pure methods that barely use fields can still be cohesive by purpose |
| **Bugs and fix history** | Whether one change routinely breaks other parts or requires broad testing | Bugs may stem from missing requirements or missing tests, not solely design |
| **Conversations with domain owners** | Whether logic groups share the same policy and data lock-in timing | Identical method names can hide two distinct rules |

### Step 4: Set "Improvement" Criteria Before Refactoring

For example: "Editing the email template touches only the notification component; pricing tests need no fake email; observable values and formats remain unchanged; no circular dependencies are introduced." Do not set a goal that every class must stay under a fixed line threshold.

### Step 5: Split One Meaningful Boundary, Verify, Then Proceed

Candidate techniques include **Extract Method** when a function has distinct clear steps; **Extract Class** when a method group jointly owns a responsibility; **Move Method** when behavior sits far from the data/policy it needs; **Extract Policy/Strategy** when rules change independently. Move in logical groups, keep public signatures/contracts where possible, run relevant tests, and check call sites. If splitting produces objects that merely forward calls or increases data passed across many layers, revisit the hypothesis.

## 7. Cohesion Metrics: Useful for Scoping, Not Replacing Judgment

Tools can compute **LCOM (Lack of Cohesion of Methods)** or related variants by examining how often methods share data fields. Generally, **high LCOM in a given formula** suggests groups of methods sharing little state; however, **LCOM has multiple definitions and scales**, so numbers cannot be compared across two tools without knowing the formula.

An **illustrative** matrix example, not a standard LCOM calculation:

| Method | `pricingRules` | `emailGateway` | `csvOptions` |
| --- | :---: | :---: | :---: |
| `totalCents` | ✓ |  |  |
| `applyPriceRule` | ✓ |  |  |
| `sendReceipt` |  | ✓ |  |
| `formatReceiptEmail` |  | ✓ |  |
| `exportCsv` |  |  | ✓ |
| `formatCsvColumn` |  |  | ✓ |

Three clusters sharing no state are a **signal to investigate** three responsibilities. However, in a stateless orchestrator class, methods might access no fields at all yet execute the same workflow. Conversely, a "god class" where every method touches a `context` field may appear cohesive by field-counting while actually mixing many policies.

When evaluating a metric, ask:

1. Which **LCOM variant** is the tool using, what is the unit of measurement, and how does it handle `static` methods, inheritance, properties/getters, and dependency injection?
2. Does the metric measure **data coupling** or reflect **business reasons to change**? The two can differ.
3. Is this class a domain entity, pure utility, stateless service, or orchestrator? Interpret metrics differently by role.
4. Do other signals—branch complexity, collaborator count, co-change history, test runtime, and regression bugs—tell the same story?

There is no universal threshold like "LCOM above X requires splitting the class." Metrics can help **prioritize reviews** and track before/after trends with the same tool, then verify through real change flows.

## 8. When to Split, When to Keep As-Is?

| Situation | Approach and Rationale |
| --- | --- |
| Two method clusters handle two independently changing policies, hard to test in isolation | Consider Extract Class/Policy and verify both separate contracts |
| One large class whose entire logic jointly maintains invariants of a complex structure | Can keep; splitting arbitrarily easily breaks invariants and increases coupling |
| Orchestrator making several calls to payment, inventory, email within one use case | Can be cohesive under **orchestration responsibility**; check whether detailed business rules are embedded inside |
| Multiple pure functions sharing no fields that are clear steps of one algorithm | Look at data flow and purpose instead of concluding from LCOM |
| Two calculation components looking similar yet having different policies/change cadences | Keep separate to avoid wrong abstraction; only extract genuinely shared parts |
| A class with many dependencies that almost never changes and has stable tests | Note for observation; prioritize work with concrete payoff |

**Do not improve cohesion by shattering every class into dozens of single-method classes.** That design can force developers to jump across too many files to read code or modify features. The goal is boundaries where developers understand *who owns which rule* and *where changing a rule takes effect*.

## 9. Practice Exercises and Self-Assessment

**Exercise 1 — Long Method or a Cohesive Pipeline?** The function `parseImportFile` has 90 lines: reading records, normalizing dates, validating formats, building an error list, and returning import results. Steps chain output to input and serve the single goal of importing data. What evidence would you gather before applying Extract Method?

*Hint:* Check step names and boundaries, branch complexity, edge-case tests, side effects, and shared data flow. Pure steps can be extracted for easier testing; 90 lines alone is not enough to conclude low cohesion.

**Exercise 2 — Large Class with Multiple Reasons to Change.** `CustomerService` manages addresses, evaluates credit scores, sends marketing emails, and generates sales reports. Build a table of the four functional groups with data used, responsible stakeholder, and reasons to change. Which can stay in one domain policy, and which should be separated?

*Hint:* Distinguish customer domain concerns from credit policy, communications, and reporting; avoid creating another equally huge `CustomerService` under a new name.

**Exercise 3 — Feature Envy or Proper Orchestration?** `CheckoutUseCase` calls `stock.reserve`, `pricing.quote`, `payment.charge`, and `order.save` within a transaction. The function does not read internal fields of those services. Is there sufficient reason to Move Method into `Order`?

*Hint:* Not yet. Coordinating multiple services may be the exact responsibility of the use case. Check whether it contains detailed pricing/inventory rules or merely invokes appropriate contracts.

**Exercise 4 — Reading Evidence.** A class's LCOM increased after refactoring, yet updating fee policy dropped from four edit points to one and business tests now run independently. Is it reasonable to conclude the refactoring failed?

*Hint:* Do not conclude from a single metric. Inspect the formula, class roles, coupling risks, and behavior; the design goal may have improved even though field-based metrics moved differently.

### Short Intake Sheet for a Low-Cohesion Candidate

```text
Unit:               OrderManager
Observation:        Total calculation, email sending, CSV export live in one class
Hypothesis:         Three groups have independent reasons to change
Needed evidence:    PRs changing email/CSV/pricing; what tests must be set up?
Counter-evidence:   Class is merely a thin use-case facade holding no details
Behavior to keep:   Monetary values, email content, CSV order/format, errors
Refactor trial:     Separate calculator / sender / exporter per contract
Success criteria:   Change policies separately; isolated tests; no bad coupling added
Decision:           Split only when hypothesis is confirmed and benefits are clear
```

## Key Takeaways

**Good cohesion means the internal parts together serve one meaningful responsibility**, not merely sharing a data type, being named after the same entity, or living in the same file. When suspecting **Long Method, Large Class, Feature Envy, Divergent Change, or Shotgun Surgery**, map responsibilities, inspect independent reasons to change, verify using **context, tests, history, and metrics**, and only then pick a refactoring. A design change worth keeping must make modifying code **easier to understand, easier to verify, and less prone to propagating risk** while protecting confirmed business behavior.
