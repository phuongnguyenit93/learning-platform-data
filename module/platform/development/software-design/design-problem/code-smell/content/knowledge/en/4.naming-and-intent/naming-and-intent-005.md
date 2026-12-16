# Standardizing Terminology When the Same Concept Appears in Multiple Places

> **Chapter:** Naming and Intent  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identify code smells, verify their impact on responsibilities and maintainability, and select context-appropriate refactorings.

A business concept often travels across many places: input screens, APIs, application services, domain models, databases, message queues, and reports. When **the same concept** sequentially takes the names `finalTotal`, `payable`, `chargeValue`, and `netAmount`, readers must constantly guess whether they are truly equivalent. When rules change, the team may miss one place, write two diverging sets of checks, or build unnecessary translation layers.

Even so, forcing every name to be identical is also risky: **amount payable**, **amount collected**, and **outstanding balance** may happen to hold the same numeric value at one moment, yet they are three distinct concepts. To standardize terminology, you must first align on **meaning**.

This lesson walks through building a shared vocabulary within a bounded business context, spotting misleading naming signals, verifying them with code, tests, and change history, and choosing safe renames/refactorings. This is part of preventing **Duplicate Code, Feature Envy, Large Class, and Shotgun Surgery** in software design.

After studying this, you will be able to:

- Distinguish **same concept with multiple names** from **one name used for multiple concepts**.
- Identify the boundaries within which a term must stay consistent, even when external systems use different words.
- Create a glossary table with definitions, units, points in time, rules, and counterexamples.
- Trace term usage across code, APIs, schemas, and tests to uncover real risks.
- Rename, consolidate rules, or introduce adapters when appropriate without silently altering behavior or breaking integration contracts.

## 1. Why does naming affect design?

Names of variables, functions, classes, and data fields are **part of the domain model that code communicates to readers**. A good name helps callers infer what to do and where limits lie; an ambiguous name forces them to open extra files or rely on tribal knowledge.

For example, in ordering, distinguish:

| Term | Illustrative meaning | Should not be equated with |
| --- | --- | --- |
| `itemsSubtotalCents` | Sum of line items **before** discounts and shipping fees | `amountDueCents` |
| `discountCents` | Applied discount under the example contract | Total payable amount |
| `shippingFeeCents` | Order shipping fee | Payment processing fee if the system charges one |
| `amountDueCents` | Amount the customer **owes** per the current quote | Amount collected |
| `amountChargedCents` | Actual payment transaction amount recorded per event contract | Expected charge amount |
| `balanceDueCents` | Remaining amount payable after recorded payments | Initial total price |

Suppose an order has `itemsSubtotalCents = 12000`, `discountCents = 2000`, and `shippingFeeCents = 500`. Under **an illustrative rule with no tax or other adjustments**, `amountDueCents = 10500`. If the customer has only paid `4000`, `balanceDueCents` might be `6500`. These fields must not be renamed to a single `total` simply because their values sometimes coincide.

**Principle:** use one consistent name for *the same meaning within the same context*; intentionally use different names when **meaning, lifecycle, or responsibility** differs.

## 2. Two symmetric problems: many names for one meaning, one name for many meanings

### 2.1. Same concept with multiple names

Example within the same order-confirmation flow:

| Usage site | Current name | Described behavior |
| --- | --- | --- |
| Checkout | `getFinalTotal()` | Returns the payable amount per quote |
| Temporary receipt | `payableValue` | Displays that exact payable amount |
| Notification job | `orderNetAmount` | Reads the newly computed payable amount |
| Test | `expectedCharge` | Compares the amount due before calling the payment gateway |

If evidence confirms all four **refer to the exact same quantity at the same point in time and in the same unit**, having four names introduces "translation noise". When the rule changes, modifiers cannot be sure which sites are affected.

### 2.2. Same name with multiple meanings

A `status` field in Order may be `PLACED | CANCELLED`, in Payment `AUTHORIZED | CAPTURED`, and in Delivery `SHIPPED | DELIVERED`. They are three distinct statuses even though all carry the name `status`.

Do not create a shared `GlobalStatus` just because field names match. When passing data across boundaries, clearer names like `orderStatus`, `paymentStatus`, and `deliveryStatus` prevent confusion. Inside a `Payment` object, `payment.status` can still be completely clear from context.

### Quick diagnostic table

| Observation | Hypothesis | Verification question |
| --- | --- | --- |
| Two different names produce identical results in several tests | Possible synonyms | Are edge cases, point in time, and calculation rules identical? |
| One name appears across multiple services | Possible polysemy (multiple meanings) | Which service owns the definition? Do lifecycles/states differ? |
| Multiple `getTotal` functions | Overly generic name | Total of what, before/after which adjustments, in what unit, at what time? |
| Multiple `a -> b -> c` hops just to rename fields | Possible redundant translation | Are there real contract or bounded-context differences? |
| Changing a term requires editing dozens of files | Possible Shotgun Surgery | Is a single rule scattered, or are these mandatory integration points? |

## 3. Verifying whether two names are truly synonymous

**Do not conclude from spelling or a few sample values.** For each candidate, check at least the following dimensions:

| Dimension | Verification question | Examples to distinguish |
| --- | --- | --- |
| **Subject** | Does the name describe an order, invoice, receivable, or transaction? | Order total vs. Invoice total |
| **Formula/policy** | Do they include the same tax, fees, discounts, refunds, credits? | `subtotal` vs. `amountDue` |
| **Unit/currency** | Integer minor units, decimals, or multi-currency? | `amountCents` vs. `amountDollars` |
| **Point in time** | Price at checkout, at order placement, or at payment? | Live quote vs. finalized snapshot |
| **State/lifecycle** | Projected, approved, recorded, or settled? | `authorizedAmount` vs. `capturedAmount` |
| **Edge cases** | Are negatives, empty orders, cancellations/refunds, or missing data allowed? | `null` vs. `0` |
| **Rule owner** | Who has authority to change the definition? | Pricing policy vs. accounting ledger |
| **Context** | Do both places share the same business purpose and user commitment? | Sales "customer" vs. invoicing "bill-to party" |

A practical test: if two names are truly interchangeable, **substituting A with B in requirement documents and contract tests** will not alter meaning. This test must be paired with code inspection and domain input; it does not replace edge-case analysis.

### "Same data" does not equal "same concept"

Two systems might both store `userId` as a UUID string, yet one field identifies the **buyer** and the other identifies the **recipient**. Self-purchased orders have equal values; they still must not be collapsed into one role.

Likewise, two functions taking the same `Order` and both returning `10500` in one test do not prove they share the same rule. Testing orders with coupons, partial payments, currency rate changes, or time-based fees can refute the initial hypothesis.

## 4. Building a ubiquitous language

In Domain-Driven Design, **ubiquitous language** is the shared vocabulary that domain experts and software engineers use together to express the model. This is a useful practice even when a project does not adopt full DDD.

A **living glossary** can be as simple as:

| Standard term in Checkout context | Verifiable definition | Easily confused names | Confirmed by |
| --- | --- | --- | --- |
| Merchandise subtotal before adjustments — `itemsSubtotalCents` | Sum of `unitPriceCents × quantity` across line items | `total`, `netPrice` | Pricing policy owner |
| Discount amount — `discountCents` | Discount reduction accepted by policy | `couponValue` (might only be promo face value) | Promotions owner |
| Amount payable — `amountDueCents` | `itemsSubtotalCents - discountCents + shippingFeeCents` in this example | `amountPaid`, `finalTotal` | Checkout owner |
| Amount captured — `amountCapturedCents` | Total amount confirmed captured by payment gateway | `amountDueCents` | Payment owner |

Each glossary entry should note **definition, scope, unit, effective time, examples, counterexamples, business source**, and rounding policy when needed. A glossary does not need to be long; what matters is that implementers can answer questions without guessing.

Conventions worth aligning across the team:

- **Nouns** represent entities/values: `amountDueCents`, `shippingFeeCents`, `paymentStatus` instead of `data`, `info`, `value` without context.
- **Verbs** describe behavior: `calculateAmountDueCents` for pure calculations, `capturePayment` for real side effects, `loadOrder` for data reads. Never name a payment-executing function `getAmount`.
- **Units and formats** appear clearly when easily confused: `durationMs`, `sizeBytes`, `amountCents`. For multiple currencies, prefer a `Money` type carrying both `currency` and `minorUnits` rather than assuming every currency uses "cents".
- **Timing and lifecycle state** appear clearly when business decisions distinguish them: `quotedAmountDue`, `finalizedAmountDue`, `capturedAmount`.
- **Sufficient naming context**: `order.status` is clear inside `Order`; in an aggregate event spanning multiple objects, use `orderStatus` and `paymentStatus`.

Standardize **intent**, without forcing identical casing everywhere: `amountDueCents` in TypeScript can serialize to JSON as `amount_due_cents` if the API standard requires it, provided the mapping is explicit and tested.

## 5. An example from code with inconsistent names

Suppose in the Checkout context, the confirmed rule for amount payable is:

`amount due = items subtotal - accepted discount + shipping fee`.

The example uses USD and stores integer **cents**. Initial code has two identical calculations with different names:

```ts
type OrderLine = { unitPriceCents: number; quantity: number };

type CheckoutQuote = {
  lines: OrderLine[];
  discountCents: number;
  shippingFeeCents: number;
};

function checkoutFinalTotal(quote: CheckoutQuote): number {
  const raw = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  return raw - quote.discountCents + quote.shippingFeeCents;
}

function receiptNetValue(quote: CheckoutQuote): number {
  const base = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  return base - quote.discountCents + quote.shippingFeeCents;
}
```

In **this hypothetical example**, both functions share the same inputs, rules, timing, and return contract. The two names `checkoutFinalTotal` and `receiptNetValue` can trick readers into thinking they differ; duplicating the formula adds drift risk when policy changes.

After verifying with business requirements and tests, you can establish one consistent domain name and a single owner for the calculation:

```ts
function calculateAmountDueCents(quote: CheckoutQuote): number {
  const itemsSubtotalCents = quote.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  return itemsSubtotalCents
    - quote.discountCents
    + quote.shippingFeeCents;
}

function amountDueForCheckout(quote: CheckoutQuote): number {
  return calculateAmountDueCents(quote);
}

function amountDueForReceiptPreview(quote: CheckoutQuote): number {
  return calculateAmountDueCents(quote);
}
```

The two wrappers above remain useful only if they are **integration points with separate contracts** or support gradual caller migration; in internal code ready to switch, callers can invoke `calculateAmountDueCents` directly. Even when removing wrappers, check public APIs and telemetry/logging tied to the old names.

**Effect of the change:** `amountDueCents` states what is computed; the formula lives in one place; checkout and receipt preview share the confirmed definition. The goal is not merely "fewer lines" but **reducing the number of sources of truth to keep in sync**.

### Internal names and external contracts can differ

A payment gateway may expect a request field named `amount`:

```ts
interface PaymentGateway {
  capture(input: { amount: number; currency: "USD" }): Promise<void>;
}

async function captureQuotedAmount(
  quote: CheckoutQuote,
  gateway: PaymentGateway
): Promise<void> {
  const amountDueCents = calculateAmountDueCents(quote);
  await gateway.capture({
    amount: amountDueCents,
    currency: "USD"
  });
}
```

`amount` is dictated by the **external contract**. The boundary adapter maps **`amountDueCents`** to the gateway's `amount` field and is responsible for verifying the unit required by the gateway. If the gateway expects major currency units instead of cents, code must convert accurately per contract; this example assumes the gateway accepts cents. Do not change public fields just to make names match internal code.

In a real payment flow, you must consider quote snapshots, vouchers, taxes, rounding, currencies, partial payments, idempotency, and capture timing. `amountDueCents` is **not automatically** equivalent to `amountCapturedCents`; share a rule only when the business confirms it.

## 6. Aligning terminology across layers without erasing boundaries

A concept can travel across layers:

```mermaid
flowchart LR
    U["UI: Amount payable"] --> API["API: amount_due_cents"]
    API --> APP["Application: amountDueCents"]
    APP --> DOMAIN["Domain: calculateAmountDueCents"]
    APP --> ADAPTER["Payment adapter"]
    ADAPTER --> EXT["Gateway: amount"]
```

Arrows indicate **intentional mappings**. Names can follow different language/integration conventions while preserving a consistent domain definition. If data passes through an event or storage table, also specify **when the amount is locked**: `quotedAmountDue` at checkout may differ from `finalizedAmountDue` in a created order.

### Bounded context boundaries

A term does not need the exact same definition company-wide. In **Sales**, "customer" may mean the person placing an order; in **Billing**, "bill-to party" is the organization responsible for payment. A single system-wide `Customer` entity can obscure that distinction.

| Context | Appropriate term | Meaning |
| --- | --- | --- |
| Checkout | `amountDueCents` | Amount customer owes per quote within Checkout |
| Payment | `captureAmountCents` | Amount requested to capture for a transaction |
| Accounting | `outstandingBalanceCents` | Receivable balance remaining after ledger entries |

Where contexts connect, use an **adapter/translation layer** or explicitly named conversion contract. Do not force models into one global standard name if they genuinely represent different business concepts. That is why you should **standardize within semantic scope**, rather than blindly running rename across the repository.

## 7. Spotting code smells from diverging names

Inconsistent naming is a **design clue**, not yet proof that refactoring is required. Combine signals:

| Symptom | Related code smell | Hypothesis to verify |
| --- | --- | --- |
| Same formula exists under `net`, `total`, `final` | **Duplicate Code** | Is a single rule with the same reason to change duplicated? |
| Renaming one business term requires editing many mappers and conditionals | **Shotgun Surgery** | Are rules or mappings scattered, or are these legitimate integration points? |
| `OrderManager` calculates payable total, sends emails, and exports CSV | **Large Class / Divergent Change** | Does the class have too many independent reasons to change? |
| `ReceiptService` reaches deeply into `Order.discount.rules` to compute | **Feature Envy** | Does the rule belong in PricePolicy/Order or another domain service? |
| Generic `processOrder` contains fee calculation, emailing, and inventory branches | **Long Method** | Are there distinct responsibility steps and side effects needing names? |

Do not blame every smell on naming errors. Sometimes **flawed design makes names vague**, and renaming alone hides symptoms without fixing misplaced rules. Conversely, sometimes vague naming itself is the main cause of modifier confusion, and a Rename Method/Variable refactor yields substantial improvement.

## 8. Safe terminology-unification workflow

```mermaid
flowchart TD
    A["1. Identify concept and change scenario"] --> B["2. List existing names and consumers"]
    B --> C["3. Compare definitions, units, and timing"]
    C --> D{"Truly the same concept?"}
    D -- "No" --> E["Keep distinct names; document mapping"]
    D -- "Yes" --> F["4. Pick canonical name in context"]
    F --> G["5. Lock contract with tests"]
    G --> H["6. Rename/refactor boundary by boundary"]
    H --> I["7. Verify compatibility and behavior"]
    I --> J["Update glossary and remove retired aliases"]
```

### Step 1 — Tie naming work to a concrete change

Example: "When changing the payable-amount rule, the team doesn't know whether to edit `finalTotal`, `netValue`, or `amountDue`." Identify real impact: amount discrepancies, review overhead, or brittle tests caused by unclear names.

### Step 2 — Trace usage sites

Search for the name in declarations, callers, tests, API docs, JSON/event schemas, DTOs, databases, dashboards, and logs. Also watch where the value is **recomputed under another name**. Searching for `total`, `due`, `net`, `charge`, or `balance` only surfaces candidates; every match must be read in context.

Jot down a small table:

| Location | Current name | Unit/timing | Consumer | Tentative conclusion |
| --- | --- | --- | --- | --- |
| `CheckoutService` | `finalTotal` | cents, at quote | UI | Candidate for `amountDueCents` |
| `ReceiptPreview` | `netValue` | cents, same quote | Preview screen | Verify whether formula matches |
| `PaymentEvent` | `capturedAmount` | cents, at capture | Ledger | Different concept, keep separate |

### Step 3 — Confirm semantics with domain experts

Compare formulas, currencies, rounding, error cases, finalization timing, and who owns rule changes. Answer: "If two names coexist with **different values**, is that a bug or a valid scenario?" If valid scenarios exist, they are not exact synonyms.

### Step 4 — Choose the canonical name and contract

Prefer **domain terms best understood by users and business stakeholders**, then pick code identifiers clarifying value type, state, and unit. Align casing rules by language and layer, avoiding renames wider than the scope you need to touch. Record old name → new name → meaning → boundary exceptions in a short note for reviewers.

### Step 5 — Write tests before changing

Lock observable behavior: example amounts, API payloads, event contents, returned errors, key logs, and queries still referencing old fields. For internal-only renames, build/typecheck and relevant unit tests usually suffice; if integrations are affected, add corresponding contract/integration tests.

### Step 6 — Change incrementally and preserve needed compatibility

1. Use reference-aware rename tools for internal symbols to avoid missing callers.
2. When a name is exposed externally via JSON/API/events, add a **temporary adapter or alias** if compatibility is required; migrate producers and consumers per rollout plan.
3. When changing persisted data schemas, consider **expand → migrate → contract**: support old/new forms, migrate data/consumers, and only drop old forms with evidence of zero remaining dependents.
4. Only consolidate functions/formulas into one source after proving they share the exact same rule. Do not alter logic in the same step as renaming if the two changes can be verified separately.
5. Delete old aliases once confirmed no callers remain and contracts no longer require them; permanent aliases fragment vocabulary again.

Exact strategy depends on API versioning, database type, deployment order, and client upgradeability; **never assume every system needs a migration** for renaming a local variable.

### Step 7 — Evaluate effectiveness with evidence

Run appropriate tests, inspect call sites, and compare payloads/formulas before and after. Ask reviewers: "Next time this rule changes, do you know where to edit?" Also check for increased coupling if creating a "system-wide canonical name" layer.

## 9. Tests protect **meaning**, not just spelling

For `calculateAmountDueCents` in the example, the following tests reflect a **hypothetical business contract**. Do not apply them directly to a real product with different payment rules:

| Case | Input | Expected per example |
| --- | --- | --- |
| No discount/shipping | 1 line `1000 × 2`, discount 0, fee 0 | `2000` cents |
| With discount and fee | Line `1000 × 2`, discount `300`, fee `100` | `1800` cents |
| Empty cart | No line items, discount 0, fee 0 | `0` cents |
| Two callers of same quote | Checkout and preview receive same data and policy | Equal values |
| Partially paid | `amountDueCents = 1800`, collected `500` | `amountDueCents` stays `1800` per quote; balance may be `1300` if contract allows |

Vitest example showing how to verify:

```ts
import { describe, expect, it } from "vitest";

describe("calculateAmountDueCents", () => {
  it("applies the same rule for all quote consumers", () => {
    const quote: CheckoutQuote = {
      lines: [{ unitPriceCents: 1000, quantity: 2 }],
      discountCents: 300,
      shippingFeeCents: 100
    };

    expect(calculateAmountDueCents(quote)).toBe(1800);
    expect(amountDueForCheckout(quote)).toBe(1800);
    expect(amountDueForReceiptPreview(quote)).toBe(1800);
  });
});
```

Testing these two wrappers only verifies consistency in the example. In a real system, add **contract tests** for APIs/gateways, transaction states, currencies, errors, and rounding branches. A technically clean rename that breaks a consumer reading `amount` in a payload is still a breaking contract change.

## 10. Metrics and evidence for prioritizing improvements

| Signal | What is it for? | Limitation |
| --- | --- | --- |
| Number of distinct aliases for a confirmed definition | Spot confusing communication points needing mapping | High alias count can be valid across many contexts/integrations |
| Number of duplicated formula copies under one policy | Isolate Duplicate Code and drift risk | Syntactic similarity does not prove shared domain rules |
| Number of edit points for one policy change | Surface Shotgun Surgery risk | Legitimate large changes may touch multiple points |
| PR/bug history | See where misleading names or missed updates happened | Large commits do not prove direct causation |
| Contract tests, payload traces, schema diffs | Verify whether rename breaks clients or data | Tests lacking context may miss integration edges |
| Review/discussion time spent clarifying a term | Gauge communication cost of the naming model | Many unrelated factors also affect review time |

There is no magic threshold like "more than three synonyms mandates refactoring". Prioritize **concepts that change frequently, affect critical behavior, and have evidence of causing confusion**.

## 11. When should you NOT unify under one name?

| Situation | Reasonable decision |
| --- | --- |
| Two values match on some orders but are captured at different times | Keep names reflecting snapshots/timing |
| Checkout and Accounting define "amount receivable" under different rules | Keep per-bounded-context models with explicit conversion adapters |
| Public API requires `amount` while internal code uses `amountDueCents` | Preserve external contract, map at boundary |
| Calculation component uses industry-standard abbreviations well understood by team | May keep if definition and scope are clear |
| Names differ solely to distinguish data roles | Preserve distinction: `payerId`, `recipientId` even when sometimes equal |
| Bulk renaming creates compatibility risk without proven benefit | Fix error-prone/confusing spots first; plan transition if needed |

A companion principle to terminology unification is **do not merge distinct responsibilities just because names share "order", "customer", or "payment"**. An `OrderEverythingService` reduces name count while creating Large Class and unmanageable coupling.

## 12. Practice exercises

### Exercise A — Evidence-based synonym check

Inside the same Checkout module, `cartPayable`, `orderFinalPrice`, and `amountToCharge` all return `2400` in current tests. List **at least five things** to verify before picking one shared name.

**Hint:** business subject, price-locking point, fees/taxes/discounts, currency and unit, payment status, refund rules, external callers. Matching values in one test are insufficient proof.

### Exercise B — Distinguishing states

A `PaymentAuthorized` event carries `amount = 5000`, and later `PaymentCaptured` records `amount = 4700`. Should both be renamed to `paidAmount`?

**Hint:** No, if the events reflect two lifecycle stages. Use `authorizedAmount` and `capturedAmount`, documenting units and partial-capture cases. Avoid renames that erase business meaning.

### Exercise C — Renaming a function with side effects

A `getReceipt()` function writes to the database, sends an email, and returns a receipt ID. What name would you choose, and should responsibilities be split?

**Hint:** Pick a name expressing actual behavior such as `issueReceiptAndNotify` if that is the confirmed use case; consider separating save/send into clearly named collaborators. Renaming to `calculateReceipt` alone is wrong because it hides side effects.

### Exercise D — Compatibility mapping

Internal code wants to rename `netValue` to `amountDueCents`, yet a released mobile app still reads JSON `net_value`. Propose a safe rollout order.

**Hint:** Keep the old contract via adapter or versioning when needed; add tests for mobile expectations; introduce the new field/endpoint per plan; upgrade consumers; monitor retirement of the old contract; remove the alias only with evidence and compatibility plan.

### Naming decision note template

```text
Context:           Checkout
Concept:           Quoted amount payable
Definition:        Items subtotal - accepted discount + shipping fee
Unit:              USD cents (integer), lesson example
Timing:            At quote creation, before capture
Canonical name:    amountDueCents
Names to review:   finalTotal, payableValue, receiptNetValue
Counterexamples:   amountCapturedCents, outstandingBalanceCents
Owner:             Checkout rules owner
Integration edge:  Gateway uses field amount; mapped at adapter
Evidence:          Requirements, call sites, tests, PR history
Proposed change:   Internal rename, consolidate formula if semantics match
Safeguards:        Unit/contract tests, consumer/schema checks
Done criteria:     Single definition, clear name, external contract stable
```

## Takeaways

**Standardizing terminology means standardizing meaning before standardizing spelling.** When a concept appears across multiple places, confirm its business scope, formula, unit, timing, and ownership; choose intention-revealing names; then trace layers to rename or place explicit mappings. Use **tests, change history, and metrics** to check whether inconsistent naming creates real Duplicate Code or Shotgun Surgery risk. When two concepts merely *look* alike, preserve their difference with precise names. Refactoring adds value when it helps the next person understand **what the code talks about and where changes belong**, while keeping promised behavior and contracts intact.
