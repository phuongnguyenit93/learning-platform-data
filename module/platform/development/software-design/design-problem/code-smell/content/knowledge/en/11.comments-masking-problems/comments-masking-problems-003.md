# Detecting Outdated Comments or Comments Contradicting Actual Behavior

During maintenance, a *comment* can become dangerous not because it is long, but because **readers trust that it accurately describes the source code while actual behavior has diverged**. For example, a note states "orders over 50 USD always get free shipping", yet the code only waives shipping on domestic standard-delivery orders from 75 USD. A developer editing based on the note may drift from the active policy; a reviewer looking only at the code and deleting the note might overlook an existing business bug.

This lesson belongs to the **Comments Masking Problems** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module builds skills to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them with **context, tests, and metrics**, and choose appropriate refactorings. In this lesson, the goal is to **detect outdated, inaccurate, or behavior-contradicting comments**, and gather evidence to decide whether to update the comment, reorganize the code, or fix a business bug.

## 1. Why Can Comments Hide Problems?

Comments are valuable when explaining **reasons, limits, conditions hard to infer from code**, or a decision that must be preserved. Yet comments are **text separate from executed statements**. Most compilers and runtimes do not verify whether a comment is still true. If logic changes without updating the comment, we end up with two competing explanations: **the code runs one way; the text asserts another**.

Common consequences include:

- **Misdirection during bug fixes:** readers rely on the old description and make changes that violate current requirements.
- **Reviews missing risks:** reviewers see "permissions checked" or "does not mutate data" and spend less time checking the actual execution path.
- **Tests asserting wrong expectations:** test authors treat the comment as the specification when the comment has not been verified.
- **Fragmented knowledge:** the rule sits in a comment in one place, while conditions and constants sit in several others; easily leading to Duplicate Code or Shotgun Surgery when policy changes.
- **Accumulating technical debt:** newcomers spend effort figuring out whether comments, code, tests, API docs, or requirements are trustworthy.

**Key point:** "comment contradicts code" is not enough to conclude **the comment is wrong**. The code may contain a bug while the comment preserves the right requirement. You must identify the authoritative specification/contract source before changing behavior.

## 2. Types of Comments That Frequently Become Inaccurate

| Type | Sign | Risk | Verification direction |
| --- | --- | --- | --- |
| **Outdated result description** | "Returns `null` if not found" yet the function `throw`s | Callers mishandle errors | Read return/throw paths, tests, and API contract |
| **Wrong condition description** | "All VIP orders ship free" yet code checks threshold, zone, or date | Wrong policy applied | Build decision table, run boundary tests, check requirements |
| **False side-effect claim** | "Read-only" yet calls `save` or `publish` | Breaks transaction order or safety | Trace calls, use mocks/spies and integration tests |
| **No-longer-true performance claim** | "O(1)" yet now scans a list | Wrong optimization decisions | Identify algorithm, profile/benchmark under realistic load |
| **Wrong concurrency scope claim** | "Thread-safe" yet uses unsynchronized mutable state | Race conditions, lost updates | Analyze concurrency, run load and contention tests |
| **Contextless TODO/FIXME** | "Temporary" sitting around for years without end criteria | Hides unmanaged issues | Check history, issues, and owners |
| **Mismatched API docs / JSDoc** | `@returns`, `@throws`, or usage examples differ from implementation | Consumers integrate incorrectly | Compare public contract, tests, and released versions |
| **Line-by-line code narration** | "`i++` // increment i by one" | Noise, easily goes stale when code changes | Check if removable when code itself is clear |

A codebase can contain several of these types simultaneously. Prioritize comments tied to **public contracts, authorization, payments, data, side effects, and error conditions**, because the consequences of misunderstanding can be severe.

### 2.1. Comments Describing *What* Easily Go Stale

Example:

~~~ts
// Returns null if the customer is not found.
function loadCustomer(id: string): Customer {
  const customer = customerStore.get(id);
  if (!customer) {
    throw new Error("Customer not found");
  }
  return customer;
}
~~~

The comment, return type, and logic do not match. **Before fixing**, confirm whether the active contract is to throw or return `null`. For an internal function where all callers already handle errors with `try/catch`, updating the comment to match confirmed behavior may suffice. For a public API committed to returning `null`, the code may be violating the contract and require a separate bug fix.

### 2.2. Comment Says One Thing, Condition Does Another

~~~ts
// This promotion applies to all VIP customers.
if (customer.tier === "vip" && order.subtotalCents >= 10_000) {
  applyVipDiscount(order);
}
~~~

The phrase "all VIP customers" omits the 10,000-cent threshold. Check whether this is an **intentionally added condition** or **code wrongly blocking a customer group**. Do not automatically remove the threshold or edit only the note before knowing the active policy.

### 2.3. False Claims About Side Effects Are Especially Dangerous

~~~ts
// Inspects the order only; does not modify data.
async function checkOrder(order: Order): Promise<boolean> {
  if (!order.valid) return false;
  await repository.markChecked(order.id);
  return true;
}
~~~

Both the name `checkOrder` and the comment imply a pure inspection function, yet the function writes state. This may be an issue of **naming, separating queries from state mutations**, or **false documentation**. Determine whether persisting data belongs to the contract; if not, treat it as a bug, not merely "comment cleanup".

Types like `Customer`, `Order`, `customerStore`, and `repository` in these short examples are illustrative context only; a real system must declare and test against its actual structure.

## 3. Why Comments "Drift" Away from Reality

**Comment drift** is the phenomenon where comments gradually stop accurately describing the code or contract around them. Causes may include:

1. **Refactoring without updating comments:** logic moves to another function/class; the comment stays in the old location attached to an operation no longer there.
2. **Business changes:** rates, thresholds, effective times, or error policies change while comments and examples remain un-updated.
3. **Dependency changes:** libraries, APIs, caching behavior, or retry mechanisms change; comments about dependency behavior become false.
4. **Copying comments:** a developer copies a code block, changes the logic, and keeps the original comment.
5. **Mixing responsibilities:** a function with Long Method or Large Class holds many branches, and a "whole-function comment" cannot cover every condition.
6. **Comments written ahead of implementation:** a note like "will always validate" is treated as a guarantee when full tests or branches do not exist yet.
7. **Multi-version contracts:** the comment describes API v1 while the code has added a v2 branch, or vice versa.

Comment drift becomes more likely whenever **one piece of knowledge must be manually updated in multiple places**: rules in code, comments, docs, and tests. That is why clear ownership, contract testing, and proper review practices are needed, rather than trying to "delete all comments".

## 4. Running Example: Shipping Fee Comment Contradicting Code

Suppose an e-commerce application calculates shipping fees based on **zone**, **delivery mode**, and **subtotal**. Amounts are represented in cents; inputs are non-negative integers within JavaScript's safe integer range. Two illustrative zones are `domestic` and `international`.

### 4.1. Before: Comment Asserts One Contract, Code Executes Another

~~~ts
// shipping.ts
export type ShippingZone = "domestic" | "international";

export function shippingFeeCents(
  subtotalCents: number,
  zone: ShippingZone,
  express: boolean
): number {
  // All orders from 5,000 cents ship free, including express delivery.
  if (zone === "domestic" && !express && subtotalCents >= 7_500) {
    return 0;
  }

  if (zone === "domestic") {
    return express ? 1_800 : 500;
  }

  return express ? 4_500 : 2_500;
}
~~~

The comment makes **two claims** that disagree with current behavior:

- **Threshold:** the comment says 5,000 cents; the code uses 7,500 cents.
- **Scope:** the comment says "all orders, including express delivery"; the code only grants free shipping when `zone === "domestic"` and `!express`.

Let's examine a scenario table:

| Scenario | Expected if trusting comment | Actual code behavior |
| --- | --- | --- |
| Domestic, standard, 5,000 cents | Free | 500 cents |
| Domestic, standard, 7,500 cents | Free | 0 cents |
| Domestic, express, 10,000 cents | Free | 1,800 cents |
| International, standard, 10,000 cents | Free | 2,500 cents |
| International, express, 10,000 cents | Free | 4,500 cents |

This is **evidence of a contradiction**, not yet a conclusion that the code needs to revert to 5,000. You must check the active shipping policy, product requirements, approved documentation, or decision records before choosing an action.

### 4.2. Three Hypotheses to Distinguish

**Hypothesis A — Code is right, comment is old.** Policy changed from 5,000 to 7,500 cents and applies only to domestic standard shipping, while the comment was forgotten. **Fix direction:** update/remove the wrong comment; consider naming the threshold and condition; preserve behavior.

**Hypothesis B — Comment reflects the right contract, code has a bug.** Policy still grants free shipping from 5,000 cents for all delivery types; the code added wrong conditions. **Fix direction:** create a bug fix with new expected tests, evaluate billing impact, and update the code; this is a **functional change**, not merely a comment fix.

**Hypothesis C — Both are incomplete.** Policy varies by promotional campaign, geographic region, or time; both comment and code missed a dimension of variation. **Fix direction:** clarify the contract, build a decision table, and write appropriate tests before restructuring.

This diagnostic order prevents "the code looks different from the comment, so delete the comment" or "the comment states it so clearly, so the code must be wrong" from becoming mechanical decisions.

### 4.3. Locking Current Behavior with Characterization Tests

If the official specification is not yet confirmed, you can write **characterization tests** to record what the code currently does. The tests below use Vitest, assuming `shippingFeeCents` is exported from `shipping.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import { shippingFeeCents } from "./shipping";

describe("existing shipping fee behavior", () => {
  it("domestic standard below threshold costs 500 cents", () => {
    expect(shippingFeeCents(7_499, "domestic", false)).toBe(500);
  });

  it("domestic standard at threshold ships free", () => {
    expect(shippingFeeCents(7_500, "domestic", false)).toBe(0);
  });

  it("domestic express still incurs a fee above threshold", () => {
    expect(shippingFeeCents(10_000, "domestic", true)).toBe(1_800);
  });

  it("international standard has its own fee", () => {
    expect(shippingFeeCents(10_000, "international", false))
      .toBe(2_500);
  });

  it("international express has its own fee", () => {
    expect(shippingFeeCents(10_000, "international", true))
      .toBe(4_500);
  });
});
~~~

These tests only prove **the function currently returns the observed results**, not that this is the **right policy**. When Product confirms the specification, add or adjust expected tests from an independent source. If the specification requires something else, some characterization tests may need to be replaced with new tests in a bug-fix commit.

### 4.4. After Confirming A: Fix the Comment and Clarify Meaning, Preserving Behavior

Suppose the business owner confirmed: **only domestic standard-delivery orders with subtotal from 7,500 cents ship free; all other fee tiers remain unchanged**. You can then reorganize the code:

~~~ts
// shipping.ts
export type ShippingZone = "domestic" | "international";

const FREE_DOMESTIC_STANDARD_THRESHOLD_CENTS = 7_500;
const DOMESTIC_STANDARD_FEE_CENTS = 500;
const DOMESTIC_EXPRESS_FEE_CENTS = 1_800;
const INTERNATIONAL_STANDARD_FEE_CENTS = 2_500;
const INTERNATIONAL_EXPRESS_FEE_CENTS = 4_500;

export function shippingFeeCents(
  subtotalCents: number,
  zone: ShippingZone,
  express: boolean
): number {
  const isDomesticStandard = zone === "domestic" && !express;

  // Free shipping applies only to domestic standard delivery;
  // express and international deliveries use separate fee rates.
  if (
    isDomesticStandard &&
    subtotalCents >= FREE_DOMESTIC_STANDARD_THRESHOLD_CENTS
  ) {
    return 0;
  }

  if (zone === "domestic") {
    return express
      ? DOMESTIC_EXPRESS_FEE_CENTS
      : DOMESTIC_STANDARD_FEE_CENTS;
  }

  return express
    ? INTERNATIONAL_EXPRESS_FEE_CENTS
    : INTERNATIONAL_STANDARD_FEE_CENTS;
}
~~~

This version preserves the signature and outcomes of the previous function; **named constants** replace magic numbers, and `isDomesticStandard` clarifies the combined condition. The new comment focuses on **why the scope is limited**, while the amount details live in constant names and code.

If constant names and conditions already express enough, you may **not even need a comment restating each line**. For an important policy, a comment explaining *why express delivery is excluded from the promotion* or pointing to a managed decision record can be more helpful.

**What to verify after refactoring:** functional tests still pass; no reordering of branches with side effects (this example has no I/O); callers and API boundaries still use the same cents unit; no altered fees occur at boundary cases.

## 5. A Systematic Process for Verifying Contradictions

When encountering a suspect comment, move from detection to decision using this workflow:

~~~mermaid
flowchart TD
    A["Notice a comment that looks inaccurate"] --> B["Rewrite each claim into a testable assertion"]
    B --> C["Read code, callers, error branches, and side effects"]
    C --> D["Reproduce behavior with tests/representative data"]
    D --> E["Cross-check requirements, contract, and change history"]
    E --> F{"What does the authoritative source confirm?"}
    F -- "Code is right" --> G["Update or delete stale comment; clarify names/boundaries"]
    F -- "Comment states the right requirement" --> H["Create bug fix, spec tests, and intentional behavior change"]
    F -- "Unclear" --> I["Document disagreement, clarify with owner; do not guess"]
    G --> J["Review comments and tests after editing"]
    H --> J
    I --> K["Leave trace of unresolved source, assess risk"]
~~~

### Step 1 — Turn Prose into Verifiable Assertions

Instead of writing a generic "wrong comment", write:

> "The comment says `shippingFeeCents` waives shipping on all orders from 5,000 cents, yet the free-shipping branch only executes when `zone` is domestic, not express, and `subtotalCents >= 7_500`."

A single comment may contain multiple clauses; check **each clause**. Words like "all", "always", "never", "only", and "no side effects" often signal a strong claim that must be checked against exception branches.

### Step 2 — Trace Actual Runtime Behavior

Reading the function body alone may not be enough. Check:

- What data do **callers** pass—is there prior normalization/validation?
- Are there `return`, `throw`, `continue`, `catch`, or guard-clause branches skipped by the comment?
- Does it call **I/O, cache, queue, database, logger**, or mutate state?
- Do **feature flags**, environment config, permissions, timestamps, or API versions alter behavior?
- Is the function synchronous or asynchronous; are there `await`s, retries, timeouts, or error handling differing from the comment?

Especially in security contexts, a comment saying "input has been sanitized" does not replace verification evidence at trust boundaries. A "thread-safe" claim also does not replace evaluating synchronization mechanisms and concurrency tests.

### Step 3 — Cross-Check Multiple Sources of Evidence

| Source | What does it provide? | Limitation |
| --- | --- | --- |
| **Running code** | Behavior in a specific version and condition | May violate requirements |
| **Unit/characterization tests** | Behavior already recorded and protected | May test wrong old behavior or miss edge cases |
| **Integration/contract tests** | Behavior at API, data, and service boundaries | May not cover every consumer version |
| **Confirmed business requirements/policies** | Behavior that *must* hold and its exceptions | May be outdated or lack detail if poorly maintained |
| **Commit/PR history, issues, ADRs** | Why branches, constants, or comments changed | Need context; commit messages are not absolute specs |
| **Controlled logs/traces/telemetry** | Traces of actual execution paths | Does not observe all inputs; does not prove desired behavior |

When evidence conflicts, the business owner or agreed contract must decide. **Do not favor a comment merely because it is written as a confident statement.**

### Step 4 — Write Decision Tables and Boundary Tests

For comments about conditions, build a table across business dimensions: monetary amounts, zones, customer types, statuses, delivery types, and timestamps. Pick cases **just below, at, and above thresholds**, plus exclusion cases. Decision tables help spot when a comment saying "all orders" actually applies to only one branch.

For comments about side effects, use spies/mocks to check **what the function called and in what order**; then add integration tests when needed, since fakes do not prove transactions or external systems behave properly.

### Step 5 — Classify the Required Change

**If the comment is wrong and code is right:** fix or delete the comment; consider renaming variables/functions, extracting constants, or Extract Function so intent is clear directly in code. This can be a small behavior-preserving refactoring.

**If the code violates the contract:** write independent tests from the confirmed requirement, then fix the code; pay attention to historical data and legacy consumers. This is a **bug fix or business change** and must be reviewed under functional risk.

**If both are wrong or incomplete:** clarify the rule first; you may separate mixed responsibilities, yet avoid attaching an unverified explanation onto the code right away.

## 6. Recognizing Comments That Only Describe *How* Instead of *Why*

Poor comments often merely narrate syntax the reader already sees:

~~~ts
// Increment index by one.
index++;

// If user is inactive, return false.
if (!user.active) return false;
~~~

These two comments add little information and easily become noise. Unless they are part of programming-tutorial material, they can usually be removed without losing knowledge.

Conversely, a comment explaining a **non-obvious reason** has value:

~~~ts
// Issued invoices must keep the exchange rate locked at purchase time;
// do not recalculate using the current rate when reading transaction history.
const amount = invoice.lockedExchangeAmount;
~~~

This reason cannot be inferred from the variable name and helps protect a business invariant. If the decision has a stable documentation source, the comment can reference the appropriate decision/ADR ID. Do not let an external URL be the **sole place** holding the rule, since links can break or change.

### 6.1. Comments Replacing Clear Naming

~~~ts
// If VIP customer and subtotal above threshold, apply discount.
if (customer.tier === "vip" && subtotalCents >= 10_000) {
  // ...
}
~~~

If the condition is reused, a **named function or variable** can express the rule itself:

~~~ts
const qualifiesForVipDiscount =
  customer.tier === "vip" && subtotalCents >= 10_000;

if (qualifiesForVipDiscount) {
  // ...
}
~~~

The first comment can become redundant once the name is clear enough. Still, if `10_000` is a policy-managed business threshold, use an appropriately named constant and boundary tests. The goal is to reduce having to **keep two descriptions of one thing in sync**.

### 6.2. Comments Masking Long Method or Large Class

A function with blocks:

~~~text
// 1. Read data
// 2. Validate data
// 3. Calculate price
// 4. Write to database
// 5. Send notification
~~~

These comments help readers divide phases, yet **do not fix** a function holding multiple reasons to change and side effects. When a block has a clear responsibility, `Extract Function` may help; when a class both prices and sends emails, `Extract Class` or re-drawing dependency boundaries may be needed. Verify with tests instead of mechanically turning each commented chunk into a method.

## 7. Comments That Should Not Be Deleted Arbitrarily

Not every comment is suspect. Some kinds carry information that code alone struggles to convey:

| Comment type | Value example | How to maintain |
| --- | --- | --- |
| **Rationale / architectural decision** | Why outbox was chosen over sending directly after commit | Explain conditions, constraints, and link to still-valid decision |
| **Compatibility explanation** | API v1 must keep legacy rounding for unmigrated clients | Tie to version, contract tests, and deprecation plan |
| **Security explanation** | Why signature must be verified before deserializing payload | Cross-check actual execution path and negative tests |
| **Algorithm limits** | Valid only for sorted inputs or non-negative integers | Turn preconditions into validation/types/tests where possible |
| **Dependency workaround** | Avoiding a known bug in library version X | Note removal conditions, affected versions, and regression tests |
| **Legal/license notice** | Usage rights or required attribution | Keep per applicable legal/licensing obligations |
| **Auto-generated code notice** | "Generated; edit the schema/template instead" | Identify source of truth; do not edit overwritten output |

A good comment can explain **why an apparently simpler approach was not chosen**. Deleting it just because the code is readable can cause someone later to repeat an old mistake.

### 7.1. Do Not Use Comments as an Enforcement Mechanism

The line `// Permissions already checked at caller` does not protect an endpoint if a new caller skips the check. Only when trust boundaries and contracts truly enforce that precondition—alongside appropriate tests/controls—does the note remain meaningful. Critical conditions should be expressed via **validation, APIs, types, or tests**, not by relying on comments for a false sense of safety.

### 7.2. TODO/FIXME Needs Actionability

A note like:

~~~ts
// TODO: clean this up later when there is time.
~~~

is rarely helpful because it omits **what**, **why needed**, and **when to act**. If the team uses TODOs for tracking work, describe the risk and link to a specific issue or condition. For instance:

~~~ts
// TODO (issue PRICING-142): remove v1 policy branch once all
// consumers have migrated to v2; keep v1 contract tests until then.
~~~

The issue ID example is illustrative only and does not represent a real issue. A well-written TODO can still grow stale; check completion criteria and issue status whenever touching that code.

## 8. Checking Comments at Public Boundaries

Comments in **API documentation, JSDoc, OpenAPI descriptions, READMEs, or SDK examples** can affect external users far more than internal comments.

Example:

~~~ts
/**
 * Finds an order by id.
 * @returns null if not found.
 */
export async function findOrder(
  id: string
): Promise<Order | null> {
  const record = await db.findOrder(id);
  if (record === undefined) return null;
  return record;
}
~~~

In the version above, the description matches returning `null` when `db.findOrder` returns `undefined`. Yet if the implementation changes to `throw new NotFoundError()`, you must inspect **runtime behavior, public types, documentation, and contract tests**.

For public API changes, the question is not only which comment is wrong. You must also assess:

- Do consumers already depend on the old result or error?
- Do API versioning and compatibility policies permit this change?
- Are there historical data and records that must retain old semantics?
- Where is documentation generated from—must schemas/templates be edited and regenerated?
- Are SDK usage examples and tests still valid after the change?

If you only update the documentation while code still violates the contract, the risk stays. If you only update code and ignore public documentation, consumers may keep integrating incorrectly.

## 9. Techniques to Assist in Detecting Outdated Comments

No tool automatically understands all business meaning, yet tools can help **narrow down candidates**:

1. **Search for strong assertion keywords:** `always`, `never`, `only`, "all", "every", "never", "guaranteed", along with phrases like "does not modify data", "O(1)", "thread-safe".
2. **Search for policy- or number-related comments:** monetary thresholds, tax rates, cache TTLs, defaults, statuses, retry counts.
3. **Compare code/comment diffs:** if conditions or constants change while nearby comments do not, flag for review; note that changing code while keeping a comment **does not prove** the comment is wrong.
4. **Inspect JSDoc and signatures:** `@param`, `@returns`, `@throws`, preconditions, units, and return types.
5. **Read authorship history and decision rationale:** which commit/PR changed the logic; are there corresponding new tests?
6. **Find duplicated blocks:** identical comments accompanying code versions that evolved differently.
7. **Use boundary and integration tests:** exercise branches that comments claim "always" or "never" happen.

If using a search command, start within the **scope of files being modified** rather than scanning an entire repo and jumping to conclusions from counts:

~~~bash
rg -n "TODO|FIXME|always|never|luôn|không bao giờ" src
~~~

This is a syntax example for environments with `rg` and a `src` directory; it only surfaces **candidates**. The command cannot verify whether a comment statement is true, and projects may use different directory names or languages.

### 9.1. Automated Checks Should Flag "Needs Review", Not Auto-Fix

For instance, an internal rule might flag when the literal `5_000` is mentioned in a comment near a condition now using `7_500`. Yet the comment might mention **the old threshold to explain a migration**, in which case auto-replacing the number would corrupt the historical note.

Similarly, a language-model tool might raise a question "comment says always returns true, yet there is a return false branch", but you still must verify **callers, environment, and contract**. Treat analysis findings as investigation leads, not the single source of truth.

## 10. Prioritizing Comment Fixes by Risk

Not every inaccurate comment carries the same severity:

| Case | Relative priority | Reason |
| --- | --- | --- |
| Comment misdescribing access control checks | **High** | Can lead to false security assumptions |
| Wrong comment about amounts/taxes/refunds | **High** | Financial, data, and contract violation risks |
| Public JSDoc wrong about errors or return values | **High to Medium** | Consumers integrate wrongly or mishandle errors |
| Wrong comment about retries/idempotency/transactions | **High** | Can cause duplicate processing, data loss, or partial state |
| Comment mis-narrating a local assignment | **Usually lower** | Limited impact outside reading one snippet |
| Old TODO with unclear status | **Impact-dependent** | Check the hidden risk and how often the code is touched |

These levels are **illustrative**; real priority depends on the running system, consequences of misunderstanding, exposure to change, and verifiability. A wrong comment on a rarely used path involving data deletion can still be critical.

## 11. Evaluating Relationships with Other Code Smells

| Code smell | What might the comment be hiding? | How to verify |
| --- | --- | --- |
| **Long Method** | Comments divide the function into steps while branches and responsibilities remain mixed | Read the flow end-to-end; see if blocks have distinct purposes for Extract Function |
| **Large Class** | Comments say "payment section", "email section" in one class despite independent reasons to change | Group methods by data, invariants, and edit history |
| **Duplicate Code** | Multiple comments describe the same policy while code in each place has diverged | Compare semantics and policy updates across callers |
| **Feature Envy** | Comments explain numerous fields of another object that the function reads to decide | Identify who owns the data and behavior; consider Move Method/adapter |
| **Shotgun Surgery** | Comments across multiple files say to update the same rule together while code is also scattered | Read co-change PRs, find source of truth, and reduce places needing sync |
| **Comments masking problems** | Comments duplicate code, go stale, or claim unguaranteed properties | Check against actual behavior, tests, contracts, and decision rationale |

Good refactoring can **reduce the need for code-describing comments** by naming clearly, extracting constants, and separating responsibilities. Still keep comments explaining **reasons and exceptions** that code structure does not fully convey.

## 12. Diagnostic Practice Scenarios

### Scenario A — "No I/O" Yet Calls an External API

A `calculateRiskScore` function has a comment "pure function, no network dependency", yet the new implementation calls a fraud service over HTTP to fetch a factor.

**Question:** Should we just delete the comment?

**Hint:** Check the contract, latency, and callers first. If callers assume a pure or synchronous function, making a network call is a significant change in responsibility and failure modes. You may need to separate fetching external data from the pure calculation, rename and test, or deliberately revise the contract. Do not rush to treat this as merely a comment error.

### Scenario B — Comment on TTL Differs from Current Config

The comment says "cache lasts 15 minutes", while code configures `ttlSeconds = 60`. Someone plans to immediately change TTL to 900 seconds to "match the comment".

**Question:** What should be checked first?

**Hint:** Check why TTL changed in PR history, current cache policy, freshness requirements, and operational metrics. Changing 60 to 900 is a **behavior change** and may cause stale data. If 60 seconds is right, update the comment or drop the number-repeating comment and use clear variable naming.

### Scenario C — Comment Says "All Customers" Yet Code Excludes a Group

A discount function has a comment "all VIP customers get 20%", yet the code excludes refunded orders and requires subtotal above a threshold. The reviewer needs to determine whether the comment is overly broad or the condition was added wrongly.

**Hint:** Build a table across dimensions `tier`, `orderType`, `subtotal`; test thresholds; check active policy. After confirming, name the discount eligibility condition and document rationale for non-obvious exceptions.

### Scenario D — TODO Still Present After Feature Completion

Code still has `// TODO: add webhook signature verification` while logic already verifies signatures in separate middleware. A developer deletes the TODO because it looks redundant.

**Hint:** First verify every webhook entry point goes through that middleware, test both failure and bypass paths, and confirm verification responsibility. If truly protected everywhere, the stale TODO can be deleted; if an endpoint skips the middleware, this is a security gap to fix, not just an old comment.

### Scenario E — JSDoc and Consumers Are Out of Sync

A public library documents `@returns null` on missing data, while current code `throw`s. Some consumers handle `null`; others catch errors.

**Hint:** Identify supported versions and contracts; inspect actual usage and integration tests; if behavior must change, provide a clear migration path. Do not silently edit the comment to match the code and consider the whole issue solved.

## 13. Checklist When Reviewing a Suspect Comment

- [ ] Extracted the comment into **specific testable assertions** rather than saying "comment is wrong".
- [ ] Read **branches, callers, exceptions, side effects, and configuration** affecting behavior.
- [ ] Compared the comment against **existing tests** and reproducible boundary cases.
- [ ] Identified the **authoritative requirement/contract source**, without assuming either code or comment is always right.
- [ ] Checked **PR/commit/issue history** when context around a change is missing.
- [ ] Distinguished **comment fix / behavior-preserving refactor** from **behavior-changing bug fix**.
- [ ] Checked whether the comment explains **rationale, security, compatibility, performance, or legal obligations** that should be kept.
- [ ] Reduced syntax-describing comments where variable, constant, or function names can explain themselves.
- [ ] Updated tests, API docs, and usage examples to match the confirmed contract.
- [ ] Evaluated other places maintaining the same rule to prevent comments and code from diverging further.

### Takeaway

**An outdated comment is a signal to verify, not automatic proof that the code is wrong or the comment should be deleted.** To detect and resolve contradictions, break down the claims in the comment, trace real behavior, run appropriate tests, check contracts and history, and choose the right kind of change. Keep comments that explain important reasons; let names, structure, tests, and contracts help readers verify what the source code actually does.
