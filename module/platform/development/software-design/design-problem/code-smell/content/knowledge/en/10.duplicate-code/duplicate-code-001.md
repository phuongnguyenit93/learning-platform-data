# Identifying Duplicated Code by Syntax and Semantics

Two code snippets that look nearly identical may serve **two independent business rules**. Conversely, two snippets that look very different may be implementing **the same rule**, making it easy to miss one place during each edit. Therefore, identifying **Duplicated Code** is not merely finding matching lines; one must also ask: *do they share the same meaning and the same reason to change?*

This lesson belongs to the **Duplicate Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; combining context, tests, and metrics to spot maintainability risks, then choosing the appropriate refactoring. This lesson specifically focuses on two complementary perspectives:

1. **Syntactic duplication:** code snippets that are similar in characters, tokens, or structure, even if variable names and a few statements differ.
2. **Semantic duplication:** snippets that perform the same behavior/rule within a defined scope, even though they may be written differently.

Another critical diagnostic step is determining **business meaning and reason to change**. Two functions that produce the same number today can still be two policies that must evolve independently.

## 1. What is Duplicated Code and why does it matter?

**Duplicated Code** is a sign that a structure, algorithm, or piece of knowledge is expressed in multiple places. In some cases, duplication increases costs:

- **Missed copy updates:** when a policy changes, a developer updates one branch but forgets another.
- **Silent divergence:** copies that start out equivalent gradually drift apart as each place gets tweaked slightly.
- **Extra reading and testing effort:** maintainers have to verify multiple snippets doing the same thing.
- **Tendency toward Shotgun Surgery:** one small requirement forces edits across many independent files or classes.
- **Unclear source of truth:** it is unclear which location defines the canonical rule and which ones merely reuse it.

However, **repeated code is not automatically a defect, and removing repetition is not automatically an improvement**. Code repeated by a generator may still be owned by a single template; two compatible API functions may need to stay separate to protect version contracts; two algorithms may be written explicitly due to measured performance constraints.

A helpful way to express the spirit of **DRY (Don't Repeat Yourself)** is to avoid having **the same knowledge that needs synchronization** maintained in multiple places. Do not interpret DRY as "never have two similar lines."

## 2. Syntactic detection: from textual similarity to structural similarity

**Code clone** detection tools often distinguish similarity levels commonly described as Type 1–4. This is a reference taxonomy; specific algorithms and category names may vary across tools.

| Type | Identifying characteristic | Example | Limitation of the conclusion |
| --- | --- | --- | --- |
| **Type 1 — nearly verbatim copy** | Identical code after ignoring whitespace, formatting, and comments | The same summation block pasted in two files | Does not yet tell whether both places share the same business rule |
| **Type 2 — systematic renaming/literal changes** | Same token/structural pattern, but different identifiers, literals, or data types | `sumPrice` and `sumCost` sharing the same loop with different names | Two different literals may represent intentionally different policies |
| **Type 3 — near-identical with edits** | Base block with some statements added, removed, or modified | The second copy adds an `isActive` condition | Must check whether the difference changes the contract or is just a minor variant |
| **Type 4 — behavioral/semantic similarity** | Noticeably different syntax, yet performs the same function over an input domain | One function uses a loop while the other uses `reduce` for the same total | Hard to prove equivalence for all cases and side effects |

### 2.1. Type 1: directly visible copy

~~~ts
function itemCountForCheckout(lines: readonly Line[]): number {
  let count = 0;
  for (const line of lines) {
    count += line.quantity;
  }
  return count;
}

function itemCountForPreview(lines: readonly Line[]): number {
  let count = 0; // Calculate quantity for display
  for (const line of lines) {
    count += line.quantity;
  }
  return count;
}
~~~

The two function bodies differ only by a comment, making them Type 1 candidates. When both represent the same concept of "total item quantity" and follow the same rule, you can consider placing the calculation in one shared place. However, if "billable items" differs from "shipped items" in edge cases, each side's semantics must be preserved.

### 2.2. Type 2: renamed identifiers and literals, same template

~~~ts
function sumPrice(lines: readonly Line[]): number {
  let result = 0;
  for (const row of lines) {
    result += row.priceCents * row.quantity;
  }
  return result;
}

function sumCost(entries: readonly CostEntry[]): number {
  let total = 0;
  for (const entry of entries) {
    total += entry.costCents * entry.quantity;
  }
  return total;
}
~~~

Both snippets share the same multiply-and-accumulate structure; identifier normalization can detect the repeated pattern. However, **selling price** and **cost price** may belong to two different policies, with different recognition timing, units, discount handling, or rounding. Structural similarity only identifies **candidates for investigation**.

### 2.3. Type 3: copied and partially modified

~~~ts
function sumAll(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    total += line.priceCents * line.quantity;
  }
  return total;
}

function sumActive(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    if (!line.active) continue;
    total += line.priceCents * line.quantity;
  }
  return total;
}
~~~

The two functions share many statements, differing in the `active` condition. You could extract the multiply-and-sum calculation, or leave them separate if the conditional variant has independent meaning and a shared abstraction would force callers to pass obscure flags. If sharing is desired, a `sumLines(lines, predicate)` function is an option **whose API cost must be evaluated**, not the default answer.

### 2.4. Type 4: different syntax, potentially same behavior

Assume every `quantity` is a non-negative integer and the sum stays within the safe integer range:

~~~ts
function countWithLoop(lines: readonly Line[]): number {
  let result = 0;
  for (const line of lines) {
    result += line.quantity;
  }
  return result;
}

function countWithReduce(lines: readonly Line[]): number {
  return lines.reduce((sum, line) => sum + line.quantity, 0);
}
~~~

A purely text-comparing tool may miss this, yet both functions produce the same result for the stated input set and have no side effects in their bodies. This is a **semantic duplication** candidate despite differing syntax.

**Boundary of the claim:** semantic equivalence requires examining the input domain, outputs, exceptions, evaluation order, state, and side effects. Testing a few examples only increases confidence; it does not prove two arbitrary programs are equivalent for every input. For complex code, proving general equivalence may be infeasible with automated analysis tools.

> The `Line` and `CostEntry` types in the short examples above are illustrative data shapes; `Line` can be understood as having `priceCents`, `quantity`, and `active`, and `CostEntry` as having `costCents` and `quantity`. They do not replace defining and validating data models in a real system.

## 3. Two independent axes of evaluation: form and responsibility

Do not conflate these three statements:

1. **Look alike:** similar tokens or structure.
2. **Produce the same result:** snippets with equivalent behavior over a verified input domain.
3. **Should share a single source of truth:** snippets representing **the same rule**, having the same owner, and expected to change together when requirements change.

Statement 1 does not imply Statement 2. Nor does Statement 2 **automatically** imply Statement 3.

| | **Same rule / reason to change** | **Different rule / reason to change** |
| --- | --- | --- |
| **Similar syntax** | Strong candidate to consolidate logic, after verifying the contract | May be coincidental duplication; keep policies separate or share only truly invariant math |
| **Different syntax** | Easy to miss: look for two expressions of the same behavior, consider one source of truth | No basis to merge just because they return the same data type or both use a loop |

### 3.1. Similar syntax but **different meaning**

~~~ts
// Policy A: transaction processing fee, managed by the payments team.
function processingFeeCents(subtotalCents: number): number {
  return Math.round(subtotalCents * 0.05);
}

// Policy B: loyalty reward points conversion, managed by the loyalty team.
function rewardCreditCents(subtotalCents: number): number {
  return Math.round(subtotalCents * 0.05);
}
~~~

The two bodies are nearly identical and produce the same result in the current situation. However, the processing fee might rise to 6% while loyalty rewards remain at 5%. Creating a constant `SHARED_RATE = 0.05` solely to eliminate duplication **couples two independent policies**. Changing one policy will silently change the other.

A more sensible approach may be two distinctly named constants, `PROCESSING_FEE_RATE` and `LOYALTY_CREDIT_RATE`, even if they have the same value, or keeping two functions. If there is a common operation `calculateRoundedPercentage(amount, rate)` confirmed to be stable and worth having, you can share **the calculation**, but not **the decision choosing the rate**.

### 3.2. Different syntax but **same meaning**

~~~ts
type Basket = Readonly<{
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

function checkoutPayableCents(basket: Basket): number {
  let subtotal = 0;
  for (const line of basket.lines) {
    subtotal += line.unitPriceCents * line.quantity;
  }
  const discountBps = basket.tier === "vip" ? 1_000 : 0;
  return Math.round(subtotal * (10_000 - discountBps) / 10_000);
}

function previewPayableCents(basket: Basket): number {
  const total = basket.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  return basket.tier === "vip"
    ? Math.round(total * 9_000 / 10_000)
    : Math.round(total);
}
~~~

Assuming the **same current pricing policy**, inputs where unit prices and quantities are non-negative integers, totals within the safe integer range, and both flows must apply the same rounding rule to the total, these two functions perform the same calculation:

- `standard`: returns the original total amount.
- `vip`: pays 90% of the total amount, rounded to the nearest cent.
- Does not mutate input data and performs no I/O.

One function uses a loop with basis points, while the other uses `reduce` and the constant `9000`. If the team only searches for matching strings, the risk of **duplicated knowledge about the VIP policy** can be missed. When the VIP policy changes, maintainers must hunt down both representations.

Still, before merging, you must ask: must preview display the **current quote** just like checkout, or is it allowed to use a policy snapshot from another point in time? If the two flows have different contracts, that difference must be designed explicitly.

## 4. Distinguishing syntactic duplication, behavioral duplication, and knowledge duplication

A practical technique is to fill out a **two-snippet comparison sheet**:

| Question | Details to record |
| --- | --- |
| Inputs | Same types and meaning? Any differences in units, defaults, `null`, or versioned policies? |
| Outputs | Same results and format? Any differences in precision or output ordering? |
| Side effects | Any DB writes, event emissions, logging, cache updates, or network calls? |
| Boundary conditions | Any differences for empty baskets, negative amounts, discount thresholds, errors, timeouts, or historical data? |
| Owner | One team/business rule or two independent policies? |
| Reason to change | When requirement X changes, must both places be updated? |
| Consumers and contracts | Are there legacy APIs, old protocols, or un-upgraded consumers that must stay separate? |
| Source of truth | Are both copies edited manually, or are both generated from one schema/template? |

### 4.1. Same output does not guarantee same behavior

Two snippets may both return `true` for one case yet differ in:

- **Exceptions:** one throws on invalid data while the other returns `false`.
- **Evaluation order:** calls inside conditions have side effects, so reordering them changes behavior.
- **Rounding:** rounding each line and summing can differ from summing first and rounding once.
- **Timing:** one uses the current rate while the other uses the rate locked when the invoice was issued.
- **Consistency:** one reads a data snapshot while the other reads mutable live state.
- **Constrained performance:** one must avoid allocations on a hot path while the other has no such requirement.

Rounding example:

~~~ts
function roundEachThenSum(values: readonly number[]): number {
  return values.reduce((sum, value) => sum + Math.round(value), 0);
}

function sumThenRound(values: readonly number[]): number {
  return Math.round(
    values.reduce((sum, value) => sum + value, 0)
  );
}

// [0.5, 0.5] -> 2 with roundEachThenSum,
// but 1 with sumThenRound.
~~~

Both functions "compute a rounded sum," yet they are **not equivalent**. They cannot be merged merely because of similar names or structure. In monetary business logic, rounding rules are a vital part of the contract.

### 4.2. Knowledge duplication is the maintenance risk that deserves attention

Suppose the policy "VIP customers receive a 10% discount on the current basket subtotal" is written as:

~~~ts
const payableA = Math.round(subtotal * 0.9);
const payableB = subtotal - Math.round(subtotal * 0.1);
~~~

Both formulas look as if they express a 10% discount, yet they **can differ by 1 cent in certain edge cases** depending on where rounding occurs. To unify them into one source of truth, you must first establish the canonical rule: **round the payable amount** or **round the discount amount**? Choosing a rule again may be a **behavior change**, requiring separate tests and business confirmation.

Developers should not conclude "two expressions are equivalent because the algebra matches" when data involves `number`, floating-point arithmetic, rounding, overflow, or special invariants.

## 5. A verifiable process for identifying Duplicated Code

~~~mermaid
flowchart TD
    A["Detect duplication candidates"] --> B["Compare text, tokens, structure, and control flow"]
    B --> C["Identify inputs, outputs, side effects, edge cases"]
    C --> D{"Is behavior truly equivalent in the verified domain?"}
    D -- "Unclear/No" --> E["Write tests and analyze differences; do not rush to merge"]
    D -- "Yes" --> F["Check owner, policy, and reason to change"]
    F --> G{"Same knowledge that must stay synchronized?"}
    G -- "No" --> H["Keep separate; optionally share stable pure operators"]
    G -- "Yes" --> I["Check churn, regression bugs, consumers, and blast radius"]
    I --> J["Choose the smallest meaningful shared boundary"]
    J --> K["Refactor incrementally, run functional/contract tests"]
    K --> L["Observe change cost and new risks"]
~~~

### Step 1 — Find candidates, don't edit immediately

Detection sources may include:

- Manual code review, reading two similar business flows.
- Results from text-, token-, or AST-based clone analysis tools.
- Duplicate-block warnings from a static analyzer.
- Commit history showing the same rule repeatedly modified in multiple places.
- Bugs caused by updating one flow while forgetting another.

Do not use a similarity percentage threshold as a substitute for semantic verification. Tools may flag low-risk boilerplate while missing two syntactically different formulas implementing the same policy.

### Step 2 — Compare **differences**, not just similarities

Place both blocks side by side and explicitly list:

1. Which variables, literals, field names, or constants differ?
2. Are statements, filter conditions, or I/O calls added or omitted?
3. Do both sides handle `null`, errors, rounding, timing, and concurrency identically?
4. Do the input data have the same meaning and units?
5. Could the differences be valid variations of a shared concept, or do they reflect two independent contracts?

If only variable names changed, it may be Type 2. If a branch differs, it may be Type 3. However, clone classification **does not dictate** the refactoring technique.

### Step 3 — Determine whether they share the **same reason to change**

Ask the business owner, read requirement specs, and inspect related PRs. You need a concrete statement such as:

> "The quote screen and checkout both use the current discount policy, so when the VIP policy changes, both places must produce the same result."

If you cannot articulate why both places **must change together**, do not introduce a shared abstraction just because they currently look alike.

### Step 4 — Use tests as evidence

Tests written before merging should cover:

- Normal inputs and empty cases.
- Threshold boundary conditions, invalid data, and edge values.
- Rounding rules, units, and version- or time-based policies.
- Observable exceptions and side effects.
- Real integration boundaries if there are database, file, network, or serializer interactions.

**Characterization tests** record the existing behavior of legacy code. Expected-behavior tests derived from business specs establish the **correct behavior**. If the two sides currently produce different results, investigate whether that is a bug to fix or an intentional contract difference before standardizing.

### Step 5 — Choose the right-scoped refactoring

Prioritize **the rule's point of ownership** first. For a pure calculation repeated within the same feature, `Extract Function` is often enough. When responsibility belongs to another object, consider `Move Method`. For variations with a stable contract, a clearly named policy/strategy may fit. Only extract into a shared library when multiple consumers truly share the rule.

### Step 6 — Evaluate the outcome by cost of change

After merging, does one requirement touch fewer places? Do tests protect all consumers? Have new `if (mode === ...)`, boolean flags, or dependencies crept in that couple two domains? **Reducing duplicated lines is not enough to declare success.**

## 6. Refactoring example: two flows genuinely sharing the same policy

Returning to the checkout and preview functions from Section 3. Assume the team confirmed **the same current pricing policy**, the same cent unit, the same input domain, and the same rounding rule. Then the formula can be moved to a single source of truth.

### 6.1. After extraction: a business-named calculation

~~~ts
// pricing.ts
export type Basket = Readonly<{
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

function subtotalCents(basket: Basket): number {
  return basket.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
}

function calculateCurrentPayableCents(basket: Basket): number {
  const subtotal = subtotalCents(basket);
  const discountBps = basket.tier === "vip" ? 1_000 : 0;
  return Math.round(subtotal * (10_000 - discountBps) / 10_000);
}

export function checkoutPayableCents(basket: Basket): number {
  return calculateCurrentPayableCents(basket);
}

export function previewPayableCents(basket: Basket): number {
  return calculateCurrentPayableCents(basket);
}
~~~

Both public functions keep names matching their respective flows, while **the discount rate decision and rounding location** are managed in one place. There is no need yet for an abstract class, generic rule engine, or interface just to perform a single well-defined calculation.

If both public APIs were already used by external consumers, they can be kept as **facades** as shown above. If signatures must change, check compatibility and plan consumer migration.

### 6.2. Tests verifying the shared contract

Vitest example for `pricing.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  checkoutPayableCents,
  previewPayableCents,
  type Basket,
} from "./pricing";

describe("two flows sharing the current discount policy", () => {
  const cases: Array<{
    name: string;
    basket: Basket;
    payableCents: number;
  }> = [
    {
      name: "empty basket",
      basket: { tier: "standard", lines: [] },
      payableCents: 0,
    },
    {
      name: "standard customer",
      basket: {
        tier: "standard",
        lines: [{ unitPriceCents: 10_000, quantity: 1 }],
      },
      payableCents: 10_000,
    },
    {
      name: "VIP 10% discount",
      basket: {
        tier: "vip",
        lines: [{ unitPriceCents: 5_000, quantity: 2 }],
      },
      payableCents: 9_000,
    },
    {
      name: "VIP with odd cents requiring rounding",
      basket: {
        tier: "vip",
        lines: [{ unitPriceCents: 105, quantity: 1 }],
      },
      payableCents: 95,
    },
    {
      name: "multiple line items",
      basket: {
        tier: "vip",
        lines: [
          { unitPriceCents: 250, quantity: 2 },
          { unitPriceCents: 500, quantity: 1 },
        ],
      },
      payableCents: 900,
    },
  ];

  for (const { name, basket, payableCents } of cases) {
    it(name, () => {
      expect(checkoutPayableCents(basket)).toBe(payableCents);
      expect(previewPayableCents(basket)).toBe(payableCents);
    });
  }
});
~~~

These tests protect **business expectations and both entry points**. They do not prove all inputs are valid; in a real system, you must test invalid boundary inputs, large numbers, currencies, discount/tax ordering, and checkout integration if applicable.

To avoid missing hidden differences, the team can run the before and after versions on **the same dataset sampled from real behavior**, including generated tests within the valid domain. If a divergence appears, verify the specification before changing behavior. Tests backed by an **independent oracle** matter more than tests merely comparing two new functions calling the same implementation: if the shared function is wrong, both can still be identically wrong.

### 6.3. When is merging NOT the right choice?

If checkout uses the current rate while preview must show a **locked quote price from a trial session** or point-in-time rates, the two flows no longer share the same contract. In that case, design a `PricePolicySnapshot` or an explicit policy parameter instead of hiding the difference behind a single function reading global state.

Do not silently alter version requirements or rounding rules in a commit titled "remove Duplicate Code." **Refactoring** aims to preserve observable behavior; behavior adjustments must be confirmed and tested separately.

## 7. Duplication cases requiring careful judgment

### 7.1. Auto-generated code

An OpenAPI or Protobuf client may contain hundreds of nearly identical blocks. If these files are generated from **one schema/template**, the source of knowledge already has a single owner, even though the output repeats. Editing generated files manually risks being overwritten on the next generation.

**How to evaluate:** identify the input and generator; if duplication genuinely imposes costs, see whether config/templates/extension points can improve it. You can suppress lint noise on generated output, while still checking for functional bugs, security issues, and protocol compatibility.

### 7.2. Version-compatibility code

API v1 and v2 may compute the same formula, yet v1 must preserve different field names, rounding, or error payloads. Do not merge both simply because they return the same values on a few tests today.

**How to evaluate:** separate the shared business core from version adapters; write contract tests for v1/v2. Only retire an API through an explicit versioning lifecycle decision, not as a pure refactoring.

### 7.3. Performance-optimized code

Two data-processing loops may look similar, yet one variant avoids allocations on a hot path while the other prioritizes readability. Merging them via callbacks or generic abstractions can alter runtime characteristics.

**How to evaluate:** identify SLOs and hotspots with a profiler; benchmark under representative load; inspect CPU, memory, tail latency, and before/after behavior. Do not assume "more code is faster" or "shared code is always slow."

### 7.4. Similar syntax but independent policies

A delivery fee and a return handling fee might coincidentally both be 20,000 VND. If one policy changes while the other does not, sharing a `DEFAULT_FEE` constant is a **wrong abstraction**.

**How to evaluate:** keep two constants or policies with clear business names. Extract only the genuinely shared operation, if worthwhile.

### 7.5. Copies containing only boilerplate

Tests sharing fixture setup, multiple endpoints logging requests, or classes with simple constructors may look syntactically alike without creating significant change costs. Extracting shared setup sometimes makes tests harder to read and creates coupling between otherwise independent tests.

**How to evaluate:** check whether the setup embodies the same rule and frequently changes together. If not, a little repetition in tests can make each test more self-explanatory.

## 8. Choosing a refactoring technique by duplication type and reason to change

| Verified problem | Potentially suitable technique | Caution |
| --- | --- | --- |
| Same pure calculation within one feature | **Extract Function/Method** | Contract must match: units, rounding, errors, and edge cases |
| Multiple calculations sharing a concept needing invariants | **Value Object** or domain module | Do not create a class merely to wrap a primitive name |
| Subclasses truly share stable behavior | **Pull Up Method** or composition | Wrong inheritance can tie independent variants together |
| Similar steps with clear business variations | **Strategy/Policy** or function taking named behavior | Avoid one function with many booleans and mode strings |
| Same algorithm but data belongs to another owner | **Move Method** or suitable adapter | Check dependency direction and data invariants |
| Multiple flows doing the same job while keeping legacy protocols | Shared core + **versioned adapter/facade** | Contract-test each version; do not break old consumers |
| Code generator emitting repeated blocks | Adjust generation source, template/config, or keep intentionally | Avoid editing generated output directly if it will be overwritten |
| Policies that only coincidentally match | **Keep separate**; optionally share small primitive operations | Do not share policy constants or overly generic abstractions |

**Any shared mechanism increases coupling.** The soundness of an abstraction depends on whether consumers truly share the same meaning and reason to change. If you keep having to add `if (source === "checkout")`, `if (version === 1)`, or `specialCase`, check whether the shared boundary is too broad.

## 9. Using metrics and change history to prioritize

| Evidence / metric | Diagnostic value | Limitations |
| --- | --- | --- |
| **Number and length of duplicate blocks** | Suggests where to inspect, especially for long logic | Similar blocks may be boilerplate or generated code |
| **Token/AST similarity ratio** | Helps surface Type 1–3 clones with renames or added statements | Does not understand policies, exceptions, or side effects |
| **Code churn / change frequency** | Frequently edited duplicate blocks carry higher synchronization risk | Infrequent edits do not mean unimportant or harmless |
| **Co-change / files often edited together** | One rule may be scattered across multiple files | Multiple files generated from one schema or synchronized protocol changes are legitimate |
| **Bugs caused by out-of-sync edits** | Direct evidence of copy-maintenance cost | Must distinguish bugs from intentional business differences |
| **Consumer count and contracts** | Estimates blast radius when introducing a shared function | Having many consumers is not by itself a reason to share |
| **Behavioral, contract, and performance tests** | Helps assess whether changes are safe and meet goals | High coverage does not guarantee assertions reflect the right contract |

Instead of asking "which module has the most duplicated lines?", ask:

> "Which rule is being edited in multiple places, has drifted in the past, and can be given a clear single owner without breaking contracts or increasing coupling?"

A 12-line block duplicated in the payment flow may deserve higher priority than 300 lines of generator-produced boilerplate. Priority depends on **change frequency, cost of divergence, existing tests, and refactoring cost**.

## 10. Practice scenarios: identifying by syntax and semantics

### Scenario A — Different names, same algorithm

Two functions iterate over line items and sum `priceCents * quantity`. One is named `sumSales` and the other `sumReturns`. The clone report flags Type 2.

**Question:** Should you immediately run Extract Function?

**Hint:** Not yet. Ask whether sales revenue and refund amounts follow the same rules (currency, applicable price, fees, taxes, historical state, rounding). If they share only the pure summation, you might share a small math helper, while keeping sales and refund policies separate.

### Scenario B — Same behavior, different syntax

Checkout uses a loop and basis points, while preview uses `reduce` and the factor `0.9` to apply the VIP discount. Both screens follow the same current policy.

**Question:** What kind of duplication is this and what evidence is needed?

**Hint:** This is a **Type 4 / semantic duplication** candidate; both share VIP policy knowledge expressed differently. Check the input domain, rounding, side effects, and policy version; write behavioral tests for both flows, then consider a single source of truth in the pricing layer.

### Scenario C — Two equal rates

The platform fee policy and the customer reward policy are both 5%, managed by different teams. A developer proposes `COMMON_PERCENTAGE = 0.05`.

**Question:** Is having the same number enough reason to create a shared constant?

**Hint:** No. Both policies happen to share a current value but have independent reasons to change. A shared constant creates wrong coupling. Keep two separate names or only share a policy-independent percentage calculation.

### Scenario D — Clones generated from a schema

An auto-generated SDK contains many nearly identical serialization functions. A tool flags over 100 clones.

**Question:** Where should changes be made?

**Hint:** Locate the schema, template, and generator version; assess actual cost. If improvements are needed, update the generation source or configuration and verify regeneration and protocol compatibility. Do not manually patch output files that will be overwritten.

### Scenario E — Merging required adding flags

After extracting a shared `calculateFee(mode, isLegacy, isReturn, customerType)`, every policy change in one flow adds another flag and more conditionals. Unit tests must cover all flag combinations.

**Question:** What signals indicate the abstraction was wrong?

**Hint:** Consumers do not actually share one stable responsibility; merging turned duplication into **conditional complexity** and coupling. Separate the independent policies again, keeping only genuinely shared algorithmic parts if any, and verify each contract.

## 11. Checklist when reviewing Duplicated Code

- [ ] Distinguished **text/token/structurally similar** clones from **behaviorally similar** clones.
- [ ] Checked **input domains, outputs, side effects, exceptions, and edge cases** of each snippet.
- [ ] Asked whether both snippets share **the same policy, owner, and reason to change**.
- [ ] Distinguished handwritten code from **generated code, versioned code, and performance-tuned code**.
- [ ] Reviewed PR/bug history for **synchronization cost and missed copy edits**.
- [ ] Added characterization tests for current behavior and independent business-expectation tests.
- [ ] Identified the right **source of truth** for rules that should be shared.
- [ ] Selected the smallest technique addressing the root cause, rather than merely deleting similar lines.
- [ ] Checked whether the new abstraction introduces mode flags, circular dependencies, or ripple changes.
- [ ] Verified post-refactor that behavior and contracts remain intact and change cost decreased.

### Key takeaways

**Syntactic duplication helps locate candidates; semantic duplication helps verify behavior; shared knowledge and a shared reason to change are the strong basis for deciding to share.** Not every pair of similar snippets should be merged, and not every repeated rule is written the same way. Use context, tests, change history, and metrics to identify real risks, then choose a refactoring that protects the right responsibilities and business contracts.
