# Detecting Unused Variables, Parameters, Methods, and Conditional Branches

When a feature is modified repeatedly, old code does not always disappear. A variable is declared but no longer read; a parameter remains in the signature even though the algorithm no longer uses it; a method is no longer called directly; a conditional branch always yields the same result within the current data domain. These signs belong to the **Dead and Redundant Code** group.

Deleting unneeded code can reduce complexity, the number of paths to test, and the time needed to understand a feature. However, **"I don't see anyone calling it" does not mean "it is safe to delete."** A method might be invoked via reflection, a name in configuration, or an external system. An expression assigned to an unused variable might still emit events, increment counters, or throw errors. A branch absent from tests might exist exclusively for an older application version.

This lesson belongs to the **Dead and Redundant Code** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We learn to form hypotheses, verify them with context, tests, and metrics, and then choose an appropriate refactoring operation instead of deleting code mechanically. This diagnostic mindset is also useful when encountering **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**.

## 1. Distinguishing Dead, Unused, and Redundant Code

These concepts are frequently mixed up, yet they are not strictly synonymous:

| Concept | Practical Meaning | Example | What Must Be Verified |
| --- | --- | --- | --- |
| **Unreachable code** | No valid execution path reaches a code segment within the analyzed scope | A statement after an unconditional **return** | Do special mechanisms, exceptions, or code generation affect this conclusion? |
| **Unused declaration** | A variable, import, parameter, or function with no detected references | A local variable initialized from a constant that is never read | Is the search scope wide enough; does the initializer have side effects? |
| **Dead code** | May or may not execute, but no longer plays a role in any supported contract | An old computation flow whose results no consumer uses | Who owns the contract, and are there any indirect call paths? |
| **Redundant code** | Executes, but can be removed or simplified without changing committed behavior | Two branches of a conditional execute the same pure behavior | Compare values, errors, ordering, and side effects completely |
| **Legacy compatibility code** | Looks unnecessary for the new flow but still serves supported consumers | An adapter reading v1 event field names | Older versions, backlogged data, and end-of-support plans |

**"Not called during a single run" is merely an observation; "cannot be called in any supported case" is a much stronger conclusion.** Scope must be stated explicitly: a function unused in module A might still be used from an external library; a branch that does not run in staging might still run in production.

### An Easily Misunderstood Example

~~~ts
const ignoredResponse = await sendInvoiceEmail(orderId);
return "DONE";
~~~

The **ignoredResponse** variable is not read, yet the **sendInvoiceEmail** call may send an email, update the system, throw an error, or affect response timing. Deleting the entire line would change behavior. If you only want to remove the unused variable while preserving the effect:

~~~ts
await sendInvoiceEmail(orderId);
return "DONE";
~~~

This is the fundamental difference between **removing an unused binding** and **removing the entire computation**. For calls with no observable side effects, removing the entire expression may be appropriate, but it must be verified rather than inferred solely from the result being unused.

## 2. Unused Variables: Inspecting Both the Value and Its Initializer

A local variable is a cleanup candidate when its value is not read, does not affect the output, and does not participate in another observable mechanism. However, you must closely inspect the **initializer**, assignments, and how the value is computed.

### 2.1. Variable Created from a Pure Value

~~~ts
function formatPrice(priceVnd: number): string {
  const oldPrefix = "VND-"; // Unused anywhere.
  return priceVnd.toLocaleString("vi-VN") + " đ";
}
~~~

Here, **oldPrefix** only receives a string literal and is never read. Removing its declaration usually does not affect the output. Note that **toLocaleString** depends on runtime locale support, though that is unrelated to the **oldPrefix** declaration.

### 2.2. Variable Whose Initializer Causes Side Effects

~~~ts
function completeOrder(
  orderId: string,
  audit: { record(id: string): void }
): string {
  const unusedAuditResult = audit.record(orderId);
  return "COMPLETED";
}
~~~

Even though the variable is unused and **record** returns **void**, the call may still write an audit log. A more appropriate simplification is:

~~~ts
function completeOrder(
  orderId: string,
  audit: { record(id: string): void }
): string {
  audit.record(orderId);
  return "COMPLETED";
}
~~~

This change preserves the order of recording the audit before returning the result. If the business team wants to remove auditing, that is a separate **behavior/control change**, which should not be hidden inside a variable-removal refactoring.

### 2.3. Traps When Assuming an Expression Is "Harmless"

- **Functions** may write data, emit events, increment metrics, throw errors, or delay execution per contract.
- **Property getters** may execute arbitrary logic; reading **object.field** is not always pure if the object is a Proxy or defines a getter.
- **Constructors** may register observers or allocate resources; an object never used afterward does not prove its instantiation was pointless.
- **Destructuring** may invoke getters, trigger iterators, or evaluate default values with side effects.
- **Assignment** to a property may trigger a setter; removing it may alter state.
- **Module imports** may execute module-level code; removing an import just because no imported identifier is read may break plugin registration or polyfills.

Therefore, before deleting, separate two questions: **is the variable's value needed?** and **is evaluating the expression that produces the value needed?**

## 3. Unused Parameters: Internal Signatures Differ from Public APIs

A parameter remaining in a function after logic changes can mislead readers:

~~~ts
function formatStatus(
  status: "NEW" | "PAID",
  legacyLanguage: string
): string {
  return status === "PAID" ? "Paid" : "New";
}
~~~

If **formatStatus** is a private/internal function, all callers are controlled, and **legacyLanguage** no longer affects the output, it can be changed to:

~~~ts
function formatStatus(status: "NEW" | "PAID"): string {
  return status === "PAID" ? "Paid" : "New";
}
~~~

However, two additional things must be examined:

1. **Do passed arguments have side effects?** If a caller used to invoke **formatStatus(status, readLanguageAndLog())**, removing the argument also drops the **readLanguageAndLog()** call. You must decide whether that side effect still needs to occur.
2. **Is this a public signature?** Changing the parameter count may cause external consumers to fail compilation, break reflection/ABI, or alter framework behavior. You can retain the old method as an adapter/deprecated facade even if the internal implementation no longer needs the parameter.

Example of a public API currently in use:

~~~ts
export function createShippingLabel(
  orderId: string,
  legacyLocale?: string
): string {
  return "Shipping label for " + orderId;
}
~~~

Immediately changing this to take only **orderId** can break TypeScript callers that still pass two arguments, even though the function itself ignores **legacyLocale**. If compatibility is needed, the public signature can be preserved while documenting that the old parameter is retained for a transition period. Removing it from the API should follow a versioning/deprecation plan backed by consumer evidence.

### Intentionally Ignored Parameters

In callbacks, handlers, or overridden methods, signatures sometimes must match an interface provided by a framework. An unused parameter is **not automatically dead code** if it is required to conform to a contract or preserve the position of subsequent arguments. Some projects use a **_** prefix to indicate intentionally unused parameters; this convention depends on the language and lint configuration, not a universal design rule.

## 4. Methods Without Static Callers: Not Necessarily Dead

For a private method or an unexported function in a module, static analysis finding no references is a strong signal. However, in systems with plugins, reflection, dependency injection, or configuration data, method names may be referenced as strings:

~~~ts
class ReportJobs {
  generateNightly(): void {
    // Report generation logic.
  }
}

const jobs = new ReportJobs();
const configuredMethodName = "generateNightly";
const candidate = Reflect.get(jobs, configuredMethodName);

if (typeof candidate === "function") {
  candidate.call(jobs);
}
~~~

In this example, there is no direct call like **jobs.generateNightly()**, yet the method is still executed. If the name comes from a database, deployment config, or an external plugin, searching the entire current codebase may show no references.

Places to investigate before deleting a method:

| Dependency Source | Example | Appropriate Verification |
| --- | --- | --- |
| Static references | Imports, calls, subtype overrides | Find References, call graph, type-check |
| Reflection/auto-registration | Class/method names read as strings or via annotations | Check registries, metadata, and startup/runtime tests |
| Plugins or dependency injection | Container instantiating services by name/token, plugin entry points | Check configuration, module registration, and consumers |
| HTTP/CLI/events | Handlers mapped to routes, commands, event names | Test actual routes/commands, schemas, and consumers |
| Scheduled tasks or stored data | Job names in scheduler, callbacks stored in database | Check schedules, configs, and historical data |
| Public package/library | Out-of-repository consumers calling the API | Release notes, supported versions, contract tests |
| Conditional tests or builds | Called only in one variant, test harness, or build target | Check all supported targets/feature flags |

Not every method that ever existed must be kept forever. If there is evidence that no valid callers remain, it can be deleted. But **you must know the scope requiring support**, especially when the system has un-updated mobile apps, backlogged messages, or multiple versions running in parallel.

## 5. Conditional Branches No Longer Needed: Proving Unreachability

A branch can be:

- **Logically unreachable** across every execution of the code segment—for instance, after an unconditional **return** or the negation of an already-checked boolean.
- **Unreachable under verified current preconditions**—for instance, a status normalized before entering the function.
- **Untraversed in observed telemetry** because data is rare, a feature flag is off in the inspected environment, or tests lack coverage.

Only the first two cases are removal candidates once the contract scope is protected. The third case is **a lack of evidence**, not a dead-code conclusion.

### 5.1. A Truly Redundant Branch with a Pure Boolean Condition

~~~ts
function statusLabel(status: "NEW" | "PAID"): string {
  const isPaid = status === "PAID";

  if (isPaid) {
    return "Paid";
  }
  if (!isPaid) {
    return "New";
  }
  return "Unknown";
}
~~~

**isPaid** is always a pure boolean **true** or **false** because it is the result of a strict equality check. No third value can reach the last line, even if a JavaScript caller passes an unexpected status: the comparison still returns a boolean. This can be simplified to:

~~~ts
function statusLabel(status: "NEW" | "PAID"): string {
  const isPaid = status === "PAID";
  return isPaid ? "Paid" : "New";
}
~~~

This case is provable logically, not merely because tests never hit the last line. If the original checks were function calls with side effects, they could not be arbitrarily merged or reordered like this.

### 5.2. A Branch That Looks Redundant but May Guard Runtime Input

~~~ts
type OrderStatus = "NEW" | "PAID";

function parseStatus(status: OrderStatus): string {
  if (status === "NEW") return "New";
  if (status === "PAID") return "Paid";
  return "Unsupported status";
}
~~~

TypeScript indicates that both valid values of **OrderStatus** are handled. However, **type annotations are not runtime checks**: a JSON request, a JavaScript library, or legacy data could pass **"REFUNDED"** into the function. The final branch may be providing a necessary fallback if data is not validated at the boundary.

Before deleting it, verify whether the data source is validated at runtime, whether the fallback is part of the public contract, and whether any consumers/historical data fall outside the current union. If you want to replace the fallback with an explicit error, that may be a **behavior change** requiring separate handling.

### 5.3. Feature Flags and Deployment Configurations

~~~ts
if (config.enableLegacyExport) {
  exportLegacyReport();
} else {
  exportCurrentReport();
}
~~~

If **enableLegacyExport** is always **false** in the developer environment, you cannot conclude the first branch is useless. A tenant, another release, a rollback, or a monthly job might still use it. You must examine the **environment matrix, versions, and observation window**.

A rarely executed branch is not necessarily an unneeded branch. For example, data recovery during rare failures, permission checks, or handling events from older versions are often the most important branches to keep.

## 6. Running Example: Removing Four Kinds of Redundant Code While Preserving the API

Suppose a module builds an order summary for the UI. After several edits, it retains an unused literal variable, an internal parameter with no effect, a helper function with no callers, and a logically unreachable branch.

### 6.1. Existing Contract

In this example, callers are promised:

1. The public function **toOrderCard(order)** accepts a plain data object (not a Proxy/getter with side effects) containing **id: string**, **status: "NEW" | "PAID"**, and **totalVnd: number**.
2. The function returns a **new object** containing exactly **id**, **statusLabel**, and **totalVnd**.
3. **NEW** displays **"New"**, and **PAID** displays **"Paid"**.
4. The order ID and total amount are preserved; the input object is not mutated and there is no I/O.
5. The public signature and output fields must remain unchanged.

These conditions constitute the **illustrative contract**. In particular, out-of-domain **status** handling is not a new feature requirement; the post-refactoring version yields results from the same comparison as the prior version.

### 6.2. Before Refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  status: "NEW" | "PAID";
  totalVnd: number;
}>;

export type OrderCard = Readonly<{
  id: string;
  statusLabel: string;
  totalVnd: number;
}>;

function formatStatus(
  status: Order["status"],
  legacyLanguage: string
): string {
  const isPaid = status === "PAID";
  if (isPaid) return "Paid";
  if (!isPaid) return "New";
  return "Unknown";
}

function makeLegacyMarker(orderId: string): string {
  return "legacy:" + orderId;
}

export function toOrderCard(order: Order): OrderCard {
  const unusedDisplayVersion = "v1";

  return {
    id: order.id,
    statusLabel: formatStatus(order.status, "vi"),
    totalVnd: order.totalVnd,
  };
}
~~~

Analysis across the four categories:

| Location | Sign | Evidence Needed to Verify |
| --- | --- | --- |
| **unusedDisplayVersion** | Variable receives only a string literal, never read | Not involved in macros, code generation, or external side behaviors; pure initializer |
| **legacyLanguage** | Internal parameter does not appear in function body | Function is not exported/dynamically looked up; caller passes only literal **"vi"** |
| **makeLegacyMarker** | Helper not called within the module | Not exported and not used by registries/reflection; declaring it has no effect |
| **return "Unknown"** | Final branch unreachable because **isPaid** is always boolean | Earlier control flow always returns in one of the two branches |

These are **assumptions that must be verified in real code**. In this self-contained example, the internal parts have no dynamic callers and no side effects. They can be removed without changing the public contract.

### 6.3. After Refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  status: "NEW" | "PAID";
  totalVnd: number;
}>;

export type OrderCard = Readonly<{
  id: string;
  statusLabel: string;
  totalVnd: number;
}>;

function formatStatus(status: Order["status"]): string {
  return status === "PAID" ? "Paid" : "New";
}

export function toOrderCard(order: Order): OrderCard {
  return {
    id: order.id,
    statusLabel: formatStatus(order.status),
    totalVnd: order.totalVnd,
  };
}
~~~

Removed **one variable**, **one internal parameter**, **one unused helper**, and **one redundant branch**. More importantly, we did **not** change the public function name, signature, field order, property keys, or display rules. Results for **NEW** and **PAID** remain identical; the comparison **status === "PAID"** is evaluated once in both versions.

Deleting only the variable while leaving everything else intact removes less code, yet can still be a valid refactoring step. There is no need to bundle unrelated changes into one PR just to increase lines deleted.

### 6.4. Contract Tests at the Public Boundary

Vitest can be used to record behavior before editing and re-run on the updated version:

~~~ts
import { describe, expect, it } from "vitest";
import { toOrderCard } from "./order-card";

describe("toOrderCard public contract", () => {
  it.each([
    ["NEW", "New"],
    ["PAID", "Paid"],
  ] as const)("displays %s", (status, expectedLabel) => {
    const order = Object.freeze({
      id: "ORD-42",
      status,
      totalVnd: 250_000,
    });

    const result = toOrderCard(order);
    expect(result).toStrictEqual({
      id: "ORD-42",
      statusLabel: expectedLabel,
      totalVnd: 250_000,
    });
    expect(result).not.toBe(order);
    expect(order.totalVnd).toBe(250_000);
  });

  it("preserves a zero total amount", () => {
    expect(toOrderCard({
      id: "ORD-0",
      status: "NEW",
      totalVnd: 0,
    })).toStrictEqual({
      id: "ORD-0",
      statusLabel: "New",
      totalVnd: 0,
    });
  });
});
~~~

These tests provide evidence for the illustrative contract, not an absolute proof of equivalence in every context. When working with real code, add checks for out-of-module callers, serialization, mutable state, exceptions, and side effects if they belong to the contract.

**Execution note:** TypeScript/Vitest blocks are educational examples, not reports that tests were run or a real project build was checked.

## 7. Diagnostic Workflow for Dead and Redundant Code

A safe sequence moves from **signals** to **evidence** before deleting:

~~~text
Detect candidate (variable / parameter / method / branch)
                         |
                         v
      Define supported scope and contract
                         |
                         v
      Analyze static references + dynamic call paths
                         |
                         v
      Check side effects, errors, and state flow
                         |
                         v
          Baseline tests + operational data
                         |
                +--------+--------+
                |                 |
       Insufficient evidence  Sufficient evidence
                |                 |
       Investigate/observe        v
                            Delete in small step
                                 |
                                 v
                       Test + review + monitor
~~~

### Step 1 — Classify the Candidate and Form a Hypothesis

State clearly **what is suspected to be redundant** and **why**. For example: "The **legacyLanguage** parameter is no longer used by the private function **formatStatus**; after verifying callers do not require evaluating argument expressions, it can be removed without changing output."

Also state an alternative hypothesis: "There are dynamic callers or calls with side effects, so removing the parameter may change behavior." Having two hypotheses prevents readers from seeking only evidence that confirms the desire to delete.

### Step 2 — Identify Boundaries and Call Paths

For local variables, scope is usually narrow. For public methods, package-exported classes, handlers, or feature branches, scope may extend beyond the repository. List callers, supported versions, historical data, configurations, and how the code is instantiated.

### Step 3 — Use Static Tools to Build a Candidate List

In a TypeScript project, the following tools can help when configured appropriately:

- **TypeScript compiler:** options like **noUnusedLocals** and **noUnusedParameters** help detect certain unused declarations/parameters; control-flow analysis can warn about unreachable conditions or branches in specific situations.
- **ESLint/linters:** rules for unused variables, imports, or expressions can provide extra signals. Rules, exceptions, and code-generation setups vary by project.
- **IDE Find References/Call Hierarchy:** locates static references and call sites, aiding analysis of method visibility.
- **Text search:** locates method names, configuration strings, routes, events, and job IDs that static analyzers might not trace.
- **Build/tree-shaking reports:** show whether code is included in a particular bundle, though absence from one bundle does not prove it is unneeded in another target.

Examples of illustrative search commands, **not results run against a real repository**:

~~~bash
rg -n "legacyLanguage|makeLegacyMarker" src
rg -n "Reflect|getMethod|registry|handlerName" src
rg -n "enableLegacyExport|legacyExport" src
~~~

Finding zero matches does not guarantee there are no out-of-repository consumers or runtime-generated configuration strings. Combine static analysis with architectural knowledge and runtime evidence.

### Step 4 — Check Control Paths and Side Effects

For an "unused" line, separate **return value** from **evaluation behavior**. For an "unexecuted" branch, check whether it is blocked by solid logic or merely untested. For a statically uncalled function, inspect registries, HTTP routes, DI, reflection, and job schedules.

Key questions:

1. Does removing the code alter the output or errors returned to callers?
2. Does it alter the count or order of data writes, event emissions, audits, or permission checks?
3. Does it change object lifetimes, transactions, or locks?
4. Does it affect the API of supported consumers?
5. Is the old branch still needed for data migrations, rollbacks, or events from earlier versions?

### Step 5 — Record a Baseline, Delete in Small Increments

Place tests at the public contract and critical error paths before making edits. Where appropriate, compare before/after outputs on representative datasets; add tests for edge cases and older versions. Delete a small group, inspect the diff, and verify before proceeding.

If a bug or policy change is discovered, **separate the bug fix/feature change from the refactoring**. Do not alter business rules simply because dead-code cleanup revealed an inconsistency.

### Step 6 — Monitor After Deployment

For methods or feature flags with runtime consumers, phased rollout, appropriate telemetry, deprecation notices, and a rollback plan may be necessary. Remove compatibility paths only when there is evidence that the support scope has changed. A branch not appearing in short-term logs is insufficient on its own to conclude users no longer exist.

## 8. Do Not Equate "No Coverage" with "Unused"

Coverage tells you which code executed **during a specific test suite or measurement run**. A branch that runs only when a quota is exceeded, when processing a refund, during a month-end job, or when a dependency fails may not appear in routine tests.

| Evidence | What Can Be Concluded? | What Cannot Be Concluded Alone? |
| --- | --- | --- |
| Compiler warns of unused local variable | No recognized references within the analyzed scope | That the entire initializer can be safely removed |
| IDE reports method has 0 callers | No static calls visible within the indexed scope | That reflection, plugins, or out-of-repo callers do not exist |
| 0% coverage on a branch | The branch did not run during that measurement | That the branch is unreachable or no longer required |
| Feature flag always false in staging | Staging currently does not take that branch | That production, tenants, or other versions do not use it |
| Logs show no old API calls for a period | No calls observed within that instrumented scope and window | That no offline clients, rare jobs, or legacy data exist |
| Contract tests remain green after deletion | The tested behaviors still pass | That all behaviors and all consumers remain compatible |

**The best evidence is usually a combination**: code analysis, contract documentation, owner confirmation, tests, runtime observation, and deployment data. Confidence must be proportional to the hazard of deleting.

## 9. Measuring Benefits and Risks After Removing Redundant Code

Deleting many lines does not automatically prove a better design. Look at:

| Metric/Observation | Practical Value | Caveat |
| --- | --- | --- |
| Number of branches and paths to understand | Has cognitive complexity decreased? | Do not trade off by deleting necessary error handling |
| Number of unused declarations/methods | Has stale code decreased? | Count only verified candidates, not compatibility APIs |
| Number of affected callers or config points | How wide is the blast radius of change? | Dynamic callers may not appear in static analysis |
| Time to modify an equivalent requirement | Is it easier to understand and less risky? | Influenced by requirement difficulty and team skill |
| Regressions after the change | Did it unintentionally break contracts? | No immediately reported bugs does not prove absolute safety |
| Invocation frequency of the old path | Is a compatibility path still active? | Requires an observation window long enough for rare jobs and offline users |

The goal is **reducing unneeded code within a protected contract scope**, not hitting "zero dead code" by removing rare but critical handlers.

## 10. Relationship with Other Code Smells

| Code Smell | How Might Dead/Redundant Code Relate? | What Should Not Be Done Mechanically? |
| --- | --- | --- |
| **Long Method** | Temporary variables, old branches, and unneeded steps make the function hard to read | Delete every lightly tested branch or reorder side effects |
| **Large Class** | Class accumulates old methods, unused fields, and many adapters | Delete public methods/extension points just because the IDE reports few callers |
| **Duplicate Code** | One copy of a rule may no longer be used, or two branches repeat the same result | Merge/delete before confirming the source of truth and callers |
| **Feature Envy** | Method reads lots of external data; some parameters become redundant after Move Method | Remove parameters/methods still required by a framework |
| **Shotgun Surgery** | Old checks are duplicated across modules, forcing every change to touch multiple places | Bulk-delete without checking individual boundary contracts |

For example, after Extract Class, an old method in the original class may simply delegate:

~~~ts
interface BillingService {
  calculateTotalVnd(orderId: string): number;
}

class LegacyBillingFacade {
  constructor(private readonly billing: BillingService) {}

  calculateTotalVnd(orderId: string): number {
    return this.billing.calculateTotalVnd(orderId);
  }
}
~~~

If **LegacyBillingFacade** is a supported API, the forwarding method is not dead code simply because it contains no business logic. Its role is **preserving compatibility**. When to remove it is an API lifecycle decision, not merely a code-length decision.

## 11. Common Mistakes

**Deleting the entire statement when only the result variable is unused.** The call may send emails, log, audit, write to a database, or throw errors. Check side effects first.

**Relying solely on text search or Find References.** Reflection, plugins, method names in configs, event routers, and package consumers may sit outside static analysis scope.

**Deleting public methods just to silence lint warnings.** This can break calls in released libraries or framework contracts. Consider keeping an adapter or deprecation path.

**Treating an uncovered branch as dead.** Very rare conditions may be essential error handling or recovery paths.

**Trusting type annotations instead of runtime validation.** JSON, JavaScript, and legacy data can supply values outside a union; fallback branches are sometimes still required.

**Combining refactoring and business policy changes in one PR.** This makes it difficult to determine which difference was intentional if tests fail.

**Keeping everything out of fear of deleting.** Failing to remove verified dead code also has a cost: increasing complexity, onboarding time, and the chance that newcomers mistakenly edit old paths. Use an evidence-based decision process rather than keeping code indefinitely just because it is named **legacy**.

## 12. Case Exercises

### Scenario A — Unused Variable Whose Operation Has an Effect

~~~ts
const ignored = paymentGateway.capture(paymentId);
return { success: true };
~~~

**Question:** Does the unused-variable warning on **ignored** mean the line can be deleted? What needs to be checked?

**Hint:** No. **capture** may be a payment operation with side effects and may throw errors. If the result is not needed, only the binding can be dropped while retaining the call, but async/Promise semantics must be checked: is **await** required to preserve ordering and error propagation under the current contract? Do not arbitrarily add or remove **await** as a harmless refactoring if behavior would differ.

### Scenario B — Public Parameter Dropped from Logic

A library provides **generateLabel(orderId, locale)**, yet for two years has supported only one language. The IDE reports **locale** is unused; many clients still have old library versions installed.

**Question:** What problems could immediate parameter removal cause? When is removal allowed?

**Hint:** Consumers may still pass two arguments; changing the signature can affect type/source compatibility, ABI, or reflection depending on the environment. Review the contract and support adapters/deprecation. Remove only when the versioning policy and consumer scope permit.

### Scenario C — Method "Nobody Calls"

A worker has a **runMonthlySettlement** method that does not appear in the call graph; the job config stores this method name as a string and runs only on the last day of the month.

**Question:** What additional evidence is needed before deleting it?

**Hint:** Check the scheduler, actual configuration, monthly schedule, backlog data, reflection/runtime registration, and business owner. Coverage from weekday tests carries no weight to disprove the job is still in use.

### Scenario D — Branch for Status Outside the Union

TypeScript code handles **status: "NEW" | "PAID"** and has an **"UNKNOWN"** fallback branch. A team proposes deleting the fallback because the compiler sees all statuses are handled.

**Question:** Is deletion always safe?

**Hint:** No. TypeScript does not check JSON data at runtime; v1 data or JavaScript callers could pass other statuses. If data is already validated at the boundary, the fallback may be a candidate; if it serves as the contract for invalid data, removing it may alter behavior.

### Scenario E — Long-Disabled Feature Flag

The **if (enableLegacyExport)** branch does not run in tests or staging. An older version of a partner system might still require the legacy format during a rollback.

**Question:** Is there sufficient basis to delete the branch? What process do you propose?

**Hint:** Not yet. Verify rollback support commitments, remaining clients/partners, a sufficiently long observation window, and backlogged data. After finalizing an end-of-support date, add tests, deprecate, and roll out in phases; when removing the branch, update documentation and monitor errors.

## 13. Pre-Deletion Checklist

1. **Signal type:** Is this an unused variable/parameter/method, an unreachable branch, or logic redundant only in certain scenarios?
2. **Evidence:** Have I proved it is unneeded, or merely observed that tests/IDE found no usage?
3. **Contracts:** Are there out-of-repo callers, public APIs, reflection, configs, plugins, schedulers, or historical data?
4. **Side effects:** Does computing the value involve I/O, auditing, exceptions, getters, constructors, setters, locks, or state changes?
5. **Boundary conditions:** Is the removed branch needed for rare errors, out-of-domain values, older versions, or per-environment feature flags?
6. **Inputs/outputs:** Do values, ordering, types, formatting, error codes, and side effects remain intact per the contract?
7. **Testing:** Are there baseline, caller, integration/contract, and appropriate error-path tests?
8. **Compatibility:** If removing an old API/flow, is there a deprecation, migration, monitoring, and rollback plan?
9. **Goal:** Does deleting genuinely reduce maintenance risk, or merely inflate deleted line counts?
10. **Change classification:** If a contract change or bug fix is needed, has it been separated from pure refactoring?

## Key Takeaways

- **Code with no static references, no coverage, or low call frequency is not necessarily dead code.** Runtime scope, reflection, configuration, out-of-repo consumers, and feature flags all matter.
- **Inspect both the expression and the binding.** Removing an unused variable may be safe; removing an initializer with side effects or exceptions can break contracts.
- **Public parameters/methods may need to stay for compatibility**, even if internal implementations no longer need them.
- **Delete branches only with evidence about input domains and control flow**, not inferred from type annotations or low-coverage test runs.
- **Choose refactorings based on evidence** from code, tests, specifications, change history, and operations. The goal is reducing unnecessary responsibilities and complexity while preserving behavior, not deleting as many lines as possible.
