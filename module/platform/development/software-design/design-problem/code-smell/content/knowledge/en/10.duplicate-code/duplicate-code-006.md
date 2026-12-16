# Parameterizing Differences While Keeping Call Sites Clear

> **Chapter:** Duplicate Code  
> **Scope:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells such as Duplicate Code, Long Method, Large Class, Feature Envy, and Shotgun Surgery; verifying with context, tests, and metrics before refactoring.

When two code snippets look nearly identical, a developer's natural impulse is to extract them into one shared function. If they differ only in a few constants, input values, or one calculation step, you can **parameterize the varying part** and reuse the invariant core. Yet poorly chosen abstraction can make code harder to read: callers have to pass a string of `true/false` flags, hard-to-trace callbacks, or a config object stuffed with unrelated options. Worse, two business rules that **only coincidentally resemble each other** can become forced to change together.

The goal of this lesson is to use **Duplicate Code as a signal to investigate**, identify what genuinely shares semantics, place variations in the right spot, and keep **usage flows clear**. A good refactoring lets readers look at a caller and immediately see "what business task it performs," while needing only **one edit location** when a genuinely shared rule changes.

After studying this lesson, you will be able to:

- Distinguish **syntactic duplication**, **algorithmic duplication**, and **business-rule duplication**.
- Identify the stable part and the varying part across near-identical snippets.
- Choose between value parameters, Parameter Objects, enums/policies, or Strategy based on the nature of the difference.
- Avoid Boolean Flags, "all-in-one" config bags, and abstractions that obscure side-effect ordering.
- Write characterization tests and contract tests to check outputs, errors, call counts, and before/after flows.
- Recognize situations where **two similar snippets should stay separate** because they have independent reasons to change.

## 1. When is Duplicate Code harmful?

**Duplicate Code** is when the same structure or rule appears repeatedly across multiple locations. The harm is not merely extra lines of code, but the risk that **a change must be applied synchronously across all copies**: the team edits one spot, forgets another, and creates inconsistent behavior.

However, not every similarity is design debt. Two snippets with identical syntax belonging to **two different policies** may stay separate so each policy can evolve independently.

| Phenomenon | Example | Key question |
| --- | --- | --- |
| **Syntactic duplication** | Two places call `Math.round(value * 100)` | Do they share the same rounding rule and units? |
| **Algorithmic duplication** | Two places compute 1-hour blocks via `Math.ceil(minutes / 60)` | Do they share boundary conventions, limits, and timing? |
| **Domain-rule duplication** | Two flows check the same voucher value cap | Who owns the rule? If edited, must both places change together? |
| **Technical sequence duplication** | Both run validate → write DB → emit event | Are errors, transactions, retries, and business requirements equivalent? |
| **Temporary coincidence** | Two policies happen to charge the same fee today | Is there evidence they will continue changing together? |

In design, a more useful question than "what percentage of these two snippets match?" is:

> **"If the rule in snippet A changes, must snippet B change for the same reason?"**

If **yes**, it is a candidate for a single source of truth. If **no**, forcing them together risks a wrong abstraction. If **unclear**, investigate further through change history, business requirements, tests, and conversations with rule owners.

### "One source of truth" does not mean "one single entry flow"

You can share the **calculation formula** while keeping two distinct entry points for Standard and Express. That keeps the shared policy in one place while callers still express **the exact business intent**. Conversely, a generic `process(input, isExpress, useLegacy, sendEmail, audit)` leaves callers unclear about what the call actually executes.

## 2. Analyzing similarities and differences before parameterizing

For each pair of snippets, separate three layers of information:

1. **Invariant part:** steps, conditions, and contracts that are genuinely shared.
2. **Varying part:** values, policies, or algorithms allowed to differ.
3. **Caller intent:** why the call site selects a variant and what outcome it expects.

A short comparison table guides the decision:

| Element | Flow A | Flow B | Classification |
| --- | --- | --- | --- |
| Input precondition | Weight must be a positive integer | Same rule | Shared-rule candidate |
| Billable-weight calculation | Round up in 1 kg blocks | Same rule | Shared-algorithm candidate |
| Base fee | 2,000 cents | 5,000 cents | Intentional difference |
| Per-billable-kg fee | 300 cents/kg | 700 cents/kg | Intentional difference |
| Remote surcharge | 1,000 cents | 1,000 cents | Shared-rule hypothesis, needs confirmation |
| Usage intent | Quote Standard shipping | Quote Express shipping | Preserve clear business names |

Importantly, **do not parameterize everything just because you can**. If the remote surcharge is truly shared by policy, a shared constant is clearer than a config field passed on every call. If the business later decides the two services need distinct surcharges, update the model and tests then.

## 3. Case study: two duplicated shipping-fee calculations

Suppose an application offers two shipping services: **Standard** and **Express**. Both accept weight in **grams** and a delivery zone `LOCAL` or `REMOTE`. Billable weight counts 1 kg blocks, rounded **up**; remote zones add 1,000 cents. Only the **base fee** and **fee per started kg** differ.

All numbers below are an **illustrative policy**, not a real carrier rate card. Monetary values use integer cents in a single system-agreed currency. Max weight limits, taxes, and multiple currencies require dedicated rules in production software.

### 3.1. Before refactoring: formula written twice

```ts
type ShippingZone = "LOCAL" | "REMOTE";

function quoteStandardShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const billableKg = Math.ceil(weightGrams / 1_000);
  const remoteSurchargeCents = zone === "REMOTE" ? 1_000 : 0;
  return 2_000 + billableKg * 300 + remoteSurchargeCents;
}

function quoteExpressShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const billableKg = Math.ceil(weightGrams / 1_000);
  const remoteSurchargeCents = zone === "REMOTE" ? 1_000 : 0;
  return 5_000 + billableKg * 700 + remoteSurchargeCents;
}
```

What repeats: weight validation, 1 kg block rounding, and remote surcharge. What differs: two **pricing rate pairs**. If the business changes the rounding block from 1 kg to 500 grams for **both** services, a maintainer must locate and edit both places—a **Shotgun Surgery** and drift risk.

Still, before merging, confirm the shared policy across both services: could Express have a 20 kg limit, or a distinct remote surcharge? If so, the model must reflect that difference; never declare two flows equivalent purely from the current snippet.

### 3.2. State the contract before changing code

| Input | Standard | Express | Reason |
| --- | ---: | ---: | --- |
| 1,000 grams, `LOCAL` | 2,300 cents | 5,700 cents | Exact 1 kg block |
| 1,001 grams, `LOCAL` | 2,600 cents | 6,400 cents | Rounded up to 2 blocks |
| 1,001 grams, `REMOTE` | 3,600 cents | 7,400 cents | Adds 1,000 remote surcharge |
| 2,000 grams, `LOCAL` | 2,600 cents | 6,400 cents | Still 2 blocks |
| 0, negative, fractional, `NaN`, or infinity | Throws `Invalid shipping weight` | Same error | Invalid weights rejected |

In TypeScript, `zone` has two declared values. At runtime, if a JavaScript caller passes an arbitrary string, the old code treats it as **not REMOTE** and adds no surcharge. Do not silently alter that behavior in a refactoring aimed at preserving the current contract; tightening external input validation should be analyzed and tested separately.

## 4. Parameterizing differences with a named Rate Policy

Both functions apply the same formula, differing in **base fee** and **per-block rate**. We can:

- Define a `ShippingRate` type capturing only the two varying values.
- Place the shared logic in `calculateShippingFeeCents`.
- Keep `quoteStandardShipping` and `quoteExpressShipping` as **business-named entry points**, simply passing each rate into the core calculation.

```ts
type ShippingRate = Readonly<{
  baseFeeCents: number;
  feePerStartedKgCents: number;
}>;

const STANDARD_RATE: ShippingRate = {
  baseFeeCents: 2_000,
  feePerStartedKgCents: 300
};

const EXPRESS_RATE: ShippingRate = {
  baseFeeCents: 5_000,
  feePerStartedKgCents: 700
};

function calculateShippingFeeCents(
  weightGrams: number,
  zone: ShippingZone,
  rate: ShippingRate
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const billableKg = Math.ceil(weightGrams / 1_000);
  const remoteSurchargeCents = zone === "REMOTE" ? 1_000 : 0;
  return rate.baseFeeCents
    + billableKg * rate.feePerStartedKgCents
    + remoteSurchargeCents;
}

function quoteStandardShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  return calculateShippingFeeCents(weightGrams, zone, STANDARD_RATE);
}

function quoteExpressShipping(
  weightGrams: number,
  zone: ShippingZone
): number {
  return calculateShippingFeeCents(weightGrams, zone, EXPRESS_RATE);
}
```

This is a **replacement version** of the two functions in Section 3.1; when implementing, do not leave duplicate definitions with the same names in scope. The wrappers keep the exact same parameters and return values; what changed is **where the formula lives**.

### Why does this design keep call sites clear?

Callers still state their intent:

```ts
type ShippingService = "STANDARD" | "EXPRESS";

function quoteForCheckout(
  service: ShippingService,
  weightGrams: number,
  zone: ShippingZone
): number {
  if (service === "EXPRESS") {
    return quoteExpressShipping(weightGrams, zone);
  }
  return quoteStandardShipping(weightGrams, zone);
}
```

Reading `quoteForCheckout`, a reader sees **which service is selected** rather than how rates are wired together. Reading the two wrappers, they see **each service's pricing policy**. Reading the core function, they see **one shared formula**. Each layer answers a different question.

```mermaid
flowchart TD
    C["Checkout selects shipping service"] --> D{"Service type?"}
    D -- "STANDARD" --> S["quoteStandardShipping"]
    D -- "EXPRESS" --> E["quoteExpressShipping"]
    S --> SR["STANDARD_RATE"]
    E --> ER["EXPRESS_RATE"]
    S --> F["calculateShippingFeeCents"]
    E --> F
    SR --> F
    ER --> F
    F --> V["Validate weight and kg blocks"]
    V --> Z["Apply shared remote surcharge"]
    Z --> R["Fee result in cents"]
```

**Do not automatically** have every caller call `calculateShippingFeeCents(weight, zone, rate)` directly. That lets individual callers pick or fabricate rate configs, pulling policy ownership away from its proper place. With dynamically configured rate tables, the policy owner may be a service/repository; callers should still clearly express "quote Standard or Express."

### What was parameterized and what stayed fixed?

| Decision | Placement after refactoring | Reason |
| --- | --- | --- |
| Service chosen by user | `quoteForCheckout` / use case | Preserves business intent and flow |
| Standard/Express rates | `STANDARD_RATE` / `EXPRESS_RATE` | Named differences, easy to locate |
| Weight validation | `calculateShippingFeeCents` | Confirmed shared rule |
| 1 kg block rounding | `calculateShippingFeeCents` | Confirmed shared algorithm |
| REMOTE surcharge | `calculateShippingFeeCents` | Same policy in this example |
| Currency, taxes, max weight | Unchanged in this refactoring | Requires separate business contracts |

If a future policy lets each service choose its own remote surcharge, we can **intentionally extend the policy** once requirements and tests exist. No need to guess ahead and add unused config fields today.

## 5. Distinguishing types of "differences" to choose the right technique

Not every variation should be modeled as an object of numbers. Use this table to pick the appropriate level of abstraction:

| Primary difference | Potentially suitable approach | Example | Risk to avoid |
| --- | --- | --- | --- |
| **Values / constants** | Value parameters or small named policy | Base fee, per-kg rate | Passing multiple "magic numbers" at call sites |
| **Meaningful group of data** | Parameter Object / Value Object | Date range, money + currency | Object becoming an unbounded data bag |
| **Replaceable algorithm** | Strategy or pure callback with clear contract | Zone surcharge calculation | Callbacks with hidden side effects or too many branches |
| **Side-effect ordering** | Keep workflows separate; extract only pure shared parts | Charge then email vs. request quote | Merging into a flagged pipeline that alters error handling |
| **Business rules with different owners** | Keep separate; optionally share technical primitives | Shipping fee vs. refund fee policies | Forcing two policies to change together |
| **A few variants within one use case** | Clear function names, readable conditions/enums | `STANDARD` or `EXPRESS` | Encoding all variants as a chain of booleans |

### 5.1. Value parameters when only numbers differ

The example above uses two rates in `ShippingRate`. That is usually much easier to read than:

```ts
// Hard to tell what each number and flag means:
calculateFee(1001, "REMOTE", 5000, 700, true, false);
```

Using `quoteExpressShipping(1001, "REMOTE")`, callers do not need to know rate details. Differences remain cleanly inside the two named rates.

### 5.2. Strategy when the difference is genuinely algorithmic

Suppose one partner charges a **flat** remote surcharge while another uses a **multi-zone rate table**. Avoid turning algorithms into countless flags:

```ts
type ShippingContext = {
  weightGrams: number;
  zone: ShippingZone;
};

interface ZoneSurchargePolicy {
  surchargeCents(context: ShippingContext): number;
}

class FixedRemoteSurcharge implements ZoneSurchargePolicy {
  surchargeCents({ zone }: ShippingContext): number {
    return zone === "REMOTE" ? 1_000 : 0;
  }
}
```

This snippet **illustrates an architectural option for a different requirement**, not something needed in the current Standard/Express fee refactoring. When algorithms genuinely vary by provider, policy objects help separate decisions and testing. For a single short, stable algorithm, adding interfaces, classes, and dependency injection adds unnecessary complexity.

### 5.3. Do not "parameterize" semantically different workflows

Two flows:

- **Place order:** validate → reserve stock → charge → save order → send confirmation.
- **Refund:** validate → compute refund → refund payment → record ledger → send notice.

Both resemble "validate → call gateway → save → notify," yet differ in **business ordering, compensation, retryability, errors, and policy ownership**. Merging them into one function:

```ts
// Counterexample: intent and side effects become hard to observe.
async function executeWorkflow(
  input: unknown,
  isRefund: boolean,
  shouldReserve: boolean,
  shouldNotify: boolean,
  retryCount: number
): Promise<void> {
  // Many branches may hide independent error policies.
}
```

does not automatically improve design. A better decision is often keeping **two distinct use cases**, sharing only pure calculations, adapters, or technical operations verified to share the same contract.

## 6. Avoiding "Boolean blindness": callers must state their intent

**Boolean blindness** occurs when `true`/`false` arguments obscure the business choice. During code consolidation, multiple booleans often signal an abstraction carrying too many responsibilities or placed at the wrong level.

Compare:

```ts
// Readers must check the definition to guess each boolean.
await processNotification(order, true, false, true);

// Function name states the specific business action.
await sendOrderConfirmation(order);
```

Or when a real choice belongs to a single operation:

```ts
type NotificationChannel = "EMAIL" | "SMS";

function requestNotification(
  orderId: string,
  channel: NotificationChannel
): void {
  // Record send request for the chosen channel.
}

requestNotification("O-100", "EMAIL");
```

A named enum or discriminated union is clearer than booleans, yet you must still check whether both channels share the same **error contract, retries, formatting, and lifecycle**. If they diverge sharply, separate entry points like `sendEmailReceipt` and `sendSmsUpdate` may be better.

**Practical rule:** make business decisions where enough context exists to choose; keep technical differences inside the appropriate policy; never force every caller to assemble low-level variants.

## 7. Verifying refactoring with before and after tests

Refactoring must protect **observable behavior**. For pure calculations, that means outputs and errors. For workflows with side effects, it also includes call counts, ordering, transactions, state-read timing, and exceptions.

### 7.1. Characterization tests for both fee flows

Example using **Vitest**. `quoteStandardShipping` and `quoteExpressShipping` appear in two **mutually replacing before/after versions**; this test suite runs against one version at a time.

```ts
import { describe, expect, it } from "vitest";

describe("shipping quote contracts", () => {
  it("Standard keeps block and surcharge rules", () => {
    expect(quoteStandardShipping(1000, "LOCAL")).toBe(2300);
    expect(quoteStandardShipping(1001, "LOCAL")).toBe(2600);
    expect(quoteStandardShipping(1001, "REMOTE")).toBe(3600);
    expect(quoteStandardShipping(2000, "LOCAL")).toBe(2600);
  });

  it("Express keeps block and surcharge rules", () => {
    expect(quoteExpressShipping(1000, "LOCAL")).toBe(5700);
    expect(quoteExpressShipping(1001, "LOCAL")).toBe(6400);
    expect(quoteExpressShipping(1001, "REMOTE")).toBe(7400);
    expect(quoteExpressShipping(2000, "LOCAL")).toBe(6400);
  });

  it("both preserve input validation errors under the current contract", () => {
    for (const weight of [
      0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY
    ]) {
      expect(() => quoteStandardShipping(weight, "LOCAL"))
        .toThrow("Invalid shipping weight");
      expect(() => quoteExpressShipping(weight, "LOCAL"))
        .toThrow("Invalid shipping weight");
    }
  });
});
```

A hallmark of good tests is including **boundary points**. Testing only 1,000 grams would let an erroneous `Math.round` instead of `Math.ceil` pass. The 1,001-gram case distinguishes the two rounding modes.

If a real system allows weights high enough to overflow monetary integers, add `Number.isSafeInteger(result)` checks, weight caps, and appropriate money types. Still, treat adding checks absent in the legacy version as a **separate behavior-change requirement**.

### 7.2. Tests at the caller: intent must stay clear

Test a specific usage path instead of only the core function:

```ts
describe("checkout shipping choice", () => {
  it("selects the right Standard or Express policy", () => {
    expect(quoteForCheckout("STANDARD", 1001, "REMOTE"))
      .toBe(3600);
    expect(quoteForCheckout("EXPRESS", 1001, "REMOTE"))
      .toBe(7400);
  });
});
```

After parameterization, if a caller accidentally passes `STANDARD_RATE` for Express, unit tests on `calculateShippingFeeCents` may stay green; use-case tests catch the wrong policy selection.

### 7.3. Do not compare only two new functions against each other

A test such as:

```ts
// Insufficient to prove behavior preservation.
expect(calculateShippingFeeCents(1001, "LOCAL", STANDARD_RATE))
  .toBe(quoteStandardShipping(1001, "LOCAL"));
```

can pass even if both new paths share **the exact same wrong formula**. Use independent expectations from business requirements or a verified baseline (`2600` cents here), while also verifying call paths, errors, and boundary inputs. For critical systems, replaying anonymized real-world samples and contract tests helps where permitted.

### 7.4. If the algorithm has side effects

When parameterizing read/write operations, also test:

| Aspect | Sign of a broken change | Test to include |
| --- | --- | --- |
| **Ordering** | Sending email before saving order | Fake recording trace `save → notify` |
| **Call count** | Callback invoked twice due to unintended retry | Spy checking call count |
| **Exceptions** | Refactored code catches and returns a default | Test verifying error propagation |
| **Async behavior** | Missing `await`, function returns before I/O completes | Controlled promises checking completion order |
| **Transactions** | Reading outside transaction, shifting commit point | Integration tests for transaction/rollback |
| **Defaults** | `undefined` or `null` handled differently | Test all options supported by the real contract |

These checks are essential when the duplicated code **is no longer a pure formula**. Never inject side effects into a pure helper just to avoid a few repeated lines.

## 8. Incremental, low-risk refactoring plan

```mermaid
flowchart TD
    A["Spot similar code snippets"] --> B["Compare semantics and reason to change"]
    B --> C{"Genuinely share a contract?"}
    C -- "No" --> D["Keep separate; clarify names and tests"]
    C -- "Unclear" --> E["Inspect PR/bug history, docs, ask business"]
    E --> B
    C -- "Yes" --> F["Mark shared parts and varying parts"]
    F --> G["Write characterization and caller tests"]
    G --> H["Extract small shared core; put variants in named policies"]
    H --> I["Keep business entry points; migrate callers as needed"]
    I --> J["Test outputs, errors, and side effects"]
    J --> K{"Clearer and easier to change?"}
    K -- "Not yet" --> L["Adjust or revert abstraction"]
    K -- "Yes" --> M["Document ownership and policy limits"]
```

### Step 1 — Pick a duplicate pair with a real problem

You do not need to fix everything a tool flags. Prioritize places where **the same rule has had missed updates, changes often, causes bugs, or complicates reviews**. Write a concrete hypothesis, e.g.: "Both shipping services apply the 1 kg block rule; changing it requires editing two functions."

### Step 2 — List shared vs. differing parts

Mark validation, formulas, data, config values, side effects, and reasons to change. Ask: "If condition A changes, must B change with it?" Never rely solely on identical current syntax.

### Step 3 — Lock the contract with tests

Write tests for **both variants** with representative inputs, boundaries, errors, and external behavior. In our example, check 1,000/1,001/2,000 grams, `LOCAL`/`REMOTE`, and invalid-input errors. If a caller selects a variant based on business rules, test the caller too.

### Step 4 — Extract a small invariant core

Extract the verified repeated part into a helper named after its **real job**. Place only the varying values into named policies; keep validation and shared math in one spot. Do not build a "universal processor" taking dozens of flags for hypothetical future cases.

### Step 5 — Preserve business-named entry points

Prefer `quoteStandardShipping` and `quoteExpressShipping` instead of making every caller assemble `baseFeeCents` and `feePerStartedKgCents`. If public signatures must change, keep adapters during migration. **Fewer lines in a new function/class is not enough**; callers should become clearer, or at least no less clear.

### Step 6 — Test and compare change scope

Run before/after tests, and check how many spots change for a shared-rule edit versus a variant-specific edit. If changing Express prices requires touching Standard or vice versa, the policy may be mixing responsibilities. If changing a shared rule still touches multiple helpers, the refactoring did not resolve the duplication source.

## 9. When should you **not** parameterize two similar snippets?

### 9.1. Two policies only coincidentally share a formula

Suppose `calculateCustomerDiscount` and `calculateSupplierRebate` both calculate `amount * 0.05`. The 5% rate happens to match today, yet:

- **Customer discount** is decided by marketing policy.
- **Supplier rebate** is decided by purchasing contracts.
- The two rules may differ in **rounding conditions, effective timing, and caps**.

Merging both into `calculateFivePercentAdjustment` solely for the shared arithmetic puts supplier contracts at risk when marketing policy changes. Here, **keeping two distinctly named policies** may be better. If a small rate-multiplication primitive is shared, keep it tiny and do not call it a "shared business rule."

### 9.2. Similar sequences with different error boundaries

If two flows have the same steps, yet one **rolls back when email fails** while the other **does not roll back**, they do not share an orchestration contract. If variants require callbacks like `beforeCommit`, `afterCommit`, `onError`, `onRollback`, `onTimeout`, complexity likely outweighs the benefit of merging. Share only equivalent checks or data transformations while **leaving the business flows separate**.

### 9.3. Differences keep growing into a giant config object

```ts
type UniversalProcessOptions = {
  isExpress?: boolean;
  isRefund?: boolean;
  shouldNotify?: boolean;
  shouldReserveStock?: boolean;
  feeRate?: number;
  legacyMode?: boolean;
  skipValidation?: boolean;
};
```

This signals multiple use cases were probably mashed together. Flag combinations multiply quickly, covering every path becomes hard, and readers cannot tell what a given call actually does. Revisit boundaries: split use cases, extract policies, or accept a small intentional duplication.

### 9.4. Replacing a simple data difference with heavyweight architecture

Two short, stable functions with no bug history and different meanings rarely justify a complex class/interface/registry hierarchy. **The cost of understanding an abstraction** is maintenance cost too. Cutting 10 lines while adding 6 files, extra dependencies, and runtime indirection is not necessarily an improvement.

## 10. Design traps to scrutinize in review

| Trap | Why it harms | How to handle |
| --- | --- | --- |
| **Boolean Flag** | `true/false` hides variants and inner branches | Named entry points, enums, or meaningful policies |
| **Magic Numbers at callers** | API users must memorize positions/rates | Named constants/policies with clear ownership |
| **Premature abstraction** | Two currently similar policies get forced to change together | Check reasons to change before merging |
| **Speculative generality** | Adds unrequested options, increasing branches and tests | Parameterize only variations backed by evidence |
| **Leaky abstraction** | Shared helper must know internals of many other classes | Limit contracts to clear data and semantics |
| **Feature Envy** | New helper reaches deeply into fields of another object | Consider Move Method or moving behavior to data owner |
| **New Shotgun Surgery** | Editing one policy forces touching multiple adapters/policies | Establish one policy source and minimal mapping |
| **Changed ordering/exceptions** | Happy-path values match while errors differ | Trace/test error paths and side effects |
| **Centralizing all variants** | Core function fills up with special-case `if/else` | Use Strategy where needed or keep separate use cases |

### Naming matters

Names like `calculateCommon` or `doSharedThing` fail to say **what is actually shared**. `calculateShippingFeeCents` states shipping-fee calculation, while `quoteStandardShipping`/`quoteExpressShipping` preserve caller intent. When naming, distinguish **currency units**, service types, pricing timestamps, and policy scope whenever they affect meaning.

### Watch mutable state

In our example, `ShippingRate` is read-only and created inside the module. `Readonly<T>` is a **shallow TypeScript compile-time constraint**; at runtime an object can still be mutated if another reference escapes. If rates are shared across modules or loaded from external config, establish ownership, validation, and snapshotting. A pure refactoring should never inadvertently let two flows share a mutable object that can change mid-calculation.

## 11. Evaluating effectiveness with evidence and metrics

No single metric proves a merge was right. Use these signals to **prioritize and evaluate**:

| Signal | What it can indicate | Limitations |
| --- | --- | --- |
| Copies of the same formula | Risk of out-of-sync updates | Syntactically similar code may differ in business meaning |
| Edit sites per rule change | Degree of Shotgun Surgery | Valid changes can legitimately span multiple files |
| PR/bug history | Whether copies were missed previously | One large commit does not prove shared reasons |
| Parameters/flags on shared helper | Is the helper absorbing too many variants? | Many parameters sometimes reflect real domain complexity |
| Branch complexity, policy count | Cost of understanding/testing paths | Fewer branches do not guarantee right semantics |
| Testability per use case | Ease of verifying policy and variant choice | Missing tests may reflect test debt, not just abstraction |
| Inter-module dependencies | Risk of coupling via shared helper | One sensible shared dependency can still be justified |

A strong post-refactoring check is testing two hypothetical changes:

- **Shared-rule change:** "change block size to 500 grams for both services." Only the formula owner and shared tests need updating, while use-case tests guard policy selection.
- **Variant-specific change:** "raise Express base fee from 5,000 to 5,500." Only Express policy and related expectations change; Standard stays untouched.

If it behaves that way, the boundary supports both **reuse** and **independent variation**. If not, revisit the model.

## 12. Practice exercises

### Exercise A — Which part is worth parameterizing?

Two functions `calculateMemberDelivery` and `calculateGuestDelivery` both validate weight, apply 1 kg blocks, and add the same remote surcharge, yet members get a 15% discount whose rounding rule is **owned by the loyalty program**. What would you share and where would you put the difference?

*Hint:* You can share the confirmed base shipping-fee calculation, while the discount and rounding belong to a separate loyalty policy. Do not push `isMember` and `discountRate` onto every caller if business boundaries are distinct.

### Exercise B — Two syntactically matching snippets with different change sources

A tax function and a service-fee function both compute `Math.round(amount * 0.1)`. A developer wants to extract `calculateTenPercent` for both. What questions should you ask before agreeing?

*Hint:* Do tax and service fee share the same authority or rule owner? Same effective timing, units, base amount, rounding convention, and exemption rules? If they change independently, keep separate policies despite sharing multiplication today.

### Exercise C — Refactoring made call sites harder to read

A PR replaces `sendOrderConfirmation` and `sendShippingUpdate` with `notify(order, true, false, 2, undefined)`. Line count dropped, yet reviews became harder. Suggest improvements.

*Hint:* Keep business-named entry points; extract only genuinely shared parts such as address formatting or delivery adapters if contracts align. Clear variants can use small enums or policies rather than unnamed flags.

### Exercise D — Tests pass only on the shared calculation

After refactoring, all tests for `calculateShippingFeeCents` pass, yet checkout quotes Standard fees for Express orders. Why did tests stay green, and what tests are missing?

*Hint:* A correct core function does not prove callers select the right rate. Add tests for `quoteExpressShipping` and `quoteForCheckout` using values distinct enough to catch mis-mapping.

### Exercise E — Should these workflows be merged?

Subscription signup and cancellation share three similar-looking steps: validate → persist state → emit event. One must roll back if event emission fails, while the other keeps state and retries the event. Should both go into one shared pipeline with an `onError` callback?

*Hint:* Insufficient basis. The two flows have different error and transaction contracts. You might share only equivalent checks or infrastructure, leaving business-meaningful ordering and retry policies separate.

### Duplicate Code refactoring decision record template

```text
Candidate pair:      quoteStandardShipping / quoteExpressShipping
Shared parts:        Weight validation, 1 kg blocks, REMOTE surcharge
Differing parts:     baseFeeCents, feePerStartedKgCents
Hypothesis:          Both flows share weight and remote-zone policies
Evidence:            Business spec, code, PR history, boundary tests
Counter-evidence check: Does Express have distinct weight caps or surcharges?
Proposed design:     calculateShippingFeeCents(weight, zone, rate)
Named variants:      STANDARD_RATE / EXPRESS_RATE
Preserved entries:   quoteStandardShipping / quoteExpressShipping
Preserved contract:  Outputs, Invalid shipping weight, legacy signatures
Tests:               1000/1001/2000 g, LOCAL/REMOTE, errors, caller
Success criteria:    Shared rule in 1 place, individual rates change independently
Out of scope:        Adding taxes, weight caps, or changing arithmetic
```

## Key takeaways

**Parameterizing differences** works only after confirming two snippets truly share one rule and differences have clear boundaries. Keep the **invariant part** inside a named core, represent **varying parts** with fitting parameters or policies, and protect **caller intent** with readable business entry points. Never use Boolean Flags or a catch-all workflow to paper over policies with different owners. For **Duplicate Code**, always verify with context, input/output tests, error cases, change history, and coupling impact; good refactoring lets you update a rule in one exact place **without forcing unrelated business rules to change together**.
