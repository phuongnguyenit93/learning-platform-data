# Distinguishing Necessary Collaboration from Dependence on Implementation

An ordering system has two components: **Checkout** decides what the user is ordering, while **Inventory** manages stock counts and reservations. To process quickly, Checkout directly reads **inventory.onHandQty**, subtracts **inventory.reservedQty**, and inserts a reservation ID into **inventory.reservations**. The next day, Inventory switches from a single counter to multiple warehouse lots. Suddenly, every checkout block knowing the old structure must be edited; worse, a caller might increment **reservedQty** while forgetting to record the matching reservation.

The two components **need to collaborate** to fulfill orders. The problem is not Checkout calling Inventory; the problem is **Checkout knowing and manipulating details that Inventory ought to own**. This is a sign of **Inappropriate Intimacy (excessive dependence on internal details)**, in the **Dependence on Internal Details** chapter.

This lesson belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** unit: identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, then using context, tests, and change evidence to assess risk. We will distinguish **collaboration through meaningful contracts** from **dependence on storage, step ordering, data structures, or internal algorithms**, so we pick refactorings purposefully rather than removing getters or adding interfaces mechanically.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **necessary collaboration** from **inappropriate intimacy between components** regarding data, state, and implementation.
2. Recognize signals: deep object-chain access, mutating another object's collections, calling methods in an implicit order, relying on internal fields/protected methods, leaking infrastructure types, and co-edits across multiple classes.
3. Evaluate **who owns invariants, who may change state, and which component should hold responsibility for each decision**.
4. Refactor a TypeScript example from Checkout mutating Inventory numbers directly to a controlled **reserve()** contract.
5. Choose among **Encapsulate Field/Collection**, **Move Method**, **Hide Delegate**, **Introduce Interface/Port**, creating snapshots/DTOs, and **keeping valid collaboration as is**.
6. Design unit tests, contract tests, and integration tests to protect behavior, compatibility, idempotency, and concurrent updates.
7. Weigh trade-offs in coupling, cohesion, performance, and clarity, avoiding pointless middle layers or hiding data that consumers legitimately need.

## 2. Collaboration Is Necessary; Knowing Internal Structure Is Not

A system with multiple responsibilities **must** interact:

- Checkout must **request stock reservation** before confirming an order.
- Order must **provide information** for invoicing or shipping.
- A use case must **call repositories**, authorization policies, and external adapters.
- A reporting service must **read projections** from multiple sources.

That is **collaboration**: component A needs an intentionally published capability or piece of data from B. You cannot conclude a relationship is a smell merely because **A calls many methods on B**.

**Inappropriate Intimacy** becomes suspect when A also depends on **how B performs its work**: private fields, order of setting multiple attributes, collection types, internal algorithms, ORM details, or a group of states only B can keep consistent. Instead of telling B **"reserve two items for me,"** A executes every reservation step on B's behalf.

### 2.1. Direct comparison

| Intentional collaboration | Dependence on implementation |
| --- | --- |
| **inventory.reserve(sku, qty, requestId)** | Reading **onHand - reserved**, manually writing **reserved += qty** |
| **order.ship(trackingNumber)** | Manually setting **order.status = "shipped"**, then setting tracking |
| **money.add(otherMoney)** | Extracting **money.cents** from two objects, adding, and deciding currency |
| **gateway.capture(request)** | Reading internal SDK state and mapping error codes at every caller |
| Reading **OrderSummaryDto** meant for reports | Traversing ORM entities and lazy/proxy collections without a contract |
| Collaborating over a **stable protocol** | Caller needs to know **Map, array, cache, or internal sequence** |

**Fewer getters on an API is not automatically better.** A read model or display DTO may expose many fields because that is its **data contract**. The issue is whether callers are **making decisions or writing state that the owner must guard**.

### 2.2. Two levels of dependency to distinguish

**Contract coupling** is what lets components collaborate: parameters, behavioral semantics, outputs, named errors, and promised consistency levels.

**Structural/implementation coupling** occurs when callers must know whether B uses a **Map** or an **Array**, stores totals or computes dynamically, requires calling **prepare()** before **commit()**, or joins across N tables. When B's implementation changes, A must change even though A's requirements did not.

A good API does not eliminate all dependencies; it **keeps meaningful dependencies and hides details that can evolve independently**.

## 3. Signals of Inappropriate Intimacy

### 3.1. Callers read and mutate state another object must protect

~~~ts
// Illustrates invariant-breaking behavior; not recommended code.
stock.reservedQty += quantity;
stock.reservations.set(reservationId, quantity);
~~~

If a failure occurs between the two statements, or a caller runs only one, **the two representations of the same fact fall out of sync**. The rule "reservedQty equals the sum of active reservation quantities" belongs to Inventory, not to every caller remembering both steps.

### 3.2. Traversing multiple objects to make higher-level decisions

~~~ts
// Hypothetical example of depending on internal data layout.
const city = order.customer.profile.address.city;
~~~

Long access chains can signal the caller knows **Order holds Customer, Customer holds Profile, Profile holds Address**. If solely building an address DTO inside a schema-aware mapper, this access may be acceptable. If callers use the chain for shipping decisions and break whenever the model changes, consider a domain-meaningful contract like **order.deliveryDestination()** or **shippingAddress**.

Avoid a blanket rule of "only one dot allowed": **pure, immutable, contracted data-access chains** are not automatically smells.

### 3.3. Multiple calls with an undocumented mandatory sequence

~~~ts
// Caller must know a hazardous sequence itself:
// payment.setAmount(amount);
// payment.setCurrency("VND");
// payment.markCaptured();
~~~

If state is valid only after **all three calls**, a **recordCapture(amount, currency)** API or a **Money** value object protects it better. Call ordering can be a valid part of a multi-step protocol, provided it has an **explicit state machine/contract** instead of an implicit convention.

### 3.4. One internal change forces edits across many consumers

Inventory switches from **reservedQty** to per-warehouse reservation lists. If Checkout, admin screens, workers, and reports all compute using the old field, multiple files must change even though the **"reserve enough stock"** behavior did not change. This can be **Shotgun Surgery** caused by implementation coupling.

Still, if the product **genuinely changes its contract** from single-warehouse to multi-warehouse, consumers may legitimately need updates. **Count of co-edited files is only a signal, not proof by itself.**

### 3.5. Using private/protected hacks, reflection, or subclassing to bypass boundaries

Using **friend** mechanisms, **reflection**, casts to hit internal fields, subclassing just to reach **protected state**, or depending on uncommitted framework classes all create brittle coupling. A **protected** extension point explicitly published by a framework can be valid; check **contract stability and official intent** before concluding.

### 3.6. Leaking technical details across domain boundaries

A use case directly receives a **Mongo cursor**, **ORM session**, SDK error shape, or cache key and embeds business logic around it. When infrastructure changes, application logic must be edited. Mappers/adapters can translate these details into **meaningful contracts at the appropriate layer**.

## 4. Verification Questions Before Calling Something a Code Smell

| Question | Evidence to look for |
| --- | --- |
| What does A actually need B to do? | An action or outcome describable in domain language |
| Which data does B own? | Fields, collections, invariants, lifecycle, and write authority |
| Can B swap implementations while keeping the same contract? | Try switching a Map to a database or altering storage layout |
| Must A know B's internal step ordering? | Call sequences, documentation, stateful tests |
| Does the dependency belong to a **stable public API**? | Consumers and contract versions |
| Which boundary is the dependency protecting? | Authorization, transactions, adapters, logging, audit |
| Which side has the reason to change when rules change? | PR/commit history, business tests, owners |
| Does removing a layer increase coupling? | Import direction and dependency count after removal |

A class making many calls to another class **does not suffice** to prove Inappropriate Intimacy. It may be an **application service** validly orchestrating work. Check whether the caller is **asking B to do a job** or **doing the job itself with pieces of B's state**.

## 5. Running Scenario: Checkout and Inventory

In the example, a SKU has:

- **onHandQty**: total units physically in stock.
- **reservedQty**: units currently reserved, unavailable to other requests.
- **availableQty = onHandQty - reservedQty**.
- **reservationId**: identifier for a reservation intent scoped to the SKU.
- **quantity**: positive integer to reserve.

Illustrative rules: stock and reserved counts are **safe non-negative integers**; cannot reserve more than on-hand; same reservationId with same quantity must not double-count; same reservationId with different quantity must report a conflict.

These rules serve this lesson only. Real systems also handle multiple warehouses, incoming stock, reservation expiry, releasing reservations, stock audits, multi-SKU orders, and idempotency windows. Specifically, **in-memory reservation does not ensure correctness when multiple processes write to a database concurrently**.

### 5.1. Before design: Checkout knows Inventory's structure

~~~ts
type UnsafeStock = {
  sku: string;
  onHandQty: number;
  reservedQty: number;
  reservations: Map<string, number>;
};

class UnsafeCheckoutCoordinator {
  reserve(
    stock: UnsafeStock,
    reservationId: string,
    quantity: number
  ): boolean {
    const availableQty = stock.onHandQty - stock.reservedQty;
    if (availableQty < quantity) return false;

    stock.reservations.set(reservationId, quantity);
    stock.reservedQty += quantity;
    return true;
  }
}

const stock: UnsafeStock = {
  sku: "SKU-A",
  onHandQty: 6,
  reservedQty: 0,
  reservations: new Map()
};

const checkout = new UnsafeCheckoutCoordinator();
checkout.reserve(stock, "RES-1", 2);
checkout.reserve(stock, "RES-1", 2);

console.log(stock.reservedQty);               // 4
console.log(stock.reservations.get("RES-1")); // 2
~~~

**Two calls with the same reservationId** increment the counter twice while the Map holds only one entry. The invariant **reservedQty equals the sum of reservations** is broken. Not because Checkout didn't know Map syntax, but because **Checkout took responsibility for updating things only Inventory can keep consistent**.

This design also allows:

- Callers setting **reservedQty = -1** or above on-hand.
- Another worker calling **reservations.clear()** without adjusting reservedQty.
- Multiple places duplicating stock checks, positive-quantity checks, and duplicate-request logic.
- Switching Inventory to store per **warehouseId** breaks every caller knowing the old shape.
- Two requests reading the same snapshot and saving together can cause **oversells/lost updates** at persistence.

### 5.2. Why a new getter probably won't fix the root cause

~~~ts
// Does not solve the problem if callers still mutate directly:
const available = stock.onHandQty - stock.reservedQty;
if (available >= quantity) {
  // Caller still has to remember to write both Map and counter.
}
~~~

Adding **getAvailableQty()** only hides the subtraction. If Checkout still decides and mutates **reservations**, the invariant still lacks a clear owner. You must move the **reservation behavior** behind Inventory's boundary, not merely hide one field.

## 6. Pinpointing Ownership of Each Decision

| Decision or operation | Appropriate owner | Why? |
| --- | --- | --- |
| Which items is the user ordering? | Checkout/Order use case | Ordering intent and cart rules |
| Which SKU and quantity to reserve? | Checkout provides the request | Checkout knows the user's line items |
| Is enough stock available at reservation time? | **Inventory** at source of truth | Only Inventory controls counts consistently |
| Has a reservationId already been processed? | Inventory/reservation store | Idempotency belongs to the reservation operation |
| Updating reservation counters/lists | **Inventory** | Internal storage detail and invariant |
| Checking user permissions for the Order | Application/authorization policy | Depends on actor, role, and context |
| Writing transactions, versions, and outbox | Adapter/repository/application | Persistence and distributed mechanisms |
| Displaying purchasable quantity | Read snapshot/projection API | Display caches must not act as reservation authority |

The **Checkout → Inventory** relationship is necessary. **Checkout → Inventory's internal Map and counter fields** is not, because Checkout only wants the **outcome of a reservation command**.

~~~mermaid
flowchart LR
  U["Checkout: request"] --> P["Inventory contract: reserve"]
  P --> I["Inventory: check and update"]
  I --> S["Source of truth / transaction"]
  I --> R["Reservation result"]
  R --> U
~~~

The diagram expresses **responsibility boundaries**, not that every implementation is automatically transactional. With a real database, the reserve contract must be backed by an appropriate atomic write mechanism.

## 7. In-Memory Refactoring: Inventory Guards Its Own Invariants

First, we create an object managing **one SKU within one in-memory scope**. It hides the reservation Map, exposing only **reserve()** and a read-only snapshot for observation.

### 7.1. Intent-driven API instead of field-driven

~~~ts
type ReserveResult =
  | Readonly<{
      status: "reserved";
      reservationId: string;
      availableQty: number;
    }>
  | Readonly<{
      status: "out_of_stock";
      availableQty: number;
    }>;

type StockSnapshot = Readonly<{
  sku: string;
  onHandQty: number;
  reservedQty: number;
  availableQty: number;
}>;

class StockItem {
  private reservedQty = 0;
  private readonly reservations = new Map<string, number>();

  constructor(
    readonly sku: string,
    private readonly onHandQty: number
  ) {
    if (!sku.trim()) throw new Error("INVALID_SKU");
    if (!Number.isSafeInteger(onHandQty) || onHandQty < 0) {
      throw new Error("INVALID_ON_HAND");
    }
  }

  availableQty(): number {
    return this.onHandQty - this.reservedQty;
  }

  reserve(reservationId: string, quantity: number): ReserveResult {
    if (!reservationId.trim()) throw new Error("INVALID_RESERVATION_ID");
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }

    const existingQty = this.reservations.get(reservationId);
    if (existingQty !== undefined) {
      if (existingQty !== quantity) {
        throw new Error("RESERVATION_ID_REUSED");
      }
      return {
        status: "reserved",
        reservationId,
        availableQty: this.availableQty()
      };
    }

    if (quantity > this.availableQty()) {
      return {
        status: "out_of_stock",
        availableQty: this.availableQty()
      };
    }

    this.reservedQty += quantity;
    this.reservations.set(reservationId, quantity);

    return {
      status: "reserved",
      reservationId,
      availableQty: this.availableQty()
    };
  }

  snapshot(): StockSnapshot {
    return Object.freeze({
      sku: this.sku,
      onHandQty: this.onHandQty,
      reservedQty: this.reservedQty,
      availableQty: this.availableQty()
    });
  }
}
~~~

**StockItem** keeps the Map and counter in one place; only **reserve()** decides when they change. Beyond the public contract, callers need not know whether StockItem tracks reservations with a Map, array, index, or table.

Notes when reading the code:

- **reserve()** validates reservationId and quantity before reading/writing data.
- A duplicate request with **the same ID and quantity** returns reserved status without double-adding.
- A duplicate ID with **a different quantity** is treated as a conflict.
- When stock is insufficient, the method leaves state unchanged.
- **snapshot()** returns a new object of primitive values; callers never receive a Map reference.
- **StockItem** illustrates a **synchronous single-instance model**, not a cross-process-safe implementation.

### 7.2. Testing behavior instead of Map internals

~~~ts
import assert from "node:assert/strict";

const stock = new StockItem("SKU-A", 3);

assert.deepEqual(stock.reserve("RES-1", 2), {
  status: "reserved",
  reservationId: "RES-1",
  availableQty: 1
});

assert.deepEqual(stock.reserve("RES-1", 2), {
  status: "reserved",
  reservationId: "RES-1",
  availableQty: 1
});

assert.deepEqual(stock.reserve("RES-2", 2), {
  status: "out_of_stock",
  availableQty: 1
});

assert.throws(
  () => stock.reserve("RES-1", 1),
  /RESERVATION_ID_REUSED/
);
assert.throws(
  () => stock.reserve("RES-X", -2),
  /INVALID_QUANTITY/
);

const snapshot = stock.snapshot();
assert.deepEqual(snapshot, {
  sku: "SKU-A",
  onHandQty: 3,
  reservedQty: 2,
  availableQty: 1
});
assert.equal(Object.isFrozen(snapshot), true);
~~~

Tests verify **observable invariants and contracts**. There is no need to access **reservations.size** or **reservedQty** inside the class directly. Consequently, switching storage from Map to a database while keeping the contract intact does not break business tests due to storage changes.

### 7.3. Idempotent effects do not necessarily mean identical response replays

In the example, a duplicate call returns **status = reserved** without reserving extra stock, yet **availableQty** reflects the **current** value, which may differ from the first call if other requests reserved more stock meanwhile. That means the reservation effect is idempotent, **without guaranteeing identical replayed responses**.

If the contract requires retries to return the **exact same response** as the first execution, the system must persist the **recorded outcome** and re-check payloads by reservationId. For reservation IDs shared across SKUs or tenants, you must also define the ID's **uniqueness scope** instead of relying only on a per-StockItem Map.

## 8. Collaborating Across a Module-Boundary Contract

If Inventory runs as a separate service or behind a shared repository across instances, Checkout does not need to hold **StockItem** directly. It can depend on a **meaningful contract**.

~~~ts
type ReserveStockCommand = Readonly<{
  sku: string;
  reservationId: string;
  quantity: number;
}>;

interface StockReservationPort {
  reserve(command: ReserveStockCommand): Promise<ReserveResult>;
}

interface OrderReader {
  findStatus(
    orderId: string
  ): Promise<"draft" | "confirmed" | null>;
}

type ReserveLineCommand = Readonly<{
  orderId: string;
  sku: string;
  reservationId: string;
  quantity: number;
}>;

class CheckoutUseCase {
  constructor(
    private readonly orders: OrderReader,
    private readonly inventory: StockReservationPort
  ) {}

  async reserveLine(command: ReserveLineCommand): Promise<ReserveResult> {
    const status = await this.orders.findStatus(command.orderId);
    if (status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }

    return this.inventory.reserve({
      sku: command.sku,
      reservationId: command.reservationId,
      quantity: command.quantity
    });
  }
}
~~~

Checkout **knows what it is asking for** and which Order status allows starting the flow in this simplified model. Inventory **knows how to guarantee the reservation**. Neither side needs to read or mutate the other's Map.

**StockReservationPort** is a valuable boundary when isolating networks, databases, SDKs, or independent modules. In a small program with one StockItem inside the same module, calling **stock.reserve(...)** directly can be clearer than creating an interface and adapter. **Do not build interfaces merely to increase class count or because "maybe there will be a second warehouse system later."**

### 8.1. Distinguishing required information from internal manipulation rights

Checkout is permitted to supply **sku**, **quantity**, and **reservationId**: those are essential inputs for the reservation intent. It must not send arbitrary **newReservedQty**, **newReservationMap**, or **inventoryVersionToOverwrite**, as those are Inventory's internal decisions.

An API like **setReservedQty(4)** looks simple yet forces callers to know state and update rules. **reserve(quantity, id)** expresses business semantics and can take responsibility for checking and rejecting.

### 8.2. Do not confuse a port with an atomicity guarantee

Interface **StockReservationPort** only describes a **contract**. If the adapter implements it via **load → check → save old record** without transactions/versioning, two processes can still reserve the last item simultaneously. Contracts must be backed by real synchronization at the data source, not merely by naming the method **reserve**.

### 8.3. Necessary collaboration can still create cross-system transactions

In **CheckoutUseCase**, checking Order status and reserving stock happen in two separate calls. If the Order is cancelled after reading its status yet before reserving stock, the snippet alone **does not guarantee** workflow consistency. Production systems need unit-of-work, order-state versioning, sagas, reservation expiration, or compensation as required. **Encapsulation** solves internal coupling; **transactions and distributed consistency** are an additional problem.

## 9. What Must Hold When Switching Inventory's Implementation

Suppose Inventory moves from an in-memory **Map** to a database:

| What Checkout can keep relying on | What Inventory is free to change |
| --- | --- |
| **reserve** command takes SKU, quantity, reservationId | Map, SQL tables, cache, locks, versions, indexes |
| Quantity must be a positive integer | Validation method and numeric representation |
| Insufficient stock creates no successful reservation | Contention strategy, transactions, queries |
| Same reservationId causes no extra effect for identical payload | Idempotency storage, constraints, TTL |
| Returned result conveys contracted statuses | Internal field names, per-warehouse stock layout |
| Meaningful, documented errors | How SDK/database errors map to domain errors |

A **genuine contract change** can still require Checkout edits. For example, when users must choose a warehouse or order across supply sources, **warehouseId** can become new business input. Then changing the API is legitimate, not proof that every collaboration between the two components was flawed.

## 10. Refactoring Techniques: Moving Decision Authority, Not Just Hiding Fields

Related techniques serve distinct goals:

| Technique | Use when | Watch out for |
| --- | --- | --- |
| **Encapsulate Field** | A critical field is mutated arbitrarily | Generic getters/setters may still allow breaking invariants |
| **Encapsulate Collection** | Callers directly mutate an owner's array/Map | Returning mutable references still leaks internals |
| **Move Method / Move Function** | Caller executes rules belonging to another object | Move only the rightfully owned decision, without pulling infrastructure |
| **Hide Delegate** | Caller navigates deeply through objects for a stable operation | Avoid creating forwarding facades with no meaning |
| **Introduce Interface/Port** | Need to isolate infrastructure, independent modules, or external contracts | Interfaces do not automatically create atomicity or ownership |
| **Extract Class** | A group of data/behavior has its own lifecycle and reason to change | Do not create a new Data Class holding only public fields |
| **Create Immutable Snapshot/DTO** | Consumers need to read multiple fields without mutating state | Snapshots can go stale; never use them to overwrite the source of truth |
| **Inline Class/Function** | A layer only forwards and holds no contract of its own | Keep adapters/security/public boundaries that are actually needed |

**Encapsulate Field** does not mean only changing **stock.reservedQty** to **stock.getReservedQty()** and **stock.setReservedQty()**. If an invariant requires checking quantity and updating reservations together, provide a **higher-level behavior** like **reserve()**.

### 10.1. Organizing the refactoring step by step

1. Locate all direct reads/writes to **reservedQty** and **reservations**.
2. Write characterization tests for successful reserve, out-of-stock, duplicate ID, and unchanged state on error.
3. Add **StockItem.reserve()** with a clear contract, adopting it at one caller first.
4. Migrate remaining callers to the new contract; ensure no direct Map writes remain.
5. Restrict access to internal state and remove unneeded getters/setters.
6. If multi-process, implement **reserveAtomic** properly at the repository/database and test concurrent transactions.
7. Remove old APIs only after auditing public consumers, versioning, and compatibility adapters.

Compile, test, and inspect diffs at each step. Do not change inventory policy, JSON field names, total formulas, and ORM mechanics simultaneously just because you are refactoring Inappropriate Intimacy.

## 11. Necessary Collaboration Across Responsibilities: Not Every Call Is Wrong

An **application service** typically performs duties that do not belong to any single entity:

~~~ts
interface OrderRepository {
  load(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface ShipmentAdapter {
  createLabel(orderId: string, destination: string): Promise<string>;
}

class ShipmentUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly shipping: ShipmentAdapter
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.load(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    const tracking = await this.shipping.createLabel(
      order.id,
      order.destinationCountry
    );
    order.recordShipment(tracking);
    await this.orders.save(order);
  }
}
~~~

Here **Order** is a **hypothetical domain type** having **id**, **destinationCountry**, and **recordShipment** contracts; it is not a complete definition meant to plug straight into the StockItem example. The use case knows Order must be saved and the carrier creates a label, yet it **does not directly edit Order.phase**, **Order.events**, or SDK caches.

This collaboration can be reasonable. However, the snippet illustrates **separation of responsibilities** only; **createLabel** may be an un-rollbackable side effect, and **save** may fail. Real products require idempotency strategies, distributed failure handling, transactions/outbox, or sagas—never assume this snippet is a complete shipping flow.

### 11.1. Do not move the whole use case into an entity

Moving **ShipmentUseCase.execute()** into Order to "reduce dependencies between two classes" forces Order to import repositories, network adapters, and retry logic. Lines in the use case shrink while **domain coupling to infrastructure grows**. Keep **state-transition rules** in Order and **multi-component orchestration** in the application layer.

### 11.2. Do not hide data just to ban all getters

The use case may need **order.id** and **order.destinationCountry** to call the adapter. Those can be **intentional, stable, read-only data contracts**. You do not need to invent **order.shippingDetails().address().country()** or high-level methods for every read. Hiding things so aggressively that callers need extra navigation steps can make designs harder to understand.

## 12. Law of Demeter and "Tell, Don't Ask": Guidelines, Not Bans

Two principles often used to think about Inappropriate Intimacy:

**Law of Demeter** encourages an object to talk to its immediate collaborators rather than walking deep inside a collaborator's internal structures. **Tell, Don't Ask** encourages asking an object to perform a behavior within its responsibility instead of pulling its data out to decide for it.

### 12.1. Proper usage

Instead of:

~~~ts
// Caller takes responsibility for Inventory details.
const enough =
  stock.onHandQty - stock.reservedQty >= requestedQty;
~~~

consider:

~~~ts
// Caller requests a semantic action.
const result = item.reserve("RES-12", requestedQty);
~~~

**item** here is an instance of **StockItem** from the earlier example. What matters most is not the dot count, but **who holds reservation authority and who enforces invariants**.

### 12.2. When "Ask" is the right thing

A reporting page asking for **order.status** or fetching **OrderSummaryDto** is completely normal. Users need to see information; not every query should be contorted into a "do something" command. In CQRS or read-model approaches, **query data** is intentionally designed for public reading and display.

### 12.3. When excessive "Tell" goes wrong

Do not move all tax calculation, authorization, and label generation into Order just so callers can write **order.processEverything()**. When behavior spans multiple objects or external systems, a **policy/application service** is often the right place.

## 13. Long Call Chains and Data Boundaries

A chain:

~~~ts
const postalCode = order
  .shipping
  .address
  .postalCode;
~~~

can be a smell if **order.shipping.address** is a volatile internal structure depended on by dozens of places. Yet if **order** here is a **public JSON DTO** with a versioned schema, those fields are the contract and accessing them inside mapping code is completely valid.

### 13.1. Distinguishing DTO usage

| Case | Assessment |
| --- | --- |
| UI reads **responseDto.shipping.address.postalCode** per schema | Collaborating over a data contract |
| Domain service walks an ORM lazy proxy and mutates **customer.profile.contacts[0]** | Suspect structural/aliasing coupling |
| Mapper converts **Order** to response DTO | Needs to read info; mapper intentionally knows both shapes |
| Checkout filters **inventory.reservations.values()** itself to check stock | Suspect taking internal detail as decision source |
| Report reads a query-optimized projection | Usually reasonable if not used to overwrite source of truth |

**A DTO with public fields is not automatically a Data Class smell.** It is designed for data transfer, whereas an entity needing to guard invariants may demand tighter access control.

### 13.2. Encapsulate Collection must avoid leaking aliases

~~~ts
// Bad example: returns internal Map to caller.
class LeakyRegistry {
  private readonly entries = new Map<string, number>();

  getEntries(): Map<string, number> {
    return this.entries;
  }
}

const registry = new LeakyRegistry();
registry.getEntries().set("external", 99);
~~~

**private** on the field does not help if the method returns **the exact mutable reference**. Callers can mutate the Map without going through the owner's API. You can return a **snapshot** or offer meaningful query methods. Still, **snapshots** incur copy costs and can go stale; for large datasets or frequent updates, design the API for actual usage rather than copying blindly.

## 14. Inheritance, Protected State, and Extension Point Design

Inappropriate Intimacy does not happen only between standalone objects. It also arises when a subclass depends too deeply on its superclass's internals:

~~~ts
class BaseReportWriter {
  protected buffer: string[] = [];
  protected cursor = 0;

  protected appendRaw(text: string): void {
    this.buffer.push(text);
    this.cursor += text.length;
  }
}

class CsvReportWriter extends BaseReportWriter {
  writeCell(text: string): void {
    this.buffer.push(text); // Skips updating cursor.
  }
}
~~~

The subclass has access to **protected buffer** and can break the invariant **cursor matches written data**. If the superclass changes buffer representation, subclasses break as well.

One option is **limiting extension points to contracted methods**, such as subclasses calling **appendRaw** instead of touching the buffer; or preferring composition when the subclass is not truly an "is-a" subtype. Still, if a framework intentionally publishes documented, stable protected hooks, using them is **not automatically wrong**.

### 14.1. When does composition fit better than inheritance?

- The subclass needs only **one capability** of the superclass, not its entire lifecycle.
- Subclasses must override several empty methods or read/mutate protected fields to work.
- Changing the superclass's implementation frequently breaks subclasses.
- It can be replaced by a collaborator with a clear contract: **Writer**, **Renderer**, **Formatter**.

Do not convert every inheritance tree to composition just upon seeing `protected`: check frameworks, extension contracts, and tests of existing subclasses.

## 15. Infrastructure Details Leaking Through Interfaces

An interface can exist yet still **force callers to know the implementation**:

~~~ts
// Hypothetical type tightly coupled to a specific driver.
type DriverDocument = {
  id: string;
  rawDbState: unknown;
  internalVersion: number;
};

interface OrderStorageTooSpecific {
  findRaw(id: string): Promise<DriverDocument | null>;
  updateRaw(document: DriverDocument): Promise<void>;
}
~~~

If the use case only needs to **load Order and persist changes per contract**, pushing **rawDbState** and driver document shapes across the boundary creates infrastructure coupling. An **OrderRepository** can provide valid entities/snapshots and contract-documented conflict detection on save.

### 15.1. Not every exposed technical type is wrong

Inside the **infrastructure layer**, having a repository adapter work with SQL rows and transaction sessions makes total sense. Do not try to hide SQL from the storage module itself. What matters is **which components need to know** those details and **whose reason to change** propagates.

### 15.2. Contracts must describe errors and consistency boundaries

A **reserve()** interface needs more than a method name. The contract must state:

- When **reserved**, **out_of_stock**, or a conflict error is returned.
- How duplicate reservationIds with differing payloads are handled.
- Which cases are input errors, infrastructure errors, or retryable conflicts.
- What atomicity scope is guaranteed: single SKU, multi-SKU, or one transaction?
- Stale-read possibilities, retries, and already-triggered side effects.

If the contract is vague, callers still have to know the **concrete implementation** to guess behavior, no matter how "clean" the interface looks.

## 16. Controlling Concurrency: Encapsulation Is Not Enough

**StockItem.reserve()** in Section 7 runs synchronously inside one instance, so statements cannot interleave on a single event loop. Yet real systems often run multiple HTTP workers or processes, each loading **a copy of StockItem** from the same database record.

Both copies can validate independently and then overwrite based on stale data. That causes **lost updates / oversells**. Proper domain boundaries must be backed by proper consistent-write boundaries.

### 16.1. Conditional update for a single SKU

~~~sql
-- PostgreSQL-style SQL example; adapter must check updated row count.
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING version, available_qty;
~~~

Conditional decrement avoids unchecked **load → check → save stale snapshot**. Yet if a reservation record must also be inserted, both operations need a **transaction**.

### 16.2. Recording reservations and idempotency at the right boundary

A real solution typically needs a **unique constraint** on reservationId within the proper scope plus a **transaction** to:

1. Detect an already-processed command or claim a new ID.
2. Check/decrement inventory under current conditions.
3. Record the reservation and result.
4. Commit or rollback all changes that must be atomic.

Checking a Map in application memory without a database constraint lets two processes handle the same requestId concurrently. Reserving multiple SKUs for one order requires defining transactions and whole-order rollback policies. If events must emit after commit, consider an **outbox** and idempotent consumers.

**Important conclusion:** moving logic to the owner solves **scattered responsibilities**; database transactions, optimistic concurrency, and idempotency solve **correctness of concurrent writes**. The two sets of measures complement rather than replace each other.

## 17. Testing Contract Boundaries Without Locking Implementation Details

### 17.1. Tests at the StockItem level

Unit tests in Section 7 verify:

- Valid reservations succeed once.
- Out-of-stock leaves quantities unchanged.
- Duplicate ID with same payload does not double the effect.
- Duplicate ID with different payload is rejected.
- Snapshots expose readable facts without leaking the internal Map.

These tests remain valuable when refactoring StockItem's internal structure, as long as contracts and assumptions hold.

### 17.2. A fake to verify Checkout invokes the right contract

~~~ts
class RecordingInventory implements StockReservationPort {
  received?: ReserveStockCommand;

  async reserve(command: ReserveStockCommand): Promise<ReserveResult> {
    this.received = command;
    return {
      status: "reserved",
      reservationId: command.reservationId,
      availableQty: 2
    };
  }
}

const inventory = new RecordingInventory();
const orders: OrderReader = {
  async findStatus(id: string) {
    return id === "ORD-1" ? "draft" as const : null;
  }
};

const useCase = new CheckoutUseCase(orders, inventory);
const result = await useCase.reserveLine({
  orderId: "ORD-1",
  sku: "SKU-A",
  reservationId: "RES-1",
  quantity: 1
});

assert.equal(result.status, "reserved");
assert.deepEqual(inventory.received, {
  sku: "SKU-A",
  reservationId: "RES-1",
  quantity: 1
});
~~~

This test verifies Checkout **forwards the right intent to Inventory**; it makes no assumptions about whether Inventory uses a Map or SQL. It is not an integration test for concurrency or transactions.

### 17.3. Integration and contract tests with real adapters

| Scenario | Evidence to gather |
| --- | --- |
| Two different reservationIds compete for the last unit | Only one request succeeds |
| A requestId retries after timeout | Stock is not decremented and reservation is not created twice |
| Two different payloads reuse one ID | Rejected or handled per defined contract |
| Failure inserting reservation after decrementing stock | No partial state saved |
| Switching Inventory from Map to SQL | Checkout does not need to know storage schema |
| Schema/API version update | External consumers migrate per compatibility plan |
| Adapter loses connection mid-flow | Retry/reconciliation causes no unintended effects |

Do not write tests like **"Inventory must have a Map with three keys"** if the Map is not part of the contract. Such tests lock onto implementation details and flag valid storage changes as failures.

### 17.4. Characterization tests when legacy systems have bad behavior

If old code double-adds stock for the same reservationId, you can capture it with a test to **demonstrate root cause**. Yet do not keep the wrong result as a long-term business expectation. Once idempotency is confirmed, write target tests for **single-execution effect** and distinguish business behavior changes from structural refactorings during review.

## 18. Weighing Costs and Choosing Where to Keep Boundaries

Reducing internal coupling brings benefits, yet carries costs too:

| Option | Benefit | Considerations |
| --- | --- | --- |
| Business method like **reserve()** | Fewer state write paths, easier invariant protection | Contract must be clear and enforced atomically in scope |
| Returning read-only snapshot | Consumers observe without mutating state | Copying/serialization cost, snapshot can go stale |
| Using interface/port | Isolates modules, adapters, or independent services | Can add middle layers if there is only one simple dependency |
| Mapper between domain and DTO | Prevents schema leakage, controls public fields | Cost of maintaining mappings and versioning |
| Larger aggregate | Can guard related invariants together | Avoid creating a Large Class with multiple reasons to change |
| Moving method to owner | Increases rule cohesion | Avoid pulling I/O/presentation into domain |
| Keeping direct collaboration | Fewer layers, easy to trace flow | Must use stable contracts without mutating external state |

### 18.1. Metrics are only signals

- **Number of B's fields/collections A reads or writes:** does A tend to know too many details?
- **Places updating the same invariant:** risk of callers missing a step?
- **Files edited when B swaps implementation while keeping API:** does internal coupling spread?
- **Fan-out/CBO/coupling:** do dependencies grow from responsibilities or leaked implementation?
- **Tests relying on private data or Map/Array structures:** do tests lock implementation?
- **Review time, regression bugs, inconsistent-state incidents:** are benefits real?

There is no threshold like "over three dots is a smell" or "two classes knowing each other is bad coupling." Use **a realistic change scenario and contract tests** to evaluate.

## 19. Relation to the Five Core Code Smells

| Code smell | Relation to Inappropriate Intimacy | Verify before fixing |
| --- | --- | --- |
| **Long Method** | A long use case manually drives every internal update step of another component | Are there steps that are genuinely Inventory/Order behaviors to Move? |
| **Large Class** | A shared "manager" knows and edits state of many entities, or too many duties moved onto one entity | Which rules share the same reason to change? |
| **Duplicate Code** | Multiple consumers calculate **available = onHand - reserved** and manipulate reservations | Is this the same invariant needing one owning source? |
| **Feature Envy** | A method in A deeply uses B's data to decide what B owns | Should we Move Method, or is it an application/policy with its own duty? |
| **Shotgun Surgery** | Switching B from Map to SQL forces edits across many callers | Can we preserve contracts and hide B's representation? |

**Inappropriate Intimacy** also connects to **Data Class**, **Message Chains**, **Middle Man**, and **Speculative Generality**. Yet the cure is not automatically adding facades or interfaces: they can make flows harder to follow if they carry no real responsibility or contract.

### 19.1. Differences between Feature Envy and Inappropriate Intimacy

**Feature Envy** typically emphasizes **a method caring more about another object's data than its own**. **Inappropriate Intimacy** emphasizes **how deeply knowledge and coupling cross a boundary**, including fields, state, procedures, and implementations. Both smells can appear together, yet are not always identical. A valid mapper may read many fields without misplacing responsibility; a subclass relying on a protected buffer can be overly intimate even when touching just one field.

## 20. Common Mistakes When Fixing Dependence on Internal Details

**"Two classes calling each other often means bad design."** Not necessarily. Components collaborating over stable APIs can be completely sound. Inspect dependency content and reasons to change.

**"Just hide fields with getters/setters."** Insufficient if callers can still mutate state to break invariants. A semantic command like **reserve()** beats a setter sequence in the Inventory example.

**"Having an interface means decoupled from implementation."** False if the interface returns ORM entities, internal Maps, or SDK error types forcing callers to know concrete shapes. Meaningful contracts are what count.

**"Law of Demeter bans all dot chains."** Incorrect. Accessing fields on a versioned public DTO can be valid; the issue is **walking volatile internal structure** to make decisions yourself.

**"Tell, Don't Ask means entities must do everything."** No. Application services, adapters, and policies retain their own responsibilities; the domain should not know HTTP, SQL, or templates just because a method uses lots of data.

**"Readonly guarantees no caller mutates state."** Not always. **Readonly** in TypeScript is primarily a compile-time constraint; it does not stop mutable aliases from leaking or runtime JavaScript writes. **Object.freeze** is also shallow for nested objects.

**"Encapsulation eliminates race conditions."** Not automatically. Two instances can still read stale snapshots and overwrite each other in the database; you need proper transactions/versioning/idempotency.

**"Removing intermediate layers always reduces coupling."** Not necessarily. Deleting an infrastructure adapter so the application calls an SDK directly increases coupling even as file count drops.

**"Create UniversalService so classes don't know each other."** Can blur responsibilities further. Prefer clear contracts among real owners over speculative generalization.

## 21. Exercises and Analysis Hints

### Exercise 1. Distinguishing collaboration from internal manipulation

One **CheckoutUseCase** calls **inventory.reserve(sku, qty, id)**; another version reads **inventory.reservedQty**, modifies **reservations**, and calls **save()**.

**Hint:** The first collaborates through an owned behavior. The second knows Inventory's structure and enforces its invariants, prone to breaking when representation or rules change. Test duplicate commands, out-of-stock, and transactions.

### Exercise 2. Is a getter chain a smell?

~~~ts
const customerCity = responseDto
  .customer
  .contact
  .address
  .city;
~~~

**Hint:** If **responseDto** is a valid public schema and this is UI rendering, the chain can be normal. If a domain service uses that same chain to make decisions off internal models, check for a stable contract or a more meaningful query. Do not judge by dot count.

### Exercise 3. Getter hides a calculation but not the operation

Inventory provides **getAvailableQty()**; Checkout calls the getter, checks stock, and calls **setReservedQty(getReservedQty() + qty)**.

**Hint:** Reservation still follows **read-check-write** in the caller and can race; the getter does not guard invariants. Move reservation behavior into a contracted operation and enforce atomicity at the storage source.

### Exercise 4. A small adapter with few lines

**EmailProviderAdapter** simply takes an email request, converts it to an SDK payload, and maps errors; someone wants to delete it so the use case calls the SDK directly.

**Hint:** The adapter isolates infrastructure and translates contracts; few lines does not make it a "useless middleman." Removing it increases use-case coupling to the provider and SDK error shapes.

### Exercise 5. Subclass mutates protected state

**BaseReportWriter** manages a buffer and cursor. A subclass edits the buffer while forgetting the cursor, corrupting output.

**Hint:** The subclass depends on parent internals. Consider encapsulating representation, publishing contracted hooks like **appendRaw**, or using composition if inheritance does not fit. Check framework extension requirements before changing.

### Exercise 6. Snapshot for reporting

A report needs **onHandQty**, **reservedQty**, and **availableQty** as of report generation time. The team wants to ban all data-reading methods to "avoid data coupling."

**Hint:** Reporting has a valid data need; provide an immutable **StockSnapshot DTO** under contract. Do not force reports to invoke side-effecting methods just to avoid getters. Clarify acceptable snapshot staleness and never use it for reservation decisions.

### Exercise 7. Transaction at the wrong layer

Checkout moves reservation logic into **StockItem.reserve()**, yet each request loads StockItem from SQL, mutates in memory, and saves the whole row without version checks.

**Hint:** Ownership improved, yet database concurrency remains unguarded. Add conditional updates, optimistic locking, or properly scoped transactions, and test two concurrent requests for the same SKU.

### Exercise 8. Two different rules using the same data

**ShippingPolicy** needs the delivery address, while **TaxPolicy** needs country and item category. Should both methods move onto Order just because they read many Order fields?

**Hint:** Not automatically. Both policies have different reasons to change and may belong to separate components. Order should expose appropriate facts or value objects; application orchestrates, keeping entities independent of tax laws and carrier adapters.

### Exercise 9. Refactoring breaks a public API

An external module calls **stock.getReservations()** for reporting. The team switches to **reserve()** and deletes the getter immediately, breaking compilation for the consumer.

**Hint:** Audit contracts and separate **report reading** from **reservation mutation**. Add a **read-only projection API** or compatibility adapter, migrate consumers per plan, and remove the mutable getter afterward. Never silently break active public methods or schemas.

## 22. Checklist for Reviewing a Collaboration Relationship

Before changing design, check:

1. **What does A need to ask B to do?** Can it be stated as a meaningful behavior?
2. **What does A know about B?** Contracted data, or Maps, caches, protected state, and internal algorithms?
3. **Who guards B's invariants?** Can any update path bypass them?
4. **If B swaps storage while keeping the same behavior**, must A change?
5. **Which layer does this dependency belong to?** Domain, application, presentation, or adapter?
6. **Is reading data genuinely valid?** Should a versioned DTO/snapshot be returned?
7. **Is there a real contract?** How are every outcome/error, concurrency, and retries defined?
8. **Does refactoring create empty layers or speculative interfaces?**
9. **Do public consumers, serializers, ORMs, and DI configs** need a compatibility path?
10. **Which tests protect outputs, errors, side effects, post-error state, and write conflicts?**

If most answers show callers are **executing another object's steps themselves**, consider moving behavior and encapsulating structure. If callers are only **requesting a capability or reading contracted published data**, it may be necessary collaboration rather than a smell.

## 23. Summary

**Inappropriate Intimacy is not two components knowing and calling each other; it is one component knowing too much about how the other stores, controls, and updates state.** The critical distinction is **dependence on meaningful contracts** versus **dependence on internal representation and procedures**.

The Checkout and Inventory example shows: **"reserve two items"** is a valid collaboration request; **directly mutating the reservation Map and reservedQty** usurps Inventory's decision authority, risks breaking invariants, and cascades changes. Solutions may include **Move Method, Encapsulate Field/Collection, a reserve() contract, adapters/ports, or read-only snapshots**, yet every choice must have clear ownership and test verification.

Do not hide all data, put interfaces on every class, or shove entire application flows into entities. **Good design preserves necessary collaboration, limits how much components know about each other's internals, guards invariants on the right owner, and allows implementation changes without cascading edits.**
