# Cross-Checking Feature Flags, Legacy Paths, and Compatibility Requirements

In a long-lived system, code handling older versions can coexist alongside newer versions: a *feature flag* selects a branch, a `v1` API still serves old clients, a historical job must understand previously formatted data, or an emergency switch can revert the system to the old behavior. Such code looks like **Dead Code** or **Redundant Code**, yet hasty deletion can strip a group of users of functionality or leave the system without a recovery option.

Conversely, keeping every flag and old branch forever carries a cost: extra paths to read, extra combinations to test, duplicated rules, and heightened risk of **Shotgun Surgery** when updating a policy. In the **Dead and Redundant Code** chapter of the Code Smell module, the approach is to **cross-check evidence** across code, configuration, usage flows, tests, and compatibility requirements before removing anything. Never treat redundant line counts or "unused" tool warnings as sole proof.

This lesson helps you:

- Distinguish unreachable code, code not visibly called, disabled branches, and code intentionally maintained for compatibility.
- Map feature flags, legacy paths, APIs/clients, persisted data, and rollback capability.
- Evaluate whether removing a branch is a **behavior-preserving refactoring** or an **intentional behavior transition**.
- Design tests, operational observability, and a safe cleanup sequence.
- Know when a tiny legacy class or wrapper still holds value, and when it genuinely should be deleted.

## 1. Looking "Unused" on the Surface, Yet Fundamentally Different

| Case | Example | What Must Be Verified Before Deletion |
| --- | --- | --- |
| **Unreachable code** | A `return` unconditionally terminates the function before a statement | Do compile/runtime branches and execution context match the assumption? |
| **Unused symbol** | An internal function with no static calls | Are there dynamic calls, reflection, DI configs, scripts, plugins, or external entry points? |
| **Feature-flagged path** | `flag ? newPricing() : legacyPricing()` | Can the flag vary by tenant, request, environment, kill switch, or rollback? |
| **Compatibility path** | `GET /v1/quote` still returns the old format | Have all clients upgraded? Are there support contracts, SLAs, or partner dependencies? |
| **Migration path** | Reader for old records to upgrade schemas | Are there historical records, replay jobs, backups, or unprocessed imports? |
| **Fallback / disaster recovery** | Using a backup provider when the primary provider fails | Is the fallback path still a required safety net or replaced by another mechanism? |
| **True logic duplication** | Two internal functions implementing the same policy and changing together | Have identical semantics and sufficient tests been proved before merging/deleting? |

A symbol with **no references in source search** does not guarantee there are no users. An `if (false)` branch may be stripped by the compiler in one build, yet the condition's source may differ in another build. An endpoint with zero traffic last week may still be called at month-end for reconciliation.

To avoid overly broad conclusions, separate three questions:

1. **Can it run?** Consider all builds, runtimes, configurations, and entry points.
2. **Does anyone still need it to run?** Consider users, jobs, old clients, historical data, contracts, and recovery plans.
3. **If removed, what behavior changes?** Consider business outcomes, errors, side effects, availability, and compatibility obligations.

Only after answering all three questions and assessing risk can we know whether to delete immediately, defer, keep long-term, or replace with a thin compatibility layer.

## 2. Running Example: Old and New Shipping Fee Policies

Suppose a store's checkout system is migrating shipping fees from **v1** to **v2**. Simplified contract **for this example only**:

- Subtotal `subtotalVnd` is a **non-negative integer in VND**, within JavaScript's safe integer range.
- If subtotal reaches **500,000 VND or higher**, both v1 and v2 provide free shipping.
- If subtotal is below the threshold, v1 charges **30,000 VND**, whereas v2 charges **20,000 VND**.
- Fee is returned as an integer in VND; invalid input throws `INVALID_SUBTOTAL`.
- A feature flag `useShippingV2` decides whether checkout runs v2 or v1.
- The published v1 quote endpoint for certain legacy clients must preserve the **30,000 VND rule** until that contract ends.

In practice, shipping fees may depend on region, weight, carrier, promo codes, and taxes. We intentionally omit those factors to focus on **feature flag lifecycles and compatibility requirements**.

The pricing functions:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 500_000;

function requireSubtotalVnd(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function legacyShippingFeeVnd(subtotalVnd: number): number {
  requireSubtotalVnd(subtotalVnd);
  return subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND ? 0 : 30_000;
}

function shippingFeeV2Vnd(subtotalVnd: number): number {
  requireSubtotalVnd(subtotalVnd);
  return subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND ? 0 : 20_000;
}
```

Initially, checkout has two branches:

```ts
type CheckoutContext = Readonly<{
  useShippingV2: boolean;
}>;

function quoteCheckoutBefore(
  subtotalVnd: number,
  context: CheckoutContext
): number {
  return context.useShippingV2
    ? shippingFeeV2Vnd(subtotalVnd)
    : legacyShippingFeeVnd(subtotalVnd);
}

// The v1 endpoint uses the old rule directly, bypassing the checkout flag.
function quoteShippingV1ApiBefore(subtotalVnd: number): number {
  return legacyShippingFeeVnd(subtotalVnd);
}
```

Observable values:

| Subtotal | Checkout flag OFF | Checkout flag ON | API v1 |
| ---: | ---: | ---: | ---: |
| 0 VND | 30,000 | 20,000 | 30,000 |
| 100,000 VND | 30,000 | 20,000 | 30,000 |
| 499,999 VND | 30,000 | 20,000 | 30,000 |
| 500,000 VND | 0 | 0 | 0 |
| 600,000 VND | 0 | 0 | 0 |

The differing values below the threshold show that dropping the OFF branch **cannot simply be called a behavior-preserving refactoring for all users**. It is a **decision to switch all checkouts to the new policy**, with real pricing impact. At the same time, `legacyShippingFeeVnd` is still used by `quoteShippingV1ApiBefore`, so the old function itself is **not dead code** merely because checkout no longer needs it after cutover.

Most importantly: **the feature flag, the flag-controlled branch, and the legacy function are three distinct cleanup targets**. They may reach end-of-duty at different times.

## 3. Cross-Checking Feature Flags Against All Execution Paths

Saying "the flag is enabled at 100%" is incomplete without specifying **100% of whom, in which environment, and at what time**.

A system may evaluate feature flags on the server, in the browser, in mobile apps, per tenant, or in a background worker. Some flags are purely for **rollout**, while others act as **kill switches**, A/B experiment flags, tier-based entitlement flags, or deployment-region gates. Each kind has a different lifecycle.

| Flag Type | Common Purpose | When to Consider Removal? |
| --- | --- | --- |
| **Release / rollout flag** | Gradually shift traffic from v1 to v2 | When rollout completes, there is basis to drop v1 within flag scope, and rollback via flag is no longer needed |
| **Experiment flag** | Split cohorts to measure outcomes | After concluding the experiment, locking the winning variant, and cleaning up bucketing/telemetry |
| **Operational kill switch** | Quickly disable a feature during incidents | Only after an alternative recovery mechanism exists or the risk of lacking a switch is accepted |
| **Permission/entitlement flag** | Enable features by role, plan, or country | May be a **long-term** business rule, not redundant code |
| **Migration gate** | Enable new processing after data conversion | Once verified that data and all old processors have completed migration |

For `useShippingV2`, specify:

1. **Where it is evaluated:** does the checkout server read a flag snapshot per request, or does a worker use a cached value?
2. **Scope:** per tenant, user, country, client version, deployment region, or global?
3. **Defaults and SDK failures:** when the flag service is unreachable, does the system pick OFF or ON? Is this fallback used in staging or disaster recovery?
4. **Source of changes:** flag dashboard, config file, environment variable, tenant override, or remote configuration.
5. **Rollback capability:** after turning ON for all requests, do operations still intend to flip the flag off during incidents?
6. **Ownership deadline:** who decides when the flag can be removed and who confirms removal conditions?

The following diagram shows why code can stay active even when a dashboard reports only ON:

```mermaid
flowchart TD
  A["Checkout request"] --> B["Evaluate flag per request/tenant"]
  B -->|ON| C["shippingFeeV2Vnd"]
  B -->|OFF / fallback| D["legacyShippingFeeVnd"]
  E["GET /v1/quote"] --> D
  F["Historical data replay job?"] -.-> G["Check whether v1 logic is called"]
  G -.-> D
```

The path from the replay job is **a hypothesis requiring evidence**, not a claim that the example already has such a job. Even when checkout no longer selects OFF, the v1 endpoint still uses the legacy function, and legacy jobs can be an additional dependency.

### Do Not Use Aggregate Metrics to Hide Small Cohorts

Suppose 99.9% of checkouts are on v2. If the remaining 0.1% are enterprise customers on a legacy contract, removing the branch impacts the exact group with compatibility requirements. Conversely, if a dashboard says "100% ON" yet excludes a worker running in another region, that number does not prove the entire system has migrated.

Evaluate by cohort (tenant/client version/region/service/environment) and across an observation window covering **real usage cycles**, such as recurring orders, month-end reconciliation, or scheduled jobs. Do not prescribe a fixed number of days for every project; weigh severity and call frequency.

## 4. Compatibility Is a Contract, Not an Old Function Name

An API labeled "legacy" may be fulfilling a live responsibility: **honoring a promised contract with consumers**. Compatibility is not merely a URL name; it covers data shapes, computational semantics, error behavior, and operational guarantees.

For the example's v1 API:

| Contract Element | What Must Be Preserved Until v1 Support Ends |
| --- | --- |
| Entry point | Endpoint or function called by legacy clients |
| Format | JSON fields, VND units, numeric types, optional/null rules |
| Semantics | Below 500,000 VND charges 30,000 VND |
| Boundary values | 499,999 VND has fee; 500,000 VND is free |
| Errors | Invalid input is not silently turned into a 0 fee |
| Operations | Support window, authentication, SLA, and adherence to published contract |

Compatibility cannot be claimed merely because both v1 and v2 return a `number`. At a subtotal of 100,000 VND, fees of 30,000 and 20,000 are **two distinct behaviors**.

Beyond APIs, survey easily overlooked entry points:

- **Long-installed, un-updated mobile apps:** may still call the v1 API.
- **B2B partners or webhooks:** may not appear in UI telemetry.
- **Message queues, cron jobs, ETL, and replay:** process messages produced before rollout.
- **Historical data, backups, migrations, and imports:** may require older parsers or business rules.
- **Dynamic calls via plugins, reflection, DI tokens, or configuration:** static reference search cannot see them all.
- **Documentation, SDK samples, OpenAPI contracts, and generated code:** may keep directing users to the old API.
- **Security and audit controls:** retention, reconciliation, or compliance may require keeping historical interpretation even if it no longer serves new checkouts.

A one-line v1 wrapper can still be valuable if it keeps an entry point stable and translates data. In our example, however, because **the fee rules genuinely differ**, a wrapper cannot simply call v2 under an old name to fake compatibility. Once the need for v1 ends, retire it through a separate **API lifecycle decision**.

## 5. Planning Phased Cleanup

Do not delete the flag, the legacy branch, the v1 endpoint, and the old fee function in one step just because a rollout dashboard reports completion.

### Phase A — Rollout Ongoing or Rollback Needed

Keep both `quoteCheckoutBefore` and `quoteShippingV1ApiBefore`. Both ON and OFF branches have a reason to exist. Test both branches, including flag default/fallback cases, and monitor fee outcomes by cohort.

### Phase B — Checkout Fully on v2, Yet API v1 Still Supported

Once **approved to switch checkout behavior** and flag-based rollback is no longer required, we can remove **the checkout branching logic**:

```ts
function quoteCheckoutAfter(subtotalVnd: number): number {
  return shippingFeeV2Vnd(subtotalVnd);
}

// v1 compatibility remains a live use case:
function quoteShippingV1ApiAfter(subtotalVnd: number): number {
  return legacyShippingFeeVnd(subtotalVnd);
}
```

In Phase B, `useShippingV2` has finished its duty in **checkout**; related flag reads and rollout configs should be inspected and cleaned up. Yet `legacyShippingFeeVnd` **cannot be deleted** while v1 still depends on it.

Compare:

```ts
const subtotal = 100_000;

console.log(quoteCheckoutBefore(subtotal, { useShippingV2: false }));
// 30000: checkout behavior for legacy cohort

console.log(quoteCheckoutBefore(subtotal, { useShippingV2: true }));
// 20000: checkout behavior for v2 cohort

console.log(quoteCheckoutAfter(subtotal));
// 20000: all new checkouts follow v2

console.log(quoteShippingV1ApiAfter(subtotal));
// 30000: v1 API contract remains preserved
```

**The behavioral shift must be stated explicitly:** for users previously on the OFF branch, the 30,000 fee becomes 20,000. This is an **intentional policy transition**, not an equivalence-preserving structural change for all inputs. For the ON cohort, tests can demonstrate that `quoteCheckoutAfter` matches the former ON branch.

### Phase C — v1 End-of-Support Reached and All Legacy Dependencies Resolved

Only after reconciling v1 users, dynamic consumers, historical data, jobs, and support commitments should we consider removing `quoteShippingV1ApiAfter`, `legacyShippingFeeVnd`, along with docs, configs, mocks, and tests **serving only the retired path**. This is not advice to delete system history: audit records and the ability to explain orders under old policies may remain necessary even after the old fee code is no longer invoked.

A state table helps prevent accidental deletion:

| Phase | Rollout flag | Checkout v1 | Checkout v2 | API v1 | Legacy fee function |
| --- | --- | --- | --- | --- | --- |
| A: rolling out | Present | May run | May run | Present | Needed |
| B: rollout complete | Removable after confirming rollback | Gone from checkout | Solely used | Present | **Still needed** |
| C: v1 retired | Removed | Unused | Used | Removed per process | Removable if no other consumers exist |

Timeline diagram:

```text
v2 rollout    ────────> Lock v2 for checkout
  flag ON/OFF            │
                         ├─ Remove checkout v1 branch, clean up rollout flag
                         │
API v1 still supported ──────────────> End of v1 contract
                                            │
                                            └─ Verify and remove v1 code if safe
```

A kill switch used to fall back to a previous provider or policy **does not automatically share the lifecycle** of a rollout flag. If another rollback mechanism is needed after Phase B, define and verify it before removing the current switch.

## 6. Before/After Characterization Tests: Separating What Stays from What Changes

A useful test suite must reflect **two distinct goals**:

- **Preserve retained contracts:** after removing the flag, new checkout matches the previous v2 branch; API v1 produces the same results as before; invalid data still errors.
- **Verify approved changes:** cohorts previously receiving 30,000 VND below the threshold now transition to 20,000 VND. Do not write tests claiming all before/after behaviors are identical.

The example below uses Vitest and the functions declared above. These tests are written so learners can place them in the same test module or import the right symbols when applying them:

```ts
import { describe, expect, it } from "vitest";

describe("phase A: dual-branch contract", () => {
  it("before rollout: below threshold, flag OFF uses v1 fee", () => {
    expect(
      quoteCheckoutBefore(100_000, { useShippingV2: false })
    ).toBe(30_000);
  });

  it("flag ON uses v2 fee", () => {
    expect(
      quoteCheckoutBefore(100_000, { useShippingV2: true })
    ).toBe(20_000);
  });

  it("both are free starting at exactly 500000 VND", () => {
    for (const useShippingV2 of [false, true]) {
      expect(
        quoteCheckoutBefore(500_000, { useShippingV2 })
      ).toBe(0);
      expect(
        quoteCheckoutBefore(499_999, { useShippingV2 })
      ).toBe(useShippingV2 ? 20_000 : 30_000);
    }
  });

  it("v1 endpoint does not depend on checkout flag", () => {
    expect(quoteShippingV1ApiBefore(100_000)).toBe(30_000);
    expect(quoteShippingV1ApiBefore(500_000)).toBe(0);
  });
});

describe("phase B: checkout on v2, v1 API still compatible", () => {
  it("new checkout matches old ON branch on representative cases", () => {
    const subtotals = [0, 1, 100_000, 499_999, 500_000, 700_000];
    for (const subtotalVnd of subtotals) {
      expect(quoteCheckoutAfter(subtotalVnd)).toBe(
        quoteCheckoutBefore(subtotalVnd, { useShippingV2: true })
      );
    }
  });

  it("intentionally does not preserve OFF branch checkout fee", () => {
    expect(
      quoteCheckoutBefore(100_000, { useShippingV2: false })
    ).toBe(30_000);
    expect(quoteCheckoutAfter(100_000)).toBe(20_000);
  });

  it("v1 API preserves published results", () => {
    for (const subtotalVnd of [0, 100_000, 499_999, 500_000]) {
      expect(quoteShippingV1ApiAfter(subtotalVnd)).toBe(
        quoteShippingV1ApiBefore(subtotalVnd)
      );
    }
    expect(quoteShippingV1ApiAfter(100_000)).toBe(30_000);
  });

  it("invalid input is rejected on all remaining paths", () => {
    const invalid = [-1, 100.5, NaN, Number.POSITIVE_INFINITY];
    for (const subtotalVnd of invalid) {
      expect(() => quoteCheckoutAfter(subtotalVnd))
        .toThrow("INVALID_SUBTOTAL");
      expect(() => quoteShippingV1ApiAfter(subtotalVnd))
        .toThrow("INVALID_SUBTOTAL");
    }
  });
});
```

**Meaning of these tests:** comparing new v2 outputs against the old ON branch is a characterization test for the retained path; comparing API v1 is a compatibility check; contrasting the old OFF branch fee with the new checkout fee is proof of **intentional behavior change**. Avoid writing a blanket assertion like "all versions always return the same value," because the example specification itself contradicts that.

Several critical aspects cannot be verified by pure unit tests alone:

- Which flag value the dashboard returns for each tenant, and fallback behavior when the config service fails.
- How the real v1 API serializes JSON, maps HTTP status codes, and handles authentication/authorization.
- Which offline clients, scheduled jobs, message queues, or old SDKs are hitting which endpoints.
- Whether payment gateway call counts, caches, and logs change when removing a branch.
- Whether the system recalculates fees of **historical orders** using current policy or relies on snapshots/policies from order placement time.

Therefore, combine unit/characterization tests with contract tests, integration tests, and appropriate operational observability. In a real system, **do not delete tests protecting v1 while v1 remains supported**. Once v1 is officially retired, v1-specific tests can be removed along with its path, while tests for v2 behavior and relevant historical data must remain.

## 7. Gathering Evidence Before Concluding "Dead"

Instead of merely grepping function names, build a **cleanup dossier** for each flag/path. The entries below illustrate *types of evidence*, not measurements collected from a real system in this lesson.

| Question | Evidence Sources to Check in a Real Project | Decision It Can Support |
| --- | --- | --- |
| Where is the flag evaluated? | Usage sites and configs across environments, per-tenant overrides | Know every branch that can still run |
| Are requests taking the OFF branch? | Metrics/logs by version, cohort, and duration spanning business cycles | Check incomplete parts of the rollout |
| Does the flag still serve rollback? | Incident runbooks, on-call procedures, discussions with ops owners | Do not delete switch until an alternative exists |
| Does API v1 still have consumers? | Access logs, gateway analytics, SDK versions, partner lists, support contracts | Decide v1 retirement timeline |
| Are there dynamic or worker calls? | DI/registries/configs, cron, queues, plugins, and actual deployments | Identify entry points missing from static references |
| Is there historical data? | Schemas, replay, backfill, backups, reconciliation and audit processes | Keep parsers/rules explaining old data when needed |
| How do the two branches differ in behavior? | Characterization tests, product policies, formula diffs, canary data | Distinguish refactoring from business change |
| How do we recover if deletion fails? | Rollback mechanisms, schema rollbacks, traffic shifting plans, runbooks | Define release safety conditions |

A pre-deletion record template:

```text
Component: useShippingV2 (release flag)
Owner: checkout team + product owner + operations
Intent: migrate shipping fee from v1 to v2
Scope: checkout server per tenant/request
OFF path: legacyShippingFeeVnd
ON path: shippingFeeV2Vnd
Other legacy consumers: GET /v1/quote
Rollback via flag: requires confirmation before removal
v1 contract: active until agreed cutoff date
Historical data: confirm whether fee snapshot is stored
Evidence: tests, cohort telemetry, client list, runbook
Decision:
  - Checkout: remove flag only after confirming conditions
  - API v1: keep until support commitment ends
  - legacy function: cannot be deleted while API v1 still uses it
```

Do not log unnecessary personal data or sensitive information in telemetry reports. With intermittent or sparse traffic, an observation window with "zero calls" **does not prove on its own** that an old path is dead; cross-check cycles and dependents.

### Observation Is Useful, Yet Has Limits

Metrics show which paths were invoked **within the observation window and instrumentation coverage**. They do not prove another path cannot run after an incident, in another environment, or from an offline client. Conversely, any v1 traffic is direct proof that the contract cannot be dropped arbitrarily.

*Shadow comparison* can check v1/v2 results **only when parallel calls produce no side effects**. For pure pricing functions as in our example, both can be computed to measure differences. For charging payments, sending emails, placing orders, or deleting data, **never run both real paths in parallel** solely for metrics if doing so creates duplicate transactions or side effects.

## 8. Removal Plan: From Business Decision to Code Change

A pragmatic process to remove flags, old branches, and code with no remaining responsibilities:

1. **Name the cleanup objective.** "Remove `useShippingV2` from checkout" differs from "close API v1" and "delete the v1 fee function." Separate them into changes with their own owners, scopes, and criteria.
2. **Confirm the target policy.** Finalize which groups get v2, starting when, price impact, and how stakeholders are notified. If it differs from v1, explicitly document it as a behavior change.
3. **Inventory entry points.** Check static call sites, registries/DI, SDKs, API gateways, scheduled jobs, queues, workers, plugins, historical data, and all relevant runtime environments.
4. **Inspect actual flag configuration.** Check status by request, cohort, overrides, fallbacks, deployment regions, and observation duration. Determine whether the flag is purely for rollout or also acts as an operational kill switch.
5. **Lock down tests and contracts.** Run required project test suites: ON/OFF branches, boundary values, errors, v1 contract, historical data, and side effects. When removing one branch, preserve tests for remaining paths.
6. **Evaluate recoverability.** Confirm rollback/redeploy procedures, monitoring plan, and rollout halt criteria. Once the old branch is stripped from the binary, toggling a flag can no longer restore old behavior.
7. **Execute in phases.** First lock v2 for checkout; once conditions are met, remove the flag branch and unused config. Only after the v1 contract expires and evidence confirms no consumers remain should the v1 API/function be removed.
8. **Clean up all traces within the retired scope.** Remove handlers, call sites, configs, flag keys, mocks, tests of the old path, stale docs/guides, and unneeded DI registrations. Keep historical tests needed for surviving data/audits.
9. **Monitor post-release.** Track fee discrepancies, errors, API traffic, support cases, and partner signals; compare against agreed acceptance criteria. Close owner sign-off once evidence is clear.

### Why Not Delete "Everything All at Once"?

Rollout branches and compatibility contracts run on **different lifecycle clocks**:

```mermaid
flowchart TD
  A["Candidate: flag / legacy code"] --> B{"Active consumer or contract?"}
  B -->|Yes| C["Keep needed path; plan end-of-support"]
  B -->|Unclear| D["Gather evidence: telemetry, owner, jobs, data"]
  B -->|No| E{"Old path still used for rollback / DR?"}
  E -->|Yes| F["Confirm alternative recovery plan"]
  E -->|No| G{"Does removal alter served cohort behavior?"}
  G -->|Yes| H["Treat as policy change with approval and tests"]
  G -->|No| I["Refactor/delete within verified scope"]
  F --> G
  H --> I
```

This diagram only guides decision-making. A contract can exist even when telemetry shows no calls; a branch with no consumers may still be kept for planned rollback. Each organization must calibrate conditions to real risk.

### Deleting Code Does Not Mean Deleting Historical Data

Orders finalized with a 30,000 VND fee should generally retain **the amount actually recorded**, the rule applied, or the version needed for reconciliation. When removing the old fee path from checkout, do not recalculate historical orders under the 20,000 VND policy to "align with new pricing."

If the system stores only the subtotal and recalculates fees from current code to render order history, removing the v1 function can alter past visible records. This demonstrates the need for proper persistence or versioning design **before removal**. How versions, snapshots, or reconstruction are stored must follow financial and audit requirements, not be extrapolated from an example.

## 9. Judgments That Commonly Lead to Accidental Deletion

### 9.1. "Code Search Shows No References, So It Must Be Dead"

A function may be invoked by string name in a DI container, route mapping, plugin, or reflection. A CLI command, standalone script, or external client does not necessarily appear in internal code searches. Static analysis tools help identify **candidates to investigate**, not full proof that no execution paths remain.

### 9.2. "Flag Is 100% ON, Meaning All Old Logic Can Go"

The checkout flag only controls two branches at its evaluation point. It does not change the `GET /v1/quote` contract. Even with zero v1 consumers, historical data, rollback, and build/runtime scope still need confirmation. Removing a flag and deleting a legacy function are **two separate decisions**.

### 9.3. "No Traffic This Week Means Clients All Upgraded"

B2B clients may call at period-end, offline apps may reconnect after weeks, or emergency jobs may run only during recovery. Conclusions depend on usage cycles and instrumentation coverage. While a contract remains active, never shut down an endpoint solely because of zero traffic.

### 9.4. "Just Rename the API so v1 Calls v2"

A wrapper returning the right data type yet **wrong semantics** still breaks the contract. In our example, 100,000 VND yields a 30,000 fee in v1 and 20,000 in v2. If you have authority to change v1 policy, that is a **contract change** to coordinate with consumers, not redundant code removal.

### 9.5. "Delete Old Tests First to Make the Pipeline Green"

Tests guarding a valid path are not clutter. If v1 tests turn red because v2 fees leaked in, deleting those tests hides a compatibility break. Respect the API lifecycle; remove path-specific tests for retired paths only after retirement is complete.

### 9.6. "Keep Everything Because We Might Need Rollback"

Keeping code indefinitely also hurts: every fee change must account for two algorithms, tests and configs multiply, docs diverge, and bugs can lurk in rare branches. Once flag-based rollback is no longer the active strategy, replace it with a confirmed mechanism and retire the old path deliberately. **Do not keep dead code out of vague fear**.

### 9.7. "We Can Measure in Parallel by Running Both Real Paths"

If both branches send emails, write ledger entries, or mutate state, a "shadow call" can duplicate side effects. Compare in parallel only for pure calculations or explicitly designed safe simulations; for I/O, rethink observability architecture, sandboxing, and idempotency.

## 10. Metrics Support Prioritization, Not Replace Judgment

| Metric/Signal | What It Can Suggest | What It Does Not Prove |
| --- | --- | --- |
| OFF traffic ratio by cohort | Scale of users still on the old path | That rollback, scheduled jobs, and offline clients are gone |
| API v1 call count | Compatibility path is still active | That zero calls means the contract has ended |
| Feature flags past planned cleanup date | Maintenance and config debt needing review | That all of them are removable release flags |
| Duplicate v1/v2 policy implementations | Testing cost and divergence risk | That both versions share semantics or can be merged |
| Test combinations across multiple flags | Complexity of maintaining multiple paths | That every combination is realistic or supported |
| Frequency of editing both branches together | Potential Shotgun Surgery and duplicated rules | That deleting one branch is definitely safe |
| Errors/incidents after cohort switch | Behavior-change risk | That root cause is definitely the flag or old code |

As independent flags grow, **theoretical configuration combinations** can grow rapidly (for `n` Boolean flags, `2^n`), though not every combination is permitted or occurs in practice. This metric explains why flag lifecycles need management; it is not proof to delete flags indiscriminately.

Crucially, always state the **source, time window, and scope** of data. "No OFF calls this week" from a staging cluster cannot represent all of production. Risk assessment should walk hand-in-hand with support contracts, job schedules, and incident history.

## 11. Practice Exercises: Cross-Checking Paths and Compatibility

**Scenario A — All tenants are ON.**

A dashboard shows `useShippingV2` ON for 100% of tenants for 30 days. Code still contains the OFF branch and API v1; the team wants to delete everything in one pull request. What do you check?

Hint: confirm that 100% applies to servers, workers, all environments, and all overrides; ask about rollback needs and real usage cycles. Then check v1 consumers and contracts. There may be sufficient basis to remove the OFF branch **inside checkout**, yet insufficient basis to retire API v1 or delete the old fee function.

**Scenario B — New price differs from old price.**

Someone calls switching all customers from a 30,000 fee to 20,000 a "code-cleanup refactoring." Why is this description wrong?

Hint: at `subtotalVnd=100_000`, observed output changes. This is a policy/rollout decision requiring approval, risk assessment, and dedicated tests. Only *after locking the policy*, removing unneeded branching for migrated cohorts is structural cleanup.

**Scenario C — Zero traffic yet active contract.**

The gateway logs zero `GET /v1/quote` requests for two months. A partner has a v1 API support contract through quarter-end and reconciles only quarterly. Can the endpoint be removed now?

Hint: never infer from zero traffic alone. Cross-check support commitments, contact partner owners, usage cycles, upgrade readiness, and deprecation processes. Ending support must be a managed decision, not merely code optimization.

**Scenario D — Function with "no references."**

A `decodeLegacyOrderPayload` function has no direct calls in code; however, a replay job uses the handler name in a config file or message type. What is the reasonable conclusion?

Hint: static search does not cover dynamic calls. Inspect registries, configs, message-handling paths, and data still sitting in queues/backups before deleting. If the job has retired, gather evidence regarding historical data and operational obligations.

**Scenario E — Flag serves as both rollout and kill switch.**

The product already uses v2 for all checkouts, yet on-call still uses the flag to turn off the v2 policy if a pricing provider fails. Should the flag be removed immediately?

Hint: not if this remains a confirmed recovery mechanism. You can separate rollout goals from operational kill switches, design another safe fallback path, and only then remove the old branch if both operations and business approve.

**Scenario F — Historical orders get their fees changed.**

At order creation, the system stored only subtotal, not the fee or policy version. The history UI calls the current fee function again. After removing v1, customers see last year's shipping fee change from 30,000 to 20,000. What kind of bug is this?

Hint: historical data was relying on **current rules** instead of conditions at order finalization time. Design proper snapshot storage or business versioning; never assume deleting old code is always safe just because the current API uses v2.

**Scenario G — Two paths both writing data.**

A team wants to call both `createInvoiceV1` and `createInvoiceV2` to compare results in production. Each function writes an invoice and emits events. Can shadow mode be deployed directly?

Hint: no. Two real calls risk duplicate invoices and side effects. Design pure comparison calculations, non-writing simulations, integration tests in suitable environments, or an observation mechanism with verified idempotency.

**Scenario H — Duplicated code yet two branches must stay.**

V1 and v2 currently share the same free-shipping condition above 500,000 VND. An author proposes merging both policies into one function and deleting version names. Is this sensible?

Hint: only **part** of the rule overlaps. Fees below the threshold still differ and the v1 contract still exists. You can consider sharing a constant or a single check if that policy genuinely remains shared long-term, without conflating the entire behavior or lifecycles of the two versions.

## 12. Checklist Before Deleting Dead or Redundant Code

### Verifying "End of Duty"

- Clearly distinguished **the flag**, the flag-selected branch, **the legacy function**, and **the old API/entry point**?
- Could the code be invoked dynamically, via DI, plugins, jobs, queues, cron, SDKs, or external configs?
- Does telemetry cover production, deployment regions, tenants, client versions, and **business cycles** accurately?
- Are there API support commitments, partner contracts, archived data, backups, or audits to preserve?
- Does the flag still act as a rollback/kill switch or long-term entitlement?

### Verifying Behavior and Rollout Plan

- Are differences in values, errors, formats, and side effects between v1 and v2 known?
- Does removing the branch **alter behavior**? If so, has the policy decision been approved and communicated to stakeholders?
- Do current tests protect both branches pre-rollout and remaining supported paths post-rollout?
- Is the rollback/recovery procedure confirmed once binaries no longer contain the old branch?
- Is someone accountable for monitoring incidents, API usage, and end-of-support criteria?

### Cleaning Thoroughly Without Breaking Compatibility

- After removing a path, were unused configs, flag keys, mocks, route/DI entries, docs, and tests **with no remaining duties** removed?
- Are tests, parsers, snapshots, or versioning required for contracts and historical data preserved?
- Were "unused" detection tools and metrics interpreted with real context rather than treated as automated delete commands?
- Did branch count and maintenance complexity decrease without introducing unverified risks?

**Key point to remember:** Old code should be considered *dead* only when proved to have no remaining paths or duties to maintain; *redundant* code should be removed only when contracts are understood and preserved. A completed rollout flag does not mean the old function and API v1 are both useless. Separate **behavior transition**, **compatibility preservation**, and **structural cleanup**, using tests and operational evidence to choose when to remove rather than deleting mechanically.
