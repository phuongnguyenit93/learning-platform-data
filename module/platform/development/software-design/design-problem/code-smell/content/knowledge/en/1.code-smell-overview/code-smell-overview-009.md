# Map of Code Smell Categories and Learning Path from Identification to Verification

> **Chapter:** Code Smell Overview  
> **Topic:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL`

A long method, an overloaded class, or a few similar snippets are not automatically bugs. They are **code smells**: signs suggesting that code organization *may* harm readability, modifiability, cause cascading edits, or raise testing costs. A developer's job is turning signs into **testable hypotheses** before deciding to refactor.

This lesson maps out code smell categories, focusing on **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, and builds a path from identification, evidence gathering, and behavior protection with tests to choosing context-appropriate refactoring.

After this lesson, you will be able to:

- Classify common symptoms by **complexity, responsibility, duplication, coupling, and change impact**.
- Distinguish **observable signs**, **suspected causes**, and **design decisions**.
- Gather evidence from business flows, change history, tests, metrics, and dependency structure.
- Propose small refactorings with success criteria, or explain clearly why code **should stay unchanged for now**.

## 1. From Code Smell to a Problem Worth Solving

A code smell is not synonymous with a bug, and refactoring does not automatically make a program run faster. A bug is behavior deviating from requirements; a code smell is a design signal that may make future code changes harder. **Refactoring** changes internal structure while preserving observable behavior under the existing contract. Altering business rules is a functional change and must be verified separately.

Distinguish three layers of thinking:

| Layer | Question | Example |
| --- | --- | --- |
| **Observation** | What is present in the code? | `CheckoutService.placeOrder` calculates totals, saves the order, and sends notifications. |
| **Hypothesis** | Why might that cause harm? | Every discount calculation change requires editing and re-testing the entire order-placement flow. |
| **Verification** | What evidence supports or refutes it? | Prior commits repeatedly edited this same function; pricing rules are hard to test in isolation; regression bugs have occurred. |

An 80-line function may be a linear, stable, readable data transformation. A 20-line function can still be hard to maintain if it mixes multiple business policies, database access, and external API calls. **Line count is a signal to inspect, not a verdict.**

## 2. Map of Five Code Smell Categories

These categories organize knowledge to guide investigation; boundaries are not absolute. A single piece of code can exhibit multiple signs simultaneously.

| Smell category | Diagnostic question | Typical examples | Risks to verify |
| --- | --- | --- | --- |
| **Bloaters** | Does a code unit hold too much detail or too many responsibilities? | Long Method, Large Class, Long Parameter List, Data Clumps | Hard to understand, hard to isolate tests, multiple reasons to edit one place |
| **Change Preventers** | Does a small requirement force edits in many places, or does one component change for unrelated reasons? | Shotgun Surgery, Divergent Change, Parallel Inheritance Hierarchies | Easy to miss an edit location, more files and test steps per change |
| **Dispensables** | Is there duplicated logic or structure that adds no extra meaning? | Duplicate Code, Dead Code, Speculative Generality, Lazy Class | Rules copied and drifting out of sync, wasted effort understanding unneeded parts |
| **Couplers** | Does a component know too much or depend too heavily on another? | Feature Envy, Message Chains, Inappropriate Intimacy | External data changes ripple into dependent code |
| **Object-Orientation Abusers** | Do inheritance, state, or conditional structures still reflect the problem domain well? | Refused Bequest, Temporary Field, Switch Statements in certain contexts | Hard-to-extend model, unnatural inheritance, confusing state |

```mermaid
flowchart TD
    A["Observe code smell"] --> B["Bloating / responsibility"]
    A --> C["Cascading change"]
    A --> D["Duplication / excess"]
    A --> E["Misplaced coupling"]
    A --> F["Unfit object model"]
    B --> B1["Long Method · Large Class"]
    C --> C1["Shotgun Surgery"]
    D --> D1["Duplicate Code"]
    E --> E1["Feature Envy"]
    F --> F1["Inheritance / state / branches"]
    B1 --> G["Gather evidence and verify"]
    C1 --> G
    D1 --> G
    E1 --> G
    F1 --> G
    G --> H["Refactor or keep as is with rationale"]
```

### Two Additional Axes for Reading the Map

**Scope of manifestation:** Long Method is usually easy to spot inside one method; Large Class inside one class; Shotgun Surgery requires observing *one change request traversing multiple components*. Reading only one file may miss module-level issues.

**Nature of evidence:** some smells appear in static source code (duplicated algorithms, deep attribute access); others emerge clearly only when inspecting edit history, pull requests, and how the team tests. Hence, static analysis tools find candidates yet cannot conclude on their own.

## 3. Five Core Signs: Identification and Verification

| Sign | Initial observation | Verification questions | Refactorings that *may* fit |
| --- | --- | --- | --- |
| **Long Method** | A function with many steps, branches, mixing computation and I/O | Do steps have distinct names and responsibilities? Which branches change independently? Are there input/output tests? | Extract Method/Function, Replace Temp with Query when appropriate, separate pure calculation from side effects |
| **Large Class** | A class handling many rules, fields, and collaborators | Do method groups use different subsets of data? Are there independent reasons to change? | Extract Class, Extract Interface, move responsibilities to the right owner |
| **Duplicate Code** | Two or more logic blocks looking alike or executing one rule | Do they share **semantics** and the same reason to change? Do they differ in rounding, exceptions, or policy? | Extract Function, centralize the rule, Template Method/Strategy when truly warranted |
| **Feature Envy** | A method continually reads data and calls methods on another object | Which object owns the rule? Will moving it expose data or increase coupling? | Move Method, place behavior near data, or extract a domain service/policy |
| **Shotgun Surgery** | A small change routinely forces edits across many files/classes | Do edit locations share one source rule or represent distinct responsibilities? Does commit history confirm? | Consolidate rule, encapsulate change, create shared extension/config point if warranted |

### 3.1. Long Method: Length Is Only the Starting Point

Consider an order-placement function that checks inventory, applies coupons, computes tax, persists data, and sends emails. The issue is not merely total line count; the function mixes **business rules**, **data transactions**, and **external interactions**. A telltale sign is that a tax update risks touching notification sending even though the two lack shared responsibility.

How to investigate: label each block by intent, note variables shared across blocks, identify inputs/outputs and where side effects happen. If operations form clearly nameable, independently testable groups, try Extract Method. If splitting forces passing a dozen parameters or fractures an inherently cohesive algorithm, revisit boundaries instead of splitting mechanically.

### 3.2. Large Class: One Class, Many Reasons to Change

For example, `OrderManager` handles order states, promotional rules, email templates, report exports, and payment connections. Group methods by the data they touch and by **reason to change**: adjusting promotions differs from switching email providers. If groups are distinct and have separate tests, there is a basis for splitting the class.

Conversely, a long class holding a stable lookup table or a highly cohesive domain model may not need splitting. Method counts, field counts, and cohesion metrics are hints only; read business meaning and actual call sites.

### 3.3. Duplicate Code: Syntactic Match Does Not Equal Rule Match

Two screens may both calculate pre-tax item subtotals:

```ts
type Line = { unitPriceCents: number; quantity: number };

function receiptSubtotal(lines: Line[]): number {
  return lines.reduce((sum, line) => sum + line.unitPriceCents * line.quantity, 0);
}

function previewSubtotal(lines: Line[]): number {
  return lines.reduce((sum, line) => sum + line.unitPriceCents * line.quantity, 0);
}
```

If both genuinely share **the exact same pre-tax subtotal concept** and identical policy across all cases, merging into `calculateSubtotal(lines)` makes sense. Before merging, ask: must receipts treat returned items differently from previews? Does one include shipping or special rounding rules? If policies differ, forcing them together over a few matching lines can breed convoluted conditional flags.

Consolidate **business knowledge sharing the same reason to change**, not every snippet with similar shape.

### 3.4. Feature Envy: Does Behavior Sit with the Right Owner?

```ts
function discountFor(customer: Customer, amount: number): number {
  const tier = customer.membership.tier;
  const points = customer.membership.points;
  return tier === "GOLD" && points >= 500 ? amount * 0.05 : 0;
}
```

This function digs deeply into `customer.membership`'s internal structure. If discount calculation is a core membership behavior, `customer.membership.discountFor(amount)` is worth considering. If the rule depends on active campaigns, markets, and effective dates, a dedicated `DiscountPolicy` may fit better. **Move Method** helps only when responsibility lands on the right owner; dumping every rule onto data objects can create a new **Large Class**.

When evaluating, distinguish orchestration code that naturally calls multiple services from code repeatedly reading one object's internal fields to make decisions on its behalf.

### 3.5. Shotgun Surgery: One Requirement, Many Edit Points

Suppose a new fee rule requires simultaneous updates in `CheckoutService`, `ReceiptExporter`, `EmailSummary`, and a reconciliation job. If these locations **independently compute the same fee**, a rule update risks partial or inconsistent adoption. Verify by tracing an actual requirement through PR history: which files changed together and why?

If each component performs its own layer's duty—updating API, UI, migration—editing multiple files can be normal. Shotgun Surgery deserves attention when **a single business decision is fragmented** and edit points must stay synchronized.

Distinguish from **Divergent Change**: Shotgun Surgery is *one reason to change -> many components must edit*; Divergent Change is *one component -> modified for many independent reasons*.

## 4. End-to-End Example: From Sign to Decision

A hypothetical application has regions `A` and `B`, with **illustrative** fee rates of 10% and 20% respectively (not legal tax/fee rates of any country). Two places independently compute the total:

```ts
type Region = "A" | "B";
type Order = { region: Region; lines: Line[] };

function checkoutTotal(order: Order): number {
  const base = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  const rate = order.region === "A" ? 0.10 : 0.20;
  return Math.round(base * (1 + rate));
}

function receiptTotal(order: Order): number {
  const base = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  const rate = order.region === "A" ? 0.10 : 0.20;
  return Math.round(base * (1 + rate));
}
```

**Identification:** Duplicate Code in the total calculation and fee table. **Hypothesis:** changing region `A`'s fee forces editing two places; forgetting one makes checkout and receipt totals differ. **Evidence to seek:** whether both truly follow the same rule, whether past fee edits touched both places, and whether current tests assert consistency.

Only after confirming a shared rule should we centralize the calculation in a domain-named function:

```ts
const RATE_BY_REGION: Record<Region, number> = { A: 0.10, B: 0.20 };

function calculateOrderTotal(order: Order): number {
  const subtotal = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  return Math.round(subtotal * (1 + RATE_BY_REGION[order.region]));
}

// Checkout and receipt-export flows both call calculateOrderTotal(order).
```

The desired outcome is not merely fewer lines: **one place owns the rule**, enabling isolated testing and cutting drift risk. The shared function still needs a clear contract for rounding, currency units (smallest unit here), negative amounts, invalid regions, and refunds. If checkout and receipts legitimately differ on when fees lock in, do not force both onto one live calculation.

Example specification tests before refactoring:

| Test case | Input data | Expected output |
| --- | --- | --- |
| Region A fee | 1 line, price 1,000, qty 1, region A | 1,100 |
| Region B fee | 1 line, price 1,000, qty 1, region B | 1,200 |
| Multiple lines | 2 items: 300 × 2 and 400 × 1, region A | 1,100 |
| Rounding boundary | Pre-fee subtotal = 15, region A | `Math.round(16.5) = 17` per example behavior |
| Flow consistency | Same order checked out and receipt-exported | Both values match if contract requires |

These tests describe the **example's hypothetical contract**; in real products, verify currency rules, fee lock-in timing, and rounding with domain specialists before using them as the baseline.

## 5. Verification Workflow Before Refactoring

```mermaid
flowchart TD
    A["1. Identify change scenario"] --> B["2. Record signs and hypothesis"]
    B --> C["3. Inspect call flow, history, and metrics"]
    C --> D{"Sufficient evidence and impact?"}
    D -- "Not yet" --> E["Document, monitor further, or keep as is"]
    D -- "Yes" --> F["4. Lock behavior with tests"]
    F --> G["5. Refactor one small step"]
    G --> H["6. Run tests, compare behavior, evaluate design"]
    H --> I{"Criteria met?"}
    I -- "Not yet" --> G
    I -- "Yes" --> J["Record decision, scope, and trade-offs"]
```

### Step 1 — Pick a Real Change

Start from a concrete goal: "add a discount tier," "update shipping policy," "change receipt template," or "test pricing independently of the database." Write down **behavior to preserve** and **impact to reduce**. For example, after refactoring, changing a fee table requires editing one rule source and running one related test suite.

### Step 2 — Record Signs in a Falsifiable Format

For example: "In the last 4 fee updates, both `CheckoutService` and `ReceiptExporter` had to change the same region condition. I suspect a rule is duplicated; if there is a valid difference in fee-calculation timing, the hypothesis is refuted." Record **location, symptom, expected impact, evidence to collect, and refutation condition**.

### Step 3 — Gather Evidence from Multiple Angles

| Source | How to use | Limits |
| --- | --- | --- |
| **Read business flows and call graphs** | Check data ownership, flows calling the same rule, I/O and transaction boundaries | Calling many functions does not equal bad coupling |
| **Commit/PR history** | Find files routinely modified for one requirement, regression bugs, review time | Commits may bundle multiple goals; co-change does not prove causality |
| **Length, branch complexity, coupling, cohesion** | Narrow down hard-to-read functions, multi-responsibility classes, dense dependencies | Thresholds depend on language and domain; no single number fits everywhere |
| **Duplication detection** | Compare copied logic and rules, even with renamed variables | Syntactic match can differ semantically; differing syntax can still duplicate knowledge |
| **Tests, real bugs, team feedback** | Identify changes that often break, resist isolation, or require heavy fixtures | Lacking tests alone does not prove a specific code smell |

You do not need to collect every metric. One clear business scenario plus a couple of independent pieces of evidence usually suffice for a responsible decision. If using a threshold like "function over 40 lines," treat it as an **internal review heuristic**, not the definition of Long Method.

### Step 4 — Protect Behavior Before Editing

- Read unit tests, integration tests, and related contracts; add **characterization tests** for existing behavior if missing. Do not assume current behavior matches business specs without confirmation.
- Test branches and boundaries: empty values, negative quantities if allowed, external service failures, rounding, side-effect ordering, transactions, and retries when relevant.
- Record a baseline for outputs and key side effects. For public APIs, check schema, status code, and error message compatibility.

### Step 5 — Refactor in Small Steps Suited to the Risk Type

Small steps reveal early which edit broke behavior. Pure calculations can be extracted before moving responsibilities; parameter counts reduced after shaping boundaries; rules moved to an appropriate object or policy after confirming ownership. Do not apply the same technique to every smell:

| Goal | Candidate techniques | Watch out for |
| --- | --- | --- |
| Understand and test a long processing sequence | Extract Function/Method | Fragmented helpers passing state back and forth |
| Separate reasons to change within a class | Extract Class, Move Method | Adding too many intermediary layers, breaking centrally managed invariants |
| Remove duplicated business knowledge | Extract Function, shared policy/service | Merging genuinely different variants, breeding conditional flags |
| Move behavior closer to matching data | Move Method or domain service | Overloading data objects with policies, introducing cyclic dependencies |
| Reduce update points when a rule changes | Encapsulate, establish single rule source | Creating a "do-everything hub" that becomes a bottleneck |

### Step 6 — Verify Both Behavior and Maintainability

Run relevant test suites before and after each meaningful step; compare outputs, side effects, and error conditions. Re-check call paths of edited components. For performance- or concurrency-sensitive code, re-measure under critical load. Then assess the **initial design goal**: how many places must change for one rule update, are tests better isolated, do new dependencies make sense? Fewer lines paired with more places needing synchronization signals design may have worsened.

## 6. Prioritization and When to Keep Code Unchanged

Not every sign warrants immediate refactoring. Prioritize using three questions: **what is the impact if wrong**, **how frequently does this change occur**, and **is causal evidence solid enough**.

| Situation | Reasonable action |
| --- | --- |
| Rule changes often, inconsistent-update bugs occurred, behavior is testable | Prioritize a small refactoring within the active requirement's scope |
| Code is somewhat long yet stable, linear, easily tested and read | Keep as is; set a watchpoint only if warranted |
| Two similar blocks belong to business units with separate policies | Keep separate or extract only genuinely stable shared mechanics |
| Suspected Shotgun Surgery, yet old commits bundled multiple requests | Separate evidence per change before creating abstractions |
| High-risk code with virtually no tests | Prioritize clarifying contracts and adding characterization tests first |

Avoid blanket conclusions like "every `switch` needs polymorphism" or "every repeated code block violates DRY." A short `switch` over a stable set of values can be clearer than a multi-class hierarchy; a bit of duplication can let two rules evolve independently.

## 7. Self-Study Path from Identification to Verification

The path below progresses from single-function analysis to system-wide impact. Each stage yields a **verifiable artifact**, not merely memorized terminology.

| Stage | Focus | Practice exercise | Expected artifact |
| --- | --- | --- | --- |
| **1. Observation** | Long Method, Duplicate Code | Read a billing flow, mark steps and repeated blocks | Table of locations, signs, and preliminary hypotheses |
| **2. Responsibility** | Large Class, Feature Envy | Map method groups by data touched and reasons to change; ask who owns behavior | Before/after responsibility diagram noting at least one trade-off |
| **3. Cross-module change** | Shotgun Surgery, Divergent Change | Trace one requirement across multiple files and related PRs | List of edit points and why synchronization was needed |
| **4. Verification** | Tests, history, complexity, coupling | Build baseline tests and verify hypotheses with at least two evidence sources | Report: supporting evidence, refuting evidence, confidence level |
| **5. Controlled refactoring** | Extract, Move, Encapsulate | Apply one small change, run tests before/after, compare | Diff with passing tests and explanation of why the new design eases edits |

### Code Smell Investigation Note Template

Use a short card for each candidate:

```text
Sign:           Duplicate Code + suspected Shotgun Surgery
Location:       CheckoutService, ReceiptExporter
Scenario:       Changing fee rate by region
Hypothesis:     One fee calculation rule is copied across two flows
Evidence:       Equivalent formulas; prior fee changes edited both places
Counter-proof:  Receipts may lock in fee at order placement time
Protection:     Output/rounding tests, fee lock-in timing tests
Decision:       Merge only if shared business contract is confirmed
Success:        Rule has one owner; tests preserve behavior
```

## 8. Self-Check Your Reasoning

**Scenario A.** A 120-line method maps data from an old format to a new format, has almost no branches, comprehensive tests, and rarely changes. Is it a Long Method requiring immediate refactoring?

**Hint:** Worth flagging for reading, not yet enough grounds to edit. Check comprehensibility, responsibility boundaries, and real cost of change. Splitting into many one-line helpers can worsen reading flow.

**Scenario B.** A refund policy update forced edits in three services. Two services both compute the refund amount; the third only changes email wording. Should all three go into one class?

**Hint:** First confirm whether both calculations share the same contract. Email wording is a presentation responsibility; putting everything in one class breeds a Large Class. Share the refund policy while passing calculated results to the email service.

**Scenario C.** A function accesses `customer.account.membership.level` deeply, yet the discount rule also depends on active campaigns and markets. Should we Move Method onto `Customer`?

**Hint:** Not necessarily. Evaluate a `DiscountPolicy` or domain service to own multi-context rules; avoid stuffing all dependencies into `Customer`. Feature Envy prompts reviewing responsibility placement rather than forcing one fixed destination.

**Scenario D.** A tool flags 12 Duplicate Code spots, yet the team only has time to address one. Which one should be chosen?

**Hint:** Prioritize the one representing a shared business rule that changes frequently, risks inconsistent updates, and can be protected by tests. Duplicated line count only helps surface candidates.

## Takeaways

An effective way to learn code smells always follows the chain **identify -> state hypothesis -> verify with context, tests, and metrics -> choose refactoring -> compare before/after**. Long Method and Large Class focus attention on responsibilities; Duplicate Code on repeated knowledge; Feature Envy on behavior ownership; Shotgun Surgery on cross-component change cost. The ultimate goal is **making software safer and more predictable to change**, not eliminating everything a tool highlights as a "smell."
