# Assessing the Risk of Updating One Place and Missing Another

## Lesson Objectives

In the **Duplicate Code** chapter, a key risk of **Duplicate Code** is not the number of copied lines, but the likelihood that **a change requirement must be applied in multiple places, yet the maintainer updates only some of them**. Afterward, different flows may compute divergent results, retain stale rules, or handle errors inconsistently. Differences sometimes surface only for rare input combinations, allowing bugs to linger unnoticed.

This lesson sits within code-smell identification—**Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, and related signs—to recognize responsibility and maintainability risks. The focus is **assessing missed-update risk using context, tests, and change evidence**, then choosing an appropriate refactoring rather than applying "don't repeat code" mechanically.

After this lesson, you will be able to:

- Distinguish **syntactically similar** code from places **implementing the same business rule**.
- Build an inventory of places that may require updates when a policy changes.
- Assess the risk of **silent divergence** via business impact, blast radius, miss probability, and detectability.
- Design verification checks such as **differential tests**, **contract tests**, **characterization tests**, and behavioral path testing.
- Decide when to extract shared logic, version a policy, keep two independent implementations, or add warnings/tests.
- Write a clear risk record so reviewers can verify change scope.

## 1. Why can Duplicate Code turn one change into multiple opportunities for bugs?

Suppose order processing-fee calculation is implemented in two places:

- **Preview screen:** displays the amount the customer will pay.
- **Checkout flow:** calculates the amount actually sent to the payment gateway to charge.

Initially, both use the same rule. After a policy update, a developer edits the preview function without knowing the checkout function still holds a copy of the old formula.

As a result, **the UI displays one figure while the system charges another**. In cases capped by minimum or maximum fees, both outputs may still coincide; the issue only surfaces for orders in the middle price range.

This is **change omission** risk—missing a location that needed updating. It commonly accompanies three issues:

1. **Rule dispersion:** a business decision lacks a clear point of ownership.
2. **Lack of visibility:** there is no map showing which execution paths must change together.
3. **Mismatched testing:** unit tests for each function may all pass even while the functions enforce **two different rule versions**.

Yet two similar-looking snippets do not always have to be edited together. One snippet may calculate current prices, while another intentionally reproduces a **historical policy** for invoice reconciliation. In that case, editing both would itself cause a bug.

**First conclusion: omission risk only applies when locations genuinely have an obligation to change together.** Confirm that obligation before merging code.

## 2. Recognizing three commonly confused forms of duplication

| Form | Observed example | Question to verify |
| --- | --- | --- |
| **Syntactic duplication** | Two functions share similar `if`, `map`, and `round` statements | Do they share the same rule, data, and error contract? |
| **Semantic duplication** | Two functions differ in syntax yet both determine the processing fee under one policy | Must they change together when the policy updates? |
| **Technical/protocol structural duplication** | Multiple adapters map similar-looking fields | Are there intentional differences by version, vendor, or bounded context? |

Two textually identical snippets can differ in semantics; two syntactically different snippets can be **copies of the same business decision**. Therefore, clone detectors should only produce a **candidate list**, never automatically decide which abstraction to extract.

### Example with different syntax but the same rule

```ts
// Flow A
const eligible = subtotalVnd >= 100_000 && tier === "GOLD";

// Flow B
const eligible = tier === "GOLD" ? subtotalVnd >= 100_000 : false;
```

If both use the same `subtotalVnd` concept, effective timing, and policy, they may represent **semantic duplication**. Changing the threshold only in Flow A causes outputs to diverge, even though plain text searches may miss Flow B.

### Example with identical syntax that should not be merged blindly

```ts
// Illustrating expressions only, not the full policy.
const currentFee = Math.round(currentSubtotal * 0.02);
const historicalFee = Math.round(originalSubtotal * 0.02);
```

If `historicalFee` reconstructs a past transaction under the policy version then in effect, changing both to 3% corrupts history. To know whether they can share code, check **timestamps, data sources, and contract meaning**.

## 3. Running example: fee mismatch between preview and checkout

An e-commerce system uses an illustrative rule:

- Base processing fee is **2%** of the item subtotal.
- Minimum fee is **500 VND**, maximum fee is **20,000 VND**.
- Monetary values are **whole VND**, rounded to the nearest integer via `Math.round`.
- Valid item subtotals range from `1` to `1,000,000,000` VND.

Suppose there are two independent implementations:

```ts
function previewProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.02);
  return Math.max(500, Math.min(20_000, percentageFee));
}

function chargeProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.02);
  return Math.max(500, Math.min(20_000, percentageFee));
}
```

This snippet is **intentionally duplicated for illustration**, not a real-world financial rule. Input validation is assumed to happen at the boundary prior to calling.

### 3.1. The change request

Suppose a business requirement states:

> "New orders created from **00:00 UTC on 2026-11-01** incur a **3%** processing fee; orders prior to that cutoff continue using 2%. Minimum and maximum caps remain unchanged."

A developer updates the preview UI:

```ts
function previewProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.03);
  return Math.max(500, Math.min(20_000, percentageFee));
}

// Checkout charging function was missed and still uses 2%.
function chargeProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.02);
  return Math.max(500, Math.min(20_000, percentageFee));
}
```

The problem is even worse than the two functions having different rates: neither **considers order creation time**, so even changing both to 3% would miscalculate older orders. That is why risk assessment must start from **the full change contract**, not just the line `0.02`.

### 3.2. Exposing divergence with representative data

| Item subtotal | Fee at 2% | Fee at 3% | Mismatch if one path is missed |
| ---: | ---: | ---: | ---: |
| 10,000 VND | 500 VND | 500 VND | 0 VND |
| 100,000 VND | 2,000 VND | 3,000 VND | 1,000 VND |
| 500,000 VND | 10,000 VND | 15,000 VND | 5,000 VND |
| 2,000,000 VND | 20,000 VND | 20,000 VND | 0 VND |

Because of `min` and `max`, **testing only very small or very large orders can hide divergence**. Tests must include values **inside the uncapped middle range** as well as boundary points.

Here, a difference of 1,000 or 5,000 VND per order is purely an example calculation. Real-world impact also depends on traffic volume, refund rules, accounting cycles, customer complaints, and reconciliation capability; do not extrapolate into an "estimated financial loss" without actual data.

### 3.3. Business impact paths

```mermaid
flowchart TD
    P["Policy change 2% -> 3% by effective date"]
    P --> A["Preview flow"]
    P --> B["Checkout flow"]
    P --> C["Other places possibly sharing the policy"]
    A --> D["Customer sees fee in UI"]
    B --> E["Gateway receives amount to charge"]
    C --> F["Related jobs / APIs / reports"]
    D --> G{"Do paths share an obligation to apply the policy?"}
    E --> G
    F --> G
    G -- "Yes" --> H["Verify same version and same output"]
    G -- "No" --> I["Document intentional difference"]
```

This diagram guides investigation. It does not claim every real system has these exact components; each caller and consumer must be verified via code, config, and integration contracts.

## 4. Mapping update locations: don't just search for matching strings

When receiving a "change fee rate" request, do not just search for `0.02` and replace all occurrences with `0.03`. Some places may use:

- A `PROCESSING_FEE_RATE` variable or config constant.
- Division `subtotalVnd / 50` instead of multiplying by `0.02`.
- A policy table fetched from a database.
- A `switch` branch, strategy, or separate adapter.
- A value **locked at transaction time** that must not be recalculated.
- A formula for a different market or API version.

An **execution path – rule – owner** map separates what actually needs updating.

| Assumed usage point | Purpose | Should it change with the new rule? | Needs verification |
| --- | --- | --- | --- |
| Checkout preview for new orders | Display fee before confirmation | **Yes**, if in the same policy effective period | Subtotal source and effective timestamp |
| Charge order | Calculate actual amount charged | **Yes**, when the order falls under the new version | Invariant between quote and charge command |
| Mobile quote API | Estimate cost | **Possibly** | Client version and pricing contract |
| Issued invoice snapshot | Store locked values | **Do not recalculate** | Invoice immutability rule |
| Refund for older transaction | Calculate refund under specific rules | **Unknown** | Refund policy and original fee |
| Reconciliation report | Aggregate stored data | **Not by default** | Does it use actual charged amounts or recompute? |
| Backlog batch processor | May finalize orders created before effective date | **Context-dependent** | Is calculation based on creation date or processing date? |

"Possibly" and "Unknown" entries are not filler. They are **verification items** to resolve before refactoring or updating all usages.

### Create a compact verification checklist

```text
C-01: Checkout preview must use the right policy version for the order.
C-02: Charge order must produce the same result for the version applied to the order.
C-03: Issued invoices are not automatically recalculated with the current rate.
C-04: Mobile API and related jobs have been traced or unknown scope explicitly noted.
C-05: Refund and reporting paths have been classified: use original fee or recalculate?
```

A location may be marked **unrelated** only with semantic/contract evidence, not because a search tool failed to find it.

## 5. Assessing omission risk across four dimensions

**Risk = likelihood of divergence × impact**, yet in practice exact probabilities are hard to estimate without data. Structured evaluation along clear dimensions is more useful:

| Dimension | Lower when | Higher when |
| --- | --- | --- |
| **Impact if wrong** | Difference affects only low-risk internal display, easily fixed | Wrong charges, access permissions, legal/accounting data, security |
| **Number of paths and blast radius** | Single owner, few callers, clear contract | Many APIs, jobs, events, clients, or repos |
| **Likelihood of omission** | Clear caller map, rule owner, and tests | Syntactically different clones, sparse docs, multiple teams and versions |
| **Early detectability** | Cross-path comparison tests and output observability exist | Tests cover only typical values and do not compare corresponding paths |

You can also factor in **policy change frequency** and **co-change rate**. A rule modified weekly in multiple places poses a different maintenance risk than a nearly immutable rule.

### Illustrative priority classification table

| Priority | Situation | Action |
| --- | --- | --- |
| **High** | Two paths computing real charges, no comparison tests, and callers not fully mapped | Map full usage scope and add contract tests before editing |
| **Medium** | Two low-risk formatting spots that frequently drift when templates change | Check semantics; consider centralizing formatting or adding compatibility tests |
| **Low** | Two simple conversions, not the same policy, rarely changing | Document difference; do not force a merge |

These levels are **illustrative and qualitative**, not a standard scoring rubric or a claim that every system must use exactly three tiers.

### A practical risk template

```text
Duplicated rule: Order processing fee
Change request: 2% -> 3% for orders created from 2026-11-01T00:00:00Z
Suspected paths: preview, charge, mobile quote, ...
Affected stakeholders: customers, payment gateway, invoicing, accounting
Evidence confirming shared policy: [contracts, tests, owner]
Places intentionally using another policy: invoice snapshot, ...
Easy-to-miss spots: equivalent formulas, out-of-band jobs
Detectability: rate and cutoff tests, preview/charge reconciliation
Decision: [extract policy / keep separate and version / ...]
Unverified items: ...
```

## 6. Gathering evidence: from code and rule owners to runtime data

Textual similarity alone is never enough. Each data source answers part of the puzzle.

| Source | Can verify | Limitations |
| --- | --- | --- |
| **Code search / clone detection** | Syntactically similar or near-similar locations | May miss semantic clones or falsely flag code with different meanings |
| **Call graph / Find References** | Callers, access branches, signature impact | Struggles with reflection, dynamic dispatch, or cross-repo consumers |
| **Commit history / bug reports** | Locations previously edited together, past omission bugs | One large commit does not prove parts share responsibility |
| **Business contracts** | What *must* match or *intentionally* differ | Docs may be stale; verify version and effective date |
| **Unit / characterization tests** | Current behavior of each path | May lock in a historical bug or omit boundary data |
| **Integration / contract tests** | Cross-component outputs, schemas, side effects | Stubs may fail to mirror external systems accurately |
| **Logs / traces / metrics** | Actual divergence, frequency, failure points | Observed samples do not prove no other paths exist |

**Sensible order:** find candidates → confirm semantics and policy owner → trace execution paths → add verification checks → choose refactoring.

If external consumers outside the repository cannot be inspected, explicitly state the **unverified scope** in the PR instead of claiming "there are no other consumers."

## 7. Checks that catch "fix one spot, forget another"

Isolated tests can all pass if each path is tested against its own stale expectation. Add a **cross-path commitment** when business rules require equivalence.

### 7.1. Differential tests

When two paths are confirmed to apply **the same policy** on the same inputs/context, run both on the same dataset and compare results.

```ts
type FeeCase = {
  subtotalVnd: number;
  orderCreatedAtUtcMs: number;
};

// Illustrative pseudocode: both adapters must be built from the same business data.
for (const testCase of feeCases) {
  const preview = await previewFeeForOrder(testCase);
  const charge = await chargeFeeForOrderInTestMode(testCase);

  expect(preview).toEqual(charge);
}
```

Here, `chargeFeeForOrderInTestMode` is an **assumed test adapter**, not an existing function, and must never trigger real payment charges. Differential tests must compare **intended fee amounts** before calling the gateway or run against a safe test double.

Important: if one path is a **historical invoice** and the other is a **current quote**, do not assert equality when both paths have **different contracts**.

### 7.2. Effective-cutoff tests

The new policy applies from a specific UTC timestamp. Verify:

- Just **before** the cutoff: still uses 2%.
- **At** the cutoff: uses 3%.
- **After** the cutoff: uses 3%.
- Orders created before the cutoff but processed afterward: decided by **order creation time** if that is the agreed contract.

Avoid calling `Date.now()` directly inside pricing paths when policy depends on a historical order timestamp. Decision timestamps must have a **single owner and consistent representation**.

### 7.3. Boundary tests so min/max caps do not mask differences

With the example formula, testing 10,000 VND and 2,000,000 VND cannot tell 2% apart from 3% because fees hit the min/max caps. Add:

- **100,000 VND** and **500,000 VND**: inside the rate-distinguishing range.
- Values right around the thresholds triggering min/max caps.
- Valid inputs at the highest committed value range.
- Invalid inputs: 0, negative, fractional, or unsafe numbers if forbidden by contract.

### 7.4. Property-based / metamorphic tests

If the contract specifies that fees are **non-decreasing as subtotal grows** within the same version and always stay between 500 and 20,000 VND for valid orders, you can check those properties across many inputs. However, property tests **do not replace** concrete value tests: both 2% and 3% satisfy those general properties while still diverging on policy.

### 7.5. Contract tests and integration-path tests

Verify not only the fee amount, but also **currency units, error codes, effective cutoffs, locked values**, and payloads sent to the gateway. Even if preview and charge call the same function, an adapter rounding a second time afterward still breaks integration.

## 8. Refactoring example: centralizing one rule with explicit version selection

Once confirmed that **preview and charge apply the same fee policy based on order creation time**, move the calculation into a pure function. This eliminates two copies of the formula and makes versioning explicit.

```ts
type ProcessingFeePolicyVersion = "V1" | "V2";

const NEW_POLICY_FROM_UTC_MS = Date.parse("2026-11-01T00:00:00Z");

type ProcessingFeeInput = Readonly<{
  subtotalVnd: number;
  orderCreatedAtUtcMs: number;
}>;

function getPolicyVersion(
  orderCreatedAtUtcMs: number
): ProcessingFeePolicyVersion {
  if (!Number.isFinite(orderCreatedAtUtcMs)) {
    throw new Error("INVALID_ORDER_TIMESTAMP");
  }
  return orderCreatedAtUtcMs >= NEW_POLICY_FROM_UTC_MS
    ? "V2"
    : "V1";
}

function calculateProcessingFeeVnd(
  input: ProcessingFeeInput
): number {
  if (
    !Number.isSafeInteger(input.subtotalVnd)
    || input.subtotalVnd < 1
    || input.subtotalVnd > 1_000_000_000
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }

  const version = getPolicyVersion(input.orderCreatedAtUtcMs);
  const rateBasisPoints = version === "V2" ? 300 : 200;
  const percentageFeeVnd = Math.round(
    input.subtotalVnd * rateBasisPoints / 10_000
  );

  return Math.max(500, Math.min(20_000, percentageFeeVnd));
}
```

In this example, **200 basis points = 2%**, and **300 basis points = 3%**. The subtotal cap keeps multiplication within JavaScript's exact safe integer range; rounding rules still require business confirmation. The code illustrates an **assumed rule**, not a default prescription for all payment systems.

When used, **both paths** pass inputs sourced from the same order-creation timestamp concept:

```ts
function previewFee(order: {
  subtotalVnd: number;
  createdAtUtcMs: number;
}): number {
  return calculateProcessingFeeVnd({
    subtotalVnd: order.subtotalVnd,
    orderCreatedAtUtcMs: order.createdAtUtcMs
  });
}

function feeToCharge(order: {
  subtotalVnd: number;
  createdAtUtcMs: number;
}): number {
  return calculateProcessingFeeVnd({
    subtotalVnd: order.subtotalVnd,
    orderCreatedAtUtcMs: order.createdAtUtcMs
  });
}
```

What matters is not just two wrappers calling one function. You must also ensure:

- **Same subtotal source:** one path does not read pre-discount subtotal while the other reads post-discount subtotal if the contract demands equivalence.
- **Same timestamp and version:** do not let one path use `Date.now()` while the other uses `createdAtUtcMs`.
- **Same currency unit and rounding rule:** do not round a second time in an adapter.
- **Do not recompute locked history:** recorded invoices or transactions may need to read old snapshot fees instead of calling the function under new rules.
- **Preserve existing side effects:** do not alter charge ordering, DB persistence, or event emission when extracting pure computation.

### Example tests for the shared policy

```ts
// Pseudocode in Jest/Vitest style.
const before = Date.parse("2026-10-31T23:59:59Z");
const atCutover = Date.parse("2026-11-01T00:00:00Z");

expect(calculateProcessingFeeVnd({
  subtotalVnd: 100_000,
  orderCreatedAtUtcMs: before
})).toBe(2_000);

expect(calculateProcessingFeeVnd({
  subtotalVnd: 100_000,
  orderCreatedAtUtcMs: atCutover
})).toBe(3_000);

expect(calculateProcessingFeeVnd({
  subtotalVnd: 10_000,
  orderCreatedAtUtcMs: atCutover
})).toBe(500);

expect(calculateProcessingFeeVnd({
  subtotalVnd: 2_000_000,
  orderCreatedAtUtcMs: atCutover
})).toBe(20_000);
```

An additional integration-layer test should verify that the value **actually passed to the payment adapter** matches the corresponding preview output, rather than comparing only two pure wrappers.

### When should you NOT "merge into one function"?

If the system serves multiple regional markets, transaction types, or historical contracts, **make version and context explicit** rather than having one global function always pull "the latest rate."

You may need:

- **Versioned policies** with clear names.
- **Strategy** when variants change often yet share a stable contract.
- **Immutable snapshots** at price-lock or invoice-issuance time.
- **Separate adapters** per API version or external provider.

A good abstraction updates **precisely the places that must change together** and leaves independent **places free to differ**.

## 9. When keeping duplicated code can be reasonable

Removing duplication does not always improve maintainability. Some cases require careful thought:

| Case | Why not rush to merge | Appropriate action |
| --- | --- | --- |
| Policies in two bounded contexts owned by different teams | Each side has its own lifecycle and versioning | Define exchange contracts; do not force sharing all implementations |
| Storing history under policy active at transaction time | Updating old logic can break reconciliation | Store snapshots/versions; run regression tests on historical data |
| Adapters for two vendors with identical syntax but different error semantics | A shared helper can obscure retry/timeout semantics | Keep adapters separate; share a port only when contracts truly match |
| Prototype or stable code where differences are already clear | Creating an abstraction adds indirection and navigation effort | Record the similarity; prioritize issues with real impact |
| Two snippets likely to diverge in the future | Merging early risks a "wrong abstraction" | Keep separate with tests/rationale; revisit when co-change evidence appears |

Decision question: **"When a rule changes, are these two places obligated to change together?"** If not, keeping two separate copies may be the right design choice.

## 10. Choosing refactoring techniques by cause of divergence

| Verified issue | Techniques to consider | Points of caution |
| --- | --- | --- |
| Two pure calculations implementing the same policy | **Extract Function** | Inputs, outputs, error codes, and rounding must align |
| Same policy with contextual variants | **Parameterize Function / Policy Object** | Do not stuff boolean flags that obscure the contract |
| Multiple classes own the same business decision | **Move Method / Extract Class** | Determine who owns data and invariants; avoid creating new Feature Envy |
| Scattered logic forces adding a policy to touch many places | **Strategy / Version-based dispatch** | Add extension points only where real variation exists |
| Historical and current contracts differ | **Versioned Policy / Snapshot** | Never alter locked values or accounting records |
| Copies cannot merge immediately due to org constraints | **Contract tests and change checklist** | Document boundaries, owners, and sync obligations on every change |

Go from **change scope and contract** to technique, rather than picking `Extract Method` first and looking for a rationale afterward.

### Connections to other smells

- **Shotgun Surgery:** one policy change requires editing many files. Duplicate Code is one possible cause, though not the only one.
- **Large Class:** a large class holding multiple copies of a rule or too many responsibilities makes branches easy to miss.
- **Long Method:** duplicated code buried inside long functions hides that they enforce the same policy.
- **Feature Envy:** pulling logic into a helper can lead to reaching deeply into another object's state; check ownership before moving.
- **Data Clumps / Long Parameter List:** inputs that travel together may warrant a meaningful parameter object, yet do not pass an entire large entity just for a few fields.

## 11. Practical workflow when receiving a change request for a duplicated rule

```mermaid
flowchart TD
    A["Receive change request"] --> B["Clarify rule, effective cutoff, and contract"]
    B --> C["Find clone candidates and execution paths"]
    C --> D["Classify: must change together or intentionally different?"]
    D --> E{"Evidence of shared policy?"}
    E -- "Not yet" --> F["Ask owner, read contracts, add tests/observability"]
    F --> D
    E -- "Yes" --> G["Assess omission risk and cross-path tests"]
    G --> H["Choose synchronized update or centralized refactoring"]
    H --> I["Run unit + contract + integration tests across impact area"]
    I --> J["Verify results, update path map and decision log"]
```

A practical workflow for pull requests:

1. **State the change at the business level.** E.g., "Fee increases from 2% to 3% for orders created from a given UTC cutoff," not just "update constant."
2. **Search all related candidates.** Search literals, policy names, equivalent formulas, callers, jobs, events, and adapters.
3. **Determine ownership.** Which component defines the rule? Do any places hold historical snapshots or separate policies?
4. **Map what *must* stay synchronized.** Also record places that **intentionally differ** and the evidence source.
5. **Assess consequences of omission.** Check money, state, errors, stored data, customer experience, and detectability.
6. **Add tests before editing.** Prioritize effective cutoffs, min/max boundaries, semantically equivalent paths, side effects, and contracts.
7. **Choose the lowest-risk refactoring.** Centralize pure calculation when policies match; split versions if history must be preserved.
8. **Change incrementally and re-measure.** Run tests, check quote vs. charge parity, verify schemas and callers.
9. **Review unverified scope.** If cross-repo consumers are unverified, state that explicitly instead of guessing.
10. **Monitor post-deployment regressions** with existing metrics/observability if the change touches critical production paths.

**Do not blindly run find-and-replace on matching literals and call refactoring done.** Identical literals may have different meanings, or the same policy may be written with completely different expressions.

## 12. Practice exercise: course cancellation fee

An online learning platform has three paths calculating cancellation fees:

```ts
// Flow A: student self-cancels a course
function studentCancellationFee(
  paidAmountVnd: number,
  hoursBeforeStart: number
): number {
  return hoursBeforeStart >= 24
    ? 0
    : Math.round(paidAmountVnd * 0.10);
}

// Flow B: support staff cancels at student's request
function supportCancellationFee(
  amountPaidVnd: number,
  hoursBeforeStart: number
): number {
  return hoursBeforeStart >= 24
    ? 0
    : Math.round(amountPaidVnd / 10);
}

// Flow C: system auto-cancels because the provider canceled the course
function providerCancellationFee(
  paidAmountVnd: number
): number {
  return 0;
}
```

New requirement: **"If a student cancels within less than 24 hours before the course starts, the fee increases from 10% to 15%; do not change the fee when the course is canceled by the provider."** This is a hypothetical policy for practice, not an actual regulation.

Complete the following tasks:

1. **Classify duplicate code:** which two functions appear semantically equivalent despite different syntax? Which function returns the same result in some cases yet is **not the same policy**?
2. **Map update locations:** list each path, the canceling party, applicability conditions, and the rule owner to confirm with.
3. **Assess risk:** what happens if only `studentCancellationFee` is updated? When might existing tests miss the bug?
4. **Design three tests** that catch divergence between A and B, covering cancellations before and inside the 24-hour window.
5. **Construct a counterexample** showing why folding Flow C into the same shared formula would be a business bug.
6. **Propose a small refactoring:** specify inputs, contract, and how Flow C stays independent.

### Reference hints

- A and B may be **semantic duplicates**: `paidAmountVnd * 0.10` and `amountPaidVnd / 10` yield the same value under valid amounts and rounding assumptions. However, confirm whether support-assisted cancellations share **the exact same policy** and effective timing.
- C is cancellation by the **provider**; a zero fee is an **intentionally different rule**, not a "0% copy" that should become 15%.
- If only A is changed, for `paidAmountVnd = 100_000` and `hoursBeforeStart = 12`, A returns `15_000` while B still returns `10_000`.
- For `hoursBeforeStart = 30`, both A and B return `0`; tests checking only cancellations earlier than 24 hours **will miss the omission**.
- Test at **23, 24, and 25 hours** per contract, and at amounts that distinguish 10% from 15%.
- If A and B truly share one policy, both can call a pure `calculateStudentCancellationFeeVnd`. Inputs should include the verified amount and hours/timestamps; do not pull the entire support ticket into the fee function.
- C still needs its own test: provider cancellation charges zero under the assumed policy, even right before start time.

## 13. Key takeaways

**Duplicate Code is most dangerous when one business decision has multiple implementations and nobody is sure which places must change together.** The risk is not just extra lines of code, but **post-change divergence, the cost of finding all edit sites, and tests letting omissions slip through**.

To assess the risk of "updating one place and missing another":

- Identify both **syntactic** and **semantic** duplication.
- Check whether paths share the **same contract, effective timing, and rule owner**.
- Map callers/consumers and classify what **must synchronize** versus what **intentionally differs**.
- Pick tests that expose divergence on **inputs capable of distinguishing outputs**, not min/max cases that mask differences.
- Choose refactoring from evidence: **centralize a policy when it must change together; version or keep separate when business reasons justify it**.

The goal of refactoring is **reducing omission risk and preserving correct behavior**, not achieving "zero duplicated lines" at any cost.
