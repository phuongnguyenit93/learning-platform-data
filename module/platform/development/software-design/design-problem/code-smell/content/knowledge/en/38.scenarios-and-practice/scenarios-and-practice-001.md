# Diagnosing a Long Multi-Step Function and Proposing Split Boundaries

An order confirmation use case starts by loading the customer and shopping cart, checking preconditions, calculating discounts and shipping fees, reserving inventory, requesting payment authorization, saving the order, and emitting an event. Over time, more steps are added into the same method. When the discount policy changes, a reviewer has to read the inventory, payment, and persistence sections as well to see if anything is affected. When a test fails, the team struggles to determine whether the bug lies in pricing rules, orchestration, or side effects.

This is a common **Long Method** scenario. The issue is not simply that the method has many lines. A method becomes hard to maintain when it mixes multiple levels of abstraction, multiple reasons to change, multiple groups of data, and side effects, making it difficult for readers to follow the flow or verify a single rule independently.

The goal of this practice lesson is to diagnose a multi-step method, map its responsibilities and data flow, and then propose well-founded split boundaries. We will keep use-case orchestration in one place, extract pricing policies that have their own rules, and define clear boundaries for I/O, transactions, and compensation. **Do not split a method just to reduce line count**; each boundary needs a clear meaning, contract, and reason to change.

This lesson belongs to the **Scenarios and Practice** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verify them through context, tests, and metrics, and then select appropriate refactoring techniques. This lesson uses a checkout use case to practice diagnosing Long Method and proposing split boundaries while preserving behavior.

## 1. Business Scenario and Goals

An online store has a `confirmOrder` use case with the following current rules:

1. Load the customer and cart by the IDs in the command.
2. Reject if the customer does not exist or is inactive.
3. Reject if the cart does not exist, does not belong to the customer, or has no items.
4. Verify that quantity and unit price are valid non-negative integers; quantity must be greater than 0.
5. Calculate subtotal from the line items.
6. Active GOLD customers receive a 10% discount when the subtotal is 1,000,000 VND or more. The discount is rounded down to the nearest whole VND.
7. For shipping within Vietnam, the shipping fee is 0 when the post-discount amount is 500,000 VND or more, otherwise 30,000 VND. Shipping outside Vietnam costs 100,000 VND.
8. Reserve inventory. If inventory cannot be reserved, reject confirmation.
9. Request the payment gateway to authorize the total amount. If declined or an error occurs, release the reservation.
10. After payment is authorized, save the order and the `ORDER_CONFIRMED` event in the same data transaction.
11. If the save step fails, request compensation: void the authorization if one exists and release the reservation.
12. Return a receipt with the order ID, total amount, and authorization ID.

These are **illustrative rules** for practicing analysis. The discount rate, thresholds, and fees are not real commercial policies. We assume the inventory and payment contracts already support idempotency by request ID, and `saveOrderWithOutbox` guarantees saving the order together with the outbox event in a single local transaction.

### 1.1. What Must Be Preserved During Refactoring?

| Behavior | Condition to Protect |
| --- | --- |
| Data loading | Load by the command's customer ID and cart ID |
| Validation | Preserve conditions and error codes |
| Pricing | Preserve thresholds, rates, VND unit, and rounding |
| Reservation | Only request payment after inventory is successfully reserved |
| Payment | Only save the order after authorization is approved |
| Persistence | Order and outbox event are committed in the same transaction |
| Compensation | On failure after reservation, release inventory; void authorization if present |
| Receipt | Preserve result fields and semantics |

If you want to change a business rule during refactoring, record it as a separate behavior change. Do not use method extraction to silently alter thresholds, rounding, or the order of side effects.

## 2. Reading the Method Before Labeling It a Long Method

Suppose the current code has the following structure:

~~~ts
type CheckoutCommand = Readonly<{
  customerId: string;
  cartId: string;
  orderId: string;
  requestId: string;
}>;

async function confirmOrder(command: CheckoutCommand): Promise<Receipt> {
  const customer = await customers.findById(command.customerId);
  if (customer === null) throw new CheckoutError("CUSTOMER_NOT_FOUND");
  if (!customer.active) throw new CheckoutError("CUSTOMER_INACTIVE");

  const cart = await carts.findById(command.cartId);
  if (cart === null || cart.customerId !== customer.id) {
    throw new CheckoutError("CART_NOT_AVAILABLE");
  }
  if (cart.items.length === 0) {
    throw new CheckoutError("EMPTY_CART");
  }

  let subtotal = 0n;
  for (const item of cart.items) {
    if (!Number.isSafeInteger(item.unitPriceVnd) ||
        item.unitPriceVnd < 0) {
      throw new CheckoutError("INVALID_UNIT_PRICE");
    }
    if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
      throw new CheckoutError("INVALID_QUANTITY");
    }
    subtotal += BigInt(item.unitPriceVnd) * BigInt(item.quantity);
  }

  const discountBps =
    customer.active && customer.tier === "GOLD" && subtotal >= 1_000_000n
      ? 1_000n
      : 0n;
  const discount = subtotal * discountBps / 10_000n;
  const afterDiscount = subtotal - discount;

  const shippingFee = cart.country === "VN"
    ? (afterDiscount >= 500_000n ? 0n : 30_000n)
    : 100_000n;
  const total = afterDiscount + shippingFee;

  if (subtotal > BigInt(Number.MAX_SAFE_INTEGER) ||
      total > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new CheckoutError("TOTAL_OUT_OF_RANGE");
  }

  const reservation = await inventory.reserve({
    orderId: command.orderId,
    requestId: command.requestId,
    items: cart.items,
  });
  if (!reservation.accepted) {
    throw new CheckoutError("INVENTORY_UNAVAILABLE");
  }

  let authorizationId: string | undefined;
  try {
    const payment = await payments.authorize({
      orderId: command.orderId,
      requestId: command.requestId,
      amountVnd: Number(total),
    });
    if (!payment.approved || !payment.authorizationId) {
      throw new CheckoutError("PAYMENT_DECLINED");
    }
    authorizationId = payment.authorizationId;

    const order = {
      id: command.orderId,
      customerId: customer.id,
      cartId: cart.id,
      subtotalVnd: Number(subtotal),
      discountVnd: Number(discount),
      shippingFeeVnd: Number(shippingFee),
      totalVnd: Number(total),
      status: "CONFIRMED" as const,
    };

    await unitOfWork.run(async tx => {
      await tx.orders.save(order);
      await tx.outbox.add({
        type: "ORDER_CONFIRMED",
        orderId: order.id,
        requestId: command.requestId,
      });
    });

    return {
      orderId: order.id,
      totalVnd: order.totalVnd,
      authorizationId,
    };
  } catch (error) {
    await checkoutCompensator.rollback({
      reservationId: reservation.reservationId,
      authorizationId,
    });
    throw error;
  }
}
~~~

The example abbreviates some types and adapters to focus on the method. The dependencies `customers`, `carts`, `inventory`, `payments`, `unitOfWork`, and `checkoutCompensator` are already configured at the application layer.

### 2.1. Signals Worth Investigating

- The method loads data, validates preconditions, calculates money, calls external systems, and persists data all at once.
- Lines in the same method operate at multiple levels of abstraction: discount rules, `BigInt` details, payment orchestration, and transactions.
- Multiple groups of variables have different lifecycles: customer/cart, subtotal/discount, reservation, authorization, and order.
- A fee policy change may force the editor to step through inventory and payment code.
- Tests for pricing formulas have to set up unrelated dependencies.
- The method has multiple failure points and side effects whose order must be preserved.

These signals are stronger than line count alone. If a method is 80 lines long but forms a linear pipeline where each step has a clear name and single owner, it may be easy to read. Conversely, a 25-line method can still be a cognitive Long Method if it mixes multiple responsibilities and side effects.

## 3. Dividing the Method into Meaningful Steps

Read from top to bottom and label each section:

| Region | Work Performed | Responsibility Type |
| --- | --- | --- |
| A | Load customer and cart | Data reading / application boundary |
| B | Validate customer, cart, and items | Validation / invariant |
| C | Calculate subtotal, discount, shipping, and total | Pricing policy / calculation |
| D | Reserve inventory | Side effect with inventory owner |
| E | Authorize payment | Side effect with payment owner |
| F | Create order and write order + outbox | Persistence / transaction |
| G | Roll back on error | Compensation / recovery |
| H | Build receipt | Return value / mapping |

This is an **initial map**, not yet a splitting decision. A step can still belong to the same use case. For instance, reserving inventory and authorizing payment are both collaborator calls, yet the ordering between them belongs to the workflow. They should not be split into two independent use cases just because each step calls an API.

### 3.1. Looking at the Data Flow

~~~text
CheckoutCommand
      |
      v
Load Customer + Cart
      |
      v
Validate Checkout Context
      |
      v
Pricing Policy
      |
      +----> subtotal
      +----> discount
      +----> shipping
      +----> total
      |
      v
Reserve Inventory
      |
      v
Authorize Payment
      |
      v
Save Order + Outbox Event
      |
      v
Receipt

Payment / Persistence failure
      |
      v
Compensation: void authorization if present
              + release reservation
~~~

The values crossing boundaries are clear: the context is loaded, a quote is calculated, a reservation is created, an authorization may exist, and then the order is saved. This provides clues for defining the inputs and outputs of extractable parts.

## 4. Finding Split Boundaries Based on Responsibilities

A good candidate boundary usually has the following characteristics:

1. **Clear business or technical meaning:** can be named with a verb/noun expressing its purpose.
2. **Well-defined input/output:** required data passes through parameters or a contract.
3. **Cohesion:** lines in the group serve a single decision or task together.
4. **Relatively independent reason to change:** pricing policy changes with campaigns; inventory changes with stock operations.
5. **Appropriate owner:** invariants live in the module responsible for protecting them.
6. **Testable at the boundary:** results can be verified without setting up the entire workflow.
7. **Preserves side effects and ordering:** transactions, retries, idempotency, and compensation remain explicit.

### 4.1. Using the Question "Why Does This Group of Lines Change?"

| Group of Lines | Common Reason to Change | Candidate Boundary |
| --- | --- | --- |
| Load customer/cart | Access pattern or data source changes | Keep sequential in the use case if error order is a contract; only extract a reader when preserving that order |
| Validate customer/cart | Eligibility rules change | Keep in the use case if only used here; extract a policy when shared across owners/callers |
| Calculate discount/shipping | Campaigns, thresholds, and rates change | `CheckoutPricingPolicy` |
| Reserve inventory | Hold rules, timeouts, or warehouse logic changes | `InventoryPort` provided by Inventory owner |
| Authorize payment | Provider, retries, or idempotency changes | `PaymentPort` provided by Payments owner |
| Save order + outbox | Schema, transaction, or persistence changes | `OrderWriter.saveWithOutbox` |
| Compensation | Recovery and error-handling rules change | `CheckoutCompensator` |
| Receipt mapping | DTO or response contract changes | Keep in the use case or a mapper if shared |

Not every row in the table has to become a new class. A candidate boundary can be a private method, a pure function, a port interface, or a separate module. Choose the smallest level sufficient to clarify ownership and test seams.

### 4.2. Split by Data Flow, Not by Line Count

If a group of lines only uses a single local variable and has no business name, splitting can make the code harder to follow:

~~~ts
const x = calculateA(a, b);
const y = calculateB(x);
const z = calculateC(y);
~~~

Names like `calculateA`, `calculateB`, and `calculateC` do not explain why the steps exist. If they form a pricing decision, you can define a meaningful contract such as `pricing.quote(context)` returning `CheckoutQuote`.

Conversely, do not lump independent steps into a `processCheckoutEverything` function. A generic name does not create a boundary.

## 5. Distinguishing Orchestration from Policy

This is the most important decision in the scenario:

- **Use case/application service** orchestrates the steps and preserves workflow order.
- **Policy/domain function** computes or decides according to business rules.
- **Port/adapter** communicates with external systems and data stores.
- **Transaction boundary** protects changes that must be atomic.
- **Compensation** handles side effects that already occurred when the workflow fails.

Do not move the entire workflow into a domain entity just because the method is long. A domain entity should not directly call payment gateways, inventory APIs, or databases. Conversely, do not let an application service own every pricing formula and invariant belonging to other modules.

### 5.1. Proposed Boundaries for the Example

| Part | Decision | Rationale |
| --- | --- | --- |
| Read customer/cart | Keep sequential in the use case if error order is a contract; only extract a reader when preserving that order | Avoid changing error precedence or creating unnecessary abstraction |
| Validate context | Keep in the use case if only used here; extract a policy if multiple callers exist | Avoid unnecessary abstraction |
| Pricing | Extract into a pure policy | Pricing rules can change and be tested independently |
| Inventory reserve | Keep in the workflow via port | Reservation order and outcome belong to orchestration |
| Payment authorize | Keep in the workflow via port | Needs coordination with reservation and compensation |
| Save order + outbox | Single port/transaction contract | Protects data atomicity |
| Compensation | Separate boundary if real recovery logic exists | Groups rollback/void/release under one contract |
| Receipt mapping | Keep inline if simple | No need for a class just to map a few fields |

This proposal keeps the use case as an easy-to-read orchestration story while moving pricing to the right place where it can be tested independently.

## 6. Refactoring Pricing Calculation into a Policy with Clear Inputs/Outputs

First define the snapshots and quote:

~~~ts
type CustomerTier = "GOLD" | "STANDARD";
type Country = "VN" | "OTHER";

type CartItem = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type CustomerSnapshot = Readonly<{
  id: string;
  active: boolean;
  tier: CustomerTier;
}>;

type CartSnapshot = Readonly<{
  id: string;
  customerId: string;
  country: Country;
  items: readonly CartItem[];
}>;

type CheckoutContext = Readonly<{
  customer: CustomerSnapshot;
  cart: CartSnapshot;
}>;

type CheckoutQuote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;
~~~

The policy receives only the data required for the decision. It does not read the customer repository, clock, environment, or global state on its own.

~~~ts
function toSafeVnd(value: bigint): number {
  if (value < 0n || value > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new CheckoutError("TOTAL_OUT_OF_RANGE");
  }
  return Number(value);
}

class CheckoutPricingPolicy {
  quote(context: CheckoutContext): CheckoutQuote {
    const { customer, cart } = context;
    let subtotal = 0n;

    for (const item of cart.items) {
      if (!Number.isSafeInteger(item.unitPriceVnd) ||
          item.unitPriceVnd < 0) {
        throw new CheckoutError("INVALID_UNIT_PRICE");
      }
      if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
        throw new CheckoutError("INVALID_QUANTITY");
      }
      subtotal += BigInt(item.unitPriceVnd) * BigInt(item.quantity);
    }

    const discountBps =
      customer.active && customer.tier === "GOLD" && subtotal >= 1_000_000n
        ? 1_000n
        : 0n;
    const discount = subtotal * discountBps / 10_000n;
    const afterDiscount = subtotal - discount;

    const shippingFee = cart.country === "VN"
      ? (afterDiscount >= 500_000n ? 0n : 30_000n)
      : 100_000n;
    const total = afterDiscount + shippingFee;

    return {
      subtotalVnd: toSafeVnd(subtotal),
      discountVnd: toSafeVnd(discount),
      shippingFeeVnd: toSafeVnd(shippingFee),
      totalVnd: toSafeVnd(total),
    };
  }
}
~~~

### 6.1. Why Is This a Reasonable Boundary?

- One policy whose name reflects the capability: calculating a checkout quote.
- Inputs are immutable snapshots; there are no hidden reads.
- Output is `CheckoutQuote`, rather than letting callers assemble numbers themselves.
- Discount and shipping rules can be tested independently.
- When thresholds or tiers change, reviewers focus on the policy and its tests.
- The use case does not need to know how each fee is computed.

### 6.2. Why Not Split Each Calculation into Its Own Class?

`subtotal`, `discount`, `shippingFee`, and `total` are related steps within a single quote decision. Splitting them into four separate services would create unnecessary wiring and contracts if there is no independent owner or reuse. A single small policy class can be enough.

## 7. Keeping the Use Case as the Orchestration Layer

After extraction, the main method reads like a workflow:

~~~ts
class ConfirmOrderUseCase {
  constructor(
    private readonly customers: CustomerReader,
    private readonly carts: CartReader,
    private readonly pricing: CheckoutPricingPolicy,
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orderWriter: OrderWriter,
    private readonly compensator: CheckoutCompensator
  ) {}

  async execute(command: CheckoutCommand): Promise<Receipt> {
    const customer = await this.customers.findById(command.customerId);
    if (customer === null) {
      throw new CheckoutError("CUSTOMER_NOT_FOUND");
    }
    if (!customer.active) {
      throw new CheckoutError("CUSTOMER_INACTIVE");
    }

    const cart = await this.carts.findById(command.cartId);
    if (cart === null || cart.customerId !== customer.id) {
      throw new CheckoutError("CART_NOT_AVAILABLE");
    }
    if (cart.items.length === 0) {
      throw new CheckoutError("EMPTY_CART");
    }

    const context: CheckoutContext = { customer, cart };

    const quote = this.pricing.quote(context);
    const reservation = await this.inventory.reserve({
      orderId: command.orderId,
      requestId: command.requestId,
      items: context.cart.items,
    });
    if (!reservation.accepted) {
      throw new CheckoutError("INVENTORY_UNAVAILABLE");
    }

    let authorizationId: string | undefined;
    try {
      const payment = await this.payments.authorize({
        orderId: command.orderId,
        requestId: command.requestId,
        amountVnd: quote.totalVnd,
      });
      if (!payment.approved || !payment.authorizationId) {
        throw new CheckoutError("PAYMENT_DECLINED");
      }
      authorizationId = payment.authorizationId;

      const order = createConfirmedOrder(command, context, quote);
      await this.orderWriter.saveWithOutbox(order, {
        type: "ORDER_CONFIRMED",
        orderId: order.id,
        requestId: command.requestId,
      });

      return {
        orderId: order.id,
        totalVnd: quote.totalVnd,
        authorizationId,
      };
    } catch (error) {
      await this.compensator.rollback({
        reservationId: reservation.reservationId,
        authorizationId,
      });
      throw error;
    }
  }
}
~~~

The interfaces `CustomerReader`, `CartReader`, `InventoryPort`, `PaymentPort`, `OrderWriter`, and `CheckoutCompensator` represent the contracts in this example; concrete implementations depend on the system. Reading the customer and checking active status still happen before reading the cart to preserve the validation order and error contract. `createConfirmedOrder` only maps the snapshot and quote into an order.

### 7.1. The Persistence Boundary Must Preserve Atomicity

`saveWithOutbox` is designed as a single contract operation because the order and event must be written in the same transaction. If split into:

~~~ts
await orders.save(order);
await outbox.add(event);
~~~

in two independent transactions, a case could occur where the order is saved but the event is not written. A refactoring must not break this invariant just to make each method shorter. If the existing system already uses a `UnitOfWork`, preserve that transaction boundary.

### 7.2. Compensation Is Not Arbitrary Cleanup

After reservation or authorization has occurred, rollback has specific semantics:

- Only void the authorization if an authorization ID has already been created.
- Always release the reservation when the workflow fails according to the current contract.
- Use a request/idempotency key so retries do not create duplicate side effects.
- Record cases where compensation fails so operations can handle them.
- Preserve the original error and report recovery failures according to system convention.

Do not extract the `catch` block into a helper and lose the ordering or conditions of compensation. This is an important part of the behavior.

The illustrative use case assumes the compensator records recovery failures per contract and does not throw over the original error. If an implementation can throw during rollback, catch that error separately and record both the workflow error and the compensation error according to the system's operational conventions.

## 8. Checking Candidate Boundaries Before Accepting Them

Not every candidate needs to be extracted right away. Use an evaluation table:

| Candidate | Cohesion | Clear Contract? | Independent Reason to Change? | Decision |
| --- | --- | --- | --- | --- |
| `CheckoutPricingPolicy` | High: entire quote step | Yes: context → quote | Yes: pricing policy | Extract |
| `CheckoutContextReader` | High: loads input data | Yes: command → context | Possible if multiple sources/callers exist | Extract if query has distinct meaning |
| `assertCheckoutAllowed` | High if validation group has a business name | Yes: context → pass/error | Only independent if policy is shared | Keep as function or extract policy when needed |
| `createConfirmedOrder` | High if only mapping and object creation | Yes: command/context/quote → order | Usually small, stable | Keep function if it clarifies the use case |
| `InventoryPort` | External owner boundary | Yes: reservation request → result | Yes: inventory capability | Keep port |
| `PaymentPort` | External owner boundary | Yes: authorization request → result | Yes: payment capability | Keep port |
| `OrderWriter.saveWithOutbox` | High: atomic persistence | Yes: order/event → persisted | Yes: persistence contract | Keep port/transaction boundary |
| Receipt mapper class | Likely very small | Yes, but not complex | Unclear | No class needed yet |

A candidate can start as a private function and only become a module or service when more callers, owners, or reasons to change emerge. **You do not need to decide the entire architecture from a single long method.**

## 9. Common Wrong Ways to Split

### 9.1. Splitting by Line Count

~~~ts
function step1() { /* 8 lines */ }
function step2() { /* 9 lines */ }
function step3() { /* 7 lines */ }
~~~

The names carry no meaning and the boundaries have no contracts. Readers have to open every helper to understand a single sequential flow.

### 9.2. Creating a God Helper

~~~ts
async function processEverything(
  command: CheckoutCommand,
  customer: Customer,
  cart: Cart
) {
  // validate, price, reserve, authorize, save, publish, compensate...
}
~~~

The method is moved to another file while keeping the exact same mixed responsibilities. This is not a structural improvement.

### 9.3. Creating a Service Locator to Shorten the Constructor

~~~ts
class ConfirmOrderUseCase {
  constructor(private readonly services: ApplicationServices) {}

  async execute(command: CheckoutCommand) {
    const payments = this.services.resolve("payments");
    // ...
  }
}
~~~

Dependencies become hidden again. Constructor injection or explicit ports help callers see which capabilities the workflow needs.

### 9.4. Moving the Workflow to the Entity

~~~ts
class Order {
  async confirm() {
    // calls inventory, payment, database, and event bus directly
  }
}
~~~

The entity becomes an orchestrator of external systems, making it hard to instantiate and test independently. Keep orchestration in the application use case; place invariants and behavior belonging to the order in the domain model.

### 9.5. Extracting a Single Line into an Unnecessary Abstraction

~~~ts
const isGold = customer.tier === "GOLD";
~~~

There is no need to create a `CustomerTierInspector` just to return a comparison. If a condition carries domain semantics and is reused in multiple places, naming it via a function or policy can help; if used only once and already clear, keep it inline.

## 10. Protecting Behavior with Tests Before and After

Before refactoring, list the cases that must be preserved. For this example, you need at least:

| Group | Cases |
| --- | --- |
| Validation | Missing customer, inactive customer, cart not owned by customer, empty cart |
| Item | Quantity 0, negative, or non-integer; invalid unit price |
| Discount | Active GOLD at 1,000,000 threshold; below threshold; inactive; STANDARD |
| Shipping | VN below 500,000 after discount; at exact threshold; outside VN |
| Inventory | Reservation accepted and rejected |
| Payment | Approved, declined, and transport error |
| Persistence | Successful commit and transaction failure |
| Compensation | Only release when reservation exists; void when authorization exists |
| Receipt | Accurate ID, total amount, and authorization ID |

### 10.1. Testing the Policy Independently

~~~ts
import { describe, expect, it } from "vitest";

describe("CheckoutPricingPolicy", () => {
  const policy = new CheckoutPricingPolicy();

  it("applies 10% discount for active GOLD when subtotal meets threshold", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [
          { sku: "SKU-1", quantity: 2, unitPriceVnd: 600_000 },
        ],
      },
    });

    expect(quote).toEqual({
      subtotalVnd: 1_200_000,
      discountVnd: 120_000,
      shippingFeeVnd: 0,
      totalVnd: 1_080_000,
    });
  });

  it("applies discount when subtotal is exactly 1,000,000 VND", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 1_000_000 }],
      },
    });

    expect(quote.discountVnd).toBe(100_000);
    expect(quote.totalVnd).toBe(900_000);
  });

  it("floors the discount to whole VND", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 1_000_001 }],
      },
    });

    expect(quote.discountVnd).toBe(100_000);
    expect(quote.totalVnd).toBe(900_001);
  });

  it("does not apply discount for inactive GOLD", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: false, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 600_000 }],
      },
    });

    expect(quote.discountVnd).toBe(0);
    expect(quote.shippingFeeVnd).toBe(0);
    expect(quote.totalVnd).toBe(600_000);
  });

  it("charges VN shipping fee when post-discount amount is below free threshold", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: false, tier: "STANDARD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 400_000 }],
      },
    });

    expect(quote.shippingFeeVnd).toBe(30_000);
    expect(quote.totalVnd).toBe(430_000);
  });

  it("waives VN shipping fee at exact 500,000 VND post-discount threshold", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: false, tier: "STANDARD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 500_000 }],
      },
    });

    expect(quote.shippingFeeVnd).toBe(0);
    expect(quote.totalVnd).toBe(500_000);
  });

  it("charges outside-VN shipping fee per illustrative policy", () => {
    const quote = policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "OTHER",
        items: [{ sku: "SKU-1", quantity: 1, unitPriceVnd: 100_000 }],
      },
    });

    expect(quote.shippingFeeVnd).toBe(100_000);
    expect(quote.totalVnd).toBe(200_000);
  });

  it("rejects invalid quantity", () => {
    expect(() => policy.quote({
      customer: { id: "C-1", active: true, tier: "GOLD" },
      cart: {
        id: "CART-1",
        customerId: "C-1",
        country: "VN",
        items: [{ sku: "SKU-1", quantity: 0, unitPriceVnd: 100_000 }],
      },
    })).toThrow(new CheckoutError("INVALID_QUANTITY"));
  });
});
~~~

The tests above illustrate the main cases and discount/shipping boundaries. A full test suite also needs cases for invalid unit prices and totals exceeding `Number.MAX_SAFE_INTEGER`.

### 10.2. Testing Orchestration by Contract

The use case needs separate tests to verify ordering and compensation. You can use fakes or spies for the ports:

~~~ts
describe("ConfirmOrderUseCase", () => {
  it("reserves first, authorizes second, then saves order with outbox", async () => {
    const calls: string[] = [];
    const deps = createCheckoutFakes({
      calls,
      reservationAccepted: true,
      paymentApproved: true,
      saveSucceeds: true,
    });

    const receipt = await deps.useCase.execute({
      customerId: "C-1",
      cartId: "CART-1",
      orderId: "ORD-1",
      requestId: "REQ-1",
    });

    expect(calls).toEqual([
      "customer.read",
      "cart.read",
      "inventory.reserve",
      "payment.authorize",
      "order.save-with-outbox",
    ]);
    expect(receipt).toEqual({
      orderId: "ORD-1",
      totalVnd: 1_080_000,
      authorizationId: "AUTH-1",
    });
  });

  it("releases reservation when payment is declined", async () => {
    const calls: string[] = [];
    const deps = createCheckoutFakes({
      calls,
      reservationAccepted: true,
      paymentApproved: false,
      saveSucceeds: true,
    });

    await expect(deps.useCase.execute(validCommand))
      .rejects.toThrow(new CheckoutError("PAYMENT_DECLINED"));

    expect(calls).toContain("inventory.release");
    expect(calls).not.toContain("order.save-with-outbox");
  });
});
~~~

`createCheckoutFakes` and `validCommand` are illustrative fixtures that need to be defined according to the project's interfaces. Tests must also verify the case where saving fails after authorization: the compensator must void the authorization and release the reservation. If compensation fails, tests must verify the contract that records the recovery error without losing the original error details.

## 11. Practical Workflow: From Diagnosis to Small Diffs

A safe refactoring can be broken into the following steps:

1. **Record current behavior:** errors, thresholds, rounding, reserve/authorize/save order, and compensation.
2. **Create characterization tests:** verify outputs and side effects before moving code.
3. **Mark groups within the method:** load, validate, price, reserve, authorize, persist, compensate, receipt.
4. **Check owners and callers:** determine which capability owns pricing; check whether inventory/payment/persistence already have ports.
5. **Extract pure policy first:** move quote calculation logic while preserving expressions and evaluation order.
6. **Run policy tests:** verify boundaries and before/after values.
7. **Keep workflow orchestration:** the use case calls ports in the right order and preserves compensation.
8. **Extract transaction contract if needed:** order and outbox remain atomic.
9. **Migrate callers step by step:** if multiple adapters exist, keep the public contract and migrate each consumer.
10. **Review the diff:** look for unintended behavior changes, DTO/error/side-effect/dependency shifts.
11. **Run regression/integration tests:** verify real adapters and transaction boundaries.
12. **Re-evaluate boundaries:** remove helpers or abstractions that no longer clarify responsibilities.

### 11.1. Each Step Needs Evidence

| Step | Completion Evidence |
| --- | --- |
| Characterization | Tests describing pre-refactor behavior |
| Pricing extraction | Policy takes explicit inputs and returns a deterministic quote |
| Orchestration | Port call order and error paths are tested |
| Persistence | Order/outbox are atomic per contract |
| Compensation | Failure paths release/void properly |
| Caller migration | Each consumer's DTO and error contract remains unchanged |
| Final review | Diff contains only justified changes and relevant tests |

You do not need one commit per line, but splitting into reviewable slices helps pinpoint which step introduced a bug.

## 12. Other Boundaries That Can Be Right in Different Contexts

Split boundaries depend on context:

### Case A — Single Caller and Very Small Pricing Logic

If the policy is only two lines, unlikely to change independently, and used in only one method, keeping it inline or as a private function can be enough. No new package is needed.

### Case B — Multiple Use Cases Share the Same Quote

If checkout, order preview, and support all need to calculate quotes with the exact same semantics, the policy has a clear owner and can be shared via a public module API. This is a good reason to extract a module-level policy.

### Case C — Membership Owns Eligibility

If the definition of active GOLD belongs to the Membership context, Shipping should not read the membership table directly. Membership can provide an eligibility result or contract. Shipping still owns shipping fees.

### Case D — Pricing Depends on Time-Based Configuration

If the policy depends on versioned price tables and effective dates, the quote input must include the policy snapshot/version. Do not let a pure function read global config on its own; the application boundary loads the snapshot and passes it into the policy.

### Case E — Workflow Moves to Asynchronous Processing

If reserve, authorize, and persist are coordinated via a saga, orchestration boundaries may move to a process manager. This is an architectural and operational change larger than Extract Function; evaluate retries, idempotency, timeouts, and compensation separately.

## 13. Practice Exercise

Use the method in Section 2 and complete the following steps before looking at the analysis hints:

1. Mark each region A–H and write down its inputs and outputs.
2. Choose up to three initial boundaries you want to split.
3. For each boundary, write its reason to change, owner, and test seam.
4. List three behaviors that could accidentally change.
5. Name one group of lines you would keep in the use case and explain why.

### 13.1. Analysis Hints

One reasonable approach:

| Boundary | Rationale | Owner/Test |
| --- | --- | --- |
| `CheckoutPricingPolicy.quote` | Formulas and thresholds are a distinct policy without I/O | Shipping/Pricing owner; unit tests |
| Read customer/cart | Keep customer-then-cart order so validation does not change | Application/data access; error-order tests |
| `OrderWriter.saveWithOutbox` | Protects atomicity of order and event | Persistence owner; integration test |

Keep reserve, authorize, and call ordering in the use case because that is the workflow. Keep compensation under a clear contract because it depends on reservation and authorization state. Validation can remain in the use case if only used here; if multiple consumers need the same invariant, move it to the corresponding policy or owner.

Three behaviors easily changed by accident:

- Calculating the free-shipping threshold on subtotal before discount instead of after discount.
- Calling payment before inventory confirms the reservation.
- Saving the order and outbox event in two separate transactions.

Another approach can also be valid if it explains semantics and ownership. There is no single class diagram that fits every codebase.

## 14. Counter-Arguments and Edge Scenarios

### Scenario A — Splitting Every Step into a Separate Service

A developer proposes creating `CustomerLoader`, `CartLoader`, `DiscountCalculator`, `ShippingCalculator`, `InventoryReserver`, `PaymentAuthorizer`, `OrderSaver`, `EventPublisher`, and `ReceiptBuilder`.

**Question:** Is this split better?

**Hint:** Not necessarily. It can create too many classes and excessive wiring. Discount/shipping can belong to one pricing policy; order and outbox need the same transaction; inventory/payment are ports orchestrated by the use case. Split by ownership and contracts, not by every verb.

### Scenario B — Keeping Everything in One Private Method

The method has only one caller and is not long right now, yet it contains complex pricing math with many boundaries.

**Question:** Should we wait until the method gets long before extracting?

**Hint:** No. Rule complexity and the need for independent testing can justify a separate policy even when line count is small.

### Scenario C — Long but Linear Method

A 100-line method consists of 10 mapping steps, each clearly named, with no complex branching and a single owner.

**Question:** Is it a Long Method that needs refactoring?

**Hint:** Read by levels of abstraction and reasons to change. If the pipeline is easy to follow, cohesive, and well tested, you can keep it. Length is only a signal.

### Scenario D — Extract Function Breaks Error Ordering

Before refactoring, the code checked the customer before the cart. After refactoring, `loadCheckoutContext` loads both and throws the cart error first.

**Question:** Is it still behavior-preserving?

**Hint:** No, if callers observe error codes or validation order. Preserve the error order per contract or approve a separate business change.

### Scenario E — Moving Pricing to Another Module

Checkout calls `ShippingPricingPolicy`, but the new policy directly queries the customer database and discount tables.

**Question:** Is the boundary better now?

**Hint:** Probably not. The policy should accept the required snapshots/contracts; data ownership still belongs to the respective modules. Avoid creating hidden coupling through repositories.

### Scenario F — Compensation Extracted from the Use Case

A developer creates `CheckoutCompensator`, but when payment authorization succeeds and saving fails, the helper only releases inventory and forgets to void the authorization.

**Question:** Which test catches this bug?

**Hint:** A test for failure after authorization asserting both void and release; and a test for failure before authorization asserting release only. Also check idempotency and errors when compensation itself fails.

## 15. Split Boundary Proposal Checklist

1. **Goal:** Which workflow or behavior is the method implementing?
2. **Long Method evidence:** Are there multiple abstraction levels, reasons to change, variable groups, or side effects?
3. **Step map:** Have load, validate, calculate, persist, external calls, and recovery been grouped?
4. **Data flow:** What data does each group receive, return, and mutate?
5. **Cohesion:** Do the lines in the candidate share one purpose and one clear name?
6. **Ownership:** Which module/capability owns the invariants and policies?
7. **Change reason:** Does the code group have an independent reason to change, or is it split only by line count?
8. **Side effects:** Do I/O, transactions, events, retries, and compensation have clear boundaries?
9. **Test seam:** Can the candidate be tested independently with deterministic inputs?
10. **Abstraction cost:** Does it create unnecessary classes, interfaces, or wiring?
11. **Behavior:** Are validation order, errors, rounding, outputs, and contracts preserved?
12. **Workflow:** Are collaborator call ordering and failure paths protected?
13. **Diff:** Are changes focused on the goal and easy to review?
14. **Follow-up:** Do out-of-scope smells have owners and revisit conditions?

## Key Takeaways

- **Long Method is a problem of tracking responsibilities and execution flow**, not merely line count.
- **Map steps, data, owners, reasons to change, and side effects** before choosing split boundaries.
- **Extract policies with distinct rules and clear contracts**; keep workflow orchestration in the use case when step ordering is part of the behavior.
- **Do not split line-by-line or create a service for every verb**; abstractions must clarify cohesion, ownership, or testability.
- **Protect validation order, rounding, transactions, events, and compensation with tests** so refactoring does not unintentionally change behavior.
