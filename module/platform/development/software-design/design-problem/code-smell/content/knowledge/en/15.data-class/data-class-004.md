# Encapsulating State to Protect Valid Data

**Data Class** (a class containing mostly data) is a code smell worth investigating when an object has many fields and getters/setters, yet **the rules deciding how that data may be changed are scattered across other classes**. It can lead to *Feature Envy* (services deeply manipulating another object's data), *Duplicate Code* (multiple callers repeating checks), or *Shotgun Surgery* (changing one invariant requires editing many places).

Crucially, **not every class holding only data is wrong**. DTOs, response schemas, import/export records, analytics data, or intermediate persistence structures can be intentionally designed without business methods. The problem arises when an object **is expected to represent domain state**, yet allows callers to create invalid states.

Within the **Data Class** chapter of the Code Smell module, this lesson focuses on moving **the responsibility of protecting invariants** back to the right object, rather than merely adding `private`, getters, and setters for appearances. Before refactoring, gather evidence from business context, tests, write paths, and maintenance cost instead of mechanically applying a rule that all data must become an object-oriented entity.

After this lesson, you will be able to:

- Identify cross-field invariants and valid state transitions.
- Detect write paths that can bypass validation, even when fields are marked `private`.
- Design APIs around **business actions** instead of per-field setters.
- Separate responsibilities across domain objects, application services, DTOs, and databases.
- Verify that refactoring preserves allowed behavior and actively blocks invalid states.

## 1. Recognizing Responsibility Placed Far from Data

Consider an object representing an event's seat inventory:

```ts
type InventoryStatus = "open" | "closed";

class SeatInventoryData {
  held = 0;
  sold = 0;
  status: InventoryStatus = "open";

  constructor(public capacity: number) {}
}
```

The object has enough data to know how many seats remain. Yet nothing prevents:

```ts
const inventory = new SeatInventoryData(10);
inventory.held = 12;       // Holding more than total seats.
inventory.sold = -3;       // Sold seats cannot be negative.
inventory.status = "closed";
inventory.held += 1;       // Still able to change seat count after closing.
```

An external service might add checks before writing, yet **another caller can still write directly**. If controllers, cron jobs, and handlers each know how to update `held` or `sold`, rules become scattered; each place can omit a check or update in a different order.

You can diagnose the issue with three questions:

1. **What must always be true of this object?** For example, held plus sold seats must not exceed capacity.
2. **Who can change that?** Every caller via unrestricted getters/setters, or only validated actions?
3. **Where must edits happen when a rule changes?** Is there a single responsible owner, or must multiple services be audited?

| Observed symptom | Risk to verify | Useful evidence |
| --- | --- | --- |
| `setHeld` and `setSold` called separately from many places | Intermediate or final state is invalid | Call sites, error paths, tests |
| Service reads many fields of `SeatInventoryData` to decide | Possible *Feature Envy* and misplaced responsibility | Use-case diagrams, change history |
| Same `held + sold <= capacity` condition repeated in controller and job | Easy divergence when policy changes | Search for condition variants, bug reports |
| Method mutates `status` directly | Bypasses state-transition rules | State tests, operational bugs |
| DTO only has fields to return from an API | Not yet a sign of flawed design | Determine if this is a transport object or domain object |

A code smell is not a guaranteed verdict. If it is only a data copy for display, public properties may fit. If it is the **authoritative source of domain state**, invariants must be actively protected.

## 2. Defining Invariants and Lifecycle Before Rewriting the Class

The example continues with event seat inventory using these **lesson-assumed rules**:

1. `capacity` is a positive JavaScript safe integer, immutable over the instance's lifetime.
2. `held` and `sold` are non-negative integers.
3. **Total invariant:** `held + sold <= capacity`. Available seats to hold are `capacity - held - sold`.
4. An `open` inventory allows holding `holdSeats(n)`, confirming held seats as sold `confirmHeld(n)`, and releasing held seats `releaseHeld(n)`, where `n` is a positive integer.
5. Cannot hold more than available seats; cannot confirm or release more than held seats.
6. Can only `close()` when no held seats remain. Once `closed`, no mutations or reopening exist in this example.
7. An invalid operation must **throw an error and leave state unchanged**; never perform a partial update before throwing.

This is not a complete ticketing model: the example omits individual hold IDs, hold expiration, refunds, ticket cancellations, or concurrent bookings. Real systems must specify those use cases before building the implementation model.

| Concept | Example | Owner |
| --- | --- | --- |
| **Precondition** | `holdSeats(2)` requires `open` status and enough seats | `holdSeats` action |
| **Invariant** | `held + sold <= capacity` after every successful operation | `SeatInventory` |
| **Postcondition** | `confirmHeld(2)` decreases held by 2 and increases sold by 2 | `confirmHeld` action |
| **State transition** | `open → closed` only when held equals 0 | `close` |
| **Cross-request constraint** | Two requests must not hold beyond capacity together | Transaction / concurrency boundary |

The last point is critical: an in-memory correct object **does not solve concurrent contention in the database by itself**. We will distinguish these two protection levels later.

## 3. Before Refactoring: Behavior Lives in External Functions

To highlight the risk, suppose teams wrote reasonably complete business functions, yet the object still left all fields externally mutable. We add validation helpers:

```ts
function requirePositiveSeats(seats: number): void {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("INVALID_SEAT_COUNT");
  }
}

function requireOpen(status: InventoryStatus): void {
  if (status !== "open") {
    throw new Error("INVENTORY_CLOSED");
  }
}

type InventorySnapshot = Readonly<{
  capacity: number;
  held: number;
  sold: number;
  available: number;
  status: InventoryStatus;
}>;

class SeatInventoryBefore {
  held = 0;
  sold = 0;
  status: InventoryStatus = "open";

  constructor(public capacity: number) {
    requirePositiveSeats(capacity);
  }
}

function holdSeatsBefore(inventory: SeatInventoryBefore, seats: number): void {
  requireOpen(inventory.status);
  requirePositiveSeats(seats);
  const available = inventory.capacity - inventory.held - inventory.sold;
  if (seats > available) {
    throw new Error("NOT_ENOUGH_SEATS");
  }
  inventory.held += seats;
}

function confirmHeldBefore(
  inventory: SeatInventoryBefore,
  seats: number
): void {
  requireOpen(inventory.status);
  requirePositiveSeats(seats);
  if (seats > inventory.held) {
    throw new Error("NOT_ENOUGH_HELD_SEATS");
  }
  inventory.held -= seats;
  inventory.sold += seats;
}

function releaseHeldBefore(
  inventory: SeatInventoryBefore,
  seats: number
): void {
  requireOpen(inventory.status);
  requirePositiveSeats(seats);
  if (seats > inventory.held) {
    throw new Error("NOT_ENOUGH_HELD_SEATS");
  }
  inventory.held -= seats;
}

function closeInventoryBefore(inventory: SeatInventoryBefore): void {
  requireOpen(inventory.status);
  if (inventory.held !== 0) {
    throw new Error("UNRESOLVED_HOLDS");
  }
  inventory.status = "closed";
}

function snapshotBefore(inventory: SeatInventoryBefore): InventorySnapshot {
  return {
    capacity: inventory.capacity,
    held: inventory.held,
    sold: inventory.sold,
    available: inventory.capacity - inventory.held - inventory.sold,
    status: inventory.status,
  };
}
```

These functions work correctly when called per contract. The problem is that **nothing forces all write paths to go through them**:

```ts
const data = new SeatInventoryBefore(10);
holdSeatsBefore(data, 4);
confirmHeldBefore(data, 2);
// Valid state: held=2, sold=2, available=6.

// Any caller can still bypass the validation functions:
data.held = 9;
// held + sold = 11 > capacity = 10.
```

In the example, we intentionally made fields public to expose the problem. If a real system only uses those fields to **deserialize a record**, while all business flows have verified boundaries of their own, there is not enough basis to insist on changing the architecture. Assess **what role** the object plays and **which paths truly own decisions**.

## 4. After Refactoring: Private State, Action-Oriented API

We move hold, confirm, release, and close operations **into the same object that owns the seat counts**. Instead of exposing `setHeld` or `setSold`, the object accepts only business-meaningful intents and decides itself whether they are valid.

The version below uses **JavaScript `#` private fields**, not merely the TypeScript compile-time `private` keyword. `InventoryStatus`, `InventorySnapshot`, and the helpers `requirePositiveSeats` and `requireOpen` are as declared earlier.

```ts
class SeatInventory {
  #capacity: number;
  #held = 0;
  #sold = 0;
  #status: InventoryStatus = "open";

  constructor(capacity: number) {
    requirePositiveSeats(capacity);
    this.#capacity = capacity;
  }

  get availableSeats(): number {
    return this.#capacity - this.#held - this.#sold;
  }

  holdSeats(seats: number): void {
    this.requireOpen();
    requirePositiveSeats(seats);
    if (seats > this.availableSeats) {
      throw new Error("NOT_ENOUGH_SEATS");
    }

    // Update after all conditions have been checked.
    this.#held += seats;
  }

  confirmHeld(seats: number): void {
    this.requireOpen();
    requirePositiveSeats(seats);
    if (seats > this.#held) {
      throw new Error("NOT_ENOUGH_HELD_SEATS");
    }

    // Single business operation updates two related fields.
    this.#held -= seats;
    this.#sold += seats;
  }

  releaseHeld(seats: number): void {
    this.requireOpen();
    requirePositiveSeats(seats);
    if (seats > this.#held) {
      throw new Error("NOT_ENOUGH_HELD_SEATS");
    }
    this.#held -= seats;
  }

  close(): void {
    this.requireOpen();
    if (this.#held !== 0) {
      throw new Error("UNRESOLVED_HOLDS");
    }
    this.#status = "closed";
  }

  snapshot(): InventorySnapshot {
    return {
      capacity: this.#capacity,
      held: this.#held,
      sold: this.#sold,
      available: this.availableSeats,
      status: this.#status,
    };
  }

  private requireOpen(): void {
    requireOpen(this.#status);
  }
}
```

Workflow usage:

```ts
const inventory = new SeatInventory(10);
inventory.holdSeats(4);
inventory.confirmHeld(2);
inventory.releaseHeld(2);
inventory.close();

console.log(inventory.snapshot());
// {
//   capacity: 10,
//   held: 0,
//   sold: 2,
//   available: 8,
//   status: "closed"
// }

// inventory.confirmHeld(1); // Throws INVENTORY_CLOSED
// inventory.held = 5;        // No such public property exists.
```

What changed is not **method count** or **line count**. The decision “is holding more seats valid?” now belongs to `SeatInventory.holdSeats`; the decision moving held to sold belongs to `confirmHeld`. Callers no longer manually execute `held -= seats` then `sold += seats` in different locations.

### Why Does `confirmHeld` Need One Unified Action?

Consider confirming 2 out of 4 held seats. This is **a single business intent** with a postcondition:

```text
Before: capacity=10, held=4, sold=0, available=6
Action: confirmHeld(2)
After:  capacity=10, held=2, sold=2, available=6
```

With two setters `setHeld(2)` and `setSold(2)`, a caller could invoke only one or pass mismatched values; between the two statements, a temporary snapshot could also reflect invalid logic. In the new design, a single call means **moving 2 seats from held to sold**, and the object updates the related fields together.

Inside a synchronous JavaScript instance, the body of `confirmHeld` contains no `await` or calls that could execute external code between the two assignments. Thus, given valid inputs and a valid initial invariant, the operation finishes in a valid state. This is **in-memory** reasoning, not a transactional guarantee when two processes update a database simultaneously.

### Inspecting Invariant Protection Paths

| Entry point | What is checked | State on success |
| --- | --- | --- |
| `new SeatInventory(capacity)` | Capacity is a positive safe integer | `held=0`, `sold=0`, `open` |
| `holdSeats(n)` | Open inventory, `n` positive integer, `n <= available` | Increases held, does not exceed capacity |
| `confirmHeld(n)` | Open inventory, `n` positive integer, `n <= held` | Decreases held, increases sold by the same amount |
| `releaseHeld(n)` | Open inventory, `n` positive integer, `n <= held` | Decreases held |
| `close()` | Open inventory, no remaining holds | Status `closed` and held equals 0 |
| `snapshot()` | Read-only | Returns a value copy, exposes no write capability |

When constructed properly, `held + sold <= capacity <= Number.MAX_SAFE_INTEGER`. Therefore, adding in `holdSeats` and transferring between held and sold in `confirmHeld` cannot overflow safe integers; `n` is already bounded by available or held. This illustrates how **well-designed invariants** let us reason about arithmetic safety.

## 5. Getters, Setters, and Snapshots: What Is Actually Protected?

**Turning public fields into `private` and then generating unrestricted getters/setters is rarely good encapsulation.**

```ts
class WeakInventory {
  private held = 0;
  private sold = 0;

  setHeld(held: number): void {
    this.held = held;
  }

  setSold(sold: number): void {
    this.sold = sold;
  }
}

const weak = new WeakInventory();
weak.setHeld(-100); // Still breaks the invariant.
```

Even if each setter checks for non-negative values, together they can still push `held + sold` past `capacity` because **the invariant spans multiple fields**. Pushing checking responsibilities back onto services calling setters returns us to the original Data Class problem.

Getters are different: **reading does not inherently break invariants**, yet care is needed when returning mutable objects or collections:

```ts
type SeatHold = { reservationId: string; seats: number };

class LeakyHolds {
  private holds: SeatHold[] = [
    { reservationId: "r-1", seats: 2 },
  ];

  getHolds(): ReadonlyArray<SeatHold> {
    return this.holds;
  }
}

const holds = new LeakyHolds();
const view = holds.getHolds();
// A cast or plain JavaScript can still mutate the element:
(view[0] as SeatHold).seats = -20;
```

`ReadonlyArray` only prevents certain statements during TypeScript type-checking; it provides no runtime protection and does not guard **mutable child objects**. Safe options when returning collections include creating fresh snapshots, copying deeply enough for the data structure, or offering read-only APIs that do not leak internal references. Avoid mechanical deep-copying when objects are huge or contain identity-sensitive data; choose appropriate boundaries.

In `SeatInventory`, `snapshot()` returns a new object containing only `number` and string status values. Callers can mutate their copy in JavaScript if cast, without touching private fields. If the snapshot itself must be immutable at runtime, you can freeze it, though that is an **additional contract** rather than required to protect internal state here.

## 6. Comparing Before and After by Responsibility and Dependencies

| Perspective | Before: `SeatInventoryBefore` | After: `SeatInventory` |
| --- | --- | --- |
| Data ownership | Public fields | Internal `#` private fields |
| Rule ownership | External `holdSeatsBefore`, `confirmHeldBefore` functions | Methods on the object itself |
| Can callers bypass validation? | Yes: mutate fields directly | No, via the defined public API |
| One operation updating two fields | Caller/external function must coordinate | `confirmHeld` performs a single action |
| Reading data | Direct access or helper | Semantically read-only snapshot |
| Where policy changes | Must audit multiple functions and write sites | Primary boundary sits in `SeatInventory` |
| Cost | Simple for transport and small scripts | Adds domain behavior/type, requires lifecycle management |

Reasonable dependency graph after separating responsibilities:

```mermaid
flowchart TD
  A["HTTP / CLI / message handler"] --> B["Application service"]
  B --> C["SeatInventory: domain invariants"]
  B --> D["Repository: load/save + concurrency"]
  E["External data: JSON/DB"] --> F["Parser / mapper"]
  F --> B
  C --> G["InventorySnapshot: read-only view"]
```

Handlers and application services authenticate users, select events, load inventory, call `holdSeats`, save changes, and return results. The domain object needs no knowledge of HTTP, SQL, or vendor error codes. This reduces *Feature Envy* without turning the domain object into a “God Object” doing everything.

## 7. Characterization Tests: Protecting Behavior and Exposing Invalid Write Paths

For existing systems, write **characterization tests** capturing current behavior across valid paths before changing structure. Then use the same scenarios to verify the new version. Tests must verify **post-operation state**, not merely whether a method throws.

Below uses Vitest. Assume the classes, types, and functions above are declared in the same test module or appropriately imported. We create an adapter for the old path so tests share one interface, while the new version natively provides those actions:

```ts
import { describe, expect, it } from "vitest";

type InventoryActions = {
  holdSeats(seats: number): void;
  confirmHeld(seats: number): void;
  releaseHeld(seats: number): void;
  close(): void;
  snapshot(): InventorySnapshot;
};

function beforeAdapter(capacity: number): InventoryActions {
  const data = new SeatInventoryBefore(capacity);
  return {
    holdSeats: (seats) => holdSeatsBefore(data, seats),
    confirmHeld: (seats) => confirmHeldBefore(data, seats),
    releaseHeld: (seats) => releaseHeldBefore(data, seats),
    close: () => closeInventoryBefore(data),
    snapshot: () => snapshotBefore(data),
  };
}

const variants: Array<{
  name: string;
  create: (capacity: number) => InventoryActions;
}> = [
  { name: "before: operations via external functions", create: beforeAdapter },
  { name: "after: operations owned by object", create: (n) => new SeatInventory(n) },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("initializes state and available seats correctly", () => {
      const inventory = variant.create(10);
      expect(inventory.snapshot()).toEqual({
        capacity: 10,
        held: 0,
        sold: 0,
        available: 10,
        status: "open",
      });
    });

    it("holds, confirms, and releases without altering total capacity", () => {
      const inventory = variant.create(10);
      inventory.holdSeats(4);
      inventory.confirmHeld(2);
      inventory.releaseHeld(1);

      expect(inventory.snapshot()).toEqual({
        capacity: 10,
        held: 1,
        sold: 2,
        available: 7,
        status: "open",
      });
    });

    it("does not hold beyond remaining seats", () => {
      const inventory = variant.create(5);
      inventory.holdSeats(4);
      const before = inventory.snapshot();

      expect(() => inventory.holdSeats(2))
        .toThrow("NOT_ENOUGH_SEATS");
      expect(inventory.snapshot()).toEqual(before);
    });

    it("does not confirm or release more than held seats", () => {
      const inventory = variant.create(5);
      inventory.holdSeats(1);
      const before = inventory.snapshot();

      expect(() => inventory.confirmHeld(2))
        .toThrow("NOT_ENOUGH_HELD_SEATS");
      expect(() => inventory.releaseHeld(2))
        .toThrow("NOT_ENOUGH_HELD_SEATS");
      expect(inventory.snapshot()).toEqual(before);
    });

    it("rejects non-integer or non-positive values", () => {
      const inventory = variant.create(5);
      const before = inventory.snapshot();

      expect(() => inventory.holdSeats(0))
        .toThrow("INVALID_SEAT_COUNT");
      expect(() => inventory.holdSeats(1.5))
        .toThrow("INVALID_SEAT_COUNT");
      expect(() => inventory.holdSeats(Number.NaN))
        .toThrow("INVALID_SEAT_COUNT");
      expect(inventory.snapshot()).toEqual(before);
    });

    it("closes only when no held seats remain", () => {
      const inventory = variant.create(4);
      inventory.holdSeats(2);
      const before = inventory.snapshot();

      expect(() => inventory.close()).toThrow("UNRESOLVED_HOLDS");
      expect(inventory.snapshot()).toEqual(before);

      inventory.releaseHeld(2);
      inventory.close();
      expect(inventory.snapshot().status).toBe("closed");
      expect(() => inventory.holdSeats(1)).toThrow("INVENTORY_CLOSED");
      expect(() => inventory.close()).toThrow("INVENTORY_CLOSED");
    });

    it("initial capacity must be a positive integer", () => {
      expect(() => variant.create(0)).toThrow("INVALID_SEAT_COUNT");
      expect(() => variant.create(-1)).toThrow("INVALID_SEAT_COUNT");
      expect(() => variant.create(2.5)).toThrow("INVALID_SEAT_COUNT");
    });
  });
}
```

These tests produce **the same results** in both versions because they only exercise defined valid functions/actions. They record seat counts, exceptions, and the requirement that “failed operations leave state unchanged.”

However, the pre-refactoring design also had **an extra unguarded write path**. This can be verified separately:

```ts
it("old version allows callers to create invalid state", () => {
  const old = new SeatInventoryBefore(10);
  old.held = 11;
  expect(old.held + old.sold).toBeGreaterThan(old.capacity);
});

it("mutating the new version snapshot does not alter the object", () => {
  const current = new SeatInventory(10);
  const copy = current.snapshot();
  (copy as { held: number }).held = 11;

  expect(current.snapshot().held).toBe(0);
  expect(current.availableSeats).toBe(10);
});
```

This helps distinguish two goals: **preserving valid behavior** and **blocking invalid states previously reachable through public write paths**. The second goal is an **intentional contract tightening**; if external code relied on directly mutating fields to fix data, the refactoring impacts those callers. Never describe data-access narrowing as “completely equivalent” without auditing actual usage.

In a real system, add tests for persistence load/save, serialize/deserialize, concurrent requests, and access-control effects. These illustrative tests do not prove all runtime scenarios are equivalent and perform no I/O.

## 8. Distinguishing Domain Objects from DTOs, Records, and ORM Models

A class **having little behavior does not equate to a code smell**. Before moving logic into an object, distinguish roles:

| Role | Example | What matters most |
| --- | --- | --- |
| **Domain object / aggregate** | `SeatInventory` decides holds, sales, closing | Guards invariants and allowed lifecycle |
| **DTO / API response** | `InventorySnapshot` carries data outward | Contract shape, serializability, does not own transition rules |
| **Persistence record** | Columns `capacity`, `held`, `sold`, `status` from DB | Accurate data mapping and storage integrity |
| **Read model / projection** | Seat statistics across multiple events | Querying, display, reporting; can be read-only |
| **Input command** | `{ eventId, seats }` received from HTTP | Parsing shape, caller permissions, translating into valid actions |

A DTO like the following can fulfill its job completely:

```ts
type SeatInventoryResponse = {
  eventId: string;
  capacity: number;
  held: number;
  sold: number;
  available: number;
  status: InventoryStatus;
};
```

There is no need to create a `SeatInventoryResponseManager` just to add getters/setters for JSON output fields. Yet **never use a mutable DTO as the source of domain state** while expecting every service to remember invariants. A clean boundary can be: parse input → load or create valid entity → invoke action → persist → map snapshot to DTO.

### TypeScript Types Do Not Replace Runtime Validation

Type `number` can hold `NaN`, `Infinity`, negative numbers, or decimals; an `InventoryStatus` union can be bypassed via untrusted JSON or casts. Functions like `requirePositiveSeats` guard **values arriving from inputs**; API parsers must still validate structure and handle errors appropriately.

If using an ORM to reconstruct objects, do not let the ORM freely assign private fields while skipping checks. You need a **validated rehydration mechanism** or mapping through a factory designed to reload persisted state. The example's new-inventory constructor always sets held/sold to 0, so it **cannot** be used as-is to restore an inventory with existing sales while preserving historical data. Rehydration must verify `held + sold <= capacity` and `closed` status per contract, and explicitly handle legacy invalid data.

## 9. Object Invariants Do Not Replace Transactions and Authorization

**Protecting state in memory** and **protecting state system-wide** are related yet distinct requirements.

### Two Concurrent Requests Can Still Oversell Seats

Suppose the database holds `capacity=10, held=0, sold=8`. Requests A and B simultaneously load that record into two separate instances:

```text
Time           Request A                     Request B
T0             Reads sold=8, available=2     Reads sold=8, available=2
T1             holdSeats(2) -> held=2        holdSeats(2) -> held=2
T2             Saves record from A           Saves record from B
Outcome        Each object is valid on its own, yet requests can overwrite each other
```

Two objects share no in-memory state. Relying solely on `private` and validation inside the entity **cannot prevent lost updates**. If both requests reported holding seats successfully, the final record might reflect only one hold: the system promised more seats than remain stored.

Options to consider include optimistic locking with a `version`, transactions with conditional updates, row locks, or atomic database operations. The exact approach depends on the storage engine and ticketing workflow. Do not pick a concurrency mechanism arbitrarily just because the class was extracted; test genuine concurrent scenarios.

### Authorization Also Sits Outside Internal Invariants

`SeatInventory.holdSeats(2)` can verify seat availability and open status, yet **does not know** whether the requester is authorized to hold seats for that event. Application services typically must authenticate, check per-customer limits, look up ticket pricing, enforce idempotency, and persist within a transaction before confirming to the user.

A flow might look like:

```text
HTTP request { eventId, seats }
       │
       ▼
Input boundary
  - Validate seats type and format
  - Authenticate user / check permissions
       │
       ▼
Application service
  - Load SeatInventory and version
  - Call inventory.holdSeats(seats)
  - Save with version check / transaction
       │
       ▼
Return result after successful commit
```

In the example, the domain entity is responsible for protecting seats and inventory lifecycle, **not directly sending emails, querying SQL, or processing payments**. Pushing all I/O into the entity can shift the smell from Data Class to Large Class or couple invariant tests to infrastructure.

### Moving Rules into an Object Does Not Mean Validation Exists at Only One Layer

Input validators and database constraints may check some conditions that look **structurally identical** yet serve different purposes: the input layer guards untrusted data boundaries, the domain object guards state transitions, and the database preserves integrity across multiple writers or concurrent requests. Having checks across layers is not automatically bad *Duplicate Code*; distinguish **unowned duplicated domain knowledge** from **defense at independent boundaries**.

## 10. Mistakes When Fixing a Data Class

### 10.1. Replacing Public Fields with a Batch of Setters

`setHeld` and `setSold` do not express the business action “confirm held seats” and easily break cross-field consistency. Choose intent-revealing methods like `confirmHeld` with clear preconditions and postconditions.

### 10.2. Moving All Logic into the Object and Creating a God Object

Placing payments, SMS sending, seat-map placement, revenue reporting, admin permissions, and ticket pricing formulas inside `SeatInventory` gives the object too many reasons to change. Proper encapsulation means **placing invariants with the data owner**, not pulling every use case into one class.

### 10.3. Exposing Mutable Collections via Getters

`ReadonlyArray<T>` or `Readonly<T>` are helpful compile-time tools, yet they do not lock references at runtime. If callers can mutate nested objects, invariants can break. Consider snapshots, intentional copies, immutable structures, or APIs returning only needed values.

### 10.4. Moving Responsibility While Keeping Two Sources of Truth

If `SeatInventory` holds `#sold` while the application service also maintains `cachedSold` and updates it independently, the two values can drift. Establish the single source of truth, when caches update, and consistency bounds. If using a read model or cache, treat it as a **derived copy with its own lifecycle**, not an arbitrary place to record domain state.

### 10.5. Silently Altering Legacy Behavior During Refactoring

Suppose old code **allowed** closing inventory while seats were still held and automatically cancelled all holds. The example's new design throws `UNRESOLVED_HOLDS` instead of cancelling. That is a **business behavior change**; the two versions cannot be called equivalent. Before modifying, confirm requirements, write characterization tests for legacy behavior, and align the new policy with business owners.

Similarly, if legacy code treated holding 0 seats as a no-op, switching to throwing `INVALID_SEAT_COUNT` must be treated as a contract change for those callers. Do not write tests solely for new behavior and assume legacy consumers are unaffected.

### 10.6. Exposing Internal Storage Details Through the Public API

`setStatus("closed")` exposes column representation rather than business operations; when adding a `paused` state, many callers must adjust. `close()` centralizes the meaning of the state transition. Still, a system needing an admin API to recover accidentally closed events may need an additional action; the design should model that exact use case rather than reopening unrestricted setters.

### 10.7. Assuming an Immutable Object Suffices Against Concurrency

Value objects and private state preserve the validity of each instance; two instances on two servers can still overwrite each other. Transactions, versioning, or appropriate consistency mechanisms are required. Avoid confusing *atomicity of a synchronous call within one instance* with *atomicity of multiple changes across a network/database*.

### 10.8. Forcing DTOs to Carry Full Business Methods

DTOs serving serialization can expose public data with no methods at all. Turning every response into a complex entity makes APIs awkward and adds unnecessary domain coupling. Judge by **the role of the structure**, not merely its lack of behavior.

## 11. Evidence-Driven Refactoring Process

An evidence-backed workflow from Data Class to domain object can include:

1. **Confirm the class's purpose.** Is it a DTO, persistence record, projection, or an object truly representing business state? Do not enrich data-transport classes just because of the “Data Class” name.
2. **Document invariants and valid states.** List per-field rules, cross-field constraints, state transitions, and postconditions when an operation fails. Consult business owners on unclear cases.
3. **Find all write paths.** Inspect setters, constructors, ORMs, generated code, scripts, controllers, jobs, JSON mappings, and callers able to mutate collections. Static search is a clue, not full coverage of dynamic paths.
4. **Record current behavior with tests.** Include happy paths, boundaries, errors, state transitions, serialization, and callers relying on public fields. Flag invalid write paths to block as intentional changes.
5. **Design an intent-revealing API.** Choose actions like `holdSeats` or `confirmHeld` over field updates. Move rules needing internal data to the owner, and keep multi-object policies in appropriate services.
6. **Migrate call flows incrementally.** Temporary facades/adapters can forward legacy callers within controlled bounds. Do not let validation-bypassing APIs survive indefinitely.
7. **Narrow write capability.** Make fields private, stop returning mutable references, and prevent frameworks from reconstructing objects while bypassing invariants. Consider snapshots/read models for read-only consumers.
8. **Ensure persistence and concurrency.** Design mappers/rehydration for stored data, verify optimistic locking or transactions where needed; preserve authorization and API contracts.
9. **Compare results and change scope.** Check before/after tests, edit points when rules change, duplicated conditions, readability, and misuse risk. If the new object holds more responsibility than necessary, revisit boundaries.

Not every step needs equal investment for a small class in a simple app; however, when data involves money, seats, quotas, or critical permissions, proving invariants and write paths pays off far more than counting getters and setters.

### Evaluating with Metrics Without Imposing Thresholds

| Metric / sign | May suggest | Cannot conclude from it alone |
| --- | --- | --- |
| Many getters/setters, few business methods | May just be carrying data | A DTO can have this exact shape and be completely right |
| Multiple places mutating the same field | Data lacks an owner or serves multiple use cases | Every mutation site is wrong or belongs in one class |
| Repeated `held + sold <= capacity` condition | Possible duplication of a business invariant | DB and domain checks are always needless code duplication |
| Bug history of negative/over-capacity seats | Evidence that state needs protection | Private fields alone fix concurrency or historical data |
| Adding a rule requires editing many callers | Shotgun Surgery risk | Extracting a class is guaranteed to be optimal |
| Invariant tests run without a DB | Domain boundary may have become clearer | Integration/concurrency tests are unnecessary |

Measures like line count, LCOM, public field count, and test coverage help prioritize areas to inspect. They do not replace asking about **true responsibility**, business rules, and actual behavior in use.

## 12. Code-Reading and Discussion Exercises

### Scenario A — A Setter “Already Has Validation”

A class holds `capacity`, `held`, and `sold`, with separate setters for each field. Each setter checks that the value is a non-negative integer. A caller runs sequentially:

```ts
// Existing capacity: 10, held=6, sold=2.
// Caller wants to convert 4 held seats to sold.
data.setHeld(2);
data.setSold(6);
```

**Question:** Why is checking non-negative values in each setter still insufficient? What happens if one call fails midway?

Hint: the cross-field invariant is `held + sold <= capacity` and the true intent is **confirming 4 seats**. Two setters only see isolated new values, neither proving a valid transition nor committing atomically. A `confirmHeld(4)` action can check held seats and update completely inside the object. When saving to a database, transactions must also be handled.

### Scenario B — A Data-Only DTO

The frontend receives a response:

```ts
type InventoryCardDto = {
  eventTitle: string;
  availableSeats: number;
  soldSeats: number;
};
```

**Question:** Does this DTO need to become an `InventoryCard` class with `holdSeats` and `confirmHeld`?

Hint: no. This is a **read projection** for display, not the decision-maker for seat state transitions. Business actions must go through use cases and real entities, never computed directly from potentially stale UI data.

### Scenario C — Service Method Reading Many Fields

An application service contains:

```ts
function canHoldMore(data: SeatInventoryBefore, seats: number): boolean {
  return (
    data.status === "open" &&
    seats > 0 &&
    data.held + data.sold + seats <= data.capacity
  );
}
```

**Question:** Is this conclusive proof of Feature Envy that warrants Move Method immediately?

Hint: it is a **signal** that logic knows internal data, yet not conclusive alone. Check real responsibilities, call sites, and bugs. Availability checks can move into `SeatInventory` to prevent bypass. However, if the service also checks user quotas or purchasing rights, that part should not be pushed into inventory. Note also that `held + sold + seats` must be evaluated against safe integer bounds; using protected `available` is often easier to reason about.

### Scenario D — Restoring Historical Data

A database record has `capacity=10`, `held=4`, `sold=8`. The new system has a factory verifying `held + sold <= capacity` and rejects that record.

**Question:** Should it automatically set `held=2` to avoid errors and keep running?

Hint: do not silently alter held seat counts. Investigate the cause, order data, and committed contracts. Deciding how to fix history, quarantine, alert, or run another business process belongs to an accountable owner and requires tests; a factory rejecting bad data exposes problems, yet does not replace a migration plan.

### Scenario E — Two Customers Holding Seats Simultaneously

Two requests simultaneously read `availableSeats=1` from two inventory copies and both call `holdSeats(1)` successfully. **Question:** If the object already protects invariants, why is there still a risk of promising the same seat to two customers?

Hint: each instance's invariant only holds for the in-memory data of that single request. Concurrent updates must be controlled at the repository/DB level, such as version checks or appropriate transactions, returning success only once persistence commits.

### Scenario F — Seat-Hold Expiration Requirement

Product adds “a seat hold automatically expires after 10 minutes” and wants a job to release seats.

**Question:** Should a cron job directly set `held = 0`? Where must the model change?

Hint: a single `held` total cannot tell **which hold** expired or whether it was confirmed. You need to model reservations/holds with IDs, timestamps, and appropriate lifecycles, decide ownership boundaries, and handle concurrency/idempotency. Do not open setters just for a job. This is a **new business requirement**, not a missing release method in the illustrative code.

### Scenario G — Reopening a Closed Inventory

An administrator wants to reopen an inventory that was closed by mistake. **Question:** Should `setStatus("open")` be added?

Hint: first verify who is allowed to reopen, state preconditions, impact on sold tickets, and auditing. A `reopen` action with clear pre/postconditions can be created, checking permissions in the application service and recording appropriate events. An unrestricted setter cannot express that policy.

## 13. Review Checklist: Is State Truly Encapsulated?

### Model and Invariants

- Does the object genuinely **own business state**, or is it a DTO/record for data transfer?
- Have always-true conditions been documented, especially **cross-field invariants**?
- Do constructors/factories produce valid state? Have all legacy data rehydration paths been considered?
- Do valid states and transitions have clear names, e.g., `close` instead of `setStatus`?

### Write Paths and Update Safety

- Do all public calls capable of changing data pass through necessary checks?
- Are setters, mutable collections, or nested objects exposed in ways that let callers bypass validation?
- Do operations changing multiple fields leave prior state intact if validation fails?
- Do special use cases (admin, migration, cron, refunds, expiration) have **meaningful actions** instead of direct field edits?

### Responsibility and Operations

- Do internal invariants sit in the domain object while authorization, I/O, and orchestration stay at appropriate boundaries?
- Are there tests for valid cases, rejected cases, boundary values, post-error state, and snapshots?
- Have historical data, transactions, concurrent updates, and recovery been handled as needed?
- Were callers using public fields checked before narrowing the API?
- After refactoring, do rules have **fewer owners** and higher maintainability without creating a God Object or unnecessary abstraction layers?

**Conclusion:** Encapsulating state does not mean making every field `private` and generating getters/setters. The goal is **making business actions the only valid way to change domain state**, so invariants are protected and tested at the responsible place. Keep DTOs simple when they only transfer data, keep I/O and transactions at appropriate layers, and use evidence from callers, tests, bugs, and change history to guide refactoring rather than mechanically treating Data Class.
