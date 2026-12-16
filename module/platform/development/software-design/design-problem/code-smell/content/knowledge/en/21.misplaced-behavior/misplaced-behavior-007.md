# Distinguishing Feature Envy from Orchestrating Services or Multi-Object Strategies

A method in `DispatchCoordinator` reads `order.address.street`, `ward`, `district`, `city`, and `postalCode` and normalizes the address itself. That same class calls inventory to reserve stock, calls the carrier to obtain a shipping label ID, and publishes a shipment-created event. Should the entire method—or even the whole class—move into `ShippingAddress` because it uses many properties of another object?

**No.** The part that **transforms the address per address-owned rules** may indeed be misplaced. Yet the part **orchestrating services and side effects** has every right to live outside the address object. Likewise, a pricing strategy reading order data, customer tier, region, and promotional campaigns is not automatically *Feature Envy*: if those inputs jointly feed **a distinct pricing rule**, forcing that rule into an arbitrary entity can degrade the model.

In the **Misplaced Behavior** chapter, the lesson **"Distinguishing Feature Envy from Orchestrating Services or Multi-Object Strategies"** belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches recognizing code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*, verifying them with context, tests, and metrics, and selecting suitable refactorings instead of moving code mechanically.

**Objective:** after this lesson, learners can distinguish excessive interest in another class's data from legitimate orchestration; identify the rightful owner of an invariant, policy, or workflow; verify with call graphs, read/write sites, and tests; and apply **Move Function / Move Method** to what genuinely belongs to data while keeping **orchestration** and **strategy/policy** at proper boundaries.

## 1. Feature Envy: A Question of Behavioral Ownership

**Feature Envy** is a code smell where a function or method appears more interested in the data and behavior of **another object** than in the responsibilities of its current host. Classic example: class A repeatedly reads properties of B, performs calculations belonging to B's invariants, and computes a result B could provide itself.

```ts
type Rectangle = Readonly<{
  width: number;
  height: number;
}>;

class ReportBuilder {
  area(rect: Rectangle): number {
    return rect.width * rect.height;
  }
}
```

If `width`, `height`, and area calculation are **stable concepts owned by the rectangle model**, `area` likely belongs closer to `Rectangle`. Still, in data-oriented architectures, a **pure function `rectangleArea(rect)` in a geometry module** can also be a very sound home. *"Close to data"* does not mean **every function must become a class method**.

### Do Not Equate "Multiple External Data Accesses" with Feature Envy

A function reading multiple objects to **combine** them may be doing the exact right job:

- An application service loads an order from a repository, calls inventory, payment, and an event publisher.
- A policy computes shipping fees from cart subtotal, membership tier, region, and promo codes.
- An adapter translates an external API DTO into internal structures.
- A report projection aggregates records for a screen.
- A use case checks preconditions across multiple independently owned aggregates.

In these cases, no single data object obviously owns **all** the behavior. Forcing code into an arbitrary object merely to reduce property accesses creates **coupling, circular dependencies, and misplaced responsibilities**.

## 2. Three Roles to Distinguish Before Refactoring

| Role | Question It Answers | Data Typically Read | Typically Suitable Home |
| --- | --- | --- | --- |
| **Behavior truly owned by data** | "How is this value validated, normalized, or calculated per its own rules?" | Multiple fields of **one** object / value object | Method on owner, or pure function in that concept's module |
| **Orchestrating service (orchestrator)** | "In what sequence do use-case steps run? Which systems are called, and how are errors and results handled?" | Multiple entities, repositories, gateways, events, and intermediate outputs | Application service, use-case handler, coordinator |
| **Strategy / Policy** | "Given the current context, which selection or calculation rule applies?" | **Facts from multiple objects**, often via a defined input contract | Domain service, policy object, strategy, or named pure function |

**Key boundary:** simply reading `order`, `customer`, and `address` **does not prove** a function is a coordinator. If it primarily computes a fee rule, it may be a **policy**, not an application service. Conversely, a coordinator may read several order fields to forward data to a gateway without owning each value object's internal math.

### Naming Language Cues

Try describing the behavior in one sentence:

- "Normalize and format a **postal address**": candidate for `ShippingAddress` or an address-formatting module.
- "Reserve stock in warehouse, create carrier label, and publish event": an **orchestration workflow**.
- "Choose fee tier based on customer tier, order value, zone, and promotions": a **pricing rule**.

Naming is only a hint. Confirm placement by checking **invariants, reasons to change, contracts, and side effects**.

## 3. Six Questions to Verify Ownership

Before applying **Move Method**, form a hypothesis and answer:

1. **Which invariant does the behavior protect?** Is it an invariant of a value object, an aggregate, a policy, or an entire use case?
2. **What change forces this function to change?** Address normalization rules, carrier switch, or discount policy edits? Do those changes share one owner?
3. **Where does the function read and write?** Does it read one dominant object's data or coordinate multiple dependencies and side effects?
4. **Who holds the necessary data without pulling extra dependencies?** Would moving into `Customer` force `Customer` to know `ShippingGateway`, `Campaign`, or payment APIs?
5. **Are external contracts stable?** Is the object serialized, persisted by ORM, exposed across APIs/SDKs, or typed by an external library?
6. **Does refactoring preserve behavior?** Are edge cases, trim/rounding rules, I/O order, exceptions, mutations, transactions, and callers preserved?

Merely counting "reads 6 properties of B, 2 of A" and moving code misses what matters most: **the behavior's meaning and change lifecycle**.

## 4. Running Case: Dispatch Orchestration and Address Normalization

An application dispatches shipments for ready-to-ship orders. In this example, the confirmed contract is:

1. An address consists of `street`, `ward`, `district`, `city`, and `postalCode`; all are boundary-validated strings.
2. The canonical address line applies `trim()` to each part, joins main parts with commas, and places the postal code in parentheses.
3. The workflow **reserves inventory first**, sends the address line to the carrier to get `labelId`, and finally publishes `shipment.created`.
4. The function returns `labelId` and `destination`; tests protect both the return value and the order of the three side effects.
5. Business error handling, rollbacks, idempotency, and transactions in real systems need separate specs. This example focuses on **behavioral placement**, not asserting a production-safe fulfillment pipeline.

### 4.1. Objects and Integration Ports

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

class ShippingAddress {
  constructor(
    readonly street: string,
    readonly ward: string,
    readonly district: string,
    readonly city: string,
    readonly postalCode: string
  ) {}
}

type DispatchOrder = Readonly<{
  id: string;
  address: ShippingAddress;
  lines: readonly OrderLine[];
}>;

type InventoryPort = {
  reserve(orderId: string, lines: readonly OrderLine[]): Promise<void>;
};

type CarrierPort = {
  createLabel(orderId: string, destination: string): Promise<string>;
};

type EventPort = {
  publish(
    eventName: "shipment.created",
    payload: Readonly<{ orderId: string; labelId: string }>
  ): Promise<void>;
};

type DispatchResult = Readonly<{
  labelId: string;
  destination: string;
}>;
```

`ShippingAddress` carries address data. `InventoryPort`, `CarrierPort`, and `EventPort` are real contracts of the **dispatch use case**, not intrinsic properties of an address.

### 4.2. Before Refactoring: A Method Truly "Envious" of Address

```ts
class DispatchCoordinator {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly carrier: CarrierPort,
    private readonly events: EventPort
  ) {}

  private formatAddress(order: DispatchOrder): string {
    const a = order.address;
    return a.street.trim()
      + ", " + a.ward.trim()
      + ", " + a.district.trim()
      + ", " + a.city.trim()
      + " (" + a.postalCode.trim() + ")";
  }

  async dispatch(order: DispatchOrder): Promise<DispatchResult> {
    await this.inventory.reserve(order.id, order.lines);
    const destination = this.formatAddress(order);
    const labelId = await this.carrier.createLabel(
      order.id,
      destination
    );
    await this.events.publish("shipment.created", {
      orderId: order.id,
      labelId,
    });
    return { labelId, destination };
  }
}
```

In `formatAddress`, the **entire calculation** depends on five fields of `order.address`. It needs no inventory, carrier, event publisher, or coordinator state. This is a **justified Feature Envy candidate**, assuming that address line is a standard shared representation of `ShippingAddress`.

However, `dispatch` does something else: it orchestrates the order and outputs of **three integration ports**. Moving `dispatch` into `ShippingAddress` would force an address object to know inventory reservation, label creation, and event publishing. That is **wrong responsibility**, even though `dispatch` takes `order.address` as input for one step.

### 4.3. Deciding Where Formatting Lives

This example assumes `formatAddress` produces a **standard domain postal line**, not a format specific to one carrier, UI locale, or external protocol.

Accordingly, two reasonable directions exist:

- **Move Method** onto `ShippingAddress` named `canonicalLine()` when that representation truly belongs to the **address concept**.
- **Move Function** into an `address-formatting` module or `CarrierAddressFormatter` adapter if formatting varies by country, localization, or carrier-specific rules. Never push presentation/integration details into entities just because code reads multiple entity fields.

In this running case, we choose **Move Method for the canonical address line**, keeping **orchestration** in `DispatchCoordinator`.

## 5. After Refactoring: Address Behavior in Place, Workflow Remains Outside

### 5.1. Adding Meaningful Behavior to `ShippingAddress`

```ts
class ShippingAddress {
  constructor(
    readonly street: string,
    readonly ward: string,
    readonly district: string,
    readonly city: string,
    readonly postalCode: string
  ) {}

  canonicalLine(): string {
    return this.street.trim()
      + ", " + this.ward.trim()
      + ", " + this.district.trim()
      + ", " + this.city.trim()
      + " (" + this.postalCode.trim() + ")";
  }
}
```

This is a **replacement version** of `ShippingAddress` from Section 4.1, not a second same-named class in the same file. String assembly is preserved without altering postal-code rules, internal spaces, or component order. If multiple formats have differing conventions, place functions/modules at proper boundaries instead of piling dozens of presentation methods onto Address.

### 5.2. Coordinator Invokes Address Behavior Rather Than Dissecting It

```ts
class DispatchCoordinator {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly carrier: CarrierPort,
    private readonly events: EventPort
  ) {}

  async dispatch(order: DispatchOrder): Promise<DispatchResult> {
    await this.inventory.reserve(order.id, order.lines);

    const destination = order.address.canonicalLine();
    const labelId = await this.carrier.createLabel(
      order.id,
      destination
    );

    await this.events.publish("shipment.created", {
      orderId: order.id,
      labelId,
    });
    return { labelId, destination };
  }
}
```

Two observable improvements:

1. Coordinator no longer knows **how each address field is normalized**; if `ShippingAddress` canonical rules change, the owner is clear.
2. Coordinator still decides the **reserve → createLabel → publish sequence** and passes results between ports. We **did not move the workflow** into Address, Inventory, or Carrier.

**Stopping here can be the right choice.** A coordinator touching multiple objects does not automatically need `AbstractWorkflowFactory` or `GenericOrchestrator` layers.

## 6. Testing to Distinguish "Moving Behavior" from Changing Workflow

Before and after refactoring, protect at least:

- Canonical address line with whitespace-padded inputs.
- Coordinator's `destination` and `labelId` output.
- **Order** and call counts across the three dependencies.
- Side-effect scope: source address is never mutated.
- Integration port error behavior per contract.

### 6.1. Unit Test for Address Object

```ts
import { expect, it } from "vitest";
import {
  ShippingAddress,
  DispatchCoordinator,
} from "./dispatch";

it("formats canonical address line without mutating input", () => {
  const address = new ShippingAddress(
    " 12 Tran Phu ",
    " Phuong A ",
    " Quan B ",
    " Da Nang ",
    " 550000 "
  );

  expect(address.canonicalLine()).toBe(
    "12 Tran Phu, Phuong A, Quan B, Da Nang (550000)"
  );
  expect(address.street).toBe(" 12 Tran Phu ");
  expect(address.postalCode).toBe(" 550000 ");
});
```

This test assumes the classes are exported from `dispatch.ts` in a real project. The test does not assert a nationwide Vietnamese address standard; it tests the **stated contract of this example**.

### 6.2. Testing Coordinator with Fake Ports and Call Order

```ts
it("preserves reserve → carrier → event order", async () => {
  const calls: string[] = [];
  const destination =
    "12 Tran Phu, Phuong A, Quan B, Da Nang (550000)";

  const inventory: InventoryPort = {
    async reserve(orderId, lines) {
      calls.push("reserve");
      expect(orderId).toBe("ORD-01");
      expect(lines).toEqual([{ sku: "BOOK-01", quantity: 2 }]);
    },
  };
  const carrier: CarrierPort = {
    async createLabel(orderId, addressLine) {
      calls.push("carrier");
      expect(orderId).toBe("ORD-01");
      expect(addressLine).toBe(destination);
      return "LBL-01";
    },
  };
  const events: EventPort = {
    async publish(eventName, payload) {
      calls.push("event");
      expect(eventName).toBe("shipment.created");
      expect(payload).toEqual({
        orderId: "ORD-01",
        labelId: "LBL-01",
      });
    },
  };

  const order: DispatchOrder = {
    id: "ORD-01",
    lines: [{ sku: "BOOK-01", quantity: 2 }],
    address: new ShippingAddress(
      " 12 Tran Phu ", " Phuong A ", " Quan B ",
      " Da Nang ", " 550000 "
    ),
  };

  const result = await new DispatchCoordinator(
    inventory, carrier, events
  ).dispatch(order);

  expect(result).toEqual({
    labelId: "LBL-01",
    destination,
  });
  expect(calls).toEqual(["reserve", "carrier", "event"]);
});
```

This test relies on `InventoryPort`, `CarrierPort`, `EventPort`, and `DispatchOrder` declared in Section 4; in real test files, export and import them properly. Behavior may differ if production code adds transactions or retries; test against **your actual contract**, rather than copying example tests mechanically.

### 6.3. Failure Test: What Is Preserved and What Is Not Guaranteed?

```ts
it("does not publish event when carrier label creation fails", async () => {
  const calls: string[] = [];
  const inventory: InventoryPort = {
    async reserve() {
      calls.push("reserve");
    },
  };
  const carrier: CarrierPort = {
    async createLabel() {
      calls.push("carrier");
      throw new Error("Carrier unavailable");
    },
  };
  const events: EventPort = {
    async publish() {
      calls.push("event");
    },
  };
  const order: DispatchOrder = {
    id: "ORD-02",
    lines: [],
    address: new ShippingAddress(
      "Main St", "Ward", "District", "City", "000001"
    ),
  };

  await expect(
    new DispatchCoordinator(inventory, carrier, events)
      .dispatch(order)
  ).rejects.toThrow("Carrier unavailable");
  expect(calls).toEqual(["reserve", "carrier"]);
});
```

The test proves **no event is published** when `createLabel` fails in this illustrative workflow. It **does not prove inventory reservation was rolled back**: `reserve` already ran side effects before the carrier failed. If business requirements demand compensation, transactions, outbox, or retries, that is a real workflow problem needing separate specs. **Move Method** does not magically provide safe rollbacks.

## 7. Opposite Case: Pricing Strategy Uses Multiple Objects Without "Envy"

Suppose a store has this current shipping-fee policy:

1. If a promotion has `freeShipping = true`, shipping is free.
2. If the customer is `gold` and cart subtotal is at least **300,000 VND**, shipping is free.
3. For all customers, if cart subtotal is at least **500,000 VND**, shipping is free.
4. Otherwise, `city` zone costs **25,000 VND** and `remote` zone costs **45,000 VND**.
5. Monetary values and statuses are boundary-validated; calculation returns a fee without mutating input objects.

The function must read **cart**, **customer**, **address**, and **promotion**. This rule sits at the **intersection** of multiple objects, not as a private invariant of Cart, Customer, or Address.

### 7.1. Inputs to a Policy

```ts
type CustomerFacts = Readonly<{
  tier: "standard" | "gold";
}>;

type CartFacts = Readonly<{
  subtotalVnd: number;
}>;

type AddressFacts = Readonly<{
  zone: "city" | "remote";
}>;

type PromotionFacts = Readonly<{
  freeShipping: boolean;
}>;

type ShippingFeeFacts = Readonly<{
  customer: CustomerFacts;
  cart: CartFacts;
  address: AddressFacts;
  promotion: PromotionFacts;
}>;

class DomesticShippingFeePolicy {
  calculate(facts: ShippingFeeFacts): number {
    if (facts.promotion.freeShipping) {
      return 0;
    }
    if (
      facts.customer.tier === "gold"
      && facts.cart.subtotalVnd >= 300_000
    ) {
      return 0;
    }
    if (facts.cart.subtotalVnd >= 500_000) {
      return 0;
    }
    return facts.address.zone === "city" ? 25_000 : 45_000;
  }
}
```

Syntactically, `DomesticShippingFeePolicy` reads `facts.customer.tier`, `facts.cart.subtotalVnd`, `facts.address.zone`, and `facts.promotion.freeShipping`. **None of the four individual objects owns the whole rule.**

Moving this method into `Customer` would force Customer to know `cart.subtotalVnd`, shipping addresses, and promotions—none of which belong to customer lifecycles. Moving it into `Address` would force Address to know customer tiers and promos. Both choices create **broken responsibility boundaries**.

Here, a **clearly named policy** taking facts and returning a fee is a sound placement. If you do not need a class or multiple strategies, a pure function `calculateDomesticShippingFeeVnd(facts)` in a pricing module suffices. **Never build interfaces or strategy registries before real variants exist.**

### 7.2. Tests Protecting Policy Boundaries

```ts
import { expect, it } from "vitest";
import { DomesticShippingFeePolicy } from "./shipping-policy";

const policy = new DomesticShippingFeePolicy();

it("free-shipping promotion takes precedence", () => {
  expect(policy.calculate({
    customer: { tier: "standard" },
    cart: { subtotalVnd: 100_000 },
    address: { zone: "remote" },
    promotion: { freeShipping: true },
  })).toBe(0);
});

it("gold customer at exact 300,000 VND threshold gets free shipping", () => {
  expect(policy.calculate({
    customer: { tier: "gold" },
    cart: { subtotalVnd: 300_000 },
    address: { zone: "remote" },
    promotion: { freeShipping: false },
  })).toBe(0);
});

it("gold below threshold still pays zone fee", () => {
  expect(policy.calculate({
    customer: { tier: "gold" },
    cart: { subtotalVnd: 299_999 },
    address: { zone: "remote" },
    promotion: { freeShipping: false },
  })).toBe(45_000);
});

it("standard customer gets free shipping from 500,000 VND", () => {
  expect(policy.calculate({
    customer: { tier: "standard" },
    cart: { subtotalVnd: 500_000 },
    address: { zone: "city" },
    promotion: { freeShipping: false },
  })).toBe(0);
});

it("standard below threshold pays city fee", () => {
  expect(policy.calculate({
    customer: { tier: "standard" },
    cart: { subtotalVnd: 499_999 },
    address: { zone: "city" },
    promotion: { freeShipping: false },
  })).toBe(25_000);
});
```

These tests assume the class is exported from `shipping-policy.ts`. The policy sits in its own place because of **a shared shipping business reason to change**, not because of property-access counts.

### 7.3. When Is Strategy Actually Needed?

If there are **multiple confirmed fee policies**, such as `DomesticShippingFeePolicy` and `InternationalShippingFeePolicy`, sharing one contract selectable by market, an interface/strategy adds real value:

```ts
interface ShippingFeePolicy {
  calculate(facts: ShippingFeeFacts): number;
}

function quoteShipping(
  facts: ShippingFeeFacts,
  policy: ShippingFeePolicy
): number {
  return policy.calculate(facts);
}
```

This is only an **example contract for implementations genuinely compatible in inputs and units**. International policies involving currencies, duties, errors, and distinct inputs must not be crammed into `ShippingFeeFacts` pretending one interface fits all; design contracts around real variants.

**A policy reading multiple objects is not Feature Envy merely for having many dots.** Ask: "Who owns this rule?" and "If moved, does coupling drop or rise?"

## 8. Orchestrating Service: When Coordinating Multiple Objects Is the Main Job

A coordinator typically looks like:

```ts
async function fulfillOrder(
  orderId: string,
  orders: OrderRepository,
  stock: InventoryPort,
  shipping: CarrierPort,
  events: EventPort
): Promise<void> {
  const order = await orders.load(orderId);
  order.assertReadyForDispatch();

  await stock.reserve(order.id, order.lines);
  const destination = order.address.canonicalLine();
  const labelId = await shipping.createLabel(order.id, destination);

  await orders.markDispatched(order.id, labelId);
  await events.publish("shipment.created", {
    orderId: order.id, labelId,
  });
}
```

`OrderRepository` and `order.assertReadyForDispatch()` here are **illustrative contracts**, not definitions from Sections 4–6. The snippet highlights the split:

- **Order** guards the invariant *ready for dispatch or not*.
- **ShippingAddress** supplies the address representation.
- **Coordinator** decides **business sequence** and invokes ports.
- **Repository/Gateway/Event** perform or coordinate their respective I/O.

That `fulfillOrder` touches multiple objects is a **valid property of a multi-step use case**. It only becomes misplaced behavior if the coordinator manually computes specialized invariants by digging into each object's internal state.

Suspect example inside a coordinator:

```ts
// Illustrative suspect logic, not used directly in snippet above:
if (
  order.status === "paid"
  && !order.cancelled
  && order.items.every(item => item.reservedQuantity >= item.quantity)
) {
  // Allow dispatch.
}
```

If this condition is an **intrinsic dispatchable invariant of Order**, repeating it across coordinators makes every caller interpret Order state manually. `order.assertReadyForDispatch()` or `order.canDispatch()` with a clear contract can be much better. Yet if it is a **cross-aggregate rule** depending on live queries to the Inventory service, moving all of it into Order may be wrong; use an appropriate policy or workflow.

### "Tell, Don't Ask" Has Limits

*Tell, Don't Ask* helps when one object **already owns the data and invariants** needed for an operation. Do not turn it into a rule forbidding reading object data:

- Reports need to read multiple records to aggregate.
- Policies need facts from multiple domain objects.
- Adapters need to read DTOs to translate to wire formats.
- Pure functions can take immutable data in a data-oriented style.

Forcing objects to compute everything touching them breeds unfocused methods and even reverse dependencies into application or infrastructure layers.

## 9. Tricky Boundaries: Presentation, Adapters, and Third-Party Data

Not every method deeply reading an object belongs inside that object.

### 9.1. Carrier-Specific Formatting

If carrier A demands `street | city | postalCode` while carrier B expects JSON with `postal_code`, **that format belongs to the integration contract** rather than general address rules:

```ts
type CarrierAddressPayload = Readonly<{
  address_line: string;
  locality: string;
  postal_code: string;
}>;

function toCarrierPayload(
  address: ShippingAddress
): CarrierAddressPayload {
  return {
    address_line: address.street.trim(),
    locality: address.city.trim(),
    postal_code: address.postalCode.trim(),
  };
}
```

This snippet reads three fields from Address, yet the **owner of change** is the carrier's API. It belongs in the **carrier adapter**, not as `toCarrierPayload()` on `ShippingAddress`. If the carrier changes its schema, Address should not change for transport details.

### 9.2. DTOs and ORM Entities Do Not Always Allow Adding Methods

A DTO from HTTP, protobuf, an ORM proxy, or a third-party package can have **its own lifecycle, mutability, and serialization conventions**. Moving functions onto those types may be impossible or break APIs.

Alternatives:

- Place **pure functions in a domain module** governing data semantics.
- Convert DTOs into **value objects** with clear invariants when conversion fits the design.
- Keep **adapters/mappers** at boundaries for format translations.
- Keep **policies** separate when rules span multiple domain objects.

Do not erase package or bounded-context boundaries just to make an IDE show fewer field accesses.

### 9.3. Projections and Reports

```ts
type ReceiptView = Readonly<{
  orderId: string;
  customerName: string;
  destination: string;
}>;

function toReceiptView(
  order: DispatchOrder,
  customer: Readonly<{ displayName: string }>
): ReceiptView {
  return {
    orderId: order.id,
    customerName: customer.displayName,
    destination: order.address.canonicalLine(),
  };
}
```

`toReceiptView` uses both **Order and Customer** because its output is a **projection** across sources. Moving all of it into `Customer` or `Order` just because two field groups appear makes no sense. This is a valid read-model/presenter boundary as long as it does not mix in invariants or unrelated business workflows.

## 10. When Does Move Method Help, and When Does It Hurt?

### 10.1. Signals Favoring a Move

- Method almost **exclusively reads/writes one dominant object's state**.
- There is **an invariant/algorithm naturally owned by that owner**.
- Behavior changes with that object's rules, independent of application flows.
- Called across multiple use cases; keeping it outside causes **Duplicate Code** or leaks internal structure.
- Moving **reduces data passed around** and cuts coupling without importing infrastructure dependencies into domain.

### 10.2. Signals Favoring Keeping It Outside

- Method coordinates **multiple independent owners** and decides execution order.
- Method enforces a **cross-object policy** with its own owner.
- Method is an **adapter** for a protocol, country, carrier, or framework.
- Method needs repositories, network, events, transactions, or retries outside the data object's lifecycle.
- Moving would force the object to accept **unrelated dependencies** or create circular imports.
- The object is intentionally a **pure record/DTO** at a boundary.

### 10.3. Options Beyond Just "Keep" or "Move Method"

| Signal | Refactoring Direction to Try | Rationale |
| --- | --- | --- |
| Function reads mainly one value object's fields | **Move Function/Method** to owner or nearby data module | Consolidates stable invariants/representations properly. |
| Function coordinates integration ports and details together | **Extract Function** for pure domain slice; keep orchestration | Separates pure math from side effects and workflow order. |
| Rule spans Cart, Customer, Campaign, Address | **Domain Service / Policy Object** | No single entity owns the rule. |
| Two or more algorithms already have real swappable contracts | **Strategy / Composition** | Gives variants clear owners and tests. |
| Formatting depends on external APIs | **Adapter / Mapper** | Representation depends on integration, not core domain. |
| Function repeats deep access into an object's internals | **Encapsulate Variable / Move Method**, if object is owner | Reduces train wrecks and invariant bypasses. |
| One method computes and updates multiple aggregates | Separate **domain rule** and **application command** with clear transactions | Avoids dumping distributed side effects into an arbitrary entity. |

**Do not pick a pattern before understanding reasons to change.** A pure function in the right module often beats a Strategy class; a concise orchestrator often beats a generic workflow framework.

## 11. Measuring External Data Reads and Its Limits

Static signals can prioritize code review:

| Signal | What Question Does It Raise? | What It Cannot Prove |
| --- | --- | --- |
| **Foreign field access count** | Is one object being inspected too deeply? | Does not reveal which owner truly owns the logic. |
| **Number of data-supplying objects** | Does the function depend on one source or many? | Multiple sources are normal for policies/orchestrators. |
| **Access chain depth** | Is `order.customer.address...` leaking internal layout? | Nested DTO schemas are sometimes the contract being converted. |
| **Number of I/O dependencies** | Is the method orchestrating ports or mixing side effects? | Having an I/O dependency does not automatically make it misplaced. |
| **Co-edited sites when a rule changes** | Are there signs of *Shotgun Surgery* from scattered rules? | A multi-file commit can be an intentional cross-layer update. |
| **Invariant bug history** | Did code outside the owner compute or write invalid data? | Lack of bug history does not prove code is right. |
| **Post-move coupling** | Did Move Method lower or raise cross-module dependencies? | Fewer imports do not guarantee better architecture. |
| **Behavior and contract tests** | Did moving preserve outputs, errors, and side effects? | Green tests alone do not prove proper responsibility. |

A threshold like "more than five property reads on B" helps **rank files to inspect**, yet must never become a rigid rule "above threshold = Feature Envy." Read counts naturally rise when mappers handle external schemas or policies take wide inputs.

### Ownership Matrix for the Address Case

| Behavior Slice | Primary Data | Reason to Change | Reasonable Owner |
| --- | --- | --- | --- |
| Normalize canonical address line | `street, ward, district, city, postalCode` | Address canonical rule changes | `ShippingAddress` or address domain module |
| Build carrier-specific payload | Address + carrier schema | Carrier changes protocol | Carrier adapter |
| Reserve stock, get label, publish event | Order, Inventory, Carrier, Events | Dispatch workflow changes | Coordinator / application service |
| Shipping fee by membership and campaign | Cart, Customer, Address, Promotion | Shipping fee policy changes | `ShippingFeePolicy` / domain service |
| Build receipt view | Order, Customer, address line | Display requirements change | Presenter / read-model mapper |

**This ownership table reflects the hypothetical requirements**, not a mandatory layering template for every system. In a data-oriented app, "reasonable owner" may be **a pure-function module** rather than a class.

## 12. Diagnostic Process Instead of Moving Functions by Gut Feel

```mermaid
flowchart TD
    A["Spot function reading lots of another object's data"] --> B["Record purpose, inputs/outputs, side effects"]
    B --> C["Table of reads/writes and reasons to change"]
    C --> D{"Is there one dominant data/invariant owner?"}
    D -- "Yes" --> E["Consider Move Function/Method or encapsulate invariant"]
    D -- "No" --> F{"Is it a cross-object rule?"}
    F -- "Yes" --> G["Keep/place in clearly named Policy or Strategy"]
    F -- "No" --> H{"Is it I/O orchestration, workflow ordering?"}
    H -- "Yes" --> I["Keep Application Service / Coordinator"]
    H -- "No" --> J["Inspect Adapter, Projection, or suitable module"]
    E --> K["Add tests and refactor incrementally"]
    G --> K
    I --> K
    J --> K
    K --> L{"Preserves contracts, reduces coupling?"}
    L -- "Not yet" --> M["Re-examine owner, scope, or revert"]
    M --> C
    L -- "Yes" --> N["Review diff, stop when sufficient"]
```

### Workflow Applicable in Code Reviews

1. **Pick one specific function.** Never relocate an entire class before knowing which methods are misplaced.
2. **Describe the behavior in one sentence.** State the rule, use case, or contract it fulfills.
3. **List data sources and writes.** Which fields of which owners are read, and what setters, DBs, networks, or events are invoked?
4. **Identify possible reasons this function changes.** Address rules, shipping fees, carrier API, UI locale, transactions, or order status?
5. **Form an owner hypothesis.** Value object/module if an intrinsic invariant; policy if cross-object rule; coordinator if workflow; adapter if boundary translation.
6. **Check post-move dependencies.** Will circular imports appear, domain depend on infrastructure, or objects gain awkward parameter lists?
7. **Write characterization tests first.** Outputs, null/empty/boundaries, rounding, mutation, I/O order, errors, and main callers.
8. **Refactor in small steps.** Extract pure logic from orchestration before Move Method/Function; keep compatibility adapters if public contracts exist.
9. **Inspect diff and run relevant tests.** Keep structural edits separate from bug fixes; if a bug surfaces, create a dedicated requirement/test for the behavior change.
10. **Re-evaluate boundaries and stop.** Once policies have owners and coordinators only orchestrate, resist pushing everything further into entities.

## 13. Common Mistakes

**Counting dots to decide Move Method.** `facts.customer.tier` and `facts.cart.total` can be valid policy facts, not encapsulation violations.

**Moving an entire workflow into whichever object has the most fields read.** An address should not own inventory, payments, events, or transactions just because a coordinator uses the address to dispatch.

**Shoving a policy into an arbitrary entity.** Rules spanning multiple aggregates usually have independent lifecycles and owners; placing them in Customer/Cart couples unrelated models.

**Letting entities know every external API format.** If Carrier A/B alter schemas, core `ShippingAddress` should not change for transport details.

**Leaving misplaced methods inside a "general" service.** When an algorithm concerns only one value object, keeping it in a coordinator invites duplication and leaks fields.

**Creating `God Service` or `CommonUtils` when unsure of ownership.** Moving everything into a utility does not clarify responsibility; it just relocates coupling.

**Introducing Strategy for a variant that does not exist yet.** If only one policy exists with no real plugin boundary, a well-named pure function beats multiple interfaces.

**Assuming `get` or `calculate` has no side effects.** Helpers can mutate objects, caches, or call APIs; Move Method can reorder side effects if you skip reading code.

**Changing trimming, formatting, or rounding during Move Method.** Preserve outputs and edge cases; policy adjustments are a separate goal.

**Ignoring callers outside the repository.** Altering public APIs, class shapes, serialization, or DTO methods can break compatibility even when internal unit tests pass.

**Equating all domain logic with entity methods.** Multi-input policies, report aggregations, and projections can belong in standalone modules/services.

**Checking only final return values and ignoring side effects.** A coordinator might still return `labelId` while reordering reserve/publish, emitting events on carrier failure, or mishandling retries.

## 14. Practice Exercise: Email and Promotional Policy

A system has two methods in the same `OrderApplicationService`:

```ts
type Contact = Readonly<{
  firstName: string;
  lastName: string;
  email: string;
}>;

type Customer = Readonly<{
  id: string;
  contact: Contact;
  tier: "standard" | "gold";
}>;

type Cart = Readonly<{
  subtotalVnd: number;
}>;

type Campaign = Readonly<{
  discountPercent: number;
}>;

type MailerPort = {
  send(to: string, subject: string, body: string): Promise<void>;
};

class OrderApplicationService {
  constructor(private readonly mailer: MailerPort) {}

  formatRecipient(customer: Customer): string {
    const contact = customer.contact;
    return contact.lastName.trim() + " "
      + contact.firstName.trim()
      + " <" + contact.email.trim() + ">";
  }

  calculateCampaignDiscountVnd(
    cart: Cart,
    customer: Customer,
    campaign: Campaign
  ): number {
    const applicable = customer.tier === "gold"
      ? campaign.discountPercent
      : Math.floor(campaign.discountPercent / 2);
    return Math.floor(cart.subtotalVnd * applicable / 100);
  }

  async sendReceipt(
    customer: Customer,
    orderId: string,
    totalVnd: number
  ): Promise<void> {
    const recipient = this.formatRecipient(customer);
    await this.mailer.send(
      customer.contact.email,
      "Receipt " + orderId,
      recipient + ": " + totalVnd + " VND"
    );
  }
}
```

**Contract assumptions:**

- `formatRecipient` creates a name/email string per confirmed internal convention; trims fields without mutating `Contact`.
- Discount uses the campaign's percentage; `gold` customers receive the full rate, `standard` customers receive **half the rate rounded down**, and the resulting discount amount is rounded down to whole VND.
- `sendReceipt` orchestrates sending one email with the subject, body, and recipient address shown. Email validation, security, retries, and idempotency belong to separate production contracts.

### Questions

1. Among the three methods, which is the **clearest Feature Envy candidate**? Whose data does it predominantly read and process?
2. Should `formatRecipient` move into `Contact`, a formatter module, or remain in the application service? Which contextual conditions change the answer?
3. `calculateCampaignDiscountVnd` uses data from three objects. Why is moving it into `Customer` or `Cart` likely wrong?
4. `sendReceipt` reads `Contact` and calls `Mailer`. Why should sending mail not move into `Contact`?
5. When calling `calculateCampaignDiscountVnd` with `subtotalVnd = 199_999`, `campaign.discountPercent = 9`, for `gold` and `standard`, what are the discount amounts?
6. Write a test confirming `sendReceipt` still sends the exact email and body after extracting the formatter, without mutating `Contact`.
7. If an email vendor requires a proprietary recipient format, how does the formatter's owner change?

### Reference Solutions

**Questions 1–2:** `formatRecipient` is the strongest candidate because it pulls `customer.contact` and reads only `lastName`, `firstName`, and `email` to construct a representation. If that representation is a **stable domain rule of Contact** shared across the domain, it can be placed as:

```ts
class ContactInfo {
  constructor(
    readonly firstName: string,
    readonly lastName: string,
    readonly email: string
  ) {}

  displayRecipient(): string {
    return this.lastName.trim() + " "
      + this.firstName.trim()
      + " <" + this.email.trim() + ">";
  }
}
```

If `Contact` is an API DTO or the format serves only one mail provider, keeping a **pure function in a presentation/adapter module** can be right. Switching a plain data object into a class can also affect serialization and APIs; never treat that as a free refactoring. A pure function works cleanly:

```ts
function formatRecipient(contact: Contact): string {
  return contact.lastName.trim() + " "
    + contact.firstName.trim()
    + " <" + contact.email.trim() + ">";
}
```

This way, the application service calls `formatRecipient(customer.contact)`. Keeping the DTO untouched while placing the function in a clearly owned **Contact / recipient formatting** module separates responsibility without adding methods to DTOs.

**Question 3:** Discount is a **policy across Customer, Campaign, and Cart**. Moving it into Customer forces Customer to know cart subtotals and campaign rates; moving it into Cart forces Cart to know customer tiers and campaigns. A `CampaignDiscountPolicy` or pure function `calculateCampaignDiscountVnd(facts)` in a clearly owned pricing module is appropriate.

**Question 4:** `sendReceipt` is **orchestration**: determining the recipient, building the message, and invoking `Mailer`. `Contact` is not responsible for sending mail, handling retries, or managing I/O errors.

**Question 5:** For `gold`, rate is **9%**, giving `floor(199,999 × 9 / 100) = floor(17,999.91) = 17,999 VND`. For `standard`, rate is `floor(9/2) = 4%`, giving `floor(199,999 × 4 / 100) = floor(7,999.96) = 7,999 VND`. Do not compute `4.5%` for standard because the contract rounds down **the rate** before computing the discount.

**Question 6:** Test with a fake mailer after the method delegates to an extracted formatter (assuming `sendReceipt` keeps the same API):

```ts
import { expect, it } from "vitest";
import { OrderApplicationService } from "./order-application";

it("preserves email contents and does not mutate Contact", async () => {
  const sent: Array<{
    to: string;
    subject: string;
    body: string;
  }> = [];
  const mailer: MailerPort = {
    async send(to, subject, body) {
      sent.push({ to, subject, body });
    },
  };
  const customer: Customer = {
    id: "C-01",
    tier: "gold",
    contact: {
      firstName: " An ",
      lastName: " Nguyen ",
      email: " an@example.test ",
    },
  };
  const beforeContact = { ...customer.contact };

  await new OrderApplicationService(mailer)
    .sendReceipt(customer, "ORD-01", 125_000);

  expect(sent).toEqual([{
    to: " an@example.test ",
    subject: "Receipt ORD-01",
    body: "Nguyen An <an@example.test>: 125000 VND",
  }]);
  expect(customer.contact).toEqual(beforeContact);
});
```

In this example, `to` passed to `mailer.send` still receives the **original untrimmed email** because that is how `sendReceipt` originally passed data. If production contracts require normalizing recipient emails before sending, add a separately tested step; **do not silently alter side effects during Move Function**. The test intentionally protects existing behavior so learners spot the difference.

**Question 7:** If formatting is dictated by a mail vendor's API, the owner becomes the **vendor adapter** or a dedicated formatter; never push vendor details into `Contact` just because name and email are read.

## 15. Review Checklist for a Function "Reading Too Many Objects"

1. **What is the function doing?** Computing an invariant, enforcing a policy, orchestrating a use case, or transforming data?
2. **Is there one dominant data owner?** Or does the output combine multiple independent sources?
3. **Who owns the reason to change?** Address, Customer, Campaign, a carrier, UI, or workflow?
4. **Do the reads expose structure or invariants?** Is another function checking state that the owner should guard?
5. **What I/O and side effects exist?** Which layer owns ordering, retries, transactions, rollbacks, and events?
6. **Is the function a cross-object policy?** If so, a domain service or pure function may fit better than Move Method into an entity.
7. **Is the function an application coordinator?** If so, do wide dependency reads serve a clear use-case sequence?
8. **Is the accessed target a domain object or a DTO/ORM/external type?** Are there serialization or ownership issues with adding methods?
9. **Are there adapter/presentation boundaries to preserve?** External API formats must not pollute core domain.
10. **Will Move Method improve or worsen dependencies?** Will it create circular imports, excessive pass-through parameters, or infrastructure coupling in entities?
11. **Do tests guard both outputs and side effects?** Formulas, formats, boundaries, call order, errors, and source immutability.
12. **Are business changes separated from refactoring?** Fee, validation, or timing changes require separate specifications.
13. **Are we generalizing prematurely?** Do strategy registries, factories, or new interfaces have real consumers and clear contracts?
14. **Are real change costs measured?** Bug history, duplicated rules, co-change sites, and post-move coupling.
15. **Is the stopping point clear?** Once intrinsic behavior sits with its owner and coordinators/policies are clear, stop moving code merely to trim dots.

**Conclusion:** *Feature Envy* does not mean "a function reads many properties elsewhere" by character count. It is **a signal that behavior may live far from the invariants or knowledge it belongs to**. An **orchestrating service** reads multiple objects to manage sequence and side effects; a **strategy** reads data from multiple objects to apply a cross-object policy. Decide based on **meaning, owner, reasons to change, dependencies, and observable contracts**, then apply Move Function/Method only to what truly belongs at the new home. Good refactoring clarifies boundaries **without turning Address into a workflow or Customer into a pricing engine**.
