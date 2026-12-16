# Identifying Dead Code

## Lesson Objectives

In the **Dead and Redundant Code** chapter, **Dead Code** is a sign indicating that a portion of a program **no longer participates in the behaviors the system is required to perform**. It can be a statement that is never reached, a function with no remaining callers, a replaced feature branch, or a piece of code that exists solely as a legacy artifact of an older version.

However, concluding that something is "no longer used" is harder than seeing the IDE display **0 references**. An endpoint may be called from another application; a handler may be loaded by name as a string at runtime; a job may run only at the end of the month; a code segment behind a feature flag may be active only in one environment. Deleting these parts by mistake can cause incidents, even when the build and unit tests remain green.

This lesson aligns with the approach of identifying **code smells** such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to evaluate responsibilities and maintainability. Instead of deleting code mechanically, we use **context, evidence from code and runtime, contracts, tests, and metrics** to conclude whether it can be safely removed.

After this lesson, you can:

- Distinguish between **unreachable code**, **unused code**, **dead store**, **obsolete code**, and **redundant code**.
- Analyze **reachability** from real entry points, not only from static calls.
- Identify signs that are insufficient to draw a conclusion, especially mechanisms like **reflection, dynamic loading, dependency injection, routes, events, cron jobs, and feature flags**.
- Build an evidence dossier and assess risk before deleting code suspected of being unused.
- Use characterization, regression, contract, and integration tests to verify the impact area.
- Choose between **Delete Dead Code**, separating old versions/paths, deferring removal, or continuing to monitor evidence.

## 1. What Is Dead Code, and Why Must It Be Defined Precisely?

In code review practice, the phrase "dead code" is often used for several different situations. To diagnose accurately, it is necessary to distinguish:

| Type | Interpretation | Example | Initial Certainty Level |
| --- | --- | --- | --- |
| **Unreachable code** | No valid control-flow path reaches the statement under known assumptions | A statement placed immediately after an unconditional `return` | Usually easy to prove locally |
| **Unused declaration** | Function, variable, class, or export with no references found | A private function with no static call sites | **Not yet** certain there is no dynamic usage |
| **Dead store / dead assignment** | Assigning a value that is never read before being overwritten or reaching the end of its lifetime | Assigning `subtotal = 10` then assigning `subtotal = 20` before reading | Requires checking setters/side effects and control flow |
| **Obsolete code** | Code for an old rule or feature that is no longer part of current requirements | A branch supporting a discontinued promotion program | Requires confirming product status, timing, and historical data |
| **Redundant code** | Code that executes but adds no meaningful result under the contract | A repeated check that is already guaranteed earlier | Not synonymous with unreachable; deleting may change errors/order |
| **Dormant/rarely executed code** | Code that rarely runs or is temporarily disabled but still serves a purpose | Incident recovery handler, seasonal campaign, migration | **Not by default** dead code |

**Dead Code does not mean infrequently executed code or untested code.** A disaster recovery branch that has not run in 180 days can be critically important; conversely, an unexecutable statement after `return` can be deleted without measuring traffic.

### Core Question

> Across the configurations and scenarios the system **is obligated to support**, is there still a valid path leading to this code, or does any component depend on its contract?

The question above has two parts:

1. **Runtime reachability:** from a supported entry point, can the code be executed?
2. **Dependency reachability:** even if it does not execute in the system under observation, does any client, plugin, build tool, migration, or contract still use it?

To delete safely, both must be examined, rather than merely counting how many call sites the IDE finds.

## 2. Clear Identification Example: Unreachable Statement

Consider a TypeScript function:

```ts
function normalizeScore(score: number): number {
  if (!Number.isFinite(score)) {
    throw new Error("INVALID_SCORE");
  }

  return Math.max(0, Math.min(100, score));

  // No path reaches here.
  console.log("Normalized score", score);
}
```

Here `console.log` is placed **after an unconditional `return`** in the same block. Given this control flow, the statement cannot be reached. This is a relatively certain **unreachable code** candidate, because the evidence lies directly within the control structure.

Similarly:

```ts
function classifyStatus(status: "ACTIVE" | "LOCKED") {
  if (status === "ACTIVE") {
    return "CAN_LOGIN";
  }

  if (status === "LOCKED") {
    return "DENIED";
  }

  // Given the declared union type and validated data,
  // this branch does not occur.
  return "UNKNOWN";
}
```

However, the second example is **only certain under specific assumptions**: that runtime data truly belongs only to those two values, is not cast via `as`, or received as an unvalidated JSON payload. If an unexpected value can arrive from an API, the `UNKNOWN` branch can still execute. TypeScript only checks types at compile time; it does not automatically validate all external data at runtime.

**Takeaway:** Static evidence is conditional. Always state the conditions that make a piece of code truly unreachable, instead of deleting a fallback because "the type says there are no other cases."

## 3. Unused Code: Seeing No References Is Not Enough to Delete

Example:

```ts
function calculateLegacyFeeVnd(amountVnd: number): number {
  return Math.round(amountVnd * 0.05);
}
```

If searching within a module finds no call sites, the function may be outdated. But if it is exported, a client in another package might be using it. If the class containing the function is loaded by name from a registry or plugin system, static search can easily miss it as well.

Compare two situations:

| Situation | What does "Find References" see? | What needs verification? |
| --- | --- | --- |
| Private function, not exported, not referenced as a callback, no reflection mechanism | Possibly 0 references | Does the build have special bundling; is the function called indirectly? |
| Function exported from a public package | Possibly 0 references **in the current repo** | Are there external clients, plugins, scripts, or old versions still using it? |
| Method registered by a framework via decorator or string name | Possibly no normal caller visible | Route/handler configuration, metadata, runtime registry |
| Handler used only in compatibility tests or migrations | Possibly rare references | Is the migration path or recovery procedure still supported? |

**Keep a clear distinction between "no references found" and "no users exist."** Searching is one source of evidence, not an absolute proof for distributed systems.

## 4. Reachability Model: From Which Entry Points?

A program does not have only a `main()` function. Entry points can include:

- HTTP routes, RPC endpoints, WebSocket handlers.
- CLI commands, batch tools, job schedulers, or cron jobs.
- Event consumers, message queues, webhooks.
- Framework hooks, dependency injection, plugins, or service loaders.
- Tests or migrations using components that still have a support contract.
- Exported APIs used by other applications, extensions, or partners.

When analyzing reachability, you can draw a graph:

```mermaid
flowchart TD
    R["Supported entry points"] --> A["HTTP API"]
    R --> B["Scheduled job"]
    R --> C["Event consumer"]
    R --> D["External package / plugin"]
    A --> E["Enrollment application service"]
    B --> E
    C --> F["Legacy event handler"]
    D --> G["Dynamically loaded handler"]
    E --> H["Current fee policy"]
    E -. "no static call visible" .-> I["Legacy fee policy?"]
    F --> I
```

The dashed line in the diagram is **a hypothesis to be verified**, not a certainty that a method is or is not being called. The goal is to list possible paths, then confirm them via code, configuration, registries, contracts, and runtime observation where appropriate.

### How to Read the Graph

- A node with no path from `main` can still be called from a **job or event**.
- A handler not visibly called in internal code can be triggered by a framework via **metadata/decorators**.
- An API with no client in the repo is not necessarily useless if it is a **public contract**.
- A branch disabled by a feature flag in one environment may still be enabled in another environment or in a recovery procedure.
- Code meant for old migrations may not run often, yet still serve **upgrade paths from supported versions**.

One should distinguish between **entry points of the current build**, **entry points of the running system**, and **entry points across the entire supported product scope**.

## 5. Running Example: Legacy Code in a Course Enrollment System

Suppose an enrollment system has switched from a flat fee to a new policy. A service still contains the following code:

```ts
type Enrollment = {
  id: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  tuitionVnd: number;
};

async function confirmEnrollment(enrollmentId: string) {
  const enrollment = await enrollmentRepo.get(enrollmentId);
  if (!enrollment) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }

  const statusAtLoad = enrollment.status;

  if (statusAtLoad === "CONFIRMED") {
    return { status: "CONFIRMED" as const };
  }

  const payableVnd = newTuitionPolicy.calculate(enrollment.tuitionVnd);

  // Previously used the old fee calculation; currently unreferenced.
  const oldPayableVnd = Math.round(enrollment.tuitionVnd * 0.95);

  if (statusAtLoad === "CONFIRMED") {
    // This branch cannot run: returned above if CONFIRMED.
    await auditLog.write("Enrollment already confirmed");
  }

  await paymentGateway.charge({
    enrollmentId,
    amountVnd: payableVnd
  });

  await enrollmentRepo.markConfirmed(enrollmentId);

  return { status: "CONFIRMED" as const };
}
```

This snippet uses simplified TypeScript for illustration. It **does not fully describe** idempotency, transactions, retries, timeout handling, or concurrency control for two simultaneous confirmation requests. Those aspects must be examined separately if refactoring touches the payment flow.

### 5.1. Classifying Each Suspect Point

| Location | Sign | Initial Assessment |
| --- | --- | --- |
| `oldPayableVnd` | Computes a value that is never read | **Unused local / dead calculation** candidate |
| Second `if (statusAtLoad === "CONFIRMED")` | Checks a state already ruled out by an earlier `return` | **Unreachable branch** candidate |
| `newTuitionPolicy.calculate(...)` | Computes the amount to be charged | **Active**; do not delete just because an old calculation is nearby |
| `paymentGateway.charge(...)` | Performs a side effect | **Cannot** conclude dead just because the return value is unused |
| `enrollmentRepo.markConfirmed(...)` | Mutates persistent state | **Cannot** consider redundant just because the return value is unread |

Note: `oldPayableVnd` is a pure arithmetic computation in this illustration, so deleting the expression loses no side effects. However, if it were replaced by:

```ts
const oldPayableVnd = await legacyBillingService.fetchFee(enrollment.id);
```

then even though `oldPayableVnd` is never read, **the call** may have I/O, logging, cache updates, or other effects. "Unused result" **does not mean** "unused operation." Purity must be verified before deleting a call.

### 5.2. A Provable Small Refactoring Step

After confirming that the duplicate branch is truly unreachable within the scope of `statusAtLoad` and the old calculation has no side effects, we can remove the two unused parts. The remainder keeps its order:

```ts
async function confirmEnrollment(enrollmentId: string) {
  const enrollment = await enrollmentRepo.get(enrollmentId);
  if (!enrollment) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }

  const statusAtLoad = enrollment.status;

  if (statusAtLoad === "CONFIRMED") {
    return { status: "CONFIRMED" as const };
  }

  const payableVnd = newTuitionPolicy.calculate(enrollment.tuitionVnd);

  await paymentGateway.charge({
    enrollmentId,
    amountVnd: payableVnd
  });

  await enrollmentRepo.markConfirmed(enrollmentId);

  return { status: "CONFIRMED" as const };
}
```

Benefit of this step: the function no longer has a distracting calculation or an unreachable branch, making the success path easier for readers to follow. However, **do not conclude the payment flow is already safe**; invariants around retries and concurrency must still be verified against actual requirements.

### 5.3. Do Not Rush to Delete Everything Named "Legacy"

Suppose the system has a reconciliation feature for invoices created before the new policy took effect. A `legacyFeePolicy` might still be needed to reconstruct or verify old transactions. In that case:

- The old fee function inside the new enrollment flow may be dead code.
- The old policy version in the reconciliation system may be **legitimately in use**.
- A job processing backlogged transactions might need that exact old version, even if it does not run daily.

The same algorithm does not necessarily share the same **lifecycle and contract**. Define the scope before deleting.

## 6. Common Sources of "False Positives"

### 6.1. Reflection, Decorators, Dependency Injection, and Plugins

A framework can discover routes or commands via metadata without calling the method directly from application code. A plugin engine can load classes from configuration:

```ts
// Illustrates the concept, not a specific framework API.
const processorName = jobConfig.processorName;
const processor = await processorRegistry.resolve(processorName);
await processor.run(jobConfig.payload);
```

An implementation's `run()` method may not appear in the static call graph under its concrete class name. Searching only for `LegacyProcessor.run` easily leads to a wrong conclusion. You need to inspect **the registry, deployment configuration, metadata, and list of supported jobs**.

### 6.2. Feature Flags and Build Configurations

```ts
if (featureFlags.enableLegacyEnrollmentFlow) {
  return runLegacyEnrollment(request);
}

return runNewEnrollment(request);
```

If the flag is currently `false` in the development environment, that does not prove the legacy branch is dead in production, staging, another tenant, or a rollback mechanism. You must confirm:

- The value and **configuration source** in all relevant environments.
- Whether any tenant/cohort/client version is still assigned to the old branch.
- Whether the flag is used for experimentation, rollout, recovery, or special operations.
- The flag removal policy: who decides, based on what evidence, and when rollback is no longer needed.

If a variable is declared `const false` across **every supported build**, static evidence is stronger; you still need to check that no other build variants exist.

### 6.3. Public APIs, Libraries, and Out-of-Repository Consumers

An export may have zero references within the library's own repository because its users are **external**. Deleting it can cause a breaking change for the package or SDK.

Look for contracts, public documentation, version history, deprecation policies, and consumer information. When evidence is insufficient, prefer **marking it as suspect** rather than asserting it is safe to delete.

### 6.4. Scheduled Jobs, Migrations, and Emergency Procedures

Code that runs on the last day of a quarter, during data recovery, or in migrations from older versions may not appear in short-term traces. Check schedules, runbooks, and supported version ranges before removing it.

### 6.5. Tree-Shaking and Side-Effect Imports

In JavaScript/TypeScript, a module can be imported solely to **register handlers or run initialization code**:

```ts
// Imported only to trigger handler registration inside the module.
import "./register-payment-handlers";
```

Seeing no used bindings **does not mean the import is useless**. Depending on the bundler and `sideEffects` metadata, tree-shaking may retain or drop the module. Understand the build mechanism and initialization contract before removing such an import.

## 7. Gathering Identification Evidence: Static, Dynamic, and Business

A sound diagnostic process uses **multiple independent sources** and explicitly records the limits of each source.

| Evidence Source | Good at Detecting | Insufficient to Assert |
| --- | --- | --- |
| **Compiler/linter** (unused local, unreachable) | Unread variables, redundant imports, code after `return`, certain unreachable branches | Dynamic users, public contracts, or other environments |
| **Find References / call graph** | Direct callers, imports, internal dependencies | Out-of-repo consumers, reflection, string lookups |
| **Build artifact / bundle analysis** | Whether code is included in a configuration's artifact | Being bundled does not mean it will run; other builds may differ |
| **Test coverage** | Which branches are executed by the existing test suite | 0% coverage does not prove dead; missing tests can still omit real features |
| **Runtime tracing / logs** | Positive proof of **having executed**, frequency, and call source | Not observed does not mean never executed |
| **Deployment/feature flag config** | Which branches can be enabled per environment/cohort | Does not always prove future configs or rollbacks are obsolete |
| **Change history and bug reports** | Replaced features, places that caused bugs or preserved compatibility | Old commits may lack current business context |
| **Product owner / integration contracts / runbooks** | Supported business paths, operational ownership, deprecation policy | Must be cross-checked against actual deployments and versions |

**Positive evidence is stronger than absence within an observation window.** If a trace shows a handler ran last week, concluding "unused" is wrong. If traces show no runs over a week, the conclusion is still uncertain.

### Distinguishing Three Evidence States

- **Proven unreachable within a defined scope:** e.g., a statement after an unconditional `return`, or a contradictory condition verified within the same control flow.
- **No users found within the inspected scope:** e.g., 0 references and no traces in one environment; the status remains **not comprehensively verified**.
- **Confirmed end of support:** business stakeholders, system owners, and contracts all state the old path has reached end-of-life; there is a basis for scheduling removal.

Do not lump these three states under a single generic label "dead."

## 8. Set Scope Boundaries Before Concluding

The same function may be dead in a new release, yet still meaningful in an old recovery tool or when running migration tests. Therefore, a conclusion should include **scope**:

> "In production build version X, with the confirmed set of supported feature flags and entry points, there is no valid path to function Y."

This statement is more rigorous than:

> "Function Y is no longer used."

A short **evidence ledger** helps during review:

| Field | Example Entry |
| --- | --- |
| **Candidate** | `legacyEnrollmentValidator` |
| **Reason for suspicion** | No static callers in the current package |
| **Inspected scope** | HTTP routes, job registry, event handlers of currently supported releases |
| **Exceptions to check** | Partner plugins, migration CLI, rollback feature flag |
| **Evidence** | Static analysis results; config/versions; owner confirmation; tests/traces |
| **Risk if deleted by mistake** | Enrollment failure through a channel or older version |
| **Status** | `OPEN`, `VERIFIED_UNUSED`, `IN_USE`, or `DEFERRED` |
| **Removal criteria** | Complete consumer, contract, and rollback checks per process |

Avoid marking `VERIFIED_UNUSED` simply because a tool reports "unused." **Verification rigor must match the risk level**.

## 9. Assessing the Risk of Accidental Deletion

Not every suspected dead snippet carries the same consequences. Deleting an unread local variable is very different from deleting an endpoint or a refund handler.

| Risk Tier | Example | Preferred Approach |
| --- | --- | --- |
| **Low, local scope** | Unused pure expression, unreachable statement after return | Verify control flow, delete in a small step, run relevant tests |
| **Medium, module scope** | Private helper with no callers but affected by DI or callbacks | Search for dynamic references, check registries, test integration paths |
| **High, system contract** | Public export, route, event consumer, scheduled job | Confirm owners/consumers, compatibility, deprecation plan |
| **Very high, special operations** | Recovery, migration, historical data processing, payments | Review runbooks, data, rollback, and require audit before removal |

Risk can be evaluated across four dimensions: **likelihood of a wrong conclusion**, **consequence if wrong**, **early detectability**, and **recoverability**. This is a qualitative framework, not an absolute scoring formula.

For example: deleting an old API with zero traffic for 30 days can still carry high risk if a partner calls that API only once per quarter.

## 10. Testing Before Deletion: What Needs to Be Proved?

Tests are one source of evidence, but **do not replace reachability and contract analysis**. For a change that solely removes dead code, the desired criterion is typically that **observable behavior of supported paths remains unchanged**.

| Goal | Verification Check |
| --- | --- |
| No behavior change in the function containing the deleted code | Unit/characterization tests for success and error paths |
| No broken callers, callbacks, or DI | Integration tests at relevant entry points |
| No broken APIs/events/schemas | Contract tests and cross-checks with supported clients |
| No deleted valid rollout branches | Check feature flag configurations and supported build variants |
| No broken migrations/recovery | Tests or drills for the corresponding upgrade/recovery procedures |
| No changed side effects | Test I/O order, persisted data, emitted messages, retries, and errors |
| No dropped rare functionality | Run tests for special scenarios and verify with runbooks/owners |

### Example Tests Preserving the Enrollment Flow

```ts
// Illustrative pseudocode: do not call real payments in unit tests.
test("confirmed student is not charged again", async () => {
  enrollmentRepo.get.mockResolvedValue({
    id: "E-42",
    status: "CONFIRMED",
    tuitionVnd: 100_000
  });

  const result = await confirmEnrollment("E-42");

  expect(result.status).toBe("CONFIRMED");
  expect(paymentGateway.charge).not.toHaveBeenCalled();
  expect(enrollmentRepo.markConfirmed).not.toHaveBeenCalled();
});

test("unconfirmed enrollment goes through the current policy", async () => {
  enrollmentRepo.get.mockResolvedValue({
    id: "E-43",
    status: "PENDING",
    tuitionVnd: 100_000
  });
  newTuitionPolicy.calculate.mockReturnValue(90_000);

  await confirmEnrollment("E-43");

  expect(paymentGateway.charge).toHaveBeenCalledWith({
    enrollmentId: "E-43",
    amountVnd: 90_000
  });
});
```

These are **mock-based illustrative tests**; they do not prove the payment system has idempotency or handles gateway timeouts properly. If changes touch transactions, concurrent requests, or retries, appropriate integration tests are needed.

### Why Coverage Must Not Be Used as "Proof for Deletion"

A function with **0% line coverage** may simply indicate a testing gap. It does not prove the function is never called in production. Conversely, a thoroughly tested function may already have been retired in the real product.

Coverage must be placed alongside the **call graph, runtime entry points, contracts, and feature lifecycle**.

## 11. Distinguishing Dead Code Deletion from Behavior Changes

Some actions look like "code cleanup" but actually alter the contract:

- Removing a `catch` block that previously mapped an error into a specific response.
- Deleting a "redundant" condition that determines **error code precedence** when multiple inputs are invalid.
- Deleting a call whose return value is unused, when it performs **logging, metrics, or I/O**.
- Removing a "legacy" branch before the client compatibility window has ended.
- Removing a fallback for external data out of trust in a declared TypeScript union type.
- Deleting a migration script because it is "no longer used" while upgrades from older versions remain supported.
- Removing a side-effect import used to register handlers.

In these cases, **reclassify** the work: are you deleting dead code, fixing a bug, changing an API, discontinuing a feature, or changing an operational procedure? Each type requires its own evidence and acceptance criteria.

A **pure refactoring** must not silently alter business rules. If removing code means deleting a currently supported capability, treat it as an intentional **product change**, not merely resolving a code smell.

## 12. Choosing a Treatment Based on Certainty

| Confirmed Sign | Potentially Appropriate Treatment | Preconditions Before Execution |
| --- | --- | --- |
| Statement after unconditional `return` | **Delete Dead Code** | No control flow reaches it and no change to syntax/side effects in the rest |
| Pure local computed and discarded | **Remove Unused Variable/Calculation** | Value and computation have no side effects; unrelated to observability |
| Private function with no users | Delete the function and obsolete tests | Checked dynamic calls, metadata, codegen, and relevant entry points |
| Code behind a retired feature flag | **Remove Flag and Old Branch** | Owner confirms no rollback/cohorts remain, environments align, rollout tests pass |
| Old export or endpoint | **Deprecate/Version/Remove** per process | Consumers, compatibility, and removal plan confirmed |
| Old logic serving only historical data | **Keep policy version or snapshot** if contract remains | Do not delete because of the name `legacy`; check data and reconciliation obligations |
| Two blocks producing the same result | **Not necessarily dead code**; may be Duplicate Code | Verify both paths have callers and identical semantics before merging |

Do not try to bundle "delete redundant code" with "major architectural overhaul." Small, evidence-backed steps are usually easier to verify and revert.

## 13. A Safe Process for Identifying and Handling Dead Code

```mermaid
flowchart TD
    A["Detect Dead Code candidate"] --> B["Classify: unreachable / unused / obsolete / redundant"]
    B --> C["Define product scope and supported entry points"]
    C --> D["Check static callers, dynamic registries, config, consumers"]
    D --> E{"Evidence of a valid usage path?"}
    E -- "Yes" --> F["Keep code or define replacement plan"]
    E -- "Unclear" --> G["Record unknowns; ask owner; test/observe further"]
    G --> D
    E -- "No, sufficient basis" --> H["Protect behavior and contracts with appropriate tests"]
    H --> I["Delete minimal scope"]
    I --> J["Readback / diff / test / impact review"]
    J --> K["Record decision and evidence limits"]
```

Implementation workflow in a pull request:

1. **State the candidate and reason:** "Second branch checks the same status after return" is better than "old redundant code."
2. **Classify the evidence:** local unreachability, unused reference, or end-of-life feature? Do not conflate cases.
3. **Bound the support scope:** environments, tenants, API versions, builds, plugins, jobs, migrations, and out-of-repo consumers where relevant.
4. **Search for usage paths:** IDE references, linters, imports, routes, events, registries, configs, and public visibility.
5. **Cross-check docs/owners:** is the old code still supported, or used for rollback or reconciliation?
6. **Choose verification checks:** from unit tests for locals to contract/integration tests and recovery drills for system-level code.
7. **Delete the minimal scope:** avoid mixing deletion with bug fixes, data model changes, or transaction changes.
8. **Inspect the diff and run relevant tests:** confirm no change to results, error codes, side effects, schemas, or supported runtime paths.
9. **Document the rationale:** why there is sufficient basis to conclude it is unused, which configurations were checked, and remaining risks.
10. **Monitor post-deployment when required:** for changes involving routes/handlers, use observability and a rollback plan per operational procedures.

### Short Pre-Deletion Checklist

- [ ] Distinguished **unreachable** from **no references found**.
- [ ] Scanned entry points beyond static calls: APIs, events, jobs, plugins, CLIs, migrations.
- [ ] Checked relevant build variants, environments, tenants, and feature flags.
- [ ] Confirmed no supported clients or contracts are broken.
- [ ] Evaluated side effects, exceptions, state, and execution order.
- [ ] Have tests or evidence commensurate with the risk level.
- [ ] Described the change accurately as dead code removal, or intentional deprecation/end-of-support if that is its true nature.

## 14. Measuring the Value of Dead Code Cleanup

Lines deleted do **not** directly equal design quality. When truly unneeded code is safely removed, the benefits may lie in:

- Fewer branches that could mislead readers about **which policy path is currently active**.
- Fewer places to search and update when modifying a feature.
- Reduced security/bug inspection surface for code that no longer needs support.
- Reduced configuration or complexity from expired feature flags.
- Less confusion in tests and documentation about which behaviors are still committed.

Additional metrics and signals to observe:

| Metric or Signal | How to Use | Caution Required |
| --- | --- | --- |
| Static reference count | Locate candidates | Does not cover dynamic or out-of-repo usage |
| Execution frequency from traces | See actual active paths | Not running during an observation window does not prove unneeded |
| Number of builds/flags still containing the code | Review support scope | Configuration may differ by tenant/version |
| Number of coexisting policies and paths | Assess risk of confusing old/new rules | Some old policies are needed for historical data |
| Review/onboarding time for a flow | Assess maintainability after cleanup | Influenced by many other factors; hard to attribute directly |
| Regressions around the code area | Assess safety of the change | No observed bugs does not prove absolute safety |

**Do not set a target like "reduce lines of code by 20%"** if it incentivizes deleting unverified components. The goal must be **reducing responsibilities and distracting branches without breaking system commitments**.

## 15. Relationship to Other Code Smells

Dead Code frequently appears alongside other smells and is sometimes confused with them:

- **Long Method:** a function contains unreachable branches and unused values, forcing readers to trace phantom paths. Removing proven unreachable branches can clarify the main flow; do not delete rare error branches.
- **Large Class:** a class retains many methods from discontinued features, bloating responsibilities and APIs. Check dynamic callers and stored data before removing an entire group.
- **Duplicate Code:** two implementations may both be in active use; one cannot be called "dead" just because a similar newer one exists. Distinguish true replacements from historical policies.
- **Feature Envy:** a method appears to manipulate data from another class extensively; moving the method before confirming it is still used can be wasted refactoring. Yet do not assume a suspicious method is useless merely because it is hard to understand.
- **Shotgun Surgery:** a discontinued branch still appears across multiple layers, forcing changes to a new policy to touch scattered files. Removing it can shrink the blast radius, but all usage paths must be verified.
- **Comments Masking Problems:** a comment like "legacy – do not touch" may be outdated, or it may protect an obscure compatibility contract. Verify the rationale rather than deleting by label.

An overarching lesson: **length, the name "legacy," and the absence of visible callers are investigation signals; evidence about contracts and reachability decides whether deletion is warranted**.

## 16. Practice Exercise

Consider a course transaction system with the following code:

```ts
type CoursePayment = {
  id: string;
  status: "NEW" | "PAID" | "FAILED";
  amountVnd: number;
};

async function processCoursePayment(payment: CoursePayment) {
  if (payment.status === "PAID") {
    return { accepted: true };
  }

  const amountVnd = payment.amountVnd;
  const oldFee = Math.round(amountVnd * 0.02);

  if (payment.status === "PAID") {
    return { accepted: true };
  }

  await gateway.charge(payment.id, amountVnd);
  await paymentRepo.markPaid(payment.id);
  return { accepted: true };
}
```

In another package, there is:

```ts
export async function runOldPaymentReconciliation(
  paymentId: string
): Promise<void> {
  // May be called dynamically by a reconciliation schedule or recovery tool.
  await reconciliationService.reconcile(paymentId);
}
```

And in the main service:

```ts
if (featureFlags.useLegacyPaymentHandler) {
  await runLegacyPaymentHandler(command);
} else {
  await runNewPaymentHandler(command);
}
```

Complete the following tasks:

1. **Classify the candidates:** what categories do `oldFee`, the second `status === "PAID"` check, `runOldPaymentReconciliation`, and the legacy flag branch belong to?
2. **Identify the strongest evidence** for the two local candidates and the limits of that evidence.
3. **List at least four places to check** before concluding the old reconciliation function or the flag branch is no longer used.
4. **Explain why** `paymentRepo.markPaid` is not dead code even though its return value is unused.
5. **Propose tests** for the already `PAID` payment path and the new payment path.
6. **State the risk** of deleting the flag branch while a tenant still has it enabled.
7. **Write a scoped conclusion** for `runOldPaymentReconciliation`, instead of saying broadly "no longer used."

### Reference Hints

- `oldFee` is a pure calculation candidate whose result is unused, assuming the exact snippet shown and no side effects.
- The second `status === "PAID"` check is an unreachable branch for **the value of `payment.status` in the illustration**, provided no intervening code mutates that value. In a real system, if state is mutable or has dynamic getters, further verification is needed before concluding.
- `runOldPaymentReconciliation` has `export` and its name refers to reconciliation; 0 static callers in the package is insufficient. Check the job scheduler, recovery CLI, config/registries, out-of-repo consumers, runbooks, and historical data support contracts.
- The feature flag branch is **code pending lifecycle verification**, not automatically dead code. Check flag values across environments, tenants, and rollback plans.
- `paymentRepo.markPaid` has a critical side effect even if the call returns `void` or its result is unused.
- Minimum tests: an already `PAID` payment is not charged; a new payment goes through the gateway and persists status per the confirmed contract. If the same payment can be processed concurrently or retried after a timeout, test at the appropriate integration layer.
- A good conclusion takes the form: "Across releases and configurations X/Y inspected, no entry point was found using the old reconciliation function; runbooks and external consumers still must be confirmed before removal." This states a **knowledge status**, not an absolute proof.

## 17. Key Takeaways

**Identifying Dead Code is the problem of proving what no longer needs to be executed within the supported system scope.** Local unreachable statements may be straightforward to conclude; exported functions, routes, jobs, plugins, migrations, and feature flag branches require broader evidence.

Before deleting, ask three questions:

1. **Is there any valid path that still executes or depends on this code?**
2. **What behaviors, side effects, or contracts could change if it is deleted?**
3. **What evidence and checks are sufficient to defend the removal decision within the right scope?**

Removing truly unneeded code reduces noise and maintenance cost. However, **rarely executed code is not dead code**, and accidentally deleting a recovery path or compatibility contract can be far more dangerous than temporarily keeping a branch marked for verification.
