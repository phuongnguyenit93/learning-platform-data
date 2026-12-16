# Separating a Class That Combines Business Logic, Persistence, and Presentation

A class can start out very clean: receive an invoice creation request, calculate the total amount, save to the database, and return the result. After a few additions, the same class checks permissions, applies taxes, reads ORM entities, updates transactions, builds HTML/PDF, sends emails, and constructs the HTTP response. Each part has a reason to exist, yet they change for different causes. When tax rules change, the class must be edited; when the schema changes, the class must also be edited; when the UI changes, the class must be edited again.

That is a sign the class is carrying multiple responsibilities. The risk is not just line count. A presentation change can inadvertently skew business logic; an ORM change can force pricing tests to be updated; an email-sending failure can cause the invoice transaction to roll back. Readers struggle to tell which rule is the authoritative source, and tests have to spin up both a database and HTTP just to verify a calculation.

The solution is to separate by **reasons to change and contract ownership**. Domain holds business rules and invariants. Application orchestrates a use case. Persistence adapters handle data mapping and executing queries/writes. Presentation receives requests, converts them into suitable inputs, and formats outputs for consumers. Layers collaborate through explicit contracts, with dependencies pointing in a direction that keeps business logic independent of frameworks or infrastructure.

This lesson belongs to the **Scenarios and Practice** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them with context, tests, and metrics, and select appropriate refactorings. This lesson focuses on **separating a class that combines business logic, persistence, and presentation**, and how to verify that separating responsibilities truly makes the system easier to change.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify classes that mix business rules, persistence, and presentation.
- Distinguish domain logic, application orchestration, data access, and presentation mapping.
- Determine responsibilities based on reasons to change, invariants, and contracts—not just method count.
- Design domain models/policies independent of ORMs, HTTP, or template engines.
- Create repository ports and persistence adapters with explicit mapping.
- Separate request/response DTOs from domain entities and persistence models.
- Preserve transaction boundaries and side-effect ordering when moving code.
- Choose between entity methods, domain policies, application services, and presenters.
- Plan slice-by-slice refactoring with characterization tests and caller migration.
- Verify behavior using unit, component, contract, integration, and end-to-end tests.
- Avoid creating pointless forwarding layers, God Services, or ownerless abstractions.
- Evaluate outcomes through change coupling, test isolation, defects, and time to change.

## 2. Scenario: `InvoiceManager` Does Everything

Suppose a sales system has the following class:

~~~typescript
type CreateInvoiceRequest = {
  orderId: string;
  includeTax: boolean;
};

class InvoiceManager {
  constructor(
    private readonly db: any,
    private readonly http: any
  ) {}

  async create(request: CreateInvoiceRequest): Promise<any> {
    const order = await this.db.order.findUnique({
      where: { id: request.orderId },
      include: { customer: true, items: true }
    });

    if (!order) {
      return {
        statusCode: 404,
        body: { error: "ORDER_NOT_FOUND" }
      };
    }

    if (order.status !== "PAID") {
      return {
        statusCode: 409,
        body: { error: "ORDER_NOT_PAID" }
      };
    }

    let subtotal = 0;

    for (const item of order.items) {
      if (item.quantity <= 0 || item.unitPrice < 0) {
        throw new Error("Invalid invoice line");
      }

      subtotal += item.quantity * item.unitPrice;
    }

    const tax = request.includeTax
      ? Math.round(subtotal * order.taxRate)
      : 0;

    const total = subtotal + tax;

    const invoice = await this.db.$transaction(async (tx: any) => {
      const created = await tx.invoice.create({
        data: {
          orderId: order.id,
          customerName: order.customer.name,
          subtotal,
          tax,
          total,
          status: "ISSUED"
        }
      });

      await tx.order.update({
        where: { id: order.id },
        data: { invoiceId: created.id }
      });

      return created;
    });

    const html =
      "<html><body><h1>Invoice " + invoice.id + "</h1>" +
      "<p>" + order.customer.name + "</p>" +
      "<p>Total: " + total + "</p></body></html>";

    await this.http.post("/email/send", {
      to: order.customer.email,
      subject: "Your invoice",
      html
    });

    return {
      statusCode: 201,
      body: {
        invoiceId: invoice.id,
        subtotal,
        tax,
        total,
        html
      }
    };
  }
}
~~~

This simplified example shows a single method doing at least six things:

1. Reading order and customer data via the ORM.
2. Deciding whether the order is eligible for invoice issuance.
3. Validating and calculating monetary amounts.
4. Writing the invoice and updating the order inside a transaction.
5. Constructing HTML.
6. Making an HTTP call to send email and building the response.

The `includeTax` field in the request is also a questionable design choice: clients should not arbitrarily opt out of tax obligations if that is governed by jurisdiction or order policy. The example intentionally retains this detail to illustrate how transport inputs can intrude on business rules; when refactoring, tax policy must come from a trusted business source.

### 2.1. Signals to Investigate

- **Large Class:** if `InvoiceManager` also contains preview, cancel, refund, export, and retry, the class has multiple reasons to change.
- **Long Method:** `create()` mixes querying, validation, calculation, persistence, and presentation.
- **Feature Envy:** calculation reads many fields from ORM order/item/customer objects without owning an appropriate model or policy.
- **Duplicate Code:** tax/total calculations may be copied across checkout, invoice PDFs, and reports.
- **Shotgun Surgery:** changing tax rules or customer field names forces edits across many consumers.

Do not conclude from a snippet alone. Read callers, tests, schema mappings, and other invoice creation flows. Some logic may be a workflow-specific requirement; do not merge things simply because they live in the same class.

### 2.2. Different Axes of Change

| Mixed Concern | Usually Changes Because Of |
| --- | --- |
| Order issuance eligibility | Business rules and lifecycle |
| Subtotal/tax/total calculation | Pricing, tax, and rounding policies |
| ORM queries and row mapping | Schema, database, persistence strategy |
| Transactions and concurrency | Data consistency |
| HTML/PDF/email templates | Branding, language, layout |
| HTTP status and JSON response | API contract, client compatibility |
| Email/provider retries | Operations and external integrations |

If the same class changes for all of these reasons, that is strong evidence for separating responsibilities.

## 3. Distinguishing the Four Roles

Not every project needs exactly four classes or four packages. The four roles below are a way to think about ownership.

| Role | Primary Responsibility | Should Not Own |
| --- | --- | --- |
| **Domain** | Business rules, invariants, calculations, and transitions | HTTP requests, SQL syntax, ORM entities, HTML |
| **Application** | Use-case orchestration, authorization orchestration, transaction flow, calling ports | Query details, template markup, duplicated domain rules |
| **Persistence** | Data reads/writes, mapping, transaction implementation, concurrency control | Arbitrary business decisions |
| **Presentation** | Request parsing, transport-shape validation, response mapping, HTML/PDF/views | Source of truth for business rules |

### 3.1. Domain: What Must Be True?

Domain answers questions such as:

- In what status can an order have an invoice issued?
- Does an invoice line have valid quantity and unit price?
- By what rules are totals calculated and rounded?
- Can an issued invoice have its lines modified?
- Must the currency be the same across all lines?

These rules must hold regardless of whether data arrives via HTTP, a batch job, a message consumer, or a CLI.

### 3.2. Application: In What Order Does the Use Case Run?

Application orchestration answers:

- Which order/invoice is loaded?
- Where are permissions checked?
- Which domain behavior is invoked?
- Within which transaction are results saved?
- How are events/outbox records written?
- Which result is returned to the controller or consumer?

Application services orchestrate, but should not rewrite tax calculations inside every use case.

### 3.3. Persistence: How Is Data Stored and Restored?

Persistence adapters know about database drivers, ORMs, tables, indexes, transactions, and mapping. They translate between domain models and database representations.

Repository ports should express the needs of the use case—for example, loading an order with sufficient data to issue an invoice or saving an invoice with an expected version. Ports should not expose table names or SQL strings to the domain.

### 3.4. Presentation: How Is Data Received and Displayed?

Presentation handles HTTP statuses, JSON shapes, localization, HTML, PDF layouts, or view models. It converts transport inputs into command/query inputs and converts results into appropriate responses.

A response DTO can include subtotal, tax, and total, but should not be where those numbers are computed.

## 4. Dependency Direction and Target Architecture

A commonly useful structure:

~~~mermaid
flowchart TD
    HTTP[HTTP Controller] --> APP[Application Use Case]
    APP --> DOMAIN[Domain Model / Policy]
    APP --> REPO[Repository Port]
    APP --> OUTBOX[Outbox Port]
    REPO --> SQL[SQL / ORM Adapter]
    OUTBOX --> DB[Outbox Persistence Adapter]
    HTTP --> RESP[Response Mapper]
    DOC[Document Worker] --> APP2[Document Use Case]
    APP2 --> DOMAIN
    APP2 --> RENDER[Document Renderer Port]
    RENDER --> PDF[PDF / HTML Adapter]
~~~

Application and domain define or use inner contracts; outer adapters implement those contracts. Domain does not import controllers, ORMs, or template engines.

### 4.1. Dependency Inversion

Instead of domain calling a concrete database, application receives a repository port. The composition root constructs the real adapter and injects it into the use case.

This enables:

- Unit testing the domain without a database.
- Testing use cases with fake repositories.
- Swapping ORMs without changing domain behavior.
- Controlling transactions at the persistence/application boundary.
- Avoiding presentation dependencies on internal ORM models.

### 4.2. Do Not Turn Diagrams into Rigid Package Rules

A small system may use a few modules and functions instead of many classes. A serverless app may organize files differently. What matters is **dependencies and ownership**, not folder names or layer counts.

## 5. Designing a Domain Model for Invoices

Start with the business concepts that need protection. For example:

~~~typescript
type Currency = "VND" | "USD";

type Money = Readonly<{
  amountMinor: number;
  currency: Currency;
}>;

type InvoiceLine = Readonly<{
  description: string;
  quantity: number;
  unitPrice: Money;
}>;

type InvoiceTotals = Readonly<{
  subtotal: Money;
  tax: Money;
  total: Money;
}>;

type TaxPolicy = Readonly<{
  rateBasisPoints: number;
}>;
~~~

Use integer minor units to avoid floating-point errors in monetary calculations. For VND, the minor unit in the example must be clearly defined according to how the system stores it; do not assume every currency has the same number of decimal places.

### 5.1. Extracting Pure Calculations

~~~typescript
function calculateInvoiceTotals(
  lines: readonly InvoiceLine[],
  taxPolicy: TaxPolicy
): InvoiceTotals {
  if (lines.length === 0) {
    throw new Error("Invoice requires at least one line");
  }

  const currency = lines[0].unitPrice.currency;

  if (
    !Number.isInteger(taxPolicy.rateBasisPoints) ||
    taxPolicy.rateBasisPoints < 0
  ) {
    throw new Error("Invalid tax rate");
  }

  let subtotalMinor = 0;

  for (const line of lines) {
    if (!Number.isInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("Quantity must be a positive integer");
    }

    if (
      line.unitPrice.currency !== currency ||
      !Number.isInteger(line.unitPrice.amountMinor) ||
      line.unitPrice.amountMinor < 0
    ) {
      throw new Error("Invalid line price or currency");
    }

    subtotalMinor += line.quantity * line.unitPrice.amountMinor;
  }

  const taxMinor = Math.round(
    subtotalMinor * taxPolicy.rateBasisPoints / 10_000
  );

  return {
    subtotal: {
      amountMinor: subtotalMinor,
      currency
    },
    tax: {
      amountMinor: taxMinor,
      currency
    },
    total: {
      amountMinor: subtotalMinor + taxMinor,
      currency
    }
  };
}
~~~

This is a simple policy example, not a complete tax rule engine. Real systems may need tax categories, jurisdictions, exemptions, inclusive taxes, compound taxes, per-line or invoice-total rounding, effective dates, and currency precision. Those semantics must be confirmed with the business owner.

### 5.2. Why Does Calculation Belong to Domain?

Calculation needs no database, HTTP, or HTML. It only needs business data and policy. The same function can be used by checkout, invoice, and preview if the semantics are truly identical.

If invoicing has different rules from checkout, do not force them to share one function. Create separate policies with clear names and contracts.

### 5.3. Entity or Domain Policy?

Place behavior on an entity when it protects that entity's own invariants. Use a domain policy/service when a rule coordinates multiple aggregates or depends on an independent policy. Do not create a class just to wrap a pure calculation that has no state or separate contract.

## 6. Invoice Aggregate Protecting Its Lifecycle

Minimal model example:

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

type InvoiceSnapshot = Readonly<{
  id: string;
  orderId: string;
  lines: readonly InvoiceLine[];
  status: InvoiceStatus;
  totals: InvoiceTotals | null;
  issuedAt: number | null;
  version: number;
}>;

class Invoice {
  private constructor(private current: InvoiceSnapshot) {}

  static draft(input: {
    id: string;
    orderId: string;
    lines: readonly InvoiceLine[];
    version: number;
  }): Invoice {
    if (input.lines.length === 0) {
      throw new Error("Invoice requires lines");
    }

    return new Invoice({
      id: input.id,
      orderId: input.orderId,
      lines: input.lines,
      status: "DRAFT",
      totals: null,
      issuedAt: null,
      version: input.version
    });
  }

  issue(
    taxPolicy: TaxPolicy,
    issuedAt: number
  ): void {
    if (this.current.status !== "DRAFT") {
      throw new Error("Only a draft invoice can be issued");
    }

    const totals = calculateInvoiceTotals(
      this.current.lines,
      taxPolicy
    );

    this.current = {
      ...this.current,
      status: "ISSUED",
      totals,
      issuedAt
    };
  }

  snapshot(): InvoiceSnapshot {
    return this.current;
  }
}
~~~

The entity enforces lifecycle invariants: only `DRAFT` can be issued; `totals` and `issuedAt` are set on state transition. It does not call SQL, create HTTP responses, or render PDFs.

### 6.1. Do Not Let Public Setters Break Invariants

A class with a public `setStatus("ISSUED")` allows callers to bypass calculation and validation. The `issue()` method expresses the business action, performs checks, and updates state under a single contract.

### 6.2. Snapshots Are Not Necessarily Persistence Schemas

`InvoiceSnapshot` is a domain structure for reading/writing state in the example. Adapters can still map it to tables, JSON columns, or ORM records. Do not force domain models to carry ORM annotations or base classes.

## 7. Application Use Case Orchestrating Invoice Issuance

Define the required ports:

~~~typescript
interface OrderReader {
  findOrderForInvoice(orderId: string): Promise<{
    id: string;
    status: "PAID" | "DRAFT" | "CANCELLED";
    lines: readonly InvoiceLine[];
    taxPolicy: TaxPolicy;
  } | null>;
}

interface InvoiceRepository {
  insertIssued(invoice: InvoiceSnapshot): Promise<void>;
}

interface InvoiceIdGenerator {
  nextId(): string;
}

interface Clock {
  nowEpochMs(): number;
}

interface Outbox {
  add(event: {
    type: "InvoiceIssued";
    invoiceId: string;
    orderId: string;
  }): Promise<void>;
}

interface InvoiceAuthorization {
  canIssue(actorId: string, orderId: string): Promise<boolean>;
}

interface IssueInvoiceTransaction {
  orders: OrderReader;
  invoices: InvoiceRepository;
  outbox: Outbox;
}

interface UnitOfWork {
  run<T>(
    work: (tx: IssueInvoiceTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

Use case:

~~~typescript
type IssueInvoiceCommand = Readonly<{
  orderId: string;
  actorId: string;
}>;

type IssueInvoiceResult =
  | Readonly<{
      ok: true;
      invoiceId: string;
      totals: InvoiceTotals;
    }>
  | Readonly<{
      ok: false;
      reason: "FORBIDDEN" | "ORDER_NOT_FOUND" | "ORDER_NOT_PAID";
    }>;

class IssueInvoiceUseCase {
  constructor(
    private readonly unitOfWork: UnitOfWork,
    private readonly authorization: InvoiceAuthorization,
    private readonly ids: InvoiceIdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(
    command: IssueInvoiceCommand
  ): Promise<IssueInvoiceResult> {
    const allowed = await this.authorization.canIssue(
      command.actorId,
      command.orderId
    );

    if (!allowed) {
      return { ok: false, reason: "FORBIDDEN" };
    }

    return this.unitOfWork.run(async tx => {
      const order = await tx.orders.findOrderForInvoice(
        command.orderId
      );

      if (!order) {
        return { ok: false, reason: "ORDER_NOT_FOUND" };
      }

      if (order.status !== "PAID") {
        return { ok: false, reason: "ORDER_NOT_PAID" };
      }

      const invoice = Invoice.draft({
        id: this.ids.nextId(),
        orderId: order.id,
        lines: order.lines,
        version: 0
      });

      invoice.issue(
        order.taxPolicy,
        this.clock.nowEpochMs()
      );

      const snapshot = invoice.snapshot();

      if (!snapshot.totals) {
        throw new Error("Issued invoice must have totals");
      }

      await tx.invoices.insertIssued(snapshot);
      await tx.outbox.add({
        type: "InvoiceIssued",
        invoiceId: snapshot.id,
        orderId: snapshot.orderId
      });

      return {
        ok: true,
        invoiceId: snapshot.id,
        totals: snapshot.totals
      };
    });
  }
}
~~~

`UnitOfWork` opens a transaction, creates adapters bound to that transaction, and commits when the callback completes; if the callback throws, it rolls back. In the example, the order is read, the invoice is saved, and the outbox event is recorded within the same transaction. Do not call email, HTTP, or renderers inside this transaction.

### 7.1. Application Services Are Not the Place for Every Rule

The use case can check whether the actor is permitted via an authorization policy, load data, call `invoice.issue()`, save, and emit events. Do not duplicate tax calculations or state transitions here.

### 7.2. Do Not Trust `actorId` from the Request Body

Actor identity must come from a trusted authenticated principal/security context. A command having `actorId` only illustrates application context; controllers must not let clients arbitrarily choose the actor.

### 7.3. Transaction Boundaries Need to Be Explicit

`UnitOfWork` is an application contract used to group operations that require atomicity. The interface is already shown in the use case example above; its implementation belongs to the persistence adapter:

~~~typescript
class OrmUnitOfWork implements UnitOfWork {
  constructor(private readonly orm: OrmClient) {}

  run<T>(
    work: (tx: IssueInvoiceTransaction) => Promise<T>
  ): Promise<T> {
    return this.orm.transaction(async (session: OrmSession) => {
      const tx: IssueInvoiceTransaction = {
        orders: new OrmOrderReader(session),
        invoices: new OrmInvoiceRepository(session),
        outbox: new OrmOutbox(session)
      };

      return work(tx);
    });
  }
}
~~~

Transaction/session method names depend on the ORM. The key point is that adapters inside the callback share the same session/transaction. Do not hold a transaction open while making network calls or rendering PDFs.

## 8. Persistence Adapters and Mapping

The repository implementation knows the ORM/database:

~~~typescript
class OrmInvoiceRepository implements InvoiceRepository {
  constructor(private readonly orm: OrmClient) {}

  async insertIssued(invoice: InvoiceSnapshot): Promise<void> {
    await this.orm.invoice.create({
      data: {
        id: invoice.id,
        orderId: invoice.orderId,
        linesJson: JSON.stringify(invoice.lines),
        status: invoice.status,
        totalsJson: JSON.stringify(invoice.totals),
        issuedAt: invoice.issuedAt,
        version: invoice.version
      }
    });
  }
}
~~~

This is an insert operation for a new invoice; an appropriate unique constraint (such as one official invoice per order) prevents duplicate creation. If a use case updates an existing invoice, use a separate update method with expected version / optimistic locking and test conflicts. Do not use a single ambiguous method for both insert and update when the two operations have different contracts.

### 8.1. Explicit Mapping

The persistence record can differ from the domain snapshot:

~~~typescript
type InvoiceRow = {
  invoice_id: string;
  order_id: string;
  status_code: string;
  subtotal_minor: number | null;
  tax_minor: number | null;
  total_minor: number | null;
  currency_code: string | null;
  issued_at_ms: number | null;
  version_no: number;
};
~~~

The adapter is responsible for:

- Converting `snake_case` to domain fields.
- Decoding status codes and schema versions.
- Parsing totals/currency.
- Detecting invalid records.
- Handling legacy records and migrations.
- Executing transactions, locking, and queries.

Do not let controllers know column names or domain entities carry ORM records directly.

### 8.2. Repositories Should Not Become God Repositories

Do not create an `InvoiceRepository` with hundreds of methods serving every screen and report. Contracts should serve use cases or query groups with clear ownership. Reporting queries may need dedicated read models rather than being forced into aggregate repositories.

## 9. Presentation: Controllers and Response Mappers

The controller receives the transport request, extracts identity from the security context, calls the use case, and maps the result to an HTTP response.

~~~typescript
type HttpRequest = {
  params: { orderId: string };
  principal: { userId: string };
};

type HttpResponse = {
  status: number;
  body: unknown;
};

class IssueInvoiceController {
  constructor(
    private readonly useCase: IssueInvoiceUseCase
  ) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const result = await this.useCase.execute({
      orderId: request.params.orderId,
      actorId: request.principal.userId
    });

    if (!result.ok) {
      if (result.reason === "FORBIDDEN") {
        return {
          status: 403,
          body: { error: "FORBIDDEN" }
        };
      }

      if (result.reason === "ORDER_NOT_FOUND") {
        return {
          status: 404,
          body: { error: "ORDER_NOT_FOUND" }
        };
      }

      return {
        status: 409,
        body: { error: "ORDER_NOT_PAID" }
      };
    }

    return {
      status: 201,
      body: {
        invoiceId: result.invoiceId,
        totals: {
          subtotal: result.totals.subtotal.amountMinor,
          tax: result.totals.tax.amountMinor,
          total: result.totals.total.amountMinor,
          currency: result.totals.total.currency
        }
      }
    };
  }
}
~~~

The controller does not recalculate totals, query the ORM, or build PDFs. It turns requests into commands and results into HTTP responses.

### 9.1. Request Validation Differs from Domain Validation

The controller/decoder checks route parameters, JSON shapes, and data types. Domain still enforces invariants such as positive quantities, consistent currencies, and issuing only from `DRAFT`. Never rely solely on frontend validation.

### 9.2. Response DTOs Are Not Domain Entities

DTOs can change with API versions or client needs. Do not return raw ORM objects or domain aggregates because doing so turns internal fields into public contracts and creates reverse coupling.

## 10. Presentation for PDF/HTML and Email

A PDF/HTML document is a representation of an invoice. The renderer receives a prepared document view model:

~~~typescript
type InvoiceDocumentView = Readonly<{
  invoiceNumber: string;
  customerDisplayName: string;
  lines: readonly {
    description: string;
    quantityText: string;
    lineTotalText: string;
  }[];
  subtotalText: string;
  taxText: string;
  totalText: string;
  currency: string;
}>;

interface InvoiceDocumentRenderer {
  render(
    view: InvoiceDocumentView
  ): Promise<Uint8Array>;
}
~~~

A mapper transforms the domain result into a view model; the renderer uses a template/PDF library to produce bytes. Locale details, currency formatting, fonts, and layout belong to presentation policy. Pricing rules remain in domain.

### 10.1. Do Not Let Templates Compute Business Logic

Templates can display already-calculated totals, but should not recalculate tax or discounts. If templates contain monetary logic, PDFs and JSON responses can display two different figures.

### 10.2. Do Not Let Domain Know About HTML

Domain should not have a `generateHtml()` method or import React/PDF libraries. When branding or formatting changes, domain behavior should not need to change.

### 10.3. Email Is a Side Effect, Not Mere Presentation Mapping

Email may be generated by a notification adapter or worker. Retries, deduplication, recipient privacy, and failure semantics must be defined. Do not send email inside a database transaction that holds locks.

## 11. Handling Side Effects and Transactions in the Right Order

In the original example, the database transaction committed before sending the email. That avoided holding a transaction open during a network call, yet if the email fails, the invoice has already been issued.

You should not solve this by sending the email before committing; if the database rolls back, the email would announce an invoice that does not exist.

A common pattern is the transactional outbox:

1. In a single transaction, save the invoice and the outbox event.
2. Commit the transaction.
3. A worker reads unprocessed outbox events.
4. Render documents or send notifications.
5. Record processing status/attempts.
6. Retry with an idempotency key on transient failures.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant U as IssueInvoiceUseCase
    participant D as Domain Invoice
    participant DB as Database + Outbox
    participant W as Worker
    participant P as PDF/Email Adapter
    C->>U: IssueInvoice command
    U->>DB: Load paid order
    DB-->>U: Order data
    U->>D: issue(policy, time)
    D-->>U: Issued invoice state
    U->>DB: Save invoice + outbox in one transaction
    DB-->>U: Commit
    U-->>C: Issued result
    W->>DB: Read pending event
    DB-->>W: InvoiceIssued
    W->>P: Render/send
    P-->>W: Success or retryable failure
    W->>DB: Mark event processed
~~~

The diagram illustrates a worker-based workflow. Simpler systems may use other mechanisms, but must clearly define behavior when saving succeeds and email/rendering fails.

### 11.1. Outbox Does Not Guarantee Exactly-Once Delivery

A worker can send successfully and crash before marking the event processed. The event will be read again. Consumers need idempotency/deduplication or operations that are safe when repeated.

### 11.2. Separate Document Generation from Issuance When Appropriate

If PDF generation is heavy or depends on an external renderer, a separate worker can generate the document after the invoice is issued. If an API must return a PDF synchronously, the use case can call the renderer via a port after commit with clear retry states. Choose based on SLA and user semantics.

## 12. Avoiding Moving Business Rules into Controllers or Repositories

A flawed refactoring may merely shift code from the old class into different classes:

- The controller calculates tax because it receives `includeTax`.
- The repository decides whether an order can be issued based on a status string.
- The template calculates totals for display.
- An ORM hook automatically changes invoice status on save.
- A generic manager once again orchestrates everything.

That is not good separation of responsibilities.

### 12.1. Controllers Do Not Own Invariants

Controllers know transport contracts, but other entry points like batch jobs must also obey domain rules. If only the controller checks order status, batch jobs can bypass it.

### 12.2. Repositories Do Not Own Business Policies

Repositories can execute queries and atomic conditional updates. They should not alter domain policies outside the contract.

### 12.3. ORM Hooks Can Hide Side Effects

Lifecycle hooks are convenient, yet saving an invoice could unexpectedly send email, calculate charges, or update orders. Use hooks for mapping or technical behavior with clear contracts; avoid hiding business use cases inside automatic callbacks.

## 13. Testing After Separating Layers

Each layer requires appropriate evidence.

| Layer | Primary Tests | What to Verify |
| --- | --- | --- |
| Domain | Unit tests | Money, tax, rounding, invoice lifecycle/invariants |
| Application | Component tests with fake ports | Orchestration order, results, authorization outcomes, outbox intent |
| Persistence adapter | Integration/contract tests | Mapping, queries, transactions, locking, migrations |
| Presentation | Controller/renderer tests | Request/response mapping, HTTP status, locale/layout |
| End-to-end | Critical workflows | Invoice creation, persistence, events, and document delivery |

### 13.1. Domain Unit Tests

Verify:

- An invoice without lines is rejected.
- Non-positive quantities are rejected.
- Mismatched currencies are rejected.
- Rounding matches the confirmed policy.
- Only `DRAFT` can be issued.
- Successful issuance sets `totals` and `issuedAt`.
- A second issue command does not alter state.

### 13.2. Application Tests

Use fake repositories, a fixed clock, and a recording outbox to verify:

- Unauthorized actor returns `FORBIDDEN`.
- Missing order returns `ORDER_NOT_FOUND`.
- Unpaid order returns `ORDER_NOT_PAID`.
- Valid order creates an invoice.
- Invoice and outbox are requested to save in the same transaction.
- Duplicate invoice is rejected by unique constraint and mapped to the appropriate result/error.
- Renderer/email is not called directly if the workflow uses outbox.

### 13.3. Persistence Integration Tests

Use a test database to verify:

- Domain/persistence mapping.
- Inserts/updates and unique constraints.
- Transaction rollbacks.
- Optimistic locking.
- Outbox committed together with the invoice.
- Legacy data migration.
- Timestamp/currency/decimal precision.

In-memory fakes do not prove real database transaction isolation or locking.

### 13.4. Presentation Tests

Controller tests verify:

- Route/JSON validation.
- Identity comes from the principal.
- Domain/application results map to the right HTTP statuses.
- Responses do not leak ORM fields.
- Versioned DTOs preserve compatibility.

Renderer tests verify content, locale, escaping, and layout. Snapshot tests can help, but must be reviewed when templates change.

## 14. Slice-by-Slice Refactoring

You do not need to build the entire new architecture at once. You can migrate incrementally.

### Slice 0 — Inventory and Characterization

- Find all callers of `InvoiceManager`.
- Record behavior: order statuses, calculations, transactions, responses, and emails.
- Confirm rounding/tax policies with the owner.
- Write characterization tests for outputs and side effects.
- Record baseline failures.

### Slice 1 — Extract Pure Calculations

Extract calculations into functions/policies that do not access the ORM. Keep identical inputs/outputs. Run domain unit tests and caller regression tests.

### Slice 2 — Introduce Domain Types/Invariants

Replace ambiguous primitive fields with `Money`, `InvoiceLine`, and `InvoiceStatus` where they help express the contract. Do not change schemas or APIs in this slice unless necessary.

### Slice 3 — Extract Repository Ports and Adapters

Create persistence contracts and ORM adapters. Move queries, mapping, and transactions in a testable step. Run fake tests and database integration tests.

### Slice 4 — Extract Application Use Case

Move orchestration into `IssueInvoiceUseCase`. The old controller can call the new use case through a temporary adapter to preserve the API.

### Slice 5 — Extract Presentation

Move response mapping and HTML/PDF rendering to presenters/renderers. Verify output and escaping. Do not let templates calculate business values.

### Slice 6 — Handle Notifications/Outbox

If reliability requires it, move emails/events into an outbox workflow. Test failures, retries, and duplicate deliveries.

### Slice 7 — Migrate Consumers and Remove the Old Path

Migrate batch jobs, admin endpoints, or reporting consumers group by group. Once no callers use the old `InvoiceManager`, delete the old implementation and compatibility adapters.

### 14.1. Preserving Compatibility During Transition

If multiple clients call the old API, the controller can keep the route and response while the internal use case changes. You do not have to change public APIs just because the domain model changed.

### 14.2. Avoiding Two Sources of Truth

Do not let the old `InvoiceManager` and the new `IssueInvoiceUseCase` calculate tax with two different implementations for a long period. Use one owned policy, migrate consumers gradually, and track remaining copies.

## 15. Choosing Where a Method Belongs: Entity, Policy, Use Case, or Adapter?

| Question | Typical Appropriate Place |
| --- | --- |
| Does this condition always hold for an `Invoice`? | `Invoice` aggregate/entity |
| Calculating amounts from multiple lines and a tax policy? | Domain function/policy |
| Loading an order, calling `invoice.issue`, and saving results? | Application use case |
| Converting SQL rows into domain objects? | Persistence mapper/adapter |
| Converting JSON requests into commands? | Controller/request decoder |
| Converting totals into JSON responses? | Response mapper |
| Building locale-specific PDF/HTML? | Presentation renderer |
| Sending events after commit? | Outbox worker/integration adapter |
| Is the actor allowed to issue an invoice? | Authorization policy/application boundary |

This is an ownership guide, not an absolute law. A domain policy may live inside an aggregate if it only concerns that aggregate's invariants. A presenter can be a pure function if mapping is simple.

## 16. Connection to Code Smells in the Module

| Smell | Manifestation in a Mixed-Responsibility Class | Refactoring to Consider |
| --- | --- | --- |
| **Large Class** | One class changes for business rules, schema, API, and templates | Extract Class along axes of change |
| **Long Method** | One method queries, calculates, saves, renders, and notifies | Extract Function and separate orchestration |
| **Feature Envy** | Method reaches deeply into ORM order/customer fields | Move Method or domain policy with clear owner |
| **Duplicate Code** | Tax/discount logic copied across checkout, invoice, and reports | Share policy when semantics match |
| **Shotgun Surgery** | One policy change forces edits across multiple services/templates | Clear public contracts and ownership |
| **Divergent Change** | Class edited for schema, branding, tax, and workflow | Separate responsibilities by reason to change |
| **Data Class** | Entity only holds fields; controller/repository mutates state | Move invariants into domain behavior |
| **Primitive Obsession** | Money, status, and tax rate are arbitrary numbers/strings | Value objects or unions when contracts exist |
| **Middle Man** | New class merely forwards methods to the old class | Review abstraction and remove unneeded layers |

### 16.1. Splitting a Class Does Not Automatically Solve Feature Envy

If you move the entire calculation into `Customer` just because it reads customer fields, the new class may depend even more on orders, taxes, and currencies. Identify the policy that owns the rule based on the domain concept.

### 16.2. Splitting a Class Does Not Automatically Reduce Shotgun Surgery

If multiple modules still import domain internals or write directly to the same tables, class count increases while coupling remains. You need public contracts and controlled dependencies.

## 17. Metrics and Evidence After Refactoring

Compare before and after using meaningful signals:

- Number of independent reasons to change forcing edits to the old class.
- Number of consumers directly accessing ORM/internal models.
- Number of copies of tax/discount policies.
- Number of modules that must change when a policy changes.
- Execution time of domain unit tests.
- Proportion of tests requiring a database or network to verify pure calculations.
- Number of regressions related to transactions, rounding, and response mapping.
- Review and bug investigation time.
- Number of failures caused by template/API mapping.
- Change coupling across domain, persistence, and presentation.

Do not use class count, file count, or LOC as standalone goals. A design with a few more files, faster domain unit tests, and schema changes that no longer break controllers can be a real improvement.

## 18. Common Mistakes

### Mistake 1 — Moving the Entire Method into a New Class

If the method still queries the database, calculates amounts, renders HTML, and sends email, only the class name changed while responsibilities stayed the same.

### Mistake 2 — Creating One Service per Method

Too many classes without distinct contracts create Middle Man and obscure the flow. Group by cohesive responsibilities.

### Mistake 3 — Letting Controllers Compute Business Rules

Batch jobs or message consumers can bypass that logic. Rules must live in an owned domain/policy layer.

### Mistake 4 — Letting Repositories Make Business Decisions

Repositories should read/write and uphold persistence semantics; domain/application decides whether an invoice can be issued.

### Mistake 5 — Returning ORM Entities Directly from APIs

Internal schemas become public contracts, risking leaked fields and coupling clients to persistence.

### Mistake 6 — Letting Templates Recalculate Money

PDFs and JSON responses can disagree. Render data already computed by the domain.

### Mistake 7 — Keeping Network Calls Inside Transactions

Email/PDF/external providers can be slow or fail, holding locks longer and causing consistency issues. Use outbox/workers or orchestration with explicit retries.

### Mistake 8 — Splitting Transactions Incorrectly

Turning invoice save and order update into two independent commits can leave partial state. Verify atomicity and invariants.

### Mistake 9 — Merging Syntactically Similar Policies

Different rounding, tax jurisdictions, or effective dates can produce different semantics. Verify with tests and owners.

### Mistake 10 — Domain Models Depending on Frameworks

ORM annotations, HTTP types, or template classes make domain hard to test and reuse. Keep adapters outside unless the dependency is a domain contract.

### Mistake 11 — Application Service Becomes a New Large Class

An `InvoiceApplicationService` can accumulate create, cancel, refund, export, notification, and reporting. Split use cases by action/owner when evidence warrants it.

### Mistake 12 — Overly Broad Repositories

A single repository serving every report/query can become a God Repository. Create dedicated query/read models when contracts and change needs differ.

### Mistake 13 — Neglecting Authorization

Separating controllers from domain does not mean removing permission checks. Define authorization boundaries and test actor/tenant scope.

### Mistake 14 — Ignoring Compatibility

Changing DTOs or domain schemas can break legacy API clients or event consumers. Maintain adapters or versions when needed.

### Mistake 15 — Refactoring Everything in One Giant PR

Hard to trace and roll back. Split by behavior/contract, except for changes that must be atomic.

## 19. Practice Exercises

### Exercise A — `InvoiceManager` with Six Responsibilities

The class receives requests, loads orders, computes tax, saves invoices, builds HTML, and sends emails.

**Hint:** Classify each section into domain, application, persistence, or presentation. Write an orchestrating use case, but do not move the whole method unchanged into another manager.

### Exercise B — Duplicated Discount Logic

Checkout and invoice share a similar formula, except one uses `floor` and the other uses `round`.

**Hint:** Verify semantics and policy versions before merging. If they differ, keep separate named policies.

### Exercise C — Controller Checks Status Itself

The HTTP controller only allows issuing an invoice when the order is `PAID`; a batch job calls the repository directly and skips the check.

**Hint:** Move the invariant into an owned domain/application policy so every entry point uses the same contract. Test both HTTP and batch consumers.

### Exercise D — Repository Returns an ORM Entity

The controller serializes the ORM order directly and accidentally exposes internal fields.

**Hint:** Create a persistence mapper and response DTO. Test the public response shape and compatibility.

### Exercise E — PDF Renderer Recalculates Tax

PDF and JSON responses show different totals because two places round differently.

**Hint:** Domain calculates once; the renderer receives already-computed totals and only formats them. Add regression tests for both representations.

### Exercise F — Email Fails After Saving the Invoice

The database has committed, but the email HTTP call times out.

**Hint:** Define the desired behavior; consider outbox, retries, and idempotency. Do not send email before commit just to avoid missing notifications.

### Exercise G — Move Method to `Customer`

The method reads customer type, yet also uses order total, campaign, and tax jurisdiction.

**Hint:** `Customer` may not own the entire policy. Consider an independent domain policy rather than moving based on field count.

### Exercise H — An `InvoiceRepository` with 80 Methods

The repository serves issue, reports, search, dashboard, export, and admin.

**Hint:** Separate the command aggregate repository from query/read models when contracts and change needs differ. Do not split solely by method count.

### Exercise I — ORM Hook Sends Email Automatically

Whenever invoice status becomes `ISSUED`, a hook automatically sends an email.

**Hint:** Hooks hide side effects and make retries hard. Consider an outbox event written in the same transaction and processed by a separate worker.

### Exercise J — Domain Entity Imports HTTP Response

`Invoice.issue()` returns an `HttpResponse` with status 201.

**Hint:** Domain returns a domain result/state. The controller maps that result to an HTTP response.

### Exercise K — Refactor Splits a Transaction

Previously invoice and order updates shared a transaction; after Extract Class, each repository commits separately.

**Hint:** Protect atomic invariants with a `UnitOfWork`/transaction boundary. Write integration tests for rollbacks and conflicts.

### Exercise L — Schema Change Breaks the Controller

ORM field `customer_name` changes to `customer_display_name`, requiring controller edits.

**Hint:** The persistence mapper absorbs schema changes; presentation uses a stable domain/read-model contract.

### Exercise M — A Large Class with High Cohesion

An aggregate has many methods related to invoice lifecycle and invariants.

**Hint:** Do not split solely because of size. Check whether methods share reasons to change and protect the same invariants.

### Exercise N — Four Layers for a Small Script

An internal script simply reads a CSV, sums totals, and writes one output file.

**Hint:** Small functions/modules with clear contracts may be enough. Only add adapters or classes when you need swappable data sources, test seams, or multiple consumers.

## 20. Responsibility Separation Checklist

- [ ] I read callers and identified invoice creation/update/export flows.
- [ ] I clearly classified business rules, orchestration, persistence, and presentation.
- [ ] Domain invariants are not enforced solely inside a controller.
- [ ] Domain models do not depend on ORMs, HTTP, or template engines unnecessarily.
- [ ] Application use cases orchestrate without duplicating business policies.
- [ ] Repository ports express business/application needs without exposing SQL.
- [ ] Persistence adapters own queries, mapping, transactions, and concurrency implementations.
- [ ] Request/response DTOs are separated from domain entities and persistence records.
- [ ] Renderers only format data already calculated by the domain.
- [ ] Authorization and tenant scope remain enforced.
- [ ] Side effects do not run inside long transactions unnecessarily.
- [ ] Transactions and outbox preserve invariants when saving and publishing events.
- [ ] Retry/duplicate delivery semantics are explicit.
- [ ] Characterization tests protect legacy behavior before refactoring.
- [ ] Unit/component/contract/integration/E2E tests are chosen by boundary.
- [ ] Consumers are migrated step by step and compatibility paths are removed only when safe.
- [ ] No God Service, God Repository, or pointless forwarding class was created.
- [ ] I have evidence that change coupling, test isolation, or defects improved.
- [ ] Each refactoring slice has a goal, tests, and a rollback point.
- [ ] I do not judge success solely by class count or line count.

## 21. Conclusion

**A class mixing business logic, persistence, and presentation should be separated by invariants, contracts, and reasons to change.** Domain holds rules and state transitions; application orchestrates use cases; persistence adapters handle queries, mapping, and transactions; presentation converts requests/responses and formats HTML/PDF. Roles collaborate through explicit ports and DTOs, while dependencies point toward stable contracts.

Start with characterization tests, extract pure calculations, clarify domain ownership, and migrate persistence and presentation slice by slice. Keep transactions, side-effect ordering, authorization, and compatibility verified by appropriate tests. Do not create classes merely to increase layer counts; check whether schema, policy, or UI changes still force edits to unrelated parts. The desired outcome is that **business logic can be understood and tested independently, while storage and presentation can change without distorting core rules**.
