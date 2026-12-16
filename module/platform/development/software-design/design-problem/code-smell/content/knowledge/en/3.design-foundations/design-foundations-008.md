# Balancing DRY, KISS, and YAGNI When Organizing Code

> **Chapter:** Design Foundations  
> **Focus:** Using DRY, KISS, and YAGNI as three complementary lenses to address code smells with evidence, reduce maintenance cost, and avoid abstractions built solely on future speculation.

## Learning Objectives

After this lesson, you can:

1. Explain **DRY** (Don't Repeat Yourself), **KISS** (Keep It Simple, Stupid), and **YAGNI** (You Aren't Gonna Need It) in terms of design goals, rather than treating them as absolute slogans.
2. Distinguish **duplication of knowledge/rules** from syntactically similar code snippets that have different semantics and reasons to change.
3. Recognize when a shared abstraction reduces **Duplicate Code** and **Shotgun Surgery**, and when it adds indirection, constraints, or confusing configuration flags.
4. Use **current requirements, change evidence, tests, and maintenance cost** to balance the three principles in real situations.
5. Choose proportionate, behavior-preserving refactorings and avoid mechanical optimization by line count, class count, or duplicate counts.

## 1. Three Principles Answering Three Different Questions

In software design, we regularly have to answer all three at once:

- **DRY:** Is a piece of information or business decision represented independently in multiple places that risk drifting apart on change?
- **KISS:** Given known requirements, is there a clearer representation with fewer rules and dependencies to understand?
- **YAGNI:** Is this component, configurability, or extensibility genuinely needed for an existing or confirmed requirement?

All three share the goal of making software easier to understand, modify, and verify. However, mechanical application makes them **appear to conflict**:

- Force-merging every similar block for DRY can create a flag-ridden function, hurting the readability KISS seeks.
- Making every function as short as possible for KISS can leave one policy duplicated, turning a single edit into Shotgun Surgery.
- Pre-building every plugin or strategy "for later" goes against YAGNI, even if class diagrams look flexible.
- Interpreting YAGNI as "skip tests, validation, and error handling" is wrong: existing correctness, safety, and operational requirements **are not speculative future features**.

A sound design decision usually satisfies all three: **Which rule has one reliable owner? Is the current expression easy to trace? Has this level of generalization actually been requested?**

| Principle | What to Limit | Does Not Mean… | Sign of a Good Decision |
| --- | --- | --- | --- |
| **DRY** | One fact, rule, or decision maintained independently in multiple places. | Every similar line must be extracted; fewer repeated characters is always better. | Edit a policy at its single owner; consumers receive consistent outcomes. |
| **KISS** | Unnecessary branches, forwarding layers, states, and mechanisms that burden readers. | Shortest solution wins; ban all classes; skip validation. | Readers grasp intent, data flow, and invariants with a reasonable number of concepts. |
| **YAGNI** | Pre-building features, configurability, or extension points with no confirmed demand. | Happy-path only; ignoring long-term design, tests, or present risks. | Add flexibility only when demand and evidence suffice to pick the right contract. |

**Link to code smells:** a smell is only an investigation signal. Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery do not automatically demand splitting classes or building a framework. These three principles frame questions about **responsibility, simplicity, and when to abstract**.

## 2. DRY: Avoid Repeating Knowledge, Not Merely Matching Text

The essence of DRY is that a piece of **authoritative knowledge** should be represented clearly and consistently. In code, that knowledge can be a fee threshold, state invariant, discount policy, conversion rule, or API contract.

### 2.1. Textual Duplication and Decision Duplication Differ

Consider two expressions:

~~~typescript
const loyaltyCredit = Math.floor(orderTotalVnd * 0.05);
const lateCancellationFee = Math.floor(bookingPriceVnd * 0.05);
~~~

Both lines look syntactically similar, using 5%. Yet **loyalty points** and **late cancellation fees** may be governed by different policies, change independently, and later adopt different rounding rules. Extracting a shared **calculateFivePercent()** couples two concepts with unrelated responsibilities.

Conversely, if the same **booking cancellation condition** is copied into the cancel API and notification email, changing the refund window can make customers see an amount different from the actual refund. That is **business decision duplication** worth addressing, even if the two snippets do not match character for character.

To tell them apart, ask:

1. Are both places answering **the same business question**?
2. When requirements change, **must both change together for the same reason**?
3. Do they share boundary conditions, exceptions, effective timing, and output contracts?
4. Who has authority to approve the rule: one domain owner or two independent teams?

If the answers differ, merging solely on syntax makes the design harder to change.

### 2.2. DRY Does Not Automatically Require Creating a New Class

A single decision source can be expressed as:

- A **pure function** named after the policy.
- A **value object** owning the value's invariants.
- A **domain service** when a policy does not belong to a single entity.
- A validated rule table or config, when the business genuinely defines rules via data.
- A value **computed and locked once**, then passed to places that only display or store it.

Choose the simplest representation fitting the responsibility boundary. Nothing requires every small rule to have an interface, factory, and dependency injection.

### 2.3. Duplication Can Be a Deliberate Choice

While requirements are still stabilizing, two short similar blocks in **two unclear business contexts** may be kept separate to observe how they evolve. Creating a shared function prematurely makes changes in domain A accidentally affect domain B.

People sometimes cite a rule of thumb: "wait for clearer repetition before extracting." That is only a **heuristic**, not a rule forcing you to wait for three copies. If one critical rule is duplicated in two places and already causing bugs, fix it immediately. If three snippets look alike yet have different semantics, still do not merge them.

## 3. KISS: Simplicity for Maintainers Understanding and Changing the System

KISS favors the solution **easiest to reason about for real requirements**. "Simplicity" cannot be measured solely by shortest files or fewest classes.

For example, these two conditionals evaluate identically within their boolean domain:

~~~typescript
// Harder to grasp intent with negation and nested operators.
const canRefund = !(daysUntilEvent < 1 || isAlreadyRefunded);

// Express business conditions via variable names.
const withinRefundWindow = daysUntilEvent >= 1;
const canRefundClearly = withinRefundWindow && !isAlreadyRefunded;
~~~

The second is longer in characters yet clearly exposes **the refund window** and **not already refunded**. Conversely, splitting one tiny comparison across seven classes forces readers through many files for a single answer.

### 3.1. Simplicity Has Multiple Dimensions

| Dimension to Consider | Check Question |
| --- | --- |
| **Domain meaning** | Do function names, types, and objects accurately describe business concepts? |
| **Control flow** | Can a reader trace normal paths, edge cases, and errors easily? |
| **Data flow** | Are inputs, state, and outputs explicit? Are there hidden side effects? |
| **Dependencies** | Must someone jump through many intermediate layers to understand one edit? |
| **Testability** | Can the rule be verified standalone without booting the whole system? |
| **Locality of change** | Does a new business decision require editing unrelated places? |

A solution may take more lines yet be simpler across these criteria. Conversely, stuffing everything into one long function looks like "fewer parts" while obscuring responsibilities.

### 3.2. KISS Does Not Remove Essential Problem Complexity

If a refund policy distinguishes time cutoffs, transaction states, coupon rules, and ticket types, the system must model those distinctions. Deleting branches just to lower cyclomatic complexity breaks business logic.

KISS here means **modeling cases as clearly as possible**: a decision table, well-named conditions, state enums, or separate policies when they change independently. KISS does not demand "avoid all abstractions"; sometimes the right abstraction makes code **easier to think about**.

## 4. YAGNI: Defer Unproven Capabilities

YAGNI advises against implementing features and extension points solely because "we might need them later." Future predictions are rarely accurate enough to pick the right APIs, variants, and configs; early design freezes an imperfectly understood model.

For instance, an app currently supports only one confirmed refund policy. There is no requirement yet to pick policies by country, provider, or contract version. A hierarchy like this may be premature:

~~~text
RefundPolicyFactory
  -> RefundPolicyProviderRegistry
     -> RefundPolicyResolver
        -> RefundPolicyStrategy
           -> AbstractRefundPolicy
              -> DefaultRefundPolicy
~~~

If each layer merely forwards calls, maintainers traverse many concepts while only **one active rule** exists. A clearly named, well-tested domain function is usually enough to start.

However, if the system **already** serves two refund contracts with different rules, or legal obligations require persisting rule versions per transaction timestamp, modeling variants/versions **is no longer speculation**. Abstraction is then justified by present demand.

### 4.1. YAGNI Is Not Skipping Quality Foundations

Never use YAGNI as an excuse to skip:

- **Tests** for boundary conditions, invariants, and errors present in requirements.
- **Validation** and handling of untrusted inputs.
- **Transactions/idempotency** when concurrency or retries actually exist.
- **Observability and resilience** required by committed operational standards.
- **Compatibility** and versioning when data/contracts already carry those constraints.

These satisfy real constraints, not "future bells and whistles." YAGNI only rejects extension branches **with no current value and no evidence**.

### 4.2. Deferring Decisions While Keeping Change Doors Open

Not pre-building every feature does not mean locking yourself into rigid code. A pure function with clear inputs, typed output, and solid tests already provides **an easily replaceable boundary** if policy genuinely changes.

A **simple seam** (substitution point) works where external side effects live: e.g., injecting a clock to test deadlines, or a gateway to test network failures. That serves existing testing/behavioral needs without requiring a generic plugin framework.

## 5. End-to-End Example: Organizing a Refund Policy

Suppose a booking platform has this illustrative policy:

1. If cancellation is accepted **7 or more days before the event**, refund **100%** of the ticket price.
2. If **at least 1 day and under 7 days remain**, refund **50%** of the ticket price, rounded down to whole VND.
3. If **under 1 day remains**, no refund.
4. Only cancel eligible statuses; already-refunded transactions must not create duplicate refund requests.

These three cutoffs are **hypothetical lesson rules**, not universal platform regulations. In real systems, "days" must be defined by timezone and cutoff timestamp; payment status, transaction fees, and contracts can change refund amounts. Here, **daysUntilEvent** and ticket price are assumed pre-normalized to illustrate design choices.

### 5.1. Initial State: Two Places Maintaining the Same Rule

Two components independently calculate the refund amount:

~~~typescript
type Booking = {
  priceVnd: number;
  daysUntilEvent: number;
};

class CancellationController {
  refundAmount(booking: Booking): number {
    if (booking.daysUntilEvent >= 7) return booking.priceVnd;
    if (booking.daysUntilEvent >= 1) {
      return Math.floor(booking.priceVnd / 2);
    }
    return 0;
  }
}

class RefundEmailBuilder {
  amountShown(booking: Booking): number {
    if (booking.daysUntilEvent >= 7) return booking.priceVnd;
    if (booking.daysUntilEvent >= 1) {
      return Math.floor(booking.priceVnd * 0.5);
    }
    return 0;
  }
}
~~~

**Observation:** two places compute the same decision with differently worded expressions in the 50% branch. This may be **semantic Duplicate Code**. If changing the refund window forces editing both controller and email, it also creates **Shotgun Surgery** risk.

**Hypothesis:** refund amount authority is misplaced inside transport and presentation components. The software needs one refund policy source; email should only display **the decision already made by the system**.

**Confirm before editing:** is this email notifying about the exact finalized refund transaction? If it is a promotional email estimating "potential refund amount," it might use policy at a different time. Two message types must not automatically be assumed to share one contract.

### 5.2. DRY Suggests Centralizing Decision; KISS Suggests Minimal Expression

Once confirmed as the same rule, start with a pure function:

~~~typescript
type RefundInput = {
  priceVnd: number;
  daysUntilEvent: number;
};

function quoteRefund(input: RefundInput): number {
  if (input.daysUntilEvent >= 7) return input.priceVnd;
  if (input.daysUntilEvent >= 1) {
    return Math.floor(input.priceVnd / 2);
  }
  return 0;
}
~~~

The function has three clear cases; no class hierarchy is needed to pick among three branches. This satisfies both **DRY** (one place holding the rule) and **KISS** (one readable calculation).

However, the refund confirmation email **should not re-invoke policy against potentially changed data**. If time passes or policy updates between cancellation approval and email delivery, recalculating can show a mismatched amount. A better design is:

~~~typescript
type RefundDecision = {
  bookingId: string;
  amountVnd: number;
  policyVersion: string;
};

class CancellationService {
  constructor(private readonly refunds: RefundRepository) {}

  cancel(booking: Booking & { id: string }): RefundDecision {
    const amountVnd = quoteRefund({
      priceVnd: booking.priceVnd,
      daysUntilEvent: booking.daysUntilEvent
    });

    // Illustrates persisting the finalized outcome; policy versioning
    // and duplicate-refund prevention must be enforced in a real system.
    return this.refunds.recordDecision({
      bookingId: booking.id,
      amountVnd,
      policyVersion: "v1"
    });
  }
}

class RefundEmailBuilder {
  amountShown(decision: RefundDecision): number {
    return decision.amountVnd;
  }
}
~~~

In this example, **RefundRepository** is a supporting system contract omitted to avoid pulling persistence details into the lesson. **recordDecision** represents a controlled persistence step; the illustrative code does not address full cancellation preconditions, authorization, disputes, or concurrency.

Viewed through the three principles:

| Question | Resolution |
| --- | --- |
| **DRY:** Who decides refund amount? | Only **quoteRefund** defines policy; the service persists **RefundDecision** for other channels to consume. |
| **KISS:** How many concepts must be understood to trace it? | One calculation function, one finalized outcome, one service orchestrating persistence. |
| **YAGNI:** Do we need strategies for 12 hypothetical policies? | Not yet. Currently only confirmed v1 policy exists; no registry, dynamic plugin, or rule compiler needed. |

**Note:** recording **policyVersion** here makes sense when tracing which policy applied to a transaction or satisfying audit obligations. If the product has no such requirement, do not force that structure as mandatory. Start with a minimal finalized outcome and add versioning when policy or compliance demands it.

### 5.3. Tests Must Protect Rules, Especially Around Boundaries

Cases worth testing include day 7, just below day 7, day 1, just below day 1, and odd ticket prices. Jest/Vitest example:

~~~typescript
describe("quoteRefund", () => {
  it.each([
    [7, 101, 101],
    [6, 101, 50],
    [1, 200, 100],
    [0, 200, 0],
    [-1, 200, 0]
  ])("day %s, price %s -> refund %s", (days, price, expected) => {
    expect(quoteRefund({
      priceVnd: price,
      daysUntilEvent: days
    })).toBe(expected);
  });
});
~~~

The function assumes **priceVnd** is non-negative and normalized; if external input is unvalidated, validate at the proper boundary or within the policy contract itself. In particular, verify how **daysUntilEvent** is computed: wrong day rounding can break deadlines even when `quoteRefund` has 100% branch coverage.

Before/after refactoring tests must match outputs. If you simultaneously change the 50% refund rate to 60%, that is a **business change**, kept separate from structural edits so test failures reveal their exact cause.

### 5.4. YAGNI Does Not Block Adding Needed Capabilities

Suppose six months later the platform **actually** introduces two ticket types: **Standard** with the rules above and **Flexible** allowing full refund up to event time. Once confirmed, modeling variants becomes reasonable:

~~~typescript
type TicketType = "STANDARD" | "FLEXIBLE";

function quoteRefundForTicket(
  ticketType: TicketType,
  input: RefundInput
): number {
  if (ticketType === "FLEXIBLE") {
    return input.daysUntilEvent >= 0 ? input.priceVnd : 0;
  }
  return quoteRefund(input);
}
~~~

With just two variants, an explicit conditional remains simple enough. If each variant grows complex rules and evolves independently, **Strategy**, governed decision tables, or separate modules become worth considering. At that point **evidence of variation** exists, making abstraction justified rather than speculative.

## 6. When the Three Principles Seem to Conflict

### 6.1. DRY Wants to Merge, KISS Wants Simplicity: Which to Choose?

Two services share three lines calculating promotional amounts. They belong to **two markets** with independent change histories. Merging them into one function with **market**, **roundingMode**, **promotionType**, and **legacyMode** flags can force reasoning through dozens of combinations on every edit.

Here, **accepting some syntactic repetition** can be simpler and protect responsibility boundaries. DRY is not violated if the two places genuinely represent **two independent rules**. If pure arithmetic happens to share semantics, extract the small math helper while keeping policies separate.

### 6.2. DRY Wants to Extract, YAGNI Says Wait: Which to Choose?

Two places have already been edited together repeatedly for **one tax rule**. Even with only two copies, drift risk already exists. Centralizing the decision is a **present** need, not future optimization. YAGNI does not block this refactoring.

Conversely, two similar code blocks appear once in a prototype, with unclear shared contracts and no maintenance pain yet. Note the similarity and observe further instead of creating a premature abstraction. **No fixed copy-count threshold** substitutes for context.

### 6.3. KISS Wants Fewer Classes, YAGNI Wants Fewer Features, Yet the Future May Change

Do not build a **PolicyEngineFactory** just because someone says "we will probably have many calculations later." Still, naming data clearly, separating calculations from I/O, and writing boundary tests remain simple design choices that keep future edits low-risk. We can **defer big choices** while keeping code easy to modify.

### 6.4. Duplication Across Bounded Contexts

**Order** and **Accounting** may both multiply quantity by unit price, yet one needs display totals while the other needs period-based ledger entries. If two domains define adjustments, refunds, and cutoff times differently, sharing one model merely to eliminate duplicate code creates wrong coupling.

A basic calculation can be shared when truly invariant, while **business contracts and lifecycles** stay with each domain's owner. Publishing a shared module also carries versioning and cross-team coordination costs that belong in the decision.

## 7. Decision Framework: From Smell to Proportionate Refactoring

Instead of immediately asking "Extract Class or Strategy?", check in order:

~~~mermaid
flowchart TD
  A["Observe code smell and change scenario"] --> B["Verify rules, invariants, business boundaries"]
  B --> C{"Same knowledge maintained in multiple places?"}
  C -- "Yes" --> D["Find owner and shared decision source"]
  C -- "Unclear / No" --> E["Keep boundaries, check reasons to change"]
  D --> F["Pick simplest expression for current requirements"]
  E --> F
  F --> G{"Confirmed variants or extension points?"}
  G -- "Yes" --> H["Design required extensibility level"]
  G -- "No" --> I["Keep minimal structure backed by tests"]
  H --> J["Refactor incrementally, keep behavior, re-measure"]
  I --> J
~~~

### Step 1 — Pick a Real Maintenance Scenario

For example: changing the 100% refund window from 7 days to 5 days. Record where edits are needed and which tests must run. That gives a better baseline than a vague "bad code" judgment.

### Step 2 — Find the Source of Truth and Reasons to Change

Read requirement docs, call graphs, past PRs, tests, and relevant data fields. Distinguish where **decisions are made**, where **workflows are orchestrated**, and where **results are merely consumed**.

If the same decision is recalculated in multiple places, DRY points toward the owner; if snippets only match syntactically by coincidence, consider keeping them separate.

### Step 3 — Evaluate Abstraction Cost

For each extraction proposal, ask:

- Does the new abstraction have an **understandable name and contract**?
- Does it reflect a real domain concept?
- Must someone reading a use case jump across more files than before?
- If two consumers later need different changes, how must the structure adapt?
- Does it pull in unnecessary state, config, interfaces, or dependencies?

If a flag-laden **helper** only masks two independent policies, both KISS and semantic DRY advise against extracting.

### Step 4 — Check Current Demand with YAGNI

Look for confirmed requirements, active variants, past bugs, or concrete planned changes. If only speculation exists, choose a design easy to adapt **when demand arrives**, without pre-implementing every variant.

Remember real constraints: validation, retries, transactions, and tests may be mandatory even without new feature requests.

### Step 5 — Pick Small Refactoring Steps and Protect Behavior

Conditional directions:

| Evidence | Reasonable Option | What to Avoid |
| --- | --- | --- |
| A method is long from mixing orchestration, checks, and business decisions. | **Extract Method** to name steps; **Move Method/Extract Class** when independent responsibilities surface. | Splitting functions just to shrink LOC without aiding comprehension. |
| Large class holds behavior groups changing for different requests. | **Extract Class** or split modules along cohesive responsibilities. | Creating multiple classes where every request still touches all of them. |
| Same policy is copied across multiple channels. | Move policy to domain function/object; consumers receive outcomes. | Dumping UI, I/O, and domain logic into one "God Service." |
| Method reaches deep into another object's data to apply that object's policy. | **Move Method**, value object, or domain service per ownership. | Moving all orchestration into entities merely upon seeing Feature Envy. |
| One small edit touches many files due to the same decision. | Single decision source; API passing outcomes; contract tests. | Treating every multi-file change as Shotgun Surgery. |
| Two complex, active variants evolve independently. | Strategy, separate policies, decision table, or variant modules. | Multi-layer plugin/registry for nonexistent variants. |

### Step 6 — Re-measure Against the Change Scenario

After refactoring, simulate the request from Step 1. Ask:

- How many **independent places decide** the same rule?
- Does one business change still force multiple modules to change **for the same reason**?
- Are data flow and side-effect locations clearer?
- Do tests protect boundary conditions and invariants?
- Did intermediate classes, configs, or control parameters grow needlessly?

**The goal is lowering cost and risk of change**, not achieving a pretty isolated metric.

## 8. Metrics and Evidence to Use

DRY, KISS, and YAGNI guide reasoning; they do not replace empirical verification.

| Evidence | How to Use | Limitations |
| --- | --- | --- |
| **Change history / PRs** | Find files co-changing for the same rule, and incidents from missed updates. | Co-change from renames, formatting, or releases does not imply duplicated responsibility. |
| **Duplicate code reports** | Spot snippets worth inspecting for shared semantics. | Text duplication ≠ decision duplication; tools also miss semantic duplication. |
| **Cyclomatic/cognitive complexity** | Locate hard-to-read branching/nesting to consider step extraction or decision tables. | Branches may reflect real requirements; lowering metrics alone proves nothing. |
| **Coupling/cohesion** | Assess whether a class carries multiple responsibilities or misdirected dependencies. | High fan-out in orchestration can be valid; metrics vary by tool. |
| **Churn and post-change bugs** | Prioritize high-change, error-prone, costly-to-test areas. | A single bug or busy month does not define a trend. |
| **Tests and runtime behavior** | Protect contracts, edge cases, consistency, and versioned differences. | Coverage does not ensure good assertions; tests may lock in buggy behavior. |
| **Conversations with domain experts** | Distinguish similar-looking rules with different reasons to change. | Cross-check with docs, contracts, and edit history. |

Example pragmatic before/after criteria for centralizing refund policy:

| Criterion | Before | Expected After |
| --- | --- | --- |
| Where 7-day cutoff and refund rate live | Controller and email compute independently. | One policy; email reads finalized amount. |
| Drift risk when changing cutoffs | Either place can be missed. | Policy and integration tests catch drift; email never recalculates. |
| Reading cancellation flow | Must understand business conditions inside web layer. | Controller/service orchestrates; policy expresses decision. |
| Number of abstraction mechanisms | None, yet rule is duplicated. | One policy function and one outcome; no registry/factory yet. |
| Behavior on eligible/ineligible orders | Per current requirements. | Preserved after refactoring. |

These are **expected criteria to verify**, not empirical measurements. In real code, verify with tests, diffs, and before/after maintenance scenarios.

## 9. Four Common Code Review Scenarios

### Scenario A — "Three copies exist, so we must extract"

Three teams have three CSV processors with partially similar syntax, yet each has different rules for empty columns and error handling. A shared utility with 11 options would create coupling and obscure intent.

**Diagnosis:** compare input/output contracts, especially failure modes, and change history. If policies differ, keep boundaries separate; consider sharing a **pure parser** only if a single technical contract genuinely fits. DRY does not demand merging business differences.

### Scenario B — "Add an interface now for future extension"

The app calls only one confirmed tax adapter. Someone proposes **TaxStrategyFactory**, a registry, and runtime config for dozens of possible future tax providers.

**Diagnosis:** with no current variants or dynamic swapping requirement, YAGNI suggests one clear policy with stable input/output. If an external I/O dependency needs faking in tests, a small interface at the I/O boundary can already be justified today. Neither reject nor invent interfaces by slogan alone.

### Scenario C — "Long function, so split into many services"

A transaction handler checks limits, updates balances, and logs. Turning every branch into 20 small services tied together in cross-cutting call chains can raise tracing overhead.

**Diagnosis:** separate limit rules, balance invariants, and transaction orchestration. Split along **responsibilities and consistency boundaries**; keep atomic steps together within transaction control design. KISS calls for clarity, not merely raising method counts.

### Scenario D — "Skip idempotency because of YAGNI"

A payment API receives redelivered webhooks and user retries. A developer wants to drop duplicate-request checks to reduce code.

**Diagnosis:** duplicate-processing prevention is an **existing** correctness requirement. YAGNI never permits dropping invariants. You can simplify an idempotency implementation if evidence supports it, while keeping tests for retries, concurrency, and transactional behavior.

## 10. Self-Check Exercises

### Exercise 1 — Two Similar Code Snippets

A ticketing system and an accounting reporting system both compute **Math.floor(amount * 0.1)**. Ticketing uses it for promotions; accounting uses it to set aside a regulated reserve.

**Question:** Does DRY force sharing one function? Why or why not?

**Suggested answer:** No. The two decisions have different semantics and reasons to change. Sharing one policy merely due to the same rate creates false coupling. If pure math is shared, verify identical contracts while keeping policies in their own domains.

### Exercise 2 — Refund Threshold Drift

The API updated the 100% refund window from 7 days to 5 days; emails still mention 7 days and calculate amounts under the old cutoff.

**Question:** Which principle pinpoints the root cause? How do KISS and YAGNI shape the fix?

**Suggested answer:** DRY reveals the refund decision is maintained in multiple places. Centralize policy, persist the finalized amount for the transaction, and have emails render that outcome. KISS guides toward a simple function/contract; YAGNI avoids building an unrequested strategy framework.

### Exercise 3 — One Factory for One Implementation

A module has one policy type and one implementation. The call chain is controller → facade → factory → registry → policy → helper.

**Question:** What evidence could justify this design? Without it, how should it change?

**Suggested answer:** Check for runtime swapping, active variants, integration constraints, or current testing reasons. If none exist, remove pure pass-through layers, keep one policy with a clear API and tests. Inspect callers before simplifying so required behavior or boundaries are not lost.

### Exercise 4 — Large Class That Always Changes Together

A state-machine class has 200 lines; methods operate on one state, changes follow the same rules together, and full state-transition tests exist.

**Question:** Must KISS split it into multiple classes?

**Suggested answer:** Insufficient grounds. KISS does not equal short classes. Inspect whether anything is genuinely hard to understand, has an independent responsibility, or needs a clearer abstraction. Splitting a cohesive state machine into many classes can increase context-switching cost.

### Exercise 5 — Two Active Payment Providers

The product runs **two** payment gateways with distinct retry and callback contracts, each covered by integration tests.

**Question:** Does using Strategy/Adapter violate YAGNI?

**Suggested answer:** No, because two variants already exist. A shared contract at the right boundary keeps orchestration independent of each gateway. Preserve meaningful differences in adapters and test contracts properly; do not build plugin scaffolding for 20 nonexistent gateways.

### Exercise 6 — Refactoring "Success" Measured by LOC

A PR shrinks average method LOC from 40 to 10, yet changing one policy now requires opening 12 files, adding flags, and updating many test mocks.

**Question:** What do the three principles highlight?

**Suggested answer:** KISS questions the new indirection overhead; DRY checks whether policy became scattered or duplicated; YAGNI checks whether added classes and variants serve real demand. Lower LOC does not prove lower maintenance cost. Re-evaluate using concrete change scenarios and behavioral tests.

## 11. Design Decision Note Template

When reviewing a refactoring, jot down a brief note separating **evidence** from **speculation**:

| Section | Question to Answer |
| --- | --- |
| **Symptom and impact** | Which smell is observed? What bugs, test friction, or edit pain actually occurred? |
| **Change scenario** | Which concrete request represents the maintenance cost? |
| **Rule owner (DRY)** | Which places express the same decision? Do they share contracts and reasons to change? |
| **Simplicity (KISS)** | Which option requires fewer concepts and dependencies to understand for the same scope? |
| **Current demand (YAGNI)** | Which variants, extension points, and constraints are confirmed? Which are guesses? |
| **Alternative hypothesis** | Might similar code belong to two domains? Might multiple layers protect needed invariants? |
| **Minimal option** | What is the smallest refactoring step addressing the root cause? |
| **Evidence and tests** | Which tests protect behavior; what do change history, metrics, and domain experts confirm? |
| **Success criteria** | Is a similar post-refactor change more localized, easier to verify, and less prone to missed edits? |

## Key Takeaways

- **DRY** favors one reliable source for **the same knowledge/rule**, not eliminating every matching line of text.
- **KISS** favors designs easy to reason about in real context, not fewest lines or fewest classes.
- **YAGNI** prevents pre-building unrequested capabilities, not cutting tests, validation, or needed invariants.
- All three principles carry value only when applied **alongside business context, reasons to change, tests, and dependency cost**.
- **Good refactoring** alters structure deliberately, preserves observable behavior, and makes real changes less risky.

When torn between keeping code as-is, extracting, or inventing a new abstraction, ask: **"Are we trying to keep an existing decision consistent, make it easier to understand, or pre-build an unverified assumption?"** The answer helps select a design simple enough today while keeping a path open when real needs arrive.
