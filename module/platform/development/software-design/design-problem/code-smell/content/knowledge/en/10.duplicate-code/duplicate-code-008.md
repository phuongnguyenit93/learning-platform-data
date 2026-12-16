# Keeping Intentional Duplication When Two Parts Have Independent Reasons to Change

Two code snippets sharing the same expression, loop structure, or output **do not necessarily belong to the same business rule**. Extracting them into a shared function may shrink line counts today, yet force two otherwise independent features to be edited and deployed together when future requirements shift.

This lesson belongs to the **Duplicate Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. It focuses on a design decision often applied too mechanically: **when to intentionally keep two similar-looking pieces of code** because they have independent responsibilities, meanings, and change directions. We use context, tests, change history, and metrics to separate **truly risky Duplicate Code** from **coincidental or temporary similarity**, while examining links to **Long Method, Large Class, Feature Envy, and Shotgun Surgery**.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **structural/syntactic duplication** from **business knowledge or rule duplication**.
- Explain why two calculations that match today may **change independently** tomorrow.
- Gather evidence on business ownership, reasons to change, data lifecycles, and PR history before merging code.
- Decide when to **keep intentional duplication** versus applying **Extract Function**, **Extract Class**, or sharing a policy.
- Recognize signs of a **wrong abstraction**: multiple boolean flags, business-type branches, unused parameters, and callers forced to understand cases outside their responsibility.
- Write tests that protect **the independence of two behaviors**, alongside tests verifying rules that must stay consistent.
- Propose small, review-explainable refactoring decisions with clear criteria for revisiting them if evidence changes.

## 2. Two very different kinds of similarity

When spotting two nearly identical snippets, separate two questions:

1. **Does the code look alike?** This is a structural question: operators, conditions, variable names, calls, branches, and loops.
2. **Do both places express the same knowledge that must remain consistent?** This is a question of semantics and responsibility.

The table below highlights the difference:

| Situation | Seen from code | Seen from business | Investigation decision |
| --- | --- | --- | --- |
| Quote and new-order checkout both calculate shipping under one current policy | Two identical expressions | **One** fee rule that must stay consistent | Good candidate to share a policy |
| Order return refund and subscription credit | Two identical subtractions with zero-flooring | **Two** policies managed by separate workflows | Reasonable to keep separate |
| Current invoice tax and reconstructing historical invoice tax | Formula temporarily matches | Rules differ by **effective timestamp** | Needs versioning/snapshots; do not merge blindly |
| Two services validating postal codes under one current standard | Identical check conditions | May share a data standard | Verify same country, standard, and contract before sharing |
| Two screens sharing similar CSS layout | Many duplicated properties | Two UX flows may evolve differently | Do not default to one component full of flags |

**Principle:** Share an implementation only when there is genuinely a **shared responsibility and shared reason to change**, or when a stable abstraction brings clear value without coupling unrelated sides unnecessarily.

This does not contradict **DRY (Don't Repeat Yourself)**. DRY is most usefully understood as avoiding maintaining **the same knowledge/decision** in multiple places. DRY does not mean every textually similar snippet must have a single owner.

## 3. Running scenario: two identical subtractions serving different business rules

Suppose a commerce system has two features:

- **Order return refund:** calculates the amount refunded to a customer returning an order, minus any non-refundable delivery fee per the return policy.
- **Subscription credit:** calculates remaining credit value when a customer terminates a subscription, minus fees ineligible for credit per the subscription contract.

In the example's current version, both compute "take an amount, subtract a non-refundable/non-creditable fee, and clamp at a minimum of 0." Amounts are **whole VND**, already validated at the boundary.

~~~typescript
type ReturnRefundInput = Readonly<{
  paidVnd: number;
  nonRefundableDeliveryFeeVnd: number;
}>;

function calculateReturnRefundVnd(input: ReturnRefundInput): number {
  return Math.max(
    0,
    input.paidVnd - input.nonRefundableDeliveryFeeVnd
  );
}

type SubscriptionCreditInput = Readonly<{
  unusedPrepaidValueVnd: number;
  nonCreditEligibleFeeVnd: number;
}>;

function calculateSubscriptionCreditVnd(
  input: SubscriptionCreditInput
): number {
  return Math.max(
    0,
    input.unusedPrepaidValueVnd - input.nonCreditEligibleFeeVnd
  );
}
~~~

With the same hypothetical numbers:

~~~typescript
const returnRefund = calculateReturnRefundVnd({
  paidVnd: 200_000,
  nonRefundableDeliveryFeeVnd: 20_000,
});

const subscriptionCredit = calculateSubscriptionCreditVnd({
  unusedPrepaidValueVnd: 200_000,
  nonCreditEligibleFeeVnd: 20_000,
});

// Both equal 180_000 VND in the current version.
~~~

Matching outputs **do not mean both functions calculate the same thing**. Money refunded to a customer's account and credit usable toward future service carry different meanings, boundaries, and obligations. Different input field names reflect that: `paidVnd` is not synonymous with `unusedPrepaidValueVnd`.

### 3.1. Two actors, two reasons to change

Now the team receives two kinds of tickets:

| Owning team / requirement | Return refund policy | Subscription credit policy |
| --- | --- | --- |
| Retail ops: "Defective items refund delivery fees too" | **Must change** | Unchanged |
| Subscription business: "New promo plan has non-creditable fee types" | Unchanged | **Must change** |
| Customer support: "Show deduction reasons on return receipt" | May change refund output/details | Unchanged |
| Legal: "Subscription contract updates take effect next renewal cycle" | Unchanged | May require cycle-based versioning |

When return rules change, the refund expression changes while subscription policy stays intact. When subscription terms change, the reverse happens. That is evidence the two parts have **independent directions of change**.

### 3.2. Two independent evolution paths

~~~mermaid
flowchart TB
    A["Initially: two identical calculation expressions"]
    A --> R["ReturnRefundPolicy"]
    A --> S["SubscriptionCreditPolicy"]
    R --> R2["Ticket: defective items refund shipping"]
    S --> S2["Ticket: credit rules by subscription plan"]
    R2 --> R3["Test/edit only return-refund flow"]
    S2 --> S3["Test/edit only subscription flow"]
~~~

The diagram illustrates **reasons for change**, not a recommendation to give every rule its own microservice. Both policies can live comfortably inside the same application while being protected by two independent contracts.

## 4. What goes wrong when you see similar code and merge prematurely?

A common reflex is creating a shared function:

~~~typescript
function calculateAdjustedAmountVnd(
  grossVnd: number,
  deductionVnd: number
): number {
  return Math.max(0, grossVnd - deductionVnd);
}
~~~

And calling it from both features:

~~~typescript
const refund = calculateAdjustedAmountVnd(
  paidVnd,
  nonRefundableDeliveryFeeVnd
);

const credit = calculateAdjustedAmountVnd(
  unusedPrepaidValueVnd,
  nonCreditEligibleFeeVnd
);
~~~

This function is arithmetically fine; given valid arguments, it computes a non-negative subtraction. Yet **the generic name loses business meaning**, and more importantly, merging both policy functions tempts future maintainers to put **all rule changes** here.

Consider the next requirement.

### 4.1. New requirement solely for return refunds

For defective items, the example's new policy allows **not deducting the delivery fee**. An independent version can simply be written as:

~~~typescript
type ReturnReason = "DEFECTIVE" | "CHANGE_OF_MIND";

type ReturnRefundInputV2 = ReturnRefundInput & Readonly<{
  reason: ReturnReason;
}>;

function calculateReturnRefundVndV2(
  input: ReturnRefundInputV2
): number {
  const deliveryDeductionVnd =
    input.reason === "DEFECTIVE"
      ? 0
      : input.nonRefundableDeliveryFeeVnd;

  return Math.max(0, input.paidVnd - deliveryDeductionVnd);
}
~~~

Meanwhile, `calculateSubscriptionCreditVnd` **stays untouched**. Given `paidVnd = 200_000` and `nonRefundableDeliveryFeeVnd = 20_000`:

- Return due to change of mind: refund 180,000 VND.
- Return due to defective item: refund 200,000 VND.
- Subscription credit with 200,000 VND input and 20,000 VND ineligible fee: credit remains 180,000 VND.

This is an illustrative change, not a universal real-world return regulation.

### 4.2. The shared function starts accumulating unrelated business flags

If every rule gets pushed into the shared function, code degrades into:

~~~typescript
type AdjustmentOptions = Readonly<{
  kind: "RETURN_REFUND" | "SUBSCRIPTION_CREDIT";
  reason?: ReturnReason;
}>;

function calculateAdjustedAmountVnd(
  grossVnd: number,
  deductionVnd: number,
  options: AdjustmentOptions
): number {
  if (
    options.kind === "RETURN_REFUND" &&
    options.reason === "DEFECTIVE"
  ) {
    return grossVnd;
  }
  return Math.max(0, grossVnd - deductionVnd);
}
~~~

This function still produces outputs for both simplified policies, yet exhibits several warning signs:

- Callers computing **subscription credit** must know about `kind` tied to return refunds, even though `reason` is foreign to subscriptions.
- `reason?` is allowed to be omitted even for return refunds, failing to enforce valid inputs in the type signature.
- Every requirement in either domain risks adding flags or branches into the shared function.
- Tests for both policies are forced to understand the same options bag; editing one branch risks affecting the other.

Once subscription branches arrive for plans, effective dates, or credit rules, the shared function accumulates **independently changing rules**. Merging early saved a few lines but introduced **change coupling**.

**The heart of the issue** is not that shared functions are inherently bad. It is placing **two distinct business decisions** inside one unit of change simply because their current shapes look alike.

## 5. When is keeping duplication an intentional decision?

To keep two similar parts separate responsibly, look for evidence across multiple dimensions.

| Verification dimension | Signals favoring keeping separate | Signals favoring sharing |
| --- | --- | --- |
| **Business meaning** | "Refund" and "credit" differ in meaning, states, and exceptions | Both must compute **one current shipping fee** |
| **Policy owner** | Separate departments decide rules independently | One policy owned by the same team |
| **Reason to change** | Tickets for A never require editing B, and vice versa | Valid rule edits always require synchronized updates to A and B |
| **Effective timing** | Historical and current policies intentionally differ | Same effective period, version, and applicability |
| **Data and invariants** | Same numeric type, different input/output meanings | Same values, invariants, and contract |
| **Behavioral tests** | Each test suite has distinct boundary cases; results may validly diverge | Tests require both flows to produce consistent outputs |
| **Grounded future trajectory** | Concrete roadmap/tickets show independent edits | Stable contract where the same rule is jointly maintained |

Ideally, **rely on existing evidence** such as business specs, approved tickets, API contracts, or change history. Without historical data, note your hypothesis and confidence level; never invent a hypothetical roadmap to excuse duplication.

### 5.1. Identical input shapes do not automatically share meaning

In the example, both take two VND integers. Yet:

- `paidVnd` is total customer payment on an order under the return policy.
- `unusedPrepaidValueVnd` is unused prepaid subscription value.
- `nonRefundableDeliveryFeeVnd` can depend on return reason.
- `nonCreditEligibleFeeVnd` can depend on contract terms, renewal cycle, or subscription plan.

Field names and data sources show **two distinct pieces of business knowledge**. Renaming one to `gross` and the other to `deduction` discards information merely to share a function.

### 5.2. Two rules may overlap temporarily at one stage

When one policy changes, the two snippets begin to diverge. If merged prematurely, the team must add branches to untangle them again. If left independent from the start, each team edits only its own owner. Design practice often frames this as **avoiding a wrong abstraction** before knowing what is truly shared.

Still, keeping things separate does not forbid merging forever. After further evolution, if evidence proves two pieces now embody **the exact same policy** and must stay synchronized, refactoring to share becomes justified.

## 6. When does keeping duplication become harmful?

Do not use "they might change independently" as a blanket excuse to copy-paste everything. Consider an ordering system where:

- `QuoteService` calculates delivery fee during cart preview.
- `CheckoutService` calculates delivery fee when confirming purchase.
- Both must apply the **same fee policy version** to the **same inputs** within a valid quote window.

If both services maintain similar fee expressions:

~~~typescript
// QuoteService
const quoteFeeVnd =
  tier === "GOLD" && deliveryType === "STANDARD" &&
  afterDiscountVnd >= 500_000
    ? 0
    : baseShippingFeeVnd;

// CheckoutService
const checkoutFeeVnd =
  tier === "GOLD" && deliveryType === "STANDARD" &&
  afterDiscountVnd >= 500_000
    ? 0
    : baseShippingFeeVnd;
~~~

Assuming this is literally **one** new-order fee rule: when the rule changes, missing one spot causes customers to see one fee and get charged another. This is harmful **Duplicate Code**, because the same knowledge exists in multiple copies.

A pure policy can be:

~~~typescript
type ShippingFeeInput = Readonly<{
  tier: "REGULAR" | "GOLD";
  deliveryType: "STANDARD" | "EXPRESS";
  afterDiscountVnd: number;
  baseShippingFeeVnd: number;
}>;

function calculateCurrentShippingFeeVnd(
  input: ShippingFeeInput
): number {
  const freeStandardShipping =
    input.tier === "GOLD" &&
    input.deliveryType === "STANDARD" &&
    input.afterDiscountVnd >= 500_000;

  return freeStandardShipping
    ? 0
    : input.baseShippingFeeVnd;
}
~~~

Both new-order flows call the same policy to lower rule-drift risk. Still, preview and checkout prices can differ if **inputs or timestamps** differ; define quote-validity contracts and order snapshots clearly. Calling the same function does not guarantee calls made at different times return identical values.

### 6.1. Decision question

> If you change the rule in A and **intentionally leave B unchanged**, is that correct behavior or a bug?

- If correct behavior backed by requirements: keeping them separate is worth considering.
- If a bug because A and B must stay consistent: rule duplication is a candidate to merge.
- If unknown: gather requirements and tests before refactoring.

## 7. Distinguishing formula duplication from knowledge duplication

Evaluate across at least three levels:

| Level | Example | Must it be merged? |
| --- | --- | --- |
| **Same syntax/arithmetic** | Both places write `Math.max(0, x - y)` | No; shared math does not prove a shared policy |
| **Same stable technical algorithm** | Both implement a standard encoding or checksum check | May extract a utility if contracts genuinely match and stay stable |
| **Same business rule** | Preview and checkout compute the current delivery fee | Usually share one decision source to prevent drift |
| **Same current output, different effective period** | Historical report and current report temporarily match | Do not merge if definitions/versions can legitimately diverge |

**Knowledge duplication** matters most: when one decision must stay consistent across copies, every update forces hunting down all locations—creating risk and maintenance overhead.

Conversely, when two policies merely happen to share an expression, merging turns two independent decisions into **one forced edit point**.

### 7.1. Share stable infrastructure while keeping policies separate

Keeping return and subscription policies independent does not forbid sharing stable abstractions such as:

- `Money` enforcing currency and minor units.
- Boundary adapters parsing JSON into valid integer VND.
- Persistence, logging, tracing, or transaction helpers per contract.
- Truly reusable, neutrally named pure math functions.

For instance, both can share `Money.subtract` (same-currency arithmetic) while each policy **decides what to subtract and when**. Avoid putting the return-specific `DEFECTIVE` rule into a utility that subscriptions also depend on.

Do not rush to extract a helper for a single line like `Math.max`: if the helper adds no clearer concept than the original operation, extra indirection hinders readability.

## 8. Common mistake: a shared function growing more and more flags

One form of **wrong abstraction** is a shared function expanded piecemeal:

~~~typescript
type CalculationKind = "RETURN" | "SUBSCRIPTION";

type CalculationOptions = Readonly<{
  kind: CalculationKind;
  includeDelivery?: boolean;
  allowCreditBonus?: boolean;
  useLegacyRules?: boolean;
}>;

function calculateAmount(
  amountVnd: number,
  deductionVnd: number,
  options: CalculationOptions
): number {
  // Numerous branches by kind and flags added ticket by ticket.
  // Implementation omitted as real per-domain rules are required.
  throw new Error("Illustrative only");
}
~~~

Warning signs to check:

1. **Flags meaningful to only one caller.** E.g., `allowCreditBonus` does not belong in return refunds.
2. **Invalid option combinations.** Callers can pass `kind = "RETURN"` alongside `useLegacyRules` meant for subscriptions.
3. **Every ticket adds a branch**, forcing one class/function to change for independent reasons.
4. **Tests multiply across option combinations**, many nonsensical and hard to keep complete.
5. **Overly generic names** (`process`, `calculateAmount`) erase domain vocabulary.
6. **Callers must know another domain's internal rules** just to pass the right flags.

In some problems, a **shared strategy with contract-clear variants** fits well, especially when configured under one unified policy model. Before applying a pattern, prove the cases are **variants of one responsibility**, not two independent responsibilities forced into one class.

## 9. Diagnosing via change history and ownership

Do not guess from raw commit counts. Take a batch of recent tickets touching both code areas and identify **why** they were edited.

### 9.1. Illustrative change matrix

Suppose confirmed requirement history shows:

| Requirement | `ReturnRefundPolicy` | `SubscriptionCreditPolicy` | Preliminary conclusion |
| --- | --- | --- | --- |
| Refund shipping for defective items | Modified | Untouched | Each side has its own rules |
| Update subscription credit rules per cycle | Untouched | Modified | Independent change |
| Change return tax calculation | Modified | Untouched | Must not affect subscriptions |
| Fix shared money parser bug | Checked / shared adapter | Checked / shared adapter | Can share technical infrastructure |
| Update company-wide audit standard | Checked | Checked | Both face external constraints, not necessarily one policy |

**Modified** means logic changed; **checked** means running tests or reviewing impact. Two areas both needing checks when a utility changes does not mean they share one policy.

### 9.2. Using Git history thoughtfully

An investigation process:

1. Group commits/PRs by **business ticket** rather than commit dates alone.
2. Inspect which code regions and decision types each ticket altered.
3. Note instances where one policy changed while the other **intentionally stayed unchanged**.
4. Separate logic edits from renames, formatting, directory moves, test tweaks, or tooling updates.
5. When both changed at once, verify whether it was **the same rule** or simply a multi-task PR.
6. Cross-check current design with business owners; old history may no longer reflect current requirements.

**Change coupling** (files frequently edited together) narrows the search space, yet does not prove an abstraction should be shared. You must know **the cause of each edit**.

### 9.3. When no history exists yet

For new features, commits may not yet demonstrate independent change paths. Use requirements, contracts, ownership, and counterexamples:

- Is there a valid requirement where A changes while B must stay unchanged?
- Are there different effective cycles or data versions?
- Must both results stay consistent for the same input under one policy?
- Who holds authority over each rule?

When information is scarce, record **low confidence** and avoid jumping to certainty about merging or splitting.

## 10. Filling out a Duplicate Code diagnostic sheet

For the return-refund and subscription-credit pair:

| Field | Sample entry |
| --- | --- |
| Two similar snippets | `Math.max(0, amount - deduction)` |
| Syntactic evidence | Same subtraction operator, same zero-flooring |
| Current behavior | Given identical numbers, both return identical numbers |
| Rule A | Refund an order return under return conditions |
| Rule B | Grant subscription credit per contract and cycle |
| Source of change A | Return policy, return reason |
| Source of change B | Subscription terms, retention campaigns |
| Divergence evidence | Ticket refunding delivery fees for defective items; subscriptions untouched |
| Decision | Keep two independent policies; optionally share Money / stable infrastructure |
| Verification | Independent tests and review whenever either side changes |
| Revisit condition | Contracts prove both policies truly unified in the future |

This sheet helps during code reviews by documenting **why duplicated code was kept**, preventing future maintainers from blindly merging it without context.

## 11. Testing the independence of two policies

A mistake is writing tests asserting "these two calculations must always match" merely because they match today. That turns coincidental similarity into a **false contract**.

### 11.1. Tests before the policies diverge

~~~typescript
describe("return refund policy v1", () => {
  it("deducts non-refundable delivery fee", () => {
    expect(calculateReturnRefundVnd({
      paidVnd: 200_000,
      nonRefundableDeliveryFeeVnd: 20_000,
    })).toBe(180_000);
  });

  it("never returns a negative refund", () => {
    expect(calculateReturnRefundVnd({
      paidVnd: 10_000,
      nonRefundableDeliveryFeeVnd: 20_000,
    })).toBe(0);
  });
});

describe("subscription credit policy v1", () => {
  it("deducts non-credit-eligible fees", () => {
    expect(calculateSubscriptionCreditVnd({
      unusedPrepaidValueVnd: 200_000,
      nonCreditEligibleFeeVnd: 20_000,
    })).toBe(180_000);
  });

  it("never returns negative credit", () => {
    expect(calculateSubscriptionCreditVnd({
      unusedPrepaidValueVnd: 10_000,
      nonCreditEligibleFeeVnd: 20_000,
    })).toBe(0);
  });
});
~~~

The two separate suites may look alike, yet they express **two distinct contracts**. Keeping two independent assertion suites pays off when requirements later diverge.

### 11.2. Tests after only the return policy changes

~~~typescript
describe("return refund policy v2", () => {
  it("refunds delivery fee for a defective item", () => {
    expect(calculateReturnRefundVndV2({
      paidVnd: 200_000,
      nonRefundableDeliveryFeeVnd: 20_000,
      reason: "DEFECTIVE",
    })).toBe(200_000);
  });

  it("still deducts delivery fee for change of mind", () => {
    expect(calculateReturnRefundVndV2({
      paidVnd: 200_000,
      nonRefundableDeliveryFeeVnd: 20_000,
      reason: "CHANGE_OF_MIND",
    })).toBe(180_000);
  });
});

describe("subscription credit unchanged", () => {
  it("does not apply return-refund exceptions", () => {
    expect(calculateSubscriptionCreditVnd({
      unusedPrepaidValueVnd: 200_000,
      nonCreditEligibleFeeVnd: 20_000,
    })).toBe(180_000);
  });
});
~~~

This provides concrete proof that **the two functions are allowed to return different results for the same pair of numbers** when semantics demand it.

### 11.3. Use-case layer tests

Unit-testing policies alone does not guarantee:

- Refunds actually go to the proper payment channel.
- Subscription credit is not mistaken for withdrawable cash.
- Historical records still use the policy version valid at transaction time.
- Return eligibility, plan validity, and customer permissions are enforced properly.
- Retries/idempotency do not issue duplicate refunds or credits.
- Ledgers or reports reflect both transaction types per agreed accounting rules.

Those belong to integration, contract, or use-case tests. **A lesson on keeping duplication does not substitute for validating financial-policy correctness.**

## 12. Tests when consolidation genuinely IS warranted

In the quote/checkout example, what needs protection is **consistency**:

~~~typescript
describe("current shipping policy", () => {
  const input: ShippingFeeInput = {
    tier: "GOLD",
    deliveryType: "STANDARD",
    afterDiscountVnd: 500_000,
    baseShippingFeeVnd: 25_000,
  };

  it("makes standard shipping free at the threshold", () => {
    expect(calculateCurrentShippingFeeVnd(input)).toBe(0);
  });

  it("charges express shipping under the same input facts", () => {
    expect(calculateCurrentShippingFeeVnd({
      ...input,
      deliveryType: "EXPRESS",
    })).toBe(25_000);
  });
});
~~~

At the integration layer, verify that `preview` and `checkout` apply **the same calculation** when inputs and policy version match. When two flows must stay identical, that test makes sense. For refunds and credits, a test demanding equal outputs creates wrong coupling.

## 13. Signs you need to undo a prematurely merged abstraction

Sometimes a team already built `calculateAdjustedAmountVnd` and put all rules inside it. Splitting it back out may be needed when:

- `kind` branches keep growing and most options serve only one feature.
- Return-refund changes break subscription tests or vice versa.
- Both teams block each other waiting for reviews on one shared abstraction.
- Function names and signatures describe generic math rather than business rules.
- Callers pass dummy values, `null`, or meaningless flags to satisfy the shared function.
- Adding new cases enriches **unrelated** responsibilities rather than one cohesive domain model.

### How to split safely

1. **Capture current behavior** for every feature with tests, especially option combinations actually used in production.
2. **Identify inputs, outputs, side effects, and versions** of each contract; do not treat matching current outputs as a single contract.
3. **Create separate domain-named policies** and migrate callers to their respective owners.
4. **Run integration tests** to catch discrepancies in rounding, validation, mapping, or data snapshots.
5. **Delete obsolete branches and the shared function** once no callers remain; never leave two competing rule sources.
6. **Keep genuinely shared helpers** if they have an independent contract whose reuse lowers risk, such as same-currency `Money` operations.

Splitting code solely to undo a wrong abstraction should strive to **preserve existing behavior**. If changing return policy at the same time, describe the behavior change separately with tests for the new requirement.

## 14. Historical cases: identical formula, different effective period

Another common case is **current policy** versus **historical data**.

Suppose last year's shipping fee and this year's shipping fee both happen to be 25,000 VND right now. `calculateCurrentShippingFeeVnd` serves new orders; a function reconstructing last year's documents may return the exact same amount.

Merging them so old orders always recalculate under the current policy will corrupt past documents as soon as new rules change.

Mandatory questions:

- Do old orders store a **locked fee** or only inputs for recalculation?
- Is there a policy version ID or effective date?
- Must report reconstruction **preserve historical meaning** or compute under current policy?
- When refunding an older order, should you apply the purchase-date rule or refund-date rule?
- Which data parts can be shared without altering effective-date semantics?

A design may store locked fee snapshots, or select policies by version/effective date. You do not need to duplicate every line of code per year; neither should merging code **silently rewrite historical meaning**.

### Same amount does not mean same contract

| Execution path | Current output | Business promise |
| --- | ---: | --- |
| New order this year | 25,000 VND | Calculated under active policy |
| Order paid last year | 25,000 VND | Preserves locked amount |
| Adjustment report | 25,000 VND | Depends on reconciliation rules and effective date |

All three rows show the same number today, yet should not default to calling a single "latest" function.

## 15. At what level is keeping duplication reasonable?

Keeping two **business rules** separate does not require duplicating infrastructure, networking, format validation, and generic algorithms.

~~~mermaid
flowchart TB
    A["Money / Parsing / Logging<br/>Stable technical contract"]
    A --> R["ReturnRefundPolicy<br/>Return rules"]
    A --> S["SubscriptionCreditPolicy<br/>Subscription rules"]
    R --> RR["Return refund use case"]
    S --> SS["Subscription credit use case"]
~~~

It is sensible to maintain:

- **Small intentional syntactic duplication** where it expresses two distinct decisions.
- **Shared stable utilities and data types** when they truly share a technical contract.
- **Unmerged business conditions with different meanings**, even if they currently write the same math.

A useful heuristic: if two separate functions are just two or three lines of math with clear domain names, keeping them separate is often more readable than a neutral abstraction with multiple parameters. When shared logic is complex, consistently used, and backed by co-change history, duplication cost may outweigh separation; re-evaluate based on evidence.

## 16. Weighing the cost of the two options

| Criterion | Keep two independent policies | Merge into one shared policy |
| --- | --- | --- |
| Semantic readability | Domain-specific names and conditions | May need `kind`/options to interpret |
| Editing one business flow | Focused in the exact owning place | Risks adding branches affecting both |
| Editing a truly shared rule | May require two edits if misclassified | Single decision point, easy consistency |
| Testing | Two suites describing two contracts | May need tests across many option combinations |
| Change coupling | Lower when policies are independent | Can grow if unrelated rules are merged |
| Line count | Visible repetition | May have fewer lines initially |
| Future evolution | Each evolves cleanly per domain | Works well when both truly move in lockstep |

Neither choice wins on line count alone. Quality shows in **accuracy of responsibility boundaries, cost per ticket, and ability to guard behavior**.

### 16.1. Using metrics as signals, not verdicts

Helpful measurements include:

- **Independent change frequency:** tickets changing A without B, or vice versa.
- **Cause-based change coupling:** when both change together, was it one requirement or merely the same commit?
- **Missed-sync bugs:** occurring in places that genuinely had to stay consistent?
- **Domain options/branches count:** is a shared function serving multiple reasons to change?
- **Affected callers and tests:** does the abstraction have an overly wide blast radius for its role?
- **Review and regression cost:** does editing A routinely pull in unrelated tests for B?

Clone detection metrics or duplication percentages help surface candidates to inspect, yet **never tell you whether two snippets share the same knowledge**. No automated tool replaces verifying business rules.

## 17. Common diagnostic mistakes

### Mistake 1: "Three repeated lines means extract a helper"

A helper named `calculateAmount` strips away domain semantics. Ask whether those lines express the same **decision** or merely the same math.

### Mistake 2: "Two identical snippets will surely always change together"

That is an unproven assumption. Verify against rule owners, effective dates, and legitimate independent tickets.

### Mistake 3: "They can change independently, so copy-paste everything"

Intentional duplication **does not justify** duplicating clients, parsing, currency math, and retries. Keep separation at differing **knowledge boundaries**; stable technical parts can still be shared.

### Mistake 4: Extracting and piling on flags to keep one shared function

`includeDelivery`, `creditBonus`, `useLegacy`, and `kind` invite nonsensical combinations. When branches serve independent domains, reconsider the abstraction.

### Mistake 5: Merging current rules with historical data interpretation

Past behavior may require snapshots or versioned policies. Matching math today does not guarantee historical reports stay accurate tomorrow.

### Mistake 6: Asserting that two independent policies must return equal values

Such tests create artificial coupling and block legitimate changes. Test each policy's own contract; assert equality only when business requires consistent outputs.

### Mistake 7: Judging Shotgun Surgery by edited file count alone

Many files updated for a rename or test update are not automatically a smell. Look for a single shared rule edited across many places **because it lacks a central source of truth**.

### Mistake 8: Merging two policies to "shrink a Large Class," creating a God Function

One large shared function packed with domain branches merely moves responsibility bloat from class level to function level. Refactoring choices must rest on reasons to change and real contracts.

## 18. Connections to other code smells

| Smell | Relation to keeping duplication |
| --- | --- |
| **Duplicate Code** | Must distinguish copies of **shared knowledge** from intentional similarity across two domains |
| **Long Method** | Extracting a shared function solely to shorten a method can blur responsibilities; diagnose independent steps first |
| **Large Class** | Stuffing multiple policies into one class introduces multiple reasons to change; keeping separate policies may be clearer |
| **Feature Envy** | A shared function inspecting deep fields of both domains to pick branches may sit in the wrong owner |
| **Shotgun Surgery** | When a **truly shared policy** is copied across locations, edits scatter and risk omissions |

For example, if changing the current delivery fee forces edits across `QuoteService`, `CheckoutService`, and an order worker, that may be **Duplicate Code causing Shotgun Surgery**. Yet if changing return rules leaves subscription credit untouched as specified, keeping two separate policies avoids the very cross-domain entanglement the team wants to eliminate.

## 19. Decision workflow when reviewing a pair of similar snippets

Instead of running "Extract Method" automatically, follow this flow:

~~~mermaid
flowchart TD
    A["Spot two similar snippets"] --> B["Identify inputs, outputs, and contract"]
    B --> C{"Same business knowledge/rule?"}
    C -->|Unclear| D["Read callers, tickets, tests, and owners"]
    D --> C
    C -->|Yes| E{"Same effective period and must sync?"}
    E -->|Yes| F["Consider shared policy/helper source"]
    E -->|No| G["Keep separate or explicit version/snapshot"]
    C -->|No| G
    F --> H["Test consistency and regression"]
    G --> I["Test each contract independently"]
    H --> J["Review change scope and cost"]
    I --> J
~~~

In practice, the "Unclear" loop must not spin forever. If details remain missing after reasonable investigation, document open questions and pick a **low-risk** change within the current ticket; do not build a large abstraction on unproven assumptions.

### Reviewer checklist

- [ ] Do both parts genuinely solve **the same need** or merely share wording/math?
- [ ] Can you name a **reason to change A** where B validly stays unchanged?
- [ ] Are input conditions, effective timing, and data states equivalent?
- [ ] Do A and B's business owners share authority over the rule?
- [ ] Is there evidence from tickets, tests, or change history; how confident is it?
- [ ] Does merging introduce `kind`, flags, or caller-specific branches?
- [ ] Does keeping separate risk missing edits where **synchronization is truly required**?
- [ ] Can stable data types/utilities be shared while keeping the two policies independent?
- [ ] Do tests guard **each specific rule** rather than accidentally forcing both outputs equal?
- [ ] After this decision, will the next maintainer locate **the exact right owner**?

## 20. Self-assessment exercises

### Scenario A — Two functions sharing an arithmetic operation

`calculateReturnRefundVnd` and `calculateSubscriptionCreditVnd` both return `Math.max(0, gross - deduction)`. Retail operations announces defective items will get full shipping refunds; subscription policy stays unchanged.

**Question:** Should both functions be merged because they share the formula?

**Hint:** No strong reason to merge policies. Two independent reasons to change are already evidenced. Keep two domain-named functions, and share stable `Money` tools where appropriate.

### Scenario B — Two places required to stay consistent

The order preview page and checkout confirmation page both calculate shipping under the same new-order promo. A ticket updating the free-shipping threshold left one page charging 0 VND and the other 25,000 VND.

**Hint:** This is **the same rule** duplicated and causing an inconsistency bug. Extracting one current policy reduces risk; tests must confirm both flows share meaning and input data.

### Scenario C — Same formula, different historical periods

Two reports use the same tax calculation. One reconstructs last year's invoices; the other issues invoices under current policy.

**Hint:** Check policy versions, effective dates, and snapshots before merging. Using the current function to recompute historical documents can corrupt past records, so preserve explicit version semantics.

### Scenario D — Extracted into a function overloaded with flags

After three tickets, `calculateAdjustedAmountVnd` has eight optional parameters and branches for returns, subscription credits, vouchers, and shipping refunds.

**Hint:** Signals the abstraction is likely carrying multiple responsibilities. Map branches and callers by domain, record current behavior with tests, then consider splitting policies while keeping genuinely needed technical utilities.

### Scenario E — Two files always edited in the same commit

`ReturnRefundPolicy` and `SubscriptionCreditPolicy` were frequently updated on the same day across releases. The team concludes they must merge.

**Hint:** Insufficient evidence. Inspect the **reason** for each edit: shared infrastructure standard, formatting sweep, or one shared policy? Same commit does not equal shared responsibility.

### Scenario F — 30% duplication score

A clone detector reports 30% duplication in a module holding revenue policies for multiple countries with local regulations.

**Hint:** The metric locates areas to read. Inspect laws, effective dates, formulas, and ownership per country. Share stable math/formatting operations if helpful, but do not merge distinct policies just to lower duplication percentages.

### Scenario G — Duplicated code with both a bug and a refactoring

Preview fee calculation is buggy while checkout is correct. The team wants to merge both immediately.

**Hint:** First confirm the **shared desired behavior** and write guarding tests; fix the bug with clear acceptance criteria. Only then extract the shared policy with verification. Never merge two differing behaviors without knowing which one is right.

## 21. Summary

**Keeping intentional duplication is a decision about responsibility boundaries, not permission to neglect code quality.** When two parts match only because they use similar arithmetic yet belong to two policies with **independent reasons to change**, merging them creates unwanted coupling, business-type branches, and cross-impact risk.

Conversely, when two parts express **the exact same knowledge** and must change together, maintaining multiple copies invites bugs and warrants a shared policy source. Justify decisions with **semantics, ownership, effective timing, callers, tests, and change history**—evidence that matters far more than lines cut during refactoring.
