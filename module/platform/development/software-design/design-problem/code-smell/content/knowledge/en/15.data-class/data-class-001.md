# Identifying a Data Class Lacking Responsibility-Bound Behavior

A class that has many attributes, getters, and setters, yet almost no business methods, is often called a **Data Class**. On the surface, the class looks simple. The problem may lie in the places that use it: other services have to understand its internal structure, check conditions themselves, mutate state themselves, and repeat the same rules. If a decision actually belongs to that data but ends up scattered across callers, a small change can introduce bugs or require editing many places.

However, **a class containing only data is not automatically a code smell**. DTOs, persistence records, event payloads, data structures for a pure algorithm, and read models in CQRS can be completely appropriate when they only describe data. An accurate diagnosis must be based on **responsibilities, invariants to protect, where invariants are owned, and reasons to change**, rather than merely counting getters.

This lesson belongs to the **Data Class** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will identify cases where a **Data Class lacks responsibility-bound behavior**, examine evidence from usage flows, tests, and change history, and connect this with **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**. The goal is to choose just enough refactoring without mechanically stuffing all logic into a single class.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe Data Class and distinguish it from **Anemic Domain Model**, DTOs, persistence entities, and data-oriented design.
- Spot signs of **behavior that belongs to an object but is implemented in many other places**.
- Analyze getters/setters, mutable data, business invariants, and invalid state cases.
- Use the question “who has the reason to change?” to decide where a rule should live.
- Propose appropriate `Move Method`, `Encapsulate Field`, `Extract Class`, or domain policies without turning the class into a God Object.
- Write tests to protect behavior, state transitions, errors, historical data, and API compatibility during refactoring.
- Understand the limits of metrics such as getter count, ratio of data-access methods, LCOM, change coupling, and the number of tests requiring updates.

## 2. What Is a Data Class?

In the context of code smells, a **Data Class** is a class that primarily holds data fields and simple read/write operations, while behaviors tightly related to that data are performed externally. Common symptoms include:

- `public` fields or setters that allow callers to mutate state directly.
- Getters that merely return raw properties and setters that merely assign values without enforcing rules.
- Logic that uses multiple fields of the class residing in `SomeService`, `SomeManager`, or external helpers.
- Multiple callers checking the same preconditions before modifying data.
- Object fields capable of forming invalid states with no centralized point of enforcement.
- When an invariant changes, the team having to search and modify multiple services instead of a single clear owner.

A minimal example:

~~~typescript
type OrderStatus = "PENDING_PAYMENT" | "PAID" | "CANCELLED";

class OrderData {
  constructor(
    public readonly id: string,
    public readonly totalVnd: number,
    public status: OrderStatus,
    public paidAt: Date | null
  ) {}
}
~~~

The `OrderData` class is not wrong merely because it has four properties. The question to ask is **who is responsible for ensuring the order's state stays consistent**: can the status be `PAID` while `paidAt === null`? Can `CANCELLED` be changed to `PAID` with a single assignment statement? When the captured amount does not match, who rejects it?

If these decisions are kept centralized and thoroughly tested in a domain service or in a pure data model with explicit state-transition functions, the architecture may be fine. If every caller mutates properties on its own and duplicates its own checks, the Data Class risk warrants closer investigation.

### 2.1. Distinguishing “Holding Data” from “Being Responsible for Data”

A storage record may only need fields for serialization. A business entity, on the other hand, may need to protect conditions such as:

- A paid order must have a payment confirmation timestamp.
- A cancelled order must not arbitrarily transition to paid.
- The paid amount must match the finalized order total.
- An `OrderPaid` event must not be emitted before persistence succeeds.

These conditions can be organized in various styles. What matters is that they have a **consistent source of decision-making**, rather than being remembered independently by each caller.

### 2.2. Data Class Does Not Mean All Data Must Be Private

In an application using **immutable data + pure functions**, having records with `readonly` fields and business functions outside the object can be an intentional choice. For example:

~~~typescript
type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  totalVnd: number;
  paidAtIso: string | null;
}>;

function isPaid(order: OrderSnapshot): boolean {
  return order.status === "PAID";
}
~~~

If pure functions are clearly organized by module/policy, enforce invariants consistently, and no caller mutates state arbitrarily, this model **is not necessarily a bad Data Class**. There is no need to force every pure functional architecture into OOP just because a type has no methods.

## 3. Real-World Scenario: Order Data Updated from Multiple Places

Suppose an e-commerce application has the following flows:

1. **Payment webhook** receives a notification that a transaction has been captured.
2. **Admin portal** allows cancelling unpaid orders.
3. **Reconciliation** reads the status and payment timestamp.
4. **Reporting** aggregates finalized orders.

The current version uses `OrderData`. Two services mutate the data directly:

~~~typescript
class PaymentWebhookService {
  constructor(private readonly orders: OrderRepository) {}

  async handleCaptured(
    orderId: string,
    amountVnd: number,
    capturedAt: Date
  ): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) throw new Error("Order not found");
    if (order.status !== "PENDING_PAYMENT") {
      throw new Error("Order cannot be paid");
    }
    if (amountVnd !== order.totalVnd) {
      throw new Error("Captured amount mismatch");
    }

    order.status = "PAID";
    order.paidAt = capturedAt;
    await this.orders.save(order);
  }
}

class AdminOrderService {
  constructor(private readonly orders: OrderRepository) {}

  async cancelPendingOrder(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) throw new Error("Order not found");
    if (order.status !== "PENDING_PAYMENT") {
      throw new Error("Only pending orders can be cancelled");
    }

    order.status = "CANCELLED";
    order.paidAt = null;
    await this.orders.save(order);
  }
}
~~~

The `OrderRepository` interface and persistence methods in the example are hypothetical; the code is simplified to clarify where the rules live. A real system must also verify idempotency, concurrency, cancellation authorization, webhook authenticity, and actual payment outcomes.

### 3.1. The Problem Is Not Line Count

The two services contain state-transition rules:

- From `PENDING_PAYMENT` to `PAID`, with a matching amount and payment timestamp.
- From `PENDING_PAYMENT` to `CANCELLED`.
- Preventing a terminal state from arbitrarily transitioning to another state.

Yet `OrderData` still exposes public setters via mutable fields:

~~~typescript
const order = new OrderData(
  "order-1",
  250_000,
  "PENDING_PAYMENT",
  null
);

order.status = "PAID";
// Can create a PAID state while paidAt remains null.
~~~

This is concrete evidence: another caller can bypass the rules. The compiler does not prevent a state with missing data. Each service has to **remember on its own** the preconditions before mutating. When adding a `REFUNDED` status or a new cancellation workflow, finding every place that writes `status` becomes costly.

### 3.2. Current Data and Behavior Flow

~~~mermaid
flowchart TB
    W["PaymentWebhookService"] --> D["OrderData<br/>public status / paidAt"]
    A["AdminOrderService"] --> D
    B["Batch reconciliation"] --> D
    R["Reporting"] --> D
    W -. "Self-checks transition to PAID" .-> W
    A -. "Self-checks transition to CANCELLED" .-> A
    D --> P["OrderRepository"]
~~~

The diagram shows that **data and the behavior controlling that data are separated**, with no mandatory invariant guard. This is a much better-grounded Data Class hypothesis than merely noting “the class only has a constructor”.

## 4. Finding “Dropped” Behavior on the Caller Side

When suspecting a Data Class, inspect callers grouped by behavior:

| Caller | `OrderData` fields used | Behavior performed externally | Likely belongs to order's responsibility? |
| --- | --- | --- | --- |
| Payment webhook | `status`, `totalVnd`, `paidAt` | Validates amount, transitions to `PAID` | Likely: state transition invariant |
| Admin cancel | `status`, `paidAt` | Checks cancellation condition, updates status | Likely: order lifecycle |
| Reporting | `status`, `paidAt`, `totalVnd` | Groups revenue by period and reconciles | Usually a separate reporting responsibility |
| Receipt email | `id`, `totalVnd`, `paidAt` | Formats email body | Usually presentation/notification |
| Repository | All fields | Serializes, saves, and loads | Persistence responsibility |

The table shows that **simply using many fields does not mean a method should be moved into `Order`**. The responsibility “which states can an order transition to?” likely belongs to the order's domain. The responsibilities “export monthly revenue table” and “format Vietnamese email” have independent reasons to change, so they should not be pushed into the entity merely because they read order data.

### 4.1. The Question “If This Data Is Missing, Who Must Reject It?”

If an order is in the `PAID` state without a payment confirmation timestamp, who must detect it?

- If every reader has to check and handle the error itself, the invariant may lack an owner.
- If the data is merely a DTO from an untrusted system, a validator at the input adapter may be the appropriate place.
- If a domain entity is allowed to exist in an incomplete state during a transaction, an explicit state contract is needed instead of assuming it can always be read as a finalized order.

A strong signal is **repeated checks of the same state-preservation rule across multiple callers**. That is domain knowledge that may need to be centralized.

### 4.2. The Question “Where Should Changes Happen When the Rule Changes?”

Suppose a new policy allows cancelling a `PAID` order only after a refund workflow. If `OrderData` only exposes setters, one service might immediately assign `status = "CANCELLED"`, while another requires a refund first.

The issue is not merely a missing method. This is the risk of **fragmented change-prone rules**. A diagnostic conclusion should be able to state: “When the cancellation rule changes, at least two services can mutate status directly without a shared invariant guard.”

## 5. Design Proposal: Moving State-Transition Behavior to the Right Place

One refactoring candidate is moving the responsibility for checking and changing state into `Order`. Services remain responsible for loading/saving, webhook verification, transactions, and external integrations.

### 5.1. Representing State Without Exposing Direct Setters

~~~typescript
type OrderStatus = "PENDING_PAYMENT" | "PAID" | "CANCELLED";

class Order {
  private _status: OrderStatus;
  private _paidAt: Date | null;

  constructor(
    public readonly id: string,
    public readonly totalVnd: number,
    initialStatus: OrderStatus = "PENDING_PAYMENT",
    initialPaidAt: Date | null = null
  ) {
    this._status = initialStatus;
    this._paidAt = initialPaidAt
      ? new Date(initialPaidAt.getTime())
      : null;
  }

  get status(): OrderStatus {
    return this._status;
  }

  get paidAt(): Date | null {
    return this._paidAt
      ? new Date(this._paidAt.getTime())
      : null;
  }

  markPaid(capturedAmountVnd: number, capturedAt: Date): void {
    if (this._status !== "PENDING_PAYMENT") {
      throw new Error("Order cannot be paid");
    }
    if (capturedAmountVnd !== this.totalVnd) {
      throw new Error("Captured amount mismatch");
    }

    this._status = "PAID";
    this._paidAt = new Date(capturedAt.getTime());
  }

  cancelPending(): void {
    if (this._status !== "PENDING_PAYMENT") {
      throw new Error("Only pending orders can be cancelled");
    }

    this._status = "CANCELLED";
    this._paidAt = null;
  }
}
~~~

This is **an illustrative example of valid state paths**, not a complete production domain model. The constructor allows hydrating state from persistence without checking every historical data invariant. If the system requires enforcing invariants during rehydration as well, a factory or mapper is needed to validate the contract and handle legacy invalid records. Do not silently reject thousands of historical records during a refactoring without a data plan.

Key points:

- There are no longer `public` setters for `status` and `paidAt`.
- Callers invoke **named actions** such as `markPaid` or `cancelPending`.
- State-transition invariants are placed where both current state and business meaning are known.
- The `paidAt` getter returns a copy of `Date` to prevent callers from mutating the mutable `Date` object by reference.
- `Order` does not call the payment gateway, database, or email client itself.

### 5.2. The Application Service Still Has Responsibilities

After refactoring, the application layer can call:

~~~typescript
class PaymentWebhookService {
  constructor(private readonly orders: OrderRepository) {}

  async handleCaptured(
    orderId: string,
    amountVnd: number,
    capturedAt: Date
  ): Promise<void> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");

    order.markPaid(amountVnd, capturedAt);
    await this.orders.save(order);
  }
}
~~~

The example above **does not fully handle a real-world webhook**. A production system also needs payment-source authentication, handling replayed events, concurrency control between competing requests, recording the payment ID, idempotency, and transaction boundaries. These integration and orchestration responsibilities do not necessarily belong in `Order`.

What changed is **who owns the order's state-transition rules**, not cramming all payment-related work into the entity.

### 5.3. Observing Clearer Responsibility Boundaries Afterward

~~~mermaid
flowchart LR
    W["Payment webhook use case"] --> O["Order<br/>markPaid / cancelPending"]
    A["Admin cancellation use case"] --> O
    O --> I["State transition invariants"]
    W --> R["OrderRepository"]
    A --> R
    R -. "Rehydrates state" .-> O
    B["Reporting query"] --> S["OrderSnapshot / Read model"]
    R --> S
~~~

The reporting read flow does not need to call `markPaid`; it can continue using a snapshot/read model. This helps **avoid stuffing the entire system into `Order`**.

## 6. Why Not Move Every Behavior That Uses the Data into the Class?

A rule near data does not necessarily belong to the data object. Choose ownership based on **reasons to change and types of decisions**.

| Behavior | Potentially appropriate home | Why |
| --- | --- | --- |
| Transition `PENDING_PAYMENT → PAID` with matching amount | `Order` or domain transition function | Protects order lifecycle invariants |
| Cancel order while pending payment | `Order` or domain policy coordinating transitions | Tied directly to state and lifecycle |
| Calculate shipping fee per carrier contract | `ShippingPolicy` / adapter | Changes with fee rules and partner protocols |
| Call payment gateway and retry | Application service/gateway | I/O, network errors, idempotency, and payment workflow |
| Send Vietnamese receipt email | Notification service | Formatting and notification operations |
| Aggregate quarterly revenue | Reporting/query service | Reporting policies, snapshots, and historical data |
| Serialize entity to JSON/DB row | Mapper/repository | Persistence and schema contracts |
| Check whether actor is authorized to cancel order | Authorization policy / use case | Depends on permissions, roles, resources, and user context |

**Information Expert** is a design heuristic: behavior should live where the best information and responsibility exist to make the decision. However, “the place with the data” does not always hold all necessary information. If a decision must consult inventory, exchange rates, or user permissions, a domain service or application service with a clear contract may be needed.

### 6.1. Avoiding a “God Entity”

If every `OrderService.calculateTax`, `OrderService.sendEmail`, `OrderService.generatePdf`, and `OrderService.capturePayment` is moved into `Order` merely because they take an `Order`, we can turn a Data Class into a **Large Class**. Proper refactoring must be based on **behavior bound to order invariants**, not on the number of fields read.

### 6.2. Avoiding Pulling Logic into Getters

A getter like `get status()` should only read a value. Do not place data writes, gateway calls, or audit updates inside a getter, misleading callers into thinking it is a pure query. When there are side effects, use an action name and an explicit contract.

### 6.3. A Derived Value Can Belong to the Object Itself

For example, `OrderLine` has `unitPriceVnd` and `quantity`. If the line-item calculation **does not depend on external policies**, a `lineSubtotalVnd()` method may make sense:

~~~typescript
class OrderLine {
  constructor(
    public readonly unitPriceVnd: number,
    public readonly quantity: number
  ) {}

  lineSubtotalVnd(): number {
    return this.unitPriceVnd * this.quantity;
  }
}
~~~

However, if the discounted price depends on membership tier, tax, effective timestamp, or exchange rates, not all policies should be pushed into `OrderLine`. The example class itself does not validate negative numbers or precision; for production use, monetary and quantity invariants must be verified separately.

## 7. The Entity's Promise: Invariants and State Transitions

One way to examine a Data Class is to list **allowed** and **disallowed** states.

| Previous state | Action | Valid outcome in example | Outcome that must be rejected |
| --- | --- | --- | --- |
| `PENDING_PAYMENT` | `markPaid` with matching amount | `PAID`, with `paidAt` | Recording a mismatched amount |
| `PENDING_PAYMENT` | `cancelPending` | `CANCELLED`, `paidAt = null` | — |
| `PAID` | `markPaid` again | Per example policy: reject | Transitioning state / overwriting `paidAt` |
| `PAID` | `cancelPending` | Pending cancellation does not apply | Cancelling without a refund workflow |
| `CANCELLED` | `markPaid` | Does not apply | Transitioning directly to `PAID` |

This matrix describes a simple policy for learning; it does not mandate that duplicate webhooks must throw errors in real products. For real payments, **idempotency** may allow processing the same event multiple times without causing new side effects. That requires transaction identity, persistence, and explicit error-handling workflows, not just a single statement in `markPaid`.

### 7.1. Where Do Data Invariants Live?

Consider the question:

> “Who must be responsible for preventing an order from transitioning to `PAID` when `paidAt` is missing?”

An OOP design may use `Order.markPaid` and restrict setters. A pure-function design may use:

~~~typescript
type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  totalVnd: number;
  paidAtIso: string | null;
}>;

function markOrderPaid(
  order: OrderSnapshot,
  amountVnd: number,
  capturedAtIso: string
): OrderSnapshot {
  if (order.status !== "PENDING_PAYMENT") {
    throw new Error("Order cannot be paid");
  }
  if (amountVnd !== order.totalVnd) {
    throw new Error("Captured amount mismatch");
  }

  return {
    ...order,
    status: "PAID",
    paidAtIso: capturedAtIso,
  };
}
~~~

An external function is not necessarily wrong if it is **a single centralized source of truth**, inputs are immutable, and every caller performs transitions through this contract. `capturedAtIso` in the example is assumed to be a valid ISO instant provided by the boundary; in real implementations, timezone/format validation is needed.

This comparison avoids a major misconception: **behavior should be bound to responsibility, rather than syntactically required to be a method inside a class**.

## 8. Feature Envy and Data Class Appearing Together

**Feature Envy** is a sign where a method continually uses another object's data to make a decision that could belong to that object. For example:

~~~typescript
class CheckoutDecisionService {
  canCancel(order: OrderData): boolean {
    return order.status === "PENDING_PAYMENT"
      && order.paidAt === null;
  }
}
~~~

If the same `canCancel` rule is duplicated across multiple services, there may be two signals:

- `OrderData` holds important data but does not control the related behavior.
- Services depend directly on how `status` and `paidAt` are represented.

A refactoring candidate is `order.canCancelPending()` or a pure domain function `canCancelPending(order)` with a clear contract. However, if `canCancel` also depends on **staff permissions, shipping status, or refund policies**, do not place a method on the entity without sufficient information; a dedicated policy may be required.

### Which Signals Are Stronger Than Getter Count?

Ask:

1. How many **independent business decisions** are made from the same group of fields?
2. Are those decisions duplicated across callers?
3. Do setters allow creating states that violate rules?
4. When an invariant changes, which places are forced to change?
5. If the data structure is hidden behind a named operation, do callers need to know fewer details?
6. Does the proposed method depend on external state or services that the object does not own?

These questions help distinguish responsibility-aligned refactoring from mechanically moving methods.

## 9. How Data Class Differs from DTO, Persistence Model, and Read Model

A program can use **both behavior-rich entities and data-only classes** without contradiction.

| Structure type | Purpose | Does holding only data make sense? | What needs protection |
| --- | --- | --- | --- |
| **Domain Entity** | Holds identity, lifecycle, and business invariants | Needs inspection if behavior has been pushed outside | Valid states, transitions, responsibilities |
| **Value Object** | Represents a value and the rules of a concept | Can be simple; many cases should have validation | Validity, equality, immutability |
| **DTO / API Request** | Transfers data across boundaries | Usually yes | Schema, boundary validation, versioning |
| **Persistence Record / ORM Entity** | Maps to database | Usually yes, depending on ORM | Schema, migrations, load/save, identity |
| **Event Payload** | Records an event that occurred | Usually yes | Semantics, timestamp, schema version |
| **CQRS Read Model** | Serves queries and presentation | Usually yes | Queryability, display data |
| **Immutable record in DOP/FP** | Data for pure functions and pipelines | Can be an intentional design choice | Centralized transformation functions, tests, immutability |

### 9.1. DTOs Do Not Necessarily Need Business Behavior

~~~typescript
type CreateOrderRequestDto = {
  cartId: string;
  deliveryAddressId: string;
};

type OrderResponseDto = {
  id: string;
  status: OrderStatus;
  totalVnd: number;
};
~~~

These two DTOs exist to **carry data across the API**. They do not need `capturePayment` or `cancelOrder`. Format checks can belong to boundary validation; domain behavior should live where decision authority sits.

### 9.2. ORM Entities Can Look Very Anemic

An ORM often requires constructors, decorators, proxies, or fields with specific visibility. Forcing all domain logic directly into an ORM entity can couple the domain layer to schema and lazy-loading mechanisms. Using a mapper between persistence models and domain models is a valid option, especially when keeping the domain independent of infrastructure.

### 9.3. Read Models and Command Models Have Different Responsibilities

In CQRS, a read record like `OrderSummaryView` may only hold aggregated information; it does not necessarily have permission to mutate state. Stuffing `markPaid` into a read model mixes read and write boundaries. State-transition rules belong to the command/domain side.

### 9.4. Data-Oriented Design Does Not Automatically Create a Data Class Smell

In Data Oriented Programming, one may intentionally keep data immutable and operate on it with external pure functions. What deserves evaluation is whether **rules have a clear owner and are not scattered**, not `class.method()` syntax versus `function(data)`.

## 10. Using Real Changes to Verify Responsibility

Suppose we receive a ticket:

> “When the payment webhook reports success, the system must record the exact capture timestamp and must not allow a cancelled order to be marked as paid. Do not alter the historical order reporting flow.”

Build a matrix:

| Question | Evidence to inspect |
| --- | --- |
| Who currently writes `status`? | Find every write path to the field, not just callers of one service |
| Who currently writes `paidAt`? | Payment webhook, admin, batch jobs, migrations |
| Are the preconditions identical? | Compare code, tests, tickets, and errors across each flow |
| Does `PAID` data with `paidAt = null` exist? | Must verify schema/database/rehydration paths |
| Are there consumers outside the repo? | Events, APIs, jobs, reporting |
| Where should the invariant live? | Domain entity/transition function or policy used uniformly by callers |
| After moving, who handles concurrency? | Transactions, optimistic locks, idempotency at application/persistence layer |
| Which tests must be preserved? | States, amounts, timestamps, errors, events, historical data |

### 10.1. An Evidence-Based Diagnostic Statement

A good conclusion might read:

> “`OrderData` exposes setters for `status` and `paidAt`. The webhook and admin flows check status themselves before writing, yet another caller can still transition an order to `PAID` without `paidAt`. We should centralize state-transition rules in domain operations, restrict direct writes, and keep webhook verification and transactions in application services. Transition, error, and persistence-mapping tests are needed before migrating callers.”

This statement specifies **responsibility, risk, evidence, and refactoring scope**. Saying “the class has no methods so it violates SOLID” is insufficient.

## 11. Metrics That Support Identification, With Limits

| Signal | What it might indicate | What cannot be concluded |
| --- | --- | --- |
| **Getter/setter count** | The class may be exposing data rather than providing behavior | Many accessors by themselves are a design flaw |
| **Ratio of methods without business behavior** | Need to check where decisions went | DTOs need business methods |
| **Number of direct write sites** | Many places can bypass invariants | Every write site is wrong |
| **Number of duplicated rule checks** | Invariants may lack a single source | Two similar-looking checks truly have the same meaning |
| **Service coupling/fan-out** | Service may know too many data details | An orchestrator needing multiple dependencies is wrong |
| **Change coupling** | When a rule changes, multiple classes must change together | Being in the same commit always implies one responsibility |
| **LCOM/cohesion** | Hints at how behavior and data relate | High/low LCOM suffices to identify Data Class; for data-only types it is sometimes meaningless |
| **Inconsistent state bugs** | Possible consequence of scattered rules | Automatically caused by Data Class rather than transaction/concurrency issues |

**There is no universal threshold like “more than five getters is a smell.”** A 30-field DTO serving a fixed contract can be valid; a domain entity with two fields and public setters can leak critical bugs.

### 11.1. Change History Can Reveal Reasons for Modification

For example, if tickets related to `OrderPaid` repeatedly modify `PaymentWebhookService`, `AdminOrderService`, and `ReconciliationService` just to update the same state-transition rule, that is a signal worth investigating regarding **behavior ownership**. However, one must distinguish logic edits from added tests, renames, file moves, or valid synchronized contract updates.

### 11.2. Reading from Production Bugs, Not Just Code Shape

A bug where “a cancelled order still got paid” can happen because:

- Public setters allowed writing an invalid state.
- Two concurrent requests read the same state before either wrote.
- A duplicate webhook was processed without idempotency.
- The repository overwrote using a stale version.

Moving a method into `Order` helps enforce rules within a single object, but **does not by itself eliminate race conditions between two processes**. The actual cause must be identified through logs, tests, and storage contracts.

## 12. Step-by-Step Refactoring

Instead of rewriting the entire entity at once, proceed in an order that reduces risk.

### Step 1 — Capture Current Behavior

List valid state transitions, results, errors, and side effects across primary flows. Use characterization tests when behavior is undocumented. If you uncover buggy behavior that must be fixed, document separate acceptance criteria instead of calling everything behavior-preserving refactoring.

### Step 2 — Find All Meaningful Read/Write Sites

Locate getters/setters, assignments to `order.status` and `order.paidAt`, and places computing from the data. Inspect callers and dynamic paths such as ORMs, serializers, reflection, or event mappings. Do not conclude there are no callers merely because an import search finds none.

### Step 3 — Identify Which Invariants the Entity Owns

For example:

- The rule that only an order pending payment can be `markPaid`.
- Not paying an amount different from the finalized order total.
- Pending cancellation cannot erase data of an already paid transaction.

Rules requiring external data (user permissions, exchange rates, refunds) may belong in a policy or application service.

### Step 4 — Introduce a Named Operation

Move one decision into an operation like `markPaid`. Initially you can keep equivalent code, write tests, and update callers. Avoid changing pricing logic or redesigning workflows at the same time.

### Step 5 — Restrict Direct Writes

Once valid callers have migrated, narrow setters or mutable fields so nothing can bypass the operation. Note that ORM mappers or deserializers may need a dedicated, controlled rehydration path rather than using business-facing public setters.

### Step 6 — Check Historical Data Mapping

Some old records may contain incomplete state from earlier schemas. If the new constructor rejects all such records, that is **a change in data-loading behavior**. Confirm how to migrate, repair data, or represent historical states; do not mask errors by removing validation.

### Step 7 — Run Tests and Read the Diff

Check whether services still decide transition conditions themselves, whether anywhere still mutates fields directly, or whether business logic was misplaced into the entity. Keep use-case and integration tests to verify critical side effects.

### Step 8 — Re-evaluate Reasons to Change

After refactoring, tickets changing state-transition rules should focus on the domain operation and its tests. Tickets changing emails, reports, or the payment gateway should remain in their own places. If every request now requires editing `Order`, the team may have created a **Large Class** instead of resolving Data Class.

## 13. Testing State-Transition Behavior

### 13.1. Unit Tests for Invariants

Jest example for `Order` above:

~~~typescript
describe("Order state transitions", () => {
  const paidAt = new Date("2026-10-10T08:00:00Z");

  it("marks pending order paid when the amount matches", () => {
    const order = new Order("o-1", 250_000);

    order.markPaid(250_000, paidAt);

    expect(order.status).toBe("PAID");
    expect(order.paidAt?.toISOString())
      .toBe("2026-10-10T08:00:00.000Z");
  });

  it("rejects a different captured amount", () => {
    const order = new Order("o-2", 250_000);

    expect(() => order.markPaid(240_000, paidAt))
      .toThrow("Captured amount mismatch");
    expect(order.status).toBe("PENDING_PAYMENT");
    expect(order.paidAt).toBeNull();
  });

  it("cancels only a pending order", () => {
    const order = new Order("o-3", 250_000);

    order.cancelPending();

    expect(order.status).toBe("CANCELLED");
    expect(order.paidAt).toBeNull();
    expect(() => order.markPaid(250_000, paidAt))
      .toThrow("Order cannot be paid");
  });

  it("does not allow cancelling a paid order as pending", () => {
    const order = new Order("o-4", 250_000);
    order.markPaid(250_000, paidAt);

    expect(() => order.cancelPending())
      .toThrow("Only pending orders can be cancelled");
    expect(order.status).toBe("PAID");
  });

  it("does not expose a mutable paidAt reference", () => {
    const order = new Order("o-5", 250_000);
    const eventTimestamp = new Date(paidAt.getTime());
    order.markPaid(250_000, eventTimestamp);

    eventTimestamp.setUTCFullYear(2035);
    expect(order.paidAt?.getUTCFullYear()).toBe(2026);
  });
});
~~~

Unit tests protect **invariants within the scope of one object**. They do not prove that two concurrent webhooks cannot both update the database, or that the payment gateway will not send duplicate events. Those risks require integration tests and concurrency/idempotency solutions at the appropriate layer.

### 13.2. Application Service and Transaction Tests

After moving logic into the entity, protect:

- Webhooks are authenticated from a trusted source.
- The repository loads the right order and prevents lost updates.
- A successful transaction is recorded once according to policy.
- Competing cancellation and payment confirmation commands are handled consistently.
- The `OrderPaid` event is emitted only once the state has been persisted, according to the chosen mechanism.
- Finalized data and historical orders are not recalculated using current pricing policies.

If using optimistic locking, test version conflicts. If using transactions/outbox, test the case where persisting state succeeds while publishing the event fails. Those checks can be more important than moving a method from a service into an entity.

### 13.3. Contract Tests for DTOs and Mappers

If the public API still returns:

~~~json
{
  "id": "o-1",
  "status": "PAID",
  "totalVnd": 250000,
  "paidAt": "2026-10-10T08:00:00Z"
}
~~~

then changing the internal class does not require changing JSON fields. A mapper can project `Order` to `OrderResponseDto`, preserving semantics, date format, and null handling per the contract.

Do not accidentally serialize all private fields or rename `paidAt` to `_paidAt` in the API. Changing an external schema is **a separate compatibility decision**.

## 14. Historical Data and Incomplete Values

Suppose the repository holds a legacy record:

~~~json
{
  "id": "legacy-123",
  "status": "PAID",
  "totalVnd": 250000,
  "paidAt": null
}
~~~

If the new `Order` enforces “PAID must have paidAt” right when the constructor runs, reading the old record can fail. This is a critical fact to establish before refactoring.

One of the following approaches may be needed, depending on requirements:

- **Backfill** from reliable payment history if sufficient evidence exists.
- Keep the old record in a “missing historical info” state without fabricating a fake payment timestamp.
- Use a mapper/rehydration path that distinguishes unnormalized legacy data from domain objects capable of executing new commands.
- Restrict certain operations on incomplete data while executing migration on a clear plan.
- Keep historical snapshots untouched and let reporting read directly from a dedicated read model.

No single solution fits every system. What to avoid is **using Data Class refactoring to silently alter the meaning of historical data**.

### 14.1. State Invariants Can Change Across Versions

For instance, a new policy requires `paidAt` to always be present. Past orders might only have recorded `capturedTransactionId`. If the goal is reconstructing history, understand **schema versions and policy versions** before applying new rules to every record.

### 14.2. Serialization and Object Identity

A JSON record has no `markPaid` method. After parsing, a valid domain object must be created via a factory/mapper if behavior is needed. Conversely, a domain entity is not necessarily suitable for direct serialization: it may contain internal structures, `Date` types, `Money`, or private fields.

Intentionally separating data and behavior boundaries **is not reverting to a Data Class smell**, but placing different responsibilities in the right spots.

## 15. Refactoring Directions Commonly Considered

| Verified problem | Technique that may apply | What must be protected |
| --- | --- | --- |
| Callers directly write state violating invariants | **Encapsulate Field**, create named operations | Validation, errors, historical data |
| Service makes decisions from entity state | **Move Method** / move to domain transition function | Do not move I/O or policies outside the entity |
| Multiple setters lack business meaning | Replace with actions `markPaid`, `cancelPending` | State-transition contract |
| Multiple data groups have distinct responsibilities | **Extract Class** or value object | Invariants do not become fragmented |
| Shared rule duplicated across services | Centralize policy/operation with identical semantics | Do not merge two rules that change independently |
| Behavior needs data from multiple aggregates / services | Domain policy/application service | Transactions, side effects, coupling |
| DTO is being used as a mutable domain object | Mapper to domain model or immutable transition | API contract, compatibility |
| ORM record is being stuffed with business logic | Separate persistence mapping and domain operations | Schema/migrations, identity, performance |

Correctness of the decision matters more than pattern names. Do not assume that having a Data Class requires full DDD, extra layers, or a CQRS framework.

## 16. Common Mistakes When Addressing Data Class

### Mistake 1 — “Classes with only getters/setters are always wrong”

DTOs, read models, and persistence records may intentionally hold only data. Establish the **role** before concluding.

### Mistake 2 — Moving every function that uses an entity into the entity

A PDF report export method using many fields of an order does not mean it belongs in `Order`. Reporting has its own rules, formatting, and reasons to change.

### Mistake 3 — Replacing setters with methods without guarding preconditions

Renaming `setStatus("PAID")` to `markPaid()` whose implementation merely assigns the status does not enforce invariants. Verify which behaviors must be guarded, not just renamed.

### Mistake 4 — Using many getters and still deciding externally as before

If callers still do `if (order.status === ...) order.setStatus(...)` in dozens of places, turning private fields into getters/setters is merely **cosmetic encapsulation**. Transition logic remains scattered.

### Mistake 5 — Putting payment gateways, repositories, and email into domain entities

Having entities make network calls or update the DB directly can increase coupling, complicate testing, and tie the domain to infrastructure. Separate side-effect orchestration from domain decisions where architecturally appropriate.

### Mistake 6 — Assuming moving methods solves concurrency

If two requests load the same order before writing, both can see `PENDING_PAYMENT` and try to transition state. The entity guards in-memory logic, not **lost updates** in the database. Transactions, optimistic locks, or equivalent mechanisms are required.

### Mistake 7 — Enforcing new validation on historical data without checking

Legacy data missing `paidAt` can cause all records to fail after refactoring. Guarding new invariants must come with a clear migration/rehydration plan.

### Mistake 8 — Using LCOM metrics to judge DTOs

LCOM typically relies on shared state across methods. For a DTO with nearly no methods, the metric can be meaningless. Inspect responsibilities and callers instead.

### Mistake 9 — Merging rules with independent directions of change

Fee, tax, and refund policies may read the same money fields while following separate contracts. Combining them into `Order.calculateEverything` easily creates a **Large Class** or poor abstraction.

### Mistake 10 — Running only entity unit tests

`Order.markPaid` tests can pass while real webhooks still emit duplicate events or break transactions. Use-case and integration tests at the proper boundaries are needed.

## 17. Self-Check Exercises

### Exercise A — Real Data Class Smell or Normal DTO?

~~~typescript
type OrderResponseDto = {
  id: string;
  status: string;
  totalVnd: number;
};
~~~

The object is returned by a controller over HTTP and is not mutated after creation.

**Hint:** This is a data structure transferred over an API; having no business methods is usually appropriate. Control the schema and valid values at the boundary rather than putting `markPaid` into the DTO.

### Exercise B — Public Setters and Invalid State

`OrderData` has mutable `status` and `paidAt`. One service assigns `status = "PAID"` without updating `paidAt`.

**Hint:** There are signs of fragmented invariants and an invalid state being created. Find all write sites, clarify the meaning of `PAID`, and consider a named operation that guards both fields.

### Exercise C — Where Should Behavior Move?

`OrderSummaryExporter` reads `Order`, groups by month, formats CSV, and applies revenue recognition rules. Should it move into `Order`?

**Hint:** Usually no. Reporting and formatting rules have separate reasons to change and belong in the reporting/query domain. Only move logic that truly belongs to order invariants/lifecycle.

### Exercise D — Service Computing with Another Object's Data

`DiscountService` reaches deep into `order.customer.membership.tier` and `order.items` to apply discount rules. Could this be Feature Envy?

**Hint:** Possibly, though that alone does not conclude `Order` should own discounts. Check the discount policy, input data, ownership, and direction of change. A `DiscountPolicy` receiving a proper contract may be better than stuffing rules into `Order`.

### Exercise E — Is Functional Style a Bad Anemic Model?

An application uses an immutable `OrderSnapshot` and a pure function `markOrderPaid(snapshot, payment)` inside one module. Callers do not assign status themselves; every transition goes through tested functions.

**Hint:** Do not label it a Data Class smell just because the functions are not inside a class. Responsibility boundaries and invariants are preserved consistently; evaluate the design in context.

### Exercise F — Invalid Legacy Data

Last year's record has `status = "PAID"` but `paidAt = null`. The new entity constructor forbids this situation.

**Hint:** You cannot treat this as pure behavior-preserving refactoring. Investigate historical sources, migration/backfill, or compatible reading strategies; do not fabricate timestamps.

### Exercise G — Is Entity Protection Enough Against Duplicate Webhooks?

`Order.markPaid` rejects non-pending states. Two concurrent webhooks load the same pending order, mark it paid, and save.

**Hint:** Not enough. Concurrency control at persistence and idempotency keyed by transaction identity are needed. Entity tests only verify state within a single object.

### Exercise H — Class Becomes Too Large After Refactoring

The team moves email, PDF invoicing, tax, shipping, inventory, and payment into `Order` to “eliminate Data Class.”

**Hint:** This risks turning it into a Large Class/God Object. Each responsibility has its own owner and reason to change; only move behavior tied to data invariants or build explicit policies.

## 18. Data Class Diagnosis Checklist

- [ ] I have identified the **role of the data type**: domain entity, DTO, ORM record, event, read model, or immutable record.
- [ ] I do not conclude a smell solely from getter/setter count, line count, or lack of methods.
- [ ] I have read the **actual usage flows**, including where state is read and written.
- [ ] I know the business **invariants and state transitions** that need protection.
- [ ] I have identified which callers make decisions from the object's fields themselves.
- [ ] I verified whether duplicated decisions share the **same meaning**.
- [ ] I distinguished data-owned behavior from reporting, I/O, integration, and authorization handling.
- [ ] I considered both OOP models and **immutable data + pure functions** where appropriate.
- [ ] I chose small refactorings with action-oriented names, not merely wrapping setters.
- [ ] I protected inputs, outputs, errors, side effects, and public contracts with appropriate tests.
- [ ] I checked concurrency/idempotency beyond the scope of a single entity.
- [ ] I accounted for schemas, ORMs, serialization, historical data, and consumers on other versions.
- [ ] I used metrics and change history as supporting evidence, not as a sole conclusion.
- [ ] I verified after refactoring: do rules now have a clearer owner, or did code merely move around?

## 19. Conclusion

**A Data Class becomes a code smell worth addressing when data carries clear business responsibility yet the behaviors protecting it are scattered across callers.** Public setters, invalid states, and duplicated state-transition conditions are stronger signals than a short class with few methods.

The fix is not pushing every function into the entity. Find the **rules that truly belong to the data**, centralize them in a domain operation or state-transition function with a clear contract, and keep integration, reporting, authorization, and persistence responsibilities at their proper boundaries. Evaluate using **context, tests, change history, and impact scope**, rather than mechanically editing code based on a code smell label.
