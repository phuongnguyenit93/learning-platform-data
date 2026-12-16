# Finding Responsibility Groups with Different Change Cadences and Reasons

**Divergent Change** is a code smell that appears when **one class or module repeatedly has to change for multiple unrelated reasons**. For example, the same `OrderService` changes when Marketing adjusts promotions, when Legal changes tax rules, when Finance changes invoice templates, and when Customer Support changes email copy. Those change groups have **different decision-makers, knowledge, and cadences**, yet they are all forced into one place.

This increases risk: a small change can cause regressions in unrelated features; maintainers must understand too many policies; merge conflicts occur easily; and testing one rule often requires booting the whole system. Remedies may include **Extract Class**, **Move Method**, **Extract Function**, or separating policies/adapters by responsibility. However, you should not split classes mechanically by method count or org chart, nor turn every line of code into a service.

Within the **Multiple Reasons to Change** chapter of the Code Smell module, this lesson helps analyze **who requests a change, which knowledge is changing, and which component truly owns that knowledge**. The topic relates to Shotgun Surgery yet looks from the opposite angle: Divergent Change asks *whether one class changes for many different reasons*; Shotgun Surgery asks *whether one reason to change forces edits in many places*. Both must be verified with context, change history, and tests.

After this lesson, you can:

- Recognize a class with multiple **independent groups of reasons to change** rather than looking only at long classes or high method counts.
- Analyze issue/commit/PR history to discover **change vectors** and identify responsibility groups.
- Distinguish **splitting by reason to change** from **legitimate cross-layer collaboration** within a use case.
- Separate promotion, tax, invoice presentation, and notification logic from an overloaded service using a before/after TypeScript example.
- Protect results with characterization tests, per-policy tests, contract tests, and integration tests at the right boundaries.
- Evaluate impact via coupling, change dispersion, test setup, and number of reasons forcing edits—without using file or line count as the sole verdict.

## 1. What Is Divergent Change?

Imagine an `OrderService` class doing everything:

```ts
class OrderService {
  calculatePromotion(order: OrderInput): number { /* ... */ }
  calculateTax(order: OrderInput): number { /* ... */ }
  renderInvoice(order: OrderInput): string { /* ... */ }
  sendConfirmation(order: OrderInput): Promise<void> { /* ... */ }
}
```

Looking at each method individually, each one may be short and readable. Yet when:

- Marketing changes how promo codes apply;
- Legal changes tax rounding;
- Finance updates the invoice layout;
- Customer Support changes email copy or provider;

**the exact same class** must be opened and edited for four distinct categories of reasons. That is a signal of Divergent Change.

The key point is not "a class has four methods." A class with many methods can still be highly cohesive if they all serve **one responsibility and one reason to change**. Conversely, a class with only two methods can still be divergent if those two methods change under two independent policies.

### Three Diagnostic Questions

1. **Who is requesting the change?** Marketing, Accounting, Legal, Operations, Security, or the use-case owner?
2. **Which knowledge is changing?** Discount formulas, taxes, document formatting, delivery protocol, or workflow ordering?
3. **Why does that knowledge live together in one class?** Do they share data and invariants, or did they merely happen to be called in the same process?

If answers repeatedly point to **multiple independent policy groups**, the class may carry multiple reasons to change. If changes always move together due to a shared invariant, splitting may offer no benefit.

## 2. Distinguishing Divergent Change from Shotgun Surgery and Valid Collaboration

The two smells are frequently confused because both can make a requirement touch multiple files.

| Perspective | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Starting point | One class/module | One reason to change |
| Question | Which distinct cause groups make this class change? | Across how many places is the same decision scattered? |
| Example | `OrderService` changes for promotions, tax, invoices, and email | Changing cancellation cutoff requires editing predicates in UI, support, and command |
| Risk | One class has many edit reasons; coupling across policies | One rule has multiple sources of truth |
| Direction of fix | Split responsibility groups with separate reasons to change | Centralize shared knowledge into the proper owner |

### One Use Case Editing Multiple Layers Is Not Automatically Divergent Change

When generating an invoice, an application may need:

1. API layer validating the request and actor.
2. Pricing policy calculating amounts.
3. Tax policy calculating taxes.
4. Repository persisting data and revisions.
5. Renderer generating invoice content.
6. Notification adapter sending notices.

Those are **distinct responsibilities collaborating in one use case**. Editing each component when its corresponding requirement changes can be sound architecture. Divergent Change occurs when, say, an `OrderService` also embeds tax formulas, HTML/PDF layouts, and email payloads, forcing independent change groups to edit the same file.

### Many Methods in One Class Is Also Insufficient Evidence

| Observation | Could Be | Needs Verification |
| --- | --- | --- |
| A class has 30 methods | Large Class, or a rich domain API | Cohesion and reasons to change |
| A class changes 4 times in one week | Normal product activity | Do the edits belong to 4 distinct policy groups? |
| A PR edits 12 files | A multi-layer use case | Do files duplicate the same decision or perform distinct responsibilities? |
| Many methods share one aggregate | Cohesion may be high | Do they protect the same invariants? |
| A class has many dependencies | Possibly multiple responsibilities | Do the dependencies serve one legitimate workflow? |
| Different teams edit the same class | Strong signal | Is it team boundary overlap or genuinely mixed responsibilities? |

**Do not use line counts, method counts, or dependency counts as automatic thresholds.** They help prioritize where to read, yet they do not replace identifying reasons to change.

## 3. Example Contract: Quoting, Tax, Invoicing, and Order Confirmation

Let us examine a simple order-confirmation workflow. A legacy service calculates prices, calculates tax, builds an invoice, and sends an email. Four policy groups have different cadences of change.

Rules **for this example only**:

1. `id` is non-empty after `trim()`; `subtotalVnd` is a non-negative safe integer in VND, at most `1_000_000_000_000`.
2. Promo code may be `null` or `"SAVE10"`. With `SAVE10`, orders from 200,000 VND receive a 10% discount on subtotal, capped at 100,000 VND. Orders below the threshold get no discount; any other code is rejected.
3. Tax applies to **subtotal after discount**. `standard` is 10%, `reduced` is 5%. Tax is rounded to the nearest VND using half-up: `floor((taxable × rate + 5000) / 10000)`.
4. `payableVnd = subtotalVnd - discountVnd + taxVnd`. The value must be a safe integer.
5. Text invoice includes order ID, subtotal, discount, tax, and total. Layout/labels can change independently of calculation.
6. Confirmation email has recipient, subject, and body containing payable total. Notification copy can change independently of pricing policies and invoice templates.
7. If validation fails, no email is sent and no successful quote is returned.
8. This example does not cover shipping fees, multi-jurisdiction taxes, foreign currency, refunds, legal e-invoices, email retries, or payment transactions. Do not generalize these illustrative rules into real tax policy.

### Shared Data Types

```ts
type TaxCategory = "standard" | "reduced";

type OrderInput = Readonly<{
  id: string;
  subtotalVnd: number;
  promoCode: string | null;
  taxCategory: TaxCategory;
  customerName: string;
  customerEmail: string;
}>;

type NormalizedOrder = Readonly<{
  id: string;
  subtotalVnd: number;
  promoCode: string | null;
  taxCategory: TaxCategory;
  customerName: string;
  customerEmail: string;
}>;

type OrderQuote = Readonly<{
  orderId: string;
  subtotalVnd: number;
  discountVnd: number;
  taxableVnd: number;
  taxVnd: number;
  payableVnd: number;
  taxCategory: TaxCategory;
}>;

type PreparedConfirmation = Readonly<{
  quote: OrderQuote;
  invoiceText: string;
}>;

interface EmailGateway {
  send(
    to: string,
    subject: string,
    body: string
  ): Promise<void>;
}

function normalizeOrder(input: OrderInput): NormalizedOrder {
  const id = input.id.trim();
  const customerName = input.customerName.trim();
  const customerEmail = input.customerEmail.trim();

  if (!id) throw new Error("EMPTY_ORDER_ID");
  if (
    !Number.isSafeInteger(input.subtotalVnd) ||
    input.subtotalVnd < 0 ||
    input.subtotalVnd > 1_000_000_000_000
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (input.promoCode !== null &&
      input.promoCode !== "SAVE10") {
    throw new Error("UNSUPPORTED_PROMO_CODE");
  }
  if (input.taxCategory !== "standard" &&
      input.taxCategory !== "reduced") {
    throw new Error("UNSUPPORTED_TAX_CATEGORY");
  }
  if (!customerName) throw new Error("EMPTY_CUSTOMER_NAME");
  if (!customerEmail.includes("@")) {
    throw new Error("INVALID_CUSTOMER_EMAIL");
  }

  return Object.freeze({
    id,
    subtotalVnd: input.subtotalVnd,
    promoCode: input.promoCode,
    taxCategory: input.taxCategory,
    customerName,
    customerEmail,
  });
}

function requireSafeNonNegativeVnd(value: number, code: string): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error(code);
  }
}
```

`normalizeOrder` assumes fields already have TypeScript string/number types. If data arrives from external JSON, HTTP, or messages, a boundary parser must validate **runtime shape** before calling it; casting with `as OrderInput` does not make untrusted data valid.

## 4. Before Refactoring: An OrderService with Multiple Change Vectors

`OrderServiceBefore` bundles four groups of work into one class:

```ts
class OrderServiceBefore {
  constructor(private readonly email: EmailGateway) {}

  async prepare(input: OrderInput): Promise<PreparedConfirmation> {
    const order = normalizeOrder(input);
    const quote = this.calculateQuote(order);
    const invoiceText = this.renderInvoice(order, quote);
    await this.sendConfirmation(order, quote);
    return Object.freeze({ quote, invoiceText });
  }

  private calculateQuote(order: NormalizedOrder): OrderQuote {
    // Promotion policy: changes with Marketing.
    let discountVnd = 0;
    if (order.promoCode === "SAVE10" &&
        order.subtotalVnd >= 200_000) {
      discountVnd = Math.min(
        Math.floor(order.subtotalVnd * 1_000 / 10_000),
        100_000
      );
    }

    const taxableVnd = order.subtotalVnd - discountVnd;

    // Tax policy: changes with Legal/Accounting.
    const rateBasisPoints =
      order.taxCategory === "standard" ? 1_000 : 500;
    const taxProduct = taxableVnd * rateBasisPoints;
    if (!Number.isSafeInteger(taxProduct + 5_000)) {
      throw new Error("TAX_CALCULATION_OVERFLOW");
    }
    const taxVnd = Math.floor(
      (taxProduct + 5_000) / 10_000
    );

    const payableVnd = taxableVnd + taxVnd;
    requireSafeNonNegativeVnd(payableVnd, "AMOUNT_OVERFLOW");

    return Object.freeze({
      orderId: order.id,
      subtotalVnd: order.subtotalVnd,
      discountVnd,
      taxableVnd,
      taxVnd,
      payableVnd,
      taxCategory: order.taxCategory,
    });
  }

  private renderInvoice(
    order: NormalizedOrder,
    quote: OrderQuote
  ): string {
    // Invoice layout: changes with Finance.
    return [
      "HÓA ĐƠN " + order.id,
      "Khách hàng: " + order.customerName,
      "Tiền hàng: " + quote.subtotalVnd + " VND",
      "Giảm giá: -" + quote.discountVnd + " VND",
      "Thuế: " + quote.taxVnd + " VND",
      "Tổng cộng: " + quote.payableVnd + " VND",
    ].join("\n");
  }

  private async sendConfirmation(
    order: NormalizedOrder,
    quote: OrderQuote
  ): Promise<void> {
    // Notification copy: changes with Customer Support.
    const subject = "Xác nhận đơn hàng " + order.id;
    const body =
      "Chào " + order.customerName + ", đơn hàng của bạn đã được xác nhận. " +
      "Tổng thanh toán: " + quote.payableVnd + " VND.";
    await this.email.send(order.customerEmail, subject, body);
  }
}
```

A concrete scenario:

```ts
const orderExample: OrderInput = {
  id: " order-42 ",
  subtotalVnd: 250_000,
  promoCode: "SAVE10",
  taxCategory: "standard",
  customerName: " An ",
  customerEmail: "an@example.test",
};

// SAVE10: 25,000 VND discount.
// Taxable: 225,000 VND.
// 10% tax: 22,500 VND.
// Total: 247,500 VND.
```

### Four Reasons to Change Touching the Same Class

| Change Group | Who/What Decides? | Code Edited in `OrderServiceBefore` |
| --- | --- | --- |
| Promotions | Marketing / Promotion owner | `calculateQuote`, code conditions, threshold, and cap |
| Tax | Legal / Accounting | `calculateQuote`, rates and rounding |
| Invoice | Finance / Accounting | `renderInvoice`, labels and line ordering |
| Notifications | Customer Communications | `sendConfirmation`, subject/body and channel |

Having two pricing policies inside `calculateQuote` can also cause edit conflicts. One group wants to change how discounts apply; another wants to change the taxable base; both must open the same long method. That is **one class with multiple reasons to change**, and it can turn into Long Method as more rules accumulate.

### Potential Problems

- An invoice formatting change can cause a merge conflict with a tax formula change even though the two teams work on unrelated areas.
- Testing `calculateQuote` may require instantiating `OrderServiceBefore` and a fake `EmailGateway` even though no email needs to be sent.
- An email bugfix can accidentally alter pricing logic if methods share variables or get refactored together.
- Maintainers do not know which owner to ask when changing a rule because everything lives under `OrderService`.
- Separating ownership becomes difficult when teams release independently or share modules.

**Do not conclude from a single private method:** `calculateQuote` combining promotion and tax may belong to the same pricing responsibility in a small system. Gather evidence that these two groups **genuinely change independently** and can have separate owners/tests before splitting into multiple classes.

## 5. After Refactoring: Splitting by Responsibility Group While Keeping the Workflow

We split the logic into small components with concrete contracts:

1. `PromotionPolicy` owns discount rules.
2. `TaxPolicy` owns tax rates and rounding.
3. `OrderPricingService` combines discounts and tax to produce a quote.
4. `InvoiceRenderer` owns invoice presentation.
5. `OrderConfirmationNotifier` owns confirmation message content and sending.
6. `OrderConfirmationWorkflow` orchestrates the steps for the use case.

### 5.1. PromotionPolicy

```ts
class PromotionPolicy {
  discountVnd(order: NormalizedOrder): number {
    requireSafeNonNegativeVnd(
      order.subtotalVnd,
      "INVALID_SUBTOTAL"
    );

    if (order.promoCode === null) return 0;
    if (order.promoCode !== "SAVE10") {
      throw new Error("UNSUPPORTED_PROMO_CODE");
    }
    if (order.subtotalVnd < 200_000) return 0;

    const rawDiscount = Math.floor(
      order.subtotalVnd * 1_000 / 10_000
    );
    return Math.min(rawDiscount, 100_000);
  }
}
```

If Marketing adds `SAVE15`, changes thresholds, or adjusts caps, the promotion owner updates this policy and its tests. There is no need to edit the invoice renderer just because the discount line is displayed; the renderer still receives **an already-calculated quote**.

### 5.2. TaxPolicy

```ts
class TaxPolicy {
  taxVnd(
    taxableVnd: number,
    category: TaxCategory
  ): number {
    requireSafeNonNegativeVnd(
      taxableVnd,
      "INVALID_TAXABLE_AMOUNT"
    );

    const rateBasisPoints =
      category === "standard" ? 1_000 :
      category === "reduced" ? 500 :
      (() => { throw new Error("UNSUPPORTED_TAX_CATEGORY"); })();

    const product = taxableVnd * rateBasisPoints;
    if (!Number.isSafeInteger(product + 5_000)) {
      throw new Error("TAX_CALCULATION_OVERFLOW");
    }
    return Math.floor((product + 5_000) / 10_000);
  }
}
```

If tax varies by jurisdiction, effective date, or item category, the policy may need extra data and contract versioning. **Do not cram new tax logic into promotions merely because both calculations appear in the quote.**

### 5.3. OrderPricingService Combining Both Policies

```ts
class OrderPricingService {
  constructor(
    private readonly promotion: PromotionPolicy,
    private readonly tax: TaxPolicy
  ) {}

  quote(order: NormalizedOrder): OrderQuote {
    const discountVnd = this.promotion.discountVnd(order);
    const taxableVnd = order.subtotalVnd - discountVnd;
    requireSafeNonNegativeVnd(taxableVnd, "INVALID_TAXABLE_AMOUNT");

    const taxVnd = this.tax.taxVnd(
      taxableVnd,
      order.taxCategory
    );
    const payableVnd = taxableVnd + taxVnd;
    requireSafeNonNegativeVnd(payableVnd, "AMOUNT_OVERFLOW");

    return Object.freeze({
      orderId: order.id,
      subtotalVnd: order.subtotalVnd,
      discountVnd,
      taxableVnd,
      taxVnd,
      payableVnd,
      taxCategory: order.taxCategory,
    });
  }
}
```

`OrderPricingService` still has its own reason to change: **how quote components are composed**. For instance, if the product changes whether tax is computed before or after discounts, that is a pricing composition rule—not an invoice layout change. Keeping this class is sensible if composition has domain meaning; if it is just trivial addition, a pure function can suffice.

### 5.4. InvoiceRenderer

```ts
class InvoiceRenderer {
  render(
    order: NormalizedOrder,
    quote: OrderQuote
  ): string {
    return [
      "HÓA ĐƠN " + order.id,
      "Khách hàng: " + order.customerName,
      "Tiền hàng: " + quote.subtotalVnd + " VND",
      "Giảm giá: -" + quote.discountVnd + " VND",
      "Thuế: " + quote.taxVnd + " VND",
      "Tổng cộng: " + quote.payableVnd + " VND",
    ].join("\n");
  }
}
```

If Finance changes labels, line order, or file formats, the renderer changes without opening `TaxPolicy`. For legal e-invoices with statutory schemas, digital signatures, or external providers, the renderer may require a dedicated adapter/contract; this text example does not represent a legally compliant invoice.

### 5.5. OrderConfirmationNotifier

```ts
class OrderConfirmationNotifier {
  constructor(private readonly email: EmailGateway) {}

  async send(
    order: NormalizedOrder,
    quote: OrderQuote
  ): Promise<void> {
    const subject = "Xác nhận đơn hàng " + order.id;
    const body =
      "Chào " + order.customerName + ", đơn hàng của bạn đã được xác nhận. " +
      "Tổng thanh toán: " + quote.payableVnd + " VND.";
    await this.email.send(order.customerEmail, subject, body);
  }
}
```

If copy or the delivery provider changes, this component is the right place to handle it. If email becomes asynchronous via a queue/outbox, the application workflow and notification adapter can evolve their contracts separately without pulling queue SDKs into tax/promotion policies.

### 5.6. OrderConfirmationWorkflow Orchestrating

```ts
class OrderConfirmationWorkflow {
  constructor(
    private readonly pricing: OrderPricingService,
    private readonly invoice: InvoiceRenderer,
    private readonly notifier: OrderConfirmationNotifier
  ) {}

  async prepare(input: OrderInput): Promise<PreparedConfirmation> {
    const order = normalizeOrder(input);
    const quote = this.pricing.quote(order);
    const invoiceText = this.invoice.render(order, quote);
    await this.notifier.send(order, quote);
    return Object.freeze({ quote, invoiceText });
  }
}
```

The workflow still knows **the coordination order**: normalize input, build quote, render invoice, send confirmation. If product workflows reorder or add steps, the workflow can change; that does not make it divergent as long as the orchestrated steps belong to **one use case**. It does not compute discount rates, tax rates, or compose email templates itself.

### Responsibility Diagram Before and After

```mermaid
flowchart TB
  subgraph Before["Before: OrderService has multiple reasons to change"]
    B["OrderServiceBefore"]
    B --> BP["Promotions"]
    B --> BT["Tax"]
    B --> BI["Invoice"]
    B --> BN["Notifications"]
  end
  subgraph After["After: each group has an owner"]
    W["OrderConfirmationWorkflow"]
    W --> PR["OrderPricingService"]
    PR --> PP["PromotionPolicy"]
    PR --> TP["TaxPolicy"]
    W --> IR["InvoiceRenderer"]
    W --> N["OrderConfirmationNotifier"]
    N --> E["EmailGateway"]
  end
```

The diagram illustrates separating **reasons to change**, not that every application must create exactly six classes. If promotions and tax are owned by the same stable policy in a small system, they can stay together. If the renderer is a pure function, an object is unnecessary. Keep abstractions aligned with actual boundaries and change cadences.

## 6. Characterization Tests: Preserving Before/After Contracts

Before splitting, we need a test suite confirming **current outputs and side effects**. After splitting, run those same cases against the new workflow. Tests should assert specific expected values per specification rather than just comparing two implementations against each other, as both could be wrong together.

### 6.1. Fake EmailGateway Recording Calls

```ts
import { describe, expect, it } from "vitest";

type SentEmail = Readonly<{
  to: string;
  subject: string;
  body: string;
}>;

class RecordingEmailGateway implements EmailGateway {
  readonly sent: SentEmail[] = [];

  async send(
    to: string,
    subject: string,
    body: string
  ): Promise<void> {
    this.sent.push({ to, subject, body });
  }
}

function buildWorkflow(
  email: EmailGateway
): OrderConfirmationWorkflow {
  const pricing = new OrderPricingService(
    new PromotionPolicy(),
    new TaxPolicy()
  );
  return new OrderConfirmationWorkflow(
    pricing,
    new InvoiceRenderer(),
    new OrderConfirmationNotifier(email)
  );
}

const sampleOrder: OrderInput = {
  id: " order-42 ",
  subtotalVnd: 250_000,
  promoCode: "SAVE10",
  taxCategory: "standard",
  customerName: " An ",
  customerEmail: "an@example.test",
};

```

### 6.2. Running the Same Contract Tests for Old Service and New Workflow

```ts
type PrepareVariant = Readonly<{
  name: string;
  prepare(
    input: OrderInput,
    email: EmailGateway
  ): Promise<PreparedConfirmation>;
}>;

const prepareVariants: PrepareVariant[] = [
  {
    name: "before: single OrderService",
    prepare: (input, email) =>
      new OrderServiceBefore(email).prepare(input),
  },
  {
    name: "after: separate policies and workflow",
    prepare: (input, email) =>
      buildWorkflow(email).prepare(input),
  },
];

for (const variant of prepareVariants) {
  describe(variant.name, () => {
    it("preserves quote, invoice, and email", async () => {
      const email = new RecordingEmailGateway();
      const result = await variant.prepare(sampleOrder, email);

      expect(result.quote).toEqual({
        orderId: "order-42",
        subtotalVnd: 250_000,
        discountVnd: 25_000,
        taxableVnd: 225_000,
        taxVnd: 22_500,
        payableVnd: 247_500,
        taxCategory: "standard",
      });

      expect(result.invoiceText).toBe([
        "HÓA ĐƠN order-42",
        "Khách hàng: An",
        "Tiền hàng: 250000 VND",
        "Giảm giá: -25000 VND",
        "Thuế: 22500 VND",
        "Tổng cộng: 247500 VND",
      ].join("\n"));

      expect(email.sent).toEqual([{
        to: "an@example.test",
        subject: "Xác nhận đơn hàng order-42",
        body:
          "Chào An, đơn hàng của bạn đã được xác nhận. " +
          "Tổng thanh toán: 247500 VND.",
      }]);
    });

    it("does not send email when validation fails", async () => {
      const email = new RecordingEmailGateway();
      await expect(variant.prepare({
        ...sampleOrder,
        subtotalVnd: -1,
      }, email)).rejects.toThrow("INVALID_SUBTOTAL");
      expect(email.sent).toEqual([]);
    });

    it("does not send email when promo code is unsupported", async () => {
      const email = new RecordingEmailGateway();
      await expect(variant.prepare({
        ...sampleOrder,
        promoCode: "UNKNOWN",
      }, email)).rejects.toThrow("UNSUPPORTED_PROMO_CODE");
      expect(email.sent).toEqual([]);
    });

    it("does not turn email failure into success", async () => {
      const failure = new Error("EMAIL_PROVIDER_UNAVAILABLE");
      const email: EmailGateway = {
        async send() { throw failure; },
      };
      await expect(variant.prepare(sampleOrder, email))
        .rejects.toBe(failure);
    });
  });
}
```

These tests protect **one use-case contract**: quote, invoice text, and email remain consistent after splitting. They do not imply every email change must rerun implementation-level tax tests; that is why component-level tests at appropriate scopes complement workflow contracts.

### 6.3. Testing Promotion Policy Separately

```ts
describe("PromotionPolicy", () => {
  const policy = new PromotionPolicy();

  it("gives no discount without a promo code", () => {
    expect(policy.discountVnd(
      normalizeOrder({ ...sampleOrder, promoCode: null })
    )).toBe(0);
  });

  it("gives no discount below threshold", () => {
    expect(policy.discountVnd(
      normalizeOrder({
        ...sampleOrder,
        subtotalVnd: 199_999,
      })
    )).toBe(0);
  });

  it("gives 10 percent discount at threshold", () => {
    expect(policy.discountVnd(
      normalizeOrder({
        ...sampleOrder,
        subtotalVnd: 200_000,
      })
    )).toBe(20_000);
  });

  it("does not exceed maximum discount cap", () => {
    expect(policy.discountVnd(
      normalizeOrder({
        ...sampleOrder,
        subtotalVnd: 2_000_000,
      })
    )).toBe(100_000);
  });
});
```

When Marketing changes codes, thresholds, or caps, this test group verifies the **promotion policy** behaves properly. There is no need to instantiate an email gateway or renderer to run these tests.

### 6.4. Testing Tax and Rounding Separately

```ts
describe("TaxPolicy", () => {
  const policy = new TaxPolicy();

  it("calculates 10 percent for standard category", () => {
    expect(policy.taxVnd(225_000, "standard")).toBe(22_500);
  });

  it("calculates 5 percent for reduced category", () => {
    expect(policy.taxVnd(225_000, "reduced")).toBe(11_250);
  });

  it("rounds half-up to the nearest VND", () => {
    expect(policy.taxVnd(10_050, "standard")).toBe(1_005);
    expect(policy.taxVnd(10_055, "standard")).toBe(1_006);
  });

  it("rejects invalid taxable amounts", () => {
    for (const amount of [-1, 1.5, NaN, Infinity]) {
      expect(() => policy.taxVnd(amount, "standard"))
        .toThrow("INVALID_TAXABLE_AMOUNT");
    }
  });
});
```

In this lesson, the rounding rule is **explicitly specified** so two teams do not assume "normal rounding" means different things. Real tax regulations depend on law, transaction types, and currency units; do not apply the 10%/5% example as legal guidance.

### 6.5. Testing Renderer and Notifier by Their Own Contracts

```ts
describe("InvoiceRenderer", () => {
  it("renders lines accurately from calculated quote", () => {
    const order = normalizeOrder(sampleOrder);
    const quote = new OrderPricingService(
      new PromotionPolicy(),
      new TaxPolicy()
    ).quote(order);

    expect(new InvoiceRenderer().render(order, quote))
      .toContain("Tổng cộng: 247500 VND");
  });
});

describe("OrderConfirmationNotifier", () => {
  it("sends to the right recipient with content from quote", async () => {
    const email = new RecordingEmailGateway();
    const order = normalizeOrder(sampleOrder);
    const quote = new OrderPricingService(
      new PromotionPolicy(),
      new TaxPolicy()
    ).quote(order);

    await new OrderConfirmationNotifier(email).send(order, quote);
    expect(email.sent[0].to).toBe("an@example.test");
    expect(email.sent[0].body).toContain("247500 VND");
  });
});
```

These tests allow Finance to modify invoice layouts without understanding discount algorithms, and allow Communications to update subject/body copy without setting up tax policies. **Boundary tests** are still needed to ensure components integrate properly within the workflow.

## 7. Reading Change History to Find Change Vectors

A class does not become Divergent Change merely because a reviewer spots "many things." We need **evidence of independent reasons for modification**. Issue, pull request, commit, incident, and ownership history can help reveal these change vectors.

### 7.1. Hypothetical Change History Example

| Requirement/Issue | Decision Owner | Method Edited in Legacy Class | Change Group |
| --- | --- | --- | --- |
| Marketing added code SAVE10 | Promotion team | `calculateQuote` | Promotions |
| Legal changed tax rounding | Tax/Legal | `calculateQuote` | Tax |
| Finance requested adding a tax line | Accounting | `renderInvoice` and sometimes quote | Invoice |
| Customer Support changed confirmation copy | Customer Communications | `sendConfirmation` | Notifications |
| Reordered send-confirmation step after persistence | Product/Workflow owner | `prepare` | Use-case orchestration |

If these edits frequently happen independently, the old class has **multiple change vectors**. After splitting, each policy group can change inside its own module, while the workflow still changes when use-case step order changes.

### 7.2. How to Read Git History Meaningfully

When inspecting a suspect class:

1. Find commits/PRs editing the file across a meaningful product-lifecycle window.
2. Read the **intent of the change**, not just commit titles or line counts.
3. Group changes by cause: pricing, tax, formatting, communication, persistence, security, etc.
4. Identify which part of the class was edited per group and which parts tend to be touched together.
5. Check whether independent changes cause conflicts, regressions, or require reviewers who understand multiple domains.
6. Verify whether changes are genuinely independent or always move together due to a shared invariant.

A co-change statistic might show `OrderService.ts` frequently appearing in promotion, tax, and email commits. Yet that **does not by itself prove** the class needs splitting: the file might be a central application workflow legitimately updated for multiple features. Inspect **which methods/logic changed** and the actual rationale.

### 7.3. Change Vector Matrix

We can build a comparison matrix:

| Code Segment | Promotion Change | Tax Change | Invoice Change | Email Change | Workflow Change |
| --- | :---: | :---: | :---: | :---: | :---: |
| `OrderServiceBefore.calculateQuote` | ● | ● |  |  |  |
| `OrderServiceBefore.renderInvoice` |  |  | ● |  |  |
| `OrderServiceBefore.sendConfirmation` |  |  |  | ● |  |
| `OrderServiceBefore.prepare` |  |  |  |  | ● |
| `PromotionPolicy` after refactor | ● |  |  |  |  |
| `TaxPolicy` after refactor |  | ● |  |  |  |
| `InvoiceRenderer` after refactor |  |  | ● |  |  |
| `OrderConfirmationNotifier` after refactor |  |  |  | ● |  |
| `OrderConfirmationWorkflow` after refactor |  |  |  |  | ● |

The dots are **hypothetical illustrations**, not real repository data. A good matrix helps reveal when a component spans multiple independent change columns, yet should not become a rigid KPI asserting "each class may have only one dot."

## 8. Single Responsibility Principle: One Responsibility Is One Reason to Change

The **Single Responsibility Principle (SRP)** is often expressed as: a module should have **one reason to change**. In practice, "one reason" typically maps to one group of actors or one policy group owning a decision. It does not mean a class may only have one method or perform one statement.

In the example:

- Promotion policy changes when promo conditions, thresholds, caps, or campaigns change.
- Tax policy changes when rates, taxable bases, rounding, or tax categories change.
- Invoice renderer changes when document presentation and formatting change.
- Notifier changes when messages, channels, or notification contracts change.
- Workflow changes when use-case sequence or coordination policies change.

### "One Actor" Is Not an Absolute Class-Splitting Rule

Two teams may co-own one domain policy; one team may also maintain multiple modules. **Team organization does not automatically dictate class boundaries.** Use actors/stakeholders to understand reasons to change, then cross-check data, invariants, dependencies, and actual independence.

For example, if promotions and tax are always approved together, share a configuration source, always release on the same version, and have no independent change requirements, keeping a unified `OrderPricingPolicy` can make sense. Splitting into two classes merely because two departments have different names can increase coupling and ceremony without reducing risk.

### Distinguishing SRP from "One Class Per Method"

| Organization Style | Assessment |
| --- | --- |
| A class with 10 methods protecting one aggregate invariant | Can be very cohesive |
| Four classes, each forwarding one method with no real responsibility | Likely creates Middle Men |
| A service calculating tax, rendering invoices, and sending email | Multiple reasons to change; investigate |
| A workflow coordinating three policies and a notifier | Can be a single orchestration responsibility |
| Classes split by department despite sharing one rule | Potential over-fragmentation |

**Cohesion** matters more than size. Ask whether methods share data and invariants, change together for a single decision, and whether a reader can describe the class's role in one clear sentence.

## 9. Choosing Refactoring Techniques by Responsibility Group

### 9.1. Extract Class

Choose this when a group of data and behavior has **an independent reason to change** and forms a clear concept:

- Extract `renderInvoice` and related formatters into `InvoiceRenderer`.
- Extract templates, subjects, and channel selection into `OrderConfirmationNotifier`.
- Extract discount calculations into `PromotionPolicy`.

You do not need to move every field from the old class into the new one. Move only the data the new behavior group truly needs, keep caller APIs simple, and avoid exposing internal details.

### 9.2. Move Method

If a method currently sits in `OrderService` yet operates solely on a policy's data/configuration, move it to the class owning that knowledge—for example, moving `calculateDiscount` to `PromotionPolicy`. Before moving, inspect all callers and every field the method reads/writes.

### 9.3. Extract Function

If logic is small, pure, and has no independent state or lifecycle, a module function may suffice:

```ts
function calculateDiscountVnd(
  subtotalVnd: number,
  promoCode: string | null
): number {
  if (promoCode === null) return 0;
  if (promoCode !== "SAVE10") {
    throw new Error("UNSUPPORTED_PROMO_CODE");
  }
  if (subtotalVnd < 200_000) return 0;
  return Math.min(
    Math.floor(subtotalVnd * 1_000 / 10_000),
    100_000
  );
}
```

Such a function can be better than a class with an unnecessary constructor and interface. If promotions later need multiple campaigns, versions, tenants, and configuration, you can promote it to a policy object when that need genuinely arrives.

### 9.4. Introduce Parameter Object or Value Object

If methods pass around multiple related parameters like subtotal, discount, tax category, and currency, group them into a value object with explicit invariants. However, do not bundle data just to shrink parameter counts; identify the **domain concept** and its validation rules.

### 9.5. Separating Application Orchestration from Domain Policy

The workflow owns execution order and external dependencies; policies own pure decisions. If email sending fails, deciding whether to roll back a quote or retry is not `TaxPolicy`'s responsibility. Explicitly define side effects, idempotency, and retry behavior at the application/integration layer.

### 9.6. Do Not Split When Two Change Groups Are Not Yet Independent

If a method merely calls two short functions and both always update under the same requirement, extracting classes may only add interfaces and files. Splitting pays off when two policy groups must change independently and have separate contracts and tests.

### 9.7. Controlled Extraction Roadmap

1. Capture current behavior with tests.
2. Identify one change-vector group and its owner.
3. Extract the class/function for that group, preserving external signatures if needed.
4. Migrate callers one by one to the new abstraction.
5. Delete old logic to avoid two sources of truth.
6. Run contract/integration tests for the workflow and side effects.
7. Observe subsequent changes: is the new responsibility group actually less affected by unrelated reasons?

## 10. Measuring and Evaluating with Evidence

No single metric confirms Divergent Change. Combine **change history**, **dependency graphs**, **cohesion**, **test costs**, and **real defects**.

### 10.1. Change Dispersion and Co-Change

- **Change dispersion:** how many modules a single business requirement must edit to update one rule.
- **Co-change:** whether two files or methods frequently appear together in commits, and why.
- **Change vector:** a category of causes forcing a component to change, such as tax, promotion, invoice, or notification.

High co-change can indicate two parts are cohesive; it can also occur merely because they are edited together for a workflow. Read commits/PRs to tell whether **they change together for one reason or multiple independent reasons**.

### 10.2. Fan-In, Fan-Out, and Dependency Graph

A class with many callers (**fan-in**) is not automatically problematic; a widely used domain policy can be a valuable abstraction. A class with many dependencies (**fan-out**) is not automatically a smell if it is an application orchestrator.

Inspect:

- Which dependencies serve the same responsibility group?
- Does a change in a dependency force the class to change even though it does not own that policy?
- Is there a dependency used only in one method belonging to another reason group?
- Are there circular dependencies or inverted module imports hindering separation?

Dependency graphs help **locate areas to inspect**, while conclusions must rely on contracts and reasons to change.

### 10.3. Cohesion Metrics Such as LCOM

Cohesion metrics (such as LCOM — Lack of Cohesion of Methods) can suggest a class contains method groups sharing little data. However, LCOM has multiple formulas and does not understand **actors, policies, or reasons to change**. An application service with multiple collaborators coordinating one use case can score low on LCOM while still having a clear responsibility.

Do not use an LCOM threshold, method count, or field count to automatically create new classes. Interpret metrics alongside responsibility diagrams and edit history.

### 10.4. Testing and Fixture Setup Cost

If tax tests must initialize an email gateway, renderer, templates, and workflow just to test tax calculation, test boundaries may be flawed. Yet it is completely normal for a full integration test to wire all those dependencies. Distinguish:

- **Policy unit tests** should construct minimal inputs and check pure outputs.
- **Workflow tests** need fake collaborators to verify coordination order.
- **Integration tests** test adapters, DBs, or email providers at real boundaries.

An extracted policy is valuable when it is easy to test independently **without losing integration tests that guard the workflow**.

### 10.5. Signals Are Meaningful Only When Tied to Questions

| Signal | Can Help Answer | Cannot Conclude Alone |
| --- | --- | --- |
| A class edited by multiple independent issue groups | Are there multiple change vectors? | That the class must definitely be split |
| A method frequently edited in both tax and promo PRs | Are two policies entangled? | That they must always be two classes |
| Many callers calculating the same predicate | Is there Duplicate Code / Shotgun Surgery? | That all callers share one use case |
| High LCOM or separated method clusters | Are there weakly related method groups? | That domain boundaries are already clear |
| Testing one policy requires constructing many adapters | Is there unnecessary test coupling? | That all dependencies must leave integration tests |
| Module count per change drops after refactoring | Did dispersion decrease? | That the new design is definitely better if new coupling appeared |

**Post-refactor evaluation** should look at subsequent changes: when Marketing edits promotions, are `TaxPolicy` / `InvoiceRenderer` opened unnecessarily? When Finance updates the invoice, do promotion tests need editing? That is better evidence than counting newly created classes.

## 11. Cases Easy to Misdiagnose

### 11.1. Application Service with Many Collaborators Yet One Responsibility

A workflow may call pricing, repository, event publisher, and notification. If all those steps serve **one order-confirmation use case** and the workflow only coordinates order—without defining tax rules or email copy—it can have strong cohesion.

Do not split a workflow into four application services just so each class has one dependency. Splitting adds value only when parts have distinct lifecycles, APIs, or reasons to change.

### 11.2. Aggregate with Many Behaviors Protecting Shared Invariants

An `Order` may have methods to add lines, change addresses, confirm, cancel, and compute totals. Despite having many methods, they may all protect the state and invariants of **one order**. Do not scatter those methods across different services if doing so makes invariants harder to enforce.

### 11.3. Multiple Stakeholder Groups Sharing One Unified Policy

Marketing and Finance may jointly approve a pricing campaign. If conditions change together and form a single unified policy, do not split the class merely because two departments have different names. SRP is about **reasons to change**, not rigid org charts.

### 11.4. Adapter Changing for Multiple External Contracts

An adapter may need edits when a vendor API updates payloads, auth, versions, or retries. All those edits belong to the **vendor integration responsibility**. They do not create Divergent Change if owned by the same integration boundary. Conversely, if the adapter also contains tax policy, invoice rendering, and notification logic, re-examine it.

### 11.5. Auto-Generated or Schema-Driven Code

Generated files change whenever schemas or generators update; large method counts do not reflect manual design choices. Do not apply Extract Class inside generated files. Locate **the source schema, generator, and boundary mapping** to edit at the proper owner.

### 11.6. One Class Changing for Many Requests Under One Reason

If a class is edited repeatedly for different promotional codes, that may be a single **promotion change group** rather than multiple responsibilities. Issue count does not equal reason count. Classify by change content and rule ownership.

### 11.7. Many Classes Changing Together for One Requirement

That could be Shotgun Surgery, yet it could also be a schema/contract evolving across layers. If each class merely translates, stores, or presents the same data under its own contract, an increased file count does not prove duplicated policy.

### 11.8. A Large Class Whose Parts Are Strongly Coupled

If methods share many invariants and state, splitting them may produce messy internal APIs, excessive parameter passing, and widened transaction boundaries. The class might belong together and benefit more from **Extract Function** for long blocks rather than Extract Class.

## 12. Splitting Patterns That Easily Create New Code Smells

### 12.1. One Class Per Method

`PromotionDiscountCalculator`, `TaxAmountCalculator`, and `InvoiceLineLabelFormatter` can help when each has a distinct policy/lifecycle. Creating three classes merely to forward one line `return helper(...)` breeds Middle Men and raises abstraction counts without reducing reasons to change.

### 12.2. Splitting by Department Name Instead of Domain Responsibility

Avoid creating `MarketingService`, `FinanceService`, and `LegalService` simply because those departments participate in the project. One group can own multiple policies; one policy can require multi-team sign-off. Name after **business concepts and behavior**, not HR charts.

### 12.3. Dumping All Policies Into a PolicyManager

Splitting `OrderService` into `OrderPolicyManager` while keeping promotions, tax, invoices, and email inside it only renames the problem. If the manager still has multiple independent reasons to change, it remains divergent.

### 12.4. Moving Logic Into Global Utilities

`OrderUtils.calculateTaxAndDiscountAndFormatInvoice(...)` shrinks the old class, yet creates an unowned utility module with tangled dependencies callable from anywhere. Utilities suit small pure calculations, not dumping grounds for extracted logic.

### 12.5. Keeping Old and New Copies Running in Parallel

After creating `TaxPolicy`, if `OrderService` retains its own tax formula for a legacy flow, two sources of truth remain. Keep a time-boxed compatibility bridge only if necessary; migrate callers and delete the legacy implementation once safe.

### 12.6. Splitting Policies While Letting Workflow Know All Details

If the workflow reads basis points, promo thresholds, date formats, and email templates to assemble everything itself, knowledge still leaks into the orchestration layer. The workflow should **invoke meaningful APIs** and coordinate results rather than assembling policies itself.

### 12.7. Injecting Every Dependency Into the Constructor

A constructor taking 15 collaborators often signals the class still does too much. Do not solve this by wrapping all dependencies into one omnibus interface; analyze reason-to-change groups and draw meaningful boundaries.

### 12.8. Creating Abstractions for Hypothetical Future Needs

A system with one invoice format and one simple tax policy likely does not need hierarchies, plugin registries, or strategy factories yet. Keep functions/classes appropriately small; extend when **real variants** and clear contracts arise.

### 12.9. Splitting Classes While Sharing Uncontrolled Mutable State

If `InvoiceRenderer` and `TaxPolicy` both read/mutate a shared mutable `OrderServiceContext`, they remain tightly coupled and execution order can alter outcomes. Prefer clear inputs/outputs, immutable value objects, or explicitly defined ownership.

### 12.10. Splitting by Technical Layer Instead of Reason to Change

Moving methods into `services/`, `helpers/`, and `utils/` can tidy folders without creating cohesion. A class inside a "services" folder can still bundle three independent policies; a domain module may need several functions serving the same responsibility.

### 12.11. Deleting Old Tests Because the Old Class Disappeared

Tests guarding promo formulas, tax rounding, and invoice formats still need to live in the new homes. Deleting tests merely because class names changed drops contracts. **Migrate tests alongside responsibilities** and keep workflow contract tests.

### 12.12. Splitting Responsibilities While Changing Business Rules Simultaneously

Changing discount formulas, tax rules, templates, and applying Extract Class in one step makes test failures hard to diagnose. Whenever possible, separate behavior-preserving refactoring from approved policy changes; if they must ship in the same release, organize diffs and tests clearly.

## 13. Case Exercises: Identifying Reason-to-Change Groups

### Scenario A — One Class Edited by Three Teams

`CustomerProfileService` contains name normalization, identity document verification, and welcome email generation. Data edits name normalization, Compliance edits verification, and Marketing edits emails. Changes are typically independent.

**Question:** Are there signs of Divergent Change? How should it be split?

Hint: There are three clear change vectors. You can extract `ProfileNormalizer`, `IdentityVerificationPolicy`, and `WelcomeMessageNotifier`, leaving an application workflow to coordinate. However, if verification and normalization protect a single specific domain invariant together, check ownership before splitting.

### Scenario B — One Use Case Modifying Five Files

When a customer changes their shipping address, the API DTO, application service, domain method, repository mapper, and audit event all change. Each file translates/persists a different contract part; no business formula is duplicated.

**Question:** Can we conclude Divergent Change just because the PR touched five files?

Hint: No. That can be legitimate cross-boundary coordination for one use case. Look for a specific class with multiple independent reasons to change or a duplicated rule, rather than relying on total file count.

### Scenario C — Tax and Promotions Always Release Together

A small system has only one pricing package. Every new campaign, Marketing and Tax jointly approve a single rule set; tax rates only vary by campaign and are never reused independently.

**Question:** Must `PromotionPolicy` and `TaxPolicy` be split?

Hint: No. If both parts share an owner, lifecycle, reason to change, and invariants, one combined pricing policy can be appropriate. Do not split by department names if no real boundary exists.

### Scenario D — Changing Invoice Template Breaks Tax Tests

After editing `InvoiceRenderer`, tax tests fail because they all run through a large `OrderService` and share a fixture containing an email gateway. No tax formula changed.

**Question:** What might this indicate?

Hint: Test coupling may reflect mixed responsibilities or tests not properly separated at unit/contract levels. After splitting, tax policy tests should not need a renderer/email gateway; workflow tests still check integration. Diagnose the specific cause rather than deleting failing tests.

### Scenario E — A Class with Many Methods Sharing Invariants

`ShoppingCart` has 25 methods for adding/removing items, applying coupons, computing subtotals, and enforcing quantity limits. All protect cart invariants and usually change together when the cart model evolves.

**Question:** Is this Divergent Change because it has many methods?

Hint: Insufficient evidence. This can be a cohesive aggregate. Check whether methods share reasons to change and state ownership; do not split merely to shrink method count.

### Scenario F — Single-Method Class with Multiple Reasons to Change

`OrderExportService.export(order)` is an 80-line method that picks an accounting schema, converts currency, masks private fields, and builds CSV. Requirements from Accounting, Finance, and Privacy frequently change independently.

**Question:** Can a single method exhibit Divergent Change?

Hint: Yes. One long method can hold multiple policies and change vectors. You may need Extract Class/Function for each group; method count is not the deciding criterion.

### Scenario G — Marketing Edits One Class Frequently

`PromotionPolicy` is edited 20 times in a month to add promo codes. No other group edits it, and every change belongs to the same promotion policy.

**Question:** Do many commits prove Divergent Change?

Hint: No. This may be one responsibility with high change cadence, not multiple independent reasons. Check whether distinct policy groups are mixed; if not, keep the class and consider data-driven campaign modeling.

### Scenario H — Orchestration Class with Many Collaborators

`OrderConfirmationWorkflow` calls pricing, renderer, and notifier. It contains no formulas, templates, or provider-specific logic; it only defines call order and error handling.

**Question:** Should the workflow be split into three application services?

Hint: Not automatically. It may own one use-case orchestration responsibility. Split only if a workflow segment has an independent lifecycle/contract/owner or becomes unmanageably complex.

### Scenario I — Multiple Places Checking Tax Independently

Checkout, invoice generation, and revenue reports all calculate tax using a 10% formula. Every time rounding changes, all three must be edited.

**Question:** Is this Divergent Change or Shotgun Surgery?

Hint: The classes appear to duplicate the same decision; that is a sign of Shotgun Surgery / duplicate policy. If one class holds multiple distinct formulas that change independently across tax, promotion, and invoice teams, that is Divergent Change. Both smells can co-occur, yet they are not synonymous.

### Scenario J — Renderer Needs a New Tax Field

New tax law requires invoices to show a tax-type code. Tax policy returns extra metadata, the quote contract expands, the renderer adds a line, the API response changes, and tests update.

**Question:** Does multiple components changing contradict separating by SRP?

Hint: No. A business change can cause **multiple related contracts** to evolve. What to avoid is letting the renderer recalculate rates or the API decide tax categories; each layer consumes data provided by its rightful owner.

### Scenario K — Splitting by Department Creates Forwarding Classes

The team creates `MarketingService` just calling `PromotionPolicy`, `FinanceService` just calling `InvoiceRenderer`, and `SupportService` just calling `Notifier`. These services add no permissions, lifecycle, or distinct contracts.

**Question:** What likely happened?

Hint: Splitting along an org chart created Middle Men. If there is no reason to keep facades, callers can invoke meaningful APIs directly. Team ownership can be managed through module/repository responsibility without forwarding classes.

### Scenario L — One Change Causes Two Teams to Edit the Same Method

Tax and promotions both edit `OrderPricingService.quote` because a new rule states promotions reduce the taxable base. Both policies keep their own formulas, while `quote` owns composition ordering.

**Question:** Do two teams touching one class prove the boundary is wrong?

Hint: Not necessarily. If the change is **a new composition rule** between discount and taxable base, `OrderPricingService` may be the right owner. If two teams frequently edit unrelated blocks in the same class for separate reasons, split further or revisit contracts.

## 14. Review Checklist: Does This Class Have Multiple Reasons to Change?

### A. Gathering Evidence

- Have **the distinct requirement groups** and the policies they own been explicitly listed?
- Did you read issues/PRs/commits by change content rather than just counting file edits?
- Is the class edited for multiple independent reasons, or do multiple requests actually belong to one policy?
- Are edits concentrated in distinct groups of methods/data?
- Have bugs or regressions occurred where one group's edit broke another's?

### B. Checking Cohesion and Dependencies

- Do methods protect shared invariants or a single domain concept?
- Can a part be extracted without passing excessive state, widening transactions, or introducing circular dependencies?
- Do collaborators belong to independent reasons to change?
- Does the class perform legitimate orchestration, or does it embed policy, formatting, and I/O?
- Could functions/value objects replace classes where no separate state/lifecycle exists?

### C. Protecting Behavior

- Have characterization tests recorded outputs, validation, rounding, and side effects prior to splitting?
- Can policy tests run independently without booting renderers, email gateways, or repositories?
- Do workflow tests protect coordination sequence and collaborator error handling?
- Are API contracts and document formats preserved across implementation changes?
- Is behavior-preserving refactoring separated from new policy changes?

### D. Evaluating Results

- When Marketing changes promotions, are `TaxPolicy` and `InvoiceRenderer` spared unnecessary edits?
- When Legal changes tax, do email templates stay untouched?
- When Finance updates layouts, do pricing tests avoid setting up notifications?
- Does the workflow retain one clear orchestration responsibility?
- Have you avoided over-fragmentation, Middle Men, new God Classes, and duplicated policies?
- Are conclusions grounded in **reasons to change, history, and tests**, rather than counts of classes, methods, or PR files?

**Key takeaway:** Divergent Change signals that a class/module must change due to **multiple responsibility groups with independent cadences and reasons**. Find change vectors from history, identify each policy's owner, and extract truly independent groups. Keep workflows coordinating valid steps, keep aggregates protecting invariants, and keep tests at every boundary. Good design does not necessarily mean fewer classes; it ensures a change impacts only the components that have **a legitimate reason to change alongside it**.
