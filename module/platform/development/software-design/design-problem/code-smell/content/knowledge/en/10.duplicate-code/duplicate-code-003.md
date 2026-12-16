# Detecting Near-Duplicate Variants and Conditions Copied Across Locations

**Duplicate Code** is not limited to two blocks of code matching character-for-character. In real-world systems, a rule is often copied and tweaked slightly: renaming variables, reordering statements, adding an exception branch, changing **>=** to **>**, or expressing the same condition differently. These variants are harder to spot than verbatim copy/paste; they can cause a business change to be updated in one place while being forgotten in another.

The **Duplicate Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module aims to identify signs that degrade maintainability, verify them using context, tests, and metrics, and then select an appropriate refactoring. This lesson focuses on **detecting near-duplicate code** and **conditions copied across multiple locations**. The goal is not how many lines you can delete: first, you must verify whether the snippets represent **the same rule** or merely look similar in form.

## 1. Why is detecting duplicated code harder than finding exact copies?

Consider two places checking eligibility for free shipping:

~~~ts
// On the preview screen:
subtotalVnd >= 500_000 &&
zone === "CITY" &&
!hasHazardousItem;

// At order confirmation:
subtotalVnd > 500_000 &&
zone === "CITY" &&
!hasHazardousItem;
~~~

The two expressions look almost identical, yet they are **not equivalent at the exact 500,000 VND threshold**. If the business requirement states free shipping starts at 500,000 VND and above, order confirmation has a bug; if preview and confirmation intentionally follow different policies, the similarity is only partial. You cannot unilaterally pick one fix before knowing the contract.

A snippet can become a near-duplicate variant through operations such as:

- Renaming variables, reformatting, changing comments, or adjusting parentheses.
- Changing constants, comparison operators, or the order of conditional branches.
- Adding error handling, logging, auditing, or an exception branch to one flow.
- Replacing an **if** statement with a **ternary**, **switch**, logical operators, or a helper function.
- Reordering conditions that yield the same boolean result for pure values, yet may differ in evaluation order and side effects.
- Porting logic to another language, architectural layer, or service.

Therefore, **finding matching strings is a screening step, not proof of shared responsibility**. Conversely, two snippets with different syntax can still express the exact same duplicated business rule.

## 2. Similarity levels and the limits of each detection approach

In research and clone-analysis tools, the following levels are commonly distinguished:

| Similarity group | Characteristics | Example | Detection hint |
| --- | --- | --- | --- |
| **Type 1: nearly verbatim match** | Differs only in whitespace, line breaks, or comments | Two functions sharing the same statements with different formatting | Text matching after formatting normalization |
| **Type 2: different names or literals** | Same structure, but identifiers, types, or specific constants are changed | **calculateRetailTax(amount)** and **calculateWholesaleTax(total)** have similar bodies | Tokenization and controlled identifier/literal normalization |
| **Type 3: similar with inserted, deleted, or modified statements** | One copy evolved from another, adding branches or statements | One flow adds an **isPriority** check or logging | Approximate token/AST matching, reading diffs |
| **Type 4: semantic similarity** | Same computation or behavior, even though syntax may differ greatly | One place uses a loop while another uses **filter()** | Domain understanding, behavioral testing, data-flow analysis |

Clone category names and boundaries can vary across tools or literature. Classification helps choose how to search, yet **does not tell you whether snippets should be merged**.

In particular, **matching outputs on a few inputs do not prove full behavioral equivalence**. Two functions can return the same value while differing in errors, side-effect ordering, transactions, or boundary-input handling.

### 2.1. Syntactic similarity does not necessarily mean business duplication

~~~ts
function retailFee(totalVnd: number): number {
  return totalVnd >= 500_000 ? 0 : 30_000;
}

function wholesaleFee(totalVnd: number): number {
  return totalVnd >= 500_000 ? 0 : 30_000;
}
~~~

Both functions are currently identical, yet if **retail** adjusts with promotional campaigns while **wholesale** follows dealer contracts, the policies can evolve independently. Merging them immediately into a shared function creates coupling between two rules that have the right to change separately.

The question to verify is: **do they share the same specification source, owner, and reason to change, or do they merely happen to have the same values today?**

### 2.2. Different syntax can still duplicate one rule

~~~ts
// Expression A:
const eligibleByConjunction = verified && !blocked;

// Expression B:
const eligibleByNegation = !(blocked || !verified);
~~~

When **verified** and **blocked** are pre-fetched pure booleans, both expressions are logically equivalent by De Morgan's laws. They may both implement the same access rule. However, if the conditions actually invoke functions with side effects or getters that can throw, freely reversing evaluation order is no longer safely equivalent.

## 3. Copied conditions: a hotspot for silent divergence

**Duplicated Conditional** often appears when a business decision is re-expressed across multiple layers:

~~~text
Controller: is the action allowed?
     |
Service: does the policy apply?
     |
Batch job: should this record be processed under that policy?
     |
Event consumer: are state-transition conditions satisfied?
~~~

Not every similarly named check is redundant. **Input validation at the API boundary** and **invariant protection in the domain** can coexist because they serve different purposes. What warrants investigation is **the same business decision being rewritten inconsistently**, forcing every threshold or exception change to be edited in multiple places.

### 3.1. Subtle differences to inspect closely

| Two variants | Practical difference | Question to ask |
| --- | --- | --- |
| **amount >= limit** / **amount > limit** | Differs at the exact threshold | Is the threshold inclusive or exclusive? |
| **a && b** / **a \|\| b** | Differs across many input combinations | Are both conditions required simultaneously, or just one? |
| **!isBlocked** / **isActive** | Not necessarily negations of each other | Are there pending, suspended, or unverified states? |
| **status === "PAID"** / **status !== "UNPAID"** | Differs when more than two statuses exist | What values exist in the status domain? |
| **price \|\| defaultPrice** / **price ?? defaultPrice** | **0** is replaced with **\|\|**, preserved with **??** | Is 0 a valid and meaningful value? |
| **items.length > 0** / **items != null** | One checks non-empty, the other only checks existence | Do null and empty inputs carry the same meaning? |
| **if (a) if (b)** / **if (a && b)** | May match for pure values | Are there **else** branches, getters, side effects, or exceptions? |

In JavaScript/TypeScript, **&&** and **\|\|** short-circuit; the right-hand expression may not be evaluated. Thus, when consolidating conditions, also check **call order**, **errors**, and **side effects** if callers depend on them.

### 3.2. Build a decision table before claiming two conditions are equivalent

Suppose a free-shipping policy has three factors:

- **subtotalVnd >= 500_000**;
- **zone === "CITY"**;
- **hasHazardousItem === false**.

A decision table helps compare the two variants:

| Order subtotal | Zone | Has hazardous item | Free under the assumed spec? |
| ---: | --- | --- | --- |
| 499,999 | CITY | No | No |
| 500,000 | CITY | No | **Yes** |
| 500,001 | CITY | No | Yes |
| 700,000 | REMOTE | No | No |
| 700,000 | CITY | Yes | No |
| 700,000 | REMOTE | Yes | No |

At **500,000 / CITY / no hazardous item**, **>=** yields **true**, whereas **>** yields **false**. A test using only a 700,000 order subtotal cannot detect this discrepancy.

With multiple boolean conditions, build a **truth table** or write tests for each boundary and key interaction. You do not always need to test every possible combination, but you must protect branches that are error-prone and carry business meaning.

## 4. Running example: condition variants across preview and order confirmation

Suppose a system has two functions in different locations: calculating the shipping fee when a user **previews an order**, and recalculating the fee when **confirming the order**. Both are based on a free-shipping policy for orders from 500,000 VND, in CITY, with no hazardous items.

### 4.1. Establish the contract before editing

For this example, the business confirms:

1. **subtotalVnd** is a non-negative safe integer in VND.
2. **zone** is **CITY** or **REMOTE**, and **hasHazardousItem** is a pure boolean.
3. Free shipping applies if and only if **subtotalVnd >= 500_000**, **zone === "CITY"**, and **hasHazardousItem === false**.
4. Standard shipping fee when ineligible is **30,000 VND**.
5. Both functions return an amount in VND without writing data or emitting events.

This is an **assumed example specification**, not a universal industry policy. The two flows should share the condition only if the business team has confirmed they genuinely apply **the same rule**.

### 4.2. Before: two nearly identical snippets with one discrepancy

~~~ts
export type Zone = "CITY" | "REMOTE";

export type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: Zone;
  hasHazardousItem: boolean;
}>;

const STANDARD_SHIPPING_FEE_VND = 30_000;

export function previewShippingFee(request: ShippingRequest): number {
  const free =
    request.subtotalVnd >= 500_000 &&
    request.zone === "CITY" &&
    !request.hasHazardousItem;

  return free ? 0 : STANDARD_SHIPPING_FEE_VND;
}

export function confirmShippingFee(request: ShippingRequest): number {
  const free =
    request.subtotalVnd > 500_000 &&
    request.zone === "CITY" &&
    !request.hasHazardousItem;

  return free ? 0 : STANDARD_SHIPPING_FEE_VND;
}
~~~

The two functions are nearly identical. It is tempting to write **isFreeShippingEligible()** right away and call it from both, yet you must pause and ask: **same policy, or different policies by context?** Choosing **>=** or **>** for the shared condition determines whether one of the two functions changes output.

### 4.3. Expose the discrepancy with tests and the source of truth

At the exact threshold:

~~~ts
const atThreshold: ShippingRequest = {
  subtotalVnd: 500_000,
  zone: "CITY",
  hasHazardousItem: false,
};

previewShippingFee(atThreshold); // 0
confirmShippingFee(atThreshold); // 30000
~~~

Observing only the current code, these are **two different behaviors**; you cannot yet tell which function is wrong. Once the business owner confirms both must grant free shipping **starting at 500,000 VND and above**, the confirmation step has a boundary bug.

**Separate two kinds of changes:**

1. **Bug fix:** change the confirmation condition from **> 500_000** to **>= 500_000**, with a test proving the **new expected** behavior at the threshold. This **changes behavior**, so it is not pure refactoring.
2. **Refactoring:** once both functions implement the same policy, extract the shared expression while preserving the fixed behavior. This change can be verified as behavior-preserving relative to the post-bugfix version.

Without confirmation of a shared policy, keep two conditions and name each policy clearly instead of forcing them together. A clone tool reporting duplication is not enough to make a business decision.

### 4.4. After fixing the bug per spec, extract the shared condition

Full code for the after state:

~~~ts
export type Zone = "CITY" | "REMOTE";

export type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: Zone;
  hasHazardousItem: boolean;
}>;

const STANDARD_SHIPPING_FEE_VND = 30_000;

function isFreeShippingEligible(request: ShippingRequest): boolean {
  return (
    request.subtotalVnd >= 500_000 &&
    request.zone === "CITY" &&
    !request.hasHazardousItem
  );
}

export function previewShippingFee(request: ShippingRequest): number {
  return isFreeShippingEligible(request)
    ? 0
    : STANDARD_SHIPPING_FEE_VND;
}

export function confirmShippingFee(request: ShippingRequest): number {
  return isFreeShippingEligible(request)
    ? 0
    : STANDARD_SHIPPING_FEE_VND;
}
~~~

Now the business condition has **a single point of definition**. Both public functions retain their names, signatures, return types, and fee calculation. If the minimum threshold is later confirmed to rise to 600,000 VND for **both flows**, the team has one place to update the policy and shared tests. That is the design benefit when a single source of truth genuinely exists.

Do not misread this example as claiming "every place using a 500,000 threshold should call a shared helper": free-shipping eligibility is not automatically the same as discount thresholds, refund limits, or account limits.

### 4.5. Tests should describe the contract, not merely equality between two functions

In **Vitest**, the test suite below is built from the specification in Section 4.1. The exact-threshold test will **fail on the original confirmation implementation**, providing evidence for the bug-fix step. After fixing and refactoring, both functions must pass the same suite.

~~~ts
import { describe, expect, it } from "vitest";
import {
  previewShippingFee,
  confirmShippingFee,
  type ShippingRequest,
} from "./shipping";

const cases: Array<{
  name: string;
  input: ShippingRequest;
  expected: number;
}> = [
  {
    name: "below threshold",
    input: {
      subtotalVnd: 499_999,
      zone: "CITY",
      hasHazardousItem: false,
    },
    expected: 30_000,
  },
  {
    name: "at threshold",
    input: {
      subtotalVnd: 500_000,
      zone: "CITY",
      hasHazardousItem: false,
    },
    expected: 0,
  },
  {
    name: "above threshold",
    input: {
      subtotalVnd: 500_001,
      zone: "CITY",
      hasHazardousItem: false,
    },
    expected: 0,
  },
  {
    name: "remote zone",
    input: {
      subtotalVnd: 700_000,
      zone: "REMOTE",
      hasHazardousItem: false,
    },
    expected: 30_000,
  },
  {
    name: "has hazardous item",
    input: {
      subtotalVnd: 700_000,
      zone: "CITY",
      hasHazardousItem: true,
    },
    expected: 30_000,
  },
];

describe.each([
  ["preview", previewShippingFee],
  ["confirm", confirmShippingFee],
] as const)("%s shipping fee", (_label, fee) => {
  it.each(cases)("$name", ({ input, expected }) => {
    expect(fee(input)).toBe(expected);
  });
});
~~~

Do not assert only **previewShippingFee(x) === confirmShippingFee(x)**. If both use the same wrong expression, a comparison test still passes. You need independent expectations from the contract, boundary tests, and cases where each conditional branch alters the outcome.

## 5. Systematically detecting near-duplicate variants

### 5.1. Start from domain concepts and change signals

Read a realistic requirement such as "update the free-shipping threshold." Search for places using the **threshold**, **free flag**, or **eligibility rule**; do not restrict yourself to a function name or single file. Look for semantically equivalent expressions:

- **freeShipping**, **waiveShippingFee**, **shippingEligible**;
- **subtotalVnd**, **cartTotal**, **orderAmount**;
- comparisons against **500_000**, a config constant, or an **isEligible()** method;
- branches setting fee to **0**, adding a deduction line, or skipping the fee-calculation step.

Spotting an identical literal is not enough: the number 500,000 can appear in many independent policies. Identify **which rule is actually being expressed**.

### 5.2. Search for keywords, constants, and similar structural fragments

In a repository with **ripgrep**, *illustrative* search commands might be:

~~~bash
rg -n "freeShipping|waiveShipping|shippingEligible" src
rg -n "500_000|500000" src
rg -n "subtotalVnd|hasHazardousItem|zone" src
rg -n ">=|>" src/shipping
~~~

The last command may return many unrelated hits; it is more useful once you narrow down to a directory. In large projects, combining searches for **literals**, **field names**, **policy names**, **call sites**, and **commit history** works better than hunting for a single text pattern.

**Note:** the commands above are diagnostic examples, not scan results from a specific repository.

### 5.3. Structured comparison instead of eyeballing diffs

For each candidate pair, record:

| Attribute | Snippet A | Snippet B | Meaning of difference |
| --- | --- | --- | --- |
| Data source | Pre-tax subtotal | Pre-tax subtotal | Can share the same monetary quantity |
| Threshold | **>= 500_000** | **> 500_000** | Differs at exact threshold |
| Zone | **CITY** | **CITY** | Overlapping scope |
| Hazardous items | **!hasHazardousItem** | **!hasHazardousItem** | Matching exclusion condition |
| Output | Preview fee | Confirmed fee | Must confirm both flows share the same policy |
| Rule owner | Delivery team | Delivery team (if verified) | Same owner supports consolidation |
| Errors and side effects | Pure, returns number | Pure, returns number | Easier to compare behavior than I/O flows |

If two snippets have identical syntax yet one uses **post-tax subtotal** and the other uses **pre-tax subtotal**, they are not equivalent simply because both write **>= 500_000**. Clarify what data is measured and what each branch means.

### 5.4. Use AST or clone-detection tools as a candidate filter

Code analysis tools can assist by:

1. Normalizing whitespace/comments to detect Type 1.
2. Tokenizing and temporarily abstracting identifiers/literals to find Type 2.
3. Analyzing abstract syntax trees (**AST**) or approximate token sequences to detect Type 3.
4. Comparing data flows, condition patterns, or execution outputs to suggest near-Type 4 cases.

No tool can conclude with certainty from code shape alone that **two business policies are one**. Clone results are a **candidate list** requiring engineers to check specs, callers, tests, and change history. Over-aggressive normalization can sometimes make snippets with different meanings look identical, especially when discarding literal/threshold values or ignoring side effects.

### 5.5. Inspect change history for "harmful duplication"

A practical question is: **when a rule changes, do these locations repeatedly have to be edited together?** For example:

- Multiple shipping-fee updates edited both **preview** and **confirm**.
- Once, only preview was updated, and users later reported that confirmed fees differed from previewed fees.
- The same business test was nearly duplicated across two modules, yet one suite missed a boundary case.

This is evidence suggesting the code duplicates **the same decision**. Still, two files appearing in the same commit do not prove duplicated responsibility: a valid feature change may touch API, service, and UI. Read the **reason** for changes, not just file counts.

## 6. Distinguishing intentional variants from forgotten updates

Not every variant is a bug. There are three main situations:

| Situation | Verification signal | Appropriate decision |
| --- | --- | --- |
| **Same policy, diverged due to copying** | Same requirement/owner; a bug or test shows differing thresholds are wrong | Fix the bug with its own test, then consolidate shared logic if beneficial |
| **Shared core, intentional exceptions** | Core shares the same spec source; exceptions have clear business reasons | Extract the shared core; keep differences in separate policies/strategies if it clarifies ownership |
| **Two independent policies that currently look alike** | Independent owners, applicability conditions, or change schedules | Keep separate; optionally add clearer names and independent tests |

For instance, retail and wholesale both charging 30,000 today **does not automatically mean they should share a single fee function**. If the two price schedules are governed independently, a shared abstraction could cause a retail change to break wholesale.

Conversely, if all channels share the rule "delivery address is within service area" and only differ in surcharges, centralizing the area check into a shared policy may make sense. The key is **identifying which part genuinely shares responsibility**.

## 7. Choosing the right refactoring after diagnosis

| Verified duplication pattern | Techniques to consider | What to preserve |
| --- | --- | --- |
| Two pure calculations sharing the same business rule | **Extract Function** or **Extract Method** | Inputs, outputs, calculation order, and edge cases |
| Same conditional expression appearing in multiple places | **Extract Predicate**, named after the policy | True/false outcomes across the valid domain, evaluation order, and side effects if any |
| One rule copied across multiple layers | Move to the proper **domain policy/service**, use delegation | Public API, dependencies, errors, and invariants |
| Similar snippets with valid differences | Extract shared core; **Strategy** or parameterization only when truly needed | Do not erase consumer-specific rules |
| Same algorithm on data belonging to another object | **Move Method** when responsibility ownership fits | Encapsulation, invariants, coupling, side-effect order |
| Duplication caused by a Long Method or Large Class with many branches | Split responsibilities first, then extract the shared part | Each flow's contract and shared state |

**Name by semantics:** for example, **isFreeShippingEligible** is clearer than **check1**, **commonCondition**, or **sharedBoolean**. Yet a good name cannot compensate for merging two policies that do not share the same meaning.

### 7.1. Do not create a "God Helper" just to eliminate duplication

A helper like:

~~~ts
function checkEligibility(
  amount: number,
  zone: string,
  kind: string,
  isSpecial: boolean,
  isPartner: boolean,
  useLegacyRule: boolean
): boolean {
  // Many branches for unrelated policies.
  return false; // Anti-pattern illustration only, not an implementation.
}
~~~

appears to consolidate many conditions, yet pulls delivery, promotion, and access-control policies into one place. Every time one team updates a rule, they must understand or test unrelated branches. Avoid building a "do-everything function" merely to lower duplication numbers in a tool report.

### 7.2. Do not alter side-effect ordering during extraction

Suppose the original condition is:

~~~ts
if (isAccountActive(accountId) && reserveQuota(accountId)) {
  activateService(accountId);
}
~~~

If replaced with a **cached** predicate or if **reserveQuota** gets called before **isAccountActive**, behavior can change: quota is reserved even for an inactive account. In the pure boolean shipping-fee example, extracting the condition is straightforward; for statements involving I/O, order, errors, and rollback semantics are all within verification scope.

### 7.3. Connections to other code smells

**Duplicate Code** can appear alongside other smells in the module:

- **Long Method:** a long function contains multiple branches with near-identical checks; you may need to split responsibilities before seeing what is truly shared.
- **Large Class:** a large class holds multiple variants of a policy, or multiple classes each re-implement a rule; check responsibility ownership.
- **Feature Envy:** conditional logic in a service repeatedly reads data and invariants belonging to another object; consider moving the method if domain boundaries match.
- **Shotgun Surgery:** every threshold or exception change forces edits in many places; co-change history and missed-update bugs signal a scattered rule worth verifying.

Smells can be related without automatically implying one another. A legitimate change spanning controller, domain, and database may also edit multiple files without necessarily being Shotgun Surgery.

## 8. Safe verification and refactoring workflow

1. **Record the symptoms:** where near-identical expressions live, exact differences, and affected consumers.
2. **Form a hypothesis:** is this one duplicated rule or two rules that merely share syntax? State evidence that could falsify the hypothesis.
3. **Locate the source of truth:** business spec, policy owner, API docs, change history, issues, and tests.
4. **Compare input domains:** **<, =, >** boundaries, nulls, statuses, enums, units, pre-/post-tax figures, and agreed exceptions.
5. **Establish baseline tests:** check both current behavior and required behavior. Clearly distinguish bug-documenting tests from expected-behavior tests.
6. **Separate bug fixes from refactoring:** if a discrepancy must be fixed, change behavior first with its own tests; only then extract the unified part.
7. **Refactor in small steps:** introduce a clearly named function or policy, update appropriate callers, and avoid unplanned public API changes.
8. **Run checks and review:** boundary tests, integration/contract tests where side effects exist, type-checking, diffs, and affected consumers.
9. **Evaluate the payoff:** does the rule now have one definition, are edits easier, and did coupling avoid growing unnecessarily?

Decision diagram:

~~~text
Spot two near-identical blocks/conditions
                 |
                 v
  Verify semantics and callers
                 |
          +------+------+
          |             |
   Different policy  Same policy
          |             |
    Keep separate   Discrepancy?
                    /          \
                  Yes           No
                  |               |
           Separate bug fix  Baseline tests
                  |               |
                  +-------+-------+
                          |
                          v
                  Consider Extract
                          |
                          v
                   Tests + review
~~~

## 9. Using tests and metrics to evaluate decisions

### 9.1. Which tests actually add value?

- **Boundary tests:** just below, at, and just above the threshold; verifying **>=** versus **>**.
- **Decision-table tests:** combined **AND/OR/NOT** conditions, enums, or statuses affecting the outcome.
- **Contract tests:** what callers receive, and which errors and side effects are promised.
- **Characterization tests:** capturing current behavior of legacy code, even before knowing whether it matches requirements.
- **Integration tests:** protecting database, transaction, event, cache, or external-service interactions when conditions are duplicated across layers.
- **Property-based tests** where suitable: checking invariants across many valid values, while still needing an independent spec of expected properties.

**Passing tests do not automatically prove variants are equivalent.** Tests may share the same wrong implementation or miss the exact input distinguishing two conditions. Coverage measures executed lines, not whether conditions were verified with meaningful assertions.

### 9.2. Metrics as aids, not absolute verdicts

| Metric | Question it helps answer | Limitations |
| --- | --- | --- |
| Clone count/clone density | How many duplicated regions did the tool detect? | Prone to false positives; unaware of business boundaries |
| Locations containing the same rule | How many places must change for one policy update? | Must distinguish shared policy from independent policies |
| Change coupling | Are these snippets frequently edited together? | Co-occurring commits do not prove duplicated responsibility |
| Missed-update bugs | Have bugs occurred from updating one copy and forgetting another? | Bug history may be incomplete |
| Cost to modify an equivalent requirement | After refactoring, are there fewer edit points and lower risk? | Must compare changes of comparable difficulty |
| Post-merge coupling/dependencies | Did multiple modules become tied to an ill-fitting shared helper? | Fewer clones at the cost of higher coupling may be a net loss |

**A codebase may intentionally accept a small amount of duplication to keep policies independent.** The goal of refactoring is better clarity, consistency, and changeability—not driving clone percentage to zero.

## 10. Common traps when handling near-duplicates

**Seeing the same threshold and assuming the same policy.** Two rules may share a monetary number yet differ in meaning, ownership, and change schedule.

**Deleting small differences without boundary tests.** Changing **>** to **>=** alters outcomes right at the threshold; if it affects behavior, treat it as a bug fix or requirement change.

**Creating helpers overloaded with flags.** A function taking **isRetail**, **isWholesale**, and **useOldRule** can turn into a Large Class/Long Method in disguise.

**Ignoring evaluation order.** Boolean expressions with identical truth tables for pure values can still differ when one operand causes side effects or exceptions.

**Trusting clone detectors blindly.** Tools help surface candidates, yet cannot identify contracts, invariants, or business reasons to keep two policies apart.

**Collapsing validation across inappropriate boundaries.** Input checks in a controller and invariant guards in the domain can intentionally coexist; they serve different levels of assurance.

**Looking only at unit tests for the new helper.** Verify callers that used the old functions before extraction, especially if logic touches transactions, events, or asynchronous steps.

## 11. Practice scenarios

### Scenario A — Differing by one operator

Two services both check **age >= 18**, except one uses **age > 18**. The team calls it a duplicate and wants to merge immediately.

**Question:** What evidence should be gathered and how should the changes be classified?

**Hint:** Determine whether both services enforce the same age rule, whether age is computed from date of birth or rounded integers, and how exactly age 18 must behave. If they share the same contract, changing **>** to **>=** in one place is a behavior change requiring explicit tests. Only then consider extracting shared logic.

### Scenario B — Same syntax, different policies

**isRetailDiscountEligible** and **isPartnerDiscountEligible** both return **total >= 1_000_000**. However, retail promotions are managed by marketing, while partner incentives are governed by commercial contracts.

**Question:** Should both be placed in a shared **eligibleForDiscount** helper?

**Hint:** Insufficient evidence. Investigate spec sources, change history, boundary conditions, and independent change rights. A shared helper may couple two policies; keeping them separate and independently tested may be better.

### Scenario C — Rewritten condition

One place writes **isVerified && !isSuspended**, while another writes **!(isSuspended || !isVerified)**. Both fields are already-fetched booleans.

**Question:** Can the expressions be treated as equivalent? What else should be checked in real code?

**Hint:** For pure boolean values, the two expressions have identical truth values. Still verify whether they express the same access concept, share the same data domain, avoid side effects in value retrieval, and honor any caller-specific contracts.

### Scenario D — Same rule across three layers

Controller, OrderService, and an event consumer all check whether an order is paid. Controller uses **status === "PAID"**; service uses **status !== "UNPAID"**; consumer uses **isPaid(order)**.

**Question:** Why can't you automatically replace all three with the same expression?

**Hint:** Identify all possible statuses: **PENDING**, **REFUNDED**, **FAILED**, etc. The check **!== "UNPAID"** may accept statuses that do not mean paid. Also check whether each layer guards the same business decision or different contracts. Only after verifying and fixing unintended inconsistencies should you choose where to place one policy source.

### Scenario E — Tool reports 25% duplicated code

A clone report flags 25% duplication between two modules, yet one manages individual customers and the other manages enterprise partners.

**Question:** Should you mandate reducing duplication below 5%?

**Hint:** A single clone-density threshold is insufficient. Check whether the repeated code represents truly shared technical utilities or two independent policies, change frequency, missed-update bugs, and coupling if merged. Act only when maintainability benefits are justified.

## 12. Reviewer diagnostic sheet

When encountering two near-identical code blocks in a pull request or code review, jot down:

~~~text
Location A / Location B:
Similarities (structure, conditions, data, results):
Specific differences (operators, thresholds, branches, side effects):

Hypothesis H1 - same duplicated rule:
Hypothesis H2 - two independent policies or intentional exceptions:
Specification / policy owner:
Affected callers and contracts:

Inputs distinguishing the two variants:
Boundary / integration tests to run:
Evidence from change and bug history:

Decision (keep separate / fix bug / extract shared part):
Behavior to preserve during refactoring:
Metrics or signals to evaluate post-change benefit:
~~~

If there is no answer yet to "do the two snippets share the same semantics?", the right outcome of the investigation may be **insufficient evidence to merge**. Do not build an abstraction first and search for a justification afterward.

## Key takeaways

- **Duplicate Code includes near-duplicate variants**, not only verbatim copy/paste. Tiny differences like **>** vs. **>=**, **&&** vs. **||**, and **||** vs. **??** can change behavior significantly.
- **Syntactically similar conditions do not necessarily share a policy**; examine spec sources, owners, input domains, callers, and change history.
- **Detection is candidate generation.** Text search, AST/token matching, commit history, decision tables, and tests complement each other; no clone metric replaces domain understanding.
- **Separate bug fixes from refactoring.** Fixing a wrong branch to match the expected contract is a behavior change; extracting shared logic afterward is the behavior-preserving restructuring step.
- **Extract only what truly shares responsibility**, name it by intent, and protect boundary conditions, evaluation order, errors, side effects, and caller APIs.
