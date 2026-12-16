# Extracting Shared Behavior When Multiple Classes Genuinely Share One Responsibility

In a sales system, `CheckoutQuote` computes the total amount payable and `DeliveryPreview` displays the shipping fee. Initially, the two classes worked separately. Over time, `CheckoutQuote` began reading `deliveryPreview.zone`, while `DeliveryPreview` iterated over `checkoutQuote.lines` to calculate weight. Both contained a `LOCAL/REMOTE` tariff table and a "heavy parcel over 2,000 grams" rule. When changing the remote shipping fee, developers had to edit both classes; one missed edit caused the preview screen and the finalized checkout total to disagree.

This is an example of **Inappropriate Intimacy** (*excessive dependence on each other's internal details*) paired with a scattered responsibility. A suitable solution may be to **extract the genuinely shared fee calculation into a function or policy with a clear owner**, and let each class consume the result without knowing the other class's internal structure. However, **not every pair of similar code blocks belongs in a single shared place**: if two classes have independent rules, artificial "sharing" creates new coupling.

This lesson belongs to the **Dependence on Internal Details** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, using context, tests, and metrics to understand responsibility and maintainability risks, and selecting refactoring techniques rather than editing mechanically. This lesson focuses on deciding **when multiple classes genuinely share a responsibility and how to extract the shared part properly** while still protecting business boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **Inappropriate Intimacy** when classes understand too much of each other's internal structures, states, and workflows.
2. Distinguish **shared responsibility** from **syntactic similarity or coincidental data usage**; identify policy source, reason to change, and owner.
3. Determine the right scope for **Extract Function, Extract Class, Move Method, Hide Delegate**, or using a shared **domain policy/value object**.
4. Extract shared behavior without creating a **God Utility**, artificial base class, or new bidirectional coupling.
5. Protect calculation contracts, boundary values, APIs, side effects, persistence, and valid extensibility with tests.
6. Explain when **keeping separate**, **moving to an entity**, or **introducing a shared collaborator** is the better decision.

## 1. Inappropriate Intimacy Is a Boundary Issue, Not a Line-Count Issue

Two classes can legitimately collaborate without anything being wrong. A `CheckoutService` calling `InventoryPort.reserve()` and `OrderRepository.save()` is intentional coordination. Trouble arises when they **know and manipulate details the other party ought to manage itself**, allowing an internal change to ripple across multiple places.

A suspicious example:

~~~typescript
class LoyaltyAccount {
  public points = 500;
  public suspended = false;
}

class PromotionCheckout {
  apply(account: LoyaltyAccount, cost: number): void {
    if (!account.suspended && account.points >= cost) {
      account.points -= cost;
    }
  }
}
~~~

`PromotionCheckout` knows two specific fields and decides how to deduct points itself. If **point redemption** is an invariant of `LoyaltyAccount`, calling `account.redeemPoints(cost)` may be preferable. That is a case of **moving a behavior back to the owning object**, not necessarily creating a third shared class.

A different situation: `CheckoutQuote` and `DeliveryPreview` both **recalculate shipping fees from a tariff**. If both classes must always apply the exact same tariff version, the fee calculation may belong in **a shared policy** that both depend on. You must distinguish these two patterns before choosing a technique.

### 1.1. Observable signs

| Sign | Why is it worth investigating? | What is it not enough to conclude? |
| --- | --- | --- |
| A reads many fields/getters of B and B reads A's data | Both classes may know too much of each other's structure | Could be two adapters performing legitimate data translation |
| A directly mutates B's state | May bypass B's invariants | ORMs/mappers may have a dedicated, controlled hydration path |
| Same business formula in multiple classes | Risk of drifting out of sync when policy changes | Two similar formulas may belong to two different policies |
| Changing a private field in A forces edits in B | A's internals may have leaked as an implicit contract | A well-designed public contract change can still require consumer updates |
| A calls `b.getX().getY().getZ()` in many places | Deep dependence on object graph | Access paths in projections/serializers are not automatically smells |
| Two classes each own half a workflow and co-change often | Responsibility boundary may be misplaced | An orchestrator intentionally coordinating multiple aggregates can still be right |
| Code review requires opening both A and B to understand one small calculation | Disproportionate cognitive load | A transaction genuinely spanning two systems naturally requires reading multiple places |

There is no rule saying "two classes knowing each other is wrong." Look for **depth of detail known**, **who has mutation authority**, **where invariants are guarded**, and **the contracts the classes fulfill**.

### 1.2. Unidirectional vs. bidirectional coupling

~~~mermaid
flowchart LR
  subgraph BEFORE["Before: mutual dependence"]
    A["CheckoutQuote"] -->|"reads zone/tariff"| B["DeliveryPreview"]
    B -->|"reads lines/weight"| A
  end
  subgraph AFTER["After: using a policy with an owner"]
    C["CheckoutQuote"] --> P["DeliveryTariff: fee rules"]
    D["DeliveryPreview"] --> P
    C --> E["Cart: subtotal, weight"]
    D --> E
  end
~~~

The diagram only illustrates the **desired dependency direction**; you must inspect actual code and behavior to know whether both classes truly share one policy. Flipping diagram arrows while leaving mutable public fields for callers to edit freely will not solve the problem.

## 2. What Does "Genuinely Sharing a Responsibility" Mean?

Two pieces of code **genuinely share a responsibility** when changing a rule or contract has a **shared reason**, and all call sites must stay synchronized to the **same source of truth**.

To conclude this, examine at least five factors:

1. **Rule source:** do both rely on the same tariff table, invariant, formatting standard, or recognized business contract?
2. **Owner:** does the same department/team approve changes, or can two departments change independently?
3. **Reason to change:** would a change request force both places to update identically?
4. **Effective timing:** same policy version/snapshot, or must one side preserve historical figures while the other uses current prices?
5. **Observable behavior:** must both produce the exact same output for the same input under one specification?

If the answers are mostly **yes**, there is ground to **centralize the shared rule**. If one or more answers are **no**, creating a shared abstraction can force two naturally independent modules to change together.

### 2.1. Quick decision table

| Situation | Likely shared responsibility? | Direction to consider |
| --- | --- | --- |
| Quote screen and checkout both look up shipping fee under one policy version | Yes, if both use the same fee source | Extract fee-calculation rule or share snapshot |
| Historical invoice and current quote happen to show the same fee figure | Not necessarily | Check version, timing, and price-lock contract |
| Marketing and finance both use a 500,000 VND threshold | Not sufficient | Keep rules separate if owners and change reasons differ |
| Two mappers both convert timestamps to one protocol standard | Possibly | Extract pure conversion function, keep DTOs/schemas separate |
| Two API handlers both check order access permissions | Possibly | Use a trusted policy/authorization boundary; not merely a UI helper |
| Two classes both call `logger.info()` | Insufficient | Using the same tool does not mean sharing business logic |
| Two classes both mutate an account's balance | Balance rules have a natural owner | Move state transitions to the account or rightful policy owner |

### 2.2. "Syntactic duplication" vs. "knowledge duplication"

~~~typescript
function hasFreeShipping(subtotalVnd: number): boolean {
  return subtotalVnd >= 500_000;
}

function requiresManagerApproval(amountVnd: number): boolean {
  return amountVnd >= 500_000;
}
~~~

Both functions share the same comparison expression, yet **free shipping** may be decided by sales while **expense approval** is set by finance. Extracting `isLargeAmount()` and sharing it across both causes finance approval rules to shift unintentionally when marketing raises free shipping to 600,000 VND. This is **coupling caused by an abstraction with the wrong owner**.

A calculation should only be shared if it represents **the same knowledge**. In this example, sharing a `MoneyVnd` type or a safe-integer helper is fine, but **never force two business policies to share a threshold**.

## 3. Before-Refactoring Example: CheckoutQuote and DeliveryPreview Know Too Much About Each Other

Suppose the application has exactly two delivery zones, one active tariff, and a cart whose lines have validated prices and weights:

| Delivery zone | Total weight up to 2,000 g | Total weight over 2,000 g |
| --- | ---: | ---: |
| `LOCAL` | 0 VND | 30,000 VND |
| `REMOTE` | 50,000 VND | 80,000 VND |

This is a **hypothetical policy for learning**. Fees depend solely on **zone and total cart grams**; there is no distance, insurance, tier-based free shipping, tenant, or order-value percentage in the example. If those dimensions exist in a product, include them in the real policy's inputs and tests rather than copying the illustrative tariff verbatim.

### 3.1. Data types

~~~typescript
type DeliveryZone = "LOCAL" | "REMOTE";

type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  unitWeightGrams: number;
}>;
~~~

Assume each `CartLine` is validated at the input boundary: `unitPriceVnd`, `quantity`, and `unitWeightGrams` are safe non-negative integers; quantity follows real contract rules (typically positive). Without boundary validation, the example does not mean the system safely computes money on arbitrary data.

### 3.2. Two classes interacting via internal details and duplicating the formula

~~~typescript
class CheckoutQuote {
  constructor(public readonly lines: readonly CartLine[]) {}

  subtotalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  totalWith(preview: DeliveryPreview): number {
    const grams = this.lines.reduce(
      (sum, line) => sum + line.unitWeightGrams * line.quantity,
      0
    );

    // CheckoutQuote knows DeliveryPreview's zone detail
    // and holds its own copy of the tariff.
    const shippingFeeVnd =
      preview.zone === "LOCAL"
        ? (grams > 2_000 ? 30_000 : 0)
        : (grams > 2_000 ? 80_000 : 50_000);

    return this.subtotalVnd() + shippingFeeVnd;
  }
}

class DeliveryPreview {
  constructor(public readonly zone: DeliveryZone) {}

  feeFor(cart: CheckoutQuote): number {
    // DeliveryPreview depends on how CheckoutQuote stores lines.
    const grams = cart.lines.reduce(
      (sum, line) => sum + line.unitWeightGrams * line.quantity,
      0
    );

    // Second copy of the same tariff.
    if (this.zone === "LOCAL") {
      return grams > 2_000 ? 30_000 : 0;
    }
    return grams > 2_000 ? 80_000 : 50_000;
  }
}

const cart = new CheckoutQuote([
  { sku: "P-01", unitPriceVnd: 200_000,
    quantity: 1, unitWeightGrams: 2_100 }
]);
const preview = new DeliveryPreview("REMOTE");

const feeShown = preview.feeFor(cart);       // 80_000
const amountToPay = cart.totalWith(preview); // 280_000
~~~

Both classes read each other's details and contain expressions deciding the **shipping fee**. As the classes evolve, one might change `> 2_000` to `>= 2_000`, or one place might raise the REMOTE fee to 90,000 VND while the other stays at 80,000 VND.

Notably, **the signatures `CheckoutQuote.totalWith(DeliveryPreview)` and `DeliveryPreview.feeFor(CheckoutQuote)` form a direct conceptual reference cycle**. Not every reference cycle fails at runtime, yet readers must understand both classes just to be sure how a single monetary sum works.

### 3.3. Responsibility analysis before splitting

| Component | Meaningful responsibility | Excess knowledge or ownership |
| --- | --- | --- |
| `CheckoutQuote` | Compute subtotal and total payable from cart plus a fee | Knows detailed tariff and preview's `zone` property |
| `DeliveryPreview` | Display/estimate shipping fee for delivery choice | Iterates `CheckoutQuote.lines` and duplicates tariff |
| **Shipping pricing** rule | Map zone + weight to fee per version | Duplicated in two classes, lacking an owner |
| `CartLine` data | Quantity, unit price, product weight | Publicly exposed in a representation collaborators couple deeply to |

**Refactoring hypothesis:** extract **only the fee-selection behavior** into a shared policy; have Cart/Quote provide **subtotal and weight** through meaningful interfaces; let preview focus only on presentation and checkout focus only on totals. This change targets the **intersection sharing a rule source**, rather than merging both classes into one.

## 4. After Refactoring: Extract the Shared Fee Policy, Keep Separate Responsibilities

The refactored design has three small responsibility layers:

1. **Cart** knows how to compute subtotal and total weight from its own line items.
2. **The shared tariff function** knows fees by `DeliveryZone` and `weightGrams`, without needing to know `CheckoutQuote` or `DeliveryPreview`.
3. **CheckoutQuote** computes total payable; **DeliveryPreview** formats preview info. Both use the shared fee policy without depending on each other's details.

### 4.1. A pure policy function is enough

~~~typescript
type DeliveryZone = "LOCAL" | "REMOTE";

type DeliveryFeeInput = Readonly<{
  zone: DeliveryZone;
  weightGrams: number;
}>;

function assertNever(value: never): never {
  throw new Error("Unsupported delivery zone: " + String(value));
}

function deliveryFeeVnd(input: DeliveryFeeInput): number {
  if (
    !Number.isSafeInteger(input.weightGrams) ||
    input.weightGrams < 0
  ) {
    throw new Error("Invalid parcel weight");
  }

  const heavy = input.weightGrams > 2_000;

  switch (input.zone) {
    case "LOCAL":
      return heavy ? 30_000 : 0;
    case "REMOTE":
      return heavy ? 80_000 : 50_000;
    default:
      return assertNever(input.zone);
  }
}
~~~

This function does not read a database, write to any class, or hold a mutable `currentZone` singleton. It takes all inputs governing the fee, applies **one policy version**, and returns the amount. When the tariff changes, only **one source of rules** and its tests need updating.

`assertNever` helps TypeScript catch when the `DeliveryZone` union expands without a matching case. However, **runtime JSON values still need validation**: casting `raw as DeliveryZone` does not make HTTP inputs safe. If the app supports other zone types, put them explicitly in the contract and tests.

### 4.2. Cart owns aggregating its own data

~~~typescript
type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  unitWeightGrams: number;
}>;

class Cart {
  private readonly lines: readonly CartLine[];

  constructor(lines: readonly CartLine[]) {
    this.lines = lines.map(line => ({ ...line }));
    for (const line of this.lines) {
      if (
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitWeightGrams) ||
        line.unitWeightGrams < 0
      ) {
        throw new Error("Invalid cart line");
      }
    }
  }

  subtotalVnd(): number {
    const amount = this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    if (!Number.isSafeInteger(amount)) {
      throw new Error("Cart subtotal exceeds safe integer range");
    }
    return amount;
  }

  weightGrams(): number {
    const weight = this.lines.reduce(
      (sum, line) => sum + line.unitWeightGrams * line.quantity,
      0
    );
    if (!Number.isSafeInteger(weight)) {
      throw new Error("Cart weight exceeds safe integer range");
    }
    return weight;
  }
}
~~~

`Cart` does not know the LOCAL/REMOTE tariff. It is solely responsible for **computing two intrinsic properties of its line items**. Neither class using Cart needs to iterate `cart.lines` or know which field holds weight.

The example accepts an empty cart with zero totals; if real checkout forbids empty carts, check that in the appropriate use case/command. `Cart` uses safe VND integers for illustration; large currencies/weights or decimals require representation and rounding per the real contract.

### 4.3. Quote only computes totals, preview only renders

~~~typescript
type QuoteResult = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

class CheckoutQuote {
  quote(cart: Cart, zone: DeliveryZone): QuoteResult {
    const subtotalVnd = cart.subtotalVnd();
    const shippingFeeVnd = deliveryFeeVnd({
      zone,
      weightGrams: cart.weightGrams()
    });
    const totalVnd = subtotalVnd + shippingFeeVnd;
    if (!Number.isSafeInteger(totalVnd)) {
      throw new Error("Total exceeds safe integer range");
    }
    return { subtotalVnd, shippingFeeVnd, totalVnd };
  }
}

class DeliveryPreview {
  feeLabel(cart: Cart, zone: DeliveryZone): string {
    const feeVnd = deliveryFeeVnd({
      zone,
      weightGrams: cart.weightGrams()
    });
    const zoneLabel = zone === "LOCAL" ? "Local" : "Remote";
    return zoneLabel + ": " + feeVnd + " VND";
  }
}

const cart = new Cart([
  { sku: "P-01", unitPriceVnd: 200_000,
    quantity: 1, unitWeightGrams: 2_100 }
]);
const quote = new CheckoutQuote().quote(cart, "REMOTE");
const label = new DeliveryPreview().feeLabel(cart, "REMOTE");

// quote = { subtotalVnd: 200000,
//           shippingFeeVnd: 80000, totalVnd: 280000 }
// label = "Remote: 80000 VND"
~~~

The names `CheckoutQuote` and `DeliveryPreview` can still exist as application/presentation collaborators. They **do not need to know each other's fields or methods**. Their sole shared responsibility—**selecting the shipping fee**—is shared through a function with explicit inputs.

This is not the only valid split for every app. If `DeliveryPreview` merely displays a `QuoteResult` already produced once, it can receive `shippingFeeVnd` from the quote and avoid recalculating altogether. If both call `deliveryFeeVnd` at different times while policies can change, a **version/snapshot** is needed so an order finalizes against the exact quoted fee; see Section 8.

### 4.4. What changed and what should not change

| Aspect | Before | After |
| --- | --- | --- |
| Fee-calculation rule | Two copies in two classes | One `deliveryFeeVnd` function |
| Checkout knowing preview | Reads `preview.zone` and uses own tariff | Accepts `zone`, does not need `DeliveryPreview` |
| Preview knowing checkout | Iterates `cartQuote.lines` | Uses `Cart.weightGrams()` |
| Cart data ownership | Directly exposes line array | Cart encapsulates data and returns meaningful aggregations |
| Result for 2,100 g REMOTE cart | Fee 80,000, total 280,000 VND | Same values on valid inputs |
| Changing tariff rates | Must inspect two places | Edit one policy and its tests |
| Public API | Signatures may change | If already public, use adapter/migration instead of silent change |

The last point is crucial: these snippets are internal design illustrations. If `totalWith(preview)` or `feeFor(cart)` was already a **public SDK API**, changing signatures is a contract change. Create **temporary compatibility adapters**, migrate consumers incrementally, and remove old APIs only per deprecation plans.

## 5. Why Not Extract All Behavior into One Shared Class?

A common mistaken reaction is creating `CommonCartDeliveryManager` holding subtotal calculation, shipping fee, label formatting, inventory, addresses, notifications, and order persistence. That reduces calls between the original two classes while creating **a class with too many reasons to change**.

**Extracting shared behavior** does not mean **dumping everything into one place**. Find the smallest boundary of knowledge sharing the same owner:

- `Cart` knows the **price and weight** of its finalized line items.
- `DeliveryTariff` knows **fees by zone and weight** for a policy version.
- `CheckoutQuote` knows **how to assemble the total quote result**.
- `DeliveryPreview` knows **how to display info** to the user.
- An application service or checkout workflow knows **when to save and when to lock the fee snapshot**.

Having both `CheckoutQuote` and `DeliveryPreview` call `Cart.weightGrams()` **is not a problem**. It is a one-way dependency on a **meaningful contract** of Cart, unlike two classes walking and mutating each other's internal details.

### 5.1. A pure function or a Policy class?

For a small tariff with no versioning/runtime selection, `deliveryFeeVnd(input)` is usually enough. Promote it to `DeliveryTariff` when **real needs** require loading tariffs by tenant, effective date, carrier, or version:

~~~typescript
type DeliveryTariffVersion = Readonly<{
  id: string;
  localLightVnd: number;
  localHeavyVnd: number;
  remoteLightVnd: number;
  remoteHeavyVnd: number;
}>;

class DeliveryTariff {
  constructor(private readonly version: DeliveryTariffVersion) {}

  quote(input: DeliveryFeeInput): number {
    if (
      !Number.isSafeInteger(input.weightGrams) ||
      input.weightGrams < 0
    ) {
      throw new Error("Invalid parcel weight");
    }
    const heavy = input.weightGrams > 2_000;
    if (input.zone === "LOCAL") {
      return heavy
        ? this.version.localHeavyVnd
        : this.version.localLightVnd;
    }
    if (input.zone === "REMOTE") {
      return heavy
        ? this.version.remoteHeavyVnd
        : this.version.remoteLightVnd;
    }
    return assertNever(input.zone);
  }
}
~~~

This versioned class example only illustrates design direction, not a complete implementation: you must validate **version ID, non-negative integer fee amounts, trusted policy source, effective dates, and version-selection contracts**. Do not create this class just because "a second version might exist someday." If policies really are versioned, an instance carrying an immutable snapshot helps **preserve consistency** across a multi-step request.

### 5.2. Do not move a policy into a class that does not own it

If `Cart.shippingFee(zone)` embeds the tariff table itself, Cart starts knowing **delivery pricing policy**. If regional rates are updated by logistics independently of Cart structure, putting them into Cart creates new coupling. Conversely, `Cart.weightGrams()` belongs on Cart because it only aggregates Cart's own lines. Distinguish **policy inputs** from **the policy itself**.

## 6. Process for Identifying Shared Responsibilities Before Extract Class/Function

To avoid turning a coupling smell into the wrong abstraction, investigate through the steps below.

### Step 1 — List exact cross-access paths

Record which fields of B A reads/writes, which fields of A B reads/writes, which parts are committed public APIs, and which access internal structure. In the example, `CheckoutQuote` reads preview's `zone`; `DeliveryPreview` reads checkout's `lines`; both compute the fee themselves.

### Step 2 — Separate decisions from data operations

Ask what the **shared point** is. A single `fee(zone, weight)` formula may be shared, while subtotal calculation and label rendering are two separate responsibilities. Do not extract both just because both are called during checkout.

### Step 3 — Verify the same rule source

Check requirements and real data: must both use the same **tariff and effective time**? Does the preview screen show a provisional estimate while the invoice must keep the snapshot from finalization? If versions differ, sharing one function can still work, provided **version/snapshot** is passed explicitly instead of implicitly reading the latest rate.

### Step 4 — Pick the smallest owner

Ask: is the rule an entity invariant, a value object computation, a domain policy, or an adapter transformation? Do not pick whichever class "holds the most data" if it does not own the **reason to change**.

### Step 5 — Write tests before moving

Test the tariff table, the exact 2,000 g boundary and above 2,000 g, subtotal calculation, invalid inputs, agreement between preview and checkout, and any published external contracts. Derive fixtures from the **specification**, not merely by comparing two implementations that might share the same bug.

### Step 6 — Extract Function/Method or a small Extract Class

Extract a pure calculation `deliveryFeeVnd(zone, weight)` first; then migrate each caller to the new policy. Promote to a class/port only if versioning, DI, or a genuine swappable boundary requires it.

### Step 7 — Reduce coupling to detailed structure

Have `Cart` return aggregations `weightGrams()` and `subtotalVnd()`; stop preview from iterating `lines` directly. For large objects, provide an **intentional snapshot/DTO** rather than forcing callers to read deep chains of fields.

### Step 8 — Preserve APIs and test real flows

Migrate call sites safely; if external consumers exist, keep adapters or versioning. Run typecheck, unit/integration/consumer tests within scope, and verify side effects/ordering if any.

### Step 9 — Evaluate total cost after splitting

When changing a tariff, does a maintainer know **one clear place** to edit? Were A ↔ B cycles eliminated? Or did the new class become an `EverythingPolicy` holding unrelated duties? Keep an abstraction only if it **reduces system-wide comprehension and change cost**.

## 7. When Do Two Classes Not Actually Share a Responsibility?

A shared class helps only when the link between behaviors is a **durable business relationship**, not merely identical code today.

### 7.1. Point-redemption rules vs. promotion rules

~~~typescript
function canRedeemPoints(
  account: LoyaltyAccountFacts,
  requiredPoints: number
): boolean {
  return account.points >= requiredPoints;
}

function canUseCampaignVoucher(
  customer: CustomerFacts,
  requiredPoints: number
): boolean {
  return customer.points >= requiredPoints;
}
~~~

The snippets look identical yet may differ: **point redemption** belongs to the loyalty program; **vouchers** belong to marketing campaigns and may depend on budgets, effective dates, or customer tiers. Do not extract `CommonPointsEligibility` for both if they have **separate owners and reasons to change**.

`LoyaltyAccountFacts` and `CustomerFacts` here are illustrative snapshots; analyze real contracts before finalizing ownership.

### 7.2. Two serializers formatting dates with different contracts

`InvoiceApiV1Serializer` and `InvoiceApiV2Serializer` both handle timestamps. V1 may require `"issued_at": null`, while V2 uses `"issuedAt"` and omits the field when unissued. You can share a **pure Date-to-canonical-UTC helper** if the standard truly matches, yet do not merge both schemas into a "universal" DTO full of flags, because **contract versions differ**.

### 7.3. Price preview vs. historical transaction price

Even when both compute fees from `zone` and `weight`, **the locked-in price on an order** must not change automatically when current tariffs change. You can share the policy function **at calculation time**, yet store `tariffVersion`, `quotedShippingFeeVnd`, or an appropriate snapshot per requirements. Never replace historical records with calls back to today's policy and claim you "avoided Duplicate Code."

### 7.4. Calling the same dependency does not mean sharing a responsibility

A `BillingService` and a `ShipmentService` both call `Logger` or `Clock`. That does not create a shared business responsibility. They can use the same **technical dependency** while maintaining independent reasons to change.

## 8. Controlling Versions and Snapshots When Multiple Places Share a Policy

When a tariff is used across multiple steps, **centralizing code is necessary but insufficient** to maintain consistency if policy data can change over time.

Example:

1. At 09:00, the quote screen for REMOTE 2,100 g shows 80,000 VND under `tariff-2026-12`.
2. At 09:10, operations activates `tariff-2027-01` with REMOTE heavy = 90,000 VND.
3. At 09:11, checkout recalculates the fee using "current rates".

If the contract says quotes are provisional, the system may intentionally re-display the updated price and ask the buyer to confirm. If the contract says a quote is valid for a time window, checkout must **retain a snapshot or signed/verified quote token**. There is no single universal answer; you must define **lock-in timing semantics**.

### 8.1. Business-meaningful quote snapshot

~~~typescript
type ShippingQuoteSnapshot = Readonly<{
  zone: DeliveryZone;
  weightGrams: number;
  shippingFeeVnd: number;
  tariffVersion: string;
  quotedAtIso: string;
}>;

function createShippingQuoteSnapshot(
  input: DeliveryFeeInput,
  tariffVersion: string,
  quotedAtIso: string
): ShippingQuoteSnapshot {
  return {
    ...input,
    shippingFeeVnd: deliveryFeeVnd(input),
    tariffVersion,
    quotedAtIso
  };
}
~~~

This function is only a shape sketch: `deliveryFeeVnd` uses the example's fixed tariff, so it **does not actually select rates by `tariffVersion`**. In a multi-version system, look up a verified tariff/version object and compute from **the exact stored version**, rather than tagging a version string after computing. Snapshots must also come from trusted sources, guard against user tampering, and have clear expiration rules.

Key point: **shared responsibility does not mean shared global mutable state**. A policy class instantiated per version or a pure function accepting an explicit version is far easier to verify than a `CurrentTariffSingleton` mutated between calls.

## 9. Before/After Testing: Protecting Both Policy and Inter-Class Boundaries

The most important tests here guard **the shared rule**, **exact boundaries**, and **separate consumers**.

### 9.1. Tariff test table

| Zone | Weight | Expected fee | Meaning |
| --- | ---: | ---: | --- |
| LOCAL | 0 g | 0 VND | Fee contract for valid input at 0 |
| LOCAL | 2,000 g | 0 VND | Exact threshold still belongs to light tier |
| LOCAL | 2,001 g | 30,000 VND | Heavy tier begins |
| REMOTE | 2,000 g | 50,000 VND | Light tier in remote zone |
| REMOTE | 2,001 g | 80,000 VND | Heavy tier in remote zone |

The condition **`> 2_000`** rather than `>= 2_000` must match the spec. This is a very common boundary bug when two classes copy the same rule.

### 9.2. Vitest protecting a single source of rules

The example below assumes types/functions from Section 4 are imported from the application module:

~~~typescript
import { describe, expect, it } from "vitest";

describe("deliveryFeeVnd", () => {
  it.each([
    ["LOCAL", 0, 0],
    ["LOCAL", 2_000, 0],
    ["LOCAL", 2_001, 30_000],
    ["REMOTE", 2_000, 50_000],
    ["REMOTE", 2_001, 80_000]
  ] as const)(
    "%s, %i grams -> %i VND",
    (zone, weightGrams, expectedVnd) => {
      expect(deliveryFeeVnd({ zone, weightGrams }))
        .toBe(expectedVnd);
    }
  );

  it("rejects invalid weights", () => {
    expect(() => deliveryFeeVnd({
      zone: "LOCAL", weightGrams: -1
    })).toThrow("Invalid parcel weight");
    expect(() => deliveryFeeVnd({
      zone: "REMOTE", weightGrams: 1.5
    })).toThrow("Invalid parcel weight");
    expect(() => deliveryFeeVnd({
      zone: "REMOTE", weightGrams: Number.NaN
    })).toThrow("Invalid parcel weight");
  });
});
~~~

Expected values come from the **independently stated tariff table**, not by calling the current `CheckoutQuote` or `DeliveryPreview`. If both classes share the same formula bug, a test comparing their two outputs can still pass green.

### 9.3. Separate tests for consumers

~~~typescript
describe("CheckoutQuote and DeliveryPreview", () => {
  const cart = new Cart([
    { sku: "P-01", unitPriceVnd: 200_000,
      quantity: 1, unitWeightGrams: 2_100 }
  ]);

  it("checkout uses the right subtotal and fee in total", () => {
    expect(new CheckoutQuote().quote(cart, "REMOTE"))
      .toEqual({
        subtotalVnd: 200_000,
        shippingFeeVnd: 80_000,
        totalVnd: 280_000
      });
  });

  it("preview displays the right fee without knowing lines", () => {
    expect(new DeliveryPreview().feeLabel(cart, "REMOTE"))
      .toBe("Remote: 80000 VND");
  });

  it("Cart protects input validity", () => {
    expect(() => new Cart([
      { sku: "P-02", unitPriceVnd: -1,
        quantity: 1, unitWeightGrams: 500 }
    ])).toThrow("Invalid cart line");
  });
});
~~~

These tests guard **two distinct duties**—computing totals and rendering—while both use the same policy. Merging them into a single assertion `total - subtotal === feeLabelParsed` still fails to prove the numbers **match the specification**.

### 9.4. Compatibility tests and non-calculation consequences

| Affected contract | When to check? | Example |
| --- | --- | --- |
| **Public API/import** | When changing signatures, class names, or package exports | Consumers still calling `totalWith(preview)` |
| **JSON/DTO** | When changing display objects or quote responses | Field name `shipping_fee_vnd`, `null`, units |
| **Persistence** | When quotes are stored to lock orders | Fee and tariff version do not silently recalculate |
| **Error mapping** | When policy functions start throwing | API still maps to appropriate error codes/contracts |
| **Transactions/side effects** | When pricing runs inside a checkout workflow | Does not alter reserve, save, charge, notify order |
| **Concurrency/cache** | When tariff is a mutable singleton or shared cache | Quotes per tenant/version and snapshots do not mix |
| **Precision/rounding** | When fees/totals involve money | No loss of integer VND or altered rounding order |

Not every pure-function refactoring needs every integration test. Choose based on **the boundaries actually changing**. If fee calculation becomes a shared function yet checkout still invokes it with another tenant's data, the shared responsibility is better organized while **the system remains wrong**.

## 10. When Two Classes Hold One Invariant: Move Method or Extract Policy?

Suppose `AccountPage` and `RedemptionJob` both check `account.points` and `account.suspended`, then deduct points themselves. **Point redemption** may be an invariant belonging to the account. Here a good first step can be:

~~~typescript
class LoyaltyAccount {
  private points: number;
  private suspended: boolean;

  constructor(points: number, suspended: boolean) {
    if (!Number.isSafeInteger(points) || points < 0) {
      throw new Error("Invalid points");
    }
    this.points = points;
    this.suspended = suspended;
  }

  redeem(amount: number): number {
    if (!Number.isSafeInteger(amount) || amount <= 0) {
      throw new Error("Invalid redemption amount");
    }
    if (this.suspended || amount > this.points) {
      throw new Error("Redemption is not allowed");
    }
    this.points -= amount;
    return this.points;
  }
}
~~~

This is **Move Method/Encapsulate Field** toward the natural owner, needing no standalone `AccountRedemptionUtil` if behavior depends solely on `LoyaltyAccount`'s invariants. The application service still handles **authorization, transactions, load/save, and idempotency**. A domain method **does not solve** two requests reading/writing the balance simultaneously in the database; appropriate concurrency control like optimistic locking or conditional updates is still needed.

Conversely, if a decision simultaneously requires **ShippingTariff, CartWeight, and DeliveryZone** without being an intrinsic invariant of a single object, placing it in a **delivery pricing policy** is usually better than stuffing it into Cart or DeliveryPreview. That is the case for extracting a **shared collaborator** with a clear role.

### 10.1. Comparing where to place behavior

| Behavior kind | Typically appropriate home | What to avoid |
| --- | --- | --- |
| Rule belonging to one entity's state | Method on entity, with invariants and tests | External service setting fields, or ownerless helpers |
| Pure formula used by multiple consumers under same policy | Named policy function/module with explicit inputs | Copying formulas or building frameworks prematurely |
| Value with its own invariants | Value object `MoneyVnd`, `WeightGrams` | Primitives with mixed units, valueless wrapper objects |
| Use case coordinating multiple repositories/gateways | Application service/orchestrator | Putting transactions and I/O into entities just due to many collaborators |
| Behavioral variant needing its own dependencies | Strategy/handler with a real contract | Registries for nonexistent plugins |
| API/DB data translation | Mapper/serializer at boundary | Letting domain know JSON snake_case or SQL rows |
| Two systems with different rule versions or ownership | Keep policies separate, share only valid technical helpers | One shared abstraction forcing both systems to change when one rule changes |

## 11. Metrics Help Spot Coupling, Without Replacing Business Understanding

| Signal | Diagnostic meaning | Risk of misinterpretation |
| --- | --- | --- |
| **Bidirectional references A ↔ B** | May indicate cyclic dependency and leaked responsibilities | Event/visitor systems can have valid contract cycles |
| **External fields read or written** | One class may understand the other's structure too deeply | Serializers and projections intentionally read many fields |
| **Getter chain depth** | Increases object-graph dependence | Input data may be a stable public DTO |
| **Duplicated formula blocks** | Possible Duplicate Code with a shared rule source | Syntactic similarity does not prove shared ownership |
| **Files changing together for one requirement** | Co-change may evidence Shotgun Surgery | One large migration is insufficient proof |
| **Places mutating another entity's public fields** | May bypass invariants | ORMs/adapters have controlled special hydration paths |
| **Tests mocking an entire object graph** | Coupling makes units hard to test | Integration tests intentionally use multiple collaborators |
| **Mismatch bugs between UI/checkout/receipt** | Strong signal a policy was copied | Must rule out contracts intentionally having different versions |
| **Dependencies/imports post-refactor** | Did cycles and edit locations decrease? | Reducing imports via a global singleton can be worse |

Do not apply rules like "more than five getters requires Extract Class" or "two classes using the same math must share a module." Use metrics to pick **investigation candidates**, then verify **ownership, lifecycles, and real change requirements**.

### 11.1. Evidence stronger than counts

Hypothetical project evidence:

1. Logistics documentation defines **one tariff** for both preview and checkout.
2. Both classes contain **the same formula** by zone and weight.
3. One PR changed the REMOTE fee yet edited only one class.
4. Tests checked against the documentation show preview and checkout disagree.

That is solid evidence to extract a shared **DeliveryTariff**. Conversely, if preview is an **estimate** and checkout uses a **carrier's realtime API fee**, differing results can be intentional; forcing one formula would break business rules.

## 12. Traps When Extracting Shared Behavior

### Trap A — Extracting for identical code rather than shared responsibility

Two policies sharing a 500,000 VND threshold may change independently. Merging them into a shared helper makes one owner impact the other. Look for **specification source and reason to change**.

### Trap B — Creating `CommonUtils` or `EverythingService`

A file containing `calculateShipping`, `formatEmail`, `validateTax`, and `sendInvoice` may eliminate initial duplication yet creates **Low Cohesion/Large Class**. Place shared functions in a **module with clear business semantics**, not an ownerless `utils` folder.

### Trap C — Moving all behavior instead of just the shared part

`CheckoutQuote` and `DeliveryPreview` share **fee calculation**, not **subtotal calculation** or **UI rendering**. Creating one class doing all three can raise comprehension and change cost.

### Trap D — Extracting a class while still reading/writing each other's state

Adding `DeliveryTariff` while `CheckoutQuote` still sets `preview.selectedZone` or `DeliveryPreview` still iterates `cart.lines` preserves intimate coupling paths. Narrow **APIs and write access**, rather than merely moving a calculation into a new file.

### Trap E — Using inheritance to share implementation inappropriately

Having `CheckoutQuote` and `DeliveryPreview` inherit `BaseDeliveryPricing` just to reuse two lines of fee math creates a false *is-a* relationship. Prefer **composition or pure functions** when no true hierarchy exists.

### Trap F — Changing policy versions mid-refactoring

Changing a fee from 80,000 to 90,000 VND while moving functions makes tests unable to isolate the cause. Preserve values and conditions during refactoring; separate business changes into their own edits.

### Trap G — Dropping public APIs or ORM contracts unchecked

When `lines` or `totalWith(preview)` is used by plugins or external clients, switching constructors and methods can cause breaking changes. Provide adapters, deprecation, consumer tests, and versioning plans when boundaries are public.

### Trap H — Using a mutable singleton for a shared policy

Global `CurrentTariff.currentTenantId` or `CurrentTariff.currentZone` can be overwritten by another request across `await`. Pass **tenant, version, zone, and weight** via trusted inputs/snapshots instead of storing request state on a policy singleton.

### Trap I — Recalculating historical prices from current tariffs

Finalized orders may have to preserve paid fees. If `OrderReceipt` reuses current policy to render old invoices, historical records change whenever tariffs update. Sharing **calculation logic at finalization time** differs from sharing **a live value across history**.

### Trap J — Over-generalizing when only one rule exists

A pure function can eliminate duplication. You do not need `IDeliveryFeeStrategyFactory`, three subclasses, and a plugin registry before variants or extensibility are requested. Avoid turning **Inappropriate Intimacy** into **Speculative Generality**.

## 13. Relation to Other Code Smells in the Module

| Smell | Can appear alongside Inappropriate Intimacy | Must verify independently |
| --- | --- | --- |
| **Feature Envy** | A reads many fields of B to execute behavior belonging to B | Does the behavior truly belong to B's invariants or an external policy? |
| **Duplicate Code** | A and B copy the same tariff or condition | Do they share source-of-truth, version, and reason to change? |
| **Shotgun Surgery** | Changing one rule forces editing many classes using that rule | Is there history of missed syncs or mandatory multi-site edits? |
| **Long Method** | A function computes, renders, saves, emails, and reads many objects | Can pure logic and side effects be split by intent? |
| **Large Class** | One class absorbs data and rules of other classes | Are there multiple responsibilities and independent owners? |
| **Data Class** | An object exposes fields for other classes to manipulate | Is it a domain entity needing invariants or a pure DTO? |
| **Middle Man** | After splitting, a wrapper merely forwards calls to policy | Does the wrapper still guard public APIs/authorization/boundaries? |
| **Speculative Generality** | Building a framework for abstract possibilities not yet present | Are there real consumers, variants, and requirements? |
| **Global Data** | Classes share mutable singletons to avoid passing parameters | Is there cross-request/tenant bleed or wrong cache scope? |
| **Primitive Obsession** | Mixing `weightGrams` with kilograms or `feeVnd` with other units | Would value objects protect units and precision? |

A system can exhibit multiple smells simultaneously, yet **each conclusion needs its own evidence**. For instance, two cyclically dependent classes do not prove Duplicate Code; two classes sharing a formula do not prove shared responsibility.

## 14. Scenario Exercises: Extract or Keep Separate?

For each scenario, answer: **(1)** what is being shared or deeply depended upon, **(2)** who truly owns the responsibility, **(3)** how to split it, **(4)** which contract tests are needed?

### Scenario A — Two screens using the same tariff

The quote screen and checkout screen both calculate shipping fees using the same `zone × weight` table. When rates change, both must update in the same effective period.

**Hint:** There are grounds to share a **DeliveryTariff policy**. Use a pure function/policy instance taking full inputs, while each screen keeps owning presentation. Test all zones/thresholds and boundary values; clarify price snapshots if time elapses between the two screens.

### Scenario B — Marketing and finance checking a threshold

`MarketingCampaign` gives free shipping from 500,000 VND; `FinanceApproval` requires transaction approval from the same 500,000 VND. Both teams can adjust thresholds independently.

**Hint:** Keep **two separate policies**. Share money types or technical validation if justified, never a shared `CommonAmountThreshold` forcing both businesses to change together.

### Scenario C — Multiple services deducting points from one account

Promotion and redemption services both read `account.points` and assign the new balance, occasionally forgetting `suspended`.

**Hint:** If point deduction is an account invariant, use **Move Method/Encapsulate Field** into Account (or the owning domain service). Test invalid states, lost updates, and other execution paths; an independent Extract Class is not necessarily required.

### Scenario D — Two API versions serializing dates

API V1 outputs `issued_at` always present as `null` when missing; API V2 outputs `issuedAt` and may omit the field. Both must use canonical UTC timezone.

**Hint:** You can share a **Date → canonical UTC conversion function**, while keeping **V1/V2 serializers** separate due to differing contracts. Test each shape, null/missing cases, and timezones; avoid a "unified" DTO masking semantics.

### Scenario E — Cart and DeliveryPreview know each other's fields

`Cart` accesses `preview.selectedZone` and `DeliveryPreview` iterates `cart.lines` to select fees. Both contain copies of the tariff formula.

**Hint:** Extract the shared fee policy, let Cart expose `weightGrams()`, and pass `zone` as input. Afterward, neither class reads the other's internal fields. Test fee/total/label and compatibility if the API is used externally.

### Scenario F — Two classes calling PaymentGateway

`CheckoutService` calls `gateway.charge()`; `RefundService` calls `gateway.refund()`. Each service has its own transactions, permissions, and idempotency.

**Hint:** Using the **same infrastructure dependency** does not mean sharing business responsibility. Do not merge charge/refund into one God Service just to "share gateway." A shared port can be used if the gateway contract truly covers both operations.

### Scenario G — Preview estimates fees, payment fetches carrier prices

Preview uses a local table for estimates; at order placement, the carrier recalculates by zone, volumetric weight, and serviceability.

**Hint:** There is no evidence both flows share the **same pricing policy**. You may share `DeliveryFacts` types and unit conventions while keeping adapters/logic separate; the UI must clearly distinguish **estimate vs. final price**. Do not force both numbers to always match.

### Scenario H — Two classes co-owning a complex transaction

`InventoryReservation` calls `Order.save()` and `Order` calls `InventoryReservation.release()`; operations have rollbacks, retries, and infrastructure errors.

**Hint:** Signs of **bidirectional coupling** and mixed transaction orchestration. Consider an **application workflow/orchestrator** owning sequencing, letting each aggregate guard its own invariants. Do not put cross-entity I/O directly inside an entity just because it reads the other's data.

### Scenario I — Address formatter and Customer entity

`ShippingLabelFormatter` reads name, city, and postal code from Customer to print labels per carrier contract. Some fields dig through `customer.profile.address`.

**Hint:** There is coupling to deep structure, yet **label formatting** likely belongs to an adapter rather than Customer. Use a recipient snapshot/value object or purposeful Hide Delegate; do not Move Method the whole formatter into Customer.

### Scenario J — Two classes share one helper yet still mutate each other

The team created `deliveryFeeVnd()`, yet `CheckoutQuote` still mutates `deliveryPreview.zone` and `DeliveryPreview` still mutates `checkoutQuote.lines` to simulate weights.

**Hint:** Only **Duplicate Code** was addressed, leaving **Inappropriate Intimacy** unresolved. Remove write paths into internal state, use owner-controlled inputs/snapshots, and test that callers cannot interfere with each other.

## 15. Safe Refactoring Process in Real Projects

A process that can be reviewed, verified, and rolled back:

1. **Isolate the two classes and business flow.** Record where A reads/writes B and B reads/writes A; identify callers, public APIs, stored data, and related dependencies.
2. **Separate parts sharing the same rule source.** Check specs, owners, policy versions, and change history, not just code diffs.
3. **Write out the contract first.** For shipping fees: regions, weight, thresholds, units, rounding, snapshots, errors, and invalid input cases.
4. **Capture current behavior and test against specs.** Unit tests for the tariff, contract tests for preview/checkout, integration tests for stored data if any.
5. **Extract the smallest shared piece.** Usually try a pure function or value object first; use a policy/Strategy class only if responsibilities, versions, or dependencies genuinely demand it.
6. **Update inputs/outputs of old classes.** Let Cart own subtotal/weight, CheckoutQuote own total, DeliveryPreview own labels; stop them from editing each other's internals.
7. **Migrate callers incrementally.** Keep compatibility adapters for public contracts, follow deprecation/semver if needed; check dynamic imports or external plugins.
8. **Protect lifecycles and concurrency.** Never put mutable request/tenant context on a shared singleton; use immutable policy snapshots or explicit inputs.
9. **Run relevant test/typecheck/build/integration suites.** Observe UI fees, DB-saved finalized fees, errors, rounding, and side-effect ordering; check legacy data.
10. **Re-evaluate total cost.** Does the rule now have one owner? Have dependency cycles decreased? Did any over-generalized class or unwanted coupling appear?

Extracting shared behavior is a **design decision**, not a reason to change pricing or rounding policies. If two old implementations already disagreed, **do not arbitrarily pick one formula** and call it "behavior-preserving": verify the source of truth with the owner, classify the bug, and plan migration if needed.

### 15.1. Evidence template for code reviews

~~~text
Locations:
- CheckoutQuote.totalWith(DeliveryPreview)
- DeliveryPreview.feeFor(CheckoutQuote)

Observations:
- Both classes access each other's internal details.
- Both places compute fees from zone + weight.
- The 2000g threshold and tariff are duplicated.

Hypothesis:
- This is the same delivery policy; duplication and coupling
  make preview/checkout prone to drift when policy changes.

To verify:
- Do both flows use the same tariff version?
- Is there a provisional quote vs. final transaction price distinction?
- Do public consumers/serializers depend on old signatures?

Plan:
- Extract deliveryFeeVnd({ zone, weightGrams }) as the shared fee source.
- Have Cart provide subtotalVnd() and weightGrams().
- Prevent CheckoutQuote and DeliveryPreview from reading each other's internals.

Verification:
- Test LOCAL/REMOTE, at and above the 2000g threshold.
- Test totals, labels, input errors, API/persistence contracts.
- Protect locked-in price snapshots when policy version changes.

Conclude only when:
- Owner confirms shared rule source;
- Cross-access paths are gone;
- No wrong generalization or unintended contract changes arose.
~~~

## 16. End-of-Lesson Checklist

- [ ] Have I located **where A knows too much about B and B knows too much about A**?
- [ ] Are the accessed fields/methods **internal details** or intentional public contracts?
- [ ] Do both classes truly share **one policy, one specification source, and one reason to change**?
- [ ] Have the **owner, version, and effective timing** of the shared behavior been confirmed?
- [ ] If two formulas look alike, could they belong to **two independent rules**?
- [ ] What is the **smallest shared unit** to extract: calculation, value object, domain policy, or entity invariant?
- [ ] Do the **distinct parts**—subtotal, rendering, transactions, persistence—remain on the right owners?
- [ ] Can **pure functions and explicit inputs** replace unnecessary base classes/factories/registries?
- [ ] After extraction, have the classes stopped **reading or mutating each other's mutable internals**?
- [ ] Are **boundary values, input types, rounding, outputs, and error semantics** tested against the spec?
- [ ] Do UI, checkout, receipts, and historical records need the **same price snapshot/version** or distinct contracts?
- [ ] Do public APIs/DTOs/ORMs/plugins rely on legacy signatures or fields needing adapters/versioning?
- [ ] Did sharing a policy accidentally create **global mutable state across requests/tenants**?
- [ ] Did refactoring reduce **Duplicate Code/Shotgun Surgery/Feature Envy** without introducing **Large Class/Speculative Generality**?
- [ ] Is the conclusion backed by **change history, specs, and tests**, rather than getter counts, line counts, or class shapes?

**Key takeaway:** Inappropriate Intimacy arises when multiple classes depend deeply on each other's details, blurring boundaries and reasons to change. **Extracting shared behavior** is a good solution when classes genuinely need **the same rule with a clear owner**; in that case, extract the smallest shared piece, let each class consume it through a meaningful contract, and keep separate responsibilities intact. When similarities are only syntactic, differ in policy version, or have different owners, merging code creates the wrong coupling. Use context, tests, and change evidence to determine **what should be shared and what must remain independent**, then refactor along true boundaries rather than chasing fewer classes or method calls.
