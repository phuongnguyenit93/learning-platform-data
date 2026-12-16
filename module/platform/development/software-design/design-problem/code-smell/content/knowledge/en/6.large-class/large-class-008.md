# Verifying Lifecycle, Invariants, and State Ownership After Changes

A large class might hold order info while also managing payments, shipping, confirmation status, and sending notifications. When diagnosing **Large Class**, teams often think of **Extract Class**: moving related data and methods into a new class. However, moving members can inadvertently open up illegal state-update paths. For instance, previously only a method on the order class could mark an order as shipped; after splitting, external code might call a shipping-status update method directly even when the order has not yet been paid.

Therefore, the question does not stop at "is the class smaller now?" You must verify the object's **lifecycle**, the **invariants** that must always hold true, and **state ownership** after structural changes. That is the core focus of this lesson in the **Large Class** chapter of the Code Smell course. The approach is to form hypotheses from signals such as Large Class, Long Method, Duplicate Code, Feature Envy, or Shotgun Surgery; verify against context, tests, and change data before refactoring, rather than splitting classes mechanically by line count.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **lifecycle**, **invariant**, **state ownership**, and **physical storage location** of data.
2. Recognize the risk of splitting a Large Class in ways that expose mutable state, create multiple sources of truth, or cut across rules requiring atomic enforcement.
3. Design a meaningful state-transition control boundary—for example, **Order** coordinating with **PaymentState** without letting external code mutate states arbitrarily.
4. Write tests verifying valid state transitions, rejected transitions, cross-object invariants, and data rehydrated from storage.
5. Account for consistency, transactions, concurrent updates, asynchronous events, and backward-compatibility strategies after refactoring.
6. Evaluate effectiveness via responsibility cohesion, edit-impact scope, readability, and operational evidence, not merely class line counts.

## 2. Three Concepts That Must Stay Clear

### 2.1. Lifecycle: Which States Can an Object Pass Through?

A **lifecycle** is the set of states of an object or process and the **valid transitions** between them. For example, an order in a simple model has three phases:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: confirm()
    Confirmed --> Shipped: ship() when payment captured
~~~

In the diagram, **Draft** means draft, **Confirmed** means confirmed, and **Shipped** means handed over to the carrier. The example intentionally omits order cancellation, returns, or refunds; in a real system, those branches require their own rules and tests. Lifecycle is not merely an enum: **which transitions are permitted, what preconditions are required, and what side effects occur** are also part of the contract.

### 2.2. Invariant: What Must Always Be True in Valid States?

An **invariant** is an assertion that must hold true across every valid state the system permits to be observed or persisted, for example:

- **If an order is shipped, payment must be in the captured state.**
- **If payment is captured, the captured amount must equal the payable total** under the example's policy.
- **If an order is in draft status, it cannot yet have an authorized or captured payment.**
- **A tracking number exists only when the order is shipped**; a shipped order must have a non-empty tracking number.
- **Payment cannot be captured twice** through the same transition in the simple model.

Conditions must be grounded in actual business rules. Some businesses support shipping first and collecting cash on delivery (**COD**); in that case, the invariant "shipping requires prior payment capture" would not apply. Context must be verified before encoding invariants.

### 2.3. State Ownership: Who Decides When Changes Happen?

A data field may reside in a database table, appear on a dashboard, and be sent in an event. That does not mean every place has authority to **decide** to update it.

The **state owner** is the component responsible for checking conditions and executing valid transitions. The **persister** handles writing/reading data per contract. An **observer** reads a copy or projection for display and reporting.

| Responsibility kind | Example | Expected authority |
| --- | --- | --- |
| Owns state-transition rules | **Order** decides when an order can be marked shipped | Checks invariants then mutates state |
| Owns part of an internal model | **PaymentState** manages internal payment lifecycle | Provides valid transitions to the overall owning component |
| Saves and reloads | **OrderRepository** | Writes/reads state snapshots per contract without inventing policies |
| External integration | **PaymentGatewayAdapter** | Calls payment gateway, passes trustworthy results to application flow |
| Reads for display | Reports, screens, caches, or search indexes | Reads state; not implicitly the decision source |

**Ownership** does not equate to physical storage location. One table may hold fields of multiple objects, or one object may be stored across multiple tables. The critical boundary is **who has authority to mutate under rules**, and what must be verified when a change is accepted.

## 3. Why Does Large Class Obscure These Boundaries?

A class can be large for many reasons: a complex business entity, a long algorithm, many methods jointly guarding one invariant, or too many responsibilities lumped together. **Large Class is a code smell**, not definitive proof that a class is wrong. Check:

1. Do groups of data and methods share **the same reason to change**?
2. Are there multiple state groups with **separate lifecycles**?
3. Which invariants must be checked **across state groups**?
4. Are any fields being mutated from many places via public setters or direct SQL updates?
5. When one policy changes, how many methods and modules must the team edit?

### 3.1. Example of a Class Holding Multiple States

~~~ts
type OrderPhase = "draft" | "confirmed" | "shipped";
type PaymentPhase = "unpaid" | "authorized" | "captured";

class OrderRecord {
  status: OrderPhase = "draft";
  paymentStatus: PaymentPhase = "unpaid";
  capturedCents = 0;
  trackingNumber?: string;

  constructor(
    readonly id: string,
    readonly totalCents: number
  ) {}

  confirm(): void {
    if (this.status !== "draft") throw new Error("NOT_DRAFT");
    this.status = "confirmed";
  }

  capturePayment(): void {
    // Illustrative only; lacks precondition requiring prior authorization.
    this.paymentStatus = "captured";
    this.capturedCents = this.totalCents;
  }

  markShipped(trackingNumber: string): void {
    if (this.paymentStatus !== "captured") {
      throw new Error("PAYMENT_NOT_CAPTURED");
    }
    this.trackingNumber = trackingNumber;
    this.status = "shipped";
  }
}
~~~

In this example all state fields are public. Callers can write directly:

~~~ts
const order = new OrderRecord("ORDER-1", 10_000);
order.status = "shipped"; // Bypasses payment check.
order.capturedCents = 0;  // May contradict paymentStatus.
~~~

This model is intentionally **unsafe** to illustrate the problem, not production-ready code. Having reasonably named methods is insufficient when callers can mutate fields directly without going through rules. As the class grows with refunds, vouchers, invoices, inventory, and email, editors must understand many responsibility groups, raising change cost.

However, **merely splitting classes does not guarantee improvement**. Moving fields into multiple classes and allowing all of them to update state independently can make invariants even harder to control.

## 4. Splitting Wrongly: Dividing Data While Severing Ownership

Suppose a refactoring changes shape from one large class into three small classes:

~~~ts
class PaymentInfo {
  phase: PaymentPhase = "unpaid";
  capturedCents = 0;
}

class ShipmentInfo {
  trackingNumber?: string;
}

class SplitOrder {
  phase: OrderPhase = "draft";
  readonly payment = new PaymentInfo();
  readonly shipment = new ShipmentInfo();
}

const split = new SplitOrder();
split.phase = "shipped";
split.shipment.trackingNumber = "TRACK-1";
// Order is shipped while payment.phase is still "unpaid".
~~~

The field count in **SplitOrder** dropped, yet **no one enforces invariants across the parts**. The **readonly** keyword on **payment** only prevents reassigning the reference in TypeScript; it **does not make PaymentInfo's properties immutable**. Callers can still modify **split.payment.phase** whenever they wish.

Such fragmentation can cause several problems:

| Signal after splitting | Potential consequence |
| --- | --- |
| Child objects have public setters | Callers bypass checks of the enclosing object |
| Each part has its own mutation API unaware of related conditions | One part is valid in isolation while the whole order is invalid |
| Two places both store **isPaid** or **paymentStatus** | Duplicated sources of truth that can drift apart |
| Data split into multiple tables without a transaction plan | Half of a state transition can be committed successfully |
| Repository or adapter sets state directly from HTTP responses | Business logic placed in the integration layer |
| Old method deleted while callers switch to mutating child objects directly | Blast radius widens; policy changes require updating many places |

This is why you must verify **lifecycle and state ownership after Extract Class**, not just inspect class diagrams or reduced line counts.

## 5. Choosing Responsibility Boundaries: Who Orchestrates, Who Holds Rules?

In the example model, payment has its own lifecycle **unpaid → authorized → captured**. A **PaymentState** object can encapsulate the rules of that lifecycle. Yet one invariant crosses the payment boundary: **an order cannot be shipped if payment has not been captured**. Thus, the **Order** component must still decide shipping-status transitions.

The illustrative choice keeps **Order as the consistency control point (aggregate root)**, with **PaymentState** as an internal component unavailable to callers for arbitrary edits via public references. This split does not automatically fit every system: if payments have an independent lifecycle, asynchronous processing, and high scale, **Payment** may need to become its own aggregate with cross-aggregate consistency policies and compensation mechanisms.

### 5.1. Permitted Lifecycle in the Example

~~~mermaid
flowchart LR
    A["Order: draft"] -->|"confirm"| B["Order: confirmed"]
    B -->|"authorize payment"| C["Payment: authorized"]
    C -->|"capture full amount"| D["Payment: captured"]
    D -->|"ship with tracking number"| E["Order: shipped"]
~~~

The **Order** and **Payment** states are two state dimensions of the same model, not a single linear enum. The diagram highlights the mandatory condition: **an order must be confirmed, authorized, and fully captured before shipping**. The example does not yet handle cancellations or refunds; any such extension requires adding valid transitions and tests.

### 5.2. Reference Implementation: Internal State Encapsulated

The TypeScript snippet below is a pure domain example calling neither a database nor a payment gateway. External operations must be orchestrated and verified separately by the application.

~~~ts
type OrderPhase = "draft" | "confirmed" | "shipped";
type PaymentPhase = "unpaid" | "authorized" | "captured";

type OrderSnapshot = Readonly<{
  id: string;
  totalCents: number;
  status: OrderPhase;
  paymentStatus: PaymentPhase;
  capturedCents: number;
  trackingNumber?: string;
}>;

class PaymentState {
  private constructor(
    private readonly phase: PaymentPhase,
    private readonly captured: number
  ) {}

  static unpaid(): PaymentState {
    return new PaymentState("unpaid", 0);
  }

  static restore(
    phase: PaymentPhase,
    capturedCents: number,
    totalCents: number
  ): PaymentState {
    if (!["unpaid", "authorized", "captured"].includes(phase)) {
      throw new Error("INVALID_PAYMENT_PHASE");
    }
    if (phase === "captured" && capturedCents !== totalCents) {
      throw new Error("CAPTURE_AMOUNT_MISMATCH");
    }
    if (phase !== "captured" && capturedCents !== 0) {
      throw new Error("UNCAPTURED_AMOUNT_MUST_BE_ZERO");
    }
    return new PaymentState(phase, capturedCents);
  }

  authorize(): PaymentState {
    if (this.phase !== "unpaid") {
      throw new Error("PAYMENT_NOT_UNPAID");
    }
    return new PaymentState("authorized", 0);
  }

  capture(amountCents: number, orderTotalCents: number): PaymentState {
    if (this.phase !== "authorized") {
      throw new Error("PAYMENT_NOT_AUTHORIZED");
    }
    if (amountCents !== orderTotalCents) {
      throw new Error("CAPTURE_AMOUNT_MISMATCH");
    }
    return new PaymentState("captured", amountCents);
  }

  get status(): PaymentPhase {
    return this.phase;
  }

  get capturedCents(): number {
    return this.captured;
  }
}

function assertSnapshotInvariant(s: OrderSnapshot): void {
  if (!["draft", "confirmed", "shipped"].includes(s.status)) {
    throw new Error("INVALID_ORDER_PHASE");
  }
  if (s.status === "draft" && s.paymentStatus !== "unpaid") {
    throw new Error("DRAFT_CANNOT_HAVE_PAYMENT");
  }
  if (s.status === "shipped") {
    if (s.paymentStatus !== "captured") {
      throw new Error("SHIPPED_REQUIRES_CAPTURED");
    }
    if (!s.trackingNumber?.trim()) {
      throw new Error("SHIPPED_REQUIRES_TRACKING");
    }
  } else if (s.trackingNumber !== undefined) {
    throw new Error("TRACKING_REQUIRES_SHIPPED");
  }
}

class Order {
  private phase: OrderPhase = "draft";
  private payment: PaymentState = PaymentState.unpaid();
  private trackingNumber?: string;

  constructor(
    readonly id: string,
    readonly totalCents: number
  ) {
    if (!id.trim()) throw new Error("INVALID_ORDER_ID");
    if (!Number.isSafeInteger(totalCents) || totalCents < 0) {
      throw new Error("INVALID_TOTAL");
    }
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("ORDER_NOT_DRAFT");
    this.phase = "confirmed";
  }

  authorizePayment(): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    this.payment = this.payment.authorize();
  }

  capturePayment(amountCents: number): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    this.payment = this.payment.capture(amountCents, this.totalCents);
  }

  ship(trackingNumber: string): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    if (this.payment.status !== "captured") {
      throw new Error("PAYMENT_NOT_CAPTURED");
    }
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.trackingNumber = trackingNumber;
    this.phase = "shipped";
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      totalCents: this.totalCents,
      status: this.phase,
      paymentStatus: this.payment.status,
      capturedCents: this.payment.capturedCents,
      trackingNumber: this.trackingNumber
    };
  }

  static restore(snapshot: OrderSnapshot): Order {
    // Inputs from persistence must be parsed and schema-validated first.
    assertSnapshotInvariant(snapshot);
    const order = new Order(snapshot.id, snapshot.totalCents);
    order.payment = PaymentState.restore(
      snapshot.paymentStatus,
      snapshot.capturedCents,
      snapshot.totalCents
    );
    order.phase = snapshot.status;
    order.trackingNumber = snapshot.trackingNumber;
    return order;
  }
}
~~~

Here, **PaymentState** returns a **new value** on transition, preventing external code from mutating internal state in arbitrary order. **Order** is responsible for invoking transitions at valid times and upholding order-related invariants. There are no public setters for **phase**, **payment**, or **trackingNumber**.

**Order.snapshot()** returns primitive values in a new object. Consumers can modify the snapshot object without mutating the managed Order object. TypeScript's **readonly** keyword is a type-check-time guard, not a runtime access control across all paths; for data from JSON, reflection, or untyped JavaScript, boundary validation is still needed.

**Order.restore()** does more than assign fields back. It checks order-snapshot invariants and PaymentState's internal invariants. When adding **cancellation**, **refund**, or **split payment** branches, extend the model, transitions, and corresponding tests; never merely add enum values while skipping validity checks.

### 5.3. Where Did Cohesion Improve After Splitting?

| Responsibility | Owner in illustrative design | Valid way to change |
| --- | --- | --- |
| Order payable amount | Pricing rules producing **totalCents** before Order creation | Update pricing policy and tests before creating orders |
| Draft/confirmed/shipped status | **Order** | **confirm()**, **ship()** with explicit guards |
| Authorized/captured status | **PaymentState**, orchestrated by **Order** | **authorizePayment()**, **capturePayment()** through Order |
| Rule "cannot ship before full capture" | **Order** | Checked before **ship()** |
| SQL details, record mapping | Repository/adapter | Write and load snapshots; must honor contract |
| Executing charge on payment gateway | Application service with payment adapter | Combine external transaction result with domain transition |

This organizes around **decision ownership**, not merely putting each field group into its own class. PaymentState retains its own logic, while Order continues to control cross-boundary rules.

## 6. Verifying Lifecycles After Structural Changes

State transitions must be examined across both **valid paths** and **prohibited paths**. In the example above:

| Initial state | Operation | Outcome to preserve |
| --- | --- | --- |
| Order draft, payment unpaid | **confirm()** | Order transitions to confirmed |
| Order draft | **authorizePayment()** | Rejected because order is not confirmed |
| Order confirmed, payment unpaid | **capturePayment(total)** | Rejected because not authorized yet |
| Order confirmed, payment unpaid | **authorizePayment()** | Payment transitions to authorized |
| Payment authorized | **capturePayment(amount ≠ total)** | Rejected; state unchanged |
| Payment authorized | **capturePayment(exact total)** | Payment transitions to captured, captured amount equals total |
| Order confirmed, payment not captured | **ship(tracking)** | Rejected |
| Order confirmed, payment captured | **ship(valid tracking)** | Order transitions to shipped |
| Order shipped | **ship() again** or **capturePayment() again** | Rejected in current model |
| Order shipped | **restore snapshot missing tracking** | Rejected when loading data |

Verification also covers **non-mutation**: a rejected operation must not leave half-updated state behind. If **capturePayment** detects a mismatched amount, payment must stay authorized and capturedCents must stay 0.

### 6.1. Unit Tests for Aggregate Behavior

The test snippet uses **node:assert/strict**, assuming **Order** and related types from the previous section are imported or placed in the same test module.

~~~ts
import assert from "node:assert/strict";

const order = new Order("ORDER-1", 10_000);

assert.throws(
  () => order.authorizePayment(),
  /ORDER_NOT_CONFIRMED/
);

order.confirm();
assert.throws(() => order.ship("TRACK-1"), /PAYMENT_NOT_CAPTURED/);
assert.throws(
  () => order.capturePayment(10_000),
  /PAYMENT_NOT_AUTHORIZED/
);

order.authorizePayment();
assert.throws(
  () => order.capturePayment(9_000),
  /CAPTURE_AMOUNT_MISMATCH/
);
assert.equal(order.snapshot().paymentStatus, "authorized");
assert.equal(order.snapshot().capturedCents, 0);

order.capturePayment(10_000);
order.ship("TRACK-1");
assert.deepEqual(order.snapshot(), {
  id: "ORDER-1",
  totalCents: 10_000,
  status: "shipped",
  paymentStatus: "captured",
  capturedCents: 10_000,
  trackingNumber: "TRACK-1"
});

assert.throws(
  () => order.capturePayment(10_000),
  /ORDER_NOT_CONFIRMED/
);
~~~

The test verifies outcomes of transitions through the **Order** interface. These are domain-level tests; they do not prove payment gateway or database integration is correct—those parts require separate verification.

### 6.2. Testing Invariants During Data Rehydration

Refactoring from a large class to nested objects often entails changes in serializers, ORMs, or database mappings. **Invalid data can bypass constructors** if adapters assign fields directly.

~~~ts
const shippedButUnpaid: OrderSnapshot = {
  id: "ORDER-2",
  totalCents: 10_000,
  status: "shipped",
  paymentStatus: "authorized",
  capturedCents: 0,
  trackingNumber: "TRACK-2"
};

assert.throws(
  () => Order.restore(shippedButUnpaid),
  /SHIPPED_REQUIRES_CAPTURED/
);

const paidWrongAmount: OrderSnapshot = {
  id: "ORDER-3",
  totalCents: 10_000,
  status: "confirmed",
  paymentStatus: "captured",
  capturedCents: 8_000
};

assert.throws(
  () => Order.restore(paidWrongAmount),
  /CAPTURE_AMOUNT_MISMATCH/
);
~~~

Distinguish **type/schema validation** from **business invariant validation**. JSON coming from storage might contain mistyped strings, unknown enum values, negative numbers, or missing fields. Before calling **Order.restore()**, the loading layer must parse, validate types, and check schema versions. Then the domain layer validates cross-field relationships.

### 6.3. Characterization Tests Before Refactoring

Before moving state, the legacy system might have undocumented behaviors—such as allowing re-confirmation of an order or authorizing payment before confirmation. **Characterization tests** capture current behavior to avoid silent changes.

However, if old behavior was actually a bug or violated agreed rules, do not treat it as something to preserve forever. Distinguish clearly:

- **Pure refactoring:** changes code structure and ownership while preserving accepted behavior.
- **Business change or bug fix:** alters permitted state transitions, requiring explicit decisions and new expected tests.

Mixing both in a single PR makes it hard for reviewers to tell whether failures come from the new structure or the new policy.

## 7. Verifying State Ownership Across the Entire System

Splitting a class is only part of the change. Locate every **state-write path**, including those bypassing domain methods:

1. Do HTTP endpoints or controllers assign status fields directly?
2. Does the repository update **status** with raw SQL from caller parameters?
3. Does the ORM instantiate objects and populate fields directly, bypassing validating factories?
4. Can background jobs or event handlers set status to **shipped** directly?
5. Does the payment service write **isPaid**, **capturedCents**, or **paymentStatus** independently?
6. Are caches/reporting projections mistakenly used as the source of truth for critical decisions?

### 7.1. Distinguishing Source of Truth from Read Projections

A dashboard may store a **paymentStatus** field for fast search; that may be a **projection**, not the payment decision source. If the projection lags, reports may temporarily show stale data. Shipping decisions should rely on a state source **authoritative under business rules**, not implicitly on a laggy replica when strong consistency is required.

If payment is managed by another service, the policy for **who owns captured status** must be defined at the service boundary: either Order receives a verified payment event and updates local state, or shipping must verify with the payment source. The choice depends on consistency requirements, latency, and resilience.

### 7.2. Do Not Let Adapters Make Domain Decisions

An anti-pattern is having an adapter do:

~~~ts
// Illustrates what to avoid; not the Order API from earlier sections.
await paymentGateway.capture(orderId, amountCents);
await database.execute(
  "UPDATE orders SET status = 'shipped' WHERE id = ?",
  [orderId]
);
~~~

Capturing payment and shipping are **two distinct business decisions**. A successful capture does not mean the order may immediately ship, nor does it guarantee the order is ready for dispatch. The snippet also skips status checks, tracking numbers, concurrent updates, and failures between the two operations.

A better approach is letting the **application flow** receive the adapter result, load the aggregate, ask the aggregate to execute a validated transition, and persist with appropriate consistency controls. The integration flow must still handle distributed transactions, idempotency, and update failures; moving logic into the domain alone does not make those problems vanish.

## 8. Transactions and Concurrent Updates: In-Memory Invariants Are Not Enough

The **Order** example above verifies steps on an in-memory object. Yet two requests can read the same stale state, diverge along different paths, and overwrite each other. Or the gateway captures money successfully while saving Order state fails.

### 8.1. Lost Updates and Optimistic Concurrency

Suppose workers A and B both read order version 7. Worker A updates shipping status; worker B writes a stale copy of the order, wiping out A's change. **Optimistic locking** commonly uses a version number to block stale overwrites:

~~~sql
-- Illustrates the idea: update only if version still matches what was read.
UPDATE orders
SET state_json = :new_state,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

If the updated row count is **0**, the application must handle the conflict, typically by reloading fresh state and re-evaluating the transition. You cannot blindly retry the old write, because business preconditions may have changed. Placeholder syntax and JSON mapping depend on the database; this is a conceptual model, not a ready-to-run migration script.

### 8.2. Invariants Inside Transactions

If multiple tables must be updated to represent **one atomic transition** in the same database, an appropriate transaction boundary is required. Splitting state across **orders**, **payments**, and **shipments** does not mean each table can be written independently without revisiting invariants. When moving data from one table to several, identify **which data must be consistent at commit time**.

When multiple services and payment gateways participate, a single database transaction usually cannot span all of them. The application may need **idempotency keys**, recording capture results, a **transactional outbox**, retry/reconciliation mechanisms, or compensating workflows depending on the contract. That belongs to end-to-end flow design and must be verified separately.

### 8.3. Distinguishing Strong Invariants from Eventual Consistency Rules

| Condition type | Consistency expectation | Example |
| --- | --- | --- |
| Internal aggregate invariant | Must hold after every accepted transition | Shipped order requires captured payment per example policy |
| Single-DB transactional invariant | Related writes succeed or roll back together | Writing Order state version and outbox event record |
| Cross-system rule | May require compensation, retries, and sync windows | Gateway captured; app awaits confirmation to record internal status |
| Read projection | May lag if business rules allow | Search index or dashboard updating after event |

Do not write an invariant requiring **immediate consistency** and implement it with **eventual consistency** without designing intermediate states. For example, "ship once verified capture proof exists" may require a pending state and an explicit event-confirmation contract.

## 9. Persistence and Migration After Extract Class

An Extract Class refactoring might only alter in-code object structure **without changing schemas**. Conversely, extracting into separate entities or aggregates may require migrations, new APIs, and data synchronization strategies. Check:

| Verification question | Risk if skipped |
| --- | --- |
| Can legacy records load into the new design? | Missing fields, legacy enums, or wrong defaults cause valid orders to be rejected |
| Were any previously permitted states made forbidden? | Unintended behavioral change, not pure refactoring |
| Are multiple writers updating both old and new fields? | Two copies of data drift out of sync |
| Do schemas or serialization formats need to change? | Legacy clients/APIs or event consumers lose compatibility |
| Are versioning and conflict handling in place? | State overwrites under concurrent updates |
| Are tests covering legacy data samples and corrupt records? | Only testing new-object creation misses post-deploy failures |

A migration plan may include: documenting the **current schema version**, auditing real data states, building verified converters, testing on representative datasets, rolling out phased compatibility, and removing old write paths once no consumers need them. If legacy records violate a new invariant, **investigate root causes and make a business decision** to remediate data or support legacy states; never silently coerce them to default states.

### 9.1. Be Cautious with APIs Returning Child Objects

An API like **order.payment** returning a mutable object directly lets callers bypass validation checks. Returning read-only snapshots, query methods, or immutable view models is usually safer. If a child object needs to decide transitions itself, clarify whether it is truly a **separate aggregate**, who owns transactions, and how cross-aggregate rules are maintained.

## 10. Measuring Refactoring Quality with Evidence

After splitting, a class may have fewer methods while the system as a whole becomes harder to change. Compare against real change scenarios:

| Evidence | Question to answer | Limitations |
| --- | --- | --- |
| Related method/field groups | Do class members share responsibilities and reasons to change? | High member count does not prove bad Large Class |
| Number of places with state-write access | How many paths bypass transition rules? | ORMs and reflection may require dedicated internal mechanisms |
| Co-changes in commits/PRs | Is one decision scattered across multiple classes? | Large PRs may bundle multiple requests; read context |
| Tested transitions | Are valid and prohibited paths protected? | Full state-machine tests do not replace integration tests |
| Invariant violations in data or incidents | Did new boundaries reduce state bugs? | Depends on observability quality and traffic load |
| Edit scope for a single policy | How many unrelated classes must be edited to change shipping rules? | One change may legitimately touch several adapters/tests |
| Review and fix turnaround | Can editors quickly locate decision owners? | Affected by team members, tooling, and task difficulty |

Metrics like **LOC**, **LCOM/cohesion**, dependency counts, or cyclomatic complexity help prioritize what to inspect, **not serve as automatic thresholds to split classes**. If Extract Class spawns many public setters or requires editing Order, Payment, and Shipment for one minor rule, investigate whether ownership was scattered.

## 11. Relationship with Other Code Smells

| Code smell | State-related signal after change | Verification direction |
| --- | --- | --- |
| **Large Class** | One class owns multiple state groups with distinct reasons to change | Can Extract Class preserve cross-group invariants? |
| **Long Method** | One state-transition method is long with many branches | Does extracting logic clarify policy or hide update ordering inside helpers? |
| **Duplicate Code** | Multiple services check "is paid" with different formulas | Do those places share one rule, and who owns it? |
| **Feature Envy** | Another service reads payment fields deeply to decide shipping | Should the decision live on Order or the invariant owner? |
| **Shotgun Surgery** | Changing one state requires updating many setters, mappers, handlers | Is state being decided by too many places at once? |

For example, **Feature Envy** is not just "a method uses many fields of another object." If a controller-layer shipping-eligibility method repeatedly reads **payment.phase**, **payment.amount**, and **order.phase** to decide status itself, it may be holding a rule **Order** should own. Yet if it is a use case orchestrating multiple independent aggregates, accessing their contracts can be a legitimate responsibility. Look at context before applying Move Method.

## 12. Practical Verification Workflow After Structural Changes

1. **Document current responsibilities and rules.** Identify which state groups the class holds, why they change, and which business owner decides each rule.
2. **Draw the state machine.** List states, transitions, guards, side effects, and terminal states; mark prohibited transitions and error-recovery paths.
3. **List invariants.** Include internal invariants per component and cross-component conditions. Check domain specifics like COD, refunds, or split payments.
4. **Identify state-write sources.** Locate setters, SQL, ORMs, batch jobs, event handlers, and APIs; label sources of truth vs projections.
5. **Write tests for current behavior.** Cover valid paths, invalid paths, data rehydration, idempotency, and edge cases. Keep characterization tests if current behavior is undocumented.
6. **Make small changes.** Extract objects or move methods sharing a responsibility; restrict write access, expose state-transition APIs, re-check side-effect ordering.
7. **Check persistence and concurrency.** Test legacy snapshots, multi-table transactions, version conflicts, and gateway/event flows if present.
8. **Re-read as a reviewer.** For a policy-change request, can an editor tell who owns the decision, which invariants must be protected, and which tests must run?
9. **Monitor post-deployment.** Compare state bugs, edit scope, review time, and remaining bypass write paths. Adjust if evidence shows the new boundaries are ineffective.

### Minimum Checklist Before Finalizing Refactoring

- Every accepted state transition has explicit preconditions and postconditions.
- No write path outside the authorized owner bypasses invariants.
- Invalid values and inconsistent snapshots are rejected or handled per explicit policy.
- State transitions do not accidentally alter side-effect order or transaction boundaries.
- Tests exist for valid paths, rejected paths, legacy data, and concurrency in risky spots.
- External systems and consumers stay compatible, or contract changes are explicitly managed.

## 13. Case Exercises and Suggested Solutions

### Exercise 1: Is Extracting Payment into a Separate Class Enough?

An **Order** class has **status**, **paymentStatus**, **capturedCents**, and **trackingNumber**. After Extract Class, **Payment** exposes a public setter **setCaptured(true)**, while **Order.ship()** merely checks **payment.isCaptured**.

**Hint:** Not enough. External code could call the setter without proof of a capture transaction. Clarify the source confirming capture, who has authority to transition Payment to captured, amount checks, and idempotency, then check consistency with Order. Either let Order orchestrate internal PaymentState or make Payment a separate aggregate with verified event contracts, depending on system boundaries.

### Exercise 2: Why Must Legacy Data Be Tested?

In the legacy schema, records exist with **status=shipped** and **paymentStatus=unpaid** due to COD orders. The team introduces a new invariant "shipped requires captured."

**Hint:** If the new policy **disallows COD**, that is a **business change** requiring handling legacy orders, data, and related systems; it cannot be treated as a behavior-preserving refactoring. If COD remains valid, the invariant must include an exception or an appropriate payment-method model, accompanied by tests. Do not blindly backfill captured on legacy orders just to pass checks.

### Exercise 3: Two Workers Update the Same Order

Workers A and B both load snapshot version 7. A marks the order shipped; B loads stale tracking info and saves. B overwrites A's update.

**Hint:** In-memory object encapsulation alone does not prevent lost updates. Use concurrency control in persistence, such as **WHERE version = expectedVersion**. On conflict, reload fresh state and re-evaluate the transition rather than overwriting with stale data.

### Exercise 4: Should Every Field Group Be Split into Its Own Class?

A **Subscription** class has plan status, expiration date, usage quota, and renewal history. The team wants to split each field into its own class so the main class has only a few lines.

**Hint:** Do not base this on field count. Look for invariants such as "renewal must adjust expiration date accurately" or "usage quota changes with plan"; related fields may need to stay together to protect the same rule. Extract components only when there is an **independent responsibility or lifecycle**, and consistency maintenance is designed.

### Exercise 5: Designing a Test Suite

Using the example's Order policy, design tests for: shipping before payment capture, capturing wrong amount, successful shipping, loading a shipped record missing tracking, duplicate capture, and two concurrent requests updating.

**Hint:** The first four cases and duplicate capture can be verified in domain/unit tests or rehydration tests. The two-request case requires **integration tests** against a real repository or simulated concurrent transaction environment. Also test mistyped data at the schema-parsing layer and gateway capture results if the full real flow includes external transactions.

## 14. Summary

When addressing **Large Class**, the goal is not moving half the fields to a new class. Design truly improves only when **lifecycles become clearer, invariants continue to hold, and state-transition authority has a clear owner**. A small class with public setters can be riskier than a large class that properly encapsulates invariants.

After refactoring, verify **both valid and prohibited transitions, intermediate states, rehydration from legacy data, transactions, concurrency, and sources of truth**. Rely on tests, change history, and actual maintenance costs to evaluate outcomes. **Extract Class, Move Method, Encapsulate Field**, or adjusting aggregate boundaries are only helpful when solving verified responsibility issues—not for making line counts or class diagrams look prettier.
