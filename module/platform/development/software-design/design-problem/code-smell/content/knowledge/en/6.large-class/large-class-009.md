# Avoiding Creating Many Small Classes Just to Reduce Line Counts

> **Chapter:** Large Class  
> **Focus:** Evaluate class size alongside responsibilities, cohesion, invariants, and cost of change. Split classes once meaningful boundaries are identified; avoid turning one large class into a swarm of tiny classes that must coordinate tightly just to improve line-count metrics.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **Large Class is a signal worth investigating**, not a rule saying "a class exceeding N lines is wrong."
2. Distinguish a class that is large yet **cohesive around one concept and its invariants** from a class packing multiple responsibilities with independent reasons to change.
3. Recognize the harm of **mechanical splitting**: excessive pass-through classes, circular dependencies, leaked state, more edit locations, and tests relying on too many mocks.
4. Verify the need for **Extract Class**, **Move Method**, or service extraction using data–behavior relationships, change history, tests, and appropriate metrics.
5. Propose right-sized refactorings that preserve behavior, clarify rule ownership, and re-measure the cost of a real change.

## 1. A Large Class Is Not Synonymous with Too Many Responsibilities

In object-oriented programming, **Large Class** usually refers to a class with many methods, many fields, many branches, many dependencies, or high code volume. It is a **code smell**: it suggests the class may be taking on too much work and becoming hard to change. However, **counting lines** does not reveal whether that work actually belongs to different responsibilities.

Suppose a class modeling an **order** has methods to add items, remove items, check status, confirm the order, calculate totals, and prevent edits to finalized orders. It may be long because it must uphold many **invariants of the same domain object**. Splitting every method into its own class can scatter invariants and require opening multiple files to understand a single order confirmation.

Conversely, an **OrderManager** class that handles selling prices, calls payment gateways, writes to a database, exports PDF invoices, and builds promotional emails has multiple **independent reasons to change**. Even if every method is fairly short, that class still risks needing responsibility splitting.

Points to distinguish:

| Observation | What might it be? | What to verify |
| --- | --- | --- |
| 600-line class with many methods all operating on order state. | One domain concept with many rules and invariants. | Do the methods change with the same policy/lifecycle? |
| 180-line class formatting emails while also deciding credit limits. | Mixed responsibilities despite the class not being "very long." | Do the two logic groups have different owners and reasons to change? |
| Class making dozens of calls to other components. | A multi-step use-case orchestrator or an excessive dependency hub. | Does it merely coordinate, or is it deciding other components' policies itself? |
| Class with many fields where methods each use a few different fields. | Multiple extractable responsibility clusters may exist. | Do the clusters have distinct invariants, change cycles, and data ownership? |
| Class consisting of methods auto-generated from a schema. | Characteristics of generated code. | Should the generator or schema be changed rather than manually editing generated classes? |

**No single LOC, field-count, or method-count threshold applies to every project.** The goal of design is reducing risks in understanding, testing, and changing code—not achieving an aesthetic target of "at most 100 lines per class."

## 2. Responsibility Means Reason to Change, Not Method Count

A pragmatic way to reason about the **Single Responsibility Principle (SRP)** is to ask: **"Whose decisions or which types of requirements changing require this component to change?"**

A class might have ten methods yet only be responsible for maintaining the valid lifecycle of an **Enrollment**. In contrast, a three-method class might still mix changes from business owners, UI teams, and payment integrations.

### 2.1. Distinguishing "Many Operations" from "Many Responsibilities"

Several operations may belong to the same responsibility:

- **addLessonProgress**, **completeLesson**, **isCompleted**: all relate to completion status of an enrollment.
- **reserveItem**, **releaseItem**, **availableQuantity**: may jointly protect inventory invariants.
- **applyDebit**, **applyCredit**, **balance**: may belong together on a ledger or account, depending on the business model.

Yet the following operations likely have different reasons to change:

- Computing **course completion policy** when academic rules change.
- **Saving Enrollment** when storage technology or transactions change.
- **Sending completion emails** when templates, languages, or email providers change.
- **Exporting reports** when formatting and analytics requirements change.

Conclusions **should not be inferred from method names alone**. For instance, "determining completion status" may belong to Enrollment itself or an independent curriculum policy, depending on real rules.

### 2.2. Invariants Need a Consistent Place of Protection

An **invariant** is what must always hold true across valid states of an object. For example, in an online learning platform:

1. Cannot mark a lesson complete if it does not belong to the enrolled course.
2. Each lesson counts only once toward progress, even if completion requests arrive repeatedly.
3. Cannot continue updating progress if the enrollment is cancelled.
4. Status **COMPLETED** is set only once all required lessons are done.

These rules are tightly connected. Splitting each step into a separate class owning a slice of state without a shared control point can let the system end up in **COMPLETED** while lessons are missing, or increment progress twice on retry.

**High cohesion** does not mean "every method must read every field." It means behaviors jointly contribute to upholding a unified meaning/responsibility, and grouping them makes understanding, preserving invariants, and making accurate edits easier.

## 3. Backfiring Effects of Splitting Classes Just to Reduce LOC

Suppose an **Enrollment** class triggers a warning because it has 20 methods. To keep every class under 50 lines, a team creates:

~~~text
Enrollment
  ├─ AddCompletedLesson
  ├─ RemoveCompletedLesson
  ├─ ValidateLesson
  ├─ ValidateEnrollmentStatus
  ├─ ComputeProgressPercent
  ├─ DetermineCompletionStatus
  ├─ CompleteEnrollment
  ├─ CancelEnrollment
  └─ EnrollmentStateMutator
~~~

This diagram is **not automatically wrong**: in architectures using command handlers, each handler can be a distinct use case with specific transactions, permissions, and dependencies. However, if the classes above merely call each other or mutate internal state fields of **Enrollment**, the team has very likely **spread complexity across many files** instead of resolving a design root cause.

### 3.1. Costs That Easily Emerge

| Symptom after splitting | Practical consequence |
| --- | --- |
| **Many pass-through classes** containing only a call to another class. | Reading one rule requires opening many files without gaining useful context. |
| **State exposed** for external helpers to mutate. | Encapsulation lost; invariants hard to protect in one place. |
| **Cross or circular dependencies** between classes. | Hard to instantiate, test, and modularize; small edits ripple across classes. |
| **Many constructor parameters** or DI wiring for simple actions. | Higher configuration, mocking, and lifecycle-comprehension overhead. |
| **One behavior split into multiple independent decisions.** | Changing completion rules requires editing many places, risking Shotgun Surgery. |
| **More types/abstractions without real variants.** | Hard to navigate and locate logic; YAGNI ignored. |
| **Wrapping variables in bulk public getters/setters.** | A "data bag" class with external manipulators can create Feature Envy or invariant violations. |

Do not use **more classes** as a quality metric. One overly large class may need splitting, yet ten tiny classes are **not inherently** better than two classes with clear boundaries.

### 3.2. Is a Single-Method Class Always Wrong?

**No.** A small class is reasonable if it has an independent responsibility, contract, or lifecycle:

- **Use-case handler** used to establish transaction boundaries, authorization, and orchestration for one action.
- **Strategy** representing a real business variant that genuinely needs swapping.
- **Adapter** isolating an external service, protocol, or hard-to-test API.
- **Validator** holding a distinct policy reused and managed independently.
- **Command object** or **job** with its own configuration, schedule, retry, or state.

A small class is only concerning when it exists mainly to "make the other class shorter," adds no meaningful boundary, or increases the cost of understanding the code.

## 4. Example: A Long Yet Cohesive Enrollment Class

Suppose a learning platform needs to manage an enrollment (**Enrollment**) with status, required lessons, and completion progress. The rules below are **example assumptions**, not specifications for every system:

- An enrollment has a non-empty list of required lessons with no duplicate IDs.
- A learner is credited with completing a lesson if it belongs to the list.
- Marking the same lesson again does not increase progress (idempotent at the object level).
- Once all required lessons are done, status transitions from **ACTIVE** to **COMPLETED**.
- No progress updates are allowed after **COMPLETED** or **CANCELLED**.
- An **ACTIVE** enrollment can be cancelled, while a completed one cannot.

These requirements pertain to **the same state and the same lifecycle**.

### 4.1. Keeping Invariant-Protecting Behaviors Together

The self-contained TypeScript example below has multiple methods, yet every method serves Enrollment's consistency:

~~~typescript
type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

class Enrollment {
  private readonly requiredLessons: Set<string>;
  private readonly completedLessons = new Set<string>();
  private status: EnrollmentStatus = "ACTIVE";

  constructor(
    readonly id: string,
    readonly courseId: string,
    requiredLessonIds: readonly string[]
  ) {
    if (requiredLessonIds.length === 0) {
      throw new Error("Course must have required lessons");
    }

    this.requiredLessons = new Set(requiredLessonIds);
    if (this.requiredLessons.size !== requiredLessonIds.length) {
      throw new Error("Duplicate required lesson");
    }
  }

  completeLesson(lessonId: string): void {
    this.ensureActive();

    if (!this.requiredLessons.has(lessonId)) {
      throw new Error("Lesson not part of this enrollment");
    }

    this.completedLessons.add(lessonId);

    if (this.completedLessons.size === this.requiredLessons.size) {
      this.status = "COMPLETED";
    }
  }

  cancel(): void {
    this.ensureActive();
    this.status = "CANCELLED";
  }

  progressPercent(): number {
    return Math.floor(
      this.completedLessons.size * 100 / this.requiredLessons.size
    );
  }

  getStatus(): EnrollmentStatus {
    return this.status;
  }

  hasCompleted(lessonId: string): boolean {
    return this.completedLessons.has(lessonId);
  }

  private ensureActive(): void {
    if (this.status !== "ACTIVE") {
      throw new Error("Enrollment is not active");
    }
  }
}
~~~

Notable points:

1. **requiredLessons**, **completedLessons**, and **status** are kept **private**; external code cannot set status to **COMPLETED** directly and bypass checks.
2. **completeLesson** and **cancel** both pass through **ensureActive**, keeping the shared invariant in one place.
3. **Set** prevents counting a lesson twice; callers do not need to coordinate multiple helpers to preserve progress accuracy.
4. **progressPercent** is derived from the same state; there is no extra mutable field that could drift from the completed set.
5. Methods may grow longer when the system adds specific learning rules, yet **the responsibility can still be maintaining the progress and lifecycle of an Enrollment**.

This is not an immutable design for every application. When a course has electives, curriculum-version-specific required lessons, minimum scores, or admin-configurable completion policies, revisit **who owns the rules** and which data is snapshotted at enrollment time.

### 4.2. Mechanical Fragmentation Breaks State-Protection Boundaries

The design example below **intentionally illustrates the risk**:

~~~typescript
type MutableEnrollmentData = {
  status: EnrollmentStatus;
  required: Set<string>;
  completed: Set<string>;
};

class AddCompletedLesson {
  run(data: MutableEnrollmentData, lessonId: string): void {
    data.completed.add(lessonId);
  }
}

class MarkEnrollmentCompleted {
  run(data: MutableEnrollmentData): void {
    data.status = "COMPLETED";
  }
}
~~~

Both classes are tiny and easy to read, yet their methods **do not check** whether the lesson belongs to the course, whether the enrollment is ACTIVE, or whether all lessons are finished. Callers can invoke **MarkEnrollmentCompleted** before **AddCompletedLesson**, or add invalid lessons. If validators live in yet other classes, every caller must remember the right call order, making invariants hard to uphold uniformly.

The issue is not **few lines per class**, but **fragmented invariant ownership**. These operations should be coordinated through a trustworthy boundary; in the example, **Enrollment.completeLesson** is an appropriate spot.

If a project uses dedicated command handlers per use case, a handler can still exist; it should **invoke the public invariant-protecting behavior** on Enrollment rather than mutating internal data directly.

~~~typescript
class CompleteLessonHandler {
  run(enrollment: Enrollment, lessonId: string): void {
    enrollment.completeLesson(lessonId);
  }
}
~~~

The handler above does not corrupt data. Still, if it contains only one call like this with no transaction, authorization, logging, or other architectural purpose, ask **what value this class adds**. Keeping or removing the handler depends on context, not a rule of "one class per action."

## 5. When a Class Truly Carries Multiple Responsibilities

Keeping Enrollment cohesive **does not mean** allowing it to contain everything related to enrollment. Suppose an expanded version has these operation groups:

~~~text
EnrollmentManager
  - completeLesson()
  - cancelEnrollment()
  - calculateProgress()
  - loadEnrollmentFromSql()
  - saveEnrollmentToSql()
  - renderCompletionEmailHtml()
  - sendCompletionEmail()
  - exportMonthlyEnrollmentCsv()
~~~

Multiple **reasons to change** can be identified:

| Behavior group | Typical reason to change | Potentially suitable owner |
| --- | --- | --- |
| Completion, cancellation, progress rules. | Academic policy and enrollment lifecycle change. | **Enrollment**, or **CompletionPolicy** if policy has an independent lifecycle. |
| SQL load/save. | Schema, ORM, transactions, or storage strategy changes. | **EnrollmentRepository** and storage adapter. |
| Compose/send email. | Templates, localization, email provider config change. | Notification component or email-sending adapter. |
| Monthly CSV export. | Reporting requirements and export formats change. | Reporting / data-export component. |
| Executing full use case. | Order of load → update → save → notify. | **Application service** or appropriate orchestrating handler. |

This table is a **design hypothesis**; read callers, data, and actual requirements before extracting. For example, a separate **CompletionPolicy** is only helpful if completion rules genuinely vary or have a dedicated contract; if rules are fixed and bound to Enrollment, pushing them into another class can obscure clarity.

### 5.1. A Sensible Split: Domain Holds Invariants, Application Orchestrates I/O

Keep **Enrollment** as in Section 4, moving load/save and notification emission out of the domain object:

~~~typescript
interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment>;
  save(enrollment: Enrollment): Promise<void>;
}

interface CompletionNotifier {
  notifyCompletion(enrollmentId: string): Promise<void>;
}

class EnrollmentApplicationService {
  constructor(
    private readonly repository: EnrollmentRepository,
    private readonly notifier: CompletionNotifier
  ) {}

  async completeLesson(
    enrollmentId: string,
    lessonId: string
  ): Promise<void> {
    const enrollment = await this.repository.findById(enrollmentId);
    const previousStatus = enrollment.getStatus();

    enrollment.completeLesson(lessonId);
    await this.repository.save(enrollment);

    if (
      previousStatus !== "COMPLETED" &&
      enrollment.getStatus() === "COMPLETED"
    ) {
      await this.notifier.notifyCompletion(enrollment.id);
    }
  }
}
~~~

In this example:

- **Enrollment** decides which lessons are valid and when completion happens; the application **does not recalculate** completion conditions.
- **EnrollmentRepository** carries persistence responsibility; **CompletionNotifier** carries notification responsibility.
- **EnrollmentApplicationService** orchestrates one use case and I/O ordering, without owning progress rules.
- Class count increased **for a clear reason**: domain, storage, notification, and orchestration genuinely change for different requirements.

The snippet illustrates responsibility boundaries and **does not solve all concurrency conditions**. In a real system, two processes could load the same Enrollment version and overwrite each other's progress; version control, transactions, or suitable mechanisms are needed. Succeeding at saving while failing to notify may require retries/outbox; repeated application handling needs deduplication against duplicate emails if required. **Splitting classes does not automatically solve consistency and reliability.**

### 5.2. There Is No Rule "One Service per Method"

Turning **progressPercent**, **hasCompleted**, and **getStatus** into three separate services usually forces API consumers to hold three extra objects without improving state protection. Conversely, **CompletionNotifier** has an independent responsibility because changing email providers should not require editing **Enrollment.completeLesson**.

Consider the **relationship between behavior and data**:

~~~mermaid
flowchart LR
  A["Enrollment\nState and invariants"] -->|changes state| B["EnrollmentApplicationService\nUse-case orchestration"]
  B -->|save| C["EnrollmentRepository\nPersistence"]
  B -->|notify| D["CompletionNotifier\nNotifications"]
~~~

Arrows in the diagram show **communication roles and conceptual sequence**, not exact code-dependency direction: in the sample code, the application service **calls** Enrollment and the I/O ports. Orchestration depends on domain behavior and integration contracts, while the domain class does not depend on the email sender or SQL.

## 6. Finding Class-Splitting Boundaries via Evidence, Not Line Counting

Before **Extract Class**, investigate four questions:

1. **Who owns state and invariants?** Which methods must work together so data always stays valid?
2. **Which parts change together?** Which behavior groups are impacted by the same decision, and which change independently?
3. **Are current dependencies reasonable?** Does the class know web, DB, email details, or many modules outside its responsibility?
4. **If split, what more must callers know?** Do APIs and coordination rules become simpler, or increase steps callers must manually remember?

### 6.1. Building a Method–Data Matrix

A helpful manual tool is marking which method uses which field group:

| Method in EnrollmentManager | Progress state | SQL/ORM data | Email templates | Reporting config |
| --- | :---: | :---: | :---: | :---: |
| **completeLesson** | ✓ |  |  |  |
| **cancelEnrollment** | ✓ |  |  |  |
| **progressPercent** | ✓ |  |  |  |
| **loadEnrollmentFromSql** | ✓ | ✓ |  |  |
| **saveEnrollmentToSql** | ✓ | ✓ |  |  |
| **renderCompletionEmailHtml** | ✓ |  | ✓ |  |
| **exportMonthlyEnrollmentCsv** |  | ✓ |  | ✓ |

The table suggests clusters tied to **domain state**, **persistence**, **notifications**, and **reporting**. However, a column with checkmarks does not automatically become a class. Check:

- Does a method merely **read** progress to present it, or does it **decide** progress policy?
- Is SQL a well-hidden implementation detail, or has it leaked into the entity?
- Does the method cluster have an **independent contract and lifecycle**?
- After splitting, will classes have to exchange a slew of private fields via getters/setters?

If a group of methods shares the same invariants and deep internal data, keeping them close usually lowers risk compared to scattering them.

### 6.2. Building a "Reasons to Change" Matrix

Try three representative requests:

| Request | Progress rules | Persistence | Notifications | Reporting |
| --- | :---: | :---: | :---: | :---: |
| Add passing-score requirement for completion. | Changes | Schema may change if needed | Content may change | Report columns may change |
| Switch email provider. | No | No | Changes | No |
| Change report format from CSV to XLSX. | No | Query may be adjusted | No | Changes |

The first request may cause **multiple teams** to make edits because multiple legitimate output artifacts must reflect the new rule. That **does not prove Shotgun Surgery on its own**. Distinguish where the **progress decision is redefined** from places that merely transform or display the result.

The second request is strong evidence that email-sending code should be independent of Enrollment invariants: switching SMTP/providers is unrelated to lesson completion criteria.

### 6.3. Which Evidence to Prioritize?

| Source | How to use | Limitations |
| --- | --- | --- |
| **Git/PR history** | Look at groups of methods/files changing for the same request, reason, and bugs. | Co-changes from renames, formatting, or releases can create false signals. |
| **Existing tests** | Inspect behavioral boundaries, which invariants are protected, and which actions require heavy setup. | High coverage does not guarantee sufficient assertions or accurate specs. |
| **Call graph / dependency graph** | See who calls whom, which classes know too many peripheral details, and dependency direction. | Dynamic calls / DI may not show up completely in static graphs. |
| **Method–field matrix** | See behavior clusters sharing data and parts with little interaction. | Accessing the same field does not prove shared responsibility; calling a getter also counts as access. |
| **Bug reports / incidents** | Find mismatches caused by scattered invariants or edits in one spot breaking another. | A single incident does not reflect a long-term trend. |
| **Discussions with domain experts** | Verify what constitutes a business decision, who may change it, and whether variants exist. | Must cross-check against running code, tests, contracts, and docs. |
| **Churn, coupling, cohesion metrics** | Locate classes worthy of investigation priority and track changes over time. | No single threshold applies across all projects or architectures. |

**Note:** do not automatically infer that two methods "changing in the same commit" share a responsibility. A large pull request may update multiple components for one new feature. Read the **cause**, not just occurrence counts.

## 7. Using Metrics for Their Intended Purpose

Static analysis tools can report **LOC**, **method count**, **weighted methods per class (WMC)**, **lack of cohesion of methods (LCOM)**, **coupling between objects (CBO)**, or **response for a class (RFC)**. They help locate places to read closely, without replacing a responsibility model.

| Metric | Can suggest | Cannot conclude alone |
| --- | --- | --- |
| **LOC / method count** | Class has a large code footprint worth spending time reviewing. | Class holds multiple responsibilities or must be split immediately. |
| **WMC** | Total method complexity per tool formula, helping prioritize difficult areas. | That the complexity is a design flaw rather than business requirements. |
| **LCOM / cohesion proxy** | Methods using very different fields may suggest responsibility clusters. | That a specific LCOM value justifies splitting; LCOM variants yield different numbers. |
| **CBO / fan-out** | Class knows many dependency types, risking hard testing or editing. | That an orchestration layer having high fan-out is automatically wrong. |
| **RFC** | One message to an object can trigger many operations, suggesting a wide behavior surface. | That calling many methods always equals low cohesion. |
| **Churn and co-change** | Spots changing often or requiring frequent coordinated edits. | That change history always reflects proper design boundaries. |
| **Class count and call depth post-refactor** | Detects risk of fragmentation, hopping across many files, and higher navigation cost. | That fewer classes is always better, regardless of architecture. |

If after splitting, the original class's LOC drops by 70% while **LCOM**, circular dependencies, mocks in tests, and edit points for a single policy increase, the design may not have improved.

Track additional metrics **tied to real work**: which decision points a change request must touch, how many file hops are needed to trace a rule, how many test suites are required, and how many changes were missed in prior PRs. Read these numbers alongside business context, not as mechanical scorecards.

## 8. Balancing Extract Class, Move Method, and Keeping Intact

Do not rigidly map "Large Class → Extract Class." Look at the **root cause supported by evidence**:

| Situation | Options worth considering | Avoid |
| --- | --- | --- |
| Class has many methods jointly guarding one lifecycle and invariants. | **Keep together**, improve names, organize meaningful private helpers, add boundary tests. | Creating a class per operation and letting them mutate state directly. |
| One class handles domain rules while also running SQL and sending emails. | Separate **domain behavior**, **repository**, and **notification port/adapter** per confirmed responsibilities. | Moving invariants into external services leaving the entity with only getters/setters. |
| Multiple field/method groups interact very little and change independently. | **Extract Class**, moving related data and behavior together. | Moving methods only, leaving data on the old class and adding public getters. |
| One method mainly uses another object's data and decides its rules. | **Move Method** to the right owner, or an appropriate domain service. | Moving I/O orchestration into an entity just because Feature Envy appeared. |
| Policy variants genuinely behave differently in production. | Policy/Strategy or per-variant modules if easy to test and extend. | Multi-layer registries/factories for unconfirmed future variants. |
| Class is long due to a unified algorithm or auto-generated code. | Keep suitable structure, improve readability/verification or fix generator. | Breaking apart tightly coupled algorithm steps just for an LOC threshold. |
| One policy change forces editing many small classes independently deciding the same condition. | Consolidate **decisions** to a single source, letting other places consume results. | Dumping all presentation and I/O into a new God Class. |

### 8.1. True Extract Class Must Move Responsibility

A refactoring that only **moves code** may not separate responsibilities. For example:

~~~typescript
class Enrollment {
  private readonly helper = new ProgressHelper(this);

  getProgress(): number {
    return this.helper.compute();
  }

  // Many getters so ProgressHelper can pull internal state itself...
}
~~~

If **ProgressHelper** must call a string of getters on Enrollment while Enrollment still needs to know too much about how the helper works, we have created an indirection layer where **data ownership did not change**. **Extract Class** is meaningful when the data and behavior genuinely form a distinct concept with a clear contract that can change relatively independently.

In some systems, **ProgressPolicy** can be a distinct concept because completion conditions depend on course, curriculum, effective dates, and certificates. In that case, model both the **data sources and variants** of the policy rather than simply moving the percentage division into a new class.

### 8.2. Do Not Sever Operations That Must Be Atomic

Suppose inventory state requires **checking stock and subtracting stock** as a consistent operation. Splitting them into two freely callable services:

~~~text
InventoryCheckService.hasEnough(sku, qty)
InventoryUpdateService.subtract(sku, qty)
~~~

allows two requests to both see "enough stock" and both subtract; checking and updating are no longer guaranteed atomic. Structural changes do not replace transactions, optimistic locking, or suitable consistency coordination mechanisms.

A good boundary protects **invariants across all execution paths**, including errors and concurrency. Removing checks or breaking atomicity cannot be called "simplifying the class."

## 9. Refactoring Workflow Without Chasing Line Counts

### Step 1 — Pick a Concrete Change That Is Currently Painful

For example: "Change the rule so learners complete a course at 80% of required lessons," or "Switch completion-email provider." These two requirements affect **two different types of responsibilities**; they help show whether current boundaries fit.

### Step 2 — Read Methods and Callers Before Grouping

Note which public methods callers use, where state is read/written, what side effects exist, and which parts require execution ordering. Understand **how the current API is used** so moving methods does not accidentally alter behavior or break contracts.

### Step 3 — Map Invariants and Reasons to Change

Group methods by **true responsibility**, data/invariants, and the events that make them change. Find groups extractable with clear contracts. Form a counter-hypothesis: **"If kept together, what is genuinely difficult?"**

### Step 4 — Protect Existing Behavior

If specs are missing, write **characterization tests** for observed cases; if requirements are confirmed, write tests for invariants and boundary conditions. For the illustrative Enrollment, key cases include:

- Lesson inside the course vs outside the course.
- Repeated completion calls while still ACTIVE.
- Transitioning to COMPLETED right when reaching required lesson count.
- No further progress after COMPLETED/CANCELLED.
- Cannot cancel an already COMPLETED enrollment.
- Progress cannot exceed 100% due to duplicate lessons.

### Step 5 — Execute the Smallest Step Addressing the Root Cause

If the issue is only unclear names and reading flow, **Rename/Extract Method** may suffice. If clear responsibility clusters exist, use **Extract Class/Move Method** and move data together with behavior. If an action merely calls one entity method, evaluate whether a handler is genuinely needed in the architecture.

### Step 6 — Verify Results Using the Same Change Scenarios

Re-test the two requests from Step 1. After refactoring, does changing progress policy require editing the email provider? Does switching email providers alter Enrollment invariants? How many files must a reader open to understand completion conditions? Are state and consistency tests still green?

Refactoring succeeds when **the cost of implementing real changes drops** and invariants stay protected; a shorter original class is merely a possible side effect.

## 10. Testing Before and After Splitting Classes

For the Enrollment example in Section 4, the following tests show that responsibilities and invariants can be tested directly on the entity:

~~~typescript
// Example using Jest or Vitest.
describe("Enrollment invariant", () => {
  it("moves to completed only when all required lessons are done", () => {
    const enrollment = new Enrollment(
      "enr-1", "course-1", ["lesson-a", "lesson-b"]
    );

    enrollment.completeLesson("lesson-a");
    expect(enrollment.getStatus()).toBe("ACTIVE");
    expect(enrollment.progressPercent()).toBe(50);

    enrollment.completeLesson("lesson-a"); // Repeated call
    expect(enrollment.progressPercent()).toBe(50);

    enrollment.completeLesson("lesson-b");
    expect(enrollment.getStatus()).toBe("COMPLETED");
    expect(enrollment.progressPercent()).toBe(100);
  });

  it("rejects lessons outside the enrollment", () => {
    const enrollment = new Enrollment(
      "enr-2", "course-1", ["lesson-a"]
    );
    expect(() => enrollment.completeLesson("other"))
      .toThrow("Lesson not part of this enrollment");
    expect(enrollment.progressPercent()).toBe(0);
  });

  it("does not permit changes after cancellation", () => {
    const enrollment = new Enrollment(
      "enr-3", "course-1", ["lesson-a"]
    );
    enrollment.cancel();

    expect(enrollment.getStatus()).toBe("CANCELLED");
    expect(() => enrollment.completeLesson("lesson-a"))
      .toThrow("Enrollment is not active");
  });

  it("does not permit cancelling a completed enrollment", () => {
    const enrollment = new Enrollment(
      "enr-4", "course-1", ["lesson-a"]
    );
    enrollment.completeLesson("lesson-a");

    expect(() => enrollment.cancel())
      .toThrow("Enrollment is not active");
  });
});
~~~

In a real implementation, the tests above must be supplemented for repository reloading, concurrent write handling, and notifications if those requirements exist. These unit tests illustrate **local invariants**; they do not prove distributed safety or email reliability.

### 10.1. Warning Signs After Refactoring Tests

- A simple behavioral test that previously needed one entity now needs **8 mocks** because the policy was split across cross-dependent helpers.
- Testing completion requires knowing to call **validate → update progress → update status** in exact order; skipping a step yields invalid state.
- One module's tests break because an interface unrelated to its responsibility changed.
- The same policy is asserted by multiple tests while its execution is scattered across many classes.

These signals alone are not conclusive. An integration use-case test may legitimately require multiple components per architecture. Distinguish **mocks due to real I/O boundaries** from **mocks due to pass-through classes holding no decisions**.

## 11. Decision-Making Scenarios in Code Review

### Scenario A — 500-Line Entity, One Coherent Lifecycle

**Observation:** **Invoice** has many methods updating invoice lines, adjusting taxes, confirming, and cancelling. They use the same state and must always protect a set of accounting invariants. Related requests usually cause several methods to change together.

**Hypothesis:** the class is large because the domain has many valid rules, not necessarily from mixing responsibilities. Naming, private helper organization, and tests can be improved. Splitting into **TaxSetter**, **InvoiceStatusSetter**, and **InvoiceLineSetter** solely for LOC risks breaking encapsulation. Only if tax policy has an independent owner and lifecycle should a dedicated **TaxPolicy** be considered.

### Scenario B — God Class Under 300 Lines

**Observation:** **CustomerProfileManager** has methods: update info, check installment purchase limit, build HTML emails, and call the SMS system. Change history shows template edits often conflict with credit-limit rule edits.

**Hypothesis:** the class is carrying multiple responsibilities despite not being very long. There is justification for separating the credit-limit policy from notification adapters while keeping profile management and invariants in the right place. No need to create a separate class for each personal-data field.

### Scenario C — "One Service per Operation" After Refactoring

**Observation:** **CourseProgressService** was split into **ProgressGetService**, **ProgressIncrementService**, **ProgressValidateService**, and **ProgressStatusUpdateService**. To complete a lesson, callers must invoke all three write services in order.

**Risk:** new callers may skip validation or status updates, leading to 100% progress while status remains ACTIVE. Place a single **completeLesson** operation as the invariant-protecting boundary. Use-case classes should only orchestrate or call that contract, not duplicate policies.

### Scenario D — Small Class Serving Justified Architecture

**Observation:** a project has a **ProcessRefundHandler** around 30 lines. It opens a transaction, loads the order, asks the entity to apply refund rules, saves, emits an event, and checks permissions; each step has a clear contract.

**Assessment:** small yet **has an independent orchestration responsibility**, aiding use-case testing and holding transaction boundaries. No need to merge the handler into the entity just to lower class counts. Line count does not measure a class's value.

### Scenario E — Moving Methods While Leaving Data Behind

**Observation:** pricing methods were extracted from **Order** into **PricingHelper**, yet PricingHelper needs 20 getters from Order and recalculates totals across multiple steps.

**Risk:** data and behavioral responsibilities were pulled apart, inducing **Feature Envy** and complex dependency paths. Verify whether **PriceQuote** or **PricingPolicy** is an independent domain concept with clear inputs/outputs, or whether the behavior belongs on Order. Split only when a meaningful boundary is found.

## 12. Self-Check Exercises

### Exercise 1 — Splitting a 700-Line Class

A **Schedule** class is 700 lines due to handling class schedules, time slots, schedule conflicts, and recurring schedules. Every method participates in upholding the non-overlapping session invariant; tests are thorough, and the team edits according to one scheduling specification.

**Question:** should you start by splitting every method into a class under 50 lines?

**Hint:** insufficient evidence. First look for genuine independent concepts such as **RecurrenceRule** or **TimeSlot** if they carry distinct behaviors/invariants. Otherwise, keep one cohesive class and improve naming, layout, private helpers, and tests. Responsibility scope matters more than line count.

### Exercise 2 — A Class Both Calculating Prices and Sending Emails

**OrderManager** is 220 lines, containing **calculateTotal**, **applyCoupon**, **renderEmail**, and **sendEmail**. Email UI changes are usually unrelated to pricing policies.

**Question:** why is there justification to split even though the class is not huge?

**Hint:** pricing policies and notification mechanisms have two different reasons to change. A pricing-owning module and a clearly contracted notification adapter can reduce coupling. There is no need to create a class for each addition inside **calculateTotal**.

### Exercise 3 — Three Short Services Exposing Data

After splitting **Enrollment**, external services must call **setStatus**, **setCompletedCount**, and **setRequiredCount**. Retrying a request makes **completedCount** exceed **requiredCount**.

**Question:** what did the design lose, and which technique should be revisited?

**Hint:** invariants leaked outside a controlled boundary. Bring completion behavior into an entity/aggregate or single consistent state owner; restrict setters, provide domain-meaningful APIs, and test repeated calls and write contention.

### Exercise 4 — When Is a Small Class Reasonable?

A **SendCertificateEmail** handler is only 25 lines, handling retries, selecting notification language, and calling the email service. A PR proposes merging it into **Enrollment** because it has "too few lines."

**Question:** would you approve?

**Hint:** do not decide based on size alone. Email delivery has independent dependencies and operational lifecycles. Keeping the handler/adapter independent lets you swap providers or retries without affecting Enrollment rules; inspect naming, contract, and actual responsibility.

### Exercise 5 — Pretty Before/After Metrics

After refactoring, the original class dropped from 900 to 150 lines; total classes rose from 3 to 25. One small change requires editing 9 classes, mocks in tests tripled, and circular dependencies occur frequently.

**Question:** what must you conclude?

**Hint:** lowering LOC on one class is not enough to prove success. The remaining signals suggest fragmentation and rising coupling; measure with the same change scenario, responsibility map, invariant owners, and call flows. Some classes may need to be merged back along shared responsibilities or pass-through classes eliminated.

### Exercise 6 — Multiple Files Changed Is Not Always Shotgun Surgery

Changing course completion rules required editing policy, reporting, one screen, and docs. Someone suggests merging everything into **CompletionGodService** so "each request only edits one file."

**Question:** what does this file-counting approach miss?

**Hint:** each file may need legitimate changes for display, description, or storage differences. The problem only arises when **the same business decision is redefined in multiple places**. Keep one authoritative policy source, while other channels consume results and render according to their own responsibilities.

## 13. Large Class Diagnostic Note Template

In code reviews, the following short table can be used before proposing **Extract Class**:

| Field | Required note |
| --- | --- |
| **Symptom** | Which class is large? How many methods/fields/dependencies? Where is maintenance hard? |
| **Change scenario** | Which concrete request makes editing the class hard or error-prone? |
| **Invariants & shared data** | Which methods must jointly preserve valid state? |
| **Responsibility groups** | What reason to change, decision source, and owner does each group have? |
| **Evidence** | What do tests, past PRs, bug history, coupling/cohesion, and call graphs indicate? |
| **Alternative hypothesis** | Could the class be long due to a unified problem or tightly knit algorithm? |
| **Approach** | Keep intact, improve methods, split data + behavior, or separate I/O? |
| **Cost of approach** | How many dependencies, classes, factories, getters, mocks, and file hops are added? |
| **Behavior protection** | Which tests guard key invariants, I/O ordering, errors, and concurrency? |
| **Success criteria** | Requests of the same kind are easier to edit; policy has a clear source; no circular dependencies or invalid states introduced. |

## Takeaways

- **Large Class** is a signal to evaluate, not a mandatory line-count limit. One large yet cohesive class can be better than many tiny mutually dependent classes.
- **SRP speaks of reasons to change and responsibility ownership**, not a demand for one method or one operation per class.
- **Keeping data and behavior guarding the same invariants close together** prevents state corruption; splitting classes solely to lower LOC can break these boundaries.
- **Extract Class is valuable when independent concepts, data, and contracts are found**. Separate orchestration/I/O when they have different reasons to change than the domain, without turning every helper into a class.
- **Metrics, change history, tests, and context** support diagnosis. Evaluate refactorings by the cost of implementing a real change and preserving behavior—not merely shorter classes.
