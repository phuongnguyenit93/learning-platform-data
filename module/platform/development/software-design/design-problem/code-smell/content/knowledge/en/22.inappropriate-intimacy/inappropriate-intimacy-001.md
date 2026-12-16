# Identifying Dependence on Each Other's Internal Details (Inappropriate Intimacy)

> **Chapter:** Dependence on Internal Details  
> **Focus:** When one component knows too much about another component's internal structure, state, rules, or lifecycle, it often makes both hard to change independently. This lesson guides you through identifying "inappropriate" intimacy between classes/modules, verifying responsibilities and callers, and choosing a way to reduce coupling without breaking valuable contracts, tests, or business boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Inappropriate Intimacy**: a class/module depends on details that its owner should hide; distinguish it from **collaborating through an intentional public API**.
2. Spot signs in code: deep multi-level access, reading or modifying another object's internal data, bidirectional dependencies, overly broad getters/setters, domain logic outside its owner, and changes cascading across many files.
3. Map **who knows what about whom**: which component owns the data/invariants, who makes decisions, who only needs the result, and which dependencies are stable contracts.
4. Choose appropriate techniques such as **Move Method**, **Extract Class**, **Hide Delegate**, **Encapsulate Field/Collection**, **Introduce Parameter Object**, **Extract Interface**, **adding a domain operation**, or **using a DTO/read model**, rather than merely renaming fields or creating mechanical wrappers.
5. Verify refactorings with behavioral tests, state invariants, caller sets, side effects, API compatibility, and historical data; avoid claiming every chained dot access is a code smell.

## 1. What is Inappropriate Intimacy?

In a well-bounded design, a component typically needs to know **what it can ask another component to do**, without needing to know **how that component organizes its data and carries out the work**.

**Inappropriate Intimacy** arises when this boundary erodes: class A knows the field structure, update order, temporary representation values, calculation rules, or internal lifecycle of B; sometimes B also knows too much about A. As a result, a change on one side easily forces edits on the other.

~~~typescript
// Short example: external code deeply knows how Order stores data.
function canShip(order: OrderData): boolean {
  return order.internal.statusCode === "PAID"
    && order.internal.fulfillment.inventoryReserved === true
    && order.internal.fulfillment.addressValidated === true;
}
~~~

The snippet may work correctly in a specific system, but it warrants investigation: **who owns the rule for whether an order is eligible for shipment**? If **Order** or a domain policy is responsible for that condition, having multiple callers read internal fields directly can scatter the rule.

A less-exposing API might look like:

~~~typescript
function canShip(order: Order): boolean {
  return order.isReadyForShipment();
}
~~~

This **does not mean every behavior must live inside Order**. If "allowed to ship" also depends on carrier quota, caller permissions, or warehouse cutoff times, those decisions may belong in an **application service or coordinating policy**. Ownership should be chosen based on **reasons to change and invariants**, not just method names.

### 1.1. "Knowing internals" vs. "using contract data"

| Interaction | Design meaning | Worth investigating? |
| --- | --- | --- |
| **order.confirmPayment(payment)** | Asks the object to perform a state transition according to the domain contract. | Usually a healthy interaction if Order truly owns the payment invariant. |
| **order.state.status = "PAID"** | Caller modifies how Order stores state. | Yes: easy to bypass invariants and expose representation. |
| **order.getSummary().totalVnd** | Caller reads a DTO under a stable contract. | Usually reasonable if the DTO is an intentional read model. |
| **order.getLines().push(line)** | A getter provides a path to mutate an internal collection. | Yes: the getter may be exposing a mutable reference. |
| **ui.render(invoiceDto.customerName)** | UI reads data dedicated to presentation. | Not intimacy by itself: the DTO is designed to be read. |
| **billing.order.inventory.repository.connection** | Billing knows a very deep chain of objects/dependencies. | Worth investigating because it depends on the structure and lifecycle of other layers. |
| **adapter.toExternalSchema(domainEvent)** | Adapter understands the domain event and external schema to convert them. | May be intentional coupling at an integration boundary. |

The key point is not the **number of dots**, but the **kind of knowledge exposed and the permissions granted to the caller**.

### 1.2. A class does not need private access to be "too intimate"

Even when every field is **public**, dependencies can still be too tight:

~~~typescript
class Enrollment {
  public status = "ACTIVE";
  public completedLessons = 0;
  public requiredLessons = 10;
}

function completeEnrollment(enrollment: Enrollment): void {
  enrollment.completedLessons += 1;
  if (enrollment.completedLessons >= enrollment.requiredLessons) {
    enrollment.status = "COMPLETED";
  }
}
~~~

External code **owns the state-transition rule** of Enrollment. If another caller also updates the status directly, inconsistent outcomes are likely. Using the **public** keyword does not make a rule a well-designed contract.

Conversely, a **DTO** object consisting solely of public fields for data transfer **is not necessarily a smell**. DTOs and domain entities have different responsibilities; not every DTO should be turned into a class containing business logic.

## 2. Common Forms of Dependence on Internal Details

### 2.1. Deep access and navigation across multiple objects

~~~typescript
const currency = checkout.order.pricing.settings.currency.code;
~~~

The caller knows that Checkout has Order, Order has Pricing, Pricing has Settings, Settings has Currency, and Currency has Code. If any link is renamed or reorganized, the caller can be affected even though all it needs is the **currency code**.

This is a signal of **Message Chain** and may accompany Inappropriate Intimacy. However, access chains on JSON/DTO data published under a clear schema can be completely intentional. You must distinguish **internal representation paths** from **data structures belonging to an exchange contract**.

### 2.2. Modifying another object's state

~~~typescript
order.payment.status = "PAID";
order.payment.reference = paymentReference;
order.shipping.ready = true;
~~~

If these steps must succeed together or follow a specific order, a caller could produce a state that is **PAID without a payment reference**, or mark the order ready for shipping without checking inventory. A domain-meaningful method such as **confirmPayment(...)** can group the checks and state transition.

**Warning:** simply creating **setPaymentStatus**, **setPaymentReference**, and **setShippingReady** is not enough if callers can still invoke them in any order and bypass invariants.

### 2.3. Reading internal structure to reconstruct domain rules

~~~typescript
function calculateFee(order: OrderData): number {
  const total = order.items
    .reduce((sum, item) => sum + item.priceVnd * item.quantity, 0);
  return order.customer.tier === "GOLD" ? total * 0.9 : total;
}
~~~

If this is a **pricing policy** needed in multiple places, having a module read Order and Customer fields on its own can lead to **Feature Envy**, **Duplicate Code**, and **Shotgun Surgery**. On the other hand, if a **dedicated domain policy** is designed to accept a snapshot of the order and tier and return a price, having the policy read **intentionally provided** data can be reasonable.

Ask: is that data an **exposed representation** or the **official input to a decision**?

### 2.4. Bidirectional dependencies

~~~text
OrderService ---> Order
       ^           |
       |           v
       +-------- PricingService
~~~

If OrderService knows Order's details, and Order imports PricingService which in turn imports OrderService, the two modules can become locked together: hard to test independently, hard to establish package boundaries, and prone to dependency cycles.

However, **not every bidirectional call at runtime is a code dependency cycle**. Callbacks, observers, and events can be designed to notify of changes while modules still depend unidirectionally on a contract. You need to inspect the **import graph, ownership, and lifecycle**, not just arrows on a call diagram.

### 2.5. "Best friend" of internal state through getters and setters

~~~typescript
class Basket {
  private readonly lines: BasketLine[] = [];

  getLines(): BasketLine[] {
    return this.lines; // Returns internal mutable reference.
  }
}

function addGiftFromOutside(basket: Basket, gift: BasketLine): void {
  basket.getLines().push(gift);
}
~~~

A **private** field offers no protection if the getter lets outside code mutate the same array. An API meant for reading has become a write door. You need to decide whether callers should invoke **basket.addGift(gift)** with appropriate rules or only receive a **snapshot/read model**.

### 2.6. Using casts or reflection to bypass boundaries

~~~typescript
// Illustrative risky code; should not be used as a production pattern.
const internalState = (order as unknown as {
  state: { status: string }
}).state;
internalState.status = "PAID";
~~~

This is a case where a module **bypasses the public contract** to touch representation. Special reasons like migration/serialization adapters may exist, but they must stay within a controlled, well-tested area; if used broadly in business logic, coupling risk is very high.

In TypeScript, the **private** modifier is largely checked at compile time; it does not replace runtime encapsulation strategies on its own. JavaScript private fields using **#field** syntax have their own mechanism, yet design boundaries still require good APIs rather than relying solely on access mechanisms.

## 3. Identifying via Responsibilities and Reasons to Change

An effective code review does not start with "which line has three dots?". Write down **a specific responsibility and a reasonable owner**:

| Decision / Data | Potentially appropriate owner | What should other parties know? |
| --- | --- | --- |
| Order total and discount rules | Order or PricingPolicy per domain design. | **totalVnd()** or quote result, not necessarily internal arrays. |
| Transition condition from DRAFT to PAID | Order/domain transition. | Invoke **confirmPayment(...)** with verified payment data. |
| Verifying payment provider callbacks | Payment adapter/application service. | Order receives a **verified result**, not raw SDK responses. |
| Persisting Order to the database | Repository/infrastructure. | Domain does not need to know ORM queries or connections. |
| Formatting an order to PDF/email/UI | Presenter/renderer/read model. | A published snapshot containing the fields needed for display. |
| Permission to perform an action | Auth/application boundary and corresponding domain invariant. | Do not let callers set an "authorized" flag inside Order directly. |
| Checking version on write | Repository/transaction boundary. | Domain commands do not by themselves guarantee requests will not overwrite each other. |

These are **ownership suggestions**, not a mandatory diagram for every company. A project may place pricing in a specialized service instead of an entity. The criterion is that **each decision has a clear owner and dependencies follow an appropriate contract**.

### 3.1. Questions for "who knows too much?"

1. If **Order changes how it stores lines**, which modules must be edited even though business rules stay the same?
2. Can an outside party **put Order into an invalid state** without going through domain rules?
3. When changing discounts, how many **calculators** must be hunted down across callers?
4. Does the caller need to know **Order.state.paymentReference**, or only call **summary()**?
5. Do two modules **import and access each other's structures**?
6. Is every getter created to serve a **genuine read contract**, or only so clients can do the object's job for it?
7. Are there tests that only pass when knowing **private fields**, setter call order, or internal class names?

### 3.2. Evidence stronger than field counts

| Evidence | Suggests | Limitations |
| --- | --- | --- |
| Changing representation forces many callers to change. | Coupling to internal details. | Changing a public exchange schema can be a legitimate breaking change. |
| External module updates multiple entity fields. | Invariants may be scattered. | Could be a controlled mapper/rehydration in infrastructure. |
| Same rule is computed in multiple places. | Prone to Duplicate Code, Shotgun Surgery. | Sometimes policies only look syntactically similar, not sharing the same knowledge source. |
| Import graph has cycles. | Hard to layer responsibilities, potentially hard to initialize/test. | A cycle in technical modules does not always cause runtime bugs or domain smells. |
| Callers must mock many nested getters. | Tests depend on representation rather than behavior. | Testing a clearly schema'd DTO by its data can be reasonable. |
| History of bugs from direct state mutation. | Real maintenance risk; should prioritize. | A single incident does not automatically dictate the exact refactoring technique. |

## 4. Running Example: Payment Service Knows Order's Structure Too Deeply

Suppose a learning-materials sales system processes orders under an **illustrative contract**:

1. A new order starts in **DRAFT** status.
2. Total amount is the sum of **unitPriceVnd × quantity** minus a discount percentage **discountPercent**, rounded to an integer VND using **Math.round**.
3. Only **DRAFT** orders may be confirmed as paid.
4. The amount **verified** by the payment system must equal the order's total.
5. **Payment reference** must be a non-empty string after trimming; upon successful confirmation, status becomes **PAID** and the reference is recorded.
6. Confirming a second time on a PAID order throws **Order is not draft**. This lesson does not design duplicate-callback/idempotency handling of a real system.
7. An order summary contains **orderId, status, totalVnd, paymentReference**.

These figures are academic examples. Input is assumed to be validated at the boundary: valid SKU, VND price and quantity are non-negative integers within safe range, **discountPercent** is a finite number from 0 to 100, and **reference** conforms to the allowed format. Production code must handle zero quantity, amounts exceeding Number.MAX_SAFE_INTEGER, rounding policies, and valid discount rates.

**Important:** the example only accepts **already verified payment results**. Verifying callback signatures, checking with the provider, transactions, and persistence are not the responsibility of an Order entity.

### 4.1. Data types and result interfaces

~~~typescript
type OrderStatus = "DRAFT" | "PAID";

type OrderLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type VerifiedPayment = Readonly<{
  amountVnd: number;
  reference: string;
}>;

type OrderSummary = Readonly<{
  orderId: string;
  status: OrderStatus;
  totalVnd: number;
  paymentReference: string | null;
}>;
~~~

**VerifiedPayment** is the name of a contract that the application layer may only construct after verifying the event/information from the provider. The type name **does not prove the data is trustworthy on its own**: at runtime you must verify signatures, orderId, amount, currency, transaction status, and authorization per actual requirements.

### 4.2. Before refactoring: Order exposes a mutable state object

~~~typescript
type OrderStateBefore = {
  status: OrderStatus;
  lines: OrderLine[];
  discountPercent: number;
  paymentReference: string | null;
};

class OrderBefore {
  constructor(
    readonly id: string,
    readonly state: OrderStateBefore
  ) {}
}

function totalVndBefore(order: OrderBefore): number {
  const subtotalVnd = order.state.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  return Math.round(
    subtotalVnd * (100 - order.state.discountPercent) / 100
  );
}

function summaryBefore(order: OrderBefore): OrderSummary {
  return {
    orderId: order.id,
    status: order.state.status,
    totalVnd: totalVndBefore(order),
    paymentReference: order.state.paymentReference
  };
}

function completePaymentBefore(
  order: OrderBefore,
  payment: VerifiedPayment
): OrderSummary {
  if (order.state.status !== "DRAFT") {
    throw new Error("Order is not draft");
  }
  if (payment.amountVnd !== totalVndBefore(order)) {
    throw new Error("Payment amount mismatch");
  }
  if (payment.reference.trim() === "") {
    throw new Error("Payment reference required");
  }

  order.state.status = "PAID";
  order.state.paymentReference = payment.reference;
  return summaryBefore(order);
}
~~~

This code **can produce correct results for any caller obeying the implicit contract**. However, **OrderBefore** protects almost nothing: calculating the total, checking status, and transitioning state all live outside the owner.

### 4.3. Places where Order is "known too intimately"

| Caller | What it knows about Order | Change risk |
| --- | --- | --- |
| **totalVndBefore** | Knows state contains lines, price, quantity, and discountPercent. | Changing price storage or representation forces changing external functions. |
| **completePaymentBefore** | Knows status strings, payment preconditions, paymentReference, and assignment order. | Other callers can write status directly, bypassing checks. |
| **summaryBefore** | Knows representation fields instead of a read contract. | Changing internal fields can break presentation as well. |
| **External controller/admin** | Can execute **order.state.status = "PAID"**. | Skips amount and reference checks; creates invalid state. |
| **Structure-coupled tests** | Can read/write **state.lines** directly to set up scenarios. | Tests struggle to survive representation changes even when behavior is unchanged. |

A **readonly state** field in the constructor only prevents reassigning the **state** property through a properly typed variable; it **does not make the OrderStateBefore object immutable**. The path **order.state.status = ...** remains valid because nested fields are mutable.

### 4.4. Example bug that can occur even if the payment function is right

~~~typescript
const state: OrderStateBefore = {
  status: "DRAFT",
  lines: [{ sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 2 }],
  discountPercent: 10,
  paymentReference: null
};

const order = new OrderBefore("order-1", state);

// Another screen is passed the same state:
state.status = "PAID";

// No payment has been verified,
// yet order.state.status is now "PAID".
~~~

The **Inappropriate Intimacy** lies in external code's permissions over the representation, not in **completePaymentBefore** using `if` instead of `switch`. Adding a public **setStatus** method without validation would not solve the root cause either.

### 4.5. Dependency diagram before fixing

~~~mermaid
flowchart LR
    A["PaymentCompletion"] --> S["OrderBefore.state"]
    B["Pricing helper"] --> S
    C["Summary builder"] --> S
    D["Other controller"] --> S
    S --> E["status / lines / discount /\npaymentReference"]
    E --> F["Multiple places know storage and update rules"]
~~~

Everyone needs to know **how Order stores its data**. When the model changes, many callers risk needing edits together.

## 5. Redesigning by Ownership: Order Holds Invariants, Application Orchestrates

One direction to reduce intimacy is:

- **Order** holds lines, discount, status, and payment reference; it protects state-transition rules itself.
- **The payment side** provides a verified result rather than setting internal fields of Order directly.
- **Read consumers** receive OrderSummary or an intentionally scoped query API.
- **The application service** is responsible for loading/saving Order, verifying external information, transactions, and orchestration; it does not pull SDKs/ORMs into the domain entity.

### 5.1. After refactoring: Order has encapsulated behavior and data

~~~typescript
class Order {
  private status: OrderStatus = "DRAFT";
  private paymentReference: string | null = null;
  private readonly lines: OrderLine[];
  private readonly discountPercent: number;

  constructor(
    readonly id: string,
    lines: readonly OrderLine[],
    discountPercent: number
  ) {
    // Copy each line: do not keep an alias to the input array/objects.
    this.lines = lines.map(line => ({ ...line }));
    this.discountPercent = discountPercent;
  }

  totalVnd(): number {
    const subtotalVnd = this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    return Math.round(
      subtotalVnd * (100 - this.discountPercent) / 100
    );
  }

  confirmPayment(payment: VerifiedPayment): void {
    if (this.status !== "DRAFT") {
      throw new Error("Order is not draft");
    }
    if (payment.amountVnd !== this.totalVnd()) {
      throw new Error("Payment amount mismatch");
    }
    if (payment.reference.trim() === "") {
      throw new Error("Payment reference required");
    }

    this.status = "PAID";
    this.paymentReference = payment.reference;
  }

  summary(): OrderSummary {
    return {
      orderId: this.id,
      status: this.status,
      totalVnd: this.totalVnd(),
      paymentReference: this.paymentReference
    };
  }
}

function completePaymentAfter(
  order: Order,
  payment: VerifiedPayment
): OrderSummary {
  order.confirmPayment(payment);
  return order.summary();
}
~~~

Key differences:

- There is no public mutable **state** field for callers to edit at will.
- **confirmPayment** keeps both the precondition checks and the update of the two related fields together.
- **totalVnd** is the single source for computing the order total in the illustrative contract.
- **summary** returns a new object containing only **primitive fields**, without exposing internal arrays or nested mutable objects.
- The constructor copies the array and each line because OrderLine in the example has only primitive fields; if OrderLine had nested objects, shallow cloning would need to be revisited.
- **completePaymentAfter** does not need to know what fields Order has or in what order they are written.

**Important note:** This code assumes inputs are already validated as in Section 4; the constructor does not validate quantity, currency, or discountPercent itself. If moving validation into Order changes the set of accepted inputs, treat that as an intentional behavior change and add dedicated tests.

### 5.2. After refactoring, you do not have to keep a Middle Man

If a function only consists of:

~~~typescript
function completePaymentAfter(
  order: Order,
  payment: VerifiedPayment
): OrderSummary {
  order.confirmPayment(payment);
  return order.summary();
}
~~~

it may just be a **forwarding adapter** during migration. You do not need to keep it forever if callers can work directly with Order's API and there is no separate contract.

In real systems, a payment use case is usually **not** just two lines: it may need to verify provider callbacks, authorize, load Order, check version, save in a transaction, and emit events via an outbox. Those responsibilities fit at the **application/infrastructure boundary**, not necessarily inside the entity.

### 5.3. Coordinating with PaymentGateway and repository

~~~typescript
interface OrderRepository {
  getById(id: string): Promise<Order>;
  save(order: Order): Promise<void>;
}

interface PaymentVerifier {
  verify(rawCallback: unknown): Promise<Readonly<{
    orderId: string;
    payment: VerifiedPayment;
  }>>;
}

class CompletePaymentUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly verifier: PaymentVerifier
  ) {}

  async execute(rawCallback: unknown): Promise<OrderSummary> {
    const verified = await this.verifier.verify(rawCallback);
    const order = await this.orders.getById(verified.orderId);

    order.confirmPayment(verified.payment);
    await this.orders.save(order);

    return order.summary();
  }
}
~~~

This is a **code sketch illustrating responsibility boundaries**, not a complete production implementation. Specifically:

- A real **PaymentVerifier** must check signatures, amount/currency, order identity, transaction status, anti-tampering, and replay policy per the provider's contract.
- **OrderRepository.save** in the example does not guarantee atomicity, optimistic locking, or transactions merely by method name. Two requests could both read DRAFT and overwrite each other.
- For callbacks that may be redelivered, **idempotency** must be designed; the simplified example intentionally throws on a second confirmation.
- Saving Order and emitting events/receipts need consistency rules (potentially an outbox); do not infer overall success just because the Order method changed status in memory.
- Do not make Order call the payment SDK or send emails directly: that is **inverting intimacy** into technical dependencies.

### 5.4. Responsibility diagram after refactoring

~~~mermaid
flowchart TD
    I["Callback or verified input"] --> U["CompletePaymentUseCase"]
    U --> V["PaymentVerifier\nprovider verification contract"]
    U --> R["OrderRepository\nload/save + concurrency"]
    R --> O["Order\ninvariant owner"]
    U -->|"confirmPayment(verifiedPayment)"| O
    O -->|"summary()"| D["OrderSummary DTO"]
    D --> P["UI / Email / API presenter"]
~~~

**Dependencies follow contracts**, rather than having multiple modules know and mutate **Order.state.lines/status**. If Order changes its representation while preserving **confirmPayment/summary**, the use case and presenter do not need to change simply because internal field names differ.

## 6. Testing: Proving Invariants and Representation Independence

When changing an API, tests should be split into two groups:

1. **Preserving valid behavior and required errors** from the old code.
2. **Verifying the new boundaries**, especially that callers cannot corrupt state merely by mutating a shared object.

### 6.1. Test dataset

~~~typescript
const lines: readonly OrderLine[] = [
  { sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 2 },
  { sku: "VIDEO-1", unitPriceVnd: 50_000, quantity: 1 }
];

// Subtotal: 250,000 VND.
// Discount: 10%.
// Total payable: 225,000 VND.

const verifiedPayment: VerifiedPayment = {
  amountVnd: 225_000,
  reference: "tx-001"
};
~~~

### 6.2. Before-and-after regression tests

~~~typescript
// Jest/Vitest; uses the types/functions defined in the lesson.
describe("order payment boundary", () => {
  function makeBefore(): OrderBefore {
    return new OrderBefore("order-1", {
      status: "DRAFT",
      lines: lines.map(line => ({ ...line })),
      discountPercent: 10,
      paymentReference: null
    });
  }

  function makeAfter(): Order {
    return new Order("order-1", lines, 10);
  }

  const expectedPaid: OrderSummary = {
    orderId: "order-1",
    status: "PAID",
    totalVnd: 225_000,
    paymentReference: "tx-001"
  };

  it("preserves the successful payment result", () => {
    const before = makeBefore();
    const after = makeAfter();

    expect(completePaymentBefore(before, verifiedPayment))
      .toEqual(expectedPaid);
    expect(completePaymentAfter(after, verifiedPayment))
      .toEqual(expectedPaid);
  });

  it("rejects wrong amounts without changing status", () => {
    const before = makeBefore();
    const after = makeAfter();
    const wrongPayment = {
      amountVnd: 220_000,
      reference: "tx-002"
    };

    expect(() => completePaymentBefore(before, wrongPayment))
      .toThrow("Payment amount mismatch");
    expect(() => completePaymentAfter(after, wrongPayment))
      .toThrow("Payment amount mismatch");
    expect(summaryBefore(before).status).toBe("DRAFT");
    expect(after.summary().status).toBe("DRAFT");
  });

  it("rejects an empty payment reference", () => {
    const order = makeAfter();
    expect(() => order.confirmPayment({
      amountVnd: 225_000, reference: "  "
    })).toThrow("Payment reference required");
    expect(order.summary().paymentReference).toBeNull();
  });

  it("does not allow the same order to be confirmed twice", () => {
    const order = makeAfter();
    order.confirmPayment(verifiedPayment);
    expect(() => order.confirmPayment(verifiedPayment))
      .toThrow("Order is not draft");
    expect(order.summary()).toEqual(expectedPaid);
  });

  it("does not keep an alias to input line objects", () => {
    const editableLines: OrderLine[] =
      lines.map(line => ({ ...line }));
    const order = new Order("order-1", editableLines, 10);

    // Simulates external mutation of input data after Order creation.
    editableLines[0] = {
      sku: "BOOK-1", unitPriceVnd: 1, quantity: 1
    };

    expect(order.totalVnd()).toBe(225_000);
  });
});
~~~

The tests verify an **independent expected result** rather than only comparing **before === after**. For real money handling, you also need cases for rounding, large numbers, valid value ranges, and currency checks; the illustrative code assumes inputs fall within the validated domain.

### 6.3. Checking for leaks through the read API as well

~~~typescript
const order = new Order("order-2", lines, 10);
const summary = order.summary();

expect(summary.totalVnd).toBe(225_000);
expect(summary.status).toBe("DRAFT");

// summary only has read-contract data; it does not contain
// references to the lines array or internal state object.
expect("lines" in summary).toBe(false);
~~~

A **flat DTO** in the example contains no nested mutable references. If a real read API returns an item array or nested objects, you must establish a policy for **snapshots, readonly views, or live views** and test for aliasing. Using **Readonly<T>** at the type level alone does not freeze runtime data.

### 6.4. New tests do not prove all callers have migrated

The unit tests above do not prove:

- Other controllers no longer write to **order.state.status**.
- The ORM/serializer can reconstruct entities with private fields properly.
- Public APIs or external plugins are not using **OrderBefore.state**.
- Database records have a schema compatible with the new representation.
- Duplicate callbacks, concurrent transactions, and DB writes do not cause lost updates.

You need integration/contract tests across affected boundaries. **Encapsulation in code does not guarantee consistency in storage.**

## 7. Protecting Invariants Rather Than Just Hiding Fields

If an object maintains relationships among multiple fields, avoid giving callers unconditional setters:

~~~typescript
class BadOrder {
  private status: OrderStatus = "DRAFT";
  private paymentReference: string | null = null;

  setStatus(status: OrderStatus): void {
    this.status = status;
  }

  setPaymentReference(reference: string | null): void {
    this.paymentReference = reference;
  }
}
~~~

The code uses **private**, yet a caller can still call **setStatus("PAID")** without a payment reference or valid amount. The issue is **authority over state transitions**, not merely field visibility.

Instead, use:

~~~typescript
order.confirmPayment(verifiedPayment);
~~~

The API states the **business intent** and gives the owner a single place to enforce conditions, rather than letting callers decide each data field piecemeal.

### 7.1. Do not cram every external rule into an entity

An entity can know:

- Whether the order is PAID or not.
- The total amount under the policy owned by Order in this lesson.
- Preconditions for a state transition.

It **should not necessarily** know:

- How to verify a specific payment provider's callback signature.
- HTTP retries, timeouts, access tokens, and endpoint URLs.
- ORM mapping, transaction connections, or queue transports.
- Email templates and display languages.
- Marketing policies that change independently of Order under different team ownership.

If Move Method pushes everything into Order just to "remove Feature Envy", you risk creating a **Large Class/God Object** and a new form of intimacy from domain to infrastructure.

### 7.2. When behavior belongs in a dedicated policy

If discount rules vary by **tenant, promotional campaign, effective date, partner**, or external data outside Order, you can inject a **PricingPolicy** into an application/domain service instead of adding all branches to Order.

~~~typescript
type OrderPricingSnapshot = Readonly<{
  lines: readonly OrderLine[];
  discountPercent: number;
}>;

interface PricingPolicy {
  calculateTotalVnd(
    snapshot: OrderPricingSnapshot
  ): number;
}
~~~

In this design, **snapshot** is an intentionally published input for pricing; the policy does not need to know **Order.privateLines** or ORM field names. It is important to ensure the **snapshot matches the contract, invariants, and point in time**, especially when a price has already been locked in.

Do not create a policy interface just because "there might be many types later"; choose it when there is a real change or testing boundary. And do not let Order and PricingPolicy **compute two independent versions of the formula** without a single source of truth.

## 8. Distinguishing Inappropriate Intimacy from Feature Envy and Message Chains

These three code smells often appear together, but their perspectives differ:

| Smell | Core question | Example |
| --- | --- | --- |
| **Inappropriate Intimacy** | Does a component know, control, or depend too deeply on another component's representation/invariants? | PaymentService directly edits **order.state.status** and **paymentReference**. |
| **Feature Envy** | Does a behavior use another object's data more than the data of where it lives? | A price calculation function in a controller mostly reads Order fields. |
| **Message Chains** | Does the caller traverse too many objects to get what it needs? | **order.customer.account.profile.tier.code**. |
| **Shotgun Surgery** | Does a change to a single decision force edits in many places? | Changing PAID confirmation requires updating controller, job, and callback handler. |
| **Mutable Data** | Do multiple places mutate the same value, making state hard to reason about? | Both UI and checkout mutate the **order.state.lines** array. |
| **Large Class** | Are too many responsibilities piled into one place? | Moving all SDK, email, tax, and inventory logic into Order just to avoid touching external fields. |
| **Duplicate Code** | Has the same rule been repeated and risked drifting out of sync? | Multiple callers independently calculate the same discount. |
| **Data Clumps** | Does a group of data that travels together lack its own concept/contract? | amount, currency, and exchangeRate passed loosely and risking mixed units. |

A **Message Chain** on a valid DTO is not necessarily intimacy. **Feature Envy** can exist without exposing private fields, because public getters can still put business logic on the wrong owner. Conversely, an adapter that must understand external JSON details while keeping the dependency at the **right boundary** can be an intentional design.

## 9. The "Tell, Don't Ask" Rule and Its Limits

A common heuristic is **Tell, Don't Ask**: ask an object to perform a behavior it is responsible for, rather than fetching all its data and deciding on its behalf.

Instead of:

~~~typescript
if (order.getStatus() === "DRAFT" &&
    order.getTotalVnd() === payment.amountVnd) {
  order.setStatus("PAID");
  order.setPaymentReference(payment.reference);
}
~~~

you can use:

~~~typescript
order.confirmPayment(payment);
~~~

Here Order holds the invariant, so a named command reduces coupling. However, Tell, Don't Ask should not be interpreted as **"never read any data from another object"**.

### 9.1. Situations where asking for data is completely appropriate

- UI needs to read **OrderSummary** for display.
- An API presenter needs to convert domain results into schema-compliant JSON.
- Reports or analytics consume a contracted **read model**.
- A pure domain policy receives a business-meaningful **snapshot**.
- An ORM adapter needs to map an entity to a storage record, provided it lives in the infrastructure layer with clearly designed access.
- Behavioral tests read public outputs to assert outcomes.

A better mindset is **"hide representation that may change, expose what consumers actually need"**, rather than hiding all data and forcing every query to invoke a method that touches I/O.

### 9.2. Avoid getters that "walk through internals"

~~~typescript
order.getCustomer().getAccount().getProfile().getTier();
~~~

If the caller only needs to know **whether a promotion applies**, you can expose an appropriate policy query:

~~~typescript
const eligible = loyaltyPolicy.isEligible(order.customerSnapshot());
~~~

or a domain method if Order truly owns the decision:

~~~typescript
const eligible = order.isEligibleForLoyaltyDiscount();
~~~

There is no universal answer for every domain. What needs reducing is **dependence on internal representation chains**, not merely cutting every dot count down to one.

## 10. Applicable Refactoring Techniques

| Evidenced situation | Technique | Expected value | Risks to check |
| --- | --- | --- | --- |
| Behavior in class A mostly uses B's data and invariants. | **Move Method** to B or a domain policy with the right owner. | Rule has one owner; callers do not need internal fields. | Does B bloat into a God Object or end up importing infrastructure? |
| A reaches deeply through multiple objects for a result. | **Hide Delegate** or a named public query/DTO. | Less dependence on intermediate structures. | Creating forwarding wrapper chains that add no meaning. |
| Callers directly modify B's fields/collections. | **Encapsulate Field / Encapsulate Collection**. | Centralizes write authority and invariants. | Getter returning a mutable reference; setter remaining unconditionally open. |
| Multiple fields are updated together to keep state valid. | **Introduce Domain Operation / Value Object**. | Explicit state transitions preventing invalid combinations. | New API changes behavior; need to migrate callers, events/persistence. |
| Two modules import and know each other deeply. | **Extract Interface**, invert dependency, extract policy, or introduce a responsible mediating module. | Isolates contracts and reduces import cycles. | Adding pointless interfaces/DI when no real boundary exists. |
| An object is forced to return full internals for rendering/reporting. | **DTO/Read Model / Projection**. | Consumers get a stable read schema without domain leaking representation. | Snapshot treated as a live view; DTO used to mutate domain. |
| Multiple classes update or apply a rule on another object. | **Move Method / Extract Policy Function**. | Reduces Duplicate Code and Shotgun Surgery. | Rules that only look syntactically alike but belong to separate contracts. |
| Two classes know too much about each other with weak boundaries. | **Extract Class**, adjust ownership, or selectively **Inline Class**. | Focuses a real responsibility. | Merging classes breaks extensions or integration responsibilities; over-fragmenting. |
| Many callers know the SDK/DB structure of another module. | **Adapter / Anti-Corruption Layer**. | Isolates external APIs and maps errors/models. | Adapter leaking the SDK back out via raw getters/responses. |

One code smell does not map 1:1 to a single refactoring. You may need to combine **Encapsulate Collection** and **Move Method**, or simply **Rename** a query to clarify the contract if dependencies are already healthy.

### 10.1. When should Move Method be used?

Examine what data the behavior uses and what invariants it protects. If a method takes **Order** and mainly checks **Order.status**, **Order.paymentReference**, and **Order.total**, it is a strong candidate to move domain logic into Order.

If the method also calls a payment provider, checks user permissions, and coordinates the DB, do not move **all** of it into Order. You can **extract the state-transition rules** to the domain while keeping orchestration in the service.

### 10.2. When should Hide Delegate be used?

~~~typescript
// Before: client must know the representation chain.
const timeZone = account.preferences.localization.timeZone;

// After, when account owns this query contract:
const timeZone = account.getTimeZone();
~~~

This can reduce coupling when timezone storage changes. But if **getTimeZone()** merely wraps a path on an immutable DTO used in only one place, adding a method may not help. **Do not remove dots by piling up Middle Man layers.**

### 10.3. When should a read model be used?

An admin table needs a list containing fields from Order, Customer, and Payment. Forcing a domain entity to expose dozens of getters just to serve this table can bloat its public API.

An **OrderManagementReadModel** built at the query/presentation boundary may be a better choice: it publishes **data tailored for consumers**, while domain objects retain invariants and command APIs. If a read model contains personal or payment data, enforce access control and minimize exposed fields.

## 11. Bidirectional Dependencies and Ownership Across Modules

Inappropriate Intimacy can show up as **bidirectional imports**, especially when each module accesses both private data and internal logic of the other.

### 11.1. Example responsibility cycle

~~~text
order/
  Order.ts         ---> imports DiscountService

pricing/
  DiscountService  ---> imports Order
~~~

If Order needs DiscountService, and DiscountService needs to read the entire Order directly and call internal methods on Order, both sides depend on each other's representation and lifecycle.

One way to reorganize:

~~~text
application/
  QuoteOrderUseCase
       |
       +---> Order (provides snapshot/domain contract)
       |
       +---> DiscountPolicy (receives defined input)

domain/
  Order
  PricingSnapshot / PricingPolicy contract

infrastructure/
  DiscountPolicy implementation, if dependent on an external provider
~~~

**Note:** the diagram illustrates ownership ideas; not every project must have exactly three layers. The goal is **intentional dependency direction** where each module knows only the contract it needs.

### 11.2. Import cycles are not always caused by intimacy

Cycles can appear due to file organization or type-only imports without two domain modules interfering with each other's invariants. Conversely, **having no cycle** can still involve intimacy if PricingService unidirectionally reads 20 internal fields of Order.

Look at all four together:

1. **Compile-time dependency**: which imports, which packages, are there runtime cycles?
2. **Data dependency**: who reads/writes which fields, how deep is structural knowledge?
3. **Behavior dependency**: who makes business decisions, who must change together?
4. **Lifecycle dependency**: who instantiates, holds references, uses transactions, or releases together?

### 11.3. Do not replace a cycle with a global mutable mediator

A global **AppContext** or **ServiceLocator** may make the import graph look less cyclic, yet it hides real dependencies and makes tests prone to shared-state coupling.

It is better to identify a **properly owned shared contract**, pass dependencies via constructors/methods where appropriate, or extract a responsibility out of one of the two modules.

## 12. Cases That Should Not Be Concluded as Code Smells

### 12.1. DTO/read model following a public schema

~~~typescript
type LearnerProgressDto = Readonly<{
  learnerId: string;
  completedLessons: number;
  requiredLessons: number;
}>;

function progressPercent(dto: LearnerProgressDto): number {
  if (dto.requiredLessons === 0) return 0;
  return Math.round(
    dto.completedLessons / dto.requiredLessons * 100
  );
}
~~~

A function reading three fields of a DTO is normal: **DTOs are designed for consumers to read**. Still, the rule **requiredLessons === 0** must be verified; in the example it means 0 percent, not a universal default across every product.

### 12.2. Adapters needing to understand two contracts at a boundary

A mapper **toVendorPaymentRequest(domainPayment)** must understand both domain data and the vendor schema to translate between them. That is an intentional dependency. Do not push vendor schemas into the domain just to shorten the mapper.

It becomes concerning when **multiple application services outside the adapter** read raw vendor responses, error codes, and validation rules directly, forcing edits everywhere when the SDK changes.

### 12.3. Serializer/ORM needing controlled representation access

A persistence mapper may need to read and reconstruct private state. That is not necessarily bad if kept **within the infrastructure boundary**, through clear factory/mapper contracts and backed by rehydration tests.

However, a mapper having special privileges **does not mean every controller should be allowed to mutate state**. Special access needs narrow scope and clear justification.

### 12.4. Objects collaborating closely within an aggregate

An aggregate may contain multiple child objects enforcing a single invariant together. Close coordination among them **can be reasonable within the aggregate boundary**, as long as data is not arbitrarily exposed outside and an owner manages transactions/consistency.

If each child object is treated as an independent service where changing one forces all others to edit numerous secret fields, revisit the aggregate boundary or ownership split.

### 12.5. Algorithms needing access to data structures

A tree traversal, graph algorithm, or parser may need to know nodes, children, and tokens as **published in the algorithm's API**. Reading many fields is not automatically inappropriate intimacy; it may be the data structure's contract itself.

Evaluate by **stability and scope of the schema**, rather than blindly applying "one dot is good, three dots is bad".

## 13. Diagnosing with Realistic Changes

Suppose the team changes how Order stores discounts from **discountPercent** to **per-line VND adjustments**. We can use this requirement to evaluate coupling:

| Component | Before reducing intimacy | After establishing a proper API/owner |
| --- | --- | --- |
| **Order** | Only holds state; callers calculate total. | Responsible for total or PricingPolicy contract. |
| **PaymentCompletion** | Knows discountPercent and formula. | Only calls **confirmPayment** with verified amount. |
| **Summary builder** | Reads lines and discountPercent to recalculate. | Uses **OrderSummary**/contracted query. |
| **UI** | May rely on **order.state** structure. | Receives display data, unaware of representation. |
| **Persistence** | Maps raw OrderStateBefore. | Still needs migration/mapper, but only persistence handles schema. |
| **Tests** | Accesses internal fields to assert results. | Verifies **totalVnd/summary/confirmPayment** and invariants. |

If changing the representation only requires editing **Order and its mapper**, while contract-following callers continue to run, that is evidence that coupling decreased.

### 13.1. Supporting metrics and signals

| Evidence / Metric | Helps observe | Does not prove on its own |
| --- | --- | --- |
| **Locations accessing internal fields from other modules** | Degree of representation leakage. | That every access is wrong; intentional DTOs/read models exist. |
| **Modules requiring edits on representation change** | Change cost due to coupling. | That every multi-module change is bad design. |
| **Fan-in/fan-out and dependency graph** | Broad dependencies, import cycles, or shared owners. | Does not fully detect reflection, plugins, and runtime data coupling. |
| **Cyclomatic/cognitive complexity in callers** | Callers recreating multiple decision branches. | That branches always belong in an entity. |
| **Churn/co-change from PRs** | Modules frequently changing together for one invariant. | Co-change from large releases or unrelated requirements. |
| **Getter/setter counts and exposed mutable state** | Candidates for read/write permission leaks. | That a DTO with many getters is wrong. |
| **Test failures when renaming a private field** | Tests overly coupled to representation. | Infrastructure/serializer tests legitimately verifying schemas. |
| **Bugs from invalid states** | Evidence of consequences of mutating state outside the owner. | A single bug does not prove root cause or optimal fix. |

There are no hard thresholds like "more than three dots is a smell" or "more than five getters requires refactoring". Prioritize dependencies that **make real changes dangerous or sprawling**.

## 14. Step-by-Step Verifiable Refactoring Workflow

### Step 1 — State a hypothesis with a concrete consequence

For example: "PaymentCompletion mutates **Order.state** directly, so another caller could mark PAID without verifying the amount; changing representation requires editing multiple helpers."

This is a testable hypothesis, unlike judging "Order has many getters so it is bad."

### Step 2 — Identify owners of invariants and behavior

List decisions belonging to Order (totals, status, confirmation preconditions) and those belonging to PaymentVerifier, repository, and presenter. Verify with business owners: if Order is actually just an exchange payload, do not force a rich behavioral entity model without checking architecture.

### Step 3 — Map callers and read/write paths

Check:

- Direct imports and method/field accesses.
- Getters returning mutable objects, nested aliases, setters, and helpers.
- Subclasses, friend access, reflection, test hacks, or serialization.
- Dependency injection, lifecycle, and public exports.
- Plugins, event handlers, generated code, and external consumers if any.
- ORM mappings, migrations, and stored data snapshots.

Record explicitly what is **checked**, **unchecked**, or **not applicable**. **Find Usages = 0** in a repository does not prove a public API has no users.

### Step 4 — Put protective tests in place before moving logic

Test verified outputs and required error paths: totals, discounts, DRAFT/PAID status, payment amount mismatch, empty reference, re-confirmation, and snapshots. For real I/O, add contract/integration tests for the provider, DB, and transactions.

If old behavior has a bug, write a test reproducing it and explicitly mark it as an **intentional bug fix**, rather than mixing it up with behavior-preserving refactoring.

### Step 5 — Create an intent-revealing public API

For example, **totalVnd**, **confirmPayment**, **summary**. Do not merely add public getters for every field and leave callers calculating rules. Return **values/DTOs** when callers need to read; provide **commands** when state must change.

### Step 6 — Migrate callers incrementally, keeping one source of decisions

Migrate PaymentCompletion first, then summary/presenter, controllers/jobs, and tests. During migration, you may keep compatibility facades/adapters delegating to the new API, but **do not leave two independent versions of the same formula or invariant**.

### Step 7 — Narrow access to representation

Once supported callers have migrated, remove public mutable paths or restrict them by contract. If data is exported to a public package, apply deprecation/versioning rather than removing immediately.

Do not force every persistence mapper to read private fields via hacks; design an intentional, tested mapping/rehydration boundary.

### Step 8 — Re-check the dependency graph and tests

Inspect which modules still know **Order.state.lines/discountPercent/status** directly. Check whether dependencies are more unidirectional, whether pointless middleman classes appeared, and whether Order pulled in I/O or presentation responsibilities.

### Step 9 — Evaluate with a new change scenario

Try changing discount representation or adding a **REFUNDED** status as a hypothetical requirement. Which places need edits? Do tests highlight missing transitions/contracts? Do callers still mutate fields directly? Does the repository handle versions and legacy data?

**Success** means a decision has an owner, callers do not have to remember representation, and invariants are protected—not that the count of classes/getters drops to zero.

## 15. Common Pitfalls When "Fixing" Intimacy

### 15.1. Turning public fields into dozens of setters

**Symptom:** Order no longer has public fields, yet the service still calls **setStatus**, **setPaymentReference**, and **setTotal** in a manual sequence.

**Problem:** authority to create invalid states still resides outside the owner. Consider a domain operation holding all checks and transitions.

### 15.2. Moving all logic into a God Object

**Symptom:** Order gains HTTP calls, database transactions, payment SDKs, email templates, and reporting.

**Problem:** caller knowledge of Order decreases, but Order now depends on too many external boundaries. Separate **domain invariants**, **use-case orchestration**, **infrastructure**, and **presentation** by actual responsibility.

### 15.3. Creating chained wrappers without reducing knowledge

~~~text
CheckoutService
    -> OrderFacade
    -> OrderManager
    -> OrderAccessor
    -> Order.state
~~~

If layers merely forward getters while callers still decide rules, you have added **Middle Man** and likely preserved Inappropriate Intimacy. A proper contract is a **named decision or result**, not merely relocating a field chain.

### 15.4. Creating a DTO and letting consumers write it back to domain

An **OrderSummary** is designed for reading. If the UI edits the summary and a service applies the whole object back onto Order without validation/versioning, invariant ownership leaks again.

**Query/read models** and **command/update requests** should have separate contracts: update inputs must be validated, authorized, and executed through the owner.

### 15.5. Blindly replacing every method with "Tell, Don't Ask"

UI/reports need data, yet are forced to invoke multiple side-effecting methods just to render a table. That is not good encapsulation. Allow clear read-contract data while keeping side effects named and controlled.

### 15.6. Changing APIs while ignoring lifecycle/persistence

New code passes unit tests, yet the ORM fails to rehydrate private state, serialization drops paymentReference, or a second callback overwrites state. Check **runtime** consumers and legacy data, especially when the class is a public library API or persisted entity.

## 16. Practical Comparison Scenarios

### Scenario A — Billing reads customer info deeply

**Observation:** **BillingService** computes loyalty discounts via **order.customer.account.profile.tier.level**.

**Assessment:** ask whether loyalty discount belongs to PricingPolicy or Order, and whether customer tier is published via a valid snapshot. You can pass a named **CustomerTier** or **PricingContext** to the policy instead of depending on the whole account/profile tree. Never let Billing mutate profile just to compute pricing.

### Scenario B — Controller mutates Enrollment state directly

**Observation:** after each lesson, the controller increments **enrollment.completedCount** and assigns **status = "COMPLETED"**.

**Assessment:** the controller owns domain rules and can produce inconsistent state. **enrollment.completeLesson(lessonId)** may be an appropriate API, tested against duplicate completion and verifying the lesson belongs to the course. With concurrent updates, storage versioning/transactions are required.

### Scenario C — Mapper knows database details

**Observation:** **OrderPersistenceMapper** reads DB record fields and constructs the entity.

**Assessment:** this can be intentional coupling at the infrastructure boundary. Do not force the domain entity to import the ORM just to eliminate the mapper. Verify mapping contracts, historical data, and access scope.

### Scenario D — Two services call each other

**Observation:** **OrderService** imports **BillingService**; BillingService imports OrderService to get discounts and write status.

**Assessment:** high likelihood of overlapping responsibilities and a dependency cycle. Analyze a real request: who owns totals/transitions, who orchestrates the use case, who verifies the provider? Extract contracts or policies and remove the reverse import if appropriate; do not replace it with a mutable singleton mediator.

### Scenario E — UI only reads a DTO

**Observation:** a component displays **orderSummary.status**, **orderSummary.totalVnd**, and **orderSummary.paymentReference**.

**Assessment:** if the DTO is the published API for the UI, this is contract-compliant data usage. No need to force the component to call **order.renderPaymentStatusInVietnamese()**; localization may belong in presentation. Just ensure sensitive fields are properly authorized for display.

### Scenario F — Small class with few methods protecting an invariant

**Observation:** **TimeInterval** has only two fields and a factory checking **start < end**.

**Assessment:** little code does not mean little value. If multiple callers mutate start/end directly, an immutable value object or shifting API can prevent invalid states. Do not delete it in favor of two raw numbers merely to reduce class count.

### Scenario G — Adapter translates provider errors

**Observation:** **PaymentAdapter** knows raw SDK error codes and maps them to domain **PaymentFailure**.

**Assessment:** that is an intentional integration responsibility. Intimacy becomes concerning if Order, controllers, and email all depend on raw SDK error codes, or if the adapter is allowed to mutate arbitrary internal fields of Order.

### Scenario H — Two classes share a mutable array

**Observation:** **InventoryService** holds a direct reference to **order.lines** and changes quantities when stock is short.

**Assessment:** likely violates Order ownership; inventory changes should not silently alter a confirmed customer order. Establish contracts for adjustment proposals, backorders, or validated commands; test order snapshots and concurrency.

### Scenario I — Tests abuse private fields

**Observation:** a unit test uses an **as any** cast to set **order.state** to PAID before invoking another feature.

**Assessment:** the test depends on representation and can bypass invariants. Use a factory/test builder or execute domain commands to prepare valid state; only use special rehydration hooks when justified and controlled.

### Scenario J — A report needs many fields from Order

**Observation:** a report reads 25 fields from Order and Customer.

**Assessment:** do not automatically add 25 getters to the domain model. A query-layer projection/DTO can optimize reporting with a clear schema and access control. **Do not judge by field count alone**: a report is a data consumer, not a transition owner.

### Scenario K — "Fixing" by creating one huge Facade

**Observation:** the team puts all getters and setters of Order, Payment, and Inventory into **BusinessFacade** with hundreds of methods.

**Assessment:** likely creates a new **Large Class/Middle Man** without reducing coupling. A facade helps when it publishes a **stable use-case contract**; it does not help when it merely serves as a pass-through across modules.

### Scenario L — Public API and plugin extensions

**Observation:** class **Order** exports fields under an SDK for partner plugins. Internally, the team wants to switch to private state and methods.

**Assessment:** even if the new API is better, removing old fields is a **breaking change** for supported consumers. Audit API contracts, deprecation, versioning, migration, and plugin tests. Do not treat "Find Usages = 0" inside the repo as proof nobody uses it.

## 17. Self-Check Exercises

### Exercise 1 — Where is the risk?

~~~typescript
const lines = order.getLines();
lines[0].quantity = 99;
~~~

**Question:** Why can this still be Inappropriate Intimacy even though **getLines()** is a public method?

**Hint:** The getter may return a mutable reference to internal data, letting callers break invariants and exposing mutations to other readers. Check the getter contract and ownership; consider snapshots or validated commands.

### Exercise 2 — Is adding setters enough?

**Order** previously had public **status** and **paymentReference**. After refactoring, they are private, but public **setStatus** and **setPaymentReference** are added.

**Question:** What main risk remains?

**Hint:** Callers can still set PAID when reference is empty or amount is unverified. Shift from "field setters" to **invariant-protecting operations**, such as **confirmPayment**.

### Exercise 3 — DTO or domain object?

A React component reads **OrderSummary.totalVnd**, **status**, and **orderId** from API JSON.

**Question:** Should this be changed into three network calls to domain methods to avoid reading fields?

**Hint:** No justification for doing so. A DTO is a client-facing data contract; reading fields is normal. Protect authorization and formatting rather than forcing the UI to know domain internals.

### Exercise 4 — Where should Move Method go?

A PaymentService checks **Order.status**/amount, verifies webhook signatures, and persists to the DB.

**Question:** Should the entire method be moved into Order?

**Hint:** No. Order can own transitions; verification, transactions, and persistence belong at application/integration boundaries. Split responsibilities based on evidence.

### Exercise 5 — Are Message Chains always wrong?

~~~typescript
const zip = response.customer.shippingAddress.postalCode;
~~~

**Question:** Is this definitely Inappropriate Intimacy?

**Hint:** No. If **response** is a DTO under a published schema, this access path may be valid. If it is another service's private representation tree, the dependency may be too deep; assess by contract and change risk.

### Exercise 6 — Tests overly coupled to representation

A test directly sets **order.state.status = "PAID"** to arrange test data.

**Question:** How can the test be improved?

**Hint:** Use domain commands along valid flows, fixture factories, or builders aligned with test contracts. If historical data rehydration is needed, make a dedicated API explicit and check invariants so tests do not accidentally sanction arbitrary mutations in production code.

### Exercise 7 — Two classes with bidirectional dependencies

**PricingService** imports **OrderService** to get customer tier; **OrderService** imports PricingService to compute totals.

**Question:** What should be investigated before choosing Extract Interface?

**Hint:** Identify who owns tier, how snapshots are provided, reasons to change, and where orchestration lives. An interface helps when it defines the right contract; an interface that merely wraps a logical dependency cycle without fixing responsibilities may not help.

### Exercise 8 — Changing representation

Order changes from **discountPercent** to **adjustmentsVnd**. Previously, controller, invoice, and payment handler all read discountPercent directly.

**Question:** How do you evaluate whether the refactoring succeeded?

**Hint:** Consumers using **totalVnd/OrderSummary** do not need edits for the representation change; only the owner and mapper may need updates. Monetary and historical contract tests continue to pass.

### Exercise 9 — Do not confuse payment with DB persistence

**Order.confirmPayment** only mutates state in memory. Two callbacks simultaneously load DRAFT and both save state.

**Question:** Is encapsulation inside Order enough to prevent double processing?

**Hint:** Not yet. You must handle idempotency, versioning/concurrency/transactions, and outbox per integration contracts; domain invariant boundaries and storage consistency boundaries are distinct.

### Exercise 10 — Small value object

A **Money** class has a factory checking currency units and same-currency addition, around 30 lines total. The team wants to remove it and use raw numbers.

**Question:** Does few lines mean unnecessary structure?

**Hint:** No. It can protect invariants and prevent Primitive Obsession. Evaluate actual responsibilities and error prevention rather than LOC.

### Exercise 11 — A wrapper for every getter

To remove **order.customer.profile.tier**, the team adds **getTier** to Profile, Customer, Order, and CheckoutFacade; the controller still calculates loyalty discounts itself.

**Question:** What remains unresolved?

**Hint:** Decision authority still lives in the controller, now with added Middle Men. Clarify who owns the policy, pass a contracted **tier**, or let a domain policy decide.

### Exercise 12 — A mapper with special privileges

An ORM mapper is permitted to read internal entity data to persist to the DB and use a factory to reconstruct entities.

**Question:** Should the mapper be banned as Inappropriate Intimacy?

**Hint:** Not automatically. This can be intentional coupling at the infrastructure boundary. What matters is narrow privilege scope, tested schemas/rehydration, and keeping the domain independent of the ORM.

### Exercise 13 — Public API with unverified consumers

An SDK has a public field **order.state**. Internal search finds no usages, but the SDK is distributed to partners.

**Question:** Can the field be removed in a patch release?

**Hint:** No, if compatibility is promised. Check external consumers, deprecation/semver policies, migrations, and contract tests; lack of internal usages does not prove zero external users.

### Exercise 14 — Distinguishing read models from update permissions

The UI receives **OrderSummary** for display; a new endpoint accepts sending back the edited summary to update Order.

**Question:** What risk arises?

**Hint:** The UI could alter status/paymentReference without going through domain operations, causing overposting or loss of write control. Separate command requests with validation/authorization and apply them via the owner, rather than using a read DTO as an unconditional update contract.

### Exercise 15 — Choosing between two refactorings

One 12-line helper only checks whether **Order** can transition to PAID; another 300-line helper checks the order, talks to the SDK, and manages transactions.

**Question:** Should the same technique be used for both?

**Hint:** No. The first helper is a Move Method candidate to Order. The second can extract transition logic to Order while keeping verification/persistence in the application service; add side-effect/transaction tests.

## 18. Diagnostic Note Template for Code Reviews

| Item | Questions and evidence to record |
| --- | --- |
| **Component pair** | Which details of B does A know or mutate? Is the dependency bidirectional? |
| **Concrete symptom** | Field changes break many callers, invariant bugs, duplicated policies, cycles, or brittle tests? |
| **Owner of data/invariants** | Who is responsible for keeping state valid and owns the reason to change? |
| **Access classification** | Reading a contracted DTO, domain query, domain command, or accessing internal representation/aliases? |
| **Exposed write access** | Public fields, setters, mutable collections, friend access, casts, or reflection? |
| **Callers** | Direct imports, DI, inheritance, plugins, generated code, ORM, public APIs, and external consumers? |
| **Counter-evidence** | Narrowly scoped mapper/adapter, published DTO, or intentional intra-aggregate coupling? |
| **Expected change path** | When changing representation/rules, which modules must change? |
| **Approach** | Move Method, Encapsulate Collection, domain command, read model, Hide Delegate, Extract Interface, or leave as is? |
| **Boundaries to protect** | Domain invariants, transactions, I/O, authorization, history, public contracts, plugins, or serialization. |
| **Tests** | Before/after results, error cases, state transitions, aliases, persistence, API consumers, concurrency? |
| **Migration** | Which callers migrate first, which bridges/deprecations stay, and removal conditions? |
| **Success criteria** | Fewer places knowing representation, single owner for invariants, no new Middle Man/God Object, contracts remain valid. |

## Key Takeaways

- **Inappropriate Intimacy** is not "two classes interacting," but **one component depending too deeply on how another stores data, enforces invariants, or operates internally**.
- **Public does not equal a proper boundary.** Getters returning mutable references or unconditional setters can still expose write access and business decisions.
- **Separate read access from write access.** DTOs/read models with clear fields are valid; domain entities should protect transitions and invariants via meaningful APIs.
- **Place behavior on the right owner**, but do not pull HTTP, SDKs, repositories, or presentation into entities just to reduce Feature Envy.
- **Reduce coupling via stable contracts**, such as commands/queries, snapshots, policy inputs, or adapters; do not merely add a wrapper for every dot.
- **Verify caller scope**, including DI, ORMs, plugins, generated code, and external consumers. Removing old APIs can be a breaking change.
- **Protect behavior and data**: test valid states, errors, monetary calculations, aliases, and persistence. In-memory encapsulation does not solve concurrency/transactions on its own.
- **Evaluate with a realistic change:** does altering representation or an invariant require fewer unrelated modules to change?

Whenever class A repeatedly reaches into B's fields, nested getters, or state, ask: **"Does A need a contracted result/behavior, or is it doing B's work using knowledge of how B is built?", "Who should own this decision?", "When changing B's representation, can A remain untouched?"**. Answering through responsibilities, callers, and tests helps identify Inappropriate Intimacy without breaking truly valuable collaboration boundaries.
