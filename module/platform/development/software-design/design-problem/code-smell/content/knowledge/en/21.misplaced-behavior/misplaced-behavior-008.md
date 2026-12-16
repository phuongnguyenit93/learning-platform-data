# Verifying Class Contracts and Responsibilities After Relocating Behavior

> **Chapter:** Misplaced Behavior  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; verify them using context, tests, and metrics before refactoring, rather than editing code mechanically.

**Move Method** is a familiar technique when a method's behavior appears to belong to another object. A service repeatedly reading fields of `Order` to decide whether the order can be cancelled may show signs of **Feature Envy**: a rule governing `Order` state lives outside the state's owner. Moving that rule into `Order.cancel()` can improve cohesion and reduce the risk of multiple callers creating invalid states.

Yet moving a method does not automatically guarantee a better design. You can accidentally couple **Order** to databases, payment gateways, and event buses; alter read/write ordering; misplace authorization checks; change rejection errors; drop timestamp checks; or create dual sources of state truth. The "after" code may look cleaner while class contracts and observable behavior have quietly broken.

This lesson focuses on two verifications that must go together:

1. **Contract:** Do preconditions, state, outputs, errors, side-effect order, timing, compatibility, and access control still hold?
2. **Responsibility:** Who owns invariants, who decides policies, who orchestrates I/O, and who owns transactions and future changes?

The ultimate goal is not "move as many methods into entities as possible," but **each rule having one clear accountable home, classes with testable contracts, and zero unintended behavior changes when relocating code**.

After this lesson, you will be able to:

- Locate misplaced behavior using a **method–field–reason-to-change matrix**, callers, and change history.
- Distinguish **Move Method**, **Extract Method**, **Extract Class**, **Encapsulate Field**, and keeping an independent **domain/application service**.
- Write a **before/after contract table** covering outputs, mutations, exceptions, I/O, ordering, and boundary conditions.
- Move business behavior to the state-owning object without pulling repositories or event publishers into entities.
- Test before/after behavior with Vitest, fake repositories, fake clocks, and side-effect traces.
- Spot subtle shifts in transactions, ORM tracking, concurrency, serialization, APIs, and event contracts.
- Review class boundary quality with evidence rather than counting methods moved.

## 1. What Does "Misplaced" Behavior Mean?

In object-oriented design, a method may be **making decisions using another object's data**, or repeatedly changing that object's state through getters/setters. When responsibilities are misplaced, every caller must understand **what internal states the object holds and how to keep them valid**.

Small example:

```ts
type OrderStatus = "PLACED" | "SHIPPED" | "CANCELLED";

type OrderData = {
  id: string;
  status: OrderStatus;
};

class CheckoutCoordinator {
  // Scattered approach: caller decides Order state transitions itself.
  markCancelled(order: OrderData): void {
    if (order.status !== "PLACED") {
      throw new Error("Order is not cancellable");
    }
    order.status = "CANCELLED";
  }
}
```

If `OrderData` is a **domain object owning order lifecycles**, `CheckoutCoordinator` reading and directly mutating its status can signal misplaced behavior. Yet if `OrderData` is solely an **API DTO/record**, it needs no methods itself. You may need a separate domain entity/aggregate rather than adding logic onto DTOs.

To conclude, ask **who owns the data**, which **invariants** must hold, and whether **business decisions genuinely share one reason to change**.

### Indicative Signals, Not Yet Sufficient Proof

| Observation | Possibly Related Code Smell | What to Verify |
| --- | --- | --- |
| Service repeatedly reads `order.status`, `order.placedAt`, and mutates state | **Feature Envy / Misplaced Behavior** | Does the rule belong to Order's lifecycle? |
| Multiple controllers apply cancellation checks | **Duplicate Code** | Do they share one cancellation contract or vary by channel/user? |
| Changing cancellation window forces edits across controller, batch job, API | **Shotgun Surgery** | Is there one shared policy source or multiple separate rules? |
| Entity has many getters/setters yet few meaningful APIs | **Data Class** | Must the entity guard invariants, or is it just a DTO? |
| Application service mixes validation, calculation, I/O, publishing in one long method | **Long Method** | Which slice is domain rule and which is orchestration? |
| After Move Method, entity knows database, email, payment, analytics | **Large Class / Coupling** | Did we push too many responsibilities onto the entity? |
| Method reads data from two distinct aggregates | Potentially valid domain policy | Do not force into one aggregate just because it reads many fields |

Never apply a naive rule like "method uses more fields of class B than A ⇒ always move to B." That is only an **investigation signal**. An inventory allocation policy may read multiple `Warehouse` instances while belonging to a domain service because no single warehouse owns allocation across warehouses.

## 2. Contracts to Verify Reach Beyond Function Signatures

When moving `calculate()` or `cancel()`, compilers catch only a fraction of changes. Two methods with identical return types can behave **completely differently**.

| Contract Aspect | Before and After Move Method Questions |
| --- | --- |
| **Preconditions** | Which states, permissions, timestamps, or inputs are allowed? |
| **Return value** | Are type and value preserved? Snapshot, ID, or mutable object? |
| **State invariants** | On success, which states change? Which states must remain untouched? |
| **Failure paths** | Which messages/error types appear, and at which step? Is anything saved/published on failure? |
| **I/O sequence** | Do load, clock read, validation, save, and publish stay in exact order? |
| **Call counts & async** | Are gateways/repositories called extra times? Was an `await` dropped? |
| **Observation timing** | Are clock/config/rates read once or multiple times? |
| **Identity & aliasing** | Does switching from shared reference to copy alter ORM or other callers' behavior? |
| **Transactions** | Does logic remain inside the unit of work; do errors roll back as before? |
| **API / events** | Do JSON shapes, event types, publish ordering, or compatibility rules change? |
| **Concurrency** | Can two requests bypass invariants when reading the same record version? |
| **Security** | Does authorization remain at a trusted boundary, never skipped? |

To preserve behavior, protect **observable behavior**, not merely whether post-refactor code compiles or happy-path unit tests pass.

### Two Distinct Goals to Keep Separate

- **Pure refactoring:** relocate responsibilities while preserving outputs, errors, and side effects per the existing contract.
- **Bug fix / business enhancement:** alter cancellation conditions, change event ordering, add validation, mitigate races, or switch persistence protocols.

Both kinds of work can happen in the same project, yet **scope and tests must be stated separately**. Mixing Move Method with transaction rewrites makes regressions hard to diagnose.

## 3. Case Study: Cancellation Rules Living Inside a Service

Suppose a system allows cancelling an order within **24 hours of placement**, provided its status is `PLACED`. On success, status becomes `CANCELLED`, the repository saves it, and the publisher emits `OrderCancelled`.

This is an **illustrative rule**, not a specific e-commerce platform policy. Timestamps are Unix milliseconds. To focus on Move Method, assume the repository returns a **valid detached record copy**, `save` persists by value, and external inputs are already authenticated/authorized.

### 3.1. Shared Types, Dependencies, and Constants

```ts
type OrderStatus = "DRAFT" | "PLACED" | "SHIPPED" | "CANCELLED";

type OrderRecord = {
  id: string;
  placedAtEpochMs: number;
  status: OrderStatus;
};

type CancelledEvent = Readonly<{
  type: "OrderCancelled";
  orderId: string;
  cancelledAtEpochMs: number;
}>;

interface OrderRepository {
  load(id: string): Promise<OrderRecord>;
  save(record: OrderRecord): Promise<void>;
}

interface OrderEventPublisher {
  publish(event: CancelledEvent): Promise<void>;
}

interface Clock {
  nowEpochMs(): number;
}

const CANCELLATION_WINDOW_MS = 24 * 60 * 60 * 1000;
```

Important repository assumption: `load()` returns a copy without ORM identity maps or lazy-loading proxies, and `save()` accepts a complete record. If a real system tracks entity mutations by reference, replacing objects with fresh snapshots **can alter persistence semantics**; evaluate this during integration verification.

### 3.2. Before Move Method: Service Decides and Updates Everything

```ts
class CancelOrderServiceBefore {
  constructor(
    private readonly repo: OrderRepository,
    private readonly publisher: OrderEventPublisher,
    private readonly clock: Clock
  ) {}

  async cancel(orderId: string): Promise<void> {
    const record = await this.repo.load(orderId);
    const nowMs = this.clock.nowEpochMs();

    if (record.status !== "PLACED") {
      throw new Error("Order is not cancellable");
    }
    if (nowMs - record.placedAtEpochMs > CANCELLATION_WINDOW_MS) {
      throw new Error("Cancellation window expired");
    }

    record.status = "CANCELLED";
    await this.repo.save(record);

    await this.publisher.publish({
      type: "OrderCancelled",
      orderId: record.id,
      cancelledAtEpochMs: nowMs
    });
  }
}
```

Reading this single method reveals two responsibilities:

1. **Order rules:** which status allows cancellation, the 24-hour window, updating `status`.
2. **System orchestration:** loading the order, reading the clock, persisting the change, publishing the event.

A service handling both **is not automatically wrong**, yet if API endpoints, admin jobs, and batch workers each re-implement status rules, logic gets duplicated. Adding a new condition like "orders handed to carrier cannot be cancelled" could require multi-site edits.

### 3.3. Observable Contract of the Before Version

| Scenario | Persisted Status | Event | Error / Outcome |
| --- | --- | --- | --- |
| `PLACED`, timestamp within 24 hours | `CANCELLED` | 1 `OrderCancelled` | Resolves `void` |
| `PLACED`, **exactly** 24 hours | `CANCELLED` | 1 event | Resolves, because check uses `>` |
| `PLACED`, **over** 24 hours by 1 ms | Not saved | Not published | `Cancellation window expired` |
| `DRAFT`, `SHIPPED`, or `CANCELLED` | Not saved | Not published | `Order is not cancellable` |
| `repo.load` rejects | Not saved | Not published | Propagates load error |
| `repo.save` rejects | Not published | Not published | Propagates save error |
| `publisher.publish` rejects after save | Record saved | Publish attempted | Propagates publish error |
| `clock.nowEpochMs()` | Called **once after load** | Same value used in event | Not re-fetched in new helpers |

Note on **timestamps prior to placement**: illustrative code does not check `nowMs < placedAtEpochMs`, so anomalous timestamps could still allow cancellation if status is valid. That is a limitation of the **existing** contract, not advice to preserve bugs forever. If adding clock validation, mark it as a **behavioral change** with dedicated tests.

Likewise, this snippet does not handle transactions or outbox; if `save` succeeds yet `publish` fails, the order is cancelled even though the event was never sent. Move Method **does not fix that risk automatically**.

## 4. After Move Method: Order Owns Status Rules, Service Owns I/O

One responsibility split moves `cancel(nowMs)` onto **Order**. The service keeps the repository, clock, and publisher, and controls execution flow. The entity never loads itself, saves itself, or emits events directly.

### 4.1. Order Guards the Cancellation Invariant

```ts
class Order {
  private constructor(
    readonly id: string,
    readonly placedAtEpochMs: number,
    private status: OrderStatus
  ) {}

  // In this example, repository data is assumed pre-validated.
  static restore(record: Readonly<OrderRecord>): Order {
    return new Order(
      record.id,
      record.placedAtEpochMs,
      record.status
    );
  }

  cancel(nowMs: number): void {
    if (this.status !== "PLACED") {
      throw new Error("Order is not cancellable");
    }
    if (nowMs - this.placedAtEpochMs > CANCELLATION_WINDOW_MS) {
      throw new Error("Cancellation window expired");
    }

    this.status = "CANCELLED";
  }

  snapshot(): OrderRecord {
    return {
      id: this.id,
      placedAtEpochMs: this.placedAtEpochMs,
      status: this.status
    };
  }
}
```

**What did not change:** identical order of both checks, identical `>` operator, identical errors, and identical mutation of `status` **only after both checks pass**. `cancel()` touches no database, event bus, or global clock; time is supplied **once** via parameter.

**What improved:** callers cannot ask the entity to cancel by assigning `status` through normal public APIs. Other callers can reuse `order.cancel(nowMs)` to enforce the same rule. Avoid creating a `setStatus()`/`getStatus()` pair and letting services continue deciding externally; that changes syntax without reassigning responsibility.

TypeScript `private` is a **compile-time** fence, not a security wall against arbitrary runtime JavaScript. Real systems must enforce module boundaries, runtime validation, and client authorization. `snapshot()` returns a new object with three primitive fields, so mutating the snapshot does not mutate the entity here; if nested objects or arrays appear, consider deep copies or immutable data.

### 4.2. Service After Move Method Retains Clear Responsibilities

```ts
class CancelOrderServiceAfter {
  constructor(
    private readonly repo: OrderRepository,
    private readonly publisher: OrderEventPublisher,
    private readonly clock: Clock
  ) {}

  async cancel(orderId: string): Promise<void> {
    const order = Order.restore(await this.repo.load(orderId));
    const nowMs = this.clock.nowEpochMs();

    order.cancel(nowMs);
    await this.repo.save(order.snapshot());

    await this.publisher.publish({
      type: "OrderCancelled",
      orderId: order.id,
      cancelledAtEpochMs: nowMs
    });
  }
}
```

This version preserves the sequence:

```text
load(orderId)
  -> read nowMs once
  -> Order.cancel(nowMs) [check status, window, mutate]
  -> save(snapshot)
  -> publish(OrderCancelled)
  -> resolve
```

If `order.cancel()` throws, **no** save and **no** publish occur. If save fails, **no** publish occurs. If publish fails after save, state remains saved per repository assumptions. The new version **does not promise cross-database/event-bus consistency** absent from the original code.

Not every design needs to split entity and application service into this exact class count. What matters is the boundary: **state-transition rules** belong to the domain model, while **I/O and side-effect timing** are managed in the use case.

### 4.3. Before and After Responsibility Matrix

| Responsibility | Before Move Method | After Move Method |
| --- | --- | --- |
| Check `status === "PLACED"` | `CancelOrderServiceBefore` | `Order.cancel()` |
| Check 24-hour window | `CancelOrderServiceBefore` | `Order.cancel(nowMs)` |
| Update status to `CANCELLED` | Service mutates record | Order mutates internal state |
| Load/save record | Repository called by service | **Unchanged:** service calls repository |
| Get current time | Clock called by service | **Unchanged:** service calls clock |
| Publish event after save | Service | **Unchanged:** service |
| Enforce caller authorization | Outside example, at trusted boundary/use case | **Do not auto-move to Order** if needing external identity/roles |
| Control transactions and retries | Unhandled in example | Unhandled; requires separate design |
| ORM/JSON mapping | Repository/adapter | Repository/adapter; ensure snapshot compatibility |

What is expected is not an entity with more methods, but **changes tied to order state sharing one owner** and **no inverted dependencies from domain to infrastructure**.

### 4.4. Class Diagram and Dependency Flow

```mermaid
flowchart LR
    API["HTTP/API Adapter"] --> S["CancelOrderService"]
    S --> R["OrderRepository"]
    S --> C["Clock"]
    S --> P["OrderEventPublisher"]
    R --> REC["OrderRecord - DTO"]
    S --> O["Order - domain owner"]
    O --> INV["cancel(nowMs): guards invariants"]
    O --> SNAP["snapshot(): new record"]
    SNAP --> R
```

No arrows point from `Order` to repository, publisher, or API adapter. The diagram does not claim domain may never depend on any abstraction; it emphasizes **separating infrastructure concerns from local state rules** in this concrete case.

## 5. Verifying Outcomes and Errors with Vitest

A refactoring needs a confirmed **behavior baseline** before moving code. Here we use Vitest with a fake repository, fake clock, and fake publisher. The aim is running **the same contract test suite** against both service versions without a real database or message broker.

### 5.1. Fixture Observing I/O, Persisted State, and Failures

```ts
import { describe, expect, it } from "vitest";

type FailurePoint = "load" | "save" | "publish" | undefined;

function createFixture(
  initial: OrderRecord,
  nowMs: number,
  failure?: FailurePoint
) {
  let stored = { ...initial };
  const trace: string[] = [];
  const events: CancelledEvent[] = [];

  const repo: OrderRepository = {
    async load(id) {
      trace.push("load");
      if (failure === "load") throw new Error("Load failed");
      if (id !== stored.id) throw new Error("Order not found");
      return { ...stored };
    },
    async save(record) {
      trace.push("save");
      if (failure === "save") throw new Error("Save failed");
      stored = { ...record };
    }
  };

  const clock: Clock = {
    nowEpochMs() {
      trace.push("clock");
      return nowMs;
    }
  };

  const publisher: OrderEventPublisher = {
    async publish(event) {
      trace.push("publish");
      if (failure === "publish") throw new Error("Publish failed");
      events.push({ ...event });
    }
  };

  return {
    repo,
    publisher,
    clock,
    trace,
    events,
    stored: () => ({ ...stored })
  };
}

const placedAtMs = Date.parse("2025-03-01T12:00:00.000Z");

const startingOrder: OrderRecord = {
  id: "ORDER-100",
  placedAtEpochMs: placedAtMs,
  status: "PLACED"
};
```

The fixture **deliberately returns copies** on `load()` and stores **copies** on `save()`. This is not a simulation of every ORM; it is a baseline matching the case study's assumptions. If a real repository uses identity maps, unit-of-work dirty checking, or patch updates, add tests directly on that real adapter.

### 5.2. Running One Contract Suite Across Both Versions

```ts
const serviceVersions = [
  { name: "before", Service: CancelOrderServiceBefore },
  { name: "after", Service: CancelOrderServiceAfter }
] as const;

describe.each(serviceVersions)(
  "CancelOrderService $name contract",
  ({ Service }) => {
    it("cancels within window, saves first, then publishes", async () => {
      const nowMs = placedAtMs + 2 * 60 * 60 * 1000;
      const f = createFixture(startingOrder, nowMs);
      const service = new Service(f.repo, f.publisher, f.clock);

      await service.cancel("ORDER-100");

      expect(f.stored().status).toBe("CANCELLED");
      expect(f.trace).toEqual(["load", "clock", "save", "publish"]);
      expect(f.events).toEqual([
        {
          type: "OrderCancelled",
          orderId: "ORDER-100",
          cancelledAtEpochMs: nowMs
        }
      ]);
    });

    it("exactly 24 hours is still cancellable", async () => {
      const f = createFixture(
        startingOrder,
        placedAtMs + CANCELLATION_WINDOW_MS
      );
      const service = new Service(f.repo, f.publisher, f.clock);

      await service.cancel("ORDER-100");

      expect(f.stored().status).toBe("CANCELLED");
      expect(f.events).toHaveLength(1);
    });

    it("24 hours + 1 ms neither saves nor publishes", async () => {
      const f = createFixture(
        startingOrder,
        placedAtMs + CANCELLATION_WINDOW_MS + 1
      );
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Cancellation window expired");

      expect(f.stored().status).toBe("PLACED");
      expect(f.trace).toEqual(["load", "clock"]);
      expect(f.events).toEqual([]);
    });

    it.each(["DRAFT", "SHIPPED", "CANCELLED"] as const)(
      "status %s is rejected",
      async status => {
        const f = createFixture(
          { ...startingOrder, status },
          placedAtMs + 1000
        );
        const service = new Service(f.repo, f.publisher, f.clock);

        await expect(service.cancel("ORDER-100"))
          .rejects.toThrow("Order is not cancellable");

        expect(f.trace).toEqual(["load", "clock"]);
        expect(f.events).toEqual([]);
        expect(f.stored().status).toBe(status);
      }
    );
  }
);
```

Boundary checks at `24 hours` and `24 hours + 1 ms` catch accidental edits changing `>` to `>=` or reordering conditions. The trace test catches moving `clock.nowEpochMs()` before `load`, omitting `await save`, or publishing before saving—differences invisible to status-only tests.

### 5.3. Testing Each Dependency Failure Path

```ts
describe.each(serviceVersions)(
  "CancelOrderService $name failures",
  ({ Service }) => {
    it("when load fails, does not read clock, save, or publish", async () => {
      const f = createFixture(startingOrder, placedAtMs, "load");
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Load failed");

      expect(f.trace).toEqual(["load"]);
      expect(f.events).toEqual([]);
    });

    it("when save fails, does not publish event", async () => {
      const f = createFixture(startingOrder, placedAtMs, "save");
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Save failed");

      expect(f.trace).toEqual(["load", "clock", "save"]);
      expect(f.stored().status).toBe("PLACED");
      expect(f.events).toEqual([]);
    });

    it("when publish fails after save, saved status remains persisted", async () => {
      const f = createFixture(startingOrder, placedAtMs, "publish");
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Publish failed");

      expect(f.trace)
        .toEqual(["load", "clock", "save", "publish"]);
      expect(f.stored().status).toBe("CANCELLED");
      expect(f.events).toEqual([]);
    });
  }
);
```

The final test **does not claim this architecture guarantees event delivery**; it accurately captures an existing risk. If the system cannot afford lost events after saving, it may need a **transactional outbox**, replay/idempotency mechanisms, or a different transaction design with dedicated integration tests. Do not sneak such semantic changes into a pure method-move PR.

### 5.4. Testing Entity Boundaries Directly After Moving

```ts
describe("Order domain responsibility", () => {
  it("cancel updates status through a meaningful behavior", () => {
    const order = Order.restore(startingOrder);

    order.cancel(placedAtMs + 1000);

    expect(order.snapshot()).toEqual({
      ...startingOrder,
      status: "CANCELLED"
    });
  });

  it("does not mutate when window expired", () => {
    const order = Order.restore(startingOrder);

    expect(() =>
      order.cancel(placedAtMs + CANCELLATION_WINDOW_MS + 1)
    ).toThrow("Cancellation window expired");

    expect(order.snapshot().status).toBe("PLACED");
  });

  it("snapshot does not expose a path to mutate entity state", () => {
    const order = Order.restore(startingOrder);
    const exported = order.snapshot();

    exported.status = "SHIPPED";

    expect(order.snapshot().status).toBe("PLACED");
  });
});
```

Entity tests confirm **the rule lives in its new home and is enforced there**. Yet entity tests **do not replace** application service contract tests, because load/save/publish ordering and infrastructure errors remain the service's responsibility.

### 5.5. Do Not Compare Two Versions Only Against Each Other

A test asserting only:

```ts
// Insufficient to prove business correctness if both share the same bug.
expect(afterResult).toEqual(beforeResult);
```

can merely verify two implementations repeat the same flawed formula. When moving a method, maintain **independent expected values** from a confirmed contract (e.g., 24 hours succeeds, 24 hours + 1 ms fails), plus caller and trace tests. When legacy contracts have bugs, write **a test documenting the legacy bug and a test for the desired contract** in an explicitly scoped bug fix.

## 6. Verifying Responsibilities: Which Class Has Authority to Decide What?

Move Method is a decision about **rule ownership**, not raw copy/paste. After moving, review every class with these questions.

### 6.1. Does the Domain Object Own the Right Local Invariants?

`Order.cancel(nowMs)` uses Order's fields to guard the **state-transition rule** and mutate `status`. This fits well when the business treats Order/aggregate as the cancellation lifecycle owner. Related behaviors share a **reason to change**.

However, if cancellation policies vary by carrier, item category, seller agreement, or require reconciling multiple aggregates, the whole decision may not belong to a single Order. You may need:

- A `CancellationPolicy` taking well-defined data and returning a decision.
- An application/domain service loading required sources.
- `Order.cancel(...)` performing only valid state transitions once the policy clears it.
- Appropriate transactions/units of work protecting the update.

Do not inject payment gateways, API clients, and repositories into entities just because a method relates to Order.

### 6.2. Does the Application Service Still Orchestrate Properly?

The service should clearly express the use-case flow: load record, read clock, ask the entity to act, save, and publish per contract. A service calling only a few methods is not "redundant" when it manages **side-effect and transaction boundaries**.

Conversely, a service filled with dozens of `if (order.status === ...)` assigning status across branches signals rules have not moved to their owner. Aim to avoid both extremes:

- **Anemic domain model:** entities reduced to getters/setters while all rules sit in services.
- **God entity:** entity knowing databases, auth, email, payment, billing, shipping, and UI.

### 6.3. Do Repositories/Adapters Still Handle Storage Only?

A repository knows **how** to read and write state. It may handle mappings, concurrency tokens, transactions, or query tuning, yet should not become the sole enforcer of "only PLACED orders can cancel" when that rule belongs to the aggregate. Moving rules onto ORM models is not always right either: if ORM entities are technical DTOs with lazy loading, consider separate domain models and mappers.

### 6.4. Who Still Owns Publishers and Timing?

Publishers dispatch events; services decide **when to dispatch**. If `Order.cancel()` needs to produce a **pure-data domain event**, consider returning it or recording it internally for the application service/outbox to process. Do not inject an `EventBus` into an entity and fire it directly inside a domain method.

**Publishing events after commit** is a cross-boundary contract; moving a method does not create that guarantee by itself.

## 7. Method–Field–Reason-to-Change Matrix Before Move Method

To avoid gut-feel moves, sketch a brief table:

| Method or Step | Key Fields / Data | Other Dependencies | Reason to Change | Suitable Home |
| --- | --- | --- | --- | --- |
| Check `status === PLACED` | `Order.status` | None | Order lifecycle rules | Order |
| Check 24-hour window | `placedAtEpochMs`, `nowMs` | Window policy may change | Order cancellation rule or CancellationPolicy | Order / Policy |
| Set `status = CANCELLED` | `Order.status` | None | Aggregate state transition | Order |
| Get current time | Not owned by Order | Clock | Infrastructure / time source | Application service |
| Load/save | `OrderRecord` | Database / ORM | Persistence schema and transactions | Repository / service |
| Publish `OrderCancelled` | Event data | Broker / outbox | Integration contract | Application service / outbox |
| Verify caller may cancel | Identity, roles, ownership | Authz / policy | Security and use case | Boundary / service / policy |
| Refund upon cancellation | Order + payment state | Payment gateway / ledger | Payment / compensation | Separate use case / domain policy |

**Key question:** if the 24-hour window changes to 12 hours, which class must change? If the message broker or ORM changes, must `Order.cancel()` change? Healthy boundaries keep unrelated reasons to change decoupled.

No "field-read line count" or single metric picks the owner automatically. Evidence comes from **semantics, lifecycles, reasons to change, and tests**.

## 8. Contracts That Break Easily Even When Unit Tests Pass

### 8.1. ORM Tracking and Identity Maps

In our example, `Order.restore(record)` constructs a fresh domain instance, `snapshot()` creates a new record, and `repo.save(record)` accepts by value. If a real repository **tracks entities by reference**, switching to detached snapshots can prevent the ORM from detecting dirty fields or drop required relations/lazy proxies.

Verify:

- Does `load()` return a detached DTO or a managed entity?
- Does `save()` update by ID, merge, dirty-check, or insert?
- Are version fields, optimistic locks, `updatedAt`, and audit fields preserved?
- Do status/enum mappings and nullable fields preserve schema?
- Do other callers retain references to the old record expecting in-place mutation?
- Does one transaction span both load and save in the same unit of work?

If answers differ from assumptions, you may need **mappers/adapters or a different refactoring strategy**. Do not rewrite ORM plumbing outside task scope just to make entities look "clean."

### 8.2. Concurrency and Races When Two Requests Cancel Simultaneously

Two requests both read `PLACED`, both invoke `order.cancel()` on separate instances, and both save. **Both may publish `OrderCancelled`** without persistence-level concurrency control. Moving logic into Order protects invariants **within one instance**, without creating atomicity across instances.

System-specific solutions include:

- Optimistic concurrency/version fields and compare-and-swap on save.
- Transaction isolation / row locks or conditional updates.
- Event/outbox and idempotency to prevent duplicate publishes.
- Integration tests with two interleaved transactions or requests.

**This is an independent problem** that must be called out explicitly if causing bugs; never claim Move Method solved it.

### 8.3. Transactions, Save, and Publish

If `repo.save()` resolves while changes are only **staged** inside an uncommitted transaction, calling `publish()` immediately afterward lets consumers receive events before the cancellation is visible—or worse, events leak if commit fails. "Publish after save" **does not automatically mean publish after commit**.

Run integration tests covering commit visibility, rollbacks, and outbox per system contracts. Never casually reorder publish/commit in a change meant solely to relocate state rules.

### 8.4. Clock Read Timing and Time Policies

If the before version read the clock **once after load**, while the after version calls `Date.now()` inside `Order.cancel()` and again when publishing, those two timestamps can differ. Right at the 24-hour boundary, milliseconds can flip the outcome, and event timestamps can diverge from the check timestamp.

Pass an explicit `nowMs` or use a domain policy with a controlled clock. If local timezones, daylight saving, or business calendars apply, use matching representations and rules; this example uses elapsed milliseconds with no local calendar concept.

### 8.5. Authorization and Untrusted Data

`Order.cancel()` knows status and timestamps, **not** whether the caller is authorized to cancel. If the service previously checked tenant/owner at an adapter or policy, ensure that check **is never bypassed**. Never expose entity methods directly to clients as a substitute for authorization.

Similarly, JavaScript/JSON inputs are not runtime-checked by TypeScript types. `restore()` in the example trusts the repository. When reading from untrusted sources, add boundary validation/hydration policies and dedicated tests. Adding constructor validation where none existed can break reads of historical data—treat that as a managed behavioral change.

### 8.6. API, Serialization, and Compatibility

Swapping `OrderRecord` for `Order` at a boundary can alter JSON output (`private` fields or non-enumerable properties, methods dropped by serialization), error types, or omit fields clients depend on. A safe approach is **keeping DTOs/contracts at the boundary**, using entities to guard core rules and explicit mappers between them.

For published public APIs, run contract tests, migration/deprecation plans, and audit out-of-repo consumers rather than relying on entity unit tests alone.

### 8.7. Failures and Unrolled-Back In-Memory Mutations

`Order.cancel()` sets `status = CANCELLED` before `repo.save`. If `save` fails, the **in-memory Order instance** stays `CANCELLED` even though storage did not update. In our example, the instance lives only for one call so no caller sees it; in a long-lived cache or shared session entity, state would drift.

For event-sourced/ORM-tracked aggregates or long-lived sessions, design proper commit/rollback or fresh snapshots. Moving mutation ownership should prompt reviewers to check instance lifecycles.

## 9. Counterexample: Moving the Whole Service into Entity Misplaces Behavior Again

An "after" version that looks domain-rich yet creates inverted coupling:

```ts
// Counterexample: Order knows too much about infrastructure and use-case lifecycles.
class OverloadedOrder {
  constructor(private readonly record: OrderRecord) {}

  async cancel(
    repo: OrderRepository,
    publisher: OrderEventPublisher,
    clock: Clock
  ): Promise<void> {
    // Validate, change state, save, and publish...
    // Bundles responsibilities not sharing the same owner.
  }
}
```

Risks:

- Domain object needs repository/publisher mocks just to test simple status checks.
- Broker or transaction edits force entity edits, increasing coupling.
- Ownership of authorization, retries, idempotency, and event delivery blurs.
- Circular dependencies arise if repositories use the entity/mapper.
- Can spawn a new **Large Class** instead of fixing Misplaced Behavior.

Prefer **moving only the state-owning slice** while keeping side effects in appropriate layers. Even if a workflow is complex, an application service longer than a few lines can be **rightly placed orchestration**, not a smell.

## 10. When Should You Not Move Method?

| Case | Why Not Move Mechanically? | Alternative |
| --- | --- | --- |
| **Data-only DTO / API payload** | DTOs do not own domain lifecycles | Separate mapper, validator, domain entity/policy |
| **Cross-aggregate calculation** | No single object owns the whole rule | Domain service/policy with explicit inputs |
| **Report / query projection** | Reading many fields for display is not Feature Envy | Query/read model or pure function |
| **Strategy selection by tenant/product** | Policy has lifecycle and owner outside entity | Strategy/policy supplied to use case |
| **Multi-API / gateway orchestration** | I/O order, retries, transactions belong to use case | Application service and adapters |
| **Syntactically identical logic with different semantics** | Merging couples two independent policies | Keep separate with clear names and contracts |
| **Short self-explanatory method already in a fine place** | No real maintenance pain | Can leave as is |
| **Auto-generated ORM models** | Editing generated classes gets wiped on regeneration | Separate domain model/adapter or framework-appropriate rules |

### Distinguishing "Move Method" from "Placing a Shared Function"

If `formatOrderId()` only takes a string and needs no internal state, a **pure function** in a semantically matching module can beat forcing it onto `Order`. If a helper uses both Order and Customer to compute refund eligibility, it may be a **domain policy**; placing it on Order just because `status` exists is not automatically right.

**"Keep behavior close to data"** is a principle for reasoning, not a mandate that all code follow object-oriented syntax.

## 11. Step-by-Step Verification Workflow After Moving Behavior

```mermaid
flowchart TD
    A["Spot behavior in odd class"] --> B["Find callers, read/write fields, side effects"]
    B --> C["Identify invariants and rightful owner"]
    C --> D{"Enough evidence of responsibility?"}
    D -- "Not yet" --> E["Inspect use cases, contracts, tests, history"]
    E --> C
    D -- "Yes" --> F["Write before/after contract table"]
    F --> G["Lock behavior with boundary and trace tests"]
    G --> H["Move Method for owner-belonging logic"]
    H --> I["Keep orchestration and I/O in service"]
    I --> J["Run class and service tests"]
    J --> K["Verify ORM, transactions, APIs, concurrency"]
    K --> L{"Correct behavior and clear responsibilities?"}
    L -- "No" --> M["Adjust boundaries / revert small change"]
    M --> H
    L -- "Yes" --> N["Migrate callers and remove direct write paths"]
```

### Step 1 — State the Problem and Reason to Change Clearly

For example: "Three callers inspect and update `Order.status` under the same rule; changing the cancellation window touches multiple files." This is a testable hypothesis, better than "service has many `if`s so move to entity."

### Step 2 — Map Data, Behavior, and Dependencies

For each method, log **which fields are read/written**, external sources used, read timing, and side effects. Mark **intrinsic invariants** versus multi-component needs. If a method depends heavily on external data, consider a separate policy or service.

### Step 3 — Lock the Contract, Including Errors and Order

Tabulate statuses, windows, boundaries, errors, call counts, transactions, and events. Verify against business requirements/contracts rather than trusting legacy code blindly. Limitations or quirks of legacy code must be **noted explicitly**, never quietly fixed inside a refactoring advertised as behavior-preserving.

### Step 4 — Write Characterization and Boundary Tests

Use baseline tests from independent expected values. For order cancellation, test exact 24 hours, 24 hours + 1 ms, invalid statuses, load/save/publish failures, and traces. If tests uncover a legacy bug, write a regression test for the desired contract in a separate bug-fix change.

### Step 5 — Move One Clearly Owned Rule

Move checks and mutation into `Order.cancel()`; keep repo/publisher/clock out of the entity. Ensure you do not accidentally expose a public `setStatus()` letting callers bypass invariants. If legacy API compatibility is needed, use a targeted adapter with a migration plan instead of maintaining two policy sources indefinitely.

### Step 6 — Inspect All Classes After Move Method

- **Order:** knows only its own state and rules?
- **Service:** load → timestamp → domain → save → publish sequence still clear?
- **Repository:** save contracts and identity intact when using snapshots?
- **Publisher:** receives events only after conditions hold and after save per contract?
- **Controller/adapter:** authorization, error mapping, and JSON preserved?
- **Integration boundary:** transactions/outbox/concurrency verified where needed?

### Step 7 — Test Hypothetical Change Scenarios

Ask:

- Change 24-hour window to 12 hours: where do we edit?
- Switch database from ORM A to ORM B: does the entity change?
- Switch message broker: does the domain method change?
- Add `DELIVERED` status: is anything still assigning `status` directly?
- Verify order owner: where does authorization live?
- Two concurrent cancellations: does save guarantee at most one succeeds?

Good boundaries ensure **decisions with different reasons to change do not needlessly couple**. Yet never turn a small entity into a registry for every future policy.

### Step 8 — Read the Diff and Ask "Did Responsibility Fully Move?"

If the service still checks `if (order.status === "PLACED")` before calling `order.cancel()`, the **same rule may be duplicated** in two places. If other callers can still mutate `status` directly, Move Method has not protected invariants. If the entity imports repositories, you moved too much. Audit **actual call sites**, not only the edited method.

## 12. Commonly Missed Contract Checks

### 12.1. Does the Method Return a New Value or Mutate the Object?

Before refactoring, helper `approve(order)` may have returned a **new record** without mutating input. Moving it to `order.approve()` and switching to in-place mutation breaks callers relying on immutability. Document **postconditions and aliasing**, even when serialized JSON looks identical.

### 12.2. Are Errors Thrown at the Same Time?

Moving validation into constructors or `restore()` can cause **loading to throw immediately** before the service reads `clock`, instead of throwing only when `cancel` runs. Error types, infrastructure call counts, and caller `catch` blocks can shift. Keep validation at the right boundary or proactively communicate the contract change.

### 12.3. Did Idempotency Semantics Change?

If cancelling an already `CANCELLED` order used to be a no-op, yet the new method throws `Order is not cancellable`, the contract changed—and vice versa. This lesson's example rejects `CANCELLED`, so tests verify that explicitly. Never guess idempotency from the name `cancel`.

### 12.4. Is "Current" Data Properly Versioned?

A policy change might mean historical orders require legacy windows, or an old status needs migration. `Order.cancel(nowMs)` may need a policy/version parameter or snapshot rather than applying today's constant to all records. That is a **business decision** requiring evidence; never assume Move Method fixes historical data.

### 12.5. Did Event Publishing Contracts Break?

Event type, `orderId`, timestamp, event count, ordering, and delivery guarantees form a consumer contract. If after Move Method the entity emits a differently named event or the service publishes twice, integration tests catch what Order unit tests miss.

### 12.6. Do Fakes Mask Real Issues?

Our fake repository uses copies and direct saves. It does not simulate locks, transactions, ORM proxies, or legacy schemas. Green unit tests are **partial evidence**—they never let you assume persistence migrations or concurrency are safe. Integration tests must match real architecture wherever risk exists.

## 13. Metrics Supporting Post-Move Method Evaluation

| Signal | What It Can Indicate | Limitations |
| --- | --- | --- |
| Callers mutating `Order.status` directly | Degree of invariant bypass | DTO/ORM mappers may legitimately write fields |
| Places checking cancellation window | Duplicate Code / Shotgun Surgery | Channels may legitimately have distinct policies |
| Cohesion of Order and service | Are responsibility boundaries clearer? | LCOM/structural metrics do not understand business semantics |
| Entity dependency count | Is infrastructure creeping into domain? | A valid dependency is not automatically a smell |
| Mocks needed for domain unit tests | Testability of pure rules | Not all mocks are bad |
| Files edited when 24h rule changes | Policy scattering | Contract changes can legitimately touch multiple layers |
| Regressions in errors and I/O trace | Did behavior shift unintentionally? | Incomplete tests can miss races/ORM quirks |
| Stability of event/API consumers | Post-refactor compatibility impact | Silence does not guarantee all consumers are safe |
| PR history and bug root causes | Real evidence of maintenance cost | Co-occurring commits do not prove a single reason to change |

Never adopt KPIs like **"how many methods were moved"** or **"how few lines remain in the service."** Success means **rules have clear owners, independent responsibilities stay unmixed, and behavior changes are controlled by contracts and tests**.

## 14. Applied Exercises

### Exercise A — Classifying What Should Move Method

`CheckoutService.cancelOrder()` reads `Order.status`, `Order.placedAt`, updates status, saves to DB, and sends email. Split into two groups: rules to move to `Order` and behavior to keep in service/adapters.

*Hint:* Checking the cancellation window and status transition belong as `Order` candidates. Load/save, email sending, and transaction coordination belong to use-case/infrastructure. If policy depends on carrier or access rights, consider external policies/services.

### Exercise B — Testing Boundary Conditions

The contract allows cancellation within **24 hours of placement, inclusive of exact 24 hours**. A PR changes `> CANCELLATION_WINDOW_MS` to `>= CANCELLATION_WINDOW_MS`. Why does a "cancel after 1 hour" test still pass, and what tests do you add?

*Hint:* Test `placedAt + 24h` succeeds and `placedAt + 24h + 1ms` fails; use a fixed `Clock` so tests never depend on wall-clock timing.

### Exercise C — Save First or Publish First?

After Move Method, a developer writes `await publisher.publish(event)` before `await repo.save(snapshot)` to "send events early." Happy-path final status is still `CANCELLED`. What contract changed?

*Hint:* Side-effect ordering; consumers may read unsaved state. If save fails, a false event was sent. Write trace fakes and transaction/broker integration tests; never change ordering inside pure refactoring.

### Exercise D — Reference-Tracking ORM

The old repository returned managed entities with ORM dirty-checking, yet the new code uses `Order.restore()` and passes `snapshot()`, bypassing tracked entities. Unit tests with cloning fakes pass, yet production fails to update the DB. What must be done?

*Hint:* Inspect the actual ORM/repository contract, ID/version mapping, and save mechanism. You may need a mapper or explicit value/patch save. Integration tests are mandatory when persistence semantics change.

### Exercise E — Policy Spanning Multiple Objects

Order cancellation must inspect `Order.status`, failed delivery attempts, payment status, and seller policy. Should all of it move into `Order.cancel()`?

*Hint:* Not necessarily. Order's intrinsic invariants can stay in Order; cross-aggregate decisions or partner policies can live in `CancellationPolicy`/domain service orchestrated by the application service. Avoid making entities call every gateway.

### Exercise F — Two Concurrent Requests

Two requests concurrently read `PLACED`, both call `Order.cancel()`, and both publish events. If the domain method is already right, where is the bug?

*Hint:* Protecting state in one instance is insufficient. Add optimistic locking, conditional transactions, idempotency/outbox, and concurrency integration tests.

### Exercise G — Missing Authorization Check

Previously the service allowed only the order owner to cancel. After Move Method, a controller calls `Order.cancel(nowMs)` directly without authenticating the user. Is this an improvement because "behavior moved to the entity"?

*Hint:* No. Access control belongs to trusted boundaries/application policies; moving state invariants never justifies dropping authorization. Test owner, cross-tenant user, and untrusted inputs per threat model.

### Exercise H — Must a DTO Have Behavior?

An `OrderResponseDto` class contains only `id`, `status`, and `totalCents` for HTTP serialization. A reviewer demands adding `cancel()` due to "Data Class smell." How do you respond?

*Hint:* DTOs are intentionally data-transfer contracts; domain entities/aggregates are candidates to guard invariants. Choose behavioral placement by **lifecycle and responsibility**, not getter/setter count.

### Exercise I — Two Similar Policies with Different Owners

`Order.canCancel()` and `Subscription.canCancel()` both check `status === "ACTIVE"`. Should they merge into `canCancel(anything)`?

*Hint:* Insufficient evidence. Orders and subscriptions have different reasons to change, statuses, windows, and side effects. Share primitives only when semantics are genuinely shared; avoid abstractions built on coincidental syntax.

### Before/After Move Method Review Sheet Template

```text
Candidate:            CancelOrderService.cancel
Signal:               Service reads/writes Order status directly
Data ownership:       Order owns status and placedAtEpochMs
Invariant:            PLACED + within 24 hours to cancel
Moved behavior:       Validate status/time and mutate to CANCELLED
Retained outside:     Load, clock, save, publish, auth/transaction
Result contract:      Promise<void>, status persisted after save
Boundary cases:       24h allowed; 24h+1ms rejected
Errors:               Status / expiry / load / save / publish
I/O trace:            load -> clock -> domain -> save -> publish
Persistence model:    Repo loads detached copy, saves by value
API/event contract:   OrderCancelled, orderId, cancelledAtEpochMs
Unresolved scope:     Concurrency, atomic outbox, historical data
Tests:                Domain invariant + service contract + integration
Success criteria:     One owner for state rules; I/O at proper boundary
Do not do:            Do not opportunistically alter business rules or transactions
```

## Key Takeaway

**After relocating behavior, verify both contracts and responsibilities across every class.** Moving rules to the data owner can reduce Feature Envy, Duplicate Code, and Shotgun Surgery, yet only works when the new host genuinely protects invariants without absorbing unrelated infrastructure. Verify **preconditions, post-change state, boundaries, errors, I/O sequence, read timing, identity, transactions, APIs/events, and concurrency** using before/after tests and system evidence. Keep orchestration in application services, persistence in repositories, integration in adapters, and cross-object policies in their rightful homes. Good refactoring is not putting a method inside a "nicely named" class—it is **each rule having clear responsibility, classes holding minimal unnecessary coupling, and observable behavior changing nothing unintentionally**.
