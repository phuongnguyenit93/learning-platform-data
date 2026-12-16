# Identifying Classes That Change for Multiple Independent Reasons (Divergent Change)

A class can have many methods yet remain easy to maintain if they all serve **one stable responsibility**. Conversely, a class that is not very long can still become a risk hotspot if it has to be modified for unrelated requirements: changing tax rules, updating an invoice template, switching email providers, and changing the database schema.

That is a sign of **Divergent Change**: a module or class has multiple independent axes of change, so different groups of requirements all force edits to the same place. The diagnostic question is not "how many methods does the class have?" but **"how many independent types of reasons cause this class to change?"**

This lesson belongs to the chapter **Multiple Reasons to Change** of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Within the scope of identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, we will verify the smell using usage context, tests, change history, and metrics; then select an appropriate refactoring technique instead of mechanically splitting classes by line count.

## 1. Learning Objectives

After this lesson, you can:

- Explain Divergent Change and recognize when a class serves multiple **independent axes of change**.
- Distinguish Divergent Change from **Shotgun Surgery**, **Large Class**, **Long Method**, **Duplicate Code**, and **Feature Envy**.
- Use tickets, commit history, callers, tests, and change coupling to identify why a class is frequently modified.
- Distinguish multiple methods serving one responsibility from multiple groups of methods serving different policies.
- Choose **Extract Class**, **Move Method**, **Extract Function**, **Introduce Parameter Object**, **Replace Conditional with Polymorphism**, or leave the code as is depending on the evidence.
- Design boundaries between domain policy, application orchestration, persistence, rendering, and notification.
- Preserve behavior, side-effect ordering, transactions, retries, idempotency, API contracts, and historical data during refactoring.
- Write characterization tests and tests per reason to change, then evaluate the outcome using evidence rather than lines-of-code metrics.

## 2. What Is Divergent Change?

A class suffers from Divergent Change when **multiple different kinds of requirements force that same class to change**, even though those requirements do not belong to the same responsibility.

For example, an `OrderLifecycleService` might be edited because:

1. Tax laws change by country.
2. The branding team changes the PDF invoice layout.
3. Infrastructure migrates from PostgreSQL to another persistence adapter.
4. The email provider changes its API.
5. Business policy changes when an order is allowed to be completed.

These five types of changes may appear in the same order-placement flow, yet they **do not share the same owner, cadence of change, data, or testing rationale**.

### 2.1. Common Signs

- Multiple teams edit the same class for unrelated tickets.
- A change to the email schema breaks tax calculation tests.
- Changing the invoice format requires opening the file that holds refund logic.
- One method has to know about many types of dependencies just to handle one use case.
- Tests for different responsibilities all have to be updated when a localized change occurs.
- A class branches by country type, output format, persistence mechanism, or notification channel.
- Reviewers struggle to answer "who owns this class?" because the class bundles many policies.

A single sign alone is not enough to conclude. For example, a workflow orchestration class might need to call a repository, payment service, and notification service. That is not automatically a smell if **its sole responsibility is coordinating the workflow** and its dependencies are separated behind stable contracts.

### 2.2. Defining by Reasons to Change

Complete this sentence:

> "This class needs to change when ______."

If the natural answer has multiple unrelated clauses—such as "when tax rules change, when the PDF template changes, when the database changes, when the email provider changes"—that is evidence worth investigating.

Conversely:

> "This class needs to change when order lifecycle rules change."

can be a sufficiently cohesive reason to change, even if the class has many methods for different states.

## 3. Running Scenario: OrderLifecycleService Bundling Multiple Policies

Suppose an e-commerce application has the following service. This is a simplified learning example, not representative of a production payment system.

~~~typescript
type Order = {
  id: string;
  countryCode: string;
  subtotalVnd: number;
  taxVnd: number;
  status: "DRAFT" | "CONFIRMED" | "COMPLETED";
  customerEmail: string;
};

interface OrderDatabase {
  save(order: Order): Promise<void>;
}

interface EmailClient {
  send(input: {
    to: string;
    subject: string;
    body: string;
  }): Promise<void>;
}

interface PdfLibrary {
  render(input: {
    title: string;
    rows: ReadonlyArray<{
      label: string;
      amountVnd: number;
    }>;
  }): Promise<Uint8Array>;
}

class OrderLifecycleServiceBefore {
  constructor(
    private readonly database: OrderDatabase,
    private readonly email: EmailClient,
    private readonly pdf: PdfLibrary
  ) {}

  calculateTax(order: Order): number {
    if (order.countryCode === "VN") {
      return Math.round(order.subtotalVnd * 0.1);
    }

    if (order.countryCode === "SG") {
      return Math.round(order.subtotalVnd * 0.09);
    }

    throw new Error("Unsupported tax country");
  }

  async complete(order: Order): Promise<Uint8Array> {
    if (order.status !== "CONFIRMED") {
      throw new Error("Order is not confirmed");
    }

    order.taxVnd = this.calculateTax(order);
    order.status = "COMPLETED";
    await this.database.save(order);

    const invoice = await this.pdf.render({
      title: "INVOICE " + order.id,
      rows: [
        { label: "Subtotal", amountVnd: order.subtotalVnd },
        { label: "Tax", amountVnd: order.taxVnd }
      ]
    });

    await this.email.send({
      to: order.customerEmail,
      subject: "Your order is complete",
      body: "Order " + order.id + " has been completed."
    });

    return invoice;
  }
}
~~~

This single class knows:

- Country-specific tax rules.
- Order state transition conditions.
- How orders are persisted to the database.
- The structure of invoice content.
- The PDF library.
- The email sending API and notification content.

These parts may be invoked together in one use case, yet they **do not share the same reason to change**.

### 3.1. Five Tickets, One Class

| Hypothetical Ticket | Change Required | Why Must the Class Be Edited? |
| --- | --- | --- |
| TAX-12 | Update tax calculation for a country | Tax logic lives inside the service |
| BRAND-08 | Change logo, line order, and PDF title | Invoice structure lives inside the service |
| DATA-21 | Change persistence schema | Service depends directly on storage details |
| MSG-14 | Switch email provider | Service depends directly on the mail sending API |
| ORDER-31 | Allow completing an order from a new status | Order lifecycle workflow lives inside the service |

This is clearer evidence than a remark like "the service is a bit big." The tickets have different owners and acceptance criteria, yet all touch the same class.

### 3.2. Diagram of Axes of Change

~~~mermaid
flowchart TD
    S["OrderLifecycleServiceBefore"]
    T["Tax rules"]
    W["Order lifecycle workflow"]
    P["PDF template / branding"]
    D["Database / persistence"]
    N["Email provider / content"]
    T --> S
    W --> S
    P --> S
    D --> S
    N --> S
    S --> R["Multiple change groups<br/>in one module"]
~~~

The goal of refactoring is so that a change along one axis **is less likely to affect unrelated axes**.

## 4. Distinguishing Divergent Change from Related Smells

Two smells can appear together, yet they describe two different problem directions.

| Code Smell | Core Question | Direction of Impact |
| --- | --- | --- |
| **Divergent Change** | Does one class have to change for multiple independent types of reasons? | Multiple axes of change converge on one module |
| **Shotgun Surgery** | Does one type of change force edits across many classes/modules in different places? | One axis of change scatters across many modules |
| **Large Class** | Does the class have too much data, behavior, or responsibilities? | Large class size/scope |
| **Long Method** | Does a method contain many hard-to-follow steps/branches? | Complexity inside a method |
| **Duplicate Code** | Is the same logic/knowledge duplicated? | One change may require updating multiple copies |
| **Feature Envy** | Does a method use another object's data/behavior more than its own? | Behavior may be placed in the wrong home |

### 4.1. Divergent Change and Shotgun Surgery Are Opposite Directions

- **Divergent Change:** tax rules, PDF templates, and email all force `OrderLifecycleService` to be edited.
- **Shotgun Surgery:** changing one tax rule forces edits in `CheckoutController`, `InvoiceService`, `OrderWorker`, `ReportExporter`, and `TaxHelper`.

Both smells can coexist: a class may bundle multiple responsibilities while also having one rule duplicated across several classes. However, the two names should not be used interchangeably.

### 4.2. Large Class Does Not Equal Divergent Change

A 900-line class whose methods all protect a single transaction model can still have a cohesive reason to change; size is worth inspecting, but it is not enough to prove Divergent Change.

A 120-line class, on the other hand, might change constantly due to three independent policies. **Line count is a supporting signal, not the deciding criterion.**

### 4.3. Long Method Can Be a Local Symptom

The `complete()` method in the example validates, calculates tax, persists data, renders PDF, and sends email. That shows signs of Long Method and multiple responsibilities in one flow. However, splitting the method into `calculateTax()`, `renderInvoice()`, and `sendEmail()` inside the same class **does not solve** Divergent Change: every ticket still forces edits to the same class.

### 4.4. Duplicate Code Can Increase the Number of Change Axes

If tax logic is copied into a presenter, a batch worker, and a PDF renderer, a tax law change requires editing multiple places. This can be Shotgun Surgery and Duplicate Code. The shared policy should be moved to the component that owns the rule—while avoiding dumping every order responsibility into an `OrderManager`.

## 5. Identifying "Reasons to Change" Through Context

A class with many dependencies does not necessarily have many reasons to change. What matters is **which responsibility each dependency serves**.

Analyze each ticket:

| Attribute | Question |
| --- | --- |
| Actor/owner | Who requested the change? Tax, product, operations, or infrastructure? |
| Acceptance criteria | What conditions must hold after the change? |
| Data | Does it change domain data, schema, or presentation? |
| Behavior | Does it change policy, workflow, or an adapter? |
| Side effects | Does it write to DB, call a provider, emit an event, or send a notification? |
| Version | Does it affect historical data or published APIs/events? |
| Tests | Which test suites need to change? Which ones should not have to change? |
| Consumers | Which callers actually need to know about the new details? |

### 5.1. Example of Ticket Classification

- TAX-12: changes **tax calculation rules**. Owner is the tax policy team; requires tests for country matrix, tax rates, and rounding.
- BRAND-08: changes **invoice presentation**. Owner is product/design; requires tests for content, line ordering, and formatting.
- DATA-21: changes **how data is stored**. Owner is platform; requires tests for repository, migration, and compatibility.
- MSG-14: changes **notification integration**. Owner is infrastructure/communications; requires provider contract tests, retries, and error handling.
- ORDER-31: changes **state transition rules**. Owner is order domain operations; requires tests for transitions and permissions.

Owners may belong to the same team, yet the **reasons to change remain distinct**. Conversely, two different teams may co-own a single policy if they are changing the exact same responsibility; do not use the org chart as the sole criterion.

### 5.2. Watch Out for Intentional Coupled Changes

When tax regulations change, an invoice may need to display an additional tax line. This can be a genuine coordinated requirement: the policy provides a new breakdown and the renderer displays that breakdown. It is not necessary to split them into completely isolated modules if **the data contract between them needs to evolve together**.

The goal is to isolate unrelated changes, not to force every change through extra layers just to keep a diagram pretty.

## 6. Separating Responsibilities by Axis of Change, Not Method Count

For the example, we can divide responsibilities as follows:

| Axis of Change | Possible Owning Component | Primary Contract |
| --- | --- | --- |
| Tax rules | TaxPolicy | Tax facts → tax breakdown |
| Order state transitions | Order / OrderLifecyclePolicy | State + command → transition |
| Persistence | OrderRepository adapter | Load/save order per contract |
| Invoice presentation | InvoiceRenderer | Invoice view model → PDF |
| Sending notifications | OrderNotifier adapter | Notification command → delivery result |
| Use-case orchestration | CompleteOrderUseCase | Call collaborators in the right order |

This is one possible boundary split, not a mandatory class count. If `InvoiceRenderer` is just a small pure function, it can be a function/module instead of an interface/class. If an adapter has only one implementation and no boundary that needs protection, there is no need to invent an abstraction just to fill out a table.

### 6.1. Cohesion Matters More Than "One Method Per Class"

A `TaxPolicy` can contain multiple methods such as `calculate()`, `breakdown()`, and `isTaxable()` if they all serve **one tax policy**. There is no need to extract each method into its own class.

An `OrderLifecyclePolicy` can handle `confirm()`, `complete()`, and `cancel()` transitions if they all protect **the order lifecycle**. It should not simultaneously know how to generate PDFs or serialize database rows.

### 6.2. An Orchestration Use Case Can Have Multiple Collaborators

`CompleteOrderUseCase` can call policy, repository, renderer, and notifier. That is a workflow with an orchestration responsibility. It becomes Divergent Change if every detail change in tax, PDF, database, and email forces it to know how each of those is implemented, rather than coordinating through stable contracts.

## 7. Step-by-Step Refactoring: Moving Tax Policy Out of the Service

First, identify the minimal data needed for tax decisions:

~~~typescript
type TaxFacts = Readonly<{
  countryCode: string;
  taxableAmountVnd: number;
}>;

type TaxBreakdown = Readonly<{
  countryCode: string;
  rateBasisPoints: number;
  taxVnd: number;
}>;

interface TaxPolicy {
  calculate(facts: TaxFacts): TaxBreakdown;
}
~~~

The example uses basis points to represent 10% as 1000 basis points. A real contract must clearly define rounding, effective tax rates by date, product categories, exemptions/reductions, and jurisdictions. Do not conclude from a simple example that real tax rules depend solely on country.

~~~typescript
class SimpleTaxPolicy implements TaxPolicy {
  calculate(facts: TaxFacts): TaxBreakdown {
    if (
      !Number.isSafeInteger(facts.taxableAmountVnd) ||
      facts.taxableAmountVnd < 0
    ) {
      throw new Error("Invalid taxable amount");
    }

    const rateBasisPointsByCountry: Record<string, number> = {
      VN: 1_000,
      SG: 900
    };

    const rateBasisPoints =
      rateBasisPointsByCountry[facts.countryCode];

    if (rateBasisPoints === undefined) {
      throw new Error("Unsupported tax country");
    }

    const taxVnd = Math.round(
      facts.taxableAmountVnd * rateBasisPoints / 10_000
    );

    return {
      countryCode: facts.countryCode,
      rateBasisPoints,
      taxVnd
    };
  }
}
~~~

The policy only knows facts and rules. It does not need a database, PDF library, or email client.

### 7.1. Why Is This a Justified Extract Class?

- It has a **distinct axis of change**: tax law.
- It has business-meaningful input/output.
- It can be tested independently.
- Other consumers that need tax calculation can reuse the same policy if the semantics/version genuinely match.
- Tax changes do not require editing the renderer or notifier.

If real tax rules require calling an external service to fetch time-effective rates, a `TaxRateProvider` port can be injected. Do not hide I/O inside an apparently pure function without modeling its failures and effective timestamps.

## 8. Separating Order Lifecycle from Persistence and Integration

A domain model can protect transitions:

~~~typescript
type OrderStatus =
  | "DRAFT"
  | "CONFIRMED"
  | "COMPLETED";

class Order {
  constructor(
    public readonly id: string,
    public readonly countryCode: string,
    public readonly subtotalVnd: number,
    public readonly customerEmail: string,
    private currentStatus: OrderStatus,
    private currentTaxVnd: number
  ) {}

  get status(): OrderStatus {
    return this.currentStatus;
  }

  get taxVnd(): number {
    return this.currentTaxVnd;
  }

  complete(tax: TaxBreakdown): void {
    if (this.currentStatus !== "CONFIRMED") {
      throw new Error("Order is not confirmed");
    }

    if (tax.countryCode !== this.countryCode) {
      throw new Error("Tax jurisdiction mismatch");
    }

    this.currentTaxVnd = tax.taxVnd;
    this.currentStatus = "COMPLETED";
  }
}
~~~

This example assumes tax has already been calculated and verified for the order. A real system may need to verify taxable total, tax policy version, and data snapshots; those rules must be put into the contract before use.

`Order` protects its own transitions. It does not call PDF, database, or email directly. This separation reduces the risk that a presentation change alters domain state.

### 8.1. Do Not Put All Logic Into the Entity

If `Order.complete()` starts accessing `TaxProvider`, `PdfLibrary`, `EmailClient`, and `OrderDatabase`, the entity once again becomes a convergence point for multiple reasons to change. Entities should protect domain invariants; application use cases coordinate boundaries.

## 9. Separating Invoice Rendering

A renderer receives a normalized view model:

~~~typescript
type InvoiceView = Readonly<{
  invoiceNumber: string;
  customerEmail: string;
  rows: ReadonlyArray<{
    label: string;
    amountVnd: number;
  }>;
  totalVnd: number;
}>;

interface InvoiceRenderer {
  render(invoice: InvoiceView): Promise<Uint8Array>;
}
~~~

The renderer is responsible for **invoice presentation**. One implementation can use a PDF library; another can generate HTML or an archival file. If formatting is a separate responsibility, changing logos, fonts, or layouts should not force edits to `TaxPolicy`.

~~~typescript
class PdfInvoiceRenderer implements InvoiceRenderer {
  constructor(private readonly pdf: PdfLibrary) {}

  render(invoice: InvoiceView): Promise<Uint8Array> {
    return this.pdf.render({
      title: invoice.invoiceNumber,
      rows: invoice.rows
    });
  }
}
~~~

This adapter snippet is abbreviated to illustrate mapping. Production code must ensure the renderer includes all required data and handles encoding, locale, currency, template versioning, and library errors.

### 9.1. Do Not Let the Renderer Calculate Tax

If the PDF renderer receives the entire `Order` and applies tax rates itself, it both presents and decides policy. When tax rules change, rendering code changes too; when the PDF template changes, tax logic risks being affected. Pass the **already-calculated tax breakdown** via the contract.

### 9.2. Do Not Create Unnecessary Abstractions

If the application only builds an HTML string for a single internal screen, a `renderInvoiceHtml()` function may suffice. An interface is useful when separating libraries, formats, versions, or test boundaries. Not every function needs an interface.

## 10. Separating Persistence and Notification

Persistence port:

~~~typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(orderId: string): Promise<Order | null>;
}
~~~

Notification port:

~~~typescript
type OrderCompletedNotice = Readonly<{
  orderId: string;
  recipient: string;
}>;

interface OrderNotifier {
  orderCompleted(
    notice: OrderCompletedNotice
  ): Promise<void>;
}
~~~

These interfaces describe the capabilities the use case needs. The persistence adapter handles schema/ORM/migrations; the notifier handles provider/email templates/delivery status. The use case should not read raw SQL rows or assemble vendor-specific email JSON.

### 10.1. Email Templates Can Be a Separate Axis of Change

If email copy, locale, and branding change frequently, extracting an `OrderCompletedTemplate` or template renderer can make sense. However, if the notifier merely sends a notification event to a dedicated system, adding multiple template layers may be overkill. Base the choice on actual ownership and change frequency.

### 10.2. Persistence Mappers Can Still Have a Valid Role

Divergent Change does not mean "mappers must be deleted." A mapper can be the single place that knows about the database schema. The goal is for schema changes to affect only the adapter/mapping without forcing `TaxPolicy` or `InvoiceRenderer` to change.

## 11. The Use Case After Refactoring: Orchestrating Without Owning Every Policy

~~~typescript
type CompleteOrderCommand = Readonly<{
  orderId: string;
}>;

type CompletionResult = Readonly<{
  orderId: string;
  invoicePdf: Uint8Array;
}>;

interface InvoiceViewFactory {
  fromOrder(order: Order): InvoiceView;
}

class CompleteOrderUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly taxPolicy: TaxPolicy,
    private readonly invoiceViews: InvoiceViewFactory,
    private readonly renderer: InvoiceRenderer,
    private readonly notifier: OrderNotifier
  ) {}

  async execute(
    command: CompleteOrderCommand
  ): Promise<CompletionResult> {
    const order = await this.orders.findById(command.orderId);
    if (!order) {
      throw new Error("Order not found");
    }

    const tax = this.taxPolicy.calculate({
      countryCode: order.countryCode,
      taxableAmountVnd: order.subtotalVnd
    });

    order.complete(tax);
    await this.orders.save(order);

    const invoice = this.invoiceViews.fromOrder(order);
    const invoicePdf = await this.renderer.render(invoice);

    await this.notifier.orderCompleted({
      orderId: order.id,
      recipient: order.customerEmail
    });

    return {
      orderId: order.id,
      invoicePdf
    };
  }
}
~~~

The use case still has several dependencies, but its primary responsibility is **coordinating order completion**. It does not know how tax is calculated, how PDFs are drawn, how rows are stored, or how HTTP emails are sent. Independently changing contracts have been placed at their respective boundaries.

**Note:** the example above is not yet a complete production workflow. If saving the order succeeds but PDF rendering or email sending fails, the order can remain `COMPLETED`. A real system must explicitly decide whether completion depends on PDF/email, apply appropriate transactions/outbox/jobs/retries, and never claim a notification was sent solely because the command succeeded.

### 11.1. The Use Case Can Change for Workflow Reasons

If requirements change the order of "save order first or publish event later," `CompleteOrderUseCase` may have to change. That can still be **one cohesive reason to change**: the order completion workflow. Do not keep splitting orchestration into dozens of classes just so the use case never changes.

### 11.2. Side-Effect Boundaries Must Be Explicit

A reliable option is saving the order status and an outbox event in the same transaction; workers then send email and generate PDFs under separate policies. That approach can change observed behavior and latency compared to the example. Apply it only when reliability requirements warrant it, and test duplicate delivery, retries, and idempotency.

## 12. Diagram After Refactoring

~~~mermaid
flowchart TD
    C["CompleteOrderCommand"] --> U["CompleteOrderUseCase"]
    U --> T["TaxPolicy"]
    U --> O["Order domain transition"]
    U --> R["OrderRepository port"]
    U --> V["InvoiceViewFactory"]
    V --> I["InvoiceRenderer port"]
    U --> N["OrderNotifier port"]
    R --> DB["Persistence adapter"]
    I --> PDF["PDF adapter"]
    N --> EMAIL["Email adapter"]
~~~

The diagram separates **domain policies**, **use-case orchestration**, and **integration details**. A tax ticket can focus on `TaxPolicy`; a PDF ticket focuses on the renderer; a database ticket focuses on the adapter.

## 13. Do Not Split a Class Just Because You See Many Kinds of Methods

A class can have many methods and still be cohesive:

~~~typescript
class Money {
  constructor(
    public readonly amountMinor: bigint,
    public readonly currency: string
  ) {}

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
    return new Money(
      this.amountMinor + other.amountMinor,
      this.currency
    );
  }

  isZero(): boolean {
    return this.amountMinor === 0n;
  }

  negate(): Money {
    return new Money(-this.amountMinor, this.currency);
  }
}
~~~

`Money` has multiple operations, yet they all serve **one monetary value concept**. Splitting out `MoneyAdder`, `MoneyZeroChecker`, and `MoneyNegator` just so each class has one method would fragment the design.

### 13.1. A Class Orchestrating Many Dependencies Can Still Be Cohesive

A use case needing a repository, policy, event publisher, and clock can have a single reason to change: **that use case's workflow**. However, if it also contains tax formulas, HTML templates, SQL, and provider SDK calls, further investigation is needed.

### 13.2. Do Not Confuse Multiple Business Branches with Multiple Reasons to Change

An `OrderLifecyclePolicy` may have `confirm`, `complete`, and `cancel` branches. If all belong to the **order lifecycle** and protect the same invariants, they can stay together. Many branches alone are only a signal to check complexity.

## 14. Distinguishing Responsibilities from Team Organization

"Tax rules belong to Team A, PDF belongs to Team B" is useful evidence, but not sufficient on its own. One team can own multiple independent policies; multiple teams can co-edit a single domain contract.

Use **business reasons and volatility**:

- Which policies change independently over time?
- Which changes require different expertise and tests?
- Which component is the authoritative source of a rule?
- Who is accountable when a contract is violated?
- Is separate versioning required?
- Should a change be independently releasable?

Do not split classes merely to mirror the current org chart. Team structures change; code boundaries should reflect **cohesion and stable directions of change**.

## 15. Using Commit and Ticket History as Evidence

You can pick a suitable time window—such as a few months or a release cycle—and classify commits touching the suspect class.

Illustrative data:

| Commit/Ticket | Summary | Axis of Change |
| --- | --- | --- |
| TAX-12 | Change rate and rounding | Tax policy |
| BRAND-08 | Update PDF header and font | Invoice presentation |
| DATA-21 | Change columns and migration | Persistence |
| MSG-14 | Switch email endpoint | Notification integration |
| ORDER-31 | Allow new transition | Order lifecycle |
| TAX-19 | Add tax exemption by item category | Tax policy |
| BRAND-11 | Add invoice language | Invoice presentation |
| DATA-25 | Optimize history query | Persistence |

If all commits edit `OrderLifecycleService`, that is evidence of change coupling. Still, inspect the diffs to see whether multiple responsibilities actually changed in the same file or whether the class was merely a wiring point.

### 15.1. Tally Reasons, Not Just Commit Counts

A pivot table of **class × change reason** might show:

| Class | Tax | Workflow | PDF | Persistence | Notification |
| --- | ---: | ---: | ---: | ---: | ---: |
| OrderLifecycleService | 2 | 1 | 2 | 2 | 1 |
| TaxPolicy | 2 | 0 | 0 | 0 | 0 |
| InvoiceRenderer | 0 | 0 | 2 | 0 | 0 |
| OrderRepositoryAdapter | 0 | 0 | 0 | 2 | 0 |
| EmailNotifierAdapter | 0 | 0 | 0 | 0 | 1 |

This table illustrates how to organize evidence, not a standardized metric. `OrderLifecycleService` has changes across multiple columns; the refactored modules align by axis.

### 15.2. Read Diffs and Reviewer Context

One commit may touch many files due to formatting or renames; one file may change for several reasons within the same PR. Read tickets, review discussions, tests, and code diffs to classify accurately rather than relying solely on `git log --stat`.

## 16. Diagnostic Supporting Metrics

| Metric/Signal | How to Use It | Limitations |
| --- | --- | --- |
| **Change coupling** | Which classes frequently change together under one ticket? | Changing together for a shared contract is not necessarily bad |
| **Reasons per class** | Classify reasons for historical changes | Classification depends on ticket quality |
| **Churn** | Which files have high change frequency? | Central files can legitimately churn during orchestration evolution |
| **Fan-in/fan-out** | How many callers and dependencies affect the class? | Many callers do not prove multiple responsibilities |
| **Test change coupling** | Do tests for different responsibilities have to be edited together? | Snapshot/implementation-detail tests can be overly brittle |
| **Cyclomatic complexity** | Conditional branches in a method/class | Does not directly measure number of reasons to change |
| **Dependency count** | How many ports/libraries must the class know? | Use-case orchestration may legitimately need multiple ports |
| **Duplicate policy** | Does the same rule appear in multiple places? | Two policies on different versions can look similar |
| **Review ownership** | Do multiple groups review the same class for different domains? | Team structure is not the sole architectural criterion |
| **Regression history** | Does changing one axis break another? | Must find root cause; do not blame every bug on a smell |

There is no universal threshold such as "more than 5 dependencies equals Divergent Change." Metrics help **pick classes to read deeply** and evaluate post-refactor results; conclusions must rest on requirements and behavior.

## 17. Testing Before Refactoring: Characterization Tests

Before splitting a class, record existing behavior at the boundaries. Here is a simple test for the legacy service:

~~~typescript
describe("OrderLifecycleServiceBefore", () => {
  it("calculates tax for a supported country", () => {
    const service = new OrderLifecycleServiceBefore(
      { save: async () => undefined },
      { send: async () => undefined },
      { render: async () => new Uint8Array() }
    );

    const order: Order = {
      id: "order-1",
      countryCode: "VN",
      subtotalVnd: 100_000,
      taxVnd: 0,
      status: "CONFIRMED",
      customerEmail: "customer@example.test"
    };

    expect(service.calculateTax(order)).toBe(10_000);
  });
});
~~~

This test captures example behavior for VN, yet it does not cover all tax rules. Before moving the policy, add cases for unsupported countries, zero amounts, non-integer amounts, rounding, and boundary data per real requirements.

### 17.1. Testing Side Effects and Ordering

~~~typescript
it("persists before rendering and notifying in the legacy flow", async () => {
  const events: string[] = [];

  const service = new OrderLifecycleServiceBefore(
    {
      save: async () => {
        events.push("save");
      }
    },
    {
      send: async () => {
        events.push("email");
      }
    },
    {
      render: async () => {
        events.push("render");
        return new Uint8Array([1]);
      }
    }
  );

  const order: Order = {
    id: "order-2",
    countryCode: "VN",
    subtotalVnd: 100_000,
    taxVnd: 0,
    status: "CONFIRMED",
    customerEmail: "customer@example.test"
  };

  await service.complete(order);

  expect(events).toEqual(["save", "render", "email"]);
});
~~~

This test protects the ordering **of the legacy example**. If a new workflow uses an outbox or async worker, observed ordering may change; that is an architectural decision requiring separate acceptance criteria and tests, not something to change accidentally during a pure refactor.

### 17.2. Testing Mid-Step Failures

You must determine what happens if:

- Saving fails.
- PDF rendering fails after saving succeeds.
- The email provider times out after successfully sending.
- A worker retries after a process crash.
- Two requests attempt to complete the same order concurrently.

In particular, an email timeout does not prove the email was not sent. If an exactly-once effect is required, proper idempotency/deduplication and reconciliation must be designed; a mocked unit test cannot prove that.

## 18. Testing per Responsibility After Refactoring

### 18.1. Tax Policy Tests

~~~typescript
describe("SimpleTaxPolicy", () => {
  const policy = new SimpleTaxPolicy();

  it.each([
    ["VN", 100_000, 10_000],
    ["SG", 100_000, 9_000],
    ["VN", 0, 0]
  ] as const)(
    "calculates tax for %s",
    (countryCode, taxableAmountVnd, expected) => {
      expect(policy.calculate({
        countryCode,
        taxableAmountVnd
      }).taxVnd).toBe(expected);
    }
  );

  it("rejects an unsupported jurisdiction", () => {
    expect(() => policy.calculate({
      countryCode: "XX",
      taxableAmountVnd: 100_000
    })).toThrow("Unsupported tax country");
  });
});
~~~

These rates are purely academic examples. Production tests must use policy versions and fixtures verified by business/legal stakeholders; never hardcode these numbers into a real system based solely on a lesson.

### 18.2. Domain Transition Tests

~~~typescript
describe("Order.complete", () => {
  it("moves a confirmed order to completed", () => {
    const order = new Order(
      "order-3",
      "VN",
      100_000,
      "customer@example.test",
      "CONFIRMED",
      0
    );

    order.complete({
      countryCode: "VN",
      rateBasisPoints: 1_000,
      taxVnd: 10_000
    });

    expect(order.status).toBe("COMPLETED");
    expect(order.taxVnd).toBe(10_000);
  });

  it("rejects completion from draft", () => {
    const order = new Order(
      "order-4",
      "VN",
      100_000,
      "customer@example.test",
      "DRAFT",
      0
    );

    expect(() => order.complete({
      countryCode: "VN",
      rateBasisPoints: 1_000,
      taxVnd: 10_000
    })).toThrow("Order is not confirmed");

    expect(order.status).toBe("DRAFT");
  });
});
~~~

This test verifies invariants within a single instance. It does not replace transactions/optimistic locking when multiple processes read and write an order concurrently.

### 18.3. Renderer Contract Tests

The renderer should be tested against normalized `InvoiceView` objects: invoice number, monetary lines, currency/locale, encoding, and render errors. Do not test the renderer by constructing database rows or calling tax policy directly, as those belong to other responsibilities.

### 18.4. Repository Adapter Tests

The repository needs tests for domain ↔ persistence mapping, missing rows, schema versions, transactions, and optimistic concurrency when required by the contract. Tax tests should not be forced to change just because a database column name changes.

### 18.5. Notifier Adapter Tests

The notifier needs tests for payload, recipient, template version, provider errors, timeouts, retries, and idempotency/deduplication where applicable. Renderer tests do not need to know the email endpoint.

## 19. Testing the Use Case After Splitting

An orchestration test can use fake ports to verify the flow:

~~~typescript
describe("CompleteOrderUseCase", () => {
  it("coordinates tax, persistence, rendering and notification", async () => {
    const order = new Order(
      "order-5",
      "VN",
      100_000,
      "customer@example.test",
      "CONFIRMED",
      0
    );

    const events: string[] = [];

    const useCase = new CompleteOrderUseCase(
      {
        findById: async () => order,
        save: async () => {
          events.push("save");
        }
      },
      new SimpleTaxPolicy(),
      {
        fromOrder: current => {
          events.push("invoice-view");
          return {
            invoiceNumber: current.id,
            customerEmail: current.customerEmail,
            rows: [
              { label: "Subtotal", amountVnd: current.subtotalVnd },
              { label: "Tax", amountVnd: current.taxVnd }
            ],
            totalVnd: current.subtotalVnd + current.taxVnd
          };
        }
      },
      {
        render: async () => {
          events.push("render");
          return new Uint8Array([1, 2, 3]);
        }
      },
      {
        orderCompleted: async () => {
          events.push("notify");
        }
      }
    );

    const result = await useCase.execute({
      orderId: "order-5"
    });

    expect(result.orderId).toBe("order-5");
    expect(events).toEqual([
      "save",
      "invoice-view",
      "render",
      "notify"
    ]);
  });
});
~~~

This test illustrates the ordering of this specific implementation. When using real transactions/outbox, test through ports and integration tests to protect actual guarantees rather than locking the use case into an assumed sequence if the contract allows asynchronous processing.

### 19.1. Do Not Replace Responsibility Tests with One Giant Test

An end-to-end test can verify the overall process, but it should not be the only place verifying tax formulas, schema mapping, PDF formatting, and email delivery. Each boundary needs appropriate tests; end-to-end tests verify boundary integration.

## 20. Splitting Classes Can Expose Duplicate Code — Handle Selectively

When extracting `TaxPolicy`, you might discover `CheckoutTaxCalculator` and `InvoiceTaxCalculator` duplicate the same formula. If both implement **the same policy on the same version**, centralize the policy.

However, do not merge them if one produces a **tax estimate** and the other computes **tax actually assessed**, or if they apply different jurisdictions/versions. Formulas that look identical do not prove identical semantics.

### 20.1. Share Policies, Not Every Helper

A `roundCurrency()` function can be shared by multiple policies if the currency/rounding contract is identical. A `CommonBusinessHelper` class holding every utility function can easily become a new Large Class and coupling hub.

### 20.2. Avoid Creating Reverse Shotgun Surgery

If `TaxPolicy` only provides `rateForCountry()` while every consumer computes taxable base, exemptions, and rounding separately, the policy remains scattered. Identify **the full policy responsibility** to centralize, not just a single constant.

## 21. Avoid Feature Envy When Moving Behavior

A method in `OrderLifecycleService` might repeatedly read `order.countryCode`, `order.subtotalVnd`, and `order.status` before deciding state. Ask which part belongs to the order domain, which belongs to tax policy, and which is orchestration.

- Move state transitions into `Order` / `OrderLifecyclePolicy` when they represent order invariants.
- Move tax formulas into `TaxPolicy` because that is the tax responsibility.
- Keep the collaborator call sequence inside `CompleteOrderUseCase`.
- Do not move every method into `Order` merely because the method reads order data.

Proper **Move Method** reduces Feature Envy; moving to the wrong place can create a new Large Class.

## 22. Avoid Over-Splitting: When Not to Extract Class?

In some situations, leaving code together is the right choice:

1. Two methods only differ in internal formatting but belong to the same policy and owner.
2. A small class has high cohesion and no evidence of independent change.
3. A factory has just a few lines of construction and hides no dependency/lifecycle complexity.
4. A use case has many collaborators yet serves one orchestration responsibility.
5. A domain class has many operations that all protect one aggregate invariant.
6. A simple adapter is used in only one place and has no reason to be swapped.

Do not create a new interface, class, and file for every method. **Indirection costs** include navigation, wiring, test fixtures, dependency graphs, and onboarding. Split only when the benefit of isolating reasons to change outweighs these costs.

## 23. Boundaries Between Domain, Application, and Infrastructure

| Architectural Layer | Question It Answers | Examples |
| --- | --- | --- |
| **Domain** | What are the business rules and invariants? | TaxPolicy, Order.complete() |
| **Application** | Which steps does the use case coordinate? | CompleteOrderUseCase |
| **Infrastructure** | How do we call databases/providers or generate files? | OrderRepositoryAdapter, PdfAdapter, EmailAdapter |
| **Presentation** | How is data displayed? | Invoice response/formatter |

These layers can live in the same module/package depending on the architecture. You do not need separate deployment units or microservices to establish boundaries.

### 23.1. Dependency Direction

Application/domain code should depend on the contracts it needs; infrastructure implements those contracts. If `TaxPolicy` imports an ORM entity or `InvoiceRenderer` calls `OrderDatabase` directly, the boundary may be inverted.

### 23.2. Do Not Dump All Interfaces Into an "interfaces" Folder and Forget Ownership

An interface should live near the consumer/contract where it makes sense. An interface owned by the domain differs from one owned by an adapter. File location alone does not dictate dependency direction; **the import graph and ownership are what matter**.

## 24. Versioning and Historical Data

When separating responsibilities, check:

- Which date determines the applicable tax rate?
- Do historical orders store the tax breakdown and policy version?
- Must previously issued PDFs be reproduced identically?
- Do old email templates need replay or auditing?
- Can older persistence row versions still be read?
- Do public APIs/events add new fields or rename existing ones?
- Can worker retries execute notifications twice?

For example, an order completed last year should not automatically be re-rendered with a new logo, new tax rate, or new format if business rules require a **historical invoice record**. Artifact snapshots, template versions, or tax policy versions may be needed.

### 24.1. Do Not Apply Current Policy to Every Historical Record

Extracting `TaxPolicy` does not mean every record should invoke the current implementation. A `TaxPolicyVersionResolver` or persisted finalized snapshot may be required. Only add versioning mechanisms when audit/compliance truly requires them; do not build speculative version registries.

### 24.2. API Compatibility

If `OrderLifecycleService` is a public SDK used by external consumers outside the repository, splitting the class does not mean deleting the old method immediately. You can keep a compatibility facade that delegates to the new use case, mark it deprecated, and schedule removal by version.

## 25. Evidence-Based Refactoring Workflow

### Step 1 — Pick a Class and Observation Window

Choose a class showing frequent changes. Read recent tickets/PRs/commits over a representative cycle. Do not infer from a single large edit.

### Step 2 — Classify Reasons to Change

Build a class × reason table: policy, workflow, persistence, integration, presentation, security, performance. Note diff examples and owners. If multiple reasons are merely steps of the same policy, do not rush to split.

### Step 3 — Identify Contracts and Callers

Inspect public methods, callers, serialization, DI, jobs, plugins, and tests. Identify side effects, transactions, and historical data. Do not just text-search a single file and assume you found all consumers.

### Step 4 — Write Characterization Tests

Protect current outputs, exceptions, side-effect ordering, and state transitions. Test success, invalid inputs, missing data, unavailable dependencies, and retries where relevant.

### Step 5 — Pick the Clearest Axis of Change

For example, start with the tax policy because it has an independent formula and isolated tests. Extract a class/policy with meaningful inputs/outputs. Do not split every responsibility at once.

### Step 6 — Migrate Callers Incrementally

Replace legacy `calculateTax()` calls with `TaxPolicy`; keep compatibility wrappers if external callers exist. Check other consumers and avoid creating new policy duplicates.

### Step 7 — Extract Adapters and Presentation When Evidenced

Only extract PDF/email/persistence if they have distinct contracts and reasons to change. Use ports/adapters to isolate SDKs/ORMs so the domain stays unaware of external details.

### Step 8 — Keep Orchestration Consistent

Define save/render/notify ordering, transactions/outbox, mid-flow failures, retries, and idempotency. If changing the workflow itself, record it as a separate change with corresponding tests.

### Step 9 — Re-evaluate Change Coupling

After refactoring, walk through a hypothetical tax ticket, PDF ticket, and database ticket. Do components outside each axis still need edits? If so, inspect which contract is leaking.

### Step 10 — Stop When Cohesion Is Sufficient

Do not keep splitting merely because a new class has more than one method. Stop when each module has a cohesive set of responsibilities and callers depend on stable contracts.

## 26. Common Mistakes

### Mistake 1 — Using Line Count to Define Divergent Change

A short class can change for many reasons. A long class can be cohesive. Use history and requirements.

### Mistake 2 — Splitting Every Method Into Its Own Class

Increases navigation and wiring without necessarily reducing reasons to change. Group methods by policy/owner.

### Mistake 3 — Only Using Extract Function Inside the Same Class

Improves method readability, yet the class still changes for tax, PDF, DB, and email. Separate responsibilities across boundaries when evidenced.

### Mistake 4 — Splitting Use-Case Orchestration Into Too Many Layers

One workflow can require many collaborators. High dependency count does not automatically mean multiple reasons to change.

### Mistake 5 — Pushing Every Method Into the Domain Entity

The entity can become a God Object, depend on I/O, and violate boundaries. Keep domain policies, application orchestration, and adapters in their proper roles.

### Mistake 6 — Merging All Policies Into a CommonService

A global utility service can become a new convergence point. Share only rules with matching semantics and versions.

### Mistake 7 — Splitting Classes Along the Org Chart

Team ownership changes; code boundaries should follow responsibilities and stable directions of change, not just team names.

### Mistake 8 — Ignoring Side-Effect Ordering

Refactoring might accidentally shift save → render → notify to notify → save. Consequences differ even if the return value matches. Test ordering when it is part of the contract.

### Mistake 9 — Assuming Email Failure Means Not Sent

Timeouts can occur after the provider has already accepted the request. Use idempotency/deduplication and reconciliation rather than blind retries.

### Mistake 10 — Deleting Mappers Because They "Just Convert"

Mappers can guard schema versions, historical data, units, null semantics, and validation. Keep boundaries; simplify genuinely redundant pass-throughs.

### Mistake 11 — Mixing Bug Fixes with Behavior-Preserving Refactoring

If legacy code calculates tax wrongly, fixing the result changes behavior. Write separate acceptance criteria and tests; do not claim a pure behavior-preserving refactor.

### Mistake 12 — Looking Only at Commit Counts

A class with many commits across features can still be cohesive orchestration. Read the diff content, tickets, and tests.

### Mistake 13 — Creating an Interface for Every Collaborator

Abstraction helps only when protecting contracts, dependencies, or substitutability. A pure function may be enough.

### Mistake 14 — Letting Adapters Know Too Much Business Logic

An adapter can parse provider schemas, yet should not decide domain policies that do not belong to it. Map data and return standardized errors.

### Mistake 15 — Ignoring Policy Versions

Historical orders may need older tax/format versions. Applying current policy to all data can break audits.

### Mistake 16 — Treating Every Multi-Module Change as Shotgun Surgery

A public contract change or cross-team workflow may legitimately touch multiple modules. Distinguish contract-driven edits from accidental coupling.

## 27. Practice Exercises

### Exercise A — One Class, Four Tickets

`CustomerService` is edited for loyalty policy changes, email template updates, database changes, and CSV format changes.

**Hint:** Multiple independent axes of change exist. List the reasons, identify owners, and consider separate policy, notifier, repository, and exporter components.

### Exercise B — Large Yet Cohesive Class

`Money` has 18 methods for adding, subtracting, comparing, rounding, and converting under the same currency contract.

**Hint:** A high method count is not automatically Divergent Change. Check if the methods share the same responsibility and reason to change; currency conversion may need a separate policy/rate provider if it forms a different axis.

### Exercise C — One Long Method

`completeOrder()` validates, calculates tax, saves, renders PDF, and sends email.

**Hint:** Shows Long Method and signs of multiple responsibilities. Extract Function can improve readability, but reducing Divergent Change requires extracting appropriate policies/adapters.

### Exercise D — One Change, Many Classes

Changing VAT calculation requires editing checkout, report, invoice, and worker.

**Hint:** This points to Shotgun Surgery and Duplicate Code. Find the duplicated tax policy and establish a versioned authoritative source. Do not confuse it with one class having multiple reasons to change.

### Exercise E — Use Case with Many Dependencies

`CompleteOrderUseCase` calls repository, `TaxPolicy`, renderer, and notifier, yet only coordinates the completion workflow.

**Hint:** Many dependencies are not automatically a smell. Verify whether the use case implements their details or simply invokes contracts.

### Exercise F — Mapper Changing with Schema

`OrderMapper` has to be edited whenever DB columns change and whenever v1/v2 event fields change.

**Hint:** The mapper may hold a shared responsibility for translating external schemas to domain models. Consider separating versioned decoders if each schema has distinct semantics; do not push mapping into the domain just to remove a class.

### Exercise G — Notification Timeout

The email provider times out after receiving the request; the service retries and the customer receives two emails.

**Hint:** This is an integration reliability/idempotency issue, not just Divergent Change. Isolate the notifier adapter and use a deduplication key/outbox where required.

### Exercise H — Changing Logo Breaks Tax Tests

Changing the PDF header causes `TaxPolicy` unit tests to fail because the test instantiates the entire `OrderLifecycleService`.

**Hint:** Test coupling may reflect mixed boundaries. Write isolated tax policy tests and separate renderer tests; keep integration tests for the use case.

### Exercise I — Over-Splitting

An `InvoiceRenderer` class has `render()` and `formatMoney()`; the team wants to extract a separate `MoneyFormatter` even though it is only used in one place.

**Hint:** Check the reason to change. If money formatting belongs to the renderer's locale and has no independent contract, keeping a private function may be sufficient.

### Exercise J — Multiple Owners, One Policy

Both tax and invoicing teams modify how tax breakdowns are represented due to a new legal requirement.

**Hint:** Not necessarily a reason to split far apart. Define a shared tax breakdown contract and version; the renderer consumes the contract. Multiple teams participating do not alone prove two separate responsibilities.

### Exercise K — Adapter and Domain Entangled

`TaxPolicy` imports an ORM entity and reads `row.tax_rate_column`.

**Hint:** The domain depends on the persistence schema. Move mapping to the repository/adapter and pass normalized `TaxFacts`.

### Exercise L — Intentional Workflow Change

A new requirement states that emails may only be sent after the invoice is durably stored. `CompleteOrderUseCase` must change its orchestration order.

**Hint:** This can belong to the same workflow responsibility. Write tests for ordering, transactions/outbox, and failure behavior; do not split the use case merely to avoid editing it.

### Exercise M — High Churn Metric

`OrderApplicationService` has the highest churn in the repository, yet all commits update use-case orchestration steps.

**Hint:** Churn is a signal, not a conclusion. Read tickets and check whether policy details are leaking into the file; if the class only coordinates cohesively, it can stay.

### Exercise N — Point-in-Time Tax Policy

Last year's orders must be recalculated at the tax rate effective at that time, yet the system only has the current policy.

**Hint:** Needs tax policy versioning/effective dates or snapshots. Splitting classes alone does not solve historical data; add contracts and migrations/tests.

## 28. Divergent Change Diagnostic Checklist

- [ ] I can state the **independent types of requirements** that forced the class to change.
- [ ] I used real tickets/commits/diffs/tests, not just a gut feeling that the class is big.
- [ ] I distinguished Divergent Change from Shotgun Surgery by direction of change.
- [ ] I checked Long Method, Large Class, Duplicate Code, and Feature Envy as related signals without auto-labeling.
- [ ] I know which policy or contract each group of methods protects.
- [ ] I distinguished domain policy, workflow orchestration, persistence, rendering, and notification.
- [ ] I did not split methods/classes solely to reduce LOC or line count.
- [ ] I preserved mappers responsible for schema/version/validation.
- [ ] I did not let the domain depend on ORMs, provider SDKs, or PDF libraries.
- [ ] I designed inputs/outputs around meaningful facts and results.
- [ ] I protected public APIs, events, historical data, and policy versions.
- [ ] I wrote characterization tests before changing structure.
- [ ] I tested each responsibility and kept integration tests for the workflow.
- [ ] I protected side-effect ordering, transactions, retries, and idempotency.
- [ ] I separated bug fixes/policy changes from behavior-preserving refactoring.
- [ ] I examined change coupling, churn, and test coupling without using them as the sole verdict.
- [ ] I avoided God Objects, `CommonService`, and interfaces without clear contracts.
- [ ] I stopped refactoring once modules were cohesive enough and unrelated changes were isolated.

## 29. Conclusion

**Divergent Change indicates that a class has multiple independent reasons to change.** A service may be edited for tax laws, invoice templates, databases, and email providers; that is a responsibility risk even if the class is not overly long. Read tickets, change history, callers, and tests to identify truly independent axes. Do not confuse it with Shotgun Surgery, where a single change forces edits across many classes.

Evidence-based refactoring usually starts by **moving each policy or integration detail to a boundary with a clear owner**, while keeping the use case responsible for orchestration. Yet you do not need to split every method into a class: a cohesive domain object can have many behaviors, a use case can have many collaborators, and a mapper may be worth keeping to guard schema/versions. Success is demonstrated when **a change along one axis requires fewer edits to unrelated responsibilities**, while behavior, contracts, and workflow reliability remain protected by tests.
