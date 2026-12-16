# Isolating Technical Details from Business Rules When Needed

An **order creation** use case has to read tax configuration, call a pricing service, transfer funds through a payment gateway, write the order to a database, and send a notification. Everything is placed in one **OrderService** class. When the payment provider changes its API, the team edits `OrderService`; when tax calculation rules change, they edit `OrderService`; when notification formatting changes, they edit the same class again. A single component with multiple independent reasons to change makes maintenance unpredictable.

This is a candidate for **Divergent Change (multiple reasons to change)**: a module or class impacted by multiple distinct kinds of changes, each originating from a separate group of requirements or policy source. A frequent sign is that one class contains sections serving different change drivers: tax, payment, persistence, notification, and presentation.

This lesson belongs to the **Multiple Reasons to Change** chapter of the Code Smell module. The focus is on **isolating technical details from business rules when needed**. We will distinguish Divergent Change from Shotgun Surgery, identify who or what drives change, use ports/adapters, policies, and pure functions to place responsibilities properly, and verify with tests and change history.

A long class or a class with many dependencies is not automatically Divergent Change. A use case can coordinate multiple collaborators and still hold one unified reason to change: **the business workflow of the use case itself**. Conversely, a short class can suffer from multiple reasons to change if it mixes independent rules.

## Learning Objectives

After this lesson, you can:

1. Identify Divergent Change through multiple independent requirement groups forcing edits to one module.
2. Distinguish Divergent Change from Shotgun Surgery, Large Class, Feature Envy, and Data Clumps.
3. Identify actors, policies, change drivers, and technical boundaries for each piece of code.
4. Separate business rules from SDKs, databases, HTTP, filesystems, and serialization using ports/adapters when there is real benefit.
5. Design a use case that coordinates multiple dependencies without turning it into the owner of every implementation detail.
6. Write specification tests proving provider changes do not alter business rules and policy changes do not force adapter edits.
7. Evaluate abstraction costs, compatibility, side effects, and migrations prior to refactoring.

## 1. Divergent Change: One Module, Many Reasons to Edit

~~~typescript
class OrderService {
  calculateTax(order: Order): number { /* ... */ }
  applyDiscount(order: Order): number { /* ... */ }
  chargeCard(order: Order): Promise<void> { /* ... */ }
  saveToSql(order: Order): Promise<void> { /* ... */ }
  sendReceipt(order: Order): Promise<void> { /* ... */ }
  formatConfirmation(order: Order): string { /* ... */ }
}
~~~

These methods appear together in the order flow, yet they do not necessarily share one reason to change:

- Tax rules change per tax policy.
- Discount rules change per promotional policy.
- Payment providers change APIs per technical contract.
- Databases change schemas per storage design.
- Receipt content changes per product/locale.
- The ordering workflow may change sequence or coordination conditions.

If all of them live inside `OrderService`, every change can drag this class in even when other parts are unrelated.

### 1.1. Defining by Cause of Change

Divergent Change is not determined by method count or line count. Ask:

> Which independent types of requirements force opening and editing this same module?

| Cause of Change | Code Area Modified | Reasonable Owner Might Be |
| --- | --- | --- |
| Tax rate / taxability conditions | `calculateTax` | TaxPolicy / domain module |
| Discount campaigns | `applyDiscount` | DiscountPolicy |
| Provider changes API | `chargeCard` | Payment adapter |
| DB changes schema | `saveToSql` | Repository adapter |
| Email template / locale changes | `sendReceipt` / `formatConfirmation` | Notification / presentation |
| Checkout step order changes | orchestration | `PlaceOrder` use case |

This table is an initial hypothesis, not a mandate to create six classes. Some rules may belong to the same policy; some adapters may not yet need separate abstractions if there is a single stable detail causing no coupling.

### 1.2. A Use Case Coordinating Many Things Is Not Automatically a Smell

A **PlaceOrder** use case might invoke:

1. cart validation;
2. total calculation;
3. inventory reservation;
4. payment processing;
5. order persistence;
6. event emission.

That can still represent one responsibility: **executing the order-placement flow per the application contract**. What is suspect is when the use case also knows SQL details, provider field names, JSON formatting, email escaping, and tax formulas that do not belong to it.

Distinguish coordinating a workflow from owning every policy and technical detail in that workflow.

## 2. Distinguishing Divergent Change from Shotgun Surgery

- **Divergent Change:** multiple different kinds of requirements change one module/class.
- **Shotgun Surgery:** one kind of requirement change forces edits across many modules/classes in different places.

~~~mermaid
flowchart TD
  subgraph DC["Divergent Change"]
    TAX["Tax change"] --> ONE["OrderService"]
    PAY["Payment provider swap"] --> ONE
    DB["DB schema change"] --> ONE
    MAIL["Email template change"] --> ONE
  end
  subgraph SS["Shotgun Surgery"]
    RULE["One tax rule changes"] --> A["Checkout"]
    RULE --> B["Invoice"]
    RULE --> C["Subscription"]
    RULE --> D["AdminReport"]
  end
~~~

| Criterion | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Direction of impact | Many causes → one module | One cause → many modules |
| Symptom | One class has multiple independent responsibility groups | One rule is copied/scattered |
| Question | Why does this class change for so many unrelated things? | Why does one change require editing so many places? |
| Helpful techniques | Extract Class/Module, Move Method, Ports and Adapters, split policies | Move Method, Extract Function, centralize rules, remove duplication |
| Risk when done poorly | Too many classes or needlessly splitting workflows | Creating a shared facade without centralizing the rule |

One system can exhibit both: `OrderService` carries multiple reasons to change while the tax formula is also duplicated in `InvoiceService` and `SubscriptionService`.

### 2.1. A Test with a Concrete Change

Suppose the requirement is **switching payment providers**:

- If only `PaymentAdapter` and composition root wiring need edits, the technical boundary is well isolated.
- If `OrderService` must be edited to change endpoints, provider field names, and response parsing, integration details are leaking into the use case.
- If ten services also need editing because each calls the SDK directly, Shotgun Surgery / provider coupling is also present.

Do not merely count files. Read diffs to identify the reason behind each edit.

## 3. Before Refactoring: OrderService Bundles Both Business Logic and Infrastructure

Example assumptions:

- Orders have subtotals in non-negative integer VND.
- Tax rates and discount amounts are passed as validated policy inputs.
- Fees and totals must be safe integers under this learning contract.
- The payment gateway can accept or decline transactions.
- The repository persists the order after payment confirmation.
- Receipts are sent after the order is saved.
- An idempotency key is passed to the payment port; true exactly-once behavior depends on provider and storage contracts and cannot be inferred from the key name alone.

This is a simplified model for analyzing boundaries. Real systems may need `Money`, currencies, rounding, transactions, authorization, fraud checks, reservations, and handling uncertain states.

### 3.1. Technical Contracts Being Called Directly

~~~typescript
interface RawPaymentSdk {
  createCharge(input: {
    account_ref: string;
    amount_minor: number;
    request_token: string;
  }): Promise<{
    state: "ok" | "declined";
    charge_ref?: string;
    reason?: string;
  }>;
}

interface SqlClient {
  execute(
    sql: string,
    parameters: ReadonlyArray<unknown>
  ): Promise<void>;
}

interface MailSdk {
  sendMessage(input: {
    recipient_email: string;
    subject_line: string;
    html_body: string;
  }): Promise<void>;
}
~~~

These interfaces simulate external contracts. Field names like `account_ref`, `amount_minor`, `request_token`, `recipient_email`, and `html_body` are provider-specific details that should not casually become domain vocabulary.

### 3.2. Legacy Class Combining Multiple Reasons to Change

~~~typescript
type OrderDraft = Readonly<{
  orderId: string;
  customerEmail: string;
  paymentAccountRef: string;
  subtotalVnd: number;
}>;

type PlacedOrder = Readonly<{
  orderId: string;
  subtotalVnd: number;
  taxVnd: number;
  discountVnd: number;
  totalVnd: number;
  chargeRef: string;
}>;

class OrderServiceBefore {
  constructor(
    private readonly paymentSdk: RawPaymentSdk,
    private readonly sql: SqlClient,
    private readonly mail: MailSdk
  ) {}

  async place(
    draft: OrderDraft,
    taxRateBasisPoints: number,
    discountVnd: number,
    requestToken: string
  ): Promise<PlacedOrder> {
    if (
      !Number.isSafeInteger(draft.subtotalVnd) ||
      draft.subtotalVnd < 0
    ) {
      throw new Error("INVALID_SUBTOTAL");
    }

    if (
      !Number.isSafeInteger(taxRateBasisPoints) ||
      taxRateBasisPoints < 0
    ) {
      throw new Error("INVALID_TAX_RATE");
    }

    if (
      !Number.isSafeInteger(discountVnd) ||
      discountVnd < 0 ||
      discountVnd > draft.subtotalVnd
    ) {
      throw new Error("INVALID_DISCOUNT");
    }

    const taxVnd = Math.floor(
      draft.subtotalVnd * taxRateBasisPoints / 10_000
    );

    const totalVnd =
      draft.subtotalVnd - discountVnd + taxVnd;

    if (!Number.isSafeInteger(totalVnd)) {
      throw new Error("TOTAL_OVERFLOW");
    }

    const payment = await this.paymentSdk.createCharge({
      account_ref: draft.paymentAccountRef,
      amount_minor: totalVnd,
      request_token: requestToken
    });

    if (payment.state !== "ok") {
      throw new Error(
        "PAYMENT_DECLINED:" + (payment.reason ?? "UNKNOWN")
      );
    }

    const chargeRef = payment.charge_ref;
    if (typeof chargeRef !== "string" || chargeRef === "") {
      throw new Error("INVALID_PAYMENT_RECEIPT");
    }

    await this.sql.execute(
      "INSERT INTO orders (id, subtotal, tax, discount, total, charge_ref) VALUES (?, ?, ?, ?, ?, ?)",
      [
        draft.orderId,
        draft.subtotalVnd,
        taxVnd,
        discountVnd,
        totalVnd,
        chargeRef
      ]
    );

    await this.mail.sendMessage({
      recipient_email: draft.customerEmail,
      subject_line: "Đơn hàng đã được tạo",
      html_body: "<p>Đơn " + draft.orderId + " đã được tạo.</p>"
    });

    return {
      orderId: draft.orderId,
      subtotalVnd: draft.subtotalVnd,
      taxVnd,
      discountVnd,
      totalVnd,
      chargeRef
    };
  }
}
~~~

This class can be forced to change by at least four change groups:

- Tax/discount calculation policies.
- Payment SDK contract changes.
- SQL schema or database changes.
- Email provider/template changes.

Be careful, though: `place()` can still play a valid orchestration role. The problem is that it knows each SDK's and schema's details while also owning un-isolated policy calculations.

### 3.3. Legacy Dependency Diagram

~~~mermaid
flowchart TD
  UC["OrderServiceBefore"] --> TAX["Tax calculation"]
  UC --> DISC["Discount validation"]
  UC --> SDK["RawPaymentSdk"]
  UC --> SQL["SqlClient / SQL schema"]
  UC --> MAIL["MailSdk / HTML"]
~~~

The use case depends on both business contracts and implementation contracts. When an SDK changes, the class must change even though the business order-placement sequence has not changed.

## 4. Before Splitting, Identify Who Owns Each Rule

| Part Inside `place()` | Responsibility Type | Suitable Candidate Location |
| --- | --- | --- |
| Validate subtotal, discount, tax rate | Domain invariants/validation | Factory, value object, or domain policy |
| Calculate tax per policy | Tax policy / domain service | Tax module or domain policy |
| Calculate discount per campaign | Discount policy | Promotion module |
| Calculate order total | Domain calculation | `Order`/`OrderPricing` or domain function |
| Map fields to payment SDK | Payment adapter | Infrastructure adapter |
| SQL INSERT and schema mapping | Order repository adapter | Infrastructure |
| Email subject/HTML | Notification/presenter | Notification adapter/template |
| Order of payment, saving, sending receipt | Workflow | `PlaceOrder` use case |

This table is not a rigid blueprint. For example, tax and discount may belong to the same pricing policy if they share an owner and lifecycle. A total calculation may belong on `Order` if `Order` invariants own it. Split only where real change boundaries exist.

### 4.1. Distinguishing Policy from Mechanism

- **Policy** answers: how is it calculated, which conditions hold?
- **Mechanism/adapter** answers: which system is called, via what protocol, where is it stored?
- **Use case** answers: which steps happen, in what sequence, with what outcomes and errors?

A tax policy change should not force SQL edits. An SDK change should not force tax formula edits. A workflow ordering change can legitimately cause the use case to change.

### 4.2. Do Not Create One Class Per Method

If a class has three methods—`calculateTax`, `calculateDiscount`, `calculateTotal`—you do not automatically need three classes. If all three belong to one pricing policy with the same owner, a module of pure functions or a small service can be clearer.

The goal is isolating independent reasons to change, not maximizing file counts.

## 5. Isolating Technical Details with Ports and Adapters

A **port** is the contract the use case needs; an **adapter** implements that contract using a specific technology or provider. The use case depends on the port, while the adapter translates external contracts.

### 5.1. Payment Port

~~~typescript
type ChargeRequest = Readonly<{
  accountRef: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

type ChargeReceipt = Readonly<{
  chargeRef: string;
}>;

interface PaymentPort {
  charge(request: ChargeRequest): Promise<ChargeReceipt>;
}
~~~

The use case does not need to know `account_ref` or `request_token`. It needs a `ChargeRequest` expressed in the application's language.

### 5.2. Adapter for the Legacy SDK

~~~typescript
class LegacyPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: RawPaymentSdk) {}

  async charge(
    request: ChargeRequest
  ): Promise<ChargeReceipt> {
    if (
      !Number.isSafeInteger(request.amountVnd) ||
      request.amountVnd < 0
    ) {
      throw new Error("INVALID_CHARGE_AMOUNT");
    }

    const response = await this.sdk.createCharge({
      account_ref: request.accountRef,
      amount_minor: request.amountVnd,
      request_token: request.idempotencyKey
    });

    if (response.state !== "ok") {
      throw new Error(
        "PAYMENT_DECLINED:" + (response.reason ?? "UNKNOWN")
      );
    }

    if (
      typeof response.charge_ref !== "string" ||
      response.charge_ref.trim() === ""
    ) {
      throw new Error("INVALID_PAYMENT_RECEIPT");
    }

    return Object.freeze({
      chargeRef: response.charge_ref
    });
  }
}
~~~

The adapter's reason to change is when the provider contract changes. It translates fields and errors into the internal contract. When switching to another provider, a new adapter can be created while the use case still receives `PaymentPort`.

**Example limitation:** `amount_minor` is assumed to share the same unit and scale as integer VND. Many providers represent money in currency-specific minor units; real adapters must convert according to verified currency/scale rules rather than passing numbers blindly.

### 5.3. Repository Port and Adapter

~~~typescript
interface OrderRepository {
  save(order: PlacedOrder): Promise<void>;
}

class SqlOrderRepository implements OrderRepository {
  constructor(private readonly sql: SqlClient) {}

  async save(order: PlacedOrder): Promise<void> {
    await this.sql.execute(
      "INSERT INTO orders (id, subtotal, tax, discount, total, charge_ref) VALUES (?, ?, ?, ?, ?, ?)",
      [
        order.orderId,
        order.subtotalVnd,
        order.taxVnd,
        order.discountVnd,
        order.totalVnd,
        order.chargeRef
      ]
    );
  }
}
~~~

When the schema changes, mapping and SQL inside `SqlOrderRepository` absorb the change. Yet a real repository may need transactions, unique constraints, optimistic locking, and persistence error handling; this example only illustrates the boundary without claiming transactional guarantees.

### 5.4. Notification Port

~~~typescript
type ReceiptMessage = Readonly<{
  recipient: string;
  orderId: string;
  totalVnd: number;
}>;

interface ReceiptNotifier {
  sendReceipt(message: ReceiptMessage): Promise<void>;
}
~~~

The email adapter handles HTML templates, provider fields, and SDK calls. If switching from email to SMS, the use case can keep using the port if `ReceiptNotifier`'s contract is defined appropriately. If delivery channel requirements diverge significantly, split ports by specific capability rather than creating an overly broad interface.

## 6. Isolating Business Rules Into Testable Policies

Extracting adapters alone does not solve tax/discount coupling. These are business rules that deserve dedicated ownership if they change independently.

### 6.1. Pricing Input and Output

~~~typescript
type PricingInput = Readonly<{
  subtotalVnd: number;
  taxRateBasisPoints: number;
  discountVnd: number;
}>;

type PricingResult = Readonly<{
  subtotalVnd: number;
  taxVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;
~~~

### 6.2. A Pure Function Under Lesson Assumptions

~~~typescript
function calculatePricing(
  input: PricingInput
): PricingResult {
  const {
    subtotalVnd,
    taxRateBasisPoints,
    discountVnd
  } = input;

  if (
    !Number.isSafeInteger(subtotalVnd) ||
    subtotalVnd < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (
    !Number.isSafeInteger(taxRateBasisPoints) ||
    taxRateBasisPoints < 0
  ) {
    throw new Error("INVALID_TAX_RATE");
  }

  if (
    !Number.isSafeInteger(discountVnd) ||
    discountVnd < 0 ||
    discountVnd > subtotalVnd
  ) {
    throw new Error("INVALID_DISCOUNT");
  }

  const taxVnd = Math.floor(
    subtotalVnd * taxRateBasisPoints / 10_000
  );

  const totalVnd =
    subtotalVnd - discountVnd + taxVnd;

  if (!Number.isSafeInteger(taxVnd) ||
      !Number.isSafeInteger(totalVnd)) {
    throw new Error("PRICING_OVERFLOW");
  }

  return Object.freeze({
    subtotalVnd,
    taxVnd,
    discountVnd,
    totalVnd
  });
}
~~~

This is a pure function: identical valid inputs produce identical outputs, with no SDK/DB/clock calls and no side effects. It can be tested in isolation.

**Academic limitation:** `floor(subtotal × basisPoints / 10,000)` is an illustrative rule. A real system must verify whether tax applies to subtotal or post-discount amounts, rounding rules, exemptions, currency, and order of application. Do not treat this example as tax advice or real financial policy.

### 6.3. When Should a Policy Be a Class?

If a policy needs collaborators with lifecycles, validated configuration, or domain data dependencies, a class/interface may make sense:

~~~typescript
interface PricingPolicy {
  calculate(draft: OrderDraft): PricingResult;
}

class DefaultPricingPolicy implements PricingPolicy {
  constructor(
    private readonly taxRateBasisPoints: number,
    private readonly discountVnd: number
  ) {}

  calculate(draft: OrderDraft): PricingResult {
    return calculatePricing({
      subtotalVnd: draft.subtotalVnd,
      taxRateBasisPoints: this.taxRateBasisPoints,
      discountVnd: this.discountVnd
    });
  }
}
~~~

A simple policy does not need a class just so it can be mocked. Pure functions are often easier to test. Conversely, if multiple policies are selected by country/customer type and represent a real extension point, an interface/Strategy can be the right contract.

## 7. The Use Case After Refactoring: Orchestrating Without Knowing SDK Details

We keep a `PlaceOrder` class to run the workflow, injecting ports and policies through the constructor.

~~~typescript
type OrderDraft = Readonly<{
  orderId: string;
  customerEmail: string;
  paymentAccountRef: string;
  subtotalVnd: number;
}>;

type PlacedOrder = Readonly<{
  orderId: string;
  subtotalVnd: number;
  taxVnd: number;
  discountVnd: number;
  totalVnd: number;
  chargeRef: string;
}>;

class PlaceOrder {
  constructor(
    private readonly pricing: PricingPolicy,
    private readonly payment: PaymentPort,
    private readonly orders: OrderRepository,
    private readonly notifier: ReceiptNotifier
  ) {}

  async execute(
    draft: OrderDraft,
    idempotencyKey: string
  ): Promise<PlacedOrder> {
    const pricing = this.pricing.calculate(draft);

    const charge = await this.payment.charge({
      accountRef: draft.paymentAccountRef,
      amountVnd: pricing.totalVnd,
      idempotencyKey
    });

    const placed: PlacedOrder = Object.freeze({
      orderId: draft.orderId,
      subtotalVnd: pricing.subtotalVnd,
      taxVnd: pricing.taxVnd,
      discountVnd: pricing.discountVnd,
      totalVnd: pricing.totalVnd,
      chargeRef: charge.chargeRef
    });

    await this.orders.save(placed);

    await this.notifier.sendReceipt({
      recipient: draft.customerEmail,
      orderId: placed.orderId,
      totalVnd: placed.totalVnd
    });

    return placed;
  }
}
~~~

The use case still knows the sequence: price → pay → save order → send receipt. That is workflow responsibility. It does not know:

- Whether the provider SDK uses `account_ref` or `accountId`.
- What the SQL table is named or how many placeholders it uses.
- Whether the email provider expects `html_body` or `content`.
- How HTML escaping is performed.

### 7.1. Dependency Diagram After Refactoring

~~~mermaid
flowchart TD
  APP["PlaceOrder use case"] --> PRICE["PricingPolicy"]
  APP --> PAY["PaymentPort"]
  APP --> REPO["OrderRepository"]
  APP --> NOTICE["ReceiptNotifier"]
  PAY -. implemented by .-> PAD["LegacyPaymentAdapter"]
  REPO -. implemented by .-> SQL["SqlOrderRepository"]
  NOTICE -. implemented by .-> MAIL["EmailReceiptAdapter"]
  PRICE -. implemented by .-> PR["DefaultPricingPolicy"]
  PAD --> SDK["Payment SDK"]
  SQL --> DB["Database"]
  MAIL --> EMAIL["Email SDK"]
~~~

The use case depends on contracts; adapters depend on external technologies. This is the desired dependency direction in an appropriate ports-and-adapters design.

Not every system needs four new interfaces. In a small codebase, one stable adapter or pure function may suffice. Add a port when it genuinely isolates change or represents a meaningful application contract.

## 8. Do Not Confuse Isolating Technical Details with Infinite Splitting

A poor refactoring creates one class per method:

- `TaxCalculator` only calls `calculateTax`.
- `DiscountCalculator` only calls `calculateDiscount`.
- `TotalCalculator` only calls `calculateTotal`.
- `PaymentManager` only calls `PaymentAdapter`.
- `SqlManager` only calls `Repository`.
- `EmailManager` only calls `Notifier`.

If each class merely forwards without its own contract, owner, or lifecycle, the system swaps Divergent Change for **Middle Man** and increases indirection.

### 8.1. Splitting by Reason to Change

You can keep one `Pricing` module containing pure functions if tax, discount, and totals share the same policy group. Extract separate modules only when independent owners, lifecycles, volatility, or consumers exist.

Similarly, `PaymentPort` and `PaymentAdapter` are worth keeping if providers change frequently or SDKs need isolation. A helper translating a single value does not automatically need an interface and class.

### 8.2. Decision Table

| Scenario | Suitable Option | Avoid |
| --- | --- | --- |
| A pure formula with clear inputs/outputs | Pure function in a domain module | Class wrapping one calculation |
| A group of policies with one owner | Module or small service | Extracting each method into a service |
| SDK/provider contract differs from domain | Port + adapter | Importing SDK into use case/domain |
| DB schema changes independently | Repository adapter | Scattering SQL across use cases |
| Template/email provider changes | Notification port/adapter or template module | HTML/email SDK in domain |
| Workflow coordinates multiple steps | Application use case | Pushing orchestration into the entity |
| Two implementations selected dynamically by policy | Strategy/interface if genuinely needed | Registry for one fixed implementation |
| Similar code with different reasons to change | Keep separate or share only what is truly common | Mechanical syntactic DRY |

### 8.3. A Use Case Is Not a God Object Just Because It Has Many Dependencies

A `PlaceOrder` use case may need `PaymentPort`, `OrderRepository`, and `ReceiptNotifier`. That reflects a workflow with three side effects. It becomes a problem if it:

- writes SQL itself or knows schemas;
- maps provider fields itself;
- renders HTML itself;
- owns all tax/promotion policies itself;
- branches per specific provider and database.

An orchestrating use case can remain short, clear, and easy to test even when calling multiple collaborators.

## 9. Before–After Testing: Protecting Both Policies and Boundaries

Good refactoring protects two layers of contracts:

1. **Business contract:** identical valid inputs yield expected pricing/order outcomes.
2. **Integration contract:** the use case sends the right requests to ports; adapters translate provider calls properly; errors and side effects are preserved.

### 9.1. Independent Expected Values for Pricing

Under the lesson's assumptions:

- subtotal = 1,000,000 VND;
- tax rate = 1,000 basis points (10%);
- discount = 100,000 VND;
- tax is computed on subtotal;
- tax rounds down to integer;
- total = subtotal − discount + tax.

Expected values:

| Field | Expected |
| --- | ---: |
| subtotalVnd | 1,000,000 |
| taxVnd | 100,000 |
| discountVnd | 100,000 |
| totalVnd | 1,000,000 |

This is an illustrative specification, not a universal tax rule.

### 9.2. Testing Pricing Policy Independently

~~~typescript
describe("calculatePricing", () => {
  it("calculates a valid order price", () => {
    expect(calculatePricing({
      subtotalVnd: 1_000_000,
      taxRateBasisPoints: 1_000,
      discountVnd: 100_000
    })).toEqual({
      subtotalVnd: 1_000_000,
      taxVnd: 100_000,
      discountVnd: 100_000,
      totalVnd: 1_000_000
    });
  });

  it("rejects a negative subtotal", () => {
    expect(() => calculatePricing({
      subtotalVnd: -1,
      taxRateBasisPoints: 1_000,
      discountVnd: 0
    })).toThrow("INVALID_SUBTOTAL");
  });

  it("rejects a discount above subtotal", () => {
    expect(() => calculatePricing({
      subtotalVnd: 100,
      taxRateBasisPoints: 0,
      discountVnd: 101
    })).toThrow("INVALID_DISCOUNT");
  });
});
~~~

This test needs no payment, database, or email mocks—a clear sign the policy is isolated from technical details.

### 9.3. Testing Adapter Mapping

~~~typescript
it("maps the application charge to the legacy SDK contract", async () => {
  const calls: Array<{
    account_ref: string;
    amount_minor: number;
    request_token: string;
  }> = [];

  const sdk: RawPaymentSdk = {
    createCharge: async input => {
      calls.push(input);
      return {
        state: "ok",
        charge_ref: "CHARGE-101"
      };
    }
  };

  const adapter = new LegacyPaymentAdapter(sdk);

  const result = await adapter.charge({
    accountRef: "ACCOUNT-1",
    amountVnd: 1_000_000,
    idempotencyKey: "ORDER-101"
  });

  expect(calls).toEqual([{
    account_ref: "ACCOUNT-1",
    amount_minor: 1_000_000,
    request_token: "ORDER-101"
  }]);

  expect(result).toEqual({
    chargeRef: "CHARGE-101"
  });
});
~~~

Adapter tests verify mapping and return values. They do not prove a real provider processed the transaction properly; contract/integration tests against sandboxes or supported provider mechanisms are required.

### 9.4. Testing Payment Declines

~~~typescript
it("translates a provider decline", async () => {
  const sdk: RawPaymentSdk = {
    createCharge: async () => ({
      state: "declined",
      reason: "LIMIT_REACHED"
    })
  };

  const adapter = new LegacyPaymentAdapter(sdk);

  await expect(adapter.charge({
    accountRef: "ACCOUNT-1",
    amountVnd: 10_000,
    idempotencyKey: "ORDER-102"
  })).rejects.toThrow(
    "PAYMENT_DECLINED:LIMIT_REACHED"
  );
});
~~~

Never convert a declined state into a successful receipt. If the application contract represents `Declined` as a return value rather than an exception, use a consistent `Result` type; what matters is that errors/declines carry clear semantics and callers handle them properly.

### 9.5. Testing the Use Case with Fake Ports

~~~typescript
it("orchestrates pricing, payment, persistence and receipt", async () => {
  const events: string[] = [];

  const pricing: PricingPolicy = {
    calculate: draft => {
      events.push("pricing");
      return calculatePricing({
        subtotalVnd: draft.subtotalVnd,
        taxRateBasisPoints: 1_000,
        discountVnd: 0
      });
    }
  };

  const payment: PaymentPort = {
    charge: async request => {
      events.push("payment:" + request.amountVnd);
      return { chargeRef: "CHARGE-201" };
    }
  };

  const orders: OrderRepository = {
    save: async order => {
      events.push("save:" + order.orderId);
    }
  };

  const notifier: ReceiptNotifier = {
    sendReceipt: async message => {
      events.push("receipt:" + message.orderId);
    }
  };

  const useCase = new PlaceOrder(
    pricing,
    payment,
    orders,
    notifier
  );

  const result = await useCase.execute({
    orderId: "ORDER-201",
    customerEmail: "customer@example.test",
    paymentAccountRef: "ACCOUNT-201",
    subtotalVnd: 100_000
  }, "IDEMPOTENCY-201");

  expect(result.totalVnd).toBe(110_000);
  expect(events).toEqual([
    "pricing",
    "payment:110000",
    "save:ORDER-201",
    "receipt:ORDER-201"
  ]);
});
~~~

This is an orchestration test under the lesson's assumptions. It proves port call ordering, yet it does not prove distributed transactions between payment and database.

### 9.6. Identifying Side Effects When a Step Fails

If payment succeeds yet `repository.save` fails, the use case throws after money has already been charged. That is a real operational risk requiring workflow handling such as:

- two-phase payment authorization/capture if supported by the provider;
- idempotent compensation/refunds;
- durable state machines/outbox;
- retries and reconciliation for uncertain states.

Do not arbitrarily add those mechanisms during a refactor just for architectural beauty. Equally, never claim a use case is transaction-safe without contracts and tests covering the failure window.

### 9.7. Testing That Provider Swaps Do Not Alter Policies

When replacing `LegacyPaymentAdapter` with another `PaymentPort` implementation, pricing tests must still yield identical results. The new adapter must pass `PaymentPort` contract tests; use-case tests should not have to know the new provider's field names.

This is direct proof of isolating technical details from business rules.

## 10. When Not to Create a Port/Adapter?

Ports and Adapters is a tool, not an obligation to wrap every dependency in an interface.

A small module may have a single conversion function, low likelihood of changing, and no need to swap implementations in tests. If a wrapper merely delegates one line to an SDK without isolating contracts or guarding a meaningful boundary, a separate port may not be needed yet.

Consider:

- Is the provider genuinely changing or likely to change?
- Do we need to test the use case without hitting the network/database?
- Does the external contract differ enough from application vocabulary to require translation?
- Are multiple use cases calling the same SDK directly and duplicating mapping/error handling?
- Is the boundary independently owned by another team or module?
- Is the cost of interface/adapter lower than the current cost of coupling?

If the answers are all no, a new abstraction may be **Speculative Generality**. Keep the code simple and extract when evidence appears.

## 11. Diagnostic Metrics and Evidence

| Signal | How to Collect | Limitations |
| --- | --- | --- |
| Number of requirement groups forcing one class to change | Classify commits/diffs across policy, provider, schema, UI | A workflow can legitimately change for a cross-layer requirement |
| SDK imports inside domain/use case | Dependency graph or import search | One dependency alone does not prove a smell |
| Places mapping the same provider response | Search for duplicated field/error handling | Could be separate adapters per real contract |
| Files edited when swapping a provider | Track an actual or simulated provider migration | A major migration may require intentional changes |
| Tests needing infrastructure mocks to verify pricing | Inspect test setups | Heavy mocking is not always bad if policy genuinely depends on external data |
| Distinct owner/code-review groups | CODEOWNERS, ownership, and review history | Team boundaries do not always match module boundaries |
| Forwarding-only classes | Locate pass-through methods and contracts | Thin wrappers may intentionally preserve public APIs |
| Module churn by change group | Version control history | Correlation does not prove causation |

There is no threshold such as "a class with three dependencies is Divergent Change." Use data to form hypotheses, then inspect causes of change, contracts, and callers.

## 12. Common Refactoring Mistakes

### 12.1. Extracting One Class Per Method

This creates Middle Men, forcing callers through multiple objects without isolating a single extra reason to change.

### 12.2. Creating Interfaces for Every SDK Without a Boundary

An interface mirroring the SDK signature, doing no semantic translation, and having only one consumer may add no value. First identify what the application contract needs to stabilize.

### 12.3. Putting Business Rules Into Adapters

Adapters should translate protocols. If an adapter decides discounts, eligibility, tax, and workflow, it becomes a large business service tied to a provider.

### 12.4. Putting All Technical Details Into an InfrastructureManager

A manager bundling SQL, email, payment, and file storage still has multiple reasons to change. Renaming a class does not resolve mixed responsibilities.

### 12.5. Extracting a Policy Class That Still Depends on SDKs

A `TaxPolicy` calling the payment SDK directly or reading SQL to decide tax defeats isolation. Policies should receive facts supplied through appropriate contracts.

### 12.6. Hiding Dependencies Behind a Service Locator

Pulling `PaymentSdk`/`SqlClient` from a global container inside `OrderService` does not remove coupling. It only hides dependencies and makes testing harder.

### 12.7. Moving Validation to the Wrong Lifecycle Phase

Moving publication-time validation into a constructor can forbid valid drafts. Identify states and validation timing according to business rules.

### 12.8. Creating Abstractions Before Knowing Ownership

If the tax team and checkout team edit the same policy due to unclear ownership, adding another interface does not resolve ownership. Align on contracts and module owners first.

### 12.9. Making the Workflow Too Thin and Scattering Orchestration

If `PlaceOrder` just invokes helpers while callers have to remember payment/save/notify order themselves, orchestration is scattered. Keep the workflow in the application use case.

### 12.10. Conflating Business Errors and Technical Errors

Payment declined, timeout, invalid request, and DB conflict are not the same failure. Adapters can translate provider errors, yet should not discard information the use case needs to retry, compensate, or inform callers.

## 13. Related Code Smells

| Code Smell | Relationship to Divergent Change |
| --- | --- |
| **Shotgun Surgery** | One policy duplicated across modules; one change forces editing many places. |
| **Large Class** | A class bundling many responsibilities and multiple reason-to-change groups. |
| **Feature Envy** | A method in a use case reads excessive collaborator data and implements a policy belonging to that collaborator. |
| **Duplicate Code** | Provider mappings or policy formulas copied across callers. |
| **Middle Man** | Over-extracting forwarding classes swaps the old smell for redundant wrappers. |
| **Misplaced Behavior** | Business logic placed in adapters or technical details placed in domain objects. |
| **Primitive Obsession** | Money, account refs, and tax rates use raw primitives without encoding units/invariants. |
| **Data Clumps** | Groups of pricing/payment parameters always traveling together may warrant a value object or request type. |
| **Speculative Generality** | Creating ports/adapters/policies without confirmed consumers or independent change. |

Smells frequently co-occur. Do not refactor everything merely because a class has many dependencies; pick a reason to change backed by evidence as your starting point.

## 14. Safe Refactoring Process

### Step 1 — Pick a Representative Change

For example: "switch payment provider." Record which files must be edited and why.

### Step 2 — Classify Code Blocks by Cause

Mark segments belonging to pricing, payment integration, persistence, notification, and workflow. Do not classify by method names alone; check what data and policies each block owns.

### Step 3 — Define the Use-Case Contract

Document inputs, outputs, errors, side-effect order, state if payment succeeds while save fails, and retry behavior. This is the anchor that keeps the workflow intact while extracting adapters.

### Step 4 — Write Characterization Tests

Protect current outputs for valid inputs, documented error codes, requests sent to providers, DB mappings, and notifications. Separate existing bugs from behavior to preserve.

### Step 5 — Extract One Evidenced Boundary

If the provider leaks into the use case, create `PaymentPort` and an adapter. If SQL leaks, extract a repository. You do not need to split everything else at once.

### Step 6 — Move Pure Policies

Move pricing formulas and validations sharing an owner into domain/policy modules. Verify rounding, currency, and draft lifecycles before changing validation timing.

### Step 7 — Keep Workflow in the Application Use Case

`PlaceOrder` coordinates steps per contracts. It is not the home for SQL, HTTP, SDKs, or templates.

### Step 8 — Migrate Callers and Composition Root

Swap concrete implementations in the composition root while keeping the use case dependent on ports. Check all instantiation paths so no caller bypasses required adapters/policies.

### Step 9 — Run Tests by Boundary

Unit test policies, contract test ports/adapters, test the use case with fakes, and integration test DB/payment/notification per risk. Verify errors, side-effect order, and failure windows.

### Step 10 — Re-Evaluate the Representative Change

Simulate switching providers: do you still touch pricing? Simulate changing tax: do you still touch the SQL adapter? If both changes are isolated and the workflow stays clear, refactoring succeeded.

## 15. Compatibility, Migration, and Side Effects

### 15.1. Public API

If `OrderService` is a public API consumed externally, changing its constructor or splitting into `PlaceOrder` can be a breaking change. Check consumers, versions, forwarding wrappers, or deprecation plans. Do not rely solely on internal reference searches.

### 15.2. Schemas and Legacy Data

Extracting a repository does not automatically migrate SQL schemas. If column names, data types, or monetary storage formats change, migrations and tests reading/writing legacy data are needed. Adapters should handle mapping between application models and actual schemas.

### 15.3. Payment Succeeds, Persistence Fails

This is a critical failure window. A use case sequentially calling payment then database does not form a distributed transaction. Define reconciliation, compensation, authorization/capture, or state machines matching provider capabilities.

### 15.4. Notification Fails After Saving Order

If sending email fails after the order is saved, retrying the entire use case could double-charge. An outbox or an independent notification workflow with its own idempotency may be needed. That is a consistency change requiring specification and tests—not merely moving `MailSdk` into an adapter.

### 15.5. Idempotency Is Not Automatic

Passing a key string to a provider only helps if the provider guarantees those semantics, key scope, and retention window. Databases and notifications need their own policies to prevent duplicates. Never treat a variable named `idempotencyKey` as proof of exactly-once delivery.

### 15.6. Policy Changes Are Not Pure Refactoring

If tax formulas change, discounts are calculated post-tax, or receipt timing changes, that is a business change. Separating it from provider swaps helps reviewers see both types of changes clearly and test them independently.

## 16. Case Exercises

### Exercise A — One Class Edited for Four Requirement Types

`OrderService` holds tax formulas, SQL INSERT, payment SDK mapping, and email HTML.

**Analysis approach:** Classify each reason to change. Keep workflow in `PlaceOrder`, isolate payment/repository/notifier behind suitable ports, and extract pricing policy. Do not create one class per line if functions share an owner.

### Exercise B — One Tax Change Edits Ten Modules

Checkout, Invoice, Subscription, and AdminReport all duplicate the same tax formula.

**Analysis approach:** This leans toward Shotgun Surgery / Duplicate Code. Consolidate the tax rule under one owner with a contract, migrate callers, and test shared vs. differing cases. Do not only split `OrderService`.

### Exercise C — Use Case with Many Dependencies

`PlaceOrder` receives `PricingPolicy`, `PaymentPort`, `OrderRepository`, and `ReceiptNotifier`, yet only coordinates call sequence and result handling.

**Analysis approach:** Many dependencies are not automatically Divergent Change. The workflow has one reason to change; policies and adapters have clear boundaries.

### Exercise D — Creating an Interface Mirroring the SDK

`PaymentPort` has the exact same signature and types as the SDK, merely forwards calls, and has no other consumers or boundary value.

**Analysis approach:** Check practical value. If the interface neither stabilizes a contract, translates errors, nor helps testing, it may not be needed yet. Do not create abstractions out of habit.

### Exercise E — Provider Changes Responses

The provider switches from `state=ok/declined` to `status=accepted/rejected`. The use case currently has to change multiple branches.

**Analysis approach:** Move provider response mapping into the adapter while keeping a single internal outcome. Adapter contract tests guard the mapping; use-case tests do not depend on provider fields.

### Exercise F — TaxPolicy Queries SQL Directly

`TaxPolicy` queries the tax table inside `calculate()` and knows the SQL schema.

**Analysis approach:** A policy may need configuration data without knowing SQL. Supply loaded tax rules via a port/repository or design the policy with explicit inputs. Do not turn adapters into owners of tax rules.

### Exercise G — Email Template Changes by Locale

`OrderService` contains multiple `if locale` branches generating HTML, subjects, and copy.

**Analysis approach:** Extract presentation/template or notification adapter. Identify who chooses locale and which fields may be displayed. Do not put HTML into domain entities.

### Exercise H — Too Many Extracted Services

The team creates `TaxCalculator`, `DiscountCalculator`, `TotalCalculator`, `PaymentManager`, `RepositoryManager`, and `EmailManager`, all merely delegating.

**Analysis approach:** The refactoring created Middle Men. Group functions sharing an owner into suitable modules/policies, keeping ports only where real contracts/boundaries exist.

### Exercise I — Payment Succeeds, DB Fails

After extracting adapters, use-case tests pass on the happy path, yet save failures after charging are untested.

**Analysis approach:** The failure window is unprotected. Specify compensation/reconciliation or a state machine and write integration tests. Never claim transaction safety merely because adapters were extracted.

### Exercise J — Invalid Drafts

The application permits saving drafts before a final tax rate is known. Refactoring moves all validation into the constructor and rejects drafts.

**Analysis approach:** Lifecycle semantics changed. Distinguish `DraftOrder` from `ReadyToPlaceOrder` or place validation at state transitions/publication. Do not treat incomplete data as invalid across every phase.

### Exercise K — An Adapter Containing Multiple Business Policies

`PaymentAdapter` decides whether users qualify for installments, discount rates, and tax exemptions.

**Analysis approach:** The adapter absorbed policies outside the provider protocol. Extract eligibility/pricing into owned policies; adapters only translate contracts and provider errors.

### Exercise L — A Module Edited Repeatedly by a Single Owner

`PlaceOrder` changes often as workflow order, placement conditions, and use-case results evolve; all requests come from the same business group.

**Analysis approach:** Do not automatically call this Divergent Change. It may be a use case with one clear responsibility. Split only when independent reasons to change and real isolation benefits exist.

## 17. Code Review Checklist

Before refactoring a module suspected of Divergent Change, ask:

- **Causes:** Which independent requirement groups force edits to the module?
- **Owners:** Who owns each policy and each technical contract?
- **Workflow:** Does the class coordinate a unified use case or implement every detail itself?
- **Boundaries:** Are SDKs, SQL, HTTP, email, and serialization leaking into domain/use cases?
- **Policies:** Do tax, discount, and eligibility share an owner or need separation?
- **Abstractions:** Do new ports/adapters isolate real change or merely forward calls?
- **Tests:** Are there policy unit tests, adapter contract tests, and workflow tests?
- **Failures:** Are states and recovery paths clear when payment/save/notification fail at each step?
- **Compatibility:** Do public APIs, schemas, external consumers, and legacy data need migrations?
- **Evidence:** Does diff history prove independent changes keep hitting one class?
- **Outcome:** Does swapping providers still edit pricing? Does changing policy still edit SQL?
- **Cost:** Did we introduce Middle Men, a Large Class, or unneeded abstractions?

A pull request review comment might read:

> **Symptom:** `OrderService` currently calculates prices, maps the Payment SDK, writes SQL, and builds HTML emails.  
> **Evidence:** provider updates edit the workflow; DB schema edits hit the same class; pricing policy tests require mocking SDKs.  
> **Suggestion:** extract `PaymentPort`/adapter and `OrderRepository`/adapter; keep `PlaceOrder` as the workflow; move pure pricing into an owned policy. Extract the notifier only when notification contracts and lifecycles require independence.  
> **Verification:** test expected pricing, adapter mapping/declines, use-case ordering, and failure windows.  
> **Limitations:** transaction, retry, and idempotency changes need separate specifications; never claim guarantees solely from introducing ports.  
> **Criteria:** swapping providers leaves pricing untouched; changing tax policy leaves SQL untouched; the workflow still orchestrates contracts accurately.

## Conclusion

**Divergent Change** occurs when one module must change for multiple independent types of requirements, concentrating responsibilities and change costs in one place. Distinguish it from **Shotgun Surgery**, where one scattered rule forces a single change to touch many modules. Both smells can coexist, yet require distinct evidence and remedies.

Identify **who owns each rule, what constitutes the application contract, and what is an implementation detail**. Use pure functions or policies for independently testable business logic; use ports/adapters to isolate SDKs, databases, and external services when they have separate lifecycles of change; keep application use cases responsible for orchestration. Do not create interfaces or classes merely to increase abstraction counts.

**Refactoring adds value when provider changes do not force business-rule edits, policy changes do not force adapter edits, workflows preserve ordering and failures, and each module has a clear enough reason to change for clean testing.**
