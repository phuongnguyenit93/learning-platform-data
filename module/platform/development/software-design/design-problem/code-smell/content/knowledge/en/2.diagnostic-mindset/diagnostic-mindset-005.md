# Distinguishing Problem Complexity from Code-Organization Complexity

> **Chapter:** Diagnostic Mindset  
> **Scope:** In software design, distinguish the rules and constraints that genuinely must be handled from difficulties arising out of code structure. From there, interpret code smells in proper context, verify with tests and metrics, and select purposeful refactoring.

## Learning Objectives

After this lesson, you will be able to:

1. Describe **inherent complexity of the problem** and **complexity arising from implementation** without equating them to lines of code.
2. Recognize hard-to-eliminate business factors such as overlapping rules, states, exceptions, invariants, consistency, and performance constraints.
3. Recognize code-organization complexity such as tangled responsibilities, duplicated policies, circular dependencies, low-value abstractions, and overly long change paths.
4. Use change history, business scenarios, tests, and metrics to distinguish both types of complexity before applying refactoring.
5. Propose design changes that let **maintainers face less unrelated information** while preserving all necessary business decisions.

## 1. Why Distinguish the Two Types of Complexity?

A piece of code can be hard to read because **the problem itself has many conditions to handle**, or because **the way the code is organized forces the reader to do unnecessary extra work**. Both sources of difficulty can appear at the same time.

For example:

- A refund system must distinguish delivered orders, undelivered orders, partial refunds, redeemed coupons, failed payment transactions, and duplicate refund requests. These cases are **requirements to handle** if they truly exist in the business domain.
- If the same refund rule is copied across a controller, a background job, and a customer-support tool, every policy change requires editing all three places. That is **cost created by software structure**.
- If all rules are placed into one giant method, the reader must hold multiple states in mind while separating logs, database operations, and business decisions. Code structure adds cognitive load onto an already complex problem.

Therefore, concluding “the function has many branches, split it right now” lacks foundation. Ask: **Which requirements do these branches represent, and does placing them together or scattering them make changes harder?**

## 2. Two Sources of Complexity: Essential and Accidental

In a design context, the following pair of concepts is useful:

| Aspect | **Essential / inherent** complexity of the problem | **Accidental / incidental** complexity from implementation |
| --- | --- | --- |
| Origin | Business rules, valid states, exceptions, technical requirements, and constraints that must be met. | How responsibilities, data representation, dependencies, control flow, technology, and coding habits are organized. |
| Question | “What must the system distinguish or guarantee to meet requirements?” | “What extra things must the developer understand or edit because of how code was written?” |
| Example | Every payment request must avoid double-charging; rounding rules apply; inventory cannot go negative. | Three places compute totals independently; domain class depends on web UI; changing one policy touches unrelated modules. |
| Resolution | Explicitly model states, invariants, and policies; clarify specifications; choose suitable algorithms. | Adjust responsibility boundaries, reduce duplication, name clearly, fix dependency direction, remove low-value indirection. |
| Target outcome | Necessary rules remain fully expressed and verified. | Understanding, testing, and modifying those rules takes less effort. |

**This classification depends on context, not a permanent label on a line of code.** A previously mandatory requirement may be dropped when the business changes; an infrastructure constraint may disappear when changing architecture. Conversely, a technical choice like asynchronous processing may become mandatory due to real-world load and latency.

The designer's job is not to “erase all complexity,” but to:

1. **Preserve and clarify** differences meaningful to behavior.
2. **Eliminate or isolate** difficulties that do not serve requirements.
3. **Avoid obscuring** key decisions beneath excessive abstraction.

### 2.1. Where Does Essential Complexity Come From?

- **Combining rules:** An order simultaneously involves coupon codes, membership tiers, and shipping perks; application order changes the outcome.
- **Multiple states:** A payment can be created, awaiting confirmation, captured, failed, or partially refunded. Not all state transitions are valid.
- **Exceptions and regulations:** Contract terms, taxes, privacy, limits, and deadlines create processing branches that cannot be arbitrarily removed.
- **Concurrency and distribution:** Two requests reserve the same item, messages are delivered multiple times, network failures occur mid-step. The system needs consistency strategies, retries, and idempotency.
- **Data and environment:** Legacy data has multiple versions, time zones, currencies, import formats, or backward-compatibility constraints.
- **Algorithmic constraints:** Some problems scan large datasets, find optimal plans, or perform heavy math. Computational cost can be a property of the problem and chosen constraints.

These factors must have a clear place in the design to be expressed, regardless of how many methods the source code is split into.

### 2.2. Where Does Code-Organization Complexity Usually Come From?

- **Multiple responsibilities in one unit:** A class decides policy, makes HTTP calls, writes to the database, and formats emails.
- **Scattered rules:** Controllers, batch jobs, and reporting screens contain similar implementations of the same decision.
- **Inappropriate dependencies:** Domain logic depends on a web framework or calls upward from lower layers to higher layers.
- **Repeated conditions and vague expressions:** A business condition appears across multiple branches with uninformative variable names.
- **Excessive indirection:** Understanding a simple calculation requires stepping through several interfaces, facades, and adapters that add no semantic value.
- **Fragmented data:** The same parameter group is passed through many layers, easily swapped in order and hard to keep invariant.
- **Hidden state:** Functions read/write global variables or produce side effects not inferable from the function's contract.

Some technical structure is necessary: repositories, transactions, or message brokers are not automatically “harmful accidental complexity.” Only when the organization creates **cost disproportionate to functionality and constraints** is there a reason to refactor.

## 3. Do Not Confuse Design Complexity with Code Metrics

The word “complexity” is used at several distinct levels:

| Term | What does it actually describe? | What does it not prove by itself? |
| --- | --- | --- |
| **Business complexity** | Number of and relationships among rules, states, invariants, actors. | Does not directly dictate how many classes should exist. |
| **Algorithmic complexity** | Time/memory growth relative to input size, e.g. O(n), O(n log n). | An O(n²) function is not necessarily hard to read; an O(n) function is not necessarily easy to maintain. |
| **Cyclomatic complexity** | Number of linearly independent control-flow paths, related to decision branches. | Does not know why branches exist or whether they are necessary. |
| **Cognitive complexity** | Tool-defined estimate of difficulty following control flow and nesting. | Does not fully measure jumping across many files, missing domain context, or hidden dependencies. |
| **Coupling / cohesion** | Degree of dependency linkage and unity of responsibility/state. | High coupling is not always wrong in orchestration layers; high cohesion does not guarantee right policies. |
| **LOC, method count, class count** | Surface size of code. | Small classes do not guarantee single responsibility; more classes do not guarantee clarity. |

A correct algorithm that must distinguish many cases may still have high cyclomatic complexity. Conversely, code can have very few branches yet require reading ten files, with a tiny change forcing edits in eight places. In the latter case, **maintenance complexity** is high even when branch count is low.

For example, below is an illustrative state-transition rule where each transition is intentionally named:

~~~typescript
type PaymentStatus =
  | "CREATED"
  | "AUTHORIZED"
  | "CAPTURED"
  | "REFUNDED"
  | "FAILED";

const allowedTransitions: Record<PaymentStatus, PaymentStatus[]> = {
  CREATED: ["AUTHORIZED", "FAILED"],
  AUTHORIZED: ["CAPTURED", "FAILED"],
  CAPTURED: ["REFUNDED"],
  REFUNDED: [],
  FAILED: []
};

function canTransition(from: PaymentStatus, to: PaymentStatus): boolean {
  return allowedTransitions[from].includes(to);
}
~~~

The state table has multiple cases due to business requirements; representing it as a table **exposes the rules** rather than “eliminating” cases to consider. The table above is only a minimal hypothetical model: a real system may need partial refunds, multiple captures, and concurrent transaction handling.

## 4. End-to-End Example: Shipping Fees Have Real Rules, Code Is Poorly Organized

Suppose an e-commerce product has an **illustrative** policy (not a business recommendation):

1. Delivery within Vietnam has a base fee of 30,000 VND.
2. If an order within Vietnam reaches 500,000 VND, the **base fee** is waived.
3. International delivery has a base fee of 120,000 VND.
4. Delivery to a remote area adds a 20,000 VND surcharge.
5. Fragile items add a 15,000 VND surcharge.
6. Waiving the base fee **does not waive the two surcharges**; fees are calculated in integer VND with no further rounding.

These rules contain necessary branches. If later a rule “international remote areas have no surcharge” is added, the system must express that exception too. Valid exceptions cannot be deleted just to lower complexity scores.

### 4.1. Initial Code: Signs of Organizational Complexity

The TypeScript snippet below simulates two places independently calculating the same policy. Code is shortened to observe design, omitting unrelated helper interface declarations:

~~~typescript
class CheckoutService {
  calculateAmount(order: Order): number {
    let shipping = order.country === "VN" ? 30_000 : 120_000;
    if (order.country === "VN" && order.subtotal >= 500_000) {
      shipping = 0;
    }
    if (order.remoteArea) shipping += 20_000;
    if (order.fragile) shipping += 15_000;
    return order.subtotal + shipping;
  }
}

class InvoiceBuilder {
  shippingLine(order: Order): number {
    let shipping = order.country === "VN" ? 30_000 : 120_000;
    if (order.country === "VN" && order.subtotal >= 500_000) {
      shipping = 0;
    }
    if (order.remoteArea) shipping += 20_000;
    if (order.fragile) shipping += 15_000;
    return shipping;
  }
}
~~~

**Essential complexity:** distinguishing domestic vs. international, free-shipping threshold, and two surcharges. Questions such as “does free shipping waive surcharges?” are business questions, not solved by splitting methods.

**Organizational complexity:** the same policy sits inside two classes. If the threshold changes, at least two places must be updated; forgetting one causes checkout and invoices to yield different results. One side computes the final total and the other renders the fee line, yet neither needs to **decide the fee** independently.

Here, **Duplicate Code** is the direct symptom; if every policy update forces edits across multiple components, **Shotgun Surgery** also appears. Confirm that both places genuinely use the same fee contract before merging, because estimated fees and actual finalized fees may be two different business products.

### 4.2. Root-Cause Refactoring: One Place Owns the Policy

If the product owner confirms checkout and invoicing must use the same finalized fee result, the policy can be expressed as a pure function with both places consuming its output:

~~~typescript
type ShippingInput = {
  country: string;
  subtotalVnd: number;
  remoteArea: boolean;
  fragile: boolean;
};

type ShippingQuote = {
  baseFeeVnd: number;
  remoteSurchargeVnd: number;
  fragileSurchargeVnd: number;
  totalVnd: number;
};

function quoteShipping(input: ShippingInput): ShippingQuote {
  const domestic = input.country === "VN";
  const baseFeeVnd = domestic && input.subtotalVnd >= 500_000
    ? 0
    : domestic ? 30_000 : 120_000;

  const remoteSurchargeVnd = input.remoteArea ? 20_000 : 0;
  const fragileSurchargeVnd = input.fragile ? 15_000 : 0;

  return {
    baseFeeVnd,
    remoteSurchargeVnd,
    fragileSurchargeVnd,
    totalVnd: baseFeeVnd + remoteSurchargeVnd + fragileSurchargeVnd
  };
}

class CheckoutService {
  calculateAmount(order: Order): number {
    return order.subtotal + quoteShipping({
      country: order.country,
      subtotalVnd: order.subtotal,
      remoteArea: order.remoteArea,
      fragile: order.fragile
    }).totalVnd;
  }
}

class InvoiceBuilder {
  shippingLine(order: Order): number {
    return quoteShipping({
      country: order.country,
      subtotalVnd: order.subtotal,
      remoteArea: order.remoteArea,
      fragile: order.fragile
    }).totalVnd;
  }
}
~~~

In this small example, both places still prepare the same input; if the project regularly has many consumers, one might consider a shared **ShippingInput mapper** or passing a **ShippingQuote** computed once at order creation. That decision depends on when data is finalized. Do not add services, interfaces, or caching mechanisms without a practical reason.

**Business complexity still exists:** `quoteShipping` still branches, and the four fee rules must have tests. The improvement is that **the rule is centralized in one clearly named place**, giving each policy change a smaller edit scope. The four conditions are expressed in a testable way, rather than deleted.

### 4.3. Verifying Outcomes with Concrete Cases

| Illustrative order | Base fee | Remote surcharge | Fragile surcharge | Total fee |
| --- | ---: | ---: | ---: | ---: |
| VN, order 400,000 VND, no surcharges | 30,000 | 0 | 0 | **30,000** |
| VN, order 500,000 VND, no surcharges | 0 | 0 | 0 | **0** |
| VN, order 500,000 VND, remote, fragile | 0 | 20,000 | 15,000 | **35,000** |
| Outside VN, order 700,000 VND, remote | 120,000 | 20,000 | 0 | **140,000** |
| Outside VN, order 700,000 VND, fragile | 120,000 | 0 | 15,000 | **135,000** |

Results must match **before and after refactoring** given identical inputs and business conditions. Changing the interpretation of “free shipping” to waive surcharges too is a **policy change** and must be separated from refactoring.

~~~typescript
// Jest/Vitest example, once quoteShipping is imported.
describe("shipping policy", () => {
  it("does not waive surcharges when base fee is free", () => {
    expect(quoteShipping({
      country: "VN",
      subtotalVnd: 500_000,
      remoteArea: true,
      fragile: true
    }).totalVnd).toBe(35_000);
  });

  it("charges international base fee and remote surcharge", () => {
    expect(quoteShipping({
      country: "US",
      subtotalVnd: 700_000,
      remoteArea: true,
      fragile: false
    }).totalVnd).toBe(140_000);
  });
});
~~~

In a real product, input validation (e.g., non-negative subtotal), how remote areas are determined, currency policy, and fee-lock timing must still be added. Those constraints are part of the spec to verify, not guesses whose behavior drift is dismissed as “refactoring.”

## 5. Diagnostic Method: Each Question Eliminates One Type of Confusion

An effective workflow begins from a **specific change request**, then traces back to the source of complexity:

~~~mermaid
flowchart TD
    A["Pick a scenario hard to edit or test"] --> B["List rules, states, and constraints to preserve"]
    B --> C["Map decision points, data flow, where I/O occurs"]
    C --> D["Find root cause of difficulty: policy or organization?"]
    D --> E{"Can steps be dropped or merged while keeping requirements?"}
    E -- "No" --> F["Clarify model, naming, state tables, and tests"]
    E -- "Yes" --> G["Move responsibilities to right place, cut duplication and coupling"]
    F --> H["Verify behavior and change scenarios"]
    G --> H
    H --> I["Review outcome, refine hypothesis"]
~~~

### Step 1 — Record the Symptom by Observation, Not by Assigning Cause

Write: “To add a coupon type, a developer had to edit **CheckoutController**, **ReceiptRenderer**, and **ExportJob**; a previous PR once missed export.”

Do not immediately write: “The system violates SRP because the code is bad.” Conclusions about responsibility division must be grounded in how requirements flow, not gut feeling.

### Step 2 — Catalog Mandatory Distinctions of the Problem

Ask: which cases **genuinely produce different outcomes**? For a refund system:

- Did the customer cancel before delivery or return items after delivery?
- Was payment captured or only authorized?
- Are partial refunds allowed? Are two refunds allowed on the same transaction?
- If the gateway responds slowly or retries occur, what guarantees no double posting?

If every distinction is confirmed by the business, it needs clear representation. Some conditions can be consolidated into a policy table or state machine, yet **valid cases must never be dropped** solely to lower branch count.

### Step 3 — Map the Path of a Request

For a specific request, trace inputs, decision sites, state persistence, and side effects. Tag three operation types:

1. **Decision:** determine price, access permissions, refund eligibility, next state.
2. **Orchestration:** invoke policies, repositories, gateways, emit events in order.
3. **Transformation / presentation:** map DTOs, render messages, serialize JSON, format currency.

Having multiple orchestration steps **can be necessary**. The risk lies in each step independently deciding the same policy or the UI layer knowing business details outside its responsibility.

### Step 4 — Pose Two Competing Hypotheses

For example, a method has 15 branches:

- **Hypothesis A:** The method is a multi-condition business decision table; its branches are necessary and sit in one place.
- **Hypothesis B:** The method mixes discount rules, network errors, and display logic, trapping unrelated branches inside one block.

Verify by labeling each branch by purpose. If groups of branches change independently and need independent testing, there is grounds to separate responsibilities. If all branches are transitions of one state machine, they can be expressed as a table, enum, or policy object for clarity without necessarily creating many classes.

### Step 5 — Look for Counter-Evidence, Not Only Supporting Evidence

Useful sources of evidence:

| Source | Helps answer | How to avoid misinterpretation |
| --- | --- | --- |
| **Requirements and business examples** | Are conditions, invariants, and exceptions real? | A sparse requirement does not prove existing code conditions are redundant. |
| **Tests and real data** | What must the system output at boundaries, on errors, and on retries? | High coverage does not guarantee right assertions; tests may assert buggy behavior. |
| **Commit / PR history** | Do files frequently change together for one rule? | Co-changes from formatting or renaming do not prove scattered responsibility. |
| **Call graph / data flow** | Who decides, who orchestrates, and who merely consumes results? | Static dependencies may miss dynamic dispatch or dependency injection. |
| **Static metrics** | Where are high branch counts, dense coupling, duplication, high churn? | Metrics point where to investigate; they do not establish root cause. |
| **Domain experts** | Do two similar-looking rules share semantics and change cadence? | Opinions must be cross-checked against contracts, specs, and running behavior. |

### Step 6 — Apply the “If Only One Rule Changes” Test

Suppose tomorrow the free-shipping threshold changes from 500,000 to 600,000 VND, while all other behavior stays identical:

- **If only one fee-calculation site and its policy tests need updating:** complexity is fairly localized.
- **If multiple copies of the comparison expression need updating:** organizational complexity is likely present.
- **If docs, multiple tests, and display texts reflecting the new threshold need updating:** editing multiple files can be completely reasonable, since each file carries a distinct responsibility.

Counting files is only step one; know **why** each file changes.

### Step 7 — Decide Based on Real Risk and Cost

Code smells have more than one treatment. Code areas modified frequently, with recurring bugs and difficult testing, should be prioritized first. A long yet stable parser with strong tests and clear traceability may not need splitting yet. Weigh current friction, refactoring cost, and behavior-change risk.

## 6. Reading Five Code Smells Through the Lens of Complexity

| Code smell | When complexity comes mainly from the problem | When complexity comes mainly from code organization | Verification and conditional handling |
| --- | --- | --- | --- |
| **Long Method** | A syntax parser handling many real input states and errors. | A function mixing input validation, fee calculation, DB writes, and sending emails. | Tag step groups and reasons for change. Use **Extract Method** for meaningful steps; consider **Extract Class** or **Move Method** if responsibility is misplaced. |
| **Large Class** | An aggregate with complex invariants and lifecycle where operations tightly share state. | A class holding multiple method groups sharing little state, changed by different business teams. | Check cohesion, reasons to change, and data ownership before splitting. |
| **Duplicate Code** | Two policies with similar math but different regulations and change cycles. | The same rule copied across multiple places that usually must be edited in sync. | Verify **same semantics** and contract; extract shared policy if appropriate, avoid merging purely on syntactic match. |
| **Feature Envy** | A use case coordinates multiple objects because it genuinely orchestrates a transaction. | A controller reaches deeply into another entity's data to decide that entity's own rule. | Distinguish **reading data to orchestrate** from **owning policy**; consider **Move Method** or a suitable policy/service. |
| **Shotgun Surgery** | Adding a valid display field requires updating multiple independent outputs. | Changing one business decision forces editing multiple modules that independently recompute the same rule. | Classify each file by edit reason; establish a single decision source if policy is scattered. |

### Common Confusion: “Splitting Smaller Always Reduces Complexity”

Imagine the shipping fee rule in the example being routed through:

~~~text
CheckoutController
  -> ShippingFacade
    -> ShippingFactory
      -> FeeStrategyResolver
        -> FeeStrategy
          -> BaseFeeCalculator
          -> RemoteFeeCalculator
          -> FragileFeeCalculator
~~~

If classes exist merely to forward a one-line call without resolving real business variations, the reader must jump across many files just to see an addition. Method length drops, yet **tracing cost rises**. A multi-strategy design makes sense when there are genuinely multiple carriers, configurable independent policies, or runtime swapping needs. Otherwise, a clear policy function is easier to maintain.

Conversely, cramming everything into one file is not automatically optimal either: it can let an inventory change break price calculation. **Good boundaries are based on cohesion and reasons to change**, not a size threshold.

## 7. Distributed Systems Complexity: Avoiding a Misdiagnosis

An ordering system accepts payment through an external gateway. Users may click “Pay” twice; the gateway may respond late or send duplicate webhooks. The problem requires:

- A transaction is never recorded as charged twice.
- Order status only follows valid state transitions.
- The system recovers after network errors or mid-step process crashes.
- Retries return consistent results keyed by request identifier.

That is **complexity of system constraints**, which cannot be removed by an **Extract Method** command. It may require transactions, idempotency keys, state-transition guards, an outbox, or retry mechanisms depending on the system.

However, if every webhook handler, API handler, and job implements its own way of checking idempotency, the **same essential constraint** is being implemented with **unnecessary organizational complexity**. Having one component responsible for recognizing duplicate requests and updating state consistently can reduce risk, provided the fault-tolerance mechanism remains correct under concurrency.

Key point: **moving conditions to another service does not solve a race condition**. Atomicity, write contention, and actual execution paths must be verified using integration tests or suitable concurrency testing.

## 8. Purposeful Measurement: Using Metrics to Find Evidence

Metrics are helpful when placed alongside a specific maintenance scenario. A before/after table can look like:

| Evaluation aspect | Before refactoring | Desired outcome after refactoring |
| --- | --- | --- |
| **Policy ownership** | Two classes calculate shipping fees independently. | One unified **quoteShipping** contract; external sites only consume results. |
| **Changing fee threshold** | Requires updating two expressions and two similar test suites. | Edit one rule; consumers are verified via integration tests as needed. |
| **Testing edge cases** | Fee tests are coupled to controller or builder. | Pure tests exist for threshold, country, surcharges; outputs are also checked at integration boundaries. |
| **Dependencies and data flow** | Policy lives inside orchestration and presentation layers. | Dependencies point cleanly toward domain policy; no new dependency cycles. |
| **Business outcome** | Calculates fees per agreed rule set. | **Identical** results for identical inputs and states. |

In a real project, one can also track:

- **Change frequency / churn:** which modules change often and why; prioritize areas with both high churn and defects.
- **Co-change:** which files regularly change together due to the **same decision**, after excluding rename or formatting commits.
- **Cyclomatic / cognitive complexity:** inspect branch testability, nesting, and control-flow difficulty.
- **Fan-in / fan-out / coupling:** monitor dependency direction and blast radius when changing an API.
- **Duplication:** measure duplication paired with understanding of **semantics**, since two textually identical blocks may belong to separate policies.
- **Actual cost of a representative change:** number of places making the same decision, time to understand code, missed-edit risk, testability.

**Do not apply a LOC/complexity threshold as a universal rule.** Metrics are tools to locate areas to inspect and help verify results; design decisions depend on specs, existing dependencies, change frequency, risk level, and testability.

## 9. Choosing Refactoring Based on Diagnostic Findings

The following techniques address different kinds of friction:

| Evidence-backed issue | Technique to consider | Success criteria |
| --- | --- | --- |
| A calculation has stable steps whose intent is hard to recognize. | **Extract Method**, **Rename**, **Replace Magic Number with Named Constant**. | Readers understand the steps and behavioral tests remain green. |
| Orchestration method holds a domain object's policy. | **Move Method**, move to an appropriate policy/domain service or entity. | Decision sits near rule and data ownership; wrong-way dependencies decrease. |
| Class bundles multiple behavior groups changing independently. | **Extract Class**, split by responsibility; use composition. | One requirement impacts mainly one component; no new circular dependencies. |
| A policy is duplicated at multiple usage sites. | **Extract Function**, **Extract Class**, or use a policy object. | One policy change has one decision source; consumers receive consistent outcomes. |
| Valid multi-state rules are buried in hard-to-read nested conditionals. | **State machine**, decision table, meaningful enums, guard clauses. | States/exceptions are fully expressed and tested without dropping rules. |
| Business variants change independently and are selected by context. | **Strategy**, configuration table, polymorphism depending on complexity. | Adding variants avoids touching many branches, while behavior stays easy to trace. |
| Cross-dependencies make testing hard and one edit ripples across layers. | Adjust module boundaries, dependency inversion, or clean APIs. | Dependency direction is consistent; rules can be tested at proper scope. |

Refactoring **alters internal structure while preserving observable behavior**. Dropping a rule to simplify business logic is a **requirement change decision** and must be managed separately. Avoid mixing bug fixes, policy changes, and structural shifts into one large, hard-to-verify step.

### Safe Execution Sequence

1. Pick a real painful change and state clearly why it hurts.
2. Write/complete **characterization** tests for existing behavior if test coverage is lacking; add tests for confirmed requirements.
3. Classify which branches express rules and which segments are merely code organization.
4. Pick the smallest refactoring step addressing the evidence-supported root cause.
5. Run tests at appropriate levels (unit, integration, contract, and concurrency checks where race constraints apply).
6. Re-test the change scenario: do fewer places now need editing for the same reason? Is code clearer and are invariants still protected?

If splitting a class shrinks lines per file yet adding a feature still edits every class, revisit the boundaries. The code may have simply **relocated complexity** across more places without lowering cost.

## 10. Diagnostic Exercises

### Exercise 1 — 250-Line Parser

A parser has a 250-line method checking various token forms and reporting multiple error types. Maintainers rarely change the format, valid/invalid tests exist, and reading the state flow is fairly clear. A tool flags **Long Method**.

**Question:** Should it immediately be split into dozens of methods? What should be observed?

**Suggested answer:** Not enough evidence to split. Many branches may reflect essential grammar complexity; look for independent responsibilities, hard-to-follow nesting, or difficult testing. State names and transition tables can be improved first; only apply **Extract Method** for steps with distinct meaning and after confirming benefit.

### Exercise 2 — Changing Shipping Fee Edits Six Files

A request to change the free-shipping threshold requires editing the checkout API, invoice, email, admin screen, export, and specification document. Someone concludes: “Shotgun Surgery, merge everything into one class.”

**Question:** Is that conclusion valid?

**Suggested answer:** Not yet. Distinguish files that **compute the fee** from files that only **display** results or contain user guidance text. If multiple places independently decide the same threshold, centralizing the policy is valuable. Editing display copy across multiple channels may be a legitimate need and should not be crammed into one class.

### Exercise 3 — Two Duplicated Code Snippets

An estimated-amount function and a finalized-amount function both multiply quantity by price, add tax, and round. However, estimated amounts use the current exchange rate, whereas finalized amounts use the rate locked at payment time.

**Question:** Should both be extracted into one shared function simply because their syntax matches?

**Suggested answer:** Do not rush. The two functions have different **temporal contracts**. Pure arithmetic can be shared where semantics truly match, yet exchange-rate policy and lock timing must stay distinct; tests must cover valid differences.

### Exercise 4 — Still Hard to Edit After Refactoring

An 800-line **OrderManager** class was split into five small services. Class-length metrics dropped, yet changing the order-cancellation policy still edits all five services and adds many mocks.

**Question:** What does this outcome reflect?

**Suggested answer:** Complexity measured by LOC decreased, yet **structural complexity may have increased**. Check whether the five services were divided along technical labels (helper, validator, dispatcher...) while a single policy stayed scattered. Trace one cancellation scenario, locate where cancellation conditions are **decided**, and adjust responsibilities so the policy has a clear owner.

### Exercise 5 — Payment Consistency

The team wants to remove concurrency locks and idempotency keys to simplify code, because single-threaded tests are all green.

**Question:** Is this a refactoring reducing accidental complexity or stripping away essential complexity?

**Suggested answer:** If retries and concurrent requests are real, removing protection can **violate invariants**, even though code gets shorter. Another mechanism must be proven to preserve consistency, or requirements/infrastructure changes must justify it. Single-threaded tests do not prove concurrency safety.

## 11. Note Template for a Code Smell Investigation

The following template can be used during code review or refinement:

| Field | What to fill in |
| --- | --- |
| **Observed symptom** | Which function, class, or file group is hard to read/edit? What concrete evidence exists? |
| **Change scenario** | Which real requirement is making edits difficult? |
| **Mandatory rules / constraints** | Which conditions, states, and invariants must remain intact? |
| **Organizational cost** | Where is duplication, misplaced dependency, unrelated conditions, or redundant indirection? |
| **Alternative hypothesis** | Is there an explanation showing the current structure is reasonable? |
| **Verification sources** | Past PRs, tests, call graph, domain experts, churn/complexity numbers? |
| **Proposed change** | Who will own the policy? Which components only consume or orchestrate? |
| **Behavior safeguard** | Which tests prove rules and exceptions remain accurate? |
| **Success criteria** | For a similar requirement, how do decision points to edit and missed-edit risk decrease? |

The goal of this template is to turn “this code is too complex” into a **verifiable hypothesis**, while avoiding stripping out rules that keep the product working correctly.

## Takeaways

- **Essential complexity** is what the system must solve per requirements; **accidental complexity** is friction from a design choice or coding style. Both often coexist.
- **Code smells do not automatically pinpoint root cause**: Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery must all be examined in a concrete change context.
- **Code metrics do not replace diagnosis.** Use them alongside tests, change history, data models, dependencies, and business evidence.
- **Good refactoring preserves behavior, keeps essential rules clear, and makes change costs reasonable.** Shorter code or more classes does not guarantee better maintainability.

When facing hard code, ask two questions in order: **“Which hard part is a requirement we are forced to handle?”** and then **“Which hard part exists only because we organized the code this way?”**. The answers lead to a grounded refactoring direction rather than mechanical fixes based on code smell names.
