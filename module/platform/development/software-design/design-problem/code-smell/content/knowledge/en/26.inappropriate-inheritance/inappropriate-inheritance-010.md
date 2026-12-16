# Avoiding Removing Inheritance Merely Because a Subclass Does Not Use Every Method

## Lesson Objectives

In the **Inappropriate Inheritance** chapter, a sign worth investigating is a subclass inheriting a set of behaviors yet **unable or unsuited to perform part of the parent class's contract**. For instance, a live-only course class inherits `downloadRecording()` despite having no recordings, and must throw `NOT_SUPPORTED` when called. If callers were promised every `Course` can download recordings, the design may violate substitution.

Yet the converse **is not true**: a subclass **not calling**, **not overriding**, or **rarely using** an inherited method **does not automatically prove inheritance is wrong**. A subclass can inherit completely valid behavior used by other clients. Deleting an inheritance relationship solely because you notice "methods unused inside the subclass" can create duplicate code, break contracts, add forwarding layers, or trigger **Shotgun Surgery**.

This lesson focuses precisely on **"Avoiding Removing Inheritance Merely Because a Subclass Does Not Use Every Method,"** within the context of learning code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery. We will inspect **type meaning, substitutability, pre/postconditions, real callers, tests, and change history** before choosing a refactoring. The target is evidence-based decisions, not percentages of methods called by the subclass.

After this lesson, you can:

- Distinguish **inherited methods not called by the subclass**, **unoverridden methods**, **methods with no callers**, and **methods unable to meet the contract**.
- Explain the **Liskov Substitution Principle (LSP)** through caller behavior rather than `extends` syntax alone.
- Determine when a base class holds valid responsibilities even when subclasses do not customize its default behavior.
- Spot more serious signals: `throw NOT_SUPPORTED`, tighter preconditions, weaker postconditions, broken invariants, or altered side effects.
- Choose among **keeping inheritance**, **splitting capability interfaces**, **Push Down Method**, **Replace Inheritance with Delegation/Composition**, or **redesigning the taxonomy**.
- Write **contract tests** across every subtype alongside dedicated tests for optional capabilities, including error paths, boundary conditions, and compatibility.
- Formulate design decisions backed by **evidence, migration costs, and unverified limits**.

## 1. Common Misconception: "If It Does Not Call the Parent Method, Inheritance Is Redundant"

Consider a parent class offering two behaviors:

```ts
abstract class LearningResource {
  constructor(readonly title: string) {}

  displayTitle(): string {
    return this.title.trim();
  }

  abstract canOpenAt(nowUtcMs: number): boolean;
}

class RecordedLesson extends LearningResource {
  constructor(
    title: string,
    private readonly expiresAtUtcMs: number
  ) {
    super(title);
  }

  canOpenAt(nowUtcMs: number): boolean {
    return nowUtcMs < this.expiresAtUtcMs;
  }
}
```

Inside `RecordedLesson`'s source code, there is neither a `this.displayTitle()` call nor `override displayTitle()`. Should we remove `extends LearningResource`?

**We cannot conclude that.** A valid caller still runs:

```ts
function renderLearningResource(resource: LearningResource) {
  return {
    title: resource.displayTitle(),
    available: resource.canOpenAt(1_800_000_000_000)
  };
}
```

`RecordedLesson` fulfills both behaviors in the contract: `displayTitle()` is inherited, and `canOpenAt()` is implemented specifically. Whether **the subclass itself calls** an inherited method **is unrelated** to whether that method is useful to clients.

### Distinguishing Four Very Different Statements

| Observation | Exact Meaning | Enough to Conclude Wrong Inheritance? |
| --- | --- | --- |
| Subclass does not call `displayTitle()` | Subclass implementation does not invoke it directly | **No** |
| Subclass does not override `displayTitle()` | It reuses the inherited implementation | **No**; this is often the goal of inheritance |
| No callers found in repository | Method may be unused within searched scope | **Not yet**; check public APIs, reflection, plugins, out-of-repo callers |
| Subclass throws `NOT_SUPPORTED` when clients call a method base promises | It fails to support a capability the parent type advertises | **Strong signal** to check LSP and contracts |

**A subtype has no obligation to call all superclass methods itself.** Its real obligation is **fulfilling what clients are entitled to expect when working through the parent type**.

## 2. Inheritance Has Two Sides to Evaluate Separately

An inheritance relationship can serve:

1. **Implementation reuse**: the subclass reuses parent data, algorithms, checks, or template methods.
2. **Type-contract substitution**: a subclass value can be passed where the parent is expected and callers still get promised semantics.

These two goals are related yet not identical.

If used solely to reuse a tiny helper while the subtype lacks the base concept's meaning, composition or pure functions may be clearer. Conversely, if the real domain has **a shared business concept** with a stable contract, keeping inheritance can be sound **even if subclasses rarely modify default methods**.

### First Questions That Matter

- **Is the subclass genuinely a variant of the parent concept?**
- **Do all operations advertised by the parent type make sense for the subclass?**
- **Do default implementations uphold promised invariants?**
- **How are callers using the subclass via the parent type?**
- **Do differences justify overrides or splitting capabilities?**

Evaluate **behavioral contracts** before looking at code-reuse percentages.

## 3. LSP Seen From the Caller's Side

The **Liskov Substitution Principle** can be stated pragmatically:

> If a caller works properly receiving objects under the parent class's contract, substituting a subclass object must keep working properly without forcing callers to know subclass-specific exceptions.

This does not demand all subtypes return **identical outputs**; they may differ in behaviors the contract declares as variation points. For instance, course kinds have different access schedules. Yet **shared** commitments must stay protected.

### LSP Check Questions

| Contract Component | Course Example | Violation Signal |
| --- | --- | --- |
| **Preconditions** | `decideAccess(context)` accepts valid timestamp and trusted enrollment flag | One subtype suddenly demands a hidden parameter or state base never required |
| **Postconditions** | Always returns a valid `AccessDecision` | Subtype returns `null` or error codes outside the contract |
| **Invariants** | Course ID is stable; summary holds valid data | Subtype mutates ID after initialization |
| **Errors/exceptions** | Meaningful domain errors are specified | Subtype throws `NOT_SUPPORTED` for an operation base promised works |
| **Side effects** | `getSummary()` is a pure read | Subtype silently writes DB or charges money |
| **Ordering/timing** | Time boundary rules are fixed | Subtype interprets seconds instead of milliseconds |
| **Access rules** | All kinds respect confirmed enrollment | One subtype bypasses the shared guard |
| **Substitutability** | Callers invoke API without `instanceof` | Callers branch on every subtype before each call |

Never invent classes just to look neat on a diagram. **Substitutable behavior** is the meaningful evidence for a type relationship.

## 4. Three Diagnostic Axes: Unused, Unsupported, or Misowned?

Three situations are easily confused:

### Case A — Method Validly Inherited Though Uncalled by Subclass

`RecordedLesson` does not call `displayTitle()`, yet catalogs, APIs, and UIs use it. Nothing is wrong merely from the lack of internal calls.

### Case B — A Subtype Actually **Lacks the Capability** Promised by Parent

For example, base `DownloadableCourse` advertises recording downloads, yet a live workshop lacking recordings must throw on every call. That signals a need to **redesign taxonomy/capabilities**, not delete inheritance just because a method looks "rarely used."

### Case C — Method Inherited Yet Belonging Outside the Base's Responsibility

A `CourseOffering` has `sendMarketingEmail()` solely because the first class needed marketing, and dozens of unrelated subtypes inherit it. Even if the method **works**, it reflects **misplaced responsibility** and warrants Move Method or extracting a service.

Decision table:

| Observation | What to Check | Potentially Reasonable Action |
| --- | --- | --- |
| Subclass code does not call parent method | Do consumers use it via base? Does it belong to shared meaning? | **Keep inheritance** |
| Default parent method suffices | Same contract, invariants, and outputs? | Keep shared implementation without overriding |
| Subclass always throws `UNSUPPORTED` | Did base promise that capability for all subtypes? | Split capability / fix hierarchy |
| Method belongs to another subsystem | Ownership and reason to change? | Move Method / Extract Service |
| Subclass only wants a small helper | Is there a real "is-a" and contract? | Composition / pure functions |
| Public method has no internal callers | Do plugins or out-of-repo APIs call dynamically? | Remove only after compatibility checks |
| Two subtypes edit the same code | Does shared behavior have a stable contract? | Keep shared implementation if genuinely common |

## 5. Running Example: Course Delivery Formats

An online learning platform has these course formats:

- **RECORDED**: pre-recorded content; access expires at a timestamp.
- **LIVE**: attended within a time window from start to end.
- **MENTORED**: requires mentor approval before granting access.

What is **shared**:

1. All kinds have an ID, title, and delivery kind.
2. All kinds provide a consistent **public summary**.
3. All kinds return **an access decision** using one shared result type.
4. Learners without confirmed enrollment **cannot access**.
5. Timestamps in the example use **UTC milliseconds**, with validated inputs.
6. Permission decisions must rely on **trusted server-side data**; the code below does not replace production authorization.

What **differs** are timing and approval rules. This is an academic illustration, not a real product policy.

### 5.1. Data Type Contracts

```ts
type DeliveryKind = "RECORDED" | "LIVE" | "MENTORED";

type CourseInfo = Readonly<{
  id: string;
  title: string;
  kind: DeliveryKind;
}>;

type AccessContext = Readonly<{
  enrollmentConfirmed: boolean;
  nowUtcMs: number;
}>;

type AccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason:
        | "NOT_ENROLLED"
        | "EXPIRED"
        | "NOT_STARTED"
        | "ENDED"
        | "MENTOR_APPROVAL_REQUIRED";
    }>;
```

For this lesson, `CourseInfo` is public metadata, and `AccessDecision` enforces **a reason whenever access is denied**. If data comes from JSON or a DB, validate at runtime: TypeScript does not automatically guarantee runtime values match unions.

### 5.2. Parent Class With Clear Responsibilities

```ts
abstract class CourseOffering {
  protected constructor(private readonly info: CourseInfo) {}

  // Shared behavior: every course can be summarized.
  getSummary(): CourseInfo {
    return { ...this.info };
  }

  // Legitimate variation point: access rules differ.
  abstract decideAccess(
    context: AccessContext
  ): AccessDecision;
}
```

`getSummary()` is implemented once. Subclasses **never call** and **never override** this method; clients still call it through `CourseOffering`. This is precisely when **not to remove inheritance just because subclasses do not use every method**.

### 5.3. RECORDED Course

```ts
class RecordedCourse extends CourseOffering {
  constructor(
    info: CourseInfo,
    private readonly expiresAtUtcMs: number
  ) {
    super(info);
  }

  decideAccess(
    context: AccessContext
  ): AccessDecision {
    if (!context.enrollmentConfirmed) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }

    return context.nowUtcMs < this.expiresAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "EXPIRED" };
  }
}
```

### 5.4. LIVE Course

```ts
class LiveCourse extends CourseOffering {
  constructor(
    info: CourseInfo,
    private readonly startsAtUtcMs: number,
    private readonly endsAtUtcMs: number
  ) {
    super(info);
  }

  decideAccess(
    context: AccessContext
  ): AccessDecision {
    if (!context.enrollmentConfirmed) {
      return { allowed: false, reason: "NOT_ENROLLED" };
    }
    if (context.nowUtcMs < this.startsAtUtcMs) {
      return { allowed: false, reason: "NOT_STARTED" };
    }

    return context.nowUtcMs < this.endsAtUtcMs
      ? { allowed: true }
      : { allowed: false, reason: "ENDED" };
  }
}
```

### 5.5. MENTORED Course

```ts
class MentoredCourse extends CourseOffering {
  constructor(
    info: CourseInfo,
    private readonly mentorApproved: boolean
  ) {
    super(info);
  }

  decideAccess(
    context: AccessContext
  ): AccessDecision {
    if (!context.enrollmentConfirmed) {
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

**None of the subclasses call `getSummary()`**, yet **all honor the contract**. The parent supplies genuine shared behavior; each subclass supplies a meaningful variation.

Note: example code assumes `info.kind` matches the subclass, timestamps are valid, and `mentorApproved` is a verified snapshot. In real usage, constructors/factories or runtime validation must enforce these conditions. Never turn structural refactoring into unapproved access-policy changes.

## 6. Clients Prove the Value of Inherited Methods

A function processing a list of courses **needs no branching by concrete class**:

```ts
function buildCatalogCard(
  course: CourseOffering,
  context: AccessContext
) {
  const summary = course.getSummary();
  const access = course.decideAccess(context);

  return {
    courseId: summary.id,
    title: summary.title,
    deliveryKind: summary.kind,
    accessible: access.allowed
  };
}
```

`getSummary()` is invoked by **clients of the parent type**. Subclasses never mention it in their source code, yet inherited behavior enables clean reuse.

### Invoking With All Subtypes

```ts
const context: AccessContext = {
  enrollmentConfirmed: true,
  nowUtcMs: 1_800_000_000_000
};

const courses: CourseOffering[] = [
  new RecordedCourse(
    { id: "C-REC", title: "Algorithms", kind: "RECORDED" },
    context.nowUtcMs + 86_400_000
  ),
  new LiveCourse(
    { id: "C-LIVE", title: "System Design", kind: "LIVE" },
    context.nowUtcMs - 60_000,
    context.nowUtcMs + 60_000
  ),
  new MentoredCourse(
    { id: "C-MENTOR", title: "Mentoring", kind: "MENTORED" },
    true
  )
];

const cards = courses.map(
  course => buildCatalogCard(course, context)
);
```

**There is no `if (course instanceof RecordedCourse)` to call `getSummary()`.** That proves subtypes are consumed through a shared contract.

Removing `extends CourseOffering` simply because one method "isn't called by subclasses" could force you to:

- Duplicate `getSummary()` across every class.
- Redefine interfaces and build adapters for every kind.
- Update factories/lists/consumers taking `CourseOffering`.
- Rewrite contract tests and potentially break public APIs.

Those changes are justified only by **another contract issue**, not because a tool flags a method uncalled inside the subclass.

## 7. One Remaining Concern: Duplicated Shared Logic

Across all three `decideAccess()` methods, we repeat:

```ts
if (!context.enrollmentConfirmed) {
  return { allowed: false, reason: "NOT_ENROLLED" };
}
```

Consider:

- Keeping the duplication if variants stay few and the guard is obvious, with tests ensuring consistency.
- Extracting a pure helper for the shared guard.
- Placing the guard at **one enforced boundary** before dispatching to kind-specific policies.
- Using Template Method if there is a truly stable shared algorithm without complicating subclasses.

**Do not rush all rules into a parent class over a tiny snippet.** If you delete the guard from implementations while one caller still invokes `decideAccess()` directly, unauthorized access could slip through.

For permission decisions, clarify **where enforcement is mandatory**. You can keep the guard inside a final base method where the language supports it, or expose a public API not freely overridable. TypeScript lacks true runtime-enforced `final` methods; type invariants and tests remain essential.

## 8. A Real Violation: Parent Promises What a Subclass Cannot Do

Now modify the example. Suppose the parent declares:

```ts
abstract class DownloadableCourse {
  abstract getSummary(): CourseInfo;
  abstract decideAccess(context: AccessContext): AccessDecision;

  // Parent promises: every DownloadableCourse provides a
  // recording manifest for clients to download.
  abstract getRecordingManifest(): readonly string[];
}
```

Yet a live workshop **never has recordings** under confirmed policy:

```ts
class WorkshopOnlyCourse extends DownloadableCourse {
  getSummary(): CourseInfo {
    return {
      id: "C-WS",
      title: "Live Workshop",
      kind: "LIVE"
    };
  }

  decideAccess(context: AccessContext): AccessDecision {
    return context.enrollmentConfirmed
      ? { allowed: true }
      : { allowed: false, reason: "NOT_ENROLLED" };
  }

  getRecordingManifest(): readonly string[] {
    throw new Error("NOT_SUPPORTED");
  }
}
```

Here the issue is not that **WorkshopOnlyCourse fails to call a parent method**. The issue is **callers are entitled to invoke `getRecordingManifest()` on any `DownloadableCourse`, yet the subtype refuses that capability**.

### Caller Contract Broken

```ts
function showRecordingCount(course: DownloadableCourse): number {
  return course.getRecordingManifest().length;
}
```

This caller is valid if the base contract genuinely guarantees fetching a manifest (an empty array meaning "no recordings yet" is still a **valid result**, distinct from "capability unsupported").

`WorkshopOnlyCourse` unconditionally throws `NOT_SUPPORTED`, so it cannot substitute for `DownloadableCourse` under that promise.

### Does Every `NOT_SUPPORTED` Violate LSP?

Inspect the contract. If the base **explicitly publishes** that `getRecordingManifest()` may report `UNSUPPORTED` under a mandatory capability check, callers know not every subtype supports it. Then the issue may be an **awkward API design** rather than an unexpected violation of the stated contract.

Still, a method on the base where most subtypes only throw `UNSUPPORTED` remains worth revisiting: the capability may genuinely belong to **a subset of kinds**.

## 9. Distinguishing "No Data" From "Unsupported Capability"

A common analytical error conflates:

- **No recordings currently:** `getRecordingManifest()` returns `[]`, yet the capability exists and recordings may appear later.
- **Recordings unsupported:** this course format has no such resource under contract.
- **Not allowed to view recordings:** capability exists, yet the viewer lacks permission.
- **Recording source failed:** capability exists, yet the backend failed to load data.

These four cases have different handling. Never turn `NOT_SUPPORTED` into `[]` solely to "make the subtype substitutable" if returning an empty array **masks a business distinction**.

| Situation | Same Contract? | Handling Direction |
| --- | --- | --- |
| Recordings supported, currently empty | Yes, if contract returns a list | Return `[]` |
| Course kind can never have recordings | Likely **not** the same capability | Split capability interface/type |
| Viewer lacks permission | Dedicated authorization contract | Return proper error or denial result |
| Recording server timeout | Infrastructure failure | Never fake `[]` as "none exist" |

**Matching signatures alone do not create substitutability.**

## 10. Right Technique When Capability Exists Only on Some Classes: Split Capabilities

Instead of forcing every course to have `getRecordingManifest()`, define a dedicated capability:

```ts
interface RecordingCatalog {
  listRecordingIds(): readonly string[];
}

function renderRecordingList(
  catalog: RecordingCatalog
): readonly string[] {
  return catalog.listRecordingIds();
}
```

Classes **with recordings** implement that capability; others do not.

```ts
class RecordedMaterial implements RecordingCatalog {
  constructor(
    private readonly recordingIds: readonly string[]
  ) {}

  listRecordingIds(): readonly string[] {
    return [...this.recordingIds];
  }
}

class LiveWorkshopWithoutRecording {
  constructor(readonly sessionId: string) {}
  // Does not declare RecordingCatalog when lacking capability.
}
```

This illustrates **splitting an independent capability**, not a drop-in replacement for all of Section 5's `CourseOffering`. In real designs, an object can both extend `CourseOffering` and implement `RecordingCatalog` when contractually sound; or use composition, e.g., `CourseOffering` referencing an optional `RecordingCatalog` supplied when supported.

### Why Small Interfaces Help

- Callers needing recordings **depend directly on the recording capability**, not on "all course types."
- Implementations lacking recordings never throw `NOT_SUPPORTED`.
- Capability tests focus squarely on implementations promising support.
- Adding recording-related methods never forces unrelated course subtypes to change.

**Never split every method into its own interface reflexively.** If `getSummary()` genuinely applies to every course, there is no reason to strip it from the base. Splitting capabilities must be justified by **support boundaries and reasons to change**, not overridden method counts.

## 11. When to Use Composition Instead of Inheritance?

Composition fits better when a class only wants to **reuse an algorithm** from another class yet **is not a subtype of it**.

Poor example:

```ts
class EmailNotifier {
  sendEmail(message: string): void {
    // Sends email via adapter, omitted.
  }
}

class CourseReportGenerator extends EmailNotifier {
  generateReport(): string {
    return "report";
  }
}
```

`CourseReportGenerator` is not **an email notifier** simply because it occasionally emails reports. Passing `CourseReportGenerator` to a client expecting `EmailNotifier` misrepresents the type. This is a **Replace Inheritance with Delegation/Composition** candidate.

```ts
interface EmailPort {
  sendEmail(message: string): Promise<void>;
}

class CourseReportGenerator {
  constructor(private readonly email: EmailPort) {}

  generateReport(): string {
    return "report";
  }

  async emailReport(recipientMessage: string): Promise<void> {
    await this.email.sendEmail(recipientMessage);
  }
}
```

The difference: `CourseReportGenerator` **uses** email without needing to **be** an email adapter. The email component retains ownership of I/O and its errors.

### Do Not Apply Blanket Rules to Valid Subtypes

`RecordedCourse` is a kind of `CourseOffering` under our earlier contract. Replacing it with a wrapper containing a `CourseOffering` purely because it never calls `getSummary()` makes code circuitous without improving the design.

## 12. A Base Class With Multiple Methods Is Not Necessarily Bad

A base class may legitimately provide:

- Stable ID and identity.
- A universally meaningful summary contract.
- Shared input validation.
- Universal pure read operations.
- A Template Method enforcing mandatory execution sequence.
- Protected helpers supporting a genuine shared algorithm.

If most subtypes **do not override** these methods, that can actually be a **healthy signal**: shared implementation is being reused properly.

### Example: A Valuable Template Method

```ts
abstract class ContentExporter {
  export(content: string): string {
    const normalized = content.trim();

    if (normalized.length === 0) {
      throw new Error("EMPTY_CONTENT");
    }

    return this.serialize(normalized);
  }

  protected abstract serialize(content: string): string;
}

class PlainTextExporter extends ContentExporter {
  protected serialize(content: string): string {
    return content;
  }
}

class UppercaseExporter extends ContentExporter {
  protected serialize(content: string): string {
    return content.toUpperCase();
  }
}
```

`PlainTextExporter` never calls `export()`, yet clients call `export()` on every exporter. The base protects the **non-empty content rule**, while subclasses define only the transformation step.

Inheritance makes sense here if **every exporter truly obeys the shared contract**. If one exporter must accept empty strings under its own policy, revisit the contract rather than silently overriding `export()` to drop the guard.

## 13. Unoverridden Protected Hooks Can Be Valid

A framework sometimes defines default hooks:

```ts
abstract class ImportJob {
  async run(): Promise<void> {
    await this.beforeRun();
    await this.execute();
    await this.afterRun();
  }

  protected async beforeRun(): Promise<void> {
    // Optional hook, defaults to no-op.
  }

  protected abstract execute(): Promise<void>;

  protected async afterRun(): Promise<void> {
    // Optional hook, defaults to no-op.
  }
}
```

A subclass implementing only `execute()`, leaving `beforeRun` and `afterRun` unoverridden, can be **completely valid** when the contract promises hooks are optional.

Yet if almost every subclass must override `afterRun` to avoid data loss, a default no-op may be hiding a mandatory step. Then **fix the contract** (e.g., abstract hook) or consolidate the mandatory step in one place.

**Unoverridden hook count is a prompt to check extension-point value**, not an automatic reason to delete inheritance.

## 14. When Are Unused Methods a Code Smell in the Parent Class Itself?

Suppose base `CourseOffering` grows into:

```ts
abstract class OverloadedCourseBase {
  abstract getSummary(): CourseInfo;

  sendMarketingEmail(): void {
    // Marketing campaigns.
  }

  syncPaymentGateway(): void {
    // Payment synchronization.
  }

  exportAttendanceCsv(): string {
    return "";
  }

  updateSearchIndex(): void {
    // Search indexing.
  }
}
```

The problem is no longer a subtype not calling these methods, but that the **base class has too many reasons to change**: marketing, payments, reporting, and search.

Related signals:

- **Large Class:** too many responsibilities in one base type.
- **Divergent Change:** marketing policy edits and payment edits touch the same class.
- **Inappropriate Inheritance:** every subtype advertises capabilities unrelated to its kind.
- **Feature Envy / Inappropriate Intimacy:** the base knows details of other services.
- **Shotgun Surgery:** every constructor/base API change forces edits across many subclasses.

Answers may include **Extract Class/Service**, **Push Down Method**, or **splitting capability interfaces**. Do not jump to deleting all inheritance if the shared `getSummary()` core remains sound.

## 15. Distinguishing Push Down Method From Remove Inheritance

**Push Down Method** fits when a method **makes sense only for a few subclasses**.

For example, base `CourseOffering` has `exportAttendanceCsv()`, yet only LIVE courses export attendance. If the shared contract **does not promise** every course exports attendance, move the method down to `LiveCourse` or an `AttendanceExporter`.

### Checks Before Moving

1. Is the method a base public API already used by clients?
2. Could remaining subtypes ever support it in another context?
3. If pushed down to a subclass, who must know the concrete type to call it?
4. Is there a cleaner **capability interface** for callers instead of scattering `instanceof`?
5. Does the method truly belong to the subclass or to a **reporting service**?
6. Does moving it affect errors, historical data, serialization, or framework reflection?

If `exportAttendanceCsv` actually serves multiple subtypes under a real contract, pushing it down solely because internal repo calls are sparse can break behavior. **Push Down is not the answer to every sparsely called method.**

## 16. When to Keep Inheritance and Also Split Capabilities?

Both can coexist cleanly:

```ts
interface CourseCatalogItem {
  getSummary(): CourseInfo;
}

interface AccessDecider {
  decideAccess(context: AccessContext): AccessDecision;
}

interface AttendanceReportProvider {
  exportAttendance(): string;
}
```

Depending on complexity, a class can:

- **Inherit `CourseOffering`** to share summary and identity implementation.
- **Implement `AttendanceReportProvider`** when it genuinely has attendance capability.
- **Depend on an injected `AccessDecider`** or strategy if access policies have independent lifecycles/versions.

You do not have to spawn **subclasses for every combination**. Inheritance for shared core plus composition/capabilities for orthogonal axes is usually clearer than an exploding hierarchy.

### The "More Interfaces = Always Better" Trap

If those three interfaces each hold one method while the system has one simple course kind and no separate consumers, adding extra abstraction layers becomes **Premature Generalization**. Examine who uses, owns, and independently changes each part.

## 17. Inheritance and Discriminated Unions: Not Absolute Rivals

In TypeScript, a data model can also use a **discriminated union**:

```ts
type CourseSpec =
  | Readonly<{
      kind: "RECORDED";
      id: string;
      title: string;
      expiresAtUtcMs: number;
    }>
  | Readonly<{
      kind: "LIVE";
      id: string;
      title: string;
      startsAtUtcMs: number;
      endsAtUtcMs: number;
    }>
  | Readonly<{
      kind: "MENTORED";
      id: string;
      title: string;
      mentorApproved: boolean;
    }>;
```

`getSummary(spec)` can read shared fields, and `decideAccess(spec, context)` can switch exhaustively on `kind`. This fits well when:

- The set of kinds is **closed and known ahead of time**.
- Logic is relatively compact.
- The team prefers **immutable data + pure functions**.
- Adding **new operations** across all kinds (adding one function) happens more often than adding new kinds.

Inheritance/Strategy fits better when:

- Each kind has substantial distinct logic owned independently.
- **Clients rely on a stable shared contract**.
- Adding **new kinds** is the main axis of extension.
- The base holds valuable shared behavior or template invariants to guard.

**Do not replace a valid hierarchy with a union merely because subclasses do not call every method.** Consider actual change direction and migration cost.

## 18. "Is-a" Is a Business Question, Not a Naming Relationship

Statements like "A is a B" easily mislead:

- "A `RecordedCourse` is a `CourseOffering`": can be true under a shared course contract.
- "A `PaymentReport` is a `PaymentGateway`": false just because it uses the gateway.
- "An `AdminUser` is a `User`": check differences in permissions, identity, and lifecycle.
- "A `ReadOnlyRepository` is a `Repository`": if the base promises `save/delete`, the read-only subtype fails it.
- "A `Square` is a `Rectangle`": inspect width/height setter contracts; in mutable models, coupling both sides can break caller expectations.

**Subtype names are insufficient evidence.** Check **which operations callers are allowed to invoke**.

### Rectangle Example

```ts
interface MutableRectangle {
  setWidth(width: number): void;
  setHeight(height: number): void;
  getArea(): number;
}
```

If callers are promised they can set `width = 2` and `height = 5` independently and expect area `10`, a `Square` forcing equal sides cannot substitute even though geometrically "a square is a rectangle."

The bug lies in **the mutation contract**, not in Square failing to call some method. For **immutable shapes with area**, both kinds can validly satisfy a `Shape.area()` interface.

## 19. Risks Invisible From Method Counts

| Risk | Symptom | What to Check |
| --- | --- | --- |
| **Unsubstitutable** | Subtype throws `UNSUPPORTED` | Base contract, subtype capabilities |
| **Stronger precondition** | Base accepts all valid numbers; subtype accepts only an unpublished subrange | Boundary input tests |
| **Weaker postcondition** | Base promises complete snapshot; subtype omits fields | Per-subtype contract tests |
| **Unexpected side effects** | Read method in subtype writes to DB | Read/write boundaries, events |
| **Broken invariant** | Subtype mutates ID or enters disallowed state | State transitions, persistence |
| **Unit/time mismatch** | One subtype uses seconds, another uses ms | Types/validation/boundary tests |
| **Data leak** | Subtype bypasses tenant/authorization | Security/integration tests |
| **Coupling to protected internals** | Subclass mutates many protected fields | Ownership, Encapsulate Field |
| **Fragile Base Class** | Parent implementation edit breaks child unexpectedly | Regression tests, template hooks |
| **Constructor calls virtual method** | Child hook runs before subclass finishes init | Initialization order and invariants |

**Many severe bugs occur even when the subclass overrides and "uses" every parent method.** Hence usage frequency is only a secondary clue.

## 20. A Technical Trap: Constructors Calling Overridable Methods

In JavaScript/TypeScript, virtual methods can dispatch while the parent constructor is running. At that moment, subclass fields **may not yet be initialized**.

```ts
abstract class BaseReport {
  constructor() {
    // Dangerous: may invoke subclass implementation
    // before subclass finishes initialization.
    this.initializeReport();
  }

  protected abstract initializeReport(): void;
}

class CourseReport extends BaseReport {
  private readonly rows: string[] = [];

  protected initializeReport(): void {
    // rows may not be initialized yet when base constructor runs.
    this.rows.push("header");
  }
}
```

This is not an "unused method" issue, but an **inheritance lifecycle contract**. Avoid it by:

- Never calling overridable hooks from base constructors.
- Using factories or an explicit init method **after** object creation.
- Keeping shared initialization in the base constructor using base-owned data only.
- Testing initialization states and error paths.

A seemingly neat hierarchy relying on hooks firing at unsafe moments can be unstable. **Preserving lifecycle safety matters more than reducing override counts.**

## 21. Framework Inheritance: Unused Methods Can Still Be Contracts

Many frameworks provide base classes with lifecycle hooks or extension APIs:

- Controller bases with methods for logging, validation, exception mapping.
- Test fixtures with setup/teardown hooks.
- UI component bases with render, cleanup, focus management.
- ORM entity bases with identity or lifecycle callbacks.
- Plugin bases with API versions and extension points.

A subclass may override **only a few hooks**. Remaining methods are still part of the framework contract, invoked by the framework or clients via the parent type.

### When Is Investigation Warranted?

- A subclass must **override to throw `NOT_SUPPORTED`** on a lifecycle stage meant to be mandatory.
- A hook introduces hidden side effects unsuitable for all subtypes.
- The base class exposes extensive protected state, coupling subclasses to internals.
- Framework upgrades break many subclasses due to unstable base contracts.
- The base class forces every plugin to implement unrelated capabilities.

**Never delete `extends` merely because subclass source lacks direct calls to lifecycle methods.** The framework may call them via reflection or indirect dispatch. Inspect public/plugin contracts and real docs.

## 22. Gathering Evidence: Who Actually Uses the Parent Contract?

A thorough audit checks:

1. **Parent-typed call sites:** functions accepting `CourseOffering`, `CourseOffering[]` collections, factories returning `CourseOffering`.
2. **Dynamic dispatch:** methods invoked through variables typed as parent, interface, or framework base.
3. **Public APIs:** classes exported to SDKs, plugins, or out-of-repo consumers.
4. **Reflection/serialization:** mappings using class or method names.
5. **Protected hooks:** base/framework invoking subclass hooks indirectly.
6. **Substitution behavior:** must callers check `instanceof` before parent methods?
7. **Change history:** did base edits force subtype edits for legitimate contract changes or leaked internals?
8. **Existing tests:** do tests verify contract outputs or mock internal methods?

### What Does "No Callers Found" Mean?

"No callers found in accessible code" means only **no usage evidence within the searched scope**. It does not prove the method is unused system-wide.

Before deleting exported methods, check versioning/deprecation and external consumers. If you lack access to those sources, **document that unverified gap** instead of declaring nobody uses it.

## 23. An Inheritance Decision Matrix

| Check | Inheritance Can Stay | Consider Changing |
| --- | --- | --- |
| **Type concept** | Subtype truly is a variant of base | Base used only to borrow a helper |
| **Public contract** | All operations make sense for subtype | Some operations always throw `UNSUPPORTED` |
| **Unoverridden methods** | Parent implementation satisfies contract | Parent implementation violates variant's rule |
| **Methods uncalled by subclass** | Other clients call them via base | Unused anywhere *and* outside base's responsibility |
| **Invariants** | Base and subtype uphold them properly | Subtype corrupts state or tightens preconditions |
| **Reasons to change** | Shared behavior evolves together | Base mixes independent business concerns |
| **Coupling level** | Subtype depends on stable contract | Subtype mutates protected base internals |
| **Tests** | Contract tests pass across subtypes | Callers branch on subtypes |
| **Compatibility** | Public contract actively relied on | Capabilities need reclassification with migration plan |
| **Design cost** | Clear reuse, minimal indirection | Composition is simpler with less fake inheritance |

**Do not score by counting cells.** One severe security or invariant violation outweighs several stylistic preferences.

## 24. Refactoring Techniques: Pick by Root Cause

| Confirmed Issue | Candidate Technique | Caution |
| --- | --- | --- |
| No contract issue; subclass just does not call method | **Keep inheritance** | Avoid pointless refactoring |
| One method fits only some subtypes | **Push Down Method / Split Capability** | Do not break public contracts |
| Subclass only reuses helpers without parent's meaning | **Replace Inheritance with Delegation/Composition** | Assess wrapper cost and lifecycle |
| Base holds multiple responsibilities | **Extract Class/Service** | Do not mechanically split shared invariants |
| Subtypes vary algorithm under same contract | **Override/Strategy/Template Method** | Test behavior and call order |
| Some methods only forward | **Remove Middle Man** if valueless | Contracted facades can remain valid |
| Subtype breaks pre/postconditions | **Fix contract or split hierarchy** | Do not hide errors with fake fallbacks |
| Subclasses mutate many protected fields | **Encapsulate Field / Move Method** | Keep invariants on the right owner |
| Small closed variants, simple behavior | **Discriminated union + pure functions** | Not mandatory to replace existing hierarchies |
| Hierarchy spans independent axes | **Composition/capabilities** | Avoid class explosion and unneeded registries |

A good refactoring may **keep part of the inheritance relationship** and extract only misplaced capabilities. It is not "all or nothing."

## 25. Shared Contract Tests: Better Evidence Than Counting Used Methods

### 25.1. Testing Shared Behavior

In the `CourseOffering` model, every subtype must return a consistent summary:

```ts
// Jest/Vitest-style pseudocode.
function courseSummaryContract(
  createCourse: () => CourseOffering,
  expectedKind: DeliveryKind
) {
  test("summary always contains valid data", () => {
    const course = createCourse();
    const summary = course.getSummary();

    expect(summary.id.length).toBeGreaterThan(0);
    expect(summary.title.length).toBeGreaterThan(0);
    expect(summary.kind).toBe(expectedKind);
  });

  test("repeated reads return identical summary values", () => {
    const course = createCourse();

    expect(course.getSummary()).toEqual(course.getSummary());
  });
}
```

Run these tests for **every supported subtype**, not just the first one written. If the contract requires summaries not to mutate over time, add runtime snapshot/mutation tests.

### 25.2. Testing Shared Preconditions

```ts
const notEnrolled: AccessContext = {
  enrollmentConfirmed: false,
  nowUtcMs: 1_800_000_000_000
};

for (const course of courses) {
  expect(course.decideAccess(notEnrolled)).toEqual({
    allowed: false,
    reason: "NOT_ENROLLED"
  });
}
```

What this proves: **every subtype honors the same condition**. Tests like this catch dangerous discrepancies that method counters miss.

### 25.3. Testing Each Variant Individually

| Subtype | Case | Expected |
| --- | --- | --- |
| RECORDED | `now = expiresAt - 1` | Allowed |
| RECORDED | `now = expiresAt` | Denied `EXPIRED` |
| LIVE | `now = startsAt - 1` | `NOT_STARTED` |
| LIVE | `now = startsAt` | Allowed |
| LIVE | `now = endsAt - 1` | Allowed |
| LIVE | `now = endsAt` | `ENDED` |
| MENTORED | Not approved | `MENTOR_APPROVAL_REQUIRED` |
| MENTORED | Approved | Allowed |
| All kinds | Not enrolled | `NOT_ENROLLED` takes precedence over variant rules |

These follow the lesson's **illustrative rules**. Any boundary change must be confirmed by business stakeholders before altering tests.

## 26. Testing Substitutability and Optional Capabilities

### 26.1. A Caller Through the Base Type

```ts
test("catalog handles all subtypes through the same base type", () => {
  const now = 1_800_000_000_000;
  const context: AccessContext = {
    enrollmentConfirmed: true,
    nowUtcMs: now
  };

  const input: CourseOffering[] = [
    new RecordedCourse(
      { id: "R", title: "Recorded", kind: "RECORDED" },
      now + 1_000
    ),
    new LiveCourse(
      { id: "L", title: "Live", kind: "LIVE" },
      now,
      now + 1_000
    ),
    new MentoredCourse(
      { id: "M", title: "Mentored", kind: "MENTORED" },
      true
    )
  ];

  const cards = input.map(
    course => buildCatalogCard(course, context)
  );

  expect(cards.map(card => card.courseId)).toEqual([
    "R", "L", "M"
  ]);
  expect(cards.every(card => card.accessible)).toBe(true);
});
```

This proves **substitutability across the behaviors exercised** by the sample client, not every property of the whole system. Add contract tests for remaining operations if the base exposes more methods.

### 26.2. Recording Contract Tests Run Only on Recording Capabilities

```ts
function recordingCatalogContract(
  createCatalog: () => RecordingCatalog
) {
  test("returns readable list of IDs per contract", () => {
    const catalog = createCatalog();
    const ids = catalog.listRecordingIds();

    expect(Array.isArray(ids)).toBe(true);
  });
}
```

**Never force `LiveWorkshopWithoutRecording` to run this suite** if it never promised recording support. Conversely, any class declaring `implements RecordingCatalog` must satisfy the contract rather than unconditionally throwing `NOT_SUPPORTED`.

### 26.3. Testing Concerns Beyond Individual Methods

- Subtype construction/initialization across valid and invalid states.
- Infrastructure failures kept distinct from "capability unsupported."
- Immutability of summaries and state per contract.
- API/serializer/reflection recognition after refactoring.
- Framework lifecycle hook execution ordering.
- Permissions and tenant isolation intact on new subtypes.
- Public clients using the base type still compiling and running.
- Historical data read/written properly under schemas and versions.

**Write just enough tests to prove the contract**, rather than counting public methods or reused lines.

## 27. Co-Change and Metrics: Signals, Not Verdicts

Metrics can assist reviews:

| Signal | What It May Suggest | Limitation |
| --- | --- | --- |
| Share of inherited methods not overridden | Base provides shared behavior | Usually **not a bug** |
| Share of inherited methods not called in subclass | Subclass logic relies little on base methods | Misses usage via clients/frameworks |
| Subtype methods throwing `NOT_SUPPORTED` | Misclassified capability taxonomy | Must read contract and exception reason |
| Callers needing `instanceof` on subtype | Base contract may fit poorly | Can be intentional dispatch |
| Protected fields accessed by subclasses | Coupling to base internals | Frameworks may offer valid protected APIs |
| Reasons the base class changes | Risk of Large Class / Divergent Change | Must examine true responsibilities |
| Co-change between base and subclasses | Contract or internals propagating | Formatting/migrations add noise |
| Bugs/hotfixes from unsubstitutable subtypes | Concrete business risk | Must verify root cause |
| Files edited when adding a new subtype | Extensibility and coupling level | Exhaustive switches intentionally update |
| Hierarchy depth | Risk of logic scattered across layers | Depth alone proves no defect |

**Do not set thresholds** like "delete `extends` if subclass uses under 50% of methods." A subtype can validly inherit 20 contract-compliant methods and customize 1 variation point; that is good design if behavior is clear and consumers use it.

## 28. Costs of Removing Inheritance Can Exceed Benefits

When no contract violation exists, replacing a hierarchy with independent classes can cause:

- **Duplicate Code:** copying validation, summaries, identity, and shared operations.
- **Shotgun Surgery:** one contract edit forcing updates across classes that lost their shared base.
- **Large Class or Middle Man:** long delegation wrappers recreating inherited methods.
- **Factory explosion:** extra registries, adapters, and type guards just to replace prior dispatch.
- **Breaking APIs:** breaking callers typed to `CourseOffering`, plugins, or frameworks.
- **Lifecycle shifts:** altered object initialization, serialization, and hooks.
- **Scattered invariants:** shared guards copied and drifting apart across variants.

This does not mean inheritance is always right. It emphasizes **weighing migration costs against a verified problem**. Do not overhaul architecture just because a tool flagged an "unused inherited member."

## 29. When Inheritance Truly Must Be Removed, How to Transition?

A controlled roadmap:

1. **Write the parent's current contract:** methods, params, errors, outputs, side effects, and lifecycle.
2. **Verify consumers:** base-typed calls, public APIs, plugins, ORMs, reflection, and frameworks.
3. **Separate issues:** subclasses merely not calling a method versus subclasses unable to perform a method.
4. **Document target responsibilities:** which behaviors stay shared, which capabilities belong only to some subtypes?
5. **Add contract tests** before altering type relationships.
6. **Introduce appropriate interfaces/ports or composition** without changing all APIs at once.
7. **Migrate callers gradually** to the new contract; keep compatibility adapters if needed.
8. **Move methods/fields** by ownership without reckless copy-pasting.
9. **Verify serialization, persistence, lifecycle, side effects, and security** in target environments.
10. **Remove inheritance** only when evidence confirms no valid consumers depend on the old relationship.
11. **Re-evaluate:** fewer exceptions, lower coupling, no bloated duplication or excessive indirection.
12. **Document breaking changes** and versioning/deprecation steps where needed.

Refactoring from inheritance to composition might introduce a shim:

```ts
class CourseFacade {
  constructor(
    private readonly info: CourseInfo,
    private readonly access: {
      decideAccess(
        context: AccessContext
      ): AccessDecision;
    }
  ) {}

  getSummary(): CourseInfo {
    return { ...this.info };
  }

  decideAccess(context: AccessContext): AccessDecision {
    return this.access.decideAccess(context);
  }
}
```

**This is purely illustrative.** If a wrapper exists solely to forward calls without serving compatibility, capability, or ownership, it can become a new **Middle Man**. Never assume every removed `extends` requires a facade.

## 30. Edge Case: Subclass Does Not Call a Method Because Clients Do

A `ReadonlyCourseCard` can pull data from `CourseOffering.getSummary()`. `LiveCourse` never needs to call `getSummary()` to evaluate access, yet the **catalog** needs summaries.

If refactoring removes the method from base:

```ts
// Before: one shared contract for the catalog.
function renderCatalog(course: CourseOffering) {
  return course.getSummary();
}
```

then callers must branch:

```ts
// Anti-pattern example: caller forced to know every kind.
function renderCatalogAfterBadChange(course: unknown) {
  if (course instanceof RecordedCourse) {
    return course.getSummary();
  }
  if (course instanceof LiveCourse) {
    return course.getSummary();
  }
  // What about other kinds?
  throw new Error("UNKNOWN_COURSE_TYPE");
}
```

Removing inheritance **pushed subtype knowledge into clients**. You could patch it with a shared `SummarizableCourse` interface, yet if the original base already upheld that contract cleanly, the churn brought no clear benefit.

**Inheritance unused directly inside a subclass can still be a vital architectural backbone.**

## 31. When Should an Inherited Method Be Replaced With a Dedicated Method?

If a parent class has `calculateFee()` with a default formula and a subtype replaces the entire policy:

- If the base contract states "returns fee per each course's policy," overriding can be valid polymorphism.
- If the base contract states "flat fee per session," while a subtype returns revenue-based fees with side effects, inspect whether the contract broke unexpectedly.
- If each kind has independent policy versions/sources, inject a **FeePolicy** instead of creating subclasses for every combination.
- If a kind **is free**, it can return **0 under the contract** if that is genuinely valid; avoid throwing `NOT_SUPPORTED` unless explicitly documented.

**Do not override solely to mark a method as "used"**:

```ts
class RedundantLiveCourse extends LiveCourse {
  // Illustrative example: overrides solely to call super with no added value.
  override getSummary(): CourseInfo {
    return super.getSummary();
  }
}
```

This override fixes no code smell; it merely adds another place to edit when the parent changes and creates reading noise. Override only for **valid behavioral differences or meaningful extension points**.

## 32. Checklist Before Deciding

- [ ] Distinguished **method not called by subclass** from **method unable to satisfy contract**?
- [ ] Written the **parent type contract** from the caller's perspective?
- [ ] Checked all current subtypes and edge cases?
- [ ] Located usages through base types, interfaces, factories, and frameworks?
- [ ] Checked public APIs and out-of-repo consumers when applicable?
- [ ] Verified preconditions, postconditions, invariants, errors, side effects, and historical data?
- [ ] Distinguished optional capabilities from currently empty data?
- [ ] Checked whether the base method's reason to change belongs to a shared responsibility?
- [ ] Considered keeping inheritance as a valid option?
- [ ] Evaluated composition, capability interfaces, or Push Down Method **only where justified**?
- [ ] Built shared tests for promised behavior and separate tests for optional capabilities?
- [ ] Recorded compatibility, serialization, lifecycle, and framework risks?
- [ ] Confirmed the new approach avoids increasing Duplicate Code, Middle Man, or Shotgun Surgery?
- [ ] Recorded unverified gaps instead of deciding by method percentages?

## 33. Contract-Based Decision Flow

```mermaid
flowchart TD
    A["Notice subclass does not call many base methods"] --> B["Distinguish unused, unoverridden, unsupported"]
    B --> C["Read base contract from caller and domain perspective"]
    C --> D{"Does subtype satisfy all base-promised behaviors?"}
    D -- "Yes" --> E["Is inheritance valuable and ownership sound?"]
    E -- "Yes" --> F["Keep inheritance; do not refactor for method ratio"]
    E -- "No" --> G["Revisit ownership, composition, or Move Method"]
    D -- "No" --> H["Identify violated capability/invariant"]
    H --> I["Split capability, fix hierarchy, or adapt"]
    G --> J["Contract tests + controlled migration"]
    I --> J
    F --> K["Record decision and evidence"]
    J --> K
```

### Pull Request Note Template

```text
Hierarchy under review:
  Base: [...]
  Subtype: [...]

Observation:
  [Uncalled method / unoverridden / no callers / NOT_SUPPORTED]

Base contract:
  [Preconditions, postconditions, errors, invariants, side effects]

How subtype complies:
  [Fulfilled / condition mismatch / partial capability support]

Consumers:
  [Base-typed call sites, plugins, frameworks, public APIs]

Responsibility assessment:
  [Genuine shared method or capability of only some subtypes?]

Decision:
  [Keep extends / Push Down / split capability / composition]

Rejected alternatives and why:
  [...]

Tests:
  [Shared contract, variant boundaries, integration, compatibility]

Risks:
  [Breaking change, data lifecycle, exceptions, security, schema]

Unverified:
  [...]
```

## 34. Practice Exercise: Learning Content Library

A system has three resource types:

- `TextLesson`: text content.
- `VideoLesson`: video, possibly with captions.
- `LiveExercise`: synchronous exercise with no downloadable video file under assumed policy.

Current design:

```ts
abstract class LearningItem {
  constructor(readonly id: string, readonly title: string) {}

  getDisplayName(): string {
    return this.title;
  }

  abstract getEstimatedMinutes(): number;

  abstract downloadVideo(): Promise<Uint8Array>;
}

class TextLesson extends LearningItem {
  getEstimatedMinutes(): number {
    return 8;
  }

  async downloadVideo(): Promise<Uint8Array> {
    throw new Error("NOT_SUPPORTED");
  }
}

class VideoLesson extends LearningItem {
  getEstimatedMinutes(): number {
    return 20;
  }

  async downloadVideo(): Promise<Uint8Array> {
    return new Uint8Array();
  }
}

class LiveExercise extends LearningItem {
  getEstimatedMinutes(): number {
    return 45;
  }

  async downloadVideo(): Promise<Uint8Array> {
    throw new Error("NOT_SUPPORTED");
  }
}
```

Assume `downloadVideo()` promises **downloadable video content** upon success. Returning an empty `Uint8Array` in `VideoLesson` merely illustrates the type; real systems need streaming, access checks, network errors, and resource versioning.

### Questions

1. `TextLesson` never calls `getDisplayName()` internally. Is this automatically Inappropriate Inheritance?
2. Which base method represents a **capability unsuitable for all subtypes**?
3. Is `TextLesson.downloadVideo()` throwing `NOT_SUPPORTED` a syntax issue or a contract issue?
4. If a client only needs `getDisplayName` and `getEstimatedMinutes`, can it use all subtypes safely?
5. Design **a shared interface** for learning metadata and **a separate interface** for video download capability.
6. Must the `LearningItem` inheritance relationship be deleted entirely? State conditions.
7. If `LiveExercise` later gains recorded video, should it add that capability? What must be checked?
8. If `TextLesson` includes an illustrative demo video link yet has no lecture video, does implementing `downloadVideo()` carry the same meaning?
9. Write a contract test suite for display name and duration, and a separate test suite for download capability.
10. If the old API allowed calling `downloadVideo()` on any `LearningItem`, how could migration cause breaking changes?
11. If removing inheritance forces copying `getDisplayName()` into three classes, does that truly improve the design?
12. If a subtype throws on `getEstimatedMinutes()` because duration is "unestimable," does that fit the contract? How should the result be remodeled?
13. Identify a **Large Class** warning sign if payments, notifications, attendance, and reporting are all added to `LearningItem`.
14. Write a conditional decision: keep, split, or drop inheritance based on **semantics and substitutability**.

### Reference Hints

- Not calling `getDisplayName()` **is no reason to drop inheritance**. It is valid shared behavior for callers.
- `downloadVideo()` is an **inapplicable** capability for `TextLesson` and `LiveExercise` under our assumptions. That is a capability-splitting candidate.
- `getEstimatedMinutes()` belongs in the shared contract if every type has an estimated duration; otherwise clarify whether returning nullable/unknown makes sense or use another operation.
- You can keep `LearningItem` for **ID, title, and duration**, while creating `DownloadableVideo` for resources genuinely supporting video downloads.
- When a new type gains video support, it implements the capability without building a deep combinatorial hierarchy.
- Do not equate an arbitrary demo clip link with a "lecture video" when the contract distinguishes the two resource kinds.
- Changing public APIs requires reviewing consumers and deprecation/versioning policies.
- Shared tests should verify valid ID/title/duration across all subtypes; download tests run only on subtypes **promising** support, plus permission and data checks where required.
- A sensible option is **keeping the valid inheritance** while **extracting only the download capability**, rather than deleting every `extends`.
- If there is zero evidence inheritance causes bugs or maintenance cost, keeping it and noting what to monitor is also a valid decision.

## 35. Counter-Case Example: Keeping Inheritance Remains the Right Call

Suppose we receive a report:

> "`LiveCourse` never calls `getSummary()` from `CourseOffering`; drop `extends` to make the code cleaner."

After checking:

- `getSummary()` **is used by catalogs and APIs** via `CourseOffering`.
- All subtypes return summaries with uniform meaning.
- `decideAccess` has variant rules yet shares the same return type.
- Contract tests across all three subtypes pass.
- No `UNSUPPORTED` exists in base-promised behaviors.
- Inheritance causes no circular dependencies or protected-state leaks in inspected code.
- A prototype composition refactor created multiple forwarding methods without reducing risk.

The evidence-backed decision is **keep inheritance**, because:

1. It models a meaningful shared concept.
2. It provides shared implementation that clients genuinely use.
3. It establishes a contract for mutually substitutable variants.
4. Deleting it solves no proven defect while raising the cost of change.

**Choosing not to refactor can also be the right outcome of a code-smell diagnosis.**

## 36. Key Takeaways

**Do not remove inheritance simply because a subclass does not use every method of its parent class.** An inherited method may never appear inside the subclass's body while still being validly used by **consumers, frameworks, or shared contracts**.

Keep these distinctions sharp:

- **Method uncalled or unoverridden:** not yet a code smell.
- **No callers found:** verify search scope and compatibility.
- **Unable to fulfill a method base promises:** strong signal about subtype/capability design.
- **Method outside base's shared responsibility:** consider Push Down, Extract Service, or splitting interfaces.
- **Subclass only wants a helper without sharing base's meaning:** consider composition.

Before altering a hierarchy, ask:

1. **Can subtypes substitute for the base across client-promised behaviors?**
2. **Does the shared part truly belong to one concept used through a shared contract?**
3. **Are any invariants, errors, preconditions/postconditions, or side effects violated?**
4. **Does removing inheritance solve a verified defect or merely rearrange code?**
5. **Do tests, consumers, and change history support the decision?**

The goal is neither **forcing subclasses to call 100% of parent methods**, nor **eliminating every `extends` relationship**. The goal is **subtypes honoring meaningful contracts, optional capabilities placed at accurate boundaries, and refactorings chosen on evidence of correctness, responsibility, and maintainability**.
