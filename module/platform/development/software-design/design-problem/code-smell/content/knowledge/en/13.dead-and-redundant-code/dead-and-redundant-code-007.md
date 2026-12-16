# Removing Redundant Parameters or Branches Without Changing Out-of-Scope Contracts

A parameter never read in a function body can signal redundant code. A branch whose condition is never true can be dead code. However, **deleting them from the code** is not always safe: the function signature may be a public API, an apparently useless parameter might be inspected by a framework via arity or position, and a condition whose two branches return the same value might still log, check permissions, or emit events.

This lesson belongs to the **Dead and Redundant Code** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module focuses on identifying code smells such as **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy**, and **Shotgun Surgery**, using context, tests, and metrics to uncover maintenance risks and choosing refactorings over mechanical edits. The focus of this lesson is:

> **Eliminating parameters or branches that add no value in the implementation while preserving everything components outside the refactoring scope depend on.**

To achieve this, you must separate **redundancy signals in code**, **observable behavior**, **ownership boundaries**, and **contracts to preserve**. Fewer lines alone never prove a change is safe.

## 1. Distinguishing Dead Code, Redundant Code, and Contract-Bearing Structures

**Dead code** usually refers to code that cannot execute or is no longer used under defined operating conditions. **Redundant code** is code that can be removed without changing an important property/behavior *under the chosen contract*. The two concepts are related, not identical.

| Symptom | Example | What Must Be Proved |
| --- | --- | --- |
| **Unreachable statement** | Code placed after an unconditional `return` in the same block | No valid execution path reaches that statement |
| **Impossible branch** | `if (false)` with a constant condition and no side effects | Condition is truly invariant across all relevant configs/versions |
| **Unused internal parameter** | `calculate(lines, tier, oldMode)` only reads the first two parameters | No reflection, decorators, overloads, or contracts rely on the internal signature |
| **Derived-value parameter** | Passing both `lines` and `subtotal` even though subtotal always equals the sum of lines | Recalculating does not change units, policy versions, rounding, performance, or source of truth |
| **Identical-looking branches** | Both `if` and `else` `return 0` | Evaluating the condition and related expressions has no side effects worth keeping |
| **Forwarding method** | Helper only calls another helper with the same arguments | Helper does not preserve an API, callback, observability, access control, or architectural boundary |
| **Legacy compatibility path** | `legacyMode` no longer changes current runtime results | No consumers, protocols, legacy data, or deployment configs depend on this path |

An **unreferenced** parameter is not automatically eligible for removal from a published function. A branch with **zero runs in telemetry** does not prove it cannot execute: it may run only during incident recovery, legacy data imports, feature flag activation, or rare consumer calls.

### 1.1. "Unused" Has at Least Three Meanings

1. **Unread in the function body:** visible via static analysis. This is a candidate, not a conclusion.
2. **Unneeded for the use case's decision:** requires understanding data sources, invariants, and policies; an unread value could indicate an omitted check (a bug), rather than redundancy.
3. **Outside preserved contracts:** requires knowing who calls it, how, when, and compatibility needs. This is a critical precondition before changing signatures.

For instance, an unread `currency` parameter in a pricing function might signal a missing **currency validation check** rather than a parameter to drop. A `requestId` unused in the formula yet required for tracing across another boundary may also need to remain.

## 2. Defining "Out-of-Scope Contracts" Before Editing

The **refactoring scope** may be an internal function, a module, a feature, or a package. **Out of scope** refers to consumers and systems that must not be arbitrarily modified in the same edit.

A contract spans more than function names and return types:

| Contract Aspect | Examples to Check | Risk of Deleting a Parameter or Branch |
| --- | --- | --- |
| **API signature** | Function name, argument order/types/count, optional and default parameters | Existing callers fail to compile or pass positional arguments incorrectly |
| **Behavior and errors** | Return values, `throw`, `null` paths, error messages, edge cases | Callers handle errors or outcomes differently |
| **Side effects** | DB writes, logs/audits, queues, caches, network calls, call count/order | Missing records, changed state, or altered transaction ordering |
| **Runtime compatibility** | JavaScript `function.length`, `arguments`, reflection, annotations/decorators | Frameworks or consumers identify functions by signature |
| **Inheritance/interfaces** | Overrides, polymorphic calls, interface contracts | Implementation no longer satisfies expected contract |
| **Protocols and serialization** | JSON fields, RPC schemas, webhooks, events, URL/query parameters | External clients or legacy data become incompatible |
| **Deployment compatibility** | Library versions, plugins, per-environment configs, feature flags | Un-updated systems break |
| **Non-functional properties** | Latency bounds, memory, idempotency, authorization, observability | Alters traits relied on by consumers/operations |

In languages with binary interfaces, **ABI**, linkage, and binary compatibility must also be considered. In TypeScript/JavaScript, pay special attention to **runtime APIs**, decorators/metadata, callback conventions, and untyped callers.

### 2.1. Narrower Scope Means Clearer Compatibility Duties

If you modify a **private function** whose callers all live in the same module, changing its signature and updating all callers is an internal refactoring. Yet if the function is `export`ed from a package, invoked via reflection, or acts as an endpoint for other clients, treat its signature as a **contract boundary**.

Do not assume a function is private just because static search shows one call site: consumers may reside in another package, plugin, config data, or unanalyzed JavaScript runtime.

### 2.2. An Unused Parameter Can Still Be Part of a Protocol

Example:

~~~ts
// Function passed to a framework or runtime.
function errorHandler(
  error: Error,
  request: RequestLike,
  response: ResponseLike,
  _next: NextLike
): void {
  response.sendError(error.message);
}
~~~

Some frameworks detect callback types by **declared parameter count**. For example, error-handling middleware in Express 4 takes four arguments `(err, req, res, next)`, even when `next` is unused in the body. Deleting `_next` can stop the framework from recognizing it as a valid error handler.

The types `RequestLike`, `ResponseLike`, and `NextLike` merely illustrate the signature; use the real framework interfaces in practice. Do not apply a blanket rule like "delete all underscore-prefixed parameters" to callbacks registered with external libraries.

## 3. Pre-Refactoring Example: One Redundant Internal Parameter, One Unreachable Branch

Suppose an application exposes an API for **current quoting**. The confirmed policy:

- `vip` customers receive a 10% discount on the line-item total;
- `standard` customers receive no discount;
- Money is in cents, unit price and quantity are non-negative integers; totals stay within JavaScript's safe integer range;
- Rounding occurs on the payable amount after summing lines.

The `quotePayableCents(lines, tier, legacyChannel)` API is used by multiple existing consumers. `legacyChannel` existed previously because display prices differed between `web` and `store` channels. The new policy unified pricing, yet **no decision has been made to drop the parameter from the public API**.

### 3.1. Initial Structure

~~~ts
// quote.ts — before refactoring
export type Tier = "standard" | "vip";
export type LegacyChannel = "web" | "store";

export type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function calculateInternalPayableCents(
  lines: readonly QuoteLine[],
  tier: Tier,
  _legacyChannel: LegacyChannel
): number {
  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );

  const legacyPricingEnabled = false;
  if (legacyPricingEnabled) {
    // Unreachable branch because the flag is a local false constant.
    return Math.round(
      subtotalCents * (tier === "vip" ? 0.85 : 1)
    );
  }

  const discountBps = tier === "vip" ? 1_000 : 0;
  return Math.round(
    subtotalCents * (10_000 - discountBps) / 10_000
  );
}

// This signature is still used by external consumers.
export function quotePayableCents(
  lines: readonly QuoteLine[],
  tier: Tier,
  legacyChannel: LegacyChannel
): number {
  return calculateInternalPayableCents(
    lines,
    tier,
    legacyChannel
  );
}
~~~

There are two clear candidates:

1. **`_legacyChannel`** is unread inside `calculateInternalPayableCents`. Both channels share the same policy in this version.
2. **The `if (legacyPricingEnabled)` branch** cannot run because the flag is directly assigned `false` and never modified; the branch performs no executed side effects.

However, **the `legacyChannel` parameter on the public function is not a removal candidate within the same scope**. Even though the current implementation ignores its value, existing consumers may still pass three arguments; no compatibility decision permits altering the API yet.

### 3.2. One-Sentence Refactoring Goal

> "Simplify the internal quote calculation implementation: remove the unused channel parameter and unreachable legacy policy branch, while preserving the public signature, current formula, outputs, errors, and observations committed to consumers."

This statement prevents scope creep into altering discount policies, removing old APIs, or changing data sources.

## 4. Post-Refactoring: Clean Internally, Stable Externally

A scope-controlled solution:

~~~ts
// quote.ts — after refactoring
export type Tier = "standard" | "vip";
export type LegacyChannel = "web" | "store";

export type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function calculateInternalPayableCents(
  lines: readonly QuoteLine[],
  tier: Tier
): number {
  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const discountBps = tier === "vip" ? 1_000 : 0;
  return Math.round(
    subtotalCents * (10_000 - discountBps) / 10_000
  );
}

// Preserve three parameters for consumers of the current API.
export function quotePayableCents(
  lines: readonly QuoteLine[],
  tier: Tier,
  _legacyChannel: LegacyChannel
): number {
  return calculateInternalPayableCents(lines, tier);
}
~~~

What changed:

- The **internal** function now takes only the two parameters actually used.
- The branch guarded by the constant `false` variable `legacyPricingEnabled` was removed.
- `legacyChannel` no longer has to be threaded through internal layers only to be ignored.

What stayed unchanged:

- The public `quotePayableCents` function still has **three required parameters**, in the same order and types as in the example.
- Discount formula, cent units, rounding placement, and active-path results are unchanged.
- Both `web` and `store` values remain accepted under the contract.
- Code does not arbitrarily alter business rules or inject new input validation that did not exist previously.

Adding the `_legacyChannel` prefix signals an intentionally unused parameter and aligns with common lint/TypeScript rules. **The prefix does not remove the parameter from runtime**, nor does it guarantee compatibility on its own. Check active linter rules; do not abuse `_unused` to mask a real bug.

### 4.1. Why Not Drop the Third Public API Parameter Immediately?

If you change it to:

~~~ts
// Risky if consumers have not migrated:
export function quotePayableCents(
  lines: readonly QuoteLine[],
  tier: Tier
): number {
  // ...
  return 0; // Signature illustration only, not an implementation.
}
~~~

then TypeScript callers invoking `quotePayableCents(lines, tier, "web")` can fail type checking due to excess arguments. Even though JavaScript callers can still pass extra arguments, they might also read `quotePayableCents.length` or inspect declared arity via reflection. The `return 0` placeholder above is **not a refactoring proposal**, merely illustrating a compatibility-breaking signature.

In JavaScript, `function.length` is the parameter count computed by runtime rules (mainly declared parameters before the first parameter with a default value, excluding rest parameters `...args`). In our example with three ordinary non-default parameters, keeping them preserves `length === 3` at runtime appropriately. Not every API commits to `length`; add a dedicated test for it only when arity is genuinely part of the contract.

Another detail: **argument expressions are evaluated at the call site before entering the function**. That a function ignores its third parameter does not mean dropping the argument at call sites is harmless:

~~~ts
const result = quotePayableCents(
  lines,
  "vip",
  chooseChannelAndRecordMetric()
);
~~~

If `chooseChannelAndRecordMetric()` has side effects, deleting the third argument at the call site drops those side effects. In this refactoring, **external callers are untouched**. When migrating the API to two parameters in a future phase, such side effects must be examined.

## 5. Verifying the Contract with Characterization Tests

Before editing, lock down **existing behavior** and list consumers needing protection. For the post-refactoring `quote.ts` example, the following tests apply equally to the pre-refactoring version:

~~~ts
import { describe, expect, it } from "vitest";
import { quotePayableCents } from "./quote";

describe("quotePayableCents contract", () => {
  it("standard customer pays full total", () => {
    expect(
      quotePayableCents(
        [{ unitPriceCents: 5_000, quantity: 2 }],
        "standard",
        "web"
      )
    ).toBe(10_000);
  });

  it("VIP gets 10% discount, both channels give same result", () => {
    const lines = [
      { unitPriceCents: 2_000, quantity: 2 },
      { unitPriceCents: 1_000, quantity: 1 },
    ] as const;

    expect(quotePayableCents(lines, "vip", "web")).toBe(4_500);
    expect(quotePayableCents(lines, "vip", "store")).toBe(4_500);
  });

  it("rounding and empty cart remain unchanged", () => {
    expect(
      quotePayableCents(
        [{ unitPriceCents: 105, quantity: 1 }],
        "vip",
        "web"
      )
    ).toBe(95);
    expect(quotePayableCents([], "vip", "store")).toBe(0);
  });

  it("preserves declared parameter count if contract constrains arity", () => {
    expect(quotePayableCents.length).toBe(3);
  });
});
~~~

**Note on the last test:** maintain a `length` check only when consumers/frameworks rely on arity as part of the contract. Otherwise, do not turn an implementation detail into a new mandatory requirement.

### 5.1. Current-Behavior Tests Differ from Business-Correctness Tests

**Characterization tests** document what code currently does. They catch regressions during structural changes. Yet if the code currently implements the wrong policy, tests can "preserve" that bug. Cross-check with **confirmed specifications** before altering formulas or dropping a case.

In a real monetary system, also test integer bounds, invalid boundary data, currency codes, refund scenarios, and policy versions. Unit tests do not replace contract/integration tests when APIs cross networks or serialization boundaries.

### 5.2. Do Not Measure Coverage Alone

An unexecuted branch in a test suite does not prove dead code. Tests may be missing or the branch may trigger only on rare errors. Conversely, a well-tested branch can still be **genuinely obsolete** if the tests no longer reflect supported functionality. Coverage is supporting evidence, never sole proof.

## 6. Safe Parameter Removal: Four Distinct Situations

### 6.1. Parameter Used Only Internally and All Callers Are Controlled

~~~ts
function normalizeEmail(raw: string, _legacyFlag: boolean): string {
  return raw.trim().toLowerCase();
}

function normalizeCustomerEmail(raw: string): string {
  return normalizeEmail(raw, false);
}
~~~

If `normalizeEmail` is a private function with a controlled set of callers and no reflection or special mechanisms, it can be changed to:

~~~ts
function normalizeEmail(raw: string): string {
  return raw.trim().toLowerCase();
}

function normalizeCustomerEmail(raw: string): string {
  return normalizeEmail(raw);
}
~~~

Verify there truly are no out-of-scope call sites. For public APIs, keep an old wrapper or schedule a compatibility transition.

### 6.2. Parameter Looks Redundant Yet Carries a Derived Value

~~~ts
function createSummary(
  lines: readonly { cents: number; quantity: number }[],
  subtotalCents: number
): Summary {
  // ...
}
~~~

`subtotalCents` might be derivable from `lines`. Before removing it, answer:

- Is `subtotalCents` a finalized amount persisted on a historical invoice?
- Were discounts, taxes, exchange rates, or rounding rules applied at a different point in time?
- Was the subtotal cached to avoid expensive recalculation?
- Is the caller passing a **price confirmed by the payment gateway**?

Without evidence, removing `subtotalCents` can be a **behavior change**, no longer pure refactoring.

### 6.3. Callback, Interface, or Override Parameters

~~~ts
interface EventHandler {
  handle(event: DomainEvent, context: HandlerContext): void;
}

class AuditHandler implements EventHandler {
  handle(event: DomainEvent, _context: HandlerContext): void {
    audit(event);
  }
}
~~~

Here `context` is part of the `EventHandler` contract, even though this implementation does not use it. In TypeScript, implementations are sometimes allowed to declare fewer parameters, yet **type assignability does not guarantee every caller/runtime framework accepts the signature change**. Do not rely solely on the absence of compiler errors to modify interface methods with other consumers.

The types and function `DomainEvent`, `HandlerContext`, and `audit` are illustrative; verify the real system contract before editing.

### 6.4. Public Parameter No Longer Used Yet Not Ready for Removal

A safer strategy is **keeping an API facade** while removing the parameter from internal layers. When planning a version transition:

1. Publish the new API with the shorter signature and clear semantics.
2. Keep the old API as an adapter during the compatibility window.
3. Migrate consumers under control, checking runtime and tests.
4. If the system tracks usage, monitor remaining callers of the old API.
5. Remove the old API only when versioning policies and deprecation conditions permit.

The final step cannot be treated as a default part of internal refactoring. It is a **contract lifecycle management** decision.

## 7. Safe Branch Removal: Why "Same Result" Can Still Mean Different Behavior

### 7.1. Branch Unreachable Due to an Invariant Condition

~~~ts
function currentFeeCents(amountCents: number): number {
  const useOldPolicy = false;
  if (useOldPolicy) {
    return Math.round(amountCents * 0.04);
  }
  return Math.round(amountCents * 0.05);
}
~~~

If `useOldPolicy` is genuinely a fixed local constant with no replacement mechanism, the 4% branch cannot run. The branch can be removed after confirming it does not belong to another API version, generated code, or custom build:

~~~ts
function currentFeeCents(amountCents: number): number {
  return Math.round(amountCents * 0.05);
}
~~~

However, for `process.env.USE_OLD_POLICY`, remote config, A/B flags, or build-time flags, you **must not infer invariance** solely from local development settings. Conditions must be checked across all supported environments and versions.

### 7.2. Two Branches Return the Same Value While the Condition Has Side Effects

~~~ts
function shouldProceed(orderId: string): boolean {
  if (auditAndCheckOrder(orderId)) {
    return true;
  }
  return true;
}
~~~

Simplifying to `return true` can **drop** the `auditAndCheckOrder` call (audit logging, metric recording, or permission check). Just because both branches return the same value does not make the condition redundant.

If it is confirmed that `auditAndCheckOrder` only performs auditing that must stay, reorganize to **preserve the exact call**:

~~~ts
function shouldProceed(orderId: string): boolean {
  auditAndCheckOrder(orderId);
  return true;
}
~~~

Whether `true` should be returned regardless of the permission check outcome is a separate **security/business** question, not something to infer from deduplication goals. Also account for exceptions thrown by the call; the second version still throws if `auditAndCheckOrder` throws.

### 7.3. Changing Evaluation Order Can Alter Exceptions and Behavior

~~~ts
if (isEnabled && readExternalPolicy()) {
  executeNewPolicy();
}
~~~

Removing `isEnabled` because it is "always true" can cause `readExternalPolicy()` to be called **more often** in deployments where the flag is not actually always true. Similarly, changing `a && b` to `b && a` can alter side-effect or error ordering.

In JavaScript, getters and proxies can also carry side effects. Reading properties or calling functions inside conditions is **not pure by default**.

### 7.4. Fallback Branches May Be Essential Despite Zero Recent Hits

A branch handling v1 data, retrying on network timeout, or recovering from cache might show zero executions in short-term telemetry. Before removing it, obtain evidence that:

- Old consumers, records, or versions have been migrated/retired;
- The old condition cannot occur in remaining supported environments;
- Fault-simulation tests and an appropriate recovery plan exist;
- Operational contracts permit dropping the fallback.

**Zero hits** differs from **cannot run**.

## 8. Distinguishing Code Deletion from Bug Fixes or Policy Changes

Suppose a function contains this branch:

~~~ts
function shippingFeeCents(
  subtotalCents: number,
  expedited: boolean
): number {
  if (expedited && subtotalCents > 10_000) {
    return 1_500;
  }
  return 500;
}
~~~

A developer thinks "expedited shipping is always 1,500, so the subtotal check is redundant." Yet if the old condition intentionally applied expedited fees only above the threshold, removing `subtotalCents > 10_000` is a **business change**.

Classify the change:

| Type | Question | Example |
| --- | --- | --- |
| **Behavior-preserving refactoring** | Does it preserve outputs, exceptions, side effects, and contracts for the committed domain? | Removing a local flag fixed to `false`, dropping an unused private parameter |
| **Bug fix** | Does it fix current behavior to match the right specification? | Fixing a shipping branch that applied the wrong fee tier |
| **Business change** | Does it intentionally change rules per new requirements? | Removing expedited fees for a customer segment |
| **API change** | Does it change what consumers must pass or can observe? | Removing the third parameter from a public function |
| **Generated or compatibility cleanup** | Does it affect generators, legacy data, or other versions? | Deleting a v1 adapter after migrating consumers |

Multiple change types can belong to one broader plan, yet **commits/tests should be separated and change types made explicit** to ease review, rollback, and root-cause isolation upon regressions.

## 9. Diagnostic Workflow Before Deletion

~~~mermaid
flowchart TD
    A["Spot seemingly redundant parameter or branch"] --> B["Define scope and contracts to preserve"]
    B --> C["Find all callers, callbacks, configs, and relevant environments"]
    C --> D["Check data usage, execution paths, exceptions, and side effects"]
    D --> E{"Solid evidence of zero remaining effect in scope?"}
    E -- "No" --> F["Keep intact, clarify requirements, add tests"]
    E -- "Yes" --> G{"Part of out-of-scope API or protocol?"}
    G -- "Yes" --> H["Preserve facade/contract; simplify internal implementation"]
    G -- "No" --> I["Update internal signature/branch and controlled callers"]
    H --> J["Run behavior, contract, and compatibility tests"]
    I --> J
    J --> K{"Committed behavior unchanged, maintenance cost lower?"}
    K -- "Yes" --> L["Finalize and record decision"]
    K -- "No" --> M["Adjust or revert; handle behavior change separately"]
~~~

### Step 1 — Formulate a Testable Hypothesis

Good example:

> "`legacyChannel` is unread in pricing calculation; both channels share the policy as of version X. I plan to drop the argument from the private helper while keeping the three-parameter public API until consumers finish migrating."

Insufficient example:

> "Linter warned unused, so delete it."

### Step 2 — Inventory the Contract Surface

Check API signatures, imports/exports, overrides, callbacks, DI containers, routes, RPCs, serialization, reflection, legacy data, feature flags, and environments. Specifically ask **which consumers lie outside the current edit scope**.

### Step 3 — Confirm Genuine "Redundancy"

For parameters: locate all reads, forwarding, serialization, logging, validation, and use in decorators or metadata. For branches: inspect conditions, constants, config sources, reachability, evaluation order, and side effects. Use tests, PR history, and business owners as needed.

### Step 4 — Protect Observable Behavior

Add characterization tests before editing. Cover normal inputs, edge cases, exceptions, side effects, and call ordering. For public APIs, add contract tests or language/client compatibility checks. On performance hot paths, benchmark under representative load if deletion/edits could affect throughput.

### Step 5 — Refactor Within the Narrowest Scope

Prefer deleting **in internal layers** you control, keeping a public wrapper if needed. Delete unreachable branches after proving the condition has no effect and no real config needs that branch. Resist changing public names, fixing policies, or standardizing errors in the same edit.

### Step 6 — Compare Before and After

Test all affected consumers; compare outputs, errors, logs/audits, DB writes, emitted messages, and observed ordering. Check imports, serialization schemas, public declarations, and generated interfaces if any. Review whether edited files and change points truly decreased, rather than merely shifting burden to another wrapper.

## 10. Tools and Metrics: Useful for Finding Candidates, Insufficient to Prove Safety

| Tool/Metric | What It Supports | What It Cannot Prove |
| --- | --- | --- |
| **Unused parameter/variable warnings** | Flags statically unread variables and parameters | Does not know callback contracts, reflection, external consumers |
| **Dead-code / unreachable-code analysis** | Detects impossible branches in the analysis model | Does not cover all build configs, feature flags, and dynamically loaded code |
| **Call hierarchy / reference search** | Locates callers and argument pass sites | Can miss reflection, dynamic JS, plugins, or other packages |
| **Coverage** | Shows which branches ran in a test suite | Does not prove a branch cannot run in production |
| **Logs, tracing, usage telemetry** | Shows observed execution paths and consumers | Does not prove rare calls or other environments do not exist |
| **Code churn / PR history** | Identifies when a parameter/branch became obsolete and who maintains it | Commit messages do not replace formal contracts |
| **Contract/integration tests** | Verifies APIs, protocols, and side effects | Coverage may still omit certain consumers and versions |
| **Benchmark/profiler** | Checks impact on latency, CPU, memory | Does not measure clarity of responsibilities or maintainability |

A branch **unexecuted in current tests** only indicates missing runtime evidence, not proof it is safe to delete. Likewise, a successful build after removing a parameter does not ensure external JavaScript apps, network APIs, or plugins still work.

## 11. When Should You Hold Off Deleting?

### 11.1. Uncertain Whether a Parameter Is Part of a Framework Contract

Error-handling callbacks, hooks, serializers, event handlers, decorators, and overrides may rely on signatures for discovery or argument delivery. Keep the parameter and document why; narrow it only after verifying with the framework and real consumers.

### 11.2. Branch Controlled by a Feature Flag or Rollout

A flag `false` locally may be `true` in staging, another tenant, or an un-updated version. Confirm status across all deployments and rollback plans. Never delete just because your current account has it turned off.

### 11.3. Error-Handling Paths Used Only in Rare Incidents

Fallbacks when a secondary database stalls, idempotency checks, data recovery code, or transaction compensation paths may record zero traffic during measurement. They can be vital on the day of an incident.

### 11.4. A Value Represents a Historical Snapshot or Finalized Decision

Paid invoice amounts, applied exchange rates, versioned tax rules, or finalized shipping addresses must not be stripped from contracts merely because they can currently be "recalculated." Timing and source of truth define meaning.

### 11.5. Generated Code or Compatibility Contracts

Auto-generated files from schemas may include parameters unused in one implementation yet required by the generator or protocol. Edit the generation source if warranted, not outputs prone to overwriting. v1 and v2 APIs may need separate branches until compatibility ends.

## 12. Relationship to Design Code Smells

| Smell | Why Might Redundant Parameters/Branches Relate? | Refactoring to Consider |
| --- | --- | --- |
| **Long Method** | Obsolete branches and nested conditions obscure the active flow | Delete proven unreachable branches; then consider Extract Function |
| **Large Class** | Class retains state and flags from previously merged responsibilities | Identify owners before removing fields/parameters or applying Extract Class |
| **Duplicate Code** | Old/new paths implement the same policy after rollout ends | Merge only when semantics match and no independent version contract remains |
| **Feature Envy** | Function accepts many fields from another object, some unused | Consider Move Method or parameter objects rather than hiding dependencies |
| **Shotgun Surgery** | Redundant signature is threaded through many layers, forcing wide caller edits | Stop internal forwarding; keep an adapter at the boundary if needed |
| **Dead/Redundant Code** | Parameters, branches, methods, or fallbacks with no remaining value | Prove no impact on contracts, errors, and side effects before deleting |

**Deleting clutter can lower maintenance costs, yet can also expose misplaced boundaries.** If many layers pass `legacyChannel` solely for a public API, keeping the parameter at the facade without pushing it deep into the core may be the answer. If most parameters come from one domain object, **Preserve Whole Object** or moving responsibility to the proper owner may be needed—not just deleting parameters per compiler warnings.

## 13. Case Exercises

### Scenario A — `unused` Parameter in a Callback

A framework handler has a four-argument signature. The final parameter is unread; the linter suggests deleting it.

**Question:** Can it be deleted solely because it is unused?

**Hint:** Not yet. Determine whether the framework uses arity or signature to recognize handlers; verify runtime contracts and integration tests. If the parameter must remain, rename to `_next` if consistent with conventions and lint config, without losing its position.

### Scenario B — `if (featureFlag)` Branch Unhit for Three Months

A team sees zero telemetry hits on a branch and plans to delete it to reduce code.

**Hint:** Check telemetry scope, tenants, regions, builds, rollout flags, rollback conditions, and consumer versions. Zero hits is **insufficient** to prove unreachability. If rollout retirement is already decided, write contract tests and remove under control.

### Scenario C — Function Taking `lines` and `chargedCents`

A developer wants to drop `chargedCents` because the sum can be computed from `lines`. The function renders invoices issued last year.

**Hint:** `chargedCents` may be the authoritative snapshot. Recalculating under current rules corrupts history. Before removing, distinguish quoting APIs from finalized-transaction viewing APIs; separate into two contracts if needed.

### Scenario D — Two Branches Both Returning `true`

~~~ts
if (securityAuditAndCheck(user)) {
  return true;
}
return true;
~~~

**Hint:** Do not delete the conditional expression just because both paths return `true`; it may log audits, enforce permissions, or throw exceptions. Analyze the security policy first: if unauthorized users are supposed to be denied, the current code may harbor a bug requiring a separate tested fix, not mere deduplication.

### Scenario E — v1 API with an Unused Parameter

A public library supports `createReport(input, legacyFormat)`, though the implementation now returns one format for all inputs. Another package still compiles against the two-argument signature; JavaScript consumers exist as well.

**Hint:** Keep the two-parameter wrapper and extract real report generation into a narrower helper. To remove `legacyFormat`, evaluate versioning policies, JavaScript consumers, runtime contracts, and a migration plan.

### Scenario F — Deleting a Branch After `return`

~~~ts
function computeStatus(): string {
  return "ready";
  // console.log("status checked");
}
~~~

**Hint:** This is a comment, not an executable statement; it can be removed if it contains no knowledge worth preserving. If an actual statement sat after an unconditional `return`, it would be an unreachable-code candidate in the current structure. Still check history, intent of the leftover code, and tests before deciding whether to delete or restore lost behavior.

## 14. Checklist Before Deleting a Parameter or Branch

- [ ] Clearly stated the **refactoring scope** and which consumers sit outside it.
- [ ] Distinguished an **unread** parameter, **derived** data, and a **contract-bearing** parameter.
- [ ] Checked callback conventions, reflection, decorators, interfaces, overrides, and runtime arity where relevant.
- [ ] Inspected all config sources, feature flags, versions, and environments before calling a branch impossible.
- [ ] Verified whether conditional expressions, calls, and initializers have **side effects, errors, or observable ordering** to preserve.
- [ ] Checked historical snapshots, legacy data, generated code, and protocol contracts.
- [ ] Written characterization tests covering outputs, exceptions, side effects, and edge cases.
- [ ] Used contract/integration tests when editing near APIs, persistence, SDKs, or frameworks.
- [ ] Chosen the smallest action: internal removal, public facade retention, or separate version planning.
- [ ] Separated **behavior-preserving refactoring** from bug fixes and business changes.
- [ ] Verified post-edit code is clearer and change scope is smaller, rather than merely shrinking line counts.

### Key Takeaways

**Code that looks unused is not automatically safe to delete; and branches with matching return values do not necessarily share behavior.** When removing redundant parameters or branches, prove they have no remaining effect within controlled scope, identify contracts external consumers depend on, protect behavior with tests, and refactor step by step. An often effective solution is **preserving the signature at compatibility boundaries while streamlining the internal implementation**. The objective is reducing technical debt without silently changing APIs, behavior, or operational rules.
