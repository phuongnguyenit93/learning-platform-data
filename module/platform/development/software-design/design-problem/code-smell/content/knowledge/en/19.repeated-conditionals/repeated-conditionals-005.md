# Choosing Polymorphism When Behavior Varies Along a Meaningful Concept

## Lesson Objectives

In the **Repeated Conditionals** chapter, a common sign is multiple methods checking the same classification value—such as course type, transaction type, delivery method, or contract status—and branching to handle it. When a new type is added, developers may have to find and edit multiple `if/else` or `switch` statements in different locations. One missed site can return inconsistent results.

**Polymorphism** is one option for placing different implementations behind a shared contract, letting callers request behavior without knowing every variant's details. Yet **seeing a `switch` does not mean you must create an interface and multiple subclasses**. If rules are merely a small parameter table, a pure function with a discriminated union can be clearer, easier to test, and require fewer layers.

This lesson focuses on the question: **When does behavior vary along a meaningful business concept enough that polymorphism genuinely improves the design?** This is part of learning to spot code smells like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, combining **context, tests, metrics, and change evidence** to select the right refactoring rather than editing mechanically.

After this lesson, you can:

- Identify conditionals repeating along **the same axis of variation** across multiple execution paths.
- Distinguish **syntactic repetition**, **repeated business decisions**, and branches that coincidentally use the same enum.
- Determine whether a variation axis has **meaning, a shared contract, and independently changing responsibilities**.
- Compare **polymorphism/Strategy**, **exhaustive switches over discriminated unions**, **lookup tables**, and **pure functions**.
- Design polymorphism while preserving **shared invariants, return behavior, denial reasons, and version compatibility**.
- Test each variant, time boundaries, integration, and cases where one site is updated while another is missed.
- Avoid risks such as subclass explosion, overly broad interfaces, silent fallbacks, complex factories, and premature generalization.

## 1. What Do Repeated Conditionals Actually Signal?

Consider an online learning platform supporting three access models:

- **RECORDED:** learners watch recorded videos; access can expire.
- **LIVE:** learners join live classes within a scheduled time window.
- **MENTORED:** learners gain access once a mentor has approved.

To decide whether a learner can open course content, multiple parts of the code inspect `course.kind`:

```ts
if (course.kind === "RECORDED") {
  // Check expiration timestamp.
} else if (course.kind === "LIVE") {
  // Check live session time window.
} else if (course.kind === "MENTORED") {
  // Check mentor approval.
}
```

If the same classification is used in **the unlock API**, **the status display page**, **a notification job**, and **reporting**, adding a `COHORT` type can trigger scattered edits.

However, we must distinguish:

1. **Multiple branches in one function:** may simply be one clear selection point; not yet a problem.
2. **The same rule repeated across functions:** risks editing one place and forgetting another.
3. **Different features checking the same enum:** does not automatically prove they belong in a single hierarchy.
4. **Variants with distinct logic and lifecycles:** may be a case where polymorphism adds value.

**The goal is not deleting every conditional.** The goal is ensuring **each variant's rules are clearly owned** and reducing the need to enumerate the same types everywhere.

### Observable Signs

| Sign | Difficulty it may cause | What to verify |
| --- | --- | --- |
| Same enum `switch`ed in multiple modules | Adding a new type forces scattered edits | Do those branches share one business responsibility? |
| Each branch holds a distinctly different algorithm | One function knows too many details | Can it be delegated to a per-variant object/policy? |
| One site adds a new type, another misses it | Inconsistent results or errors | Are there cross-path contract tests? |
| Many `if`s only pick different constants | Code structure outweighs real logic | Would a named data table suffice? |
| Branches contain heavy side effects and dependencies | Hard to protect order, retries, and transactions | Should orchestration stay in the application service? |
| Variants have separate required fields | Many invalid optional fields | Could a discriminated union/value object help? |

An "axis of variation" is **a dimension along which behavior genuinely varies**, such as **course access mode**. Do not confuse it with a technical flag like `useNewAlgorithm` or `enableDebug` when the flag does not represent a stable business concept.

## 2. Repeated Conditionals Alone Do Not Prove Polymorphism Is Needed

Analyze two examples.

### Example A: A Simple Rate Table

```ts
function cancellationRate(kind: "STANDARD" | "FLEXIBLE"): number {
  if (kind === "STANDARD") return 0.10;
  return 0.05;
}
```

If two types differ only by **one number** while remaining steps are identical, creating two classes `StandardCancellationStrategy` and `FlexibleCancellationStrategy` can be **Premature Generalization**. A mapping table or simple function is usually easier to understand.

```ts
const CANCELLATION_RATE = {
  STANDARD: 0.10,
  FLEXIBLE: 0.05
} as const;

type CancellationKind = keyof typeof CANCELLATION_RATE;

function cancellationRate(kind: CancellationKind): number {
  return CANCELLATION_RATE[kind];
}
```

This structure clearly shows that **the difference lies in data**, not in algorithms.

### Example B: Structurally Different Behavior per Type

One course type opens by **expiration date**, another by **class time window**, and a third by **mentor approval**. The variants have:

- Distinct data, not just a different rate.
- Different access-granting conditions.
- Different denial reasons and edge cases.
- Ability to change independently under each type's contract.

This is a stronger candidate for **polymorphism or per-variant policies**. Still, before creating classes, verify where logic is actually used and historical change frequency.

### Brief Comparison

| Question | Favors function/data table | Favors polymorphism |
| --- | --- | --- |
| How do the types differ? | Mostly configuration values | Different algorithms, invariants, or decisions |
| Is there a stable shared contract? | One shared formula | One behavior callable uniformly across variants |
| How do individual variants evolve? | Rarely change, often together | Change independently with clear owners |
| Repeated branches for the same task? | Few or single site | Many sites, prone to omissions |
| Cost of classes/registry? | Can outweigh benefits | Offset by clear boundaries and testing |
| Real plugins/extensions? | No | Yes, or committed by contract |

**Evidence of change and responsibility matters more than `switch` count.**

## 3. Running Example: Three Course Access Modes

We build an illustrative model with these rules:

1. A learner must have a **confirmed enrollment** before accessing any course type.
2. **RECORDED:** allowed if current time is **strictly less than** `expiresAtUtcMs`.
3. **LIVE:** allowed when `startsAtUtcMs <= nowUtcMs < endsAtUtcMs`.
4. **MENTORED:** allowed when `mentorApproved` is `true`.
5. When denied, the system needs an **explicit coded reason** so API and UI interpret it consistently.

These are **hypothetical rules for learning design**, not universal policies. Timestamps are represented as **Unix timestamps in milliseconds**, assumed normalized and validated at the boundary. Real systems also need tenant/user authorization, authoritative enrollment state sources, entitlement versions, and other security checks.

### 3.1. Input Data Types

```ts
type CourseAccessSpec =
  | Readonly<{
      kind: "RECORDED";
      expiresAtUtcMs: number;
    }>
  | Readonly<{
      kind: "LIVE";
      startsAtUtcMs: number;
      endsAtUtcMs: number;
    }>
  | Readonly<{
      kind: "MENTORED";
      mentorApproved: boolean;
    }>;

type AccessContext = Readonly<{
  hasConfirmedEnrollment: boolean;
  nowUtcMs: number;
}>;
```

A discriminated union expresses that:

- `RECORDED` has an **access expiration**, needing no `mentorApproved` field.
- `LIVE` has a **time window**, having no `expiresAtUtcMs` field.
- `MENTORED` has an **approval decision**, needing no time fields from other types.

Compared to an object where every field is `?`, a union reduces nonsensical combinations **at type-check time**. However, when data arrives from JSON, **runtime validation** is still needed before treating it as `CourseAccessSpec`.

### 3.2. Initial Code: Two Functions Branching Separately

```ts
function canOpenCourse(
  spec: CourseAccessSpec,
  context: AccessContext
): boolean {
  if (!context.hasConfirmedEnrollment) {
    return false;
  }

  if (spec.kind === "RECORDED") {
    return context.nowUtcMs < spec.expiresAtUtcMs;
  }

  if (spec.kind === "LIVE") {
    return context.nowUtcMs >= spec.startsAtUtcMs
      && context.nowUtcMs < spec.endsAtUtcMs;
  }

  return spec.mentorApproved;
}

type AccessDenialReason =
  | "NOT_ENROLLED"
  | "EXPIRED"
  | "BEFORE_START"
  | "AFTER_END"
  | "MENTOR_APPROVAL_REQUIRED";

function reasonForBlockedAccess(
  spec: CourseAccessSpec,
  context: AccessContext
): AccessDenialReason | null {
  if (!context.hasConfirmedEnrollment) {
    return "NOT_ENROLLED";
  }

  if (spec.kind === "RECORDED"
      && context.nowUtcMs >= spec.expiresAtUtcMs) {
    return "EXPIRED";
  }

  if (spec.kind === "LIVE") {
    if (context.nowUtcMs < spec.startsAtUtcMs) {
      return "BEFORE_START";
    }
    if (context.nowUtcMs >= spec.endsAtUtcMs) {
      return "AFTER_END";
    }
  }

  // Missed the unapproved MENTORED case.
  return null;
}
```

Both functions look simple. Yet when a learner is in a `MENTORED` course and not yet approved:

- `canOpenCourse` returns `false`.
- `reasonForBlockedAccess` returns `null`—as if there were no denial reason.

This is an example of **out-of-sync change/maintenance** when the same decision is expressed in two places. The bug can prevent the UI from explaining why access is blocked or cause conflicting API results.

### 3.3. Meaningful Behavior Matrix

| Variant | Allow condition (after confirmed enrollment) | Denial reason |
| --- | --- | --- |
| RECORDED | `now < expiresAt` | `EXPIRED` |
| LIVE | `startsAt <= now < endsAt` | `BEFORE_START` or `AFTER_END` |
| MENTORED | `mentorApproved === true` | `MENTOR_APPROVAL_REQUIRED` |
| All types | `hasConfirmedEnrollment === true` | `NOT_ENROLLED` |

**The "All types" row is a shared invariant**, whereas each variant row is the part to implement per variant. When designing polymorphism, keep shared parts at a clear boundary instead of copying them into every subclass if policy drift is likely.

## 4. Identifying a Meaningful Axis for Polymorphism

Before writing an interface, ask:

1. **Is the classification concept real in the business domain?** `RECORDED`, `LIVE`, and `MENTORED` operate independently, not merely as technical flags.
2. **Is there a shared behavior every type can meaningfully fulfill?** For example, "evaluate access at a given timestamp".
3. **Are the shared input and output meaningful for all variants?** Do not force a policy without a schedule to accept a dummy `startsAt`.
4. **Do the algorithms change independently?** If LIVE's requirement changes, must MENTORED logic be edited?
5. **Do callers need to know the concrete type?** If the application service only wants allow/deny results, it should depend minimally on `kind`.
6. **Are multiple responsibilities mixed together?** Computing access, sending email, writing DB, and formatting UI do not necessarily belong on one interface.

A good polymorphism choice usually rests on **shared behavior, meaningful internal differences, and clear ownership boundaries**.

### Desired Dependency Diagram

```mermaid
flowchart TD
    API["API / Application service"] --> SEL["Select policy from CourseAccessSpec"]
    SEL --> CONTRACT["CourseAccessPolicy.evaluate(context)"]
    CONTRACT --> R["RecordedAccessPolicy"]
    CONTRACT --> L["LiveAccessPolicy"]
    CONTRACT --> M["MentoredAccessPolicy"]
    CONTRACT --> RESULT["AccessDecision: allowed + reason"]
    API --> AUTH["Verify current enrollment/permissions"]
```

Policies only **make decisions based on verified inputs**. The application layer remains responsible for querying, authentication, authorization, transactions, and required side effects.

## 5. First, Consolidate Outcomes into One Consistent Decision

Even before using classes, we can fix the problem with a **single function** returning both outcome and reason:

```ts
type AccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason: AccessDenialReason;
    }>;

function decideCourseAccess(
  spec: CourseAccessSpec,
  context: AccessContext
): AccessDecision {
  if (!context.hasConfirmedEnrollment) {
    return { allowed: false, reason: "NOT_ENROLLED" };
  }

  switch (spec.kind) {
    case "RECORDED":
      return context.nowUtcMs < spec.expiresAtUtcMs
        ? { allowed: true }
        : { allowed: false, reason: "EXPIRED" };

    case "LIVE":
      if (context.nowUtcMs < spec.startsAtUtcMs) {
        return { allowed: false, reason: "BEFORE_START" };
      }
      return context.nowUtcMs < spec.endsAtUtcMs
        ? { allowed: true }
        : { allowed: false, reason: "AFTER_END" };

    case "MENTORED":
      return spec.mentorApproved
        ? { allowed: true }
        : {
            allowed: false,
            reason: "MENTOR_APPROVAL_REQUIRED"
          };
  }
}
```

Now callers can rely on **one consistent decision**. This is a simple solution and often **good enough** when rules have few variants, change rarely, and need no separate extension modules.

**Important lesson:** Refactoring Repeated Conditionals **does not default to Replace Conditional with Polymorphism**. The first step is sometimes just **eliminating making the same decision in multiple places**.

### When to Still Consider Polymorphism?

If each type grows multiple algorithms, has different owning teams, or independent changes make `decideCourseAccess` grow long with branches handling extensive variant-specific data, splitting into per-policy implementations can pay off.

Use the clear `switch` version as a **baseline for comparison**: polymorphism must alleviate a concrete pain point, not merely change syntax.

## 6. Designing the Shared Contract Before Writing Subclasses

All variants must return the same meaning of access permission:

```ts
interface CourseAccessPolicy {
  evaluate(context: AccessContext): AccessDecision;
}
```

The contract here is intentionally small:

- Accepts **shared context**: enrollment status and evaluation timestamp.
- Returns a **decision**; does not call databases or APIs directly.
- Every implementation must be able to return a valid `AccessDecision`.
- No throwing `NOT_SUPPORTED` because "this kind lacks an evaluate method".
- All adhere to the shared rule: **unconfirmed enrollment is denied**.

An interface like this is much more suspect:

```ts
interface EverythingCourseStrategy {
  calculateFee(): number;
  issueCertificate(): void;
  sendReminderEmail(): Promise<void>;
  evaluateAccess(context: AccessContext): AccessDecision;
  exportAttendanceCsv(): string;
}
```

Not every course type has all of those behaviors; some methods would have to throw `UNSUPPORTED` or do meaningless work. That risks violating the **Interface Segregation Principle (ISP)** and polymorphic substitutability.

**A shared contract should state one capability meaningful to every variant.** Other responsibilities—pricing, notifications, certificate issuance, CSV export—belong to separate policies or the application layer.

## 7. Polymorphism Example with Access-Mode Policies

Below is an illustrative implementation. Each policy holds only its variant's data, with no transient state across calls.

### 7.1. RECORDED — Based on Access Expiration

```ts
class RecordedAccessPolicy implements CourseAccessPolicy {
  constructor(private readonly expiresAtUtcMs: number) {}

  evaluate(context: AccessContext): AccessDecision {
    if (!context.hasConfirmedEnrollment) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return context.nowUtcMs < this.expiresAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "EXPIRED" };
  }
}
```

### 7.2. LIVE — Based on a Time Window

```ts
class LiveAccessPolicy implements CourseAccessPolicy {
  constructor(
    private readonly startsAtUtcMs: number,
    private readonly endsAtUtcMs: number
  ) {}

  evaluate(context: AccessContext): AccessDecision {
    if (!context.hasConfirmedEnrollment) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    if (context.nowUtcMs < this.startsAtUtcMs) {
      return { allowed: false, reason: "BEFORE_START" };
    }

    return context.nowUtcMs < this.endsAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "AFTER_END" };
  }
}
```

### 7.3. MENTORED — Based on Approval

```ts
class MentoredAccessPolicy implements CourseAccessPolicy {
  constructor(private readonly mentorApproved: boolean) {}

  evaluate(context: AccessContext): AccessDecision {
    if (!context.hasConfirmedEnrollment) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return this.mentorApproved
      ? { allowed: true }
      : {
          allowed: false,
          reason: "MENTOR_APPROVAL_REQUIRED"
        };
  }
}
```

Each implementation only cares about **its own variant's rules**. If the business changes when LIVE opens without changing MENTORED permissions, the scope of code needing edits can stay smaller.

### 7.4. One Explicit Selection Point

We still need to know **which kind the spec is** to instantiate the policy:

```ts
function assertNever(value: never): never {
  throw new Error("UNSUPPORTED_COURSE_KIND");
}

function createCourseAccessPolicy(
  spec: CourseAccessSpec
): CourseAccessPolicy {
  switch (spec.kind) {
    case "RECORDED":
      return new RecordedAccessPolicy(spec.expiresAtUtcMs);

    case "LIVE":
      return new LiveAccessPolicy(
        spec.startsAtUtcMs,
        spec.endsAtUtcMs
      );

    case "MENTORED":
      return new MentoredAccessPolicy(spec.mentorApproved);

    default:
      return assertNever(spec);
  }
}
```

A `switch` at **the implementation-selection boundary** is not a failure of polymorphism. What matters is that consumers **do not repeat per-type logic** when executing the shared behavior.

`assertNever` helps the compiler flag missing variants when the union grows; yet a JSON payload containing an unknown `kind` still needs **runtime validation** rather than trusting static type assumptions.

### 7.5. Callers Work Through the Shared Contract

```ts
function evaluateCourseAccess(
  spec: CourseAccessSpec,
  context: AccessContext
): AccessDecision {
  const policy = createCourseAccessPolicy(spec);
  return policy.evaluate(context);
}

function canOpenFromDecision(
  decision: AccessDecision
): boolean {
  return decision.allowed;
}
```

The API can use `decision.allowed`, while UI or application services can use `decision.reason` when denied. **There is no need to rewrite RECORDED/LIVE/MENTORED conditionals at each site.**

However, if consumers call `evaluate`, do not let a client send `hasConfirmedEnrollment: true` and blindly trust it. An authoritative layer must fetch or verify the user's actual enrollment and permissions at the proper time.

## 8. Avoiding Copying Shared Invariants into Every Policy When Extending

In the example, all three policies contain:

```ts
if (!context.hasConfirmedEnrollment) {
  return { allowed: false, reason: "NOT_ENROLLED" };
}
```

This repetition can cause contract drift when adding a new type. Two approaches are commonly weighed:

**Option A — Precondition at the orchestration layer:** check enrollment once before invoking the per-type policy; the policy only evaluates **variant-specific access rules**.

**Option B — Use a small shared helper:** every policy calls the same side-effect-free predicate/guard, protected by tests.

Example splitting by Option A:

```ts
type VariantAccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason: Exclude<AccessDenialReason, "NOT_ENROLLED">;
    }>;

interface VariantAccessPolicy {
  evaluateAt(nowUtcMs: number): VariantAccessDecision;
}

function decideWithEnrollmentGuard(
  hasConfirmedEnrollment: boolean,
  nowUtcMs: number,
  policy: VariantAccessPolicy
): AccessDecision {
  if (!hasConfirmedEnrollment) {
    return { allowed: false, reason: "NOT_ENROLLED" };
  }
  return policy.evaluateAt(nowUtcMs);
}
```

This is **an alternative design**, not code you can mix verbatim with Section 6's `CourseAccessPolicy` interface without changing the implementing classes. Under this approach, RECORDED/LIVE/MENTORED implement `VariantAccessPolicy` and do not check `hasConfirmedEnrollment` themselves.

There is no single absolute answer. If a class may be used standalone outside orchestration, omitting the guard from the class can let new callers forget the check. If the guard is mandatory for all decisions and all callers go through one gateway, centralizing the guard reduces duplication. **Choose one consistent contract and test the exact site enforcing the invariant.**

## 9. Change Map: Polymorphism's Benefits Must Be Measurable

Suppose a new requirement arrives:

> "LIVE courses allow entering the classroom 10 minutes before start time; RECORDED and MENTORED keep current rules."

In a repeated-conditionals design, the change might require updating:

- `canOpenCourse`.
- The blocked-reason function.
- The access-check endpoint.
- UI button enable/disable logic.
- A reminder job, if the job decides access on its own.

In a design with **one shared decision**, the business change can focus on `LiveAccessPolicy.evaluate`, while consumers simply handle `AccessDecision`.

### Illustrative Matrix

| Component | Before: separate conditionals | After: shared decision contract |
| --- | --- | --- |
| API access gate | May `switch` independently | Calls policy |
| UI button state | May `switch` independently | Receives normalized decision/reason |
| Notification job | May `switch` independently | Uses result or its own notification rules |
| LIVE contract | Mixed across functions | Centralized in LIVE policy |
| Shared enrollment contract | Risks duplication | Enforced at a verified boundary |

**Warning on the notification job:** reminder copy or scheduling may have rules independent of access eligibility. Do not dump every `switch(course.kind)` into `AccessPolicy` if they solve **different responsibilities**.

A change becomes safer when **exactly the part needing modification** is isolated and unrelated parts stay untouched. That is what to measure—not the number of `if` lines deleted.

## 10. Choosing Between Polymorphism and Discriminated Unions

Both are valid in TypeScript and many modern languages.

| Criterion | Discriminated union + exhaustive switch | Interface/Strategy polymorphism |
| --- | --- | --- |
| Variant set | Usually helpful when **closed and known upfront** | Can fit when variants expand per module/team |
| Adding a new type | Compiler reminds which exhaustive switches need updates | Add implementation; still need registration/selection |
| Adding a new operation | Can write a new function handling the union | Must edit interface and every implementation if adding a method |
| Adding a new variant | Must edit every branching site | Can reduce caller edits if callers only invoke shared contract |
| Short logic | Less boilerplate, easy to read | Can create too many classes |
| Long, deeply divergent logic | Switch gets long or mixes responsibilities | Easy to localize each type's algorithm |
| Per-type data contract | Union expresses it very clearly | Classes can hold private data, still need validation |
| Out-of-repo plugins | Difficult if union must know every type | Registry/port may fit if requirement is confirmed |

This is the **extension-axis trade-off**:

- Expecting **many new operations** over a fixed set of types? Unions with specialized functions can fit very well.
- Expecting **many new types** while shared behaviors stay stable? Polymorphism can reduce changes in consumers.
- No evidence for either? Favor the **simplest, most readable option today**.

Do not treat "all conditionals must become polymorphism" as an immutable architectural law.

## 11. When a Data Table Beats Strategy

An important counter-example: types sharing the same formula yet differing in **parameters**.

```ts
type MemberTier = "STANDARD" | "PLUS" | "PREMIUM";

const DISCOUNT_BASIS_POINTS: Readonly<Record<MemberTier, number>> = {
  STANDARD: 0,
  PLUS: 500,
  PREMIUM: 1_000
};

function discountVnd(
  subtotalVnd: number,
  tier: MemberTier
): number {
  const rate = DISCOUNT_BASIS_POINTS[tier];
  return Math.round(subtotalVnd * rate / 10_000);
}
```

If the rule is genuinely "a discount rate per tier", a named table is very easy to inspect and test. Creating three classes just to return three constants increases maintenance points without protecting additional invariants.

**However**, when each type has:

- Fundamentally different formulas.
- Distinct data with different validation.
- Independent version histories and owners.
- Distinct side effects or coordination steps.

then consider corresponding policies. The last item calls for caution: **polymorphism does not mean every side effect must move into a strategy**; you can keep policies pure and let the application layer handle I/O.

## 12. Avoiding Hierarchy Explosion with Multiple Axes of Variation

Suppose access also depended on:

- Course mode: RECORDED, LIVE, MENTORED.
- Learner tier: STANDARD, PREMIUM.
- Region: VN, GLOBAL.
- Policy version: V1, V2.

Creating a subclass per combination yields a theoretical class count of:

\[
3 \times 2 \times 2 \times 2 = 24
\]

This is the **theoretical combination count**, not necessarily 24 valid product behaviors. Some axes may be independent, and some combinations unsupported.

Class names like `PremiumGlobalLiveAccessPolicyV2` signal it is time to review: are **four dimensions of responsibility** being mixed into one hierarchy?

### Splitting Responsibilities by Axis

- **CourseAccessPolicy:** computes unlock conditions per course mode.
- **Enrollment/Authorization:** verifies learner and tenant access rights to the course.
- **EntitlementPolicy:** determines benefits by tier or contract, if the business actually has them.
- **PolicyVersionSelector:** selects rules by effective date or version, if historical reproduction is needed.

These components can be **functions, records, or small services**, not necessarily a hierarchy each. The goal is avoiding multiplying orthogonal variants into an unmanageable number of classes.

**Composition is usually more helpful than multi-level inheritance** when axes genuinely vary independently. Yet if all conditions are simple, a single function with clear types may still be the better choice.

## 13. Substitutability Contract: Every Variant Must Truly Meet the Same Requirement

One risk of "polymorphism for its own sake" is designing an interface that forces some implementations to **throw unsupported errors**, return dummy values, or alter result semantics.

Suspect example:

```ts
interface CourseMode {
  getRecordingUrl(): string;
  getLiveRoomUrl(): string;
  getMentorApprovalId(): string;
}
```

`RECORDED` has no LIVE room; `LIVE` does not necessarily have a recording; `MENTORED` may have neither. If implementations return empty strings or throw `UNSUPPORTED`, callers cannot trust the interface contract.

A **meaningfully shared contract** like `evaluate(context): AccessDecision` is far easier to substitute. Still, verify:

- Same meaning of `allowed: true`.
- Same principle on enrollment requirement.
- Same unit and interpretation of `nowUtcMs`.
- No implementation returns `allowed: true` when required conditions are unconfirmed.
- Denial reasons remain compatible with API and UI.
- Invalid data errors are handled per the agreed contract.

This applies the spirit of the **Liskov Substitution Principle (LSP)**: a consumer using the shared interface does not have to know hidden tricks or special exceptions of individual classes.

### Do Not Abuse Default Base Behavior

If a parent class has `evaluate()` returning `{allowed: true}` by default and a subclass forgetting to override silently grants access, that is a dangerous design flaw. When a behavior **must be implemented**, use an interface/abstract method and tests to prevent ungrounded fallbacks.

Especially for **access authorization**, "allow unrecognized new types through" is dangerous. You can apply **fail-closed** defaults per security contracts, while still returning meaningful errors and not hiding misconfigurations.

## 14. Polymorphism Does Not Replace Validation, Versioning, or Security

The Strategy snippet above illustrates algorithm organization, **not a production authorization system**. Before using with real data, verify at least:

| Concern | Question | Action to consider |
| --- | --- | --- |
| **Input data** | Are timestamps finite, in the right unit, and consistent? | Runtime schema validation at boundaries |
| **LIVE window** | Does `startsAtUtcMs < endsAtUtcMs` always hold? | Enforce invariant when creating schedules |
| **Enrollment source** | Does `hasConfirmedEnrollment` come from a trusted server or client input? | Verify from an authoritative source |
| **Mentor approval** | Is the flag up to date and tied to the right learner/course? | Check ownership and current state |
| **Tenant context** | Do course and enrollment belong to the same tenant and principal? | Authorize at the right application/domain layer |
| **Evaluation time** | Which clock is used, captured when? | Pass explicit timestamps, avoid inconsistent `Date.now()` calls |
| **Policy version** | Should older orders use new rules? | Select policy version/snapshot when required |
| **Object reuse** | Does a policy hold per-request state or cache a stale snapshot? | Define lifecycle and refresh properly |

A policy can be an **immutable object holding a snapshot**. If a MENTORED course is approved after the policy is constructed, a long-lived cached `MentoredAccessPolicy(false)` instance will return stale results. Simply "using classes" does not keep state automatically up to date.

When data changes per request, construct the policy from the **current snapshot** or design a controlled state-lookup contract, avoiding unnecessary hidden I/O inside every `evaluate()`.

## 15. Testing Behavior: Start from the Contract Before Refactoring

Before migrating `if/else` to polymorphism, capture the **committed outcomes**. If legacy code has a bug (such as MENTORED missing a reason), distinguish:

1. **Characterization tests:** describe current behavior, including legacy quirks, to map impact.
2. **Business/contract tests:** describe the **correct** behavior per confirmed requirements.
3. **Refactoring:** restructure code while preserving behaviors not intended to change.
4. **Separate or explicitly documented bug fix:** fix wrong behavior and update expected tests.

Do not claim "behavior preserved" if the real goal is **adding a missing denial reason**. That is a helpful behavior change, yet it must be reviewed and tested transparently.

### 15.1. Boundary Case Table

Assume `nowUtcMs` and schedule timestamps are valid milliseconds.

| Kind | Status | Time/context | Expected outcome |
| --- | --- | --- | --- |
| RECORDED | Enrolled | `now = expiresAt - 1` | Allowed |
| RECORDED | Enrolled | `now = expiresAt` | Denied: `EXPIRED` |
| LIVE | Enrolled | `now = startsAt - 1` | Denied: `BEFORE_START` |
| LIVE | Enrolled | `now = startsAt` | Allowed |
| LIVE | Enrolled | `now = endsAt - 1` | Allowed |
| LIVE | Enrolled | `now = endsAt` | Denied: `AFTER_END` |
| MENTORED | Enrolled | `mentorApproved = false` | Denied: `MENTOR_APPROVAL_REQUIRED` |
| MENTORED | Enrolled | `mentorApproved = true` | Allowed |
| All types | **Not** enrolled | Even when variant condition holds | Denied: `NOT_ENROLLED` |

This suite protects **inclusive and exclusive bounds** of time conditions. It also clarifies precedence between the enrollment precondition and variant rules.

### 15.2. Tests Running Through the Shared Interface

```ts
// Jest/Vitest-style pseudocode; assumes types are declared.
type AccessCase = {
  spec: CourseAccessSpec;
  context: AccessContext;
  expected: AccessDecision;
};

const cases: AccessCase[] = [
  {
    spec: { kind: "RECORDED", expiresAtUtcMs: 2_000 },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 1_999
    },
    expected: { allowed: true }
  },
  {
    spec: { kind: "RECORDED", expiresAtUtcMs: 2_000 },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 2_000
    },
    expected: { allowed: false, reason: "EXPIRED" }
  },
  {
    spec: {
      kind: "LIVE",
      startsAtUtcMs: 1_000,
      endsAtUtcMs: 2_000
    },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 1_000
    },
    expected: { allowed: true }
  },
  {
    spec: { kind: "MENTORED", mentorApproved: false },
    context: {
      hasConfirmedEnrollment: true,
      nowUtcMs: 1_500
    },
    expected: {
      allowed: false,
      reason: "MENTOR_APPROVAL_REQUIRED"
    }
  },
  {
    spec: { kind: "MENTORED", mentorApproved: true },
    context: {
      hasConfirmedEnrollment: false,
      nowUtcMs: 1_500
    },
    expected: { allowed: false, reason: "NOT_ENROLLED" }
  }
];

for (const item of cases) {
  expect(
    evaluateCourseAccess(item.spec, item.context)
  ).toEqual(item.expected);
}
```

The cases above are partial; add LIVE before/after session times, all preconditions, and input errors if part of the contract.

### 15.3. Testing Substitutability

If `CourseAccessPolicy` is a core contract, run **the same shared test group** against every implementation:

- Unenrolled is always denied.
- Result always matches one of the two valid structures.
- `allowed: false` always includes a reason.
- A fixed timestamp and fixed state yield deterministic results.
- Policy does not mutate the passed-in context state.

Then test **variant-specific invariants** per type. Do not test only `new RecordedAccessPolicy` and forget the other implementations.

### 15.4. Integration Testing

In a real system, moving logic into policies does not by itself protect:

- **API access gate** actually uses `allowed` before returning URLs/resources.
- Clients cannot self-declare access using unverified data.
- Error codes and reasons stay compatible with UI/SDKs.
- Mentor approval and enrollment status are queried for the right principal.
- When caches exist, new data reflects according to contract.
- Adding a course type does not break serializers, routing, DB mappings, or related jobs.

**Unit tests prove the algorithm; integration/contract tests prove the places using the algorithm stay right.**

## 16. Counter-Examples: When Polymorphism Makes Things Worse

### 16.1. Each Class Only Returns a Number

A `FeePolicy` with 10 classes, each just doing `return 1000` or `return 2000`, can be premature generalization if there is no distinct logic. Use a named data table first.

### 16.2. One Class Still Knows Every Type

```ts
class UniversalAccessPolicy implements CourseAccessPolicy {
  evaluate(context: AccessContext): AccessDecision {
    // Still switches over every kind kept in a global variable.
    // ...
    return { allowed: false, reason: "NOT_ENROLLED" };
  }
}
```

If "polymorphism" merely wraps one big `switch` inside a new class, responsibilities may not be reduced. Verify why the abstraction improves ownership and testing.

### 16.3. Overly Complex Factories or Registries

Using service loaders, reflection, JSON DSLs, and plugin managers to choose among three internal classes can increase failure modes. One centralized `switch` in a factory is usually enough unless **out-of-process/out-of-repo extensions are a real requirement**.

### 16.4. Subclassing Just to Flip a Boolean

`LiveWithReminderAccessPolicy` and `LiveWithoutReminderAccessPolicy` may mix **reminders** with **access permissions**. If two axes are independent, separate policies or explicit parameters as needed rather than multiplying the hierarchy.

### 16.5. Moving All I/O into Policies

A policy calling the DB, gateways, emitting events, and building UI responses can increase coupling and complicate transactions. Distinguish **business decision-making** from **side-effect orchestration**.

### 16.6. "Allow by Default" on Unknown Types

When a new type is added and registering its strategy is forgotten, an `allowed: true` fallback can become an access-control hole. Choose error behavior per contract; never silently treat a new type as an old one.

### 16.7. Keeping the Type Code and Adding Methods That Only Relocate the `switch`

If callers still repeatedly inspect `policy.kind` and decide business rules externally, the polymorphic layer has not isolated behavior. **Examine where decisions are made**, not just how many new interfaces exist.

## 17. Connecting Polymorphism with Other Code Smells

| Related smell | Accompanying sign | How to evaluate |
| --- | --- | --- |
| **Duplicate Code** | Multiple sites copy the same type-based conditional logic | Same meaning and must change together? |
| **Shotgun Surgery** | Adding a new type forces editing controller, service, job, UI | Can decisions be centralized or put behind a shared strategy? |
| **Long Method** | One method holds long branches, one algorithm per branch | Extract a clearly named behavior before choosing Strategy |
| **Large Class** | One class handles every type with fields used only in a few branches | Can state and behavior be split per variant? |
| **Feature Envy** | A type's logic deeply reads fields of another object | Which object, policy, or domain service owns the rule? |
| **Data Clumps / Long Parameter List** | Each variant needs a different parameter group | Use variant-specific input types, avoiding piles of optional fields |
| **Premature Generalization** | Building a complex hierarchy for a constant table | Need evidence of real extensibility and actual cost |
| **Comments Masking Problems** | Comments explain multi-branch order while tests are missing | Document contract/decision table and boundary tests |

**Polymorphism is a responsibility-organizing tool**, not a cure-all for every smell. Sometimes a pure function with a case table and solid tests delivers better maintainability than an entire hierarchy.

## 18. Decision Workflow Before Refactoring

```mermaid
flowchart TD
    A["Detect conditionals on the same type across places"] --> B["Map types, usage sites, and behaviors"]
    B --> C["Verify same business axis and contract"]
    C --> D{"Do branches differ mainly in data?"}
    D -- "Yes" --> E["Consider data table / pure function"]
    D -- "No" --> F{"Separate behaviors change independently with shared contract?"}
    F -- "Yes" --> G["Consider Strategy / polymorphism"]
    F -- "Unclear" --> H["Keep clear switch; gather callers, history, tests"]
    E --> I["Lock behavior and boundary tests"]
    G --> I
    H --> I
    I --> J["Refactor small, preserve API and side effects"]
    J --> K["Re-measure change scope and coupling"]
```

Practical steps:

1. **Pinpoint the specific repeated conditional.** For example, three sites checking `course.kind` for the same access decision.
2. **List usage sites and outputs.** Distinguish API access gating, UI display, and notification jobs—do not lump all into one responsibility.
3. **Write a per-variant behavior matrix.** Include variant data, shared invariants, error reasons, and boundary points.
4. **Verify a meaningful axis of variation.** Course mode is business domain; `enableNewAlgorithm` may just be a rollout flag.
5. **Inspect change history and callers.** Have there been missed-branch bugs or variant additions? Or is it just one short expression?
6. **Choose the simplest option meeting the need.** Data table, exhaustive function, pure policy, or Strategy.
7. **Define the shared contract.** Inputs/outputs and errors must make sense for every variant; avoid unsupported methods.
8. **Preserve side-effect boundaries.** Policies should not charge payments, emit events, or hit the DB unless the contract truly requires it.
9. **Test each variant and cross-path contracts.** Especially edge cases, unrecognized types, external data, and historical versions.
10. **Evaluate after changing.** Does adding a new type touch fewer places? Do readers clearly see where rules are owned? Did class/config counts grow excessively?

### Pull Request Notes Template

```text
Variation axis: CourseAccessSpec.kind
Supported variants: RECORDED, LIVE, MENTORED
Repeated conditionals at: canOpenCourse, reasonForBlockedAccess, ...
Shared contract: evaluate -> allowed / denial reason
Variant-specific logic: expiration, time window, mentor approval
Shared invariant: learner has confirmed enrollment
Options considered:
  - one exhaustive switch function
  - three per-variant policies
Selection evidence: callers, change history, owning teams, tests
Kept out of policy: DB, authoritative auth checks, UI formatting
Risks: API reasons, JSON input, cached state, policy versions
Tests: variant matrix, time boundaries, integration, unknown types
Unverified: ...
```

## 19. Practice Exercise: Should Payment Processing Use Strategy?

An online learning platform supports three payment methods:

- `CARD`: processed via card gateway, receiving asynchronous results.
- `BANK_TRANSFER`: generates transfer instructions and awaits reconciliation.
- `WALLET`: processed via e-wallet, with its own API.

Across multiple modules appear:

```ts
type PaymentMethod = "CARD" | "BANK_TRANSFER" | "WALLET";

function paymentInstruction(method: PaymentMethod): string {
  switch (method) {
    case "CARD":
      return "Enter card details";
    case "BANK_TRANSFER":
      return "Use the transfer reference";
    case "WALLET":
      return "Confirm in wallet app";
  }
}

function paymentNeedsPolling(method: PaymentMethod): boolean {
  return method === "BANK_TRANSFER";
}

function paymentFeeVnd(method: PaymentMethod): number {
  if (method === "CARD") return 2_000;
  if (method === "BANK_TRANSFER") return 0;
  return 1_000;
}
```

Assume **the three functions are only simple descriptions**, while real payment processing has retries, callbacks, and vendor differences. A new request asks to add `PAY_LATER`, though the full contract is not ready yet.

### Questions

1. Which conditionals genuinely **repeat along the same `PaymentMethod`**? Which results are simple data?
2. Should `paymentFeeVnd` immediately become three classes or use a **lookup table**? Explain.
3. `paymentInstruction` holds English strings. Is that **payment domain behavior** or presentation/localization? Should it go into `PaymentStrategy`?
4. Do `CARD`, `BANK_TRANSFER`, and `WALLET` processing mechanisms differ enough in **workflow, I/O, retries, and error contracts** to consider Strategy/adapters?
5. If designing `PaymentProcessor`, what is the minimal shared method, and how do you avoid forcing `BANK_TRANSFER` to support an unsuitable callback API?
6. For `PAY_LATER` lacking rules, should you immediately create a class returning dummy results? Why or why not?
7. Build a test matrix for **payment success, failure, timeout, idempotency**, and corresponding callbacks/reconciliation.
8. Identify logic best placed in an **application service** rather than inside each payment strategy.
9. State the risk when a factory encounters an unknown method and defaults to `CARD`.
10. Write a decision: where to keep switch, where to use a table, and where to use polymorphism—along with **missing evidence**.

### Reference Hints

- `paymentFeeVnd` currently returns one fixed number per type: **a named data table** is usually simpler than a hierarchy. If fees depend on contracts, effective dates, or versions, a clearer policy model is needed.
- `paymentInstruction` is display copy, likely belonging to **presentation/localization**; do not force payment processors to own UI translations.
- Handling different vendors may require **ports/adapters or Strategy** when a shared contract is confirmed and I/O impacts differ. Do not force variants to implement meaningless operations.
- `PAY_LATER` is currently an underspecified requirement; do not "let it pass" or create a fake implementation just to silence compiler errors.
- Method-selection APIs should **fail explicitly on unsupported types**, with runtime validation, never switching to another method that alters customer intent.
- Application services can own orchestration, transaction persistence, idempotency protection, and emitting events after verified results.
- Tests for each adapter must reflect **real vendor success and failure paths**, not merely calling `processor.process()` and comparing an integer.
- A sensible conclusion can combine **clear switches, data tables, and polymorphism at boundaries where behavior truly differs**, rather than forcing one technique across the entire module.

## 20. Key Takeaways

**Repeated Conditionals becomes a maintenance problem when the same classification concept forces multiple places to understand and repeat business decisions, raising the risk of missing a place when adding a new type or updating one.**

Polymorphism fits better when:

- There is **a meaningful axis of variation**, not just a technical flag.
- Each variant has **substantial distinct behavior** and can change independently.
- There is a **shared contract genuinely applicable** to every variant.
- Multiple consumers only need to request the behavior without knowing per-type details.
- Benefits of reducing scattering and missed-case risks **outweigh the cost of interfaces, factories, and tests**.

Conversely, when only a few values differ or the type set is small and stable, **data tables, pure functions, or exhaustive switches** may be better choices. Do not turn a simple structure into a hierarchy just to achieve "zero `if`s left".

**Decision question:** "Do we need to vary behavior along a clearly owned business concept, or are we only changing how conditionals are written without reducing maintenance burden?"
