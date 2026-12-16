# Verifying Invariants and Contracts After Changing a Hierarchy

A delivery system usually has two flows: **home delivery** and **store pickup**. Both get items to the customer, yet only home delivery has a **handover to a carrier**. If a parent class `Fulfillment` requires every subclass to implement `dispatch()`, a `StorePickupFulfillment` class may have to throw `UnsupportedOperation` or fake a "handed over to carrier" state. When a new fulfillment type is added or the hierarchy changes, the software may continue compiling while its behavior is already broken.

The lesson **"Verifying Invariants and Contracts After Changing a Hierarchy"** belongs to the **Inappropriate Inheritance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is not merely swapping `extends` for an interface, deleting a subclass, or shrinking line counts. After the change, we must prove: **invalid states remain blocked; previously promised behaviors stay right; callers depend only on genuinely available capabilities; historical data, APIs, and side effects are not broken**.

This lesson sits within a curriculum on recognizing code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**. We will use realistic scenarios, invariant tables, contract tests, change-history analysis, and measurement criteria to choose appropriate refactorings instead of mechanically modifying inheritance.

## 1. Learning Outcomes

After this lesson, you can:

- Explain **invariants**, **preconditions**, **postconditions**, and **observable contracts**.
- Spot signs of **Inappropriate Inheritance**: a subclass cannot genuinely substitute for its parent, methods must throw "unsupported," or parent state is meaningless to the subclass.
- Distinguish **behavioral inheritance**, **interface-based capability specs**, and **implementation reuse via composition/delegation**.
- Detect **Liskov Substitution Principle (LSP)** violations even when TypeScript or Java permits the override.
- Write state-transition tables and tests protecting invariants before and after changing a hierarchy.
- Apply **discriminated unions**, **capability interfaces**, **Replace Subclass with Delegate**, **Collapse Hierarchy**, or **Replace Inheritance with Delegation** when appropriate.
- Check subtle constraints: ordering, permissions, idempotency, transactions, constructors, serialization, events, data migration, and legacy consumers.
- Evaluate refactorings by **evidence of preserved behavior and reduced coupling**, not merely subclass count.

## 2. How Do Invariants and Contracts Differ?

### 2.1. Invariants Are Conditions That Must Always Hold at Committed Points

In the fulfillment example:

- A **store pickup** order never has `carrierHandoverId` as a mandatory condition of its pickup flow.
- A **home delivery** order must never transition to `DELIVERED` without a valid carrier handover step.
- The **picked up at store** state must align with confirming customer collection under the workflow.
- Completing a fulfillment must never silently drop the order identity.
- Illegal state transitions must never be written simply because a subclass inherited a public `status` setter.

An invariant may hold **immediately after every domain operation**, or only at **commit boundaries** by design. Never write "always true at all times" when a real system has intermediate states inside transactions, sagas, or eventual consistency. Explicitly state **when** the condition must hold.

### 2.2. Preconditions Are Requirements Before Calling

For instance, for the carrier handover command:

- The fulfillment belongs to `DELIVERY`.
- The fulfillment is in `PREPARING`.
- A valid handover ID is present.
- The actor has permission to perform the operation.
- No conflicting handover has already committed outside the contract.

Some conditions belong to the domain object; others belong to authorization or transaction boundaries. Do not cram databases and IAM into entities just to claim "everything is checked in the base class."

### 2.3. Postconditions Are Promises Upon Success

For instance, if `handOverToCarrier` succeeds:

- State moves from `PREPARING` to `HANDED_TO_CARRIER`.
- `handoverId` is stored/attached per contract.
- No `PICKED_UP` state belonging to store pickup arises.
- If an event is promised to emit, it reflects the committed state accurately.

Distinguish **postconditions of an in-memory state transition** from **postconditions of a command API** performing durable persistence, event emission, or external calls.

### 2.4. Contracts Also Cover Errors and Side Effects

| Contract Component | Questions That Must Be Answered |
| --- | --- |
| Input | Which values and states are accepted? |
| Output | What meaningful result does the caller receive? |
| Precondition | What must the caller ensure before calling? |
| Postcondition | After success, what must hold true? |
| Invariant | What must never be violated between recognized states? |
| Error | How are invalid states, permission errors, or timeouts handled? |
| Side effect | Does it write DB, create shipment labels, emit events, charge fees? |
| Temporal order | Which steps must occur before/after others? |
| Concurrency | How are two requests updating concurrently protected? |
| Compatibility | Do legacy callers and data understand the new contract? |

**A valid hierarchy must let callers rely on the parent's or port's contract without checking concrete types to avoid unsupported calls.**

## 3. Identifying Inappropriate Inheritance

Inheritance may be misused when:

- A subclass throws `UnsupportedOperation` for a method the parent promises to execute.
- A subclass must override most methods solely to disable behavior.
- The parent class holds fields like `carrierId`, `trackingCode`, or `dispatchAt` that several subclasses never need.
- A subclass tightens preconditions: any `Fulfillment` can complete, yet one subclass demands carrier details.
- A subclass alters postconditions: base promises creating confirmation after `dispatch`, child only sets a flag.
- Callers repeatedly check `instanceof` or `kind` before calling because they distrust the shared contract.
- Editing base class logic breaks multiple subclasses in unrelated ways.
- Base class exposes mutable `protected status`, letting subclasses corrupt the state machine.
- "Is-a" holds only in vocabulary: **StorePickup is a way to fulfill an order**, yet **is not a kind of carrier delivery**.

Not every override or `instanceof` is a smell. For example, a JSON-reading boundary may legitimately discriminate a union type. Examine **which type can genuinely substitute for which under contracts and reasons to change**, rather than counting subclasses.

## 4. Case Study: One Parent Class for Every Fulfillment Method

Suppose a system has three fulfillment modes:

| Mode | Core Action | Valid States in Example |
| --- | --- | --- |
| `DELIVERY` | Hand over to carrier and confirm delivery | `PREPARING → HANDED_TO_CARRIER → DELIVERED` |
| `PICKUP` | Prepare at store and confirm customer pickup | `PREPARING → READY_FOR_PICKUP → PICKED_UP` |
| `LOCKER` | Place in locker and record customer collection | `PREPARING → PLACED_IN_LOCKER → COLLECTED` |

This lesson refactors `DELIVERY` and `PICKUP`; `LOCKER` appears later to verify extensibility. This is a **hypothetical workflow**. In real systems, returns, cancellations, failed deliveries, hold expiration, COD, insurance, and offline sync expand the state machine.

### 4.1. Parent Class Carrying Assumptions False for All Variants

~~~typescript
type LegacyStatus =
  | "PREPARING"
  | "DISPATCHED"
  | "DELIVERED";

abstract class LegacyFulfillment {
  protected status: LegacyStatus = "PREPARING";

  constructor(public readonly orderId: string) {}

  // Contract appears to promise every fulfillment can dispatch.
  abstract dispatch(): Promise<void>;

  abstract complete(): Promise<void>;

  currentStatus(): LegacyStatus {
    return this.status;
  }
}

class CourierDelivery extends LegacyFulfillment {
  async dispatch(): Promise<void> {
    this.status = "DISPATCHED";
  }

  async complete(): Promise<void> {
    if (this.status !== "DISPATCHED") {
      throw new Error("Not dispatched");
    }
    this.status = "DELIVERED";
  }
}

class StorePickup extends LegacyFulfillment {
  async dispatch(): Promise<void> {
    throw new Error("Dispatch not supported for pickup");
  }

  async complete(): Promise<void> {
    // Borrows DELIVERED state to mean customer picked up at store.
    this.status = "DELIVERED";
  }
}
~~~

Suspicious points:

1. Parent's `dispatch()` presents as a universal capability that `StorePickup` lacks.
2. `DELIVERED` means "carrier finished delivery" for courier, yet "customer picked up at store" for pickup.
3. `protected status` allows subclasses to assign states bypassing guards.
4. `StorePickup.complete()` never checks whether items are ready or customer proof was verified.
5. Error contracts shift per subclass.

This example is intentionally incomplete to illustrate the smell; **do not use it as a production fulfillment workflow**.

### 4.2. Valid Caller Through the Parent Type Fails at Runtime

~~~typescript
async function dispatchThenComplete(
  fulfillment: LegacyFulfillment
): Promise<void> {
  await fulfillment.dispatch();
  await fulfillment.complete();
}

await dispatchThenComplete(new CourierDelivery("o-1"));
// Succeeds under the simple logic above.

await dispatchThenComplete(new StorePickup("o-2"));
// Throws "Dispatch not supported for pickup".
~~~

The caller invokes methods published on `LegacyFulfillment`. Yet one subclass cannot comply. If the base contract **promises every instance can dispatch** in `PREPARING`, this illustrates an LSP violation.

**Important nuance:** If the base contract initially states `dispatch` may throw `UNSUPPORTED_CAPABILITY` for certain kinds, a throwing subclass might **not violate the written contract**. Even then, the abstraction can remain unhelpful: an interface forcing callers to check capabilities before every call often warrants splitting. Never conclude LSP solely from the presence of an exception.

### 4.3. Getters/Setters Are Not Enough to Fix This

~~~typescript
storePickup.setStatus("DISPATCHED");
storePickup.getStatus();
~~~

Replacing `protected status` with a public `setStatus` setter still allows meaningless states on pickup. What needs fixing is **the mis-modeled set of states and capabilities**, not missing syntactic encapsulation.

## 5. Diagnosing With a Capability and Invariant Matrix

Before changing the hierarchy, build a table:

| Question | Courier delivery | Store pickup | Part of a Shared Contract? |
| --- | --- | --- | --- |
| Has `orderId`? | Yes | Yes | Possibly |
| Has a status to display? | Yes | Yes | Yes, via meaningful projection |
| Can hand over to carrier? | Yes | No | **No** |
| Can notify ready for pickup? | Not in the same way | Yes | **No** |
| Can complete successfully? | Yes, after handover | Yes, after prep/pickup proof | Only conceptually |
| Has `carrierHandoverId`? | After handover | No | **No** |
| Has pickup proof code? | Not under this contract | Yes when ready | **No** |
| Has external side effects? | Calls carrier | Prints/verifies pickup code | Yes, not the same operation |
| Shares retry policy? | Depends on carrier API | Depends on store verification | **Not by default** |

Aspects **shared for display** can live in a narrow interface or projection. Aspects **specific to state transitions** should be separated by capability and contract.

## 6. Four Types of Verification Before Replacing Inheritance

### 6.1. Verify Requested Behavior

From tickets/acceptance criteria: courier orders can complete only after handover; pickup can confirm collection only after items are ready and the recipient is verified. These requirements may differ from **buggy legacy behavior**.

### 6.2. Characterization Tests for Current Behavior

Tests describing legacy code so you know what refactoring changes:

~~~typescript
describe("legacy hierarchy characterization", () => {
  it("dispatches courier deliveries", async () => {
    const delivery = new CourierDelivery("o-1");

    await delivery.dispatch();

    expect(delivery.currentStatus()).toBe("DISPATCHED");
  });

  it("throws on pickup dispatch in the old model", async () => {
    const pickup = new StorePickup("o-2");

    await expect(pickup.dispatch()).rejects.toThrow(
      "Dispatch not supported for pickup"
    );
  });
});
~~~

The second test **documents a flaw of the old design**; it does not force the new interface to keep `dispatch()` on pickup. After splitting capabilities, proper protection is **not providing a dispatch call on pickup**, paired with compile-time/contract tests where appropriate.

### 6.3. Verify New Invariants

For example, tests must guarantee:

- Cannot jump directly from `PREPARING` to `DELIVERED`.
- Pickup never holds `HANDED_TO_CARRIER`.
- Courier cannot be marked `PICKED_UP` as if it were a pickup.
- Calling the same command twice obeys defined idempotency handling.
- A failed workflow never reports "completed" when external steps failed to commit.

### 6.4. Verify Compatibility

Even with a cleaner domain model, check:

- Do public API clients rely on `DISPATCHED` or `DELIVERED` values?
- Are v1 events queued or replayed long-term?
- Does legacy data store ambiguous statuses?
- Do plugins, reflection, serialization, ORMs, or DI containers instantiate subtypes by class name?
- Do out-of-repo consumers depend on `LegacyFulfillment.dispatch()`?

**Deleting a class or editing `extends` does not prove those contracts stayed protected.**

## 7. Problem Map Before Refactoring

~~~mermaid
flowchart TD
    A["LegacyFulfillment<br/>dispatch + complete + status"] --> B["CourierDelivery"]
    A --> C["StorePickup"]
    B --> D["dispatch → DISPATCHED → DELIVERED"]
    C --> E["dispatch → throws"]
    C --> F["complete → DELIVERED (borrowed meaning)"]
    G["Caller typed LegacyFulfillment"] --> A
    G --> H["Must check subtype or catch unsupported"]
~~~

When a base class owns both shared state and all operations, subclasses are forced to "pretend" capabilities they lack. The goal is **splitting shared contracts at the right level**, not necessarily eliminating every form of inheritance.

## 8. Distinguishing "Is-a" From "Can Perform Action"

"Store pickup is a kind of fulfillment" may hold taxonomically. Yet that does **not** imply "store pickup is a dispatchable shipment."

Design questions:

- Does a method belong to **only some kinds** or **every kind**?
- Does the base promise something subclasses must throw to evade?
- Which states make sense across every subtype?
- Can **one unified invariant** be upheld by every subtype?
- Do callers want to **read shared progress** or **issue specialized commands**?
- Do implementations share a real algorithm or just a few lines of boilerplate?

### 8.1. Inheritance for Code Sharing Does Not Guarantee Substitutability

Both workflows log and validate IDs. That is no reason to put them under a base class with `dispatch()`. Instead, use:

- A pure helper `assertOrderId`.
- An injected logger adapter.
- Composition of shared services.
- A minimal read interface if consumers genuinely need one.
- Two separate state machines when transition rules differ.

**Reusing implementation** and **defining substitution relationships** are separate decisions.

## 9. Alternative Model: Dedicated State per Kind

A TypeScript approach can use a **discriminated union**. First represent valid states per kind:

~~~typescript
type DeliveryFlow =
  | Readonly<{
      kind: "DELIVERY";
      orderId: string;
      state: "PREPARING";
    }>
  | Readonly<{
      kind: "DELIVERY";
      orderId: string;
      state: "HANDED_TO_CARRIER";
      handoverId: string;
    }>
  | Readonly<{
      kind: "DELIVERY";
      orderId: string;
      state: "DELIVERED";
      handoverId: string;
      deliveredAtEpochMs: number;
    }>;

type PickupFlow =
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      state: "PREPARING";
    }>
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      state: "READY_FOR_PICKUP";
      codeHash: string;
    }>
  | Readonly<{
      kind: "PICKUP";
      orderId: string;
      state: "PICKED_UP";
      codeHash: string;
      pickedUpAtEpochMs: number;
    }>;

type FulfillmentFlow = DeliveryFlow | PickupFlow;
~~~

In this example:

- `PickupFlow` has no `HANDED_TO_CARRIER` variant.
- `DeliveryFlow` has no `PICKED_UP` variant.
- The post-handover state **must** carry `handoverId` per TypeScript.
- The picked-up state **must** carry proof from the ready-for-pickup step.
- There is no shared `status` field for arbitrary assignment.

**Note:** TypeScript protects only typechecked code. Legacy JSON, `as` casts, `any`, and external JavaScript can still build invalid states. Enforce invariants in runtime decoders/constructors/transitions and persistence boundaries.

### 9.1. Do Not Equate Data Modeling With Separating Behavior

Using unions does not mean turning the domain into a "data bag" where every caller writes `if (state === ...)`. **State-transition operations** should stay centralized in domain functions or entities with clear ownership.

Unions shine especially when distinct states carry **different required fields**; classes with private state and controlled factories/transitions also work. Which fits better depends on stack, lifecycle, and contracts.

### 9.2. Optional Fields Can Hide Invalid States

An overly broad type:

~~~typescript
type BadFulfillment = {
  kind: "DELIVERY" | "PICKUP";
  state: string;
  handoverId?: string;
  codeHash?: string;
  completedAtEpochMs?: number;
};
~~~

permits `{kind:"PICKUP", state:"DELIVERED", handoverId:"x"}`—a contradictory combination. It looks easy to reuse yet expresses no invariants. Use per-variant required fields or proper runtime validators.

## 10. Separate State Transitions With Clear Preconditions

Domain operations for home delivery:

~~~typescript
function handOverToCarrier(
  current: DeliveryFlow,
  handoverId: string
): DeliveryFlow {
  if (current.state !== "PREPARING") {
    throw new Error("Delivery is not preparing");
  }

  if (handoverId.trim().length === 0) {
    throw new Error("Missing handover ID");
  }

  return {
    kind: "DELIVERY",
    orderId: current.orderId,
    state: "HANDED_TO_CARRIER",
    handoverId
  };
}

function markDelivered(
  current: DeliveryFlow,
  deliveredAtEpochMs: number
): DeliveryFlow {
  if (current.state !== "HANDED_TO_CARRIER") {
    throw new Error("Delivery was not handed to carrier");
  }

  if (!Number.isSafeInteger(deliveredAtEpochMs) ||
      deliveredAtEpochMs < 0) {
    throw new Error("Invalid delivery timestamp");
  }

  return {
    kind: "DELIVERY",
    orderId: current.orderId,
    state: "DELIVERED",
    handoverId: current.handoverId,
    deliveredAtEpochMs
  };
}
~~~

These are pure functions producing the next state, **not calling carrier APIs or writing to a database**. If the real system must ensure delivery timestamp is after handover, store/check `handedOverAtEpochMs` and add that temporal invariant. Do not claim the illustrative snippet enforces every time constraint.

### 10.1. Store Pickup Operations Never Touch Carrier Concepts

~~~typescript
function preparePickup(
  current: PickupFlow,
  codeHash: string
): PickupFlow {
  if (current.state !== "PREPARING") {
    throw new Error("Pickup is not preparing");
  }

  if (codeHash.trim().length === 0) {
    throw new Error("Missing pickup proof");
  }

  return {
    kind: "PICKUP",
    orderId: current.orderId,
    state: "READY_FOR_PICKUP",
    codeHash
  };
}

function markPickedUp(
  current: PickupFlow,
  pickedUpAtEpochMs: number
): PickupFlow {
  if (current.state !== "READY_FOR_PICKUP") {
    throw new Error("Pickup not ready");
  }

  if (!Number.isSafeInteger(pickedUpAtEpochMs) ||
      pickedUpAtEpochMs < 0) {
    throw new Error("Invalid pickup timestamp");
  }

  return {
    kind: "PICKUP",
    orderId: current.orderId,
    state: "PICKED_UP",
    codeHash: current.codeHash,
    pickedUpAtEpochMs
  };
}
~~~

`markPickedUp` assumes **recipient identity and pickup proof were already verified** at the application/security boundary. It does not validate codes or identity itself. Production must guard call permissions, replay, and access to `codeHash`; storing a hash in domain snapshots never authorizes exposing it in public APIs.

### 10.2. Both Handle Orders, Yet Have Different Contracts

`handOverToCarrier` and `preparePickup` look syntactically similar: check state, check a string, return new state. Yet they are not the same rule. Never merge them into `advanceFulfillment(kind, text, nextStatus)` taking arbitrary flags and statuses for "DRY," because callers would regain the power to jump into invalid states.

## 11. Verifying Invariants With a State-Transition Matrix

| Kind | Initial State | Operation | Next State | Valid? |
| --- | --- | --- | --- | --- |
| DELIVERY | PREPARING | `handOverToCarrier` | HANDED_TO_CARRIER | Yes |
| DELIVERY | HANDED_TO_CARRIER | `markDelivered` | DELIVERED | Yes |
| DELIVERY | PREPARING | `markDelivered` | DELIVERED | **No** |
| DELIVERY | DELIVERED | `handOverToCarrier` | HANDED_TO_CARRIER | **No** |
| PICKUP | PREPARING | `preparePickup` | READY_FOR_PICKUP | Yes |
| PICKUP | READY_FOR_PICKUP | `markPickedUp` | PICKED_UP | Yes |
| PICKUP | PREPARING | `markPickedUp` | PICKED_UP | **No** |
| PICKUP | PICKED_UP | `preparePickup` | READY_FOR_PICKUP | **No** |
| PICKUP | Any | `handOverToCarrier` | Any | **Not in capability** |
| DELIVERY | Any | `markPickedUp` | Any | **Not in capability** |

This is a stronger **test oracle** than "calling `complete` returns true." It pinpoints exactly which transitions are permitted and which must be rejected.

### 11.1. Stop at Invariant Design or Simulate Failures Too?

A table covering only happy paths is insufficient. Add:

- Missing `handoverId` or `codeHash`.
- Non-safe-integer timestamps.
- States already in terminal phases.
- Two commands updating a stale version concurrently.
- Retries sharing an idempotency key.
- Historical data missing fields not required in schema v1.
- Duplicate or out-of-order events.

### 11.2. What Stays Shared?

Both kinds have an `orderId` and can expose **progress info for UI**. Yet "handed to carrier" and "ready for customer pickup" are distinct states; do not force every consumer to treat them identically.

## 12. Share Only What Is Truly Common: Read Projections

A small interface for display screens:

~~~typescript
type FulfillmentProgress =
  | Readonly<{
      kind: "DELIVERY";
      progress: "PREPARING" | "IN_TRANSIT" | "COMPLETED";
    }>
  | Readonly<{
      kind: "PICKUP";
      progress: "PREPARING" | "AWAITING_CUSTOMER" | "COMPLETED";
    }>;

function toProgress(flow: FulfillmentFlow): FulfillmentProgress {
  if (flow.kind === "DELIVERY") {
    switch (flow.state) {
      case "PREPARING":
        return { kind: "DELIVERY", progress: "PREPARING" };
      case "HANDED_TO_CARRIER":
        return { kind: "DELIVERY", progress: "IN_TRANSIT" };
      case "DELIVERED":
        return { kind: "DELIVERY", progress: "COMPLETED" };
    }
  }

  switch (flow.state) {
    case "PREPARING":
      return { kind: "PICKUP", progress: "PREPARING" };
    case "READY_FOR_PICKUP":
      return { kind: "PICKUP", progress: "AWAITING_CUSTOMER" };
    case "PICKED_UP":
      return { kind: "PICKUP", progress: "COMPLETED" };
  }
}
~~~

The projection retains `kind` so "completed" keeps its distinct meaning. It never leaks `codeHash` or handover IDs to the UI.

### 12.1. A Boundary Switch Is Not a Design Flaw

`toProgress` uses `if/switch` to **map domain variants into a read model**. That can be a legitimate responsibility. Refactoring aims not to achieve "zero switches anywhere," but so callers no longer control kind-specific state machines directly.

### 12.2. Avoid Lossy Mappings That Drop Needed Context

If real UI needs to display "In transit," "Ready for pickup," and "Picked up," a single `completed: boolean` flag loses too much. Projections must carry enough detail for consumers, not the fewest fields possible.

### 12.3. Display Status Must Not Drive Write Commands

A command must never infer from `progress: "COMPLETED"` and invoke domain transitions. Presentation data typically **drops write-critical details**, especially versions and concurrency guards. Always load/lock domain state properly at the write boundary.

## 13. Splitting Capabilities at the Application Boundary

A progress-reading consumer needs no permission to hand over shipments:

~~~typescript
interface FulfillmentStatusReader {
  statusFor(orderId: string): Promise<FulfillmentProgress>;
}
~~~

Two commands with distinct responsibilities:

~~~typescript
type CarrierHandoverCommand = Readonly<{
  orderId: string;
  handoverId: string;
  idempotencyKey: string;
}>;

type PickupCollectionCommand = Readonly<{
  orderId: string;
  pickupProof: string;
  idempotencyKey: string;
}>;

interface CarrierHandoverPort {
  handOver(command: CarrierHandoverCommand): Promise<void>;
}

interface PickupCollectionPort {
  collect(command: PickupCollectionCommand): Promise<void>;
}
~~~

Here:

- Lookup UI receives only `FulfillmentStatusReader`.
- Carrier worker requires `CarrierHandoverPort`.
- Store pickup counter requires `PickupCollectionPort`.
- There is no `AllFulfillmentActions` interface forcing every adapter to implement every method.
- Commands carry an idempotency key because they cause side effects, though **the field alone does not implement deduplication**.

### 13.1. Interface Segregation Principle (ISP)

ISP prevents clients from depending on methods they never use. Yet splitting into tiny ports just for "one method per interface" creates boilerplate. Split only when **responsibilities, capabilities, permissions, or lifecycles actually differ**.

### 13.2. Dependency Inversion Does Not Require a Base Class

A use case can accept `CarrierHandoverPort` via constructor without knowing `CourierDelivery extends LegacyFulfillment` or internal inheritance trees. Interfaces express **needed capabilities**, not genealogical "is-a" trees.

### 13.3. Do Not Replace a Broad Interface With a Service Locator

Calling `AppContext.fulfillmentService.dispatch(orderId)` and `AppContext.fulfillmentService.collect(orderId)` everywhere still grants overly broad power. Good design ensures **each caller receives only the right port** and boundaries enforce permissions, rather than merely renaming methods.

## 14. Architecture Diagram After the Change

~~~mermaid
flowchart TD
    U["UI / Order history"] --> R["FulfillmentStatusReader"]
    R --> P["Progress projection"]
    P --> D["DeliveryFlow"]
    P --> S["PickupFlow"]
    CW["Carrier worker"] --> HC["CarrierHandoverPort"]
    HC --> D
    PW["Store pickup terminal"] --> PC["PickupCollectionPort"]
    PC --> S
    D --> DB["Persistence + transaction boundary"]
    S --> DB
    DB --> EV["Versioned event / outbox"]
~~~

The diagram depicts **distinct capabilities**, not pure functions directly writing to a database. To execute real commands, adapters/workflows must load state, check permissions and versions, apply domain transitions, commit, and handle events/outbox per contract.

## 15. LSP After Changing the Hierarchy: What to Verify?

In short, the **Liskov Substitution Principle** says: an object of a subtype must work wherever callers know only the supertype, without breaking supertype guarantees.

When replacing `extends` with unions/ports, check two sides:

1. Which **legacy contracts** must still hold for supported callers?
2. Do **new contracts** prevent callers from assuming nonexistent capabilities?

### 15.1. Do Not Tighten Preconditions When Swapping Subtypes

If `CarrierHandoverPort.handOver` promises accepting valid commands for `DELIVERY` orders in `PREPARING`, a special implementation must not silently demand secret extra fields callers cannot provide under the shared contract without advertising that capability.

Real limits like regions, carriers, or cutoff times should be modeled via inputs, policies, or meaningful "unsupported" outcomes rather than each subtype hiding different preconditions that force callers to check concrete classes.

### 15.2. Do Not Weaken Postconditions

If the port promises "upon success, the handover request is durably persisted," an implementation that updates only an in-memory field and returns `void` is not equivalent.

### 15.3. Subtype Invariants May Be Stronger Without Breaking Callers

Courier requires `handoverId` and handover timestamp; pickup requires verifying a pickup code. Separate invariants should not be forced into a **shared** model if doing so forces callers to deal with surprising subtypes.

### 15.4. Unsupported Capabilities and Contracts

A port can publicly declare `UnsupportedCapability` as a valid outcome, yet when most callers need one concrete capability, dedicated ports are easier to verify. **"Unsupported" is not always an LSP bug, yet it can signal an overly wide abstraction.**

## 16. Testing Domain Transitions After Refactoring

### 16.1. Home Delivery Cannot Be Delivered Before Handover

~~~typescript
describe("DeliveryFlow transitions", () => {
  const preparing: DeliveryFlow = {
    kind: "DELIVERY",
    orderId: "order-D1",
    state: "PREPARING"
  };

  it("cannot mark delivery completed before handover", () => {
    expect(() => markDelivered(preparing, 1_000))
      .toThrow("Delivery was not handed to carrier");
  });

  it("requires a nonempty handover ID", () => {
    expect(() => handOverToCarrier(preparing, " "))
      .toThrow("Missing handover ID");
  });

  it("preserves identity and handover proof", () => {
    const handed = handOverToCarrier(preparing, "handover-1");
    const delivered = markDelivered(handed, 2_000);

    expect(delivered).toEqual({
      kind: "DELIVERY",
      orderId: "order-D1",
      state: "DELIVERED",
      handoverId: "handover-1",
      deliveredAtEpochMs: 2_000
    });
  });

  it("does not allow a second handover transition", () => {
    const handed = handOverToCarrier(preparing, "handover-1");

    expect(() => handOverToCarrier(handed, "handover-2"))
      .toThrow("Delivery is not preparing");
  });
});
~~~

Tests protect **transition guards** and order identity. They do not prove the handover ID was verified by the carrier or committed uniquely across concurrent workers.

### 16.2. Store Pickup Never Uses Carrier States

~~~typescript
describe("PickupFlow transitions", () => {
  const preparing: PickupFlow = {
    kind: "PICKUP",
    orderId: "order-P1",
    state: "PREPARING"
  };

  it("cannot collect before pickup is ready", () => {
    expect(() => markPickedUp(preparing, 1_000))
      .toThrow("Pickup not ready");
  });

  it("requires proof from pickup preparation", () => {
    expect(() => preparePickup(preparing, ""))
      .toThrow("Missing pickup proof");
  });

  it("moves through pickup-only states", () => {
    const ready = preparePickup(preparing, "hash-example");
    const collected = markPickedUp(ready, 2_000);

    expect(collected).toEqual({
      kind: "PICKUP",
      orderId: "order-P1",
      state: "PICKED_UP",
      codeHash: "hash-example",
      pickedUpAtEpochMs: 2_000
    });
  });

  it("cannot prepare an already collected pickup", () => {
    const collected = markPickedUp(
      preparePickup(preparing, "hash-example"),
      2_000
    );

    expect(() => preparePickup(collected, "new-hash"))
      .toThrow("Pickup is not preparing");
  });
});
~~~

The `codeHash` test uses a placeholder string. **Never put real pickup codes or sensitive hashes into display snapshots**, and never equate non-empty string checks with customer identity verification.

## 17. Verifying Non-Mutation of Inputs and Rejection of Invalid States

In the immutable-union example, transitions return fresh objects. Tests can guard against input mutation:

~~~typescript
it("does not mutate the previous delivery snapshot", () => {
  const previous: DeliveryFlow = Object.freeze({
    kind: "DELIVERY",
    orderId: "order-D2",
    state: "PREPARING"
  });

  const next = handOverToCarrier(previous, "handover-2");

  expect(previous.state).toBe("PREPARING");
  expect(next.state).toBe("HANDED_TO_CARRIER");
  expect(next).not.toBe(previous);
});
~~~

This helps when the same snapshot feeds logs or audits. Still, **TypeScript's `Readonly` and shallow `Object.freeze`** do not protect deep object graphs; if state contains mutable nested arrays/objects, add defensive copying or deeply immutable structures.

### 17.1. Never Trust Only the Compiler

~~~typescript
const invalidFromNetwork = JSON.parse(
  '{"kind":"PICKUP","orderId":"x","state":"DELIVERED"}'
) as FulfillmentFlow;
~~~

The cast `as FulfillmentFlow` does not turn malformed JSON into valid state. Before processing payloads from APIs, databases, queues, or plugins, pass them through a thorough runtime decoder/validator.

### 17.2. Invalid State Combinations Must Be Test Cases

Test not only valid states, also test inputs like:

- `PICKUP + HANDED_TO_CARRIER`.
- `DELIVERY + PICKED_UP`.
- `DELIVERY + DELIVERED` missing `handoverId`.
- `PICKUP + READY_FOR_PICKUP` missing `codeHash`.
- Timestamps that are `NaN`, negative, or strings.
- Unsupported new `kind` values.
- Records with an old schema version yet a new state.

Even when unrepresentable in static types, **runtime inputs** can still inject them; decoder or mapper tests must prove they are rejected or migrated accurately per version.

## 18. Exhaustiveness: Adding a New Variant Must Be Surfaced

A helper:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected fulfillment variant");
}
~~~

can guard closed unions:

~~~typescript
function kindLabel(flow: FulfillmentFlow): string {
  switch (flow.kind) {
    case "DELIVERY":
      return "Home delivery";
    case "PICKUP":
      return "Store pickup";
    default:
      return assertNever(flow);
  }
}
~~~

If `LockerFlow` is later added to `FulfillmentFlow`, TypeScript flags closed switches missing the new branch. Still:

- `assertNever` helps only in typechecked code.
- Runtime data still requires validation.
- Never write `default: return "DELIVERY"` that silently misclassifies unknown kinds as home delivery.
- For APIs receiving new kinds externally, define **unknown/forward-compatibility** contracts instead of assuming static unions exhaust the future.

### 18.1. Adding a New Kind Does Not Force Adding Methods to Every Port

If `LOCKER` arrives, the system needs progress mapping plus commands to place in and collect from lockers. That can introduce a new port **without** forcing meaningless methods onto `CarrierHandoverPort` or `PickupCollectionPort`.

## 19. Contract Tests Across Multiple Implementations of the Same Capability

Not everything requires subclasses. Yet if **two carriers** implement `CarrierHandoverPort`, shared contract tests remain necessary.

Suppose the port promises:

- Given a valid unapplied command, record one handover request.
- For the same `idempotencyKey`, retries do not create two requests.
- When the actor lacks permission, do not write.
- When state is not `PREPARING`, do not write again.
- Upon success, durable state reflects exactly one valid handover.

A test factory can cover every adapter:

~~~typescript
interface HandoverFixture {
  handover: CarrierHandoverPort;
  countAcceptedCommands(): Promise<number>;
  statusFor(orderId: string): Promise<string>;
  seedPreparing(orderId: string): Promise<void>;
}

function carrierHandoverContract(
  title: string,
  createFixture: () => Promise<HandoverFixture>
): void {
  describe(title, () => {
    it("accepts one handover under retry", async () => {
      const fixture = await createFixture();
      await fixture.seedPreparing("o-100");

      const command: CarrierHandoverCommand = {
        orderId: "o-100",
        handoverId: "h-100",
        idempotencyKey: "req-100"
      };

      await fixture.handover.handOver(command);
      await fixture.handover.handOver(command);

      expect(await fixture.countAcceptedCommands()).toBe(1);
      expect(await fixture.statusFor("o-100"))
        .toBe("HANDED_TO_CARRIER");
    });
  });
}
~~~

This is a **contract test skeleton** relying on per-adapter fixtures; the lesson does not assume those fixture methods are already implemented. Concrete contracts must specify whether retrying the same key with a different payload is rejected or handled otherwise.

### 19.1. Contract Tests Must Include Side Effects

An implementation might return the right `status` while emitting two events or calling the carrier twice. Verify **external side effects** mandated by the port, not merely in-memory results.

### 19.2. Same Capability May Have Different Detailed Results

Two carriers can return different handover ID formats. The contract requires not identical ID strings, but **validity, uniqueness per rules, and states callers can rely on**.

### 19.3. Never Share One Contract Test Across Different Capabilities

`CarrierHandoverPort` and `PickupCollectionPort` do not share postconditions; forcing a vague `complete()` test suite over both masks real differences. Ports should share tests only for **genuinely shared invariants**, such as preserving `orderId` or prohibiting double-commits.

## 20. Concurrency: A Valid Object Does Not Mean a Consistent Database

Suppose two workers read the same snapshot concurrently:

~~~text
T0: Worker A reads DELIVERY PREPARING, version=7
T1: Worker B reads DELIVERY PREPARING, version=7
T2: A handOverToCarrier(...) → HANDED_TO_CARRIER
T3: B handOverToCarrier(...) → HANDED_TO_CARRIER
T4: A saves successfully
T5: B also overwrites if the repository lacks version checking
~~~

Both A's and B's domain functions perform valid state transitions **on separate copies**. Yet the system can record two handovers or lose updates.

### 20.1. Optimistic Concurrency or Transactional Locking

One approach uses versions:

~~~typescript
interface VersionedFlowSnapshot {
  flow: FulfillmentFlow;
  version: number;
}

interface FulfillmentRepository {
  load(orderId: string):
    Promise<VersionedFlowSnapshot | null>;

  saveIfVersion(
    orderId: string,
    expectedVersion: number,
    next: FulfillmentFlow
  ): Promise<boolean>;
}
~~~

`saveIfVersion` succeeds only if the stored row still holds `expectedVersion` inside an atomic update. If a repository merely reads version and writes separately without real compare-and-swap, a clean interface guarantees zero concurrency safety.

### 20.2. Idempotency Is Not Just a Field on a Command

An `idempotencyKey` works only if adapters/persistence store, check, and handle retries per contract. When a request times out after commit, callers retry; the repository or gateway must recognize the identical intent.

If two requests use the **same key with different payloads**, a safe design usually rejects with conflict. Do not adopt a blanket policy before confirming the real contract.

### 20.3. Events After Commit

If a transition saves to DB yet `FulfillmentHandedOver` publishes before commit, consumers can observe an event for an uncommitted state. Consider **transactional outbox**, inbox/idempotency, or durable workflows depending on infrastructure.

**Changing a hierarchy does not automatically guarantee transactions, idempotency, or event ordering.** Yet refactoring can accidentally shift side-effect ordering, so put them on the verification table.

## 21. Integration Tests for Races and Failures

| Scenario | What Must Be Proven | Scope |
| --- | --- | --- |
| Two workers hand over same order | One durable transition, no silent overwrite | DB concurrency |
| Retry with same key | Zero duplicate side effects | Command/idempotency |
| Timeout after carrier accepts | Proper reconciliation/retry mechanism | Carrier integration |
| DB commit fails | No event emitted claiming handover occurred | DB/outbox |
| Event delivered twice | Consumer does not apply transition twice | Inbox/event handler |
| Unauthorized actor requests pickup | Rejected without leaking pickup code | Auth/security |
| Courier marked DELIVERED before handover | Rejected at persistence/workflow | Domain + integration |
| Store pickup with expired code | Does not move to PICKED_UP | Security/business policy |
| v1 data missing proof | No fabricated proof to enter new state | Migration |
| Hierarchy changed while v1 API still active | Legacy consumers receive supported schema | Contract/versioning |

Not every small exercise needs full distributed infrastructure. Yet when a real product carries these risks, **class-hierarchy unit tests cannot replace integration tests**.

## 22. Changing a Hierarchy Impacts Serialization and Historical Data

The old parent class may have persisted as:

~~~json
{
  "schemaVersion": 1,
  "orderId": "order-legacy",
  "type": "PICKUP",
  "status": "DELIVERED"
}
~~~

In the new model, `PICKUP + DELIVERED` **is no longer a valid combination**. We must not blindly rewrite all old records to `PICKED_UP` without verifying that `DELIVERED` really meant customer collection. In our earlier snippet, the old subclass did use it that way; yet real data might have come from another setter or historical bug.

### 22.1. Distinguish Three Versions

- **Schema version:** what format was the record written in?
- **Business state version:** what state names/meanings applied when written?
- **Workflow/event version:** which events fired and which contracts did consumers follow?

Changing inheritance can shift all three. That is why blind database search-and-replace is unsafe.

### 22.2. Conditional Migration Table

| v1 Record | Extra Evidence to Verify | Likely Valid Handling |
| --- | --- | --- |
| DELIVERY + PREPARING | Valid order ID | DELIVERY + PREPARING |
| DELIVERY + DISPATCHED | Handover proof exists? | Map to HANDED_TO_CARRIER if sufficient |
| DELIVERY + DELIVERED | Handover + completion timestamp? | Map to DELIVERED with proof |
| PICKUP + PREPARING | Pickup flow confirmed? | PICKUP + PREPARING |
| PICKUP + DELIVERED | Store pickup evidence exists? | Map to PICKED_UP once verified |
| PICKUP + DISPATCHED | Bug or different historical state? | **Do not guess**; quarantine/investigate |
| Missing type/unknown version | Metadata and business events? | Flag unmigrated, handle separately |

If legacy records lack `handoverId`, the new model must not invent `"unknown"` and treat it as a valid handover. Use **legacy representation**, supplementary migration data, or a `NEEDS_REVIEW` state with an explicit policy.

### 22.3. Runtime Decoders Must Handle Untrusted Inputs

~~~typescript
function decodeKind(raw: unknown): "DELIVERY" | "PICKUP" {
  if (
    typeof raw !== "object" ||
    raw === null ||
    !("kind" in raw)
  ) {
    throw new Error("Missing fulfillment kind");
  }

  if (raw.kind === "DELIVERY") return "DELIVERY";
  if (raw.kind === "PICKUP") return "PICKUP";

  throw new Error("Unknown fulfillment kind");
}
~~~

This is a **small fragment** of a decoder, insufficient to construct a valid `FulfillmentFlow`. A full decoder validates `orderId`, specific states, required fields, timestamps, versions, and bounds. When adding `LOCKER` or schema v2, never use `as FulfillmentFlow` to skip verification.

### 22.4. TypeScript Classes and JSON Do Not Preserve Prototypes

~~~typescript
const raw = JSON.parse(serializedText);
// raw does not automatically become a CourierDelivery instance,
// even if JSON contains type = "DELIVERY".
~~~

If legacy code relied on `instanceof`, prototype methods, constructor side effects, or decorators, serialization/deserialization needs explicit factories/mappers. Never arbitrarily patch prototypes onto unvalidated data, bypassing constructor invariants.

## 23. Public API and Event Contracts After Changing a Hierarchy

An old UI might receive:

~~~json
{
  "type": "PICKUP",
  "status": "DELIVERED"
}
~~~

while the new API wants to return:

~~~json
{
  "kind": "PICKUP",
  "progress": "COMPLETED"
}
~~~

Renaming fields or enum values is a **breaking change** if clients rely on the old schema. Options:

- Keep **DTO v1** via a mapper with legacy semantics while supported.
- Introduce a clear **DTO v2**.
- Establish a migration/deprecation plan, inventorying mobile apps/external clients and support windows.
- Run versioned contract tests, including error statuses and unknown values.
- Never publish v2 events to consumers understanding only v1 until compatibility is verified.

### 23.1. Do Not Bend the New Domain Just to Preserve Old APIs

Let the domain use accurate `PICKED_UP` while the API v1 adapter maps it to `DELIVERED` **under the committed v1 contract**, provided no required information is lost. The domain itself does not have to retain misleading names.

### 23.2. Consumer-Driven Contract Tests

In internal services with many consumers, consumer-driven contract tests reveal which fields, events, and errors are actually used. Yet they do not prove every deployed app or plugin loaded via reflection; pair them with version tracking and runtime observability.

## 24. When to Use "Replace Inheritance with Delegation"?

An alternative to unions extracts variations into narrow collaborators/delegates.

For instance, an order needing to **read fulfillment progress**:

~~~typescript
interface FulfillmentProgressProvider {
  progressFor(orderId: string):
    Promise<FulfillmentProgress>;
}

class OrderStatusService {
  constructor(
    private readonly fulfillment: FulfillmentProgressProvider
  ) {}

  async statusFor(orderId: string): Promise<FulfillmentProgress> {
    return this.fulfillment.progressFor(orderId);
  }
}
~~~

Now `OrderStatusService` **owns a dependency** rather than inheriting `LegacyFulfillment` or knowing every detailed state. Different providers can be wired at the composition root.

### 24.1. Delegation Helps When Variations Are Independent Capabilities

If a class inherits `BaseOrder` solely to call `sendNotification`, while notifications belong to a separate adapter, **composition** lets Order use a collaborator when needed without becoming a NotificationSender subtype.

### 24.2. Delegation Can Also Breed Middle Man

If every method merely forwards pointlessly with no separate contract, refactoring adds a confusing layer. Keep delegation when it:

- Guards a meaningful boundary or capability.
- Allows swapping implementations independently.
- Narrows caller permissions.
- Keeps an interface stable while implementations evolve.

**Do not replace every `extends` with a `delegate` simply because composition is fashionable.**

## 25. When Should You Collapse Hierarchy?

Given a hierarchy like:

~~~typescript
class GeneralReceipt {
  constructor(readonly id: string) {}
}

class OnlineReceipt extends GeneralReceipt {
  // Adds no meaningful invariants or behaviors.
}
~~~

if in the real system the subclass has no reason to exist (no distinct consumer, no dedicated policy, no public contract), **Collapse Hierarchy** can remove needless layers.

Yet in our `CourierDelivery` and `StorePickup` example, they have **genuinely distinct state machines and capabilities**, so never collapse them into one class stuffed with arbitrary `if (kind === ...)` branches just for "fewer classes."

### 25.1. When Does Extract Superclass Make Sense?

If multiple classes share **genuinely common behaviors and invariants**, a superclass can help. Yet never extract a superclass merely because two subclasses both have `orderId` and `status`; sharing a few fields works via value objects or narrow interfaces without creating false substitutability.

### 25.2. Template Method Can Create Coupling to Overrides

A base class calling `this.validate()`, `this.execute()`, then `this.complete()` assumes ordering and hooks make sense for all subtypes. If a subtype overrides `execute` to call another external API or alter postconditions, base invariants weaken.

When using Template Method, test **the full algorithm on every implementation**, not just individual hooks. Also avoid calling overridable methods from constructors before child objects are fully initialized.

## 26. Risks When Moving Methods and Fields Between Classes

When refactoring hierarchies, beyond business behavior, check:

| Technical Change | Risk |
| --- | --- |
| Moving `protected status` into subclasses | An update path missed or shared validation lost |
| Pushing a method from base to child | Callers using base type stop compiling |
| Changing default parameters | Behavior changes for callers omitting arguments |
| Changing constructor ordering | Fields uninitialized when overrides run |
| Changing `this` binding or callbacks | Methods lose context inside event handlers |
| Changing access modifiers | Adapters/serializers/ORMs lose access |
| Replacing inheritance with composition | DI registrations or lifecycles change |
| Changing classes to discriminated unions | Runtime `instanceof`, serialization, and reflection break |
| Turning instance methods into static | Mocking, DI, and override semantics change |
| Changing error types/messages/codes | Clients may match on legacy errors |
| Creating shared helpers across subtypes | Might merge policies with different versions |
| Switching sync to async | Callers and transaction timing shift |

A behavior-preserving refactor requires a **list of contracts and consumers to preserve**, not just renaming classes.

## 27. Verifying Dynamic Dispatch and Call Ordering

In OO, calling a method through a base reference dispatches to the subtype override at runtime. Moving methods can silently drop an overridden step.

Illustrative example:

~~~typescript
class BaseWorkflow {
  async run(): Promise<string> {
    await this.beforeCommit();
    return "committed";
  }

  protected async beforeCommit(): Promise<void> {
    // Default hook.
  }
}

class AuditedWorkflow extends BaseWorkflow {
  protected override async beforeCommit(): Promise<void> {
    await Promise.resolve(); // Illustrates audit hook.
  }
}
~~~

If refactoring moves `run()` into a standalone function and forgets `beforeCommit()`, subtypes lose behavior even while base tests pass. Meanwhile, a hook with hidden side effects is itself a design signal worth reviewing.

### 27.1. Questions to Ask for Every Override

- Does the override add validation?
- Does it record side effects?
- Does it call `super.method()` or skip it?
- Does it change transaction ordering?
- Is it invoked from a constructor?
- Do callers invoke the method through the base type expecting dynamic dispatch?
- Are there tests for **each subtype** and error paths?

If overrides differ only by a pure policy, Strategy/delegation can be clearer. If an override enforces a dedicated invariant, preserve that invariant wherever behavior moves.

## 28. Designing Tests Across Three Layers

### Layer 1 — Domain Invariant/Transition Tests

Fast, isolated, verifying the in-memory state machine:

- PREPARING → HANDED_TO_CARRIER → DELIVERED.
- PREPARING → READY_FOR_PICKUP → PICKED_UP.
- Out-of-order steps rejected.
- Identity, proof, and timestamps preserved.
- Inputs not mutated against contract.

### Layer 2 — Port/Adapter Contract Tests

Run against each implementation:

- Capabilities properly supported.
- No out-of-contract side effects.
- Appropriate error classification.
- Correct idempotency/retries.
- Same promises callers can trust without `instanceof`.

### Layer 3 — Integration / End-to-End / Compatibility

Verify with real or supported fixture repositories, carriers, queues, APIs, and data:

- Races and compare-and-swap.
- Transactions/outbox.
- Event versioning, retries, and replay.
- Legacy data migrated or quarantined.
- v1/v2 APIs and consumers.
- Authorization/tenant scoping.
- No lost or duplicated business actions after rollout.

A test asserting `expect(instance).toBeInstanceOf(...)` **does not prove** the hierarchy is semantically sound.

## 29. Clear Before/After Test Matrix

| Group | Before Change | Must Prove After Change |
| --- | --- | --- |
| Valid delivery | Dispatch then complete | Handover then deliver with valid proof |
| Valid pickup | Complete using shared `DELIVERED` | Ready then picked up with exact meaning |
| Pickup dispatch | Throws unsupported | **Capability not offered** to pickup callers |
| Premature delivery complete | Base/subclass handles inconsistently | State transition rejected |
| Missing handover ID | Might be skipped | Never creates handed state |
| Command retry | Could duplicate side effects | Idempotency per contract |
| Two-worker contention | Could overwrite | Version/lock verified |
| UI status | Might use `DELIVERED` for both | Separate projections, legacy API kept when needed |
| Events and logs | Relied on old class/status | Versioned mapping, no misleading events |
| v1 archives | Might lack proof | Decoded/migrated from evidence, never fabricated |
| Subclass tests | Single happy-path tests | Domain + contract + integration + compatibility |

**Not every row must stay byte-for-byte identical.** If old code misused `DELIVERED` for pickup, fixing internal outputs is intentional; yet published APIs/events may need adapters to preserve external contracts. Document **which behaviors stay preserved, which are fixed, and why**.

## 30. Using Property-Based and Model-Based Tests for Large State Machines

When states and operations grow numerous, manual tests miss paths. Use **model-based testing**:

1. Define a state model and valid transition set.
2. Generate operation sequences, including out-of-order calls.
3. Compare implementation state against the model.
4. Check invariants after every committed step.
5. Repeat across seeds and record seeds on failures.

Example invariant checker:

~~~typescript
function assertFlowInvariant(flow: FulfillmentFlow): void {
  if (flow.kind === "DELIVERY") {
    if (flow.state === "HANDED_TO_CARRIER" ||
        flow.state === "DELIVERED") {
      if (!flow.handoverId.trim()) {
        throw new Error("Missing handover proof");
      }
    }
    return;
  }

  if (flow.state === "READY_FOR_PICKUP" ||
      flow.state === "PICKED_UP") {
    if (!flow.codeHash.trim()) {
      throw new Error("Missing pickup proof");
    }
  }
}
~~~

This is an **illustrative invariant checker**. For runtime inputs typed `unknown`, validate before reading fields; this function assumes `flow` is already decoded to the right type. Complete checkers verify timestamps, versions, duplicates, cancellations, and domain-specific invariants.

### 30.1. Mutation Testing Shows Whether Tests Catch Bugs

Suppose someone deletes the `current.state !== "PREPARING"` guard. A good suite fails. If every test stays green, line coverage may look high while **contract-violation detection** is weak.

### 30.2. Skip Heavy Frameworks for Small State Machines

With two kinds and three states each, an explicit test matrix suffices. Pick property/model-based testing when combinatorial risk, randomness, or transition counts outgrow example tests.

## 31. Measuring Refactoring Gains Beyond Counting Classes

| Signal | What It Suggests | Limitation |
| --- | --- | --- |
| Subclasses with methods throwing unsupported | Base abstraction holds non-universal capability | Could be a published valid error contract |
| Overrides disabling base behavior | Base holds unshared responsibilities | Must read each override and contract |
| Optional fields used by only one subtype | State model allows invalid combinations | Some optional fields genuinely fit the domain |
| `instanceof` checks at callers | Callers distrust the shared contract | Boundary adapters may legitimately discriminate types |
| Base/subclass change coupling | Base edits break children repeatedly | Legitimate shared contract changes also update children |
| Type-only tests | Missing behavioral assertions | Type tests remain useful at boundaries |
| Runtime "unsupported operation" errors | Interface misused for wrong capability | Inspect callers and preconditions |
| Illegal state-transition bugs | Invariants unprotected | May stem from persistence/races, not inheritance |
| Deserialization failures on old types | Model/serializer changed without migration | May require versioned adapters |
| PR edit scope when adding a new kind | Is the design easy to extend? | Adding genuinely new use cases legitimately touches multiple files |
| Contract test coverage per subtype | Substitutability verified | Coverage does not guarantee case quality |

There is no threshold like "three subclasses is bad." A hierarchy of 20 subtypes with **an accurate shared contract, full tests, and justified variants** can still be sound. A two-layer hierarchy where one child fakes parent behavior already warrants investigation.

## 32. Safe Refactoring Process

### Step 1 — Pick a Concrete Defect or Change Requirement

For example, a ticket:

> "Store pickup must never have a carrier dispatch step. Must never mark complete without customer pickup confirmation. Existing status API must keep serving legacy clients."

This target is concrete enough to verify pass/fail.

### Step 2 — Inventory Hierarchy, Overrides, and Consumers

Inspect base class, subclasses, factories, DI registrations, type guards, serializers, ORMs, jobs, event handlers, APIs, and plugins. Trace every actual call to `dispatch`, `complete`, `status`, and persistence read/write of old values.

### Step 3 — Record Legacy Contracts and New Invariants

Separate:

- **Contracts to preserve:** v1 API, valid courier states, order identity, critical errors.
- **Broken behaviors to fix:** pickup borrowing `DELIVERED` or accepting `dispatch`.
- **Intentional differences:** new pickup states `READY_FOR_PICKUP` and `PICKED_UP`.

### Step 4 — Write Characterization Tests and a Transition Matrix

Test existing behaviors serving callers, including exceptions, events, serializers, and defects. Then write acceptance tests for new invariants without keeping old bug assertions as final goals.

### Step 5 — Choose Structure Around Real Capabilities

Consider unions, state machines, narrow interfaces, or composition. Avoid creating a new `EverythingFulfillmentBase` carrying `notSupported` methods for other kinds. Keeping a narrow status-read interface can work.

### Step 6 — Build Mappers/Adapters Before Moving All Callers

Implement v1-record mappers and compatible status/API projections. When historical records lack proof, quarantine or enrich them rather than defaulting them to "valid."

### Step 7 — Migrate One Use Case With Tests

For example, move the carrier worker to `CarrierHandoverPort`. Verify pickup workflows no longer receive `dispatch`. Do not route both flows back through a new generic "process" method.

### Step 8 — Protect Transactions and Side Effects

Check versioning/locks, idempotency, outbox, retries, and commit order. Moving logic from base to child must never drop event hooks or alter timing unacceptably.

### Step 9 — Verify APIs/Events/Consumers and Rollout

Support old versions, test consumers, and plan data migrations matching real data scale. During multi-version deployments, verify **old and new code running concurrently** can still read events and schemas written by each other.

### Step 10 — Retire Legacy Code After Verification

Once valid consumers are gone, remove `LegacyFulfillment.dispatch()` and duplicate fields. Never let a compatibility shim keep wrong logic alive indefinitely; equally, never delete it before migration completes.

## 33. Connections to Other Code Smells

| Code Smell | Connection to Inappropriate Inheritance | What to Verify |
| --- | --- | --- |
| **Long Method** | Long base workflow mixes hooks and subtype branches | Does a shared algorithm genuinely fit every subtype? |
| **Large Class** | Base class bundles carrier, pickup, payment, notification, and persistence | Do components have independent reasons to change? |
| **Duplicate Code** | Subclasses copy validation because base is unsuitable | Shared real invariants or merely syntactic similarity? |
| **Feature Envy** | Base inspects deep subtype-specific state | Which policy/capability owns the behavior? |
| **Shotgun Surgery** | Adding pickup mode forces edits to base and unrelated classes | Does the hierarchy promise too many capabilities? |
| **Refused Bequest** | Subclass does not use/support inherited methods/fields | Split hierarchy or use delegation? |
| **Alternative Classes with Different Interfaces** | Classes with same responsibility exposed via differing contracts | Can genuinely shared capabilities be standardized? |
| **Repeated Conditionals** | Callers repeatedly check `kind` to dodge unsupported methods | Can capability-specific interfaces be supplied? |
| **Inappropriate Inheritance** | Parent's method set and invariants fail to apply to every child | LSP, state machines, and contract tests |

### 33.1. Do Not Trade Inheritance Bugs for a Large Class

A `FulfillmentManager` holding `dispatch`, `preparePickup`, `collectLocker`, `refund`, and `sendEmail` may merely swap an inheritance hierarchy for a **God Object**. Separate responsibilities by business domain and axes of change.

### 33.2. Do Not Merge Rules Simply Because Both Are Named `complete`

Courier "delivered" and pickup "picked up" both complete an order, yet conditions, proofs, and actors differ. A generic `complete(kind, proof)` hides critical distinctions. Share conditions only when they carry identical semantics.

### 33.3. Do Not Assume Every Multi-File Edit Is Shotgun Surgery

Adding a new delivery method may legitimately update UI, pricing, fulfillment, notifications, and events. Yet renaming a carrier-only `handoverId` field forcing edits to pickup workflows and shared status UI signals unnecessary coupling.

## 34. Common Mistakes

### Mistake 1 — Deleting `extends` and Declaring the Smell Fixed

If callers still call `process(kind, flags...)` branching on type, polymorphism just became flag arguments. Inspect new responsibilities and contracts.

### Mistake 2 — Collapsing All Subtypes Into One Type With Optional Fields

`handoverId?`, `codeHash?`, and `state: string` allow illegal combinations. Use state variants and proper constructors/decoders/transitions.

### Mistake 3 — Assuming the Compiler Guarantees Real Data Is Valid

JSON, ORMs, legacy events, and `any` bypass the type system. Runtime validation is mandatory for data crossing trust boundaries.

### Mistake 4 — Keeping Unsupported Methods on All Types for Convenience

Compatibility adapters may be needed mid-transition, yet must never serve as the final domain contract when methods do not apply to a subtype.

### Mistake 5 — Stuffing Every Method Into a Superclass for DRY

Courier and pickup invariants are not one policy. A small amount of similar code can stay separate to avoid a wrong abstraction.

### Mistake 6 — Testing Only the Success Path

`complete() returns true` misses out-of-order completion, double commits, and interfaces advertising missing capabilities. Test illegal states, errors, and side effects.

### Mistake 7 — Changing Enum Meanings Without Handling Old Clients

`DELIVERED` previously used for pickup may still be interpreted by API/event consumers. Provide versioned mappings and verify historical semantics.

### Mistake 8 — Fabricating Proofs So Migrations Pass Typechecking

Legacy records missing `handoverId` must never receive `"unknown"` and pass as valid handovers. Quarantine, backfill evidence, or use contracted legacy representations.

### Mistake 9 — Ignoring Dynamic Dispatch and Hooks

Moving `run()` out of base can drop an overridden `beforeCommit()`, losing audits/events. Trace call order and test subtypes.

### Mistake 10 — Moving Methods While Altering Transaction Order

Reordering state transition, carrier call, and event emission alters failure states. If changing workflow order deliberately, document the new behavior and test failure modes.

### Mistake 11 — Treating `readonly` or `private` as Transaction Protection

Private fields restrict code access, not two processes overwriting state. Use versioning/locks/idempotency in persistence.

### Mistake 12 — Creating One Interface per Method

Dozens of single-method interfaces lacking real responsibility boundaries hurt readability. Use capability ports where consumers, permissions, or postconditions differ.

### Mistake 13 — Forcing Workflows With the Word "Complete" to Share Postconditions

Carrier delivery and counter pickup require different proofs. Share UI progress if needed while keeping operations distinct.

### Mistake 14 — Comparing Only Line and Class Counts Before/After

Fewer classes packed with scattered flags, casts, or `instanceof` checks can be worse. Measure change blast radius and contract errors.

### Mistake 15 — Deleting Old APIs Simply Because Repo Search Shows Zero Imports

Mobile clients, plugins, event consumers, reflection, and serialized data may live outside the repository. Inventory and plan support/versioning.

## 35. Practice Exercises

### Exercise A — StorePickup Forced to Implement dispatch

A superclass promises every fulfillment can `dispatch()`. The store-pickup subclass throws `UnsupportedOperation`.

**Hint:** If the base truly promises dispatch for all kinds, this violates LSP. Consider separating `CarrierHandoverPort` from pickup capabilities; do not merely rename the method.

### Exercise B — Same DELIVERED State With Different Meanings

Courier uses `DELIVERED` for carrier delivery; pickup uses it for customer collection at store.

**Hint:** One shared enum hides two state machines. Design separate variants and a UI projection, plus a v1 API mapper if consumers remain.

### Exercise C — Superclass With Protected Setters

The parent provides `setStatus(string)`, and subclasses assign `DELIVERED` anytime.

**Hint:** Encapsulation helps only when guarding transitions; use operations with explicit pre/postconditions and boundary runtime validation.

### Exercise D — TypeScript Union Can Fail at Runtime

JSON `{"kind":"PICKUP","state":"HANDED_TO_CARRIER"}` gets cast `as FulfillmentFlow`.

**Hint:** Casts do not validate. Decoders/migrations must validate kind, state, required fields, version, and errors.

### Exercise E — Base Constructor Calls Override

Base constructor calls `this.initialize()`; subclass override reads fields initialized after `super()`.

**Hint:** Dynamic dispatch can invoke hooks before the object is ready. Avoid calling overridable methods from constructors; verify initialization order and runtime tests.

### Exercise F — Two Workers Hand Over Concurrently

Two processes read version 4, compute the next state independently, and both save.

**Hint:** Valid domain transitions on separate copies do not ensure DB consistency. Use atomic version checks/locks and appropriate idempotency.

### Exercise G — Subclass Uses Only Parent's orderId

Two classes share no behavior beyond `orderId`, yet extend a heavy base class.

**Hint:** Use a value object or narrow interface or drop inheritance. Extract Superclass only when genuine invariants/behaviors are shared.

### Exercise H — Changing Status While v1 Events Remain

Pickup orders emitted `OrderDelivered` in v1; the new system wants `PickupCollected`.

**Hint:** Changing events breaks consumers. Build v2 events, mappers/compatibility, and check replays rather than deleting v1 events immediately.

### Exercise I — Migration Missing Proof

v1 DELIVERY records in `DELIVERED` have no handover ID. v2 requires the ID.

**Hint:** Do not invent fake proof. Investigate historical sources, use legacy representations, or quarantine records for resolution.

### Exercise J — Split Capabilities or Add a Flag?

The team wants `complete(kind, proof, force)` covering courier, pickup, and locker.

**Hint:** Flags bypass invariants. Separate operations, actors, and proofs via explicit commands/capabilities.

### Exercise K — Adding LockerFlow

The system adds locker pickup with `PLACED_IN_LOCKER` and `COLLECTED`.

**Hint:** Do not force courier classes to implement `openLocker` or dump every status into one shared enum. Add the new variant/port plus exhaustiveness and contract tests.

### Exercise L — Replacing Inheritance With Delegation

A service switches to taking `FulfillmentStatusReader` via constructor. Every method forwards identically without protecting any contract.

**Hint:** Likely a Middle Man. Check whether delegation reduces permissions, coupling, and stabilizes contracts; do not add a layer merely to remove `extends`.

### Exercise M — Refactor Drops Override Audit

Base `run()` called `beforeCommit()`. After Move Method, the author forgot the hook, dropping audits.

**Hint:** Test dynamic dispatch and side-effect ordering across subtypes before moving; never compare return values alone.

### Exercise N — Read Status Model Used for Writes

The UI sees `progress: "COMPLETED"` and sends a command using that value to mutate domain state.

**Hint:** Progress is a lossy, potentially stale projection. Commands must load domain state and check preconditions at the write boundary.

### Exercise O — Contract Test Checks Only void Resolution

Two carrier adapters both return `Promise<void>` from `handOver`; one emits two events.

**Hint:** Matching signatures do not guarantee matching postconditions. Test idempotency, event counts, and durable state in adapters.

### Exercise P — Testing the Full Hierarchy Without Failure Paths

The test suite instantiates each subclass and calls one happy path.

**Hint:** Add transition matrices, invalid states, API errors, races, retries, legacy serialization, and consumer compatibility. No need to test private implementation details.

## 36. Completion Checklist

- [ ] Identified the **current parent contract** and callers relying on it.
- [ ] Know which subclasses genuinely substitute for the superclass by **behavior**, not just type.
- [ ] Listed refused/unsupported-throwing methods and examined why.
- [ ] Distinguished code reuse from an **is-a** relationship.
- [ ] Documented **invariants, preconditions, postconditions, errors, and side effects** per capability.
- [ ] Built a matrix of valid transitions and **disallowed transitions**.
- [ ] Eliminated shared enums holding states meaningless for a subtype.
- [ ] Avoided bags of optional fields permitting invalid states.
- [ ] Tested invalid inputs and JSON payloads from outside the type system.
- [ ] Verified `orderId`, proof, and timestamps stay preserved after transitions.
- [ ] Verified **no input mutation** when required by contract.
- [ ] Avoided using read-model status projections in place of domain commands.
- [ ] Chose union, subclass, strategy, delegation, or port based on real reasons to change.
- [ ] Dedicated capabilities are not forced onto consumers that do not need them.
- [ ] Checked overrides, `super`, hooks, constructors, and dynamic dispatch when moving methods.
- [ ] Protected transactions, compare-and-swap, idempotency, and event ordering at persistence.
- [ ] Included appropriate unit/domain, contract, and integration/compatibility tests.
- [ ] Audited APIs, events, data schemas, and external consumers before deleting old classes.
- [ ] Historical records missing proof were not fabricated to "fit the type."
- [ ] Established versioning/deprecation/rollout plans when changing published contracts.
- [ ] Separated **behavior-preserving refactoring**, **old bug fixes**, and **business changes**.
- [ ] After fixing, callers need fewer `instanceof`/casts and less dodging of unsupported methods.
- [ ] Quality judged by correctness, change scope, and maintainability—not merely fewer subclasses.

## 37. Summary

**Changing a hierarchy changes promises, not just inheritance syntax.** If a parent class claims every fulfillment can hand over to a carrier, a store-pickup subclass cannot honor that promise by throwing `UnsupportedOperation` or faking states. A better model uses per-kind state machines, narrow interfaces/capabilities, unions, or delegation to express **only the behaviors each kind truly owns**.

To conclude a change is safe, verify **invariants across valid and error paths, pre/postconditions, runtime data, concurrency, side effects, and compatibility with legacy APIs/events/data**. Compiler checks, class counts, or a single happy path are insufficient. The goal is that **every caller can trust the contract it depends on, every type bears only meaningful responsibilities, and changing one variant never breaks unrelated variants**.
