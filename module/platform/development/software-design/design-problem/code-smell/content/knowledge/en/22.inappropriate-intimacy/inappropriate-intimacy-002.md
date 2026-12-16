# Detecting Direct Access to Fields, Substructures, and Internal Rules

A service that wants to cancel an order needs to know **whether the order can be cancelled** and **how to request cancellation**. Yet in many codebases, instead of calling a named behavior, that service reaches deep into `order.payment.capture.status`, `order.fulfillment.shipment.state`, assembles the conditions itself, and then mutates `order.status` or `order.payment.refundState`. Another service uses the same data but misses one check. Whenever payment or shipment states change, multiple places need edits at once.

This is a sign of **Inappropriate Intimacy**—components knowing too much about each other's internal structures and rules. The sign is not merely long chains of dots. More importantly, **a change within component A's area of responsibility forces component B to understand and edit A's implementation details**.

This lesson belongs to the **Dependence on Internal Details** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. While identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, we will learn to gather evidence from usage flows, tests, and change history, and then choose suitable refactoring techniques rather than mechanically deleting every `object.child.field` expression.

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize the degree of **dependence on internal representation**, rather than just counting dots or `public` keywords.
- Distinguish closely related phenomena: **Inappropriate Intimacy**, **Feature Envy**, **Message Chains**, **Data Class**, and **Duplicate Code**.
- Find places where callers **directly read or write fields**, traverse substructures, and infer another object's business rules.
- Distinguish intentional reads of a DTO/read model from crossing the boundary of a **domain entity**, aggregate, or adapter.
- Analyze the impact of data-structure changes, invariants, API versioning, transactions, idempotency, and historical state.
- Weigh **Move Method, Encapsulate Field, Hide Delegate, Extract Class, Introduce Parameter Object**, or a domain policy with a narrow interface.
- Write tests that protect business decisions, before/after state, consumer contracts, and critical side effects.
- Avoid backfires: creating a **God Object**, ceremonial wrapper setters, or a facade that merely adds a forwarding layer.

## 2. What is "Inappropriate Intimacy" in Design?

It is normal for two components to collaborate. Inappropriate Intimacy occurs when **one component depends deeply on details that the other component should be free to change independently**.

Illustrative example:

~~~typescript
const canCancel =
  order.status === "PLACED" &&
  order.fulfillment.shipment.state === "NOT_DISPATCHED" &&
  order.payment.capture.state !== "REFUNDED";
~~~

This snippet may work fine for a while. Yet it exposes a series of assumptions:

1. The order status is named `PLACED`.
2. The `fulfillment` object contains `shipment`.
3. The shipping state is named `NOT_DISPATCHED`.
4. The `payment` object contains `capture`.
5. If already refunded, cancellation cannot be requested again.
6. The caller has the authority to decide these conditions itself, even though the cancellation policy might involve other checks.

If the shipping structure changes from `shipment.state` to `dispatchInfo.handedOverAt`, every caller knowing the old access path must be edited. If the cancellation policy changes, callers assembling the conditions themselves risk drifting apart. **Dependence on data representation** has turned into **dependence on business rules**.

### 2.1. A direct access is not a smell by itself

~~~typescript
type OrderResponseDto = Readonly<{
  id: string;
  totalVnd: number;
  status: string;
}>;

function formatOrderTitle(order: OrderResponseDto): string {
  return order.id + " — " + order.status;
}
~~~

A DTO is designed for consumers to **read public fields**. Reading `order.id` or `order.status` in presentation code is not wrong on its own. We need to know **what role the object plays** and **whether the consumer is taking over business decision-making**.

### 2.2. A method call can also intrude deeply

~~~typescript
order.getPayment()
  .getCapture()
  .setRefundedAmountVnd(100_000);
~~~

Even when everything uses getters/setters, the external service is still directly manipulating child state. Getters and setters **do not automatically create meaningful encapsulation**. If you only convert field accesses into method chains without deciding who owns the invariant, the smell remains.

### 2.3. Three levels of dependency to distinguish

| Dependency type | Example | Primary risk |
| --- | --- | --- |
| **Structural** | `order.payment.capture.transactionId` | Callers depend on how objects are nested |
| **Behavioral / rule** | `if (capture.state === "CAPTURED") refund(...)` | Callers decide on behalf of the business-owning component |
| **Write access** | `order.fulfillment.shipment.state = "CANCELLED"` | Callers bypass state transitions or invariants |
| **Lifecycle** | Holding a mutable child reference after the parent updates | Stale reads/writes, inconsistencies |
| **External contract** | API directly returning an entity containing internal fields | Internal refactors become breaking changes for consumers |

They often appear together, yet the refactoring approach is not always the same. An access chain purely for display can be solved with a DTO/mapping. A caller mutating payment state needs a **domain operation and transaction boundary**, not just a different return type.

## 3. Running Example: Cancelling an Order Before Handover to Carrier

Suppose a sales system has the following illustrative rules:

- Only `PLACED` orders may **request cancellation**.
- Cancellation cannot be requested if goods are already `DISPATCHED` or `DELIVERED`.
- If payment has been captured (`CAPTURED`), the system must **schedule a refund**.
- If payment is not yet captured (`UNPAID`), no refund is needed.
- Orders already in payment state `REFUNDED` cannot go through this cancellation-request flow.
- The initial state transition is `CANCEL_REQUESTED`; it does **not** assume cancellation or refund is already complete.
- If cancellation is invalid, do not update the order and do not issue a refund command.

This is a hypothetical policy for this lesson, not imposed on every e-commerce platform. Real systems may have multiple shipping stages, partial refunds, COD, vouchers, staff permissions, time windows, distributed transactions, and audit trails.

### 3.1. Initial data model exposing internal details

~~~typescript
type OrderStatus =
  | "PLACED"
  | "CANCEL_REQUESTED"
  | "CANCELLED";

type PaymentState = "UNPAID" | "CAPTURED" | "REFUNDED";

type ShipmentState =
  | "NOT_DISPATCHED"
  | "DISPATCHED"
  | "DELIVERED";

type LegacyOrder = {
  id: string;
  status: OrderStatus;
  version: number;
  payment: {
    capture: {
      state: PaymentState;
      transactionId: string | null;
      amountVnd: number;
    };
  };
  fulfillment: {
    shipment: {
      state: ShipmentState;
      trackingCode: string | null;
    };
  };
};
~~~

If this is simply a record from an ORM or JSON, having public fields might be an infrastructure requirement. **The problem occurs when the business layer uses this record directly as an object it can freely mutate**, instead of treating it as data passing across a clear boundary.

### 3.2. First service checks the rules itself

~~~typescript
interface LegacyOrderRepository {
  findById(orderId: string): Promise<LegacyOrder | null>;
  save(order: LegacyOrder): Promise<void>;
}

interface RefundGateway {
  refund(transactionId: string, amountVnd: number): Promise<void>;
}

class LegacyCancellationService {
  constructor(
    private readonly orders: LegacyOrderRepository,
    private readonly refunds: RefundGateway
  ) {}

  async cancel(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");

    if (order.status !== "PLACED") {
      throw new Error("Order cannot be cancelled");
    }

    if (order.fulfillment.shipment.state !== "NOT_DISPATCHED") {
      throw new Error("Order has been dispatched");
    }

    if (order.payment.capture.state === "REFUNDED") {
      throw new Error("Payment already refunded");
    }

    const needsRefund =
      order.payment.capture.state === "CAPTURED";

    order.status = "CANCEL_REQUESTED";
    await this.orders.save(order);

    if (needsRefund) {
      const capture = order.payment.capture;
      if (!capture.transactionId) {
        throw new Error("Missing capture transaction");
      }

      await this.refunds.refund(
        capture.transactionId,
        capture.amountVnd
      );
    }
  }
}
~~~

This snippet **deliberately lacks transaction/concurrency protection** and is not a production cancellation pattern. If `save` succeeds but `refund` fails, the status has already been updated while the refund is incomplete. If two requests both read `PLACED`, both might try to issue a refund. That issue must be handled at a dedicated transaction and idempotency boundary, not hidden by moving a method.

### 3.3. Second service duplicates the logic but misses one condition

~~~typescript
class CustomerSupportPresenter {
  canShowCancelButton(order: LegacyOrder): boolean {
    return order.status === "PLACED" &&
      order.fulfillment.shipment.state === "NOT_DISPATCHED";
  }
}
~~~

`CustomerSupportPresenter` fails to check `order.payment.capture.state === "REFUNDED"`. Consequently, the UI can display a cancel button for an order that the cancellation service rejects. This is **evidence of scattered rules**, not merely a long access chain.

The UI can still only make a **prediction at read time**: the shipment might be handed over right afterward. The final cancellation action must always re-verify at the write boundary. Centralizing the policy in one source does not mean allowing the UI to replace business checks at commit time.

### 3.4. Signs of detail exposure in the example

| Sign | Code path | Risk |
| --- | --- | --- |
| Knows nested structure | `order.fulfillment.shipment.state` | Changing fulfillment model forces caller edits |
| Knows payment details | `order.payment.capture.state` | Callers may misinterpret refund semantics |
| Assembles conditions manually | `status === PLACED && ...` | Callers hold inconsistent rules |
| Writes status directly | `order.status = CANCEL_REQUESTED` | Bypasses domain transitions |
| Orchestrates refund directly | `refunds.refund(capture.transactionId, ...)` | Depends on gateway details, retries, and amounts |
| Writes then calls external API | `save` before `refund` | Intermediate half-done state when external API fails |
| Multiple places interpret same policy | Cancellation service and presenter | Duplicate Code, risk of Shotgun Surgery |

Not every row should be fixed with the same technique. Some rows need **encapsulation**, some need a **domain policy**, and some need **reliable workflow design**.

## 4. Why Does Inappropriate Intimacy Make Code Hard to Change?

### 4.1. One structural change cascades across many callers

Suppose the fulfillment team replaces:

~~~typescript
order.fulfillment.shipment.state
~~~

with a new model version:

~~~typescript
order.dispatch.handedOverAtEpochMs
~~~

The cancellation team, customer support UI, refund batch job, and reporting may all need edits because they depend on the nested storage layout. If callers only need to ask **"has it been handed over to the carrier yet?"**, a narrow contract such as `isDispatched()` or `CancellationFacts.shippingState` reduces how many details they must know.

However, if a public API schema **already committed** to the `shipment.state` field, changing internal structure does not give permission to delete that API field. A mapper/adapter is needed to preserve external contracts where required.

### 4.2. Rules get copied and gradually diverge

One place checks `order.status` and `shipment.state`; another also checks `payment.capture.state`; a third uses a different precedence order. After a few requirement changes, the same order can be judged **eligible in the UI yet ineligible in the backend**.

The key signal is that **the same business knowledge must be maintained in multiple places**, not just identical lines of code.

### 4.3. Mutable data is written across boundaries

If callers are allowed to do:

~~~typescript
order.payment.capture.state = "REFUNDED";
order.fulfillment.shipment.state = "NOT_DISPATCHED";
~~~

then who verifies the real money was refunded? Who ensures the goods returned to the warehouse? These assignments can **make internal state assert something that never happened**. A named operation with a clear contract must guard appropriate state transitions.

### 4.4. Tests become tightly coupled to mocked structures

A test that has to construct `order.payment.capture.transactionId`, `order.payment.capture.amountVnd`, and `order.fulfillment.shipment.trackingCode` just to verify "should the cancel button appear?" depends too heavily on internal data shapes. That does not prove a smell by itself, but it shows **the information surface required by the consumer is larger than the question it asks**.

### 4.5. Reading stack traces fails to locate where decisions live

When a business condition is copied across multiple services, maintainers must search everywhere containing the access chain and struggle to tell "where do cancellation rules live?". Centralizing **decision responsibility** usually yields far greater benefit than reducing dot counts.

## 5. Law of Demeter: A Warning Signal, Not a Dot-Counting Rule

A common guideline called the **Law of Demeter** (the "talk only to your immediate friends" principle) advises limiting how deeply an object knows the internal structure of other objects.

A suspicious example:

~~~typescript
const city =
  order.customer.profile.deliveryAddress.city;
~~~

Yet you cannot simply count `.` characters and jump to conclusions. You must distinguish:

| Situation | Can it be reasonable? | Question to ask |
| --- | --- | --- |
| Reading `dto.customer.name` to render a response | Yes | Does the DTO intentionally expose this structure? |
| Reading `order.payment.capture.state` to decide refund logic | Worth investigating | Does the decision belong to the payment/order domain? |
| Calling `order.getPayment().setState(...)` | Worth investigating | Is the getter exposing state-mutation capability? |
| Reading `money.currency` from an immutable value object | Usually yes | Does it leak invariants or unintended contracts? |
| Accessing `response.data.items[0]` in an API adapter | Possibly | Is the adapter shielding the domain from external schemas? |
| Accessing `context.db.connection.transaction.user.id` | High risk | Are dependencies with lifecycles/privileges being exposed? |
| Accessing `logger.child(...).info(...)` | Possibly | Is this a fluent API designed for chaining? |

A useful interpretation: **does the consumer know things that the target object ought to manage itself?** If so, inspect the boundary and contract rather than banning all chains.

### 5.1. "Train wreck" and Message Chains

Expressions like `a.getB().getC().getD().doSomething()` are often called a *train wreck* or **Message Chains**. They can signal that a caller is stepping through multiple objects just to reach the final target.

However, a clearly designed builder/fluent API:

~~~typescript
query.where("status", "=", "PLACED").orderBy("createdAt");
~~~

can be entirely reasonable. Conclusions are based on **which implementation details are depended upon** and **authority to perform behavior**, not on chained method syntax.

## 6. Distinguishing Inappropriate Intimacy from Related Code Smells

| Code smell | Core question | Relationship to this lesson |
| --- | --- | --- |
| **Inappropriate Intimacy** | Do two components know too much about each other's internals? | The central issue |
| **Feature Envy** | Does a method use another object's data more than its own? | May be the symptom within a single method |
| **Message Chains** | Does a caller traverse many objects just to reach deep info/behavior? | A syntactically visible symptom |
| **Data Class** | Does an object mostly hold data while its behavior lives outside? | Can be the source of deep access |
| **Duplicate Code** | Is the same business rule copied? | Consequence when each caller assembles conditions |
| **Shotgun Surgery** | Does a small change force unnecessary edits in many places? | Consequence of depending on details |
| **Large Class** | Does a class have too many responsibilities and reasons to change? | Risk after dumping every method into one object |
| **Long Method** | Does a method have too many steps and hard-to-read responsibilities? | Often contains many substructure accesses |

**Do not attach every label to the same snippet.** Focus on describing the design flaw with **evidence and impact**: "Two services both read shipment state directly to decide cancellation, and one service omits the payment check."

## 7. Gathering Evidence: Finding Who Knows Whose Details

One investigative technique is building a "caller → data read → decision made" map.

| Consumer | Access path | Decision consumer makes | Does it need such deep coupling? |
| --- | --- | --- | --- |
| Cancellation service | `order.fulfillment.shipment.state` | Can cancellation be requested? | Should have an explicit policy/operation |
| Support UI | `order.payment.capture.state` | Show cancel button? | Only needs an assessment DTO |
| Refund worker | `order.payment.capture.transactionId` | Send refund command | Needs a reliable payment adapter/port |
| Shipment adapter | `provider.response.tracking.code` | Map partner response | Can be reasonable inside an adapter |
| Order reporting | `order.payment.capture.amountVnd` | Report settled totals | Can read a read model/snapshot |
| JSON serializer | `orderDto.status` | Build API response | Can be a valid responsibility |

### 7.1. Reading code from real usage flows

Example ticket:

> "Customers cannot cancel orders already handed over to the carrier. Support UI and cancellation API must apply the same condition. When a refund is needed, the system must not invoke it twice on duplicate requests."

Trace:

1. Which controller/use case does the cancellation API call?
2. Where does the Support UI get the `canCancel` flag?
3. Which domain object or service currently decides cancellation eligibility?
4. Where are shipment/payment states read directly?
5. Where is order status written or refund invoked?
6. Where is shipment state stored, and can it be stale?
7. Which external contracts, consumers, and tests must be preserved?

**Finding no static imports** does not prove an old API has no callers: dynamic code, DI, jobs, event consumers, and out-of-repo clients may exist. When changing interfaces, verify consumers according to the product's scope.

### 7.2. Reading change history

A hypothetical series of changes:

| Ticket | Files edited | Signal |
| --- | --- | --- |
| Change post-handover condition | Cancellation service and Support UI | Same rule scattered |
| Change shipment model | Multiple services reading `shipment.state` | Representation dependency |
| Add partial refunds | Cancellation and Refund worker both edit payment structure | Missing clear business contract |
| Change cancellation email | Notification presenter | Likely independent; not a smell on its own |
| Swap ORM library | Mapper/persistence | If domain/UI also changes, boundary may be leaking |

Not every multi-file change is **Shotgun Surgery**. Changing a public contract or a business process spanning multiple bounded contexts may legitimately require editing multiple places. Ask: **which parts changed solely because they knew the old internal structure?**

### 7.3. Signals from tests

- Unit tests must construct a deep object graph just to check a single decision.
- Renaming a field breaks dozens of tests across modules even though business behavior did not change.
- Tests all assert on `order.payment.capture.state` instead of "refund was requested" behavior.
- UI tests exist, but no use-case test verifies the backend enforces the same rule.
- Tests use mocks to tamper with mutable fields midway through cancellation.

These signals **help prioritize investigation**, not prove a refactoring is mandatory.

## 8. Target Contract: Consumers Ask What They Need, Not How Objects Are Stored

For order cancellation, consumers typically need:

- **Assessment**: does the order *currently* appear eligible to request cancellation? If not, why?
- **Command**: perform the cancellation request with state re-verification and consistent writes.
- **Read model**: display current status, payment history, or shipping history according to access permissions.
- **Adapter integration**: call gateways/partners using properly managed tokens or transaction references.

Not every consumer needs an `Order` object carrying all of `payment`, `shipment`, and `customer`.

### 8.1. Use conceptual inputs instead of passing the whole graph

~~~typescript
type CancellationFacts = Readonly<{
  orderStatus: OrderStatus;
  shipmentState: ShipmentState;
  paymentState: PaymentState;
}>;

type CancellationAssessment =
  | Readonly<{
      allowed: true;
      requiresRefund: boolean;
    }>
  | Readonly<{
      allowed: false;
      reason:
        | "ORDER_NOT_PLACED"
        | "ALREADY_DISPATCHED"
        | "ALREADY_REFUNDED";
    }>;
~~~

`CancellationFacts` is a **minimal data snapshot** to answer one question. It contains no database client, payment gateway, secret tokens, or persistence `order.payment.capture.transactionId` structure. This grouping carries **business semantics**; it is not an `EverythingContext` holding all application data.

### 8.2. Policy deciding eligibility in one place

~~~typescript
function assessCancellation(
  facts: CancellationFacts
): CancellationAssessment {
  if (facts.orderStatus !== "PLACED") {
    return {
      allowed: false,
      reason: "ORDER_NOT_PLACED"
    };
  }

  if (facts.shipmentState !== "NOT_DISPATCHED") {
    return {
      allowed: false,
      reason: "ALREADY_DISPATCHED"
    };
  }

  if (facts.paymentState === "REFUNDED") {
    return {
      allowed: false,
      reason: "ALREADY_REFUNDED"
    };
  }

  return {
    allowed: true,
    requiresRefund: facts.paymentState === "CAPTURED"
  };
}
~~~

Assuming valid inputs, this function is **pure**: it writes no database, invokes no refund, mutates no state. Callers do not need to know payment sits under `capture` or shipment sits under `fulfillment.shipment`.

Benefits:

- Changing a rule has **one decision source** in the corresponding domain module.
- Presenters can display reasons without reassembling conditions themselves.
- Unit tests use three flat fields instead of instantiating entire entities.
- When the persistence schema changes, mappers change while the policy contract can stay intact.

**Do not dump all rules into a single application-wide `CommonPolicyUtils`.** Cancellation policy has its own owner and reason to change; avoid turning the solution into a giant utility class.

## 9. Moving Behavior into Domain Objects When the Object Owns the Invariant

If state-transition rules genuinely belong to the order lifecycle, you can provide operations on the domain entity rather than letting callers assign fields.

Example of a minimal aggregate:

~~~typescript
class Order {
  private status: OrderStatus;

  constructor(
    public readonly id: string,
    initialStatus: OrderStatus,
    private readonly shipmentState: ShipmentState,
    private readonly paymentState: PaymentState
  ) {
    this.status = initialStatus;
  }

  cancellationAssessment(): CancellationAssessment {
    return assessCancellation({
      orderStatus: this.status,
      shipmentState: this.shipmentState,
      paymentState: this.paymentState
    });
  }

  requestCancellation(): Readonly<{
    orderId: string;
    requiresRefund: boolean;
  }> {
    const assessment = this.cancellationAssessment();
    if (!assessment.allowed) {
      throw new Error(assessment.reason);
    }

    this.status = "CANCEL_REQUESTED";

    return {
      orderId: this.id,
      requiresRefund: assessment.requiresRefund
    };
  }

  get statusSnapshot(): OrderStatus {
    return this.status;
  }
}
~~~

This example illustrates a **named operation**:

- Callers cannot assign `order.status` because it is private.
- Transition preconditions can be queried via `cancellationAssessment`.
- `requestCancellation` re-checks and transitions state **in object memory**, returning an intent to be processed.
- Payment gateways, repositories, or email senders are not pushed into `Order` merely because they relate to cancellation.

**Limitation:** `shipmentState` and `paymentState` are snapshots taken when the object is constructed. They can become stale if another request dispatches goods or completes a refund. Production code must address consistency, authorization, idempotency, and fresh state within transactions/workflows. An entity operation **does not protect against cross-process races by itself**.

### 9.1. Do not erase transaction principles when moving methods

An in-memory `order.requestCancellation()` call does not mean the refund has occurred, the order has committed, or the shipment has halted. When a refund is required, a command/workflow may:

1. Verify the actor has permission to request cancellation.
2. Open an appropriate transaction boundary.
3. Load sufficiently reliable order/payment/fulfillment state.
4. Evaluate the policy at write time and enforce version/concurrency control.
5. Persist `CANCEL_REQUESTED` and a **refund intent** with an idempotent identifier.
6. Commit; a worker/adapter executes the refund under its own policy with safe retries.
7. Transition to `CANCELLED` once all steps truly satisfy their conditions.

Some systems use a **transactional outbox/saga**, others use synchronous calls with compensation. There is no single algorithm for every infrastructure. What matters is **encapsulating decisions and state writes**, not replacing every system with a setter inside an entity.

### 9.2. Responsibility boundary diagram

~~~mermaid
flowchart TD
    UI["Support UI / API"] --> Q["Cancellation preview<br/>assessment DTO"]
    Q --> P["Cancellation policy"]
    U["CancelOrderUseCase"] --> R["Repository / transaction boundary"]
    R --> D["Order aggregate<br/>requestCancellation"]
    D --> P
    R --> O["Persist status + refund intent<br/>if needed"]
    O --> W["Refund worker / payment adapter"]
    W --> G["Payment gateway"]
~~~

The diagram does not mandate that every application have a worker. It shows that **callers do not need to touch `payment.capture` or mutate `order.status` directly** to request cancellation, while the refund step executes at a boundary with clear ownership.

## 10. UI Assessments Are Predictions, Not Permanent Cancellation Rights

A presentation layer can invoke:

~~~typescript
interface CancellationFactsReader {
  loadFacts(orderId: string): Promise<CancellationFacts | null>;
}

class CancellationPreviewQuery {
  constructor(private readonly reader: CancellationFactsReader) {}

  async execute(orderId: string): Promise<CancellationAssessment> {
    const facts = await this.reader.loadFacts(orderId);
    if (!facts) {
      return {
        allowed: false,
        reason: "ORDER_NOT_PLACED"
      };
    }

    return assessCancellation(facts);
  }
}
~~~

To keep the example brief, when the order is missing we return `ORDER_NOT_PLACED`; a real contract **should distinguish `NOT_FOUND`, `FORBIDDEN`, and ineligible states** if required. Detailed reasons must not leak information about another user's order. Authorization must be verified at the boundary.

Key takeaway: the assessment reads a snapshot and can become **stale** milliseconds later. Showing the cancel button **never replaces** checks inside the command.

### 10.1. Commands with explicit write boundaries

~~~typescript
type CancelOrderCommand = Readonly<{
  orderId: string;
  actorId: string;
  idempotencyKey: string;
}>;

type CancellationCommandResult =
  | Readonly<{ accepted: true; state: "CANCEL_REQUESTED" }>
  | Readonly<{
      accepted: false;
      reason: "NOT_FOUND" | "FORBIDDEN" | "NOT_ELIGIBLE";
    }>;

interface CancellationCommandPort {
  requestAtomically(
    command: CancelOrderCommand
  ): Promise<CancellationCommandResult>;
}

class CancelOrderUseCase {
  constructor(
    private readonly cancellations: CancellationCommandPort
  ) {}

  execute(
    command: CancelOrderCommand
  ): Promise<CancellationCommandResult> {
    return this.cancellations.requestAtomically(command);
  }
}
~~~

The port above is a **contract**, not a proven database implementation. `requestAtomically` must:

- Authenticate the actor and authorize access to the order.
- Re-read data and evaluate the same policy within a consistent boundary.
- Prevent invalid concurrent updates.
- Record an identified cancellation request, protecting retries/idempotency.
- Persist a refund intent if needed using a durable mechanism.
- Return a result accurately reflecting the current state, without claiming the refund has already completed.

Separating preview/command is a **semantic and ownership** improvement; it does not automatically make the workflow reliable if the adapter still performs disconnected writes.

## 11. Hide Delegate: Reducing Structural Coupling When Consumers Ask a Single Question

A simpler example:

~~~typescript
class OrderReceiptViewBefore {
  constructor(
    public readonly shipment: {
      tracking: { code: string | null };
    }
  ) {}
}

function showTracking(view: OrderReceiptViewBefore): string {
  return view.shipment.tracking.code ?? "No tracking code yet";
}
~~~

If the presenter only needs "what is the tracking code?", you can design a method or projection with a clear contract:

~~~typescript
type TrackingView = Readonly<{
  trackingCode: string | null;
}>;

function showTracking(view: TrackingView): string {
  return view.trackingCode ?? "No tracking code yet";
}
~~~

This avoids **exposing nested structures** across the UI boundary. An adapter maps source data to `TrackingView`; when the partner changes `tracking.code` to `trackingNumber`, only the mapper changes.

If a domain object truly owns this information, a method like `order.trackingCodeSnapshot()` can also make sense. However, avoid creating dozens of meaningless forwarding getters just to "get rid of dots". **Hide Delegate** helps when it protects a valuable boundary, not when it adds an unneeded layer of aliases.

### 11.1. Risk of creating a Middle Man

~~~typescript
class OrderFacade {
  constructor(private readonly order: Order) {}

  getId(): string { return this.order.id; }
  getStatus(): string { return this.order.statusSnapshot; }
  // If every method only forwards, the facade may not add value.
}
~~~

If the facade preserves a stable public API, it may have value. If it only forwards calls without its own contract, it can create a **Middle Man** and make code harder to follow. Choose refactorings based on real responsibilities.

## 12. Encapsulate Field: Hiding Attributes vs. Protecting Invariants

Changing:

~~~typescript
order.status = "CANCELLED";
~~~

to:

~~~typescript
order.setStatus("CANCELLED");
~~~

does not necessarily improve design. If the setter accepts any value without checks, callers still dictate the order lifecycle.

A more meaningful operation:

~~~typescript
const intent = order.requestCancellation();
~~~

The operation expresses a **business action** and can guard conditions before changing state. It limits how many places can assemble conditions themselves.

### 12.1. Getters returning mutable references also leak write access

~~~typescript
class CustomerProfileBefore {
  private readonly preferences = {
    locale: "vi-VN",
    notifications: { email: true }
  };

  getPreferences() {
    return this.preferences;
  }
}

const profile = new CustomerProfileBefore();
profile.getPreferences().notifications.email = false;
// Internal state was mutated through the getter.
~~~

Even though `preferences` is private, the caller received a reference to a mutable child object. Another approach:

~~~typescript
type PreferenceSnapshot = Readonly<{
  locale: string;
  emailEnabled: boolean;
}>;

class CustomerProfile {
  private locale = "vi-VN";
  private emailEnabled = true;

  getPreferenceSnapshot(): PreferenceSnapshot {
    return {
      locale: this.locale,
      emailEnabled: this.emailEnabled
    };
  }

  changeEmailPreference(enabled: boolean): void {
    this.emailEnabled = enabled;
  }
}
~~~

Here the snapshot has only primitives, so no mutable child object is exposed. For complex objects, use immutable representations or appropriate defensive copying. `Readonly` in TypeScript is **primarily a compile-time check**, not runtime protection for an entire object graph.

### 12.2. Do not put every validation on every setter

For infrastructure data, mappers may need to assign fields during deserialization. Replacing every assignment with domain methods can make ORM/hydration awkward. Separate **data rehydration paths** from **business behavior execution paths**.

## 13. Move Method and Extract Class: Placing Behavior by Reason to Change

A method may suffer from "data envy" toward `Order` because it only reads many order fields to make a decision. **Move Method** is a candidate when:

- Behavior relies primarily on `Order`'s own state and invariants.
- `Order` has enough information to decide without calling databases/gateways itself.
- Moving the method onto the entity reduces places that could bypass rules.
- The behavior shares the same reason to change as the order lifecycle.

However, if a method needs data from many components—such as actor permissions, refund policies, payment gateway types, and current carrier status—do not stuff everything into `Order`.

### 13.1. When to use a separate domain policy

A `CancellationPolicy` or `assessCancellation` function fits when:

- Rules are shared across both preview and command.
- Minimal conceptual inputs need to be modeled.
- You want to test conditions independently of persistence.
- Policy variants exist by product/country/version.

In write paths, commands must still re-evaluate against consistent state. Sharing a rule does not permit using an **old preview result** as proof at commit time.

### 13.2. When to Extract Class

If `Order` simultaneously holds shipping calculations, loyalty points, PDF invoice rendering, payment gateways, email notifications, and cancellation state, moving every intrusive method onto the entity can turn it into a **Large Class**. Partition carefully:

| Responsibility | Potentially appropriate home |
| --- | --- |
| Cancellation-request state transition | Order domain/aggregate |
| Refund eligibility under complex contracts | RefundPolicy/domain service |
| Mapping carrier states | CarrierAdapter |
| Fetching latest delivery status | Application use case/fulfillment port |
| Executing refund via API | Payment gateway adapter |
| Saving order and outbox | Transactional repository/workflow |
| Displaying cancel button | Read model/presenter based on assessment |
| Cancellation notification email | Notification handler |

Separating responsibilities does not mean splitting into microservices. Many components can coexist inside a single module with clear interfaces.

## 14. Limits of Tell, Don't Ask

The **Tell, Don't Ask** principle generally advises: instead of pulling out lots of state and deciding on behalf of another object, ask the object to perform a meaningful behavior.

Compare:

~~~typescript
if (order.statusSnapshot === "PLACED") {
  // Caller wants to mutate status itself.
}
~~~

with:

~~~typescript
order.requestCancellation();
~~~

The second case can be better **if Order truly owns the state transition**.

Yet it should not be taken to mean **"never ask for data"**:

- UI needs to read state for display.
- Analytics needs read models with clear schemas.
- Integration partners need versioned DTOs/events.
- Pure functions in data-oriented programming can accept immutable records and decide through a centralized policy.

**An immutable data + pure functions model is not Inappropriate Intimacy by itself.** The risk lies in multiple places being able to independently decide or mutate the same invariant without clear ownership.

## 15. What is a Valid Data Boundary?

| Object kind | Is field access usually reasonable? | What needs protecting |
| --- | --- | --- |
| **DTO / API request-response** | Yes, because its purpose is data transfer | Schema, versioning, validation |
| **Persistence row / ORM record** | Yes, inside repositories/mappers | Do not leak infrastructure schema into domain |
| **Event payload** | Yes, inside event consumers | Event version, semantics, backward compatibility |
| **CQRS read model** | Yes, in queries/presenters | Do not turn read models into domain write paths |
| **Immutable value object** | Possibly, if public fields are the contract | Invariants and value semantics |
| **Domain entity / aggregate** | Be careful with mutable state | State-transition rules, identity, consistency |
| **External adapter response** | Yes, inside adapter mapping | Do not let partner schemas spread to every service |
| **Composition root** | Can know many dependencies to wire them | Do not let domain access a service locator everywhere |

### 15.1. DTOs do not need domain behavior

~~~typescript
type CancelOrderResponseDto = Readonly<{
  orderId: string;
  cancellationState: "REQUESTED" | "REJECTED";
  reason: string | null;
}>;
~~~

Such a DTO can contain only fields and still have a clear responsibility. Do not add `executeRefund` to a response DTO just to dodge a "Data Class" label.

### 15.2. Risk of returning persistence entities directly from APIs

If a controller directly serializes `LegacyOrder`, clients can see `capture.transactionId`, `amountVnd`, `trackingCode`, and future fields never intended to be public. Refactoring the persistence schema can become a breaking change or even expose unintended data.

Using intentional DTOs/mappings exposes only the data and permissions the client actually needs. That does not replace authorization or sensitive-data protection; it simply makes the **contract surface clearer**.

## 16. Limiting Coupling When Integrating External Systems

Do not let domain services reach deep into payment gateway responses:

~~~typescript
function wasCaptured(rawGatewayResponse: any): boolean {
  return rawGatewayResponse.payment.details.capture.result.code === "OK";
}
~~~

The `any` and nested schema illustrate a fragile dependency. When the partner renames fields or status codes, multiple services may need edits.

Adapters should translate into clear domain concepts:

~~~typescript
type CaptureResult = Readonly<
  | { state: "CAPTURED"; transactionId: string; amountVnd: number }
  | { state: "DECLINED"; reason: string }
>;

function mapCaptureResult(raw: unknown): CaptureResult {
  // Adapter example: validate used fields.
  // Actual schema must match each provider's contract.
  if (
    typeof raw !== "object" ||
    raw === null ||
    !("resultCode" in raw)
  ) {
    throw new Error("Invalid gateway response");
  }

  const code = raw.resultCode;
  if (code === "DECLINED") {
    return {
      state: "DECLINED",
      reason: "Provider declined payment"
    };
  }

  if (code !== "OK") {
    throw new Error("Unknown capture result");
  }

  if (
    !("transactionId" in raw) ||
    typeof raw.transactionId !== "string" ||
    raw.transactionId.length === 0 ||
    !("amountVnd" in raw) ||
    typeof raw.amountVnd !== "number" ||
    !Number.isSafeInteger(raw.amountVnd) ||
    raw.amountVnd < 0
  ) {
    throw new Error("Invalid captured payment data");
  }

  return {
    state: "CAPTURED",
    transactionId: raw.transactionId,
    amountVnd: raw.amountVnd
  };
}
~~~

The illustrative mapper translates two known status codes into a business-meaningful **CaptureResult**, rejecting incomplete responses instead of guessing `transactionId` or `amountVnd`. In real products, you still need to verify provider contracts, undetermined states, valid monetary values, signatures, and contract tests across API versions.

An adapter may need deep knowledge of provider structure because **it is responsible for translating the provider's schema**. Inappropriate Intimacy arises when every use case knows those structures directly instead of going through the adapter.

## 17. Protecting Contracts When Refactoring Across Modules

Internal refactoring does not give license to silently change:

- Committed JSON APIs or field names.
- Event schemas and versions currently read by other consumers.
- Dependency injection tokens, plugin registries, or dynamic imports.
- Database columns/schemas containing historical data.
- Exceptions/error codes that clients depend on.
- Ordering of side effects tied to transaction states.

For instance, if `LegacyOrderRepository` is currently used across multiple modules, you can migrate gradually:

1. Introduce `CancellationFactsReader`/domain policy with a narrow contract.
2. Migrate one tested caller to the new assessment.
3. Keep the old API via an adapter while valid consumers remain.
4. Migrate remaining callers.
5. Switch write paths to the domain command after verifying transactions.
6. Remove old types/fields only after verifying data, consumers, and compatibility commitments.

Do not keep wrappers forever without reason; yet do not delete public APIs solely because the new layer exists.

## 18. Historical Data and Versioning of Internal State

Suppose legacy records store:

~~~json
{
  "id": "order-old",
  "status": "PLACED",
  "payment": {
    "capture": {
      "state": "CAPTURED",
      "transactionId": "txn-old",
      "amountVnd": 250000
    }
  },
  "fulfillment": {
    "shipment": {
      "state": "NOT_DISPATCHED",
      "trackingCode": null
    }
  }
}
~~~

After changing the model, the system might store `dispatch.handedOverAtEpochMs` instead of `shipment.state`. You cannot simply delete the reader for the old format if archives, replays, refunds, audits, or historical data import jobs still exist.

### 18.1. Separating recorded data from current policy

- **Schema version**: in which format was the record stored?
- **Policy version**: under which rules was the order created or decided?
- **Write-time snapshot**: were totals, shipping state, and finalized fees persisted?
- **Migration rule**: when reading old records, how does the mapper translate meaning without fabricating data?

For example, a record with `trackingCode = null` does not prove the order **has not been handed over** if the old model had other states. Do not infer business state from a field's absence without verification.

### 18.2. DTOs, mappers, and versioning help reduce intimacy

The domain can use `ShipmentStatus` with business-meaningful names, while adapters receive `shipment_state` or `handed_over_at` from different schemas. Outside the domain, mappers know the details; inside the domain, policies operate on normalized concepts.

The goal is not "nobody may know the schema", but rather **each detail is known at the boundary with the proper responsibility**.

## 19. Testing Policy: Confirming a Single Decision Source

For `assessCancellation` above, Jest can test the core matrix:

~~~typescript
describe("assessCancellation", () => {
  const base: CancellationFacts = {
    orderStatus: "PLACED",
    shipmentState: "NOT_DISPATCHED",
    paymentState: "UNPAID"
  };

  it("allows cancellation before dispatch without refund", () => {
    expect(assessCancellation(base)).toEqual({
      allowed: true,
      requiresRefund: false
    });
  });

  it("requires refund when captured", () => {
    expect(assessCancellation({
      ...base,
      paymentState: "CAPTURED"
    })).toEqual({
      allowed: true,
      requiresRefund: true
    });
  });

  it("rejects a dispatched order", () => {
    expect(assessCancellation({
      ...base,
      shipmentState: "DISPATCHED"
    })).toEqual({
      allowed: false,
      reason: "ALREADY_DISPATCHED"
    });
  });

  it("rejects an already-refunded order", () => {
    expect(assessCancellation({
      ...base,
      paymentState: "REFUNDED"
    })).toEqual({
      allowed: false,
      reason: "ALREADY_REFUNDED"
    });
  });

  it("rejects an already-cancelled order", () => {
    expect(assessCancellation({
      ...base,
      orderStatus: "CANCELLED"
    })).toEqual({
      allowed: false,
      reason: "ORDER_NOT_PLACED"
    });
  });
});
~~~

The tests do not have to build `order.fulfillment.shipment.trackingCode` or mock a payment gateway. That signals **the policy contract is narrow enough for its job**. It does not prove the entire cancellation workflow is safe on its own.

### 19.1. Testing transitions on the domain object

~~~typescript
describe("Order.requestCancellation", () => {
  it("transitions to requested and returns refund intent", () => {
    const order = new Order(
      "o-1",
      "PLACED",
      "NOT_DISPATCHED",
      "CAPTURED"
    );

    const intent = order.requestCancellation();

    expect(intent).toEqual({
      orderId: "o-1",
      requiresRefund: true
    });
    expect(order.statusSnapshot).toBe("CANCEL_REQUESTED");
  });

  it("does not mutate an ineligible order", () => {
    const order = new Order(
      "o-2",
      "PLACED",
      "DISPATCHED",
      "UNPAID"
    );

    expect(() => order.requestCancellation())
      .toThrow("ALREADY_DISPATCHED");

    expect(order.statusSnapshot).toBe("PLACED");
  });

  it("does not accept a second request on the same object", () => {
    const order = new Order(
      "o-3",
      "PLACED",
      "NOT_DISPATCHED",
      "UNPAID"
    );

    order.requestCancellation();
    expect(() => order.requestCancellation())
      .toThrow("ORDER_NOT_PLACED");
  });
});
~~~

These tests protect state **within a single instance**. They do not test two processes simultaneously loading `PLACED` and saving. To guard against concurrent updates, test repositories/transactions with corresponding versioning/locking.

### 19.2. Do not lock tests onto private fields

Instead of asserting that the entity stored `_status` at an internal property or mocking every getter, assert on observable behavior such as `statusSnapshot`, assessment results, and intents. Tests tightly coupled to structure break even when behavior is unchanged—the exact problem this lesson aims to reduce.

## 20. Integration Tests: Things Single Methods Do Not Guarantee

Verification matrix for the write path:

| Scenario | Behavior to preserve / achieve | Test layer |
| --- | --- | --- |
| Order `PLACED`, not dispatched, unpaid | Record cancel request; create no refund intent | Domain + transaction |
| Order already captured | Record cancel request and refund intent exactly once | Transaction/outbox |
| Order already dispatched | Reject, record no changes | Transaction |
| Two cancel requests for same order | Do not create two requests or two refunds | Concurrency + idempotency |
| Shipment becomes dispatched just before commit | Do not cancel based on stale assessment | Concurrency/integration |
| Refund gateway times out after commit | Can safely retry via idempotency | Failure integration |
| Outbox publish fails | Status and intent remain recoverable/retryable | Reliability integration |
| Unauthorized to cancel | Do not leak sensitive state or allow writes | Auth/API |
| Legacy order version data | Mapper reads accurately without inventing state | Migration/contract |
| Old API clients still active | Contract preserved or versioned with a plan | Consumer contract |

**Green policy unit tests do not replace transaction and consumer tests.** Encapsulating internal details makes the system easier to understand, but cross-system consistency remains a separate concern.

## 21. Metrics and Signals: Use to Discover, Not to Condemn

| Signal | What it may suggest | Limitations |
| --- | --- | --- |
| Count of `a.b.c.d` access chains | Consumers know many object layers | Fluent APIs/DTOs may be intentional |
| Services writing to another entity's fields | Invariants may be bypassed | ORMs/mappers may have valid write access |
| Duplicate copies of business conditions | Rules are scattered | Syntactically similar conditions may differ semantically |
| Fan-out of a service | Service knows many dependencies | Orchestrators may legitimately need multiple ports |
| Change coupling | One field change ripples across modules | Changing a public contract can legitimately touch many places |
| Churn in domain structure | Internals change often, callers struggle to stabilize | Churn alone does not prove a smell |
| Fixtures building deep graphs | Tests depend on internal structure | Integration tests may genuinely need real data |
| UI/backend disagreement bugs | Conditions interpreted in multiple places | Could also be caused by stale reads |
| Direct setters on sensitive state | Broad write permissions | Validated setters or mapping paths can be valid |
| Blast radius of schema changes | Are boundaries isolated? | Real migrations/contracts still require updates |

There is no universal threshold like "over three dots violates the Law of Demeter". Mapper code may have deep accesses **because it translates external schemas**; a short statement `order.status = "PAID"` can bypass critical invariants.

### 21.1. Diagnostic sheet template

| Field | Example |
| --- | --- |
| Use case | Cancel order before handover |
| Suspect access path | `order.fulfillment.shipment.state` |
| Consumers reading/writing | Cancellation service and support presenter |
| Scattered knowledge | Cancellation conditions across order, shipment, payment |
| Symptom/bug | UI allows cancel but backend rejects |
| Impact of model change | Multiple callers must edit the same structure |
| Candidate refactoring | Assessment policy + `requestCancellation` operation |
| Must preserve | Assessment results, errors, API contracts, historical states |
| Remaining risks | Race with handover, refund retries, authorization |
| Verification tests | Policy matrix, domain transitions, command transactions |
| Interim decision | Migrate one flow under tests, keep legacy adapter while needed |

## 22. Incremental Refactoring Workflow

### Step 1 — Identify where decisions are being made

Pick a concrete ticket or bug. For example: "UI and backend must enforce the same cancellation eligibility policy." Do not start by banning `public` across the entire repository.

### Step 2 — List callers and level of internal knowledge

Find where `payment.capture` and `fulfillment.shipment` are read, and where `order.status` is assigned. Inspect static accesses, ORM mappings, serializers, plugins, jobs, or external consumers as relevant. Separate callers that **need to display** from callers that **make decisions/write state**.

### Step 3 — Document current behavior and invariants

Tabulate cases: order status, shipment, payment, allowed result, and refund intent. Record errors and side effects; add characterization tests if behavior is undocumented. If bugs are found, separate bug fixes from behavior-preserving refactorings.

### Step 4 — Choose reasonable owners

- Order state transitions → domain entity/aggregate.
- Cancellation eligibility from business facts → domain policy/transition function.
- Carrier status → adapter/fulfillment boundary.
- Payment/refund calls → payment adapter and workflow.
- Display → DTO/read model derived from assessment.

Move only the behaviors that truly belong to the chosen responsibility.

### Step 5 — Introduce a narrow contract

Create `CancellationFacts`, `CancellationAssessment`, or a named operation. Do not pass an entire `EverythingContext` into the policy and continue reaching deeply inside it. If another piece of data is truly needed, make the reason explicit.

### Step 6 — Migrate one tested consumer

Have the support presenter use the assessment instead of assembling conditions itself. Verify the UI uses the assessment purely as advisory status; commands still re-validate inside a transaction.

### Step 7 — Close direct write paths

Once the cancellation use case uses the proper operation/command, restrict direct setters/assignments in the domain. Ensure mappers and legacy data still have a valid rehydration path without silently rejecting historical records.

### Step 8 — Lock down transactions and idempotency per obligations

Check duplicate requests, duplicate refunds, shipment status changes, outbox, and actor permissions. Do not assume that because an entity has private fields, a distributed system is consistent.

### Step 9 — Re-read the diff and change impact

Does a change in the shipment model still force UI edits? Does a policy change unintentionally affect the payment adapter? Do tests protect behavior rather than private fields? **Judge quality by responsibility ownership and blast radius**, not by how many getters were deleted.

## 23. Common Mistakes

### Mistake 1 — Banning every multi-dot chain

DTOs, JSON, fluent APIs, and adapters may need nested access. Judge by contract meaning and decision authority, not syntax alone.

### Mistake 2 — Replacing fields with getters/setters without changing control

`order.getPayment().getCapture().setState(...)` still lets callers decide on behalf of the internal model. Encapsulation only matters when it protects invariants and reduces dependencies.

### Mistake 3 — Moving all logic into a God Object

Putting pricing, shipping, payment gateways, emails, and reports into `Order` in the name of "Tell, Don't Ask" can turn it into a Large Class. Assign responsibilities by reason to change.

### Mistake 4 — Hiding dependencies in a Service Locator or AppContext

A `CancellationPolicy` calling `AppContext.getPayment()`, `getShipping()`, and `getDb()` still knows too much, just with different syntax. Use narrow inputs and ports.

### Mistake 5 — Returning mutable nested objects and thinking it is encapsulated

Getters can return references letting callers mutate data. Consider snapshots, immutable values, or validated state-changing operations.

### Mistake 6 — Checking only in the UI and trusting it at write time

Assessments can go stale as shipment/payment changes. Commands must re-verify against consistent state with concurrency controls.

### Mistake 7 — Moving rules while changing side-effect ordering

Saving `CANCEL_REQUESTED`, calling refund, and emitting events in different orders produce different failure states. Refactoring does not authorize changing workflows; treat workflow changes with dedicated tests/design.

### Mistake 8 — Ignoring consumers of legacy fields

Clients/APIs, events, reports, and historical data may rely on fields. Use versioned DTOs/mappers and migrations when changing committed schemas.

### Mistake 9 — Creating a forwarding facade for every getter

If every accessor simply calls another deep accessor without protecting a contract, you may create a confusing **Middle Man**. Choose a projection or genuinely semantic method.

### Mistake 10 — Merging two policies that look coincidentally alike

New-order cancellation policies and historical-order refund policies may have different versions/contracts. Do not merge merely because both inspect `payment.state`; understand business semantics.

### Mistake 11 — Treating `private` as proof of safety

`private` restricts access in TypeScript, yet stale snapshots, transactions, user permissions, and writes through other paths can still cause bugs. Test at real boundaries.

### Mistake 12 — Refactoring based solely on how many files changed together

Multiple bounded contexts may legitimately change together when adding a new business process. Separate changes caused by a **new contract** from changes caused by **callers knowing unnecessary internal details**.

### Mistake 13 — Turning the domain model into a mirror of a partner schema

If the domain uses field names like `gateway.details.capture.result.code`, every provider API update can ripple across the entire system. Adapters should map to clear domain concepts.

### Mistake 14 — Testing only return values while forgetting write permissions and side effects

A test for `canCancel === true` does not prove the cancel command will not refund twice or cancel an already-delivered order. Test transitions and integration/failure modes.

## 24. Hands-On Exercises

### Exercise A — Is a getter chain still inappropriate intimacy?

~~~typescript
const refunded = order.getPayment()
  .getCapture()
  .getRefund()
  .isComplete();
~~~

**Question:** Can you conclude a smell merely from three getters?

**Hint:** No. Identify what the consumer is doing. If it is only rendering a DTO/read model, it may be a defined API. If it uses the result to independently decide refunds or cancellation, inspect which policy/operation owns the rule and whether internal structure should be hidden.

### Exercise B — Support UI missing a condition

The UI shows the cancel button when order is `PLACED` and shipment is not dispatched, yet the backend also rejects when payment is already refunded.

**Question:** What is the issue and how to handle it?

**Hint:** The same policy has two diverging decision sources. Use a shared assessment policy taking minimal inputs; the backend must still re-evaluate at commit time without trusting the UI.

### Exercise C — Getter returning a mutable child object

`order.getShipment()` returns the raw object, and a caller assigns `shipment.state = "NOT_DISPATCHED"`.

**Question:** What is the risk and what should be done?

**Hint:** The getter leaks write access even if the underlying field is private. Return a snapshot or expose validated operations; check who truly owns shipment transitions.

### Exercise D — DTO with many fields

A controller receives JSON `order.customer.address.city` and passes it to a response mapper.

**Question:** Is this a smell?

**Hint:** Not automatically. DTOs and mappers may be designed to read schemas. Check that fields match the contract, validation/authorization are present, and external schemas do not leak into the domain.

### Exercise E — Shipment schema change breaks multiple files

The fulfillment team changes `shipment.state` to `dispatch.handedOverAt`, forcing edits in cancellation, reporting, notification, support UI, and refund worker.

**Question:** Where should we investigate?

**Hint:** Investigate which places depend on unnecessary details. The domain can use normalized statuses; mappers/adapters contain schema transformations, and read models protect consumer contracts.

### Exercise F — Move Method or domain policy?

A cancellation-assessment function needs order status, shipment status, payment status, plus actor permissions from an IAM system.

**Question:** Where should each part live?

**Hint:** Keep order lifecycle invariants in the entity/policy; actor permissions belong at the authorization boundary. Do not move the entire function into `Order` and make the entity call IAM.

### Exercise G — Policy evaluates accurately, yet two cancel requests arrive simultaneously

Two processes both read order `PLACED` and call `requestCancellation` on two separate objects.

**Question:** Why does encapsulation not prevent the issue?

**Hint:** Entities protect single in-memory objects, not concurrent writes across processes. You need versioning/locks/unique constraints/idempotency and transactional integration tests.

### Exercise H — Facade only forwards

The team creates `OrderFacade.getPaymentState()` and `getShipmentState()` to replace field chains, yet every caller still assembles the rules itself.

**Question:** Has coupling been resolved?

**Hint:** Decision responsibility has not been centralized. Inappropriate Intimacy may still exist through a Middle Man. Expose meaningful operations/assessments aligned with the use case.

### Exercise I — Historical event payload

A consumer must read v1 events having `payment.capture.state` and v2 events having `payment.status`.

**Question:** How should this be handled cleanly?

**Hint:** Use event-version adapters/mappers targeting a shared domain contract; do not remove the v1 parser if events are still replayed. An adapter reading deep fields is a legitimate responsibility.

### Exercise J — Mutable value inside a getter

`getPreferences()` returns an object with mutable `notifications.email`. Callers edit it directly.

**Question:** How to close the leak?

**Hint:** There is an alias leaking write permissions. Use a snapshot with primitives/appropriate defensive copying and an operation like `changeEmailPreference` or a policy-enforced transition method.

### Exercise K — Using a dot-counting metric

An analyzer flags 120 expressions with more than three dots; the team plans to create getters for all of them.

**Question:** Is this plan sound?

**Hint:** Metrics only identify candidates. Separate DTOs/mappers/fluent APIs from domain logic; prioritize areas with bugs, change coupling, state mutation, or duplicated rules. Do not refactor everything just to lower a metric.

### Exercise L — Domain entity knows the payment gateway

`Order.cancel()` directly calls a partner REST API, writes to the database, and sends an email because the team wants "all cancellation logic inside Order".

**Question:** What problem does this create?

**Hint:** Risk of a God Object and misplaced transaction/I/O boundaries. Let entities/policies guard decisions and state transitions; use cases/adapters orchestrate side effects with retries/idempotency.

## 25. Diagnostic and Refactoring Checklist

- [ ] I can describe the **actual responsibilities** of both coupled components.
- [ ] I know whether field access is for **reading a DTO**, **mapping schemas**, **making a domain decision**, or **mutating state**.
- [ ] I do not diagnose Inappropriate Intimacy solely from dot counts or getter counts.
- [ ] I have located places reading `object.child.field` and **places reassembling the same rule**.
- [ ] I checked direct field assignments, nested mutable references, and unguarded setters.
- [ ] I know which schemas/logic should evolve independently without callers knowing.
- [ ] I distinguished Feature Envy, Message Chains, Data Class, and Duplicate Code in context.
- [ ] I have characterization tests for current behavior, including error paths and historical states.
- [ ] I picked the right owner: domain entity, domain policy, read model, adapter, or application use case.
- [ ] I weighed Move Method, Encapsulate Field, Hide Delegate, or Extract Class according to responsibility.
- [ ] I did not replace fields with ceremonial getters/setters while leaving callers making decisions.
- [ ] I did not stuff all entity-related logic into a God Object.
- [ ] Public APIs and event schemas are protected by mappers/versioning/contract tests as needed.
- [ ] I ensured read assessments do not replace validation at command write time.
- [ ] I considered transactions, concurrency, idempotency, and side effects outside the domain model.
- [ ] I checked external clients, jobs, plugins, and consumers if the interface is published.
- [ ] I separated behavior-preserving refactorings from bug fixes or business policy changes.
- [ ] After changes, each consumer knows **fewer internal details**, not merely fewer dots.
- [ ] Outcomes are evaluated by correctness, change scope, testability, and reasons to change.

## 26. Summary

**Inappropriate Intimacy is an issue of knowledge boundaries and mutation authority**, not a contest to eliminate dots. A consumer reading a public DTO can access fields quite legitimately; a service mutating `order.status` directly or assembling conditions from `order.payment.capture.state` and `order.fulfillment.shipment.state` may be encroaching on another object's responsibility.

An evidence-based solution is to **identify who owns invariants, centralize decisions in operations/policies with clear contracts, expose only the minimum required information, and protect relevant transactions/consumers with tests**. Avoid shuffling responsibilities randomly into a God Object or pointless facades. The ultimate goal is that when one component changes its internal structure, components not responsible for that change **do not have to change solely because they knew too much**.
