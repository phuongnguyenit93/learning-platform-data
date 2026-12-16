# Designing Interfaces Between Parts After Splitting

An `OrderService` in a retail system decides country taxes, calls the payment SDK, and builds HTML invoice content. Whenever tax regulations change, the team edits this class. When the payment provider updates its API, they edit the same class. When branding updates the invoice template, they keep editing it. A class with **multiple independent reasons to change** is a sign of **Divergent Change**.

Splitting a large class into smaller modules is only the first step. If after splitting, every module accepts the entire `OrderEntity`, imports SDK types, calls into each other via numerous getters, or interprets transaction states its own way, the system remains hard to change. **The interfaces between parts** determine whether splitting truly reduces coupling or merely turns one large class into many tightly coupled classes.

This lesson belongs to the **Multiple Reasons to Change** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks around responsibilities and maintainability, verifying with context, tests, and metrics, and selecting appropriate refactoring techniques.

Focus of this lesson:

> **After splitting a component by reasons to change, design contracts so each part knows only the data and behavior needed for its responsibility. Contracts must state semantics, errors, states, ownership, and timing explicitly—not merely agree on method names or data types.**

We will use an order-placement example to design boundaries across application, domain, tax, payment, persistence, and presentation; compare before and after in TypeScript; write illustrative contract tests; and determine when to use an interface, DTO, value object, event, or simple direct call.

## 1. Why Splitting Classes Is Not Enough

Picture a legacy service:

~~~text
OrderService
  ├── read order and validate status
  ├── calculate tax by region/country
  ├── call payment provider
  ├── update order status
  ├── generate HTML invoice
  └── send confirmation email
~~~

These responsibilities change for different reasons:

| Reason to Change | Example Trigger | Part That Should Own the Decision |
| --- | --- | --- |
| Tax rules | Tax rates, exemptions, jurisdictions, or rounding change | Tax policy / domain calculation |
| Payment provider | SDK, authentication, states, or provider errors change | Payment adapter / integration |
| Order rules | Disallow confirming out-of-stock or canceled orders | Order domain / application use case |
| Invoice template | Branding, language, HTML/PDF, or accessibility change | Presentation / receipt renderer |
| Persistence | Schema, indexes, transactions, or database change | Persistence adapter / repository |

When one class has to change for multiple independent groups, **Divergent Change** is occurring. Splitting by responsibility might yield `TaxPolicy`, `PaymentGatewayAdapter`, `OrderPlacementService`, `ReceiptRenderer`, and `OrderRepository`.

However, splitting class names does not guarantee good boundaries. For instance, `OrderService` could be replaced by:

~~~text
OrderCoordinator
  → TaxManager
  → PaymentManager
  → InvoiceManager
  → RepositoryManager
~~~

If all those managers accept the raw `OrderEntity`, access each other's fields, and forward raw SDK responses, the system simply gained extra routing layers. **Interfaces must express responsibilities and semantics**, not just create more classes.

### 1.1. Distinguishing Divergent Change and Shotgun Surgery

| Code Smell | Where to Look From | Example |
| --- | --- | --- |
| **Divergent Change** | One class/module changing for many unrelated reasons | `OrderService` changes when tax, payment, and HTML change |
| **Shotgun Surgery** | One business change forcing edits in many places | Changing a shipping fee threshold edits cart, checkout, banner, and email |

Both smells can appear together. Splitting `OrderService` reduces multiple reasons to change in one spot; good interface design ensures each change propagates only to parts that genuinely need to know. If a new contract breaks every time one adapter changes implementation, **Shotgun Surgery can emerge at the new boundaries**.

### 1.2. Split by Reason to Change, Not Line Count

A 400-line class does not automatically need four 100-line classes. A 400-line algorithm can still be one highly cohesive responsibility. Conversely, a 60-line class mixing tax, payment, and presentation may already carry three reasons to change.

Ask:

- Who requests changes to this part?
- Which regulations or contracts govern it?
- Can that change happen without altering the rest?
- Who is responsible for testing and releasing that part?
- What data must cross the boundary for the consumer to do its job?

Those questions establish boundaries before you define interfaces.

## 2. An Interface Is a Contract Between Provider and Consumer

In this lesson, an **interface** is not just the TypeScript `interface` keyword. It is the observable contract between two parts:

- **Consumer:** the part needing a capability or data.
- **Provider:** the part supplying that capability or data.
- **Contract:** defines inputs, outputs, failures, states, timing, and guarantees.
- **Boundary:** the point where data or control crosses from one part to another.

A contract can be expressed via:

- TypeScript `interface` or `type`;
- Semantic DTOs/value objects;
- HTTP/JSON schemas or message/event schemas;
- Function signatures and behavioral documentation;
- Database port / repository contracts;
- Protocols verified by contract tests.

### 2.1. Same Signature Does Not Mean Same Contract

~~~ts
interface PaymentPort {
  charge(amount: number): Promise<boolean>;
}
~~~

That signature fails to state:

- Whether `amount` is VND, cents, or another currency's minor unit;
- Whether `true` means authorized, captured, or merely request accepted;
- When retries are safe;
- Whether a timeout error can happen after the provider already processed the charge;
- Whether an idempotency key is required;
- How transactions can be refunded or voided.

Two adapters implementing `PaymentPort` while interpreting `true` differently force callers to guess. A good interface must **eliminate guesswork through an explicit contract**.

### 2.2. What Questions Should a Good Contract Answer?

| Element | Questions to Answer |
| --- | --- |
| Input | Which fields are required, in what units, and within what valid ranges? |
| Output | What does the value represent, can it be missing, does it carry snapshot/version info? |
| Failure | How are business failures, validation failures, and infrastructure failures distinguished? |
| State | Which state transitions are allowed, and who owns invariants? |
| Time | When the Promise resolves, is the operation finalized or merely accepted? |
| Side effects | Does it write data, move money, emit events, or mutate state? |
| Ownership | Who has authority to create, modify, and version the data? |
| Compatibility | When the contract changes, how do consumers migrate? |

Not every internal interface needs a lengthy document. Yet anything **affecting consumer decisions** must be stated clearly and tested.

## 3. Identifying Boundaries from Reasons to Change

For the order-placement example, we have five responsibility areas. This is an initial split; real systems may merge or subdivide further depending on owners, transactions, and lifecycles.

| Part | Primary Responsibility | Should Know | Should Not Depend Directly On |
| --- | --- | --- | --- |
| Order domain | Order invariants and states | Order lines, status, domain values | Payment SDK, HTML, ORM |
| Application / use case | Orchestrating order placement | Domain, required ports | Provider endpoints/details |
| Tax policy | Calculating tax from inputs and policy version | Jurisdiction, taxable amounts, policy version | Order ORM, payment SDK |
| Payment integration | Translating application contract to provider | Payment port, provider SDK | HTML, internal persistence entities |
| Receipt presentation | Presenting invoice snapshot | Receipt data, locale/theme | ORM entities, payment SDK |
| Persistence | Saving and loading aggregates/snapshots | Storage mapping and transactions | HTML templates, provider SDK |

### 3.1. Do Not Split Boundaries Mechanically by Department Name

One team can own multiple modules; one module can have multiple contributors. Boundaries should rest on **reasons to change, invariants, and contracts**, and only then account for team structure.

For example, if tax is a core rule directly determining the amount collected, it may live in domain/application policies. If fetching rates requires calling an external authority, an infrastructure adapter can fetch data without substituting its own business decisions.

### 3.2. Dependency Direction Matters More Than Interface Count

An architecture can place interfaces on the consumer side so the orchestrator owns the contracts it needs:

~~~mermaid
flowchart TD
    U["Order placement use case"] --> TP["TaxPolicy port"]
    U --> PP["PaymentPort"]
    U --> RP["OrderRepository port"]
    TP -. "implemented by" .-> TA["Tax adapter / policy implementation"]
    PP -. "implemented by" .-> PA["Payment provider adapter"]
    RP -. "implemented by" .-> DB["Persistence adapter"]
    U --> OD["Order domain"]
    OD --> SS["Confirmed order snapshot"]
    SS --> RR["Receipt renderer"]
~~~

The diagram shows conceptual dependency direction: the application calls needed contracts; adapters know external details and translate them into those contracts. **Not every project needs one port per box.** If a pure helper is strictly internal, direct calls can be clearer with less ceremony.

## 4. Before Refactoring: OrderService Knows Too Many Details

The following example is abbreviated to demonstrate coupling. It is not a production payment/tax implementation:

~~~ts
// order-service-before.ts
type Order = {
  id: string;
  country: string;
  subtotalCents: number;
  currency: string;
  status: "draft" | "confirmed";
  customerEmail: string;
};

type TaxSdk = {
  calculate(input: {
    country_code: string;
    amount_minor: number;
  }): Promise<{ tax_minor: number; rate_code: string }>;
};

type PaymentSdk = {
  createCharge(input: {
    amount: number;
    currency: string;
  }): Promise<{ result: string; ref: string }>;
};

type OrderRepository = {
  save(order: Order): Promise<void>;
};

export class OrderService {
  constructor(
    private readonly taxSdk: TaxSdk,
    private readonly paymentSdk: PaymentSdk,
    private readonly orders: OrderRepository
  ) {}

  async place(order: Order): Promise<string> {
    if (order.status !== "draft") {
      throw new Error("Order is not a draft");
    }

    const tax = await this.taxSdk.calculate({
      country_code: order.country,
      amount_minor: order.subtotalCents,
    });
    const total = order.subtotalCents + tax.tax_minor;

    const payment = await this.paymentSdk.createCharge({
      amount: total,
      currency: order.currency,
    });
    if (payment.result !== "success") {
      throw new Error("Payment failed");
    }

    order.status = "confirmed";
    await this.orders.save(order);

    return (
      "<h1>Order " + order.id + "</h1>" +
      "<p>Total: " + total + "</p>" +
      "<p>Payment: " + payment.ref + "</p>" +
      "<p>Contact: " + order.customerEmail + "</p>"
    );
  }
}
~~~

Issues in this example:

- The order service knows field names of both the **Tax SDK** and **Payment SDK**.
- `payment.result === "success"` guesses at provider state semantics.
- Currency units and tax addition rules are not explicitly modeled.
- HTML is concatenated directly inside the application workflow.
- `Order` is a mutable object whose status flips before persistence finishes.
- If the provider succeeds and `orders.save` fails, an external transaction may have been captured while the order remains unsaved.
- Consumers/tests have to mock details of both SDKs and the repository.

Splitting into three classes while still passing `Order` and `PaymentSdkResponse` across every layer would leave the core issues unresolved. We must define **contracts between the parts**.

## 5. Designing Semantic Data Types Before Writing Ports

Start with small value objects that carry explicit units. The example uses a single currency `VND` and integer amounts; no currency conversion is performed.

~~~ts
// order-contracts.ts
export type Money = Readonly<{
  amountMinor: number;
  currency: "VND";
}>;

export type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPrice: Money;
}>;

export type OrderDraft = Readonly<{
  orderId: string;
  countryCode: string;
  lines: readonly OrderLine[];
  customerEmail: string;
}>;

export type TaxInput = Readonly<{
  countryCode: string;
  taxableSubtotal: Money;
}>;

export type TaxQuote = Readonly<{
  amount: Money;
  jurisdictionCode: string;
  policyVersion: string;
  calculatedAt: string;
}>;

export type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  idempotencyKey: string;
}>;

export type PaymentOutcome =
  | Readonly<{
      kind: "authorized";
      authorizationId: string;
    }>
  | Readonly<{
      kind: "declined";
      reasonCode: string;
    }>
  | Readonly<{
      kind: "pending";
      operationId: string;
    }>;

export type ReceiptSnapshot = Readonly<{
  orderId: string;
  lines: readonly Readonly<{
    description: string;
    quantity: number;
    lineTotal: Money;
  }>[];
  subtotal: Money;
  tax: Money;
  total: Money;
  paymentReference: string;
  confirmedAt: string;
}>;
~~~

These types intentionally **avoid SDK field names** like `amount_minor`, `country_code`, or `ref`. They speak the application's language.

### 5.1. Why Not Pass the Entire OrderEntity Across Every Interface?

If the tax adapter receives the entire `OrderEntity`, it can access status, customer info, payment reference, and unrelated fields. That:

- Increases coupling to internal schemas;
- Forces tax tests to construct a large aggregate;
- Risks the adapter mutating state by mistake or holding mutable aliases;
- Can force adapter edits whenever `Order` gains fields or changes ORM models;
- Makes controlling personal data sent to external systems harder.

A `TaxInput` containing only country and taxable subtotal clearly states **what the tax policy needs**. A `ReceiptSnapshot` containing finalized facts clearly states what the renderer is allowed to present.

### 5.2. Money Must Carry Units

A raw `number` could mean VND, cents, USD, or basis points. In a multi-currency system, you should not declare `amount: number` and hope callers remember the unit.

In this simple example, `Money.currency` is the literal `"VND"`. Multi-currency systems need proper currency codes, validation, and rules allowing addition only when currencies match. Never add two `Money` values of different currencies merely because both are integers.

### 5.3. Snapshots Differ from Mutable Entities

`ReceiptSnapshot` is data captured at confirmation time. It is not an `OrderEntity` carrying all methods and ORM relations. The renderer only needs facts to draw an invoice; it does not need permission to mutate order status.

TypeScript's `Readonly` prevents modification via certain compile-time paths, yet does not deep-freeze runtime objects. When snapshots must be protected from mutation, create proper copies, avoid sharing mutable aliases, and control serialization/persistence.

## 6. Designing Contracts by Responsibility

Using the data types above, we define ports. A port should contain only operations serving **one capability and one reason to change**.

### 6.1. TaxPolicy

~~~ts
// tax-policy.ts
import {
  type TaxInput,
  type TaxQuote,
} from "./order-contracts";

export interface TaxPolicy {
  quote(input: TaxInput): Promise<TaxQuote>;
}
~~~

This contract clarifies:

- Inputs are normalized into application vocabulary;
- Outputs include monetary amount, jurisdiction, policy version, and calculation timestamp;
- Consumers do not need to know which fields the tax SDK returns;
- Implementations can be pure policies, internal services, or adapters to external sources.

If tax calculation is strictly pure and fast, `quote` can be synchronous; if it calls an external service, a Promise fits. **Do not choose async solely because other services are async**; reflect actual I/O and timing contracts.

### 6.2. PaymentPort

~~~ts
// payment-port.ts
import {
  type PaymentOutcome,
  type PaymentRequest,
} from "./order-contracts";

export interface PaymentPort {
  authorize(request: PaymentRequest): Promise<PaymentOutcome>;
}
~~~

This contract does not return `boolean`. It distinguishes:

- `authorized`: the provider confirmed authorization semantics;
- `declined`: the provider declined with a mapped reason code;
- `pending`: no final result yet, returning an operation ID for follow-up.

**Authorize does not equal capture/settlement.** If the use case requires capture, refund, or void, define operations and states matching the real payment contract. Do not lump everything into `charge()` returning `success`.

### 6.3. OrderRepository

~~~ts
// order-repository.ts
import {
  type OrderDraft,
  type ReceiptSnapshot,
} from "./order-contracts";

export interface OrderRepository {
  loadDraft(orderId: string): Promise<OrderDraft | undefined>;
  saveConfirmation(snapshot: ReceiptSnapshot): Promise<void>;
}
~~~

This is a minimal illustrative port. In real systems, repositories usually persist domain aggregates and snapshots under transactions/versions rather than solely saving `ReceiptSnapshot`. What matters is that **the application does not depend on ORM entities or query builders**.

### 6.4. ReceiptRenderer

~~~ts
// receipt-renderer.ts
import {
  type ReceiptSnapshot,
} from "./order-contracts";

export type RenderedReceipt = Readonly<{
  content: string;
  contentType: "text/html";
}>;

export interface ReceiptRenderer {
  render(snapshot: ReceiptSnapshot): RenderedReceipt;
}
~~~

If there is only one renderer and no need to swap implementations or isolate test boundaries, a pure function can replace the interface. Ports add value when multiple formats/implementations are substituted or the application needs to govern the contract. **Not every class needs its own interface.**

## 7. Contracts with Clear Dependency Direction

Contracts are defined using application types while adapters translate to SDKs. For example:

~~~mermaid
flowchart TD
    APP["OrderPlacementService"] --> TP["TaxPolicy"]
    APP --> PAY["PaymentPort"]
    APP --> REPO["OrderRepository"]
    APP --> DOMAIN["Order domain rules"]
    TAX["External tax SDK adapter"] -. "implements/maps" .-> TP
    PSP["Payment provider adapter"] -. "implements/maps" .-> PAY
    DB["Database repository adapter"] -. "implements" .-> REPO
    APP --> SNAP["ReceiptSnapshot"]
    SNAP --> RENDER["ReceiptRenderer / presentation"]
~~~

A helpful principle: **infrastructure details depend on application contracts**, rather than domain/application code importing SDK types. This lets you swap providers or databases without forcing every consumer to understand external schemas.

### 7.1. Who Owns the Interface?

Interfaces belong on the side of **the consumer needing the capability**, if doing so lets the consumer express its exact requirements. For example:

- Application owns `PaymentPort` because the use case needs to authorize an amount with an idempotency key.
- Tax domain/application owns `TaxPolicy` because the use case needs a tax quote with jurisdiction/version.
- Presentation may own `ReceiptSnapshot`/renderer contracts if they form an internal presentation boundary.

This is not a rigid rule. For public APIs between independent packages, contracts may live in a shared package or versioned schema registry. What to avoid is **letting a provider SDK dictate vocabulary and data types across the entire application**.

### 7.2. Avoid Interfaces Depending Backward on Implementations

~~~ts
// Avoid: application contract exposes SDK types.
import { ProviderChargeResponse } from "payment-sdk";

interface BadPaymentPort {
  authorize(input: ProviderChargeResponse): Promise<ProviderChargeResponse>;
}
~~~

If consumers must import `payment-sdk`, even changing adapters without swapping providers can force consumer edits. Define application-owned inputs/outputs and map inside the adapter.

### 7.3. Do Not Create an Overly Broad "CommonService"

~~~ts
// Anti-pattern: one interface for everything.
interface CommonOrderService {
  calculateTax(order: unknown): Promise<unknown>;
  charge(order: unknown): Promise<unknown>;
  render(order: unknown): string;
  save(order: unknown): Promise<void>;
  sendEmail(order: unknown): Promise<void>;
}
~~~

This interface does not reduce divergent change: changes to tax, payment, HTML, persistence, or email can all break the same contract. It also forces consumers to depend on capabilities they do not need.

Split **by cohesive behavior groups and reasons to change**, not by pooling every method touching an order.

## 8. Orchestrating the Workflow Once Contracts Exist

The application service orchestrates order placement steps. It knows **the business sequence**, without knowing endpoints or SDK types.

### 8.1. Use-Case Results with Explicit States

~~~ts
// order-placement.ts
import {
  type OrderRepository,
} from "./order-repository";
import {
  type TaxPolicy,
} from "./tax-policy";
import {
  type PaymentPort,
} from "./payment-port";
import {
  type ReceiptSnapshot,
  type Money,
} from "./order-contracts";

export type PlaceOrderResult =
  | Readonly<{
      kind: "confirmed";
      snapshot: ReceiptSnapshot;
    }>
  | Readonly<{
      kind: "payment_declined";
      reasonCode: string;
    }>
  | Readonly<{
      kind: "payment_pending";
      operationId: string;
    }>
  | Readonly<{ kind: "order_not_found" }>;

function addMoney(left: Money, right: Money): Money {
  if (left.currency !== right.currency) {
    throw new Error("Currency mismatch");
  }
  const amountMinor = left.amountMinor + right.amountMinor;
  if (!Number.isSafeInteger(amountMinor) || amountMinor < 0) {
    throw new Error("Invalid money total");
  }
  return { amountMinor, currency: left.currency };
}

export class OrderPlacementService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly taxPolicy: TaxPolicy,
    private readonly payments: PaymentPort
  ) {}

  async place(
    orderId: string,
    idempotencyKey: string,
    confirmedAt: string
  ): Promise<PlaceOrderResult> {
    const draft = await this.orders.loadDraft(orderId);
    if (!draft) return { kind: "order_not_found" };

    const subtotal = draft.lines.reduce(
      (sum, line) => addMoney(sum, {
        amountMinor:
          line.unitPrice.amountMinor * line.quantity,
        currency: line.unitPrice.currency,
      }),
      { amountMinor: 0, currency: "VND" } as Money
    );

    const tax = await this.taxPolicy.quote({
      countryCode: draft.countryCode,
      taxableSubtotal: subtotal,
    });
    const total = addMoney(subtotal, tax.amount);

    const payment = await this.payments.authorize({
      orderId,
      amount: total,
      idempotencyKey,
    });

    if (payment.kind === "declined") {
      return {
        kind: "payment_declined",
        reasonCode: payment.reasonCode,
      };
    }
    if (payment.kind === "pending") {
      return {
        kind: "payment_pending",
        operationId: payment.operationId,
      };
    }

    const snapshot: ReceiptSnapshot = {
      orderId,
      lines: draft.lines.map((line) => ({
        description: line.sku,
        quantity: line.quantity,
        lineTotal: {
          amountMinor:
            line.unitPrice.amountMinor * line.quantity,
          currency: line.unitPrice.currency,
        },
      })),
      subtotal,
      tax: tax.amount,
      total,
      paymentReference: payment.authorizationId,
      confirmedAt,
    };

    await this.orders.saveConfirmation(snapshot);
    return { kind: "confirmed", snapshot };
  }
}
~~~

This snippet illustrates how the application invokes ports and handles **declined/pending/authorized**. It assumes lines share VND currency, `quantity` is valid, and multiplication stays within safe integer bounds; production systems must validate these assumptions inside domain models rather than trusting external data.

### 8.2. What Belongs to Application vs. Domain?

In the snippet, `OrderPlacementService` coordinates load → tax → authorize → save. Some invariants may belong in an `Order` aggregate, such as:

- Only draft orders can be confirmed;
- Orders without lines cannot be confirmed;
- Totals and components must stay consistent;
- Status transitions must follow a valid state machine.

Do not let the application service arbitrarily mutate entity fields. It can invoke `order.confirm(...)` so the domain object enforces invariants, and then the repository saves the aggregate.

### 8.3. Important Note on Transactions Across Database and Payment Providers

The example above **does not create a distributed transaction**. If the payment provider authorizes successfully and `saveConfirmation` then fails, you must handle the "authorized yet confirmation unsaved" state. Real systems usually need one or more mechanisms:

- Stable idempotency keys per request;
- Queryable payment states;
- Outbox/inbox or durable workflows;
- Sagas/compensation, such as voiding an authorization if completion fails;
- Reconciliation jobs resolving uncertain states after timeouts.

Never assume a database transaction wraps a network call to an external provider. **`PaymentPort`'s boundary must distinguish authorize from capture**, and the application must handle failure workflows appropriately.

## 9. Designing Errors and States at Each Boundary

A good interface does not throw `Error("failed")` for everything and force callers to parse strings. Distinguish:

| Part | Possible Errors/States | Suitable Representation |
| --- | --- | --- |
| OrderRepository | Not found, version conflict, storage unavailable | Business result for not-found; categorized persistence errors |
| TaxPolicy | Unsupported jurisdiction, invalid input, tax source unavailable | Versioned tax quote; semantic errors with retry policies |
| PaymentPort | Declined, pending, timeout/unknown, provider unavailable | Discriminated union for business states; separate integration errors |
| ReceiptRenderer | Template/config error, unrenderable data | Contextual presentation error; never alters payment/order state |

### 9.1. Do Not Confuse Declined with Timeout

If a provider returns `declined`, the application knows payment was rejected per provider result. If a request times out, the application **cannot be certain** whether the provider processed it. Blindly retrying risks duplicate charges.

A contract can add an `unknown` state or have the adapter throw an error carrying an operation key so the workflow can query status. The choice depends on the provider API; what matters is **never turning timeouts into declines or successes** without proof.

### 9.2. Do Not Leak Provider Details Across Boundaries

~~~ts
// Avoid: application must understand SDK-specific error codes.
if (error.code === "PAYMENT_GATEWAY_91") {
  // ...
}
~~~

Adapters should map provider codes to application errors/meanings when verified. Yet do not discard diagnostic details: preserve original codes in integration-layer metadata/secure logs while supplying a stable `reasonCode` to consumers.

### 9.3. Avoid Ambiguous `null`/Booleans

~~~ts
// Ambiguous:
type PaymentResult = {
  success: boolean;
  reference?: string;
  error?: string;
};
~~~

When `success === false`, it is unclear whether it was declined, pending, timed out, or provider error. A discriminated union forces callers to handle meaningful states:

~~~ts
type PaymentResult =
  | { kind: "authorized"; authorizationId: string }
  | { kind: "declined"; reasonCode: string }
  | { kind: "pending"; operationId: string };
~~~

Unions do not replace technical error taxonomies, yet they prevent **cramming business states into a boolean**.

## 10. Transactions, Timing, and Data Ownership

Modules may access the same data without **sharing ownership**.

### 10.1. Order Owns Order Status

Do not let the payment adapter set `order.status = "confirmed"`. The payment adapter owns provider communication; the domain/order owns order state transitions.

### 10.2. TaxPolicy Owns Tax Calculation, Not the Whole Order

Tax policy accepts a minimal `TaxInput` and returns a `TaxQuote`. It does not modify customer email, payment status, or receipt HTML. If tax needs extra attributes, pass those specific fields from an authoritative source rather than the full aggregate.

### 10.3. Payment Adapter Owns Provider Mapping

The payment adapter translates amount, currency, idempotency key, and SDK responses to application contracts. It should not decide order status or format emails.

### 10.4. Receipt Renderer Owns Presentation

The renderer accepts a finalized `ReceiptSnapshot`. It does not query the database, recalculate tax under current policies, or call payment providers. If it needs buyer names, addresses, locales, or legal text, pass a **snapshot of display-approved data** through the contract.

### 10.5. Persistence Owns Mapping and Storage Transactions

The repository adapter knows ORM/schemas. It should not leak `PrismaOrderRecord` or query builders into the application if keeping boundaries independent.

### 10.6. Timing Rules

| Data | Effective Point in Time | Behavior When Policy Changes |
| --- | --- | --- |
| Tax quote before confirmation | Policy effective at quote/confirm time per regulation | New quotes may differ; store version |
| Payment authorization | Time provider confirms | Query/reconcile by operation ID |
| Confirmed order total | Time transaction is finalized | Preserve finalized snapshot |
| Receipt history | Re-rendering older invoices | Use historical data; do not recalculate with current policy |
| Preview UI | Current cart state and active policy | May refresh and show updated quote |

Interfaces must express **snapshot vs. live data**. A field named `taxAmount` is insufficient if callers cannot tell whether it is finalized tax or a fresh estimate.

## 11. Designing DTOs and Events: Do Not Use One Object for Every Boundary

A poor modularization uses an 80-field `OrderDTO` as a universal language. Every module imports it despite needing only a few fields. Whenever one module adds a property, other modules may need rebuilding or updating.

### 11.1. Consumer-Tailored DTOs

| Boundary | Appropriate Data |
| --- | --- |
| Application → TaxPolicy | `TaxInput`: jurisdiction, taxable subtotal, currency, tax-relevant facts |
| Application → PaymentPort | `PaymentRequest`: order ID, amount, idempotency key |
| Application → ReceiptRenderer | `ReceiptSnapshot`: finalized line items and totals |
| Persistence → Application | Domain aggregate or use-case projection |
| Application → API client | Versioned `OrderConfirmationDto`, not an ORM entity |

You do not need a new DTO for every function. Reusing a type makes sense when **semantics, owner, and lifecycle** are genuinely identical.

### 11.2. Events Differ from Commands and Queries

- **Command** requests an action, e.g., `PlaceOrder`.
- **Query** requests data, e.g., `GetOrderSummary`.
- **Event** announces something that happened, e.g., `OrderConfirmed`.

An `OrderConfirmed` event should describe **a completed fact** per contract; do not emit it upon mere authorization or pending intake. Event schemas need explicit versions and semantics because consumers may process them minutes or days later.

### 11.3. When to Use Events to Reduce Coupling?

If receipts/emails do not need to run synchronously in the request, the application can publish `OrderConfirmed` via an outbox after state is durably persisted; a separate handler builds receipts/emails. This reduces temporal coupling between workflow and notification.

Yet events are not free:

- Reliable outbox/inbox or publishing guarantees are needed;
- Consumers must be idempotent;
- Retries, poison messages, ordering, and schema versions must be handled;
- Event payloads must carry enough data or pair with query contracts;
- Observability requires correlation ID tracing.

Do not turn every internal function call into an event merely to "reduce coupling." For synchronous, pure, simple operations, a direct call is easier to follow.

## 12. Interface Stability and Versioning

An interface shared by multiple modules is a **contract with a lifecycle**. If it changes constantly alongside every adapter, modularization has missed its goal.

### 12.1. Compatible vs. Breaking Changes

| Change | Potentially Compatible? | Considerations |
| --- | --- | --- |
| Adding an optional field with clear default | Usually yes | Strict JSON decoders and schemas |
| Changing `amountMinor` unit from VND to cents | Semantically breaking | Use explicit currency/units and migrate |
| Changing `authorized` meaning to `captured` | Breaking | Different transaction states |
| Changing Promise resolution from "completed" to "accepted" | Breaking | Timing and workflow semantics |
| Adding a new union variant | Can break exhaustive switches at compile time | Update consumers to handle new variant |
| Renaming a public field | Usually breaking | Versioning/aliasing/deprecation |
| Removing an error code | Can break consumers | Contract tests and deprecation timeline |

Do not assume "adding a field" is always safe. Consumers may use strict JSON parsing, or exhaustive switches over unions may fail when variants are added.

### 12.2. Versioning Must Tie to Semantics

For public HTTP APIs or event schemas, use versions in URLs/headers/schema registries. For internal modules, use package versions and deprecation. Either way, document:

- How long the old contract remains supported;
- Which consumers rely on it;
- How data and tests migrate;
- How late-arriving legacy events/messages are handled;
- How to roll back if a new implementation fails.

### 12.3. Avoid Versioning for Purely Internal Changes

Renaming a private method or moving files does not require contract versioning. Versioning applies to **boundaries observable by consumers**, not every commit.

## 13. Interface Granularity: Small Enough to Be Clear, Large Enough to Be Meaningful

### 13.1. Overly Broad Interface

~~~ts
interface OrderSubsystem {
  load(id: string): Promise<unknown>;
  calculateTax(order: unknown): Promise<unknown>;
  authorizePayment(order: unknown): Promise<unknown>;
  renderReceipt(order: unknown): string;
  save(order: unknown): Promise<void>;
}
~~~

Every consumer depends on one large interface that changes for many reasons. It recreates Divergent Change at the contract level.

### 13.2. Overly Small and Chatty Interface

~~~ts
interface TaxProvider {
  getRate(country: string): Promise<number>;
  getSurcharge(country: string): Promise<number>;
  getExemption(country: string): Promise<boolean>;
  getRoundingMode(country: string): Promise<string>;
}
~~~

If calculating tax requires four separate calls, callers have to coordinate them manually and risk reading data from **inconsistent timestamps or policy versions**. One meaningful operation `quote(TaxInput): TaxQuote` keeps snapshots consistent.

### 13.3. Right-Sized Interface by Use Case

A balanced interface:

~~~ts
interface TaxPolicy {
  quote(input: TaxInput): Promise<TaxQuote>;
}
~~~

It groups a meaningful operation with concrete inputs/outputs and a reasonably clear reason to change. If consumers later have an independent need to **check applicability** without calculating tax, add that separate capability when the real use case arises.

### 13.4. Do Not Habitually Create an Interface for Every Class

An internal pure function `formatMoney()` does not automatically need `IMoneyFormatter`, `MoneyFormatterInterface`, and DI registration. Without variants, boundary churn, or swap needs in tests, abstractions increase navigation cost without lowering coupling.

**Interfaces are contract-design tools, not targets to maximize.**

## 14. Testing Contracts Between Parts

After splitting a system, tests must guard **behavior at boundaries**, not just isolated classes.

The snippets below use **Vitest** to illustrate contract/unit tests; they are lesson examples and have not been executed against this codebase. When applying them, match your real library versions, implementations, and fixtures.

### 14.1. TaxPolicy Contract Test

Suppose a tax policy implementation covers these rules:

- VND;
- Valid jurisdiction;
- Non-negative taxable subtotal;
- Tax quote returns matching currency, policy version, and calculation timestamp;
- Tax amount is a non-negative integer per example specification.

~~~ts
// tax-policy.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  type TaxInput,
} from "./order-contracts";
import {
  type TaxPolicy,
} from "./tax-policy";

type TaxPolicyFactory = Readonly<{
  name: string;
  create: () => TaxPolicy;
}>;

const implementations: readonly TaxPolicyFactory[] = [
  // Register real implementations once confirmed against the same contract.
];

const sample: TaxInput = {
  countryCode: "VN",
  taxableSubtotal: {
    amountMinor: 1_000_000,
    currency: "VND",
  },
};

for (const item of implementations) {
  describe("TaxPolicy contract: " + item.name, () => {
    it("returns quote with clear unit and version", async () => {
      const quote = await item.create().quote(sample);
      expect(quote.amount.currency).toBe("VND");
      expect(Number.isSafeInteger(quote.amount.amountMinor))
        .toBe(true);
      expect(quote.amount.amountMinor).toBeGreaterThanOrEqual(0);
      expect(quote.jurisdictionCode).toBeTruthy();
      expect(quote.policyVersion).toBeTruthy();
      expect(Number.isFinite(Date.parse(quote.calculatedAt)))
        .toBe(true);
    });
  });
}
~~~

The empty list in the snippet is an **extension point for real implementations**, not a test that has verified any tax provider. Contract tests must run against every registered implementation. Alongside shared invariants, test tax formulas per legal/versioned specifications.

### 14.2. PaymentPort Consumer Test

~~~ts
// order-placement.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  type OrderRepository,
} from "./order-repository";
import {
  type TaxPolicy,
} from "./tax-policy";
import {
  type PaymentPort,
} from "./payment-port";
import {
  OrderPlacementService,
} from "./order-placement";

const draft = {
  orderId: "o-1",
  countryCode: "VN",
  customerEmail: "buyer@example.test",
  lines: [{
    sku: "BOOK",
    quantity: 1,
    unitPrice: {
      amountMinor: 100_000,
      currency: "VND" as const,
    },
  }],
};

function makeTaxPolicy(): TaxPolicy {
  return {
    async quote(input) {
      expect(input.taxableSubtotal.amountMinor).toBe(100_000);
      return {
        amount: {
          amountMinor: 10_000,
          currency: "VND",
        },
        jurisdictionCode: "VN",
        policyVersion: "tax-v1",
        calculatedAt: "2030-01-01T00:00:00.000Z",
      };
    },
  };
}

describe("OrderPlacementService contracts", () => {
  it("sends total amount and idempotency key through PaymentPort", async () => {
    const saveConfirmation = vi.fn(async () => {});
    const repository: OrderRepository = {
      async loadDraft(id) {
        return id === "o-1" ? draft : undefined;
      },
      saveConfirmation,
    };
    const authorize = vi.fn(async () => ({
      kind: "authorized" as const,
      authorizationId: "auth-1",
    }));
    const payments: PaymentPort = { authorize };

    const service = new OrderPlacementService(
      repository,
      makeTaxPolicy(),
      payments
    );
    const result = await service.place(
      "o-1",
      "request-1",
      "2030-01-01T00:00:00.000Z"
    );

    expect(authorize).toHaveBeenCalledWith({
      orderId: "o-1",
      amount: { amountMinor: 110_000, currency: "VND" },
      idempotencyKey: "request-1",
    });
    expect(saveConfirmation).toHaveBeenCalledOnce();
    expect(result.kind).toBe("confirmed");
  });

  it("does not save confirmation when payment is declined", async () => {
    const saveConfirmation = vi.fn(async () => {});
    const repository: OrderRepository = {
      async loadDraft() { return draft; },
      saveConfirmation,
    };
    const payments: PaymentPort = {
      async authorize() {
        return {
          kind: "declined",
          reasonCode: "insufficient_funds",
        };
      },
    };

    const service = new OrderPlacementService(
      repository,
      makeTaxPolicy(),
      payments
    );
    const result = await service.place(
      "o-1",
      "request-2",
      "2030-01-01T00:00:00.000Z"
    );

    expect(result).toEqual({
      kind: "payment_declined",
      reasonCode: "insufficient_funds",
    });
    expect(saveConfirmation).not.toHaveBeenCalled();
  });

  it("preserves pending status instead of treating it as confirmed", async () => {
    const saveConfirmation = vi.fn(async () => {});
    const repository: OrderRepository = {
      async loadDraft() { return draft; },
      saveConfirmation,
    };
    const payments: PaymentPort = {
      async authorize() {
        return {
          kind: "pending",
          operationId: "op-9",
        };
      },
    };
    const service = new OrderPlacementService(
      repository,
      makeTaxPolicy(),
      payments
    );

    expect(await service.place(
      "o-1",
      "request-3",
      "2030-01-01T00:00:00.000Z"
    )).toEqual({
      kind: "payment_pending",
      operationId: "op-9",
    });
    expect(saveConfirmation).not.toHaveBeenCalled();
  });
});
~~~

These are **illustrative tests** for the consumer and ports. They confirm the workflow does not depend on SDK responses and does not treat pending/declined as confirmed. They **do not test distributed transactions, race conditions, authorization, or real providers**; those require integration/contract tests in appropriate environments.

### 14.3. Testing Adapters Separately

Payment adapter needs tests for mapping:

- Application requests to SDK requests with right currency/units;
- Idempotency keys forwarded properly;
- Provider states mapped accurately to authorized/declined/pending;
- Timeouts not mapped to declined;
- Provider error codes not leaking into application contracts unnecessarily;
- Logs/traces carrying correlation IDs without exposing card details or secrets.

Tax adapter needs tests for:

- Jurisdiction mapping;
- Policy version;
- Units and rounding;
- Tax source error codes;
- Invalid or incomplete responses;
- Cache/refresh and effective timestamps.

Receipt renderer needs tests for:

- HTML escaping;
- Currency/locale and number formatting;
- Not recalculating tax or totals from active policies;
- Sensitive data displayed strictly per contract;
- Historical snapshots rendering deterministically.

### 14.4. Integration Tests Verifying Real Wiring

Fake unit tests can pass even when the DI container registers the wrong adapter or a transaction interceptor never runs. Integration tests are needed for:

- Application service receiving the right implementation from DI;
- Repository mapping against the real schema;
- Payment sandbox or provider contract tests;
- Outbox/event publishing after commit;
- Retries/idempotency and reconciliation;
- API authorization and tenant boundaries.

Not running integration tests inside a lesson does not mean skipping them in implementation.

## 15. When to Use an Interface, Function, DTO, or Event?

| Need | Typically Suitable Tool | Why |
| --- | --- | --- |
| A pure calculation, single implementation | Pure function | Minimal ceremony, easy to test |
| Multiple interchangeable implementations behind a contract | Interface/port | Consumers do not depend on concrete classes |
| Passing data across a boundary | DTO/value object | Clear types and meaning without leaking internal entities |
| Announcing an occurred fact for async processing | Event | Reduces temporal coupling between producer and consumer |
| Executing a command needing an immediate result | Synchronous command/use case or Promise | Caller learns result per contract |
| Reading data tailored to a specific view | Query/projection | Avoids returning entire aggregates |
| Translating external SDKs or schemas | Adapter/mapper | Keeps external details at integration boundaries |

### 15.1. Do Not Create Interfaces Without Replacement or Boundary Needs

An internal function:

~~~ts
function normalizePostalCode(value: string): string {
  return value.trim().toUpperCase();
}
~~~

does not need by default to become:

~~~ts
interface PostalCodeNormalizer {
  normalize(value: string): string;
}
~~~

If there is one pure implementation and no boundary requiring substitution, a plain function is usually better. Interfaces pay off when there are **multiple adapters, consumers needing fakes, public contracts, or independently changing boundaries**.

### 15.2. DTOs Are Not Domain Entities

DTOs describe data crossing boundaries. Domain entities protect state and invariants. If an `OrderDto` has setters for every field and passes through tax, payment, and presentation, it can turn into a **God DTO**. Create small snapshots/inputs tailored to each consumer.

### 15.3. Events Do Not Replace Every Call

If callers need immediate confirmation of whether payment was authorized or declined, a fire-and-forget event is insufficient. If emails can go out after order commit, an event fits well. Choose based on **the synchronicity and guarantees** the use case requires.

## 16. Interface Design Mistakes After Splitting Modules

### 16.1. Shared Mutable Entity

Every module receives the same mutable `OrderEntity` and can edit `status`, `tax`, and `paymentReference`. Who enforces invariants? Who knows which field gets modified before or after?

**Fix:** use aggregate/domain methods for state transitions; pass immutable input/output snapshots across boundaries; let repositories own persistence mapping.

### 16.2. Leaking Infrastructure Types

The application accepts `PrismaOrder`, `AxiosResponse`, `StripeCharge`, or ORM/SDK types. When technologies change, many modules break.

**Fix:** map inside adapters to application contracts. Preserve original codes in integration metadata/logs for diagnostics.

### 16.3. Overly Broad Interfaces

`OrderSubsystem` holds load, tax, payment, render, email, and persistence. Any minor change can force many consumers to recompile.

**Fix:** split by use case and capability; consumers depend only on operations they need.

### 16.4. Overly Chatty Interfaces

Callers invoke `getTaxRate`, `getExemption`, `getSurcharge`, and `getVersion` separately. Results may not come from a consistent snapshot.

**Fix:** create one meaningful operation `quote(TaxInput)` returning a complete `TaxQuote`.

### 16.5. Flattened Errors

Every error becomes `false`, `null`, or `Error("failed")`. Callers cannot distinguish declined, pending, validation, timeout, and unavailable.

**Fix:** discriminated unions for business states and semantic error taxonomies; retain technical details inside adapters.

### 16.6. Contracts Changing with Implementations

Whenever a provider adds a field, the application contract adds an SDK-specific field. Consumers gradually learn too many provider details.

**Fix:** add only data meaningful to consumers; keep provider-specific metadata inside integration boundaries or explicitly managed extensions.

### 16.7. One Interface for Multiple Reasons to Change

`TaxPaymentReceiptPort` combines tax, authorize, and render methods. It recreates the original class's multiple reasons to change.

**Fix:** split by cohesion and ownership. Do not pool methods merely because a workflow calls all of them.

### 16.8. Premature Abstraction

The team creates ten ports for ten internal classes without independent consumers or implementation swap needs.

**Fix:** start at confirmed boundaries; use direct functions/classes internally. Abstract when there is an independent reason to change or contract needing protection.

### 16.9. Compatibility Adapters Without a Sunset Plan

A legacy wrapper preserves an old API with no removal timeline; every change must update both the old adapter and the new contract.

**Fix:** mark deprecated, monitor usage, assign an owner, and define removal criteria. If external consumers still depend on it, it may be a public boundary worth keeping.

### 16.10. Putting Transactions in the Wrong Layer

A tax adapter or receipt renderer opens a transaction to update orders, or a payment adapter writes to the database itself. Responsibilities and failure boundaries become muddled.

**Fix:** application/domain coordinates state transitions; repositories manage storage transactions per contract; payment adapters only talk to providers. Use sagas/outbox when coordinating external systems.

## 17. Interface Design Workflow After Splitting

~~~mermaid
flowchart TD
    A["Class has multiple reasons to change"] --> B["Record trigger and owner for each reason"]
    B --> C["Split into cohesive responsibilities"]
    C --> D["Identify consumers and minimal required data"]
    D --> E["Define contract: input, output, errors, state, timing"]
    E --> F["Set dependency direction and adapters"]
    F --> G["Verify transactions, security, versioning"]
    G --> H["Write contract/unit/integration tests"]
    H --> I{"Do consumers still know implementation details?"}
    I -- "Yes" --> J["Narrow DTOs, mappings, or adjust ownership"]
    I -- "No" --> K["Evaluate co-change and compatibility"]
    J --> H
    K --> L["Migrate consumers incrementally and observe"]
~~~

### Step 1 — Document Distinct Reasons to Change

For example: tax regulations, payment provider, invoice templates. Each reason must have a concrete trigger, not generic phrases like "service is too big."

### Step 2 — Identify Owners and Invariants

Who decides tax amounts? Who transitions order states? Who authorizes funds? Who generates HTML? Do not move behavior solely because a method sits next to data.

### Step 3 — Identify Consumers and Minimal Data Needs

Tax policy needs taxable subtotal and jurisdiction. Payment port needs amount, currency, order ID, and idempotency key. Renderer needs a finalized snapshot. Do not pass the entire entity when a consumer only needs a slice.

### Step 4 — Write Contracts Before Implementations

Define inputs/outputs, units, statuses, errors, time semantics, side effects, and versions. If you cannot answer "what does Promise resolution mean?", the contract is not clear enough for I/O.

### Step 5 — Choose Dependency Direction

Application depends on ports; adapters depend on SDKs. Domain does not import HTML/ORM/providers. Place interfaces where consumers own the need, or use versioned shared schemas at independent boundaries.

### Step 6 — Preserve Transactions and Security

Check authorization, tenancy, idempotency, transactions, outbox, retries, and personal data. Splitting classes must never drop existing security boundaries.

### Step 7 — Test Contracts

Write tests for shared invariants across implementations, adapter mapping tests, consumer workflow tests, and integration tests for real wiring. Do not mock everything and merely assert calls occurred.

### Step 8 — Migrate Consumers Incrementally

Keep legacy APIs if needed, add planned compatibility adapters, and monitor consumers and versions before removing legacy code.

### Step 9 — Evaluate After Changes

Does a tax change still touch the payment adapter? Does an SDK update force receipt renderer edits? If so, determine whether it is a genuine dependency or a leaking contract.

## 18. Measuring Whether New Boundaries Reduce Coupling

| Evidence/Metric | Question | Limitations |
| --- | --- | --- |
| **Reasons to change per module** | Does the module have multiple owners/triggers? | One module can coordinate multiple steps of one use case |
| **Consumers importing SDK/ORM types** | Are infrastructure details leaking across boundaries? | Legitimate adapters must import SDKs |
| **Fields crossing each interface** | Do contracts carry excessive data? | Larger DTOs can be valid for rich snapshots |
| **Co-change across modules** | Does one independent edit drag other modules? | Co-change can reflect genuine business coupling |
| **Provider branches in application code** | Does the consumer know implementation details? | Branching on business states remains necessary |
| **Bugs from misunderstood states** | Do contracts distinguish authorized/pending/declined? | Requires logs and incident analysis |
| **Mocks needed to test a use case** | Does the consumer depend on too many details? | Multiple valid ports may need multiple fakes |
| **Time to add a new adapter** | Do boundaries ease swapping implementations? | Adapter complexity may come from provider contracts |
| **Breaking API changes** | Are contracts stable around consumer needs? | New business requirements can justify new versions |
| **Latency and network hops** | Did splitting add needless indirection or remote calls? | Performance cannot replace semantic evaluation |
| **Error/retry/idempotency conflict rates** | Are operational boundaries clear? | Needs analysis by provider and failure mode |

### 18.1. Before/After Verification Scenario

| Change | Before: OrderService | After: Responsibility Boundaries |
| --- | --- | --- |
| Tax SDK changes field | Edit `OrderService` and possibly callers | Tax adapter mapping; `TaxPolicy` contract changes only if semantics change |
| Payment provider changes response | Edit `OrderService` | Payment adapter, unless business states genuinely change |
| HTML layout changes | Edit `OrderService` | Receipt renderer |
| ORM schema changes | Edit `OrderService`/references | Persistence adapter and mapping |
| Order state transition changes | Edit `OrderService` | Relevant domain/application contract |
| Adding payment pending state | May add ad-hoc branches | `PaymentOutcome` union and consumers handle state |

These are **architectural targets**, not measured numbers from a specific repository. After refactoring, inspect real PRs to verify tax changes no longer modify the renderer or payment adapter when their semantics remain unchanged.

### 18.2. Do Not Optimize File Counts at All Costs

A change may legitimately touch tax policy, contract tests, and migrations. Do not force every change into a single file. The goal is **editing only parts whose reasons to change are genuinely affected**, not minimizing file counts at the expense of correctness.

## 19. Practical Scenarios

### Scenario A — An OrderService Knowing Both ORM and SDK

`OrderService` accepts `PrismaOrder`, calls `StripeCharge`, and produces HTML. The team split it into three classes yet still passes `PrismaOrder` and `StripeCharge` among them.

**Hint:** Define application contracts like `PaymentRequest`, `PaymentOutcome`, and `ReceiptSnapshot`; map SDK/ORM at adapters. Keep presentation unaware of ORM and tax policy unaware of payment SDKs.

### Scenario B — Interface Returning Only Boolean Success

`PaymentPort.charge()` returns `true` when the provider accepts the request, yet the use case assumes funds were captured.

**Hint:** Distinguish authorize, capture, pending, and declined according to real semantics. Use a status union; verify when the Promise resolves and document retry/idempotency rules.

### Scenario C — ReceiptRenderer Needs the Full Order

The renderer receives `OrderEntity` and queries customer profile, tax record, and payment details itself.

**Hint:** Create a `ReceiptSnapshot` containing finalized, display-approved data. If extra queries are needed, let a query/application boundary build the snapshot; the renderer does not own persistence.

### Scenario D — TaxPolicy Edited When SDK Renames a Field

The application contract uses `countryCode`, `Money`, and `TaxQuote`, yet when the SDK renames `tax_minor` to `tax_amount`, every consumer needs editing.

**Hint:** Mapping is leaking across the boundary or consumers import SDK responses. Keep mapping inside the adapter and test the contract; update app contracts only when business semantics/requirements change.

### Scenario E — One Interface for All Behaviors

`OrderPort` includes `load`, `calculateTax`, `authorize`, `render`, `sendEmail`, and `save`. A template change forces payment tests to update.

**Hint:** The contract carries multiple reasons to change. Split by consumer/capability and orchestrate only inside the use case.

### Scenario F — A Pure Function Over-Wrapped

An internal `normalizeCountryCode()` gets turned into an interface, factory, adapter, and DI token despite having only one implementation.

**Hint:** The abstraction adds neither substitutability nor boundary value. Keep a pure function when no other reason exists; do not create interfaces out of habit.

### Scenario G — Payment Authorized Yet Database Save Fails

The provider returns a successful authorization, then `saveConfirmation` fails. Retrying the entire use case triggers a second authorization.

**Hint:** Requires a stable idempotency key, workflow states, provider lookup, and compensation/reconciliation. Clear interfaces state semantics; a plain DB transaction cannot create atomicity with an external provider.

### Scenario H — Stale Tax Quote Used When Policy Changes

Cart preview fetches tax quote version v1. Before checkout, policy v2 takes effect. The system does not know which quote to use.

**Hint:** Define effective timing per business rules, quote expiration, and versions. Checkout must re-verify per contract; historical orders save finalized snapshots.

### Scenario I — Receipt History Altered by New Template

Old order emails are re-rendered using current tax policy and a new template, altering historical totals.

**Hint:** Separate finalized snapshot data from presentation. Re-rendering with a new layout may be fine if permitted, yet monetary amounts and legal facts must come from the appropriate snapshot/version.

### Scenario J — Event Emitted Before Transaction Commit

`OrderConfirmed` is emitted right after authorization before the order is persisted. Consumers send emails even though the order was not durably confirmed.

**Hint:** Events must reflect facts that have occurred per contract. Use an outbox or post-commit publishing guarantees; consumers must be idempotent with reconciliation.

### Scenario K — Shared DTO Containing Sensitive Data

`OrderDto` passed across tax, receipt, and payment contains email, address, payment token, and internal risk flags.

**Hint:** Split minimal consumer-specific inputs/outputs; send only authorized data to providers. Test authorization, data minimization, and log redaction.

## 20. Checklist for Designing Interfaces After Splitting Modules

- [ ] Identified **independent reasons to change** in the original component.
- [ ] Split by ownership, invariants, and reasons to change—not line count alone.
- [ ] Identified real consumers for each part and minimal data crossing each boundary.
- [ ] Explicitly specified inputs, outputs, units, errors, states, side effects, and time semantics.
- [ ] Used value objects with explicit units for money, time, and critical quantities.
- [ ] Avoided passing raw ORM entities, SDK responses, or mutable objects across all modules.
- [ ] Placed contracts on the consumer/application side or appropriate schema owner.
- [ ] Maintained dependency direction so core logic does not import unneeded infrastructure.
- [ ] Distinguished commands, queries, and events; avoided replacing synchronous needs with fire-and-forget events.
- [ ] Defined authorized/declined/pending states and explicit timeout handling.
- [ ] Defined transaction boundaries, idempotency, outbox/sagas, or reconciliation for external side effects.
- [ ] Defined snapshots/versions and effective timestamps for historical data.
- [ ] Preserved authorization, tenant scoping, and data minimization at authoritative boundaries.
- [ ] Avoided overly broad interfaces, overly chatty interfaces, or habitual interfaces.
- [ ] Added contract tests for implementations, unit tests for consumers, and integration tests for real wiring.
- [ ] Checked public APIs, versioning, compatibility, and migration plans.
- [ ] Measured co-change, consumers importing SDK/ORM types, and edit scope after real changes.

### Key Takeaways

**Splitting a class with multiple reasons to change helps only when the resulting parts communicate through contracts aligned with their responsibilities and semantics.** Tax policy needs inputs and versioned tax results; payment port needs amount, idempotency key, and authorized/pending/declined states; persistence owns storage mapping; receipt renderer receives a finalized snapshot. Avoid passing full entities or SDK responses across every layer, and avoid creating interfaces for every class. Define **who owns decisions, what consumers need, what Promise resolution means, and how errors and side effects behave**, then protect those contracts with tests. When tax changes stop touching renderers and SDK changes stop forcing application code to know provider fields, the new boundaries are reducing coupling rather than merely slicing up code.
