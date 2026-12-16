# Avoiding Mechanically Adding Business Methods to Every Data Type

## Lesson Objectives

In the **Data Class** chapter, a common symptom is a class containing only fields, constructors, getters, and setters, while business rules tied to those fields sit scattered across other functions. When an invariant changes, developers may have to edit multiple places or accidentally bypass state validation.

However, **not every data-only type is a code smell**. DTOs, commands, event payloads, persistence records, read models, and many value records are designed to **transport or represent data**; they do not necessarily need business methods. Forcing every data type to carry behavior just to seem “more object-oriented” can introduce **Feature Envy, Large Class, inverted dependencies**, or unnecessary abstractions.

This lesson focuses on the skill of **avoiding mechanically adding business methods to every data type**. Within the scope of recognizing code smells—Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, and related signs—we will use **context, invariant ownership, tests, change history, and metrics** to decide where behavior belongs and where pure data types should stay.

After this lesson, you will be able to:

- Distinguish a **problematic Data Class** from a **purposeful data carrier**.
- Identify who should **own rules, state, and authority to mutate data**.
- Recognize when logic placed outside an object scatters invariants, and when moving logic into an object increases coupling instead.
- Choose conditionally among **Move Method**, **Encapsulate Field**, **Extract Class**, **value objects**, **pure functions/policies**, or **keeping DTOs/records intact**.
- Design tests protecting behavior, state, serialization, and inter-layer contracts during refactoring.
- Present a design decision grounded in evidence rather than the slogan “data must always have methods.”

## 1. What Is a Data Class? Why Must Context Be Checked?

A **Data Class** in the code-smell sense is typically a class that exposes public fields, or provides getters/setters for nearly every field, yet **does not hold the behaviors and invariants tightly coupled to its data**. Other components read multiple fields, make decisions themselves, and then modify that class's state.

Example:

```ts
class Membership {
  constructor(
    public tier: "STANDARD" | "PREMIUM",
    public points: number
  ) {}
}

// Upgrade rules are written independently in multiple places.
function upgradeMembership(membership: Membership) {
  if (membership.points >= 1_000) {
    membership.tier = "PREMIUM";
  }
}
```

If the system requires “PREMIUM tier must be determined by points and current policy,” allowing every caller to change `tier` directly can break **the invariant between `tier` and `points`**. The `Membership` class is not protecting the state it represents.

By contrast, with a DTO:

```ts
type MembershipResponse = Readonly<{
  tier: "STANDARD" | "PREMIUM";
  points: number;
}>;
```

its job is solely returning data for an API. Lacking `upgrade()` or `calculateTier()` is not a flaw. **A response object has no authority to upgrade a customer's membership tier.**

### Distinguishing “Holding Data” from “Owning Behavior”

| Question | Data Class worth investigating | Usually reasonable data carrier |
| --- | --- | --- |
| What does the data represent? | An entity with a lifecycle and business invariants | A snapshot, command, event, record, or projection |
| Who is allowed to mutate? | Many callers mutate directly, rules scattered | The data-owning layer produces a new validated value |
| Who decides validity? | Each caller checks in its own way | Contracts can be guarded at the boundary/domain service |
| Is business domain behavior needed? | Yes, bound directly to owned state | Possibly not; this type serves data exchange/reading |
| What if methods are added here? | Can centralize invariants and reduce dependencies | Can misplace responsibility or pull I/O into DTOs |

**A class with only getters/setters is not automatically bad; a class with many methods is not automatically good.** Determine the object's architectural role and the business obligations it must fulfill.

## 2. Data Types That Should Usually Stay Simple

There are many legitimate reasons to use data-only types:

| Data type | Primary role | Why business methods are not necessarily needed |
| --- | --- | --- |
| **DTO / API response** | Represents the exchange contract with clients | Adding behavior can couple presentation to domain or I/O |
| **Command / input record** | Passes a request into a use case | Checking permissions and executing use cases do not necessarily belong on the record |
| **Domain event payload** | Stores facts that already occurred | Events should be clear and version-stable; they should not re-run transactions |
| **Persistence row / ORM mapping** | Maps stored data | Schema, lazy loading, and ORM lifecycles do not always match domain entities |
| **Read model / query projection** | Serves queries and display | Usually does not own state-mutation logic |
| **Simple immutable value record** | Carries a meaningful group of values | If no separate behavioral rules exist yet, a type/record may suffice |
| **Data for pure algorithms** | Inputs/outputs of calculations | Pure functions can be easier to test and reuse than forcing objects to hold all logic |

For example, storing `OrderPaidEvent` as:

```ts
type OrderPaidEvent = Readonly<{
  eventId: string;
  orderId: string;
  paidAmountVnd: number;
  occurredAtUtcMs: number;
  schemaVersion: 1;
}>;
```

can be excellent design: the event describes **a fact that happened** and should not contain `chargeAgain()` or `sendEmail()`. Those actions belong to event handlers and separate contracts. If schema validation is desired, validate at publishing/receiving boundaries rather than forcing the payload to act as an application service.

**Code smell signs emerge when responsibilities and invariants are scattered**, not when a data type lacks methods.

## 3. Running Example: Course Enrollment Record

Suppose an online learning platform supports these features:

- Previewing payable tuition.
- Recording payment and updating enrollment status.
- Returning enrollment data via an API.
- Displaying tuition in reports.

Confirmed illustrative policy:

1. `COMMUNITY` courses have payable tuition of **0 VND**.
2. `REGULAR` courses for `PREMIUM` learners receive a **10%** discount off base tuition.
3. `REGULAR` courses for `STANDARD` learners pay base tuition.
4. A `PENDING` enrollment transitions to `CONFIRMED` only when **payment outcome has been verified by the orchestration layer**.
5. When recording `CONFIRMED` status, the confirmed amount and timestamp must be recorded **consistently**.
6. Monetary amounts in the example are whole VND. Real-world rounding rules and data bounds must be confirmed with the business.

We start with a field-only record:

```ts
type MembershipTier = "STANDARD" | "PREMIUM";
type CourseType = "REGULAR" | "COMMUNITY";
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type EnrollmentRecord = {
  id: string;
  courseType: CourseType;
  membershipTier: MembershipTier;
  baseFeeVnd: number;
  status: EnrollmentStatus;
  confirmedAtUtcMs: number | null;
  paidAmountVnd: number | null;
};
```

`EnrollmentRecord` itself is not yet a smell: it could be data loaded from a repository, data for reports, or a snapshot. Problems arise if multiple places **treat this record as the business subject yet mutate it arbitrarily**.

### 3.1. Two Places Computing the Same Pricing Rule

```ts
function previewEnrollmentFee(record: EnrollmentRecord): number {
  if (record.courseType === "COMMUNITY") {
    return 0;
  }
  return record.membershipTier === "PREMIUM"
    ? Math.round(record.baseFeeVnd * 0.9)
    : record.baseFeeVnd;
}

function enrollmentFeeForReceipt(record: EnrollmentRecord): number {
  if (record.courseType === "COMMUNITY") {
    return 0;
  }
  return record.membershipTier === "PREMIUM"
    ? Math.round(record.baseFeeVnd * 0.9)
    : record.baseFeeVnd;
}
```

This may be **Duplicate Code** if both paths genuinely must apply the same policy version. When the PREMIUM discount changes, updating only one spot causes preview prices and receipts to diverge.

Yet **you cannot conclude solely by looking at the two formulas**. Receipts might be historical snapshots under older policy versions; if so, recalculating at current rates would be wrong. Verify how receipts are generated and handle historical data before sharing a policy.

### 3.2. Places Mutating State Arbitrarily

```ts
function confirmInController(record: EnrollmentRecord) {
  record.status = "CONFIRMED";
  // Forgot to update confirmedAtUtcMs and paidAmountVnd.
}

function confirmInBackgroundJob(
  record: EnrollmentRecord,
  paidAmountVnd: number,
  nowUtcMs: number
) {
  record.paidAmountVnd = paidAmountVnd;
  record.confirmedAtUtcMs = nowUtcMs;
  record.status = "CONFIRMED";
}
```

If this is how components manage **business state**, inconsistent updates are a far stronger signal than “the class only has data.” We need one owner for state-transition rules rather than making every caller remember three assignments.

### 3.3. Two Kinds of Problems, Not Necessarily One Solution

| Problem | Evidence | Candidate remedy |
| --- | --- | --- |
| Tuition formula duplicated in preview and receipt | Shares the same policy or version to apply | Pure function/policy or versioned policy, **not forced** onto `EnrollmentRecord` |
| Inconsistent state updates | Components directly mutate multiple related fields | Move state-transition guard operations into an **appropriate domain entity/aggregate** |
| Record used for API/reporting | Serves data presentation | Keep DTO/read model as data; do not add state-mutating methods |
| External function accesses many fields | Possible Feature Envy | Determine rule ownership before calling Move Method |

**An object does not need to own every behavior that mentions its data.** Some behaviors belong in entities, some in policies, and some in application services or adapters.

## 4. Diagnosing by Invariant Ownership

To know whether logic belongs inside a data class, ask: **What must always be true when state changes, and who has the information and authority to enforce it?**

In the enrollment example:

| Rule / invariant | Data needed | Potentially reasonable owner | Why |
| --- | --- | --- | --- |
| Only transition `PENDING` → `CONFIRMED` in valid cases | Current enrollment status | Domain entity/aggregate | Rule ties directly to internal lifecycle |
| When `CONFIRMED`, have timestamp and confirmed amount | Status, amount, timestamp | Domain entity/aggregate | Fields must change together consistently |
| PREMIUM tuition gets 10% off | Course type, learner tier, price | Domain policy/pure function | Rule can serve preview and checkout without I/O |
| Payment gateway actually confirms capture | Gateway result, idempotency, order | Application service and adapter | Entity should not make network calls |
| Return API data | Fields exposed per schema | DTO/presenter | Exchange output does not own business mutation |
| Generate notification email | Event/status, template, channel | Notification component | Do not make enrollment entity know email SDKs |

Responsibility flow can be visualized as:

```mermaid
flowchart TD
    API["API / Command"] --> APP["Enrollment application service"]
    APP --> POLICY["Pricing policy: pure function"]
    APP --> GATEWAY["Payment port / adapter"]
    APP --> ENTITY["Enrollment entity: state invariants"]
    ENTITY --> SNAP["Enrollment snapshot / DTO"]
    APP --> REPO["Repository / persistence mapping"]
    REPO --> ROW["Enrollment record"]
    SNAP --> VIEW["API response / read model"]
```

The diagram is a **responsibility analysis tool**, not a mandatory architecture. In simple designs, some parts can be functions rather than classes. In complex designs, transactions, versions, and events may need additional components.

### Suspicious Signs of a Data Class

- Any caller can invoke `setStatus`, `setPaidAmount` without ordering or precondition checks.
- The same status-checking logic is duplicated across controllers, jobs, services, and batches.
- One invariant change requires editing **multiple places**.
- Bugs keep appearing because callers read data and decide themselves instead of sending **a meaningful request**.
- Getters return mutable collections letting callers alter internal data unbeknownst to the entity.
- A domain object is merely a field bag while all business methods live in a “manager” intimately familiar with every field.

Still, verify **object type and context**. These signs matter less if the object under review is merely an immutable read snapshot.

## 5. When Should Behavior Move into the State-Owning Object?

An operation is worth placing on a domain entity when it:

1. Needs to read/modify **multiple fields belonging to the same invariant**.
2. Has a name expressing **a business action** rather than a technical assignment.
3. Protects transition preconditions so callers do not have to re-remember rules.
4. Needs no direct dependency on HTTP, SQL, message brokers, or external SDKs.
5. Can be tested independently of infrastructure.
6. Represents a **reason to change matching the entity's role**, without cramming pricing, notifications, and reporting into the same class.

### Example: Moving State Transitions into an Entity

```ts
type EnrollmentState = "PENDING" | "CONFIRMED" | "CANCELLED";

type EnrollmentSnapshot = Readonly<{
  id: string;
  status: EnrollmentState;
  paidAmountVnd: number | null;
  confirmedAtUtcMs: number | null;
}>;

class Enrollment {
  private status: EnrollmentState = "PENDING";
  private paidAmountVnd: number | null = null;
  private confirmedAtUtcMs: number | null = null;

  constructor(readonly id: string) {}

  recordConfirmedPayment(
    amountVnd: number,
    confirmedAtUtcMs: number
  ): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
      throw new Error("INVALID_PAID_AMOUNT");
    }
    if (!Number.isFinite(confirmedAtUtcMs)) {
      throw new Error("INVALID_CONFIRMATION_TIME");
    }

    this.paidAmountVnd = amountVnd;
    this.confirmedAtUtcMs = confirmedAtUtcMs;
    this.status = "CONFIRMED";
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      status: this.status,
      paidAmountVnd: this.paidAmountVnd,
      confirmedAtUtcMs: this.confirmedAtUtcMs
    };
  }
}
```

In this example, the entity enforces that **fields change together and status matches**. `snapshot()` returns read-only data without allowing callers to directly mutate internal state.

**Important limitations:** `recordConfirmedPayment` does not prove the payment gateway actually collected funds. The application service layer must still verify gateway outcomes, idempotency, and persistence state before calling it. Cross-system invariants cannot be protected solely by one synchronous method inside an entity.

The snippet also **does not illustrate rehydrating the entity from a database** and handling existing states. Production systems need appropriate factories/hydration, legacy data protection, and optimistic locking/transactions where concurrency applies. Never replace an ORM entity directly with this class in a single PR without checking mapping and lifecycle.

### Why Not Just Add Three Setters?

```ts
enrollment.setPaidAmountVnd(amount);
enrollment.setConfirmedAtUtcMs(now);
enrollment.setStatus("CONFIRMED");
```

Three public setters still leave callers responsible for **ordering** and **consistency**. A business-named method such as `recordConfirmedPayment` groups synchronized updates into one conditional operation. Still, the method name must reflect **the true meaning of the event**; do not use “confirmed” to disguise an unverified update.

### Another Consideration: Immutable Domain Models

An entity does not have to be mutable. When an architecture relies on immutable values, pure functions can accept state and return **a validated new state**, which the persistence layer saves. Choosing between mutable entities and immutable state transitions depends on the language, transactions, concurrency, and coding style of the system. **Protecting invariants** is the true goal.

## 6. When Should You Not Add Business Methods to a Data Class?

There are cases where adding behavior makes the design worse.

### 6.1. DTOs and API Responses Only Express Data

```ts
type EnrollmentResponse = Readonly<{
  id: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  paidAmountVnd: number | null;
  confirmedAtUtcMs: number | null;
}>;
```

This is an **output contract**, not the place to confirm payments. Adding `confirmPayment()` to a DTO can couple the API model to the domain, producing a method that cannot run on the client or misleading readers into thinking mutating the response updates the system.

### 6.2. Events Are Facts, Not Re-executors of Business Logic

An `EnrollmentConfirmedEvent` should only provide confirmed facts per schema. Adding `sendWelcomeEmail()` or `refund()` to an event turns it into an infrastructure component with side effects. This easily causes lifecycle and retry bugs, especially when events are replayed.

### 6.3. Projections for Reporting

`EnrollmentReportRow` may contain `studentId`, `courseName`, `paidAmountVnd`, and `confirmedAtUtcMs`. It serves a read-only query and never needs `changeStatus()`. When a screen uses multiple DTOs, they do not have to be full domain objects.

### 6.4. Logic Not Belonging to a Single Object

A tuition rule may use data from **course, learner, and policy effective date**. Forcing it into `Student` or `Course` simply because each holds some fields can create **Feature Envy** or circular dependencies. A pure function/policy taking exact inputs can be clearer:

```ts
type EnrollmentPricingInput = Readonly<{
  baseFeeVnd: number;
  courseType: "REGULAR" | "COMMUNITY";
  membershipTier: "STANDARD" | "PREMIUM";
}>;

function calculateEnrollmentFeeVnd(
  input: EnrollmentPricingInput
): number {
  if (input.courseType === "COMMUNITY") {
    return 0;
  }
  return input.membershipTier === "PREMIUM"
    ? Math.round(input.baseFeeVnd * 0.9)
    : input.baseFeeVnd;
}
```

This code illustrates the **calculation mechanism**, assuming inputs are boundary-validated and the formula is business-confirmed. In production, verify monetary validation, rounding rules, effective dates, and policy versions. Do not sneak validation changes in as silent behavior changes during a pure refactoring.

### 6.5. Formatting Functions Serving Only Presentation

For instance, `formatCurrencyForLocale` may use `Intl.NumberFormat` and depend on UI locale. Placing it in the `Enrollment` domain entity forces the entity to know about browsers, locales, or display needs. It usually belongs in presentation/formatters, unless the formatting itself is a confirmed business domain rule.

## 7. Distinguishing “Tell, Don’t Ask” from “Put All Logic in Objects”

The **Tell, Don’t Ask** principle encourages asking an object to perform a valid action rather than reading all its internals to decide updates externally. Yet this rule does not mean every object must own every calculation using its data.

Compare:

| Situation | Potentially reasonable | Avoid |
| --- | --- | --- |
| Caller modifies three status fields to confirm | `enrollment.recordConfirmedPayment(...)` if entity owns invariants | Every service invoking three setters itself |
| UI needs to display an amount | `formatVnd(amount, locale)` in presentation | `Enrollment` accepting locales and formatting UI |
| Need fee calculated from multiple data sources | Pure `calculateEnrollmentFeeVnd(input)` | Pushing all of `Student`/`Course`/DB into an arbitrary object's method |
| Send email after payment | Handler/application service reacting to confirmed event | `Enrollment.sendEmail()` calling SDK |
| Need DB persistence | Repository/adapter holding persistence responsibility | Entity managing SQL or HTTP clients itself |

A simpler principle is: **move behavior near the authority able to protect invariants, without pulling every external concern into the same place**.

## 8. Avoiding Turning a Data Class into a Large Class After Refactoring

A mechanical reaction to Data Class is gradually adding every method spotted elsewhere:

```ts
class Enrollment {
  calculateTuition(): number { /* ... */ }
  sendReminderEmail(): Promise<void> { /* ... */ }
  exportCsv(): string { /* ... */ }
  updateDatabase(): Promise<void> { /* ... */ }
  calculateLoyaltyPoints(): number { /* ... */ }
  buildDashboardChart(): unknown { /* ... */ }
}
```

The result can be a **Large Class** with independent reasons to change: tuition policies, email content, persistence, loyalty points, and reporting. Though the object now has many methods, it becomes harder to maintain.

### Checking Responsibility Before Move Method

Build a table:

| Candidate method | Data needed | Reason to change | Location to consider |
| --- | --- | --- | --- |
| `confirmPayment` | Status, amount, timestamp | Enrollment lifecycle rules | Enrollment entity/aggregate |
| `calculateTuition` | Course type, membership tier, price, policy version | Pricing policy | Pricing policy/pure function, or entity if truly owned |
| `sendReminderEmail` | Notification content, channel, opt-in | Channels and campaigns | Notification service/handler |
| `exportCsv` | Data snapshot and report schema | Export formatting | Exporter/presentation |
| `updateDatabase` | ORM, transactions, SQL | Storage infrastructure | Repository |
| `calculateLoyaltyPoints` | Points policy, activity history | Loyalty policy | Loyalty component |

This table **suggests places to verify**, not a mandatory layering scheme for every system. A domain object with many methods can still be sound if all of them protect one cohesive responsibility and invariant.

## 9. Analyzing Feature Envy Signs Instead of “Moving Methods by Access Count”

Example:

```ts
function canCancelEnrollment(
  enrollment: EnrollmentRecord,
  nowUtcMs: number
): boolean {
  return enrollment.status === "CONFIRMED"
    && enrollment.confirmedAtUtcMs !== null
    && nowUtcMs - enrollment.confirmedAtUtcMs < 86_400_000;
}
```

The function reads multiple fields of `EnrollmentRecord`. This is a **signal potentially linked to Feature Envy**, yet not enough to demand moving the method onto the record.

Ask:

- Does the “cancel within 24 hours” rule belong to the **enrollment lifecycle** or an independent refund policy?
- Is `nowUtcMs` passed explicitly, or would the method call the system clock itself?
- Is this record merely a database DTO with no domain responsibility?
- Does the rule have versions, course-specific exceptions, or transaction history?
- If moved to `enrollment.canCancel(now)`, does it protect invariants and reduce duplication?
- If moved into the entity, would the entity have to know about repositories, registration schedules, market policies, or payment systems?

If answers show the rule ties tightly to entity state and needs consistency across callers, **decision behavior** can move into the entity. If it is a policy depending on multiple objects or versions, keeping it as a **policy function/object** may be better.

### Moving Behavior Does Not Mean Moving Logic Verbatim

Sometimes an external function mixes:

1. Deciding whether cancellation is allowed.
2. Calling the refund gateway.
3. Writing to the database.
4. Emitting a notification event.

Only **determining state-transition validity** may belong in the entity. Steps involving I/O and recovery mechanisms belong in the appropriate orchestration layer. Moving everything into the entity produces a **“fixed” Data Class turned into a God Object**.

## 10. Immutable Values: Sometimes a Pure Function Is the Best Answer

In **data-oriented** or **functional core, imperative shell** styles, immutable data and pure functions are intentionally kept separate. This is not a symptom to “fix” by forcing functions into classes.

Example:

```ts
type MoneyVnd = Readonly<{
  amount: number;
}>;

function applyPercentDiscount(
  money: MoneyVnd,
  percent: number
): MoneyVnd {
  return {
    amount: Math.round(money.amount * (100 - percent) / 100)
  };
}
```

Here `MoneyVnd` is a small data record. `applyPercentDiscount` takes input and returns a new result without mutating external state. If the system intentionally uses this model and keeps validation/units clear, there is no forced reason to write `money.applyDiscount(percent)`.

Still, when money is a critical concept, a **value object** checking valid amounts, units, and rounding may be warranted. The question is **where invariants are protected**, not whether they are protected via method syntax or function syntax.

### Do Not Confuse “Immutable” with “Valid”

TypeScript's `Readonly<MoneyVnd>` does not verify negative `amount`, NaN, or overflow, and is primarily a compile-time constraint. An immutable record can still be **invalid under business rules**. When correctness requires enforcement everywhere, use validating constructors or appropriate classes/value objects.

## 11. When Are Extract Class or Value Object Useful?

When a group of fields shares a **common invariant** and continually travels together, extracting them into a named concept can help—even if it does not contain many methods.

For example, a delivery address:

```ts
type DeliveryAddress = Readonly<{
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
}>;
```

If numerous functions must simultaneously validate regional codes, adding a factory or value object can guard the rule. If it is merely a **read projection from an API**, a named record can still suffice.

| Sign | Technique to consider | Why |
| --- | --- | --- |
| Multiple setters modify the same invariant | **Encapsulate Field / domain method** | Prevents callers from producing invalid intermediate states |
| A cluster of fields has its own invariant | **Extract Class / Value Object** | Names and manages the validity of the concept |
| External method heavily uses an entity's internal state | **Move Method**, if ownership fits | Moves rules close to the owned data |
| Logic spans multiple domain objects | **Domain Policy / Service / pure function** | Avoids forcing one object to own rules not belonging to it |
| Class only handles serialization/persistence | **Keep data class/DTO** | Exchange or infrastructure contracts need no business methods |
| One type already has too many behaviors | **Extract Class / Split Responsibilities** | Reduces independent reasons to change in one class |
| A few getters assist presentation | **Keep projection or mapper** | Avoids coupling UI with the domain |

**Extraction should reduce scattered responsibility without adding needless pass-through layers.**

## 12. Distinguishing Legitimate Data Access from Mutability Leaks

Reading multiple fields is not inherently bad. Reports, serializers, mappers, and projections **have valid reasons to read many fields**. Greater risk arises when every component **is allowed to write** internal state.

Compare:

```ts
// Display-only DTO: data is copied outward.
const response: EnrollmentResponse = {
  id: snapshot.id,
  status: snapshot.status,
  paidAmountVnd: snapshot.paidAmountVnd,
  confirmedAtUtcMs: snapshot.confirmedAtUtcMs
};
```

with:

```ts
// Bad if this is domain state requiring protection.
domainEnrollment.status = "CONFIRMED";
domainEnrollment.paidAmountVnd = 100_000;
domainEnrollment.confirmedAtUtcMs = Date.now();
```

In the second case, callers can make partial updates or bypass policies. Yet if a persistence mapper is **rehydrating already-verified state**, direct assignment may be designed inside a dedicated boundary. Judge by **validity and ownership**, rather than issuing a blanket ban on all assignments.

### The Mutable Collection Getter Problem

```ts
class EnrollmentGroup {
  constructor(private readonly members: string[]) {}

  getMembers(): string[] {
    return this.members;
  }
}

const members = group.getMembers();
members.push("UNAUTHORIZED_MEMBER");
```

If `EnrollmentGroup` enforces member limits or eligibility rules, returning the mutable array directly lets callers break invariants. Consider returning a snapshot/copy, an appropriate read-only view, or meaningful operations like `addEligibleMember`.

Still, copying collections has cost; designs must weigh performance and ownership semantics. `readonly string[]` in TypeScript also does not prevent all runtime mutations.

## 13. Using Metrics and Change History

Metrics help locate **where to analyze**, not deliver a verdict on Data Class:

| Evidence | What it shows | Limitations |
| --- | --- | --- |
| Field-to-method ratio | Whether a class leans toward data or behavior | DTOs intentionally having only fields are valid |
| Public setter count | Are there many external state-write paths? | ORMs and frameworks may require setters |
| Number of sites updating the same field group | Are invariants scattered? | Mappers assign many fields without owning business logic |
| External methods reading deep into class data | Feature Envy candidates | Serializers/reports also legitimately read many fields |
| Change coupling | Does one rule change force editing many places? | Reformatting and migration commits add noise |
| State-related regression bugs | Are rules checked inconsistently? | Investigate root cause rather than blaming Data Class automatically |
| Test setup cost | Must you mock DB/SDKs to test a simple invariant? | Complex tests may stem from infrastructure, not Data Class |
| Number of DTO/schema consumers | Is the exchange contract stable and public? | Cannot unilaterally convert to an entity and break clients |

A practical signal: when adding the `confirmedAtUtcMs` field, the team had to edit 5 places assigning `status = CONFIRMED`, one of which forgot the timestamp. That is far stronger evidence of **scattered transition rules** than merely seeing 7 fields and 0 methods.

## 14. Which Tests Are Needed Before Moving Behavior?

Switching from a data class to a domain entity, or moving logic from external functions into a class, can change **APIs, state, errors, and side-effect ordering**. Tests must cover the exact scope:

| Target | Example test |
| --- | --- |
| Valid state transitions | `PENDING` confirms after payment proof; snapshot contains amount and timestamp |
| Invalid state transitions | `CONFIRMED` or `CANCELLED` cannot be re-confirmed outside contract |
| Invariants on error | An invalid input leaves state free of partial updates |
| Tuition policy | COMMUNITY free; REGULAR PREMIUM 10% off; REGULAR STANDARD full price |
| API/DTO compatibility | Field names, nullability, and JSON formats do not change unexpectedly |
| Persistence | ORM/mapper saves and restores entities properly, including historical records |
| Payment integration | Failed gateway does not finalize state; retries and idempotency verified at right layer |
| Concurrency | Two parallel confirmation requests do not double-charge or corrupt state |
| Historical behavior | Issued receipts/invoices do not recalculate using new policies |

### Example Entity Unit Test

```ts
// Pseudocode in Jest/Vitest style.
const enrollment = new Enrollment("ENR-100");

enrollment.recordConfirmedPayment(90_000, 1_800_000_000_000);

expect(enrollment.snapshot()).toEqual({
  id: "ENR-100",
  status: "CONFIRMED",
  paidAmountVnd: 90_000,
  confirmedAtUtcMs: 1_800_000_000_000
});

expect(() => {
  enrollment.recordConfirmedPayment(90_000, 1_800_000_000_001);
}).toThrow("INVALID_ENROLLMENT_STATE");
```

This is a **pure state-transition test**, providing no transaction guarantees between gateway and database. Integration tests are needed for actual payment verification and concurrency handling. Moreover, timestamps in the example are simply finite numbers without product-specific unit or range verification.

### Separate Policy Tests

```ts
expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  courseType: "REGULAR",
  membershipTier: "PREMIUM"
})).toBe(90_000);

expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  courseType: "COMMUNITY",
  membershipTier: "PREMIUM"
})).toBe(0);
```

This shows that a **pure policy remains independently testable** even when not a method on `Enrollment`. When responsibilities are properly assigned, separating data and behavior at certain layers is intentional rather than a smell.

### Do Not Mix Bug Fixes with Refactoring

If previous code accepted negative `paidAmountVnd`, adding validation to reject negatives is a **behavioral change**. It may be badly needed, yet deserves its own business contract, tests, and explanation rather than being described as a purely structural Move Method.

## 15. Decision Process: Add Methods or Keep Data-Only?

A workflow usable during code reviews:

```mermaid
flowchart TD
    A["Spot a data-only type"] --> B["Identify role: DTO, event, row, read model, or domain entity?"]
    B --> C["Locate rules and read/write sites"]
    C --> D{"Are invariants scattered or wrongly mutated?"}
    D -- "No" --> E["Keep data-only when purposeful"]
    D -- "Yes" --> F["Identify owner of state and rules"]
    F --> G{"Is rule directly tied to entity lifecycle?"}
    G -- "Yes" --> H["Consider encapsulate + domain operation"]
    G -- "No" --> I["Consider policy, pure function, or service"]
    H --> J["Lock behavior, API, persistence, integration with tests"]
    I --> J
    J --> K["Refactor incrementally and re-evaluate coupling"]
```

Follow sequentially:

1. **State the concrete problem:** “Two places transition state while one forgets the timestamp,” rather than “the class lacks methods.”
2. **Identify the type's role:** DTO, query projection, database record, command, event, entity, or value object?
3. **List readers, writers, and side effects:** who reads, who writes, who has decision authority, and who only renders data?
4. **Find invariants and reasons to change:** which fields must stay consistent; which rules change together?
5. **Distinguish policy from lifecycle:** pricing can be a pure policy, while state transitions belong to the entity.
6. **Pick the smallest useful boundary:** do not add methods just to have methods; do not create services just to forward calls.
7. **Lock behavior with tests:** values, errors, states, APIs, and persisted data matching scope of change.
8. **Move one responsibility first:** protect invariants without simultaneously changing policies or transactions.
9. **Re-evaluate:** is logic less scattered, or did a new Large Class/Feature Envy appear?
10. **Record unknowns:** callers outside the repo, ORM lifecycles, concurrency, or policy versions must be clarified before deep changes.

### Pull-Request Decision Note Template

```text
Type under review: EnrollmentRecord
Actual role:       [DTO / database row / domain entity / read model]
Observed smell:    [scattered rules, setters not protecting invariants, ...]
Read/written at:   [...]
Invariants kept:   [...]
Reason to change:  [...]
Decision:
  - Keep data-only for: [...]
  - Place operation in entity: [...]
  - Place function/policy outside entity: [...]
Do not move:       [persistence, email, formatting, ...]
Risks:             [callers, schema, state, side effects, concurrency, versions]
Tests:             [unit, characterization, integration, contract]
Unknowns:          [...]
```

## 16. Practice Exercise: Should Every Data Class Be “Cured”?

Examine four types in a course platform:

```ts
type CourseSummaryResponse = Readonly<{
  id: string;
  title: string;
  listPriceVnd: number;
}>;

type CoursePriceInput = Readonly<{
  listPriceVnd: number;
  membershipTier: "STANDARD" | "PREMIUM";
  courseType: "REGULAR" | "COMMUNITY";
}>;

class EnrollmentDraft {
  constructor(
    public status: "DRAFT" | "SUBMITTED",
    public submittedAtUtcMs: number | null
  ) {}
}

type EnrollmentSubmittedEvent = Readonly<{
  enrollmentId: string;
  submittedAtUtcMs: number;
  schemaVersion: 1;
}>;
```

And the following functions:

```ts
function submitFromController(
  draft: EnrollmentDraft,
  nowUtcMs: number
) {
  draft.status = "SUBMITTED";
  draft.submittedAtUtcMs = nowUtcMs;
}

function submitFromJob(
  draft: EnrollmentDraft,
  nowUtcMs: number
) {
  draft.status = "SUBMITTED";
  // Forgot to update submittedAtUtcMs.
}

function formatCoursePrice(
  data: CourseSummaryResponse,
  locale: string
): string {
  return new Intl.NumberFormat(locale, {
    style: "decimal",
    maximumFractionDigits: 0
  }).format(data.listPriceVnd);
}
```

### Questions

1. Which types have clear reasons to **hold only data**, even without methods?
2. Which type warrants investigating **scattered invariants**? Where is the concrete evidence?
3. If adding `submit(nowUtcMs)` to `EnrollmentDraft`, what preconditions must the method check to avoid invalid states?
4. Should `formatCoursePrice` move into `CourseSummaryResponse`? Why?
5. Should `CoursePriceInput` call gateways or databases itself to compute prices? Where is a better place for pricing rules?
6. Why should `sendNotification()` not be added to `EnrollmentSubmittedEvent`?
7. Design at least **three tests** protecting state changes and one **contract test** for the event/response.
8. Give a scenario where `EnrollmentDraft` is merely a **persistence DTO** and adding domain methods to it would violate architectural boundaries.
9. When moving fields from a record into an entity, what must be checked regarding ORMs, serializers, and historical data?

### Reference Hints

- `CourseSummaryResponse` is an API projection; `CoursePriceInput` is pure input data; `EnrollmentSubmittedEvent` is a past event. None of them need business methods.
- `EnrollmentDraft` warrants investigation if it **owns business state**: two external functions mutate state directly, and one forgets the timestamp.
- A `submit(now)` operation can check `status === "DRAFT"` and a valid timestamp, updating both `status` and `submittedAtUtcMs`. **If data has other statuses or idempotency rules**, verify additional contracts.
- `formatCoursePrice` is locale-dependent formatting, usually belonging in the presentation layer, not necessarily the DTO.
- Price calculation can be a pure policy/function; payment collection, DB writes, and notifications belong in the appropriate orchestration/integration layers.
- An event payload is not an executor. Event replay must not automatically execute a new transaction because the payload contains a method.
- Tests should verify `DRAFT` → `SUBMITTED`, reject duplicate submissions if business rules require, and leave state untouched on invalid input; contract tests protect `EnrollmentSubmittedEvent` fields.
- If `EnrollmentDraft` only maps a persistence record, you may need to **create a separate domain entity** instead of mixing business logic with an ORM row.
- No single architecture fits every system; verify **roles, invariants, and integration constraints**.

## 17. Takeaway

**Data Class becomes a design problem only when data has invariants or responsibilities deserving clear ownership, yet rules are scattered and often allow callers to mutate state directly.** A DTO or record without business methods can still completely fulfill its purpose.

When encountering a data-only type, ask:

1. **Does it represent a snapshot for exchange, or own state needing protection?**
2. **Which behaviors truly belong to its invariants/lifecycle, and which belong to policies or external layers?**
3. **Will moving logic into the object reduce scattering without dragging in unrelated dependencies and responsibilities?**

The destination is not “every data class must have behavior,” but **invariants protected in the right place, calculations governed by clear contracts, and data-carrier types allowed to stay simple**. Refactor only when evidence shows it improves correctness and maintainability, never out of a formal rule about method counts.
