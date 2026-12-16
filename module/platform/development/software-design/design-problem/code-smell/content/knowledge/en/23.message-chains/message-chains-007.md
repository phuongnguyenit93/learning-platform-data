# Assessing When Adding Forwarding Methods Creates a Middle Man

## Lesson Objectives

In the **Message Chains** chapter, a common design signal is code traversing multiple objects to fetch a value or request a behavior:

```ts
const nextStartUtcMs = enrollment
  .getCourse()
  .getSchedule()
  .findNextSession(nowUtcMs)
  ?.startsAtUtcMs;
```

A familiar refactoring is **Hide Delegate**: adding a method on an object closer to the caller to hide the navigation chain. Yet if you keep adding a forwarding method for every getter at the far end, that object can turn into a **Middle Man**—an intermediary class that mostly delegates calls to another object without a clear responsibility of its own.

The lesson **“Assessing When Adding Forwarding Methods Creates a Middle Man”** helps you find the balance: **do not expose excessive internal structure to clients**, yet **do not build dozens of valueless delegation methods**. In the curriculum covering code smells like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, we use context, tests, change evidence, and metrics to choose the right refactoring instead of applying formalistic rules.

After this lesson, you will be able to:

- Explain **Message Chains**, **Hide Delegate**, **Middle Man**, and the difference between *traversing structure* and *invoking a meaningful behavior*.
- Recognize when call chains couple callers to internal structure versus when data navigation is legitimate.
- Distinguish **forwarding methods that protect a contract** from **methods that merely copy a signature and return the delegate's result**.
- Assess **data ownership, caller count, co-change history, optional cases, and modification cost** before adding a delegate.
- Choose among **intentional Hide Delegate**, **Remove Middle Man**, **Move Method**, **Extract Function**, **projection/DTO**, **query service**, or **keeping the access path**.
- Design tests protecting ordering, errors, permissions, timing, and consistency when trimming getter chains.
- Avoid “fixing” one smell by introducing a new **Large Class, Feature Envy, Shotgun Surgery, or Premature Generalization**.

## 1. What Are Message Chains?

A **Message Chain** happens when a caller repeatedly asks object A for B, uses B to get C, and continues using C to find D before accomplishing its own task.

Example in a course management platform:

```ts
const session = enrollment
  .getCourse()
  .getSchedule()
  .findNextSession(nowUtcMs);

const startsAtUtcMs = session?.startsAtUtcMs ?? null;
```

To understand one line of code, the reader must know:

1. How `Enrollment` links to `Course`.
2. Where `Course` keeps `Schedule`.
3. By what criteria `Schedule` finds the next session.
4. Which timestamp `Session` stores and whether it can be absent.

If the `Course → Schedule → Session` structure changes to `Course → CalendarService → Session`, many callers may need edits even though the “view upcoming session time” contract **did not change**.

**The key signal is callers depending on an internal path**, not merely multiple `.` characters appearing.

### Is every long chain a smell?

No. Example:

```ts
const provinceCode = shippingAddress.province.code;
```

If `shippingAddress` is an **immutable DTO with a stable public schema**, reading nested structure can match its purpose. Conversely, a domain service digging into another object and mutating its internal collection can be concerning even in two steps.

Some diagnostic questions:

- Are the objects in between **domain objects with distinct ownership**, or merely **schema-defined data structures**?
- Does the caller need a **value at the destination**, or is it trying to execute a **business behavior**?
- If an intermediate class changes how it stores data while **external behavior stays intact**, must callers change?
- Is the caller making decisions that properly belong to the object at the end of the chain?
- Is the same navigation path duplicated in multiple places?

## 2. What Does Hide Delegate Solve?

**Hide Delegate** moves calls targeting an intermediate object into an easier-to-understand API on the object closer to the caller.

From:

```ts
const city = order.getCustomer()
  .getShippingProfile()
  .getAddress()
  .getCity();
```

to:

```ts
const city = order.getShippingCity();
```

On the positive side, callers no longer know `Customer → ShippingProfile → Address`. If internal structure changes, only `getShippingCity`'s implementation may need updating.

Yet from the snippet alone, **we cannot conclude** the new method is good design. Ask:

- Does `Order` genuinely **own the concept of “shipping city”**?
- Must the shipping city be the **address snapshot at order placement**, or the customer's current address? Does moving the call mask a business discrepancy?
- Do multiple callers use this result, or only a single mapper?
- Does adding a method reduce cascading changes, or merely add another place to maintain?
- Each time another display field is needed, will we keep adding another getter to `Order`?

**Hide Delegate is a technique**, not a rule to apply to every chain.

## 3. What Is Middle Man?

**Middle Man** emerges when a class or object spends most of its work **forwarding calls** to another object without creating clear value in contracts, policies, or responsibilities.

Example:

```ts
class Enrollment {
  constructor(private readonly course: Course) {}

  getNextSessionStart(nowUtcMs: number): number | null {
    return this.course.getNextSessionStart(nowUtcMs);
  }

  getNextSessionEnd(nowUtcMs: number): number | null {
    return this.course.getNextSessionEnd(nowUtcMs);
  }

  getNextSessionRoom(nowUtcMs: number): string | null {
    return this.course.getNextSessionRoom(nowUtcMs);
  }

  getNextSessionId(nowUtcMs: number): string | null {
    return this.course.getNextSessionId(nowUtcMs);
  }
}
```

The methods only change the **call path**. If `Enrollment` does not own the schedule, adds no enrollment-specific rules, and forwards everything to `Course`, the class begins acting as a **pseudo-router**.

However, a facade or adapter can also forward many calls and still hold **high value**, because it protects a stable API, translates protocols, normalizes errors, checks permissions, or forms a module boundary. Therefore:

> **Do not use the ratio of one-line `return delegate...` methods as sole proof to delete a Middle Man.**

Identify that class's **contract role**.

### Different Kinds of “Forwarding”

| Method type | Example | Assessment |
| --- | --- | --- |
| Purely technical forwarding | `getTitle() { return delegate.getTitle(); }` | Candidate Middle Man if lacking a contract reason |
| Stable API gateway | `getAccountBalance()` hides multiple adapter versions | Can be legitimate |
| Permission guard | `getAuthorizedSessionInfo(viewer)` checks permissions before returning | Real responsibility; must be tested |
| Data-language translation | `toDomainError(vendorError)` | Valid adapter when boundary is clear |
| Business behavior | `canEnrollAt(now)` checks policy on rightful owner | Not merely forwarding |
| DTO projection | `getUpcomingSessionCard()` returns snapshot serving use case | Can fit well at the right layer |
| “God facade” | 40 getters for every field of every object | Worth investigating for API bloat and blurred ownership |

## 4. Two Smells Can Pull Each Other into a Vicious Cycle

A common refactoring loop:

1. Callers have the chain `a.getB().getC().getD()`.
2. We add `a.getD()` to hide the path.
3. Other needs ask for `getE()`, `getF()`, `getG()`.
4. Object A accumulates more and more forwarding-only methods.
5. We spot **Middle Man** and delete the forwarding methods.
6. Callers go back to traversing the original chain and knowing B/C/D structures again.

The way out is not alternating between **Hide Delegate** and **Remove Middle Man**. Determine:

- **What behavior does the consumer genuinely need?**
- **Which object owns the data/algorithm?**
- **At which boundary should callers depend on a stable contract?**
- **Should we return multiple individual fields or one meaningful result for the use case?**

If the need is **“display the upcoming live session,”** an `UpcomingSessionSummary` result usually makes more sense than four separate forwarding getters.

## 5. End-to-End Example: Viewing the Upcoming LIVE Session

Suppose an e-learning application has these concepts:

- `Enrollment`: a learner's enrollment, containing ID, course, learner, and status.
- `CourseOffering`: an offered course.
- `SessionSchedule`: the course's collection of live sessions.
- `LiveSession`: a session with ID, start/end times, and display room label.

**Illustrative rules:**

1. A session counts as **upcoming** if `startsAtUtcMs >= nowUtcMs`.
2. If multiple upcoming sessions exist, pick the one with the **earliest start time**; on ties, preserve original data order.
3. Only learners with a **CONFIRMED** enrollment and matching `learnerId` may view the schedule card in this use case.
4. The returned session requires `sessionId`, `startsAtUtcMs`, `endsAtUtcMs`, and `roomLabel`.
5. When no upcoming session exists, return `null`.
6. `nowUtcMs` is captured **once for the use case**, rather than calling `Date.now()` separately per field.
7. Example room info is purely a **display label**, not a room join URL or access token.

These rules serve to teach setting responsibility boundaries; real systems must verify schedules, timezones, ongoing classes, resource permissions, data versions, and rescheduling mechanisms.

### 5.1. Meaningful Domain Data

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type LiveSession = Readonly<{
  id: string;
  startsAtUtcMs: number;
  endsAtUtcMs: number;
  roomLabel: string;
}>;

type UpcomingSessionSummary = Readonly<{
  sessionId: string;
  startsAtUtcMs: number;
  endsAtUtcMs: number;
  roomLabel: string;
}>;
```

`LiveSession` is input data for schedule management; `UpcomingSessionSummary` is a **use-case projection**. They look alike yet do not have to share identical lifecycles and contracts. If the domain adds internal notes, meeting tokens, or instructor-only data, the projection can **deliberately omit** those fields.

### 5.2. Initial Chain

```ts
// Pre-refactoring version, abbreviated for illustration.
const next = enrollment
  .getCourse()
  .getSchedule()
  .findNextSession(nowUtcMs);

if (next) {
  return {
    sessionId: next.id,
    startsAtUtcMs: next.startsAtUtcMs,
    endsAtUtcMs: next.endsAtUtcMs,
    roomLabel: next.roomLabel
  };
}
return null;
```

What is concerning is not just the four dots. If controllers, mobile APIs, notification builders, and dashboards **all** have to find `Course → Schedule → LiveSession` themselves, they all depend on internal structure.

Moreover, if controllers check permissions themselves using multiple fields on `Enrollment`, another place might forget the check and leak schedules. That is a **responsibility and security risk** to investigate, not a reason to shove all authorization into `Enrollment.getRoomLabel()`.

## 6. Over-Refactoring: Adding Getters on Enrollment for Each Field

A superficial fix is:

```ts
class Enrollment {
  constructor(private readonly course: CourseOffering) {}

  getNextSessionId(nowUtcMs: number): string | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.id ?? null;
  }

  getNextSessionStart(nowUtcMs: number): number | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.startsAtUtcMs ?? null;
  }

  getNextSessionEnd(nowUtcMs: number): number | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.endsAtUtcMs ?? null;
  }

  getNextSessionRoomLabel(nowUtcMs: number): string | null {
    return this.course
      .getSchedule()
      .findNextSession(nowUtcMs)?.roomLabel ?? null;
  }
}
```

This is an **illustration of a problematic version**, not a standard class to use alongside the later code blocks.

### What improved?

- Callers do not need to know `CourseOffering` or `SessionSchedule`.
- Schedule structure changes can be hidden behind `Enrollment`.

### What got worse?

- `Enrollment` carries **four methods not clearly belonging to enrollment lifecycle**.
- Each method runs `findNextSession` again, potentially scanning the schedule **four times**.
- If the schedule is mutable or updated between calls, the four fields could come from **different sessions**.
- If another field like location, material link, or instructor is needed, `Enrollment` bloats with another getter.
- `Enrollment` tests couple to schedule logic, risking **Feature Envy** and **Large Class**.
- Changing how schedules are searched requires checking a swath of forwarding methods and their callers.

**A refactoring that shrinks Message Chains while growing Middle Man can be a bad trade-off.**

## 7. Spotting Middle Man with a Responsibility Map

Tabulate what each class **has the right to own**:

| Component | Meaningful responsibility | Should not take on |
| --- | --- | --- |
| `Enrollment` | Which course a learner enrolled in, status, and enrollment lifecycle | Knowing every schedule field structure, formatting UI cards |
| `CourseOffering` | Offered course and stable academic info | View permissions for a specific user without context |
| `SessionSchedule` | Finding sessions matching time/schedule criteria | Checking user permissions or formatting HTTP responses |
| `LiveSession` | Data and invariants of a session | Calling external database/authorization |
| `EnrollmentSessionQuery` (use case) | Verifying enrollment/viewer, retrieving appropriate projection | Knowing Set/array storage details of schedule |
| `UpcomingSessionSummary` | Output data per contract | Sending emails, writing DB, or authenticating clients itself |

Again, this is **one possible breakdown**, not a mandatory class set. Small apps can use functions and records instead of classes. What matters is **not forcing Enrollment to do jobs just because it is the object closest to the controller**.

## 8. Meaningful Approach: Let the Schedule Own Finding Sessions

`SessionSchedule` can hide storage and the next-session search algorithm.

```ts
class SessionSchedule {
  private readonly sessions: readonly LiveSession[];

  constructor(sessions: readonly LiveSession[]) {
    // Snapshot primitive-only records so callers cannot mutate
    // original elements right after constructor.
    this.sessions = sessions.map(session => ({ ...session }));
  }

  findNextSession(nowUtcMs: number): LiveSession | null {
    let next: LiveSession | null = null;

    for (const session of this.sessions) {
      if (session.startsAtUtcMs < nowUtcMs) {
        continue;
      }

      if (
        next === null ||
        session.startsAtUtcMs < next.startsAtUtcMs
      ) {
        next = session;
      }
    }

    // Return a snapshot; do not expose internal mutable references.
    return next === null ? null : { ...next };
  }
}
```

The illustrative algorithm scans `O(n)` sessions and picks the one with the smallest start time not before `nowUtcMs`. When two sessions tie, `<` keeps the earlier-appearing session.

**Limitations:** this version assumes data was already validated at the boundary; `startsAtUtcMs` and `endsAtUtcMs` must be finite, in the right units, with `startsAtUtcMs < endsAtUtcMs`. If the domain allows editing schedules after constructing `SessionSchedule`, an update/version mechanism is needed rather than treating the constructor snapshot as always current.

### Question on responsibility

At call sites, do we need `getSchedule().getSessions().filter(...).sort(...)[0]`? Usually no. `SessionSchedule.findNextSession(now)` **owns a meaningful behavior**, so hiding the inner algorithm makes sense.

That does not mean `Enrollment` must forward every attribute of the result.

## 9. A Meaningful API on CourseOffering

If `CourseOffering` **owns the session schedule** and callers need a contracted projection, it can expose one operation:

```ts
class CourseOffering {
  constructor(
    readonly id: string,
    private readonly schedule: SessionSchedule
  ) {}

  nextUpcomingSession(
    nowUtcMs: number
  ): UpcomingSessionSummary | null {
    const session = this.schedule.findNextSession(nowUtcMs);

    if (session === null) {
      return null;
    }

    return {
      sessionId: session.id,
      startsAtUtcMs: session.startsAtUtcMs,
      endsAtUtcMs: session.endsAtUtcMs,
      roomLabel: session.roomLabel
    };
  }
}
```

This is also a form of **delegation** from `CourseOffering` to `SessionSchedule`. Yet it is not automatically Middle Man:

- The name `nextUpcomingSession` expresses **a capability of the course**, not a technical traversal path.
- The contract returns **one meaningful result, captured in a single lookup**, rather than four getters.
- `CourseOffering` hides schedule details and shapes a simple projection.
- Callers do not know whether `SessionSchedule` is an array, DB cursor, calendar service, or another structure.

However, if `CourseOffering` gains dozens of methods merely forwarding every calendar feature without real responsibility for them, re-evaluate. At that point, a **direct query service over schedules** may be a better boundary. **A well-named operation does not exempt checking ownership and cost.**

## 10. Removing Unnecessary Forwarding Layers on Enrollment

Instead of having `Enrollment` hold a reference to the entire `CourseOffering` object and expose a series of `getNextSession...` methods, a design can store the **course identifier** and enrollment status.

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type EnrollmentRecord = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
}>;
```

If the real system requires object links between Enrollment and Course for aggregates/lifecycles, you do not have to delete them. The key point is that **callers of schedule viewing do not need to depend on navigating through Enrollment**.

A query/use-case function can coordinate:

```ts
function getUpcomingSessionForEnrollment(
  enrollment: EnrollmentRecord,
  course: CourseOffering,
  viewerLearnerId: string,
  nowUtcMs: number
): UpcomingSessionSummary | null {
  if (enrollment.learnerId !== viewerLearnerId) {
    throw new Error("ENROLLMENT_ACCESS_DENIED");
  }

  if (enrollment.courseId !== course.id) {
    throw new Error("COURSE_MISMATCH");
  }

  if (enrollment.status !== "CONFIRMED") {
    return null;
  }

  return course.nextUpcomingSession(nowUtcMs);
}
```

### Why is this boundary clearer?

- `EnrollmentRecord` is not a “gateway” walked through to reach every related object.
- `CourseOffering` and `SessionSchedule` own session-finding logic.
- The use case owns **display eligibility rules** based on status and identity.
- Callers receive a unified `UpcomingSessionSummary` or `null`.
- If schedule structure changes while the projection contract holds, the use case and API do not necessarily change.

**Security note:** `viewerLearnerId` in the example must come from a **trusted server-side auth context**, never trusting an arbitrary ID string sent by the client. A real system also verifies tenant, course permissions, timing, and status from authoritative sources. The example function is not a full authorization system.

### An important point about data versioning

`CourseOffering` here holds a schedule snapshot at construction time. If the schedule changes in the database, a long-lived instance may go stale. Do not assume hiding getter chains automatically solves **stale data**. Query services must choose read timing and data sources matching the contract.

## 11. Comparing the Three Approaches

| Approach | What does caller know? | Strengths | Risks |
| --- | --- | --- | --- |
| **Follow the Message Chain** | `Enrollment → Course → Schedule → Session` | Direct, few wrappers, sometimes great for DTOs/schemas | Structural coupling, easy to duplicate paths and checks |
| **Add many getters to Enrollment** | Only `Enrollment.getX()` | Hides path, easy to call | Enrollment becomes **Middle Man**, API bloat, repeated lookups, mixed responsibilities |
| **Meaningful operation + use case/query** | Calls behavior returning contracted projection | Clear ownership and permission checkpoints, reduces ripple edits | Added boundaries must be justified; avoid complex frameworks |

No single option wins every scenario. If only **one place reads a nested DTO** and the schema is a public contract, keeping the Message Chain may be right. If there are multiple callers and important access rules, a **named operation + projection** is worth considering.

## 12. When Is Hide Delegate a Good Choice?

**Hide Delegate** helps if hiding an object:

1. Eliminates multiple callers' dependency on a **frequently changing internal structure**.
2. Protects **named invariants/contracts** belonging to the receiving object.
3. Centralizes a **business decision** previously duplicated across places.
4. Reduces risk of callers navigating and **mutating state** of the hidden object.
5. Returns a **meaningful result**, rather than copying the entire internal API.
6. Forms a boundary with clear owner, tests, and compatibility policy.

Example better than four separate getters:

```ts
const sessionCard = course.nextUpcomingSession(nowUtcMs);
```

This is **one behavior**: return a snapshot of an upcoming session per rules. Callers do not need to know whether the session came from an array or repository.

### Protecting invariants instead of just returning getters

Order example:

```ts
// Navigating and mutating internal data: concerning.
order.getPayment().getLedger().entries.push(rawEntry);
```

An operation like `order.recordVerifiedPayment(paymentEvidence)` can protect invariants better if **Order truly owns** that decision. Yet if ledger writes belong to an independent finance system, putting it in Order can create the wrong boundary. Look at **who has authority to mutate**, not just the final dot's position.

## 13. When Does Remove Middle Man Fit?

**Remove Middle Man** can fit when:

- Most methods on a class merely call through to a delegate with the same parameters/results.
- The class protects neither permissions, invariants, versioning, protocol translation, nor a stable API.
- Callers **are allowed and expected** to know the underlying object.
- Adding a new capability always forces editing the wrapper while the wrapper itself adds no value.
- Removing the wrapper will not create a new dangerous internal Message Chain.

Example:

```ts
// Before: wrapper has no other role.
class CalendarFacade {
  constructor(private readonly schedule: SessionSchedule) {}

  findNext(nowUtcMs: number): LiveSession | null {
    return this.schedule.findNextSession(nowUtcMs);
  }
}
```

If `CalendarFacade` exists solely to mirror `findNextSession` and all consumers **live in the same schedule layer**, consider letting them use `SessionSchedule` directly.

Yet if `CalendarFacade` is a **stable public API**, cross-team contract, or schedule-version gateway, removing it can cause breaking changes and expose details that should stay hidden.

**Remove Middle Man does not mean undoing every Hide Delegate.** It requires evaluating **who is allowed to know whom** after removal.

## 14. Counting Forwarding Methods Alone Is Insufficient to Decide

A common metric is the ratio of methods merely doing:

```ts
method(args) {
  return this.delegate.method(args);
}
```

If the ratio is high, investigate Middle Man. Yet a proxy, adapter, or facade class may **intentionally have many delegating methods** to protect other goals: API stability, retries, telemetry, service boundaries, or access control.

Place each method in a table:

| Method | Pure forwarding? | Contract value | Consumers | Decision |
| --- | --- | --- | --- | --- |
| `Enrollment.getNextSessionStart` | Yes | Unclear beyond hiding path | Controller | Suspect redundant |
| `Enrollment.getNextSessionEnd` | Yes | Unclear; risks repeated session scans | Dashboard | Suspect redundant |
| `CourseOffering.nextUpcomingSession` | Delegates + projects | One upcoming session per contract | Query/UI | Worth keeping |
| `AuthorizedScheduleGateway.read` | May delegate | Protects authorization / data source | API | Verify contract |
| `VendorCalendarAdapter.fetch` | May delegate | Hides vendor SDK, normalizes errors | Application | Worth keeping |
| `DTO.getTitle` | May be getter | Follows schema/serialization | Mapper | Do not auto-flag as smell |

**Note:** “contract value” needs **evidence**. Never merely rename `getX` to `resolveX` and claim meaningful behavior was created.

## 15. The “Law of Demeter” Is Not a Ban on Dots

The principle is often summarized as **communicate only with direct acquaintances**, avoiding making one object depend deeply on another object's object network.

Yet mechanical application can trigger a **method forwarding explosion**:

```ts
a.getB().getC().getD().getValue();
```

gets “fixed” into:

```ts
a.getValue();
```

and soon dozens of `a.getOtherValue()` methods follow.

### A More Useful Interpretation

- Domain objects should avoid **knowing volatile internal structures** of other domain objects.
- APIs should expose **behaviors or data callers actually have a right to use**.
- DTOs/read models with clear schemas can be traversed structurally without breaking domain encapsulation.
- Mappers or adapters can **actively depend on payload structure** because that is their integration duty.
- Dependencies should match **ownership and reasons to change**, not minimize `.` counts.

Example:

```ts
const total = apiResponse.items
  .filter(item => item.active)
  .map(item => item.amountVnd)
  .reduce((sum, amount) => sum + amount, 0);
```

Despite multiple consecutive calls, this is a **data pipeline**—not necessarily a Message Chain across objects with distinct responsibilities. **Fluent APIs** and collection transformations must be distinguished from deep domain navigation.

## 16. Do Not Turn Projections into a “God DTO”

One way to fight Message Chains is creating one giant DTO holding every field anyone might ever need:

```ts
type EverythingEnrollmentView = {
  student: unknown;
  course: unknown;
  schedule: unknown;
  sessions: unknown;
  payment: unknown;
  attendance: unknown;
  certificate: unknown;
};
```

This may merely **shift coupling** onto a huge object, widen exposed data, and couple multiple use cases to one shared schema.

A better approach is a **purpose-specific projection**:

```ts
type UpcomingSessionCard = Readonly<{
  sessionId: string;
  startsAtUtcMs: number;
  endsAtUtcMs: number;
  roomLabel: string;
}>;
```

If a use case genuinely needs another display field, update **that use case's** projection and tests. Do not turn it into a dumping ground for payment tokens, private enrollment notes, and internal metadata.

**Reducing Message Chains does not mean returning the entire object at the end of the chain.** Sometimes returning **less data** makes boundaries clearer.

## 17. When Does Move Method Fit Better Than Hide Delegate?

If code in A repeatedly reads B's data to make a decision **belonging to B's responsibility**, **Move Method** can be better than adding getters.

Example:

```ts
function isSessionUpcoming(
  schedule: SessionSchedule,
  nowUtcMs: number
): boolean {
  return schedule.findNextSession(nowUtcMs) !== null;
}
```

If `SessionSchedule` owns the “upcoming session” rule, an operation:

```ts
class ScheduleWithQuery {
  constructor(private readonly schedule: SessionSchedule) {}

  hasUpcoming(nowUtcMs: number): boolean {
    return this.schedule.findNextSession(nowUtcMs) !== null;
  }
}
```

can be useful **if this is a meaningful application API**, yet if `ScheduleWithQuery` merely wraps one call with no distinct role, it risks becoming a Middle Man itself. Consider **putting `hasUpcoming` directly on `SessionSchedule`** if the contract fits, or keeping a pure function if it is just a small query.

### Do not move all logic into the object at the end of the chain

If a feature needs to compare schedules, enrollment permissions, payment status, and tenant, it **does not belong solely to `SessionSchedule`**. Stuffing everything into schedule causes reverse **Feature Envy**, or Large Class. An application query/domain service with explicit inputs may fit better.

The deciding question is: **which object owns the rule**, not **which object is closest to the data on the chain**.

## 18. Testing: Protecting Contracts and Business Decisions

Before refactoring, write down what the system **must return**.

### 18.1. Behavior Matrix for the Session Card

| Enrollment | Viewer identity | Sessions | Expected outcome |
| --- | --- | --- | --- |
| CONFIRMED | Matching learner | One upcoming session | Returns right summary |
| CONFIRMED | Matching learner | No upcoming sessions | `null` |
| PENDING | Matching learner | Upcoming session exists | `null` per example |
| CANCELLED | Matching learner | Upcoming session exists | `null` |
| CONFIRMED | **Wrong learner** | Upcoming session exists | Error `ENROLLMENT_ACCESS_DENIED` |
| CONFIRMED | Matching learner | Mismatched Course ID | Error `COURSE_MISMATCH` |
| CONFIRMED | Matching learner | Two sessions at different times | Picks earliest time ≥ now |
| CONFIRMED | Matching learner | Two sessions at identical time | Picks first appearing session |
| CONFIRMED | Matching learner | Session starts exactly at now | Counts as upcoming |
| CONFIRMED | Matching learner | Session started before now | Not selected |

**Check ordering is also observable behavior.** In the illustrative implementation, viewer is checked first, then course ID, then status. Changing order can change which error surfaces. Verify API contracts and security requirements before deciding these errors may be exposed to clients.

### 18.2. Unit Tests for Session Lookup

```ts
// Pseudocode in Jest/Vitest style.
test("picks earliest upcoming session without mutating input", () => {
  const sessions: LiveSession[] = [
    {
      id: "S-20",
      startsAtUtcMs: 2_000,
      endsAtUtcMs: 2_500,
      roomLabel: "Room B"
    },
    {
      id: "S-10",
      startsAtUtcMs: 1_000,
      endsAtUtcMs: 1_500,
      roomLabel: "Room A"
    },
    {
      id: "S-5",
      startsAtUtcMs: 500,
      endsAtUtcMs: 900,
      roomLabel: "Past"
    }
  ];

  const schedule = new SessionSchedule(sessions);
  const result = schedule.findNextSession(1_000);

  expect(result?.id).toBe("S-10");
  expect(sessions[0].id).toBe("S-20");
});

test("returns null when no upcoming sessions remain", () => {
  const schedule = new SessionSchedule([
    {
      id: "S-1",
      startsAtUtcMs: 100,
      endsAtUtcMs: 200,
      roomLabel: "Room A"
    }
  ]);

  expect(schedule.findNextSession(201)).toBeNull();
});
```

The first test protects selecting the earliest session regardless of input order and checks input data is not re-sorted. For stronger non-mutation contracts, snapshot the whole input and compare after the call.

### 18.3. Testing the Use Case Instead of Four Getters

```ts
test("only confirmed enrollment of matching learner sees the card", () => {
  const schedule = new SessionSchedule([
    {
      id: "S-1",
      startsAtUtcMs: 1_200,
      endsAtUtcMs: 1_800,
      roomLabel: "Main room"
    }
  ]);
  const course = new CourseOffering("C-1", schedule);

  const confirmed: EnrollmentRecord = {
    id: "E-1",
    learnerId: "L-1",
    courseId: "C-1",
    status: "CONFIRMED"
  };

  expect(
    getUpcomingSessionForEnrollment(
      confirmed,
      course,
      "L-1",
      1_000
    )
  ).toEqual({
    sessionId: "S-1",
    startsAtUtcMs: 1_200,
    endsAtUtcMs: 1_800,
    roomLabel: "Main room"
  });

  expect(() =>
    getUpcomingSessionForEnrollment(
      confirmed,
      course,
      "L-2",
      1_000
    )
  ).toThrow("ENROLLMENT_ACCESS_DENIED");
});
```

### 18.4. Testing Projection Consistency

A benefit of returning **one snapshot** is that `sessionId`, `startsAtUtcMs`, `endsAtUtcMs`, and `roomLabel` describe **the same session**. With separate getters, callers could forget to pass the same `nowUtcMs` or schedules could change between reads.

Tests should protect:

- All fields belong to the **same session ID**.
- One calculation uses **one specified now value**.
- Schedule changes are reflected **per snapshot/version contract**.
- Output data does not accidentally include **sensitive information**.
- In real APIs, viewer identity and enrollment status are verified server-side.

Unit tests do not by themselves prove production authorization. If queries read from DB or cache, add integration tests against **real data sources, lifecycles, and tenancy**.

## 19. Structural Tests Do Not Replace Behavioral Tests

An anti-pattern during refactoring is writing tests like:

```ts
expect(enrollment.getNextSessionStart(now)).toBe(
  course.getNextSessionStart(now)
);
```

This only proves the wrapper returns the delegate's result—the very essence of **Middle Man**—without showing:

- Was the right upcoming session picked?
- Are unauthorized enrollments handled?
- Are fields consistent with one another?
- When schedule structure changes, do callers genuinely need fewer edits?

Good tests describe the **usage contract**, rather than mirroring the implementation. For a public adapter, contract tests verifying the wrapper still preserves schemas/errors/versions may also be needed even when it mostly forwards.

## 20. Impact of Versioning and External-Repository Clients

Do not immediately delete forwarding methods if they are **public APIs**:

```ts
enrollment.getNextSessionStart(nowUtcMs);
```

A library, plugin, or client outside the repository may still call them. Deleting the method will be a **breaking change** even if zero references show up inside the repo.

A safe rollout path:

1. Identify whether the method is **internal or public**; check contracts/versions.
2. Find static callers, adapters, external-repo consumers, and dynamic calls where relevant.
3. Add the new **use-case-meaningful** API with clear tests and schemas.
4. Migrate callers under your control to the new API.
5. If needed, keep the old method as a time-bounded **compatibility shim**.
6. Define deprecation/versioning and a removal milestone per process.
7. Remove the shim only when consumer evidence and contracts allow.

A forwarding method serving **backward compatibility** may look like a Middle Man structurally yet be **legitimate during an intentional transition**. What to watch is whether the shim has an **owner, end-of-life milestone, and tests**, or lingers forever with nobody knowing why.

## 21. When Repeating Multiple Getters Changes Performance and Consistency

Suppose `findNextSession(now)` scans `n` sessions in an array.

With four getters:

```ts
const id = enrollment.getNextSessionId(now);
const start = enrollment.getNextSessionStart(now);
const end = enrollment.getNextSessionEnd(now);
const room = enrollment.getNextSessionRoomLabel(now);
```

If each getter calls `findNextSession` itself, we perform **four `O(n)` scans**—still `O(n)` asymptotically yet with higher repeated cost. If results also require I/O, query counts can rise noticeably.

A single operation:

```ts
const summary = course.nextUpcomingSession(now);
```

searches only once in the example. Yet **reducing search counts does not automatically justify creating a new class**: you can use a pure function or store the result in a local variable at the caller if that scope is sensible.

### Allocation costs must also be measured properly

A new projection allocates an output object. That allocation can be **justified** because it hides internal data and returns a snapshot. If millions of projections are created on a hot path, measure memory/GC and weigh suitable alternatives. Do not return internal mutable references merely to avoid one object allocation when it violates ownership.

**The right balance is correctness + contract + maintainability + measured performance**, not minimizing method counts or object counts absolutely.

## 22. Metrics and Evidence to Gather

| Signal | May suggest | Exercise caution |
| --- | --- | --- |
| **Call chain depth** | Callers know multiple object layers | Fluent APIs/DTOs/schemas can be valid |
| **Callers using the same path** | Is internal structure exposed widely? | Check whether each caller shares the same intent |
| **Ratio of forwarding-only methods** | Candidate Middle Man | Valid adapters/facades also have high ratios |
| **Wrapper edits when delegate changes** | Change amplification across a layer | Public APIs may genuinely require contract updates |
| **Files co-edited when internals change** | Unwanted coupling | Formatting/migration commits add noise |
| **Tests depending on private structure** | High test coupling | Mapper/adapter tests may be intentional |
| **Number of exposed fields** | Is the projection overly broad? | Client contracts may require several fields |
| **Repeated calls / queries** | Cost from separate forwarding getters | Measure against real data and runtime |
| **Permission bugs / mismatched sessions** | Risk of logic scattered in callers | Investigate root cause rather than guessing |
| **Layers duplicating the same decision** | Responsibility may be scattered | Some checks must repeat across trust boundaries |

### Sample Profile for a Caller/Delegate Pair

```text
Access path:
  Enrollment -> CourseOffering -> SessionSchedule -> LiveSession

Real need:
  Return upcoming session card for an authorized learner.

Message Chain evidence:
  [caller count, call sites, structural changes that forced edits]

Middle Man signs after Hide Delegate:
  [getters only returning delegate, owner, and actual benefit]

Proposed boundary:
  Schedule owns lookup algorithm; CourseOffering provides
  meaningful projection; use case verifies enrollment and viewer.

Risks:
  [public API, authorization, stale data, timing errors,
   null contract, query cost, schema]

Tests:
  [behavior, boundary, contract, integration, consistency]

Unknowns:
  [external-repo callers, tenant, runtime rescheduling, versioning]
```

The goal of the profile is to **explain causes and trade-offs**. Do not set absolute thresholds like “more than three dots is wrong” or “over 50% forwarding methods means delete the class.”

## 23. Relationship to Other Code Smells

| Smell | Overlap with Message Chains / Middle Man | How to investigate |
| --- | --- | --- |
| **Feature Envy** | Caller reads another's fields deeply to decide itself | Does behavior belong to an object or an independent policy? |
| **Inappropriate Intimacy** | Two classes share too many internal details | Are state mutation rights and invariants scattered? |
| **Shotgun Surgery** | Changing schedule structure forces many callers/wrappers to edit | Can APIs stay stable by use case? |
| **Large Class** | Adding every forwarding getter onto one entity | Is the entity taking on too many responsibilities? |
| **Long Method** | Repeated navigation chains, null checks, and conversions | Would extracting intent or projection improve readability? |
| **Duplicate Code** | Multiple places follow one path and check the same conditions | Do they share a rule or only an access path? |
| **Data Class** | Public getters expose too much internal state | Is meaningful behavior or a narrower snapshot needed? |
| **Premature Generalization** | Adding facades, interfaces, registries just to hide a simple chain | Do real consumers and variants justify it? |
| **Temporary Field** | Wrapper keeps “current session” from the previous call | Should data be local/snapshot per use case? |
| **Global Data** | Caching/global “current course/session” to avoid passing context | Does it leak context across requests? |

Fixing one smell can **create another smell** if responsibilities and lifetimes are not clarified.

## 24. Common Mistakes

### 24.1. Adding a getter for every dot

Turning `a.getB().getC().getD()` into `a.getD()` without asking “does D belong to A's responsibility?” can create Middle Man. Prefer **use-case-driven operations**.

### 24.2. Deleting every forwarding method

A forwarding method may protect API versions, authorization, data translation, or hide a vendor SDK. Verify **contract role** before Remove Middle Man.

### 24.3. Moving all logic onto the object closest to the caller

`Enrollment` should not become a pricing, scheduling, attendance, reporting, and billing service just so controllers avoid navigating. That is the path to **Large Class**.

### 24.4. Putting everything into one shared facade

A `LearningPlatformFacade` with 200 methods may hide every chain yet obscure ownership and couple many teams to one oversized API. Split by **supported capability** when that boundary genuinely helps.

### 24.5. Returning internal objects to “avoid writing getters”

`getInternalSchedule(): SessionSchedule` can let callers mutate schedule state without permission. When reads are needed, determine how much data to publish and whether a **snapshot/projection** is required.

### 24.6. Hiding permission checks inside an ambiguous getter

`getRoomLabel()` cannot replace API authentication and authorization. For sensitive data, check at an **authoritative trust boundary**, preventing clients from bypassing guards via another path.

### 24.7. Creating a projection while ignoring historical data and timing

If `getNextSessionId(now)` and `getNextSessionStart(now)` were previously called at two distinct moments under a contract, combining them into one snapshot can be a **behavior change**. Confirm semantics and callers before combining.

### 24.8. Treating every nested DTO as a Message Chain to fix

API-layer mappers **are tasked with knowing schemas**. Do not add business methods onto every DTO solely to shorten contracted data-access paths.

## 25. Decision Workflow: Hide Delegate, Remove Middle Man, or Keep?

```mermaid
flowchart TD
    A["Spot getter chain or forwarding class"] --> B["Identify callers, desired result, and owner"]
    B --> C{"Is this an intentional public schema/DTO?"}
    C -- "Yes" --> D["May keep navigation; protect schema with tests"]
    C -- "No or unclear" --> E["Assess detail leaks and cascading edits"]
    E --> F{"Is there meaningful behavior/contract to hide?"}
    F -- "Yes" --> G["Hide Delegate / Move Method / use-case projection"]
    F -- "No" --> H{"Does forwarding class hold other value?"}
    H -- "Yes" --> I["Keep facade/adapter, check contracts"]
    H -- "No" --> J["Consider Remove Middle Man"]
    D --> K["Lock behavior and compatibility"]
    G --> K
    I --> K
    J --> K
    K --> L["Small refactor; test permissions, errors, snapshots, performance"]
```

### Practical Checklist

1. **Draw the exact access chain:** A → B → C → D; note who owns each step.
2. **Describe the use case in words:** “view upcoming session,” not “get field D.”
3. **Classify the data:** domain object, DTO, ORM model, adapter, public API, or fluent pipeline?
4. **Find all callers and usage paths:** APIs, jobs, UI, integrations, dynamic calls where relevant.
5. **Identify what change is propagating:** internal structure, public schema, or actual business rule?
6. **Check the forwarding method's role:** hiding structure, protecting a contract, or merely duplicating an API?
7. **Pick the smallest boundary:** local variable, intent-based operation, Move Method, projection, query service, or keep as-is.
8. **Build a behavior matrix:** nulls, errors, ordering, permissions, versions, stale data, side effects, and timing.
9. **Run tests and compare impact:** test outcomes, contracts, and integrations; do not merely test that wrapper calls delegate.
10. **Re-evaluate responsibilities:** are structure-leaking chains gone? Did new Middle Man / Feature Envy / Large Class appear?

**Never rewrite the entire domain model, public API, and persistence simultaneously just to trim getter chains.** Smaller steps backed by evidence and proper tests are far easier to review.

## 26. Practice Exercise: Instructor Contact Information

Suppose a course management system has these classes:

```ts
class InstructorProfile {
  constructor(
    public readonly displayName: string,
    public readonly email: string,
    public readonly phone: string
  ) {}
}

class Instructor {
  constructor(private readonly profile: InstructorProfile) {}

  getProfile(): InstructorProfile {
    return this.profile;
  }
}

class Course {
  constructor(private readonly instructor: Instructor) {}

  getInstructor(): Instructor {
    return this.instructor;
  }

  getInstructorName(): string {
    return this.instructor.getProfile().displayName;
  }

  getInstructorEmail(): string {
    return this.instructor.getProfile().email;
  }

  getInstructorPhone(): string {
    return this.instructor.getProfile().phone;
  }
}

class Enrollment {
  constructor(private readonly course: Course) {}

  getInstructorName(): string {
    return this.course.getInstructorName();
  }

  getInstructorEmail(): string {
    return this.course.getInstructorEmail();
  }

  getInstructorPhone(): string {
    return this.course.getInstructorPhone();
  }
}
```

The learner UI needs to **display the instructor's name**. Email and phone number may only be exposed under **contact and access policies** confirmed by the product; not every learner is allowed to see them by default.

### Questions

1. Sketch the initial Message Chain if a controller wants `displayName` from `Enrollment`.
2. Point out the **forwarding** methods in `Course` and `Enrollment`. Which methods could be considered Middle Man? Why is code alone insufficient to conclude?
3. If the UI only needs the name, is it sensible to also add `getInstructorEmail` and `getInstructorPhone` to Enrollment?
4. Distinguish **public data** from **sensitive/conditional data**; what should the query service check before exposing them?
5. Propose an `InstructorDisplaySummary` containing only the data genuinely needed for the use case.
6. If `Course` owns the relationship to the instructor, which meaningful operation could make sense on Course instead of multiple separate getters?
7. When `InstructorProfile` changes to data fetched from another service, which callers should change and which should preserve their contracts?
8. If `Enrollment.getInstructorName` is a public API for external-repo plugins, what must be done before deleting it?
9. Propose **tests** protecting display name, missing instructor, contact-view permissions, and JSON schema.
10. Give one situation to **keep the Message Chain** because the accessed object is a schema-stable DTO rather than a domain entity.
11. Give one case where applying **Remove Middle Man** re-exposes dangerous internals.
12. Write a conditional conclusion: which methods to keep, remove, or move, and what must be verified?

### Reference Hints

- The initial chain can be `enrollment.getCourse().getInstructor().getProfile().displayName`.
- Name/email/phone getters in `Enrollment` merely forward to `Course`; without a contract role, they are **Middle Man candidates**.
- `getInstructorEmail` and `getInstructorPhone` should not be added automatically because they risk **exposing data** beyond UI needs.
- An instructor-name projection can fit well. If a use case is permitted to expose contact details, use a **separate operation with clear permissions and intent**, not public getters for everything.
- If `Course` provides a contracted summary, it can hide `Instructor/Profile` structure; yet if `Course` merely copies the entire profile API, check for Middle Man.
- Removing a wrapper that is a public API requires **checking consumers, deprecation, and versioning**.
- A mapper translating JSON per a published schema may need nested field access; that is **not a smell by default**.
- Tests must protect **only permitted return data**, missing-instructor cases, and contract stability.
- Do not decide by dot count or total getters. **Needs, ownership, and boundary stability** decide.

## 27. Key Takeaways

**Message Chains** become a problem when callers must understand and depend on the internal structure of multiple objects, leading to cascading changes and scattered responsibilities.

**Hide Delegate** can reduce coupling by exposing **a meaningful behavior or projection at the right boundary**. Yet applied field by field, it can create **Middle Man**: a class full of forwarding-only methods that bloats APIs and blurs ownership.

Before adding or removing a forwarding method, ask:

1. **Does the caller truly need a behavior, or is it just looking for a field?**
2. **Who owns the data/logic and what needs to be hidden?**
3. **Does the new method carry a meaningful contract, enforce permissions, transform data, or reduce cascading changes?**
4. **If removing Middle Man, will callers couple directly to internal structure or break public APIs?**
5. **Are there tests and evidence of maintenance risk, data consistency, and performance?**

The destination is neither “zero dot chains” nor “zero forwarding methods.” The destination is **behavior placed on the right owner, APIs matching use-case intent, just-enough exposed data, and internal changes that affect fewer consumers**.
