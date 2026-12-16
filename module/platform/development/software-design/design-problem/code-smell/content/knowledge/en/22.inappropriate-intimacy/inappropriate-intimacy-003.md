# Identifying Paired Classes That Frequently Change Together Due to Knowing Too Much About Each Other

## Lesson Objectives

Within the **Dependence on Internal Details** chapter, one manifestation of **Inappropriate Intimacy** is when two classes repeatedly access and manipulate **each other's internal structures**, to the point where every small change in how one class stores data or enforces invariants forces edits in the other. The two classes appear to have separate responsibilities, yet in practice both must understand each other's fields, update orderings, validity rules, and edge cases.

This is a **code smell**, not a guaranteed verdict that the design is wrong. Two classes participating in the same business capability naturally need to collaborate; valid contracts, ports, adapters, and domain relationships exist. The question to investigate is: **does class A only use meaningful public behavior of B, or must it understand what B stores and how to mutate B?** And does the reverse also hold?

This lesson covers identifying signs such as **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, and related design dependencies. We will verify through context, change history, tests, responsibility matrices, and runtime evidence, and then choose a properly scoped refactoring instead of automatically merging the two classes or moving every method.

After this lesson, you will be able to:

- Identify **two classes knowing too many details of each other** through field reads/writes, getter chains, callbacks, bidirectional references, and repeated state checks.
- Distinguish **legitimate collaboration through contracts** from **dependence on internal implementation**.
- Evaluate signs that two classes **frequently change together**, without confusing commit correlation with design causation.
- Map **data, invariants, ownership, and transactions** before choosing new boundaries.
- Conditionally weigh **Encapsulate Field, Move Method, Extract Class, Hide Delegate, Introduce Domain Service/Coordinator, Merge Classes**, or keeping two separate classes.
- Protect behavior and consistency with **unit tests, characterization tests, contract/integration tests**, and failure-path verification.
- Recognize risks where refactoring introduces a **God Class, circular dependency, wrong transaction boundary, or out-of-sync state**.

## 1. What is Inappropriate Intimacy?

A practical phrasing:

> Two classes have **inappropriate intimacy** when they depend on details that the other class ought to manage on its own, rendering responsibility boundaries ineffective.

Common symptoms:

1. Class A reads multiple internal fields of B to **infer on its own** whether B is valid or what state B is in.
2. Class A directly modifies multiple fields of B in a specific order that callers must remember accurately.
3. Class B also reads/modifies fields of A to complete its own share of the work.
4. An invariant lies **half in A and half in B** without a single place owning the global condition.
5. Renaming a field, changing state representation, or adding a new state in A forces methods in B to change even though the **external business contract has not changed**.
6. Tests for A constantly have to construct B's internals, and tests for B must construct A's internals, just to verify small behaviors.
7. Two classes import each other or depend cyclically through interfaces/types/helpers.
8. Comments like "when changing this field, remember to update method X in the other class."

### Not just method call counts

Reading `course.getTitle()` to display a course title is not necessarily a smell. Calling `inventory.reserveSeat(enrollmentRef)` can also be a well-placed collaboration.

Conversely, a call like `inventory.getInternalReservationMap().set(id, true)` can be a strong signal even if it appears **only once**, because it allows the caller to manipulate internal data without going through inventory's invariants.

**The difference lies in the level of knowledge and authority to mutate**, not merely the number of calls.

## 2. Three Dependency Levels to Distinguish

| Level | Example | Assessment |
| --- | --- | --- |
| **Meaningful contract** | `inventory.reserve(ref)`, returning defined success or error | Likely reasonable collaboration |
| **Structural dependency** | `inventory.remainingSeats -= 1` and `inventory.reservedIds.add(id)` | Worth investigating because caller holds structure and update sequence |
| **Bidirectional internal dependency** | Enrollment mutates inventory fields; inventory mutates enrollment status directly | Strong Inappropriate Intimacy signal; risk of scattered invariants |

A class with many dependencies can still be fine if it acts as an **orchestrating application service**. A class with few dependencies can still be poorly designed if those dependencies unnecessarily expose internal data.

### A public contract does not mean internals are safe

Even if a field or getter is declared `public`, it is not necessarily an **appropriate business contract**.

```ts
class SeatInventory {
  public remainingSeats = 10;
  public reservedIds = new Set<string>();
}

function reserveWithoutGuard(
  inventory: SeatInventory,
  enrollmentId: string
) {
  inventory.remainingSeats -= 1;
  inventory.reservedIds.add(enrollmentId);
}
```

The caller must both remember to **decrement remaining seats** and **add the ID to the reservation set**, while also checking remaining capacity and duplicate reservations itself. Two public operations fail to protect a domain-atomic action.

Simply adding getters/setters for each field still leaves knowledge of the update sequence outside. **Encapsulation helps when the API protects a behavior and invariants, not when it merely wraps fields in identically named methods.**

## 3. Running Example: Enrollment and Seat Inventory Classes

Suppose an online learning platform offers courses with limited student seats. Under the **illustrative rules**:

1. Every enrollment starts in `PENDING` status.
2. Confirming an enrollment transitions `PENDING → CONFIRMED` and reserves **exactly one seat** in the same course's inventory.
3. Cancelling a confirmed enrollment transitions `CONFIRMED → CANCELLED` and releases the reserved seat.
4. No seat may be reserved when remaining seats equal 0.
5. Do not reserve two seats for the same enrollment ID.
6. Remaining seats are non-negative and do not exceed capacity.
7. Changes to enrollment and inventory must be **consistent** with each other when the transaction completes.

This is a simplified example for analyzing responsibilities; real systems may also include payments, waitlists, temporary holds, expirations, and provider-initiated cancellations. Do not treat these illustrative rules as actual product policy.

### 3.1. Initial design: two classes mutate each other's internals

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Enrollment {
  public status: EnrollmentStatus = "PENDING";
  public hasSeat = false;

  constructor(
    public readonly id: string,
    public readonly courseId: string
  ) {}

  confirm(inventory: SeatInventory): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    if (inventory.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (inventory.remainingSeats <= 0) {
      throw new Error("NO_AVAILABLE_SEATS");
    }
    if (inventory.reservedEnrollmentIds.has(this.id)) {
      throw new Error("ALREADY_RESERVED");
    }

    // Enrollment knows SeatInventory's storage details.
    inventory.remainingSeats -= 1;
    inventory.reservedEnrollmentIds.add(this.id);

    this.hasSeat = true;
    this.status = "CONFIRMED";
  }
}

class SeatInventory {
  public readonly reservedEnrollmentIds = new Set<string>();

  constructor(
    public readonly courseId: string,
    public remainingSeats: number
  ) {}

  cancelEnrollment(enrollment: Enrollment): void {
    if (enrollment.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (enrollment.status !== "CONFIRMED"
        || !enrollment.hasSeat) {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    if (!this.reservedEnrollmentIds.has(enrollment.id)) {
      throw new Error("RESERVATION_NOT_FOUND");
    }

    // SeatInventory knows and edits Enrollment's fields.
    this.reservedEnrollmentIds.delete(enrollment.id);
    this.remainingSeats += 1;
    enrollment.hasSeat = false;
    enrollment.status = "CANCELLED";
  }
}
```

The code intentionally allows **direct access to mutable data** to illustrate the smell. It also does not yet handle transactions, concurrency, synchronization on failure, or reconstructing objects from a database.

### 3.2. Who knows what?

| Class | Should know | Actually knows in addition |
| --- | --- | --- |
| `Enrollment` | ID, course, status, valid transitions | Remaining seat count, name of Set storing reservations, how to update two inventory fields |
| `SeatInventory` | Course, seat count, reservation set, and reserve/release rules | Enrollment status, `hasSeat` flag, and status update ordering |
| External callers | Confirm/cancel requests | Can mutate any `public` field directly and bypass both methods |

Both classes share a business contract—**reserving seats consistently with enrollment state**—yet lack **a clear boundary** protecting individual responsibilities and coordinating decisions.

### 3.3. Risks easily hidden

- A caller executes `inventory.remainingSeats--` directly while forgetting to add the ID to the Set.
- A caller sets `enrollment.status = "CONFIRMED"` without reserving a seat.
- Adding a `WAITLISTED` status forces both classes to learn the new condition.
- Adding a rule "each enrollment may hold only one seat in one class tier" can be interpreted differently on both sides.
- If saving inventory succeeds while saving enrollment fails, the system can end up with **a reserved seat and an unconfirmed enrollment**.
- Two concurrent confirmation requests can both see "one seat left" and both reserve, lacking synchronization at the storage layer.

That is why **you do not just see two classes and merge them**. You must determine which invariants belong to which class and which invariants **cross boundaries**.

## 4. How Bidirectional Dependencies Propagate Changes

Suppose a new requirement arrives:

> "When an enrollment moves to the waitlist, no seat is reserved yet. When confirmed later, one seat is reserved. Cancelling a confirmed enrollment releases a seat; cancelling from the waitlist does not."

We are not debating whether this policy is real; it is a scenario to assess impact.

In the initial design, the team may have to edit:

- `Enrollment.status` to add `WAITLISTED`.
- Conditions in `Enrollment.confirm`.
- Conditions in `SeatInventory.cancelEnrollment`.
- The `Enrollment.hasSeat` flag and places synchronizing it with reservation IDs.
- Places that assign status or modify remaining seats directly.
- Tests that previously knew the internals of `reservedEnrollmentIds` and `remainingSeats`.

A change in the **enrollment lifecycle** unintentionally forces inventory to know every new state. A change in **reservation structure** forces enrollment edits in turn.

```mermaid
flowchart LR
    E["Enrollment"] -->|"reads/writes remainingSeats, reservedIds"| I["SeatInventory"]
    I -->|"reads/writes status, hasSeat"| E
    E --> CE["Confirm callers"]
    I --> CI["Cancel callers"]
    CE --> R["Enrollment + seat reservation invariant"]
    CI --> R
```

Bidirectional arrows **do not automatically prove every change will cause a bug**. They reveal **paths of detailed dependency** that must be verified with real behavior, tests, and change history.

### Co-change: changing together does not always mean two classes must merge

Two files can appear in the same commit because of:

- Legitimately changing the same business contract.
- A broad schema migration.
- Bulk renaming or auto-formatting.
- An overarching refactor split across modules.
- Two classes participating in the same use case while still owning distinct responsibilities.

Therefore, **co-change is a signal**, not proof. You must inspect the reasons and contents of the related changes.

## 5. How to Verify "Paired Classes Frequently Change Together"

A useful investigation log focuses on **meaningful changes**.

### 5.1. Building a hypothetical history table

| Change | Business condition/spec changed | Enrollment edited? | SeatInventory edited? | Signal |
| --- | --- | --- | --- | --- |
| C1 | Add waitlist status | Yes | Yes | Possible leakage of state knowledge |
| C2 | Replace `Set` with another reservation structure | Yes | Yes | Leakage of inventory implementation details |
| C3 | Change enrollment display-code formatting | Yes | No | Relatively independent responsibility |
| C4 | Change seat allocation by cohort group | Possibly | Yes | Need to verify shared contract |
| C5 | Bulk file rename | Yes | Yes | **Not** business evidence |

These rows are **hypothetical scenarios**, not statistics from a real repository. C1/C2 are more worth investigating than C5: they indicate a change in one responsibility forced **detail edits** in another responsibility.

### 5.2. Questions to ask when reading commits

1. Did a requirement changing only **B's data storage** force A to change?
2. Was a domain invariant change **duplicated in conditions** in both A and B?
3. Were concurrent edits made to **update the same real contract**, or because one class knew too many fields of the other?
4. Have bugs ever occurred because A was edited while B was forgotten?
5. Did tests fail due to changes in **public behavior**, or due to private fields, constructors, or Set structures?
6. If another team owned B, could A rely on a stable contract without adapting to B's internals?

### 5.3. A reviewable evidence log

```text
Candidate: Enrollment <-> SeatInventory
Observation:
  Enrollment writes remainingSeats and reservedEnrollmentIds.
  SeatInventory writes Enrollment's status and hasSeat.

Suspected scattered invariant:
  CONFIRMED <=> has reservation for matching course;
  remaining seats non-negative; at most one reservation per enrollment.

Historical evidence:
  [meaningful business changes, excluding formatting/bulk migrations]

Risks:
  missed updates; partial state writes; concurrency; persistence.

Unknowns:
  transaction boundary, repository ownership, rollback,
  callers outside module, WAITLISTED policy.

Interim decision:
  verify contracts + tests before changing ownership.
```

**Do not set a universal threshold like "over 60% co-change commits means merge classes".** Co-change ratios also depend on sample size, commit types, and team structure.

## 6. Analyzing Invariants and Ownership Before Editing

Distinguish **internal invariants of each object** from **cross-object invariants**.

| Condition | Potential owner | Required evidence |
| --- | --- | --- |
| An inventory cannot reserve beyond capacity | `SeatInventory` | Capacity, reservations, and add/remove logic |
| An enrollment ID cannot reserve twice | `SeatInventory` | Unique key or duplicate check |
| `Enrollment` transitions only between valid states | `Enrollment` | State machine/domain transitions |
| Enrollment belongs to the matching course inventory | Coordinator and/or inventory | `courseId` checked during reserve/release |
| Confirming enrollment and reserving a seat succeed together | Aggregate/transaction/workflow | Storage boundary and error handling |
| Recording verified payment before confirming | Application service + payment integration | Verification source, idempotency, and transaction |
| API reporting enrollment status | Read model/DTO | Display contract and read permissions |

One sign of Inappropriate Intimacy is **A maintaining B's private invariant by mutating B's state**, rather than letting B protect it via a meaningful operation.

However, cross-object invariants do not disappear when we wrap fields in methods. If **two stored records must stay consistent**, the problem also involves transactions, locking, events, or compensation. **Encapsulate Field does not replace atomicity.**

## 7. Refactoring Option: Each Class Owns Its Own State

A useful step is **keeping both classes** while replacing internal-touching operations with clear business APIs.

### 7.1. Inventory owns reserving/releasing seats

```ts
type EnrollmentRef = Readonly<{
  id: string;
  courseId: string;
}>;

type InventorySnapshot = Readonly<{
  courseId: string;
  remainingSeats: number;
  reservedCount: number;
}>;

class SeatInventory {
  private readonly reservedIds = new Set<string>();

  constructor(
    readonly courseId: string,
    private remaining: number
  ) {
    if (!Number.isSafeInteger(remaining) || remaining < 0) {
      throw new Error("INVALID_INVENTORY");
    }
  }

  reserve(ref: EnrollmentRef): void {
    if (ref.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (this.reservedIds.has(ref.id)) {
      throw new Error("ALREADY_RESERVED");
    }
    if (this.remaining <= 0) {
      throw new Error("NO_AVAILABLE_SEATS");
    }

    this.reservedIds.add(ref.id);
    this.remaining -= 1;
  }

  release(ref: EnrollmentRef): void {
    if (ref.courseId !== this.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (!this.reservedIds.has(ref.id)) {
      throw new Error("RESERVATION_NOT_FOUND");
    }

    this.reservedIds.delete(ref.id);
    this.remaining += 1;
  }

  snapshot(): InventorySnapshot {
    return {
      courseId: this.courseId,
      remainingSeats: this.remaining,
      reservedCount: this.reservedIds.size
    };
  }
}
```

This snippet illustrates an **in-memory** inventory API. It does not check total capacity when restoring historical data, does not manage multiple instances, lacks optimistic locking, and does not handle DB persistence. Those aspects must be designed for the real context.

What improved:

- Callers do not know whether inventory uses a `Set`, `Map`, or reservation table.
- `reserve` checks **courseId, seat count, and duplicate ID** in one operation.
- `release` checks the ID exists before incrementing seats.
- `snapshot` exposes only read figures; it returns no reference to `reservedIds` for callers to mutate.

Replacing `Set` with another structure **does not necessarily force Enrollment edits** if the `reserve/release` contract stays intact.

### 7.2. Enrollment owns state transitions

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Enrollment {
  private status: EnrollmentStatus = "PENDING";

  constructor(
    readonly id: string,
    readonly courseId: string
  ) {}

  getStatus(): EnrollmentStatus {
    return this.status;
  }

  confirm(): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CONFIRMED";
  }

  cancel(): void {
    if (this.status !== "CONFIRMED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CANCELLED";
  }
}
```

Here `Enrollment` does not know how `SeatInventory` tracks reserved seats; `SeatInventory` does not mutate `Enrollment.status`.

**Example limitation:** calling `Enrollment.confirm()` arbitrarily can still produce `CONFIRMED` without a seat. Therefore, these two standalone classes do not protect **the full cross-object invariant**. Orchestration and method-call authority must be designed so all valid paths go through a consistent flow. In languages/systems supporting stronger aggregate boundaries, a unified aggregate API can be chosen instead of exposing free-standing methods.

## 8. Orchestrating in One Clear Place of Responsibility

An **EnrollmentSeatCoordinator** can coordinate both objects at the **public contract** level without touching private fields.

```ts
class EnrollmentSeatCoordinator {
  confirm(
    enrollment: Enrollment,
    inventory: SeatInventory
  ): void {
    if (enrollment.courseId !== inventory.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (enrollment.getStatus() !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    inventory.reserve({
      id: enrollment.id,
      courseId: enrollment.courseId
    });
    enrollment.confirm();
  }

  cancel(
    enrollment: Enrollment,
    inventory: SeatInventory
  ): void {
    if (enrollment.courseId !== inventory.courseId) {
      throw new Error("COURSE_MISMATCH");
    }
    if (enrollment.getStatus() !== "CONFIRMED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    inventory.release({
      id: enrollment.id,
      courseId: enrollment.courseId
    });
    enrollment.cancel();
  }
}
```

In a **single-threaded, synchronous, in-memory** model, this code illustrates responsibility boundaries: one place decides the flow and two objects protect their respective state.

**Do not infer that this code guarantees production atomicity.** If either operation involves a DB or network, the two steps might not commit together; if multiple requests compete for the last seat, checking and updating must occur under proper **transactions/locking/constraints**.

### Diagram after separating responsibilities

```mermaid
flowchart TD
    APP["Application/EnrollmentSeatCoordinator"] -->|"confirm(), cancel()"| ENR["Enrollment: status"]
    APP -->|"reserve(), release()"| INV["SeatInventory: reservations + capacity"]
    ENR --> ES["Enrollment status snapshot"]
    INV --> IS["Inventory snapshot"]
    APP --> TX["Transaction boundary when persisting"]
```

Neither class **needs to know how the other stores state**. Business coupling still exists in the coordinator because the two actions must happen together; that is **intentional coupling where orchestration authority lives**, not Inappropriate Intimacy between objects.

### Will the coordinator become a God Class?

Possibly, if it gradually accumulates all payment, email, reporting, tuition pricing, authorization, scheduling, and persistence rules. Therefore, the coordinator should:

- Coordinate strictly the seat reserve/release **use case**.
- Use named operations on each domain object.
- Avoid accessing DB/SDK details when appropriate ports exist.
- Avoid duplicating internal rules of `SeatInventory`.
- Not be used as a sprawling "manager" for every feature.

A small coordinating class is not a flaw; **an all-knowing coordinator class** is what warrants review.

## 9. Atomicity and Concurrency: What Move Method Does Not Solve Alone

Suppose **one seat** remains and two requests simultaneously confirm two different enrollments.

If each request loads a `SeatInventory` copy with `remaining = 1`, both can call `reserve` on their own copy and save successfully without conditional DB updates. **Overbooking** can happen despite well-encapsulated code.

Moreover, if the DB saves the reservation while saving Enrollment status fails, data can **drift out of sync**. A design worth considering:

1. Start a transaction with the appropriate scope.
2. Load/lock or conditionally update inventory requiring **seats remaining**.
3. Verify the enrollment matches the course and is in a valid state.
4. Write the reservation and confirmed status **in the same transaction** if they share a transactional store.
5. Commit when both updates succeed; rollback on failure.
6. Use unique constraints/idempotency keys and handle retries per contract.

### Storage-layer pseudocode

```ts
// Design pseudocode: not an existing API.
async function confirmEnrollmentInTransaction(
  enrollmentId: string
): Promise<void> {
  await unitOfWork.transaction(async tx => {
    const enrollment = await tx.enrollments.loadForUpdate(
      enrollmentId
    );
    const inventory = await tx.inventories.loadForUpdate(
      enrollment.courseId
    );

    coordinator.confirm(enrollment, inventory);

    await tx.inventories.save(inventory);
    await tx.enrollments.save(enrollment);
  });
}
```

You must check **lock ordering, isolation level, optimistic/pessimistic locking, unique constraints, retries, and transaction limits** for the actual storage engine. If the two domain objects belong to **two independent services/databases**, a local transaction cannot cover both; you may need sagas, outbox, idempotency, and explicit compensation.

**Improving class boundaries does not replace data-consistency design.** This is a vital limitation of any Inappropriate Intimacy refactoring involving persisted state.

## 10. Handling a Truly Shared Boundary: Aggregate or Coordinator?

There is no single mandatory choice. Choose based on **data ownership, consistency boundaries, and lifecycles**.

| Context | Options to consider | Trade-offs |
| --- | --- | --- |
| Enrollment and reservation are always one small unit, same transaction and lifecycle | Merge state or use an **aggregate** guarding one unified action | Aggregate may grow large; check whether capacity is shared across many enrollments |
| Inventory manages a resource shared across many enrollments | Keep **SeatInventory** separate with a coordinator/application service | Must enforce cross-object consistency |
| Two independent systems manage enrollment status and course seats | Ports/contracts, events/sagas, and controlled compensation | Eventual consistency and more complex error handling |
| Two classes were split only due to naming history, sharing one lifecycle and one owner | Consider **Merge Classes** | Reduces indirection but increases class size |
| A policy only uses a few values from both classes without owning state | **Pure domain policy** accepting narrow inputs | Does not solve updates/transactions on its own |
| Only one method constantly queries fields of the other class | **Move Method** or **Hide Delegate** when responsibility matches | Can create reverse dependency if moved wrongly |

### When not to merge Enrollment and SeatInventory

A course inventory serves **many enrollments**, can be adjusted by administrators, syncs with class schedules, and controls course-wide capacity. Merging inventory into **each** Enrollment would create multiple copies of capacity data and state-drift/race risks.

Conversely, if a "helper class" merely holds a subset of fields of **a single Enrollment**, is created/destroyed with it, and has no independent callers, folding it into a single aggregate may make sense.

**Deciding question:** do the two classes represent **two real business responsibilities**, or two halves of a single responsibility split arbitrarily?

## 11. Applicable Refactoring Techniques

| Verified symptom | Technique to consider | What to avoid |
| --- | --- | --- |
| Class A directly mutates multiple fields of B to perform one action | **Encapsulate Field** + meaningful operation on B | Only adding `setX()`, `setY()` without guarding invariants |
| An external method reads B's data deeply to decide mostly about B | **Move Method** to B if B truly owns the rule | Mechanically moving I/O or A's data into B |
| A traverses `B.getC().getD().getState()` chains | **Hide Delegate** or purpose-built API | Creating pointless forwarding wrappers for every getter |
| Two classes share a group of data with the same lifetime | **Move Field / Extract Class / Merge Classes** by ownership | Merging solely due to high co-change |
| A and B check the same conditions | **Extract Function/Domain Policy** if it is the same rule | Combining policies that only look syntactically similar |
| Two entities must change consistently | **Application Service/Coordinator + transaction** | Assuming adding a coordinator guarantees atomicity |
| Two classes reference each other across module imports | **Dependency inversion/ports** when real boundaries exist | Creating excessive interfaces "for flexibility" |
| A class uses another's fields purely to format output | **Mapper/Presenter** | Moving UI formatting into domain entities to remove dependencies |

These are **cause-based options**, not a checklist to apply all at once in a single refactoring.

## 12. Do Not Let Getters/Setters Hide Internal Dependence

Compare two versions:

```ts
// Version 1: direct field mutation.
inventory.remainingSeats -= 1;
inventory.reservedEnrollmentIds.add(enrollment.id);
```

```ts
// Version 2: wrapped with setters, yet still exposes the procedure.
inventory.setRemainingSeats(
  inventory.getRemainingSeats() - 1
);
inventory.getReservedEnrollmentIds().add(enrollment.id);
```

Version 2 **does not solve** the problem. Callers still know there are two fields, the update order, the count condition, and the Set structure.

A better API might be:

```ts
inventory.reserve({
  id: enrollment.id,
  courseId: enrollment.courseId
});
```

This is a business-meaningful operation. Its internals can be changed without forcing callers to know how reservations are stored.

Similarly, an API returning `getReservedEnrollmentIds(): Set<string>` can accidentally let callers mutate state directly. If reads are needed, return an **appropriate read-only snapshot** or a narrower query result instead of exposing mutable references.

**Inappropriate intimacy is often sustained by exposing too many details**, not necessarily by the `public` keyword itself.

## 13. Another Form: Message Chains and Deep Structure Reads

Inappropriate Intimacy does not always involve two classes mutating each other directly. One class may repeatedly walk an object chain:

```ts
const timezone =
  enrollment.getCourse()
    .getSchedule()
    .getLocation()
    .getTimezone();
```

If `EnrollmentFormatter` has to know the path `Course → Schedule → Location → Timezone`, any change in schedule storage can force formatter edits. This signals **Message Chains** and **Feature Envy**.

You might consider:

```ts
const timezone = courseSchedule.getTimezoneFor(
  enrollment.courseId
);
```

or create a narrow **projection**:

```ts
type EnrollmentDisplayData = Readonly<{
  courseTitle: string;
  timezone: string;
  startsAtUtcMs: number;
}>;
```

The point is not to always add `getTimezone()` to every class along the chain; a **clearly contracted query/presenter** can be better when the need belongs strictly to the UI.

Conversely, accessing a nested DTO following a stable schema at the adapter layer can be completely valid. When translating partner payloads, the adapter **needs to understand the payload structure**; that differs from a domain entity depending on another entity's private state.

## 14. When Is Two Classes Changing Together Entirely Reasonable?

Sometimes it is. Classify before calling it a smell.

### 14.1. Client and adapter implementing a versioned contract

`PaymentGatewayPort` and `VendorPaymentAdapter` may change together when **the system's own payment contract changes**. That is an intentional change. A smell is clearer if the domain must know internal vendor errors, SDK field names, or vendor-specific retry rules.

### 14.2. Schema and mapper must remain compatible

A DTO and mapper often change together when the **schema changes**. This is an intentional dependency. Protect it with contract tests and versioning, rather than automatically merging the DTO into the mapper.

### 14.3. Aggregate and repository

When a domain entity gains a persisted field, repository mapping may need updating. That is a reasonable storage-contract relationship. It warrants investigation if the entity emits SQL directly or the repository has to replicate complex business rules belonging to the entity.

### 14.4. Two implementations of a shared contract

An interface and an implementation can change together when a new capability is confirmed. Do not conclude "bad design" just because a commit touches both; examine the **intent of the change**.

### 14.5. Justified domain collaboration

Enrollment and SeatInventory have a real relationship: a confirmation may need to reserve a seat. They **must collaborate**, yet they do not need to read and mutate **each other's internal details**.

**Good boundaries do not eliminate all dependencies; they make dependencies meaningful, verifiable, and less prone to cascading.**

## 15. Distinguishing from Related Code Smells

| Smell | Focus | Connection to overly intimate pairs |
| --- | --- | --- |
| **Inappropriate Intimacy** | Two components know too many internal details of each other | Every implementation change forces edits on the other side |
| **Feature Envy** | A method cares more about another object's data/behavior than its own | Can be a **one-way** symptom of intimacy |
| **Shotgun Surgery** | A small change requires edits in many places | Overly intimate pairs can be a cause, though not the only one |
| **Duplicate Code** | Similar logic or the same rule is copied | Both classes may repeat checks on the same invariant |
| **Large Class** | Too many responsibilities in one class | Merging paired classes indiscriminately can create a Large Class |
| **Data Class** | Class holds data but lacks proper invariant protection | Callers mutating public fields increase intimacy |
| **Message Chains** | Callers step through many objects | Often exposes a class's internal structure |
| **Divergent Change** | One class changes for many unrelated reasons | May need to split responsibilities before Move Method |
| **Circular Dependency** | Modules depend on each other cyclically | May be a technical artifact; sometimes only type imports, not necessarily a domain flaw |

**Do not name a smell and default to one technique.** Explain the risk mechanism: leaked mutation authority, scattered invariants, internal-driven co-change, or unclear lifecycles.

## 16. Testing Before Refactoring a Paired Couple

Before shifting responsibilities, build tests around **committed behavior**, not just private-field snapshots.

### 16.1. Illustrative behavior matrix

| Enrollment state | Inventory | Operation | Expectation |
| --- | --- | --- | --- |
| PENDING | One seat left | Confirm | CONFIRMED, 0 seats left, 1 reservation |
| PENDING | Out of seats | Confirm | Error `NO_AVAILABLE_SEATS`, no state change |
| CONFIRMED | ID already reserved | Confirm again | Error or idempotent per contract, no extra seat reserved |
| CONFIRMED | ID already reserved | Cancel | CANCELLED, seat returned, reservation removed |
| CANCELLED | Seat already returned | Cancel again | Do not increment seat count a second time |
| PENDING | Inventory of another course | Confirm | Error `COURSE_MISMATCH`, unchanged |
| CONFIRMED | Reservation unexpectedly missing | Cancel | Contract error; do not wrongly increment seats |

The example chooses **throwing errors** on certain repeated calls. If the system requires **idempotency**, tests must verify that alternative behavior rather than treating throwing as a universal rule.

### 16.2. Unit tests for coordination

```ts
// Pseudocode in Jest/Vitest style.
test("confirm reserves one seat for matching course", () => {
  const enrollment = new Enrollment("ENR-1", "COURSE-1");
  const inventory = new SeatInventory("COURSE-1", 1);
  const coordinator = new EnrollmentSeatCoordinator();

  coordinator.confirm(enrollment, inventory);

  expect(enrollment.getStatus()).toBe("CONFIRMED");
  expect(inventory.snapshot()).toEqual({
    courseId: "COURSE-1",
    remainingSeats: 0,
    reservedCount: 1
  });
});

test("does not confirm when no seats remain", () => {
  const enrollment = new Enrollment("ENR-2", "COURSE-1");
  const inventory = new SeatInventory("COURSE-1", 0);
  const coordinator = new EnrollmentSeatCoordinator();

  expect(() => coordinator.confirm(enrollment, inventory))
    .toThrow("NO_AVAILABLE_SEATS");

  expect(enrollment.getStatus()).toBe("PENDING");
  expect(inventory.snapshot().remainingSeats).toBe(0);
});
```

### 16.3. Cancellation and double-release prevention tests

```ts
test("cancel returns the seat only once", () => {
  const enrollment = new Enrollment("ENR-3", "COURSE-1");
  const inventory = new SeatInventory("COURSE-1", 1);
  const coordinator = new EnrollmentSeatCoordinator();

  coordinator.confirm(enrollment, inventory);
  coordinator.cancel(enrollment, inventory);

  expect(enrollment.getStatus()).toBe("CANCELLED");
  expect(inventory.snapshot().remainingSeats).toBe(1);
  expect(inventory.snapshot().reservedCount).toBe(0);

  expect(() => coordinator.cancel(enrollment, inventory))
    .toThrow("INVALID_ENROLLMENT_STATE");
  expect(inventory.snapshot().remainingSeats).toBe(1);
});
```

### 16.4. Integration tests for transactions and concurrency

The unit tests above **do not** prove DB updates are safe when multiple requests race to confirm the last seat. You need integration tests with real transaction mechanisms:

- Two requests competing for one seat: only **one** may succeed per contract.
- If saving inventory succeeds while saving enrollment fails, **no half-done data** remains if the transaction must be atomic.
- Retrying after a timeout does not reserve two seats for the same enrollment.
- Reservation unique constraints cannot be bypassed.
- Two different courses do not accidentally share inventory.
- Reading state after commit reflects a consistent outcome.

Do not use an in-memory fake to draw conclusions about database race conditions. **Test at the layer that owns the invariant.**

## 17. Step-by-Step Refactoring to Avoid Unintended Behavior Changes

A small, reviewable path:

1. **Lock down the supported contract.** Write out the state table and confirm/cancel paths, distinguishing existing bugs from desired behavior.
2. **Find all field read/write sites.** Include controllers, jobs, persistence mappers, test helpers, and external consumers if any.
3. **Document invariants and owners.** Inventory owns reservations/capacity; Enrollment owns status; workflow owns coordination.
4. **Add characterization/contract tests.** Cover success, error, repeat, and critical data-inconsistency paths.
5. **Add meaningful behavioral APIs.** For instance `reserve` and `release` on inventory, without rushing to delete old callers yet.
6. **Migrate callers to the new API in small scopes.** Use temporary adapters/delegation if compatibility is needed.
7. **Centralize business coordination.** Ensure all use cases pass through a consistent boundary; leave no backdoor direct writes.
8. **Close fields / remove generic setters.** Only after callers have migrated and contracts are verified.
9. **Verify persistence, transactions, and rollbacks.** Object refactoring does not automatically guarantee persisted data consistency.
10. **Run tests / review diff / re-evaluate coupling.** Are fewer places affected when one class's internals change? Did a new God Class emerge?

If there is a **public API used by external clients**, removing setters or changing signatures is a **breaking change**. Proper compatibility/deprecation workflows are needed rather than editing internal code and assuming safety.

### Distinguishing refactoring from bug fixes

If the old version allowed `CONFIRMED` enrollments without a reserved seat, switching to require a seat reservation is a **behavior change**, even if business-correct. Confirm the rule, write expected-behavior tests, and call it out clearly in the PR. Do not claim "behavior-preserving refactoring" while fixing an observable state bug.

## 18. Metrics and Signals to Evaluate Improvement

There is no absolute threshold proving two classes are too intimate, yet these signals help:

| Signal | What to look at | Caveat |
| --- | --- | --- |
| **Sites reading/writing the other's state** | Count field/collection accesses and depth | A valid adapter may need to read many fields |
| **Bidirectional dependencies** | Import/call graph and ownership | Type-only imports or mappings are not automatically flaws |
| **Meaningful co-change** | Read commits tied to real changes, excluding formatting/migrations | Correlation does not prove causation |
| **Duplicated invariants** | How many places check the same status or capacity rules | Checks at multiple boundaries may exist for safety |
| **Public setters on critical state** | Assess ability to bypass guards | ORMs or serialization may require special APIs |
| **Review and comprehension time** | Must you open both classes to understand one operation? | Depends on familiarity with the domain |
| **Test setup coupling** | Does test A need to construct all of B's internals? | Valid integration tests still need multiple objects |
| **Out-of-sync bugs** | Bugs from editing only one place, partial updates, or races | Root cause must be confirmed, not guessed |
| **Change blast radius post-refactor** | Does changing inventory internals force editing enrollment? | Changing a shared contract can still require editing both |

The goal is not "fewer imports at any cost". The goal is **reducing dependence on frequently changing internals**, placing invariants on the right owners, and making contracts clearer.

## 19. Over-Corrections to Avoid

### 19.1. Merging two classes solely due to high co-change

If SeatInventory is a shared resource for hundreds of Enrollments, merging it into one Enrollment would **duplicate capacity**. Analyze aggregate boundaries instead of chasing commit counts.

### 19.2. Moving all methods to the other class

A class that initially held only data can become a **Large Class** owning pricing, persistence, notifications, seat management, and reporting. Move Method is appropriate only when a method **genuinely belongs** to the receiving object.

### 19.3. Wrapping every field in getters/setters

If callers still know when to call `setRemaining`, `addReservation`, and `setConfirmed`, behavioral boundaries remain exposed. Prefer a business operation with a clear contract and consistent coordination.

### 19.4. Creating a "Manager" that knows all internals of both classes

An `EnrollmentInventoryManager` that reads every private field through dozens of getters and makes decisions itself merely **moves Inappropriate Intimacy** into a third class. A true coordinator **calls meaningful behaviors**, rather than taking over every object's internal logic.

### 19.5. Mechanically adding interfaces for every call

DIP/ports help when there is a boundary to isolate, such as repositories or external services. Creating `IEnrollmentStatusGetter`, `IInventorySetWrapper`, and factories just to wrap data does not automatically improve design. This can become **Premature Generalization**.

### 19.6. Believing unit tests suffice for concurrency

Unit tests on two in-memory objects do not replace DB transactions and unique constraints. Fixing coupling may require architectural decisions on **consistency**, yet do not silently implement large storage changes when the task only scopes refactoring.

### 19.7. Removing a check at one layer because "it's already checked elsewhere"

Duplicate checks sometimes serve **two different trust boundaries**: API input validation vs. domain invariants. Do not delete a needed guard just because the same condition appears twice. Identify which is the **source of guarantees** and which validates untrusted input.

## 20. Code Review Process for Diagnosing Inappropriate Intimacy

```mermaid
flowchart TD
    A["Spot two classes continually reading/writing each other's internals"] --> B["Map dependencies and state mutation sites"]
    B --> C["Read contracts, owners, lifecycles, and transactions"]
    C --> D{"Depends on internals or public behavior?"}
    D -- "Meaningful behavior" --> E["Verify intentional coupling; may keep"]
    D -- "Internal details" --> F["Identify invariants and co-change risk"]
    D -- "Unclear" --> G["Verify callers, commits, tests, data, and owners"]
    G --> C
    F --> H["Choose owner + meaningful API + coordination point"]
    H --> I["Lock behavior with tests and check transactions"]
    I --> J["Small refactors, reduce direct access"]
    J --> K["Re-measure co-change, responsibilities, and maintainability"]
```

A short checklist:

- [ ] Is there evidence A knows B's private structure or state **and vice versa**?
- [ ] Do calls between A and B use **public behavior** or manipulate field/getter chains?
- [ ] Have **business co-changes** been distinguished from internal/formatting co-changes?
- [ ] Is an invariant checked or mutated in multiple places?
- [ ] Have state ownership and transactions been clarified?
- [ ] Are there external callers/consumers or data mappings needing compatibility?
- [ ] Are there tests covering state transitions, partial failures, idempotency, and concurrency where relevant?
- [ ] Does refactoring reduce dependence on details without creating a God Class or unnecessary abstractions?

### Pull-request decision template

```text
Class pair: [...]
Concrete signs:
  A reads/writes B's internals at [...]
  B reads/writes A's internals at [...]

Business contract:
  [...]

Invariants and owners:
  - A: [...]
  - B: [...]
  - Workflow/transaction: [...]

Co-change evidence:
  [meaningful commits/change requests; exclude formatting]

Approach:
  [keep collaboration / encapsulate / Move Method /
   policy / coordinator / conditional merge]

What remains unchanged:
  [APIs, errors, persistence, side effects, ordering if needed]

Tests:
  [unit, characterization, integration, contract, concurrency]

Unverified items:
  [...]
```

## 21. Hands-On Exercise: Class Schedule and Attendance Knowing Too Much About Each Other

A system has the following two classes:

```ts
class CourseSession {
  public startsAtUtcMs: number;
  public endsAtUtcMs: number;
  public attendanceClosed = false;

  constructor(
    public readonly id: string,
    startsAtUtcMs: number,
    endsAtUtcMs: number
  ) {
    this.startsAtUtcMs = startsAtUtcMs;
    this.endsAtUtcMs = endsAtUtcMs;
  }

  reschedule(
    tracker: AttendanceTracker,
    newStart: number,
    newEnd: number
  ): void {
    this.startsAtUtcMs = newStart;
    this.endsAtUtcMs = newEnd;

    // CourseSession knows exactly where tracker stores the window.
    tracker.windowStartUtcMs = newStart;
    tracker.windowEndUtcMs = newEnd;
  }
}

class AttendanceTracker {
  public windowStartUtcMs: number;
  public windowEndUtcMs: number;

  constructor(
    startUtcMs: number,
    endUtcMs: number
  ) {
    this.windowStartUtcMs = startUtcMs;
    this.windowEndUtcMs = endUtcMs;
  }

  canCheckIn(
    session: CourseSession,
    nowUtcMs: number
  ): boolean {
    // Tracker deeply reads and depends on three session fields.
    return !session.attendanceClosed
      && nowUtcMs >= session.startsAtUtcMs
      && nowUtcMs < session.endsAtUtcMs
      && nowUtcMs >= this.windowStartUtcMs
      && nowUtcMs < this.windowEndUtcMs;
  }
}
```

This code deliberately contains issues. It lacks timestamp validation, ownership, transactions, or policies for rescheduling after learners have already checked in.

### Questions

1. **Identify the bidirectional dependency paths.** Which internal fields of AttendanceTracker does CourseSession know? Which fields of CourseSession does AttendanceTracker know?
2. **Find unclear invariants:** `startsAt < endsAt`, check-in window, attendance-closed flag, and reschedule permissions.
3. **Construct a co-change scenario:** if check-in is allowed 10 minutes early, which places might need edits?
4. **Determine ownership:** should the attendance window belong to Session, AttendancePolicy, or a separate workflow? State the evidence to verify.
5. **Propose meaningful APIs** instead of `tracker.windowStartUtcMs = ...` and getter chains.
6. **If the check-in window always equals the class schedule**, why can storing two copies drift? Can it be derived from a single source of truth?
7. **If the check-in window can open early/close late independently**, why shouldn't AttendanceTracker be deleted automatically?
8. **Design tests:** before start, at exact start, at exact end, closed session, reschedule, and historical data.
9. **State transaction risks:** if saving the class schedule succeeds while updating tracker fails, what must be done?
10. **Make a conditional decision:** when should you use Move Method, create a policy or coordinator, and when should you keep two independent classes?

### Reference hints

- `CourseSession.reschedule` directly writes **two fields inside AttendanceTracker**; `AttendanceTracker.canCheckIn` reads **detailed fields of CourseSession**. This signals a bidirectional internal dependency.
- If the check-in window must always match the class schedule, storing two sets of timestamps may be **redundant data**. In that case, a policy reading **one authoritative time source** may fit better.
- If the check-in window has early-open/late-close rules or is administered independently, AttendanceTracker has reason to own its own state. Clarify the contract rather than deleting the class just because timestamps match.
- Boundary tests must distinguish `now == start`, `now == end`, closed sessions, and schedules changing between reads.
- When a DB or events are involved, define **transactions or consistent update mechanisms**; switching getters to methods does not solve partial saves.
- If `canCheckIn` only needs one status and one time window owned by CourseSession, Move Method may be reasonable. If attendance has independently versioned policies, an **AttendancePolicy** with explicit inputs may be better.
- Never conclude with a blanket rule "two classes changing together should merge"; explain **reasons to change, data ownership, and consistency limits**.

## 22. Key Takeaways

**Inappropriate Intimacy does not mean two classes may not communicate.** The problem is that they **know too much about how each other organizes and mutates internals**, to the point where responsibility boundaries no longer hide complexity.

The key signal to spot is **paired classes frequently changing together because they depend on each other's details**, not merely because they participate in the same business requirement.

Before choosing a refactoring, ask:

1. **Does changing A's internals while preserving its contract force B to change?**
2. **Do A and B directly read/write fields and invariants that the other ought to manage?**
3. **At which transaction boundary must a cross-object invariant be protected?**
4. **Do tests and co-change history show this is a real maintenance pain point?**
5. **Does the fix keep two distinct responsibilities intact, or push everything into a new "manager"/God Class?**

Good refactoring usually means **reducing knowledge of internals**, providing meaningful business APIs, placing invariants on the right owners, and orchestrating actions that must move together in one controlled spot. The goal is **more predictable changes, fewer mismatches, and testability**, rather than forcing class, method, or dependency counts to an arbitrary number.
