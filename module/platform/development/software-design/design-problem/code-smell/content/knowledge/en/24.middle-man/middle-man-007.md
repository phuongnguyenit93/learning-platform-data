# Recognizing the Trade-Off Between Hiding Collaborations and Excessive Forwarding

A shipping-fee quoting service needs to know **an order's delivery zone**. One could write `order.shipment.destination.zone`, yet that forces the service to understand three levels of internal structure. To “follow the Law of Demeter,” a team adds `order.shippingZone()`. Then one by one appear `order.shippingCity()`, `order.shippingPostalCode()`, `order.trackingCode()`, `order.carrierName()`, `order.trackingStatus()`. Eventually, `Order` contains an entire list of methods that merely forward calls to `Shipment` without clarifying any responsibility.

**Hiding collaboration relationships reduces coupling, yet hiding too much can create a redundant intermediary layer.** That is the core trade-off of the **Middle Man** (*redundant intermediary*) code smell. This lesson does not advocate deleting every forwarding method: a facade with a stable contract, an authorization gate, or a compatibility adapter may be worth keeping even if its implementation is only a few lines long.

In the **Middle Man** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, we learn how to **“Recognize the trade-off between hiding collaborations and excessive forwarding.”** The module's purpose is to identify code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* using context, tests, and evidence, and then select an appropriate refactoring technique instead of making mechanical edits.

**After the lesson**, learners can distinguish *valuable delegation* from *redundant pass-through*; recognize when **Hide Delegate** is helpful and when **Remove Middle Man** is appropriate; verify impact on callers, APIs, and side effects; design stable boundaries without creating dozens of getters; and know when to **keep** an intermediary even if its methods merely forward.

## 1. What Is Middle Man — and What Is It Not?

**Middle Man** is a sign that a class, service, or API layer has become a place that **forwards most requests to a collaborator** without owning a sufficiently clear contract, knowledge, or additional responsibility. Callers think they are talking to an owner, yet in practice they pass through a thin layer to reach where the work is actually done.

Example:

```ts
class Customer {
  constructor(readonly email: string) {}

  contactEmail(): string {
    return this.email;
  }
}

class CustomerFacade {
  constructor(private readonly customer: Customer) {}

  getEmail(): string {
    return this.customer.contactEmail();
  }
}
```

If `CustomerFacade` exists solely to forward one getter and internal callers **can already use Customer at the proper boundary**, the facade may not be worth its cost. However, if the facade is a **committed public API**, protects sensitive data, or translates protocols, having a single line of forwarding is insufficient to conclude it should be deleted.

### Concepts That Must Be Kept Distinct

| Concept | Meaning | Key question |
| --- | --- | --- |
| **Delegation** | An object delegates a task to a better-suited collaborator. | Does the delegated work have a clear owner and contract? |
| **Hide Delegate** | Hides internal relationships so callers use an intent-based API. | Do callers depend less on internal structure? |
| **Middle Man** | A class forwarding many calls whose boundary value is not commensurate. | Does it guarantee any invariant, policy, access control, or compatibility? |
| **Remove Middle Man** | Removing forwarding layers that no longer create value. | Which direct dependency will callers take on, and does coupling increase? |
| **Facade** | Provides a stable usage surface, often hiding a complex subsystem. | Does it genuinely reduce caller responsibility/knowledge? |
| **Adapter** | Translates between two differing contracts/protocols. | If removed, would dependencies between two systems leak? |
| **Application service** | Orchestrates use cases, call ordering, and side effects. | Is there real orchestration, or does it immediately call one other method? |

**A single forwarding method is not automatically a smell.** You must evaluate **the overall role of the intermediary**, before/after coupling levels, API consumers, and real cost of change.

## 2. Why Did We Want to Hide Collaborations in the First Place?

Suppose `Order` links to `Shipment` and `Shipment` has `Destination`. A caller needs to know the zone:

```ts
const zone = order.shipment.destination.zone;
```

If `shipment` and `destination` are **internal organizational details**, the caller now depends on relationships outside its concern. When changing `Order.shipment.destination` to `Order.fulfillment.deliveryAddress`, every place reading this path can be affected.

An intent-based API can be better:

```ts
const zone = order.deliveryZone();
```

`deliveryZone()` can express the **business fact “the delivery zone finalized on the order.”** Callers do not need to know how Order stores it internally. This is valuable **Hide Delegate** if **Order truly owns that fact**.

However, it is a very short step from one useful method to dozens of forwarding getters if a team applies “never access a child object” mechanically.

### The Pull Between the Two Refactoring Directions

```mermaid
flowchart LR
    A["Caller knows path Order → Shipment → Destination"] --> B["Hide Delegate"]
    B --> C["Caller uses meaningful Order API"]
    C --> D{"Did API bloat into many forwarding getters?"}
    D -- "No" --> E["Keep useful boundary"]
    D -- "Yes" --> F["Evaluate Middle Man"]
    F --> G["Partial Remove Middle Man / group API / assign right owner"]
    G --> H["Check coupling and new contracts"]
```

**These are not two strictly opposing rules.** Both Hide Delegate and Remove Middle Man aim to **place knowledge and responsibility in the right spot**. They merely optimize different costs: one reduces knowledge of internal relationships; the other reduces valueless layers and methods.

## 3. Signals Worth Investigating of a Redundant Intermediary

Some signals that show up in code review:

| Signal | Hypothesis | Must verify |
| --- | --- | --- |
| Many methods only `return collaborator.getX()` | Class primarily forwards getters. | Does the class hold a public contract, permission control, or compatibility protection? |
| Adding a field on collaborator requires a matching method on intermediary | API bloats alongside internal structure. | Do callers genuinely need that field or can they use a properly owned projection? |
| Debugging passes through 3–4 layers without transforming data | Redundant indirection exists. | Does each layer have an operational, tracing, retry, policy, or DI reason? |
| Two classes always add/edit methods in pairs | Coupling between facade and collaborator. | Is the facade providing a stable contract for external consumers? |
| Callers wait for intermediary to add wrappers for every collaborator operation | Intermediary is hiding API mechanically. | Should callers work directly with the collaborator at that boundary? |
| Controller calls service A, A calls B, B calls C with identical args | Behavioral forwarding chain. | Does any owner enforce permissions, transactions, or real orchestration? |
| A class has very little logic yet very many methods | Risk of *Middle Man*. | Do not just count lines—API clauses, security, and versioning remain real value. |

There is no threshold such as “over 50% forwarding methods is a smell.” A stable facade often **intentionally** has many low-code methods; a wrapper with **only one method** can still be useless if its reason for existing is unclear. Ask: **if this class is removed, what gets better, what gets worse, and who must change?**

## 4. Running Case: Order Forwards Too Much Shipment Information

Suppose a checkout system supports:

1. Each order has **one Shipment** attached to it, and `Destination` is the finalized delivery destination snapshot.
2. `Destination.zone` takes `city` or `remote`, used for standard shipping fees.
3. If the post-discount amount is **500,000 VND** or higher, shipping is free; below the threshold, `city` is **25,000 VND**, `remote` is **45,000 VND**.
4. A tracking screen displays **carrier name, tracking code, status, city, and postal code**.
5. Data in the example is validated upon construction; `TrackingData` is a **snapshot** at object creation time and does not auto-sync from the carrier.
6. The methods are **internal** APIs with no consumers outside the repository yet. For a public SDK, migration decisions would differ.

### 4.1. Shared Data Types

```ts
type DeliveryZone = "city" | "remote";
type TrackingStatus = "created" | "in_transit" | "delivered";

type Destination = Readonly<{
  zone: DeliveryZone;
  city: string;
  postalCode: string;
}>;

type TrackingData = Readonly<{
  carrierName: string;
  code: string;
  status: TrackingStatus;
}>;

type ShipmentData = Readonly<{
  destination: Destination;
  tracking: TrackingData;
}>;

type TrackingCard = Readonly<{
  orderId: string;
  carrierName: string;
  trackingCode: string;
  status: TrackingStatus;
  destinationText: string;
}>;
```

### 4.2. Before Version: Order Has Six Forwarding-Only Getters

```ts
export class OrderWithForwarders {
  constructor(
    readonly id: string,
    readonly amountAfterDiscountVnd: number,
    private readonly shipment: ShipmentData
  ) {}

  shippingZone(): DeliveryZone {
    return this.shipment.destination.zone;
  }

  shippingCity(): string {
    return this.shipment.destination.city;
  }

  shippingPostalCode(): string {
    return this.shipment.destination.postalCode;
  }

  carrierName(): string {
    return this.shipment.tracking.carrierName;
  }

  trackingCode(): string {
    return this.shipment.tracking.code;
  }

  trackingStatus(): TrackingStatus {
    return this.shipment.tracking.status;
  }
}

export function shippingFeeBefore(order: OrderWithForwarders): number {
  if (order.amountAfterDiscountVnd >= 500_000) return 0;
  return order.shippingZone() === "city" ? 25_000 : 45_000;
}

export function trackingCardBefore(
  order: OrderWithForwarders
): TrackingCard {
  return {
    orderId: order.id,
    carrierName: order.carrierName(),
    trackingCode: order.trackingCode(),
    status: order.trackingStatus(),
    destinationText:
      order.shippingCity().trim()
      + " (" + order.shippingPostalCode().trim() + ")",
  };
}
```

**Observation:** `shippingFeeBefore` actually needs only **the delivery zone**. `trackingCardBefore` wants **a cohesive set of tracking info** yet must call five separate getters. `OrderWithForwarders` turns into a list of individual `Shipment` fields under new method names.

If Shipment changes `tracking.code` to `tracking.number`, the `trackingCode` getter on Order must be edited; if a tracking provider is added, more forwarding getters get added per detail. Data may not leak directly outward, yet **Order's API starts mirroring the entire Shipment structure**.

### 4.3. Why Not Delete All Six Getters Immediately?

The two consumer types have **different goals**:

- **Pricing** needs one meaningful fact of the order: **the finalized delivery zone**.
- **Tracking UI** needs a projection of **delivery status**; it may belong to a tracking query or a consolidated read-model API.

If we delete all getters and force callers to write `order.shipment.destination.zone` and `order.shipment.tracking.code`, we may **bring back the original Message Chains**. What needs reducing is **meaningless forwarding calls**, while keeping **a convenient boundary for each task**.

## 5. How to Reduce Middle Man Without Exposing Structure

One small direction is replacing multiple granular getters with **a few intent-based operations**, keeping detailed logic in the right owner.

### 5.1. Shipment Provides Information According to Its Responsibility

```ts
export type TrackingOverview = Readonly<{
  carrierName: string;
  trackingCode: string;
  status: TrackingStatus;
  city: string;
  postalCode: string;
}>;

export class Shipment {
  constructor(
    private readonly destination: Destination,
    private readonly tracking: TrackingData
  ) {}

  deliveryZone(): DeliveryZone {
    return this.destination.zone;
  }

  trackingOverview(): TrackingOverview {
    return {
      carrierName: this.tracking.carrierName,
      trackingCode: this.tracking.code,
      status: this.tracking.status,
      city: this.destination.city,
      postalCode: this.destination.postalCode,
    };
  }
}
```

`trackingOverview()` is a **narrow read-model**: it creates a new object containing **strings and primitive values**, without handing out a mutable reference to the entire Shipment. It fits the assumption that the UI needs a status snapshot. If there is a real-time tracking system, data lifecycle and freshness must be specified separately; do not assume this snapshot is always up-to-date.

### 5.2. Order Keeps a Meaningful Boundary Without Rebroadcasting Every Getter

```ts
export class Order {
  constructor(
    readonly id: string,
    readonly amountAfterDiscountVnd: number,
    private readonly shipment: Shipment
  ) {}

  // Business fact finalized on Order.
  deliveryZone(): DeliveryZone {
    return this.shipment.deliveryZone();
  }

  // A projection tied to Order's Shipment, rather than 5 granular getters.
  trackingOverview(): TrackingOverview {
    return this.shipment.trackingOverview();
  }
}

export function shippingFeeVnd(order: Order): number {
  if (order.amountAfterDiscountVnd >= 500_000) return 0;
  return order.deliveryZone() === "city" ? 25_000 : 45_000;
}

export function trackingCard(order: Order): TrackingCard {
  const details = order.trackingOverview();
  return {
    orderId: order.id,
    carrierName: details.carrierName,
    trackingCode: details.trackingCode,
    status: details.status,
    destinationText:
      details.city.trim() + " (" + details.postalCode.trim() + ")",
  };
}
```

This is an **alternative version** of the section 4 model. `Order` still has two forwarding methods, yet they correspond to **two meaningful communication needs** of callers that only hold Order. `trackingCard` is presentation, so it also decides how to format `destinationText`; do not force display rules into the Order model.

**Do not treat “reducing six getters down to two” as a good thing in itself.** This design is only worth keeping if Order truly owns the shipping snapshot and callers need a **stable Order API**. If the tracking controller already has Shipment or a dedicated query service, you can **even remove `Order.trackingOverview()`**, calling the collaborator at that boundary instead of creating an unnecessary forwarder. We analyze that choice in section 7.

### 5.3. What Actually Changed?

| Concern | Before | After |
| --- | --- | --- |
| Pricing reads zone | `order.shippingZone()` | `order.deliveryZone()` — named after order fact |
| Tracking UI reads data | Calls five separate getters on Order | Receives a `TrackingOverview` with a clear contract |
| Order knows tracking details | Reads each tracking field directly | Delegates to `Shipment.trackingOverview()` |
| Callers know Shipment graph | Do not need to know, thanks to many getters | Still do not need to know, thanks to narrow API |
| Changing `Shipment.tracking` structure | Might edit many getters in Order | Usually edits only Shipment internals and mapping |
| Number of test points | Many separate forwarding getters | A few intent-based behaviors and integration |

**Limitation:** changing names/signatures from the old API to the new API is **changing the API surface**. Internal callers can be updated in the same PR; public consumers require a compatibility plan. Do not call this a refactoring that preserves all contracts without checking consumers.

## 6. Before and After Tests: Preserve Exact Outcomes, Not Getter Counts

The most important tests must protect **observable contracts**: fees, tracking data, ordering/formatting, and readability without mutating inputs. Counting forwarding methods is not a business assertion.

### 6.1. Test Suite for the New Model

```ts
import { expect, it } from "vitest";
import { Order, Shipment, shippingFeeVnd, trackingCard } from "./shipping";

function makeOrder(
  zone: "city" | "remote",
  amountAfterDiscountVnd: number
): Order {
  const shipment = new Shipment(
    { zone, city: " Hue ", postalCode: " 530000 " },
    {
      carrierName: "ParcelOne",
      code: "TRACK-01",
      status: "in_transit",
    }
  );
  return new Order("ORD-01", amountAfterDiscountVnd, shipment);
}

it("keeps remote rate when below threshold", () => {
  expect(shippingFeeVnd(makeOrder("remote", 499_999)))
    .toBe(45_000);
});

it("keeps city rate when below threshold", () => {
  expect(shippingFeeVnd(makeOrder("city", 499_999)))
    .toBe(25_000);
});

it("free shipping at and above threshold", () => {
  expect(shippingFeeVnd(makeOrder("city", 500_000))).toBe(0);
  expect(shippingFeeVnd(makeOrder("remote", 500_001))).toBe(0);
});

it("builds tracking card without exposing Shipment graph", () => {
  const order = makeOrder("remote", 499_999);
  expect(trackingCard(order)).toEqual({
    orderId: "ORD-01",
    carrierName: "ParcelOne",
    trackingCode: "TRACK-01",
    status: "in_transit",
    destinationText: "Hue (530000)",
  });
});
```

To run this code in a real project, place the types `Destination`, `TrackingData`, `TrackingOverview`, `DeliveryZone`, `TrackingCard`, and the after-version classes/functions in module `shipping.ts` with appropriate exports. Tests use **the after version from section 5**; do not place multiple Order classes with the same name into one file.

### 6.2. Test by Contract Rather Than Specific Getters

If old tests all called `order.shippingCity()`, `order.shippingPostalCode()`, and `order.trackingStatus()`, deleting those methods will turn tests red even when user output remains right. Once **confirmed to be an internal API**, move tests to `trackingCard(order)` and `order.deliveryZone()` to protect **intent**, rather than keeping every old getter just because tests depend on structure.

However, if old getters belong to an API already used by another SDK, **do not delete them on your own** just because new tests pass. Inventory actual consumers, check versioning/deprecation, and test compatibility during the transition period.

### 6.3. Differences in References and State

The new `TrackingOverview` is a snapshot of primitives, so callers mutating the output object **cannot** alter Shipment. `Readonly` types prevent writes in type-checked TypeScript code, yet **do not deep-freeze at runtime**. If output contains nested objects or Maps/Sets, verify whether it still aliases internal state.

Do not mix the goal of “reducing forwarding” with changing the data source from **snapshot** to **fetching live carrier status**; that is a change in freshness and I/O errors requiring its own specification.

## 7. When Should You Truly Remove Middle Man?

In section 5, Order still has `trackingOverview()`. That fits if **tracking belongs to Order's shipping snapshot** and consumers only receive Order. Now change the context:

> The tracking screen is a separate use case. The controller already has `Shipment` loaded by `ShipmentQueryService` by order ID. It **does not need an Order instance** to build the tracking card.

In that case, putting an `OrderFacade` in the middle just to forward can be a redundant intermediary:

```ts
// At a boundary where Shipment is already available:
function renderShipmentTrackingCard(
  orderId: string,
  shipment: Shipment
): TrackingCard {
  const details = shipment.trackingOverview();
  return {
    orderId,
    carrierName: details.carrierName,
    trackingCode: details.trackingCode,
    status: details.status,
    destinationText:
      details.city.trim() + " (" + details.postalCode.trim() + ")",
  };
}
```

`Order.trackingOverview()` is unnecessary on this call path. UI/controller talks to **the truly responsible collaborator** via a read-model contract, instead of passing Order across multiple layers just to extract a result from Shipment.

### 7.1. A Crucial Point About Equivalence

If previously the controller **only had Order**, removing Order and querying `ShipmentRepository` separately can:

- Introduce **extra I/O** and a new failure path.
- Read tracking state **newer/different** than the snapshot stored inside Order.
- Alter transaction boundaries, access permissions, or caching mechanisms.
- Require additional authorization for querying by `orderId`.

Therefore, **“letting callers call Shipment directly” is not always a behavior-preserving refactoring**. Do it only when the collaborator **is already validly present at the boundary**, or when the architectural change has been evaluated, tested, and given a migration plan.

### 7.2. Rules for Choosing Where to Stand

**Keep Hide Delegate** when:

- Callers should only know `Order`, and `Order` truly owns **the finalized shipping fact**.
- A **semantically named** Order API stabilizes dependencies.
- Removing delegation would force many callers to know child structures.

**Consider Remove Middle Man** when:

- Callers already have `Shipment` and own tracking responsibilities.
- The intermediary checks nothing, transforms nothing, and protects no contract.
- Every new Shipment capability forces adding a matching method on Order.
- The intermediary layer only adds debugging hops, imports, and synchronized edits.

**Consider a Consolidated API** when:

- Callers need **one read-model/cohesive operation**, not five getters.
- API names stay stable around use cases, not accidental fields.
- Output is clearly designed regarding snapshots, nullability, access control, and versioning.

## 8. One-Line Intermediaries That Still Hold Value

The hard part of this lesson is **not confusing “little logic” with “no responsibility.”** A facade can be very short yet own a hard-to-change contract.

### 8.1. Access Control Gate

```ts
type AccessPolicy = {
  canReadStatement(
    userId: string,
    accountId: string
  ): Promise<boolean>;
};

type StatementStore = {
  read(accountId: string): Promise<string>;
};

class StatementAccessService {
  constructor(
    private readonly access: AccessPolicy,
    private readonly store: StatementStore
  ) {}

  async readForUser(
    userId: string,
    accountId: string
  ): Promise<string> {
    if (!await this.access.canReadStatement(userId, accountId)) {
      throw new Error("Access denied");
    }
    return this.store.read(accountId);
  }
}
```

The final `return this.store.read(accountId)` only forwards, yet the service **owns permission checking before reading**. Deleting the service and letting UI/controllers call `store.read` directly can bypass a security boundary. This is **not a useless Middle Man** just because the method is short.

However, the service must also be used **consistently across every read path needing access control**; a permission-checking method does not by itself guard callers that can reach the store via another path. The example illustrates ownership, not a replacement for complete authorization design.

### 8.2. Stable Facade Before a Changing Subsystem

```ts
type PaymentGateway = {
  charge(amountVnd: number): Promise<string>;
};

class PaymentPort {
  constructor(private readonly gateway: PaymentGateway) {}

  chargeVnd(amountVnd: number): Promise<string> {
    return this.gateway.charge(amountVnd);
  }
}
```

`PaymentPort` looks like pure forwarding. Yet if it is the **application/domain contract with a payment provider that has changed or is mocked in tests**, the boundary may still have value. When the payment vendor swaps SDKs, domain code does not need to know SDK class names; an adapter implements the port contract.

What must be proved is that **dependencies were actually inverted or stabilized**. If `PaymentPort` and `PaymentGateway` are two classes in the same internal module, always change together, and have no separate consumers/contracts, it may just be a redundant class.

### 8.3. Legacy API Compatibility Layer

When a public SDK already exposes `order.shippingCity()` and `order.carrierName()`, deleting them in a minor update can break users. A temporary forwarding adapter may be worth keeping **for contract/versioning**:

```ts
class LegacyOrderView {
  constructor(private readonly order: Order) {}

  // Keep only old APIs that still have consumers during migration.
  shippingZone(): DeliveryZone {
    return this.order.deliveryZone();
  }
}
```

This snippet illustrates only **one compatibility method**. Other old getters must be kept or replaced per a real migration plan; do not assume a one-method adapter preserves the entire old API. Set a deprecation deadline, documentation, and contract tests rather than letting a compatibility class live indefinitely without a clear owner.

### 8.4. Other Boundary Responsibilities

A low-code class can still be justified when it genuinely:

- Normalizes external service **errors and timeouts** per contract.
- Protects **transactions, retries, or idempotency** per confirmed requirements.
- Converts **currency units, schemas, or formats** between two systems.
- Blocks direct access to a collaborator for **security, auditing, or data ownership**.
- Provides a stable public API while subsystems are swapped.

These responsibilities require **evidence and tests**, not just a comment saying “for future extensibility.”

## 9. Middle Man, Message Chains, and Feature Envy Easily Alternate

A team can cycle through the following loop:

```text
Caller reads: order.shipment.destination.zone
    ↓ Hard to maintain due to Message Chains
Add: order.shippingZone()
    ↓ Keep adding getters for every Shipment field
Order becomes a Middle Man
    ↓ Delete all forwarding getters
Caller reads again: order.shipment.destination.zone
```

You cannot solve this with a rule like “always Hide Delegate” or “always Remove Middle Man.” You must identify **real needs and ownership boundaries**.

| Related smell | How Middle Man may appear | Investigation direction |
| --- | --- | --- |
| **Message Chains** | Hiding every deep access path with intermediary getters. | Keep important intent-based APIs; do not mirror every leaf field. |
| **Feature Envy** | Pushing external logic into Order, coupling Order to Customer, Campaign, Shipment. | Move Function to proper owner or domain policy; do not dump everything on one entity. |
| **Large Class** | Order holds many getters, formatters, and proxies for every collaborator. | Group by responsibility, protect real invariants, trim redundant API surface. |
| **Shotgun Surgery** | Changing collaborator forces editing stacks of forwarders and tests across classes. | Focus contracts at useful boundaries; avoid 1-to-1 structural mirroring. |
| **Duplicate Code** | Same access path or mapping gets duplicated across callers. | Share only when knowledge/reasons to change match; avoid catch-all utilities. |
| **Long Method** | Orchestrator makes dozens of forwarding calls inside one workflow. | Extract rules/data groups, rather than simply moving the whole method to another entity. |
| **Speculative Generality** | Creating multiple interfaces and facades for providers that do not exist yet. | Require real demand and confirmed contract boundaries. |

**Quality goal:** reduce **unnecessary caller knowledge of implementation** while reducing **forwarders lacking independent responsibility**. That is a balanced design problem, not minimizing dots, classes, or methods.

## 10. Distinguishing Wrappers for Intent from Wrappers for Structure

An effective diagnostic technique: try **renaming methods** to reflect their true purpose.

| API | Question to ask | Conditional assessment |
| --- | --- | --- |
| `order.deliveryZone()` | Is “order's delivery zone” a fact owned by Order? | May be valuable Hide Delegate. |
| `order.shipmentDestinationCity()` | Does Order have its own city logic or merely forward `Shipment.destination.city`? | Easily becomes a data proxy. |
| `order.trackingOverview()` | Is this a stable read-model for Order? | May be worth keeping if callers only have Order. |
| `order.getTrackingStatusString()` | Is it mirroring each Shipment field as a getter? | Check if there is an independent API/reason to change. |
| `receiptService.send(order)` | Does it genuinely coordinate mailer, template, errors, and events? | Orchestrator may be justified. |
| `receiptService.send(order) { return mailer.send(order) }` | Is any boundary contract being protected? | Remove Middle Man candidate if just an internal alias. |
| `statementAccess.readForUser(user, account)` | Does it check permissions before store.read? | A policy boundary worth keeping. |

If an API **expresses a fact, behavior, or permission**, its value can be high even with a one-line forwarding implementation. If an API merely **renames properties** so callers cannot see a dot, it risks becoming a set of redundant getters.

### Trap: Creating a `getEverything()` to Cut Getter Count

```ts
// Suspicious example if Order returns its entire private structure outward.
function getEverything(order: {
  shipment: ShipmentData;
}): ShipmentData {
  return order.shipment;
}
```

A method returning **the entire collaborator** counts as Remove Middle Man in terms of reducing getters, yet exposes the graph and lets callers access data beyond what they need. If it returns a genuinely mutable object, callers can mutate state via aliases. Prefer **narrow use-case results** or pass collaborators directly to boundaries permitted to use them, rather than creating an uncontrolled “shortcut.”

## 11. Choosing the Refactoring Approach by Scope of Change

### 11.1. Small Step: Inline Method for Truly Useless Forwarding

Suppose within the same module, a helper merely does:

```ts
function shipmentCarrierName(shipment: ShipmentData): string {
  return shipment.tracking.carrierName;
}

function makeCarrierBadge(shipment: ShipmentData): string {
  return shipmentCarrierName(shipment);
}
```

If the helper has no other consumers, no separate contract, and **the caller already receives ShipmentData properly**, you can inline it:

```ts
function makeCarrierBadge(shipment: ShipmentData): string {
  return shipment.tracking.carrierName;
}
```

This is a **small change** that does not force out-of-module callers to learn extra relationships. However, if the helper is a public API, hides a vendor schema, or runs hidden permission checks, do not inline without verifying.

### 11.2. Intentional Step: Reducing Field-by-Field Getters

When multiple getters on Order serve **one tracking screen**, replace them with `TrackingOverview` as in section 5. This:

- Centralizes one use case's data.
- Lets Shipment change its private structure without changing callers.
- Makes snapshots and projections easy to test.
- Shrinks Order's public API surface.

However, **do not create an omnipotent DTO** containing every Shipment field just to bundle getters. Narrow contracts and clear owners are what help.

### 11.3. Architectural Step: Moving Responsibilities to the Right Module

If the tracking UI already loads `Shipment` separately, pass it directly to the presenter/query at a **boundary with access rights**. Do not force Order to be the facade for the entire tracking subsystem. If Shipment is not yet in that scope, weigh loading cost, data freshness, access permissions, and contracts before changing.

### 11.4. Keeping Adapter/Facade When a Real Contract Exists

If an intermediary enforces authorization, version compatibility, or schema translation, keep it as-is. Refactor internally to reduce duplication, extract pure helpers, or clarify names, but **do not delete safety boundaries** just to reduce indirection.

## 12. Verifying via Evidence, Not Line Counts

Collect these signals before and after changing:

| Evidence | How can it help? | Limitations |
| --- | --- | --- |
| **Number of forward-only methods** | Points to classes needing close responsibility review. | Does not prove a facade is useless. |
| **Places edited when Shipment renames a field** | Measures coupling from API mirroring structure. | A public contract migration may intentionally edit many places. |
| **Consumer count per wrapper** | Separates methods in demand from dead methods. | Dynamic calls/plugins may not appear in static searches. |
| **Layers in stack trace** | Suggests debugging and tracing cost. | A security/transaction layer still holds value. |
| **Duplicated permission or validation checks** | May point to a boundary needing centralization. | Moving to one class must still guard every call path. |
| **Collaborator access depth in callers post-refactor** | Detects whether removing middle man brought Message Chains back. | Schema-reading adapters may be legitimate. |
| **Impact on test fixtures and DTOs** | Surfaces constructor/type/serialization changes. | Red tests do not always mean wrong runtime behavior. |
| **Bug history and PR cost** | Provides real evidence of Shotgun Surgery or awkward APIs. | Needs root-cause analysis, not just file counting. |

**There are no universal thresholds** like “70% forwarding methods is Middle Man,” “every method under three lines is useless,” or “fewer classes is always better.” An SDK facade maintaining a stable API may look very thin, yet saves hundreds of consumers from breaking when a vendor changes.

## 13. Decision Process: Hide, Merge, Remove, or Keep?

```mermaid
flowchart TD
    A["Spot multiple forwarding methods"] --> B["List callers, collaborators, and contracts"]
    B --> C{"Protects policy, access control, I/O, or compatibility?"}
    C -- "Yes" --> D["Keep boundary; check implementation and tests"]
    C -- "No" --> E{"Does caller need a stable fact/operation from owner?"}
    E -- "Yes" --> F["Keep meaningful API; consolidate granular getters if reasonable"]
    E -- "No" --> G{"Does caller already have collaborator in scope?"}
    G -- "Yes" --> H["Consider incremental Inline/Remove Middle Man"]
    G -- "No" --> I["Consider adapter/query or intentional ownership shift"]
    D --> J["Check coupling, side effects, and public contracts"]
    F --> J
    H --> J
    I --> J
    J --> K{"Is behavior right and responsibility clearer?"}
    K -- "No" --> L["Narrow scope or revert hypothesis"]
    L --> B
    K -- "Yes" --> M["Review diff, document contract, stop"]
```

An application sequence:

1. **Pick one concrete intermediary.** Read all of its methods/consumers; do not judge from one getter.
2. **Write down its purpose.** Security contract, SDK facade, adapter, workflow coordination, or just “fewer dots in code”?
3. **Map the call path.** Caller → intermediary → collaborator; note validation, transformation, side effects, and errors.
4. **Confirm ownership.** Who manages facts, who manages transactions, who may expose data?
5. **Group consumers by use case.** Pricing needs delivery zone; tracking needs overview; admin may need a different snapshot.
6. **Write characterization tests.** Outputs, errors, side effects, nullables, access control, snapshot timing, and compatibility.
7. **Smallest change.** Inline useless methods, group getters by intent, or point callers to collaborators at valid boundaries.
8. **Keep valuable boundaries.** Never drop permission checks, vendor adapters, transactions, or public facades lacking a migration plan.
9. **Run typecheck/tests and inspect the diff.** Check public APIs, dependency direction, and all call paths.
10. **Stop once overall coupling dropped.** Do not push work into a new “Manager” class just to keep shortening getters.

## 14. Common Mistakes

**“There is one line `return x.y()` so it must be deleted.”** It might be a stable facade, inverted-dependency port, authorization boundary, or compatibility adapter. Ask for **its contract** first.

**“Hiding every internal relationship is always good.”** Creating a getter on Order for every Shipment property can turn Order into a *Middle Man* and *Large Class*.

**“Deleting every getter will reduce coupling.”** If callers have to traverse `order.shipment.destination.zone` everywhere, *Message Chains* may return.

**“Merging all getters into `getEverything()` solves it.”** Returning a whole mutable object or private graph can leak state and create hard-to-control coupling.

**“Only classes with business logic are useful.”** An adapter, facade, port, or permission-checking class can carry contract value without complex calculations.

**“Pushing everything into the entity solves Middle Man.”** If Order starts handling payment, inventory, and tracking APIs, domain boundaries break and reverse *Feature Envy* appears.

**“Direct collaborator is always faster and simpler.”** It may add new I/O, lose caches, break scopes, or bypass access control. Measure and verify.

**“Only one implementation means the interface is redundant.”** A port for infrastructure or a real plugin contract may be worth keeping; implementation count alone is inconclusive.

**“Passing output tests is enough.”** You must also test error contracts, access permissions, data sources, mutations, side-effect ordering, and compatibility.

**“Replacing a getter with a property is a neutral refactoring.”** It can change nullability, validation capability, lazy/async getters, serialization, and public APIs.

**“No references found means the public method can be deleted.”** Out-of-repo consumers, reflection, dynamic invocation, or legacy SDKs may exist. Check the appropriate scope and evidence.

**“Changing pricing policy while removing getters.”** Structural refactoring must stay separate from business changes; keep `>=` conditions, currency units, and fee amounts unless new requirements exist.

## 15. Practice Exercise: BookingFacade with Three Getters and One Critical Operation

Consider a ticket booking system, with hypothetical data:

```ts
type Seat = Readonly<{
  section: string;
  row: string;
  number: number;
}>;

type Ticket = Readonly<{
  id: string;
  seat: Seat;
}>;

type BookingAccess = {
  canCancel(actorId: string, ticketId: string): Promise<boolean>;
};

type CancellationGateway = {
  cancelTicket(ticketId: string): Promise<void>;
};

class BookingFacade {
  constructor(
    private readonly ticket: Ticket,
    private readonly access: BookingAccess,
    private readonly gateway: CancellationGateway
  ) {}

  seatSection(): string {
    return this.ticket.seat.section;
  }

  seatRow(): string {
    return this.ticket.seat.row;
  }

  seatNumber(): number {
    return this.ticket.seat.number;
  }

  async cancel(actorId: string): Promise<void> {
    if (!await this.access.canCancel(actorId, this.ticket.id)) {
      throw new Error("Cancellation denied");
    }
    await this.gateway.cancelTicket(this.ticket.id);
  }
}
```

Business assumptions: the seating screen needs **one seat label**, e.g. `"A-03-12"`; ticket cancellation must happen only after permission checks; the gateway has external side effects and must be called **exactly once when permitted**. The example code does not yet model cancellation state after gateway failures, idempotency, or transactions.

### Questions

1. Which Middle Man symptom do the three getters `seatSection`, `seatRow`, and `seatNumber` share? What do they hide for callers and at what cost?
2. Is `cancel` a useless forwarding method just because it ends by calling `gateway.cancelTicket`?
3. If the UI only needs one seat label, should it call three getters or a projection/formatter function at the proper boundary?
4. If `Ticket` is an external library DTO, must we add a `seatLabel()` method to Ticket?
5. If `BookingFacade` is deleted and the UI calls `gateway.cancelTicket` directly, what risks emerge?
6. Write tests for both **unauthorized** and **authorized** cases, also asserting gateway call count.
7. If this is a public API already used by external clients, what must happen before deleting the three getters?

### Solution Guide

**Questions 1 and 3:** The three getters mirror individual fields of `ticket.seat`. If the UI needs only **one seat label**, create a formatter reading `Seat` in the presentation module:

```ts
function formatSeatLabel(seat: Seat): string {
  return seat.section + "-"
    + seat.row + "-"
    + String(seat.number);
}

function toSeatView(ticket: Ticket): Readonly<{ seatLabel: string }> {
  return { seatLabel: formatSeatLabel(ticket.seat) };
}
```

For example, `Seat {section:"A", row:"03", number:12}` produces `"A-03-12"`. If this is a **standard Seat domain rule**, place it near the Seat model; if UI-specific formatting, placing it in a presenter/mapper makes more sense. No need to turn Ticket into a class just to attach a method.

**Questions 2 and 5:** `cancel` **is not just forwarding**. It checks `access.canCancel` before calling the gateway; this is a permission boundary. Letting the UI call the gateway directly can bypass this check. If changing the design, keep authorization at an unbypassable boundary.

**Question 4:** If Ticket is an external DTO, adding methods to an object we do not own can break schemas/serialization or simply be impossible. A pure formatter/function in a clearly owned module is the right fit.

**Question 6:** Test with fake dependencies; the example below can live in the same file as the class or export/import the required types:

```ts
import { expect, it, vi } from "vitest";

it("denies cancellation and does not call gateway when unauthorized", async () => {
  const ticket: Ticket = {
    id: "T-01",
    seat: { section: "A", row: "03", number: 12 },
  };
  const canCancel = vi.fn(async () => false);
  const cancelTicket = vi.fn(async () => {});

  const booking = new BookingFacade(
    ticket,
    { canCancel },
    { cancelTicket }
  );

  await expect(booking.cancel("USER-1"))
    .rejects.toThrow("Cancellation denied");
  expect(canCancel).toHaveBeenCalledWith("USER-1", "T-01");
  expect(cancelTicket).not.toHaveBeenCalled();
});

it("cancels exactly once when authorized", async () => {
  const ticket: Ticket = {
    id: "T-02",
    seat: { section: "B", row: "04", number: 8 },
  };
  const calls: string[] = [];
  const canCancel = vi.fn(async () => {
    calls.push("authorize");
    return true;
  });
  const cancelTicket = vi.fn(async (ticketId: string) => {
    calls.push("cancel:" + ticketId);
  });

  const booking = new BookingFacade(
    ticket,
    { canCancel },
    { cancelTicket }
  );

  await booking.cancel("USER-2");

  expect(canCancel).toHaveBeenCalledWith("USER-2", "T-02");
  expect(cancelTicket).toHaveBeenCalledOnce();
  expect(cancelTicket).toHaveBeenCalledWith("T-02");
  expect(calls).toEqual(["authorize", "cancel:T-02"]);
});
```

These tests protect **permission check ordering before side effects** and gateway call counts in the illustrative flow. They do not prove the gateway executes **exactly-once** across retries, timeouts, or network failures; idempotency must be designed per real contracts.

**Question 7:** If old getters belong to a public API, locate consumers, analyze versioning/deprecation, consider keeping a compatibility adapter temporarily, and write contract tests. **Deleting getters is an API change** even after internal UI has moved to `toSeatView`.

### Choosing Among Three Options

| Option | When does it fit? | Risks to verify |
| --- | --- | --- |
| Keep all of BookingFacade | Stable public API, consumers still use it, and enforces permissions. | Getters may keep bloating alongside Ticket's structure. |
| Separate seat view, keep cancellation boundary | UI needs only seat label; cancellation requires authorization. | Must migrate callers off old getters on plan. |
| Have controller work directly with Ticket and gateway | Only when responsible boundaries and permission checks are explicitly redesigned. | Easy to skip permissions, create unintended coupling/side effects. |

## 16. Checklist When Deciding Between Hide Delegate and Remove Middle Man

1. **Identified the real intermediary and collaborator?** Read all methods rather than just one forwarding line?
2. **Does the method forward a field or express business intent?** Will the method name survive internal structural changes?
3. **What is the intermediary protecting?** Authorization, policy, API compatibility, transactions, retries, adapter, or nothing at all?
4. **Do callers genuinely need to know the collaborator?** Will deleting the wrapper expose Message Chains in many places?
5. **Which object owns the fact or invariant?** Does putting the method on Order/Customer violate responsibilities?
6. **How many getters mirror individual fields?** Can they be replaced by a narrow use-case projection?
7. **Do callers already have the collaborator in the right scope?** Or would accessing it require new I/O, repositories, or lifecycle changes?
8. **Does data freshness/snapshot behavior change?** Switching from Order snapshot to direct tracking query may alter results?
9. **Is there a mutable-alias risk if returning the collaborator?** Does a `getEverything()` leak private state?
10. **Does the public API have external consumers?** Need migration, versioning, or a compatibility adapter?
11. **Checked nullability, errors, and async contracts?** Could the forwarder be hiding defaults, validation, or `Promise` behavior?
12. **Tested both outcomes and side effects?** Never skip ordering and access control just because final-value unit tests pass.
13. **Can Inline Function be applied selectively?** No need to delete the entire facade for one redundant helper.
14. **After refactoring, did another Middle Man or reverse Feature Envy appear?** Did overall coupling drop?
15. **Is the new complexity commensurate?** Do a new DTO/Strategy/DI framework actually have consumers and contracts?
16. **Is there a stopping condition?** Once callers use stable contracts and stop hopping through redundant layers, stop editing code just to reduce lines.

**Conclusion:** **Hide Delegate** helps when it hides **an internal relationship callers should not know** and provides **meaningful behavior or facts**. **Middle Man** appears when hiding relationships turns into a **bulk forwarding layer** mirroring every method and field of a collaborator without independent responsibility. **Remove Middle Man** reduces redundant layers, yet must not bring back Message Chains, break APIs, or bypass access control and system boundaries. Good decisions come from **owners, intent, coupling, data lifecycles, API consumers, and tests**, not one-line method counts or dot counts.
