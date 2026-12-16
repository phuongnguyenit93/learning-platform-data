# Splitting Classes or Modules Along Boundaries of Change

> **Chapter:** Multiple Reasons to Change (Divergent Change)  
> **Focus:** A class that repeatedly has to change for **unrelated business or technical reasons** may be bundling multiple responsibilities. This lesson guides you through tracing **who or what causes code to change**, distinguishing **Divergent Change** from **Shotgun Surgery**, identifying groups of data and behavior that share a reason to change, and splitting classes/modules along meaningful boundaries. Practice through a `ReportService` that calculates learning metrics, queries the database, formats CSV/JSON, and sends emails; refactor step by step so each part has a clear owner, contract, and tests without mechanically splitting classes.

## Learning Objectives

After this lesson, you can:

1. Explain **Divergent Change**: a module must change for multiple unrelated types of requests, giving it more than one reason to change.
2. Distinguish Divergent Change from **Shotgun Surgery**, **Large Class**, **Feature Envy**, **Duplicate Code**, and **Speculative Generality** by direction of change impact, not merely line or method count.
3. Use PR history, requesters, co-change, call graphs, data, and tests to identify **axes of change** within a class/module.
4. Group **data and behavior that change together** under an appropriate owner; separate independent responsibilities such as domain calculation, persistence, serialization, notification, and transport.
5. Choose among **Extract Class**, **Move Method**, **Extract Module**, **Introduce Parameter Object**, **Dependency Injection**, **Adapter**, **Strategy**, or **Encapsulate Collection** based on coupling/cohesion and actual needs.
6. Protect behavior with tests covering contracts, data boundaries, errors, transactions, versioning, and compatibility; evaluate refactoring by real cost of change.

## 1. What Is Divergent Change?

A class was originally created to work with **learning progress reports**. Over time, it accumulated methods to:

- Calculate lesson completion rates and the count of learners needing support.
- Read data from the database and apply course filters.
- Convert results into CSV or JSON.
- Email reports to managers.
- Log, retry, and emit metrics.

When the data team changes the schema, developers edit the class. When product changes the rate formula, they edit the class. When the notification team switches email providers, they edit the class again. When the CSV format changes, they edit the class once more.

**Divergent Change** arises when **one module or class repeatedly changes for many different reasons**. In other words, multiple independent types of requirements all "point into" one place.

This is a **cohesion and responsibility** issue: parts live in the same class without sharing a single reason to change. The class becomes a hub for unrelated decisions, making edits to one part prone to affecting another and forcing reviewers to understand excessive context.

### 1.1. Typical Signs

| Sign | Diagnostic Question | Example |
| --- | --- | --- |
| Multiple teams/owners request edits to one class. | Who requested each change and are their goals independent? | Data team updates query; product changes KPI; comms changes email. |
| Unrelated PRs modify the same file. | Do the edits share one rule or merely one location? | Editing SQL and email HTML inside `ReportService`. |
| Methods use disjoint subsets of fields/dependencies. | Which methods only need DB, and which only need a formatter? | `queryRows` uses repository; `renderCsv` uses serializer. |
| One change breaks unrelated tests. | Why does switching email providers break KPI tests? | The class couples responsibilities via shared state or constructor. |
| Class has multiple independent comment sections. | Can each section be described with its own reason to change? | "Database", "Analytics", "Email", "Export". |
| Constructor takes many dependencies across unrelated systems. | Does the class need all of them for one decision? | Repository, mail gateway, CSV encoder, clock, logger. |

### 1.2. Many Methods Alone Do Not Mean Divergent Change

An aggregate with many methods can still be cohesive if all of them protect **one group of invariants**. For example, `Enrollment` having `enroll`, `withdraw`, `changeCourse`, and `complete` all relate to the enrollment lifecycle. They can form one domain responsibility despite a large method count.

Conversely, a class with only four methods can suffer from the smell if each method serves an independent change group.

**The unit of evaluation is reason to change and behavioral relationships**, not method count.

## 2. Distinguishing Divergent Change from Shotgun Surgery

These two smells are easily confused because both are observed via PRs and modified file scope. Look at **where the request originates** and **the direction of propagation**.

| Aspect | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Primary question | Does one class have multiple reasons to change? | Does one reason to change force edits in many places? |
| Problem direction | Many reasons → one module. | One reason → many modules. |
| Example | `ReportService` edited for SQL, KPI, CSV, and email. | Changing one KPI formula requires editing controller, export, email, and job. |
| Symptom | A class contains multiple responsibility/owner groups. | The same rule is scattered across many consumers. |
| Common refactor | Extract Class/Module by responsibility. | Consolidate data and behavior for the same rule under one owner. |

A codebase can suffer from **both**:

- `ReportService` contains SQL, KPI, CSV, and email → Divergent Change.
- The KPI formula is also copied into the dashboard, CSV exporter, and scheduled job → Shotgun Surgery.

Do not rely on a single technique to cure both. You may need to **split responsibilities** out of `ReportService` and **consolidate the KPI decision** into one domain module.

## 3. Identifying Reasons to Change with Evidence

Do not split a class solely because its constructor has five dependencies. Demonstrate that the parts **change independently** and have clear responsibility boundaries.

### 3.1. Four Questions About Change Axes

1. **Who or which system requests the change?** Product owner, data platform, finance, notification team, security, or API consumers?
2. **What forces the code to change?** A policy, DB schema, provider SDK, file format, or display requirement?
3. **Which parts must change together?** Which methods, data, tests, and config genuinely serve the same decision?
4. **Which parts can change independently?** Does switching mail providers require editing the KPI algorithm? Does changing the CSV schema require editing the DB query?

### 3.2. Map of Responsibilities and Reasons

| Code Group | Primary Reason to Change | Suitable Owner/Collaborator |
| --- | --- | --- |
| Completion rate formula | Definition of learning metric. | Product/domain analytics owner. |
| Data query and mapping | Schema, indexes, data access, performance. | Persistence/data access owner. |
| CSV/JSON serialization | Format, escaping, encoding, file consumers. | Export adapter/serializer owner. |
| Email subject/body/template | Language, branding, localization. | Notification/presentation owner. |
| Email sending and retries | Provider, delivery, rate limits, idempotency. | Notification integration owner. |
| HTTP endpoint | API contract, auth, status codes. | API/application boundary owner. |
| Report orchestration | Use case and coordination order. | Application service. |

This table does not dictate that every row must become a class. It helps surface **independent reasons to change** before deciding code boundaries.

### 3.3. Separating "Who Consumes" from "Who Owns the Rule"

A report may be consumed by a web dashboard, email, and CSV. Three consumers do not imply owning three formulas. If completion rate is one domain definition, let one module decide it and have consumers receive the result.

Conversely, the same service can invoke a DB and send email without containing email provider code. An application service can **coordinate** two ports; orchestration is its own responsibility when it represents a use case.

## 4. Running Example: ReportService Has Too Many Reasons to Change

Suppose a learning platform needs course progress reports. Illustrative contract:

1. Each learner has `learnerId`, `completedLessons`, `requiredLessons`.
2. Only validated data is accepted; lesson counts are non-negative integers.
3. Aggregate completion rate equals **total completed / total required × 100**. If total required is 0, the result is 0.
4. Rate is rounded to **one decimal place** using the example rule `Math.round(value * 10) / 10`.
5. CSV uses a fixed header and proper CSV field escaping; JSON preserves a named-field structure.
6. Email reports use simple plain-text content, sent only when the application requests; the lesson does not model full HTML/templating.
7. The example uses TypeScript, in-memory data, and a fake email gateway; it does not model real transactions/queues/providers.

This is a concrete academic contract, not a universal KPI definition for all products. A system might average per-learner rates, exclude learners who have not started, weight lessons, or normalize over time; confirm actual requirements.

### 4.1. Data Types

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

type ReportFormat = "CSV" | "JSON";

type ExportArtifact = Readonly<{
  fileName: string;
  contentType: string;
  body: string;
}>;

type ReportRecipient = Readonly<{
  email: string;
}>;
~~~

`Readonly<T>` expresses read-only data at the type level; for nested objects, it does not automatically deep-freeze. The lesson uses flat records so examples stay easy to verify.

### 4.2. Before Refactoring: One Class Controls Everything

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

class ReportServiceBefore {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly mailer: MailGateway
  ) {}

  async buildReport(courseId: string): Promise<CourseProgressReport> {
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
    const report = await this.buildReport(courseId);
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
    const report = await this.buildReport(courseId);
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
    const report = await this.buildReport(courseId);
    await this.mailer.send({
      to: recipient.email,
      subject: "Course progress: " + report.courseId,
      text:
        "Completion: "
        + report.completionRatePercent
        + "%"
    });
  }
}
~~~

This code is not necessarily functionally broken. It can work fine in a small module. The smell surfaces when **independent reasons to change begin converging**:

- Product changes the completion rate formula.
- Data team changes queries and pagination.
- Consumers request new CSV columns or different escaping.
- Notification team changes email providers or retries.

Every change forces edits to the same class, increasing conflicts and unrelated tests.

### 4.3. Change Matrix

| Change | buildReport | Repository/query | CSV/JSON | Mail gateway/template |
| --- | --- | --- | --- | --- |
| Change completion rate formula | Yes | Not necessarily | Should not alter logic | Should not alter logic |
| Change DB index or schema | Should not | Yes | No | No |
| Change CSV delimiter/escaping | No | No | Yes | No |
| Change email provider | No | No | No | Yes |
| Change email subject/body | No | No | No | Yes |

If one file has to be opened for every row, responsibilities are not isolated. If each real change only touches its respective owner, cohesion is healthier.

### 4.4. Diagram Before Refactoring

~~~mermaid
flowchart TD
  A["ReportServiceBefore"] --> B["ProgressRepository"]
  A --> C["Completion calculation"]
  A --> D["CSV/JSON serialization"]
  A --> E["MailGateway"]
  F["Product KPI change"] --> A
  G["Database schema change"] --> A
  H["File format change"] --> A
  I["Email provider/template change"] --> A
~~~

One class receives multiple **reason-to-change** arrows. This is the recognizable visual signature of Divergent Change.

## 5. Deciding What to Keep Together and What to Split

Do not create four new classes just because the change matrix has four rows. Identify **behaviors that change independently** versus parts that belong together.

### 5.1. Calculation Is a Separate Responsibility

Completion rate is a domain/analytics rule used by multiple consumers. It does not need to know whether data comes from SQL or which provider sends emails.

~~~typescript
type ProgressCalculationInput = Readonly<{
  courseId: string;
  rows: readonly LearnerProgressRow[];
}>;

class CompletionRateCalculator {
  calculate(
    input: ProgressCalculationInput
  ): CourseProgressReport {
    const completed = input.rows.reduce(
      (sum, row) => sum + row.completedLessons, 0
    );
    const required = input.rows.reduce(
      (sum, row) => sum + row.requiredLessons, 0
    );
    const rate = required === 0
      ? 0
      : Math.round(completed / required * 1000) / 10;

    return {
      courseId: input.courseId,
      learnerCount: input.rows.length,
      completedLessons: completed,
      requiredLessons: required,
      completionRatePercent: rate
    };
  }
}
~~~

This is **a single calculation source**. The input contains only the data the rule needs; do not pass database, mailer, logger, `httpRequest`, or `currentUser` if the calculator does not need them.

### 5.2. Persistence Has Its Own Port

~~~typescript
interface ProgressRepository {
  loadRows(
    courseId: string
  ): Promise<readonly LearnerProgressRow[]>;
}
~~~

SQL/ORM implementations sit outside the domain calculator. When schemas/indexes change, the repository adapter can change without touching the KPI formula.

### 5.3. Serializer Only Converts Reports Into Artifacts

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

A CSV serializer shares a similar contract yet handles delimiters, quotes, newlines, and encoding separately. It does not load from the DB or decide the completion rate.

### 5.4. Notification Only Sends Composed Content

~~~typescript
interface MailGateway {
  send(input: Readonly<{
    to: string;
    subject: string;
    text: string;
  }>): Promise<void>;
}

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
~~~

`ProgressEmailComposer` decides email content; `MailGateway` performs delivery. If templates require localization/HTML, a composer/template can be separated based on real needs. Do not let email code compute completion rates.

## 6. Application Service Orchestrating Responsibilities

After splitting, a use case still needs to coordinate loading data, calculating the report, and serializing or emailing. A small application service can do that:

~~~typescript
class ProgressReportUseCase {
  constructor(
    private readonly repository: ProgressRepository,
    private readonly calculator: CompletionRateCalculator,
    private readonly jsonSerializer: ReportSerializer,
    private readonly emailComposer: ProgressEmailComposer,
    private readonly mailer: MailGateway
  ) {}

  async build(courseId: string): Promise<CourseProgressReport> {
    const rows = await this.repository.loadRows(courseId);
    return this.calculator.calculate({ courseId, rows });
  }

  async exportJson(courseId: string): Promise<ExportArtifact> {
    const report = await this.build(courseId);
    return this.jsonSerializer.serialize(report);
  }

  async email(
    courseId: string,
    recipient: ReportRecipient
  ): Promise<void> {
    const report = await this.build(courseId);
    const message = this.emailComposer.compose(report);
    await this.mailer.send({
      to: recipient.email,
      subject: message.subject,
      text: message.text
    });
  }
}
~~~

The application service still has several dependencies, yet they **all serve one report-orchestration use case**. If this use case starts changing for multiple independent reasons—or each method needs completely different dependencies—it can be split into separate query/export/email use cases. Do not enforce a "one method per class" rule.

### 6.1. Diagram After Refactoring

~~~mermaid
flowchart TD
  U["ProgressReportUseCase"] --> R["ProgressRepository"]
  U --> C["CompletionRateCalculator"]
  U --> J["JsonReportSerializer"]
  U --> E["ProgressEmailComposer"]
  U --> M["MailGateway"]
  R --> U
  C --> U
  J --> F["ExportArtifact"]
  E --> M
~~~

**Each module has one primary reason to change**, while the application service connects the flow. Add abstractions only when genuine testing or ownership boundaries exist.

## 7. Testing by Responsibility

Refactoring along boundaries of change must preserve verified behavior. Tests should also be divided by **reason to change**: KPI, repository mapping, serialization, notification, and orchestration.

### 7.1. Testing the Pure Calculator

~~~typescript
describe("CompletionRateCalculator", () => {
  const calculator = new CompletionRateCalculator();

  it("calculates the weighted course completion rate", () => {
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
      courseId: "empty-course",
      rows: [{
        learnerId: "L-1",
        completedLessons: 0,
        requiredLessons: 0
      }]
    }).completionRatePercent).toBe(0);
  });

  it("does not mutate supplied rows", () => {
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

These tests verify **one KPI definition** independently of databases and email. If business switches from aggregate ratio to per-learner average, the KPI owner and expected tests are reviewed per requirement; the serializer does not need to know the formula.

### 7.2. Testing the Serializer by Output Contract

~~~typescript
describe("JsonReportSerializer", () => {
  it("serializes the report without recalculating it", () => {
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

CSV needs dedicated tests for delimiters, quotes, newlines, Unicode, encoding, and spreadsheet-injection protections if handling untrusted data. Do not let a single snapshot test replace contract verification.

### 7.3. Testing Application Orchestration with Fakes

~~~typescript
describe("ProgressReportUseCase", () => {
  it("loads, calculates, composes and sends the report", async () => {
    const rows: readonly LearnerProgressRow[] = [{
      learnerId: "L-1",
      completedLessons: 1,
      requiredLessons: 2
    }];
    const repository: ProgressRepository = {
      loadRows: async () => rows
    };
    const mailCalls: Array<{
      to: string;
      subject: string;
      text: string;
    }> = [];
    const mailer: MailGateway = {
      send: async input => { mailCalls.push(input); }
    };
    const useCase = new ProgressReportUseCase(
      repository,
      new CompletionRateCalculator(),
      new JsonReportSerializer(),
      new ProgressEmailComposer(),
      mailer
    );

    await useCase.email("course-1", { email: "lead@example.test" });

    expect(mailCalls).toEqual([{
      to: "lead@example.test",
      subject: "Course progress: course-1",
      text: "Completion: 50%"
    }]);
  });
});
~~~

This is an illustrative test using fakes; it sends no real email. Separate integration tests must verify provider adapters, templates, delivery state, retries, and real errors.

### 7.4. Do Not Test Every Responsibility Through ReportService

If testing a calculation requires booting a real database and a fake email gateway, test boundaries may be too wide. After refactoring:

- Calculator tests require no network/DB.
- Repository tests focus on queries, mapping, transactions, and persistence.
- Serializer tests focus on artifacts.
- Composer tests focus on copy/localization.
- Application tests check coordination order and inter-port errors.

Integration tests are still needed at boundaries; do not delete them merely because unit tests exist.

## 8. Splitting by Reason to Change, Not Line by Line

**Extract Class** fits when there is a cohesive group of data and behavior. Methods sharing `courseId`, `rows`, and aggregation rules can belong in `CompletionRateCalculator`; a schema-querying method should not stay with them merely because it also accepts `courseId`.

**Move Method** fits when a method mostly uses an entity's own data to maintain invariants. If it combines multiple inputs from a use case without belonging to one specific entity, a domain policy or pure function may fit better.

**Extract Module** helps when it clarifies dependencies, ownership, or build/deploy boundaries. Moving files into a new folder while keeping dense circular imports does not automatically create cohesion.

**Introduce Parameter Object** helps when inputs share a cohesive meaning. `ProgressCalculationInput` groups `courseId` and `rows` because together they define the calculation. Do not build an `EverythingContext` holding user, logger, mailer, database, HTTP request, and all configs.

**Adapter** isolates external APIs. An email provider may change SDKs or error formats; the adapter keeps domain/application code depending on `MailGateway` so the calculator never imports email libraries.

**Strategy** fits when multiple algorithms are genuinely selected—for instance, different course types with distinct confirmed formulas. Do not create a strategy interface merely because one formula might change someday.

## 9. Avoiding Over-Splitting

| Sign of Over-Splitting | Consequence | How to Reconsider |
| --- | --- | --- |
| Class only forwards one method, with no separate contract or boundary. | Middle Man, harder navigation. | Keep as a function or merge with owner. |
| Every field becomes its own DTO despite lacking invariants. | More indirection and mapping. | Use a simple, meaningful type. |
| Interface created for a single implementation with no fake/swap need. | Abstraction with no consumer. | Create a port only when the dependency boundary adds value. |
| Analytics module imports persistence and email directly. | Coupling remains after splitting files. | Use clear input/output types or ports. |
| A new service contains all the old logic. | Only renamed; smell remains. | Inspect reason to change per method. |
| Logic sharing the same invariant split across classes. | Callers must coordinate state manually. | Keep the aggregate cohesive. |

An application service can hold multiple dependencies if they serve one orchestration use case. If switching mail providers only changes the adapter while application flow remains untouched, the boundary is useful. If the application service directly embeds KPI, SQL, serialization, and email HTML, it has absorbed separate reasons to change.

Do not split modules purely along team charts. Organizational structure is an input, not an architectural truth. Choose boundaries by **rules, data, contracts, and change lifecycles**, and then check team ownership.

## 10. Evidence from Change History and Metrics

### 10.1. PR-Based Change Matrix

| PR/Request Type | Code Area Changed | Requester/Team | Related to Same Rule? |
| --- | --- | --- | --- |
| Completion KPI changed | calculator | Product analytics | Yes, calculation. |
| Index/query optimization | repository/SQL | Data platform | No, persistence reason. |
| CSV added column | serializer/schema | Export consumer | No, file contract reason. |
| Email provider switched | mail adapter | Notification | No, integration reason. |
| Email language updated | composer/template | Content/localization | May differ from provider reason. |

If the same class appears in all those PRs while modifying different code regions each time, that is evidence of multiple axes of change. Verify which regions can be split without breaking invariants or the use case.

### 10.2. Co-Change and Churn

Useful metrics:

- **Change frequency:** how often a class changes over a period.
- **Distinct change reasons:** how many distinct reason/request types cause the class to change.
- **Co-change:** which files frequently change together.
- **Review ownership:** how many specialist groups must review the same class.
- **Dependency breadth:** how many independent packages/systems the class depends on.
- **Test coupling:** does changing the mail adapter require editing calculator tests?
- **Blast radius:** how many consumers can be impacted by a small edit.

There is no universal threshold such as "10 commits per month is a smell." High churn can indicate an important module receiving active care. Read commit contents and classify **reasons**, rather than merely counting.

### 10.3. Call Graphs and Dependency Graphs

Look for methods called by many consumers, mutually importing modules, and dependencies used by only one subset of methods. A constructor taking Repository, Mailer, CsvEncoder, Clock, and Logger is a clue—yet inspect whether they collaborate for one use case.

### 10.4. Before-and-After Comparison

| Question | Before | Desired After |
| --- | --- | --- |
| Where to change KPI? | `ReportService` and duplicate copies. | Calculator/policy and expected tests. |
| Where to change DB schema? | `ReportService` alongside queries. | Repository adapter and mapping tests. |
| Where to change CSV format? | `ReportService`, risking KPI impact. | CSV serializer and export contract tests. |
| Where to change email provider? | `ReportService` and report tests. | Mail adapter and integration tests. |
| How many details do consumers know? | May know DB/format/provider. | Receive only report/artifact/notification contracts. |

## 11. Design Mistakes When Choosing Boundaries

1. **Splitting technically while keeping the same reason to change:** creating three calculators computing the same KPI that must all update together. Splitting files does not reduce decision sources.
2. **Splitting data while breaking invariants:** separating status from the aggregate, forcing callers to coordinate state manually.
3. **Putting everything into `SharedUtils`:** creating a new convergence hub with SQL, KPI, email, and export; the module still has multiple reasons to change.
4. **Using inheritance to divide responsibilities:** `ReportService extends CsvReportService` usually misrepresents relationships when parts only need collaboration.
5. **Turning the application service into an orchestration God Object:** placing policies, retries, transactions, formatting, authorization, and analytics into a new class merely relocates the smell to the application layer.
6. **Splitting classes while public contracts still expose DB schema:** the frontend still depends on `SqlReportRow`; stable boundary DTOs are needed.
7. **Splitting packages while keeping cyclic dependencies:** analytics imports persistence and persistence imports analytics; package boundaries fail to reduce coupling.

## 12. When One Reason to Change Legitimately Needs Multiple Modules

Not every multi-module edit is a smell. Changing a public API response may require updating server DTOs, client models, docs, migrations, and compatibility tests. Those are different responsibilities adapting to **one new contract**, rather than independently re-implementing the same rule.

If `completionRatePercent` is renamed to `completionRatio`, consumers must adapt per API version. If the KPI formula changes and every consumer has to update its own copy of the formula, that is the sign of a scattered decision.

With independently deployed services, a shared library does not necessarily update everywhere simultaneously. It may be better for the domain owner to publish versioned APIs/events that consumers consume, rather than copying logic into every service.

## 13. Safe Refactoring Workflow

1. **State the symptom:** `ReportService` changes for KPI, DB schema, CSV format, and email provider edits.
2. **Gather evidence:** read PRs/bugs, call sites, constructor dependencies, method fields, and tests; separate facts from hypotheses.
3. **Build a change matrix:** map each reason to change against edited code regions; find methods/data that belong together.
4. **Confirm invariants and ownership:** do not split fields out of an aggregate if they protect shared invariants.
5. **Write characterization tests:** KPI, empty input, rounding, CSV/JSON contracts, repository errors, email payloads.
6. **Extract one responsibility at a time:** start with the pure calculator or serializer; move methods and data together.
7. **Preserve contracts via adapters:** if callers/public APIs cannot change yet, an adapter/facade can delegate to the new implementation; avoid two parallel sources of logic.
8. **Migrate consumers by group:** API, export, email, or jobs; verify each group uses the right output contract.
9. **Re-measure coupling:** simulate a KPI, DB, and email change; check affected owners/modules, related tests, and dependency graphs.
10. **Stop at the right time:** when each responsibility has a clear owner, parts that change together live together, consumers depend only on needed contracts, and no speculative abstractions exist.

## 14. Comparative Scenarios

### A — One Class Edited for SQL and Email

`ReportService` changes when optimizing queries and when updating email templates. This is a Divergent Change candidate; check whether both responsibilities have independent dependencies/reasons, then separate repository and email composition/integration.

### B — One KPI Copied Across Multiple Modules

Dashboard, CSV, and jobs all calculate completion rate themselves. This is Shotgun Surgery / duplicate decisions; establish one owner for the KPI, and let consumers receive reports or projections.

### C — Aggregate with Many Methods

`Enrollment` has many methods that all protect enrollment lifecycle invariants. Not automatically Divergent Change; keep the aggregate cohesive if behaviors change for the same reason.

### D — One PR Editing 15 Files

A public API version update modifies SDK, docs, generated types, and tests. Insufficient evidence of a smell; this can be a valid contract migration.

### E — SharedUtils Bloating

The team bundles SQL, KPI, email, and CSV into `SharedUtils`. The smell merely moved; separate by owner and reason to change.

### F — Constructor with Many Dependencies

A use case needs repository, calculator, and mailer to build and email reports. Not automatically a smell if they collaborate for one use case; inspect which methods use which dependencies.

### G — CSV Format Change Breaks KPI Tests

A delimiter change test has to update expected completion rates. Possible unnecessary coupling between serialization and calculation; separate tests and serializer by contract.

### H — Query Change Alters Report Fields

The database schema changes and the report DTO gains a field. May be a valid mapping/contract update; check whether the field belongs to the domain report or leaks DB schema.

### I — Multiple Teams Editing the Same File

Product, Data, and Notification all have PRs modifying `ReportService`. This is evidence of dispersed owners/reasons; verify PR contents before splitting modules.

### J — Email Service Computes KPI Itself

The notification service fetches rows and computes rates to build the email. Possible Feature Envy and duplicated logic; accept report/DTO from the KPI owner and keep templates/delivery in notification.

### K — Two Rules Sharing the Number 24

Reminder deadlines and account lock thresholds are both 24 hours. Do not merge merely because of the shared literal; the two policies have independent owners and reasons to change.

### L — One Service Calling Multiple Systems

An application use case calls repository, calculator, serializer, and mail gateway. Can be cohesive orchestration; if methods embed system-specific logic directly, extract those pieces.

### M — Splitting Classes Increases Mapping

After Extract Class, every step passes through three equivalent DTOs and multiple wrappers. Possible over-splitting / Middle Man; reassess ownership and contracts.

### N — Analytics Has Multiple Metrics

Completion, attendance, and engagement all belong to analytics yet evolve under different product definitions. Dedicated calculators inside the same module may be needed; one class does not have to compute everything.

### O — Persisting Report Snapshots

Historical reports must retain KPI outcomes from their creation date. Storing snapshots/versions is a persistence/history responsibility; do not recalculate old reports with current formulas.

### P — Tests Only Mock the Calculator

Application tests pass while the calculator uses the wrong rounding. Orchestration tests do not replace calculator unit tests; each boundary needs appropriate contract tests.

### Q — Class with Few Methods Yet Multiple Owners

A class has four methods: query, calculate KPI, send mail, export; each has a different requirement group. It can still suffer from Divergent Change despite being small.

### R — Class with Many Methods Yet Cohesive

An aggregate has 30 operations that all enforce one business lifecycle and share tests. Do not split automatically; evaluate invariants and reasons to change, not just method count.

## 15. Self-Check Exercises

### Exercise 1 — Multiple Reasons to Change

`ReportService` is edited when queries, KPIs, CSV, and email change. **Question:** Which smell should be investigated?

**Hint:** Divergent Change because one class has multiple independent reasons to change. Confirm via PRs and owners rather than dependency counts alone.

### Exercise 2 — One Reason, Many Places

Changing the free-cancellation cutoff requires editing controller, UI, email, and worker, each calculating it separately. **Question:** How does this differ from Exercise 1?

**Hint:** Shotgun Surgery: one rule scattered across many places. Can coexist with Divergent Change.

### Exercise 3 — Aggregate with Many Methods

`Enrollment` has many methods belonging to the same lifecycle. **Question:** Should we apply Extract Class solely because the class is long?

**Hint:** Not yet. Check whether the methods protect shared invariants and change for the same reason.

### Exercise 4 — Same Literal

Two modules use 24, one for reminders and one for cancellations. **Question:** Should we create a shared `ONE_DAY` constant?

**Hint:** Not if the two decisions have independent owners/reasons. Matching values do not mean shared knowledge.

### Exercise 5 — Calculator Depending on DB

`CompletionRateCalculator` opens database connections itself. **Question:** Does this fit a pure calculator?

**Hint:** No. Keep queries in the repository and pass fetched rows to the calculator.

### Exercise 6 — Email Calculating KPI

`EmailComposer` fetches rows and computes completion rates. **Question:** What data should it receive?

**Hint:** Receive a report/DTO from the KPI owner; keep content composition and localization as its responsibility.

### Exercise 7 — Many Dependencies Equals Smell?

A use case takes repository, calculator, and mailer. **Question:** What is the verdict?

**Hint:** Insufficient evidence. They may serve one orchestration flow; inspect methods and reasons to change.

### Exercise 8 — Tests Depending on Every System

Calculator tests must boot a database and mail provider. **Question:** What does this suggest?

**Hint:** Test boundaries may be too wide; the calculator should be pure and independently testable. Keep integration tests at boundaries.

### Exercise 9 — SharedUtils

The team dumps SQL, KPI, email, and CSV into `SharedUtils`. **Question:** Is the smell fixed?

**Hint:** No, only the convergence point moved. Separate by reason to change and owner.

### Exercise 10 — One PR Editing Many Files

A public API version bump updates SDK, docs, generated types, and tests. **Question:** Is this Shotgun Surgery?

**Hint:** Insufficient evidence; this can be an intentional contract migration.

### Exercise 11 — Class with Few Methods

A class has four methods, each serving a different team/change category. **Question:** Can it have Divergent Change?

**Hint:** Yes. Reasons to change matter more than method count.

### Exercise 12 — One Module with Multiple Calculators

An analytics module has completion, attendance, and engagement calculators. **Question:** Must it be split into three packages?

**Hint:** No. They can share a module if they share boundaries/owners; split classes by responsibility when reasons to change differ.

### Exercise 13 — Changing Mail Provider

Switching email SDKs forces calculator tests to change. **Question:** How can coupling be reduced?

**Hint:** `MailGateway` port and adapter; the calculator should not depend on mail integration.

### Exercise 14 — Calculating KPI on the Client

A mobile app calculates completion rate itself for display. **Question:** When the formula changes, what is the risk?

**Hint:** Old clients and the server can diverge. Let the server/domain owner return the report/decision while the client renders it. Offline estimates need versioning and server reconciliation.

### Exercise 15 — High Co-Change

Two files frequently change together. **Question:** Does that prove they belong in the same class?

**Hint:** No. Read the reason for co-change; a shared contract can cause two modules to update intentionally.

### Exercise 16 — Refactoring Creates Many Wrappers

After splitting, each method merely forwards to another class and maps multiple DTOs. **Question:** What should be done?

**Hint:** Check for over-splitting / Middle Man; merge parts lacking distinct boundaries and keep adapters only where isolating external APIs.

### Exercise 17 — Historical Snapshots

Last month's report must retain results under the formula active when created. **Question:** Should it recalculate with the current calculator?

**Hint:** No if history requires snapshots. Persist results and version/metadata per contract.

### Exercise 18 — Large Yet Cohesive Class

An aggregate has many methods all protecting one invariant. **Question:** Should it be split just to reduce LOC?

**Hint:** No. Split when there are independent responsibility/reason-to-change groups and meaningful boundaries.

## 16. Diagnostic Note Template for Code Reviews

| Field | What to Record |
| --- | --- |
| **Module/class** | Name and current scope of responsibilities. |
| **Reasons to change** | Independent requirements/owners forcing the module to change. |
| **Evidence** | PRs, issues, commits, call sites, dependencies, tests, and bugs. |
| **Co-changing data/behavior** | Which methods, fields, configs, and tests change together. |
| **Unrelated groups** | Which parts happen to sit in the same class accidentally. |
| **Invariants** | Behaviors that must stay together in an aggregate/domain object. |
| **Proposed owners** | Entity, policy, calculator, repository, serializer, adapter, presenter, or application service. |
| **Contracts** | Inputs/outputs, errors, side effects, consistency, and compatibility. |
| **Techniques** | Extract Class/Module, Move Method, Parameter Object, Adapter, DI, or leave unchanged. |
| **Risks** | Transactions, versions, APIs, data migrations, concurrency, retries, security. |
| **Tests** | Unit, contract, integration, characterization, and regression. |
| **Success criteria** | Clear owners per reason to change; consumers depend on contracts; no useless abstractions. |

### 16.1. Pre-Approval PR Checklist

- [ ] Identified **multiple independent reasons to change** with evidence rather than counting methods?
- [ ] Distinguished Divergent Change from Shotgun Surgery?
- [ ] Data and behaviors protecting the same invariant remain with the same owner?
- [ ] Calculators/domain policies do not depend on SQL, email SDKs, or HTTP?
- [ ] Repository/serializer/notification have clear contracts?
- [ ] Application service orchestrates the use case instead of holding all integration logic?
- [ ] Avoided creating `SharedUtils`/God Objects or unnecessary forwarding wrappers?
- [ ] Responsibility-specific tests can run independently at appropriate boundaries?
- [ ] Integration tests still protect the real coordination path?
- [ ] Public APIs, DTOs, events, and schema migrations have a compatibility plan?
- [ ] Evaluated hypothetical changes to verify blast radius actually shrank?

## 17. Key Takeaways

- **Divergent Change** occurs when **a module has multiple independent reasons to change**; it is a cohesion and responsibility problem, not a method-counting rule.
- **Distinguish from Shotgun Surgery:** Divergent Change is many reasons pointing into one place; Shotgun Surgery is one reason forcing edits in many places. Both smells can coexist.
- **Find boundaries from history and semantics:** PRs, owners, co-change, call graphs, data, invariants, and tests reveal what genuinely changes together.
- **Split by reason to change:** calculation, persistence, serialization, notification, and transport can have separate owners while the application service coordinates the use case.
- **Keep cohesive data and behavior together:** do not strip invariants out of an entity just to lower LOC, nor merge independent policies over matching literals.
- **Choose techniques by evidence:** Extract Class/Module, Move Method, Parameter Object, Adapter, Strategy, or keep as is when no need exists.
- **Do not replace one large class with a God Object or `SharedUtils`.** Reducing coupling and clarifying contracts matter more than increasing class counts.
- **Test by responsibility and contract:** KPI, repository, serializer, composer, and orchestration each need appropriate tests; integration tests remain essential.
- **Measure effectiveness by real cost of change:** a KPI update no longer forces email/SQL edits; a provider swap leaves calculations untouched; consumers know only the data they need.

When a class is repeatedly edited by multiple teams, ask: **"Do these requests share the same business reason?", "Which data and behaviors must change together to protect invariants?", and "Which parts merely consume another part's output?"** Splitting modules based on evidence and contracts produces understandable boundaries, reduces cross-cutting impact, and keeps the design simple enough for future changes.
