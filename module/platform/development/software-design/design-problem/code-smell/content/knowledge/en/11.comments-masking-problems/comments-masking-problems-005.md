# Turning Rule Descriptions into Data Structures or Tests When Appropriate

## Lesson Objectives

In the **Comments Masking Problems** chapter, a notable signal is a long comment explaining **what the code has to do**, while the code itself fails to clearly express the rules, priority order, or edge cases. The comment may temporarily help readers understand hard-to-maintain code; at the same time, because comments are not executed, they can gradually **drift away from actual behavior** after edits.

This lesson focuses on the skill of **turning rule descriptions into data structures or tests when appropriate**. For example, replacing a hard-to-follow chain of conditions with a meaningful **decision table**, encoding valid states into **data types**, and using **tests** to lock down business boundaries. This is a diagnostic direction in identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**: verify context, behavior, metrics, and evidence before choosing a refactoring, rather than mechanically deleting comments or extracting every condition.

After this lesson, you can:

- Distinguish comments recording **reasons, context, and external constraints** from comments **narrating logic that can be expressed via code/tests**.
- Identify rules hidden inside comments: thresholds, priority order, states, exceptions, and effective milestones.
- Choose an appropriate representation: clearly named function, decision table, enum/union, value object, policy, state machine, or tests.
- Write tests for **edge cases, priority ordering, error scenarios, and integration contracts** before refactoring.
- Keep genuinely valuable comments, especially the **why** and sources of business decisions.
- Weigh the benefits and costs of turning a prose description into an abstraction, avoiding creating an unnecessarily complex configuration system.

## 1. What Are Comments Masking Problems?

Look at this snippet:

```ts
// Charge a fee only if the student cancels voluntarily.
// If canceled 48 hours or more before start time, no fee.
// If between 24 and under 48 hours remain, charge 10%.
// If under 24 hours remain, charge 30%.
// If the provider cancels the course, no fee is charged.
function cancellationFee(
  paidAmountVnd: number,
  hoursBeforeStart: number,
  canceledByProvider: boolean
): number {
  if (canceledByProvider) return 0;
  if (hoursBeforeStart >= 48) return 0;
  if (hoursBeforeStart >= 24) {
    return Math.round(paidAmountVnd * 0.10);
  }
  return Math.round(paidAmountVnd * 0.30);
}
```

The comment above is not useless: it helps newcomers understand the policy. Yet almost **the entire rule sits in prose**, while the code is a sequence of constants and conditional branches. When the 48-hour mark changes to 72 hours, a developer may update the code and forget the comment, or update the comment without updating every execution path sharing the policy.

**What warrants investigation is not the mere existence of a comment, but the clarity and verifiability of the rule in the program.**

A comment may be masking a problem when:

- It has to **re-explain** a long or poorly named piece of code.
- It lists business cases that **lack corresponding tests**.
- It describes "allowed/disallowed" while code uses boolean flags and magic numbers that are hard to check.
- It states a priority order or exception **not evident in the conditional structure**.
- It asserts behavior "is always true" without any mechanism enforcing invariants.
- It **no longer matches** the implementation after subsequent edits.

Conversely, a comment stating "this policy follows contract version 2026-11, approved by the business team" can be essential, because code and tests **cannot on their own explain why the organization chose those thresholds**.

## 2. Classify Comments Before Deciding How to Handle Them

Do not apply the slogan "good code needs no comments" as an absolute rule. Comments serve different roles.

| Comment type | Example | Appropriate handling |
| --- | --- | --- |
| **Syntax narration** | "Increment `count` by 1" above `count++` | Usually removable if it adds no meaning |
| **Rule description** | "GOLD gets free shipping on orders from 100,000 VND" | Check whether it should be expressed via names, policy, decision table, and tests |
| **Rationale explanation** | "Keep old format because partner still reads schema V1" | Usually keep, adding source/version if available |
| **External constraint** | "Already-invoiced amounts must not be recalculated automatically" | Preserve context while protecting via tests/contracts |
| **Technical warning** | "Do not reorder because gateway performs asynchronous retries" | Do not delete hastily; verify and encode invariant in design/tests when possible |
| **Speculative TODO** | "TODO: probably need to handle concurrent cancellations" | Turn into an owned question and verification task, not treated as established fact |
| **API documentation** | Meaning of inputs, errors, currency units, compatibility | Keep where clients need to know, cross-checked against tests and types |

A good comment usually explains **what cannot be inferred merely by reading code**, such as historical reasons, policy priorities, external system limitations, or design trade-offs.

A comment worth reviewing usually tries to substitute for **vague variable names**, **magic numbers**, or **obscure conditions**.

## 3. Choose Representation Based on the Nature of the Rule

Not every sentence in a comment should become a table or class. Ask: **what kind of rule is being described?**

| Rule in comment | Potentially suitable representation | What to verify |
| --- | --- | --- |
| A simple condition | Named predicate function, e.g. `isEligibleForFreeShipping` | Semantics, data source, side effects |
| Multiple threshold intervals | Decision table or policy data | Inclusive/exclusive boundaries, priority order |
| Multiple states and transitions | Enum/union or state machine | Valid transitions, concurrent states |
| A set of values valid only together | Value object or type with invariants | Validation, construction time, errors |
| Multiple variants by segment/version | Policy object or strategy | Which variants genuinely change independently |
| Behavior required to stay intact across refactoring | Characterization/contract test | Is current behavior right per business rules? |
| Why a rule exists | Short comment with source, ADR, or business spec | Source still in effect, authoritative owner |
| Interaction with DB, events, gateways | Integration tests and I/O contracts | Retries, transactions, concurrency, partial failures |

**Tests describe observable results**; **data structures describe choices and constraints**; **comments explain context/intent hard to encode**. These three forms usually **complement** rather than exclude each other.

## 4. Re-reading the Example: Turning Comments into Verification Questions

Before modifying the cancellation fee function, document the expected contract and unknowns. For this example, assume:

- Fees are calculated on the **paid amount, in integer VND**.
- Cancellation by the **course provider**: fee is 0, regardless of timing.
- Cancellation by the **student**: 48 hours or more before class start → 0%; from 24 to under 48 hours → 10%; from 0 to under 24 hours → 30%.
- `hoursBeforeStart` is non-negative and finite. **Canceling after start time is outside this function's scope**.
- `paidAmountVnd` is a non-negative safe integer; the illustrative domain caps at 1 billion VND.
- Percentages use `Math.round` rounding confirmed by business.

These assumptions must be tailored to a real system; the comment alone is not enough to prove them right.

### Questions Unanswered in the Original Code

1. Does canceling at **exactly 24 hours** fall into 10% or 30%? Code uses `>= 24`, so currently 10%.
2. Is canceling at **exactly 48 hours** free? Code uses `>= 48`, so currently yes.
3. Does `hoursBeforeStart < 0` mean canceling after the session started, or invalid data? Current code charges 30% without business confirmation.
4. Is "paid amount" total collected cash, pre-discount course price, or remaining refundable balance? A contract must define this.
5. Are there multiple places computing the same policy: API, jobs, support tools, refund processors?
6. Does the policy vary by **enrollment date** or **cancellation date**? Must historical invoices be preserved?
7. If two cancellation requests arrive concurrently, does the fee calculator tie into a duplicate-processing prevention invariant?

Questions about **state, versioning, concurrency, and payments** are not solved by turning `if` statements into an array. Limit refactoring to parts backed by sufficient evidence and call out items blocking business changes.

## 5. Step 1: Separate Pure Decisions and Describe Inputs Clearly

If the business requirement actually matches the description above, we can name the inputs and cancellation cause types.

```ts
type CancellationCause = "STUDENT" | "PROVIDER";

type CancellationFeeInput = Readonly<{
  paidAmountVnd: number;
  hoursBeforeStart: number;
  cause: CancellationCause;
}>;

type CancellationTier = Readonly<{
  minHoursBeforeStart: number;
  rateBasisPoints: number;
}>;
```

Initial benefits:

- `CancellationCause` directly expresses the two cause types; call sites do not need to remember what `true` or `false` means.
- `paidAmountVnd` carries the currency unit in its name.
- `minHoursBeforeStart` expresses an **inclusive** lower bound (`>=`).
- `rateBasisPoints` expresses rates in **basis points**, e.g. 1,000 basis points = 10%, reducing confusion between 0.10 and 10.
- `CancellationTier` shows that a **threshold + rate** pair is a single unit of decision.

Switching from a boolean to a union and object can affect callers. In a pure refactoring, check all call sites and keep mapping from the legacy contract. If external inputs can send invalid values, TypeScript **does not replace runtime validation**.

## 6. Step 2: Represent the Decision Table as Data

When there are multiple clear thresholds sharing one calculation formula, a **decision table** helps separate *policy data* from *selection mechanism*.

### 6.1. Business Table

| Cancellation cause | Hours before start | Fee |
| --- | --- | --- |
| Provider | Any valid value | 0% |
| Student | `hoursBeforeStart >= 48` | 0% |
| Student | `24 <= hoursBeforeStart < 48` | 10% |
| Student | `0 <= hoursBeforeStart < 24` | 30% |

**Priority order matters:** the "provider" branch overrides time-based fee tiers. The table must make that explicit so readers do not infer a single uniform policy for every cause.

### 6.2. Policy Structure

```ts
type CancellationCause = "STUDENT" | "PROVIDER";

type CancellationFeeInput = Readonly<{
  paidAmountVnd: number;
  hoursBeforeStart: number;
  cause: CancellationCause;
}>;

type CancellationTier = Readonly<{
  minHoursBeforeStart: number;
  rateBasisPoints: number;
}>;

// List ordered by descending threshold.
// Provider cancellation rule is handled separately.
const STUDENT_CANCELLATION_TIERS: readonly CancellationTier[] = [
  { minHoursBeforeStart: 48, rateBasisPoints: 0 },
  { minHoursBeforeStart: 24, rateBasisPoints: 1_000 },
  { minHoursBeforeStart: 0, rateBasisPoints: 3_000 }
];

function calculateCancellationFeeVnd(
  input: CancellationFeeInput
): number {
  if (
    !Number.isSafeInteger(input.paidAmountVnd)
    || input.paidAmountVnd < 0
    || input.paidAmountVnd > 1_000_000_000
  ) {
    throw new Error("INVALID_PAID_AMOUNT");
  }

  if (
    !Number.isFinite(input.hoursBeforeStart)
    || input.hoursBeforeStart < 0
  ) {
    throw new Error("INVALID_CANCELLATION_TIME");
  }

  if (input.cause !== "STUDENT" && input.cause !== "PROVIDER") {
    throw new Error("INVALID_CANCELLATION_CAUSE");
  }

  if (input.cause === "PROVIDER") {
    return 0;
  }

  const tier = STUDENT_CANCELLATION_TIERS.find(
    item => input.hoursBeforeStart >= item.minHoursBeforeStart
  );
  if (!tier) {
    throw new Error("INVALID_CANCELLATION_POLICY");
  }

  return Math.round(
    input.paidAmountVnd * tier.rateBasisPoints / 10_000
  );
}
```

This **illustrates separating rule data**, not a validated production config. Amount caps and validation may **differ from old behavior** if the system previously accepted invalid inputs. When refactoring solely to clarify code, **separate adding validation into an intentional change** with its own contract and tests; do not sneak it into the same commit just because it "looks right".

### 6.3. What Makes a Data Table Useful

- Thresholds and rates read like a **policy**, instead of being inferred from an `if` chain.
- A new case can be added as a **row** if it follows the same selection mechanism.
- You can verify **completeness**, **no invalid overlaps**, and **threshold ordering**.
- Tests can be derived directly from the table rows.

Still, a table does not protect the contract on its own. If someone reorders the tiers to `24 → 48 → 0` and picks the first match, the 48-hour case gets caught at threshold 24 and wrongly charged 10%. **Tests or validation for the decision table itself are required.**

### 6.4. When Not to Replace Every Condition with Data

If each branch has **different side effects**, needs separate transactions, or involves complex conditions that cannot be clearly expressed in one uniform structure, forcing everything into a generic table can make code harder to understand.

For example, "if charge times out, reconcile via gateway; if DB fails, retry or compensate" is not a simple fee-tier list. There, an explicit workflow and integration tests are needed rather than a custom table full of hidden callbacks.

## 7. Step 3: Turn Promises in Comments into Tests

A comment saying "free at exactly 48 hours" is a **statement of intent**. Tests can verify the code actually fulfills it.

### 7.1. Boundary Case Set

With `paidAmountVnd = 100_000`, illustrative results:

| Cause | `hoursBeforeStart` | Expected result |
| --- | ---: | ---: |
| STUDENT | 49 | 0 VND |
| STUDENT | **48** | 0 VND |
| STUDENT | 47.99 | 10,000 VND |
| STUDENT | **24** | 10,000 VND |
| STUDENT | 23.99 | 30,000 VND |
| STUDENT | 0 | 30,000 VND |
| PROVIDER | 0 | 0 VND |
| PROVIDER | 24 | 0 VND |
| PROVIDER | 48 | 0 VND |

Choosing **exact thresholds**, **just below**, and **just above** catches `>`/`>=` bugs or priority order errors. Using 47.99 hours in the table is illustrative decimal hours, not implying a real system measures time with floats instead of timestamps.

### 7.2. Jest/Vitest-Style Example Tests

```ts
// Illustrative code; add imports/test runner per project.
const caseTable = [
  { hours: 49, cause: "STUDENT", expected: 0 },
  { hours: 48, cause: "STUDENT", expected: 0 },
  { hours: 47.99, cause: "STUDENT", expected: 10_000 },
  { hours: 24, cause: "STUDENT", expected: 10_000 },
  { hours: 23.99, cause: "STUDENT", expected: 30_000 },
  { hours: 0, cause: "STUDENT", expected: 30_000 },
  { hours: 0, cause: "PROVIDER", expected: 0 },
  { hours: 24, cause: "PROVIDER", expected: 0 }
] as const;

for (const entry of caseTable) {
  const actual = calculateCancellationFeeVnd({
    paidAmountVnd: 100_000,
    hoursBeforeStart: entry.hours,
    cause: entry.cause
  });
  expect(actual).toBe(entry.expected);
}
```

This test expresses **reviewable business expectations**. It does not necessarily replace policy tables in documentation: one table configures/checks the rule; the test-case table catches wrong code execution.

### 7.3. Invalid Input Tests

```ts
expect(() => calculateCancellationFeeVnd({
  paidAmountVnd: -1,
  hoursBeforeStart: 30,
  cause: "STUDENT"
})).toThrow("INVALID_PAID_AMOUNT");

expect(() => calculateCancellationFeeVnd({
  paidAmountVnd: 100_000,
  hoursBeforeStart: -0.1,
  cause: "STUDENT"
})).toThrow("INVALID_CANCELLATION_TIME");
```

Do not treat these errors as standard requirements unless the contract is finalized. Validation tests are only valid when **rejecting those inputs is desired behavior**, not guessed from an example.

### 7.4. Property Tests and Table Completeness Tests

Beyond specific examples, you can check properties:

- For the same paid amount and cause STUDENT, as hours before start **increase** across tiers, the fee **never increases** under the example table.
- The fee is always between **0 and paid amount** for valid inputs.
- Every `hoursBeforeStart >= 0` matches at least one tier.
- Thresholds in the table are sorted **strictly descending**, without duplicates; the final tier starts at 0.
- Basis-point rates are integers from 0 to 10,000.

Example policy structure validation:

```ts
function validateStudentTiers(
  tiers: readonly CancellationTier[]
): void {
  if (tiers.length === 0) {
    throw new Error("EMPTY_POLICY");
  }

  for (let i = 0; i < tiers.length; i++) {
    const tier = tiers[i];
    if (
      !Number.isFinite(tier.minHoursBeforeStart)
      || tier.minHoursBeforeStart < 0
      || !Number.isInteger(tier.rateBasisPoints)
      || tier.rateBasisPoints < 0
      || tier.rateBasisPoints > 10_000
    ) {
      throw new Error("INVALID_POLICY_TIER");
    }
    if (
      i > 0
      && tiers[i - 1].minHoursBeforeStart
         <= tier.minHoursBeforeStart
    ) {
      throw new Error("INVALID_POLICY_ORDER");
    }
  }

  if (tiers[tiers.length - 1].minHoursBeforeStart !== 0) {
    throw new Error("INCOMPLETE_POLICY");
  }
}
```

This mechanism can run at policy initialization or in the test suite depending on how configuration is managed. It cannot know by itself whether 10% or 30% is **business-correct**; it only knows the data has valid structure under the programmed invariants.

## 8. Which Comments Should Still Stay After Having Tables and Tests?

After expressing rules via code/tests, you do not have to delete every comment.

A valuable comment might read:

```ts
// Student course cancellation policy: version V1.
// Source: approved business specification (record real doc/ID in project).
// Do not use the current policy to automatically recalculate previously locked fees.
const STUDENT_CANCELLATION_TIERS: readonly CancellationTier[] = [
  { minHoursBeforeStart: 48, rateBasisPoints: 0 },
  { minHoursBeforeStart: 24, rateBasisPoints: 1_000 },
  { minHoursBeforeStart: 0, rateBasisPoints: 3_000 }
];
```

Because this is a fictional example, the "source" line only shows **where to put the real reference**, without pretending a verified document exists.

This comment adds what **cannot be inferred from three data rows**: why the policy exists, who approved it, and limits on applying it to historical data. If the project has an ADR, issue, or contract doc, use a verifiable link or version ID.

### When a Comment Is Better Than an Abstraction

- A rule has only one tiny exception, hard to express in a new structure yet easy to explain in one sentence.
- The code's existence stems from a **historical bug, compatibility constraint, or external API limit**.
- Creating a data-driven framework would increase **classes, configs, and dynamic branches** without reducing real difficulty.
- An important unknown is awaiting confirmation: record the **hypothesis and verification condition**, rather than "implementing" guesswork as policy.

**A "why" comment cannot be completely replaced by a "what it outputs" test.** Prefer both when the business contract has significant impact.

## 9. Choosing Where to Put the Rule: Function, Value Object, or Policy?

A clear rule does not automatically require a class. Representation levels include:

| Level | Solution | When useful | Risk |
| --- | --- | --- | --- |
| **Clear condition name** | `isProviderCancellation(cause)` | Very small, fixed rule | Creating too many one-line functions hurts traceability |
| **Pure function** | `calculateCancellationFeeVnd(input)` | Calculations with a simple contract | Hard to manage multiple versions if expanded |
| **Decision table** | Tier array and tier-selection function | Multiple thresholds sharing one formula | Wrong order or misconfiguration causes bugs |
| **Value object** | `CancellationWindow`, `Money` | Invariants needed consistently in many places | Unnecessary modeling if data is simple |
| **Policy object/strategy** | Versioned `CancellationFeePolicy` | Clear policy variants needing safe swapping | Easy to overengineer if only one stable policy exists |
| **State machine/workflow** | Cancel, refund, notify states | Multiple steps and state transitions/side effects | Overkill just to calculate a few percentages |

Do not confuse a **pure fee table** with a **cancellation and refund workflow**. A nicely named function can still be called twice on retry, write wrong state, or emit duplicate messages if the system lacks idempotency. Those issues require workflow analysis and corresponding integration tests.

## 10. Do Not Let Data Structures Become an Oversized "Configuration Language"

An overreaction is turning every `if` into generic configuration:

```ts
const rules = [
  {
    predicate: "cause == STUDENT && hours < 24",
    expression: "paidAmount * 0.30",
    priority: 90
  }
];
```

This example only illustrates a **high-risk configuration pattern**, not recommended syntax to implement. Having to write an expression parser, syntax-error handling, typing, precedence, sandboxing, and access policies can incur **higher maintenance cost than the original conditional chain**.

Prefer representing **the exact kind of variation needed**: for fee thresholds, a `minHoursBeforeStart` – `rateBasisPoints` table suffices; for very different rules, keep specialized, tested functions.

A good design for a project with frequently changing campaigns may not fit a module with three fixed thresholds.

## 11. Historical Contracts and Policy Versioning: What Comments Must Not Obscure

If cancellation fee rates change over time, do not silently overwrite the V1 array with new values and recalculate all past transactions. Determine the **policy decision timestamp**:

- Course booking time?
- Time the student submits the cancellation request?
- Class start date?
- Payment time or provider confirmation time?

These questions must be answered by the business. Depending on system design, you can then choose one of these approaches:

1. Store the applied **policy version** alongside the transaction.
2. Store the **locked-in fee amount** for reconciliation, rather than recalculating with the current version.
3. Separate `CancellationPolicyV1` and `CancellationPolicyV2` if the algorithm changes substantially.
4. Use a table with **effective dates** if version selection rules are clear and stable.

Example contract statement:

```text
Each cancellation fee record must capture:
- cancellation request identifier,
- base amount,
- applied policy version,
- finalized fee amount,
- policy decision timestamp (per business contract).
```

This is a **suggestion for data to evaluate**, not a mandatory schema. If a schema already exists, do not add fields or change payloads inside a refactoring aimed at improving comments without a compatibility plan.

## 12. Connections to Other Code Smells

**Comments Masking Problems** often intersects with several signals:

| Related smell | What might the comment be hiding? | How to verify |
| --- | --- | --- |
| **Long Method** | Sections "step 1", "step 2", "error handling" in a long function | Separate workflow and algorithms; protect side-effect ordering |
| **Large Class** | Comments dividing regions "pricing", "notification", "persistence" in one class | Verify responsibilities, field-method clusters, and reasons to change |
| **Duplicate Code** | Same rule description in two places, yet code has diverged | Compare contracts and cross-path tests; avoid merging different-meaning policies |
| **Feature Envy** | Comments explaining multiple fields of another object to decide | Check data ownership and invariants before Move Method |
| **Shotgun Surgery** | Comments reminding "when changing threshold, update 4 other places" | Map usage sites; consider a shared policy or contract tests |
| **Long Parameter List/Data Clumps** | Comments decoding pairs of values traveling together | Create named parameter/value objects when they share meaning |

For instance, a comment saying "remember to also update job A and API B" is **evidence of scattered-change risk**, not a long-term solution. Yet if two places differ due to contract versions, do not force a merge just to delete the warning; clearly state what changes together and what stays independent.

## 13. Choosing the Right Verification Level: Not Just Unit Tests

| Goal | Evidence/test type |
| --- | --- |
| Fee expression per tier | **Unit test** via boundary-case table |
| Valid ordering and tier levels in policy | **Policy validation test** |
| Behavior unchanged during extraction | **Characterization test** before/after, checked against right spec |
| Cancellation API returns errors and fees per contract | **Contract/API test** |
| Other places sharing the rule | **Differential test** if same policy; intentional difference test if distinct |
| Repeated cancellation/retry/concurrency does not overcharge/over-refund | **Integration/concurrency test** at side-effect layer |
| V1 policy not recalculated into V2 | **Historical/version regression test** |
| Comment points to valid business basis | **Code review and documentation verification**, not just automated tests |

**Test coverage is only a supporting metric.** A function with 100% line coverage can still lack tests at exactly 24 and 48 hours, or test the fee number without testing the actual amount recorded at the payment gateway.

### Signs of Real Improvement

- Reviewers can see **the rule and priority order** without decoding a long conditional chain.
- Changing a milestone/threshold affects **boundary tests**, rather than causing silent drift.
- Remaining comments focus on **sources, reasons, limits, and trade-offs**, instead of repeating statements.
- When adding a valid tier, where to edit and where to update tests are **clearly identified**.
- Callers or consumers do not experience unintended changes in errors, amounts, state, or payloads.
- The number of new abstractions is **proportional to actual business complexity**.

Do not declare a refactoring successful merely by **reducing comment lines** or adding a `RuleEngine` class.

## 14. Process for Handling a Long Comment in Code Review

```mermaid
flowchart TD
    A["See a comment describing a rule"] --> B["Determine if it is 'why' or 'what code does'"]
    B --> C["Write down rules, priority order, exceptions"]
    C --> D["Verify against business contract and current behavior"]
    D --> E{"Are rules clear and verifiable?"}
    E -- "Not yet" --> F["Note hypotheses, sources to ask, scope limits"]
    F --> D
    E -- "Yes" --> G["Choose function name, data table, type, or keep comment"]
    G --> H["Add boundary and contract tests"]
    H --> I["Refactor incrementally, preserving appropriate behavior"]
    I --> J["Keep rationale comments and cross-check results"]
```

You can follow a practical sequence:

1. **Read comment and code side by side.** Pinpoint which sentence in the comment executes on which line; spot sentences without evidence.
2. **Classify prose.** What is a condition, threshold, state, or exception; what is a reason or external limit?
3. **Determine the contract.** Comments, code, and business docs may conflict. Do not pick one source as truth before verifying.
4. **Build a case table.** List input combinations, priority order, and boundary points.
5. **Lock behavior to preserve.** Create characterization/contract tests, separating legacy behavior from desired business behavior.
6. **Pick the smallest abstraction.** A named predicate, tier table, union type, or single policy; do not build a framework without need.
7. **Change pure parts first.** Separate calculation from side effects for easier testing; do not arbitrarily alter transactions, retries, or notifications.
8. **Run tests and diff behavior.** Errors, money, time boundaries, and callers must match the change goal.
9. **Edit comments.** Remove redundant syntax narration; keep important sources and design rationale, updating version IDs.
10. **Document open risks.** If historical policy or external consumers remain unclear, do not mark as verified.

### Pull Request Note Template

```text
Observed issue:
  Comments describe multiple thresholds; code uses magic numbers and hard-to-read branches.

Confirmed rule:
  [Source, version, effective milestone, owner]

Chosen representation:
  [Predicate / decision table / state machine / type / keep comment]

Intentional behavior change:
  [None, if pure refactor; or describe clearly if any]

Protecting tests:
  [Boundary points, priority order, errors, callers/consumers]

Comments kept:
  [Reasons, source docs, integration constraints]

Unknowns:
  [Scope, evidence needed, follow-up owner]
```

## 15. Practice Exercise

A course-selling system has the following snippet:

```ts
// Voucher rules:
// - If code is WELCOME and customer's first purchase, 20% off.
// - If code is STUDENT, 10% off.
// - Orders under 100,000 get no discount.
// - Discounted total must not be negative.
// - Vouchers cannot be stacked.
function discount(
  subtotalVnd: number,
  voucher: string,
  isFirstPurchase: boolean
): number {
  if (subtotalVnd < 100_000) return 0;
  if (voucher === "WELCOME" && isFirstPurchase) {
    return Math.round(subtotalVnd * 0.2);
  }
  if (voucher === "STUDENT") {
    return Math.round(subtotalVnd * 0.1);
  }
  return 0;
}
```

Perform the following:

1. **Classify the comments:** which sentences are rules expressible in code/tests; which need clarification?
2. **Find unprotected comment claims:** is "discounted total must not be negative" checked for negative inputs, NaN, or out-of-range numbers?
3. **Build a decision table:** across `subtotalVnd`, voucher type, and `isFirstPurchase`. Explicitly mark the **exact 100,000 VND threshold**.
4. **Propose function names, data types, and a policy table** if the number of vouchers may grow. If the product has only two fixed vouchers, why might a clearly named pure function suffice?
5. **Write at least five test cases:** below threshold, at threshold, WELCOME first purchase, WELCOME not first purchase, STUDENT, and invalid input (if contract confirms rejection).
6. **Point out comments worth keeping:** such as why stacking is disallowed, effective dates, and policy source, if confirmed by business.
7. **Name one thing not to fix in the same refactoring:** if adding multi-tier coupon stacking is a new business requirement, keep it separate from structural changes.

### Reference Hints

- For subtotal **99,999 VND**, any voucher discounts **0** under current code.
- For subtotal **100,000 VND**, WELCOME + first purchase discounts **20,000 VND**; STUDENT discounts **10,000 VND**.
- WELCOME when **not** first purchase returns **0** under current code; do not assume it falls back to STUDENT.
- Non-stacking is partially shown by picking **one branch**; however, the code does not accept multiple vouchers, so the prose may be broader than actual behavior. Confirm the input contract.
- The claim "discounted total must not be negative" may need an explicit test/invariant. Changing how invalid inputs are handled or clamping discounts is a **behavior change**, not to be slipped into a refactor.
- If vouchers will expand, a policy keyed by voucher type can manage rates and conditions; yet preserve **priority order, minimum spend, and rounding rules**.
- A comment noting origin/intent "policy applies only to new orders from date X" stays useful; test version or applicability timing at the right layer.

## 16. Takeaways

**Comments are not the enemy of clean code.** Problems arise when comments have to carry most of the **behavioral rules**, while names, data structures, and tests do not help readers verify those rules. The longer a comment is and the closer it resembles line-by-line narration, the greater the risk of going stale must be weighed.

When recognizing **Comments Masking Problems**, ask: **"Which part of this description can become a named contract, structured data, or a pass/fail test? Which part is rationale that must remain in prose?"**

A sound approach is usually **keeping sources and reasons in comments, expressing rules with appropriate structures, and protecting behavior with tests**. Refactor only when it makes code easier to understand, reduces change risk, and neither breaks contracts nor introduces unnecessary complexity.
