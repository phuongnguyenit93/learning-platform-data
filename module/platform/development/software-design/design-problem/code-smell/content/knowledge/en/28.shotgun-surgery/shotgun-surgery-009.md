# Avoiding Creating a Central Hub Containing All Behavior Just to Reduce Files Edited

A shipping-policy change forces the team to modify checkout, order confirmation, customer support, and reporting. To avoid editing many places next time, an engineer creates `CommerceRulesHub` and moves **discounts, shipping fees, taxes, cancellation eligibility, inventory checks, and notification copy** into that single class. From then on, many callers invoke one central object.

The number of edited files may drop during the first couple of changes, yet the new class must change whenever **any** policy changes. It pulls in dependencies from marketing, logistics, finance, inventory, and communications; its tests must stub many kinds of data and collaborators; different teams block one another waiting to edit the same spot. Shotgun Surgery may look less visible at callers, yet we built a **God Service / God Class** suffering from *Divergent Change*, higher coupling, and greater maintenance risk.

This is the topic **"Avoiding Creating a Central Hub Containing All Behavior Just to Reduce Files Edited"**, in the **Shotgun Surgery** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*, verify with context, tests, and metrics, and choose suitable refactorings instead of making mechanical edits.

**Learning objectives:** distinguish centralizing one owned rule from dumping every rule into one place; recognize God Services and *Divergent Change*; separate **domain policy**, **application orchestration**, **adapters**, and **configuration**; design dependencies by capability; and verify that changing one policy does not force unrelated domains to change together.

## 1. Why can "one place to edit everything" be a trap?

When encountering Shotgun Surgery, a common reflex is **merging scattered logic into a single class**. That helps only when those fragments genuinely express **the same decision, the same reason to change, and the same owner**.

For example, places deciding one free-shipping threshold should share one **ShippingFeePolicy**. That does not mean:

- Taxes must also move into `ShippingFeePolicy`.
- Order-cancellation conditions belong in the same class.
- Email-sending adapters should be created inside a central service that knows email APIs.
- Stock checks and inventory reservations should become methods on an object holding every rule.

**One shared access point does not equal one shared responsibility.** If the central class changes for many independent reasons, it merely hides dispersion by funneling every change into one file.

### Distinguishing two change patterns

| Pattern | Symptom | Primary risk |
| --- | --- | --- |
| **Shotgun Surgery** | Changing one rule forces editing many scattered places. | Omissions, inconsistency, hard to verify completeness. |
| **Divergent Change** | One class/module is frequently edited for many unrelated reasons. | Mixed responsibilities, coupling, merge conflicts. |
| **God Service / God Class** | One place accumulates too many decisions and dependencies. | Every domain depends on it, testing is hard, changes collide. |

All three problems can chain together: scattered rules lead to stuffing into a hub; the hub grows; then every minor change edits one central class, forcing multiple teams to depend on it.

## 2. A multi-file change is not automatically Shotgun Surgery

Before refactoring, classify **why each file needs to change**.

For instance, changing a tax rate may legitimately require updating:

- The tax-policy module to compute the new amount.
- Persistence to store the applied policy version.
- API schemas to expose tax details.
- UI to display the tax line.
- Tests to verify boundaries and historical records.

These layers fulfill **distinct responsibilities** within a contract/behavior change. Do not force them into one class merely to make a PR touch fewer files.

Conversely, if checkout, support, and batch workers **all independently decide the same free-shipping condition**, those are decision sites duplicating an owner. Centralize the decision in `ShippingFeePolicy` and let callers consume its outcome.

### Question table

| Question | If the answer is "yes" | How to reason |
| --- | --- | --- |
| Do multiple places execute the same rule themselves? | Duplicated formula or decision. | Find one appropriate policy owner. |
| Do similar snippets change for different reasons? | E.g., two domains with separate contracts. | Do not merge solely on syntactic similarity. |
| Must one class change when tax, shipping, campaigns, and inventory change? | Multiple reasons to change converge. | Likely God Service / Divergent Change. |
| Must multiple files change due to a cross-layer contract? | API, DB, serializer, and consumers have distinct roles. | Potentially legitimate change; keep boundaries. |
| Must every caller know another module's structure? | Internal knowledge is leaking. | Expose meaningful APIs on the right owner. |
| Does an application service call multiple policies? | It may be orchestrating one use case. | Judge cohesion and reasons to change, not dependency count alone. |

## 3. Running case: a marketplace with multiple independent policies

Suppose a marketplace has an order-confirmation use case. Illustrative active rules:

1. `gold` customers receive **5%** off merchandise subtotal; `standard` customers receive no discount.
2. After discount, orders of **600,000 VND** or more get free shipping.
3. Below the threshold, `city` shipping costs **25,000 VND**, `remote` costs **45,000 VND**.
4. Illustrative tax is **8%** on discounted merchandise plus shipping, rounded down to whole VND.
5. Only orders with sufficient stock may be confirmed; inventory exposes a separate API to reserve.
6. Free cancellation depends on **the terms attached to the order at purchase time**, not by default the current policy.
7. Sending a confirmation notification is a side effect after the order persists successfully under the assumed workflow.

These numbers are **illustrative contracts**, not tax advice or real carrier rate tables. The purpose is analyzing change boundaries.

### 3.1. Distinct reasons to change

| Rule | Likely changed because | Reasonable owner |
| --- | --- | --- |
| Tier-based discount | Marketing changes promotions/membership tiers. | Discount policy |
| Shipping fee by zone/threshold | Logistics updates rate tables or free thresholds. | Shipping policy |
| Tax | Tax policies or taxable scope change. | Tax policy |
| Stock check and reservation | Inventory changes reservation workflows. | Inventory service/port |
| Cancellation terms | Terms of sale and purchase timing change. | Cancellation policy/terms |
| Notification delivery | Provider, templates, or channels change. | Notification adapter/renderer |
| Order-confirmation sequence | Use-case flow and transaction boundaries change. | Application service |

These owners do not have to be seven separate classes. They can be **pure module functions**, aggregate methods, domain services, or adapters depending on the architecture. What matters is **reason to change and decision authority**.

## 4. Suspicious design: CommerceRulesHub holding everything

### 4.1. One central class receiving every dependency

```ts
type CustomerTier = "standard" | "gold";
type DeliveryZone = "city" | "remote";

type OrderDraft = Readonly<{
  id: string;
  customerTier: CustomerTier;
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

type InventoryPort = {
  reserve(orderId: string): Promise<void>;
};

type PaymentPort = {
  charge(orderId: string, amountVnd: number): Promise<string>;
};

type NotificationPort = {
  sendOrderConfirmed(orderId: string): Promise<void>;
};

type TaxPort = {
  currentRate(): Promise<number>;
};

type CampaignPort = {
  activeDiscountPercent(tier: CustomerTier): Promise<number>;
};

type ShippingConfigPort = {
  currentThresholdVnd(): Promise<number>;
  feeFor(zone: DeliveryZone): Promise<number>;
};

class CommerceRulesHub {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly notifications: NotificationPort,
    private readonly tax: TaxPort,
    private readonly campaigns: CampaignPort,
    private readonly shipping: ShippingConfigPort
  ) {}

  async discountVnd(order: OrderDraft): Promise<number> {
    const percent = await this.campaigns.activeDiscountPercent(
      order.customerTier
    );
    return Math.floor(order.subtotalVnd * percent / 100);
  }

  async shippingFeeVnd(
    order: OrderDraft,
    discountVnd: number
  ): Promise<number> {
    const threshold = await this.shipping.currentThresholdVnd();
    if (order.subtotalVnd - discountVnd >= threshold) return 0;
    return this.shipping.feeFor(order.zone);
  }

  async taxVnd(
    order: OrderDraft,
    discountVnd: number,
    shippingFeeVnd: number
  ): Promise<number> {
    const rate = await this.tax.currentRate();
    return Math.floor(
      (order.subtotalVnd - discountVnd + shippingFeeVnd) * rate
    );
  }

  async reserveStock(order: OrderDraft): Promise<void> {
    await this.inventory.reserve(order.id);
  }

  async chargeOrder(order: OrderDraft, amountVnd: number): Promise<string> {
    return this.payments.charge(order.id, amountVnd);
  }

  async notifyConfirmed(order: OrderDraft): Promise<void> {
    await this.notifications.sendOrderConfirmed(order.id);
  }
}
```

This snippet is **a suspicious hub**, not a pattern to copy. It calculates discounts, shipping, and taxes while also invoking inventory/payment/notification. Each group of changes can require editing the class, its tests, and its constructor. Worse, some dependencies serve only a single method, forcing the object to carry unrelated systems.

### 4.2. A use case calling the hub for every decision

```ts
async function confirmWithHub(
  order: OrderDraft,
  rules: CommerceRulesHub
): Promise<void> {
  const discount = await rules.discountVnd(order);
  const shipping = await rules.shippingFeeVnd(order, discount);
  const tax = await rules.taxVnd(order, discount, shipping);
  const total = order.subtotalVnd - discount + shipping + tax;

  await rules.reserveStock(order);
  await rules.chargeOrder(order, total);
  await rules.notifyConfirmed(order);
}
```

This use case calls a single object, yet **that does not mean dependencies are well-designed**. All business operations and I/O sit behind one surface. When taxes change, the hub class and its tests must understand taxes; when notifications change, the same class must understand notifications. That is **Divergent Change**.

### 4.3. Why can fewer edited files still raise risk?

- Marketing, finance, and logistics teams edit the same class.
- A shipping change can conflict with a tax change under review.
- Hub tests must mock six collaborators even when testing only discount math.
- Adding a new rule easily adds another method and dependency, bloating the class.
- Callers may tap the hub for unrelated operations simply because it is already injected.
- Orchestration bugs mix with pure calculation bugs, making root causes harder to isolate.

**Reducing edited file counts is not an independent goal.** The goal is reducing **places co-owning one decision** while giving each responsibility clean boundaries for testing and change.

## 5. Do not replace a God Service with one interface per line

Another overreaction is creating:

```ts
interface DiscountCalculator {
  calculate(input: DiscountInput): number;
}

interface ShippingFeeCalculator {
  calculate(input: ShippingInput): number;
}

interface TaxCalculator {
  calculate(input: TaxInput): number;
}

interface GoldCustomerDiscountCalculator {
  calculate(input: DiscountInput): number;
}

interface StandardCustomerDiscountCalculator {
  calculate(input: DiscountInput): number;
}
```

This can be excessive abstraction when there are no independent consumers, implementations, or real substitution boundaries. **Interfaces do not create cohesion by themselves.** A pure function in the discount module can suffice; an interface helps when callers swap implementations, isolate infrastructure, or invert dependencies.

### Three questions before introducing an abstraction

1. **Who uses the contract?** Do callers need to depend on this capability independently?
2. **What varies?** Are there genuinely distinct providers, policies, tenants, or implementations?
3. **Who owns the contract?** Does it belong to domain, application, or infrastructure?

Without clear answers, start with **clearly named modules and functions**. Add interfaces only when they improve dependency direction or implementation substitutability.

## 6. Refactoring by owner: pure policies and application orchestration

The post-refactor design separates decisions with different reasons to change. **Policies do not have to be classes**; in this example, calculation rules are pure functions so inputs and outputs stay crystal clear.

### 6.1. Input and result types

```ts
export type CustomerTier = "standard" | "gold";
export type DeliveryZone = "city" | "remote";

export type OrderDraft = Readonly<{
  id: string;
  customerTier: CustomerTier;
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

export type PriceBreakdown = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;
```

### 6.2. Discount policy owns only discounts

```ts
export type DiscountPolicy = Readonly<{
  version: string;
  goldPercent: number;
  standardPercent: number;
}>;

export const DEFAULT_DISCOUNT_POLICY: DiscountPolicy = {
  version: "discount-v1",
  goldPercent: 5,
  standardPercent: 0,
};

export function calculateDiscountVnd(
  order: OrderDraft,
  policy: DiscountPolicy
): number {
  const percent = order.customerTier === "gold"
    ? policy.goldPercent
    : policy.standardPercent;
  return Math.floor(order.subtotalVnd * percent / 100);
}
```

### 6.3. Shipping policy owns only shipping fees

```ts
export type ShippingPolicy = Readonly<{
  version: string;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

export const DEFAULT_SHIPPING_POLICY: ShippingPolicy = {
  version: "shipping-v1",
  freeThresholdVnd: 600_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export function calculateShippingFeeVnd(
  amountAfterDiscountVnd: number,
  zone: DeliveryZone,
  policy: ShippingPolicy
): number {
  if (amountAfterDiscountVnd >= policy.freeThresholdVnd) return 0;
  return zone === "city" ? policy.cityFeeVnd : policy.remoteFeeVnd;
}
```

### 6.4. Tax policy owns only tax math

```ts
export type TaxPolicy = Readonly<{
  version: string;
  rate: number;
}>;

export const DEFAULT_TAX_POLICY: TaxPolicy = {
  version: "tax-v1",
  rate: 0.08,
};

export function calculateTaxVnd(
  taxableAmountVnd: number,
  policy: TaxPolicy
): number {
  return Math.floor(taxableAmountVnd * policy.rate);
}
```

These policies take **snapshot inputs** and return results without network calls or state mutation. In multi-merchant or multi-country systems, version/config selection happens at the application boundary or a policy provider. Never store per-request choices in a global mutable variable.

### 6.5. Inventory, payment, and notification are ports for side effects

```ts
export interface InventoryPort {
  reserve(orderId: string): Promise<void>;
}

export interface PaymentPort {
  charge(orderId: string, amountVnd: number): Promise<string>;
}

export interface NotificationPort {
  sendOrderConfirmed(orderId: string): Promise<void>;
}

export interface OrderRepository {
  save(order: ConfirmedOrder): Promise<void>;
}

export type ConfirmedOrder = Readonly<{
  id: string;
  price: PriceBreakdown;
  discountPolicyVersion: string;
  shippingPolicyVersion: string;
  taxPolicyVersion: string;
  paymentId: string;
}>;
```

These ports represent **capabilities required by the use case**, not a base class forcing every adapter to implement everything. Concrete adapters implement ports; domain policies remain ignorant of SDKs or databases.

### 6.6. Application service orchestrates without owning every rule

```ts
export type ConfirmOrderDependencies = Readonly<{
  inventory: InventoryPort;
  payments: PaymentPort;
  notifications: NotificationPort;
  orders: OrderRepository;
  discountPolicy: DiscountPolicy;
  shippingPolicy: ShippingPolicy;
  taxPolicy: TaxPolicy;
}>;

export async function confirmOrder(
  draft: OrderDraft,
  deps: ConfirmOrderDependencies
): Promise<ConfirmedOrder> {
  const discountVnd = calculateDiscountVnd(
    draft, deps.discountPolicy
  );
  const amountAfterDiscountVnd = draft.subtotalVnd - discountVnd;
  const shippingFeeVnd = calculateShippingFeeVnd(
    amountAfterDiscountVnd,
    draft.zone,
    deps.shippingPolicy
  );
  const taxableAmountVnd = amountAfterDiscountVnd + shippingFeeVnd;
  const taxVnd = calculateTaxVnd(taxableAmountVnd, deps.taxPolicy);
  const totalVnd = taxableAmountVnd + taxVnd;

  await deps.inventory.reserve(draft.id);
  const paymentId = await deps.payments.charge(draft.id, totalVnd);

  const confirmed: ConfirmedOrder = {
    id: draft.id,
    price: {
      subtotalVnd: draft.subtotalVnd,
      discountVnd,
      shippingFeeVnd,
      taxVnd,
      totalVnd,
    },
    discountPolicyVersion: deps.discountPolicy.version,
    shippingPolicyVersion: deps.shippingPolicy.version,
    taxPolicyVersion: deps.taxPolicy.version,
    paymentId,
  };

  await deps.orders.save(confirmed);
  await deps.notifications.sendOrderConfirmed(draft.id);
  return confirmed;
}
```

This is an **application use case** with an explicit sequence: compute breakdown, reserve, charge, save, notify. It depends on several capabilities, yet **contains no discount/shipping/tax formulas**. Having seven dependencies does not automatically make it a God Service; check whether it has **one primary reason to change—orchestrating order confirmation—** or is accumulating unrelated workflows.

Nor does the example claim **distributed-transaction safety**. If payment succeeds and save fails, or notify fails after save, real systems need idempotency, outbox, compensation, and retries. This lesson focuses on policy ownership, not replacing transaction design.

## 7. Using a Composition Root to wire policies without turning it into a God Service

An application builds its dependency graph in one configuration point. That is the **composition root**:

```ts
const confirmationDependencies: ConfirmOrderDependencies = {
  inventory: inventoryAdapter,
  payments: paymentAdapter,
  notifications: notificationAdapter,
  orders: orderRepository,
  discountPolicy: DEFAULT_DISCOUNT_POLICY,
  shippingPolicy: DEFAULT_SHIPPING_POLICY,
  taxPolicy: DEFAULT_TAX_POLICY,
};

const confirmed = await confirmOrder(
  orderDraft,
  confirmationDependencies
);
```

`inventoryAdapter`, `paymentAdapter`, `notificationAdapter`, and `orderRepository` are **placeholders for configured application implementations**, not variables declared in the previous snippet. The goal is illustrating where objects are wired together.

A composition root may import many modules because it **wires dependencies**. It must not become the place computing discounts, deciding free shipping, tracking order states, or implementing retries. **Wiring does not mean owning behavior.**

### Distinguishing three centralization points

| Type | What may be centralized? | What to avoid |
| --- | --- | --- |
| **Composition root** | Configuration, choosing implementations, wiring dependencies. | Embedding business policies into wiring. |
| **Application service** | One use case and interaction sequence. | Stuffing multiple use cases/reasons to change into one service. |
| **Domain policy/module** | One decision or cohesive group of rules sharing an owner. | Turning into a catch-all for every product rule. |

## 8. When one rule changes, who changes after the refactor?

Apply the same changes from the marketplace case:

| Change | Module needing edits | Modules usually untouched |
| --- | --- | --- |
| Gold discount 5% → 7% | Discount policy and its tests | Shipping policy, tax policy, notification adapter |
| Free-shipping threshold 600,000 → 650,000 VND | Shipping policy and its tests | Discount policy, tax policy, email transport |
| Tax 8% → new rate per contract | Tax policy and tests; schema/version if required | Discount policy, shipping policy |
| Change payment provider API | Payment adapter and integration tests | Domain pricing policies |
| Reorder reserve/charge in use case | Application service and integration tests | Discount/shipping/tax formulas if unchanged |
| Change email template | Notification renderer/adapter | Domain policies |
| Change cancellation terms at purchase | Cancellation policy and related use case | Checkout tax/shipping if independent |

A change may touch multiple files **inside one cohesive module**: source, tests, docs, and config. That is not a problem. What we want to reduce is **a single decision being re-implemented by multiple modules**.

### Post-refactor change map

```mermaid
flowchart TD
    A["Change: shipping threshold"] --> B["ShippingPolicy"]
    B --> C["ShippingPolicy tests"]
    B --> D["Quote / Confirm use cases consume result"]
    D --> E["ConfirmedOrder stores snapshot"]
    E --> F["Receipt / Support / Report read snapshot"]
    G["Change: tax rule"] --> H["TaxPolicy + tests"]
    H --> D
    I["Change: email provider"] --> J["Notification adapter"]
    J --> D
```

**Callers still change if the output contract changes**, yet never rewrite rules themselves. Dependencies point toward contracts while each policy owner executes its rule.

## 9. When does an orchestrating service start turning into a God Service?

Application services are allowed to coordinate multiple collaborators. Be suspicious when:

- One class holds methods like `confirmOrder`, `cancelOrder`, `refundOrder`, `reconcilePayment`, `exportReport`, `notifyCustomer` — each a separate use case with its own reason to change.
- Its constructor takes dependencies for nearly every domain and infrastructure component in the app.
- Editing one workflow routinely forces editing unrelated methods in the same class.
- Tests must instantiate every collaborator even when exercising a single behavior.
- The class mixes pure policies, domain validation, DTO mapping, SQL, HTTP, and retries.
- Other modules call internal helpers on the service simply because it became "the most convenient place."

### Do not judge by dependency count alone

An order-confirmation use case may genuinely require many dependencies. If it serves **one goal** and every dependency supports the confirmation sequence, multiple dependencies are not automatically a smell.

Conversely, a class with only three dependencies can still be a God Service if it owns unrelated behaviors. Evaluate using **reasons to change, cohesion, fan-in/fan-out, edit history, and test setup**.

### When to split use cases

```ts
// Instead of one service holding multiple independent business methods:
class CommerceApplicationService {
  confirmOrder() { /* ... */ }
  cancelOrder() { /* ... */ }
  refundOrder() { /* ... */ }
  exportSettlementReport() { /* ... */ }
}
```

Split into `ConfirmOrder`, `CancelOrder`, `RefundOrder`, and `ExportSettlementReport` if they have distinct dependencies, lifecycles, and reasons to change. That is **Extract Class / Split Application Service**, not a dogma of one class per method. Behaviors belonging to one workflow can stay in one use case.

## 10. Avoiding over-fragmenting policies

If every tiny calculation gets its own class and interface, you risk creating **a new kind of Shotgun Surgery**: adding one input field forces editing multiple interfaces, DTOs, factories, DI registrations, and mocks even though all belong to one decision.

### Group by cohesion, not line count

For instance, a discount policy can sensibly keep together:

- Customer tier.
- Minimum cart threshold.
- Discount cap.
- Rounding rule.

If all of them belong to **the same discount program** and change together, they can live in one `DiscountPolicy` module. There is no need for separate `TierChecker`, `MinimumCartChecker`, `DiscountCapChecker`, and `RoundingService` without independent owners/consumers.

Conversely, tier discounts and shipping fees have **different policies, teams, and lifecycles**. Do not merge them into one `CommercePolicy` simply because both return monetary amounts.

### A qualitative litmus test

Try completing this sentence:

> "This module changes when ______ changes."

If you must list "campaigns, taxes, carriers, warehouse state, email layout, cancellation deadlines, and report schemas," the module likely has too many reasons to change.

If the answer is "discount rules by customer tier, cart minimum, and cap," those rules likely have healthy cohesion.

## 11. Tactics for consolidating rules properly

### 11.1. Extract Function/Module for pure policies

When a rule strictly reads inputs and returns an output, start with a clearly named pure function. This minimizes coupling and enables fast tests without booting the whole system.

### 11.2. Strategy/Policy when real variants exist

If multiple tenants, countries, or versions genuinely require distinct algorithms, use a small contract and named implementations. Select the strategy at the boundary by tenant/region/version. Avoid building dynamic registries when only one variant exists and no extension requirement is confirmed.

### 11.3. Versioned snapshots when historical data must stay intact

For finalized prices, persist **the outcome values and policy version**. Never recalculate from current config when reprinting old invoices. Snapshots need clear semantics: which facts are stored, when locked, reconstructability, and auditability.

### 11.4. Domain events or confirmed outcomes for consumers

A consumer needing only confirmed order details can receive an event/result containing **finalized fees**. It needs neither policy access nor recalculation. Still, manage event schemas/versions and replayability; avoid turning events into dumping grounds for every field.

### 11.5. Adapters at boundaries

Payment, notification, database, and inventory each get their own ports/adapters. Adapters translate protocols and errors; policies remain ignorant of SDKs. Never build one mega-adapter knowing every provider if they have distinct lifecycles and contracts.

## 12. Verifying with tests and metrics

Do not check only whether file count dropped. Measure **decision concentration** and **dependency spread**.

| Evidence | How to gather | How to interpret |
| --- | --- | --- |
| Decision sites computing the same rule | Search literals, conditions, function names, and read call sites. | Many sites sharing one owner signal a need to centralize. |
| Change coupling | Inspect commit history and files edited together when one policy changes. | Must inspect reasons to change; co-change alone does not prove a smell. |
| Fan-in of policy module | Find consumers depending on the contract. | High fan-in can be healthy if the contract is small and stable. |
| Fan-out of God Service | Count dependencies and domains the class knows. | Broad fan-out paired with multiple reasons to change is suspicious. |
| Cohesion by reason to change | Group methods/fields by owner and consumer. | One class with multiple independent groups may need splitting. |
| Test setup size | See how many collaborators a unit test must mock. | Heavy setup can reflect coupling; not an absolute metric. |
| Cross-flow defect leakage | Track bugs caused by modules running different rules/versions. | Real-world impact evidence of dispersed policies. |
| Blast radius of changes | Count modules that must understand policy internals. | Callers needing only contracts/results exhibit lower coupling. |

### Illustrative Git commands

Run these inside an appropriate repository; paths are placeholders, not results executed on this module:

```bash
# Find commits changing occurrences of a threshold.
git log -S'600_000' -p -- path/to/commerce

# Find patches editing policy-related lines.
git log -G'freeThreshold|shippingFee|discountPercent' -p -- path/to/commerce

# View files changed together in one commit.
git show --name-only --format=fuller <commit-id>

# Find callers of a known policy function.
rg 'calculateShippingFeeVnd' path/to/src

# Locate central hub classes accumulating responsibilities.
rg 'class CommerceRulesHub|class .*RulesService' path/to/src
```

`git log -S` detects changes in occurrence count of a string; `-G` finds changed lines matching a regex. Static search can miss rules stored in DBs, expressions, or renamed symbols. **Inspect history and callers**, rather than relying on grep alone.

## 13. Tests must verify both boundaries and outcomes

### 13.1. Unit tests for each policy

```ts
import { expect, it } from "vitest";
import {
  calculateDiscountVnd,
  calculateShippingFeeVnd,
  calculateTaxVnd,
  DEFAULT_DISCOUNT_POLICY,
  DEFAULT_SHIPPING_POLICY,
  DEFAULT_TAX_POLICY,
} from "./commerce-policies";

const goldOrder: OrderDraft = {
  id: "ORD-01",
  customerTier: "gold",
  zone: "remote",
  subtotalVnd: 700_000,
};

it("discount policy computes tier discount only", () => {
  expect(calculateDiscountVnd(
    goldOrder, DEFAULT_DISCOUNT_POLICY
  )).toBe(35_000);
});

it("shipping policy is free at exact post-discount threshold", () => {
  expect(calculateShippingFeeVnd(
    600_000, "remote", DEFAULT_SHIPPING_POLICY
  )).toBe(0);
  expect(calculateShippingFeeVnd(
    599_999, "remote", DEFAULT_SHIPPING_POLICY
  )).toBe(45_000);
});

it("tax policy calculates on supplied taxable amount", () => {
  expect(calculateTaxVnd(
    100_000, DEFAULT_TAX_POLICY
  )).toBe(8_000);
});
```

Tests assume types/functions are exported from a corresponding `commerce-policies.ts` module when organizing source. Because each policy takes minimal inputs, tests need no mocks for payment, inventory, or notifications.

### 13.2. Integration test for use-case orchestration

```ts
it("confirm order orchestrates reserve, charge, save, and notify", async () => {
  const calls: string[] = [];
  const deps: ConfirmOrderDependencies = {
    discountPolicy: DEFAULT_DISCOUNT_POLICY,
    shippingPolicy: DEFAULT_SHIPPING_POLICY,
    taxPolicy: DEFAULT_TAX_POLICY,
    inventory: {
      async reserve(orderId) {
        calls.push("reserve:" + orderId);
      },
    },
    payments: {
      async charge(orderId, amountVnd) {
        calls.push("charge:" + orderId + ":" + amountVnd);
        return "PAY-01";
      },
    },
    orders: {
      async save(order) {
        calls.push("save:" + order.id);
        expect(order.paymentId).toBe("PAY-01");
      },
    },
    notifications: {
      async sendOrderConfirmed(orderId) {
        calls.push("notify:" + orderId);
      },
    },
  };

  const result = await confirmOrder({
    id: "ORD-02",
    customerTier: "gold",
    zone: "city",
    subtotalVnd: 400_000,
  }, deps);

  expect(result.price).toEqual({
    subtotalVnd: 400_000,
    discountVnd: 20_000,
    shippingFeeVnd: 25_000,
    taxVnd: 32_400,
    totalVnd: 437_400,
  });
  expect(calls).toEqual([
    "reserve:ORD-02",
    "charge:ORD-02:437400",
    "save:ORD-02",
    "notify:ORD-02",
  ]);
});
```

This test uses fake ports to verify orchestration ordering in the example. It **does not replace integration tests** for payment gateways, persistence transactions, retries, or outbox handling. In a real system, if notification fails after save, the use case likely needs retries/outbox rather than failing as if the order were never confirmed.

### 13.3. Test preventing cross-request state leakage

Because policies pass into the use case rather than sitting in a global mutable object, two requests can run concurrently with different versions without overwriting each other. Add tests like this when supporting multi-tenancy or feature rollouts:

```ts
it("two requests using distinct policies do not affect each other", () => {
  const shippingV2 = DEFAULT_SHIPPING_POLICY;
  const shippingV3: ShippingPolicy = {
    ...DEFAULT_SHIPPING_POLICY,
    version: "shipping-v3",
    freeThresholdVnd: 700_000,
  };

  expect(calculateShippingFeeVnd(
    650_000, "city", shippingV2
  )).toBe(0);
  expect(calculateShippingFeeVnd(
    650_000, "city", shippingV3
  )).toBe(25_000);
});
```

This tests a pure function with two policy snapshots; it does not prove the production configuration service selects the right tenant/version. Policy selection and version persistence need dedicated integration tests.

## 14. When a central Rules Engine is genuinely justified

Not every central rule orchestrator is a God Service. A **rules engine** can make sense when the product genuinely requires:

- Many rules sharing uniform data structures and semantics.
- Authorized business users editing rules without code deployments.
- Versioning, auditing, effective dates, decision explanations, and simulation.
- An engine with a stable contract evaluating **a bounded decision domain**, such as promotional campaign eligibility.
- Sandboxing, access control, and testing for user-configured rules.

Even with a rules engine, keep scope bounded. A **Discount rules engine** does not automatically absorb tax calculation, inventory mutations, email rendering, and payment workflows. The engine returns **decisions**; the application service owns **execution sequence**; adapters own **I/O**.

### Signs of premature generalization

- Creating a dynamic plugin registry before any consumer exists beyond one use case.
- Converting every policy into JSON/DSL despite zero need for out-of-band editing.
- Requiring factories, registries, expression parsers, and multiple interfaces just to add a simple rule.
- Nobody knows which module owns rule versioning and approval.

When there are only a few stable policies, **modules + pure functions** often beat a framework.

## 15. How to choose module boundaries

To decide where behavior belongs, ask:

1. **Who changes the rule?** Marketing, logistics, finance, operations, or the application team?
2. **Who owns the input data?** Is there an aggregate/value object holding the invariant?
3. **Does the rule span multiple domains?** If so, a domain service/policy may fit better than forcing it onto one entity.
4. **Does the function perform I/O?** If yes, an application service/adapter is likely needed rather than a pure policy.
5. **Who are the callers?** One use case or multiple independent consumers?
6. **Must results be preserved historically?** Are versions/snapshots needed to avoid recalculating from current config?
7. **If the policy changes, which modules must truly change?** Distinguish implementation, contracts, consumers, and tests.

### Sample ownership map

| Module | Owns | Should not own |
| --- | --- | --- |
| `discount` | Tier/campaign discount formulas and conditions | Calling payment gateways, rendering emails |
| `shipping` | Fees by zone, threshold, versioned rate schedules | Cancellation rights, tax |
| `tax` | Taxable amount/rate/rounding per contract | Choosing transport or reserving inventory |
| `orders` | Invariants and snapshots of confirmed orders | All external marketing/logistics logic |
| `inventory-adapter` | Warehouse communication and transport errors | Computing discounts |
| `notification-adapter` | Provider integration, template/channel mapping | Deciding order totals |
| `confirm-order` | Orchestrating the confirmation use case | Owning every domain formula |

Module names are examples, not mandatory directory structures. A small codebase can group multiple policies in one package as long as **cohesion and ownership remain clear**.

## 16. Common mistakes when fixing Shotgun Surgery

**Creating a `CommonRulesService` for all rules.** It replaces a group of decision sites with one class bearing many reasons to change, dependencies, and consumers.

**Consolidating only constants.** A shared constant does not guarantee shared formulas, conditions, rounding, and evaluation timing.

**Merging lookalike code with different owners.** Retail discounts and partner rebates may share a formula today while following independent roadmaps.

**Pushing every rule onto a central entity like `Order`.** `Order` risks becoming a *Large Class* with *Feature Envy* toward Customer, Campaign, Tax, and Carrier.

**Turning an application service into a domain service.** I/O orchestration and transactions should not hide inside a pure calculation function.

**Creating an interface for every method.** Excess abstractions without consumers make dependency graphs harder to read.

**Using global mutable config.** One request changing policy can cause another request to calculate with the wrong version.

**Skipping historical snapshots.** Using the latest policy to display old invoices can alter charged amounts.

**Testing only policies while skipping orchestration tests.** Individual policies may be right while the use case picks the wrong version, wrong order, or drops persisted fields.

**Testing only orchestration while skipping policy tests.** One happy-path test fails to cover boundaries and individual rules.

**Treating fewer files as success.** One massive central file can be harder to maintain than multiple cohesive files.

**Micro-splitting every module.** Too many interfaces, packages, and wiring points can recreate Shotgun Surgery across wiring code.

## 17. Practice exercise: changing a ticket-cancellation policy

A ticketing system has these rules:

- `standard` tickets cancel free at least **24 hours** before the event.
- `flex` tickets cancel free at least **6 hours** before.
- Purchased tickets store the **terms version** from payment time; term updates apply only to new tickets.
- When eligible, the refund service refunds using finalized transaction data.

Currently there is one class:

```ts
class TicketRulesHub {
  canCancel(ticket: Ticket, hoursBeforeStart: number): boolean {
    return ticket.type === "flex"
      ? hoursBeforeStart >= 6
      : hoursBeforeStart >= 24;
  }

  refundAmount(ticket: Ticket): number {
    return ticket.payment.amountVnd;
  }

  async refund(ticket: Ticket): Promise<void> {
    await ticket.paymentGateway.refund(
      ticket.payment.transactionId,
      this.refundAmount(ticket)
    );
  }

  async notifyCancellation(ticket: Ticket): Promise<void> {
    await ticket.notificationGateway.send(
      ticket.customer.email,
      "Ticket cancelled"
    );
  }

  async exportDailyReport(tickets: readonly Ticket[]): Promise<string> {
    // Aggregate and write report.
    return String(tickets.length);
  }
}
```

Types `Ticket`, `Payment`, and gateways are **hypothetical exercise models**; the snippet focuses on responsibility without detailing full security, idempotency, or transactions.

### Questions

1. Which independent reasons to change are forcing edits to `TicketRulesHub`?
2. Which methods are **pure policy**, which are **orchestration/I/O**, and which belong to **reporting**?
3. If only the `standard`-ticket cancellation window increases from 24 to 48 hours, which modules ought to change?
4. If old ticket terms are preserved, why can't the current policy re-evaluate every ticket?
5. Design inputs/outputs for `CancellationPolicy` without letting it call the payment gateway.
6. Design a `CancelTicket` use case orchestrating eligibility checks, refunds, and notifications.
7. Why can `TicketRulesHub` still be a God Service even when every caller depends on just one object?
8. Which tests are needed to guard the 6/24/48-hour boundaries, terms version, and refund side effects?

### Reference solution approach

Separate **eligibility policy** from **refund execution**:

```ts
type TicketType = "standard" | "flex";

type CancellationTerms = Readonly<{
  version: string;
  standardFreeHours: number;
  flexFreeHours: number;
}>;

type TicketFacts = Readonly<{
  type: TicketType;
  purchasedTermsVersion: string;
  paymentAmountVnd: number;
  transactionId: string;
}>;

function canCancelForFree(
  ticket: TicketFacts,
  hoursBeforeStart: number,
  terms: CancellationTerms
): boolean {
  if (ticket.purchasedTermsVersion !== terms.version) {
    throw new Error("Cancellation terms version mismatch");
  }
  const threshold = ticket.type === "flex"
    ? terms.flexFreeHours
    : terms.standardFreeHours;
  return hoursBeforeStart >= threshold;
}
```

In a real system, look up **the ticket's own terms snapshot/version** rather than passing an active policy unrelated to purchase history. The function above accepts `terms` explicitly to show the dependency without implementing a version-lookup repository.

The use case can accept ports:

```ts
interface RefundPort {
  refund(
    transactionId: string,
    amountVnd: number,
    idempotencyKey: string
  ): Promise<void>;
}

interface CancellationRepository {
  markCancelled(ticketId: string): Promise<void>;
}

interface CancellationNotifier {
  notifyCancelled(ticketId: string): Promise<void>;
}

async function cancelTicket(
  ticketId: string,
  ticket: TicketFacts,
  hoursBeforeStart: number,
  terms: CancellationTerms,
  refund: RefundPort,
  repository: CancellationRepository,
  notifier: CancellationNotifier
): Promise<void> {
  if (!canCancelForFree(ticket, hoursBeforeStart, terms)) {
    throw new Error("Free cancellation window has passed");
  }

  await refund.refund(
    ticket.transactionId,
    ticket.paymentAmountVnd,
    "cancel:" + ticketId
  );
  await repository.markCancelled(ticketId);
  await notifier.notifyCancelled(ticketId);
}
```

This is **illustrative orchestration**, not a complete distributed transaction. If `refund` succeeds and `repository` fails, you need workflow states, idempotency, and proper retry/compensation. Never move the refund gateway into `CancellationPolicy` just so callers have one method.

### Policy and use-case tests

```ts
import { expect, it, vi } from "vitest";

const termsV1: CancellationTerms = {
  version: "terms-v1",
  standardFreeHours: 24,
  flexFreeHours: 6,
};

const termsV2: CancellationTerms = {
  version: "terms-v2",
  standardFreeHours: 48,
  flexFreeHours: 6,
};

it("preserves standard threshold by terms version", () => {
  const standardV1: TicketFacts = {
    type: "standard",
    purchasedTermsVersion: "terms-v1",
    paymentAmountVnd: 200_000,
    transactionId: "TX-01",
  };
  const standardV2: TicketFacts = {
    type: "standard",
    purchasedTermsVersion: "terms-v2",
    paymentAmountVnd: 200_000,
    transactionId: "TX-02",
  };
  expect(canCancelForFree(standardV1, 24, termsV1)).toBe(true);
  expect(canCancelForFree(standardV2, 36, termsV2)).toBe(false);
  expect(canCancelForFree(standardV2, 48, termsV2)).toBe(true);
});

it("flex retains 6-hour threshold", () => {
  const flex: TicketFacts = {
    type: "flex",
    purchasedTermsVersion: "terms-v1",
    paymentAmountVnd: 300_000,
    transactionId: "TX-02",
  };
  expect(canCancelForFree(flex, 5.99, termsV1)).toBe(false);
  expect(canCancelForFree(flex, 6, termsV1)).toBe(true);
});

it("does not invoke refund outside the free cancellation window", async () => {
  const refundCall = vi.fn(async () => {});
  await expect(cancelTicket(
    "T-03",
    {
      type: "standard",
      purchasedTermsVersion: "terms-v1",
      paymentAmountVnd: 100_000,
      transactionId: "TX-03",
    },
    12,
    termsV1,
    { refund: refundCall },
    { async markCancelled() {} },
    { async notifyCancelled() {} }
  )).rejects.toThrow("Free cancellation window has passed");
  expect(refundCall).not.toHaveBeenCalled();
});
```

These tests require the solution's types/functions to be exported/imported in a real module. For production timing, compute from canonical timestamps and persist terms versions rather than relying on float hours of unclear precision. Also test refund failures, retries, and state-update ordering in integration tests.

**Takeaway:** changing a cancellation deadline should affect only **CancellationPolicy/terms and related consumer contracts**; it should never force editing report exports, notification transport, or shipping policies. The `CancelTicket` use case orchestrates the required steps without becoming the owner of every product rule.

## 18. Review checklist: consolidate on the right owner without creating a new hub

1. **Is one rule being decided in many places?** List decision sites, not just literals.
2. **Do similar snippets share semantics and reasons to change?** Check inputs, units, timing, and versions.
3. **Is one class/module changing for multiple independent domains?** Do tax, shipping, campaigns, inventory, and notifications share an owner?
4. **Are we creating a God Service to reduce files edited?** Are dependencies, consumers, and reasons to change growing?
5. **Can a pure function/module replace an interface?** Does the abstraction have real consumers and substitutability?
6. **Are policy and orchestration separated?** Do calculation functions touch network, database, or state?
7. **Does the application service own one clear use case?** Does it orchestrate one workflow or cram multiple use cases together?
8. **Does the composition root strictly wire dependencies or hold business logic?** Is it turning into an unneeded service locator/registry?
9. **Who owns data and policy versions?** Is there any risk of mutable global config leaking across requests/tenants?
10. **Is historical data kept as snapshots?** Do receipts, support, and reports recalculate under the latest policy?
11. **Are side effects and transaction boundaries clear?** Do reserve, charge, save, and notify have proper retries/idempotency?
12. **Do policy tests cover boundaries?** Thresholds, rounding, zones, tiers, versions, and null/error cases?
13. **Do use-case tests guard sequencing and errors?** Unit tests do not replace integration tests.
14. **Does Git history show co-change and missed-update bugs?** Were legitimate contract changes distinguished?
15. **Did post-refactor fragmentation go too far?** Do too many interfaces/classes recreate coordination sprawl?
16. **Where must the next single change be edited?** Is it the right owner while consumers rely on contracts/outputs?
17. **Did any new smell emerge?** Large Class, Divergent Change, Feature Envy, Message Chains, Global Data?
18. **Is the stopping condition clear?** Once the rule has an owner, grounded tests, and callers stop deciding locally, stop splitting by file count.

**Conclusion:** Avoiding Shotgun Surgery does not mean **cramming all behavior into one central class**. Place **each decision with its proper owner**, keep policies with separate reasons to change separate, and let application services orchestrate a single use case through clear capabilities. Composition roots wire dependencies; adapters guard infrastructure boundaries; consumers receive outcomes or snapshots instead of recalculating. Verify with change history, boundary tests, and dependency evidence. A sound design may still edit multiple files when contracts genuinely change, yet **never forces multiple modules to co-own one rule or one service to own every rule**.
