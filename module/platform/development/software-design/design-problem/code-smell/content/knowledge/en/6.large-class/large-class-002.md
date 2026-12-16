# Analyzing Field and Method Groups Commonly Used Together

## Lesson Objectives

A class with many fields and methods can be a sign of **Large Class**. However, line counts, field counts, or method counts alone do not indicate whether the class has taken on multiple responsibilities. A more valuable question is: **which methods typically read and mutate the same group of state, and do those groups represent independent business responsibilities?**

In the **Large Class** chapter, we learn how to map **field–method** relationships, find cohesive clusters, and then verify whether they are suitable for extraction into separate objects or services.

This lesson sits within the scope of identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to evaluate responsibility and maintainability. Splitting a class should only be decided after examining context, tests, change history, and meaningful metrics.

After this lesson, you will be able to:

- Distinguish **fields genuinely used together** from **fields that happen to appear together** due to constructors, serializers, or utility methods.
- Build a **field–method access matrix**, distinguishing reads, writes, and indirect calls.
- Identify groups of methods centered around a set of state and business invariants.
- Combine callers, change history, tests, and cohesion metrics to confirm or refute a Large Class hypothesis.
- Choose boundaries for `Extract Class`, `Extract Function`, or keeping the class intact while protecting contracts during refactoring.

## 1. Why Analyze Field–Method Groups?

Suppose a `CourseEnrollment` class manages enrollment status, calculates tuition fees, and composes notifications. If we only read the class name and see many methods, we might hastily propose splitting it into three classes. But that skips important questions:

- Which fields are **shared by methods to protect an invariant**?
- Are any fields used by **multiple groups** because they represent identity data or core state?
- Do the methods actually change for **different business reasons**?
- Does a method merely **present data** or map a DTO, touching many fields without owning any rules?
- If a group of methods is moved to a new class, must state also move, creating bidirectional links or exposing public setters?

A field–method relationship graph helps us clearly see **internal cohesion within the class**. However, the graph only describes **who uses which data**; it does not conclude by itself **who should own that data**.

### Distinguishing Key Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Cohesion** | Do methods and state serve the same responsibility? | Methods update `status` and `enrolledAt` under the same enrollment rules |
| **Coupling** | How much does one group need to know about or call other groups? | Notification directly accesses all payment state |
| **Invariant** | What must always remain true when state changes? | Only record payment for an eligible registration |
| **Reason to change** | What requirement forces edits to a method or field? | Discount policy differs from email content |
| **Ownership** | Which component has the authority to validate and update state? | Enrollment lifecycle manages transition from `DRAFT` to `ENROLLED` |

**A large class with a tightly bound set of invariants can still be a reasonable design.** Conversely, a small class can still mix multiple responsibilities if independent state groups are unnecessarily combined.

## 2. Example: A Class Containing Three Responsibility Groups

Consider an abridged TypeScript version. Its purpose is to show relationships between methods and fields; the code does not include all validation, persistence, concurrency, or integration needed in a production system.

```ts
type EnrollmentStatus = "DRAFT" | "ENROLLED" | "CANCELLED";

class CourseEnrollment {
  constructor(
    readonly studentId: string,
    readonly courseId: string,
    private status: EnrollmentStatus,
    private enrolledAt: Date | null,
    private baseFeeVnd: number,
    private discountPercent: number,
    private paidAmountVnd: number | null,
    private recipientEmail: string,
    private noticeTemplate: string,
    private lastNoticeAt: Date | null
  ) {}

  confirm(now: Date): void {
    if (this.status !== "DRAFT") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "ENROLLED";
    this.enrolledAt = now;
  }

  cancel(): void {
    if (this.status !== "ENROLLED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CANCELLED";
  }

  calculatePayableVnd(): number {
    return Math.round(
      this.baseFeeVnd * (100 - this.discountPercent) / 100
    );
  }

  recordPayment(amountVnd: number): void {
    if (this.status !== "ENROLLED") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.paidAmountVnd = amountVnd;
  }

  buildNotice(): { to: string; subject: string } {
    return {
      to: this.recipientEmail,
      subject: this.noticeTemplate + ": " + this.status
    };
  }

  markNotified(now: Date): void {
    this.lastNoticeAt = now;
  }

  receiptSummary() {
    return {
      status: this.status,
      amountVnd: this.paidAmountVnd,
      recipientEmail: this.recipientEmail
    };
  }
}
```

The class can be preliminarily divided into **preliminary areas of concern**:

1. **Enrollment lifecycle:** `status`, `enrolledAt`, `confirm()`, `cancel()`.
2. **Tuition and payment:** `baseFeeVnd`, `discountPercent`, `paidAmountVnd`, `calculatePayableVnd()`, `recordPayment()`.
3. **Notifications:** `recipientEmail`, `noticeTemplate`, `lastNoticeAt`, `buildNotice()`, `markNotified()`.

`recordPayment()` also reads `status`; `buildNotice()` and `receiptSummary()` read data outside their own group. These are **connecting edges between clusters** that must be investigated rather than erased merely by moving methods to another file.

## 3. Building a Field–Method Access Matrix

Build a table where **each row is a method** and **each column is a field**. Notation:

- **R:** reads value, including use in conditionals.
- **W:** writes value.
- **R/W:** both reads and writes.
- **–:** no direct access in the method body.

The table below examines only business methods in the example; constructors and serializer operations are temporarily excluded from the measurement to avoid obscuring the structure.

| Method | `status` | `enrolledAt` | `baseFeeVnd` | `discountPercent` | `paidAmountVnd` | `recipientEmail` | `noticeTemplate` | `lastNoticeAt` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `confirm` | R/W | W | – | – | – | – | – | – |
| `cancel` | R/W | – | – | – | – | – | – | – |
| `calculatePayableVnd` | – | – | R | R | – | – | – | – |
| `recordPayment` | R | – | – | – | W | – | – | – |
| `buildNotice` | R | – | – | – | – | R | R | – |
| `markNotified` | – | – | – | – | – | – | – | W |
| `receiptSummary` | R | – | – | – | R | R | – | – |

From the matrix, **hypotheses** can be drawn:

- `confirm` and `cancel` both touch `status`: likely share the responsibility of managing state transitions.
- `calculatePayableVnd` uses only two pricing fields: a **relatively independent calculation group**.
- `buildNotice` and `markNotified` belong to the same "notification" concept, yet **share no fields** in the table. Semantics and call flows must be understood; you cannot rely solely on field-set intersection.
- `status` connects multiple methods: this may be a **core invariant** that other features need to reference; do not assume by default it is a "misplaced field."
- `receiptSummary` touches three groups: most likely a **data projection method for reporting/DTO**. It does not necessarily own all of those rules.

**Cluster identification is a hypothesis-generation step, not an automatic class-splitting algorithm.** Differently named fields can still jointly protect one invariant; conversely, a shared field does not guarantee methods share the same responsibility.

## 4. Visualizing as a Bipartite Graph

The matrix can be converted into a graph with two node types: **method** and **field**. An edge means a method reads or writes a field. The graph below selects only primary links for clarity:

```mermaid
flowchart LR
    subgraph M["Methods"]
      C["confirm"]
      X["cancel"]
      P["calculatePayableVnd"]
      RP["recordPayment"]
      N["buildNotice"]
      NN["markNotified"]
      S["receiptSummary"]
    end
    subgraph F["Fields"]
      ST["status"]
      EA["enrolledAt"]
      BF["baseFeeVnd"]
      DP["discountPercent"]
      PA["paidAmountVnd"]
      EM["recipientEmail"]
      NT["noticeTemplate"]
      LN["lastNoticeAt"]
    end
    C --- ST
    C --- EA
    X --- ST
    P --- BF
    P --- DP
    RP --- ST
    RP --- PA
    N --- ST
    N --- EM
    N --- NT
    NN --- LN
    S --- ST
    S --- PA
    S --- EM
```

When inspecting the graph, look for:

- **Dense regions:** several methods connecting to a set of related fields; potentially a responsibility to keep together.
- **Nearly isolated regions:** a group of methods reading/writing few fields from other groups; potential candidates for extraction.
- **Bridge fields:** a field like `status` may be used by multiple groups because it is core information.
- **Bridge methods:** a method like `receiptSummary` may read data from multiple groups to aggregate, without deciding policies.

You can build graphs and find clusters using static analysis tools, but you still must **cross-check business semantics, data ownership, and runtime dependencies**.

## 5. Reading Direct, Indirect, and External-System Access

In real code, searching for `this.field` or `fieldName` is only the first step. Some connections do not appear directly:

```ts
class EnrollmentFacade {
  private status: EnrollmentStatus = "DRAFT";

  isActive(): boolean {
    return this.status === "ENROLLED";
  }

  buildNotice(): string {
    // Reads status indirectly through a method.
    return this.isActive() ? "Welcome" : "Not active";
  }
}
```

Merely recording that `buildNotice()` uses no fields gives an inaccurate picture of **indirect data dependencies**. However, when building a matrix you should distinguish **direct access** from **access via call**: if every transitive dependency is counted as direct access, a single shared helper can make nearly every method look artificially "cohesive."

### A Sensible Tracing Process

1. Read fields and initialization sites, then find **read references** and **write references** using IDE tools or source search.
2. For methods calling helpers, record **method → method call edges**; only merge transitive effects when doing a dedicated analysis.
3. Check getters, setters, property accessors, inheritance, composition, and delegates.
4. Read state-mutation points: transactions, caches, event handlers, repositories, or adapters outside the class.
5. Inspect constructors, mappers, and serializers separately, as they may touch nearly every field just to load or export data.
6. Cross-check with tests and runtime flows, especially cases involving dynamic dispatch, reflection, dependency injection, or events.

An indirect access can still be an important dependency. However, **do not collapse every kind of access into a single cohesion score** when they carry different meanings.

## 6. Reading Clusters Through Invariants Rather Than Mere Similarity

A group of fields used together becomes meaningful when it jointly protects **a business invariant**. For example:

| Proposed group | Core fields | Rules to preserve | Open questions |
| --- | --- | --- | --- |
| Enrollment lifecycle | `status`, `enrolledAt` | No illegal state transitions; timestamps recorded consistently | Will `SUSPENDED`, `EXPIRED`, or reverse transitions be added? |
| Tuition calculation | `baseFeeVnd`, `discountPercent` | Payable amount matches confirmed policy and currency unit | How is rounding done; do prices vary by effective date? |
| Payment recording | `paidAmountVnd`, transaction ID if any | Do not record twice for the same transaction; do not mark paid when not actually confirmed | Who owns payment status? |
| Notification | `recipientEmail`, `noticeTemplate`, `lastNoticeAt` | Content and notification timing follow contract | Is tracking for retries, template versions, or opt-in needed? |

In the example, `calculatePayableVnd()` and `recordPayment()` are both tied to **money**, yet one performs a **calculation** while the other updates **payment state**. The two responsibilities may need to be separated differently once a gateway or reconciliation exists. Thus, **same data domain does not mean same lifecycle**.

Conversely, `confirm()` and `cancel()` both use `status` and jointly guard state transitions. Even though `cancel()` does not read `enrolledAt`, we still have a business reason to keep it close to the enrollment lifecycle.

### Ownership Verification Questions

- Who has **decision authority** over the field's value, and who merely **references** it?
- When a field changes, which methods must run together or inside the same transaction?
- Can the invariant be guaranteed inside a standalone object, or must multiple systems coordinate?
- Would moving the field to another class force the original location to call a chain of new getters/setters to do its work?
- Does a field link two groups because of a **truly shared rule**, or because the current design lets every component access it directly?

These questions determine safe splitting far better than "do two methods share a field?"

## 7. Combining Change History and Callers

The matrix only describes a **snapshot of the current structure**. To understand responsibilities, two more perspectives are needed: **which parts usually change together** and **who uses each functional group**.

### 7.1. Groups Changing Together

Suppose confirmed commit and ticket history shows:

- Tuition policy changes usually edit `calculatePayableVnd()` and pricing table tests.
- Enrollment status changes usually edit `confirm()`, `cancel()`, and transition tests.
- Email content changes usually edit `buildNotice()` and templates.
- No business requirement needed edits across all three groups simultaneously except during one large file move.

This is additional evidence that **reasons to change may be independent**, aligning with the **Single Responsibility Principle (SRP)** perspective.

However, if every pricing policy change obligatorily comes with a consistent state change and belongs to the same business entity, separating fields into two independent objects may **increase coordination cost**.

### 7.2. Caller Groups

| Hypothetical caller | Features used | Information needed |
| --- | --- | --- |
| Enrollment API | `confirm()`, `cancel()` | Status and transition rules |
| Pricing preview | `calculatePayableVnd()` | Estimated price and current policy |
| Payment handler | `recordPayment()` | Transaction outcome and recording conditions |
| Notification worker | `buildNotice()`, `markNotified()` | Email, template, sending history |
| Reporting job | `receiptSummary()` | Snapshot of confirmed data |

These are **hypothetical callers for illustration**, not trace results from a real repository. In a real project, you must verify from call sites, message handlers, routes, job schedules, and integrated systems.

If caller groups change independently yet all must depend on one giant class, a question regarding the **Interface Segregation Principle (ISP)** may also arise: should a client reading prices have to know about all notification and payment methods?

## 8. Connections That Easily Lead to False Conclusions

### Constructors "Use" Every Field

Constructors set all initial values. Including them in the graph like a regular business method gives **every field a common node**, creating the illusion that everything is cohesive. Analyze constructors separately: full initialization may be necessary, but it does not prove all rules belong in the same class.

### Serializers, Mappers, and `toJSON()`

A data-export method reads nearly every field because its job is to **present the full snapshot**. It can be a bridge method without being a reason to merge payment, enrollment, and notification policies into one responsibility.

### Shared Getters and Setters

If every method calls `getStatus()` or `setState()`, an indirect access graph can sprout a single "hub." This cohesion may be created by common accessors rather than reflecting shared business meaning.

### Read-Only, Immutable, or Identity Fields

`studentId` and `courseId` may be read by many methods while almost never changing. They can make all clusters appear connected even though they are only used to attach identifiers. Distinguish **shared identity fields** from **state updated to preserve invariants**.

### Methods Sharing No Fields Yet Belonging to One Rule

`buildNotice()` and `markNotified()` might share no fields yet belong to the same notification workflow. Relying solely on an access matrix will miss connections by **purpose and workflow**.

### Calling Many Methods on Another Object

A method primarily manipulating data of another object may suggest **Feature Envy**, but you cannot conclude the method should move solely from property access counts. Determine who owns the rule, and whether moving the method would pull I/O or infrastructure details into an entity.

## 9. Using Cohesion Metrics Cautiously

Some tools compute variants of **LCOM (Lack of Cohesion of Methods)** or **TCC/LCC (Tight/Loose Class Cohesion)** from field–method relationships.

| Metric or signal | Useful meaning | Limitations |
| --- | --- | --- |
| Method/field count, class length | Find candidates to read closely | Does not indicate responsibilities or split boundaries |
| **LCOM** variants | Estimate lack of cohesion based on shared fields or connected components | Many LCOM formulas exist; do not compare values without knowing the definition |
| **TCC/LCC** | Estimate ratio of method pairs connected directly/indirectly | Getters, constructors, and shared helpers can skew results |
| Component count in method–field graph | Suggests separate clusters | Data-separated groups may still share business invariants |
| **Change coupling** | Whether methods/files tend to change together | Bulk renames or reformatting can introduce noise |
| Access level to shared state | Highlights high-coordination hotspots | A shared field may be completely justified |
| Method fan-in/fan-out | Indicates impact surface and dependency count | Many callers do not necessarily mean poor design |

A simple example: if among three methods `A`, `B`, `C`, both `A` and `B` read `price` while `C` only writes `lastEmailSentAt`, we have two groups disconnected by fields. A cohesion measure might flag this as worth inspecting. Yet if `C` is the final step of a workflow protecting the same business state, **splitting or keeping** still requires behavioral analysis.

**Do not use an LCOM or line-count threshold as an absolute verdict.** Compare within the same language, formula, and conventions, and combine with tests, change history, and business ownership.

## 10. From Observed Clusters to Design Proposals

Once responsibility groups are confirmed, a structural option can be envisioned:

```mermaid
flowchart TD
    USE["Use case / Application service"]
    USE --> LIFE["Enrollment lifecycle"]
    USE --> PRICE["Enrollment pricing policy"]
    USE --> PAY["Payment record / payment port"]
    USE --> NOTICE["Notification composition / delivery port"]
    LIFE --> READ["Enrollment snapshot"]
    PRICE --> READ
    NOTICE --> READ
```

This is only an **option diagram**, not a mandate that the system must have exactly four classes. Splitting depends on state ownership, persisted data, transactions, access models, and API contracts.

### 10.1. Small Step: Extract Pure Calculations First

For the `calculatePayableVnd()` example, after confirming the current formula should remain unchanged during refactoring, it can be extracted:

```ts
type PricingTerms = Readonly<{
  baseFeeVnd: number;
  discountPercent: number;
}>;

function calculatePayableVnd(terms: PricingTerms): number {
  return Math.round(
    terms.baseFeeVnd * (100 - terms.discountPercent) / 100
  );
}

// Inside existing CourseEnrollment:
calculatePayableVnd(): number {
  return calculatePayableVnd({
    baseFeeVnd: this.baseFeeVnd,
    discountPercent: this.discountPercent
  });
}
```

These are **two snippets illustrating placement** (a function outside the class and a method inside the class), not a standalone pasteable TypeScript file. Extraction preserves the calculation while clarifying input data. It has not moved field ownership yet, because transferring state ownership requires further evidence.

Points to verify before using the formula in a real system include: currency unit, safe integers, valid discount range, rounding rules, and effective dates. If a new requirement adds validation or changes rounding, separate it into an **intentional business change** instead of mixing it into pure refactoring.

### 10.2. When Considering Extract Class

If both the matrix and other evidence show that the pricing group has relatively independent data, rules, and lifecycle, it can be moved to a dedicated object:

```ts
class EnrollmentPricing {
  constructor(
    readonly baseFeeVnd: number,
    readonly discountPercent: number
  ) {}

  payableVnd(): number {
    return Math.round(
      this.baseFeeVnd * (100 - this.discountPercent) / 100
    );
  }
}

class CourseEnrollment {
  constructor(
    readonly studentId: string,
    readonly courseId: string,
    private status: EnrollmentStatus,
    private pricing: EnrollmentPricing
  ) {}

  previewPayableVnd(): number {
    return this.pricing.payableVnd();
  }

  // Remaining lifecycle methods kept per confirmed design.
}
```

**This code illustrates the new boundary, not a complete replacement for the original class.** Moving fields into `EnrollmentPricing` requires handling constructor compatibility, database mapping, serializers, legacy callers, and existing records.

Adding a class is only better if it reduces **dependencies between reasons to change** or improves invariant protection. If every consumer must go through `CourseEnrollment.getPricing().setDiscountPercent()` to modify data still controlled by the outer class, we may just have added a wrapper layer.

### 10.3. When Not to Split Yet

The existing class can be kept if:

- States are numerous yet belong to one hard-to-split transactional invariant.
- All methods genuinely serve a single responsibility, even if the code is long.
- Splitting the class requires many public setters, circular dependencies, or distributed state updates.
- There is no need for independent change, or current testing/tracing works better with shared state.
- The hard-to-maintain part is a **Long Method** or complex algorithm solvable via `Extract Function` without transferring field ownership.

**Extract Class is not the inevitable outcome of a sparse matrix.**

## 11. Risks When Moving Fields and Methods

Refactoring a Large Class is usually more complex than extracting a pure function because **state** and **callers** are involved.

| Risk | Scenario | What to check |
| --- | --- | --- |
| Breaking invariants | Method updates `status` while new class still relies on old state | Who owns state transitions? Is there one consistent control point? |
| Duplicated state | Both original and extracted classes hold `paidAmountVnd` | Is there a single source of truth or multiple copies needing sync? |
| Changing side-effect order | Moving DB write out of transaction or changing event order | Before/after contract, failure path, transaction/outbox |
| Over-exposing API | Public setters added so extracted class can access fields | Can an immutable snapshot or meaningful operation be passed instead of raw setters? |
| Breaking clients | Callers invoke old methods, read fields via JSON/ORM | Are facades/forwarding and compatibility tests needed? |
| Bidirectional links | `Enrollment` knows `Pricing`, `Pricing` needs `Enrollment` | Are responsibility boundaries right; can needed data be passed in? |
| Lifecycle changes | State previously stored in one record is now stored separately | How are consistency, cache, migration, and concurrency locks ensured? |
| Local optimization | LCOM drops while cross-class calls surge | Do tests and actual maintenance metrics improve? |

An often safer option is to **keep the public API on the original class during a transition phase**, delegate to the new component, and only update confirmed callers when appropriate. However, do not keep a facade forever if it becomes a pointless pass-through class.

## 12. Verifying with Tests by Impact Scope

You must protect **business-confirmed current behavior** before moving fields or methods. If characterization tests reveal current behavior is buggy, separate fixing the bug from pure refactoring.

| Critical behavior | Recommended verification |
| --- | --- |
| Transition `DRAFT` → `ENROLLED` | Consistent status and enrollment timestamp; reject invalid states |
| Cancel enrollment | Disallow illegal state transitions; do not lose data that must be retained |
| Tuition calculation | Same inputs yield same results and rounding rules, including zero and boundaries |
| Record payment | Do not record in invalid state; idempotency/concurrency verified at right layer |
| Build and record notice | Content, recipient, timestamp, and duplicate handling adhere to contract |
| Generate receipt/DTO | Fields and return values remain compatible with callers |
| Save and load object | ORM/mapping/serialization still reconstructs full state, including legacy data |
| Failure path | Partial update failures do not leave unrecoverable state |

An illustrative test for the calculation part after extraction:

```ts
// Pseudocode: replace expect with the project's framework assertions.
expect(calculatePayableVnd({
  baseFeeVnd: 100_000,
  discountPercent: 10
})).toEqual(90_000);

expect(calculatePayableVnd({
  baseFeeVnd: 0,
  discountPercent: 10
})).toEqual(0);
```

These tests **only check the calculation**; they do not prove that separating the entire pricing and payment groups is safe. Storage, API compatibility, retry, and concurrency contention tests may be necessary if refactoring touches those boundaries.

### Post-Refactoring Indicators

Evaluate meaningful changes:

- Does changing a pricing policy still force edits to lifecycle or notification methods?
- Do pricing policy tests run independently of the DB and gateways?
- Do fields have clear owners, or do multiple classes still have direct write access?
- Have mutual dependencies—especially **circular dependencies and forwarding getters/setters**—increased noticeably?
- Have the originally recorded maintenance pain points been addressed?

Do not declare success simply because the original class shrank from 500 to 200 lines or LCOM moved in a "prettier" direction.

## 13. Practical Workflow for Analyzing a Large Class

You can use the following workflow in code reviews or design-improvement tickets:

1. **Identify a concrete pain point.** For example, "When tuition policy changes, the enrollment class and notification job are often affected" is clearer than "the class is too long."
2. **List relevant fields and methods.** Focus on members with behavior and state; mark constructors, mappers, getters, and serializers separately.
3. **Build an R/W matrix.** See which fields each method reads/writes; note important indirect calls as well.
4. **Sketch preliminary clusters.** Find method clusters sharing state and bridge methods/fields.
5. **Cross-check business semantics.** What invariant does each group protect; does it have an independent reason to change?
6. **Confirm callers and change history.** Who needs which features; do groups change together due to the domain or the current structure?
7. **Assess splitting risks.** Check transactions, concurrency, serializers, persistence, APIs, and shared state.
8. **Pick the smallest useful refactoring step.** Usually start from pure logic, then move state ownership if needed.
9. **Lock down behavior with tests.** Unit, integration, and contract tests suited to the change scope.
10. **Re-measure maintainability.** Check whether responsibility groups are clearer, dependencies fewer, and rule changes genuinely easier.

Note template for a proposal:

```text
Class: CourseEnrollment
Pain point when changing: ...
Observed field/method groups:
  - Lifecycle: ...
  - Pricing and payment: ...
  - Notifications: ...
Bridge fields/methods: ...
Invariants to preserve: ...
Evidence: R/W matrix, callers, commits, tests, docs ...
Unknowns: ...
Approach: Extract Function / Extract Class / keep as-is ...
Protective tests: ...
Evaluation criteria: ...
```

## 14. Exercise: Finding Clusters in a Student Account Class

A system has a `StudentAccount` class containing:

| Field | Meaning |
| --- | --- |
| `studentId` | Student identifier |
| `displayName` | Display name |
| `email` | Notification address |
| `passwordHash` | Authentication data |
| `lastLoginAt` | Most recent login timestamp |
| `loyaltyPoints` | Reward points |
| `loyaltyTier` | Customer tier |
| `preferredLanguage` | Notification language |

And these methods:

- `verifyPassword`: reads `passwordHash`.
- `recordLogin`: updates `lastLoginAt`.
- `addLoyaltyPoints`: reads/writes `loyaltyPoints` and may update `loyaltyTier`.
- `calculateLoyaltyBenefit`: reads `loyaltyPoints`, `loyaltyTier`.
- `renderWelcomeEmail`: reads `email`, `displayName`, `preferredLanguage`.
- `toPublicProfile`: reads `studentId`, `displayName`, `loyaltyTier`.
- `changePassword`: writes `passwordHash`.

Perform the following tasks:

1. Build a method–field matrix using R, W, and R/W notation.
2. Propose **possible clusters**: authentication, loyalty, notification, profile; identify at least one bridge method.
3. Explain why `toPublicProfile` reading multiple fields **does not prove** responsibilities must stay together.
4. Name two **invariants or contracts** you need to know before separating authentication and loyalty.
5. Propose one small independently testable refactoring and one case where **the class should remain intact**.
6. List checks to ensure clients consuming the public profile and login rules continue to work.

### Reference Hints

- `verifyPassword` and `changePassword` both use `passwordHash` and thus may belong to authentication, though hash handling, credentials, security policies, and update permissions must be checked.
- `addLoyaltyPoints` and `calculateLoyaltyBenefit` both use `loyaltyPoints` and `loyaltyTier`; tier-upgrade rules and effective timing need clarification.
- `renderWelcomeEmail` belongs to presentation/notification rules; it can read a snapshot of `displayName`, `email`, and `preferredLanguage` without owning the profile.
- `toPublicProfile` is a **projection/DTO method**, easily becoming a bridge across groups without being evidence to merge all state.
- `studentId` is a shared identifier; using it to glue all clusters together will cause the matrix to yield false conclusions.
- A small step could be extracting a pure benefit-calculation function **after locking down rules**; only extract an authentication class once credential lifecycle, persistence, APIs, and callers are understood.

**There is no single class-partitioning answer** based purely on a field–method list. A good proposal must state the **evidence, invariants, and dependency costs** of the chosen boundaries.

## 15. Takeaways

When seeing a large class, ask: **"Which methods commonly use the same group of fields, and does that cohesion reflect a business responsibility along with its invariants?"** The R/W matrix and bipartite graph help identify clusters; callers, change history, and tests help determine the true meaning of each cluster.

**Do not split a class because of line count, do not merge responsibilities because a field is shared, and do not treat cohesion metrics as final verdicts.** Refactoring brings value when data ownership is clearer, independent changes affect each other less, invariants remain protected, and maintainability genuinely improves.
