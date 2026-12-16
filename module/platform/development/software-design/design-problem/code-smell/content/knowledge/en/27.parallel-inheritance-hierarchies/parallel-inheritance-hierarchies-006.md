# Evaluating Mapping Layers and Object Creation Mechanisms Before Refactoring

A codebase might start with a `DeliveryOption` hierarchy containing `StandardDeliveryOption`, `ExpressDeliveryOption`, and `PickupDeliveryOption`. Next, the team creates matching `StandardDeliveryMapper`, `ExpressDeliveryMapper`, and `PickupDeliveryMapper`; adds a set of `StandardDeliveryExecutor`, `ExpressDeliveryExecutor`, and `PickupDeliveryExecutor`; and finally a `DeliveryFactory` must know how to instantiate them all. Whenever a new delivery option is added, developers must add same-named classes across multiple hierarchies, update registries, and edit selection sites.

This can be a manifestation of **Parallel Inheritance Hierarchies**: two or more hierarchies evolving in pairs so that a change in one typically forces corresponding changes in the others. Yet **you cannot conclude mappers and factories are redundant solely because their names match**. A mapper may isolate an external API, migrate historical data, or enforce critical validation; a factory may be the composition root managing dependencies, scopes, and lifecycles. Deleting them without investigating can increase coupling and runtime bugs.

The lesson **"Evaluating Mapping Layers and Object Creation Mechanisms Before Refactoring"** belongs to the **Parallel Inheritance Hierarchies** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Following the module's focus on recognizing smells like **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, the goal is to use change requests, tests, and evidence to pinpoint responsibilities, then refactor under control instead of mechanically replacing every inheritance tree with composition.

## 1. Learning Objectives

After this lesson, you can:

- Explain **Parallel Inheritance Hierarchies** and distinguish them from classes sharing similar names for legitimate reasons.
- Identify which mappers, factories, strategies, DTOs, and tests a `DeliveryOption` type change pulls along.
- Read a **mapping layer (mapper/adapter)** to tell whether it converts schemas, semantics, versions, units, and validation, or merely forwards fields.
- Read a **factory/composition root/registry** to see whether it handles type selection, dependency injection, resource creation, scope management, and cleanup.
- Distinguish **unnecessary duplication of the same change** from **multiple independent contracts that genuinely need updates when adding a feature**.
- Weigh **Move Method**, **Extract Function**, **Collapse Hierarchy**, **Replace Subclass with Fields**, **Strategy**, **composition**, **Adapter**, and **discriminated unions** by context.
- Preserve external contracts, historical records, serialization, plugins, transactions, and idempotency during refactoring.
- Write characterization/unit/contract/integration tests protecting mappings, implementation selection, side effects, and error paths.

## 2. What Are Parallel Inheritance Hierarchies?

Suppose an application has three delivery options. Hierarchies grow in pairs:

~~~text
DeliveryOption                   DeliveryOptionMapper
├── StandardDeliveryOption      ├── StandardDeliveryMapper
├── ExpressDeliveryOption       ├── ExpressDeliveryMapper
└── PickupDeliveryOption        └── PickupDeliveryMapper

DeliveryExecutor                 DeliveryFactory / Registry
├── StandardDeliveryExecutor    ├── "STANDARD" → Standard*
├── ExpressDeliveryExecutor     ├── "EXPRESS"  → Express*
└── PickupDeliveryExecutor      └── "PICKUP"   → Pickup*
~~~

Adding `SAME_DAY` usually requires adding:

1. `SameDayDeliveryOption`.
2. `SameDayDeliveryMapper`.
3. `SameDayDeliveryExecutor`.
4. The `SAME_DAY` branch in `DeliveryFactory`.
5. Type-distinguishing cases in presenters or repositories if they know concrete classes.

This signals **synchronized extension costs across multiple axes**. However, five files changing for a new feature is not automatically a bug: public DTOs, shipping rules, and API docs **may legitimately need to change together**.

### 2.1. Distinguishing Parallel Inheritance from Multiple Independent Interfaces

A system having `PaymentProviderAdapter`, `ShippingProviderAdapter`, and `EmailProviderAdapter` is not automatically a parallel hierarchy. They share the `Adapter` suffix, yet their capabilities, inputs, outputs, and reasons to change differ.

Conversely, if every subclass of `DeliveryOption` forces creating exactly one subclass of `DeliveryMapper` solely to call the matching constructor, investigate whether **both hierarchies actually model the same discriminator**.

### 2.2. Core Question

> "When adding a variant, which changes are genuine business requirements, and which changes exist solely to maintain paired classes/registries without adding independent value?"

Do not use **class count** or **occurrences of `extends`** as a verdict. Evaluate **responsibilities, coupling, and changeability**.

## 3. Running Scenario: Three Delivery Options

Suppose an e-commerce platform supports:

| Option | Meaning | Required execution capability |
| --- | --- | --- |
| `STANDARD` | Standard delivery to an address | Create shipment with priority `NORMAL` |
| `EXPRESS` | Express delivery to an address | Create shipment with priority `FAST` |
| `PICKUP` | Customer picks up at store | Schedule store pickup |

Statuses and calls are **hypothetical learning models**, not a real carrier API. Production systems also need service zones, fees, cutoffs, cancellations, access control, versioning, and deduplication.

### 3.1. Legacy Model: One Subclass Per Option

~~~typescript
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

abstract class DeliveryOption {
  constructor(public readonly orderId: string) {}

  abstract readonly kind: DeliveryKind;
}

class StandardDeliveryOption extends DeliveryOption {
  readonly kind = "STANDARD" as const;

  constructor(
    orderId: string,
    public readonly addressId: string
  ) {
    super(orderId);
  }
}

class ExpressDeliveryOption extends DeliveryOption {
  readonly kind = "EXPRESS" as const;

  constructor(
    orderId: string,
    public readonly addressId: string
  ) {
    super(orderId);
  }
}

class PickupDeliveryOption extends DeliveryOption {
  readonly kind = "PICKUP" as const;

  constructor(
    orderId: string,
    public readonly storeId: string
  ) {
    super(orderId);
  }
}
~~~

The three subclasses mainly carry data. That may suggest **inheritance overuse**, yet it is not conclusive: subclasses might protect complex invariants, consumers might rely on class identity, or an ORM/serialization framework might require them.

### 3.2. Companion Mapper Hierarchy

~~~typescript
interface LegacyDeliveryRow {
  order_id: string;
  delivery_type: string;
  destination_id: string;
}

abstract class DeliveryOptionMapper {
  abstract fromRow(row: LegacyDeliveryRow): DeliveryOption;
}

class StandardDeliveryMapper extends DeliveryOptionMapper {
  fromRow(row: LegacyDeliveryRow): StandardDeliveryOption {
    return new StandardDeliveryOption(
      row.order_id,
      row.destination_id
    );
  }
}

class ExpressDeliveryMapper extends DeliveryOptionMapper {
  fromRow(row: LegacyDeliveryRow): ExpressDeliveryOption {
    return new ExpressDeliveryOption(
      row.order_id,
      row.destination_id
    );
  }
}

class PickupDeliveryMapper extends DeliveryOptionMapper {
  fromRow(row: LegacyDeliveryRow): PickupDeliveryOption {
    return new PickupDeliveryOption(
      row.order_id,
      row.destination_id
    );
  }
}
~~~

The old code is intentionally minimal: mappers do not yet validate `delivery_type`, `order_id`, `destination_id`, or handle old schemas. If three mappers merely construct objects from the exact same fields, they may be costly pass-through wrappers.

However, if `ExpressDeliveryMapper` genuinely converts provider units, maps versions, or enforces an independent contract, **the case for keeping that class is stronger**.

### 3.3. Companion Executor Hierarchy

~~~typescript
interface ShipmentPort {
  createShipment(
    orderId: string,
    addressId: string,
    priority: "NORMAL" | "FAST"
  ): Promise<void>;
}

interface PickupPort {
  schedulePickup(orderId: string, storeId: string):
    Promise<void>;
}

abstract class DeliveryExecutor {
  abstract execute(option: DeliveryOption): Promise<void>;
}

class StandardDeliveryExecutor extends DeliveryExecutor {
  constructor(private readonly shipments: ShipmentPort) {
    super();
  }

  async execute(option: DeliveryOption): Promise<void> {
    if (!(option instanceof StandardDeliveryOption)) {
      throw new Error("Wrong delivery option");
    }
    await this.shipments.createShipment(
      option.orderId,
      option.addressId,
      "NORMAL"
    );
  }
}

class ExpressDeliveryExecutor extends DeliveryExecutor {
  constructor(private readonly shipments: ShipmentPort) {
    super();
  }

  async execute(option: DeliveryOption): Promise<void> {
    if (!(option instanceof ExpressDeliveryOption)) {
      throw new Error("Wrong delivery option");
    }
    await this.shipments.createShipment(
      option.orderId,
      option.addressId,
      "FAST"
    );
  }
}

class PickupDeliveryExecutor extends DeliveryExecutor {
  constructor(private readonly pickups: PickupPort) {
    super();
  }

  async execute(option: DeliveryOption): Promise<void> {
    if (!(option instanceof PickupDeliveryOption)) {
      throw new Error("Wrong delivery option");
    }
    await this.pickups.schedulePickup(
      option.orderId,
      option.storeId
    );
  }
}
~~~

Both shipment executors are nearly identical, differing only in `priority`. That is evidence worth investigating for **Duplicate Code and parallel subclasses**. Yet you should not merge them if EXPRESS has completely separate SLA/transaction rules requiring dedicated executor contracts.

### 3.4. Factory Knowing All Hierarchies

~~~typescript
class DeliveryFactoryBefore {
  constructor(
    private readonly shipments: ShipmentPort,
    private readonly pickups: PickupPort
  ) {}

  create(row: LegacyDeliveryRow): {
    option: DeliveryOption;
    executor: DeliveryExecutor;
  } {
    switch (row.delivery_type) {
      case "STANDARD":
        return {
          option: new StandardDeliveryMapper().fromRow(row),
          executor: new StandardDeliveryExecutor(this.shipments)
        };

      case "EXPRESS":
        return {
          option: new ExpressDeliveryMapper().fromRow(row),
          executor: new ExpressDeliveryExecutor(this.shipments)
        };

      case "PICKUP":
        return {
          option: new PickupDeliveryMapper().fromRow(row),
          executor: new PickupDeliveryExecutor(this.pickups)
        };

      default:
        throw new Error("Unsupported delivery type");
    }
  }
}
~~~

Here, the factory pairs **model, mapper, and executor** via a `switch`. It helps centralize implementation selection, yet holds **data conversion, kind selection, and executor instantiation** inside one class.

A misnamed class change can cause runtime mismatches at `instanceof`. When adding `SAME_DAY`, hierarchies, factories, and matching tests must all stay synchronized.

## 4. Dependency Diagram Before Refactoring

~~~mermaid
flowchart TB
    R["LegacyDeliveryRow<br/>delivery_type"] --> F["DeliveryFactoryBefore"]
    F --> M["Mapper hierarchy"]
    F --> O["DeliveryOption hierarchy"]
    F --> E["Executor hierarchy"]
    M --> O
    E --> S["ShipmentPort / PickupPort"]
    O --> E
    N["Add SAME_DAY"] --> M
    N --> O
    N --> E
    N --> F
~~~

The diagram highlights **places that must synchronize when adding a variant**. It does not yet prove which parts to delete. To decide, first inspect what mappers and factories **do beyond creating classes**.

## 5. Evaluate Mappers First: Just Forwarding or Protecting a Boundary?

A mapper may belong to at least five categories:

| Mapper kind | Actual work | Separate reason to exist? |
| --- | --- | --- |
| **Constructor wrapper** | Copies three fields from a row into a same-named constructor | Can merge if no other contract exists |
| **Schema adapter** | Converts API/DB v1, v2 to domain model | Usually holds boundary value |
| **Semantic mapper** | Translates provider statuses into domain concepts | Can protect crucial semantics |
| **Validation/normalization** | Checks fields, units, timezone, nullables, enums | Keep capability, not necessarily the hierarchy |
| **Projection mapper** | Builds read models for UI/reports | Has independent consumer contracts |
| **Bidirectional persistence mapper** | Reads/writes models with snapshots/versions | Needs symmetry and compatibility controls |

If `StandardDeliveryMapper` and `ExpressDeliveryMapper` simply invoke two near-identical constructors, they may be candidates to merge into **one mapper with a small data switch**. Yet if a mapper holds legacy-schema migration logic others are unaware of, deleting that class can drop historical data support.

### 5.1. Questions to Read Directly in Mapper Code

- Does the mapper accept a **public row/DTO, JSON, event payload, or domain object**?
- Does it convert units from grams to kilograms, currencies, timezones, or statuses?
- Does it distinguish **missing fields** from **intentional nulls**?
- Does it support **schema versions**, event replay, or legacy stored records?
- Does it write to DB, call HTTP, or trigger side effects on its own?
- Do callers invoke the mapper directly in many places, or does it sit strictly behind a repository?
- Does changing a provider API affect domain tests?
- Can one mapper be reused separately across multiple executors?
- Is the relationship truly **1:1 by subtype**, or can one mapper serve multiple variants?

Answering these matters far more than comparing lines of code.

### 5.2. Mapper Invariants

A sound mapper makes clear:

1. **Input is validated:** never trust an arbitrary `string` to be a valid delivery kind.
2. **Output is valid:** required fields for each kind are always present.
3. **No fabricated data:** a missing address never silently becomes a store ID.
4. **No lost semantics:** EXPRESS never silently turns into STANDARD on unknown values.
5. **No side effects on read:** mapping a row never silently creates a shipment.
6. **Explicit versions:** legacy rows are either readable or rejected with clear reasons, never guessed.

If you delete a mapper subclass, **these guarantees must move to the new location** and stay protected by tests.

## 6. Difference Between Mapping Layer and Domain Model

A common refactoring mistake is pushing all mapping logic into the entity constructor:

~~~typescript
class ShippingOrder {
  constructor(rawDbRow: Record<string, unknown>) {
    // Directly parses columns, versions, provider JSON...
  }
}
~~~

Then the domain class must know column names, storage types, schema versions, and provider fields. This can create new **Inappropriate Intimacy** or **Large Class** smells.

Distinguish:

- **Domain entity/value:** protects business concepts and invariants.
- **Mapper/adapter:** translates data from external contracts into domain.
- **Factory/composition root:** instantiates objects and wires dependencies; may pick implementations.
- **Orchestrator/use case:** coordinates operations and side effects per business flow.

**Collapsing a mapper hierarchy** does not mean **erasing the mapping boundary**. A single runtime-validating mapper function can beat three hollow subclasses while still keeping DB schemas out of the domain.

### 6.1. DTOs Need Not Inherit Domain Models

A DTO with `delivery_type` and `destination_id` is a data structure. There is no need to create `StandardDeliveryDto extends StandardDeliveryOption` to avoid copying fields; DTOs and domain objects may have different contracts and lifecycles.

### 6.2. Do Not Force Mapping as a Method on Every Subclass

An interface like `DeliveryOption.fromDbRow(row)` on every subclass can expose persistence to the domain. When the domain does not own schemas, keep mapping at the boundary instead of making subclasses "uniform" with the wrong responsibility.

## 7. Evaluating Factories: Is an Object-Creation Hierarchy Really Needed?

Factories can do many things:

| Responsibility inside factory | Presence signal | Consideration |
| --- | --- | --- |
| **Select variant** | `switch(kind)` | May be sensible at one central point |
| **Invoke model constructor** | `new StandardOption(...)` | Can simplify if purely data-holding |
| **Inject dependencies** | Create executor with `ShipmentPort`, `Clock` | May belong at the composition root |
| **Manage scope** | Request, transaction, singleton | Do not drop when moving to a registry |
| **Initialize resources** | Create DB pools, network clients, file handles | Needs clear lifecycle and cleanup |
| **Plugin registration** | Dynamic registry, discovery, versions | May be a published extension contract |
| **Check capabilities** | Does provider support FAST? | Needs dedicated contract, no wrong fallbacks |
| **Cache/pool instances** | Shared stateless executors | Must understand thread safety, per-request state |
| **Feature flags** | Choose v1/v2 adapter per rollout | Avoid letting domain read every flag |
| **Logging/telemetry** | Attach correlation on creation | Do not use tracing as an excuse for mutable globals |

If a factory just runs three fixed `new` expressions in a short method without managing lifecycles, it may be **unnecessary abstraction**. Yet if the factory is a composition root managing dependencies and proper scopes, deleting it can cause consumers to instantiate clients everywhere or allocate expensive resources per request.

### 7.1. Factory, Factory Method, and Abstract Factory Differ

- **Factory function:** a function creating an object from input.
- **Factory Method:** a method letting subclasses decide which object is instantiated.
- **Abstract Factory:** a contract creating **a family of compatible objects** needed together by consumers.
- **Composition root/DI container:** where application dependencies and lifecycles are wired.
- **Service locator:** consumers pull dependencies from a global registry at runtime.

Not every class named `Factory` is an Abstract Factory. Before refactoring, check **whether it wires a family of objects with real compatibility invariants or merely instantiates classes by enum**.

### 7.2. Compatible Object Families Can Be a Legitimate Responsibility

For example, a per-market payments module must create together:

- `TaxPolicy` matching the market.
- `PaymentFormatter` in the same currency.
- `ComplianceValidator` matching local regulations.

If those objects **must share versions/constraints** to avoid wrong outcomes, an Abstract Factory for a **genuine product family** can be worth keeping. This differs from creating `StandardDeliveryMapper` solely because `StandardDeliveryOption` exists.

### 7.3. Avoid Calling Constructors by Untrusted Runtime Names

A registry like:

~~~typescript
// Illustrative risk: never use untrusted input to look up a class.
const className = raw.delivery_type + "DeliveryExecutor";
const constructor = (globalThis as any)[className];
const executor = new constructor();
~~~

can bypass support checks, authorization, dependencies, and versioning. Never use dynamic evaluation or string constructor lookup from untrusted input to "remove a switch." Use **explicit allowlists and registries**, with contract-based validation and capability checks.

## 8. Analyzing 1:1, 1:N, and N:1 Relationships Between Mappers and Executors

Relationships among model, mapper, and executor may not actually be 1:1.

| Relationship | Example | Potentially suitable design direction |
| --- | --- | --- |
| **1:1 with no real difference** | Standard/Express mappers just copy `addressId` | Merge mappers or use a plan union |
| **N:1** | STANDARD and EXPRESS both call shipment port with different priorities | One shipment executor taking a plan with priority |
| **1:N** | An EXPRESS plan can pick among multiple carrier adapters | Strategy/capability registry at the fulfillment layer |
| **N:M** | Multiple DTO schema versions map to a few domain plans | Versioned adapters/mappers separate from domain inheritance |
| **1:1 with distinct contracts** | Pickup uses store booking; Express has SLA/expiry | May keep separate components with distinct responsibilities |

When relationships are not 1:1, forcing paired class names `XOption/XMapper/XExecutor` leads to fake polymorphism, `instanceof`, and methods throwing "wrong type."

### 8.1. Do Not Measure Structure by Class Names Alone

A pair `ExpressDeliveryMapper` and `ExpressDeliveryExecutor` can have completely different lifecycles and owners. Check **whether mappers and executors can be edited or used independently**.

### 8.2. Look for Cases Where a Mapping Changes Without Behavior Changing

When column `destination_id` is renamed to `location_ref`, only the mapper should need changes. If `DeliveryExecutor` must change just because a column name changed, persistence and business logic are leaking into each other.

## 9. Analyzing Coupling via Change History

A hypothetical PR/ticket table:

| Change | Model | Mapper | Factory | Executor | Reasonable? |
| --- | --- | --- | --- | --- | --- |
| Add `SAME_DAY` with genuinely new policy | Possibly | Possibly | Possibly | Possibly | Multiple new contracts can be justified |
| Rename `destination_id` column in DB | Usually no | **Yes** | No | No | If model/executor change too, coupling may leak |
| Change EXPRESS priority from FAST to PRIORITY | Possibly no | No | No | **Yes** | If only executor changes, boundaries hold |
| Change how network client is constructed | No | No | Composition root **yes** | Possibly DI | Does not prove a smell |
| Change pickup display rule in UI | No | No | No | No | Belongs in presenter/read model |
| Add tracking field to external DTO | Not by default | Possibly | No | No | Depends on contract/owner |
| Move mapping from subclasses to shared function | Possibly no | **Yes** | **Yes** | No | Controlled structural refactoring |
| Upgrade provider API version | Usually no | Adapter **yes** | Possibly wiring | No if port is stable | Boundary works well |

**A new feature** can legitimately touch multiple classes. A stronger warning sign is **a small internal change having to be replicated across multiple hierarchies with no corresponding business reason**.

## 10. Check Object and Data Creation Order Before Refactoring

A factory sometimes protects a meaningful sequence:

~~~text
validate external input
  → map DTO/schema version
  → check permissions/capabilities
  → create domain plan
  → select configured dependencies
  → execute command in transaction
~~~

If refactoring changes the order to:

~~~text
create executor with side effects
  → call provider
  → only then validate data
~~~

then invalid input can trigger unintended I/O or writes. Always check **whether constructors have side effects**, and when factories actually invoke `execute`.

### 10.1. Constructors Should Not Silently Create Shipments

~~~typescript
class BadExpressExecutor {
  constructor(
    private readonly shipment: ShipmentPort,
    orderId: string,
    addressId: string
  ) {
    // Should not create a shipment from an unawaitable constructor.
    void shipment.createShipment(orderId, addressId, "FAST");
  }
}
~~~

A constructor typically cannot cleanly surface async failures through object instantiation. When switching from a factory to a registry, separate **dependency wiring** from **command execution**.

### 10.2. Do Not Lose Valid Lifecycles

A database pool may be shared process-wide; a transaction belongs to one operation; a correlation ID belongs to a request. If a factory injects scopes properly, turning it into a mutable singleton holding `currentOrderId` can create **Global Data** and mix requests.

## 11. Small Refactoring Step: Expressing Plans as a Discriminated Union

In the simple example, three subclasses mainly hold data. A **discriminated union** can represent valid variants without an inheritance hierarchy:

~~~typescript
type DeliveryPlan =
  | Readonly<{
      kind: "STANDARD";
      orderId: string;
      addressId: string;
    }>
  | Readonly<{
      kind: "EXPRESS";
      orderId: string;
      addressId: string;
    }>
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      storeId: string;
    }>;

type DeliveryKind = DeliveryPlan["kind"];

function assertNever(value: never): never {
  throw new Error("Unhandled delivery plan: " + String(value));
}
~~~

Each branch explicitly lists **required fields**, avoiding `addressId?` and `storeId?` both being optional on one shared object.

### 11.1. Value of Unions

- No need for subclasses solely to hold `kind` and one ID.
- TypeScript can narrow types by `kind`.
- Exhaustiveness across cases can be checked at build time with `never`.
- JSON/DTOs can map cleanly to plain plans.
- No `instanceof` checks needed on classes that may be deserialized or cross realms.

### 11.2. Limits of Unions

- If subclasses hold rich behavior and complex invariants, union + large switch can pull logic back into one place.
- If external plugins supply runtime subclasses with an open contract, a closed union can reduce extensibility.
- TypeScript unions do not automatically validate runtime JSON data.
- When changing a public API, switching from class instances to plain object literals can break serialization and consumers calling methods/prototypes.

Thus, a union is **one option after evaluation**, not the mandatory destination for every hierarchy.

## 12. New Mapper: Keep the Boundary, Drop Pass-Through Subclasses

Instead of three mappers merely calling constructors, we can use one function with a clear contract:

~~~typescript
type LegacyDeliveryRow = Readonly<{
  order_id: unknown;
  delivery_type: unknown;
  destination_id: unknown;
}>;

function requireNonEmptyString(
  value: unknown,
  field: string
): string {
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error("Invalid " + field);
  }
  return value;
}

function mapDeliveryRow(row: LegacyDeliveryRow): DeliveryPlan {
  const orderId = requireNonEmptyString(
    row.order_id,
    "order_id"
  );
  const destinationId = requireNonEmptyString(
    row.destination_id,
    "destination_id"
  );

  switch (row.delivery_type) {
    case "STANDARD":
      return {
        kind: "STANDARD",
        orderId,
        addressId: destinationId
      };

    case "EXPRESS":
      return {
        kind: "EXPRESS",
        orderId,
        addressId: destinationId
      };

    case "PICKUP":
      return {
        kind: "PICKUP",
        orderId,
        storeId: destinationId
      };

    default:
      throw new Error("Unsupported delivery type");
  }
}
~~~

The new version **still has a switch** yet holds a single responsibility: translating an old row into a valid plan. It does not instantiate executors, call shipments, or mix DI with parsing.

**TypeScript note:** `LegacyDeliveryRow` in the new snippet uses `unknown` to emphasize validating external data; `DeliveryPlan` and `DeliveryKind` follow the earlier definitions. The "before/after" examples are **two design versions** and will not compile together in one file if names collide.

### 12.1. Why Keeping One Switch Can Beat Three Subclasses

In the example, all three mappings read the row identically and have no separate rules. A single mapper:

- Makes the supported discriminator set explicit.
- Centralizes validation of `order_id` and `destination_id`.
- Eliminates `new XMapper()` per case.
- Needs no `instanceof` or class names.
- Separates DB schemas from execution.

Yet if EXPRESS mapping parses a complex JSON version or handles historical exceptions, you can still keep **separate functions/modules per version** with a small dispatcher. The goal is not "everything in one file," but **not creating paired classes when responsibilities do not differ**.

### 12.2. Do Not Dump Unrelated Domain Mappings into a MegaMapper

An `ApplicationMapper` class handling users, orders, payments, fulfillment, taxes, and notifications can become a new **Large Class**. Merge only parts genuinely sharing **the same conversion contract**.

## 13. Distinguishing Schema Validation from Business Validation

In the example, `mapDeliveryRow` checks basic fields. Yet it **should not decide**:

- Is the address inside the supported EXPRESS delivery zone?
- Is the pickup store currently open?
- Is the actor authorized to create a shipment for this order?
- Does the order still have stock and remain uncancelled?
- Does the tenant's policy permit this service level?

Those decisions may need domain services, runtime data, or authorization. Mappers are responsible for **understanding input data and translating meaning**, while use cases/validators handle **business conditions at execution time**.

### 13.1. Validation Order Can Affect Surfaced Errors

If the old version checked `delivery_type` before `destination_id`, and the new version checks destination first, inputs failing both fields will produce different error codes. If clients rely on error codes or check order, that is a **behavioral change** that must be documented and tested.

### 13.2. You Do Not Always Have to "Preserve Bugs"

An old mapper may have allowed `destination_id=""` and failed downstream at the gateway. Rejecting earlier can be a solid improvement, yet it is a **data-bug fix** outside pure refactoring. Separate the requirement and regression tests accordingly.

## 14. Object Creation After Refactoring: Create Dependencies Only When Needed

If both STANDARD and EXPRESS use the same shipment port and differ only in priority, you can drop two executor subclasses and use **one plan execution service**:

~~~typescript
class DeliveryExecutionService {
  constructor(
    private readonly shipments: ShipmentPort,
    private readonly pickups: PickupPort
  ) {}

  async execute(plan: DeliveryPlan): Promise<void> {
    switch (plan.kind) {
      case "STANDARD":
        return this.shipments.createShipment(
          plan.orderId,
          plan.addressId,
          "NORMAL"
        );

      case "EXPRESS":
        return this.shipments.createShipment(
          plan.orderId,
          plan.addressId,
          "FAST"
        );

      case "PICKUP":
        return this.pickups.schedulePickup(
          plan.orderId,
          plan.storeId
        );

      default:
        return assertNever(plan);
    }
  }
}
~~~

This is a **small orchestrator**, not advice to stuff all business logic into one class. When corresponding executors hold complex algorithms, you can still extract `ShippingExecutionPolicy`, `PickupExecutionPolicy`, or responsibility-driven Strategies.

### 14.1. What Was Simplified

- No more three subclasses just to pick a priority or port.
- No factory returning an `option/executor` pair and having to guard matching runtime types.
- Mapping is a pure function; execution is a command with side effects.
- Each plan carries the exact fields needed for its branch.
- Adding a delivery kind lets TypeScript flag the new case at the executor.

### 14.2. What Remains Unsolved

- Creating shipments writes to external systems and can fail on timeout.
- Two workers could execute the same plan concurrently.
- There is no transaction/outbox/idempotency yet.
- Authorization must still be enforced at the command boundary.
- Calling a method `execute` does not guarantee delivery finished.

Structural refactoring does not automatically solve cross-system consistency. Changing workflows requires separate design and tests.

### 14.3. When a Dispatch Switch Is Valid

A closed `switch` on `kind` is not automatically bad **Repeated Conditionals**. It can be the single place performing responsible dispatch. A small, clear set of cases can be easier to read than an unnecessary registry/subclass apparatus.

## 15. If Strategy Is Needed, Organize Around the Same Capability

Suppose EXPRESS has dedicated logic for slot booking, carrier calls, and SLA checks, while PICKUP reserves store inventory. A Strategy with a **fulfillment execution** contract can fit:

~~~typescript
type ExecutionContext = Readonly<{
  requestId: string;
  idempotencyKey: string;
}>;

interface FulfillmentHandler {
  supports(kind: DeliveryKind): boolean;
  execute(
    plan: DeliveryPlan,
    context: ExecutionContext
  ): Promise<void>;
}
~~~

However, the contract above is wide: implementations can receive unsupported plans and throw. To avoid **fake polymorphism**, either the dispatcher checks capabilities, or a per-plan typed interface/registry is used.

### 15.1. Avoid `execute` Methods Taking Unsupported Kinds

~~~typescript
class ExpressOnlyHandler implements FulfillmentHandler {
  supports(kind: DeliveryKind): boolean {
    return kind === "EXPRESS";
  }

  async execute(
    plan: DeliveryPlan,
    context: ExecutionContext
  ): Promise<void> {
    if (plan.kind !== "EXPRESS") {
      throw new Error("Unsupported plan for Express handler");
    }

    // Execute with injected dependencies.
    void context;
  }
}
~~~

This supports conditional capabilities yet is not always ideal. When the registry knows which type matches which handler, generic interfaces or typed function maps can avoid checking everywhere.

### 15.2. Typed Registry for Three Closed Kinds

~~~typescript
type PlanFor<K extends DeliveryKind> =
  Extract<DeliveryPlan, { kind: K }>;

type ExecutionHandlers = {
  [K in DeliveryKind]:
    (plan: PlanFor<K>) => Promise<void>;
};

function buildExecutionHandlers(
  shipments: ShipmentPort,
  pickups: PickupPort
): ExecutionHandlers {
  return {
    STANDARD: plan => shipments.createShipment(
      plan.orderId,
      plan.addressId,
      "NORMAL"
    ),
    EXPRESS: plan => shipments.createShipment(
      plan.orderId,
      plan.addressId,
      "FAST"
    ),
    PICKUP: plan => pickups.schedulePickup(
      plan.orderId,
      plan.storeId
    )
  };
}
~~~

This registry shares the same type map as `DeliveryPlan`. Adding a kind to the union lets the compiler flag missing keys. When invoking from a union plan, a `switch` dispatcher preserves TypeScript's narrowing between plan and handler.

### 15.3. Dispatcher Preserving Type Correlation

~~~typescript
async function runByRegistry(
  plan: DeliveryPlan,
  handlers: ExecutionHandlers
): Promise<void> {
  switch (plan.kind) {
    case "STANDARD":
      return handlers.STANDARD(plan);
    case "EXPRESS":
      return handlers.EXPRESS(plan);
    case "PICKUP":
      return handlers.PICKUP(plan);
    default:
      return assertNever(plan);
  }
}
~~~

This is a **boundary switch**, not three parallel hierarchies sharing names. Never cast with `as any` to make a registry "look more generic" at the cost of losing correlation between payload and handler.

### 15.4. Should Dedicated Handler Classes Be Created?

Yes, when each handler has **complex distinct dependencies and rules**, independent testing, or separate versions/lifecycles. No, when every handler merely calls the exact same method with a priority constant.

## 16. Factories Need Not Be Deleted: Keep the Composition Root

After refactoring, we can still assemble executors in one place:

~~~typescript
function createDeliveryExecutionService(
  shipments: ShipmentPort,
  pickups: PickupPort
): DeliveryExecutionService {
  return new DeliveryExecutionService(
    shipments,
    pickups
  );
}
~~~

This is a simple factory function wiring dependencies. It needs no knowledge of model constructors or mapper subclasses. In large applications, the composition root can create clients, pools, retry policies, and adapters with proper lifecycles.

### 16.1. Singletons and Request Scope

A `DeliveryExecutionService` holding no `currentOrderId` can be shared if its ports meet concurrency-safety contracts. Yet if a factory constructs:

~~~typescript
class UnsafeDeliveryExecutor {
  currentOrderId: string | null = null;
}
~~~

and shares one process-wide instance, request A's state can be overwritten by request B. Never confuse **sharing stateless dependencies** with **sharing mutable request state**.

### 16.2. DI Containers Should Not Enter the Domain

A domain object should not call:

~~~typescript
// Illustrative anti-pattern:
const service = GlobalContainer.get("deliveryExecutor");
~~~

when doing so couples it to an external runtime registry. Keep resolution at the composition root; pass dependencies via constructors/inputs.

### 16.3. When Factories Must Know Versions

If API v1 and v2 require different serializers or adapters, a factory can pick implementations by version. That can be a **valid boundary responsibility**. Ensure version selection is tested and does not leak across every domain class.

## 17. Decision Table: Keep, Merge, or Split Hierarchies?

| Verified situation | Reasonable candidate | What to protect |
| --- | --- | --- |
| Subclasses hold only a few fields | **Replace Subclass with Fields** / discriminated union | Invariants, serialization, consumers |
| Mapper subclasses only copy fields | One mapper/factory function | Runtime validation, errors, schemas |
| Mapper has provider/version logic | Keep adapter or versioned mapper | Compatibility, units, error mapping |
| Two executors differ only in a constant | One service taking plan + policy | Side-effect order, tests |
| Executors have distinct algorithms/dependencies | Capability-based Strategy/handler | LSP, capabilities, DI |
| Abstract Factory wires a real product family | May **keep factory** | Version/contract pairs must stay compatible |
| Factory repeats switches by class name | Consolidate dispatch or typed registry | Unknown kind, missing registration |
| Plugins add subclasses at runtime | Validated extension registry | Plugin identity, compatibility, security |
| ORM needs class discriminator | Keep persistence inheritance in boundary | Migrations and rehydration |
| Public DTO hierarchy by subtype | May keep API schema, map to simpler domain | Consumer versioning |
| One-off refactoring just to have fewer classes | May **leave untouched** | Benefit must outweigh risk |

You do not have to turn everything into unions or everything into Strategies. A balanced outcome can be: **domain uses unions, versioned adapters are kept, and the composition root still builds genuinely complex dedicated handlers**.

## 18. Contract Tests Before and After: Protecting Mappings

Before removing mapper subclasses, write tests for the guarantees consumers rely on.

### 18.1. Basic Mapping Tests

~~~typescript
describe("mapDeliveryRow", () => {
  it.each([
    ["STANDARD", "address-1", {
      kind: "STANDARD",
      orderId: "order-1",
      addressId: "address-1"
    }],
    ["EXPRESS", "address-2", {
      kind: "EXPRESS",
      orderId: "order-1",
      addressId: "address-2"
    }],
    ["PICKUP", "store-1", {
      kind: "PICKUP",
      orderId: "order-1",
      storeId: "store-1"
    }]
  ] as const)(
    "maps %s to the intended plan",
    (deliveryType, destinationId, expected) => {
      expect(mapDeliveryRow({
        order_id: "order-1",
        delivery_type: deliveryType,
        destination_id: destinationId
      })).toEqual(expected);
    }
  );
});
~~~

The test verifies **destination semantics per kind**. It does not prove the source database is valid, yet catches refactoring mistakes that map a pickup store to a shipping address.

### 18.2. Unsupported Discriminator Test

~~~typescript
it("rejects unknown delivery type", () => {
  expect(() => mapDeliveryRow({
    order_id: "order-2",
    delivery_type: "TELEPORT",
    destination_id: "somewhere"
  })).toThrow("Unsupported delivery type");
});
~~~

Do not use `default: STANDARD` to "prevent errors," as invalid data could create shipments under the wrong method. With unvalidated JSON, compile-time enums **do not protect runtime**.

### 18.3. Missing Data Tests

~~~typescript
it("rejects missing destination", () => {
  expect(() => mapDeliveryRow({
    order_id: "order-3",
    delivery_type: "PICKUP",
    destination_id: ""
  })).toThrow("Invalid destination_id");
});

it("rejects missing order identity", () => {
  expect(() => mapDeliveryRow({
    order_id: null,
    delivery_type: "STANDARD",
    destination_id: "address-1"
  })).toThrow("Invalid order_id");
});
~~~

If legacy data permitted empty `destination_id` in some historical case, a **versioned mapper** with its own contract is needed rather than merging everything and breaking reads of old records.

## 19. Testing Creation and Execution After Splitting

### 19.1. Correct Port and Parameters Per Kind

~~~typescript
describe("DeliveryExecutionService", () => {
  const createShipment = jest.fn()
    .mockResolvedValue(undefined);
  const schedulePickup = jest.fn()
    .mockResolvedValue(undefined);

  beforeEach(() => {
    createShipment.mockClear();
    schedulePickup.mockClear();
  });

  const service = new DeliveryExecutionService(
    { createShipment },
    { schedulePickup }
  );

  it("sends STANDARD through shipment NORMAL", async () => {
    await service.execute({
      kind: "STANDARD",
      orderId: "order-1",
      addressId: "address-1"
    });

    expect(createShipment).toHaveBeenCalledWith(
      "order-1",
      "address-1",
      "NORMAL"
    );
    expect(schedulePickup).not.toHaveBeenCalled();
  });

  it("sends EXPRESS through shipment FAST", async () => {
    await service.execute({
      kind: "EXPRESS",
      orderId: "order-2",
      addressId: "address-2"
    });

    expect(createShipment).toHaveBeenCalledWith(
      "order-2",
      "address-2",
      "FAST"
    );
    expect(schedulePickup).not.toHaveBeenCalled();
  });

  it("schedules PICKUP without creating shipment", async () => {
    await service.execute({
      kind: "PICKUP",
      orderId: "order-3",
      storeId: "store-1"
    });

    expect(schedulePickup).toHaveBeenCalledWith(
      "order-3",
      "store-1"
    );
    expect(createShipment).not.toHaveBeenCalled();
  });
});
~~~

These tests protect **port routing**, not idempotency of real writes. In production, adapters need contract and integration tests against real storage/providers.

### 19.2. Testing No Side Effects When Mapping Fails

~~~typescript
it("does not execute anything for an invalid row", async () => {
  const shipments = {
    createShipment: jest.fn().mockResolvedValue(undefined)
  };
  const pickups = {
    schedulePickup: jest.fn().mockResolvedValue(undefined)
  };

  expect(() => mapDeliveryRow({
    order_id: "order-4",
    delivery_type: "UNKNOWN",
    destination_id: "address-4"
  })).toThrow("Unsupported delivery type");

  expect(shipments.createShipment).not.toHaveBeenCalled();
  expect(pickups.schedulePickup).not.toHaveBeenCalled();
});
~~~

The test shows this snippet does not call ports in the test; the real application flow must **finish mapping and validation before executing**. If any constructor or mapper calls the network, dedicated side-effect tests are required.

## 20. Testing Factories and Registries: Missing Variants Must Surface Early

When switching from `switch` to a registry, a new risk is **forgetting to register an implementation**.

### 20.1. Compile-Time Checkable Typed Table

~~~typescript
type DeliveryHandlerKeys = {
  [K in DeliveryKind]: string;
};

const handlerNames: DeliveryHandlerKeys = {
  STANDARD: "standard-shipment",
  EXPRESS: "express-shipment",
  PICKUP: "store-pickup"
};
~~~

When adding `SAME_DAY` to `DeliveryPlan`, TypeScript can flag missing keys if typechecked. Still, runtime wiring of DI containers or dynamic plugins requires **startup validation**.

### 20.2. Startup Validation with Plugin Registries

~~~typescript
type HandlerRegistry = ReadonlyMap<
  DeliveryKind,
  (plan: DeliveryPlan) => Promise<void>
>;

function assertRegistryCoverage(
  registry: HandlerRegistry,
  supported: readonly DeliveryKind[]
): void {
  for (const kind of supported) {
    if (!registry.has(kind)) {
      throw new Error("Missing handler: " + kind);
    }
  }
}
~~~

The runtime registry type is wide in this example; when callers fetch handlers by `kind`, the implementation must ensure handlers receive matching plans. A typed `switch` dispatcher or factory adapter preserving that invariant may be better than type casting.

### 20.3. Do Not Mix Config Errors with Valid Business Absences

"EXPRESS handler not registered" is a **configuration error**, distinct from "customer did not choose EXPRESS." Do not fall back to STANDARD on missing registration if that could ship orders under the wrong SLA.

## 21. Testing Multi-Version Data Mappings

A strong reason to **keep dedicated mapper classes or modules** is supporting legacy records.

Suppose new records look like:

~~~json
{
  "schema_version": 2,
  "order_id": "order-5",
  "delivery_kind": "PICKUP",
  "pickup_store_id": "store-9"
}
~~~

Whereas schema v1 has `delivery_type` and `destination_id`. Deleting the v1 mapper can cause historical data replay to fail or be misread.

### 21.1. Version-Aware Decoder

~~~typescript
type VersionedRow = Readonly<{
  schema_version: unknown;
  order_id?: unknown;
  delivery_type?: unknown;
  destination_id?: unknown;
  delivery_kind?: unknown;
  pickup_store_id?: unknown;
}>;

function decodeDeliveryRow(row: VersionedRow): DeliveryPlan {
  switch (row.schema_version) {
    case 1:
      return mapDeliveryRow({
        order_id: row.order_id,
        delivery_type: row.delivery_type,
        destination_id: row.destination_id
      });

    case 2:
      if (row.delivery_kind !== "PICKUP") {
        throw new Error("Unsupported v2 example kind");
      }
      return {
        kind: "PICKUP",
        orderId: requireNonEmptyString(
          row.order_id, "order_id"
        ),
        storeId: requireNonEmptyString(
          row.pickup_store_id, "pickup_store_id"
        )
      };

    default:
      throw new Error("Unsupported schema version");
  }
}
~~~

This snippet illustrates **v2 supporting only PICKUP in the example**, not a full production decoder. Production code must map all committed kinds per version and test contracts; you cannot treat `STANDARD/EXPRESS` v2 as unsupported if the real API commits to them.

### 21.2. Do Not Use Schema Version to Infer Current Business Policy

A finalized order may need to preserve fees, SLA, or carriers from the creation-time snapshot. `schema_version` explains **how to read the record**, not **which business rule is active**. `policy_version`, timestamps, and historical data may be needed.

### 21.3. Migrate Before Deleting Legacy Parsers

Do not delete the v1 mapper solely because production databases currently write v2. Queues, archives, backups, event replay, and offline clients may still send v1. Verify **historical read paths and support windows** before removing them.

## 22. Supporting Plugins and Runtime Extension Types

A plugin application may let external parties add new `DeliveryOption`s at runtime. If that is a real requirement, a closed union needing code edits per new kind may not fit.

### 22.1. Questions Before Collapsing Hierarchies

- Who supplies subclasses? Only internal code or partner plugins?
- Is there reflective constructor lookup or decorator metadata?
- Are classes/prototypes serialized, or only JSON?
- Is there an API for plugins to register mappers and handlers by version?
- Must a plugin register both to be valid?
- Are there duplicate-kind guards, permission limits, and plugin code verification?
- Are there per-request dependencies or separate container scopes?
- When a plugin is uninstalled, how is historical data of that kind handled?

When real plugins exist, registries/factories can be an **intentional extension contract**, not redundant boilerplate. Still, design registration around **capabilities and contracts**, avoiding forcing plugins to create three string-matched subclasses just so the system recognizes them.

### 22.2. Factories Can Validate Registration Instead of Class-Name Conventions

A plugin can declare:

~~~typescript
type DeliveryPluginDescriptor = Readonly<{
  kind: string;
  schemaVersions: readonly number[];
  supportsExecution: boolean;
}>;
~~~

The descriptor is a minimal example. A real system needs signature/plugin-identity verification, versions, dependencies, permissions, and conflict checks. **Never grant arbitrary execution rights solely because a plugin self-declares `supportsExecution: true`.**

## 23. Do Not Lose Domain Invariants by Dropping Inheritance

A subclass may protect invariants inside its constructor:

~~~typescript
class TimeSlotDelivery {
  constructor(
    public readonly orderId: string,
    public readonly slotStartEpochMs: number,
    public readonly slotEndEpochMs: number
  ) {
    if (
      !Number.isFinite(slotStartEpochMs) ||
      !Number.isFinite(slotEndEpochMs) ||
      slotStartEpochMs >= slotEndEpochMs
    ) {
      throw new Error("Invalid delivery slot");
    }
  }
}
~~~

If collapsed into a plain object literal `{kind:"SAME_DAY",start,end}`, any caller could construct invalid data from runtime input if it bypasses validators.

A sound approach keeps **validating constructors/factory functions**:

~~~typescript
type TimeSlotPlan = Readonly<{
  kind: "SAME_DAY";
  orderId: string;
  slotStartEpochMs: number;
  slotEndEpochMs: number;
}>;

function createTimeSlotPlan(
  orderId: string,
  start: number,
  end: number
): TimeSlotPlan {
  if (
    !Number.isFinite(start) ||
    !Number.isFinite(end) ||
    start >= end
  ) {
    throw new Error("Invalid delivery slot");
  }
  return {
    kind: "SAME_DAY",
    orderId,
    slotStartEpochMs: start,
    slotEndEpochMs: end
  };
}
~~~

**Not every object should be a mutable DTO.** When replacing inheritance with unions/composition, rules for creating valid objects must continue to be enforced at appropriate boundaries.

## 24. Constructors, ORMs, and Framework Metadata: Risks When Replacing Classes

Some frameworks rely on:

- `instanceof` and prototypes.
- Decorator/annotation metadata on subclasses.
- Class transformers or serialization discriminators.
- ORM single-table/joined inheritance.
- Dependency injection tokens keyed by class constructor.
- Reflection/dynamic import by name.
- Event type ↔ class name mappings.
- Plugin APIs supplying constructors.

Replacing a subclass with an object literal can cause these mechanisms **to fail even when domain unit tests pass**.

### 24.1. Separate Domain Refactoring from Persistence Migration

You can keep class inheritance **solely inside the persistence adapter** for ORM compatibility while converting to a domain plan union on read. That is a reasonable outcome if the domain stays free of ORM knowledge.

### 24.2. Audit Object Instantiation Sites

Do not search only for `new StandardDeliveryOption`. Inspect factories, deserializers, ORM hydration, DI configs, job serializers, and `instanceof` sites. A class with zero direct `new` calls in the repo may still be instantiated by a framework.

### 24.3. Do Not Alter Public Schemas Out of Scope

A v1 API may return `delivery_type` and `destination_id`. The domain can switch to `kind` and `addressId/storeId` without **forcing v1 clients to change right away**: adapters/DTOs maintain compatibility contracts as needed.

## 25. Ordering Changes and Side Effects: Separating Mappers Is Not Changing Workflows

The old factory may have both created an executor and invoked a command. When refactoring, separate:

1. **Building the plan / instantiating objects** (no business writes).
2. **Checking permissions and validity** against latest state.
3. **Writing the order or intent** inside a transaction.
4. **Calling providers/workers** per workflow.
5. **Handling retries, timeouts, and idempotency**.

Moving from the old factory to `DeliveryExecutionService` may preserve the goal, yet simultaneously switching sequential execution to `Promise.all` or synchronous calls to async workers **changes ordering and failure behavior**.

### 25.1. Timeout After Commit Does Not Mean "Not Executed"

If `createShipment` times out, the provider may already have created the shipment. Do not blindly retry with a different `orderId` or issue a non-idempotent new command. Command design needs stable request/operation IDs and reconciliation mechanisms.

### 25.2. Unit Tests Do Not Guarantee Distributed Transactions

A passing mocked `createShipment` only proves the dispatcher picks the right port. Correctness under duplicate workers, crashes, network timeouts, and DB conflicts needs integration/reliability tests at real boundaries.

## 26. When Should Existing Hierarchies Be Kept?

There are cases where a hierarchy paired with mappers/factories is a **reasonable design**:

1. **Variants have genuinely complex behavior** protected by a stable shared interface.
2. **Mappers belong to independent external contracts**, such as providers or complex schema versions.
3. **Abstract Factories build compatible product families** with version/market invariants.
4. **Runtime plugins** need to register implementations without recompiling core.
5. **ORMs/serializers** commit to subtypes and migration cost is unjustified.
6. **Different ownership:** domain and integration teams can evolve independently across ports.
7. **No unnecessary ripple changes**, code is easy to read, and tests are stable.

Not every long-lived inheritance tree is wrong. When new kinds arrive rarely and each class has clean boundaries, the effort to collapse may not outweigh migration risk.

### 26.1. When Refactoring Deserves Priority

- Every new subclass always drags along an empty mapper subclass, a mostly copy-pasted executor subclass, and multiple switches.
- A single schema change forces edits to both domain and executors.
- Many `instanceof` checks or casts pair classes by name.
- Classes exist solely to forward to another class without guarding contracts or invariants.
- A factory mixes business logic, I/O, config, and serialization in one **Long Method/Large Class**.
- Runtime "wrong mapper/wrong executor" bugs recur when adding variants.
- Tests must build three hierarchies just to verify a simple calculation.

In these cases, **evidence of rippling changes** outweighs merely seeing many subclasses.

## 27. Relationship to Other Code Smells

| Code smell | Can appear alongside parallel hierarchies | How to verify |
| --- | --- | --- |
| **Long Method** | Factory parses, validates, creates mapper, creates executor, writes DB | How many responsibilities and side effects sit in the factory? |
| **Large Class** | `DeliveryManagerFactory` knows every provider, policy, serializer, and worker | Are there independent reasons to change and excess dependencies? |
| **Duplicate Code** | Standard/Express mappers or executors duplicate nearly everything | Is knowledge genuinely shared or only syntactically similar? |
| **Feature Envy** | Factory reads deep into domain/DTO fields to decide for the owner | Does the condition belong in mapper, domain policy, or use case? |
| **Shotgun Surgery** | Adding a delivery kind or renaming a field ripples across unnecessary classes | Which edits stem from real contracts vs. formal class pairs? |
| **Parallel Inheritance Hierarchies** | Each variant forces multiple matching subclasses | Is 1:1 synchronization forced? |
| **Inappropriate Inheritance** | Subclasses only hold data or override empty methods | Do is-a and LSP hold? |
| **Repeated Conditionals** | Multiple factories/mappers/executors repeat the same `switch(kind)` | Can dispatch be consolidated without merging all responsibilities? |
| **Middle Man** | Mapper subclass only calls a constructor or factory merely forwards | Does the middle layer protect a contract? |
| **Global Data** | Singleton registry holds mutable `currentOrder` | Is the scope appropriate? |

### 27.1. "Fewer Classes" Does Not Automatically Reduce Shotgun Surgery

Deleting all subclasses and dumping everything into a thousand-line `DeliveryEverything.ts` still forces every ticket to edit that file. Class count drops while **mixed responsibilities** and regression risk rise.

### 27.2. A Registry Table Does Not Automatically Fix Duplicate Code

If handler functions still copy the same fee rule in three places, converting a factory to a `Map` does not cut duplicated knowledge. Inspect policies and versions to share what is genuinely common.

### 27.3. Inheritance Can Be Replaced by Controlled Composition

If Standard and Express differ only by `priority`, one `ShipmentPort` with a priority-carrying plan works. If workflows and contracts differ completely, separate Strategies can still be justified. There is no rule that "composition always beats inheritance."

## 28. Metrics and Evidence Before Deciding

| Signal | Useful question | Limitation |
| --- | --- | --- |
| Count of paired subclasses | Is a 1:1 relationship enforced? | Class pairs may stem from external contracts |
| Classes added per kind change | Is there repetitive extension cost? | A new feature may legitimately need multiple modules |
| % similar code across mappers | Are mappers just forwarding? | Copied logic may differ by version/owner |
| `instanceof`/casts in factories | Is runtime type pairing error-prone? | Some frameworks require runtime types |
| Sites using `switch(kind)` | Is the discriminator scattered? | Policies with different responsibilities can still share a kind |
| Runtime registrations to update | Are there places prone to missed registration? | Plugin registries can be intentional contracts |
| Classes mocked per test | Does abstraction make tests cumbersome? | Integration tests need real graphs |
| Factory/mapper mismatch bugs | Is there real mismatch risk? | Not all bugs stem from inheritance |
| Domain↔adapter change coupling | Do boundaries keep changes local? | Public contract changes may touch multiple places |
| Factory churn | Does the factory have too many reasons to change? | Composition roots changing often is not necessarily bad |
| Latency/resource allocations | Does object creation have meaningful runtime cost? | Allocation tuning alone does not boost maintainability |
| Regression rate after adding kinds | Where are tests/contracts missing? | Needs root-cause analysis, not just bug counts |

A diagnostic card should record **the ticket and observed consequences**:

| Field | Example |
| --- | --- |
| Ticket | Add `SAME_DAY` |
| Existing hierarchies | DeliveryOption, Mapper, Executor |
| Changes driven by business | New plan, zone/SLA conditions, fulfillment port |
| Potentially redundant changes | Mappers just copying fields, executors differing only by priority |
| What does the factory currently manage? | Only switch/instantiate, no complex scope management |
| Risks if removed | Serializers using instanceof? ORM discriminators? |
| Candidate refactoring | Plan union + narrow mapper + execution service |
| What to preserve | Error codes, payloads, side-effect order, public DTOs |
| Tests needed | Map old/new, unknown kind, right port, retries/transactions |
| Tentative conclusion | Simplify formal class pairs; keep versioned adapters/readers |

## 29. Step-by-Step Safe Refactoring Workflow

### Step 1 — Pick a Real Change and Map It

Choose a ticket like "add SAME_DAY" or "change destination schema." Locate paired subclasses, factories, registries, mappers, serializers, and related consumers. Never start with the goal "delete every `extends`."

### Step 2 — Document Existing Contracts

Preserve inputs/outputs, error messages/codes, serializers, versions, side-effect ordering, capabilities, and permissions. If legacy code has bugs, separate bug fixes from structural changes so reviews stay clean.

### Step 3 — Evaluate Mappers by Responsibility Group

Classify pass-through mappers, version adapters, semantic mappers, projections, and mappers with I/O. Merge only where **contracts genuinely match**; preserve schema/validation boundaries.

### Step 4 — Evaluate Factories by Lifecycle and Configuration

Identify where clients/pools/transactions are created, request scopes, plugins, DI tokens, factory caching, and registrations. Do not delete a valuable composition root simply because `Factory` appears in several places.

### Step 5 — Add Characterization Tests

Verify every kind, unknown kinds, missing fields, correct targets/priorities, failure behaviors, unmutated inputs, and mapping errors. Include serializer, ORM, plugin, and event-replay tests where applicable.

### Step 6 — Migrate a Low-Risk Piece First

You can start with **pure mappers** for Standard/Express returning `DeliveryPlan` before altering workflows. Keep compatibility adapters for old consumers if needed.

### Step 7 — Separate Side Effects from Creation

Once plans are stable, route execution through ports/application use cases with clear contracts. Do not alter transaction boundaries, retries, or write timing without a separate requirement.

### Step 8 — Simplify Factory Wiring Where Appropriate

Replace per-subtype paired-class factories with a composition root creating services/handlers and mappers. If using a registry, verify full kind coverage at startup and avoid free-form string lookups.

### Step 9 — Migrate Callers and Protect Compatibility

UIs, controllers, batch jobs, workers, serialization, and API contracts may still use old classes. Migrate incrementally; for public SDKs or plugins, create a version/deprecation plan.

### Step 10 — Delete Classes That No Longer Hold Responsibility

Delete legacy subclasses/mappers/factories only once no consumers or historical data need them; never treat zero search hits for `new` as conclusive proof.

### Step 11 — Inspect the Diff and Re-Measure Impact

Verify that a column rename touches only mappers; a priority change touches only fulfillment; adding a kind does not miss registries. Judge gains by **clearer responsibilities and fewer unnecessary synchronized edits**, not merely remaining class count.

## 30. Common Mistakes

### Mistake 1 — Labeling a Smell Solely Because Class Names Pair Up

`XOption` and `XMapper` can coexist for persistence contracts. Read actual responsibilities and reasons to change.

### Mistake 2 — Deleting Mappers and Letting Domain Parse DB JSON Directly

External schemas can leak into entities, losing validation/versioning. Collapse pass-through classes while **keeping mapping boundaries**.

### Mistake 3 — Dropping Factories Without Checking Dependency Lifecycles

Factories may manage stateless singletons, request scopes, transactions, client pools, or plugin wiring. Never replace them with `new` scattered across callers if that breaks lifecycles.

### Mistake 4 — Replacing All Inheritance with One God Switch

A long `DeliveryEverythingService` containing mapping, pricing, warehouse, shipping, and notifications is no better than three small classes with clear boundaries.

### Mistake 5 — Registry Using Class Names Built from Untrusted Strings

Easy to omit validation, type pairing, and execution permissions. Use contract-backed allowlists/capabilities and startup checks.

### Mistake 6 — Using `any` to "Unify" Different Types

`const handlers: Record<string, any>` can hide mismatches between plans and executors. Use discriminated unions or typed interfaces with runtime validation.

### Mistake 7 — Ignoring `instanceof`, Serializers, and ORMs

Object literals do not carry prototypes. Domain refactoring can break hydration, dynamic imports, or plugins. Inventory consumers and write contract tests.

### Mistake 8 — Merging v1/v2 Mappers and Breaking Historical Data

Different schema versions may require separate logic. Do not drop legacy parsers while event replay or backups still depend on them.

### Mistake 9 — Changing Side-Effect Order While Simplifying Factories

Creating a shipment before saving has different failure behavior from recording an intent for a worker. That is an architectural change, not pure hierarchy cleanup.

### Mistake 10 — Adding a New Kind Yet Falling Back to STANDARD

Missing registration then creates shipments under the wrong SLA. Throw unsupported/configuration errors per contract; never silently swap delivery kinds.

### Mistake 11 — Creating a Strategy for Every Constant

If two executors differ only in `"NORMAL"`/`"FAST"`, a port taking priority can be clearer than three classes + registry. Pick Strategy when algorithms/dependencies genuinely differ.

### Mistake 12 — Letting Mappers Allocate Resources or Call APIs

Mapping rows to plans should ideally be pure data extraction and validation. If a mapper performs I/O, document its contract and test it; never let reading a record accidentally place a shipment.

### Mistake 13 — Putting Mutable Current-Request State into a New Singleton

Shared registries/services can be valid yet must never store process-wide mutable `currentTenant`/`currentOrder`. Pass data per request/command.

### Mistake 14 — Using Edited-File Count as the Sole Evidence

Adding a new delivery option can genuinely require editing fulfillment, APIs, docs, and policies. Distinguish **real contract changes** from **changes maintaining formal classes**.

### Mistake 15 — Skipping Mapper Tests Because They "Just Copy Fields"

Swapping `destination_id` wrongly can ship orders to the wrong address. Happy-path, empty-data, unknown-kind, and version tests are still essential.

### Mistake 16 — Deleting Legacy APIs/Constructors Immediately on Redesign

External consumers, background jobs, plugins, and historical data may still rely on them. Deprecation, compatibility adapters, and verification are required before removal.

## 31. Practice Exercises

### Exercise A — Three Paired Hierarchies

Every time `DeliveryOption` is added, `DeliveryMapper` and `DeliveryExecutor` must be added and a factory updated. All mappers simply copy 2–3 fields.

**Hint:** Worth investigating for Parallel Inheritance Hierarchies. Plan union + pure mapper + execution port may fit; verify frameworks/serialization and invariants before removing classes.

### Exercise B — Mappers Translating Historical Versions

`ExpressMapperV1` handles `destination_id`, while `ExpressMapperV2` reads `address.ref` and applies different weight-rounding rules.

**Hint:** Mappers carry real versioning/semantic responsibility. Keep per-version functions/modules with a dispatcher rather than deleting them to hit "fewer classes."

### Exercise C — Factory Creating a DB Pool

`DeliveryFactory` also creates a connection pool, injects policies/clocks into executors, and handles resource shutdown.

**Hint:** Do not delete the factory as redundant just because it has a switch. Protect resource lifecycles, composition roots, and scopes.

### Exercise D — Two Executors Differing Only by Priority

`StandardExecutor` and `ExpressExecutor` both call `ShipmentPort.createShipment`, differing only in `NORMAL`/`FAST`.

**Hint:** One executor using a priority-carrying plan, or one execution service with two clear cases, can be simpler than parallel inheritance.

### Exercise E — Plugins Adding Runtime Types

Partners register `ColdChainDeliveryOption` subclasses and mappers/handlers through a published SDK.

**Hint:** A closed union may not meet runtime extension requirements. Inspect contracts, plugin versions, security, and registration before deciding to keep an appropriate registry/factory.

### Exercise F — Removing Mappers Causes Domain to Know Schemas

`Order` now reads `row.delivery_type` and `row.destination_id` directly from the database.

**Hint:** May reduce class count while introducing Inappropriate Intimacy between domain and persistence. Keep the adapter/mapping boundary.

### Exercise G — Input Data Contains an Unknown Kind

The old factory threw `Unsupported delivery type`; the new registry defaults to the STANDARD handler when not found.

**Hint:** Dangerous behavioral change. Reject explicitly and test unknown kinds; never auto-pick another delivery option.

### Exercise H — Object Creation Triggers Side Effects

`ExpressExecutor`'s constructor calls the API to create a shipment. Refactoring turns it into an eager singleton at startup.

**Hint:** Could create a shipment at startup without an order/request. Separate construction from commands and protect async failures.

### Exercise I — ORM Uses Discriminators

`StandardDeliveryOption` and `ExpressDeliveryOption` are hydrated by an ORM by subclass; the team wants to replace everything with plain objects.

**Hint:** Check ORM mappings, schema migrations, queries, serialization, and `instanceof` consumers. You can keep inheritance inside the persistence adapter.

### Exercise J — Adding a New State to the Plan Union

The team adds `"SAME_DAY"` yet forgets to update the execution handler.

**Hint:** Use exhaustive switches/typed registries and startup coverage tests; never auto-fallback to EXPRESS when SLAs differ.

### Exercise K — Constructor Enforced an Invariant

`TimeSlotDelivery` rejected `start >= end`; the refactored version creates plain object literals with no validation.

**Hint:** An invariant was lost. Move validation into a factory function or domain boundary and test invalid inputs.

### Exercise L — Two Same-Suffixed Classes with Different Responsibilities

`PaymentDtoMapper` and `PaymentPolicyMapper` both have `map`, yet one converts API JSON and the other maps risk classifications.

**Hint:** Not a parallel hierarchy just because method names match. Distinguish inputs/outputs and reasons to change.

### Exercise M — Four Places Have Switches

Mapper, executor, presenter, and API serializer all `switch(kind)`. The team wants to merge them all into `DeliveryManager`.

**Hint:** Those may be legitimate independent responsibilities; centralize shared decisions while keeping presentation/persistence/fulfillment boundaries. A God Object merely changes the form of coupling.

### Exercise N — Migrating from API v1 to v2

API v1 uses `destination_id`; v2 uses `pickup_store_id` for pickups. Queues still hold unprocessed v1 events.

**Hint:** Do not delete the v1 parser while backlogs/replays remain; use versioned mapping and test both contracts.

### Exercise O — No Concrete Bugs, Stable System

Two hierarchies have three classes each, change rarely, and every mapper has dedicated validation duties.

**Hint:** Refactoring is not mandatory. Weigh benefits against expected changes, risks, and costs—not against a "maximum subclasses" threshold.

### Exercise P — Replacing with a Shared Mutable Factory

The new factory keeps `currentOrderId` on a singleton so executors do not need parameters.

**Hint:** Disguised Global Data risking cross-request contamination. Pass `orderId` via plans/commands and keep shared services stateless.

## 32. Pre-Completion Checklist

- [ ] Identified **all hierarchies running in pairs** and where they are instantiated/registered.
- [ ] Know the real business reason to change for each mapper, factory, and executor.
- [ ] Distinguished formal pass-through wrappers from adapters with schema/version duties.
- [ ] Checked whether mappers perform validation, unit conversion, fallbacks, historical reads, or side effects.
- [ ] Know whether the factory manages DI, scope, caching, resource lifecycles, or only calls constructors.
- [ ] Avoided deleting the composition root only to scatter dependencies across callers.
- [ ] Avoided letting the domain parse raw JSON/DB solely to eliminate mapper classes.
- [ ] Checked whether mapper/plan/executor relationships are truly **1:1** or N:1/1:N.
- [ ] Have characterization tests before altering structures.
- [ ] Protected invalid inputs, unknown kinds, missing registrations, and error codes.
- [ ] Reviewed `instanceof`, decorators, ORMs, DI tokens, and serialization before removing subclasses.
- [ ] Kept v1/v2 separated if historical data still must be read.
- [ ] Preserved domain invariants previously guarded by constructors.
- [ ] Separated pure mapping/planning from side-effecting commands.
- [ ] Avoided altering transaction, retry, or idempotency order while refactoring hierarchies.
- [ ] Avoided creating mutable singletons holding per-request data.
- [ ] Used unions/typed registries/exhaustiveness where variants are closed and beneficial.
- [ ] Kept dedicated Strategies/handlers when behavioral and dependency differences are real.
- [ ] Avoided creating a MegaMapper, God Factory, or God Executor solely to reduce class count.
- [ ] Checked plugins/runtime extensions before locking down a closed set of kinds.
- [ ] Checked external APIs/consumers, events, and compatibility before deleting old interfaces.
- [ ] Evaluated success by **reducing unnecessary synchronized edits**, not merely LOC/class counts.

## 33. Summary

**Parallel Inheritance Hierarchies warrant investigation when every new variant forces multiple class/mapper/executor hierarchies to change in pairs without adding independent responsibilities.** Yet a mapper can be a valuable schema boundary and a factory can be the sole place managing dependencies, scopes, or compatible product families. Therefore, sound decisions must start from **evaluating mappers and object-creation mechanisms**, before choosing how to simplify.

In the delivery example, when subclasses merely carry data and mappers merely copy fields, a **`DeliveryPlan` discriminated union**, narrow validating mapper, and capability-based execution service/handlers can cut formal classes. When mappers carry historical versions, factories serve plugins, or executors hold distinct algorithms, **keeping those boundaries can be more accurate**. Use change history, contract tests, consumer inventories, and side-effect checks to ensure refactoring lowers coupling without sacrificing invariants or compatibility.
