# Consolidating Data and Behavior for the Same Rule into the Appropriate Owner

> **Chapter:** Shotgun Surgery  
> **Focus:** When adjusting **a single business rule** forces edits across many classes, services, screens, or jobs that do not share responsibility for it, the system may suffer from **Shotgun Surgery**. This lesson guides how to trace **the source of the decision**, consolidate **the necessary data and behavior that change together** behind the right boundary, let consumers rely on **stable results/contracts**, and neither dump everything into a God Object nor erase legitimately distinct business rules. Practiced through a course-booking cancellation and refund-eligibility rule.

## Learning objectives

After this lesson, you will be able to:

1. Describe **Shotgun Surgery**: a change with one business reason that triggers many small scattered edits; distinguish it from **Divergent Change** and from multiple layers legitimately updating when a system contract changes.
2. Locate data and logic belonging to **the same rule** via historical PRs, call graphs, equivalent expressions, tests, configs, and real bugs; do not conclude from edited file count alone.
3. Map **where a rule is decided** and **where its result is merely consumed**, across backend, frontend, email, batch jobs, APIs, databases, and external consumers.
4. Choose a rule owner based on invariants, inputs, lifecycle, deployment boundaries, and co-change: **domain entity, domain policy, application service, adapter, projection, config**, or a pure function in an appropriate module.
5. Apply **Move Method**, **Extract Function/Class**, **Encapsulate Field/Collection**, **Introduce Parameter Object**, **Replace Magic Number with Named Constant**, **Extract Policy**, **Change Function Declaration**, or **Adapter** aimed at reducing coupling rather than refactoring mechanically.
6. Preserve outcomes via tests, time boundaries, error behavior, side-effect ordering, idempotency, authorization, and compatibility while migrating consumers incrementally.

## 1. What is Shotgun Surgery?

Imagine a policy change:

> "Learners receive a **full fee refund** when cancelling a booking **at least 24 hours before the session starts**; from after that cutoff until before the start time, they may still cancel but receive no refund."

A developer needs to edit:

- A condition in the cancel-booking API.
- A similar condition in the refund-preview API.
- A response rule in the support bot.
- An email template showing the "full refund" label.
- A worker syncing refund data.
- A test that directly copied the number **24** in another package.

The problem is not that **changing six files** is automatically wrong. The problem is that **the same rule about timing and refund amount is interpreted, calculated, and re-decided in many places**. When switching from 24 hours to 48 hours, one place can easily be missed, causing the UI to promise a refund while the API rejects it or the job issues the wrong amount.

That is the classic form of **Shotgun Surgery**: one reason to change forces developers to "shoot" many small edits into scattered places to keep a single rule consistent.

### 1.1. Concepts to distinguish

| Phenomenon | Focus | Example | Implication |
| --- | --- | --- | --- |
| **Shotgun Surgery** | One reason to change spreads across many logic-owning locations. | Changing the refund cutoff forces edits to controller, presenter, worker, bot, and email. | Find a **shared decision source** and reduce places recomputing the rule. |
| **Divergent Change** | One component changes for **many unrelated reasons**. | `BookingService` changes for email, gateway, calendar, and loyalty points. | Split responsibilities with different reasons to change. |
| **Duplicate Code** | Multiple snippets share identical or near-identical syntax/logic. | Multiple places compare time difference against 24 hours. | May contribute to Shotgun Surgery, yet matching code alone does not prove the same rule. |
| **Feature Envy** | A method uses another object's data more than its own. | A controller reads Booking fields to compute refund amounts itself. | Move the decision onto Booking or the proper policy owner. |
| **Inappropriate Intimacy** | One component knows too much of another's internal state. | An email template reads `booking.internal.refundPolicyVersion`. | Publish needed DTOs/results rather than internal representation. |
| **Large Class** | Too many responsibilities crammed into one place. | Pushing refunds, emails, payments, booking, and analytics into `RefundManager`. | Do not cure dispersion with a **God Object**. |

Shotgun Surgery primarily concerns **how widely the impact of one change spreads**. Divergent Change primarily concerns **how many reasons to change converge in one place**. Both smells can coexist and trigger bad refactoring loops if you only merge or split by file count.

### 1.2. Why "many files in one PR" is not enough

A rule change may require updating **domain policy**, **tests**, **API contracts**, **migrations**, **documentation**, and **UI copy**. That can be **intentional change across layers with distinct responsibilities**, not four places re-implementing the same algorithm.

Conversely, even just two files containing two independent refund formulas that frequently drift out of sync is a valuable signal.

Ask: **Which places are re-deciding the same rule, and which places merely need to reflect the result in their own role?**

## 2. Recognizing "the same rule" by meaning, not text alone

Two syntactically identical snippets do not necessarily share a source of truth; two syntactically different snippets can still duplicate the same policy.

~~~typescript
// Service A: expressed as millisecond difference.
const fullRefund = startsAtEpochMs - nowEpochMs >= 86_400_000;

// Service B: expressed as a cutoff timestamp.
const fullRefund = nowEpochMs <= startsAtEpochMs - 24 * 60 * 60 * 1000;
~~~

If both implement **the full-refund rule for the same booking type**, changing the policy cutoff requires editing both. Searching for the string **86_400_000** will not find the second expression.

### 2.1. What evidence establishes rule equivalence?

| Signal | Verification question | Example |
| --- | --- | --- |
| **Same business terminology** | Are both talking about the same refund event? | Full cancellation refund for live-session bookings. |
| **Same input set** | Same status, timestamps, monetary amount, booking type? | Booking `CONFIRMED`, `startsAtUtc`, `paidAmountVnd`. |
| **Same boundaries** | True/false at the exact same timestamp and value? | Exactly 24 hours before start still qualifies for refund. |
| **Same policy owner** | Does a single Product Owner / domain rule govern both? | Session cancellation policy within the same product. |
| **Same reason to change** | When the policy changes, must both change together? | A PR changing 24 hours to 48 hours. |
| **Same error/exception expectations** | Are `CANCELLED` status and already-started sessions handled identically? | Disallow cancelling an already-cancelled booking. |

Only when there is evidence of **one shared decision** should you look for **one owner**. If live classes and on-demand courses intentionally have different cancellation rules, merging them into one formula hidden behind boolean flags can obscure distinct rules.

### 2.2. Identical formula with different reasons to change

~~~typescript
const notificationExpiryMs = 24 * 60 * 60 * 1000;
const freeCancellationWindowMs = 24 * 60 * 60 * 1000;
~~~

Both numbers are 24 hours yet may stem from **two independent policies**. When the cancellation window changes to 48 hours, notification expiry stays 24 hours. Putting both into a single **DAY_MS_POLICY** to stay "DRY" creates **false coupling**.

**DRY is about a single source of knowledge**, not a single string of characters. Ask: **Does one decision from the same owner cause these places to change together?**

## 3. Mapping data, behavior, and consumers

Before refactoring, draw a table for the refund rule:

| Component | Data currently known | Behavior currently decided locally | Role to consider |
| --- | --- | --- | --- |
| **CancellationPreviewEndpoint** | status, start time, amount, now. | Computes full refund or not. | Return policy result without inventing a rule. |
| **CancelBookingHandler** | Same booking data. | Repeats time/refund checks, updates status. | Orchestrate domain command and save/record refund intent. |
| **EmailPresenter** | 24h cutoff, money, status. | Infers "full refund" phrasing itself. | Render from decision/receipt per contract. |
| **Frontend** | start time and browser clock. | Decides cancellation eligibility itself. | Display server preview only; server still rechecks on execution. |
| **RefundWorker** | Booking status, amount, policy rules. | May recompute refund eligibility. | Execute an already-decided and durably stored refund request. |
| **CancellationPolicy** | Information needed to decide. | **Single source** for eligibility and refund amount. | Pure domain rule tested independently. |
| **Booking** | Status, start time, paid price. | Guards cancellation state transition. | Aggregate/entity enforcing invariants, never calling payment SDKs. |

In each row, identify **who needs raw data to compute**, **who needs a decision**, and **who performs I/O**. Do not force them into one class simply because they participate in the cancellation use case.

### 3.1. Data ownership differs from rule ownership

- **Booking** may own **status, startsAtEpochMs, paidAmountVnd**.
- **CancellationPolicy** may own **the 24-hour window and refund eligibility conditions**.
- **Payment integration** owns **sending refund requests, inspecting provider responses, retries, idempotency**.
- **Email/Frontend** owns **presentation**, not **refund eligibility**.

Note: having the policy take **BookingCancellationSnapshot** does not couple it to ORM fields or controller shapes; that is **meaningful input published at the domain boundary**.

### 3.2. A Policy class is not always required

If the rule is tiny, has a single version, and needs no configuration, a pure function **decideCancellation(snapshot, nowEpochMs)** in an owned module may suffice. Creating a class can help when swapping implementations or injecting a policy into an entity, yet **an interface is not a prerequisite for avoiding Shotgun Surgery**.

The criterion is **fewer independent decision sources**, not more classes.

## 4. Running problem: cancelling a class booking and refund amount

To make verification concrete, we lock down **one illustrative contract**:

1. A booking has **id**, **status**, **startsAtEpochMs**, and **paidAmountVnd**.
2. Statuses are **CONFIRMED** and **CANCELLED**. The lesson does not model PENDING, ATTENDED, REFUNDED, or rescheduling.
3. Only a **CONFIRMED** booking can be cancelled; an already **CANCELLED** booking is rejected with reason **NOT_CONFIRMED**.
4. If the decision time is **nowEpochMs >= startsAtEpochMs**, cancellation is rejected with reason **ALREADY_STARTED**.
5. If **at least 24 hours exactly** remain before start, cancellation is allowed and **refundVnd = paidAmountVnd**. At the exact cutoff, a full refund still applies.
6. If **less than 24 hours remain before start**, cancellation is still allowed, with **refundVnd = 0**.
7. **CANCELLED** describes only the booking status. **Actual refund completion** belongs to a separate payment/refund workflow and is not automatically identical to changing status.
8. The decision function does not call a database, payment provider, send emails, read the system clock, or mutate inputs.
9. Inputs are already validated: **UTC epoch milliseconds** are finite integers within valid range; `paidAmountVnd` is a non-negative integer within JavaScript safe integer bounds; IDs are valid; the server clock comes from a trusted source per system requirements.

This is a **hypothetical policy for learning refactoring techniques**. Real products may include fixed fees, discounts, partial refunds, multiple currencies, multi-session courses, holidays, or booking-date-based policies. Those requirements must be verified separately.

### 4.1. Base data types and decision types

~~~typescript
type BookingStatus = "CONFIRMED" | "CANCELLED";

type BookingCancellationSnapshot = Readonly<{
  id: string;
  status: BookingStatus;
  startsAtEpochMs: number;
  paidAmountVnd: number;
}>;

type CancellationRejectionReason =
  | "NOT_CONFIRMED"
  | "ALREADY_STARTED";

type CancellationDecision =
  | Readonly<{
      kind: "REJECTED";
      reason: CancellationRejectionReason;
    }>
  | Readonly<{
      kind: "ALLOWED";
      refundKind: "FULL" | "NONE";
      refundVnd: number;
    }>;

type CancellationReceipt = Readonly<{
  bookingId: string;
  status: "CANCELLED";
  refundKind: "FULL" | "NONE";
  refundVnd: number;
}>;

const FULL_REFUND_CUTOFF_MS = 24 * 60 * 60 * 1000;
~~~

**CancellationDecision** is a structured business result; it does not mean the provider has transferred money. **CancellationReceipt** confirms a state transition in the illustrative model and is likewise not a payment-provider receipt.

### 4.2. Before refactoring: duplicated data checks and conditions

~~~typescript
type BookingRecordBefore = {
  id: string;
  status: BookingStatus;
  startsAtEpochMs: number;
  paidAmountVnd: number;
};

function cancellationPreviewBefore(
  booking: BookingRecordBefore,
  nowEpochMs: number
): CancellationDecision {
  if (booking.status !== "CONFIRMED") {
    return { kind: "REJECTED", reason: "NOT_CONFIRMED" };
  }
  if (nowEpochMs >= booking.startsAtEpochMs) {
    return { kind: "REJECTED", reason: "ALREADY_STARTED" };
  }
  // One copy of the 24-hour rule.
  const fullRefund =
    booking.startsAtEpochMs - nowEpochMs >= 24 * 60 * 60 * 1000;
  return {
    kind: "ALLOWED",
    refundKind: fullRefund ? "FULL" : "NONE",
    refundVnd: fullRefund ? booking.paidAmountVnd : 0
  };
}

function cancelBookingBefore(
  booking: BookingRecordBefore,
  nowEpochMs: number
): CancellationReceipt {
  if (booking.status !== "CONFIRMED") {
    throw new Error("NOT_CONFIRMED");
  }
  if (nowEpochMs >= booking.startsAtEpochMs) {
    throw new Error("ALREADY_STARTED");
  }

  // Another copy of the same boundary.
  const refundable =
    nowEpochMs <= booking.startsAtEpochMs - 86_400_000;
  const refundVnd = refundable ? booking.paidAmountVnd : 0;
  booking.status = "CANCELLED";

  return {
    bookingId: booking.id,
    status: "CANCELLED",
    refundKind: refundable ? "FULL" : "NONE",
    refundVnd
  };
}

function refundMessageBefore(
  booking: BookingRecordBefore,
  nowEpochMs: number
): string {
  // Yet another rule copy inside the presenter.
  const refundable =
    booking.status === "CONFIRMED"
    && nowEpochMs < booking.startsAtEpochMs
    && booking.startsAtEpochMs - nowEpochMs >= 86_400_000;
  return refundable
    ? "If cancelled now: full refund."
    : "Not eligible for a full refund.";
}
~~~

**Note:** These functions are placed side by side to illustrate the problem; in a real codebase they may live in different packages/services. They use **two ways of writing the formula** while implementing the same decision from section 4.

### 4.3. Changing one number requires editing three decision paths

Suppose product changes the cutoff from **24 hours to 48 hours**:

| Location | What must change without a shared owner? | Risk |
| --- | --- | --- |
| **cancellationPreviewBefore** | Change 24 × 60 × 60 × 1000. | UI preview updates while cancel action stays old. |
| **cancelBookingBefore** | Change 86_400_000 to 172_800_000. | Acceptance behavior differs from notice. |
| **refundMessageBefore** | Change condition reading 86_400_000. | Email/banner promises the wrong refund amount. |
| **Tests per caller** | Update expected cutoffs. | Tests may hide places that are out of sync. |

This is **Shotgun Surgery** if all three places merely reflect **the same rule**. The real risk is not only the number of edited lines, but **decision sites diverging during staged rollouts or after a missed PR edit**.

### 4.4. Diagram before consolidating the rule

~~~mermaid
flowchart TD
  R["One change: cutoff 24h -> 48h"] --> A["Preview API calculates locally"]
  R --> B["Cancel handler calculates locally"]
  R --> C["Message presenter calculates locally"]
  A --> X["Decision A"]
  B --> Y["Decision B"]
  C --> Z["Decision C"]
  X --> E["Risk of rule divergence"]
  Y --> E
  Z --> E
~~~

## 5. Choosing owners: rule in Policy, state transition in Booking

To avoid creating a **BookingManager** holding every responsibility, we divide work as follows:

- **CancellationPolicy** owns **cancellation eligibility and refund amount**.
- **Booking** owns **finalized booking state** and guards **CONFIRMED → CANCELLED**.
- **Application service** supplies **nowEpochMs**, load/save, authorization, concurrency, and workflow messages/outbox.
- **Refund processor** sends refund requests to the gateway using **an already-decided and recorded intent**, without reapplying the 24-hour policy.
- **UI/Email** renders **decisions/receipts**, without recomputing using its own clock or formula.

### 5.1. Pure Policy as a single logic source

~~~typescript
class StandardCancellationPolicy {
  evaluate(
    booking: BookingCancellationSnapshot,
    nowEpochMs: number
  ): CancellationDecision {
    if (booking.status !== "CONFIRMED") {
      return { kind: "REJECTED", reason: "NOT_CONFIRMED" };
    }
    if (nowEpochMs >= booking.startsAtEpochMs) {
      return { kind: "REJECTED", reason: "ALREADY_STARTED" };
    }

    const fullRefund =
      booking.startsAtEpochMs - nowEpochMs
      >= FULL_REFUND_CUTOFF_MS;

    return {
      kind: "ALLOWED",
      refundKind: fullRefund ? "FULL" : "NONE",
      refundVnd: fullRefund ? booking.paidAmountVnd : 0
    };
  }
}
~~~

**Effects of this step:**

1. The 24-hour threshold now has **a single decision source** in the policy.
2. Already-cancelled, already-started, and exact-cutoff cases are decided in one place.
3. The policy takes a **contract snapshot**, avoiding ORM/database fields, API requests, or presenter object trees.
4. The pure function never reads `Date.now()`, making identical inputs/times deterministic and easy to test.

A shared **FULL_REFUND_CUTOFF_MS** constant alone would not solve Shotgun Surgery. If preview and command still maintain separate branches, they can diverge on **status, inclusive vs. exclusive boundary, amount, or errors** despite sharing a constant. You must consolidate **decision behavior**, not just numbers.

### 5.2. Booking uses the same decision to guard state transitions

~~~typescript
class CancellationRejectedError extends Error {
  constructor(
    readonly reason: CancellationRejectionReason
  ) {
    super(reason);
    this.name = "CancellationRejectedError";
  }
}

class Booking {
  private status: BookingStatus;

  constructor(
    readonly id: string,
    private readonly startsAtEpochMs: number,
    private readonly paidAmountVnd: number,
    initialStatus: BookingStatus = "CONFIRMED"
  ) {
    this.status = initialStatus;
  }

  snapshotForCancellation(): BookingCancellationSnapshot {
    return {
      id: this.id,
      status: this.status,
      startsAtEpochMs: this.startsAtEpochMs,
      paidAmountVnd: this.paidAmountVnd
    };
  }

  previewCancellation(
    nowEpochMs: number,
    policy: StandardCancellationPolicy
  ): CancellationDecision {
    return policy.evaluate(
      this.snapshotForCancellation(),
      nowEpochMs
    );
  }

  cancel(
    nowEpochMs: number,
    policy: StandardCancellationPolicy
  ): CancellationReceipt {
    // Command re-evaluates against the instance's current state.
    const decision = this.previewCancellation(
      nowEpochMs, policy
    );
    if (decision.kind === "REJECTED") {
      throw new CancellationRejectedError(decision.reason);
    }

    this.status = "CANCELLED";
    return {
      bookingId: this.id,
      status: "CANCELLED",
      refundKind: decision.refundKind,
      refundVnd: decision.refundVnd
    };
  }

  currentStatus(): BookingStatus {
    return this.status;
  }
}
~~~

Here **Booking** knows nothing about the 24-hour cutoff formula. It knows that transitioning **CONFIRMED → CANCELLED** requires an **ALLOWED CancellationDecision** evaluated against the current snapshot.

**Important limitation:** protecting an in-memory instance does not protect two concurrent requests loading separate instances from the same database row. Transactions, optimistic concurrency, idempotency, and outbox handling are needed at real storage/integration boundaries. Never assume a refactor is operationally safe just because fields are private.

### 5.3. Preview and command share the exact same rule

~~~typescript
function cancellationPreviewAfter(
  booking: Booking,
  nowEpochMs: number,
  policy: StandardCancellationPolicy
): CancellationDecision {
  return booking.previewCancellation(nowEpochMs, policy);
}

function cancelBookingAfter(
  booking: Booking,
  nowEpochMs: number,
  policy: StandardCancellationPolicy
): CancellationReceipt {
  return booking.cancel(nowEpochMs, policy);
}

function refundMessageAfter(
  decision: CancellationDecision
): string {
  if (decision.kind === "REJECTED") {
    return "This booking cannot currently be cancelled.";
  }
  return decision.refundKind === "FULL"
    ? "If cancelled now: full refund."
    : "If cancelled now: no refund.";
}
~~~

**The message presenter** no longer needs `startsAt`, `status`, amount, cutoff, or current time to **re-decide**. It receives **the outcome**, and its responsibility is **choosing the right wording**, localized in the presentation layer.

### 5.4. Diagram after consolidating the rule

~~~mermaid
flowchart TD
  A["Preview API"] --> P["StandardCancellationPolicy.evaluate"]
  B["Booking.cancel"] --> P
  P --> D["CancellationDecision"]
  D --> C["Presenter / Email / UI"]
  B --> E["CancellationReceipt / intent"]
  E --> F["Application: persist + outbox"]
  F --> G["Refund worker / payment provider"]
~~~

Not every component must move into the same source file. **One decision source** can be used across module boundaries or APIs. **Side-effecting components** keep their own responsibilities and contracts.

## 6. What consolidating "data and behavior" is—and is not

Simply moving functions into **CancellationPolicy** while letting other components read **Booking.internal.status**, **Booking.startsAtEpochMs**, and apply discounts/refunds themselves may not reduce coupling much.

A sound design:

- Defines **BookingCancellationSnapshot** with **necessary inputs and clear semantics**.
- Groups conditions for **the same decision** inside **evaluate**.
- Keeps **Booking.cancel** as the state-transition owner using the current decision.
- Exposes **CancellationDecision/Receipt** as the output contract for callers.
- Avoids forcing presenters to reconstruct rule meaning from mutable fields.

### 6.1. Consolidate by reason to change, not by class name

Several parts **participate in the use case** without **sharing a reason to change**:

| Component | Separate reason to change | Should it merge into CancellationPolicy? |
| --- | --- | --- |
| 24h-before-start condition | Cancellation/refund policy. | **Yes**, if owned by the policy. |
| Mapping `reason` to localized messages | UX wording, localization. | **No**; presenter/localization. |
| HTTP status for **ALREADY_STARTED** | API contract. | **No**; API adapter. |
| Calling provider refund API | Integration and retry/idempotency. | **No**; payment boundary. |
| Saving Booking with version | Storage/concurrency. | **No**; repository/transaction. |
| Refund policy by membership tier | May belong to the same rule or a collaborating policy. | **Confirm owner and versioning**. |
| Email/HTML template | Presentation. | **No**; only consumes decision/receipt. |

### 6.2. Bring data close to the rule without creating an "everything context"

A weak API:

~~~typescript
function decideCancellationBad(
  appContext: {
    booking: unknown;
    currentUser: unknown;
    logger: unknown;
    paymentGateway: unknown;
    configuration: unknown;
    database: unknown;
  }
): unknown {
  // Unclear what data the policy actually needs.
  throw new Error("Illustrative anti-example");
}
~~~

This is an **anti-example**: a giant context object obscures dependencies. For our illustrative rule, **BookingCancellationSnapshot + nowEpochMs** suffices; the policy does not need loggers, databases, or payment SDKs.

### 6.3. Do not move the entire use case into a God Object

A **CancellationManager** with methods like **evaluate, cancel, refund, save, sendEmail, formatDate, audit, generateInvoice, retryPayment** may hide imports at callers while creating **Large Class/Divergent Change**. The system remains hard to maintain because the manager has too many reasons to change.

Good design is not **"merge everything related to cancellation"**, but **"consolidate one rule properly; connect other responsibilities through clear contracts"**.

## 7. Guarding drift-prone boundaries: time, money, and status

### 7.1. The exact 24-hour mark matters

The example contract uses:

~~~typescript
const eligible =
  startsAtEpochMs - nowEpochMs >= FULL_REFUND_CUTOFF_MS;
~~~

At **now = startsAt - 24 hours**, `eligible` is **true**. If one place accidentally uses **>** instead of **>=**, the boundary value is wrong. This is the exact kind of Shotgun Surgery bug easily missed when formulas are copied multiple times.

### 7.2. UTC milliseconds differ from "24 hours in local calendar time"

A difference of **86,400,000 milliseconds** describes **24 elapsed hours**. It does not mean **"end of the day before the session in the venue's timezone"** or **"one business day."** If a new requirement defines deadlines by calendar and timezone, you must change data types and policy and test timezone/DST at every applicable boundary.

Do not "fix Shotgun Surgery" by replacing a literal with a constant while keeping the wrong definition of time.

### 7.3. One clock per decision

Avoid doing:

~~~typescript
const preview = policy.evaluate(snapshot, Date.now());
// Several operations and I/O calls occur...
const result = policy.evaluate(snapshot, Date.now());
~~~

and assuming preview and command must produce the same result. **Time moves forward**, especially near cutoffs. A preview is information at **viewing time**, not a guarantee locking policy for a later action.

The command must **re-evaluate in the context of persisting state**. If the business must guarantee a refund quote shown at preview, design a dedicated **expiration-bounded, versioned reservation/quote token**.

### 7.4. Monetary amounts cannot always default to `number`

The example uses **paidAmountVnd** as a safe integer in VND. For fractional currencies, multi-currency, partial refund fees, or rounding rules, use a **Money value object/decimal** and an explicit policy. Do not switch `number` → `BigInt`/decimal casually as an incidental part of a small refactor, as JSON serialization, APIs, and tests will change.

### 7.5. **CANCELLED** status does not mean refunded

**CancellationReceipt.refundVnd = paidAmountVnd** in the example represents only **refund intent**. A gateway may not have executed it yet, or it may fail, return pending, or retry. Do not let frontend/email state "refund received" solely from this receipt; maintain independent refund transaction state per contract.

## 8. Regression tests: one policy, multiple consumption paths

Moving logic into a policy does not by itself prove behavior is correct. Tests must come from **independent business requirements**, especially boundaries and historically drift-prone cases.

### 8.1. Contract test table

Suppose the session starts at **12:00 UTC on 2027-01-10**:

| Status | Decision time | Expected |
| --- | --- | --- |
| CONFIRMED | **More than 24 hours before** | ALLOWED, FULL, returns full amount. |
| CONFIRMED | **Exactly 24 hours before** | ALLOWED, FULL. |
| CONFIRMED | **24 hours before minus 1 ms** (closer to start) | ALLOWED, NONE, 0 VND. |
| CONFIRMED | **1 ms before start** | ALLOWED, NONE, 0 VND. |
| CONFIRMED | **Exact start time** | REJECTED, ALREADY_STARTED. |
| CONFIRMED | **After start time** | REJECTED, ALREADY_STARTED. |
| CANCELLED | **Before start time** | REJECTED, NOT_CONFIRMED. |
| CANCELLED | **After start time** | REJECTED, NOT_CONFIRMED per check order in lesson. |

In particular, **CANCELLED after start time** returns **NOT_CONFIRMED** because the policy checks status first. That is part of the example, not a universal reason priority. Reordering `if` statements can change the API error even though both outcomes reject.

### 8.2. Testing the pure rule

~~~typescript
// Jest/Vitest. Types/classes are defined in this lesson.
describe("StandardCancellationPolicy", () => {
  const policy = new StandardCancellationPolicy();
  const startsAt = Date.UTC(2027, 0, 10, 12, 0, 0);
  const fullWindow = 24 * 60 * 60 * 1000;

  function snapshot(
    status: BookingStatus = "CONFIRMED"
  ): BookingCancellationSnapshot {
    return {
      id: "booking-1",
      status,
      startsAtEpochMs: startsAt,
      paidAmountVnd: 300_000
    };
  }

  it.each([
    ["more than 24 hours", startsAt - fullWindow - 1],
    ["exactly 24 hours", startsAt - fullWindow]
  ])("grants a full refund: %s", (_label, now) => {
    expect(policy.evaluate(snapshot(), now)).toEqual({
      kind: "ALLOWED",
      refundKind: "FULL",
      refundVnd: 300_000
    });
  });

  it.each([
    ["just inside the cutoff", startsAt - fullWindow + 1],
    ["one millisecond before start", startsAt - 1]
  ])("allows cancellation without refund: %s", (_label, now) => {
    expect(policy.evaluate(snapshot(), now)).toEqual({
      kind: "ALLOWED",
      refundKind: "NONE",
      refundVnd: 0
    });
  });

  it.each([
    ["at start", startsAt],
    ["after start", startsAt + 1]
  ])("rejects after start: %s", (_label, now) => {
    expect(policy.evaluate(snapshot(), now)).toEqual({
      kind: "REJECTED",
      reason: "ALREADY_STARTED"
    });
  });

  it("rejects an already cancelled booking", () => {
    expect(policy.evaluate(
      snapshot("CANCELLED"), startsAt - fullWindow - 1
    )).toEqual({
      kind: "REJECTED",
      reason: "NOT_CONFIRMED"
    });
  });
});
~~~

**Notable point:** tests verify the **24h** cutoff using values from the specification, rather than importing a production constant and accepting whatever it returns if changed. When requirements change to 48h, test expectations must be updated **deliberately** to match the spec.

### 8.3. Before/after regression test for preview

~~~typescript
describe("cancellation preview refactoring", () => {
  const startsAt = Date.UTC(2027, 0, 10, 12, 0, 0);
  const cutoff = startsAt - 24 * 60 * 60 * 1000;
  const policy = new StandardCancellationPolicy();

  it("preserves the full-refund boundary", () => {
    const before: BookingRecordBefore = {
      id: "b-1",
      status: "CONFIRMED",
      startsAtEpochMs: startsAt,
      paidAmountVnd: 300_000
    };
    const after = new Booking(
      "b-1", startsAt, 300_000
    );

    const expected: CancellationDecision = {
      kind: "ALLOWED",
      refundKind: "FULL",
      refundVnd: 300_000
    };

    expect(cancellationPreviewBefore(before, cutoff))
      .toEqual(expected);
    expect(cancellationPreviewAfter(after, cutoff, policy))
      .toEqual(expected);
  });

  it("preserves the late-cancellation decision", () => {
    const before: BookingRecordBefore = {
      id: "b-2",
      status: "CONFIRMED",
      startsAtEpochMs: startsAt,
      paidAmountVnd: 300_000
    };
    const after = new Booking("b-2", startsAt, 300_000);

    const expected: CancellationDecision = {
      kind: "ALLOWED",
      refundKind: "NONE",
      refundVnd: 0
    };

    expect(cancellationPreviewBefore(before, cutoff + 1))
      .toEqual(expected);
    expect(cancellationPreviewAfter(after, cutoff + 1, policy))
      .toEqual(expected);
  });
});
~~~

Do not only assert **before == after**: if both share a boundary bug, comparison will miss it. Tests in 8.2 and explicit expected literals verify against the contract.

### 8.4. Testing single-use state transition

~~~typescript
describe("Booking cancellation command", () => {
  const policy = new StandardCancellationPolicy();
  const startsAt = Date.UTC(2027, 0, 10, 12, 0, 0);
  const now = startsAt - 24 * 60 * 60 * 1000;

  it("transitions a confirmed booking to cancelled", () => {
    const booking = new Booking("b-3", startsAt, 300_000);

    expect(booking.cancel(now, policy)).toEqual({
      bookingId: "b-3",
      status: "CANCELLED",
      refundKind: "FULL",
      refundVnd: 300_000
    });
    expect(booking.currentStatus()).toBe("CANCELLED");
  });

  it("does not allow the same instance to be cancelled twice", () => {
    const booking = new Booking("b-4", startsAt, 300_000);
    booking.cancel(now, policy);

    expect(() => booking.cancel(now, policy)).toThrow(
      CancellationRejectedError
    );
    expect(booking.currentStatus()).toBe("CANCELLED");
  });

  it("does not change state when cancellation is rejected", () => {
    const booking = new Booking("b-5", startsAt, 300_000);

    expect(() => booking.cancel(startsAt, policy)).toThrow(
      CancellationRejectedError
    );
    expect(booking.currentStatus()).toBe("CONFIRMED");
  });
});
~~~

These are **unit tests on a single instance**. Two requests loading two separate instances from the same DB row and calling **cancel** could still both succeed in RAM. Testing concurrency/transactions belongs to the persistence boundary.

### 8.5. Testing that the presenter no longer owns the formula

~~~typescript
describe("refund message presenter", () => {
  it("renders a full-refund decision", () => {
    expect(refundMessageAfter({
      kind: "ALLOWED",
      refundKind: "FULL",
      refundVnd: 300_000
    })).toBe("If cancelled now: full refund.");
  });

  it("renders a non-refundable cancellation", () => {
    expect(refundMessageAfter({
      kind: "ALLOWED",
      refundKind: "NONE",
      refundVnd: 0
    })).toBe("If cancelled now: no refund.");
  });

  it("does not suggest cancellation after rejection", () => {
    expect(refundMessageAfter({
      kind: "REJECTED",
      reason: "ALREADY_STARTED"
    })).toBe("This booking cannot currently be cancelled.");
  });
});
~~~

In the example, **the new presenter wording does not have to match the old version character-for-character** (the old version lumped multiple cases into one message). That is an intentional presentation change to review separately; **business outcomes, money, and permissions** are what must be preserved by the core refactoring.

## 9. Key variant: encapsulating rules while keeping side effects at the right layer

An extreme reaction to Shotgun Surgery is pulling payment and email straight into the policy:

~~~typescript
class HugeCancellationManager {
  async cancelEverything(_bookingId: string): Promise<void> {
    // Load DB, check cutoff, update status, call payment provider,
    // send email, update dashboard, handle retries...
  }
}
~~~

The problem: this class must change whenever **policy**, **SDK**, **email templates**, **storage**, **monitoring**, or **permissions** change. We moved from **Shotgun Surgery** to **Divergent Change/Large Class**.

### 9.1. Application service orchestrates; policy needs no I/O

An application contract might look like:

~~~typescript
type RefundIntent = Readonly<{
  bookingId: string;
  amountVnd: number;
  currency: "VND";
  policyId: "STANDARD-CANCELLATION-24H";
  idempotencyKey: string;
}>;

interface BookingCancellationTransaction {
  // Intended contract semantics:
  // load/lock or version check, run operation,
  // persist Booking and enqueue RefundIntent atomically.
  cancelAndRecord(
    bookingId: string,
    operation: (
      booking: Booking
    ) => Readonly<{
      receipt: CancellationReceipt;
      refundIntent: RefundIntent | null;
    }>
  ): Promise<CancellationReceipt>;
}

class CancelBookingUseCase {
  constructor(
    private readonly transactions: BookingCancellationTransaction,
    private readonly policy: StandardCancellationPolicy
  ) {}

  execute(
    bookingId: string,
    nowEpochMs: number,
    commandId: string
  ): Promise<CancellationReceipt> {
    return this.transactions.cancelAndRecord(
      bookingId,
      booking => {
        const receipt = booking.cancel(nowEpochMs, this.policy);
        const intent = receipt.refundVnd > 0
          ? {
              bookingId,
              amountVnd: receipt.refundVnd,
              currency: "VND" as const,
              policyId: "STANDARD-CANCELLATION-24H" as const,
              idempotencyKey: commandId
            }
          : null;

        return {
          receipt,
          refundIntent: intent
        };
      }
    );
  }
}
~~~

This is an **illustrative implementation contract**, not a complete transaction framework:

- **cancelAndRecord** is only truly atomic if the implementation performs loading, locking/optimistic version checking, saving status, and writing to the outbox in the same transaction or confirmed consistency mechanism.
- **commandId** must be stable across retries of the same command and persisted/checked; the field name **idempotencyKey** does not by itself prevent double processing.
- A cancellation command with **refundVnd = 0** still needs to persist status and write audit logs as required. In this example, it simply omits creating a refund intent.
- Calling the payment gateway **before** status and outbox are durable can cause mismatched refund transactions if DB persistence fails.
- If the transaction callback runs multiple times on retries, the callback must **only compute/mutate local state**, never send emails or call gateways directly.
- Error handling, access control, tenancy, request validation, and transaction isolation must still be implemented at their respective layers.

### 9.2. Worker executes the recorded intent without recomputing the 24-hour rule

~~~typescript
interface RefundGateway {
  requestRefund(input: Readonly<{
    amountVnd: number;
    currency: "VND";
    idempotencyKey: string;
  }>): Promise<Readonly<{
    providerRequestId: string;
    state: "ACCEPTED" | "PENDING";
  }>>;
}

async function processRefundIntent(
  intent: RefundIntent,
  gateway: RefundGateway
): Promise<void> {
  await gateway.requestRefund({
    amountVnd: intent.amountVnd,
    currency: intent.currency,
    idempotencyKey: intent.idempotencyKey
  });

  // A real implementation must persist processing state/result
  // and acknowledge the worker per the queue/outbox contract.
}
~~~

**RefundWorker does not call** the policy to check if the booking is still 24 hours away. The refund decision was produced at **the moment cancellation was accepted**; waiting a few minutes in a queue must not change the refund amount.

**Receiving ACCEPTED/PENDING** from the provider does not mean funds have settled. Real systems need a transaction state machine and appropriate synchronization, reconciliation, and retry mechanisms.

### 9.3. Decision-authority map after improvement

| What needs to be known? | Who knows it? | Who does not need to know it? |
| --- | --- | --- |
| 24h cutoff and FULL/NONE conditions | StandardCancellationPolicy | Email, frontend, gateway, worker. |
| CONFIRMED/CANCELLED status and state transition | Booking | Payment gateway, UI formatter. |
| Timestamp when request is processed | Application/request boundary | Policy never calls `Date.now()` itself. |
| Amount/currency semantics of refund intent | RefundIntent contract | UI does not construct payment requests. |
| Provider idempotency/retries | Payment boundary + outbox | Booking entity does not import SDKs. |
| Wording and locale | Presenter | Policy does not translate messages. |
| Versions, transactions, and locking | Repository/unit of work | Pure policy does not manage DB. |

## 10. Do not duplicate the policy across frontend and backend

A common mistake is merging two backend functions while leaving the client computing:

~~~typescript
// Anti-example client code.
const canGetFullRefund =
  booking.startsAtEpochMs - Date.now() >= 24 * 60 * 60 * 1000;
~~~

This still creates **two decision sources**:

1. The server has the authoritative clock, policy, versions, and verified facts.
2. The browser has a potentially skewed device clock, stale data, and a copied formula.

When the cutoff changes, UI and server may deploy at different times. This is a form of Shotgun Surgery **crossing build/deployment boundaries**.

### 10.1. Frontend receives the server's decision DTO

~~~typescript
type CancellationPreviewDto = Readonly<{
  bookingId: string;
  evaluatedAtEpochMs: number;
  decision: CancellationDecision;
  policyId: string;
}>;
~~~

The client can render the **Cancel button**, projected refund, and warning text from **decision**, without copying the cutoff. The server evaluation timestamp and **policyId** help explain outcomes when policies change.

**Important:** the preview is only a point-in-time snapshot; when the command arrives, the server must recheck. Near the cutoff, the UI should indicate that eligibility can change over time.

### 10.2. When instant offline feedback is needed

For offline apps or instant UX, the client can perform a local **estimate**. However, it must:

- Clearly mark it as an **estimate**, not a guaranteed outcome.
- Track the **policy version** and latest synced data.
- Let the backend make **the final decision** and return displayable reasons.
- Design a flow for when the estimate differs from the server result.

Do not assume sharing TypeScript source between client and server makes it safe while **clocks, permissions, payment info, or versions** still differ.

### 10.3. Emails use the result from the event time

An email may be sent late after the booking is already CANCELLED. If the email service **re-evaluates** the policy at send time, it may see `status === CANCELLED` and conclude "no refund," even though the earlier receipt legitimately granted FULL.

Emails should receive the durable **cancellation receipt/refund intent/status** per contract. Never use the current time to "re-guess" a finalized decision.

## 11. Configuration and constants: consolidate at the right scope

A unified constant such as:

~~~typescript
const FULL_REFUND_CUTOFF_MS = 24 * 60 * 60 * 1000;
~~~

is valuable because it removes **magic numbers** within the same policy. Yet Shotgun Surgery usually stems from scattered **logic and data**, not just one constant.

### 11.1. Scenarios using versioned configuration

Suppose two campuses have different policies or rules change by effective date. We can define policy input:

~~~typescript
type CancellationPolicyConfig = Readonly<{
  policyId: string;
  fullRefundWindowMs: number;
  effectiveFromEpochMs: number;
}>;
~~~

What must be verified:

- **Which policy applies to which booking?** Based on booking creation, enrollment, cancellation time, or location?
- **Can config change mid-request?**
- **Do historical bookings** need to store the applied `policyId`?
- **Do frontend/workers** need the policy version to display and explain transactions?
- Is externally entered configuration validated and peer-reviewed with proper permissions?

Do not merely replace a constant with **config.get("refundWindow")** across ten callers: the decision stays scattered, merely sharing a lookup source.

### 11.2. Be careful when changing policies for existing bookings

If a booking was created under a 24h rule and later the rule changes to 48h, which rule applies to that user? This is a **product/legal decision** that must be confirmed. Options include:

- The policy at booking creation time.
- The policy at cancellation time.
- Policy by course/campus/ticket type.
- Transition periods with exceptions.

Do not guess "the new config applies to everyone" just because it is easier to implement. One policy owner clarifies the decision point, yet **does not automatically solve versioning**.

### 11.3. Do not merge every 24-hour number into one variable

**Pre-session reminder timing**, **voucher expiry**, and **refund cutoff** may all equal 24h while having **different change sources**. Sharing one constant because the numbers match creates a new Shotgun Surgery problem when each policy changes independently.

Name constants after **business meaning**, not numeric value.

## 12. When should data and behavior live in an Entity, Policy, or Module Function?

| Situation | Potentially suitable owner | Example | Warning |
| --- | --- | --- | --- |
| Rule protecting internal state of one aggregate. | **Domain entity/aggregate**. | Booking cannot cancel twice. | Do not pull HTTP/DB/payment SDKs into entities. |
| Pure rule using multiple inputs and varying by policy. | **Domain policy / module function**. | Cutoff and `refundVnd`. | Avoid policy reading hidden global context. |
| Rule requiring data from multiple systems. | **Application service orchestration + policy taking snapshot**. | Eligibility from booking and verified membership. | Do not let policy call external services if keeping it pure. |
| Presentation/formatting for a consumer. | **Presenter/DTO/projection**. | Localized wording for FULL/NONE. | Do not put refund rules in UI. |
| Vendor data mapping rule. | **Adapter**. | Provider response → RefundResult. | Do not let SDK error codes leak across domain. |
| Rules with versions per tenant/effective date. | **Policy + versioned configuration**. | 24h at campus A, 48h at campus B. | Lock version to booking and transaction. |
| Rule copied in batch/reports without controlling transactions. | **Read model from official results** or projection. | Dashboard displaying finalized refunds. | Avoid recalculating from unsynchronized data. |

### 12.1. There is no universal "put everything on the entity" answer

If all cancellation rules depend solely on Booking state, a **Booking.canCancel(...)** method may be the right owner. If rules vary by program/contract version, a dedicated policy helps separate reasons to change.

Judge by **what changes together**, **data sources**, **tests**, and **real boundaries**, not a design slogan.

### 12.2. There is no universal "put everything in a service" answer

If Booking simply exposes a public **status** and services mutate it arbitrarily, state-transition rules can remain scattered. **CancellationPolicy** and **Booking.cancel** collaborate: one decides **eligibility**, the other protects **aggregate invariants**.

### 12.3. Do not duplicate "sources of truth" via caches or DB views

To optimize reports, you might store a precomputed **refundEligible** column or materialized view. Yet if that column was computed with an old cutoff without a refresh/version policy, the system again has two diverging sources of truth.

You must define **what point in time that snapshot represents**, whether it updates, who produces it, and what semantics consumers read from it. Derived data can be stored, provided it has an owner and consistency contract.

## 13. Refactoring techniques and minimal choices

| Evidenced symptom | Technique to consider | Benefit | Risk if applied mechanically |
| --- | --- | --- | --- |
| Same formula/condition used in multiple places. | **Extract Function**, then **Move Method/Extract Policy** to right owner. | Single decision source and centralized tests. | Merging two distinct policies due to matching syntax. |
| Multiple classes reach deep into Booking data to decide. | **Encapsulate Field**, **Move Method**, or **policy input DTO**. | Reduces coupling to representation. | Long getter chains / Middle Man. |
| Same fields always participate together in one decision. | **Introduce Parameter Object / Value Object**. | Clarifies inputs, invariants, and units. | Creating a context bag holding DB/logger/token. |
| One change forces editing many subclasses because rules sit in wrong hierarchy. | **Move Method**, **Replace Inheritance with Delegation**, or capability interface. | Rules and types evolve more independently. | New complex base classes/hierarchies. |
| Rule constants scattered across many files. | **Replace Magic Number with Named Constant** tied to owner. | Avoids literal drift. | Branches still diverge despite shared constant. |
| Multiple JSON/provider converters repeat mapping. | **Adapter** at the boundary. | Isolates external schemas and errors. | Adapter hides meaningful error/status semantics. |
| Multiple callers select a policy implementation. | **Small Strategy/Factory** when real variants exist. | Picks right policy by contract/version. | Unneeded plugin registry / speculative generality. |
| Large service has multiple reasons to change. | **Extract Class/Function** by responsibility. | Avoids Divergent Change and Large Class. | Fragmenting into many ownerless classes. |
| Frontend and backend both compute decisions. | **API decision DTO** and server ownership. | Fewer logic sources and fewer deploy skew bugs. | UI must handle stale previews, latency, and offline fallback. |
| Worker recomputes rules after event emission. | **Event/receipt stores decision**. | Outcomes stay stable regardless of queue delay. | Unmanaged event schema/versioning. |

### 13.1. Criteria for choosing "Move Method" instead of creating a Policy

If an external method primarily uses **private state of Booking** to enforce transition invariants, **Move Method** onto Booking may be right. If it relies on **policy configuration with an independent lifecycle**, a pure policy taking a snapshot may fit better.

**Do not split by line count.** A 20-line policy with a clear owner is more valuable than a 5-line helper imported everywhere while each caller still decides its own variant.

### 13.2. Criteria for choosing a Value Object

If many rules use **Money + currency**, where value and unit carry invariants, Money can curb Primitive Obsession. If a lesson only has valid integer **paidAmountVnd**, you do not need 10 classes just to avoid `number`.

Keep inputs **minimal yet meaningful**; do not turn every parameter into an interface without real constraints.

## 14. Verifying Shotgun Surgery from real changes

A developer can read code and spot similar expressions, yet **Shotgun Surgery is a problem of change**. Gather evidence from requirements and edit history:

### 14.1. Tracing one requirement across commits/PRs

Suppose a PR changes the refund window from **24h** to **48h**. Build a table:

| File/code group in PR | Why did it change? | Does it implement the rule itself? |
| --- | --- | --- |
| CancellationPolicy | Owner changed the cancellation condition. | **Yes, authoritative decision site**. |
| PolicyTests | Guard expected boundaries for new requirement. | **No**, tests verify the rule. |
| Email translation | Update copy from "24h" to "48h". | **No**, presentation may intentionally update. |
| API adapter | Add **policyId** field to contract. | **No**, intentional schema change. |
| CancellationController | Changed cutoff condition in an `if`. | **Yes**, duplicated copy worth investigating. |
| RefundJob | Changed `refundVnd` formula itself. | **Yes**, if the job should merely execute a finalized decision. |
| DB migration | Added `policyVersion` column. | **No**, valid schema update for history. |

Once **re-deciding logic** is separated from **contract adaptation**, refactoring targets the root cause accurately.

### 14.2. Co-change is a hint, not a verdict

Git history tools may show **A, B, and C frequently appear in the same PR**. Yet co-change can come from:

- A large PR bundling multiple features.
- Releases or dependency upgrades.
- Renames, formatting, or lint fixes.
- Tests properly changing alongside production code.
- An API change intentionally requiring updates across adapters.

Therefore, **co-change does not by itself prove Shotgun Surgery**. Inspect **the reason to change** and the exact lines carrying the same rule.

### 14.3. Combining static search with runtime observation

Search should expand by **semantics**, not one literal:

- Expressions like **startsAt - now**, **now <= cutoff**, **isRefundable**.
- Domain terms such as **fullRefund**, **cancellationWindow**, **refundAmount**.
- Enums/statuses and reasons **CONFIRMED/CANCELLED/ALREADY_STARTED**.
- Config keys related to deadlines, money, and timestamps.
- DTOs or events carrying this decision.
- Handlers receiving callbacks, jobs, scheduled tasks, and plugins.

Runtime tracing or logs show **which paths actually execute**, yet miss rare callers, error paths, or external-repo consumers. Mark items **checked**, **unchecked**, or **not applicable** rather than claiming "found everything" without proof.

## 15. Metrics before and after refactoring

| Metric/evidence | How to use | Limitation |
| --- | --- | --- |
| **Places directly deciding the same rule** | Aim to reduce from many sources to one owner. | One policy with versioned implementations may be a valid requirement. |
| **Places edited when cutoff changes** | Compare impact of hypothetical 24h → 48h change. | Tests, docs, and schemas may still legitimately update. |
| **Condition branches with matching semantics** | Find copied logic across controllers, jobs, UI. | Syntactically similar branches may belong to different policies. |
| **Spread of internal fields across modules** | Measure coupling to `Booking.status/start/amount`. | Intentional read-only DTOs are not automatically a smell. |
| **Co-change/churn per PR** | Suggests areas changing for one reason. | Large PRs, formatting, or releases add noise. |
| **Mismatches between preview and command** | Concrete evidence of dispersion consequences. | One bug does not prove which design is optimal. |
| **Contract test failures** | Catch cutoff, status, and amount drift. | High coverage does not prove business correctness. |
| **Fan-out/import graph** | Observe dependencies of use cases and policies. | Fewer imports do not mean less coupling if global context is used. |
| **Change frequency by owner** | Distinguish cancellation rules from email, gateway, DB. | Two reasons can coincide in one release. |
| **Latency/query count after refactor** | Ensure API/policy did not accidentally add I/O. | Performance baselines must reflect real workloads. |
| **Consistency by `policyVersion`** | Supports tracing historical transactions and multi-version rollouts. | A version string does not replace audits/transactions. |

### 15.1. Do not set mechanical thresholds

There is no rule like **"more than five files is Shotgun Surgery"** or **"a policy must be under 100 lines."** A critical safety decision copied in two places can be high priority; a proper DB schema migration touching 20 files may have zero smell.

### 15.2. Evaluating with practical questions

Simulate changing **24h → 48h**, then check:

1. Does **only one source** deciding eligibility/`refundAmount` need to be edited?
2. Do all other consumers simply use **decision/receipt**?
3. Do boundary tests fail because **expected business rules** changed rather than four separate formulas being updated independently?
4. If services deploy at different times, do `policyVersion` and API contracts preserve consistent outcomes?
5. Is there any hidden 24h logic left in batch jobs, emails, or clients?

These criteria are far more useful than folder counts or LOC.

## 16. When **not** to merge similar-looking code

### 16.1. Two rules with the same number but different owners

Bookings must cancel **24h** ahead for a refund; reminders send **24h** ahead. Both cutoffs match today yet are owned by different product groups. Sharing a constant introduces pointless coupling.

### 16.2. Two booking types with different rules

Live sessions have a 24h cancellation window; on-demand courses have no specific start time. Forcing both into one **CancellationPolicy** full of flags (**isLive, isRecorded, isEnterprise, allowOverride**) invites **Large Class/Flag Arguments**.

Confirm whether a policy has **named variants** or needs dedicated policies per booking type sharing a common input/result contract where genuine substitutability exists.

### 16.3. Same business domain, data at two different moments

**Preview** reads current state, **cancelled booking** records the decision at confirmation time, and **refund worker** runs later. All three must not **recompute the same expression** against their own **now**. Consolidating a rule does not mean all three call `evaluate` at three different times; decide which output is a **historical snapshot** and which is a **current projection**.

### 16.4. Each bounded context has its own rule source

A payment system's **bank refund rules** differ from a learning platform's **free cancellation terms**. Both use the word "refund" yet are not the same decision.

Do not build a **UniversalRefundPolicy** knowing every provider, product, bank, agreement, and locale. Use clean contracts: booking produces a **refund intent** under its policy; the payment service handles provider-specific constraints.

### 16.5. UI and server need the same data but not the same responsibility

The frontend displays the refund amount and reason, yet **should not own the final decision**. Returning a decision DTO from the API can be right even if the frontend still updates **layout/translations** when requirements change.

### 16.6. Historical reports do not need to re-run policies

A dashboard answering "how much was refunded" can read **confirmed refund transactions**. It should not recompute from `booking.startDate` and today's cancellation rules, because both policies and payment states have evolved.

**One source of truth** is not always a function called at runtime everywhere; sometimes it is **the persisted, versioned result of an earlier decision**.

## 17. Verified step-by-step refactoring workflow

### Step 1 — State the symptom and consequence

Write concretely: "The same 24h rule is computed in preview, command, and message presenter; when the cutoff changes, missed edits cause UI and backend to disagree." Attach PRs/bugs/call sites rather than merely saying "duplicate lines."

### Step 2 — Scope **one** rule

Confirm conditions, statuses, monetary amounts, time boundaries, policy owner, consumers, applicable versions, and sample inputs. Do not accidentally include reminders, fee waivers, or no-show penalties just because they share the number 24.

### Step 3 — Map decision sources

Divide into:

- **Deciders:** places computing eligibility/`refundVnd` themselves.
- **Consumers:** places displaying or executing a decision.
- **Data owners:** places holding status/amount/start time.
- **Boundaries:** API, DB, payment, queue, UI, reports, external SDKs.

Note paths invisible to static search such as DI, plugins, generated code, SQL, config, events, and external clients.

### Step 4 — Write independent expected behavior

Build a boundary table like section 8, verifying the policy **at the exact cutoff**, for cancelled status, at start time, and for monetary amounts. Explicitly separate **correct rules** from **buggy legacy behavior**.

### Step 5 — Extract the pure function first

Extract **evaluate(snapshot, nowEpochMs)** into a clearly owned module with its own tests. Do not simultaneously change HTTP, queues, or database schemas in the same PR. Keep the input/output signature small for clean reuse.

### Step 6 — Migrate one low-risk caller

Switch preview to use the policy and verify expected outputs and contracts. If an old path must stay temporarily, wrap it as an adapter calling the new logic rather than keeping two independent algorithms.

### Step 7 — Migrate the command path and protect state

`Booking.cancel` uses the same policy and guards state transitions; application service enforces permissions, transactions/versions, and persists intent. Test that rejections leave state unchanged.

### Step 8 — Switch remaining consumers to **results**

Emails, frontend, and jobs stop calculating cutoffs themselves. Preview receives a decision DTO; email receives the receipt; worker receives the finalized `RefundIntent`. For offline UIs, clearly label estimates and enforce server final authority.

### Step 9 — Delete duplicated formulas after verifying consumers

Search again across alternative formulations of the cutoff and policy name. Once supported consumers are migrated, remove legacy logic. For public APIs, follow a deprecation/compatibility plan; do not delete based solely on **Find Usages = 0** inside one repo.

### Step 10 — Audit versions, concurrency, and side effects

Verify policy behavior for historical bookings, transactions/outbox, `commandId`/idempotency, permissions, clocks, stale UI previews, retries, and notifications. A pure policy does not solve these automatically.

### Step 11 — Measure the effect of a simulated change

Walk through a hypothetical PR changing cutoff to 48h: where does decision production code change, which tests need updating, and where must copy change? If three business-rule branches still need editing, Shotgun Surgery's root cause remains.

### Step 12 — Stop at the right time

Do not keep pulling emails, storage, and analytics into the policy just because they share the word "cancellation." Refactoring succeeds when **reasons to change have clear owners and consumers know minimal details**, not when the whole system shrinks into one class.

## 18. "Fixes" for Shotgun Surgery that introduce new smells

### 18.1. Moving only the literal into a constants file

~~~typescript
const CANCELLATION_HOURS = 24;
~~~

If controller, job, and UI still check status, cutoff, and money through separate branches, **you removed one magic number** without **consolidating the decision**. Test all branches and move logic to a real owner.

### 18.2. Creating a SharedUtils holding every rule

~~~typescript
class SharedUtils {
  // validateUser, calculateRefund, formatEmail,
  // queryBooking, computeShipping, exportCsv...
}
~~~

This class/module has too many reasons to change, creating **Divergent Change** and cross-dependencies. Place **CancellationPolicy** by business ownership and boundaries, not under "put shared code in utils."

### 18.3. Using global mutable config

~~~typescript
GlobalSettings.refundWindowHours = 48;
~~~

If concurrent requests or tenants use different policies, a mutable singleton makes decisions depend on timing and test order, causing concurrency bugs. Configuration must be selected/packaged by **scope and version**, not moved to globals.

### 18.4. Copying the policy to "avoid cross-service calls"

UI/service teams copy `evaluate` across repositories to avoid network calls. Without clear versioning, deployment, contracts, and ownership, those copies recreate Shotgun Surgery.

Options include **an API on the owning service**, **a versioned shared package with release discipline**, or **events carrying decisions**, depending on real boundaries. Shared code helps only when it prevents **logic divergence**, not merely by sharing an import name.

### 18.5. Forcing every caller to invoke the policy at processing time

`RefundWorker` takes `bookingId`, reads **Date.now()**, and calls the 24h policy after the booking was cancelled. The policy returns REJECTED because `status=CANCELLED` or the cutoff has passed.

Instead, the worker should execute the **RefundIntent** durably recorded when cancellation was approved. **Never re-evaluate a historical event against current state.**

### 18.6. Letting Policy own gateways and repositories

A pure policy gets replaced by **cancelAndRefundAndEmail**. Fewer places compute the rule, yet the class gains heavy dependencies and side effects, making testing hard and retries fragile. Keep domain decisions separate from orchestration and integrations.

### 18.7. Merging policies with different lifecycles

Free cancellation and free shipping both inspect **amountVnd** yet have different owners. Merging because inputs look alike creates artificial coupling; changing one rule unnecessarily impacts the other.

### 18.8. Treating comments as the "source of truth"

A comment saying "update five places when policy changes" helps avoid short-term omissions, yet **does not remove coupling**. Automated integration tests help, while continuing to reduce duplicated decision sites where appropriate.

### 18.9. Replacing every method with `process(context)`

A method taking a huge context hides what data the rule actually needs. When fields are added, callers still must know how to construct, validate, and manage context lifecycles. Use small, stable, **meaningful snapshots/inputs**.

## 19. Cross-system comparison scenarios

### Scenario A — Free shipping

**Observation:** Checkout, invoice, mobile client, and email all independently check **total >= 500,000** for free shipping.

**Diagnosis:** If this is one shipping policy, changing the threshold ripples everywhere. Let one policy decide and have consumers consume the shipping quote/decision. Do not let frontend treat an estimate as a binding commitment.

### Scenario B — Account lockout policy

**Observation:** Login API, web admin, and background job each independently check failed attempt counts and lockout duration.

**Diagnosis:** Potential Shotgun Surgery and security risk if lockout rules are duplicated. Establish an auth-policy owner, accurate data, and transactional/atomic counters. **Never** put security enforcement in UI.

### Scenario C — Invoicing tax rules

**Observation:** VAT rate is calculated in Order, InvoiceBuilder, CSV export, and reporting.

**Diagnosis:** Separate **finalized VAT on historical invoices** from **current VAT for quotes**. Tax policy can be versioned; invoices and reports read finalized values rather than recalculating under today's law.

### Scenario D — Status codes used across layers

**Observation:** Controller, worker, and UI all switch on **PAYMENT_PENDING/PAID/FAILED**, deciding differently in each place.

**Diagnosis:** Not every switch duplicates rules. UI picks colors, worker picks retries, domain enforces transitions. Consolidate **transition invariants**, not presentation/queue logic just because they share an enum.

### Scenario E — Same 24h literal, different policies

**Observation:** Reminder and cancellation both use a 24h interval.

**Diagnosis:** If they change independently, do not share one constant. Matching values are insufficient; verify shared decision and ownership.

### Scenario F — Rule copied to mobile

**Observation:** Server enforces a 48h cutoff after release; older mobile apps still calculate 24h.

**Diagnosis:** Logic dispersed across independently deployed apps. Use preview/decision APIs and backend enforcement; older clients need intentional compatibility or stale-state messaging.

### Scenario G — Per-tenant rate tables

**Observation:** Each tenant has its own policy, and teams copy services and edit constants.

**Diagnosis:** Use versioned policies/configs selected per tenant at boundaries; avoid global mutable settings. Do not build registries/patterns before confirmed variants require them.

### Scenario H — Worker runs after session start

**Observation:** Booking cancelled at the cutoff; refund worker runs two days later and rejects as "insufficient time for refund."

**Diagnosis:** Worker re-evaluated the rule at the wrong timestamp. Persist finalized refund intent/receipt, `policyId`, and idempotency.

### Scenario I — Two similar formulas for two class types

**Observation:** Live classes require 24h, workshops require 72h, yet both compare `startsAt` with `now`.

**Diagnosis:** Share a contract with named policy variants per booking type, or keep two separate policies if lifecycles diverge independently. Do not merge into magic enum/flag chains just to reduce code.

### Scenario J — Using one base class for all policies

**Observation:** `PolicyBase` has `calculateRefund`, `calculateTax`, `calculateShipping`, and `validateKyc`; subclasses use one part and throw on the rest.

**Diagnosis:** Signs of Speculative Generality and Refused Bequest. Split capabilities by responsibility; a domain policy is not a warehouse for every rule.

### Scenario K — Unit tests comparing only before vs. after

**Observation:** Tests verify old and new functions match, yet both use **>** mistakenly at the cutoff.

**Diagnosis:** Tests only prove two implementations agree. Require independent boundary expectations from specification, especially at exactly 24h.

### Scenario L — Consolidating only config

**Observation:** Everywhere uses shared `CANCELLATION_WINDOW_MS`, yet preview skips status checks, command checks status, and email uses local calendar days.

**Diagnosis:** A literal is not enough; consolidate **entire decision semantics** and verify boundaries.

### Scenario M — Service disconnected

**Observation:** UI cannot reach the preview server, so it assures users they are definitely getting a refund.

**Diagnosis:** If offline estimates are needed, clearly mark **unconfirmed**, carry policy version, and reconcile when the server responds differently; never use estimates to issue payments.

### Scenario N — A PR editing 20 files with no smell

**Observation:** Updating a versioned API response schema requires editing generated models, tests, docs, SDKs, and migrations, while only one place calculates refunds.

**Diagnosis:** Multiple edited files are the legitimate consequence of a changed contract. There is no evidence of multiple places **independently deciding** the same rule. Focus on compatibility verification rather than crying Shotgun Surgery automatically.

### Scenario O — Same rule modified by two teams

**Observation:** Booking team manages cutoff while Payment team maintains its own "refund eligibility" with a different number.

**Diagnosis:** Establish domain ownership and contracts across bounded contexts. Booking determines **refund intent** under booking policy; Payment handles provider execution capability/workflow, without two teams sneaking the same cutoff into two services.

### Scenario P — Shared tests while rule source stays duplicated

**Observation:** Integration tests call preview and command and compare results, yet code still has two independent policy branches.

**Diagnosis:** Tests lower risk yet do not eliminate change coupling. Move to a single decision owner while keeping integration tests to verify wiring.

### Scenario Q — One method doing too much

**Observation:** `CancelBookingManager` holds full rules, issues refunds, renders emails, and updates BI.

**Diagnosis:** Fewer places compute cutoff, yet Divergent Change and Large Class emerge. Split decision/transition/orchestration/presentation by reason to change.

### Scenario R — Policy version not persisted

**Observation:** After changing the cutoff, auditing an old booking cannot explain why it was refunded.

**Diagnosis:** A shared owner cuts duplication, yet **saving the decision and version at execution time** is what supports historical explainability. Define versioning before migration.

## 20. Self-check exercises

### Exercise 1 — Identifying dispersed change

In a PR changing free cancellation from 24h to 48h, a developer edits three services, each computing refund eligibility itself.

**Question:** Which code smell might this be, and what signal is stronger than file count?

**Suggested answer:** Candidate for **Shotgun Surgery** because **one business rule has multiple independent decision sources**. Strong evidence is three services implementing the same condition/amount and needing simultaneous updates, not the file count itself.

### Exercise 2 — Distinguishing from Divergent Change

A **BookingManager** changes whenever cancellation rules, email templates, payment SDKs, DB transactions, or analytics schemas change.

**Question:** Is this the same problem as Shotgun Surgery?

**Suggested answer:** Potentially **Divergent Change/Large Class** because one class has many reasons to change. If cancellation rules are also copied elsewhere, both smells coexist. Split responsibilities while keeping one owner for the business decision.

### Exercise 3 — Semantic equivalence

~~~typescript
const a = start - now >= 86_400_000;
const b = now <= start - 24 * 60 * 60 * 1000;
~~~

**Question:** Are these the same rule?

**Suggested answer:** The two expressions are arithmetically equivalent for valid timestamps in the example, yet you must verify they serve **the same rule and input domain**. If one checks reminders and the other refunds, do not merge them just because the formulas match.

### Exercise 4 — Boundary check

A session starts at 12:00 UTC. The learner cancels at exactly 12:00 UTC the previous day.

**Question:** Under the lesson's 24h contract, what is the result?

**Suggested answer:** **ALLOWED, FULL**, if status is CONFIRMED, since exactly 24 hours remain and the condition uses **>=**. Testing with **>** would break this boundary.

### Exercise 5 — Late cancellation before start

A learner cancels 23 hours 59 minutes before the session on a CONFIRMED booking.

**Question:** Can they cancel and receive a refund?

**Suggested answer:** Under the illustrative contract: **cancellable with no refund**; decision **ALLOWED, NONE, refundVnd=0**. Do not generalize this to a real product's actual policy.

### Exercise 6 — At exact start time

Booking is still CONFIRMED while **nowEpochMs === startsAtEpochMs**.

**Question:** What does the policy return?

**Suggested answer:** **REJECTED, ALREADY_STARTED** because the rejection check uses **now >= startsAt**. Test exact equality at the boundary.

### Exercise 7 — Same constant, different conditions

Preview and command both import **FULL_REFUND_CUTOFF_MS**; preview skips status checks, command checks status, and email adds a local-calendar-day check.

**Question:** Has Shotgun Surgery been solved?

**Suggested answer:** No. Only the literal was centralized while **decision semantics** remain dispersed. Centralize the policy returning a shared decision; consumers simply act on the outcome.

### Exercise 8 — Placing status ownership

`CancellationPolicy` returns **ALLOWED/FULL**, and the controller sets **booking.status = "CANCELLED"** directly.

**Question:** What ownership needs review?

**Suggested answer:** Booking/domain operations should guard transitions and invariants; the policy owns refund eligibility. Controllers/application orchestrate rather than mutating aggregate internals directly.

### Exercise 9 — RefundWorker recalculates

A booking cancels at cutoff with a FULL receipt, yet the worker runs two days later, calls the policy with `Date.now()`, and gets REJECTED.

**Question:** Should we modify the policy so the worker can recalculate?

**Suggested answer:** No. The worker should process the **finalized, durably stored RefundIntent**, rather than re-evaluating a historical decision at a later time. Add idempotency, reconciliation, and dedicated refund state.

### Exercise 10 — Preview and command diverge at cutoff

The UI fetches preview at 11:59:59.999 with 24h remaining; the user clicks Cancel two seconds later.

**Question:** Must the API grant a full refund based on preview?

**Suggested answer:** Not under the lesson's contract: the command re-evaluates at execution time. If the product requires locking refund amounts from preview, design explicit quote/token/version and validity windows.

### Exercise 11 — Separating reasons to change

A developer wants to move **formatEmail**, **requestRefund**, and **saveBooking** into `CancellationPolicy` to eliminate extra cancellation-related files.

**Question:** Why can this be harmful?

**Suggested answer:** Those behaviors have distinct reasons to change, creating a **God Object/Divergent Change**, pulling in I/O, and complicating tests. Centralize only the domain decision; application/provider/presenter keep their own contracts.

### Exercise 12 — Which metric matters?

Before refactoring, changing the cutoff required editing three decision sites. After refactoring, it edits one policy, three test suites, and one translation file.

**Question:** Does a larger file count prove failure?

**Suggested answer:** No. **Decision sources** dropped to one; tests and translations update intentionally. Measure duplicated logic, drift bugs, real blast radius, and dependency boundaries—not total file count alone.

### Exercise 13 — Two policies both using 24 hours

24h pre-session reminder and 24h free cancellation.

**Question:** Should both share a constant **ONE_DAY_FOR_ALL_POLICIES**?

**Suggested answer:** Not if the policies have different owners and reasons to change. Matching numbers do not prove shared knowledge.

### Exercise 14 — Historical data

A booking cancelled on day 1 under the 24h policy; on day 10 the policy changes to 48h. On day 11 a report recomputes old booking eligibility under the new policy.

**Question:** Consequence and prevention?

**Suggested answer:** The report can misexplain historical decisions. Persist **receipt/refund intent and `policyId`/version** at decision time; reports read finalized facts instead of inferring from new policies.

### Exercise 15 — Tenant-specific policy

Campus A cancels free up to 24h; Campus B up to 48h.

**Question:** Should we copy services per campus or use a mutable global?

**Suggested answer:** Both carry risk. Use **config/versioned policies per campus** selected with explicit scope; the policy receives validated input/context. Ensure each booking tracks its policy and requests never overwrite globals.

### Exercise 16 — Multiple currencies

A new requirement supports bookings paid in USD and VND; legacy code uses **paidAmountVnd: number**.

**Question:** Is moving to a shared policy enough?

**Suggested answer:** No. You must confirm currencies, rounding rules, amount types, and payment contracts. This is a **domain change** needing separate tests; do not mix it casually into structural refactoring.

### Exercise 17 — Local timezone offset

Backend evaluates **24 elapsed hours** in epoch milliseconds, while frontend checks **end of previous day** in Vietnam local time.

**Question:** Why is changing a constant not enough?

**Suggested answer:** These are **two different definitions of time**, not two different constant values. Lock down one policy contract, timezone, and boundary; let the frontend render server decisions.

### Exercise 18 — A PR changing 20 files

A PR updates a versioned API response schema, SDKs, docs, generated models, tests, and migrations, with only one place calculating refunds.

**Question:** Is this enough evidence for Shotgun Surgery?

**Suggested answer:** Not yet. Many layers updating for a public contract can be valid. You must prove **multiple places independently implement the same rule**.

### Exercise 19 — Same rule across two repositories

Mobile and backend both hold copied cancellation-calculation functions; both deploy independently on separate schedules.

**Question:** Which architectural options should be considered?

**Suggested answer:** Make the backend the **source of truth** returning a decision DTO; if offline preview is needed, use a versioned estimate with discrepancy notices and final server verification. A versioned shared package alone does not resolve clock or authorization differences.

### Exercise 20 — "One place calculating" yet concurrency fails

Two requests both load a CONFIRMED booking, both call the same policy, and both record a refund intent.

**Question:** Is the refactoring already safe?

**Suggested answer:** No. You need transactions or optimistic locking, stable idempotency keys, outbox, and real backend verification. Having one rule owner does not guarantee exactly-once execution.

## 21. Diagnostic template for code review

| Item to record | Specific questions and evidence |
| --- | --- |
| **Rule under review** | A single descriptive sentence including status/inputs/time/amount and boundaries. |
| **Reason to change** | Which policy changed? Who approved it? Are there PRs/incidents as evidence? |
| **Decision-making sites** | Which functions/controllers/jobs/SQL/clients compute the same rule themselves? |
| **Result-consuming sites** | Which UIs, emails, reports, or workers only need the decision/receipt? |
| **Data and ownership** | Which fields does Booking own; which rules does Policy own; which I/O does Integration own? |
| **Semantic or syntactic duplication?** | Do they share pre/postconditions, policy owner, version, and reason to change? |
| **Time boundaries** | Epoch ms, timezone, `>=` vs `>`, clock source, cutoff? |
| **Money and statuses** | Amount/currency, rounding, CONFIRMED/CANCELLED, refund pending vs completed? |
| **Owner choice** | Entity, policy, module function, adapter, read projection, or versioned config? Why? |
| **Technique** | Extract Function/Move Method/Policy/Parameter Object/Adapter/Encapsulate Field? |
| **What not to merge?** | UI formatting, refund provider, persistence, authorization, analytics with separate change reasons? |
| **Callers to migrate** | Backend, mobile, email, async jobs, public APIs, plugins, generated code, legacy clients. |
| **Expected tests** | Exact cutoff, near cutoff, reject started/cancelled, amounts/statuses. |
| **Runtime risks** | Clock, stale preview, concurrency, idempotency, retries, outbox, partial failure. |
| **Compatibility/versioning** | Which policy applies to historical bookings? Are events/DTOs/APIs versioned? |
| **Post-refactor measurement** | How many places still decide the same rule; are change impact and tests aligned? |

### 21.1. Pre-approval PR checklist

- [ ] Stated **a specific rule** with input/output cases rather than simply "remove duplicates"?
- [ ] Proved copies share **the same reason to change**, not merely the same literal?
- [ ] Searched for syntactically different expressions of the same condition?
- [ ] Established an **authoritative decision owner** with clear input/output contracts?
- [ ] Ensured display/execution consumers do not **recalculate** the rule at a different time?
- [ ] Kept **Booking** guarding state transitions; policy does not mutate internals arbitrarily?
- [ ] Kept UI/email out of backend authority on money and permissions?
- [ ] Ensured `RefundWorker` uses the **finalized intent**, not recalculating with `Date.now()`?
- [ ] Included tests for **exact cutoff**, before cutoff, after cutoff, already started, and already cancelled?
- [ ] Included **independent expected results** in tests rather than only comparing old vs. new code?
- [ ] Preserved error behavior, timezones, amounts/currencies, and statuses per spec?
- [ ] Distinguished **decision/intent** from **completed** refund?
- [ ] Audited storage/transactions/outbox/idempotency within scope?
- [ ] Checked APIs/versions, plugins, generated code, and external-repo consumers?
- [ ] Avoided **God Objects**, global mutable context, or unnecessary speculative abstractions?
- [ ] Able to describe a hypothetical PR changing 24h → 48h without editing multiple places that **recompute** the rule?

## 22. Key takeaways

- **Shotgun Surgery** is the symptom where **one reason to change forces editing many places implementing the same decision**. There are no hard thresholds on file count, lines of code, or imports.
- **Consolidating data and behavior for the same rule** means defining an owner, meaningful inputs, one tested decision function, and clear output contracts; not merely moving magic numbers into a constants file.
- **Separate decision from execution:** Policy decides **eligibility and refund amount**, Booking guards **status**, application/repository handles **transactions**, worker/payment executes **refund intent**, and UI/email only **present outcomes**.
- **Never recompute historical decisions** from current state and current clocks. Persist receipts/intents, policy versions, and payment states when needed.
- **Keep intentional differences:** a 24h reminder is not automatically the same rule as a 24h cancellation; booking types, campuses, tenants, and time-bounded rules may need policy variants.
- **Do not cure Shotgun Surgery with a God Object.** Consolidate one source of knowledge while keeping I/O, presentation, and infrastructure separate to prevent Divergent Change/Large Class.
- **Boundary tests matter more than counts.** Exact cutoff, near cutoff, `now >= startsAt`, status `CANCELLED`, and `refundVnd` need independent expected behavior from requirements.
- **One shared policy does not guarantee operational safety.** Clocks, permissions, transactions, optimistic concurrency, idempotency, and outbox all need proper design.
- **Refactor on evidence:** use PR/co-change, call sites, historical bugs, tests, and consumer scope to reduce decision sites without breaking contracts or correctness.

When a small requirement forces editing many files, resist rushing to "put everything into one service." Ask: **"Which fragments are re-deciding the exact same rule?", "Who owns that data and those invariants?", "Which remaining places actually need to calculate vs. only needing the finalized result?"** Answers grounded in context and tests reduce Shotgun Surgery while keeping the architecture understandable, adaptable, and safe against side effects.
