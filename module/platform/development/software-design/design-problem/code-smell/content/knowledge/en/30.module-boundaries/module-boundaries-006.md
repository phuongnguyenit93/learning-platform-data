# Inverting Dependencies or Splitting Contracts at Appropriate Boundaries

> **Chapter:** Module Boundaries  
> **Focus:** When a module depends directly on a specific database, framework, or provider, swapping implementations can force edits across multiple consumers. **Dependency Inversion** lets us place contracts on the policy/use-case side and have outer adapters implement them. When consumers need different capabilities, **splitting contracts/interfaces by capability** ensures each side depends only on what it actually uses. This lesson guides choosing between dependency inversion, interface segregation, or combining both; designing contracts semantically, controlling dependency direction, and verifying with contract/integration tests. The running example separates learning progress reporting from SQL, CSV/JSON, and email providers without creating unnecessary abstractions.

## Two Decisions at a Boundary: Dependency Inversion and Contract Splitting

These two techniques often work together yet answer two different questions:

- **Dependency Inversion:** Which concrete details does the policy/use-case module depend on? Can the policy module define a contract that outer details must implement?
- **Contract Splitting (Interface Segregation):** Does the current contract promise too many capabilities, forcing consumers to depend on or implement operations they do not need or support?

| Situation | Often-Appropriate Approach | Verification Question |
| --- | --- | --- |
| Domain/application imports a concrete ORM or SDK. | Dependency Inversion and Adapter. | Can the core call a semantic port without knowing the vendor? |
| Interface has read, write, delete, export, and notify; consumer only needs read. | Interface Segregation. | Which capability does the consumer actually need? |
| Core depends on an infrastructure-owned interface whose contract leaks SQL details. | Move the port to the policy/use-case side and make the contract semantic. | Who needs the capability and owns the promise? |
| Two providers have different APIs yet satisfy the same use case. | Shared port in application/domain and separate adapters. | Do both providers share the same semantics, errors, and postconditions? |
| A wide interface is split into small interfaces, yet the core still imports the SDK. | Both techniques are needed. | Have you both split capabilities and inverted the dependency? |
| A pure function has no external dependencies. | Neither an interface nor DI may be needed. | Is there any real substitutability or testability benefit? |

**Dependency Inversion does not mean every class must implement an interface.** It aims to keep high-level policies independent of low-level details. **Interface Segregation does not mean every method needs its own interface.** It aims for right-sized contracts for both consumers and implementations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish when **Dependency Inversion** is needed, when **Interface Segregation** is needed, and when both should work together.
2. Place ports/contracts on the policy or use-case side so source-code dependencies point inward toward meaningful abstractions.
3. Split an overly wide interface into consumer-aligned capabilities without creating fragmented interfaces.
4. Design adapters to translate database, file-format, or provider APIs/errors into internal contracts.
5. Specify contract inputs/outputs/errors, side effects, consistency, and ownership; prevent representations or SDK details from leaking across boundaries.
6. Verify dependency direction using import graphs, test doubles, contract tests, and integration tests.
7. Apply these ideas to module boundaries and change axes while avoiding **God Modules, SharedUtils, circular dependencies, distributed monoliths**, and over-fragmentation.

## 1. What Is a Module Boundary?

A module is a part of the system with sufficiently clear **responsibilities, data, and usage contracts** so the rest of the system can interact with it without knowing internal details. A module can take many forms:

- A package or namespace inside a monolith.
- An internal library with a public API.
- A bounded context in a domain model.
- A service with API/event contracts and its own deployment lifecycle.
- A frontend module or worker with clear ownership.

A **boundary** defines:

- Who owns the data and invariants?
- Which business decisions are made here?
- Which operations are consumers allowed to call?
- Which information is public, and which details stay hidden?
- How are errors, transactions, consistency, and versioning defined?
- Which modules are allowed to depend on which other modules?

A folder named `analytics` is not necessarily a well-bounded module if external files still access its database models, private helpers, and internal state. Conversely, a small package with an explicit public API and encapsulated implementation can already be a useful boundary.

### 1.1. Boundaries Do Not Mean Microservices

A boundary can exist **inside a single process**. You do not need a network, deployment pipeline, or message broker to apply encapsulation principles. Starting with package/module boundaries in a monolith is usually easier to refactor and verify.

Splitting into independent services adds costs: network failures, latency, retries, observability, data ownership, distributed transactions, versioning, and operations. Split deployments only when there is a real need for scaling, isolation, ownership, or release cadence.

### 1.2. A Boundary Is Not Just an Abstraction Layer

An interface does not create a boundary if consumers still receive concrete objects, read internal fields, or rely on implementation-specific errors. A boundary requires **respected contracts** at both compile time and runtime.

## 2. Why Boundaries Relate to Code Smells

Weak boundaries frequently cause one place to change for many reasons or a single rule to be copied across many places.

| Code Smell | Relationship to Module Boundaries | Question to Ask |
| --- | --- | --- |
| **Divergent Change** | One module receives multiple independent reasons to change. | Which parts should have different owners? |
| **Shotgun Surgery** | One rule is scattered across multiple modules. | Is there a single owner for this decision? |
| **Feature Envy** | A module uses a lot of another module's internal data/logic. | Is the method on the wrong owner, or is the contract too low-level? |
| **Inappropriate Intimacy** | Two modules know too much of each other's internal structure. | Can this be replaced by a business-meaningful API? |
| **Duplicate Code** | The same rule/knowledge is duplicated. | Is this one source of knowledge or two independent policies? |
| **Large Class** | A class/module bundles multiple responsibilities. | Do the behavior groups share the same invariants and reasons to change? |
| **Middle Man** | Too many wrappers merely forward calls. | Does the boundary actually hide or translate anything? |
| **Speculative Generality** | Creating boundaries/plugins/hierarchies for unvalidated variations. | Is there a real consumer or change axis? |

Encountering a smell does not mean you must create a new module. Sometimes **Move Method** or a pure function is enough; sometimes the contract must change; sometimes the current structure should stay because the parts truly belong to one responsibility.

## 3. Finding Boundaries by Reasons to Change

Start from changes that have already happened, not from an idealized architecture diagram.

### 3.1. Identifying Change Axes

A change axis is a cluster of reasons why part of the code changes. In a learning reporting system, we can observe:

| Change Axis | Typical Changes | Related Code Group |
| --- | --- | --- |
| KPI definition | How completion rate is aggregated, rounding, zero-lesson edge cases. | Domain calculation/policy. |
| Data source | Schema, indexes, queries, pagination, mapping. | Repository/persistence adapter. |
| File contract | CSV delimiter, JSON schema, encoding, filename. | Serializer/export adapter. |
| Notification | Email provider, retries, rate limits, delivery status. | Notification integration. |
| Presentation | Subject, copy, locale, layout. | Presenter/template. |
| API contract | Endpoints, auth, response DTOs, compatibility. | Inbound adapter/API. |

If a single class is edited across all of these groups, there are signs of **Divergent Change**. If one KPI rule must be edited across all consumers, there are signs of **Shotgun Surgery**.

### 3.2. Evidence to Collect

- Recent PRs/commits and the rationale behind each PR.
- People or teams accountable for the requirements.
- Methods, fields, and dependencies used together.
- Invariants that must hold during operations.
- Call graphs and dependency graphs.
- Which tests change when one responsibility changes.
- Bugs caused by copies of the same rule drifting out of sync.

**Co-change is only a signal.** Two files that frequently change together might simply implement one contract; two files that rarely change together might still share one domain invariant. Read the change content and ask why they changed.

### 3.3. Ownership Map

Before splitting, write down clearly:

| Question | Example |
| --- | --- |
| Who decides the rule? | Product/domain owner defines completion rate. |
| Who owns the data? | Progress repository owns storage queries/mapping. |
| Who consumes the result? | Dashboard, CSV export, email report. |
| Who owns side effects? | Mail gateway owns delivery; storage adapter owns persistence. |
| Who enforces invariants? | Domain object or policy matching the responsibility. |

A module can have multiple consumers while still having one owner of the decision. **A consumer does not become an owner merely because it needs the data.**

## 4. Cohesion and Coupling

These two concepts help evaluate boundaries:

- **Cohesion:** are the elements inside a module closely aligned in responsibility, data, and reasons to change to a reasonable degree?
- **Coupling:** how many details or decisions of another module does a module depend on, and how strong is that dependency?

The goal is not zero coupling. Modules must collaborate for the system to work. The goal is **intentional coupling through stable contracts**, not accidental dependency on representation.

### 4.1. Low Cohesion Example

A `LearningPlatformTools` class has:

- `calculateCompletionRate`
- `loadProgressRows`
- `renderCsv`
- `sendEmail`
- `validateAccessToken`
- `buildDashboardChart`

These methods may all relate to reporting, yet each has its own reason to change. Changing the email provider should not require understanding KPI math; changing token auth should not force serializer edits.

### 4.2. High Cohesion Example

A `CompletionRateCalculator` might have `calculate`, `validateInput`, `roundRate`, and `buildSummary`. If all of them implement and protect one definition of completion rate, they belong together in one module even though there are multiple methods.

### 4.3. Coupling Through Implementation Details

~~~typescript
// Consumer depends on the module's internal structure.
const completed = reportService.repository.rows
  .filter(row => row.courseId === courseId);
~~~

The consumer knows `reportService` has a `repository`, `repository` holds `rows`, and `rows` have `courseId`. Schema or storage changes can break the consumer.

A better contract:

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}
~~~

The consumer requests the capability to load data for a use case, without knowing the internal database or object graph.

### 4.4. Coupling Can Come from Data Types

If a domain module returns `SqlProgressRow`, `PrismaBookingEntity`, or `VendorMailResponse`, consumers are pulled into implementation technology/schemas. Use domain-meaningful or application-contract types at appropriate boundaries.

You do not need a DTO for every object. Separate them only when internal types change independently or expose representations consumers should not know.

## 5. Running Example: Learning Progress Reporting Module

Suppose a learning platform needs to generate course reports. Illustrative contract:

1. Each row has `learnerId`, `completedLessons`, `requiredLessons`.
2. Completion rate is calculated as **total completed / total required × 100**.
3. If total required equals 0, the rate equals 0.
4. Round to one decimal place using `Math.round(value * 10) / 10`.
5. Input data is already validated; lesson counts are non-negative integers.
6. CSV and JSON are two distinct export formats; email needs only a summary.
7. This lesson uses TypeScript and illustrative ports; it does not model real database transactions or providers.

These are assumptions for learning boundaries. A real product may use a different KPI formula and must confirm it with the business owner.

### 5.1. Contract Data Types

~~~typescript
type LearnerProgressRow = Readonly<{
  learnerId: string;
  completedLessons: number;
  requiredLessons: number;
}>;

type CourseProgressReport = Readonly<{
  courseId: string;
  learnerCount: number;
  completedLessons: number;
  requiredLessons: number;
  completionRatePercent: number;
}>;

type ExportArtifact = Readonly<{
  fileName: string;
  contentType: string;
  body: string;
}>;

type ReportRecipient = Readonly<{ email: string }>;
~~~

`Readonly<T>` expresses read-only intent in TypeScript; it does not deep-freeze objects at runtime.

### 5.2. Before Refactoring: One Module Knows Too Much

~~~typescript
interface ProgressRepository {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}

interface MailGateway {
  send(input: {
    to: string;
    subject: string;
    text: string;
  }): Promise<void>;
}

class ReportModuleBefore {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly mailer: MailGateway
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.repository.loadRows(courseId);
    const completed = rows.reduce(
      (sum, row) => sum + row.completedLessons, 0
    );
    const required = rows.reduce(
      (sum, row) => sum + row.requiredLessons, 0
    );
    const rate = required === 0
      ? 0
      : Math.round(completed / required * 1000) / 10;

    return {
      courseId,
      learnerCount: rows.length,
      completedLessons: completed,
      requiredLessons: required,
      completionRatePercent: rate
    };
  }

  async exportCsv(courseId: string): Promise<ExportArtifact> {
    const report = await this.build(courseId);
    const body = [
      "courseId,learnerCount,completedLessons,requiredLessons,completionRatePercent",
      [
        report.courseId,
        report.learnerCount,
        report.completedLessons,
        report.requiredLessons,
        report.completionRatePercent
      ].join(",")
    ].join("\n") + "\n";

    return {
      fileName: courseId + "-progress.csv",
      contentType: "text/csv; charset=utf-8",
      body
    };
  }

  async exportJson(courseId: string): Promise<ExportArtifact> {
    const report = await this.build(courseId);
    return {
      fileName: courseId + "-progress.json",
      contentType: "application/json",
      body: JSON.stringify(report)
    };
  }

  async emailReport(
    courseId: string,
    recipient: ReportRecipient
  ): Promise<void> {
    const report = await this.build(courseId);
    await this.mailer.send({
      to: recipient.email,
      subject: "Course progress: " + courseId,
      text: "Completion: " + report.completionRatePercent + "%"
    });
  }
}
~~~

This code can work properly. The smell shows up when KPIs, databases, file formats, and email all change independently yet force edits to the same module.

### 5.3. Change Matrix

| Reason to Change | Area Requiring Edits | Should It Impact Calculation? |
| --- | --- | --- |
| Change completion rate definition | KPI calculation/policy | Yes. |
| Change database schema/indexes | Repository adapter/mapping | No, if output contract stays unchanged. |
| Change CSV delimiter/escaping | CSV serializer | No. |
| Change JSON schema | JSON serializer/API contract | Not necessarily. |
| Change email provider | Mail adapter | No. |
| Change email copy/locale | Composer/template | No. |

### 5.4. Diagram Before Refactoring

~~~mermaid
flowchart TD
  A["ReportModuleBefore"] --> B["Repository / SQL"]
  A --> C["KPI calculation"]
  A --> D["CSV / JSON"]
  A --> E["Email gateway"]
  F["KPI policy change"] --> A
  G["Database schema change"] --> A
  H["Export contract change"] --> A
  I["Notification change"] --> A
~~~

One module is receiving multiple independent change arrows.

## 5.5. When Should You Invert Dependencies?

The Dependency Inversion Principle (DIP) encourages:

1. **High-level policies** do not depend directly on low-level details; both depend on meaningful abstractions.
2. Abstractions express **the policy's needs**, while outer implementations translate those needs into concrete operations.

For example, the reporting use case needs to load progress by `courseId`. It does not need to know SQL queries, table names, or ORMs:

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}

class ProgressReportUseCase {
  constructor(
    private readonly reader: ProgressReader,
    private readonly calculator: CompletionRateCalculator
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.reader.loadRows(courseId);
    return this.calculator.calculate({ courseId, rows });
  }
}
~~~

The database implementation depends on this contract:

~~~typescript
interface SqlClient {
  query<T>(sql: string, parameters: readonly unknown[]): Promise<T[]>;
}

class SqlProgressReader implements ProgressReader {
  constructor(private readonly sql: SqlClient) {}

  async loadRows(
    courseId: string
  ): Promise<readonly LearnerProgressRow[]> {
    const records = await this.sql.query<{
      learner_id: string;
      completed_lessons: number;
      required_lessons: number;
    }>(
      "SELECT learner_id, completed_lessons, required_lessons FROM progress WHERE course_id = ?",
      [courseId]
    );

    return records.map(record => ({
      learnerId: record.learner_id,
      completedLessons: record.completed_lessons,
      requiredLessons: record.required_lessons
    }));
  }
}
~~~

The source dependency arrow runs from **`SqlProgressReader`** to **`ProgressReader`**; the use case knows only the contract. When swapping SQL for a cache or API, the core does not need to import the new implementation.

### 5.6. Not Every Abstraction Belongs in the Domain

Ports belong in the module needing that capability or owning the use case. If an interface has names and types like `PrismaProgressRepository`, `SqlTransactionOptions`, or `VendorMailResponse`, the abstraction is still shaped by infrastructure details.

Conversely, do not put `ProgressReader` into a domain entity if only an application query uses it. Placing the port at the application boundary may be more accurate. **Dependency direction is chosen by policy/consumer**, not by a rigid rule that every interface must live in `domain`.

## 5.7. When Should You Split Contracts?

Suppose an older interface looks like:

~~~typescript
interface LearningDataService {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
  saveProgress(row: LearnerProgressRow): Promise<void>;
  deleteCourse(courseId: string): Promise<void>;
  exportCsv(courseId: string): Promise<ExportArtifact>;
  sendEmail(recipient: string, report: CourseProgressReport): Promise<void>;
}
~~~

A dashboard only needs to read, yet it must mock or accept a dependency carrying save/delete/email privileges. An archive reader might be forced to implement unsupported methods. This is a sign of a **fat interface**.

Split by the capabilities consumers actually require:

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}

interface ProgressWriter {
  saveProgress(row: LearnerProgressRow): Promise<void>;
}

interface CourseProgressRemover {
  deleteCourse(courseId: string): Promise<void>;
}

interface ReportExporter {
  exportCsv(courseId: string): Promise<ExportArtifact>;
}

interface ReportNotifier {
  sendEmail(
    recipient: string,
    report: CourseProgressReport
  ): Promise<void>;
}
~~~

Not every consumer has to receive all of these interfaces. The dashboard receives only `ProgressReader`; an import job receives `ProgressWriter`; a course-deletion use case receives `CourseProgressRemover`.

**Do not split interfaces method-by-method mechanically.** If save and delete always form one capability used together with shared semantics/ownership, a `ProgressCommands` interface may make more sense.

### 5.8. Interface Splitting Does Not Automatically Invert Dependencies

If domain imports `LearningDataService` from an ORM package, and you split that ORM package into `ProgressReader` and `ProgressWriter`, source dependencies still point toward infrastructure. Check both:

- Is the contract right-sized for the consumer?
- Is the contract owned on the policy/use-case side?

That is why the two techniques often complement each other without being synonymous.

## 6. Boundary Design After Refactoring

We split responsibilities by contract, not by method count:

- **`ProgressRepository`:** reads progress data.
- **`CompletionRateCalculator`:** calculates one KPI definition.
- **`ReportSerializer`:** converts a report into an artifact.
- **`ProgressEmailComposer`:** builds notification content.
- **`MailGateway`:** sends notifications through a provider.
- **`ProgressReportUseCase`:** orchestrates a reporting use case.

### 6.1. Calculator Knows Nothing About Persistence

~~~typescript
class CompletionRateCalculator {
  calculate(input: {
    courseId: string;
    rows: readonly LearnerProgressRow[];
  }): CourseProgressReport {
    const completed = input.rows.reduce(
      (sum, row) => sum + row.completedLessons, 0
    );
    const required = input.rows.reduce(
      (sum, row) => sum + row.requiredLessons, 0
    );

    return {
      courseId: input.courseId,
      learnerCount: input.rows.length,
      completedLessons: completed,
      requiredLessons: required,
      completionRatePercent: required === 0
        ? 0
        : Math.round(completed / required * 1000) / 10
    };
  }
}
~~~

This is a pure calculation on validated inputs. If the KPI definition changes, this module and its tests are the owner. It needs no knowledge of SQL, mail gateways, or HTTP.

### 6.2. Serializer Has Its Own Contract

~~~typescript
interface ReportSerializer {
  serialize(report: CourseProgressReport): ExportArtifact;
}

class JsonReportSerializer implements ReportSerializer {
  serialize(report: CourseProgressReport): ExportArtifact {
    return {
      fileName: report.courseId + "-progress.json",
      contentType: "application/json",
      body: JSON.stringify(report)
    };
  }
}
~~~

A CSV serializer can implement the same contract while handling quoting, delimiters, newlines, and encoding. If the CSV format changes, the calculator does not need to change.

### 6.3. Email Composer and Gateway Are Two Distinct Responsibilities

~~~typescript
class ProgressEmailComposer {
  compose(report: CourseProgressReport): {
    subject: string;
    text: string;
  } {
    return {
      subject: "Course progress: " + report.courseId,
      text: "Completion: " + report.completionRatePercent + "%"
    };
  }
}

interface MailGateway {
  send(input: {
    to: string;
    subject: string;
    text: string;
  }): Promise<void>;
}
~~~

The composer owns content; the gateway owns delivery, provider errors, and retry contracts. Changing email wording does not require touching the provider adapter; changing providers does not require touching the KPI formula.

### 6.4. Application Service Coordinates the Modules

~~~typescript
class ProgressReportUseCase {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly calculator: CompletionRateCalculator,
    private readonly serializer: ReportSerializer,
    private readonly composer: ProgressEmailComposer,
    private readonly mailer: MailGateway
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.repository.loadRows(courseId);
    return this.calculator.calculate({ courseId, rows });
  }

  async exportJson(courseId: string): Promise<ExportArtifact> {
    return this.serializer.serialize(await this.build(courseId));
  }

  async email(
    courseId: string,
    recipient: ReportRecipient
  ): Promise<void> {
    const report = await this.build(courseId);
    const message = this.composer.compose(report);
    await this.mailer.send({
      to: recipient.email,
      subject: message.subject,
      text: message.text
    });
  }
}
~~~

The application service still has several dependencies, yet they all serve **one reporting orchestration use case**. If export and email later diverge in lifecycle, authorization, or transactions, they can be split into separate use cases. Do not apply a rigid "one method per class" rule.

### 6.5. Diagram After Refactoring

~~~mermaid
flowchart TD
  U["ProgressReportUseCase"] --> R["ProgressRepository"]
  U --> C["CompletionRateCalculator"]
  U --> S["ReportSerializer"]
  U --> E["ProgressEmailComposer"]
  U --> M["MailGateway"]
  R --> U
  C --> U
  S --> A["ExportArtifact"]
  E --> M
~~~

### 6.6. Dependency Direction

A pragmatic rule is that **policies/domain do not depend on framework or provider details**. Outer adapters can depend on application/domain contracts; the core does not need to import ORMs, web frameworks, or email SDKs.

~~~mermaid
flowchart LR
  subgraph Outer["Boundary / infrastructure"]
    DB["SQL / ORM adapter"]
    HTTP["HTTP controller"]
    SMTP["Mail provider adapter"]
  end
  subgraph Core["Application / domain"]
    PORT["ProgressRepository / MailGateway"]
    USE["ProgressReportUseCase"]
    KPI["CompletionRateCalculator"]
  end
  DB --> PORT
  SMTP --> PORT
  HTTP --> USE
  USE --> PORT
  USE --> KPI
~~~

The diagram shows dependencies pointing inward toward contracts. Folder organization and build tooling must enforce that direction; drawing arrows correctly while leaving reverse imports in code still creates coupling.

## 7. Public Contracts and Encapsulation

A good boundary exposes **what consumers need to know** without exposing every implementation detail.

### 7.1. Contracts Should Express Capabilities

~~~typescript
interface ProgressReader {
  loadRows(courseId: string): Promise<readonly LearnerProgressRow[]>;
}
~~~

The consumer needs to read progress. It does not need to know whether there is SQL, caching, an ORM, or an external API.

An overly low-level contract:

~~~typescript
interface LeakyProgressRepository {
  connection: unknown;
  tableName: string;
  rows: LearnerProgressRow[];
  refreshCache(): Promise<void>;
}
~~~

This contract exposes representation and forces consumers to understand internal mechanics. Using `unknown` in the example does not fix the leak; it merely makes the type less specific.

### 7.2. Do Not Return Internal Entities to Every Consumer

If a dashboard only needs `courseId`, `learnerCount`, and `completionRatePercent`, consider an appropriate DTO instead of returning an ORM entity containing email addresses, access tokens, internal flags, and database relations.

Still, do not invent a new DTO for every function. When a domain type already matches the contract and leaks no implementation details, reusing it can be reasonable.

### 7.3. Errors Are Part of the Contract

Consumers need to distinguish nonexistent courses, unauthorized callers, temporarily unavailable data sources, invalid inputs, and unrepresentable serialization data. Do not leak ORM or SDK errors throughout the core; adapters can translate them into meaningful errors/results. Do not turn every failure into `null` or an empty report just to "simplify the interface."

### 7.4. Side Effects and Consistency Also Belong to the Contract

Does resolving `send` mean the provider accepted the request or that the email reached the inbox? Does resolving `save` mean data committed or merely entered a buffer? Contracts must state clearly what consumers may assume.

Good boundaries do not hide critical guarantees; they **make them explicit promises**.

## 8. Choosing Boundaries by Business Capability and Bounded Context

### 8.1. Business Capability

A business capability describes **a business ability an organization provides**, such as Enrollment, Learning Progress, Reporting, Notification, and Payment. This is a useful lens for discovering boundaries, though it does not mean each capability must be a microservice. In a monolith, they can be modules/packages with internal APIs.

### 8.2. Bounded Context

In Domain-Driven Design, a bounded context is a boundary within which a domain model and vocabulary have consistent meaning. The same word—such as `Course`, `Enrollment`, or `Payment`—can carry different meanings/attributes across contexts.

For example:

- The Learning context cares which lessons a learner completed.
- The Billing context cares about receivables, transactions, and invoices.
- The Notification context cares about recipients, templates, and delivery status.

Do not group modules solely because both have a `Course` class. Understand the **semantics and invariants** within each context.

### 8.3. Do Not Slice Bounded Contexts by Database Tables

One table can serve multiple use cases; one context can persist data across multiple tables. Slicing modules by physical schema easily binds the domain to storage layout and creates coupling during migrations.

Start from **language, decisions, ownership, and change lifecycles**, then map to persistence.

## 9. Choosing the Right Kind of Boundary

| Boundary | Use When | Typical Contract | Costs to Weigh |
| --- | --- | --- | --- |
| Internal function/module | One pure responsibility, minimal state. | Typed input/output function. | Import dependencies and visibility. |
| Package/library | Multiple consumers need a stable API. | Exported types/functions. | Versioning, compatibility, dependency direction. |
| Domain aggregate/policy | Need to enforce invariants or business decisions. | Domain operations/values/results. | Transaction boundaries and lifecycles. |
| Adapter/port | Need to isolate database, SDK, file, or transport. | Interface plus mapping/errors. | Mapping overhead and contract tests. |
| Bounded context | Domain models/languages differ. | Context API, events, ACL. | Synchronization and cross-context ownership. |
| Independently deployed service | Real scaling/ownership/release isolation need. | Network API/events/versioning. | Network failures, observability, deployment, data consistency. |

**Choose the smallest boundary that solves a real problem.** You do not need a microservice to fix a method placed in the wrong class.

## 10. Anti-Patterns at Module Boundaries

### 10.1. God Module and SharedUtils

A `Common` or `PlatformCore` module containing every helper, config, domain logic, and integration. Everything imports it, giving tiny changes a huge blast radius. `SharedUtils` mixing calculations, email formatting, SQL queries, and auth validation merely creates a new point of centralization.

**How to address:** split by owner/meaningful capability, keeping only genuinely shared, stable primitives together.

### 10.2. Circular Dependencies

Module A imports B, and B imports A. Build graphs and ownership become hard to reason about; contract changes on one side drag the other along.

**How to address:** find the reverse edge, place the contract where the consumer owns it, use events/ports, or introduce a third module only when it represents a real abstraction.

### 10.3. Distributed Monolith

The system is split into multiple services, yet simple changes still require simultaneous deployments, shared schemas, and synchronous multi-hop calls. This is high network coupling despite split processes.

**How to address:** clarify data ownership, API compatibility, async boundaries, and independent deployability. Never use service count as a measure of modularity.

### 10.4. Leaky Abstraction

A module publishes an interface, yet consumers must inspect private fields, SQL tables, or vendor responses to get work done. Lift the contract to business semantics; move mapping into adapters; omit representations consumers do not need.

### 10.5. Middle Man and Pointless Wrappers

A chain `ReportFacade → ReportManager → ReportService → ReportHelper` that merely forwards identical arguments and return values creates no useful boundary. Keep a facade only if it protects compatibility/APIs or performs real coordination; remove layers that only add indirection.

### 10.6. Speculative Boundaries

Building plugin registries, generic provider frameworks, and multiple interfaces for nonexistent variants. Start with a simple implementation; introduce extension points when real consumers, replacement requirements, or deployment boundaries demand them.

## 11. Testing Boundaries and Contracts

A good boundary lets you test one responsibility without booting every related system. However, isolated unit tests do not replace contract/integration tests at real boundaries.

### 11.1. Testing the Calculator in Isolation

~~~typescript
describe("CompletionRateCalculator", () => {
  const calculator = new CompletionRateCalculator();

  it("calculates the weighted completion rate", () => {
    expect(calculator.calculate({
      courseId: "course-1",
      rows: [
        { learnerId: "L-1", completedLessons: 3, requiredLessons: 4 },
        { learnerId: "L-2", completedLessons: 1, requiredLessons: 2 }
      ]
    })).toEqual({
      courseId: "course-1",
      learnerCount: 2,
      completedLessons: 4,
      requiredLessons: 6,
      completionRatePercent: 66.7
    });
  });

  it("returns zero when no lessons are required", () => {
    expect(calculator.calculate({
      courseId: "empty",
      rows: [{
        learnerId: "L-1",
        completedLessons: 0,
        requiredLessons: 0
      }]
    }).completionRatePercent).toBe(0);
  });

  it("does not mutate input rows", () => {
    const rows = [{
      learnerId: "L-1",
      completedLessons: 1,
      requiredLessons: 2
    }];
    const before = rows.map(row => ({ ...row }));

    calculator.calculate({ courseId: "course-1", rows });

    expect(rows).toEqual(before);
  });
});
~~~

This test requires no database or mail gateway. It verifies the calculation contract under the lesson's assumptions.

### 11.2. Testing the Serializer in Isolation

~~~typescript
describe("JsonReportSerializer", () => {
  it("serializes the supplied report without recalculating it", () => {
    const serializer = new JsonReportSerializer();
    const report: CourseProgressReport = {
      courseId: "course-1",
      learnerCount: 2,
      completedLessons: 4,
      requiredLessons: 6,
      completionRatePercent: 66.7
    };

    const artifact = serializer.serialize(report);

    expect(artifact.fileName).toBe("course-1-progress.json");
    expect(artifact.contentType).toBe("application/json");
    expect(JSON.parse(artifact.body)).toEqual(report);
  });
});
~~~

CSV needs tests for delimiters, quoting, newlines, Unicode, encoding, and consumer safety policies if data might contain spreadsheet formulas. Do not let a single snapshot replace contract tests.

### 11.3. Testing Application Orchestration with Fakes

~~~typescript
describe("ProgressReportUseCase", () => {
  it("loads, calculates, composes and sends a report", async () => {
    const repository: ProgressRepository = {
      loadRows: async () => [{
        learnerId: "L-1",
        completedLessons: 1,
        requiredLessons: 2
      }]
    };
    const calls: Array<{
      to: string;
      subject: string;
      text: string;
    }> = [];
    const mailer: MailGateway = {
      send: async input => { calls.push(input); }
    };
    const useCase = new ProgressReportUseCase(
      repository,
      new CompletionRateCalculator(),
      new JsonReportSerializer(),
      new ProgressEmailComposer(),
      mailer
    );

    await useCase.email("course-1", { email: "lead@example.test" });

    expect(calls).toEqual([{
      to: "lead@example.test",
      subject: "Course progress: course-1",
      text: "Completion: 50%"
    }]);
  });
});
~~~

This is an illustrative test using fakes; it sends no real email. Separate integration tests must verify the provider adapter, templates, delivery states, retries, and real errors.

### 11.4. Contract Tests for Adapters

If multiple implementations of `ProgressReader` exist, run the same contract test suite against each implementation to verify:

- Results have the expected types and semantics.
- Missing data is represented consistently.
- Authorization and infrastructure errors are not turned into empty results.
- Ordering, pagination, and consistency guarantees are respected.
- Inputs are not mutated if the contract promises read-only behavior.

Contract tests do not prove full performance or security; appropriate integration/operational checks are still needed.

## 12. Process for Designing and Migrating Boundaries

### Step 1 — State the Problem

Write one concrete sentence: "The reporting module changes when KPIs, database schemas, CSV formats, and email providers change; these reasons can be separated by owner."

### Step 2 — Gather Evidence

Inspect PRs/bugs, call sites, dependencies, fields, tests, and package imports. Separate facts from hypotheses.

### Step 3 — Build a Change Matrix

Map each reason to change against affected methods, data, tests, and config. Identify which parts protect shared invariants versus which are independent.

### Step 4 — Choose Owners and Contracts

Define who owns calculation, persistence, serialization, notification, and orchestration. Document inputs/outputs/errors, side effects, and consistency.

### Step 5 — Write Characterization Tests

Lock down current correct behavior: KPIs, empty inputs, rounding, CSV/JSON, repository mapping, email payloads. If bugs are uncovered, consider separating bug fixes from structural refactoring.

### Step 6 — Extract One Small Responsibility

Start with the pure calculator or serializer. Move methods and their data together; do not create classes that merely forward.

### Step 7 — Invert Dependencies Where Needed

Place ports where consumers need capabilities; outer adapters implement those ports. Do not let the core import ORMs, frameworks, or vendor SDKs.

### Step 8 — Migrate Consumers by Group

Migrate APIs, exports, email, or jobs; verify contracts per group. Keep temporary adapters/facades if compatibility requires it.

### Step 9 — Inspect Graphs and Cycles

Audit import direction, public exports, package boundaries, generated code, and dependency injection. A new folder is insufficient if the import graph remains cyclic.

### Step 10 — Re-Evaluate Change Impact

Simulate changes to KPI, DB schema, and email provider. Check which owners/modules must change and which tests are impacted.

### Step 11 — Stop When Boundaries Are Clear Enough

Stop when co-changing parts have appropriate owners, consumers depend only on required contracts, tests isolate properly at the right boundaries, and no unmotivated abstractions appear.

## 13. Measuring Boundary Quality

No single metric proves a boundary is good. Combine evidence:

| Metric / Evidence | Question | Limitations |
| --- | --- | --- |
| **Change frequency by reason** | How many independent request types modify the module? | High churn may simply reflect a core module. |
| **Co-change** | Which parts frequently change together? | Large PRs or releases add noise. |
| **Dependency breadth** | How many packages/providers does the module depend on? | Import count does not measure coupling semantics. |
| **Public API size** | How many operations/types must consumers know? | A small API leaking representation is still poor. |
| **Fan-in/fan-out** | How many consumers and dependencies exist? | Many consumers can be a sign of a useful module. |
| **Circular dependencies** | Are there cycles across modules? | Consider both runtime and build-time dependencies. |
| **Test setup cost** | Does testing a policy require booting DB/mail/network? | Some integration tests still legitimately need full systems. |
| **Change blast radius** | Does swapping a provider break KPI or domain tests? | Valid public contract changes can impact many consumers. |
| **Contract violations** | Do consumers read internal fields or rely on vendor errors? | Requires code review and runtime evidence. |
| **Deployment coupling** | Must multiple services deploy together? | Can reflect valid business workflow/version constraints. |

### 13.1. Signs of a Helpful Boundary

- Database schema changes mainly affect persistence adapters and mapping tests.
- KPI definition changes mainly affect policies/calculators and expected-value tests.
- Email provider changes mainly affect adapters and integration tests.
- Consumers do not read private state or vendor responses.
- Modules can be tested through small contracts.
- API changes have explicit versioning/compatibility plans.

### 13.2. Signs of a Weak Boundary

- Consumers reach deep into internal folders.
- Modules depend back on consumers or form import cycles.
- One change axis requires editing multiple self-deciding places.
- One module changes for multiple unrelated groups of responsibilities.
- Interfaces contain many `NotSupported` methods or DTOs expose ORM schemas.
- Split services still require lockstep deployments and share a database.

## 14. Reference Scenarios

### A — A New Folder Without Changed Coupling

A team moves files into an `analytics` folder, yet controllers still read ORM entities and call private helpers. This is not yet a boundary; public contracts and encapsulation are needed.

### B — A Small Package with a Clear API

A calculator package exports only `calculate(input)` and the report type. Persistence, UI, and email cannot access its implementation. This can be a useful boundary despite being small.

### C — One Service per Class

A team splits calculator, validator, mapper, and formatter into four microservices. Latency and failure handling spike, and changes still must deploy together. This is likely a distributed monolith / over-fragmentation.

### D — Domain Depends on ORM

A domain entity imports a Prisma model to read fields. Schema migrations break domain code. Mapping in a persistence adapter and meaningful domain types are needed.

### E — Adapter Hides Provider

`MailGateway` translates provider errors into meaningful results; application knows nothing of the SDK. This is a valuable boundary if the contract preserves retry/delivery semantics.

### F — Adapter Merely Forwards

A wrapper calls the exact same method with identical types, offering neither compatibility protection nor translation. Likely a Middle Man; evaluate whether any reason exists to keep it or remove it.

### G — Bounded Contexts Sharing a Name

Both Learning and Billing have `Course`, yet one cares about progress and the other about fees. Do not force one shared entity merely because the word matches.

### H — Many Consumers, One Owner

Dashboard, CSV, and email all use completion rate. One calculator/policy owns the definition; consumers receive the report. This is a useful boundary.

### I — Same Numbers, Two Definitions

Dashboard averages each learner's rate; finance divides total completed by total required. Do not merge them into one KPI if semantics differ; give them distinct names and owners.

### J — Public API Version Upgrade

Server, SDK, docs, and generated types all change together for an API version. This can be a legitimate migration, not automatically Shotgun Surgery.

### K — Circular Dependency

Reporting imports Notification to send mail; Notification imports Reporting to fetch KPIs. Place contracts at the application boundary or pass a report DTO; do not let the two modules depend on each other.

### L — Shared Database Across Services

Two independent services directly write to the same `booking` table. Data boundaries are unclear; establish ownership and API/event contracts before expecting independent deployments.

### M — Module Reads Global Config

The calculator reads mutable global settings per tenant. Concurrent requests may pick up the wrong policy. Pass config scoped, versioned, and explicitly via inputs.

### N — Module Tests Require Network

Calculator unit tests have to hit the DB and mail server. Logic likely has not been separated from I/O; pass loaded inputs into the calculator and keep integration tests separate.

### O — Overly Broad Interface

`ProgressReader` has load, save, delete, sendEmail, and export. A read-only consumer has to mock everything. Split capabilities by real need.

### P — Overly Tiny and Numerous Interfaces

Every field gets its own interface despite sharing invariants and consumers. Likely over-fragmentation; group contracts by meaningful capability.

### Q — A Large Yet Cohesive Aggregate

`Enrollment` has many operations protecting the enrollment lifecycle together. Do not split purely by LOC; check invariants and change axes.

### R — A Module with Multiple Owners

Product, data, and notification teams all request changes to `ReportModule`. This signals Divergent Change; inspect code regions and reasons before splitting.

## 15. Self-Check Exercises

### Exercise 1 — Is a Folder a Boundary?

Files were moved into an `analytics` folder, yet consumers still read internal fields.

**Hint:** Not yet. Contracts, encapsulation, and dependency direction are required.

### Exercise 2 — Are Many Methods a Bad Module?

A calculator has `calculate`, `validateInput`, `roundRate`, and `buildSummary` all protecting one KPI definition.

**Hint:** Not automatically. The behaviors share cohesion and a common reason to change.

### Exercise 3 — Multiple Reasons to Change

`ReportModule` changes whenever DB schema, KPIs, CSV format, or mail provider change.

**Hint:** Divergent Change; identify change axes and separate appropriate owners.

### Exercise 4 — One Reason, Many Places

A KPI formula is copied across dashboard, email, and export.

**Hint:** Shotgun Surgery / duplicated decision; establish one owner for the calculation.

### Exercise 5 — Should We Extract a Microservice?

A rate-calculation method sits in the wrong class inside a monolith.

**Hint:** Usually start with Move Method / Extract Module; there is no reason yet to add network boundaries.

### Exercise 6 — Domain Imports ORM

Domain types directly use generated ORM entities.

**Hint:** Consider mapping in a persistence adapter alongside domain/application contracts.

### Exercise 7 — DTOs for Every Function?

A pure function accepts two primitives and returns a number.

**Hint:** No DTO is needed if no semantics/invariants need grouping; avoid unnecessary abstractions.

### Exercise 8 — Forwarding-Only Adapter

An adapter performs no mapping, provides no compatibility, and calls a single identical method.

**Hint:** Likely a Middle Man; remove it if it serves no useful boundary.

### Exercise 9 — Shared Name `Course`

Learning and Billing have two different `Course` models.

**Hint:** Keep models scoped to their bounded contexts when semantics/invariants differ; do not force a shared entity.

### Exercise 10 — Mail Provider Changes

Changing the mail provider breaks calculator tests.

**Hint:** The notification boundary is not separated; use a `MailGateway` adapter and keep integration tests separate.

### Exercise 11 — Swallowed Errors

A repository adapter catches every error and returns `[]`.

**Hint:** Misleading contract semantics; distinguish empty results from unavailable/permission/error states.

### Exercise 12 — `SharedUtils`

`SharedUtils` contains SQL, KPIs, auth, and email.

**Hint:** God Module; move logic to owners and keep only pure primitives with shared semantics.

### Exercise 13 — Multiple Services Must Deploy Together

A small contract change forces simultaneous releases of four services.

**Hint:** Possible distributed monolith or poor versioning; inspect data ownership, backward compatibility, and async contracts.

### Exercise 14 — Per-Tenant Config

Tenants A/B have different policies; the calculator reads mutable global config.

**Hint:** Pass the selected policy/config explicitly per tenant and version; avoid shared mutable state.

### Exercise 15 — Contract Testing

Two `ProgressReader` implementations must behave identically when no data is found.

**Hint:** Run a shared contract test suite; verify errors and semantics, not only return types.

### Exercise 16 — Splitting Classes Increases Mapping

After refactoring, every method creates three equivalent DTOs.

**Hint:** Re-examine boundaries and mappings; merge parts lacking independent reasons to change.

### Exercise 17 — Public API Needs Migration

A package has consumers outside the repository.

**Hint:** Plan versioning/deprecation/compatibility; internal grep does not prove no consumers exist.

### Exercise 18 — Boundaries vs. Team Ownership

One team owns three modules, each with a clear contract; two teams co-modify a single policy.

**Hint:** Technical boundaries follow responsibilities/contracts and do not have to match an org chart one-to-one.

## 16. Boundary Review Note Template

| Item | Question |
| --- | --- |
| **Responsibility** | Why does the module exist? |
| **Change axes** | Which reasons cause the module to change? |
| **Ownership** | Who owns data, invariants, and decisions? |
| **Cohesion** | Which parts must change together? |
| **Coupling** | Do consumers depend on contracts or representations? |
| **Public API** | Which operations/types/errors are published? |
| **Dependency direction** | Does the core depend on frameworks/providers? |
| **Data boundary** | Who reads/writes data; how do consistency and transactions work? |
| **Failure contract** | How do empty, not-found, denied, and unavailable differ? |
| **Migration** | Which public consumers, versions, and adapters are affected? |
| **Tests** | Which unit, contract, integration, and compatibility tests protect the boundary? |
| **Success criteria** | Where is change impact reduced; which abstractions can be dropped? |

### 16.1. Pre-PR Approval Checklist

- [ ] Are boundaries chosen by responsibility and change axes rather than folders/teams alone?
- [ ] Do data and behaviors protecting the same invariant share one owner?
- [ ] Do consumers know only the contracts they need?
- [ ] Is domain/core free of ORM, web framework, and vendor SDK imports?
- [ ] Are errors, side effects, consistency, and versions documented?
- [ ] Are circular dependencies and `SharedUtils`/God Modules avoided?
- [ ] Are microservices avoided unless real deployment/ownership needs justify them?
- [ ] Do adapters provide meaningful mapping/compatibility rather than merely forwarding?
- [ ] Are module unit tests and boundary contract/integration tests in place?
- [ ] Is there a migration plan for public APIs and out-of-repo consumers?

## 17. Takeaways

- **Module boundaries** are boundaries of responsibility, data, invariants, and contracts—not merely folders, classes, or microservices.
- **Discover boundaries from reasons to change:** PRs, owners, call graphs, co-change, data, and tests reveal what belongs together.
- **High cohesion, intentional coupling:** place co-responsible behaviors under one owner and let consumers depend on stable contracts.
- **Distinguish Divergent Change from Shotgun Surgery:** many reasons hitting one module differs from one reason rippling across many modules.
- **Pick the smallest useful boundary:** function/package/domain policy/adapter/bounded context/service based on real needs, not trends.
- **Hide representation:** consumers do not need to know ORMs, tables, SDK responses, or internal object graphs.
- **Do not fix with God Modules, `SharedUtils`, circular dependencies, or distributed monoliths.**
- **Test contracts:** unit-test each responsibility, contract-test implementations, and integration-test side effects/transactions.
- **Evaluate by change impact and ownership**, not merely counts of classes, methods, packages, or services.

When considering splitting a module, ask: **"Which parts change for the same reason?", "Who owns the data and invariants?", "What must consumers know to use this capability without depending on implementation?"** Good boundaries give decisions clear owners, make contracts easy to verify, and keep independent changes isolated—they do not require maximizing the number of layers or services.
