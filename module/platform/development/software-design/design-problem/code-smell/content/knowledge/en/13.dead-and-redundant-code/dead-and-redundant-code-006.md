# Removing Code Incrementally with Test Evidence and Version History

An `if` branch that no longer appears in normal flows, a function with no static calls, or an API bearing a `Legacy` suffix is easily flagged as *dead code*. Yet deleting by mistake can break month-end jobs, un-updated clients, incident recovery paths, or order records written under an older policy. On the flip side, keeping every piece of code "just in case" leaves readers unsure which flow is active and makes small changes costly.

In the **Dead and Redundant Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson presents an **incremental code-removal** method grounded in evidence from execution paths, testing, contracts, and **version history**. The goal is reducing complexity without introducing bugs through hasty deletion. This mindset connects directly to diagnosing code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**: verify actual responsibilities and impact before refactoring, rather than relying solely on code shape.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **unreachable code**, **uncalled code**, **behaviorally redundant code**, **obsolete code**, **compatibility code**, and **historical code with preservation obligations**.
- Map callers across static imports, DI, reflection, routes, events, jobs, plugins, feature flags, and out-of-repository consumers.
- Use **characterization tests** to protect existing behavior before removing a branch.
- Cross-check **Git history, releases, schema versions, feature flags, and historical data** to assess remaining usage scope.
- Design a staged path **switch execution path → verify → end support → delete incrementally**, rather than performing one massive cleanup.
- Determine when a seemingly old component must still stay for compatibility, auditing, event replay, or rollback.
- Evaluate outcomes via defect evidence, edit scope, and maintainability, not merely lines of code deleted.

## 2. "Dead Code" and "Redundant Code" Are Not Identical

The categories below are often lumped together as dead code, yet the proof required to delete them and their associated risks differ sharply.

| Type | Example | What Must Be Proved Before Deletion |
| --- | --- | --- |
| **Unreachable code** | Statement after an unconditional `return` | No valid execution path reaches that segment; change does not affect side effects |
| **Unused private code** | `private` function uncalled in statically analyzed code | No dynamic calls, decorators, test hooks, runtime registries, or generated code |
| **Redundant code** (behaviorally redundant) | Conditional branch producing identical results to another branch | Both branches match in values, errors, side effects, and execution order |
| **Obsolete implementation** | Old pricing engine after launching a new policy | All consumers needing migration have moved; historical data no longer relies on old code |
| **Deprecated compatibility API** | Old function forwarding to the new API | Compatibility commitments have expired and no valid consumers remain |
| **Dormant code** | Feature behind a feature flag, seasonal job | Can it be re-enabled or run rarely? Who owns the decision? |
| **Generated / schema-owned code** | Class generated from an updated schema | Should edits target the schema/generator rather than the generated file? |

**Not running during an observation window** differs from **having no valid execution path**. A payment failure handler might not show up in last week's logs yet remain a mandatory part of the product. A job running on the last day of the year might never show up on daily dashboards.

Therefore, before deleting, state a clear **hypothesis**: "Segment X is no longer invoked by any supported versions across both normal paths and error paths." Only then gather evidence.

## 3. Small Example: Unreachable Code and Safe Assumptions

Consider:

~~~typescript
function normalizeQuantity(quantity: number): number {
  if (quantity < 0) {
    return 0;
    console.log("negative quantity"); // Unreachable.
  }

  return quantity;
}
~~~

The `console.log` statement sits after `return` and cannot execute in that branch. Removing this line does not alter the function's observable behavior at runtime. This is a relatively clear deletion candidate after confirming no special code-transformation tool relies on it.

However, compare with:

~~~typescript
function normalizeQuantity(quantity: number): number {
  if (quantity < 0) {
    auditInvalidQuantity(quantity);
    return 0;
  }

  return quantity;
}
~~~

In the second version, `auditInvalidQuantity` is a **potentially critical side effect**. You cannot remove the statement just because the final return value remains `0`. When diagnosing redundant code, inspect **overall behavior**, not merely return values.

Another case:

~~~typescript
function canCheckout(totalVnd: number, isActive: boolean): boolean {
  if (!isActive) return false;
  if (!isActive && totalVnd > 0) return false;
  return totalVnd >= 0;
}
~~~

After passing the first condition, `isActive` is guaranteed to be `true`, so the second condition can never hold. This is a straightforward candidate to delete **provided the expressions have no side effects**. Still, changing conditions that alter how non-standard numbers are handled may need additional tests if input data is not guaranteed. Small examples clarify mechanisms; do not generalize into "every branch flagged by an analyzer is safe to delete in every system."

## 4. Running Scenario: Legacy Shipping Fee Policy

Suppose an e-commerce application has a standard free-shipping rule for `GOLD` members. The system has had two policy versions:

| Policy | Standard Free-Shipping Condition | Illustrative Effective Period |
| --- | --- | --- |
| **v1** | `GOLD` and post-discount order value >= 300,000 VND | Orders finalized before the policy switch date |
| **v2** | `GOLD` and post-discount order value >= 500,000 VND | Orders finalized from the policy switch date onward |

In both hypothetical versions, `EXPRESS` delivery is not free. This is a teaching example, not a real company policy.

### 4.1. Code Before Rollout Completion

~~~typescript
type MemberTier = "REGULAR" | "GOLD";
type DeliveryType = "STANDARD" | "EXPRESS";

type ShippingFacts = Readonly<{
  tier: MemberTier;
  deliveryType: DeliveryType;
  afterDiscountVnd: number;
  baseFeeVnd: number;
}>;

function shippingFeeV1(facts: ShippingFacts): number {
  const free =
    facts.tier === "GOLD" &&
    facts.deliveryType === "STANDARD" &&
    facts.afterDiscountVnd >= 300_000;
  return free ? 0 : facts.baseFeeVnd;
}

function shippingFeeV2(facts: ShippingFacts): number {
  const free =
    facts.tier === "GOLD" &&
    facts.deliveryType === "STANDARD" &&
    facts.afterDiscountVnd >= 500_000;
  return free ? 0 : facts.baseFeeVnd;
}

function previewFee(
  facts: ShippingFacts,
  enableNewShippingPolicy: boolean
): number {
  return enableNewShippingPolicy
    ? shippingFeeV2(facts)
    : shippingFeeV1(facts);
}
~~~

When `enableNewShippingPolicy` is turned on for all new customers, the team might assume `shippingFeeV1` is dead. Yet that only proves **the preview path for flag-enabled users** uses v2. Questions still requiring verification:

- Are there rollout cohorts, partners, sales channels, or mobile versions still using v1?
- Can the flag still be toggled off for rollback?
- Which version must apply to an order **quoted under v1** yet paid after enabling v2?
- Are there historical orders lacking a persisted finalized fee that must be recalculated under v1 when regenerating documents?
- Do reconciliation, refund, or reporting jobs call `shippingFeeV1` by policy version?

### 4.2. A "Legacy" Name Does Not Prove Code Is Dead

Naming something `shippingFeeV1` only says the code belongs to an older policy. It does not say whether a **business obligation** remains. A system may have stopped calculating v1 pricing for new orders, yet still need to read or reconstruct v1 data for historical orders.

Thus, distinguish:

1. **New decision creation path**: calculating fees for carts and new orders.
2. **Finalized decision data**: totals/fees that must remain as recorded at confirmation time.
3. **Historical reconstruction**: recovering missing data using the policy in effect at that time.
4. **Compatibility**: legacy consumers with contracts calling or reading older versions.

Do not delete all four concerns together in one PR simply because v2 was turned on.

## 5. Mapping Execution Paths Before Deletion

Trace code from entry points and dependency structures:

~~~mermaid
flowchart TD
    A["Checkout preview"] --> F{"Feature flag"}
    F -->|"Using v2"| V2["Shipping policy v2"]
    F -->|"Cohort / v1 rollback"| V1["Shipping policy v1"]
    B["Finalized order"] --> S["Shipping fee snapshot"]
    C["Reconstruct order missing snapshot"] --> H{"Policy version"}
    H -->|"v1"| V1
    H -->|"v2"| V2
    D["Old API / job / consumer"] -. "Needs verification" .-> V1
~~~

The diagram clarifies: **removing the v1 branch from preview** and **deleting the entire v1 function** are two different decisions. The first may already be safe while the second is not.

### Caller Sources to Check

| Source | Example | Why Static Import Search May Miss It? |
| --- | --- | --- |
| Internal code | `previewFee`, `checkoutFee`, refund job | Static call graphs do not necessarily cover runtime |
| Config / DI | Strategy selected by string name or token | Not imported directly at the call site |
| Reflection / plugins | Loading handlers by registered name | Resolved at runtime |
| Routes / RPC / queues | API v1, message event v1 | Callers live in another system |
| Scheduled / batch jobs | Month-end reconciliation, legacy data import job | Does not execute in routine tests |
| Feature flags | Toggle branches or cohorts | Path changes by config and user |
| Out-of-repo consumers | Mobile apps, SDKs, partners | Invisible in the current codebase |
| Migrations / historical data | Replayers, records missing snapshots | May re-run during recovery scenarios |

A dependency without static references is not guaranteed to have no users. Conversely, a method still referenced in **outdated tests** does not prove production needs it. Determine the purpose of each reference.

## 6. Deletion Evidence: Combining Multiple Source Types

No single tool proves all dead code in dynamic and distributed applications. Base conclusions on multiple layers of evidence.

| Evidence Source | What It Can Verify | Limitations |
| --- | --- | --- |
| Compiler / static analyzer | Unreachable paths, unused symbols in analyzable regions | Dynamic calls, reflection, DI, and external consumers |
| Caller search | Direct calls, imports, routes, tests | Misses calls constructed from configuration |
| Characterization tests | Current inputs/outputs, errors, side effects | Tests lacking coverage do not prove safety |
| Integration/contract tests | Contracts between components and tested consumers | Does not replace untested external consumers |
| Logs/traces/metrics | Paths observed during the observation window | Zero traffic does not prove zero future traffic |
| Feature flags/configs | Cohorts currently using v1/v2, rollback paths | Environments may be out of sync |
| Git history / tags/releases | When code was added, changed, or deprecated and why | A commit does not show full production behavior |
| Data/snapshots | Which records need old versions | Does not guarantee all records are interpreted properly if schema lacks version |
| Business owners | Retention mandates, laws, SLAs, support commitments | Must be translated into concrete conditions and tests |

### Negative Evidence Is Especially Easy to Misread

- "Not seen in 7-day logs" **does not** prove a quarter-end job does not need it.
- "`rg` didn't find the function" **does not** prove an external SDK does not call it.
- "0% coverage" **does not** prove the feature is inactive; tests may simply be missing.
- "Flag at 100%" **does not** prove rollback is unneeded or no un-updated deployment exists.
- "v2 exists" **does not** prove v1 is unneeded for historical data.
- "API is deprecated" **does not** prove the support contract has ended.

Negative evidence should be stated conditionally, e.g., "Across inspected environments, no v1 requests were recorded in an observation window that included the batch cycle; supported consumers confirmed upgrading." This remains **supporting evidence** for accountable decision-makers, not an absolute theorem.

## 7. Why Does Version History Matter?

When removing code, examine at least two kinds of history:

1. **Code and release history**: commits, PRs, tags, releases, migrations, when flags changed, consumer update schedules.
2. **Data and business-rule history**: which policy/schema/event version created existing records and whether that behavior must be reconstructed.

These two are not identical. A policy committed in May might only be enabled in production in July. An order recorded in June might be reconstructed in December. You cannot deduce applicable policies solely from commit dates.

### 7.1. Illustrative Timeline

| Hypothetical Milestone | Event | Verification Question |
| --- | --- | --- |
| R1 | `shippingFeeV1` is the sole policy | Do historical orders store finalized fees? |
| R2 | v2 added behind a feature flag | Which cohorts or environments use v1? |
| R3 | v2 enabled by default for new customers | Are rollback or uncompleted v1-quoted orders still active? |
| R4 | All new consumers use v2 | Do historical data, replay jobs, or old clients remain? |
| R5 | Missing data backfilled, old API retired per contract | Is there sufficient evidence to remove v1 completely? |

**Version history sets removal preconditions**, not an excuse for indefinite delay. If all records are verified to have valid snapshots, no v1 replay remains, all consumers are out of support, and rollback no longer requires v1, removing the old implementation can be justified.

### 7.2. Read Commits for Rationale, Not Just Dates

Questions to ask when reading an old PR:

- Why was v2 created? Bug fix, policy shift, or contract change?
- Is v1 still meaningful for a **historical period**?
- Was the flag created for A/B testing, rollout, or emergency rollback?
- Did switching to v2 include a data migration or only change the pricing path?
- Were sunset conditions, release versions, or support deadlines agreed upon?

Do not treat the name `legacy` as a substitute for documentation. If ADRs/tickets are missing, ask business owners about the meaning of the data and policies.

## 8. Finalized Data Must Be Protected

For confirmed orders, what usually matters is **the fee finalized at placement time**, rather than recalculating under current policy.

An illustrative model:

~~~typescript
type StoredOrder = Readonly<{
  id: string;
  shippingPolicyVersion: "v1" | "v2";
  shippingFeeSnapshotVnd: number | null;
  shippingFacts: ShippingFacts;
}>;

function getChargedShippingFeeVnd(order: StoredOrder): number {
  if (order.shippingFeeSnapshotVnd !== null) {
    return order.shippingFeeSnapshotVnd;
  }

  // Recovery path for historical data missing a snapshot.
  // Valid only if stored inputs suffice to reconstruct the old rule accurately.
  switch (order.shippingPolicyVersion) {
    case "v1": return shippingFeeV1(order.shippingFacts);
    case "v2": return shippingFeeV2(order.shippingFacts);
  }
}
~~~

In this design, **the snapshot is the source of truth when present**. `shippingFeeV1` remains in use via the recovery path if any v1 record lacks a snapshot.

Be extra careful: stored `shippingFacts` may be insufficient for reconstruction if inputs mutated over time, or if old logic depended on external services or exchange rates at that moment. In a real system, verify data completeness and policy versions. Do not automatically recalculate from current info and call it the finalized fee.

### 8.1. When Can the Recovery Path Truly Be Deleted?

Consider deletion when:

- Verified that no supported records lack snapshots, or all have been accurately migrated/backfilled.
- Audit/replay tools no longer need to invoke the old policy directly.
- No historical data import channel can recreate missing-snapshot records.
- Old records remain readable and testable after removing the fallback.
- Legal, reporting/reconciliation, and recovery obligations have been satisfied.

If uncertainties remain, **keep the controlled fallback** and define concrete removal criteria rather than deleting hastily.

## 9. Incremental Deletion: Distinguishing Narrow Scope from Wide Scope

There are at least four intervention levels, from lowest risk to broadest impact:

| Level | Operation | Minimum Preconditions |
| --- | --- | --- |
| **A — Local branch** | Remove redundant condition, unreachable statement | Prove equivalence in both values and side effects |
| **B — Feature usage path** | Remove a feature flag branch from preview | Rollout completed, no old cohorts/rollback needed |
| **C — API / middle layer** | Delete deprecated wrapper or old endpoint | Consumers and compatibility commitments resolved |
| **D — Implementation and historical data** | Delete `shippingFeeV1` and related replay/migration | No remaining reconstruction, retention, or rollback obligations |

A controlled refactoring **does not need to finish all four levels in one PR**. Keeping Level D after deleting Level B is a sound outcome if historical data still requires it.

### Phased Workflow

~~~mermaid
flowchart TD
    A["Detect suspected redundant code"] --> B["Record hypothesis and scope"]
    B --> C["Find callers + contracts + version history"]
    C --> D{"Valid usage path remains?"}
    D -->|"Yes / unclear"| E["Keep and document sunset conditions"]
    D -->|"No, sufficient evidence"| F["Add behavior and regression tests"]
    F --> G["Delete one small piece"]
    G --> H["Typecheck + unit + integration + contract"]
    H --> I{"Any failures or unknown dependencies?"}
    I -->|"Yes"| J["Revert/investigate and update hypothesis"]
    I -->|"No"| K["Monitor per rollout plan"]
    K --> L["Inspect next code segment"]
~~~

Note: deleting code cannot necessarily be reverted via a flag toggle because **the execution path is gone**. Rollback plans must match release risk: binary rollback, retaining a compatibility wrapper during transition, or confirming rollback is no longer needed once contracts close.

## 10. Step-by-Step Illustration with the Preview Branch

Suppose we have verified:

- v2 applies to **all new previews** across supported environments.
- No cohorts remain on v1 and the rollout decision is recorded.
- Preview rollback path is closed per release policy.
- Finalized transactions use dedicated snapshots/versions, independent of preview's flag parameter.

Then we can replace:

~~~typescript
function previewFee(
  facts: ShippingFacts,
  enableNewShippingPolicy: boolean
): number {
  return enableNewShippingPolicy
    ? shippingFeeV2(facts)
    : shippingFeeV1(facts);
}
~~~

with:

~~~typescript
function previewFee(facts: ShippingFacts): number {
  return shippingFeeV2(facts);
}
~~~

These are two **alternative versions** of the same function, not placed together in one TypeScript file. We can still **keep `shippingFeeV1`** to serve historical data inside `getChargedShippingFeeVnd`.

### 10.1. What Changes in This PR?

- Remove the `enableNewShippingPolicy` flag parameter from the **internal** `previewFee` API.
- Remove the v1/v2 selection branch in preview.
- Update preview callers and tests.
- Do not delete the v1 function if other access paths remain.
- Do not alter public API request/response JSON if the flag is not part of the public contract.

If the flag touches external clients or public SDKs, removing that parameter may be a breaking change requiring versioning, an adapter, or a separate compatibility window.

### 10.2. Tests Confirming Current Behavior

~~~typescript
describe("preview shipping policy after rollout", () => {
  const baseFacts: ShippingFacts = {
    tier: "GOLD",
    deliveryType: "STANDARD",
    afterDiscountVnd: 500_000,
    baseFeeVnd: 25_000,
  };

  it("makes standard shipping free at 500000", () => {
    expect(previewFee(baseFacts)).toBe(0);
  });

  it("does not make standard shipping free below threshold", () => {
    expect(previewFee({
      ...baseFacts,
      afterDiscountVnd: 499_999,
    })).toBe(25_000);
  });

  it("does not make express shipping free", () => {
    expect(previewFee({
      ...baseFacts,
      deliveryType: "EXPRESS",
    })).toBe(25_000);
  });
});
~~~

These tests protect the example's v2 preview policy; they are insufficient to conclude the historical v1 path is safe to delete. An independent test suite is needed for finalized data.

### 10.3. Tests Confirming Historical Order Fees Stay Unchanged

~~~typescript
describe("stored order shipping fee", () => {
  const historicalFacts: ShippingFacts = {
    tier: "GOLD",
    deliveryType: "STANDARD",
    afterDiscountVnd: 350_000,
    baseFeeVnd: 25_000,
  };

  it("prefers charged fee snapshot", () => {
    const order: StoredOrder = {
      id: "order-old",
      shippingPolicyVersion: "v1",
      shippingFeeSnapshotVnd: 0,
      shippingFacts: historicalFacts,
    };

    expect(getChargedShippingFeeVnd(order)).toBe(0);
  });

  it("uses v1 only for an explicitly versioned missing snapshot", () => {
    const order: StoredOrder = {
      id: "order-needs-recovery",
      shippingPolicyVersion: "v1",
      shippingFeeSnapshotVnd: null,
      shippingFacts: historicalFacts,
    };

    expect(getChargedShippingFeeVnd(order)).toBe(0);
    // Under v2 policy, the same facts would cost 25000 VND.
  });
});
~~~

Notably: at `350_000`, v1 gives free shipping while v2 does not. If a team deletes v1 and recalculates all orders with v2, the second test catches the regression. Tests do not replace inspecting real historical data, yet they clearly demonstrate the **meaning of policy versions**.

## 11. Characterization Tests vs. Tests for New Requirements

For code removal, distinguish three testing purposes.

### 11.1. Characterization Tests: What Does the System Currently Do?

When old code lacks documentation or contains quirks, write tests recording current behavior on representative cases:

- Return values and data structures.
- Exceptions and error codes.
- Order of operations with side effects.
- Historical data and edge cases.
- Retries, timeouts, and idempotency when code touches integrations.

Characterization tests **do not assert current behavior is right**; they detect when refactoring accidentally alters behavior.

### 11.2. Contract Tests: What Are Consumers Promised?

An API in use may commit to endpoint names, JSON fields, status codes, or error shapes. Contract tests catch when deleting a wrapper, DTO, or event version breaks older consumers.

Especially in distributed systems, verify that **multiple producer/consumer versions** can interoperate during staggered deployments. Testing within one repository is insufficient if external consumers exist.

### 11.3. Acceptance Tests: What Must the System Do After Change?

When the goal is **ending support** for a feature, desired behavior may change. For example, a v1 endpoint returns an explicit error instead of the legacy payload, or disappears in a new major release. This is not pure refactoring; it requires acceptance criteria, notices, and tests for the deprecation/sunset policy.

Do not alter old tests just to turn everything green if those tests guard a **still-valid contract obligation**. Nor should you keep code indefinitely merely because an obsolete test no longer matches the supported product.

## 12. When to Delete a Function, Class, or Module?

A deletion proposal should state its level of evidence. A short template:

| Field | Sample Answer |
| --- | --- |
| Code to delete | v1 branch inside `previewFee` |
| Reason | v2 rollout for all new previews is complete |
| Remaining usages | `getChargedShippingFeeVnd` may still use `shippingFeeV1` |
| Evidence | Flag configs, callers, preview tests, rollout team confirmation |
| Scope of this deletion | Only the branch and flag parameter in preview |
| Protected behaviors | v2 fees at thresholds; historical data unchanged |
| Not yet deleted | v1 function and logic handling orders missing snapshots |
| Risks | Old callers passing the flag parameter; environment rollout skew |
| Verification | Typecheck, unit/contract tests, deployment review |
| Next review trigger | End of v1 replay obligation and completion of backfill |

Such a record lets reviewers verify a concrete change. "Deleted because unused" is inadequate when multiple caller sources exist.

### When Considering Deleting an Old Class

After refactoring, a `LegacyOrderManager` class may merely forward calls to a new use case. If no valid callers remain and it protects no contract, **Remove Middle Man** or **Inline Class** may apply. Yet if the class is a facade for a published SDK, removal requires a compatibility plan. Small line counts or a high ratio of forwarding methods do not prove redundancy by themselves.

## 13. Feature Flags: Cleaning Config Differs from Cleaning Logic

A feature flag can exist in various states:

- **Rollout:** only certain cohorts use the new branch.
- **Experiment:** two branches compared against measurement criteria.
- **Operational kill switch:** emergency shutoff when an external dependency fails.
- **Entitlement:** branch depends on user permissions/tier.
- **Migration flag:** phased transition of flows or schemas.

Only some flags are created **to be deleted once rollout finishes**. A kill switch may need to remain long-term; an entitlement flag models product differences, not dead code.

### Workflow for Cleaning Up Temporary Flags

1. Confirm the flag is **temporary**, with an owner and end condition.
2. Gather configs across **all supported environments and cohorts**.
3. Check offline, replay, job, and rollback scenarios.
4. Protect the remaining branch with tests.
5. Delete the old branch and flag-reading calls within the approved scope.
6. Remove flag configs, dashboards, or docs **only when no consumers remain**.
7. Monitor post-release and review sunset criteria for related code.

Removing conditions in code while leaving heaps of unused flag configurations creates structural clutter. Yet deleting configs and telemetry too early destroys the signal proving the last consumers migrated.

## 14. APIs, SDKs, and Multi-Version Contracts

A deprecated exported function or endpoint does not automatically become dead code. Clarify:

- **Which versions remain supported?**
- Are there devices/mobile clients that do not auto-update?
- Are there partners or batch consumers calling periodically?
- Has the public API met committed sunset notices or major-version rules?
- Are there features or data existing only in one environment?
- Is the response to old clients continued compatibility, guided error responses, or endpoint removal?

A temporary wrapper can be kept:

~~~typescript
// New internal API.
function calculateCurrentFeeVnd(facts: ShippingFacts): number {
  return shippingFeeV2(facts);
}

/** @deprecated Migrate to calculateCurrentFeeVnd. */
function calculatePreviewFeeLegacyVnd(
  facts: ShippingFacts,
  enableNewShippingPolicy: boolean
): number {
  // Compatibility wrapper example only if the contract has decided
  // the flag parameter no longer affects the outcome.
  void enableNewShippingPolicy;
  return calculateCurrentFeeVnd(facts);
}
~~~

**Semantic warning:** this wrapper **does not preserve old behavior when `enableNewShippingPolicy = false`**. Therefore, it can only be used if the current contract permits retiring the v1 branch, and must document/test that the parameter is ignored. If consumers are still entitled to select v1, this wrapper is a **breaking behavior** and unsafe. Never use the label "compatibility" to disguise a behavior change.

A true compatibility wrapper may need to retain the v1 branch until support expires, or introduce a new API version rather than pretending the old parameter still has effect. The choice must rest on **contract commitments**, not a desire to shrink line counts.

## 15. Testing When Removing Error Paths and Rare Branches

Rare branches are often high-risk areas: payment retries, inventory lock failures, invalid data, timeouts, connection fallbacks, or manual rescue flows.

Example:

~~~typescript
async function capturePayment(
  gateway: PaymentGateway,
  request: PaymentRequest
): Promise<PaymentResult> {
  try {
    return await gateway.capture(request);
  } catch (error) {
    if (isRetryable(error)) {
      return gateway.capture(request); // Hypothetical retry flow.
    }
    throw error;
  }
}
~~~

This snippet only illustrates the existence of a retry branch, **not a safe payment implementation**: real retries require idempotency keys, distinguishing unknown-outcome errors, retry limits, and provider policies.

If the system records zero exceptions for several months, do not jump to concluding `catch` is dead code. Error paths may constitute the system's **recovery contract**. If you want to delete an old retry because a new gateway owns retries, prove retries will not double up, error policies match, and timeouts are handled.

### What Tests Should Protect

- Transient errors actually retry per policy.
- Permanent rejections do not retry.
- Idempotency prevents double charging.
- Uncertain-state errors are not assumed safe failures to charge again.
- Results and side effects of error flows stay accurate after implementation changes.

The goal is not keeping every `catch`, but **deleting based on proof of where the responsibility was moved**.

## 16. Protecting Data and Retention Policies

Code handling historical data rarely runs yet must still be kept, such as:

- Readers for v1 schemas of persisted events.
- Decoders for archived records.
- Converters used in backup restoration.
- Versioned metric recalculation rules for audit requests.
- Jobs reprocessing messages from dead-letter queues.
- Data export APIs in legacy formats still under commitment.

Before removing an old parser, know **what data may still resurface**. Events replayed from archives or quarter-end jobs can trigger paths invisible on everyday traffic dashboards.

### Delete Implementation or Only Stop Producing New Data?

For example: the system stops **writing v1 events** while v1 events remain in the archive. You can delete **producer v1** before deleting **consumer v1**. These two decisions require different tests, support milestones, and data checks.

~~~mermaid
flowchart LR
    A["New producer"] --> V2["Event v2"]
    B["Old archive"] --> V1["Event v1"]
    V2 --> C["Current consumer"]
    V1 --> D["Parser v1 / migration"]
    D --> C
~~~

Do not delete `Parser v1` until evidence shows the archive has been converted, retention expired, or replay is no longer supported under valid requirements.

## 17. Measuring Change Impact and Benefits After Removal

After refactoring, do not merely report "removed 1,200 lines of code." More meaningful signals include:

| Signal | Evaluation Question | Limitation |
| --- | --- | --- |
| **Execution path count** | Does one use case still maintain two policy paths? | Valid fallback paths should not be deleted just to shrink counts |
| **Change coupling** | Does every ticket still require editing both wrapper and implementation? | Co-editing due to a valid contract may still be reasonable |
| **Legacy APIs/dependencies** | Do callers go directly to the owner of the responsibility? | A stable facade may be worth keeping |
| **Test complexity** | Do tests still set up irrelevant fixtures/flags? | Must not drop meaningful behavior tests |
| **Post-rollout errors** | Are there parsing, replay, 404, or fee mismatch bugs? | Short-term absence of errors does not prove permanent safety |
| **Review/debug time** | Is it easier to find the decision source and execution path? | Depends on team experience and ticket complexity |
| **Historical data integrity** | Do records still read/reconcile accurately? | Requires testing with representative data, not just mocks |

LOC, unused warnings, coverage, and call frequency help **select candidates**. Deletion decisions still require context and contracts.

## 18. Typical Traps

### 18.1. Counting Usages in the IDE and Deleting

IDEs may miss reflection, DI, plugins, routes, templates, external consumers, or string-constructed symbol configs. Verify runtime boundaries.

### 18.2. Removing a Feature Flag While Rollback Is Still Active

100% rollout does not mean rollback has been dropped from operational plans. Check decisions with the rollout owner and verify actual deployed versions.

### 18.3. Recalculating Historical Orders with the New Policy

Finalized orders must be interpreted using snapshots or the policy effective at that time. Deleting v1 without verifying data can corrupt receipts and refunds.

### 18.4. Using 0% Coverage as Proof of Dead Code

Error branches, scheduled jobs, or admin paths may simply lack tests. 0% coverage first indicates **missing test evidence**.

### 18.5. Deleting an Entire Module When Only One Branch Is Redundant

Deleting the v1 preview branch may be safe while archive parsers and historical policies still need to exist. Narrow scope for clear reviews and clean rollbacks.

### 18.6. "Cleaning Tests" by Deleting All Assertions on Old Behavior

Tests covering historical data or active compatibility are not clutter. Drop tests only when owners confirm the contract's support has ended.

### 18.7. Treating Logs with Zero Traffic as Proof Nobody Uses It

Observation windows may miss monthly/quarterly/annual cycles, incidents, offline clients, or manual runs. Define scope and duration appropriate to real traffic sources.

### 18.8. Keeping Old Code Forever Out of Fear

Without sunset conditions, systems accumulate unneeded logic paths. Keeping code must have a rationale, an owner, and a review plan.

### 18.9. Mixing Policy Changes with Dead Code Removal

Deleting v1 while changing v2 free-shipping thresholds makes failing tests impossible to attribute. Separate behavior-preserving refactorings from policy changes with their own acceptance criteria.

### 18.10. Deleting Public APIs Without Version Management

Deprecation communicates migration intent; it does not automatically end support obligations. Use contract tests and committed versioning/release rules.

## 19. Relationship to Code Smells in the Module

| Code Smell | What Can Incremental Removal Improve? | What Requires Caution? |
| --- | --- | --- |
| **Long Method** | Removing truly unreachable branches clarifies the main flow | Rare branches may protect critical errors and side effects |
| **Large Class** | Removing capabilities already moved to new classes reduces reasons to change | Thin facade/adapter classes may still hold distinct responsibilities |
| **Duplicate Code** | Deleting unused copies keeps one truly shared policy source | Two policies separated by time or domain may need independent lives |
| **Feature Envy** | After moving logic to the right object, the old class may hold only delegators | Check contracts before deleting wrappers |
| **Shotgun Surgery** | Removing redundant forwarding layers reduces files touched on signature changes | Multiple files touched due to valid contracts is not necessarily a smell |

### Distinguishing Redundant Code from Versioned Business Knowledge

`shippingFeeV1` and `shippingFeeV2` may look nearly identical structurally yet **differ in free-shipping thresholds** and effective scope. Merging them into a new function while erasing version distinctions can break historical data.

Conversely, if both preview and checkout for **new orders on the same version** duplicate the exact same rule, keeping two copies can cause **Duplicate Code** and divergence when changed. Merge or delete only after establishing **who owns the same piece of knowledge**.

## 20. Practice Exercises

### Exercise A — Unreachable Statement

A function calls `return` and then `console.log(...)`. The analyzer warns the trailing statement cannot execute.

**Question:** Can it be deleted right away?

**Hint:** This is a clear unreachable case and usually safe to delete. Verify no special code-transformation tool relies on it and run appropriate tests/typechecks; do not generalize this to error branches that merely happen rarely.

### Exercise B — No Imports, Yet a Plugin Exists

`LegacyExportHandler` has no static imports, yet the runtime loads handlers using the config name `legacy-export`.

**Hint:** Not dead code based solely on import searches. Inspect registries, configs, jobs, and real users; migrate or sunset the plugin before deletion.

### Exercise C — Feature Flag Enabled for Everyone

The `newShippingPolicy` flag has been at 100% for two weeks, yet operations still uses it to roll back if the gateway fails.

**Hint:** Cannot remove the v1 path yet. Confirm rollback duties, v1 policy coupling with the gateway, and an approved sunset decision.

### Exercise D — Historical Order Missing Snapshot

A v1 order with post-discount value 350,000 VND, `GOLD`, `STANDARD`, lacks a fee snapshot. v1 gives free shipping; v2 charges 25,000 VND.

**Hint:** Deleting v1 and recalculating with v2 alters historical data meaning. Keep the historical policy or accurately backfill from evidence-backed sources before considering removal.

### Exercise E — Deprecated API Still Has Old Clients

`/api/v1/order` is deprecated yet has long-offline mobile apps and partners calling on a quarterly schedule.

**Hint:** Insufficient evidence to delete. Clarify support obligations, telemetry, releases, upgrade mechanisms, or contract-compliant error responses before sunsetting.

### Exercise F — 0% Coverage

An inventory-connection error handler has 0% coverage. Production saw zero occurrences of this error over one week.

**Hint:** Cannot conclude dead code. Perform controlled fault testing, inspect retry/compensation policies and incident cycles; if another layer took over the responsibility, prove it replaces it completely.

### Exercise G — What Part Should Be Deleted?

`previewFee` still has a v1/v2 flag; all previews use v2. `getChargedShippingFeeVnd` still uses v1 for historical orders lacking snapshots.

**Hint:** Consider removing the flag branch from preview if rollout/rollback is closed, yet **do not delete `shippingFeeV1` entirely** until historical data is handled.

### Exercise H — Old Code Kept for Compatibility with No Plan

`LegacyOrderManager` only forwards to `PlaceOrderUseCase`; the team says "keep it to be safe" without a consumer list or deletion criteria.

**Hint:** Inventory consumers, DI, APIs, and versions; write contract tests; assign an owner and sunset conditions. If no responsibility/contract remains, `Remove Middle Man` may fit.

## 21. Pre-Deletion Checklist

- [ ] Clearly classified the segment: unreachable, unused, redundant, obsolete, deprecated, dormant, or historical data.
- [ ] Stated a testable hypothesis about the segment's **execution paths and responsibility**.
- [ ] Searched static callers and relevant dynamic paths: DI, reflection, plugins, routes, events, jobs.
- [ ] Know the scope of **supported consumers and versions**.
- [ ] Checked **feature flags**, rollout cohorts, deployment environments, and rollback obligations.
- [ ] Read **Git history / PRs / releases** to understand why code was added and changed.
- [ ] Verified whether **schema/policy versions** and historical data still require reading or replay.
- [ ] Have characterization tests for critical behaviors, including errors and side effects where relevant.
- [ ] Have contract tests when removing APIs, events, or wrappers with remaining consumers.
- [ ] Separated **behavior-preserving refactoring** from bug fixes and policy changes.
- [ ] Deleted the **smallest verifiable scope**, rather than deleting an entire module on hunch.
- [ ] Ran typechecks, unit, integration/contract tests and reviewed the diff.
- [ ] Know the release, error monitoring, and rollback approach matching the deletion scope.
- [ ] Recorded **reasons for keeping unremovable parts** and conditions for re-evaluation.
- [ ] Measured success via clarity of responsibilities and cost of change, not just reduced line counts.

## 22. Conclusion

**Removing dead and redundant code is a problem of managing evidence and contract lifecycles, not merely deleting lines of code.** A branch after `return` and an old policy used for historical data cannot be treated with the same level of verification. Reference searches, coverage, telemetry, Git history, and feature flag status are all valuable, yet each reflects only part of the system.

The safe approach is to **identify which paths have reached end-of-duty, protect behavior with tests, remove incrementally, and review data/consumers by version**. Sometimes a local branch should be deleted immediately; other times an adapter or historical policy must be kept intentionally until the final obligation ends. Good refactoring clarifies responsibility boundaries and lowers maintenance cost without losing behavior that remains committed.
