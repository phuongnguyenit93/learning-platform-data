# Preventing Dead Code from Being Copied and Maintained as Active Functionality

> **Chapter:** Dead and Redundant Code  
> **Scope:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; verify with context, tests, and metrics, then choose refactoring instead of mechanical deletion/edits.

**Dead code** does more than waste storage space. It can masquerade as a valid solution: the function still has a sensible name, remains exported, documentation examples still call it, old tests remain green, and newcomers copy it into new features. When that happens, a branch thought to be retired is **resurrected as active functionality**, dragging along outdated rules, missing security checks, mishandled data, or a second source of truth.

This lesson explains how to **identify, verify, isolate, and prevent the spread of dead or redundant code**. The focus is not "delete everything clean," but **preventing code with no remaining responsibility from becoming the reference pattern for new changes**, while preserving compatibility, rollout, recovery, or audit paths that remain legitimately in use.

After this lesson, you can:

- Distinguish **unreachable code**, **unused code**, **obsolete code**, **redundant code**, and **deprecated yet still used** code.
- Investigate usage scope via call graphs, reference searches, configurations, telemetry, contracts, and tests; do not equate "no coverage" with "dead."
- Prevent copying old functions through **defining active APIs**, isolating legacy code, planned deprecation, import checks, and updating examples/docs.
- Choose between **deleting**, **removing from public APIs**, **updating call sites**, **isolating for compatibility**, or **retaining per policy**, based on evidence.
- Write characterization tests, caller tests, and historical-branch tests to safeguard behavior when replacing or removing code.
- Measure the risk of accidental reuse without relying solely on lines deleted.

## 1. Calling Each Type of "No Longer Useful Code" by Its Proper Name

The concepts below are related yet **not strictly equivalent**:

| Form | Description | Example | Safe to Delete Immediately? |
| --- | --- | --- | --- |
| **Unreachable code** | Execution path cannot be reached within a proved context | Statement after an unconditional `return` in the same branch | Usually a good candidate, though check builds and semantics |
| **Unused code** | No usage found within the observed scope | Private function uncalled in its module | Can be deleted after inventorying proper scope |
| **Obsolete code** | Rule replaced in business logic | Old pricing formula still sitting inside a new service | Delete only after confirming no historical/compatibility requirement remains |
| **Redundant code** | Code that does not change observable behavior or duplicates another rule | Always-true condition, unnecessary repeated computation | Must prove equivalence, especially with side effects |
| **Deprecated code** | API discouraged for new callers yet possibly still running | `@deprecated` function serving legacy clients | **Not** automatically synonymous with dead code |
| **Dormant code** | Feature disabled yet re-enableable via flags, configs, or rollout | `featureFlag("new_checkout")` branch currently false | Do not automatically treat as unused |
| **Dead commented-out code** | Code disabled via comments, lingering in source | Old implementation lines kept "for reference" | Typically move needed knowledge into tests/docs, rely on version control for history |

A `@deprecated` function may still be invoked daily. A branch unhit in tests may be a recovery path during external system outages. A class unimported in the main app may be an entry point for a plugin or standalone script.

**Fundamental rule:** "No callers found" is a **search result within a scope**, not absolute proof of dead code.

### Redundant Code Is Not Necessarily Unexecuted Code

Example:

```ts
function calculateSubtotalCents(lines: OrderLine[]): number {
  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  const unnecessaryCopy = subtotalCents;
  return unnecessaryCopy;
}
```

`unnecessaryCopy` executes, yet in this example adds no meaning. However, when simplifying expressions involving getters, current time, randomness, I/O, or mutation, never assume every evaluation yields the same result. Likewise, two functions sharing a formula are not necessarily "redundant" if they belong to **two policies with independent reasons to change**.

## 2. Why Does Dead Code Easily Get Copied into New Features?

An old function can stay "alive" in team awareness even after it stops being the standard path:

| Spread Source | Situation | Consequence |
| --- | --- | --- |
| **Public export** | IDE autocompletes `quoteShippingLegacy` right next to the new API | New callers pick the wrong policy |
| **Old code samples/docs** | README, wiki, snippets still call the replaced function | Newcomers copy valid syntax yet wrong contracts |
| **Old tests still green** | Unit tests protect only the outdated formula | Makes the API appear still endorsed |
| **Ambiguous naming** | `getShippingPrice`, `getShippingPrice2` | Unclear which is the canonical source |
| **Shared helpers without clear owners** | Forgotten function sitting in `utils` | Multiple modules reuse it unintentionally |
| **Long-lived disabled branch** | Old flag lacks owner/removal criteria | Branch gets copied, or flipped back on with newer data |
| **Old code used as a PR template** | Developers copy-paste validation/transaction blocks | Spawns Duplicate Code or repeated security flaws |

This ties into **Shotgun Surgery**: a rule gets updated in the canonical API, yet the old version keeps resurfacing elsewhere. It also breeds **Duplicate Code** with multiple sources of truth; classes bloat by holding both current and past flows (**Large Class**), and callers dig into outdated helpers (**Feature Envy**).

**Preventing new reuse** is a separate task, not solved merely by proving a function currently has no callers.

## 3. Case Study: An Old Quote Function "Resurrected" in a New Feature

Suppose a delivery system has two pricing policy versions. In this illustrative problem:

- `V1`: base fee 2,000 cents, 300 cents per started kg.
- `V2`: base fee 2,500 cents, 400 cents per started kg.
- Both add 800 cents if the zone is `REMOTE`.
- Weight is a positive integer in grams, rounded up in 1 kg blocks.

These are hypothetical figures, not real shipping rates. A real system must also examine weight limits, currency units, price locking, discounts, taxes, and data history.

### 3.1. Code Already Has a New Path Yet Still Exports the Old Formula

```ts
type ShippingZone = "LOCAL" | "REMOTE";

type ShippingQuote = Readonly<{
  weightGrams: number;
  zone: ShippingZone;
}>;

function validateQuote(input: ShippingQuote): void {
  if (!Number.isSafeInteger(input.weightGrams)
      || input.weightGrams <= 0) {
    throw new Error("Invalid weight");
  }
}

// Old function no longer called directly by internal checkout.
export function quoteShippingV1(input: ShippingQuote): number {
  validateQuote(input);
  const billableKg = Math.ceil(input.weightGrams / 1_000);
  const remoteFee = input.zone === "REMOTE" ? 800 : 0;
  return 2_000 + billableKg * 300 + remoteFee;
}

// Current policy used when quoting new orders.
export function quoteShippingV2(input: ShippingQuote): number {
  validateQuote(input);
  const billableKg = Math.ceil(input.weightGrams / 1_000);
  const remoteFee = input.zone === "REMOTE" ? 800 : 0;
  return 2_500 + billableKg * 400 + remoteFee;
}

export function checkoutShippingFeeCents(
  input: ShippingQuote
): number {
  return quoteShippingV2(input);
}
```

Suppose an initial inventory shows **current checkout only calls V2**. That is **insufficient** to conclude `quoteShippingV1` is dead because:

1. The function remains **exported**; package consumers or JavaScript runtimes outside the inspected repo scope may call it.
2. A historical quoting contract may still require V1 for orders finalized under the old policy.
3. Documentation and examples may still present V1 as a normal choice.

### 3.2. A New Feature Accidentally Copies Outdated Code

A developer building a shipping-fee preview page finds `quoteShippingV1` and writes:

```ts
// Wrong per the hypothetical contract: NEW order preview must use V2 policy.
export function previewNewOrderShippingFeeCents(
  input: ShippingQuote
): number {
  return quoteShippingV1(input);
}
```

With `weightGrams=1200` and `zone="REMOTE"`:

| Calculation Path | Formula | Result |
| --- | --- | ---: |
| V1 | 2,000 + 2 × 300 + 800 | **3,400 cents** |
| V2 | 2,500 + 2 × 400 + 800 | **4,100 cents** |
| New preview mistakenly using V1 | Equals V1, not V2 | Off by **700 cents** |

At this point, `quoteShippingV1` is **no longer "uncalled" inside the repo**: preview turned it into a real dependency. The right action is not blindly deleting V1 and breaking the build, but **fixing the wrong caller**, locking down preview's real contract, and then inventorying whether V1 still has any valid role.

### 3.3. Target Design Pattern: Named Active API and Bounded Legacy Path

First fix the new-order preview to use the same canonical current policy as checkout:

```ts
// Replacement version of the preview function above.
export function previewNewOrderShippingFeeCents(
  input: ShippingQuote
): number {
  return checkoutShippingFeeCents(input);
}
```

**There is no need to export V2 coefficients for callers to assemble manually.** A domain-named call path shows readers where to obtain official quotes.

For V1, only two evidence-based options remain:

- **No consumers or contracts to preserve** within verified scope: delete V1, remove exports and old examples, update tests. This is dead-code removal.
- **Genuine historical or compatibility demand**: isolate V1 inside a bounded legacy component, state selection criteria clearly, and discourage new callers; prepare an end-of-support plan if permitted.

For example, if business confirms **orders finalized under V1 must be recalculated using V1 rules** (an example only, not a default truth for every system), routing can live in a historical use case:

```ts
type HistoricalOrderQuote = Readonly<{
  quote: ShippingQuote;
  pricingVersion: "V1" | "V2";
}>;

function quoteExistingOrderCents(
  order: HistoricalOrderQuote
): number {
  // Select V1 only for orders actually finalized under V1.
  // Do not infer version solely from current date.
  if (order.pricingVersion === "V1") {
    return quoteShippingV1(order.quote);
  }
  return quoteShippingV2(order.quote);
}
```

This is **a different scenario** where V1 remains legitimately used; do not apply it if orders store finalized monetary snapshots that the system **must not recalculate**. For real billing/auditing, reading finalized amounts directly may be necessary instead of recalculating from current inputs.

**Desired boundary:** new features see only the new quoting API; only a historical module or compatibility adapter (if any) is permitted to access V1. If legacy code stays for out-of-repo consumers, it needs a clear contract and sunset path, never disguised as a recommended API.

## 4. Distinguishing Truly Unused from Infrequently Used

No single tool answers every case accurately. Verify according to **application scope and entry-point types**.

| Method | What It Can Find | Critical Limitation |
| --- | --- | --- |
| **Find References / call graph** | Static calls, imports, symbol references in project | Misses dynamic string calls, reflection, plugins, runtime imports, out-of-repo consumers |
| **Text search** | Symbol names, routes, events, schemas, old examples/docs | Can yield false positives; renames/aliases can hide callers |
| **Linter/compiler** | Unused variables, imports, parameters; obvious unreachable code | Public exports unused internally may still be used externally |
| **Test coverage** | Lines touched by tests | Untouched lines **do not prove dead code** |
| **Telemetry/logs/metrics** | Real call volume during observation window | Misses rare events, low-traffic tenants, disaster recovery, quarterly jobs |
| **Feature flags/configs** | Which branches are enabled per environment/cohort | Currently false does not prove never enabled |
| **API/event consumer inventory** | Dependent packages, clients, jobs, plugins, or subscriptions | Requires deployment scope and versioning policy context |
| **PR/bug history** | Why code was kept, migration plans, or fallback paths | Can be stale; must confirm against current code and owners |

### Multi-Source Verification Model

```mermaid
flowchart TD
    A["Dead / redundant code candidate"] --> B["Inventory symbols, routes, imports, exports"]
    B --> C["Read config flags, dynamic entry points"]
    C --> D["Cross-check tests, telemetry, consumers"]
    D --> E{"Valid usage contract?"}
    E -- "Yes" --> F["Keep/isolate; block misuse"]
    E -- "Unknown" --> G["Mark UNKNOWN, gather more evidence"]
    E -- "No, proved" --> H["Lock baseline then delete step by step"]
    F --> I["Test and verify active paths"]
    G --> I
    H --> I
    I --> J["Update docs, examples, lint, export visibility"]
```

The "unknown" branch is a **valid professional outcome**. Do not delete a disaster recovery path just because 30 days saw zero events; nor let newcomers use it for new features while verification is ongoing.

### Special Attention: Entry Points Without Static Callers

- Callbacks registered via decorators/annotations or string names.
- HTTP handlers, CLI commands, cron jobs, queue consumers.
- Automatic dependency injection, plugin loading, reflection.
- Native interfaces/FFI, generated code, and published package versions.
- Feature flags, per-tenant rollouts, or recovery modes.

An `onMessageReceived` function may have zero callers anywhere in source, yet be invoked by the runtime when messages arrive. Before deleting, inspect the **registration mechanism** and external system contracts, not just the call graph.

## 5. Do Not Let Outdated Code Look Like the Standard API

Finding V1 is not enough; you must **reduce the chance new callers pick it by mistake**. Several combined safeguards:

| Safeguard | Purpose | Limitation |
| --- | --- | --- |
| **Clear naming** | `quoteShippingV1Legacy` is not mistaken for current quoting | Names do not prevent wrong imports |
| **Avoid internal export** | Reduces IDE autocomplete and exposure | Do only when it breaks no valid consumers |
| **Separate legacy module or package** | Only the compatibility area may depend on V1 | May require migration; avoid cyclic dependencies |
| **`@deprecated` with replacement** | Warns readers and IDEs | Does not cause compiler errors or block runtime |
| **Lint restricted imports** | Fails CI on importing V1 into new features | Must scope paths properly and manage exemptions |
| **Caller tests** | Preview and checkout use current policy | Tests must assert independent expected values, not just compare two helpers |
| **Update snippets/docs** | Avoid offering "working yet wrong examples" | Out-of-repo docs/old releases need separate handling |
| **Removal milestone and owner** | Avoid maintaining legacy indefinitely | Milestones must track consumer state, not just dates |

TypeScript example for a function still serving a legacy API:

```ts
/**
 * @deprecated Only for integrations finalized under the V1 rate table.
 * Do not use for new orders; use checkoutShippingFeeCents().
 * Check the compatibility plan before removing this export.
 */
export function quoteShippingV1(input: ShippingQuote): number {
  // V1 implementation of the example.
  // In a real project, keep the real tested implementation.
  validateQuote(input);
  const blocks = Math.ceil(input.weightGrams / 1_000);
  return 2_000 + blocks * 300
    + (input.zone === "REMOTE" ? 800 : 0);
}
```

Note: this **illustrates updating documentation on the same V1 function**, not declaring V1 a second time. Adding `@deprecated` does not automatically protect callers; it is only a signal layer. If whether V1 integrations exist is unknown, phrase it as **"consumers not yet verified"** rather than asserting a historical contract exists.

### Blocking Imports into New Features via Conventions and Tooling

In an ESLint-based repo, we can **illustrate** restricting imports from a legacy module:

```js
// Illustrative rule convention inside an appropriate project ESLint config.
const restrictedImportRule = {
  "no-restricted-imports": [
    "error",
    {
      paths: [
        {
          name: "./legacy-shipping",
          importNames: ["quoteShippingV1"],
          message: "New orders must use checkoutShippingFeeCents."
        }
      ]
    }
  ]
};
```

This is a **configuration example**, not a complete config file to copy-paste into every project. Import paths, aliases, rule scopes, parsers, ESLint versions, and setups vary by repo. Overrides may be needed for **compatibility modules legitimately permitted to use legacy**. Once old code is verified unused, **deleting the symbol** is usually simpler and safer than banning imports of code still sitting around.

**Strong prevention is layered:** naming + export boundaries + tests + reviews + documentation + migration policy. Relying solely on a "do not use" comment is rarely enough.

## 6. What Should Tests Verify When Replacing a Caller Using Old Code?

Tests must prove **current business meaning**, not just check that two new functions yield the same wrong result.

### 6.1. Contract Table for the Example

| Input | V1 | Current V2 |
| --- | ---: | ---: |
| 1,000 g, LOCAL | 2,300 cents | 2,900 cents |
| 1,200 g, LOCAL | 2,600 cents | 3,300 cents |
| 1,200 g, REMOTE | 3,400 cents | **4,100 cents** |
| Weight 0 | `Invalid weight` | `Invalid weight` |
| Fractional weight | `Invalid weight` | `Invalid weight` |

This table shows the old version **can still be valid for historical transactions**, yet is not the policy for new orders.

### 6.2. Unit Tests Preventing V1 Resurrection in New Preview

```ts
import { describe, expect, it } from "vitest";

describe("new-order shipping policy", () => {
  const quote: ShippingQuote = {
    weightGrams: 1200,
    zone: "REMOTE"
  };

  it("checkout uses V2 policy", () => {
    expect(checkoutShippingFeeCents(quote)).toBe(4100);
  });

  it("new-order preview also uses V2 pricing", () => {
    expect(previewNewOrderShippingFeeCents(quote)).toBe(4100);
  });

  it("still rejects invalid weight", () => {
    expect(() => checkoutShippingFeeCents({
      weightGrams: 0,
      zone: "LOCAL"
    })).toThrow("Invalid weight");
  });
});
```

This test prevents a specific regression: a preview accidentally calling V1 would return **3,400** instead of **4,100**. It asserts **independent expected values**, not just `preview === checkout`; if both are misconfigured together, equality alone does not prove correctness.

### 6.3. If V1 Retains a Valid Contract, Test Separately Instead of Copying into New Paths

```ts
describe("historical shipping contract, if supported", () => {
  it("uses V1 only when order was finalized under V1", () => {
    const quote: ShippingQuote = {
      weightGrams: 1200,
      zone: "REMOTE"
    };

    expect(quoteExistingOrderCents({
      quote,
      pricingVersion: "V1"
    })).toBe(3400);

    expect(quoteExistingOrderCents({
      quote,
      pricingVersion: "V2"
    })).toBe(4100);
  });
});
```

**Add this kind of test only if the business genuinely needs to recalculate historical prices by policy version.** A system storing finalized amounts should prioritize verifying it does not recalculate when unauthorized.

### 6.4. Contract and Side-Effect Tests

If old code performs I/O, checking monetary amounts is not enough. Examine:

- Are events still emitted, databases written, or APIs called at the right times?
- Do error types and messages received by callers change?
- Does call frequency increase due to retries/copy-paste?
- Is a removed fallback still enabled in another configuration?
- When removing a handler, do external event consumers lose messages?
- Does changing code alter migration data, serializers, cache keys, or transactions?

Use fakes/spies to inspect traces in unit tests; use integration/contract tests to verify system boundaries. **Do not call both policies against a live gateway to compare** if they cause irreversible side effects.

## 7. Process for Deleting Code Proved No Longer Needed

**Proper deletion** usually requires more than a `Delete` keystroke, yet does not necessarily require extra abstraction:

1. **State the rationale:** "V1 no longer serves new orders; investigate whether any historical consumers remain."
2. **Bound the scope:** inventory static usages, exports, external APIs, plugins, jobs, and feature flags. Record clear scope and unknowns.
3. **Identify the canonical source:** which current API/policy replaces it? Does it have a clear name and protective tests?
4. **Prevent new misuse:** fix wrong callers, update examples, mark deprecated, and restrict imports (where needed).
5. **Protect the baseline:** test outputs, errors, rare branches, boundary contracts, and confirmed rollout/rollback cases.
6. **Unwind usage in stages:** migrate valid consumers, keeping compatibility adapters only if needed; avoid forcing simultaneous rollouts when clients cannot upgrade together.
7. **Delete genuinely redundant code:** remove implementations, exports, expired configs/flags, commented-out code, tests **serving only non-existent contracts**, wrong snippets, and stale docs.
8. **Verify post-deletion:** run appropriate build/typechecks, relevant tests, contract/integration tests, route/job/consumer checks; record decisions and remaining risks.

### Candidate Lifecycle Diagram

```mermaid
flowchart LR
    S["Unused candidate"] --> E{"Sufficient evidence?"}
    E -- "Not yet" --> U["UNKNOWN: monitor, block new callers if needed"]
    E -- "Has valid consumers" --> L["LEGACY: isolate, make compatibility plan"]
    E -- "No remaining contracts" --> R["RETIRED: migrate callers, test, delete"]
    U --> E
    L --> E
    R --> V["Verify build, tests, and documentation"]
```

The labels `UNKNOWN`, `LEGACY`, and `RETIRED` in the diagram are **analytical states**, not instructions to edit project metadata. Distinguish them from documentation authoring states.

### Special Caution with Feature Flags and Rollbacks

A branch with flag `false` in **current** production may still be a rollback path. Delete only when the rollout plan confirms the old branch is no longer needed and re-enabling has been disabled/removed per process. Deleting code while leaving the flag, or deleting the flag while scattering old branches across services, increases confusion.

In systems whose consumers upgrade asynchronously, an **expand → migrate → contract** strategy may be required: deploy the new API, migrate consumers, measure/verify old versions, and only then remove compatibility. Do not set arbitrary deadlines or declare all consumers migrated solely from internal tests.

## 8. When "Unused" Is the Wrong Conclusion: Key Counterexamples

### 8.1. A Handler Invoked Indirectly by a Framework

```ts
// Illustrates intent; registration depends on framework.
class PaymentWebhookHandler {
  async onWebhook(payload: unknown): Promise<void> {
    // Entry point from HTTP/webhook adapter.
  }
}
```

Seeing no `new PaymentWebhookHandler().onWebhook(...)` calls in source **does not mean the handler is dead** if the framework/container registers it via metadata, routes, or dependency injection. Check registration mechanisms and HTTP contracts before deleting.

### 8.2. Rare Fallbacks

Branches handling replica DB disconnect, region failover, or checkpoint recovery may not appear in most traces. Low coverage is a reason to **add fault-injection/tests**, not proof it can be deleted.

### 8.3. A Public Export Unused Within the Package

A package may have consumers in other repositories or published versions. Changing an API is a **compatibility decision**, not mere code hygiene. Without a definitive consumer list, document verification limits and schedule deprecation.

### 8.4. Historical Business Code Still Used for Auditing

An old policy may not serve new transactions yet still be needed to explain, reconcile, or reconstruct historical outcomes. Distinguish **finalized amounts** from **recalculation**; do not delete traceability when audit obligations demand it.

### 8.5. Code Kept as Reference Documentation

If you only need to record **why an earlier algorithm was replaced**, production code is not the only place to store knowledge. Decisions can be recorded in documentation and regression tests, letting version control keep the old source. Yet if it is a **reference implementation** that must run in compatibility checks, give it a clear name, scope, and tests rather than mixing it into the active API.

## 9. Preventing Duplication of Old Logic During Review

In a PR with suspicious copy/paste, instead of commenting only "don't duplicate," reviewers can check:

| Review Question | Purpose |
| --- | --- |
| Is the source function still the **recommended API**? | Prevent copying retired or deprecated logic |
| Does the new policy share semantics and lock-in timing? | Avoid treating similar syntax as identical contracts |
| Are there independent tests proving the right result? | Avoid guarding the same bug across two copies |
| Have validation, security, errors, or transactions changed since the old version? | Avoid resurrecting bugs fixed in the active API |
| Which module/policy owns the rule; can it be called via a stable contract? | One owner of responsibility instead of copies |
| Does legacy need keeping for specific consumers or just "to be safe"? | Prevent accumulating code with no removal criteria |
| Are docs/snippets/autocomplete leading newcomers to the wrong function? | Prevent repeating the mistake in future PRs |

**Do not force reuse of every similar-looking algorithm.** If two policies genuinely change independently, keep them separate with clear names/modules. The goal is **reducing sources of drift**, not forcing all similar code to call one shared helper.

### Fighting "Duplication" Born from the Past

A common warning sign is multiple modules containing:

```ts
// Pattern that often causes long-term bugs:
const fee = legacyBase + Math.ceil(weight / 1000) * legacyRate;
```

If one team migrated to `quoteShippingV2` while other modules copied the legacy formula, rather than creating a shared helper for the old copies:

1. Confirm **whether those call sites serve new orders or historical orders**.
2. For new orders, update callers to use the **active API** and test pricing independently.
3. For historical orders, keep version-named policies if required by contract.
4. Prevent future duplication with appropriate import boundaries, docs, reviews, and CI.

A duplicate copy rarely serves as a valid "benchmark" for keeping old code. Return to **semantics and responsibility**.

## 10. Useful Metrics and Their Limits

| Signal | What It Is Used For | What Cannot Be Concluded |
| --- | --- | --- |
| Number of statically unreferenced functions/branches | Screen candidates | That all candidates are dead |
| Coverage of old branches | Know where more tests or analysis are needed | Uncovered means unused |
| Callers of deprecated API | Track migration **within inventoried scope** | Zero out-of-repo consumers remain |
| Telemetry count of legacy calls | Observe usage frequency and conditions | Zero events = definitely never called |
| New PRs importing legacy module | Measure prevention of misuse | Every legacy import is invalid |
| Snippets/docs pointing to old API | Locate spots misleading newcomers | Every old doc must be deleted, even intentional history |
| Bugs caused by copying outdated logic | Real impact evidence | Deleting code alone stops other bugs |
| Unowned rules/feature flags | Prioritize lifecycle reviews | Flags can be safely deleted without a plan |

Instead of a KPI like "how many lines were deleted," evaluate **active API confusion count, new callers misusing legacy, edit points when policies change, and regressions from old sources of truth**. Metrics help scope and monitor; they do not replace professional verification.

## 11. Applied Exercises

### Exercise A — Function Unreferenced in the Repository

A package exports `formatLegacyInvoice()`. Searching inside the app shows no callers, yet the package is published to partners. Can the function be deleted immediately?

*Hint:* Insufficient evidence. Determine the public contract, consumer versions, and potential calls from JS/outside the repo. Consider deprecating, introducing a new API, tracking migration, and versioning before removal.

### Exercise B — Temporarily Disabled Flag

`legacyCheckout` sits behind `enableLegacyCheckout=false` in production. Logs show zero calls over 30 days. The team wants to delete it quickly to cut 400 lines. What should be asked?

*Hint:* Is the flag used for rollback or specific tenants? Is it enabled in any other environment? Are sunset plans and recovery path tests in place? Zero logs in an observation window does not prove the contract has ended.

### Exercise C — Copy-Pasting Old Code

A new Preview page imports `quoteShippingV1` because it was the first example in the docs. For 1200 g in REMOTE, preview shows 3400 cents while checkout shows 4100. How do you address both the **current bug** and the **root cause of recurrence**?

*Hint:* Fix preview to use the active API, add independent price and caller tests. Then update examples, naming/exports/deprecation/linting as needed so future features do not import V1 again. Do not delete V1 before evaluating historical consumers.

### Exercise D — Tests "Keeping Alive" an Old Policy

An old helper is called only by outdated unit tests, with no valid consumers. Should production code stay solely because those tests remain green?

*Hint:* Green tests only say the function meets old expectations. If the contract has ended, verify and remove both the helper and tests tied exclusively to the retired contract; keep regression tests against reverting to wrong behavior if valuable.

### Exercise E — Same Logic, Two Responsibilities

`calculateMarketingDiscount` and `calculateSupplierRebate` both calculate 5%. Marketing switched to a 7% policy while rebate stays 5%. A helper `calculateFivePercent()` is still imported by both modules. Is this dead code, Duplicate Code, or wrong abstraction?

*Hint:* Possibly **semantically wrong code sharing** and a source of outdated rules. Read each domain's contract instead of forcing two policies into one function solely due to past syntactic similarity. Point marketing callers to their clearly owned policy, testing distinct cases.

### Exercise F — Dynamic Entry Point

A handler has no static callers and is untouched by tests, yet carries a decorator registering an event consumer. What needs verification before deletion?

*Hint:* Registration mechanism, remaining subscriptions, payloads, environments/tenants, external consumers, and failures when no handler exists. Coverage alone is insufficient proof.

### Decision Dossier Template for a Dead Code Candidate

```text
Candidate:          quoteShippingV1
Reason suspected:   New checkout already uses quoteShippingV2
Inventoried scope:  Current repo, public exports, docs, tests
Unknown scope:      Packages/consumers outside repo
Canonical policy:   checkoutShippingFeeCents for new orders
Spread risk:        Old examples and auto-import point to V1
Defect evidence:    New preview computed 3400 instead of 4100 cents
Immediate action:   Migrate preview; test callers; fix docs
Compatibility path: Keep V1 only if a real historical contract exists
Prevention:         Legacy naming, export/import bounds, reviews, CI
Removal criteria:   Consumers/contracts verified ended
Tests:              Current pricing and errors; historical contract if any
Desired outcome:    New orders have one canonical fee quote source
```

## Key Takeaways

**Dead code does not merely take up space: if it remains visible as an API, example, or copy-paste source, it can be "resurrected" as active functionality carrying outdated rules.** Distinguish unexecutable code, code unreferenced within inventoried scope, deprecated code with active users, fallback branches, and truly redundant code. Use **context, references, contracts, telemetry, tests, and change history** to verify. Then **prevent new callers from misusing it**, isolate legacy parts that must stay, migrate valid usages, and delete only when evidence and compatibility policies allow. Good refactoring does not just cut lines—it helps **the next developer recognize the active path and avoid accidentally copying an expired rule**.
