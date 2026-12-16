# Evaluating Comments After Refactoring Instead of Deleting by Mechanical Rules

> **Chapter:** Comments Masking Problems  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, and other code smells using context, tests, and metrics before choosing a refactoring.

A comment can help future readers understand **why** a system must do something unusual; it can also be masking vague function names, overly long methods, hard-to-read conditions, or duplicated rules. After **Rename Method**, **Extract Method**, **Move Method**, or **Extract Class**, some comments become redundant, some must move alongside the policy, and some risk becoming false.

Therefore, the goal is neither "clean code has no comments" nor "keep every comment to be safe". The goal is to **re-evaluate each comment after refactoring**, cross-checking against behavior, business rationale, and real technical constraints. Delete only when information is already clearly expressed elsewhere or no longer holds value; keep or update when it carries vital knowledge not yet expressed.

After this lesson, you can:

- Distinguish comments that merely repeat code, comments replaceable by names/types/tests, and comments explaining decisions worth preserving.
- Recognize the connection between "section-dividing" comments and code smells like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery.
- Apply the decision **keep – edit – move – turn into code/tests – delete** to each comment after refactoring.
- Verify behavior before and after using characterization tests, threshold tests, error cases, and side effects.
- Preserve explanations of historical policies, execution ordering, API compatibility, workarounds, safety, or difficult algorithms.
- Review a refactoring PR without accidentally deleting knowledge or leaving outdated comments behind.

## 1. What Are "Comments Masking Problems"?

A comment can be a **symptom of obscure code** when the author must write lengthy prose explaining what names and structure should already have conveyed.

```ts
// Validate order.
if (!order.id || order.lines.length === 0 || order.totalCents < 0) {
  throw new Error("Invalid order");
}
```

The comment `// Validate order` merely repeats the `if` block. If this snippet is duplicated in multiple places or sits inside a Long Method, a clearer name can do its job:

```ts
function ensureOrderCanBeSubmitted(order: Order): void {
  if (!order.id || order.lines.length === 0 || order.totalCents < 0) {
    throw new Error("Invalid order");
  }
}
```

After refactoring, callers simply invoke `ensureOrderCanBeSubmitted(order)`; the "validate order" comment becomes redundant. Yet if the business has a non-obvious exception—such as "zero-amount orders are still valid when paid with points"—that fact must be expressed through logic, tests, or a rationale comment, never deleted just to lower comment counts.

**Not every comment is a smell.** Comments about why a time threshold exists, algorithm invariants, legacy version contracts, security restrictions, or transaction constraints can be vital to maintainability. What needs fixing is **mismatch among comments, names, structure, and business truth**.

## 2. Classify Comments Before Making a Decision

| Type | Example | Review direction |
| --- | --- | --- |
| **Syntax description** | `// increment counter` above `count++` | Usually delete once code is clear |
| **Dividing Long Method regions** | `// validate`, `// calculate`, `// save` | Consider Extract Method, then re-evaluate comments |
| **Unclear naming/intent** | `// send confirmation email` above `process(a, b)` | Rename Method, separate responsibilities if needed |
| **Policy rationale** | "Orders placed before milestone X keep old price when re-quoted" | Keep or update near the rule owner |
| **Ordering constraint** | "Consumers read committed data, so publish event after commit" | Keep if accurate, add appropriate tests/contracts |
| **Verified workaround** | Reason for avoiding specific dependency version behavior | Keep scope, removal criteria, and real source if any |
| **Difficult algorithm** | Loop invariants, boundary proofs, performance optimization | Keep/clarify when function name alone is insufficient |
| **API contract** | Units in cents, meaning of `null`, errors, versions | Update at API/contract documentation |
| **TODO/FIXME** | Pending work, reason, resolution criteria | Verify still valid and move to right place |
| **Outdated comment** | Says "read-only" while function writes to DB | Fix or delete after finding truth |
| **Commented-out code** | Many old lines kept behind `//` | Usually delete if only for history; consider tests/migration docs |
| **Directive/license/generated marker** | Lint directives, licenses, code-generation markers | Do not delete mechanically; check tool/legal requirements |

A practical guideline is **let code clearly state what it does; let comments add what is hard to infer from code**. This is not an absolute law: explaining implementation mechanics may be necessary for algorithms, concurrency constraints, or complex systems.

### Two Extremes to Avoid

**Keep every comment:** function names and behavior change while comments stay static, creating false "in-code documentation". Readers may trust an old comment over what the program actually produces.

**Delete every comment:** loses causes of workarounds, historical milestones, commit-ordering rationale, safety warnings, or compatibility retirement conditions. Sometimes that knowledge exists nowhere else.

## 3. Which Code Smells Can Comments Hide?

| Observation | Design hypothesis | Candidate techniques | Must verify |
| --- | --- | --- | --- |
| Function has multiple `// step 1`, `// step 2`, `// step 3` | **Long Method** | Extract Method, name after intent | Are call order, `await`, errors, and state preserved? |
| Class has regions `// billing`, `// email`, `// report` | **Large Class / Divergent Change** | Extract Class, Move Method | Do clusters have independent reasons to change? |
| Same comment describing a formula in multiple places | **Duplicate Code** | Consolidate policy/shared function | Do copies share identical semantics and boundary conditions? |
| Comment explaining deep reading of another object's structure | **Feature Envy** | Move Method or appropriate domain service | Who owns data, behavior, and invariants? |
| "When changing this rule, remember to edit three other files" | **Shotgun Surgery** | Centralize decision, establish contract | Is it one shared rule or multiple independent contracts? |
| "This is a magic number for legacy clients" | Hidden intent | Named constant + compatibility reason | Does rule still apply and have tests? |

Do not diagnose Large Class solely by comment count, or delete comments to reduce "smell". Comments are **pointers for where to read**; actual evidence comes from context, tests, dependencies, change history, and real modification cost.

## 4. Questions to Evaluate Each Comment **After** Refactoring

For each comment near recently changed code, ask:

1. **Is it accurate?** Does it still accurately describe conditions, types, exceptions, and execution order?
2. **Does it duplicate the new code?** Function names, types, guard clauses, or a test may already convey the entire content.
3. **Does it add non-obvious rationale?** Why does a milestone, exception, workaround, ordering, or limit exist?
4. **Is it still with the right owner?** The rule moved to a new class—where should the comment live so someone editing the policy sees it?
5. **Is there a verifiable source?** Real business contract, doc, test, issue/PR, or owner?
6. **Can it become a test or data type?** For example, `start < end` boundary, valid states, or currency units.
7. **Is there risk of harm?** Could an outdated explanation cause a reader to make a wrong edit?
8. **Would editing the comment accidentally alter a contract?** If code and comment contradict, verify before deciding.

### Action Matrix

| Assessment | Action | Example |
| --- | --- | --- |
| Merely repeats an already clear function name | **Delete** | `// add remote fee` above `remoteSurchargeCents()` |
| Rationale still valid, old phrasing wrong | **Edit** | Clarify time-threshold condition |
| Rule moved elsewhere | **Move** | Move policy comment to `LegacyPricingPolicy` |
| Hard-to-read condition can be named | **Turn into code/tests** | `// eligible` → `isEligibleForBenefit()` |
| Workaround or contract still needed | **Keep and clarify** | Describe cause, scope, removal criteria |
| Completed TODO or no longer true info | **Verify then delete/close** | TODO pointing to code already replaced and tested |
| Comment is a directive or mandatory doc | **Keep/update per policy** | API docs, license, tool directive |

A single comment may need to be **both moved and edited**, or both turned into tests while retaining a one-sentence business rationale. There is no one-label-fits-all rule.

## 5. Running Example: Step Comments Masking a Pricing Function

Suppose an application quotes shipping fees based on weight in **grams**, service `STANDARD`/`EXPRESS`, and zone `LOCAL`/`REMOTE`. Under the **lesson's hypothetical contract**, orders booked **before 00:00 UTC on 2025-01-01** retain a **-100 cents** adjustment when re-quoted later. Orders booked at or after that cutoff receive no adjustment.

This is an illustrative policy for learning how to preserve **business rationale**; it is not a real carrier rule. Amounts are integer cents of a defined currency. The example does not address multi-currency, taxes, or maximum weight.

### 5.1. Before Refactoring: Every Block Has a Descriptive Comment

```ts
type ShippingMode = "STANDARD" | "EXPRESS";
type ShippingZone = "LOCAL" | "REMOTE";

type QuoteInput = {
  weightGrams: number;
  mode: ShippingMode;
  zone: ShippingZone;
  bookedAtEpochMs: number;
};

const LEGACY_CUTOFF_UTC_MS =
  Date.parse("2025-01-01T00:00:00.000Z");

function quoteShippingFeeCents(input: QuoteInput): number {
  // Validate weight.
  if (!Number.isSafeInteger(input.weightGrams)
      || input.weightGrams <= 0) {
    throw new Error("Invalid weight");
  }

  // Calculate billable kg blocks.
  const billableKg = Math.ceil(input.weightGrams / 1000);

  // Determine base fee and per-block fee.
  let totalCents = input.mode === "EXPRESS" ? 5000 : 2000;
  totalCents += billableKg *
    (input.mode === "EXPRESS" ? 700 : 300);

  // Add remote surcharge.
  if (input.zone === "REMOTE") {
    totalCents += 1000;
  }

  // Discount for old orders.
  if (input.bookedAtEpochMs < LEGACY_CUTOFF_UTC_MS) {
    totalCents -= 100;
  }

  // Return result.
  return totalCents;
}
```

Comments like `// Validate weight`, `// Add remote surcharge`, and `// Return result` merely narrate operations. They serve as **temporary headings** inside a function combining multiple small responsibilities. Once clearly named functions are extracted, those comments usually hold no further value.

Conversely, `// Discount for old orders` **is not enough**: it fails to explain why a historical milestone still affects current quotes. Someone later might "clean up old code" and delete `bookedAtEpochMs < LEGACY_CUTOFF_UTC_MS`, altering prices for historical orders.

### 5.2. Lock the Contract and Boundary Conditions Before Editing

| Rule | Behavior to preserve |
| --- | --- |
| Weight | Safe integer greater than 0; otherwise throw `Invalid weight` |
| Billable blocks | `Math.ceil(weightGrams / 1000)`; 1001 grams counts as 2 blocks |
| Standard | 2000 cents base + 300 cents per block |
| Express | 5000 cents base + 700 cents per block |
| REMOTE zone | Add 1000 cents |
| Booked before UTC cutoff | Subtract 100 cents, even when re-quoting after cutoff |
| Booked at/after cutoff | No subtraction |
| Output | Integer cents; no I/O in example |

What needs confirming with the business domain is that **booking timestamp** (not re-quote time) governs the historical adjustment. Never invent an issue ID or cite "legal regulation" without a real source.

### 5.3. After Refactoring: Code Names Express "What", Comments Keep "Why"

The snippet below is a **replacement version** for `quoteShippingFeeCents` above. Do not declare both versions with the same name in one file:

```ts
const SHIPPING_RATES = {
  STANDARD: { baseCents: 2000, perStartedKgCents: 300 },
  EXPRESS: { baseCents: 5000, perStartedKgCents: 700 }
} as const;

function ensureValidWeight(weightGrams: number): void {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid weight");
  }
}

function startedKilograms(weightGrams: number): number {
  return Math.ceil(weightGrams / 1000);
}

function remoteSurchargeCents(zone: ShippingZone): number {
  return zone === "REMOTE" ? 1000 : 0;
}

function historicalAdjustmentCents(bookedAtEpochMs: number): number {
  // Illustrative contract: orders booked before the UTC cutoff retain
  // a -100 cents adjustment when re-quoted. Do not use current date:
  // applicability depends on booking time, not quote time.
  return bookedAtEpochMs < LEGACY_CUTOFF_UTC_MS ? -100 : 0;
}

function quoteShippingFeeCents(input: QuoteInput): number {
  ensureValidWeight(input.weightGrams);
  const rate = SHIPPING_RATES[input.mode];
  const billableKg = startedKilograms(input.weightGrams);

  return rate.baseCents
    + billableKg * rate.perStartedKgCents
    + remoteSurchargeCents(input.zone)
    + historicalAdjustmentCents(input.bookedAtEpochMs);
}
```

**Comment evaluation after splitting:**

- **Delete** comments describing validation, rounding, surcharge, and returning values; function names, constants, and expressions are already clear.
- **Edit** the "discount for old orders" comment to accurately explain *why the adjustment must be preserved* and *which timestamp decides applicability*.
- **Move** the historical-rationale comment right into `historicalAdjustmentCents()` — the owner of that logic after refactoring.
- **Preserve behavior**: `<` does not become `<=`; constants, rounding rules, rates, errors, and evaluation counts do not change.

In a real system, a good comment can also point to a **verified policy document or decision**, if one exists. Not every comment needs a link; what matters is that the information is accurate and kept updated.

## 6. Characterization Tests Prove Behavior Remains Correct

Comments cannot substitute for tests, especially when a boundary condition moves into a new function. Example using **Vitest** and the types/functions above. Run the same test suite against **either the before or after implementation** at one time:

```ts
import { describe, expect, it } from "vitest";

const cutoff = Date.parse("2025-01-01T00:00:00.000Z");

describe("quoteShippingFeeCents", () => {
  it("preserves Standard block rounding", () => {
    const quote: QuoteInput = {
      weightGrams: 1000,
      mode: "STANDARD",
      zone: "LOCAL",
      bookedAtEpochMs: cutoff
    };

    expect(quoteShippingFeeCents(quote)).toBe(2300);
    expect(quoteShippingFeeCents({
      ...quote,
      weightGrams: 1001
    })).toBe(2600);
  });

  it("preserves Express remote surcharge", () => {
    expect(quoteShippingFeeCents({
      weightGrams: 1001,
      mode: "EXPRESS",
      zone: "REMOTE",
      bookedAtEpochMs: cutoff
    })).toBe(7400);
  });

  it("distinguishes exact UTC cutoff from immediately before cutoff", () => {
    const quote: QuoteInput = {
      weightGrams: 1000,
      mode: "STANDARD",
      zone: "LOCAL",
      bookedAtEpochMs: cutoff
    };

    expect(quoteShippingFeeCents({
      ...quote,
      bookedAtEpochMs: cutoff - 1
    })).toBe(2200);
    expect(quoteShippingFeeCents(quote)).toBe(2300);
  });

  it.each([0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY])(
    "rejects invalid weight %s",
    (weightGrams) => {
      expect(() => quoteShippingFeeCents({
        weightGrams,
        mode: "STANDARD",
        zone: "LOCAL",
        bookedAtEpochMs: cutoff
      })).toThrow("Invalid weight");
    }
  );
});
```

Tests for `cutoff - 1` and `cutoff` guard the **`<`** operator. If you delete the comment without guarding the threshold, someone else might assume "old orders" includes orders right at the cutoff timestamp. Comments explain **why the rule exists**; tests guard **the behavior the rule must have**. They complement each other.

This test suite does not cover all risks of a real monetary system, such as precision loss on huge numbers, multi-currency data, or persistence. If you spot such gaps, confirm requirements and handle them in an intentional change, never treating added functionality as behavior-preserving refactoring.

## 7. "Why" Comments Very Worth Keeping

### 7.1. Side-Effect Ordering and Transactions

```ts
async function finalizeOrder(
  orderId: string,
  repository: OrderRepository,
  events: EventPublisher
): Promise<void> {
  await repository.markPaid(orderId);

  // Consumers read the order upon receiving the event, so ensure
  // state is committed and readable before publishing the event.
  await events.publishOrderPaid(orderId);
}
```

This snippet is only as true as the comment if `markPaid()` genuinely resolves **after data is committed and visible for reads** per the repository contract. `await` by itself **does not guarantee atomicity between the DB and message broker**. If the system requires preventing lost events after commit but before publish, evaluate transactional outbox or equivalent solutions.

This comment states a **reason for ordering**, not merely narrating code. If Extract Method moves publishing to another class, decide whether the comment moves with the rule or belongs in contract docs. A fake test can check the trace `markPaid → publish`, while transactional correctness needs appropriate integration/contract tests.

### 7.2. Scoped Workarounds with Removal Conditions

A well-documented workaround should answer:

- What **confirmed** incident occurred and under what conditions?
- Why must current implementation differ from the normal approach?
- How long is the workaround required, and who owns the decision?
- What conditions permit removing it, and what tests must run to verify?
- Is there a **real** document, issue, or PR for traceability?

A comment `// hack, don't touch` holds none of that info. Yet lacking a good comment does not mean workaround code can be safely deleted. When the cause is unknown, investigate first.

### 7.3. API Contracts, Units, and Special Values

A `number` in TypeScript does not say whether it represents cents, kilograms, seconds, or milliseconds. Concise API documentation explaining **units, timestamp semantics, exceptions, and nullability** helps callers avoid bugs.

For instance, a docstring placed on the real API might say:

```ts
/**
 * Quotes shipping fee in cents.
 * bookedAtEpochMs is order booking time, not re-quote time.
 * Throws Error("Invalid weight") if weight is invalid.
 */
```

The docstring above only illustrates content; it must sit directly before the real API declaration rather than floating standalone in production code. Where names and types already express part of it, docs need only hold the **unclear contract details**.

### 7.4. Algorithm Invariants and Optimization Choices

A search or synchronization algorithm may need comments about loop invariants, correctness of a non-intuitive comparison, or complexity trade-offs. A comment "`// binary search`" on `binarySearch` is usually redundant; yet "elements before `left` have always been processed" can be vital to avoid accidentally breaking the algorithm.

### 7.5. Security and Sensitive-Data Constraints

If the system has a policy against logging tokens, full email addresses, or payment details, comments explaining **cause and scope** may need to stay. Better yet, use a logger with a safe contract and tests preventing data leaks. The name `safeLog` **is not proof** the policy is satisfied.

## 8. Handling TODO, FIXME, Commented-Out Code, and Directives

### TODO/FIXME

A helpful TODO states the action, completion criteria, and traceability source if available. Example:

```ts
// TODO: Remove branch reading old_amount only after consumers
// on the legacy schema are upgraded and contract tests confirm compatibility.
```

After moving logic to a new module, check whether the TODO must move to **the owner of the compatibility branch** or has been resolved. Never invent issue IDs or declare an issue closed without evidence.

### Commented-Out Code

```ts
// let total = calculateOldTotal(lines);
// total -= discount;
const total = calculateOrderTotal(lines);
```

If two old lines exist merely to remember an earlier version, version control normally preserves history; verify and then delete. If old code captures a contract needing comparison or an unprotected algorithm, turn it into tests/migration docs rather than keeping an unexecuted block.

### Directives, Licenses, and Auto-Generated Code

Lines like `/* eslint-disable ... */`, license headers, generator annotations, or required framework comments can affect builds, usage rights, or runtime. Do not delete under a "comments should be concise" rule. When editing auto-generated code, prefer editing the **source generator** per project workflow.

## 9. Where Should Comments Live After Move Method and Extract Class?

Suppose a price-adjustment policy moves from `CheckoutService` to `HistoricalPricePolicy`:

```text
Before:
  CheckoutService
    // Historical orders are adjusted per legacy contract.
    pricing logic + send email

After:
  CheckoutService
    calls HistoricalPricePolicy.adjust(...)

  HistoricalPricePolicy
    // Rationale for historical adjustment is kept here.
    price-adjustment logic
```

Guidelines:

1. Comments explaining a **rule** should live where the rule is owned and modified.
2. Comments describing a **caller contract** may still be needed at the public API.
3. Avoid copying comments verbatim to every caller, since multiple copies easily diverge.
4. After extracting functions, verify comments still reference accurate names, units, error handling, and transactions.
5. If a comment says "editing file A requires editing file B", consider whether this signals Shotgun Surgery: could centralizing one rule or adding better contract tests help?

Moving comments is not an independent goal. The goal is that **knowledge has the right owner and maintainers can find it**.

## 10. Workflow for Evaluating Comments After Refactoring

```mermaid
flowchart TD
    A["Choose refactoring target"] --> B["Read code and inventory comments"]
    B --> C["Confirm behavior, rationale, and contracts"]
    C --> D["Add baseline tests when needed"]
    D --> E["Small refactors: rename, extract, move"]
    E --> F["Re-read each comment against new code"]
    F --> G{"Is comment still accurate?"}
    G -- "No" --> H["Edit / move / delete with reason"]
    G -- "Yes" --> I{"Does it add knowledge?"}
    I -- "No" --> H
    I -- "Yes" --> J["Keep or clarify at owning location"]
    H --> K["Verify tests, errors, and behavior"]
    J --> K
    K --> L{"No important knowledge lost?"}
    L -- "Not yet" --> M["Review comments and boundaries"]
    M --> F
    L -- "Yes" --> N["Complete review"]
```

### Step 1 — Define the Change Actually Needed

Example: "Split pricing steps into named functions for readability and avoid section-only comments". Do not set a goal of "delete as many comments as possible". Read surrounding code, callers, tests, data-fetch timing, and side-effecting parts.

### Step 2 — Classify Existing Comments and Flag Knowledge to Preserve

Note comments that only narrate actions vs. comments about business rationale, workarounds, APIs, security, or mandatory docs. If a comment describes behavior lacking tests, consider characterization tests or contract verification first.

### Step 3 — Refactor in Small Steps

Rename, extract pure functions, move methods to responsibility owners. Avoid simultaneously changing historical milestones, calculation rules, `await` order, error types, defaults, or transaction boundaries. If a bug is found, record it as an intentional business change with separate tests.

### Step 4 — Re-read Comments **After** Seeing the New Code

Only now decide which comments are redundant. A `// validate` comment may have served as a landmark in a Long Method yet become redundant once `ensureValidWeight()` exists. A "compatibility reason" comment does not lose value just because the function got shorter.

### Step 5 — Test and Review Removed Knowledge

Run tests for outputs, errors, edge cases, side-effect traces, and integration contracts if relevant. Reviewers should ask **"what knowledge disappeared in this diff, and where does it live now?"**. Without a reliable answer, add comments/tests/docs or investigate further.

### Step 6 — Record Important Decisions

If a comment captures a historical exception, policy, or hard-to-spot workaround, identify who owns it, removal conditions, and supporting docs. Not every comment needs an ADR or issue; match documentation effort to risk.

## 11. Useful Signals That Are Not Direct Quality Measures

| Signal | Can detect | Does not prove |
| --- | --- | --- |
| Many section-dividing comments in one method | Long Method candidate | That the method definitely must be split |
| Duplicated comments across multiple classes | Copied knowledge/rules | That both places share exact semantics |
| Comments containing `hack`, `don't touch` | Workaround needing verification | That the workaround should be deleted right away |
| Comments referencing renamed symbols | Risk of staleness | That all related comments lost value |
| Commits repeatedly editing code without editing comments | Possible forgotten comments | That comments are wrong, since reasons may not have changed |
| Production bugs from misreading comments | Real maintenance cost | That merely deleting comments fixes the root cause |
| Tests for special thresholds/rules | Protection of tricky conditions | That all business reasons have been sufficiently explained |

**Do not use number of deleted comments as a KPI.** Deleting 20 syntax narrations and keeping 2 accurate contract explanations can be better than deleting all 22. Conversely, a function with many accurate algorithm comments is not automatically poor design.

## 12. Scenarios Requiring Extra Caution

| Scenario | How to evaluate |
| --- | --- |
| Comment explaining a tricky algorithm with verified invariants | Keep/clarify, add boundary tests |
| Comment noting an old partner API with special limits | Verify external contract, move along with adapter when refactoring |
| Comment "TODO: add idempotency before enabling retries" | Do not delete while risk persists; move to right place and track |
| Comment `// add one` above `count += 1` | Delete if no special meaning remains |
| Comment and code contradict | Find truth via contracts, tests, and owners; do not assume either side is right |
| License/tool directive comment | Follow tool and legal processes; do not auto-delete |
| Comment after Extract Class still sitting in old class | Move to the rule owner or appropriate API documentation |

## 13. Practice Exercises

### Exercise 1 — Syntax-Narrating Comments

```ts
// Validate quantity.
if (quantity <= 0) throw new Error("Invalid quantity");
// Calculate line total.
const totalCents = quantity * unitPriceCents;
// Return result.
return totalCents;
```

After extracting `calculateLineTotalCents()`, which comments do you keep? If the business requires `quantity` to be a safe integer, what must be done?

*Hint:* Comments merely narrating syntax can usually be deleted. Confirm the safe-integer rule is an established requirement, then add validation and tests in an appropriate change; comments do not replace proper checks.

### Exercise 2 — Unclear Historical Comment

```ts
// Always subtract 100 historically, don't touch.
if (bookedAtMs < cutoffMs) totalCents -= 100;
```

Write a new comment explaining **why booking time is used**, and propose tests distinguishing before cutoff from exact cutoff.

*Hint:* If actual policy confirms "orders placed before cutoff retain the adjustment when re-quoted", state that clearly. Tests at `cutoffMs - 1` and `cutoffMs` guard the `<` operator. Do not fabricate legal citations or fake issue IDs.

### Exercise 3 — Comment Contradicting the Code

```ts
// Send notification only after saving order succeeds.
await notifier.send(orderId);
await repository.save(orderId);
```

Can we just edit the comment to "send before saving" and approve the review?

*Hint:* No. Verify the execution-order contract, behavior when saving fails, and transactions. Changing order is a behavior change, not just comment cleanup.

### Exercise 4 — TODO After Move Method

`CustomerService` had `// TODO: do not log full email in marketing logs`. After Move Method, all logging sits inside `MarketingNotifier`. How should you handle the TODO?

*Hint:* Verify security policy and logger behavior. If the risk remains, move or update the TODO at the logging owner, track the work, and test that data does not leak. Do not delete just because the code moved classes.

### Exercise 5 — Large Class Divided by Comments

A class has regions `// pricing`, `// reporting`, `// notification`, and `// persistence`. An author wants to delete the four comments to "clean up code". What would you assess first?

*Hint:* Those regions may indicate mixed responsibilities. Map methods–fields–reasons to change; only Extract Class when evidence is clear. Move rationale and docs along with rules; only redundant section comments get deleted.

### PR Review Note Template

```text
Unit:                quoteShippingFeeCents
Goal:                Separate calculations, name decisions
Old comments:        validate / calculate / remote / old order / return
Deletable comments:  Syntax narrations already covered by function names
Kept & edited:       Price adjustment contract for pre-cutoff orders
Moved comments:      Historical rationale moved to historicalAdjustmentCents
Evidence:            Real business docs, callers, tests, PR history
Behavior to keep:    Prices, rounding, errors, UTC cutoff, and surcharge
Tests:               Boundary weights, Standard/Express, cutoff-1/cutoff
Risks:               Outdated comments, lost rationale, unintended rule changes
Decision:            Clearer code, no lost knowledge, no behavior change
```

## Takeaways

**Evaluate comments after refactoring rather than deleting by mechanical rules.** If a comment only narrates operations, consider naming, extracting functions, or improving structure, then drop the redundant prose. If a comment preserves **business rationale, invariants, exceptions, technical limits, contracts, or side-effect warnings**, verify, update, and place it near the decision owner. Rely on **context, tests, change history, and metrics** to separate valuable knowledge from stale information. The destination is **code that explains its own job, comments adding what is non-obvious, and zero important knowledge lost**.
