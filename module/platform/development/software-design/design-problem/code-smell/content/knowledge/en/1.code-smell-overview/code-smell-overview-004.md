# Distinguishing Observable Symptoms from Underlying Design Causes

> **Chapter:** Code Smell Overview  
> **Focus:** Reading signals in source code as an invitation to investigate, identifying the design mechanism harming maintainability, and choosing refactoring only after gathering evidence.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **observable symptoms** (code smells), **impact on development**, **causal hypotheses**, and **verified causes**.
2. Explain why Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery do not automatically equate to a specific design flaw.
3. Use business context, data paths, change history, tests, and source code metrics to test competing hypotheses.
4. Choose a refactoring direction aligned with responsibilities and reasons to change; evaluate outcomes via preserved behavior and actual modification cost.

## 1. A Code Smell Is a Sign, Not a Conclusion

In software design, a **code smell** is a structural sign in source code suggesting that readability, modifiability, testability, or extensibility *may* be at risk. A smell is not necessarily a bug: the program may still return right results. Nor is a smell sufficient to conclude flawed design: a long method implementing a linear, stable, easily tested algorithm can carry less risk than a system of dozens of unnecessary abstraction classes.

When reading source code, keep four layers of information distinct:

| Layer | Question to answer | Example |
| --- | --- | --- |
| **Observation / symptom** | What can we see and verify? | The pricing method has 180 lines and accesses many customer attributes. |
| **Impact** | During maintenance, what actually becomes hard or error-prone? | A discount change requires editing the API, reports, and emails; related tests are brittle. |
| **Causal hypothesis** | Which responsibility-allocation mechanism could explain this? | Pricing rules are scattered; the orchestrating class holds business policy. |
| **Evidence-backed cause** | What data distinguishes this hypothesis from alternative explanations? | Policy-change commits consistently touch the same pricing locations; tests show three places computing differently. |

For instance, saying "this method is too long because of bad design" mixes observation with conclusion. A more testable statement is: "the method is long, containing input validation, discount rules, and order persistence; three logic groups changed for three different requirements in history. This class may be carrying multiple responsibilities." That remains a **hypothesis** until context and consequences are examined.

~~~mermaid
flowchart LR
    A["Observable symptom"] --> B["Causal hypothesis"]
    B --> C["Seek supporting and refuting evidence"]
    C --> D{"Hypothesis strong enough?"}
    D -- "Not yet" --> B
    D -- "Yes" --> E["Choose refactoring by responsibility"]
    E --> F["Preserve behavior, re-measure cost of change"]
~~~

**Principle:** A smell is a *signal to investigate*, not a command to "extract a method," "split the class," or "apply a design pattern."

## 2. One Symptom Can Have Multiple Causes

The five common code smells in this module clearly illustrate the difference between what is visible and the underlying mechanism.

| Symptom | Observable via | **Possible** causes | What to verify before editing |
| --- | --- | --- | --- |
| **Long Method** | Many lines, branches, and temporary variables in one method. | Mixing steps with distinct reasons to change; inherently complex algorithm; missing meaningful abstractions. | Do blocks have distinct goals? Do they often change independently? Can steps be named without breaking reading flow? |
| **Large Class** | Class with many methods, attributes, dependencies, or feature groups. | Multiple responsibilities bundled together; a domain object with legitimately broad scope; auto-generated code; integration orchestrator. | Which method groups share which state? Which groups change together? Would splitting create cyclic dependencies or data leakage? |
| **Duplicate Code** | Repeated structures, calculations, conditions, or sequences of operations. | One rule copied; syntactic similarity with different semantics; two business variants evolving independently. | Do both places share the **same reason to change**? Do they share the same rounding, error, and exception rules? |
| **Feature Envy** | A method repeatedly reads data from another object to make decisions itself. | Misplaced behavior; missing domain API; a service legitimately coordinating multiple objects. | Who owns the invariants and policy? If moved, does the receiving object have the right data and responsibility? |
| **Shotgun Surgery** | One small requirement forces coordinated edits across many files/classes. | Scattered policy; data/dependencies spanning many layers; or a change genuinely involving multiple modules. | Are files modified because of **the same business decision**? Are multiple places recomputing the same rule? |

### 2.1. Long Method Does Not Always Stem from the Same Problem

A long parser function might describe a tight state machine; splitting it too finely disrupts traceability. In contrast, a checkout function that is long because it calculates taxes, applies coupons, sends notifications, and persists to the database typically mixes multiple responsibilities with different lifecycles. Tools might flag both as "Long Method," yet the appropriate responses differ:

- For a unified algorithm: prioritize clarifying variable names, conditional branches, state tables, and edge-case tests; apply **Extract Method** only for blocks with clear meaning.
- For mixed responsibilities: find policy and orchestration boundaries; **Extract Class**, **Move Method**, or introducing a suitable domain object may apply.

**Line count does not determine the cause.** Line count helps prioritize inspection; it does not prove a misplaced responsibility.

### 2.2. Duplicate Code Is Not Always One Shared Rule

Two screens contain similar-looking code that "multiplies amount by a rate, then rounds." However, one calculates checkout payment while the other computes accounting report figures. If payment rounds per line item while reporting rounds on the total, merging them into a shared function solely due to syntactic similarity can create wrong coupling.

Conversely, if three independent places implement *the exact same tax regulation* and always must change together when tax rates change, that is strong evidence a single policy is duplicated. Extract a **shared business concept** and define its output contract; avoid creating a utility function merely to "eliminate duplicate lines."

### 2.3. Shotgun Surgery Is Not Simply "Many Files Edited"

Renaming a public API can legitimately require updating many clients. Yet a requirement to "change delivery fee calculation" that forces edits across controller, email, reports, and invoicing because each computes the fee independently points to **fragmented decision ownership**. Counting files is step one; investigate *why each file had to change*.

## 3. End-to-End Example: Do Not Fix Symptoms Before Finding Responsibility

Suppose an e-commerce app has the following simplified TypeScript snippet. Type and repository names are illustrative only, not standalone runnable code.

~~~typescript
class CheckoutController {
  constructor(private orders: OrderRepository) {}

  checkout(order: Order): Receipt {
    const subtotal = order.items.reduce(
      (sum, item) => sum + item.unitPrice * item.quantity, 0
    );

    let discount = 0;
    if (order.customer.level === "GOLD") {
      discount += subtotal * 0.1;
    }
    if (order.coupon?.active) {
      discount += Math.min(order.coupon.amount, subtotal * 0.2);
    }

    const shipping = order.address.country === "VN"
      ? 25_000
      : 150_000;

    const total = Math.max(0, subtotal - discount) + shipping;
    this.orders.save(order, total);
    return { total };
  }
}
~~~

### 3.1. What Can Be Observed, and What Cannot Yet Be Concluded?

We can observe that the controller digs deeply into order data, computes discounts and shipping fees itself, and saves the result. That is a sign of **Feature Envy** toward domain data, potentially turning into **Long Method** as rule branches grow. However, from this snippet alone we **cannot** yet conclude that every calculation must move into the **Order** object: the project might intentionally use plain data models and separate policy services.

Questions to answer:

1. Which teams own customer-tier, coupon, and shipping policies? On what schedule does each policy change?
2. Do any other places also calculate discounts or shipping fees, such as invoicing or a mobile app?
3. Is **Order** a behavioral entity, an immutable record, or an API DTO? What are its valid responsibilities?
4. Does saving the order require transactional/consistency control with the calculated price?
5. How do current tests cover expired coupons, total discounts exceeding subtotal, international orders, negative amounts, and currency rounding?

Only answers to these questions determine design boundaries. Seeing many dot-accesses on attributes is not enough to conclude **Move Method** is the right choice.

### 3.2. Two Competing Hypotheses

| Hypothesis | Supporting evidence | Weakening evidence |
| --- | --- | --- |
| **H1: The controller wrongly owns pricing and shipping policies.** | Every policy change edits the controller; multiple APIs duplicate calculations; business tests depend on the web environment. | The controller only invokes configured rules without deciding them; price changes occur solely inside a policy module. |
| **H2: The controller is a reasonable orchestrator; difficulty mainly stems from unclear writing.** | Rules are simple and stable; no duplication; easy to test; method orchestrates in business order. | Every coupon change ripples across web, email, and data exports; conditional complexity keeps growing. |

If H1 is corroborated, pricing calculation can move into policy services while the controller retains orchestration responsibility. Example of a **conditional design target**:

~~~typescript
class CheckoutController {
  constructor(
    private pricing: PricingPolicy,
    private shipping: ShippingPolicy,
    private orders: OrderRepository
  ) {}

  checkout(order: Order): Receipt {
    const subtotal = this.pricing.subtotal(order.items);
    const discount = this.pricing.discount(
      order.customer, order.coupon, subtotal
    );
    const shippingFee = this.shipping.quote(
      order.address, order.items
    );
    const total = Math.max(0, subtotal - discount) + shippingFee;

    this.orders.save(order, total);
    return { total };
  }
}
~~~

In this example, **PricingPolicy** and **ShippingPolicy** are concepts with clear responsibilities, reused when rules truly match. They do not have to be two interfaces with multiple implementation classes: for a small application, one domain object or clearly named functions may suffice. If data and invariants belong to **Order** itself, placing behavior on **Order** may also be a better design. Determine how the system manages consistency, currency, and dependencies before deciding.

The calculations in the example remain unchanged to illustrate **behavior-preserving refactoring**; whether the coupon formula is right or wrong per business rules is a separate question. Changing the formula, discount application order, or rounding is a **behavior change** that must be approved and tested separately.

### 3.3. Why Might "Just Extract Method" Fall Short?

Turning **checkout** into calls to **calculateSubtotal()**, **calculateDiscount()**, and **calculateShipping()** inside the same controller usually shortens the main function. Yet if every policy change still edits the controller and other clients keep duplicating calculations, **the root cause of fragmented ownership remains**. Extract Method improves readability; it does not automatically resolve ownership boundaries.

Conversely, creating many services for a short, stable rule can force readers to jump across numerous files. The goal is **reducing the cost of real changes**, not maximizing class count.

## 4. Gathering Evidence to Go from Sign to Diagnosis

A small, repeatable investigation is far more reliable than "feeling" that code is hard to read.

### Step 1 — Describe the Symptom with Observable Facts

Record the function/class name, location, line count, branch groups, dependencies, and the troublesome situation. For example: "In the last three refund policy changes, **RefundController**, **InvoiceService**, and **EmailRenderer** all had to edit the refund formula."

Avoid unverified labels like "this class violates SRP" or "this is definitely bad design." The **Single Responsibility Principle** can guide questions about *reasons to change*, but cannot be proven solely by method count.

### Step 2 — Choose a Concrete Change Scenario

Ask: "If requirement X arrives next week, exactly which places need editing?" Use a small, realistic business change—such as raising the free-shipping threshold for a region, changing a refund rule, or adding a coupon type. A concrete scenario highlights relevant boundaries; vague claims like "large class is hard to maintain" are too fuzzy.

### Step 3 — Map Responsibilities, Data, and Dependencies

Trace the call flow: who receives input, who owns data, who decides policy, who performs I/O, who renders output. Look for where rules are recomputed or where data is passed across many layers just for a distant layer to decide. Check whether logic groups can be separated without introducing dependency cycles.

For **Large Class**, try grouping methods by the data they access and by why they change. For **Feature Envy**, distinguish **querying data to orchestrate** (potentially valid) from **executing decisions belonging to another object** (worth reviewing).

### Step 4 — Seek Supporting and Refuting Evidence

| Source | How to use | Limits to remember |
| --- | --- | --- |
| **Git history / change history** | Find files frequently modified together for the same requirement; read commits/PRs for the *reason*. | Files changed together due to formatting, renaming, or releases do not prove shared responsibility. |
| **Bug reports and incidents** | Look for bugs caused by inconsistently updating duplicated rule copies. | An isolated bug does not represent a trend. |
| **Tests and coverage** | Determine current behavior, edge cases, and how easily policies can be tested in isolation. | High coverage does not guarantee strong assertions or good design. |
| **Call graph / dependency graph** | Trace dependency direction, passed data, and repeated decision points. | Static structure does not always reflect dependency injection or dynamic dispatch. |
| **Metrics** | Use line count, complexity, coupling, cohesion, and churn to prioritize investigation areas. | No single threshold applies across all languages, domains, and architectures. |
| **Discussions with domain experts** | Verify whether two similar snippets share the same policy and change conditions. | Opinions must be cross-checked against code, tests, and real requirements. |

Use metrics according to their actual meaning:

- **LOC / method length:** surface area to read; does not directly measure number of responsibilities.
- **Cyclomatic complexity:** number of independent control-flow paths, estimating minimum test cases; does not fully measure comprehensibility.
- **Cognitive complexity:** estimates difficulty following branching/nesting; depends on tool calculation rules.
- **Coupling / fan-out:** number of dependencies a component uses; high values are not necessarily wrong for an intentional orchestrator.
- **Cohesion / shared attribute groups:** hints at how many concerns a component holds; requires understanding the domain model.
- **Change frequency and co-change:** where changes occur often and together; key evidence of maintenance cost when categorized by commit intent.

**Do not optimize metrics mechanically.** Extracting methods can reduce the original function's LOC while increasing file-switching when reading; an intermediary class can reduce local coupling while increasing system-wide complexity.

### Step 5 — Compare at Least One Alternative Explanation

For instance, "having to edit four files when adding a new field" may indicate scattered design; or it may be because four valid output formats all legitimately need the new field. Look for refuting evidence: excluding display/serialization edits, does any place still recompute the same decision? Only then consider consolidating the rule.

### Step 6 — Prioritize by Change Risk

Prioritize areas that change often, suffer recurring bugs, have drift-prone rules, or are costly to test. A smell in stable, isolated, readable code may only warrant monitoring. Refactoring cost, current architecture, and deadlines form the deciding context.

## 5. Choosing Refactoring from a Verified Cause

Do not hard-map "smell A -> technique B." Pick a technique addressing the **risk-causing mechanism**, and consider the smallest verifiable step.

| When evidence shows… | Consider… | Caution |
| --- | --- | --- |
| A method has clear steps, but excessive detail obscures intent. | **Extract Method**, meaningful naming, reducing nested conditionals. | Do not chop up a cohesive algorithm just to lower LOC. |
| Behavior mainly uses another object's data/invariants and belongs to its responsibility. | **Move Method**, moving decisions near the data owner or using domain methods. | Do not move I/O or orchestration into an entity merely because of frequent attribute access. |
| A class has groups of methods changing independently, sharing little state. | **Extract Class**, splitting components by responsibility. | Avoid splitting into classes that must continuously call back into each other or access internals. |
| Multiple places execute the *same* policy and therefore change together. | Consolidate shared logic into an appropriate **domain service / policy / value object**, or expose a shared API from the owner. | Avoid a "shared utility" full of mode flags that becomes a major dependency hub. |
| Bounded business variants evolve independently. | **Strategy**, polymorphism, rule tables, or separate functions depending on complexity. | Do not merge behaviors that only match syntactically but differ in meaning. |
| Parameter lists are always passed together and form a coherent concept. | **Introduce Parameter Object** or value object. | Do not wrap data just to hide an unclear design contract. |
| One change touches multiple layers because the same decision is repeated at each layer. | Establish a single computation source and pass the **result** to consumers. | Still respect transactions, data versioning, and performance requirements; avoid arbitrary shared services. |

**Pragmatic order:** protect behavior with tests -> clarify observations/intent -> make a small structural change -> run tests -> re-examine dependencies and the change scenario. After each step, ask: "If a similar requirement arrives, how many places still need editing *for the same reason*?"

## 6. Verifying Refactoring Addressed the Root Cause

In principle, refactoring preserves observable behavior. If business logic must be fixed, separate the business fix from structural reorganization so you can pinpoint the cause whenever tests fail.

### Before Editing

- Capture existing behavior with unit tests, integration tests, or **characterization tests** if legacy code lacks reliable specs. Test typical inputs, null/empty, boundary conditions, errors, rounding, timezone, or concurrency where relevant.
- Choose a change scenario as a benchmark: for example, "where must edits happen to add a new coupon rule, how many dependencies need mocking, how many pricing copies need checking?"
- Record baseline metrics like complexity, dependency count, or locations duplicating the policy. Metrics only aid evaluation alongside context.

### During Editing

- Take small steps, keeping tests green; rename/move/extract logic only once impact is understood.
- Avoid accidentally changing the order of impactful operations (especially monetary ones), I/O timing, exceptions, transactions, or public APIs.
- Let orchestration calls express *intent*; keep policies in responsible, easily testable components.

### After Editing

Evaluate against the **same change scenario**. If a new coupon rule only touches one independently tested place while the controller calls a stable contract, that is a good sign of change locality. If line count fell yet every change still edits four places simultaneously, surface symptoms changed while the design problem persists.

Also ask: did clarity improve; do dependencies point sensibly; do tests run reliably; did we introduce dependency cycles, empty wrapper classes, or excessive indirection? **The outcome of refactoring is controlled modifiability**, not a single pretty number.

## 7. Contrasting Scenarios: Same Symptom, Different Decisions

### Scenario A — Two Duplicated Fee Calculations

**Observation:** The quoting system and invoicing system share the same fee formula. **Hypothesis 1:** this is a duplicated policy and should be unified. **Hypothesis 2:** quoting is an estimate while invoicing uses rates and rounding locked at finalization, so the two rules have different lifecycles.

**Verification:** read business requirements, rounding tests, and commit history. If both share the same contract and always change together, consider one shared policy. If rules differ, preserve the boundary; at most share pure policy-free arithmetic. Identical function names are not sufficient evidence.

### Scenario B — Large Class in a Data Import System

**Observation:** Class **ImportJob** has dozens of methods. **Hypothesis 1:** it mixes validation, transformation, persistence, and reporting, so it should be split. **Hypothesis 2:** it is a pipeline with shared state and one cohesive reason to change, so arbitrary splitting increases state passing.

**Verification:** mark which methods touch which state, trace edit history, and try writing isolated tests for validation. If validation evolves independently and barely needs job state, **Extract Class** is warranted. If steps form one tightly related algorithm, prefer better naming and internal helper extraction over spawning multiple services.

### Scenario C — Feature Envy or Legitimate Orchestration?

**Observation:** **PaymentCoordinator** calls **Order**, **Inventory**, and **PaymentGateway** in one method. Counting calls to other objects makes it easy to label Feature Envy. Yet the coordinator may be doing its exact job orchestrating a use case. Only if it also applies inventory rules, calculates taxes, and decides domain limits itself is there a sign to move **decisions** to their owners. Distinguishing **action orchestration** from **policy ownership** is central.

### Scenario D — Shotgun Surgery When Adding a New Fee

**Observation:** Changing a fee policy edits **Checkout**, **Invoice**, **Email**, and **Export**. If each computes the fee itself, the design may lack a single fee decision-maker. Compute it once within the proper transactional boundary and pass the result (with version/currency if needed). If each place merely updates how a new fee type is *displayed*, editing multiple places may be a legitimate consequence of multi-channel requirements. Same number of changed files, different root cause.

## 8. Template for Recording a Code Smell Investigation

The brief template below keeps reviews focused on evidence rather than gut-feel debates:

| Item | Example entry |
| --- | --- |
| **Symptom** | Three places recompute the shipping fee using nearly identical conditions. |
| **Actual impact** | The previous change missed the confirmation email, showing inconsistent fees to customers. |
| **Change scenario** | Add free domestic shipping above a new threshold. |
| **Primary hypothesis** | Fee decision ownership is scattered; a shipping quote contract is missing. |
| **Alternative hypothesis** | Channels intentionally apply different rules for estimates vs. final fees. |
| **Evidence / counter-evidence** | Related PRs, per-channel tests, domain owner input, fee calculation call paths. |
| **Plan** | Consolidate policy if semantics match; keep variants separate if contracts differ. |
| **Success criteria** | A scoped policy change edits one decision location; results stay consistent across channels; existing behavior and tests remain preserved. |

This template also works when reviewing Long Method, Large Class, and Feature Envy: replace "fee" with a concrete change, then trace which component **truly owns** that decision.

## 9. Self-Check Exercises

**Exercise 1.** A tool flags a file-format parser function for high complexity. The function has comprehensive tests for valid/malformed formats, rarely changes, and performs no I/O. Should you immediately split it into 20 functions?

**Hint:** Not yet. Assess the clarity of the state machine, whether step groups have meaningful names, and whether splitting aids reading/testing. Metrics prioritize inspection; they are not sufficient reason to refactor.

**Exercise 2.** A loyalty rule change forces three services to update the same customer-tier comparison. Tests in all three services use identical input data. What must you verify before extracting?

**Hint:** Verify whether they apply the same policy and share the same lifecycle; check prior changes, differences in exceptions, application points, and versioning. If it is one shared business decision, choose a policy owner and use a tested contract; otherwise, do not force unification.

**Exercise 3.** After splitting a large class into five classes, each class's LOC drops by half, yet adding a new feature requires editing all five. Did the refactoring succeed?

**Hint:** Insufficient evidence of success. Check whether the five classes share a decision that should be centralized, whether cyclic dependencies exist, and compare before/after change scenarios. Short classes are no substitute for clear responsibilities.

## Takeaways

- **Symptoms** are what you see in code; **causes** are the responsibility or dependency allocation mechanisms explaining why changes become hard.
- **Impact and context** determine priority; change history, tests, data flow, and metrics help verify, yet no single metric concludes on our behalf.
- **Appropriate refactoring** follows an evidence-backed cause, preserves current behavior, and makes real-world changes easier to execute.

When encountering a smell, the most valuable question is usually not "Which refactoring technique should I apply right now?" but rather: **"Which component is changing for a decision it should not own, and what evidence shows that?"**
