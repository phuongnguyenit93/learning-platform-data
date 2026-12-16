# Moving Rules and Behavior to the Data Owner When Appropriate

> **Chapter:** Data Class  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to verify risks around responsibility and maintainability; choose refactorings based on context, tests, and metrics rather than mechanical edits.

A class with a few properties plus getters and setters is not necessarily a design flaw. At an API, database, or message queue boundary, a passive data type (*DTO*, record, schema) is often the right choice. However, if an object holds business data **with rules and invariants**, while other classes continually read, compute from, and mutate its fields, the code may exhibit the **Data Class** smell: data sits in one place, while related knowledge and behavior are scattered across many places.

For instance, an object stores `onHand` and `reserved`, while three different services each calculate `onHand - reserved` and directly increment or decrement `reserved`. When the inventory reservation rule changes, the team must update multiple services; any caller can also update quantities incorrectly. One option is to move `reserve`, `release`, and the `availableQuantity` calculation to the owner of that pair of fields. Yet you **should not** move database queries, event publishing, system-wide policies, and transactions into the new class simply because they touch that data.

This lesson focuses on **placing responsibilities near the data when appropriate**, choosing **Move Method, Encapsulate Field, Extract Class, or Value Object** to the right degree, and preserving behavior through tests.

After this lesson, you will be able to:

- Identify a Data Class via **caller behavior**, degree of state exposure, and invariants guarded elsewhere.
- Distinguish a **behavior-lacking domain object** from a **DTO/ORM record/serialization model** intentionally holding only data.
- Determine whether a rule belongs to the data itself, an **aggregate**, a **cross-object policy**, or an orchestration service.
- Move methods alongside related data without introducing circular dependencies or exposing mutable state.
- Preserve the `load → validate → mutate → save` sequence and error handling in a behavior-preserving refactoring.
- Verify using characterization tests, invariant tests, integration tests, and signals of coupling/Shotgun Surgery.

## 1. Data Class: A Signal to Investigate, Not a Conclusion

A **Data Class** in the context of code smells is usually a class that has almost solely data, getters/setters, or trivial methods, while the logic **that actually decides how data is used or modified** lives in other classes.

Example:

```ts
class DiscountState {
  constructor(
    public subtotalCents: number,
    public discountCents: number
  ) {}
}

// The rule does not live with the data owner.
function calculateAmountDue(state: DiscountState): number {
  return state.subtotalCents - state.discountCents;
}
```

This is only a **Data Class candidate**. If `DiscountState` is a DTO passed over an API, having no methods is normal. If it is a mutable domain object responsible for maintaining the invariant “discount does not exceed subtotal,” this design carries risk because external code can assign `discountCents` greater than `subtotalCents`.

### Accompanying Symptoms

| Observation | Hypothesis | Needs verification |
| --- | --- | --- |
| Public domain properties, many callers write directly | No place protecting invariants | Can invalid states be created? |
| Class has dozens of unconstrained getters/setters | Data is manipulated remotely | Are callers executing a domain rule through getter/setter chains? |
| Service uses many fields of a single object for calculation | **Feature Envy** | Does the behavior truly belong to that object or another domain policy? |
| Multiple classes contain `if (reserved > onHand)` | **Duplicate Code** | Is this the same invariant with identical edge cases? |
| Changing a quantity rule requires editing multiple services | **Shotgun Surgery** | Because the rule is scattered, or because multiple consumers have different contracts? |
| Class `OrderData` holds pricing, inventory, email, shipping | Possibly related to **Large Class** | Do multiple data groups have independent reasons to change? |
| Service method is long due to computing and mutating fields | Possibly related to **Long Method** | Is there a cohesive business block that can be named and moved to its rightful owner? |

**Do not judge by method count.** A Value Object with a single critical check can still be a solid model; a data-only DTO is good design if it is not tasked with holding domain rules.

## 2. What Does “Where the Data Is Owned” Mean?

The data owner **is not simply whichever file declares an interface**. We must distinguish:

- **State owner:** which component has authority to create, update, and protect data within the business lifecycle?
- **Invariant owner:** which conditions must always hold true whenever state is valid?
- **Policy owner:** who decides the rules, and do those rules vary by object, product, or organization?
- **Communication boundary:** which API/DTO/event merely transfers data from one system to another?
- **Transaction owner:** who guarantees that a sequence of changes across multiple objects/devices produces a consistent outcome?

**Bringing behavior closer to data** usually makes sense for behaviors that **need access to internal fields, guard invariants, and change together with the object's lifecycle**. Conversely, handling payment gateways, market-based pricing decisions, or coordinating multiple aggregates can belong in application services, domain services, or policies.

### Categorizing by Responsibility

| Behavior | Where should it usually live? | Why |
| --- | --- | --- |
| `availableQuantity()` computed from `onHand` and `reserved` | Object owning inventory state | Formula is directly bound to the data |
| `reserve(quantity)` reduces available, increases reserved | Object/aggregate owning inventory | Guards quantity invariants |
| `release(quantity)` reduces reserved for a valid reason | Object/aggregate owning inventory | Guards non-negative bounds |
| `loadStock(sku)`, `saveStock(record)` | Repository/adapter | I/O and storage operations |
| Choosing which warehouse fulfills an order | Appropriate domain/application service or policy | Needs multi-warehouse data and allocation policies |
| Coordinating persistence, transaction locks, event emission | Application service/aggregate + appropriate transaction/outbox | Involves ordering and consistency across multiple components |
| Serializing to JSON or ORM row | Mapper/adapter | Technical boundary contract, not a domain update rule |

This table is a reasoning guide, not a mandatory rule for every framework. **Actual aggregate scope and invariants** determine the final design.

## 3. Case Study: Inventory State as Data Only

Assume a system manages quantities for a single SKU in a single warehouse. In this **simplified example**, `onHand` and `reserved` are non-negative safe integers with `reserved ≤ onHand`. Available quantity is `onHand - reserved`. Each reserve/release request must have a positive integer quantity.

**Important assumptions:** the repository returns valid records; the example does not address multiple warehouses, race conditions, intentional negative stock, physical shipping orders, idempotency, or distributed transactions. Those concerns require separate contracts and designs.

### 3.1. Before Refactoring: Mutable DTO and Service Manipulating Every Field

```ts
type StockRecord = {
  sku: string;
  onHand: number;
  reserved: number;
};

interface StockRepository {
  load(sku: string): Promise<StockRecord>;
  save(record: StockRecord): Promise<void>;
}

class InventoryService {
  constructor(private readonly repo: StockRepository) {}

  async reserve(sku: string, quantity: number): Promise<void> {
    const record = await this.repo.load(sku);

    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (record.onHand - record.reserved < quantity) {
      throw new Error("Insufficient stock");
    }

    record.reserved += quantity;
    await this.repo.save(record);
  }

  async release(sku: string, quantity: number): Promise<void> {
    const record = await this.repo.load(sku);

    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (record.reserved < quantity) {
      throw new Error("Insufficient reservation");
    }

    record.reserved -= quantity;
    await this.repo.save(record);
  }
}
```

Here `StockRecord` may be a **valid DTO for the repository**. The design smell lies in **`InventoryService` having to understand and directly update domain fields**, and very likely other services do the same.

For example, another view computes it independently:

```ts
function showAvailableQuantity(record: StockRecord): number {
  return record.onHand - record.reserved;
}
```

If another controller assigns `record.reserved = ...` or a new requirement adds “never release more than reserved,” the rule ends up scattered in different places. **A Data Class is not cured by mechanically adding getters/setters**; we need to examine *who is allowed to mutate and who owns the calculation*.

### 3.2. Behavioral Contract Before Moving

| Scenario | Per the pre-split example code |
| --- | --- |
| Valid reserve | `load`, validate quantity and availability, increase `reserved`, `save` |
| Valid release | `load`, validate quantity and reserved amount, decrease `reserved`, `save` |
| Quantity ≤ 0, fractional, or unsafe | After `load`, throw `Invalid quantity`; do not `save` |
| Reserve exceeds available | Throw `Insufficient stock`; do not `save` |
| Release exceeds reserved | Throw `Insufficient reservation`; do not `save` |
| Repository `load` fails | Promise rejects from repository; no mutation or save |
| Repository `save` fails | Promise rejects from repository; inspect real persistence semantics |
| Valid returned record | Assumes `0 ≤ reserved ≤ onHand` and safe integers |

**Ordering is also part of the existing contract**: the code calls `repo.load()` before validating `quantity`. Moving validation earlier may be cleaner in design, yet **changes I/O count or observable errors** when `load` also fails. If the goal is behavior-preserving Move Method, do not casually change that order.

### 3.3. What Should Actually Move?

Data belonging to one state cluster:

- `onHand`: current on-hand count per the example's semantics.
- `reserved`: reserved count.
- `sku`: inventory position identifier.

Corresponding intrinsic behaviors:

- `availableQuantity()`.
- `reserve(quantity)` and the non-exceeding availability guard.
- `release(quantity)` and the guard against releasing more than reserved.
- Validating that the delta quantity is a positive integer.

Operations **not moved** into the state object:

- `repo.load()` and `repo.save()`.
- Database locking/optimistic concurrency, retries, event emission, message handling.
- Warehouse selection, order prioritization, cross-aggregate fulfillment policies.
- Deciding whether a release is allowed for business reasons requiring orders/holds in another system.

The key point is **moving rules to the data owner, not moving the entire world into that class**.

## 4. After Refactoring: An Object with State and Related Behavior

In the refactored version, `StockRecord` remains the DTO passing through the repository. We introduce `StockPosition` as the domain object responsible for state and internal invariants. This is a **replacement implementation** for the business handling in the prior example.

```ts
class StockPosition {
  private constructor(
    readonly sku: string,
    private readonly onHand: number,
    private reserved: number
  ) {}

  // Assumes repository already provides a valid record per contract.
  static restore(record: Readonly<StockRecord>): StockPosition {
    return new StockPosition(
      record.sku,
      record.onHand,
      record.reserved
    );
  }

  availableQuantity(): number {
    return this.onHand - this.reserved;
  }

  reserve(quantity: number): void {
    this.ensurePositiveQuantity(quantity);
    if (this.availableQuantity() < quantity) {
      throw new Error("Insufficient stock");
    }
    this.reserved += quantity;
  }

  release(quantity: number): void {
    this.ensurePositiveQuantity(quantity);
    if (this.reserved < quantity) {
      throw new Error("Insufficient reservation");
    }
    this.reserved -= quantity;
  }

  snapshot(): StockRecord {
    return {
      sku: this.sku,
      onHand: this.onHand,
      reserved: this.reserved
    };
  }

  private ensurePositiveQuantity(quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }
  }
}
```

Then `InventoryService` only **orchestrates I/O** and invokes domain behavior:

```ts
// Replacement InventoryService for the previous version.
class InventoryService {
  constructor(private readonly repo: StockRepository) {}

  async reserve(sku: string, quantity: number): Promise<void> {
    const position = StockPosition.restore(await this.repo.load(sku));
    position.reserve(quantity);
    await this.repo.save(position.snapshot());
  }

  async release(sku: string, quantity: number): Promise<void> {
    const position = StockPosition.restore(await this.repo.load(sku));
    position.release(quantity);
    await this.repo.save(position.snapshot());
  }
}
```

A view needing available quantity can use the same rule when converting from the DTO:

```ts
function showAvailableQuantity(record: StockRecord): number {
  return StockPosition.restore(record).availableQuantity();
}
```

**This does not mean every view must instantiate domain objects.** For large-scale read-only queries (CQRS/read models), data projections can use a verified calculation with a clear contract. The decision rests on rule consistency and system cost, not “every field read must call a method.”

### Intentional Differences

1. `StockPosition` owns `onHand` and `reserved` inside the domain object version, without returning mutable references for callers to modify directly.
2. `reserve` and `release` guard state-mutation boundaries themselves; calling code no longer has to remember formulas or conditions.
3. `snapshot()` returns a **new object**, so callers mutating the DTO do not automatically mutate `StockPosition` in this all-primitive example.
4. `InventoryService` keeps the same API signature and `load → validate/update → save` sequence.
5. Errors and boundary conditions for calls on **valid records** remain as before.
6. The rule “reserved quantity does not exceed on-hand quantity” has **a single owner**, preventing Duplicate Code and Shotgun Surgery.

### Note on Runtime Boundaries

In TypeScript, `private` and `readonly` are primarily **compile-time constraints**; they cannot be treated as security mechanisms or validation for untrusted JavaScript data. If the application needs runtime privacy, consider `#private` fields and proper factories/validation.

The example `restore()` assumes the repository returns valid records. **Do not treat it as a validator for external data.** If a legacy database contains invalid records, adding validation to `restore()` is a reasonable design decision that **can change behavior**: document the contract, tests, and malformed-data handling policy explicitly. Moreover, safe-integer inputs do not guarantee every addition/subtraction stays safe with very large quantities; real systems need bounds and appropriate numeric types.

### Before/After Responsibility Diagram

```mermaid
flowchart LR
    subgraph OLD["Before: data and rules separated"]
      D["StockRecord: onHand, reserved"]
      S["InventoryService: checks, computes, updates"]
      V["View: computes available directly"]
      S --> D
      V --> D
    end
    subgraph NEW["After: rules close to owner"]
      R["StockRecord: storage DTO"]
      I["InventoryService: load/save"]
      P["StockPosition: reserve, release, available"]
      I --> P
      I --> R
      P --> R
    end
```

The diagram only reflects illustrative responsibilities; transactions, concurrency, and real storage systems must be designed around the business scope.

## 5. Which Behaviors Should Not Move into a Data Class?

### 5.1. Boundary DTOs Need Not “Become Domain Entities”

An object used only to transfer data to an HTTP API, message queue, cache, or database should usually **stay simple**:

```ts
type CreateOrderRequest = {
  customerId: string;
  lineItems: Array<{ sku: string; quantity: number }>;
  promoCode?: string;
};
```

It can be validated at the **boundary/application service**, then converted into an appropriate domain value/entity. Forcing a DTO to carry `chargePayment()` or `saveToDatabase()` mixes data-transfer contracts with business/infrastructure responsibilities.

### 5.2. Policies Depending on External Data

Suppose only warehouses with stock can reserve, alongside a policy: “VIP customers are prioritized for warehouse A; hazardous goods cannot ship through region B.” Such decisions require **customer, region, shipping rules, and configuration**; do not stuff them into `StockPosition` just because they ultimately affect `reserved`.

Better suited: an application/domain service or policy **chooses the action**, then calls `position.reserve(quantity)` to enforce the local quantity invariant.

### 5.3. Invariants Belonging to Other Aggregates or Cross-Aggregate Rules

If each reservation must carry a `reservationId` with its own lifecycle, a simple `release(quantity)` may not suffice: you may need to verify the **specific reservation**, refund authorization, or order status. Do not push the entire policy onto stock just because stock holds quantity fields. You may need to adjust the model into `Reservation` + `InventoryAggregate` or an appropriate transaction based on real context.

### 5.4. Designs Using Pure Functions or Immutable Data

In functional-style design (*functional programming*), using immutable records and pure functions is completely valid:

```ts
type StockState = Readonly<{
  sku: string;
  onHand: number;
  reserved: number;
}>;

function reserveStock(
  state: StockState,
  quantity: number
): StockState {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  if (state.onHand - state.reserved < quantity) {
    throw new Error("Insufficient stock");
  }
  return { ...state, reserved: state.reserved + quantity };
}
```

This **is not necessarily** a Data Class smell: state is passive data **by intent**, while invariants live in centralized pure functions and every caller uses the same immutable API. What matters is **clear responsibility, a single source of truth for rules, and preventing callers from accidentally breaking contracts**, not whether objects have methods.

### 5.5. ORMs, Serializers, and Code Generation

A framework may require objects with only fields, decorators, empty constructors, or proxies. Sometimes domain behavior lives in a separate domain model while the ORM entity is purely technical mapping. Putting business logic directly into an ORM class can couple tests to lazy loading or opaque transactions. Separating domain models from persistence models using explicit mappers is a valid choice when benefits outweigh costs.

## 6. Move a Method or Create a New Object?

**Move Method** helps when a function uses another object's data more than its own class's data and moving improves responsibility alignment. **Extract Class** helps when a group of data/behavior forms a distinct named responsibility. **Encapsulate Field** helps when read/write access needs control first.

| Situation | Candidate technique | Conditions that should hold |
| --- | --- | --- |
| Services compute `available = onHand - reserved` everywhere | Move Method / shared Extract Function | Truly a shared formula without changing semantics |
| Multiple services increment/decrement `reserved` | Encapsulate Field + Move Method | New owner enforces invariant, callers cannot bypass |
| A large class mixes cart, payment, and notifications | Extract Class | Data/behavior cluster changes for independent reasons |
| Two fields `amountMinorUnits` and `currency` share one rule | Value Object `Money` | Unifies units, arithmetic, and boundaries |
| A function uses data from 3 aggregates and external policies | Suitable Domain/Application Service | No single object owns the entire decision |
| API DTO only carries values | Keep DTO + mapper/validator | It does not own domain lifecycle |
| Pure function returns immutable record sharing a rule source | Can remain functional-style | Protects invariants at data creation/transformation APIs |

**Do not apply patterns based on getter count.** A short function reading multiple fields of an object does not automatically warrant Move Method, especially if it is a **reporting/read model** or a high-level policy.

## 7. Tests Protecting Behavior When Moving Data and Methods

Before modifying, record the contract on **valid records** and error paths. After refactoring, test both the **domain portion** and **service boundaries**. Examples use **Vitest**; the classes from earlier sections are assumed to be properly imported in a real project.

### 7.1. Testing Invariants Inside `StockPosition`

```ts
import { describe, expect, it } from "vitest";

describe("StockPosition domain behavior", () => {
  it("calculates availability, reserves, and releases accurately", () => {
    const stock = StockPosition.restore({
      sku: "SKU-1",
      onHand: 10,
      reserved: 3
    });

    expect(stock.availableQuantity()).toBe(7);
    stock.reserve(4);
    expect(stock.availableQuantity()).toBe(3);
    expect(stock.snapshot().reserved).toBe(7);

    stock.release(2);
    expect(stock.snapshot().reserved).toBe(5);
    expect(stock.availableQuantity()).toBe(5);
  });

  it("does not mutate state when quantity is invalid", () => {
    const stock = StockPosition.restore({
      sku: "SKU-1", onHand: 10, reserved: 3
    });

    expect(() => stock.reserve(0)).toThrow("Invalid quantity");
    expect(() => stock.release(1.5)).toThrow("Invalid quantity");
    expect(stock.snapshot().reserved).toBe(3);
  });

  it("does not reserve or release beyond bounds", () => {
    const stock = StockPosition.restore({
      sku: "SKU-1", onHand: 10, reserved: 3
    });

    expect(() => stock.reserve(8)).toThrow("Insufficient stock");
    expect(() => stock.release(4)).toThrow("Insufficient reservation");
    expect(stock.snapshot().reserved).toBe(3);
  });

  it("does not share mutable record references", () => {
    const source: StockRecord = {
      sku: "SKU-1", onHand: 10, reserved: 3
    };
    const stock = StockPosition.restore(source);
    source.reserved = 8;
    expect(stock.availableQuantity()).toBe(7);

    const exported = stock.snapshot();
    exported.reserved = 9;
    expect(stock.snapshot().reserved).toBe(3);
  });
});
```

The final test only proves that **for the primitive fields used**, `restore()` copies values and `snapshot()` creates a new object. If a record contains mutable arrays or nested objects, you must establish deep copying, immutability, or appropriate read APIs; shallow copying alone is insufficient.

### 7.2. Testing the Service: Preserving `load → update → save`

A fake repository returning **record copies** tracks ordering without real I/O:

```ts
function createFakeRepository(initial: StockRecord) {
  let persisted = { ...initial };
  const events: string[] = [];

  const repo: StockRepository = {
    async load(sku) {
      events.push("load");
      if (sku !== persisted.sku) throw new Error("Stock not found");
      return { ...persisted };
    },
    async save(record) {
      events.push("save");
      persisted = { ...record };
    }
  };

  return {
    repo,
    events,
    current: () => ({ ...persisted })
  };
}
```

Behavioral tests can run on `InventoryService` both before and after moving methods:

```ts
describe("InventoryService contract", () => {
  it("reserve followed by release persists the expected data", async () => {
    const fake = createFakeRepository({
      sku: "SKU-1", onHand: 10, reserved: 3
    });
    const service = new InventoryService(fake.repo);

    await service.reserve("SKU-1", 4);
    expect(fake.current().reserved).toBe(7);
    expect(fake.events).toEqual(["load", "save"]);

    await service.release("SKU-1", 2);
    expect(fake.current().reserved).toBe(5);
    expect(fake.events).toEqual(["load", "save", "load", "save"]);
  });

  it("does not save when quantity is invalid or exceeds available", async () => {
    const fake = createFakeRepository({
      sku: "SKU-1", onHand: 10, reserved: 3
    });
    const service = new InventoryService(fake.repo);

    await expect(service.reserve("SKU-1", 0))
      .rejects.toThrow("Invalid quantity");
    await expect(service.reserve("SKU-1", 8))
      .rejects.toThrow("Insufficient stock");

    expect(fake.events).toEqual(["load", "load"]);
    expect(fake.current().reserved).toBe(3);
  });

  it("preserves error when releasing more than reserved", async () => {
    const fake = createFakeRepository({
      sku: "SKU-1", onHand: 10, reserved: 3
    });
    const service = new InventoryService(fake.repo);

    await expect(service.release("SKU-1", 4))
      .rejects.toThrow("Insufficient reservation");
    expect(fake.events).toEqual(["load"]);
  });
});
```

If someone refactors `ensurePositiveQuantity` to run **before** `load`, the trace test detects the ordering change. Changing logic and simply editing tests to make them “green” hides behavioral changes beyond the refactoring goal.

### 7.3. What to Test Beyond Unit Tests?

| Boundary | What needs verification |
| --- | --- |
| Repository/ORM | Snapshots read/write all fields; schema and lazy loading are not broken |
| API/DTO | JSON fields, data types, nullability/defaults, and error codes do not change unexpectedly |
| Transaction | Quantity updates share commit/rollback semantics |
| Concurrency | Two parallel reservations do not oversell available stock |
| Message/event | When events are emitted, retry/idempotency, and observable ordering |
| Historical data | Old records reconstruct properly; migrations/validation have a plan |
| Callers | No remaining direct writes to `reserved` outside the owning API |

**Sequential unit tests do not prove correctness under concurrent requests.** In a real inventory system, `load → reserve → save` can suffer *lost updates*; transactions/locks/version checks or atomic storage operations are needed. **Move Method does not solve concurrency by itself**, nor should it sneak in transaction changes during the same step if trying to preserve behavior.

## 8. Step-by-Step Refactoring Process Without Misplacing Responsibilities

```mermaid
flowchart TD
    A["Observe Data Class and callers"] --> B["Inspect fields, access patterns, invariants"]
    B --> C["Identify domain owner and DTO boundary"]
    C --> D{"Does behavior truly belong to the data?"}
    D -- "No / DTO only" --> E["Keep DTO; test or improve mapper"]
    D -- "Unclear" --> F["Read history, use cases, and tests"]
    F --> C
    D -- "Yes" --> G["Lock down behavior and baseline tests"]
    G --> H["Encapsulate field / create owner"]
    H --> I["Move Method and migrate callers incrementally"]
    I --> J["Verify errors, mutation, persistence, transactions"]
    J --> K{"Behavior preserved and cohesion improved?"}
    K -- "Not yet" --> L["Adjust boundaries / revert small step"]
    L --> H
    K -- "Yes" --> M["Remove direct write paths, document ownership"]
```

### Step 1 — Find Direct Operations on Data

Search for `record.reserved +=`, `record.reserved =`, getters/setters, functions computing `onHand - reserved`, duplicated validation branches, serialization sites, and tests. Use your IDE's “Find References” to locate callers; keyword search only builds a candidate list. Watch for consumers outside the repo and untyped JavaScript callers if the API is public.

### Step 2 — Classify Behaviors, Owners, and Invariants

Create a table of **behavior → fields read/written → reason to change → required knowledge scope**. If a behavior uses only inventory state and guards quantity conditions, Move Method is a strong candidate. If it requires warehouse allocation policies, delivery schedules, or customer info, it may be a use-case or policy behavior.

### Step 3 — Write Baseline Tests First

Lock down I/O order, errors, outputs, edge cases, and state effects. Do not combine method extraction with fixing concurrency bugs or changing storage shape if they can be separated; isolate each change so you know why a test starts failing.

### Step 4 — Establish Ownership Boundaries

Place related data into an object with a **business-meaningful** mutation API. A `reserve(quantity)` method is better than a `getReserved()`/`setReserved()` pair if the goal is guarding quantity conditions. If legacy callers must be supported, keep a time-bounded adapter and block new callers from writing fields directly.

### Step 5 — Migrate Callers Incrementally and Cross-Check Behavior

One small PR can migrate the reserve service, and the next PR can migrate release and views; depending on project scope, they can move in one commit while keeping the diff easy to review. Verify that all callers have stopped recomputing the same rule or mutating state directly. Half-migrated state leaves two rule sources active, temporarily increasing risk.

### Step 6 — Verify External Boundaries Outside the Object

Repositories, transactions, events, JSON, and historical data must remain compatible. Be especially careful when an ORM requires constructors or proxies; changing a class can break mappers even while domain unit tests pass.

### Step 7 — Evaluate Actual Benefit

Test a hypothetical change: “From now on, do not reserve when availability drops below the safety threshold set by warehouse policy.” The rule may need an external policy, yet the enforcement point for quantity invariants must stay clear. Ask whether multiple places require edits, whether unchecked getters/setters proliferated, or whether circular dependencies appeared. **Fewer files is not the sole metric.**

## 9. Common Mistakes After “Adding Behavior” to a Data Class

### 9.1. Only Adding Getters/Setters Without Moving Invariants

```ts
class StockBox {
  constructor(private reserved = 0) {}

  getReserved() { return this.reserved; }
  setReserved(value: number) { this.reserved = value; }
}
```

Callers still compute and assign values themselves, including negative numbers. This is **changing access syntax**, not moving rules to the owner. If rehydration needs to set values directly, separate a controlled loading path from the business mutation API.

### 9.2. Moving Methods While Leaving State Publicly Mutable

If `InventoryService` calls `position.reserve()` while other callers can still assign `position.reserved = -10`, invariants remain unprotected. Reduce direct write paths and audit imports of the legacy API; running `reserve` unit tests alone is insufficient.

### 9.3. Mutually Referencing Class Pairs

Having `StockPosition` hold `InventoryService` to query the DB while `InventoryService` holds `StockPosition` makes the new class hard to test, creates bidirectional coupling, and blurs transaction control. Prefer having the object own state logic while the application service manages I/O; communicate via parameters or narrow interfaces when needed.

### 9.4. Pulling External Policies and Infrastructure Together

“Upgrading” a data-only `Order` into a class that knows about payment gateways, email, ORM, pricing, and auditing is not necessarily an improvement. It may merely turn a Data Class into a new **Large Class**. Extract only the part belonging to the object's responsibility and keep cross-system coordination in the appropriate layer.

### 9.5. Changing Validation on Legacy Data During Refactoring

If existing code previously tolerated incomplete historical records, switching to a constructor that rejects them all can break an API's ability to read old data. That is a behavioral/persistence change; handle it with explicit migrations and tests rather than assuming `restore` = `createNew`.

### 9.6. Moving Side Effects into Methods That Look Pure

A function named `availableQuantity()` should be a simple read/calculation in the example. If it secretly queries a DB or writes an audit log, callers might invoke it multiple times and alter load/behavior. Distinguish domain query methods from external side effects and choose names and contracts accordingly.

### 9.7. Synchronizing Mutable State Across Two Sources

If both `StockRecord.reserved` and `StockPosition.reserved` persist long-term as **two independently updatable sources**, they will drift. In the example design, the DTO is solely a **snapshot** across the repository; the authoritative owner during an operation is `StockPosition`. Any caching/long-lived state strategy requires its own synchronization design.

### 9.8. Moving into the Wrong Bounded Context

`customerId`, `payerId`, and `recipientId` may all be UUIDs yet play different roles. Similarly, `availableStock` for fulfillment and `saleableStock` under commercial policy can differ. Do not merge them just because two formulas currently yield the same number; determine the semantics and owner of each rule.

## 10. Evaluating with Evidence and Metrics

| Signal | Useful for | Limitations |
| --- | --- | --- |
| Number of direct writes to domain fields | Finding invariant-bypass paths | DTO/ORM mapping legitimately needs to write fields |
| Number of services duplicating the same validation | Spotting multi-sourced rules | Syntactically identical conditions may differ in business meaning |
| Feature Envy — degree of reading another object's data | Narrowing down methods to consider for Move Method | An external policy can be valid |
| LCOM/cohesion and PR history | Finding field/method groups with different reasons to change | Metrics do not prove the right boundaries |
| Edit sites per policy change | Measuring Shotgun Surgery risk | A large requirement can legitimately affect multiple places |
| Test fixtures required for pure calculations | Checking whether testability improved | Not every mock indicates bad coupling |
| Regressions from invalid state updates | Prioritizing refactorings by real impact | Bugs may also stem from transactions/concurrency |
| New dependencies or circular dependencies | Checking coupling after extraction | Raw dependency count alone does not identify root causes |

A refactoring has value when **every invariant has a clear owner, callers use a meaningful API, change impact is narrowed, and behavior is protected**. Do not treat having fewer or more classes as an achievement in itself.

## 11. Practice Exercises

### Exercise A — DTO or Data Class Smell?

A `CreatePaymentRequest` contains only `amountMinorUnits`, `currency`, and `payerId`. The API adapter parses the request and passes it to a well-validated, well-tested domain service. Does `charge()` need to be added to the DTO?

*Hint:* No evidence of a smell. The DTO is a data-intake contract; gateway charging and policies belong in a use case/domain service. Identify where monetary invariants and processing methods live instead of forcing the DTO to be a domain entity.

### Exercise B — Feature Envy Around `StockRecord`

Three services read `onHand - reserved`, and two services directly increment `reserved` and save. List the methods and data that should move into the object, and list what should stay in the service.

*Hint:* Consider `availableQuantity`, `reserve`, and `release` with quantity invariants; keep load/save, transactions, retries, and warehouse selection policies at the appropriate boundaries.

### Exercise C — Changing I/O Ordering

A refactoring moves `validateQuantity(quantity)` ahead of `repo.load(sku)`. All happy-path tests are green. Can you claim behavior is unchanged?

*Hint:* Not yet. When `quantity` is invalid and `repo.load` also fails, the old code may throw the repository error while the new code throws the quantity error. Load call counts and operational observability also change. If desired, treat it as a separate improvement decision with appropriate tests.

### Exercise D — Getter Leaking an Invariant

`OrderPricing` manages `discountCents`, yet `getDiscountState()` returns a mutable object containing the discount to callers. One caller directly mutates the discount above the subtotal. How would you fix this?

*Hint:* Do not return a direct mutation path; provide an `applyDiscount` API that validates invariants or return an immutable read snapshot. Check callers and serialization after fixing.

### Exercise E — Two Concurrent Operations

Two requests simultaneously read stock 10, reserved 3; each reserves 5 and saves reserved as 8. Both requests succeed even though only one should have. Does Move Method solve this problem?

*Hint:* No. You need atomic/optimistic concurrency/locking mechanisms at the repository or storage layer, plus concurrency integration tests and retry/idempotency policies. A domain object guards invariants **within one instance**, not consistency across multiple instances automatically.

### Exercise F — Should Policy Live in the Entity?

The application decides VIP customers get priority at the nearest warehouse based on customer tier, location, shipping fee, and regional rules. Should all this logic go into `StockPosition` because the final action is calling `reserve`?

*Hint:* Not by default. This policy requires multiple data sources/bounded contexts; an application/domain policy should decide where to reserve. `StockPosition` guards quantity conditions at the selected warehouse.

### Decision Note Template

```text
Candidate:            StockRecord / InventoryService
Symptom:              Service reads/writes onHand and reserved directly
Shared responsibility: Maintain available and reserved quantities
Related data:         sku, onHand, reserved
Local invariant:      0 <= reserved <= onHand for valid records
Moved behavior:       availableQuantity, reserve, release
Unmoved behavior:     load/save, transactions, warehouse selection, publishing
New object:           StockPosition
Preserved DTO:        StockRecord at repository boundary
Preserved contract:   load -> check -> save sequence; errors and outcomes
Tests:                Reserve/release, invariants, mapping, persistence
Residual risks:       Concurrency, historical data, timeouts, rollbacks
Success criteria:     No direct field writes; single rule source
```

## Takeaway

**Move rules and behavior to the data owner when they truly share a single responsibility.** Data Class is a signal to verify, not a reason to force every DTO to have methods. For domain data with invariants, reduce direct mutable access, place `reserve`/`release`/`availableQuantity` behaviors on the state owner, and keep I/O, cross-system policies, and transactions at their proper boundaries. Use **call sites, change history, tests, and metrics** to locate Feature Envy, Duplicate Code, and Shotgun Surgery, and to evaluate refactorings. Good design is not “moving as many methods onto the data class as possible,” but ensuring **each rule has a clear owner, callers understand how to use it, and observable behavior does not change unexpectedly**.
