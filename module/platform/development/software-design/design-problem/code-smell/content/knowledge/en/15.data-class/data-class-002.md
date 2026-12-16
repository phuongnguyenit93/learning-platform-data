# Detecting Business Logic Scattered Across External Classes

A class that has data fields, a constructor, getters, and setters yet almost no behavior can be called a **Data Class**. That **is not automatically wrong design**: DTOs for transferring data over HTTP, ORM records, or read models used for reporting often intentionally carry data only. Risk appears when an object is treated as a **domain model**, while its rules and invariants are independently checked, computed, and mutated by multiple external classes.

Suppose `Order` has `status`, `lines`, and `tier` fields. One service confirms the order, another service cancels it, a third controller directly assigns `status = "confirmed"`, while UI screens calculate the total price using their own formulas. At that point, the order object no longer controls its own **valid state**. This lack of centralization can lead to **Feature Envy**, **Duplicate Code**, **Shotgun Surgery**, and the risk of updating one branch while forgetting another.

This lesson belongs to the **Data Class** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module aims to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them using context, tests, and metrics, and select suitable refactorings rather than making mechanical edits. The specific objective of this lesson is:

> **Detect when domain knowledge and behavior related to an object are scattered across external classes; identify the rightful rule owner before deciding whether to move behavior or keep passive data.**

## 1. What Is a Data Class and Why Diagnose It?

In code-smell terminology, **Data Class** usually refers to a class that mainly stores data fields and provides getters/setters, while behaviors truly tied to that data live elsewhere. A common variant is the **anemic domain model**: a domain model carrying the name of a business entity, yet acting almost purely as a container while external services decide all state-transition rules.

Example:

~~~ts
export class OrderData {
  constructor(
    public id: string,
    public status: "draft" | "confirmed" | "cancelled",
    public lines: Array<{
      unitPriceCents: number;
      quantity: number;
    }>
  ) {}
}

// Any caller holding a reference can do this:
const order = new OrderData("o-1", "draft", []);
order.status = "confirmed"; // Confirms an empty order with no validation.
~~~

The issue here is not that the class has few methods, but that **the rule “only confirm valid orders” is not enforced at the point of state change**. A new controller can bypass the service that validates the rule. When multiple places update `status` themselves, guaranteeing invariants becomes much harder.

### 1.1. Distinguishing Symptoms from Root Causes

| Observation | Potential issue | Not yet conclusive |
| --- | --- | --- |
| Class only has getters and setters | Invariants may have been pushed to consumers | Not every passive class is a smell |
| Multiple services read the same fields | Possible **Feature Envy** | A mapper/serializer has a legitimate reason to read many fields |
| External classes directly assign status | State-transition rules may be scattered | There may be a deliberately controlled orchestration layer |
| Multiple places repeat `if (order.status === ...)` | Possible duplicated rule | Branches may serve different purposes: display, permissions, storage |
| Changing one rule requires editing many places | Risk of **Shotgun Surgery** | Protocol changes can legitimately require updating multiple adapters |
| Domain object is huge with many methods | May have accumulated too many responsibilities | Adding behavior does not always improve cohesion |

**Size is not the primary criterion.** A 500-line class might simply be a generated DTO; a three-field class with open setters and critical rules spread across seven places can be a much larger design risk.

### 1.2. Diagnosing Based on Invariant Ownership

An **invariant** is a condition that must hold true for every valid state within a business scope. For example:

- A confirmed order must not revert to `draft` via field assignment alone.
- An order with no line items cannot be confirmed if policy requires products.
- Totals must use the same cent unit and rounding rule.
- An issued invoice must preserve its finalized amount rather than being arbitrarily recalculated using today's policy.

Ask: **Who protects these invariants?** If the answer is “every service remembers to call a validator before assigning,” we have a clear hypothesis of a Data Class carrying too little responsibility.

## 2. How to Detect Business Logic Scattered Outside

Do not stop at inspecting the class itself; read **the places that use the object** and ask which behaviors truly belong to it.

### 2.1. Sign 1 — Getters/Setters Serving External Decisions

~~~ts
function confirmOrder(order: OrderData): void {
  if (order.status !== "draft") {
    throw new Error("Only draft orders can be confirmed");
  }
  if (order.lines.length === 0) {
    throw new Error("Empty order cannot be confirmed");
  }
  order.status = "confirmed";
}
~~~

The external function checks status, reads related fields, and directly mutates status. If `OrderData` truly represents **an order with a lifecycle and invariants**, `confirm` behavior may belong to that object. Another caller using the setter directly can bypass the rule.

### 2.2. Sign 2 — The Same Rule Appears in Multiple Services

~~~ts
class CheckoutController {
  canConfirm(order: OrderData): boolean {
    return order.status === "draft" &&
      order.lines.length > 0;
  }
}

class OrderBatchJob {
  canConfirm(order: OrderData): boolean {
    return order.lines.length !== 0 &&
      order.status === "draft";
  }
}
~~~

Both methods express nearly the same **confirmation eligibility rule**, yet a change such as “the order must have at least one line with a positive quantity” might be applied in one place and forgotten in the other.

Still, verify that both genuinely share **the same semantics**. If the controller only toggles a UI button while the batch job enforces server-side operations, the UI may check for user experience, but **the server must still enforce invariants**. Never treat UI validation as the sole source of protection.

### 2.3. Sign 3 — A Small Change Causes Multiple Edits for the Same Reason

When changing the cancellation rule from “cancel drafts only” to “allow cancelling confirmed orders if unpaid,” the team has to edit:

- `OrderCancellationService.cancel`;
- `OrderController.cancel`;
- `OrderBatchJob.cancel`;
- `OrderRepository.updateStatus` if the repository enforces rules itself;
- multiple test snippets duplicating the same constants and conditions.

This is a **Shotgun Surgery** candidate: a single rule scattered across many owners. Read PR history and tests to distinguish places that **decide conditions** from places that merely **display status** or **persist results**.

### 2.4. Sign 4 — A Service Handles Both Policy and Infrastructure

An 800-line `OrderService` calculates pricing, checks status, writes SQL, calls the payment gateway, and sends emails. Many business operations read all `OrderData` fields and update them directly. Here you may simultaneously observe:

- **Data Class:** entity does not protect its own rules;
- **Large Class:** service holds too many reasons to change;
- **Long Method:** use cases combine validation, computation, and I/O;
- **Feature Envy:** service frequently accesses another object's fields;
- **Duplicate Code:** identical conditions appear across flows.

Therefore, “adding a few methods to `OrderData`” may not be enough; you need to define **responsibility boundaries** across the domain model, application services, and infrastructure layer.

## 3. Responsibility Matrix: Who Owns Data, Behavior, and Change?

A straightforward step is building a table of **rules** and **where they are enforced**.

| Rule or behavior | Currently appearing in | Potentially suitable owner | Questions to verify |
| --- | --- | --- | --- |
| Order must be draft before confirmation | Checkout, batch, controller | Domain object `Order` or order domain module | Is this a universal invariant for every confirmation path? |
| Do not confirm empty orders | Checkout, batch | `Order.confirm()` / `canConfirm()` | Which line items count as valid? |
| Cancel only while draft | Cancellation service, job | `Order.cancel()` | Are there contract versions or separate refund states? |
| Total price by membership tier | Presenter, checkout, report | Pricing policy/domain service, or `Order` if rule truly belongs to it | Is price current or a finalized transaction snapshot? |
| Save order to database | Repository | Persistence layer | Are there transactions/optimistic locks? |
| Send email after confirmation | Application service / message handler | Orchestration/integration layer | How are retries, idempotency, and send failures handled? |
| Convert order to JSON | Mapper/serializer | Boundary adapter | Are there DTO versions and contracts to preserve? |

Not every operation **reading** `Order` must move into `Order`. For example:

- `OrderRepository.save(order)` belongs to persistence infrastructure, even though it needs to read state.
- `OrderDtoMapper.toResponse(order)` belongs to the data presentation boundary.
- `CheckoutApplicationService` orchestrates persistence, payment, and event publishing.
- `FraudDecisionService` may need data from multiple aggregates or an external service.

What warrants moving into a domain object is **behavior that shares the same invariants and reasons to change as the state the object owns**.

## 4. Before Refactoring Example: Order Is Just a Bag of Data

Suppose an application has orders in three states: `draft`, `confirmed`, and `cancelled`. Illustrative policy:

1. Only **draft orders** may be confirmed; a draft order must have at least one line item.
2. Only **draft orders** may be cancelled.
3. VIP customers pay 90% of the item subtotal; standard customers pay 100%.
4. Unit prices are expressed in **cents**, quantities are positive integers; totals remain within JavaScript's safe integer range.

We omit inventory, payment, exchange rate, and refund rules from this example; those require separate contracts in a real system.

~~~ts
// model/order-data.ts
export type Tier = "standard" | "vip";
export type OrderStatus = "draft" | "confirmed" | "cancelled";

export type OrderLine = {
  unitPriceCents: number;
  quantity: number;
};

export class OrderData {
  constructor(
    public id: string,
    public tier: Tier,
    public status: OrderStatus,
    public lines: OrderLine[]
  ) {}
}
~~~

External places holding the rules:

~~~ts
// application/order-confirmation-service.ts
import { OrderData } from "../model/order-data";

export class OrderConfirmationService {
  confirm(order: OrderData): void {
    if (order.status !== "draft") {
      throw new Error("Only draft orders can be confirmed");
    }
    if (order.lines.length === 0) {
      throw new Error("Empty order cannot be confirmed");
    }
    order.status = "confirmed";
  }
}
~~~

~~~ts
// application/order-cancellation-service.ts
import { OrderData } from "../model/order-data";

export class OrderCancellationService {
  cancel(order: OrderData): void {
    if (order.status !== "draft") {
      throw new Error("Only draft orders can be cancelled");
    }
    order.status = "cancelled";
  }
}
~~~

~~~ts
// presentation/order-price-presenter.ts
import { OrderData } from "../model/order-data";

export class OrderPricePresenter {
  payableCents(order: OrderData): number {
    const subtotal = order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    const payableBps = order.tier === "vip" ? 9_000 : 10_000;
    return Math.round(subtotal * payableBps / 10_000);
  }
}
~~~

At an unguarded endpoint, a developer can bypass `OrderConfirmationService`:

~~~ts
// Call pattern exposing the design flaw, DO NOT copy:
const order = new OrderData("ord_1", "vip", "draft", []);
order.status = "confirmed"; // Empty order still gets confirmed.
order.lines.push({ unitPriceCents: -10, quantity: 3 });
~~~

In a real application, code can also assign invalid values after running a validator once. **Validation rules scattered across services are insufficient to protect data when the object permits free mutation.**

### 4.1. Hypotheses to Investigate Before Modifying

- Was `OrderData` genuinely designed as a **domain entity**, or only as a **DTO received from an API**?
- Which places read/write `status`, `tier`, and `lines`? Where are valid state changes?
- Do `OrderConfirmationService` and `OrderCancellationService` contain logic beyond guards and assignments?
- Is a state-transition rule checked at a single **transaction/aggregate boundary**?
- Does the pricing formula belong to the order's lifecycle or an independently changing **pricing policy**?
- Which callers, serializers, and ORMs depend on public mutable fields or constructors?

Only after answering these can we decide to move behavior, encapsulate data, or keep DTOs separate.

## 5. Visual Overview: From Scattered Behavior to a Clear Owner

~~~mermaid
flowchart TD
    subgraph Before["Before: domain data does not protect itself"]
        D["OrderData<br/>status / lines / tier"]
        C1["ConfirmationService<br/>checks and assigns directly"]
        C2["CancellationService<br/>checks and assigns directly"]
        C3["PricePresenter<br/>calculates price directly"]
        C4["Another controller<br/>assigns status directly"]
        C1 --> D
        C2 --> D
        C3 --> D
        C4 --> D
    end
    subgraph After["After: responsibilities are named"]
        O["Order<br/>confirm / cancel / payableCents"]
        A["Application Service<br/>orchestrates"]
        R["Repository<br/>saves snapshot"]
        M["DTO Mapper<br/>boundary conversion"]
        A --> O
        A --> R
        M --> O
    end
~~~

The “After” diagram does not promise that every application must follow an object-oriented class model. It illustrates **one option**: centralizing invariants sharing the `Order` lifecycle, keeping orchestration logic outside, and placing DTOs/ORMs at the boundaries.

## 6. Intentional Refactoring: Order Protects Its Own Behavior

To illustrate a target state, we keep the confirmation, cancellation, and pricing policies unchanged. The new version:

- Hides status and line items from direct caller assignment;
- Copies input data so mutating external arrays does not alter internal state;
- Validates basic data at domain object reconstruction;
- Provides meaningful operations such as `confirm()`, `cancel()`, and `payableCents()`;
- Allows exporting a **snapshot** for persistence or presentation without exposing mutable references to internal data.

### 6.1. TypeScript Example: Domain Object with Invariants

~~~ts
// domain/order.ts
export type Tier = "standard" | "vip";
export type OrderStatus = "draft" | "confirmed" | "cancelled";

export type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  tier: Tier;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

export class Order {
  private readonly id: string;
  private readonly tier: Tier;
  private status: OrderStatus;
  private readonly lines: readonly OrderLine[];

  private constructor(data: OrderSnapshot) {
    if (!data.id.trim()) {
      throw new Error("Order id is required");
    }
    if (data.tier !== "standard" && data.tier !== "vip") {
      throw new Error("Unsupported tier");
    }
    if (
      data.status !== "draft" &&
      data.status !== "confirmed" &&
      data.status !== "cancelled"
    ) {
      throw new Error("Unsupported order status");
    }
    if (!Array.isArray(data.lines)) {
      throw new Error("Order lines must be an array");
    }

    // Prevent malformed numeric cases in the example.
    let subtotalCents = 0;
    const validatedLines = data.lines.map((line) => {
      if (
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("Invalid order line");
      }
      const lineTotal = line.unitPriceCents * line.quantity;
      if (!Number.isSafeInteger(lineTotal)) {
        throw new Error("Line total exceeds safe integer range");
      }
      subtotalCents += lineTotal;
      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Subtotal exceeds safe integer range");
      }
      return Object.freeze({
        unitPriceCents: line.unitPriceCents,
        quantity: line.quantity,
      });
    });

    if (data.status === "confirmed" && validatedLines.length === 0) {
      throw new Error("Confirmed order cannot be empty");
    }

    this.id = data.id;
    this.tier = data.tier;
    this.status = data.status;
    this.lines = Object.freeze(validatedLines);
  }

  static fromSnapshot(data: OrderSnapshot): Order {
    return new Order(data);
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  confirm(): void {
    if (this.status !== "draft") {
      throw new Error("Only draft orders can be confirmed");
    }
    if (this.lines.length === 0) {
      throw new Error("Empty order cannot be confirmed");
    }
    this.status = "confirmed";
  }

  cancel(): void {
    if (this.status !== "draft") {
      throw new Error("Only draft orders can be cancelled");
    }
    this.status = "cancelled";
  }

  payableCents(): number {
    const subtotal = this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    const payableBps = this.tier === "vip" ? 9_000 : 10_000;
    return Math.round(subtotal * payableBps / 10_000);
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      tier: this.tier,
      status: this.status,
      lines: this.lines.map((line) => ({ ...line })),
    };
  }
}
~~~

Now, callers cannot assign `order.status = "confirmed"` in standard TypeScript because the field is `private`. The `confirm()` method is the **invariant owner** for confirmation; `cancel()` owns the cancellation condition. `payableCents()` returns the same calculation confirmed in the example.

**Limitations to state explicitly:**

- TypeScript's `private` is a type-level constraint; JavaScript, unsafe casts, or other runtime mechanisms can bypass protection. If runtime privacy is needed, `#private` fields can be used while still validating data at the boundary.
- `readonly` does not automatically make an object immutable at runtime. The example uses **copies** and `Object.freeze` for the array and each line within this simple scope; `snapshot()` returns a fresh copy.
- The `fromSnapshot` factory is typed as `OrderSnapshot`, which **does not mean `unknown` data from HTTP/JSON can be passed directly**. Data shape must be validated at the boundary before calling it; the constructor checks certain invariants but does not replace full schema validation.
- The example uses integer arithmetic within safe bounds and `Math.round` per the stated policy. Real payment applications must handle currency, tax, stacking discounts, policy effective timestamps, and rounding via dedicated contracts.
- `fromSnapshot` is used to reconstruct `confirmed`/`cancelled` states as well; **do not expose a public endpoint allowing clients to submit arbitrary statuses**. Only trusted callers, such as repositories, should hydrate verified snapshots.

### 6.2. Where Do Orchestration Services Sit After Refactoring?

~~~ts
// application/confirm-order.ts
import { Order } from "../domain/order";

export interface OrderRepository {
  load(orderId: string): Promise<Order>;
  save(order: Order): Promise<void>;
}

export class ConfirmOrderUseCase {
  constructor(private readonly orders: OrderRepository) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.load(orderId);
    order.confirm();
    await this.orders.save(order);
  }
}
~~~

**`ConfirmOrderUseCase` is not another Data Class.** It is responsible for **orchestrating I/O** (load → execute behavior → save), while the condition allowing a transition from `draft` to `confirmed` is guarded by `Order`.

The code snippet only illustrates responsibility division and **does not handle critical real-world system requirements**: two concurrent confirmation requests, optimistic locking, transactions, authorization, event publishing, and idempotency. Those concerns may require coordination across repository, application service, or domain service; moving a guard into an entity does not automatically solve race conditions.

### 6.3. What Is Preserved, and What Is Not Automatically Preserved?

| Aspect | Target after refactor | Needs verification |
| --- | --- | --- |
| Confirmation/cancellation conditions | Keep business policy intact | Test every state transition and error case |
| VIP formula | Keep 90% of subtotal and `Math.round` | Test rounding boundaries and multiple lines |
| In-memory integrity | Prevent callers from assigning status directly | Test with mutated input data/arrays |
| Legacy API accepting `OrderData` | May need an adapter during transition | Do callers rely on in-place object mutation? |
| Persistence | Domain contains no ORM/SQL | Do DTO mapping, concurrency, and transactions work properly? |
| Historical data | Do not recalculate when disallowed | Snapshots, policy versions, and required migrations |

**Important:** switching from mutable `OrderData` to an encapsulated `Order` **can change observable behavior**. Old callers may hold a reference to `OrderData` and expect `status` to be mutated in place. Simply swapping the object type and returning a fresh snapshot can cause that caller to miss updates. Hence, a **migration path or compatibility facade** is needed; you cannot assume this is a purely structural refactoring for every consumer.

## 7. Verifying with Tests Before and After Moving Behavior

Before extracting, tests should capture the contract of each external service. After extracting, directly test the **public behavior of the domain object** and add contract/integration tests at usage boundaries.

Vitest example, assuming `Order` is exported from `domain/order.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import { Order } from "./domain/order";

function makeDraftOrder() {
  return Order.fromSnapshot({
    id: "ord_1",
    tier: "vip",
    status: "draft",
    lines: [
      { unitPriceCents: 1_000, quantity: 2 },
      { unitPriceCents: 500, quantity: 1 },
    ],
  });
}

describe("Order: invariants and behavior", () => {
  it("confirms a draft order with items", () => {
    const order = makeDraftOrder();
    order.confirm();
    expect(order.getStatus()).toBe("confirmed");
  });

  it("does not confirm an empty order", () => {
    const order = Order.fromSnapshot({
      id: "ord_empty",
      tier: "standard",
      status: "draft",
      lines: [],
    });
    expect(() => order.confirm())
      .toThrow("Empty order cannot be confirmed");
    expect(order.getStatus()).toBe("draft");
  });

  it("does not cancel a confirmed order", () => {
    const order = makeDraftOrder();
    order.confirm();
    expect(() => order.cancel())
      .toThrow("Only draft orders can be cancelled");
    expect(order.getStatus()).toBe("confirmed");
  });

  it("does not confirm a cancelled order", () => {
    const order = makeDraftOrder();
    order.cancel();
    expect(() => order.confirm())
      .toThrow("Only draft orders can be confirmed");
  });

  it("computes payable amount matching the confirmed policy", () => {
    const order = makeDraftOrder();
    // Subtotal 2,500 cents; VIP pays 90% = 2,250 cents.
    expect(order.payableCents()).toBe(2_250);

    const smallOrder = Order.fromSnapshot({
      id: "ord_small",
      tier: "vip",
      status: "draft",
      lines: [{ unitPriceCents: 105, quantity: 1 }],
    });
    expect(smallOrder.payableCents()).toBe(95);
  });

  it("does not depend on mutations to the input array", () => {
    const inputLines = [
      { unitPriceCents: 1_000, quantity: 1 },
    ];
    const order = Order.fromSnapshot({
      id: "ord_copy",
      tier: "standard",
      status: "draft",
      lines: inputLines,
    });

    inputLines[0].quantity = 100;
    inputLines.push({ unitPriceCents: 2_000, quantity: 1 });
    expect(order.payableCents()).toBe(1_000);
  });

  it("prevents creating line-item values violating invariants", () => {
    expect(() => Order.fromSnapshot({
      id: "ord_bad",
      tier: "standard",
      status: "draft",
      lines: [{ unitPriceCents: 100, quantity: -1 }],
    })).toThrow("Invalid order line");
  });
});
~~~

These tests protect **the illustrative rules** and demonstrate that state is protected within the scope of types and valid objects. Do not write tests checking only `getStatus()`: test **valid paths, rejected paths, post-error state**, and input data as well.

### 7.1. Characterization Tests vs. Contract Tests

- **Characterization test:** records existing behavior before refactoring, including questionable behavior, to detect whether structural changes introduce differences.
- **Contract test:** verifies behavior committed to consumers or external systems, such as DTO responses, error codes, or API compatibility.
- **Confirmed business test:** protects rules matching requirements, e.g., “empty orders cannot be confirmed.”
- **Integration test:** verifies actual load/save flows, data mapping, transactions, and adapters.

A characterization test covering a bug **is not** a reason to keep the bug forever; however, if you intend to fix the bug, explicitly document it as a functional change and verify the new expectation.

### 7.2. Isolated Tests Do Not Replace Concurrency Control

Two requests can simultaneously read the same `draft` order, each calling `confirm()` on two separate instances and then saving. In-memory objects protect each instance's state but cannot prevent **cross-transaction race conditions**. Real systems may need versioning/optimistic locking, unique constraints, idempotency, and transactions. These responsibilities belong at the proper boundaries rather than being crammed into `Order.confirm()`.

## 8. When Should You Not Move Behavior into a Data Class?

### 8.1. DTOs and Boundary Data Presentation Classes

A DTO used to receive JSON:

~~~ts
export type CreateOrderRequestDto = {
  customerId: string;
  items: Array<{
    sku: string;
    quantity: number;
  }>;
};
~~~

This is a passive data structure **with a clear purpose**. It facilitates serialization and versioning. Do not force it into a domain entity containing payment methods, inventory checks, or database writes. An adapter can validate the DTO and convert it into an appropriate command/value object.

### 8.2. ORM Entities and Persistence Models

An ORM model has getters/setters so mappers can operate and serve table relationships. It does not necessarily have to contain all business rules. A sound architecture may separate `OrderRow` (storage data) from `Order` (domain object), with a repository performing validated conversion.

Diagnose the issue as **business logic lacking a reliable owner**, rather than demanding every ORM class have a `confirm` method.

### 8.3. Read Models and CQRS Reporting

In a **CQRS** system, a read model can be optimized for querying and display while containing only data. It is not the place to guard invariants during state transitions; the corresponding command/domain model or handler holds that responsibility.

For example, `OrderSummaryView` contains recorded totals, customer name, and status for dashboard rendering. Do not add a `cancel()` operation to a read model merely because it lacks behavior.

### 8.4. Functional Core Design with Immutable Data

Not every domain model needs OOP classes. An architecture using **immutable data + business-named pure functions**, centralized in a module, can protect invariants well:

~~~ts
type OrderState = Readonly<{
  status: "draft" | "confirmed" | "cancelled";
  lineCount: number;
}>;

export function confirmOrder(
  state: OrderState
): OrderState {
  if (state.status !== "draft") {
    throw new Error("Only draft orders can be confirmed");
  }
  if (state.lineCount === 0) {
    throw new Error("Empty order cannot be confirmed");
  }
  return { ...state, status: "confirmed" };
}
~~~

This **is not automatically a Data Class smell** if operations live in a domain module with clear contracts, state-update paths are controlled, and callers cannot arbitrarily assign/alter rules. What matters is **centralizing responsibility and protecting invariants**, not `order.confirm()` syntax versus `confirmOrder(order)`.

### 8.5. Logic Truly Requiring Multiple Objects or External Dependencies

For example, a credit-limit decision based on `Customer`, `Order`, regional policies, and risk service responses. Forcing everything into `Order` makes the entity depend on network calls, permissions, and data from other aggregates.

Here, a **domain service**, policy, or application service may be suitable. Entities hold internal invariants; services coordinate external facts and transaction boundaries. Do not fix a Data Class by creating a **God Object** with too many responsibilities.

## 9. A Safe Migration Strategy from an Anemic Model

Separating boundaries step by step avoids introducing unexpected API changes.

~~~mermaid
flowchart TD
    A["Suspected Data Class"] --> B["List fields and read/write sites"]
    B --> C["Group behaviors by invariant and reason to change"]
    C --> D{"Is this the true domain owner?"}
    D -- "No: DTO/read model" --> E["Keep data passive; clarify boundary"]
    D -- "Yes" --> F["Write tests for current behavior and contracts"]
    F --> G["Pick one behavior with clear boundaries"]
    G --> H["Move Method / Encapsulate Field or pure module"]
    H --> I["Keep facade/adapter for legacy callers if needed"]
    I --> J["Run unit, contract, and integration tests"]
    J --> K{"Invariants centralized, behavior and consumers safe?"}
    K -- "Yes" --> L["Continue per cluster or stop when sufficient"]
    K -- "No" --> M["Adjust boundaries or revert"]
~~~

### Step 1 — Inventory State Mutation Points

Search for assignments like `order.status = ...`, `order.lines.push(...)`, setters, and functions calculating the same rule. Record locations by **use case**, consumer type, and data used. In systems with dynamic calls, static search is only a starting point.

### Step 2 — Document Invariants and Identify Owners

For example: “only draft orders with at least one line can be confirmed.” This rule describes the **order lifecycle**, so place it where every confirmation path passes. If a rule depends on external payment or inventory, separate internal invariants from cross-system orchestration.

### Step 3 — Capture Current Behavior with Tests

Test legacy flows, error messages if part of the contract, save/event emission order, post-update data, and edge cases. When bugs appear, note them separately to decide whether to fix them in another functional change.

### Step 4 — Move One Behavior and Restrict Bypass Paths

Perform **Move Method**, **Encapsulate Field**, or move checks into the corresponding pure-function module. Switch internal callers to use a meaningful API. Reduce or close direct access once all consumers are accounted for. Do not extract dozens of methods simultaneously without a safety net.

### Step 5 — Maintain Boundary Contracts

If legacy consumers rely on mutable `OrderData`, you can keep a temporary adapter that calls the domain object and **syncs values back to the DTO** per the old contract:

~~~ts
type LegacyOrderData = {
  id: string;
  tier: "standard" | "vip";
  status: "draft" | "confirmed" | "cancelled";
  lines: Array<{
    unitPriceCents: number;
    quantity: number;
  }>;
};

function confirmLegacyOrderData(data: LegacyOrderData): void {
  const order = Order.fromSnapshot(data);
  order.confirm();
  // Preserve direct mutation on the legacy object for callers that depend on it.
  data.status = order.getStatus();
}
~~~

The adapter example above uses `Order` from section 6 and only describes **a simple in-memory state transition**. If the previous call also performed I/O, events, or atomicity guarantees, the adapter must preserve those behaviors; a single assignment must not be treated as preserving the entire contract. Leaving a mutable DTO outside is also an **intentional residual risk during migration**.

### Step 6 — Test and Stop at the Right Time

After each step, verify whether rule ownership is clearer, whether tests require fewer unrelated mocks, and whether policy changes affect fewer places. Do not force every JSON, SQL, or display transformation into the entity just to give it “more behavior.”

## 10. Metrics and Evidence to Prioritize Diagnosis

Static analysis tools may flag a Data Class when seeing many fields, getters/setters, and little behavior. These are heuristics; they do not know whether a class is a DTO, ORM row, or domain entity.

| Evidence | Question it helps answer | Limitations |
| --- | --- | --- |
| **Field/getter/setter count vs. behavior** | Does it appear to hold data only? | Valid DTOs often look the same |
| **Number of places directly reading/writing a field** | Are there many paths bypassing invariants? | Serializers and mappers legitimately need to read many fields |
| **Method–field affinity / Feature Envy** | Do external functions continually process the same object's fields? | Read-only presentation behavior does not necessarily belong to domain objects |
| **Co-change history** | Does changing one rule require editing many services? | A protocol change may legitimately require updating multiple adapters |
| **Code churn and regression bugs** | Is a condition update frequently missed in one place? | Must examine bug root causes, not just count commits |
| **Cyclomatic/cognitive complexity** | Are nested rules in external services hard to follow? | Does not directly determine where the rule should live |
| **Tests and fixture complexity** | Does testing an invariant require mocking databases/mail/network? | Integration tests are still needed for true boundaries |
| **Number of edit points for one policy** | Is there one source of truth or multiple copies? | Only an indicator; must still distinguish contract variants |

### 10.1. Comparing Costs Against a Real Requirement

Suppose a requirement arrives: **“Confirmed orders cannot be cancelled once a receipt has been issued.”**

If the team previously had to edit `OrderCancellationService`, `BatchCancelJob`, `AdminController`, and `OrderStateValidator` because each decided cancellation on its own, that is evidence of scattered rules.

After identifying the rightful owner, an internal invariant can live in `Order.cancel()`. However, because “a receipt has been issued” may belong to another aggregate or external data, check which state `Order` actually holds and whether an application/domain service must coordinate. Do not simply add `order.receiptExists` assuming it is always accurate without designing data sourcing and concurrency.

Evaluate results by **the number of rule-decision sites**, ease of testing, bypass bugs, and change cost across subsequent PRs; do not merely count methods moved into `Order`.

## 11. Risks of Moving Logic to the Wrong Place

### 11.1. A God Object Replacing the Data Class

If every controller, repository, mapper, validator, presenter, and payment gateway gets moved into `Order`, the class can become a new **Large Class**, depending on multiple frameworks and services. Only move behavior sharing **invariants and reasons to change**; keep orchestration and I/O at appropriate boundaries.

### 11.2. Pricing Logic Varying Over Time

Putting `payableCents()` in `Order` illustrates a scenario where current pricing policy is very simple and can be owned there. If the application supports multiple countries, tax versions, time-bound promotions, or quotes requiring externally supplied policies, using a **`PricingPolicy`** or **domain service** and passing a valid policy snapshot may be better.

A finalized historical invoice must also not be recalculated at new rates simply because `Order.payableCents()` returns the current price. Distinguish **current quote** from **issued amount snapshot**.

### 11.3. Violating Dependency Direction

A domain object that directly imports an ORM, HTTP client, or UI framework to execute logic will be hard to test and easily dragged along by infrastructure changes. If the domain needs an external result, fetching that data can belong to a use case or port; the domain receives verified data and enforces its own rules.

### 11.4. Prohibiting All Read Access Makes Code Hard to Use

Encapsulation does not mean forbidding state reads. You can provide **read-only snapshots** or clearly named query methods that do not let consumers break invariants. Generating dozens of forwarding `getX` getters that hide no risk can increase navigation overhead. Design an API clear enough for legitimate needs like display and persistence.

### 11.5. Ignoring Runtime Limitations

In JavaScript, an object can be constructed from JSON, prototypes can be lost during deserialization, and TypeScript `private` does not validate data itself. Do not cast `as Order` on network payloads and trust that `confirm()` exists and invariants were checked. Adapters/mappers are needed to reconstruct objects through valid factories.

## 12. Connections to Other Code Smells to Detect

| Smell | Possible relation to Data Class | Investigation direction |
| --- | --- | --- |
| **Long Method** | Service contains numerous check and mutation steps on another object's fields | Which parts are domain object invariants, and which are orchestration? |
| **Large Class** | A huge service becomes the hub for all rules the domain object lacks | Group behaviors by invariants and reasons to change, avoiding moving everything into a God Object |
| **Duplicate Code** | Multiple callers compute pricing or check the same state-transition conditions | Verify identical semantics and centralize a single source of truth |
| **Feature Envy** | External method continually reads/mutates multiple properties of an entity | Consider **Move Method** to the data owner, or keep purposeful mappers |
| **Shotgun Surgery** | One policy requires editing multiple controllers/services/validators | Reduce **rule-decision sites**, preserving compatibility adapters where needed |
| **Primitive Obsession** | Fields like `status: string` or `amount: number` lack semantic protection | Use unions, value objects, or proper validation without wrapping every number in a class |
| **Data Class** | Domain object merely carries data and lets callers update it freely | Identify invariants, behavior ownership, and DTO/entity boundaries |

**There is no fixed transformation “Data Class → add lots of methods.”** Sometimes placing rules in a pure-function module with immutable data is better; sometimes keeping a DTO and moving validation to a domain service works best. The goal is **not forcing every caller to remember and maintain the same rule on its own**.

## 13. Scenario Exercises

### Scenario A — Customer Has 20 Getters and Setters

`Customer` is a domain entity holding `email`, `status`, and `verifiedAt`. Controllers call `setStatus("verified")` and assign `verifiedAt` in separate places. Occasionally `status` is verified while `verifiedAt` remains `null`.

**Question:** Where does the Data Class smell appear?

**Hint:** The invariant between `status` and `verifiedAt` is not protected at the point of state change. A `customer.verify(at)` operation or a pure domain function centralizing the state transition may make sense. Test timestamps, idempotency, and verified permissions at the proper layer; do not stuff email-sending logic into the entity simply because it belongs to the same use case.

### Scenario B — API DTO Has Only Data Fields

An `OrderResponseDto` class has `id`, `totalCents`, and `status` with no methods. A static analyzer reports “Data Class.”

**Question:** Should `confirm()` and `cancel()` be added?

**Hint:** No, if it is only a DTO for serialization. Check whether **the actual domain/command handler** enforces invariants. Adding behavior to a DTO can blur boundaries and break the API.

### Scenario C — The Same Calculation Appears in Three Services

Checkout, preview, and the admin screen each use `Math.round(subtotal * 0.9)` for VIPs. Another service uses `subtotal - Math.round(subtotal * 0.1)`.

**Question:** What could the design flaw be?

**Hint:** Likely Duplicate Code and scattered domain logic. The two expressions can differ at rounding boundaries. Verify the policy and when it applies, write business tests, and choose a **pricing policy with a single source of truth**. Do not automatically put everything into an entity if policy versions change independently of the order lifecycle.

### Scenario D — ORM Entity Has Public Setters

An ORM generates `OrderRow` with public fields and setters. The application wants to keep persistence independent of the domain; the repo maps `OrderRow` into a behavior-rich `Order`.

**Question:** Does `OrderRow` need to become a rich domain model?

**Hint:** Not necessarily. If the repository and use cases ensure write paths go through the valid domain, the persistence model can remain passive. Block unintended write paths or establish clear conventions for migrations/maintenance jobs; do not use the ORM row directly as a domain entity everywhere.

### Scenario E — Order Cancellation Depends on External Payment

Cancellation policy needs to know whether a payment has been settled, held by the payment provider. A developer wants to make direct HTTP calls inside `Order.cancel()`.

**Question:** Where should the behavior live?

**Hint:** The domain object can protect internal state and execute the transition once a **verified decision** is supplied. An application service or domain service coordinates payment data, error handling, and concurrency. Do not pull network dependencies into the entity just to make it “rich in behavior.”

### Scenario F — Functional Domain Module Without Classes

A team uses an immutable `OrderState`, with the only operations being `confirmOrder(state)` and `cancelOrder(state)` inside the `order-domain` module, accompanied by behavioral tests and boundaries accepting only parser-created state. Someone remarks “it only has data structs so it must be anemic.”

**Question:** How should this be evaluated?

**Hint:** Inspect actual boundaries before concluding. If rules are centralized, inputs are validated, and callers cannot arbitrarily corrupt state across controlled write paths, **a pure-function design can be completely sound**. A smell does not depend on whether calls use dot notation.

## 14. Data Class Review Checklist

- [ ] Identified whether the class under review is a **domain entity, DTO, ORM model, read model, or value object**.
- [ ] Listed the **business invariants** related to the data the class represents.
- [ ] Found external places that **read, write, validate, compute, and transition state**.
- [ ] Compared duplicated conditions, nearby behaviors, and bug histories caused by divergent edits.
- [ ] Identified **who owns each rule** and whether it requires external dependencies.
- [ ] Avoided mechanically moving serialization, SQL, UI, network, or transaction orchestration into domain entities.
- [ ] Added tests for valid states, rejected transitions, and invalid data.
- [ ] Checked whether callers rely on **public mutable fields, reference identity, DTO shape, or legacy APIs**.
- [ ] Used adapters/facades or versioned migrations when changing contracts.
- [ ] Evaluated **concurrency, transactions, historical snapshots, and serialization** at boundaries.
- [ ] Compared understandability, number of edit sites, tests, and regression bugs after refactoring.

### Takeaway

**A Data Class becomes a code smell when the data of a business domain concept is not protected by a reliable point of rule ownership, forcing multiple external classes to infer and update the same invariants themselves.** Look for scattered behavior, distinguish it from intentionally passive mappers/DTOs, and move only rules that genuinely share the same responsibility. A good refactoring **reduces invariant-bypass paths**, lowers Duplicate Code and Shotgun Surgery, and preserves necessary boundaries between domain, application, and infrastructure.
