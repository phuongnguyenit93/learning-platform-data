# Keeping Small Classes When Needed to Protect Contracts, Lifecycles, or Semantics

A reviewer sees a 20-line class and suggests deleting it: "This class is too small—just call the function directly or pass a string." That suggestion is sometimes right: there are classes that merely forward calls without adding value. Yet there are also very small classes that are the **only** place preventing invalid data, enforcing state transition order, or isolating a volatile integration contract. Deleting them just to lower file count can make the system **harder to maintain**, even with fewer total lines.

Within the **low-value structures** family of code smells, signs such as *Lazy Class*, *Middle Man*, or a data-only class often prompt revisiting abstraction levels. They are **not a verdict that every small class must be eliminated**. A more important criterion is: does the class protect a **contract**, a **lifecycle**, or **semantics** that the rest of the code relies on?

This lesson focuses on recognizing and **keeping small classes when keeping them has a verifiable design rationale**. We will use TypeScript examples, tests, and change history to distinguish valuable structures from redundant ones, while reviewing Inline Class, Move Method, Extract Class, or replacing with functions/modules appropriately without mechanical refactoring.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **line count, method count, or file count** is insufficient to conclude a class is low-value.
2. Distinguish three reasons worth keeping a small class: **contract protection**, **lifecycle control**, and **semantics and invariant expression**.
3. Recognize when a small class truly acts solely as a forwarder, adding indirection without an independent reason to change.
4. Evaluate proposals to delete or merge a class using evidence: callers, tests, real bugs, contract changes, and migration cost.
5. Design tests demonstrating that the boundary is protected before and after refactoring.

## 1. Distinguishing Structure Size From Structure Value

A two-method class can protect an entire business rule; a 100-method class can merely bundle unrelated utilities. Size indicates **how much code was written**, not directly **the responsibility a structure owns**.

| Observed Small Structure | Hypothesis to Verify | Conclusion Not to Jump To |
| --- | --- | --- |
| Class with one data field and one factory. | May be a value object protecting invariants and units. | "Just wraps a number—definitely redundant." |
| Two-method adapter converting statuses. | May isolate an older versioned API contract. | "Pass the external enum straight into the domain." |
| Stateful class with two state-transition operations. | May enforce lifecycle rules. | "Replacing it with a status string is simpler." |
| Class taking an object and calling one function. | May be a Middle Man or a port for swapping implementations. | "Every forwarding class is useless." |
| DTO holding only three fields. | May be a versioned communication contract. | "A DTO with no behavior should be deleted." |
| Private one-line helper with one caller. | May merely add an extra jump when reading. | "Keep the helper because every abstraction is good." |

**The value of a small class** can lie in what it **prevents others from doing wrong**, not only in how many calculations it performs. For instance, a type named **RefundableAmountVnd** clarifies units and intent to readers, while an adapter knowing how to translate partner statuses keeps the domain free of partner protocols.

Conversely, an important-sounding name does not prove a class deserves keeping. **OrderManagerFacade** calling only **orderService.confirm()** may be a redundant intermediary if there is no real contract, policy, substitutability, or boundary.

### 1.1. Three Core Questions

When deciding whether to keep or remove a small class, ask:

1. **Contract:** If we remove this class, which components will have to know formatting details, versions, exceptions, units, or integration responsibilities?
2. **Lifecycle:** If we remove this class, what still guarantees action ordering, valid state transitions, or proper resource closure?
3. **Semantics:** If we remove this class, which values revert to error-prone strings/numbers/booleans, and which invariants get duplicated across callers?

Answers must rest on **behavior and evidence**, not merely predictions about the future.

## 2. Case One: A Small Class Protecting a Contract

A **contract** can be JSON field names and types, partner status codes, plugin interfaces, event messages, or public library signatures. These contracts often evolve on a different cadence from the internal business model.

Suppose a delivery system stores internal statuses:

- **QUEUED**: order queued for carrier handoff.
- **HANDED_TO_CARRIER**: order handed off to the shipping carrier.
- **CANCELLED**: order cancelled.

A V1 partner uses the strings **pending**, **shipped**, and **canceled**. The mapping confirmed in the example is one-to-one. This is an *illustrative contract*, not mandatory status names for any specific external system.

### 2.1. Without a Boundary: Protocol Logic Leaks Into the Domain

~~~typescript
type DeliveryStatus =
  | "QUEUED"
  | "HANDED_TO_CARRIER"
  | "CANCELLED";

function updateDeliveryFromPartner(rawStatus: string): DeliveryStatus {
  if (rawStatus === "pending") return "QUEUED";
  if (rawStatus === "shipped") return "HANDED_TO_CARRIER";
  if (rawStatus === "canceled") return "CANCELLED";

  // Unknown values are silently treated as queued.
  return "QUEUED";
}
~~~

If this conversion appears across handlers, domain services, and sync jobs, each place must know V1 status codes. When the partner introduces V2, the system risks multi-file edits or missing a case. Moreover, treating any unknown code as **QUEUED** can mask corrupt data.

**What to verify before changing:** are unknown codes currently allowed to default, or must they be rejected? If a default exists today yet the spec requires rejection, that change is an **intentional behavior fix**, not merely Rename or Extract Class.

### 2.2. Keeping a Small Adapter With a Very Clear Responsibility

~~~typescript
type PartnerDeliveryStatusV1 =
  | "pending"
  | "shipped"
  | "canceled";

class PartnerDeliveryStatusV1Adapter {
  fromWire(raw: unknown): DeliveryStatus {
    switch (raw) {
      case "pending":
        return "QUEUED";
      case "shipped":
        return "HANDED_TO_CARRIER";
      case "canceled":
        return "CANCELLED";
      default:
        throw new Error("UNSUPPORTED_PARTNER_DELIVERY_STATUS_V1");
    }
  }

  toWire(status: DeliveryStatus): PartnerDeliveryStatusV1 {
    switch (status) {
      case "QUEUED":
        return "pending";
      case "HANDED_TO_CARRIER":
        return "shipped";
      case "CANCELLED":
        return "canceled";
      default: {
        const unreachable: never = status;
        throw new Error("UNSUPPORTED_DOMAIN_DELIVERY_STATUS: " +
          String(unreachable));
      }
    }
  }
}
~~~

The **PartnerDeliveryStatusV1Adapter** class is not long, yet it states three things clearly:

- Internal code **does not directly consume** external wire strings.
- Translation carries an explicitly named **V1 contract version**.
- Unknown values **do not silently become valid states** under this illustrative contract.

When V2 changes status codes or adds new fields, you can add a V2 adapter or update translation cleanly without dragging the entire business layer into protocol details. **Change isolation** is the value, not lines of code.

### 2.3. Class or Functions in a Module?

A stateless adapter like the one above **does not have** to be a class. A module exporting **parsePartnerDeliveryStatusV1** and **serializePartnerDeliveryStatusV1** can protect the contract equally well if that fits codebase conventions.

Keeping a **small class** makes sense when the system injects adapters via a port, needs multiple versioned implementations, manages dependencies, or exposes the class as part of a stable API. Without those needs and with only one caller, **named functions in an appropriately scoped module** can be simpler.

**Core point:** protecting the **contract boundary** is the goal; keep the class form only when that form serves the boundary. Neither keep a class just because "architecture requires classes," nor delete a contract-protecting adapter just because it is short.

### 2.4. Evidence for Keeping a Small Adapter

| Evidence | Meaning |
| --- | --- |
| Two systems use different status names and semantics. | A real semantic translation boundary exists, not pure renaming. |
| External consumers or protocol versions exist. | Deleting the adapter can leak V2 changes into the domain. |
| Contract tests catch invalid codes or bad mappings. | Responsibility is independently verifiable. |
| Change history shows mapping updates. | This boundary has a different reason to change from internal business logic. |
| Callers need not know wire fields or values. | The adapter genuinely reduces coupling. |

Without those signs, a reviewer has every right to ask whether the class merely adds another jump when reading code.

## 3. Case Two: A Small Class Protecting a Lifecycle

A **lifecycle** describes permitted states and valid transitions. Statuses are rarely independent strings assignable arbitrarily. If an object may transition from **PENDING** to **APPROVED** or **REJECTED**, yet must never be re-approved once closed, that is a **behavioral invariant**.

Suppose **RefundReview** represents the *review of a refund request*. **Approving a review** only means the review decision is recorded in memory; **it does not mean money has been refunded**, nor does it directly call a bank or payment provider.

### 3.1. Version Using Free-Form Strings

~~~typescript
type ReviewStatus = "PENDING" | "APPROVED" | "REJECTED";

type RefundReviewRecord = {
  requestId: string;
  status: ReviewStatus;
};

function approveReview(record: RefundReviewRecord): void {
  record.status = "APPROVED";
}

function rejectReview(record: RefundReviewRecord): void {
  record.status = "REJECTED";
}
~~~

The code above permits:

~~~typescript
const record: RefundReviewRecord = {
  requestId: "refund-123",
  status: "PENDING"
};

approveReview(record);
rejectReview(record); // Transitioning APPROVED to REJECTED is not blocked.
~~~

The functions merely overwrite strings without checking **that a review can only close once**. If multiple callers mutate `record.status` themselves, the invariant must be duplicated everywhere.

### 3.2. A Small Class Enforcing Transitions

~~~typescript
class RefundReview {
  private statusValue: ReviewStatus = "PENDING";

  constructor(public readonly requestId: string) {
    if (requestId.trim() === "") {
      throw new Error("REFUND_REQUEST_ID_REQUIRED");
    }
  }

  get status(): ReviewStatus {
    return this.statusValue;
  }

  approve(): void {
    this.finish("APPROVED");
  }

  reject(): void {
    this.finish("REJECTED");
  }

  private finish(next: "APPROVED" | "REJECTED"): void {
    if (this.statusValue !== "PENDING") {
      throw new Error("REFUND_REVIEW_ALREADY_CLOSED");
    }

    this.statusValue = next;
  }
}
~~~

This class is short with minimal behavior, yet it makes **one lifecycle rule** explicit:

~~~text
               ┌───────────┐
               │  PENDING  │
               └─────┬─────┘
             approve │ reject
              ┌──────┴──────┐
              ▼             ▼
        ┌──────────┐  ┌──────────┐
        │ APPROVED │  │ REJECTED │
        └──────────┘  └──────────┘

No valid transition exists from a terminal state
back to PENDING or to the other terminal state.
~~~

When a maintainer calls **review.approve()**, behavior is constrained by the current state. Callers need not remember **if (status === "PENDING")** everywhere. **Few lines of code can still guard a critical guarantee.**

### 3.3. Limitation: In-Memory Lifecycle Does Not Replace Transactions

Do not claim the class above solves concurrency or data durability on its own. Two processes could load the same **PENDING** record concurrently and end up with conflicting decisions in memory.

In a real system, persisting to a database may require **optimistic locking**, a version column, or a conditional update:

~~~sql
UPDATE refund_reviews
SET status = 'APPROVED'
WHERE request_id = :requestId
  AND status = 'PENDING';
~~~

Only if **one row is updated** does that operation win the transition under this illustrative condition; if zero rows are updated, reload the state or return an appropriate conflict result. This SQL example omits full authorization, transactions, and event publishing. For idempotency requirements, you also need to define how repeated identical decisions are handled rather than assuming every repeat must fail.

**Right boundary:** RefundReview expresses state-transition rules for one instance; application services and repositories guard durable updates, concurrency, and external side effects.

### 3.4. Is a Small Lifecycle Class Worth Keeping When Only Two States Exist?

Possibly yes. Two states **OPEN/CLOSED** are enough to express vital rules such as closing only once, disallowing writes after close, or requiring resource cleanup. However, if there is merely an **isClosed** flag read once, with no invariants and few callers, a separate class may not add enough value.

Check **what the class guarantees**, not just the number of states.

## 4. Case Three: A Small Class Protecting Semantics

A **number** can represent VND currency, cents, percentage rate, millisecond duration, item quantity, or coordinates. If those values pass through multiple layers as raw numbers, the compiler cannot tell whether they share units or validity constraints.

A small class can carry **stable semantics**, enforce invariants, and block meaningless operations. This addresses certain manifestations of **Primitive Obsession**, though it does not mean every number needs a wrapper.

### 4.1. Example: Non-Negative VND Monetary Value

Suppose in a use case, a **fee amount** must be a non-negative safe integer. We give that value type its own name:

~~~typescript
class NonNegativeVnd {
  private constructor(public readonly amount: number) {}

  static of(amount: number): NonNegativeVnd {
    if (!Number.isSafeInteger(amount) || amount < 0) {
      throw new Error("INVALID_NON_NEGATIVE_VND");
    }

    return new NonNegativeVnd(amount);
  }

  add(other: NonNegativeVnd): NonNegativeVnd {
    return NonNegativeVnd.of(this.amount + other.amount);
  }
}
~~~

A class with only a factory, one field, and addition can still deliver clear value:

- **The type name** specifies VND units and **non-negativity**.
- The **of** factory blocks negatives, fractionals, NaN, and unsafe integers.
- **add** re-verifies the invariant on the result, including when addition exceeds safe integer limits.
- Callers do not repeat **Number.isSafeInteger** and negative checks at every usage site.

~~~typescript
const shippingFee = NonNegativeVnd.of(30_000);
const handlingFee = NonNegativeVnd.of(5_000);
const totalFee = shippingFee.add(handlingFee);

console.log(totalFee.amount); // 35000

// NonNegativeVnd.of(-1) will throw an error.
~~~

In TypeScript, a **private constructor** restricts instantiation at type-check time. Still, external JSON and JavaScript inputs require runtime validation; unsafe casts can bypass static types. **NonNegativeVnd** also fits only **non-negative** value domains. If business needs allow negative balances, adjustments, or multiple currencies, design a distinct type or a Money value object with an appropriate contract instead of arbitrarily stretching existing names and invariants.

### 4.2. Semantics Are Not Always Fully Protected by a Class Alone

**NonNegativeVnd** does not know whether an amount is a **shipping fee**, **handling fee**, or **refund**. If two roles share the same NonNegativeVnd type, a caller could still swap two arguments. You can use a **named parameter object** or distinct domain types when roles also need protection.

Similarly, a class holding only **startMs** and **endMs** without checking ordering adds little safety. A **DeliveryWindow** with a factory and **contains/overlaps** methods following confirmed boundary conventions provides far more value than an object wrapping two numbers where callers still validate everywhere.

### 4.3. When Primitives Remain Enough

If a private function simply computes rectangle area within a short block where units are clear, creating three classes **Width**, **Height**, and **Area** can add needless reading friction. A type alias, unit-suffixed variable names, or simple shared type may suffice.

Model based on **mix-up risk, invariants to protect, reuse frequency, and maintenance cost**, not a slogan that "every primitive is a smell."

## 5. Distinguishing Valuable Classes From Lazy Class and Middle Man

**Lazy Class** signals a class does not do enough to justify the indirection it creates. **Middle Man** typically describes a structure forwarding calls without a clear role. Yet "little code" and "one method" are not enough to classify either.

### 5.1. A Small Class With a Clear Boundary

~~~typescript
interface ShippingRatePolicy {
  calculateRate(order: Order): number;
}

class FixedShippingRatePolicy implements ShippingRatePolicy {
  calculateRate(_order: Order): number {
    return 30_000;
  }
}
~~~

The **Order** type and **ShippingRatePolicy** contract in the example are illustrative only. A very short implementation can still be worth keeping when the system has swappable pricing policies, shared contract tests, and callers depending on the port rather than one concrete calculation.

Yet if the system has one caller, no substitution need, no real dependency inversion, and the class merely wraps a constant, keeping the class can be **unwarranted indirection cost**. Value comes not from implementing an interface, but from **real need and practical benefit**.

### 5.2. Example of a Potentially Unnecessary Intermediary

~~~typescript
class DeliveryHelper {
  constructor(private readonly service: DeliveryService) {}

  confirm(orderId: string): Promise<void> {
    return this.service.confirm(orderId);
  }
}
~~~

If **DeliveryHelper** only calls **DeliveryService.confirm** without protecting a contract, controlling lifecycles, performing mapping, or offering a needed swap point, callers can call the service directly. Then **Remove Middle Man** or **Inline Class** can eliminate one navigation layer.

**However**, if the class enforces permissions, applies timeouts, adapts API versions, guards a public port, or marks a transaction boundary, do not delete it solely because the method body is short. Verify whether it actually performs that duty or merely carries a descriptive name while doing nothing.

### 5.3. Quick Decision Table

| Situation | Why Keep the Small Class? | When Consider Deleting / Merging? |
| --- | --- | --- |
| Partner V1 integration adapter | Isolates wire codes, errors, versions, and external contracts. | Single internal pure function with no benefit from class or injection. |
| Value object NonNegativeVnd | Protects units and invariants across multiple callers. | Used in only one local calculation with no independent invariant. |
| RefundReview | Guards states and valid transitions. | No real lifecycle; merely holds a string read once. |
| Small port and implementation | Isolates dependencies or supports existing multiple implementations. | Speculative future interface with no reason to change or contract tests. |
| DTO for public API | Protects field names, versions, and client compatibility. | Redundant internal DTO shuttling identical structures with no added value. |
| Pure one-line delegate | May be a stable contract facade. | No extra contract or side effects; all callers can call directly. |

## 6. Contracts, Lifecycles, and Semantics Can Overlap

One small class can protect multiple concerns at once:

~~~mermaid
flowchart TD
  A["Small class"] --> B["Contract"]
  A --> C["Lifecycle"]
  A --> D["Semantics"]
  B --> E["Version, format, errors, API"]
  C --> F["State, transitions, resources"]
  D --> G["Units, invariants, valid operations"]
~~~

For instance, a **PaymentAttempt** may carry an ID and domain state, guard transitions, and serialize over a versioned API. Yet you should not pile all wire mapping, database queries, and payment gateway calls into PaymentAttempt for that reason.

**Design principle:** a class owns the rules defining its concept; integration boundaries and orchestration may still warrant separate components. A small class with **cohesive responsibility** is usually easier to test and change than a large class absorbing unrelated reasons to change.

## 7. Testing Value via the "What If We Delete This Class?" Experiment

When a reviewer suggests **Inline Class**, do not ask only "how many lines does this class have?" Simulate the flow after deletion:

1. **Who validates data?** Will callers receive raw strings/numbers and each have to know valid codes, units, or boundary rules?
2. **Who controls state?** Is there still a single place deciding whether PENDING can transition to APPROVED?
3. **Who knows the external protocol?** Will partner V1 status codes spill into the domain or other services?
4. **When requirements change, how many places change?** Will updating thresholds or mappings touch more files/callers?
5. **Which tests lose meaning?** Are invariants or contracts currently tested in isolation harder to test after removal?
6. **How does code traceability change?** Does an intermediate class force readers to jump an extra file, or lead them straight to the owner?

This counterfactual test does not default to keeping the class. If removing the class preserves the contract in a **small function/module**, adds no dependencies, and makes callers clearer, the refactoring can be a real improvement.

### 7.1. A Hypothetical Change Impact Check

Suppose the partner changes **shipped** to **dispatched** in V2.

- **With an adapter:** changes stay localized to the V2 adapter or version selection; the domain continues using **HANDED_TO_CARRIER**.
- **Without an adapter:** multiple handlers, jobs, or domain services may need to know both wire values.

If a real project has only one call site and a tiny conversion, a named function can achieve the same isolation as a class. Measure **sites impacted by change**, not class count alone.

## 8. Writing Tests That Prove the Value of a Small Class

### 8.1. Adapter Contract Tests

~~~typescript
describe("PartnerDeliveryStatusV1Adapter", () => {
  const adapter = new PartnerDeliveryStatusV1Adapter();

  it("maps V1 status to domain without leaking wire codes", () => {
    expect(adapter.fromWire("pending")).toBe("QUEUED");
    expect(adapter.fromWire("shipped"))
      .toBe("HANDED_TO_CARRIER");
    expect(adapter.fromWire("canceled")).toBe("CANCELLED");
  });

  it("rejects unknown V1 status", () => {
    expect(() => adapter.fromWire("delivered")).toThrow(
      "UNSUPPORTED_PARTNER_DELIVERY_STATUS_V1"
    );
  });

  it("maps domain statuses back to the V1 contract", () => {
    expect(adapter.toWire("HANDED_TO_CARRIER")).toBe("shipped");
  });
});
~~~

These tests follow Jest/Vitest style. They make the adapter's **independent contract** explicit. If class organization changes while keeping the contract, tests stay valid. If a new status appears, tests and compilation force the team to decide how to translate it.

For public APIs, you may also need tests for JSON shape, error codes, required fields, and versions; adapter unit tests do not replace contract tests against external systems.

### 8.2. Lifecycle Tests

~~~typescript
describe("RefundReview", () => {
  it("starts pending and allows one approval", () => {
    const review = new RefundReview("refund-1");

    expect(review.status).toBe("PENDING");
    review.approve();
    expect(review.status).toBe("APPROVED");
  });

  it("does not allow a different terminal decision later", () => {
    const review = new RefundReview("refund-2");

    review.reject();
    expect(() => review.approve())
      .toThrow("REFUND_REVIEW_ALREADY_CLOSED");
    expect(review.status).toBe("REJECTED");
  });

  it("rejects an empty request identifier", () => {
    expect(() => new RefundReview("  ")).toThrow(
      "REFUND_REQUEST_ID_REQUIRED"
    );
  });
});
~~~

This test protects **in-memory invariants**. If you need to guarantee **one winning decision** when concurrent requests update the same record, you also need repository/transaction integration tests. Never cite a small class's unit tests as proof that concurrency is solved.

### 8.3. Semantics and Boundary Value Tests

~~~typescript
describe("NonNegativeVnd", () => {
  it("adds two amounts while retaining VND units", () => {
    const a = NonNegativeVnd.of(30_000);
    const b = NonNegativeVnd.of(5_000);

    expect(a.add(b).amount).toBe(35_000);
  });

  it("rejects negative, fractional and non-finite values", () => {
    expect(() => NonNegativeVnd.of(-1)).toThrow();
    expect(() => NonNegativeVnd.of(1.5)).toThrow();
    expect(() => NonNegativeVnd.of(Number.NaN)).toThrow();
    expect(() => NonNegativeVnd.of(Infinity)).toThrow();
  });

  it("rejects an unsafe result when values are added", () => {
    const maximum = NonNegativeVnd.of(Number.MAX_SAFE_INTEGER);
    const one = NonNegativeVnd.of(1);

    expect(() => maximum.add(one)).toThrow();
  });
});
~~~

If you choose to replace the class with a module and pure functions, **the invariants in these tests must still remain protected**. Code form can change, yet value semantics must not be lost.

## 9. What Green Tests Do Not Prove

Unit tests for a small class are necessary, yet do not automatically prove **the boundary must exist as a class**. Alternative structures can satisfy the exact same contract tests:

- **A module with two conversion functions** instead of a stateless adapter class.
- **A factory and immutable type** instead of a value object with methods, if language and codebase fit.
- **A pure state machine** returning the next state instead of a mutable object, if behavior needs no object identity or lifecycle.

Thus, tests prove the **contract that needs protection**; choosing between a class and a module also depends on cohesion, dependency injection style, codebase consistency, and migration cost.

Distinguish two questions: **"Do we need a boundary protecting this behavior?"** and **"Should that boundary be expressed by this class?"** Answering "yes" to the first does not automatically mean "yes" to the second.

## 10. Cases Where You Should Not Keep a Small Class Merely on Speculation

### 10.1. Designing for an Unproven Possibility

A **FuturePricingStrategy** class only invokes one fixed function, has no other variants, no contract tests, and no confirmed substitution requirement. That may be premature abstraction.

**How to evaluate:** what real requirement demands a swap point? If none exists, a named function in a policy module may suffice. Avoid creating an interface and class for every simple calculation just because "it might change later."

### 10.2. A Class Holding Two Values With No Invariants or Behavior

~~~typescript
class PairOfStrings {
  constructor(
    public first: string,
    public second: string
  ) {}
}
~~~

If **first/second** expresses no named concept, protects nothing, and is constructed once and discarded, this class may carry little value. Name concepts meaningfully (**sender/recipient**, **start/end**) and examine whether the data group actually has constraints worth modeling.

### 10.3. Forwarding a Single Call Without an Independent Contract

A facade takes input and passes it unchanged to a service, adding no rules or boundaries. If removing the facade helps callers read more clearly without creating wrong-layer dependencies, **Remove Middle Man** is a reasonable candidate.

### 10.4. A Class Wrapping a Constant Used Once

~~~typescript
class DefaultPageSize {
  value(): number {
    return 20;
  }
}
~~~

If this is merely a configuration constant used in one place, a class may be heavier than needed. A named constant or explicit configuration can work. However, if 20 is a **versioned or validated business threshold**, place it with the proper owner rather than equating constants with policies.

## 11. Mistakes When Merging or Deleting Small Classes

### 11.1. Deleting an Adapter and Letting Protocol Logic Leak Into the Domain

Where the domain previously knew only **HANDED_TO_CARRIER**, multiple places must now know **shipped**. Upgrading to protocol V2 will cause widespread edits.

**How to avoid:** keep a named semantic translation boundary with contract tests; its form can be a class or an appropriately scoped module.

### 11.2. Deleting a State Object and Letting Every Caller Assign Statuses

The system loses its single place checking transitions. An already APPROVED request could be flipped to REJECTED.

**How to avoid:** keep one owner enforcing lifecycle invariants and guard durable updates in the repository.

### 11.3. Deleting a Value Object and Returning to Unitless Numbers

Functions start accepting **amount** without clarity on VND versus cents or whether negatives are allowed. Validation gets duplicated or skipped.

**How to avoid:** preserve naming and domain constraints, using a value object or appropriate type/factory mechanism.

### 11.4. Keeping a Small Class by Stuffing Unrelated Responsibilities Into It

To avoid being called a Lazy Class, a team adds database access, email sending, and report generation into **RefundReview**. The class grows longer yet loses cohesion, risking **Large Class** or violating dependency direction.

**How to avoid:** never "make a class busier" just to justify its existence. Value lies in clear responsibility, not method count.

### 11.5. Confusing Integration Contracts With Domain Invariants

A partner having its own status codes does not mean the domain must change its enum to match the partner. Conversely, a mapping used solely for CSV export may not deserve becoming a domain entity.

**How to avoid:** separate **wire contracts**, **domain models**, and **use cases** clearly.

### 11.6. Concluding From File Count or Code Coverage

A one-method class called rarely with high coverage is not necessarily worth keeping; a three-line class serving as a public API boundary may be worth keeping. Coverage only shows which paths tests ran, not that the design is right.

## 12. Connections to Other Code Smells

A decision to merge a class can reduce one smell while increasing another.

| Code Smell | Connection to Valuable Small Classes |
| --- | --- |
| **Long Method** | Deleting an invariant-owning object can push all validations into one long method. |
| **Large Class** | Merging multiple small classes with independent duties into one service easily creates a class with many reasons to change. |
| **Duplicate Code** | Removing a rule owner can force callers to repeat the same checks or mappings. |
| **Feature Envy** | Moving intrinsic behavior off a value object can force external helpers to read multiple fields to decide on its behalf. |
| **Shotgun Surgery** | Without an adapter or owned policy, every contract change forces edits in many places. |
| **Primitive Obsession** | Removing a value object can bring back raw strings/numbers lacking semantic protection. |
| **Middle Man / Lazy Class** | A class that only forwards, with no boundary or protective behavior, can be a redundant structure. |

These relationships are **diagnostic hypotheses**. Seeing a small class does not automatically mean Lazy Class; having a value object does not automatically eliminate Primitive Obsession across all callers. Inspect context and maintenance consequences.

## 13. Decision Workflow for Keeping or Deleting a Small Class

### Step 1 — Write the Responsibility in One Sentence

Answer: "What does this class exist **to protect**?" For example:

- PartnerDeliveryStatusV1Adapter: translates partner V1 status contract to domain semantics.
- RefundReview: protects a single review decision starting from PENDING.
- NonNegativeVnd: protects non-negative integer VND amounts and invariant-preserving operations.
- DeliveryHelper: forwards order confirmation calls.

If you cannot state a real, verifiable responsibility, examine whether the structure adds pointless indirection.

### Step 2 — Identify Callers and Usage Boundaries

Who instantiates the class? Who calls its methods? Are there external consumers, multiple versions, dependency injection, business specs, or concurrent operations? Is the class used as a **conceptual unit** or only as a pass-through hop?

### Step 3 — State Counterexamples If Removed

List plausible bad scenarios:

- An **unknown** partner code gets accepted as a valid state.
- An already APPROVED refund review gets REJECTED.
- Negative or unsafe numbers enter calculations.
- Two callers use different units or duplicated validations drift on thresholds.
- An API version bump forces the domain to know external strings.

If the small class prevents those scenarios today, there is evidence to keep **the boundary**. If a simpler structure still guards them equally well, consider an alternative form.

### Step 4 — Write or Verify Contract Tests

Write tests at invariant, error, and version boundaries; test bad inputs, terminal states, boundary outputs, and callers. If the class holds I/O or resource duties, add corresponding integration-layer tests.

### Step 5 — Evaluate Abstraction Cost

Count forwarding hops, types to learn, difficulty finding implementations, and public API surfaces. A class that only increases navigation loops without lowering coupling may be an Inline Class candidate. A class protecting data and policies can save edit cost even though it adds a file.

### Step 6 — Change Incrementally if Deleting or Merging

Use **Move Method** or **Inline Class** after identifying the target receiving the responsibility. Keep tests and contracts stable; delete the class only once callers are migrated and invariants still have an owner. For public APIs or stored data, prepare a compatibility plan rather than relying solely on IDE Rename.

### Step 7 — Measure Again After the Change

After keeping or removing the class, is adding a contract version, changing lifecycle rules, or introducing a new currency unit clearer and safer? Did edit sites drop? Do tests still express the contract? Is indirection appropriate?

**Do not change anything if evidence does not show improvement.** Keeping a small class that already owns a clear responsibility is also a well-founded design decision.

## 14. Metrics and Evidence to Use

| Signal | Useful Reading | Limitation |
| --- | --- | --- |
| **Line / method count** | Flags candidates worth reading. | Does not measure contract-protection value. |
| **Callers and usage sites** | Gauges blast radius when removing a class. | Many callers may simply reflect normal system structure. |
| **Churn by reason for change** | Does the class change due to contracts diverging from the domain? | Few changes do not mean redundant: a stable contract can be crucial. |
| **Sites performing identical validation/mapping** | Gauges Duplicate Code and Shotgun Surgery risk if removed. | Similar checks may belong to separate policies. |
| **Independent contract tests** | Evidence of invariants, lifecycles, or translations to protect. | Green tests do not prove class form is required over a module. |
| **Regressions from wrong state/units** | Reveals real consequences of missing boundaries. | Zero recorded bugs does not mean zero risk. |
| **Navigation / indirection cost** | Must reviewers open many classes just to find one call? | One step of indirection may be required for ports or versions. |
| **Edit sites per contract change** | Measures isolation and maintainability. | Valid cross-layer changes can still touch multiple files. |

Do not label **Lazy Class** just because method count is low, and do not keep a class just because it has 100% coverage. The most useful yardstick is **protected responsibility and impact when changes occur**.

## 15. Self-Assessment Exercises

### Scenario A — A 12-Line Status Translation Class

A **PartnerV1StatusAdapter** converts three V1 strings into a domain enum. Two protocol versions remain active. A reviewer suggests deleting it because the class is too small.

**Question:** Keep the class or merge into the handler?

**Analysis guide:** There is reason to keep a **versioned contract boundary**, especially so the handler need not know both V1 and V2. Write tests for mappings, unknown codes, and versions. If no object instance is needed, pure module functions can keep the boundary, yet wire codes should not leak into the domain merely because the class has few lines.

### Scenario B — A Two-Operation Class That Is a State Machine

**RefundReview** has **approve** and **reject**, blocking transitions after completion. Someone wants to replace it with a string status field on a DTO to reduce files.

**Analysis guide:** Keep a place protecting transition invariants; this small class has value in **lifecycle control**. You could pick an equivalent pure state machine, yet must not let every caller assign statuses arbitrarily. For persistent data, add repository-level concurrency checks.

### Scenario C — A Class Wrapping One Number

**NonNegativeVnd** has only a factory and `add`; multiple flows use it to guard VND fees. A reviewer wants to pass raw `number` for "simplicity."

**Analysis guide:** Count how many callers would have to check safe integers, non-negativity, and units themselves. If the class guards invariants across multiple boundaries, it carries semantic value. If used once inside a small function, a helper/factory or well-named variable may be considered.

### Scenario D — A One-Line Delegate Adding Nothing

**OrderActionForwarder.confirm(id)** only calls **OrderService.confirm(id)**, has one internal caller, and has no separate contract requirement.

**Analysis guide:** This is a Remove Middle Man / Inline Class candidate. Before deleting, confirm no external callers exist and no auth, mapping, logging, transaction, or useful implementation-swapping duties are attached.

### Scenario E — Keeping a Class by Adding Unrelated Responsibilities

To prevent a value object from being called a Lazy Class, a team adds **saveToDatabase**, **toLocalizedHtml**, and **sendEmail** to it.

**Analysis guide:** Adding methods makes the class longer without improving cohesion. Keep invariants and intrinsic behavior on the value object, while placing persistence, UI formatting, and notifications in components with matching responsibilities.

### Scenario F — Green Tests Yet Risk Remains

Unit tests for RefundReview pass, yet two workers concurrently load PENDING state and write conflicting decisions to the DB.

**Analysis guide:** The class only protects lifecycle **within a single instance**. You need conditional durable-write contracts, appropriate versioning/transactions, and concurrency integration tests. Do not delete the class because of this; equally, do not ignore cross-process consistency just because the class exists.

## 16. Decision Checklist for Code Review

- **Contract:** does the class isolate an external API, wire data, version, errors, or a real extension point?
- **Lifecycle:** are there state-transition invariants, resources, or open/close rules callers must not break?
- **Semantics:** are there units, valid ranges, or meaningful operations needing protection?
- **Responsibility:** does behavior match the class's concept, or is the class carrying unrelated I/O/policies?
- **Evidence:** do requirements, tests, bugs, or change history prove the boundary's value?
- **Alternatives:** could a module/pure function, value object, or smaller wrapper keep the contract with less indirection?
- **Compatibility:** would deleting/merging break APIs, serialized data, exceptions, or external callers?
- **Testing:** do contract, lifecycle, invariant, and key integration tests still hold after edits?
- **Maintenance outcome:** will future changes touch fewer places, create less coupling, and remain easier to verify?

A strong review comment might read:

> **Class:** PartnerDeliveryStatusV1Adapter, two conversion methods.  
> **Evidence:** V1 and the domain model use different status sets; multiple callers share this translation, and V2 may change wire codes.  
> **Protected contract:** unknown codes are rejected; V1 status names do not leak into the domain.  
> **Decision:** keep the translation boundary and contract tests. Keep the class if injection fits; otherwise, pure module functions are fine.  
> **Do not:** merge mapping into the domain or delete solely for low line count.

If a class only has one forwarding call and no independent reason, the comment should also record evidence that **callers can invoke the target directly** and contracts remain protected after Inline Class.

## Conclusion

A small class is not a **low-value structure** merely because it has few lines of code. It is worth keeping when it protects **contracts** with external systems or between layers, enforces **lifecycles and state transitions**, or expresses **semantics and invariants** that raw strings/numbers easily lose. Yet a small class does not automatically carry value: pointless forwarding wrappers, responsibility-free objects, and abstractions built for unproven possibilities can still be Lazy Class or Middle Man.

Simulate deleting the class to see who inherits validation, mapping, and state control; verify with tests, change history, and impacted sites. **Keep a small class when it protects something genuinely important; remove it or change its form when the same responsibility can be expressed more clearly, safely, and with less indirection.**
