# Renaming When the Old Name No Longer Matches Current Responsibility

A name that was once accurate can become wrong after several requirement changes. A function `validateOrder` originally only validated orders, but later also reserved inventory, persisted status, and sent notifications. A class `DiscountCalculator` originally calculated discounts, yet now returns the entire quote. The old name survived because prior edits focused purely on making the feature work.

When name and responsibility no longer align, readers form false expectations. They may overlook side effects, search for features in the wrong place, misuse an API, or write incomplete tests. In the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson belongs to the **Naming and Intent** chapter. We learn how to detect semantic drift between names and behavior, verify it using context, tests, and change history, and decide whether to **rename, adjust responsibility boundaries, or leave as is**.

Good names are part of design: they communicate responsibility, contracts, and what callers can expect. However, renaming alone cannot fix **Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery**. Diagnose the true issue before choosing a refactoring.

## 1. Learning objectives

After this lesson, you will be able to:

- Spot signs that a function, class, variable, type, or API name has become outdated relative to its actual responsibility.
- Describe a component's current contract via **inputs, outputs, side effects, errors, and business invariants**.
- Distinguish **wrong name with clear responsibility** from **bloated or mixed responsibilities**.
- Pick intention-revealing names distinguishing queries, calculations, and state mutations.
- Perform `Rename Variable`, `Rename Function`, `Rename Class`, or `Extract Function/Class` in a controlled way without unintended behavior changes.
- Assess impact across callers, tests, public APIs, stored data, events, and documentation.
- Use evidence from code, tests, and change history to decide whether to rename immediately or clarify requirements first.

## 2. Why can a once-accurate name become misleading?

In software development, a component's responsibility evolves over time. For example:

| Stage | Actual behavior | Name given | Assessment |
| --- | --- | --- | --- |
| Initially | Only checks whether promo code is unexpired | `validateCoupon` | Name reflects the validation operation |
| After a new requirement | Checks expiration and usage limit | `validateCoupon` | Still suitable if it does not mutate data |
| After another requirement | Checks, marks as used, and writes audit log | `validateCoupon` | "validate" gives no warning of side effects |
| After several extensions | Checks, reserves usage, records transaction, emits event | `validateCoupon` | Risk of both **wrong name** and **mixed responsibilities** |

The issue is not merely cosmetic wording. Callers may write:

~~~typescript
if (await couponService.validateCoupon(code, customerId)) {
  // Only wants to know if valid to enable the "Apply" button
}
~~~

If the call consumes the coupon, a UI state check can mutate real data. The name sets *an expectation of checking only* while the behavior *executes a side-effecting business action*.

Common reasons names become outdated:

1. **Expanded business scope:** from computing an individual discount to computing the entire payable total.
2. **Changed return type:** from returning a number to returning a quote object with fees, estimated delivery, and eligibility rules.
3. **Added side effects:** from "check" to persisting data, charging money, emailing, or publishing events.
4. **Moved responsibility:** logic no longer belongs to the class/object suggested by the name.
5. **Shifted domain language:** "draft order" became distinct from "confirmed order", while old names still conflate them.
6. **Changed integration contract:** a field once called `status` now holds a partner's status, distinct from the system's business status.

Not every change mandates a rename. If new behavior stays within the meaning of the current name, the name may still serve well. The goal is **accuracy of expectation**, not renaming on every ticket.

## 3. Diagnosing via the promise of a name

Treat a name as a promise to readers. Ask five questions about the suspect component:

| Aspect | Verification question | Example expectation from name |
| --- | --- | --- |
| **Inputs** | Does the name specify the right subject and scope? | `calculateOrderTotal` expects order pricing data |
| **Outputs** | What is the actual result, unit, and lifecycle stage? | `shippingFeeVnd` is a fee amount in VND |
| **Side effects** | Does it mutate state, call external systems, or emit events? | `getCoupon` is normally expected to be a query |
| **Conditions/errors** | Can it return empty, error values, or throw exceptions? | `findOrder` may return `undefined` |
| **Responsible owner** | Does the name place behavior in the right domain owner? | Pricing policy does not necessarily belong on `Customer` |

Whenever a name creates false expectations in **one** major aspect, inspect it. In particular, verbs such as `get`, `find`, `calculate`, `reserve`, `commit`, and `cancel` carry distinct meanings regarding side effects and guarantees.

### 3.1. Using the sentence "This component is responsible for..."

Write a complete sentence without using the current name:

> "This method takes a cart, applies current discount and shipping-fee policies, and returns the total amount for customer confirmation; it does not save the order."

Next, compare that sentence with `calculateDiscount`. The semantic mismatch is clear: the method does not just calculate discounts. A more faithful name would be `calculateCheckoutTotal` or `calculatePayableTotalVnd`, depending on the exact contract.

Do not name based on what you **wish** the function did in the future. Confirm what it **currently** does and what the business **wants to keep**.

### 3.2. Distinguishing unclear names from unclear responsibilities

A vague name like `process` does not automatically prove a function has multiple responsibilities; you may just need to read the contract and pick a specific name.

Conversely, a very long name like `validateReserveChargeAndNotifyOrder` describes multiple actions yet may still mask low-cohesion design. Renaming to a longer name does not solve cramming multiple responsibilities into one place.

The criterion is **reasons to change**: if payment, inventory, and notification requirements all force edits to one method because logic is tangled, consider separating responsibilities before or alongside renaming.

## 4. Example 1: Old function name only describes part of its responsibility

Suppose an e-commerce app previously only computed the merchandise total after discounts. The name `calculateDiscount` stayed, even though the function now also adds shipping fees and tax. To focus on naming, assume amounts are normalized in VND and the function is a pure calculation.

~~~typescript
type CheckoutAmounts = {
  itemsSubtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
};

// Misleading name: returns payable total, not the discount amount.
function calculateDiscount(input: CheckoutAmounts): number {
  return Math.max(
    0,
    input.itemsSubtotalVnd -
      input.discountVnd +
      input.shippingFeeVnd +
      input.taxVnd
  );
}
~~~

A new caller might mistake this result for the discount amount and display it wrongly. The calculation illustrates a hypothetical business formula; in a real system, how tax, fees, and discount caps apply must be confirmed against specific policies.

Once verified that the function's responsibility is **calculating the payable total**, simply rename it:

~~~typescript
function calculatePayableTotalVnd(input: CheckoutAmounts): number {
  return Math.max(
    0,
    input.itemsSubtotalVnd -
      input.discountVnd +
      input.shippingFeeVnd +
      input.taxVnd
  );
}
~~~

Then update call sites still using the old name:

~~~typescript
const payableTotalVnd = calculatePayableTotalVnd({
  itemsSubtotalVnd: 500_000,
  discountVnd: 50_000,
  shippingFeeVnd: 25_000,
  taxVnd: 0,
});
// payableTotalVnd === 475_000
~~~

What improved is **predictability of the result's meaning**. In a pure rename refactoring, the function body, inputs, outputs, and side effects must stay unchanged. If the current formula violates business rules, that is a **separate behavioral change**, requiring clear description and tests.

### 4.1. When is renaming alone not enough?

If `calculateDiscount` actually accesses a database, marks promo codes as used, saves orders, and emails users, naming it `calculatePayableTotalVnd` is still wrong because it hides side effects. Identify the responsibilities and decide where splitting makes sense.

Decision flowchart:

~~~mermaid
flowchart TD
    A["Does name match current behavior?"] -->|Yes| B["Keep name; check other issues"]
    A -->|No| C{"Is responsibility clear and cohesive?"}
    C -->|Yes| D["Rename based on verified contract"]
    C -->|Not yet| E["Trace callers, side effects, and requirements"]
    E --> F{"Multiple independent reasons to change?"}
    F -->|Yes| G["Separate responsibilities, then name each part"]
    F -->|No| D
    D --> H["Verify callers, tests, and external contracts"]
    G --> H
~~~

Separating responsibilities **does not mean** splitting every long function. Some functions orchestrate multiple steps of **a single use case** and should retain orchestration duty, under an accurate name like `placeOrder` or `completeCheckout`.

## 5. Example 2: A "validate" name hiding state mutation

Consider a hypothetical snippet:

~~~typescript
class CouponService {
  async validateCoupon(
    code: string,
    customerId: string
  ): Promise<boolean> {
    const coupon = await this.repository.findByCode(code);

    if (!coupon || coupon.usedBy.includes(customerId)) {
      return false;
    }

    await this.repository.markUsed(code, customerId);
    await this.events.publish({
      type: "CouponRedeemed",
      code,
      customerId,
    });

    return true;
  }
}
~~~

Here, `validateCoupon` **does more than validate**. It also records coupon redemption and publishes an event. This is worth investigating because readers might call it repeatedly to "check", unintentionally consuming coupons.

There are two directions, chosen according to business requirements:

**Option A – one atomic business action:** If the contract calls for an atomic operation "attempt to redeem coupon and record result", a name like `tryRedeemCoupon` expresses it more accurately than `validateCoupon`. Renaming must come with verifying repeatability, transactions, idempotency, and failure semantics.

**Option B – users need both checking and redeeming:** Separate state query from state-mutating action:

~~~typescript
interface CouponService {
  checkCouponEligibility(
    code: string,
    customerId: string
  ): Promise<CouponEligibility>;

  redeemCoupon(
    code: string,
    customerId: string,
    requestId: string
  ): Promise<CouponRedemption>;
}
~~~

In Option B, `checkCouponEligibility` does not consume the coupon. `redeemCoupon` performs the redemption; it must re-check eligibility during the write step to prevent race conditions when two requests use the same code concurrently. Illustrative signatures establish boundaries, without automatically guaranteeing transactions or idempotency.

**Diagnostic conclusion:** the old name is a symptom. If responsibility genuinely needs separating into read and write paths, `Rename Function` alone will not protect behavior.

## 6. Choosing names by behavior and intent

A name should be specific enough that readers know **what is being processed, the result or action, the business scope, and the unit when needed**.

| Misleading name | Issue | Suggested names after verification |
| --- | --- | --- |
| `getPrice` | Listed price, discounted price, or payable total? | `getListedPriceVnd` / `calculatePayableTotalVnd` |
| `checkOrder` | Checking what, and does it persist data? | `validateOrderInput` / `confirmOrder` |
| `save` | Save draft, update status, or append event? | `saveDraftOrder` / `markOrderPaid` |
| `calculateDiscount` | Actual result is the payable total | `calculatePayableTotalVnd` |
| `userInfo` | User profile, identity claims, or permissions? | `customerProfile` / `identityClaims` |
| `processPayment` | Authorize, capture, or refund? | `authorizePayment` / `capturePayment` / `refundPayment` |
| `isValid` | Valid under which rule? | `isShippingAddressSupported` |
| `status` | Order status or carrier status code? | `orderStatus` / `carrierStatusCode` |

The names on the right are **candidates tied to specific interpretations**, not names to apply blindly. For example, `capturePayment` has a distinct payment-gateway meaning and cannot substitute for `authorizePayment` when the two stages differ.

### 6.1. Verbs for functions that may have side effects

- `find...`: search, may yield no result.
- `get...`: retrieve a value; clarify failure or network access if relevant to callers.
- `calculate...` / `derive...`: compute from inputs, usually implying no business side effects.
- `validate...` / `check...`: check conditions; make rules explicit.
- `create...` / `reserve...` / `commit...` / `redeem...` / `cancel...`: actions that mutate state or create resources.
- `publish...` / `send...`: emit events or communicate with external systems.

No language rule forces every project to use verbs identically. What matters is **consistent convention** and clearly reflecting crucial promises like "read" versus "write".

### 6.2. Nouns for classes, types, and variables

Class names should describe durable responsibilities: `ShippingQuoteCalculator` for calculating shipping quotes; `ShippingLabelPublisher` for issuing shipping labels. A class named `CommonManager` or `Util` rarely communicates reasons to change, though you must not conclude Large Class from the name alone.

Variable names must reflect **the value currently held**, not implementation history. If a `discount` variable now holds the **payable total**, rename it to `payableTotalVnd` after verifying data sources and caller usage.

### 6.3. Function names and domain vocabulary

The single word "order" spans multiple states: cart, quote, draft order, placed order, paid order. In business operations, `quoteOrder`, `placeOrder`, `confirmOrder`, and `capturePayment` may be distinct actions. When naming, align with the terms used by product, QA, and operations.

Avoid names that are "technically accurate yet domain-wrong". For instance, `updateRecord` describes the database operation yet conveys far less business meaning than `confirmOrder`.

## 7. Spotting outdated names from usage flows

Do not just scan the repository looking for "ugly" names. Start from a concrete requirement and execution path.

Suppose a ticket states:

> The checkout preview screen must show the total payable by the customer after promotions, shipping fee, and tax. The system currently calls `calculateDiscount` and renders the result under the label "Discount amount".

Reading from outside in:

~~~mermaid
flowchart LR
    UI["Checkout UI"] --> API["Preview API"]
    API --> PR["PricingService.calculateDiscount"]
    PR --> R["Actual value: payable total"]
    R --> UI
~~~

From this flow, two independent hypotheses emerge:

1. **Function name misleads callers about the return value.** Evidence: the body returns payable total while the name contains `Discount`.
2. **UI label binds the wrong value.** Evidence: the display field says "Discount amount" yet receives the payable total. This is a data-wiring or presentation defect; **renaming the function alone will not fix it**.

Check other callers before refactoring. If a second caller relies on the old behavior implicitly, changing the name may surface further contract issues.

### Evidence sheet

| Field | Example content |
| --- | --- |
| Component | `PricingService.calculateDiscount` |
| Responsibility implied by name | Calculate discount amount |
| Observed behavior | Returns payable total including fees and tax |
| Usage scope | Preview API, order confirmation, internal reports |
| Risk | Callers misinterpret value; tests and docs diverge |
| Verification sources | Function body, callers, test assertions, product specs |
| Action direction | Name after payable total; fix wrong UI wiring/label separately |
| Open questions | Which taxes are included? Is this finalized or estimated price? |

The strength of this sheet is **separating what was observed from what needs verification**.

## 8. Relationship between semantic drift in names and code smells

Misleading names can mask deeper design issues. Verify rather than applying the same fix to every case.

| Code smell | How does semantic drift appear? | What to do before choosing a refactoring? |
| --- | --- | --- |
| **Long Method** | `validateOrder` checks, prices, calls payment, and emits events | Identify valid orchestration vs. decisions to extract; name each part clearly |
| **Large Class** | `CustomerManager` handles profiles, discounts, shipping, and notifications | Check whether reasons to change are independent; `Extract Class` along real boundaries |
| **Duplicate Code** | Two functions `calculateCurrentPrice` and `calculateLegacyPrice` share identical logic | Verify whether policies are truly identical and share effective dates |
| **Feature Envy** | `OrderFormatter` reads deep `Customer` fields to decide customer tier | Check where the rule belongs; consider `Move Function` or an explicit policy |
| **Shotgun Surgery** | One terminology change forces editing equivalent conditionals in many places | Locate duplicated business decisions; distinguish mass rename from real logic changes |

**Note:** A `Rename Symbol` touching many files to update references **does not prove Shotgun Surgery**. What warrants attention is when **a small conceptual change requires editing multiple independent implementations** because rules or responsibilities are scattered.

### Does renaming "cure" code smells?

- For **Misleading Name**, an accurate rename directly fixes the misinterpretation.
- For **Long Method/Large Class**, a new name describes current reality better without improving structure.
- For **Duplicate Code**, clear names expose distinct policies; merging code still requires proof of shared semantics.
- For **Feature Envy**, renaming the class does not move responsibility to the right owner.
- For **Shotgun Surgery**, renaming alone does not consolidate scattered decisions.

Choose refactorings after verifying **root causes and maintenance impact**.

## 9. Safe renaming workflow in internal code

Once the contract is clear and only renaming is needed, follow these steps:

1. **Snapshot current responsibility:** briefly record inputs, outputs, side effects, preconditions, and failure modes.
2. **Verify callers:** locate all usages, including tests, dependency injection, reflection, serialization, and configuration.
3. **Choose an intention-revealing new name:** prefer agreed domain vocabulary; avoid baking transient implementation details into public names.
4. **Ensure tests guard current behavior:** use regression tests, boundary cases, and error-prone scenarios.
5. **Rename with language-aware tooling:** IDE/LSP `Rename Symbol` updates static references more reliably than string find-and-replace.
6. **Check sites invisible to static analysis:** string keys, JSON fields, reflection, raw SQL, config files, templates, documentation, and event names.
7. **Run appropriate checks:** compile/typecheck, unit tests, boundary integration tests; inspect the diff to catch accidental edits.
8. **Review semantic impact:** explicitly mark "rename only" if true; if logic changes are needed, separate them with dedicated tests and rationale.

In a TypeScript project, example of renaming an internal variable/function:

~~~diff
- const discount = calculateDiscount(input);
- return { total: discount };
+ const payableTotalVnd = calculatePayableTotalVnd(input);
+ return { total: payableTotalVnd };
~~~

Assume the API response field `total` is kept intact to preserve the external contract. This is an **internal rename**, whereas renaming the JSON field in the API is a separate compatibility decision.

### Why not find-and-replace every occurrence of "discount"?

The word `discount` can appear where **actual discounts are represented**. Replacing all occurrences could turn `discountVnd` (correct) into `payableTotalVnd` (wrong), breaking formatting, labels, and calls. Replace **only the symbol whose responsibility shifted**, not every matching text string.

## 10. Renaming public APIs, data, and events: more than internal refactoring

Names in internal code differ from names that have become **consumer contracts**. In many cases, a rename is a breaking change even when calculations stay identical.

| Renamed element | Contract consumers | Risk |
| --- | --- | --- |
| `private` method inside a class | Code inside the class | Usually low once static references update |
| Exported function of a package | Other packages/apps | Fails compilation if renamed without an alias |
| HTTP endpoint or query parameter | Frontend, mobile, partners | Old callers receive errors or ignored parameters |
| JSON field | Consumers, caches, reports | Deserialization or mapping misinterprets meaning |
| Database column | ORMs, raw queries, jobs, BI | Old jobs fail; migrations/rollouts require coordination |
| Event/topic name | Producers, consumers, routing | Consumers miss events or misread schema |
| Metric/log field | Dashboards, alerts, ops queries | Broken charts/alerts or lost observability |

### 10.1. Compatibility transition pattern for internal libraries

Suppose multiple packages call `calculateDiscount`. If you cannot update all callers at once, keep a temporary alias during transition:

~~~typescript
export function calculatePayableTotalVnd(
  input: CheckoutAmounts
): number {
  return Math.max(
    0,
    input.itemsSubtotalVnd -
      input.discountVnd +
      input.shippingFeeVnd +
      input.taxVnd
  );
}

/**
 * @deprecated Use calculatePayableTotalVnd.
 * Old name does not reflect the meaning of the result.
 */
export function calculateDiscount(
  input: CheckoutAmounts
): number {
  return calculatePayableTotalVnd(input);
}
~~~

In this example, the alias preserves the old signature and behavior. **Use only when the old behavior already calculated the payable total.** If some caller actually needed the **discount amount**, an alias will keep returning the wrong value; fix that caller per its actual need, do not just rename.

Temporary aliases reduce deployment risk, yet require a plan to migrate callers and remove the old name per system versioning policy. Never leave two names around forever to confuse users.

### 10.2. Transitioning a JSON field over a migration window

Suppose the current contract outputs `total` and you want the clearer `payableTotalVnd`. During transition, **if compatibility rules permit**, both may be emitted:

~~~json
{
  "total": 475000,
  "payableTotalVnd": 475000
}
~~~

Questions to decide with contract owners:

- Are older clients still reading `total`, and for how long?
- Can a new field be added without breaking strict schema validators?
- Do historical records, reports, and released mobile apps rely on the old field?
- Should API versioning or `expand → migrate → contract` rollout be used?
- Before removing the old field, how will announcements and migration progress be measured?

Do not emit two fields with **different semantics** just to preserve a name. If `total` in the old API meant *subtotal before fees*, writing *payable total* into that field is a contract change, not a rename.

### 10.3. Renaming database columns and events

Renaming a `discount_amount` column to `payable_total_vnd` requires verifying the actual meaning stored in **every row**, including legacy records. If historical rows store actual discount amounts, merely renaming the column misinterprets all history. You may need a new column and verified data migration.

For an event like `OrderValidated` that actually signifies **payment completed**, renaming to `OrderPaid` is valid only if emitted **after payment succeeds**. If any consumer treats `OrderValidated` as pre-payment validation, you cannot treat the two events as interchangeable.

**Rule:** Code renames can preserve behavior; data and protocol renames also involve **meaning across versions**.

## 11. What should tests prove during a rename?

Tests for a rename refactoring should prove **behavior did not change**; tests for a business fix must confirm **the new desired behavior**. Mixing both goals makes diagnosing test failures harder.

### 11.1. Unit tests for calculation responsibility

For the payable-total example:

~~~typescript
describe("calculatePayableTotalVnd", () => {
  it.each([
    [
      "no discount and no fees",
      { itemsSubtotalVnd: 100_000, discountVnd: 0,
        shippingFeeVnd: 0, taxVnd: 0 },
      100_000,
    ],
    [
      "with discount and shipping fee",
      { itemsSubtotalVnd: 500_000, discountVnd: 50_000,
        shippingFeeVnd: 25_000, taxVnd: 0 },
      475_000,
    ],
    [
      "discount exceeds order subtotal in example formula",
      { itemsSubtotalVnd: 100_000, discountVnd: 200_000,
        shippingFeeVnd: 0, taxVnd: 0 },
      0,
    ],
  ] as const)("%s", (_label, input, expected) => {
    expect(calculatePayableTotalVnd(input)).toBe(expected);
  });
});
~~~

These three cases illustrate that **renaming does not alter the outcome of the existing formula**. A production system also needs input validation, currency handling, and tax rules; do not treat the example formula as a universal accounting specification.

### 11.2. Contract tests where names are externally visible

- Exported functions: verify the public package preserves promised aliases/signatures during transition.
- APIs: test JSON responses include expected fields, semantics, and versioning behavior.
- Databases: migration tests confirm before/after records preserve business meaning.
- Events: consumer contract tests verify producer/consumer agree on name and schema.
- UI: screen tests verify the "Total payable" label binds to `payableTotalVnd`, not "Discount amount".

When renaming only a `private` method, compile/typecheck and existing tests may suffice; do not write pointless tests just to assert a name. Place tests where they guard **contracts or behaviors at risk of change**.

### 11.3. Checking rename scope in the diff

After renaming, ask:

| Question | Why ask it |
| --- | --- |
| Did any logic line accidentally change aside from the name? | Ensures this is truly a pure refactoring |
| Do tests whose names changed still assert the same meaning? | Avoids "green tests" whose assertion descriptions are now wrong |
| Are any string keys, reflection calls, DI tokens, or configs still holding the old name? | Static rename tools may miss them |
| Does any caller actually need data matching the old name rather than the new one? | Surfaces semantic mismatches predating the rename |
| Are external consumers outside the repository using this contract? | Prevents underestimating blast radius |
| Is there a clear rollback path or transition window? | Needed when changing deployed APIs, events, or schemas |

A diff touching many files solely to update references can be completely valid. Judge **contract and logic change risk**, not just diff line count.

## 12. Using metrics and change history to prioritize

Metrics do not replace understanding responsibilities, yet they help pick which components merit closer reading:

| Signal | Question raised | Limitation |
| --- | --- | --- |
| Caller count | How many places depend on this name/contract? | Many callers can indicate a good abstraction |
| Change frequency | Name stayed fixed while body changed how many times? | High churn alone does not prove a bad name |
| Change coupling | Which files repeatedly change together when this responsibility grows? | Bundled commits create false signals |
| Length/complexity | Does the function combine decisions hard to express under one name? | A long orchestrator can still hold one responsibility |
| Side effects and dependencies | Does the name hide writes or network calls? | Side effects may be the legitimate essence of an action |
| Misinterpretation bugs | Did bugs stem from callers misusing results/actions? | Cross-check tickets, tests, and real code |

For example, if `validateCoupon` was edited across tickets for "redeem coupon", "emit event", and "usage analytics", that signals reviewing its responsibility and name. Still inspect actual code paths, because a frequently touched function does not automatically prove flawed design.

## 13. Common pitfalls

### Pitfall 1: "A longer name is always clearer"

`calculateDiscountAndShippingAndTaxAndTotal` lists steps without expressing the **primary responsibility**. If the function only returns the payable total, `calculatePayableTotalVnd` can be clearer. If it makes multiple independent decisions, consider splitting rather than naming indefinitely.

### Pitfall 2: Renaming without reading callers

`getUserStatus` might return account status in one caller and session status in another. Renaming to `getAccountStatus` without reading callers can obscure the contract or overlook another feature.

### Pitfall 3: Renaming to hide side effects

Renaming `validateCoupon` to `processCoupon` still does not say whether it redeems coupons, records payments, or merely checks. When side effects matter, action names must be specific; separating read/write may be needed.

### Pitfall 4: Confusing a rename with a business fix

If `calculateDiscount` computes the total wrong, renaming it to `calculatePayableTotalVnd` does not make the math right. Write tests and fix logic under separate acceptance criteria. Separating the two changes keeps reviews clear.

### Pitfall 5: Using the same name for rules at different points in time

`calculateOrderTotal` for new orders and `calculateOrderTotal` for historical orders may have different tax/discount policies. Express effective timing and data invariants. Do not merge code just because names match when responsibilities differ.

### Pitfall 6: Renaming public contracts without a plan

A public enum `PAID` may be stored in databases or events. Renaming it in code without migrating data and checking consumers causes silent failures. Distinguish **internal symbols** from **serialized values**.

### Pitfall 7: Renaming based on personal taste

Changing `customer` to `client` simply because it sounds more formal, while the rest of the domain uses "customer", increases cognitive load. Align with domain vocabulary and actual team usage; avoid mass renames without reason.

## 14. Practice exercises

### Exercise A: Rename or Extract?

~~~typescript
async function validateOrder(order: Order) {
  ensureItemsAvailable(order);
  await inventory.reserve(order);
  await payment.capture(order);
  await notifications.sendOrderConfirmed(order);
}
~~~

**Question:** Is renaming to `confirmOrder` enough?

**Hint:** The new name expresses an action better than `validateOrder`, yet you still need to check whether this is a clear orchestrating use case, whether operations guarantee transactions/compensation, and whether each step's logic lives in the right place. Do not mandate splitting solely from four lines or dependency count; verify ordering and side effects.

### Exercise B: Preserving true data-field meaning

A column `discount_amount` was used by a new job to store **total amount payable by customer**, while older rows still hold actual discount amounts.

**Question:** Should you rename the column to `payable_total_vnd`?

**Hint:** Do not rename directly. The column mixes **two semantically different values**. Clarify rules by data version, fix the writer, consider adding a new column and verified migration. Renaming alone does not give legacy rows the new meaning.

### Exercise C: When the old name still fits

`calculateShippingFee` previously applied a flat fee, and now uses weight/zone rate tables while still returning only the shipping fee.

**Question:** Is renaming mandatory just because the algorithm got more complex?

**Hint:** No. If the contract remains computing shipping fees and callers understand it rightly, the old name still reflects responsibility. Tests for the new rules or splitting complex internal logic may be needed, yet there is no evidence for renaming.

### Exercise D: Misunderstood verb

`getCouponEligibility` currently marks a coupon as "used". The UI calls it when rendering the "Apply" button.

**Question:** What is the risk and how should you start investigating?

**Hint:** Callers believe this is a read operation. Check effects during rendering, call frequency, retries, transactions, and whether checking before redeeming is needed. Either provide a read-only contract for preview or rename to a redemption action if that is the true workflow; splitting responsibilities may be necessary.

### Exercise E: Refactoring affecting many files

IDE renames `calculateDiscount` to `calculatePayableTotalVnd` and updates 47 references, including many tests. A reviewer concludes this is Shotgun Surgery.

**Question:** Is that conclusion backed by enough evidence?

**Hint:** Not yet. A tool-synchronized symbol rename can be completely legitimate. Shotgun Surgery is suspected when **one small business decision** forces edits across multiple independent implementations. Distinguish updating references in a rename from changing scattered rules.

## 15. Checklist before concluding a rename is needed

- [ ] I can explain the **current responsibility** without relying on the old name.
- [ ] I confirmed inputs, outputs, side effects, errors, and relevant invariants.
- [ ] I read at least the callers in the business flow being changed.
- [ ] I distinguished **wrong name** from **mixed responsibilities or buggy behavior**.
- [ ] I chose the new name from domain vocabulary and actual caller expectations.
- [ ] I confirmed the new name accurately expresses reading, computing, or writing.
- [ ] I am not using a rename to mask a bug or change behavior.
- [ ] I know whether the name is an internal symbol or an external API/database/event contract.
- [ ] I assessed impact on tests, serialization, configuration, and multi-version consumers.
- [ ] I reviewed the diff and ran tests matching the scope.
- [ ] I have a concrete reason if choosing to **keep the current name**.

**Key takeaway:** A good name must tell the truth about **today's** responsibility while remaining stable enough not to churn on transient implementation details. When an old name no longer fits, diagnose whether the flaw lies in wording or in the responsibility boundaries themselves. Verified renaming improves readability and reduces misunderstandings; when the issue runs deeper, apply structural refactoring and behavioral tests rather than merely swapping words.
