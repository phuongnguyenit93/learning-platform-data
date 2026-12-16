# Balancing Caller Access to the Right Component Without Over-Exposing Details

> **Chapter:** Middle Man  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; verify responsibility and maintainability risks using context, tests, and metrics, and choose an appropriate refactoring instead of mechanical edits.

An object used to **hide an internal component** can help callers depend less on structure. For example, `shipment.crossesCountryBorder()` allows a business flow to ask about a shipment's route without traversing multiple getters. That is often a **meaningful delegating method**.

However, if `Shipment` accumulates dozens of methods such as `getRouteOriginCountry()`, `getRouteDestinationCountry()`, `getRouteServiceLevel()`, and `getRouteDisplayCode()`—each simply calling the same method on `DeliveryRoute` without adding invariants, policies, or contracts—it can become a **Middle Man** (redundant intermediary). Every time `DeliveryRoute` gains a new capability, the team has to open `Shipment` to add another wrapper; readers must go through two files to understand a simple read.

The **Remove Middle Man** refactoring direction can give callers direct access to the appropriate component. Yet if done mechanically by returning the entire mutable object, we risk **leaking state, breaking invariants, exposing persistence details, or creating Message Chains** across callers. The problem is not “reducing the number of classes in between,” but choosing **a contract boundary narrow enough and accurate enough**.

This lesson guides balancing **keeping meaningful delegation** against **removing redundant delegation**, using an intentional **read-only interface or view** when appropriate, verifying real callers, and evaluating each class's ability to change.

After this lesson, you can:

- Identify **Middle Man** based on forwarding ratio, coupling, and reasons to change, rather than mechanically counting getters.
- Distinguish Middle Man from **Facade, Adapter, Anti-Corruption Layer, and Application Service** with real responsibilities.
- Determine when callers should receive **a specific component, a narrow interface, a snapshot**, or keep using **a high-level method**.
- Apply **Remove Middle Man**, **Inline Method**, **Replace Delegation with Direct Access**, and distinguish them from **Hide Delegate**.
- Protect invariants, access permissions, lifecycles, serialization, I/O timing, and compatibility contracts during changes.
- Write TypeScript/Vitest tests for before–after behavior, read-only boundaries, and compatibility adapters.
- Review designs using realistic change scenarios: adding route attributes, changing shipment policy, or changing storage schemas.

## 1. What Is Middle Man a Signal Of?

A class is a **Middle Man candidate** when most of its API simply **forwards calls to another object** without adding commensurate meaning.

```ts
class RouteFacade {
  constructor(private readonly route: DeliveryRoute) {}

  originCountryCode(): string {
    return this.route.originCountryCode;
  }

  destinationCountryCode(): string {
    return this.route.destinationCountryCode;
  }

  serviceLevel(): ServiceLevel {
    return this.route.serviceLevel;
  }
}
```

Each method may work properly, yet if callers genuinely need to read **route information**, `RouteFacade` merely mirrors the API surface of `DeliveryRoute`. Renaming a field or adding a read can force edits in two classes.

**This is only a partial example of a system**, insufficient to conclude all Facades are redundant. `RouteFacade` could be a separately versioned public contract, enforce access permissions, record logging, support compatibility, shield external dependencies, or normalize data. In those cases, delegation may be **a real duty**.

### Signals Worth Investigating

| Observation | Hypothesis | Evidence to look for |
| --- | --- | --- |
| Series of one-line methods `return delegate.x()` | API is duplicating the delegate's API | Do callers actually need to work with the delegate? |
| Adding a field on delegate always requires adding a wrapper on facade | Two API surfaces are forced to evolve together | PR history and how extensions happened |
| Class holds no invariants or decisions | Class responsibility is unclear | Does it serve authorization, compatibility, lifecycle, or transactions? |
| Callers invoke three getters on facade in a row and compute things themselves | Facade fails to hide caller-side decisions | Can a better-suited view/interface be passed? |
| Facade is created and passed across many layers just to forward calls | Adds unnecessary indirection | Do dependencies and test setup shrink if the layer is removed? |
| Exposes `getDelegate()` and callers traverse multiple layers | Risk of **Message Chains** | Should a narrow view or meaningful behavior be returned? |
| Wrapper sits on a stable package boundary | May be a valid Adapter | Are there external consumers or versioning requirements? |

Do not apply rules like “over 50% forwarding methods means Middle Man.” A gateway Adapter can be 100% forwarding calls yet **translate protocols, normalize errors, protect contracts, and isolate external systems**—which is legitimate value.

## 2. The Tension Between Middle Man and Message Chains

Two code smells often suggest opposite directions:

- **Message Chains:** callers traverse `a.getB().getC().getD()` to do work; consider **Hide Delegate**.
- **Middle Man:** `a` has dozens of methods calling `b` on the caller's behalf while adding no behavior; consider **Remove Middle Man**.

There is no contradiction if we ask **what the caller needs to work with and why**.

| Need | Suggested boundary | Why |
| --- | --- | --- |
| Caller wants a business decision about Shipment | `shipment.requiresManualReview()` | Shipment can own a decision based on multiple pieces of its own data |
| Caller wants multiple attributes of the delivery route | `shipment.routeView()` returning a narrow, read-only view | Avoids adding getters for every Route field |
| Caller is already provided `DeliveryRoute` directly | Call route's API instead of going around through Shipment | Avoids a forwarding layer that adds no value |
| Caller only wants to know if route crosses a border | `route.crossesCountryBorder()`; or `shipment.crossesCountryBorder()` if Shipment is the stable boundary | Choose by ownership and the API callers know |
| Caller needs JSON for UI | DTO/read model with a managed schema | No need to build domain facades for every field |
| Caller needs to mutate Shipment state | A command with validation and invariants | Do not return a mutable delegate for callers to edit directly |
| Caller needs a cross-system policy | Appropriate application/domain service | Do not cram all policies into one child object |

**Practical rule:** give callers access to **the component closest to their need**, while providing only **the required permissions and data**. More direct does not mean abandoning encapsulation.

### Named Meaningful Delegation Still Has Value

```ts
// A business question that belongs on Shipment's API.
shipment.requiresManualReview();

// A caller wanting to read route details can receive an appropriate view.
const route = shipment.routeView();
const origin = route.originCountryCode;
```

In this example, the two methods do not compete:

- `requiresManualReview()` combines Shipment and Route state, protecting a confirmed policy.
- `routeView()` exposes **a route-reading capability**, instead of copying every route getter onto Shipment.

The existence of `routeView()` is still an intermediary layer, yet it is **an intentional boundary**. Not all delegation is a Middle Man.

## 3. Case Study: Shipment Forwarding Too Many Calls to DeliveryRoute

Assume a shipping system has `Shipment` and a delivery route `DeliveryRoute`. A route consists of **origin country code**, **destination country code**, and **service level**. A dispatch screen wants to display those three facts.

An **illustrative internal product rule**: a shipment requires manual review when the route crosses two different countries **and** the declared value is greater than 100,000 cents. This is not a customs rule or international law; it is simply a hypothetical policy to distinguish meaningful domain behavior from forwarding getters.

### 3.1. Data Types and Boundary Conditions

```ts
type ServiceLevel = "STANDARD" | "EXPRESS";

type RouteRecord = Readonly<{
  originCountryCode: string;
  destinationCountryCode: string;
  serviceLevel: ServiceLevel;
}>;

type ShipmentRecord = Readonly<{
  id: string;
  route: RouteRecord;
  declaredValueCents: number;
}>;

const MANUAL_REVIEW_THRESHOLD_CENTS = 100_000;
```

To focus on the Middle Man boundary, the example **assumes** an adapter already verified `id` is non-empty, country codes are normalized, `declaredValueCents` is a non-negative safe integer, and the service level is valid. Adding validation to the constructor would be a behavior change requiring separate evaluation.

Objects in the example **perform no I/O**. Repositories, transactions, access control, and JSON mapping live outside the two domain classes. It is also assumed **the route does not change after Shipment is restored** within the scope of the example; a later section examines models with rerouting.

### 3.2. DeliveryRoute Is a Read-Only Object Owning Data and One Computation

```ts
interface RouteReadView {
  readonly originCountryCode: string;
  readonly destinationCountryCode: string;
  readonly serviceLevel: ServiceLevel;
  crossesCountryBorder(): boolean;
}

class DeliveryRoute implements RouteReadView {
  readonly #origin: string;
  readonly #destination: string;
  readonly #level: ServiceLevel;

  private constructor(record: RouteRecord) {
    this.#origin = record.originCountryCode;
    this.#destination = record.destinationCountryCode;
    this.#level = record.serviceLevel;
    Object.freeze(this);
  }

  static restore(record: RouteRecord): DeliveryRoute {
    return new DeliveryRoute(record);
  }

  get originCountryCode(): string {
    return this.#origin;
  }

  get destinationCountryCode(): string {
    return this.#destination;
  }

  get serviceLevel(): ServiceLevel {
    return this.#level;
  }

  crossesCountryBorder(): boolean {
    return this.#origin !== this.#destination;
  }
}
```

Here:

- `DeliveryRoute` owns the country comparison because both route endpoints belong to it.
- `RouteReadView` exposes only the **route-reading** capabilities callers are allowed to use.
- `#origin` and sibling fields are private fields in the JavaScript runtime; the instance is `Object.freeze`d after creation with no route-mutating methods.
- Exposed values are strings and literal unions, containing no references to mutable child arrays/objects.
- `restore()` copies primitive values from `RouteRecord`; mutating the source record afterward does not automatically alter the instance.

**Limitation:** `readonly` in a TypeScript interface is compile-time protection; `Object.freeze` does not deep-freeze nested data and does not replace authorization mechanisms. For other models with nested mutable data or APIs permitting rerouting, consider snapshots, copies, and different lifecycles.

### 3.3. Before Refactoring: Shipment Repeats the Route's API

```ts
class ShipmentBefore {
  private constructor(
    readonly id: string,
    readonly declaredValueCents: number,
    private readonly route: DeliveryRoute
  ) {}

  static restore(record: ShipmentRecord): ShipmentBefore {
    return new ShipmentBefore(
      record.id,
      record.declaredValueCents,
      DeliveryRoute.restore(record.route)
    );
  }

  // Wrappers that mainly just pass calls along.
  routeOriginCountryCode(): string {
    return this.route.originCountryCode;
  }

  routeDestinationCountryCode(): string {
    return this.route.destinationCountryCode;
  }

  routeServiceLevel(): ServiceLevel {
    return this.route.serviceLevel;
  }

  routeCrossesCountryBorder(): boolean {
    return this.route.crossesCountryBorder();
  }

  // This is MEANINGFUL behavior on Shipment in the example.
  requiresManualReview(): boolean {
    return this.routeCrossesCountryBorder()
      && this.declaredValueCents > MANUAL_REVIEW_THRESHOLD_CENTS;
  }
}
```

The getters for origin, destination, and service level **add no rules**. They are candidates for removal because callers want to read `DeliveryRoute` properties rather than having `Shipment` re-explain each field. The `routeCrossesCountryBorder()` method also merely forwards; however, if many callers work exclusively with Shipment and this is a stable question, one might **intentionally keep it**. That depends on the contract, not just line count.

Conversely, `requiresManualReview()` combines **Shipment's declared value** with **route classification**. It does not merely forward. Even though this policy might need to be extracted in real-world contexts, under the problem's assumptions it is a behavioral candidate with a clear reason to remain on Shipment.

### 3.4. Caller Before Refactoring

```ts
function renderDispatchCardBefore(shipment: ShipmentBefore): string {
  return shipment.routeOriginCountryCode()
    + " -> " + shipment.routeDestinationCountryCode()
    + " | " + shipment.routeServiceLevel();
}

function flagHighValueCrossBorderBefore(
  shipment: ShipmentBefore
): boolean {
  return shipment.requiresManualReview();
}
```

The screen needs only three route fields, yet must pass through three forwarding APIs on Shipment. If Route gains `estimatedDistanceKm` or `transportMode`, the team will likely keep adding `Shipment.routeEstimatedDistanceKm()` and `Shipment.routeTransportMode()`, forcing Shipment to change for display details belonging to Route.

Meanwhile, the manual-review use case can keep calling a **Shipment-level behavior**, and should not be forced to compare `declaredValueCents` against the threshold at every call site.

### 3.5. Current Responsibility Matrix

| Behavior/information | Actual owner | What ShipmentBefore does | Notes |
| --- | --- | --- | --- |
| Origin country code | DeliveryRoute | Forwards getter | Remove Middle Man candidate |
| Destination country code | DeliveryRoute | Forwards getter | Remove Middle Man candidate |
| Route service level | DeliveryRoute | Forwards getter | Remove Middle Man candidate |
| Does route cross a country border? | DeliveryRoute | Forwards calculation | Can remove or keep as meaningful facade depending on callers |
| Does Shipment require manual review? | Shipment or appropriate business policy | Combines route with declared value | Should **not** be removed just for calling a delegate |
| Dispatch card label and layout | Presentation | Caller builds string | Keep in UI/presentation |
| Record restoration | Mapper/domain factory | Shipment creates route | Needs compatibility contract when sources change |
| Persistence, events, permission checks | Repository/use case/adapter | Not present in example | Do not put inside route getters |

**What must be verified in reality:** do the wrappers perform extra normalization, metrics, permission checks, or external compatibility? If so, they are no longer “just forwarding” in the simple sense.

## 4. After Refactoring: Expose a Narrow RouteReadView, Keep Meaningful Behavior

This direction makes sense only because `DeliveryRoute` in the sample case is **immutable**, the read interface is intentional, and callers need to work with **the Route component** without digging into storage structures.

### 4.1. Shipment After Controlled Remove Middle Man

```ts
class ShipmentAfter {
  private constructor(
    readonly id: string,
    readonly declaredValueCents: number,
    private readonly route: DeliveryRoute
  ) {}

  static restore(record: ShipmentRecord): ShipmentAfter {
    return new ShipmentAfter(
      record.id,
      record.declaredValueCents,
      DeliveryRoute.restore(record.route)
    );
  }

  routeView(): RouteReadView {
    // Exposes read capability only; route is immutable in the sample case.
    return this.route;
  }

  requiresManualReview(): boolean {
    return this.route.crossesCountryBorder()
      && this.declaredValueCents > MANUAL_REVIEW_THRESHOLD_CENTS;
  }
}
```

Three forwarding getters on Shipment are no longer needed. Instead of exposing a mutable `route: DeliveryRoute` or the entire `ShipmentRecord`, the API returns only **`RouteReadView`**. Callers have no API to change origin/destination, see no persistence schema, and do not need to know where the route was constructed from a record.

**This is not advice to always return internal references.** It is safe in the example because:

1. Route holds only immutable primitives with no internal mutation path.
2. Callers receive a **narrow read interface**.
3. The screen's intent is to read *route details*, not mutate the shipment.
4. Route lifecycle in the example has no post-restore changes.
5. Shipment's manual-review rule stays managed by Shipment.

If the route had mutable state, gateway callbacks, sensitive data, or lazy relations, returning a reference might no longer be appropriate. A **snapshot/copy**, read model, or behavior on the owner would be worth considering instead.

### 4.2. Caller After Refactoring Reaches the Right Component

```ts
function renderDispatchCardAfter(shipment: ShipmentAfter): string {
  const route = shipment.routeView();

  return route.originCountryCode
    + " -> " + route.destinationCountryCode
    + " | " + route.serviceLevel;
}

function flagHighValueCrossBorderAfter(
  shipment: ShipmentAfter
): boolean {
  return shipment.requiresManualReview();
}
```

The caller reads three related attributes on one clearly named `route` object; if it needs `route.crossesCountryBorder()`, that method sits right where the related data lives. Yet when a use case only cares **whether the shipment requires manual review**, the caller keeps invoking `Shipment.requiresManualReview()`, instead of reconstructing the rule from route fields and declared value.

### 4.3. Before/After Diagram

```mermaid
flowchart LR
    subgraph BEFORE["Before: multiple wrappers on Shipment"]
      UI1["Dispatch UI"] --> S1["ShipmentBefore"]
      S1 --> W1["routeOriginCountryCode()"]
      S1 --> W2["routeDestinationCountryCode()"]
      S1 --> W3["routeServiceLevel()"]
      W1 --> R1["DeliveryRoute"]
      W2 --> R1
      W3 --> R1
    end
    subgraph AFTER["After: expose read-only capability"]
      UI2["Dispatch UI"] --> S2["ShipmentAfter.routeView()"]
      S2 --> R2["RouteReadView"]
      R2 --> D["Route country codes + service level"]
      U["Business use case"] --> BR["ShipmentAfter.requiresManualReview()"]
      BR --> R2
    end
```

The call count may still be two steps (`shipment.routeView().originCountryCode`), yet the coupling is **intentional**: presentation is allowed to understand **the route's read contract**, not how Shipment stores the route in the database or other mutable properties.

One real price is that the UI now knows `RouteReadView` instead of only `Shipment`. If the architectural goal is **to prevent the UI from knowing Route in any form**, a dedicated view DTO or stable Shipment-level behaviors might be better. This is a **trade-off**, not an automatic victory.

## 5. Why Not Expose the Entire Mutable Delegate?

An overzealous refactoring might look like this:

```ts
// Counterexample: should not let callers mutate state directly by default.
class UnsafeShipment {
  constructor(public route: {
    originCountryCode: string;
    destinationCountryCode: string;
    serviceLevel: ServiceLevel;
  }) {}
}

const unsafe = new UnsafeShipment({
  originCountryCode: "VN",
  destinationCountryCode: "TH",
  serviceLevel: "EXPRESS"
});

unsafe.route.destinationCountryCode = "SG"; // Bypasses invariants.
```

Here callers can mutate the route structure directly without a location-update API, invariant tests, or event emission. Other components holding results computed from the old route may not be invalidated. Removing Middle Man turned into **Mutable Data** and can cause **Shotgun Surgery** whenever route representation changes.

### Comparing Ways of “Accessing the Delegate”

| Approach | Benefit | Risks/conditions |
| --- | --- | --- |
| Return **mutable reference** to delegate | Short, caller has full control | Easy to bypass invariants and create strong coupling |
| Return **narrow read interface** of an immutable object | Caller uses needed behavior, cannot mutate internals | Must ensure true immutability and appropriate scope |
| Return **snapshot DTO** | Stable presentation contract, hides domain instance | Needs copying/mapping, can become stale if data changes |
| Keep **business methods on facade** | Caller does not need to understand delegate, protects policies | Easily becomes Middle Man if too many meaningless wrappers accumulate |
| Inject **delegate into caller** from composition root | Caller works directly with needed dependency | Can widen scope and alter the dependency graph |
| Place **policy in a domain service** | Cross-object rules have a clear owner | Should not be used as an “EverythingService” |
| Keep Adapter at package boundary | Protects compatibility/versioning | Has forwarding cost; need criteria for when to retire it |

Which option fits depends on **contract stability, state lifecycle, security, consumer scope, and reasons to change**. You cannot decide merely from a method being one line long.

## 6. Distinguishing Middle Man from Intermediary Classes with Real Responsibilities

### 6.1. A Facade Is Useful When It Reduces Complexity Callers Must Understand

A facade can group multiple operations into one stable behavior:

```ts
interface PaymentGateway {
  authorize(amountCents: number): Promise<string>;
}

interface PaymentRepository {
  recordAuthorization(
    orderId: string,
    authorizationId: string
  ): Promise<void>;
}

class PaymentUseCase {
  constructor(
    private readonly gateway: PaymentGateway,
    private readonly repo: PaymentRepository
  ) {}

  async authorizeOrder(
    orderId: string,
    amountCents: number
  ): Promise<void> {
    const authorizationId =
      await this.gateway.authorize(amountCents);

    await this.repo.recordAuthorization(orderId, authorizationId);
  }
}
```

This method is short, yet **is not a Middle Man just for calling two dependencies**. It orchestrates ordering and I/O boundaries. In a real system, it also needs authorization checks, idempotency, error policies, and consistency handling when the gateway succeeds but DB persistence fails; those are separate risks, not reasons to delete the use case.

### 6.2. An Adapter Is Useful When It Translates Protocols or Protects Contracts

A `LegacyShippingAdapter` might merely call methods on a new service while **translating field names, error codes, currency units, versions, or protocols**. That is compatibility responsibility. Removing the Adapter can break legacy consumers even if internal code looks cleaner.

### 6.3. An Anti-Corruption Layer Is Useful at Model Boundaries

An *Anti-Corruption Layer* translates concepts from a partner system into the internal domain. It may mainly use delegation, yet it protects **the system's domain language and schema** from external changes. If removed, callers may have to know the partner's differing enums, field names, and states.

### 6.4. A Proxy Owns Access or Lifecycle Responsibility

A proxy may control lazy loading, caching, authorization, tracing, or retries. Before calling it a Middle Man, verify **whether each responsibility has a concrete contract and tests**. Conversely, if a proxy is kept solely out of habit and those features do not exist, removing the layer can simplify things.

### 6.5. An Application Service Is Useful as a Transaction Boundary

A use case might simply forward calls to domain objects and repositories, yet serve as the place managing **transactions, idempotency, authorization, events/outbox, and errors**. Deleting that layer so controllers call repositories/domains directly can break architectural boundaries.

**In short:** the difference between a *redundant intermediary* and a *necessary intermediary* lies in **the contracts and responsibilities it protects**, not in line count.

## 7. Related Refactoring Techniques

| Technique | When to use? | What to verify |
| --- | --- | --- |
| **Remove Middle Man** | Forwarding wrapper no longer adds value; callers genuinely need the delegate | API, invariants, access control, and coupling |
| **Inline Method** | Method is a forwarding call needing no separate name | Does anything depend on its signature or interception? |
| **Replace Delegation with Direct Access** | Callers can receive the right-level component through a narrow API | Do not expose mutable implementation |
| **Hide Delegate** | Callers navigate too deep into structure they should not know | Avoid creating too many forwarding methods |
| **Move Method** | Rule sits on an object that does not own the data/behavior | Preserve invariants, errors, and side effects |
| **Extract Class** | One class bundles multiple responsibilities with different lifecycles | Related data/behavior must stay together |
| **Introduce Parameter Object** | Group of inputs travel together with shared semantics | Do not turn everything into a mutable context |
| **Introduce Read Model / DTO** | Callers only need a dataset for display/querying | Keep snapshot, mapping, and contract clear |
| **Encapsulate Collection / Field** | Returning delegate exposes mutable state | Mutations must go through controlled behavior |

In the illustrative case, **Remove Middle Man** is applied by **removing forwarding getters** and adding an intentional `routeView()`. However, **do not** remove `requiresManualReview()`, because that is Shipment-level business behavior rather than a rewritten getter.

There is no need to apply many patterns without real risk: a class with two clear, stable forwarding methods may be worth keeping as-is.

## 8. Before/After Contracts Must Be Explicitly Documented

A refactoring that “changes access paths” often carries subtle shifts that happy-path unit tests miss.

| Aspect | Before in example | Expected after |
| --- | --- | --- |
| Presenting origin/destination | Via three Shipment wrappers | Via `RouteReadView` |
| UI string | `"VN -> TH | EXPRESS"` | **Unchanged** |
| Cross-border classification | `DeliveryRoute.crossesCountryBorder()` | Unchanged |
| Review threshold | Cross-border and declared value **greater than** 100,000 | Unchanged |
| Exactly 100,000 cents | No review | Unchanged |
| 100,001 cents, cross-border | Requires review | Unchanged |
| Normalized country codes | Exact string comparison | Unchanged |
| Source data | Valid snapshot, immutable route | Snapshot preserved |
| Mutating route from caller | No public setter | View provides no setters |
| I/O | None in domain methods | No hidden I/O added |
| Public API | Old wrappers may already be in use | Needs adapter/deprecation if external consumers exist |
| Serialization | DTO managed by mapper | Do not serialize domain classes directly |

**Crux:** changing the public signature from `shipment.routeOriginCountryCode()` to `shipment.routeView().originCountryCode` **is no longer an externally API-preserving refactoring**. You can keep temporary compatibility, migrate managed callers, or version the API according to policy.

### Signs of a “Cleaner-Looking” Change That Breaks the Contract

- Removing a forwarding method that used to **check permissions** and returning a raw reference to callers.
- Old getter read a snapshot once; new method **queries the DB on every call**.
- Old version returned a normalized country name; new version returns an unprocessed raw code.
- Old version threw a clear error when route was missing; new version optional-chains and returns `undefined`.
- Exposed delegate has setters, allowing route state to change without validation.
- Public package consumers still call old methods that were deleted without migration.
- New view returns a mutable object aliasing a shared cache.
- Application service is removed, causing transactions or auditing to happen at the wrong time.

These cases require **testing against real contracts**, not just comparing line and class counts.

## 9. Vitest Tests: Before/After Business Behavior and New API

The snippets in sections 3–4 define `ShipmentBefore` and `ShipmentAfter` both using `DeliveryRoute`. That allows testing outcomes without overwriting the old class in the same module.

### 9.1. Fixtures for Valid Data

```ts
import { describe, expect, it } from "vitest";

function shipmentRecord(
  origin: string,
  destination: string,
  declaredValueCents: number,
  level: ServiceLevel = "EXPRESS"
): ShipmentRecord {
  return {
    id: "SHP-101",
    declaredValueCents,
    route: {
      originCountryCode: origin,
      destinationCountryCode: destination,
      serviceLevel: level
    }
  };
}

const behaviorCases = [
  {
    origin: "VN",
    destination: "VN",
    declaredValueCents: 100_001,
    manualReview: false
  },
  {
    origin: "VN",
    destination: "TH",
    declaredValueCents: 100_000,
    manualReview: false
  },
  {
    origin: "VN",
    destination: "TH",
    declaredValueCents: 100_001,
    manualReview: true
  },
  {
    origin: "TH",
    destination: "VN",
    declaredValueCents: 200_000,
    manualReview: true
  }
] as const;
```

### 9.2. Independent Business Contract Verification

```ts
describe("Shipment review contract", () => {
  it.each(behaviorCases)(
    "$origin to $destination, declared=$declaredValueCents",
    ({ origin, destination, declaredValueCents, manualReview }) => {
      const record = shipmentRecord(
        origin, destination, declaredValueCents
      );

      const before = ShipmentBefore.restore(record);
      const after = ShipmentAfter.restore(record);

      expect(before.requiresManualReview()).toBe(manualReview);
      expect(after.requiresManualReview()).toBe(manualReview);
    }
  );

  it("preserves strict > threshold, not >=", () => {
    const atThreshold = shipmentRecord("VN", "TH", 100_000);
    const aboveThreshold = shipmentRecord("VN", "TH", 100_001);

    expect(
      ShipmentAfter.restore(atThreshold).requiresManualReview()
    ).toBe(false);
    expect(
      ShipmentAfter.restore(aboveThreshold).requiresManualReview()
    ).toBe(true);
  });
});
```

Expected values are written from **the hypothetical contract**, rather than reading the new implementation and asserting “after equals before.” If both versions share a bug in a rule, tests with independent expected values have a better chance of catching it.

### 9.3. Verifying UI Preserves Values Without Mixing Responsibilities

```ts
describe("dispatch card compatibility", () => {
  it("preserves output from wrappers to route view", () => {
    const record = shipmentRecord("VN", "TH", 100_001);

    expect(
      renderDispatchCardBefore(ShipmentBefore.restore(record))
    ).toBe("VN -> TH | EXPRESS");

    expect(
      renderDispatchCardAfter(ShipmentAfter.restore(record))
    ).toBe("VN -> TH | EXPRESS");
  });

  it("preserves Standard service level in view", () => {
    const record = shipmentRecord(
      "TH", "SG", 20_000, "STANDARD"
    );
    const shipment = ShipmentAfter.restore(record);

    expect(shipment.routeView().serviceLevel).toBe("STANDARD");
    expect(renderDispatchCardAfter(shipment))
      .toBe("TH -> SG | STANDARD");
  });
});
```

UI tests use an **independent string pattern**; changing formats, locales, or market labels requires a contract in the presentation layer. Do not push string-rendering logic into `DeliveryRoute` just because it holds country codes.

### 9.4. Verifying the View Is Not a State-Mutation Path

```ts
describe("RouteReadView encapsulation", () => {
  it("exposed route is immutable in the example model", () => {
    const record = shipmentRecord("VN", "TH", 100_001);
    const shipment = ShipmentAfter.restore(record);
    const view = shipment.routeView();

    expect(view.originCountryCode).toBe("VN");
    expect(view.destinationCountryCode).toBe("TH");
    expect(Object.isFrozen(view)).toBe(true);

    // Reflect.set returns false instead of silently altering readonly getters.
    expect(
      Reflect.set(view as object, "originCountryCode", "SG")
    ).toBe(false);

    expect(shipment.routeView().originCountryCode).toBe("VN");
    expect(shipment.requiresManualReview()).toBe(true);
  });

  it("mutating source record does not alter restored route", () => {
    // Use a local mutable record to simulate external mutation.
    const source = {
      id: "SHP-101",
      declaredValueCents: 100_001,
      route: {
        originCountryCode: "VN",
        destinationCountryCode: "TH",
        serviceLevel: "EXPRESS" as ServiceLevel
      }
    };
    const shipment = ShipmentAfter.restore(source);

    source.route.destinationCountryCode = "SG";

    expect(shipment.routeView().destinationCountryCode).toBe("TH");
    expect(shipment.requiresManualReview()).toBe(true);
  });
});
```

The second test proves **the route is restored by copying strings**, not that every nested object in an application is immutable. If Shipment in a real system must reflect **in-progress rerouting**, you need a route-mutation model and proper invalidation/reload mechanisms, rather than using this snapshot result to claim state is always live.

With TypeScript, `RouteReadView` declares `readonly` properties so the compiler prevents assignments in type-checked code, while private fields and `Object.freeze` add runtime protection in the example. **Do not treat that as an access-control mechanism against untrusted callers.**

### 9.5. Testing the Methods That Actually Belong on the Facade

A test merely counting vanished forwarding methods **does not prove** the new API is right. When a team wants to delete every method on Shipment, testing `requiresManualReview()` at exact boundaries 100,000 and 100,001 protects the decision that **callers must not reimplement policy themselves** in presentation or controllers.

If instead of calling `requiresManualReview()`, the UI writes:

```ts
// Counterexample: caller reimplements Shipment policy itself.
const mustReview = shipment.routeView().crossesCountryBorder()
  && shipment.declaredValueCents > 100_000;
```

business logic becomes scattered again. **Removing redundant intermediaries does not mean forcing callers to recreate every decision.** Keep named behavior where the data or policy belongs.

## 10. API Compatibility: Removing Middle Man Does Not Always Mean Immediate Wrapper Deletion

If `ShipmentBefore.routeOriginCountryCode()` was published to a package used by external clients, deleting the method can be a **breaking change**. For internal TypeScript where all callers are controlled, migrating incrementally to `routeView()` can be simple. For packages/public APIs, you must:

1. **Inventory callers and published contracts**: TypeScript, JavaScript, plugins, or other packages.
2. Introduce `routeView()`, documenting its semantics and view creation timing.
3. Keep old methods as an **intentional compatibility surface** while consumers remain, with `@deprecated` and the replacement path.
4. Migrate internal callers first, adding API/contract tests.
5. Verify versioning policy and consumer status before removing.
6. Remove wrappers that are genuinely no longer needed per plan, never deleting based on an assumption of “zero internal references.”

### Illustrative Adapter During Transition

```ts
class LegacyShipmentRouteAdapter {
  constructor(private readonly shipment: ShipmentAfter) {}

  /** @deprecated Use shipment.routeView().originCountryCode. */
  routeOriginCountryCode(): string {
    return this.shipment.routeView().originCountryCode;
  }

  /** @deprecated Use shipment.routeView().destinationCountryCode. */
  routeDestinationCountryCode(): string {
    return this.shipment.routeView().destinationCountryCode;
  }

  /** @deprecated Use shipment.routeView().serviceLevel. */
  routeServiceLevel(): ServiceLevel {
    return this.shipment.routeView().serviceLevel;
  }
}
```

This adapter **deliberately still uses delegation**, because its responsibility is preserving compatibility contracts during a transition period. It is not the final target once consumers are gone.

**Note:** Creating a new `LegacyShipmentRouteAdapter` class **does not automatically preserve compatibility** if existing clients already call those methods **on the old `Shipment` class**. In a real library, old methods may need to remain right on the public class until migration finishes, or be exposed via a factory under an approved contract. Do not promote the example adapter as a drop-in solution for every API.

### Testing the Adapter When Used

```ts
it("adapter returns the same route fields during transition", () => {
  const shipment = ShipmentAfter.restore(
    shipmentRecord("VN", "TH", 120_000)
  );
  const legacy = new LegacyShipmentRouteAdapter(shipment);

  expect(legacy.routeOriginCountryCode()).toBe("VN");
  expect(legacy.routeDestinationCountryCode()).toBe("TH");
  expect(legacy.routeServiceLevel()).toBe("EXPRESS");
});
```

Additional work required in production is checking **which public signatures real callers actually use**, along with runtime/serialization contracts when JavaScript or external data is involved.

## 11. When the Delegate Has I/O, Authorization, or Transactions

The problem is far more complex if the old wrapper did more than read a few immutable strings.

### 11.1. Lazy-Loading Delegates

Suppose `shipment.getRouteOriginCountry()` in an old ORM loaded the relation once. The new `shipment.routeView().originCountryCode`, if `routeView()` returns a proxy, might hit the DB on every access, causing N+1 queries across a table of thousands of Shipments.

You must verify:

- What eager/lazy loading and caching did the old getter perform?
- Are there new queries, repeated queries, or lost caches?
- Did sync change to async or vice versa?
- Did transaction boundaries and I/O timing change?
- Does looping over many Shipments increase query count?
- If a query fails, at which call site does the error appear?

A read model/snapshot loaded properly by the repository can be safer than exposing an ORM entity. **Remove Middle Man does not automatically improve performance.**

### 11.2. Granular Access Permissions

A facade might let callers read only **delivery city** while hiding phone numbers and street addresses. If replaced by `getCustomer()` returning the entire object, callers might accidentally view or log PII. Choosing a narrow interface is **not just style**—it also concerns data control.

`Readonly<FullCustomer>` does not hide sensitive fields; it only tells TypeScript callers not to reassign properties. To reduce visibility, you need an **actual projection/interface restricting exported data**, authorization, and proper serialization checks. TypeScript type erasure is not a security boundary.

### 11.3. Transactions and State-Mutating Commands

If the current wrapper `shipment.cancel()` performs validation, writes to the database, and emits events inside a transaction, deleting it so callers invoke `shipment.order().setStatus(...)` is a risky shift in responsibility. That may be a **real Facade/Use Case**, not a Middle Man.

Keep meaningful commands when they protect:

- Invariants and state transition rules.
- Context-based authentication/authorization.
- Transactions or optimistic concurrency.
- Controlled retries and idempotency.
- Event emission/outbox and auditing.
- Consistent client-facing errors.

Remove only **redundant forwarding methods**, not orchestration points holding real contracts.

### 11.4. Long-Lived Objects and Stale State

In the example, `routeView()` returns the route created when restoring the shipment. If the route changes, old views may not update, and exposing references lets callers hold snapshots too long. You must clearly decide:

- Does the view represent a **point-in-time snapshot** or **live state**?
- Is rerouting, changing country, or changing service level possible?
- When valid mutations occur, who invalidates views or updates instances?
- How many callers retain references across transactions/jobs?
- Do callers need a version number or `updatedAt` value?

If lifecycles are complex, providing a **versioned DTO snapshot** or command/query behavior on the proper owner can be better than direct delegation.

### 11.5. Thread Safety and Immutability

A singleton delegate holding `currentTenantId` or a shared mutable cache can leak state across requests. Just because callers access a delegate more directly does not mean its scope is right. Evaluate request/session/process lifetimes, ownership, and concurrency tests, especially when exposing delegates outside the composition root.

## 12. Decision Matrix: Remove, Keep, or Change the Form of Delegation?

| Real-world situation | Candidate direction | Decision point |
| --- | --- | --- |
| 20 getters solely forwarding fields of an immutable component | Expose read-only component/view and phase out getters | Callers genuinely want to read the component; API stays unbroken |
| Single `order.canCancel()` method delegating to policy | Can keep | Name expresses an Order-level decision and stays stable for callers |
| Wrapper maps legacy SDK errors to domain errors | Keep Adapter/ACL | Translating contracts, not just forwarding |
| Facade is the sole entry point enforcing auth/transactions | Keep use case | Deleting leaks system responsibilities |
| Getter returns a mutable object with many fields | Encapsulate Field, snapshot, or narrow interface | Do not break invariants or access control |
| UI needs a DTO to render a table | Read model/projection | Do not force domain classes to own every UI getter |
| Caller traverses deep object graph for one boolean | Hide Delegate / appropriate Move Method | Avoid recreating Message Chains |
| Caller needs many operations on a stable delegate | Pass delegate via capability interface | Reduces wrappers while limiting surface |
| Public SDK has unmigrated external consumers | Deprecation + time-boxed compatibility adapter | No surprise breaking changes |
| Component is lazy-loaded from DB | Dedicated repository query/view when needed | Do not hide I/O costs and N+1 |

A technique may be **right inside an internal package** yet **inappropriate in a public API**. Conclusions must be based on consumer scope and verified contracts.

## 13. Practical Workflow from Detection to Verification

```mermaid
flowchart TD
    A["Observe class with many forwarding methods"] --> B["Inventory callers, delegates, contracts"]
    B --> C["Classify: pure forwarding or real responsibility?"]
    C --> D{"Value-adding contract?"}
    D -- "Yes" --> E["Keep needed facade/adapter/use case"]
    D -- "No / not seen" --> F["Identify what capability callers actually need"]
    F --> G{"Is delegate safe to expose?"}
    G -- "No" --> H["Narrow view, snapshot DTO, or meaningful behavior"]
    G -- "Yes" --> I["Expose appropriate interface/read-only component"]
    H --> J["Lock contract with tests"]
    I --> J
    J --> K["Migrate callers step by step; keep adapter if needed"]
    K --> L["Verify invariants, errors, I/O, API"]
    L --> M{"Coupling reduced without exposing details?"}
    M -- "Not yet" --> N["Revisit API boundary, access control, ownership"]
    N --> F
    M -- "Yes" --> O["Delete consumer-free wrapper, document decision"]
```

### Step 1 — Inspect What the Wrapper Actually Does

Do not look only at one-line methods. Read **callers, compatibility comments, tests, middleware, overrides, instrumentation, error mapping**, and version contracts. A wrapper can look simple while blocking sensitive data or keeping APIs stable.

### Step 2 — Draw Dependency and Reason-to-Change Diagrams

Note which class owns data, logic, and I/O. A class that both proxies `Route` and holds Shipment policy does not necessarily need total removal. Separate **empty delegation** from **meaningful behavior**.

### Step 3 — State the Caller's Need

“UI needs originCountryCode, destinationCountryCode, serviceLevel” differs from “use case needs to know whether shipment requires review.” The first suits `RouteReadView` or a DTO; the second suits a named method/policy.

### Step 4 — Evaluate Delegate Stability and Security

Are there mutable fields, lazy relations, secrets, tokens, internal ownership, transaction handles, or per-tenant policies? If so, do not expose the raw object. Choose a **least-privilege** interface/capability or snapshot.

### Step 5 — Write Contract Tests First

Record outputs, boundaries, missing-data cases, mutations, side effects, and I/O sequences of the existing wrapper. Test all important public APIs and risky callers. If old bugs exist, separate bug fixing from refactoring.

### Step 6 — Create a Targeted New API

This could be `routeView()`, `routeSummary()`, `currentRoute(): RouteReadView`, or passing the route dependency to the caller from the composition root. Name by intent; do not add `getInnerThing()` if it still forces callers to understand an unnecessary object graph.

### Step 7 — Migrate Callers Under Control

Migrate one simple read flow first, test, and compare. Keep methods with business contracts unchanged. For external clients, add deprecation/versioning and a migration plan instead of deleting abruptly.

### Step 8 — Protect Invariants After Opening the Delegate

Test that the route cannot be mutated via the new API, no sensitive data leaks, load timing or query counts do not change, and cached state does not go stale. TypeScript `readonly` is only one part; check runtime and serialization.

### Step 9 — Check Coupling and Caller Knowledge

After refactoring, does the caller need to know more about Shipment/DB implementation? Moving from 20 getters to `shipment.getEverything().route.internalX` may have created **Message Chains** instead of an improvement. Find a better API.

### Step 10 — Measure Impact with Change Scenarios

Try three questions:

- Add `transportMode` to DeliveryRoute: must Shipment change, or can callers use Route's contract?
- Change `requiresManualReview` policy: must the UI be edited, or only the policy owner?
- Change storage schema or ORM: are callers affected, or only the mapper/repository?

A good design **reduces the number of reasons classes must change together**, not just the number of methods.

## 14. Counterexample: Removing Middle Man Creates a New Message Chain

Suppose an initial API is:

```ts
// Caller only needs a decision validated by the domain owner.
const eligible = shipment.canUseExpressDelivery();
```

If someone refactors away this method to write:

```ts
// Counterexample: caller knows more internal details.
const eligible = shipment.routeView().serviceLevel === "EXPRESS"
  && shipment.declaredValueCents <= 100_000;
```

the caller has recreated **a hypothetical policy** from two fields. If `canUseExpressDelivery` genuinely involves permissions, regions, packaging, time windows, or customer contracts, the new code may break immediately. Furthermore, the same condition may get copied across multiple controllers, creating Duplicate Code and Shotgun Surgery.

**The “middle man” label does not apply to a method just because it calls another component.** A named method representing a business decision at a stable boundary may need to stay, even if its internal implementation is simple.

### When a Getter Can Be an Intentional Public Contract

`customer.emailForReceipt()` may simply return a value from `profile.contact.email`, yet it implies an **address permitted for receipts**, possibly involving validation or notification consent policy. Changing it to `customer.profile.contact.email` makes callers pick addresses themselves or forget security rules.

Conversely, a getter like `order.getOrderId()` returning an immutable ID can be completely valid and needs no refactoring just for being one line. **A small amount of delegation does not constitute a high-priority problem** if there is no real maintenance risk.

## 15. Common Pitfalls

### 15.1. Deleting Every Wrapper Upon Seeing One Line

A wrapper may be the point of **logging, auth, deprecation, lazy loading, fallback, or error normalization**. Read the implementation and contract; tests are evidence, not just code brevity.

### 15.2. Returning a Mutable Delegate Instead of a Restricted View

Callers directly assign state, bypass invariants, and desynchronize caches. Choose immutable values, read-only interfaces, snapshots, or meaningful command methods; compile-time checks do not replace runtime protection.

### 15.3. Using `Readonly` to Hide Secrets

`Readonly<InternalUser>` still contains secrets or private fields at runtime if the actual object is returned. TypeScript only restricts assignment during type-checking; it does not strip data. For sensitive data, create a **new projection** containing only permitted fields.

### 15.4. Forcing UI to Build Unnecessary Domain Methods

A UI that only needs display fields from a DTO does not necessarily need to call a domain facade field by field. An appropriate query/read model can be lower-coupling and more efficient.

### 15.5. Deleting a Use Case Just Because It Calls One Other Service

An application service method may manage transactions, retries, auth, error mapping, or package boundaries. If deleted, controllers take on responsibilities that do not belong to them.

### 15.6. Keeping an Adapter Forever Without Reason

If public consumers have migrated and no compatibility contract remains, a forward-only adapter can become a real Middle Man. Require an owner, retirement criteria, and evidence before deleting. Do not keep legacy code solely because “we might need it someday.”

### 15.7. Making Views Too Broad “So We Won't Have to Edit Later”

A `RouteEverythingView` containing internal IDs, ORM metadata, mutable stops, pricing caches, and credentials is **too wide an API surface**. It increases coupling and risks data exposure. Start from capabilities the caller actually needs and expand carefully as use cases arise.

### 15.8. Ignoring Object Identity and Post-Restore Changes

Callers hold `routeView()` for a long time; the route gets rerouted in Shipment or in the database, yet the view is not updated. Clarify snapshot vs. live, mutation ownership, and versioning. If current data is required, call a managed query rather than pretending a reference is always fresh.

### 15.9. Hiding N+1 Behind a “Read” Method

A view method may trigger lazy loading; calling it in a loop creates many queries. Test ORM query count and transactions at integration level when needed.

### 15.10. Optimizing by Class Count or Line Count

Eliminating three wrappers while creating an interface twice as large, extra adapters, and new dependency cycles may **not** improve maintainability. Evaluate by reasons to change, boundaries, and measurable effectiveness.

## 16. Useful Metrics and Evidence

| Signal | Supports decision | Does not conclude |
| --- | --- | --- |
| Ratio of forward-only methods | Finding Middle Man candidates | That 100% forwarding is always a bug |
| Frequency of delegate changes forcing wrapper edits | Coupling and maintenance cost | That every wrapper change is useless |
| Number of callers needing three+ getters on same component | Callers may need a view/component | That exposing raw object directly is always safe |
| Number of unmigrated public API consumers | Compatibility cost | That zero internal callers means safe to delete |
| Invariant bypasses after exposing mutable state | Risk of Remove Middle Man | That all reference sharing is wrong |
| Business methods moving from owner to UI | Feature Envy/Shotgun Surgery risk | That all conditions in UI are unreasonable |
| Queries per use case | Lazy-loading/N+1 risk | That Hide Delegate itself causes queries |
| Serialization or auth regressions | Evidence of broken boundary | That unit tests sufficiently cover security/persistence |
| Review time when changing route | API understandability | That fewer minutes always equals better design |
| New dependencies or dependency cycles | Potential coupling increase | That every dependency is bad |

**Do not set a KPI to “eliminate all forwarding methods.”** A stable API may require several forwarding layers, especially at public, auth, or external protocol boundaries. Success is **callers understanding the right capabilities to use, invariants and contracts staying protected, and change costs genuinely dropping**.

## 17. Applied Exercises

### Exercise A — Three Forwarding Getters

`Shipment` has `originCountryCode()`, `destinationCountryCode()`, and `serviceLevel()`, each merely returning `DeliveryRoute` values. One screen uses all three. What API would you consider to reduce Middle Man?

*Hint:* If the route is immutable and the data is allowed to be exposed, you can return a narrow `RouteReadView` or snapshot; UI works with the appropriate component. Do not return a raw mutable route or expose ORM relations just to cut getters.

### Exercise B — A Forwarding Method with Real Meaning

`Shipment.requiresManualReview()` simply calls `reviewPolicy.evaluate(shipment)`. A reviewer wants to delete it because it is “one line calling a delegate.” What needs verification?

*Hint:* Is it a **stable business question** on Shipment/use case? Does it encapsulate context and valid permissions? Keep meaningful methods when they protect a contract, even if implementation only forwards.

### Exercise C — Is a Readonly Interface Safe Enough?

A `ReadonlyCustomer` interface contains `email`, `phone`, `accessToken`, and `passwordHash`. The API returns the actual object while marking every field `readonly`. Does it achieve “do not expose details”?

*Hint:* No. Readonly only blocks assignment during type-checking; it does not strip sensitive fields at runtime. You need a projection/DTO containing only permitted data, auth, and contract tests.

### Exercise D — Wrapper with Lazy Loading

An old wrapper `shipment.routeCode()` read from a cache loaded in the initial query. After exposing `shipment.routeView()`, each call triggers an ORM lazy query. What should be measured?

*Hint:* Query count, N+1, load timing, transactions, errors, and performance on real use cases. You may need fetch/batch projections rather than returning an ORM proxy.

### Exercise E — Public API Not Yet Removable

A package published `Shipment.routeOriginCountryCode()` for external JavaScript clients. The internal TypeScript app migrated to `routeView()`; repo search shows zero old callers. Can it be deleted immediately?

*Hint:* Not sufficient. Inventory public contracts, consumer versions, deprecation, and versioning. Keep the wrapper intentionally until migration criteria are satisfied.

### Exercise F — Removing a Facade Drops Authorization

`DocumentFacade.download(id)` checks permissions and calls `storage.read(id)`. A reviewer wants the controller to call `storage.read(id)` directly. Is that a reasonable Remove Middle Man?

*Hint:* No if access control is dropped. The facade is a security/use-case boundary. If restructuring, you must preserve authorization and test both authorized and unauthorized users.

### Exercise G — Middle Man vs. Message Chains

Removed `order.customerEmail()` and had UI read `order.customer.profile.contact.email`. Across three UIs, every place needs edits when profile structure changes. What should be prioritized here?

*Hint:* Callers only need **the email address for a specific purpose**; keep meaningful behavior or create a read model. Do not eliminate delegation only to create deep chains and Shotgun Surgery.

### Exercise H — Mutable Component

`Order.getItems()` returns a mutable array directly. Callers use `push()` and bypass validation. How would you change the API?

*Hint:* Provide an `itemsView()` snapshot or `ReadonlyArray` with proper immutability enforcement, and an `addItem` command protecting invariants. Shallow readonly is insufficient if elements remain mutable.

### Exercise I — Two Independent Reasons to Change

`Shipment` contains wrappers for route, insurance pricing, and carrier tracking. Route changes frequently while pricing policy is managed by another team. Should everything be grouped into `ShipmentDetailsFacade` because callers just want one object?

*Hint:* Beware a new Large Class/Middle Man. Split capabilities or views by use case; let independent policies keep separate owners and coordinate only at appropriate boundaries.

### Exercise J — Which Tests Prove a Better Refactoring?

A PR deletes ten forwarding methods, adds a `getDelegate()`, and tests equivalent output. Afterward, controllers access `delegate.internal.state`. Tests remain green. What evidence is missing?

*Hint:* Coupling and invariants must be checked, not just output. Check whether callers know more implementation details, whether mutation paths exist, whether Message Chains appeared or auth/validation dropped, and whether changing the delegate still causes wide edits.

### Remove Middle Man Review Sheet

```text
Candidate:             ShipmentBefore route forwarding methods
Signal:                Origin/destination/serviceLevel only delegate
Actual caller:         Dispatch card needs route info to display
Meaningful behavior:   requiresManualReview() combines route + value
Data owner:            DeliveryRoute
Policy owner:          Shipment or corresponding domain policy
Mutable delegate?:     No in example; primitives + frozen instance
Proposed API:          routeView(): RouteReadView
Do not expose:         Mutable route record, repository, ORM state, secrets
Result contract:       "VN -> TH | EXPRESS", strict > 100000
Contracts to preserve: Same label, review, errors, serialization/permissions
Public consumers:      Inventory; keep adapter/deprecation if needed
Risks:                 Live vs snapshot, lazy load, N+1, API breaking
Tests:                 Before/after outputs, boundaries, immutable view
Success:               Fewer empty wrappers, no policy duplication in callers
Do not do:             Do not expose the entire object graph
```

## Remember

**Balance giving callers access to the right component without over-exposing details.** Middle Man is worth addressing when a class merely duplicates batches of delegate calls, forcing changes through two API surfaces without clear value. You can use **Remove Middle Man**, **Inline Method**, or expose an appropriate **read-only capability/view** to reduce forwarding. Yet **do not** let callers mutate state, view sensitive data, know ORM details, or duplicate business policies. Keep delegating methods with **real meaning and contracts**, such as domain behavior, compatibility Adapters, authorization-protecting Facades, or transaction-managing Application Services. Decide based on **actual callers, responsibilities, contract tests, API compatibility, I/O, and coupling metrics**. Good refactoring does not delete every intermediary layer; it places **access paths at the right level, protects encapsulation, and helps components change more independently**.
