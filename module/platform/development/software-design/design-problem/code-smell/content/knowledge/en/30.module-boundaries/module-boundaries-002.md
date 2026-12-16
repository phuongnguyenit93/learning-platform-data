# Detecting Inner Layers Depending Directly on Outer Details

> **Chapter:** Module Boundaries  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify with context, tests, and metrics, then choose an appropriate refactoring technique rather than applying mechanical fixes.

A business module can be organized into multiple layers: domain, application, adapters, API, and persistence. The problem arises when **inner layers need to know implementation details of outer layers**: an entity imports an ORM to save itself, a use case accepts an HTTP request directly, a business policy calls a payment provider's SDK, or a domain exception depends on a web framework.

When that happens, a change in external technology can force business code to change as well. For instance, switching Prisma to another ORM forces the `Invoice` class to change; switching Express to another HTTP framework prevents the use case from compiling; changing the payment SDK forces the rule deciding payment eligibility to import a new package. This is a sign of **inverted dependency direction**: external details are dictating the shape and compilability of the core.

A common design approach is the **Dependency Inversion Principle (DIP)** combined with **ports and adapters (hexagonal architecture)** or Clean Architecture's dependency rule: inner layers define the capabilities they need via meaningful abstractions; outer layers implement those abstractions and are wired together at the composition root. Source-code imports point inward, while runtime data and calls can flow across interfaces in the opposite direction.

Merely using an interface does not mean you have inverted dependencies. If the domain imports an interface defined by an external ORM package, or the abstraction simply mirrors the entire Prisma/Stripe API, the core is still governed by outer details. Nor is it necessary to create an interface for every function; abstractions must express **the needs of the inner consumer**, rather than copying the provider's technology.

This lesson shows how to identify misplaced dependency boundaries, gather evidence from import graphs and change history, refactor an invoicing use case to ports/adapters, and verify contracts with tests. The goal is that **business logic can be read, tested, and changed without dragging frameworks, ORMs, or SDKs into the core**.

After this lesson, you will be able to:

- Distinguish **business policies** from HTTP, ORM, message broker, and SDK details.
- Spot inner layers importing external packages, using framework types in signatures, or depending on generated models.
- Analyze static dependency direction versus runtime call direction, avoiding confusion between the two.
- Apply DIP using ports owned by inner consumers and adapters implemented in outer layers.
- Design boundaries for repositories, clocks, ID generators, payment gateways, and event publishers.
- Separate HTTP DTOs, domain models, and persistence models with explicit mappers.
- Test use cases with fake ports and test adapters with contract/integration tests.
- Detect import cycles, leaked public APIs, overly broad shared kernels, and abstractions that mirror frameworks.
- Evaluate module boundaries via import graphs, reasons to change, testability, and integration cost.

## 1. What Do Module Boundaries Protect?

A module is not merely a directory or package. It is a region with relatively clear **responsibilities, data, contracts, and change authority**. Good boundaries let module users know what they can request, and let implementers change internal details without forcing callers to understand the entire internal structure.

In layered or modular architectures, we commonly see:

| Layer | Primary Responsibility | Examples |
| --- | --- | --- |
| **Domain** | Business rules and invariants | Calculating totals, validating state, deciding eligibility |
| **Application** | Use case orchestration | Loading data, invoking domain, saving, issuing commands |
| **Ports** | Capabilities the core needs from outside | `InvoiceRepository`, `Clock`, `PaymentGateway` |
| **Adapters** | Connecting internal contracts to technology | Prisma adapter, HTTP controller, Stripe adapter |
| **Infrastructure** | Configuration and implementation details | Database client, SDK, queue, environment |
| **Presentation/API** | Receiving and returning external contracts | HTTP request/response, CLI, UI |

Layer names and packaging vary. Some projects place ports in application, while others place repository contracts alongside domain aggregates. What matters is that **the side needing a capability owns the contract**, and implementation details depend on that contract.

### 1.1. Source Code Dependency Direction

A simple rule:

- Domain does not import Express, Prisma, Stripe, or AWS SDK.
- Application does not take framework `Request`/`Response` objects as input/output.
- Outer adapters may import domain/application contracts to implement them or invoke use cases.
- The composition root is allowed to know both core and adapters in order to wire them together.

This is **static dependency direction**: import relationships, compile-time dependencies, and package dependencies.

### 1.2. Runtime Call Direction Can Differ from Import Direction

For example, a use case calls `repository.save(invoice)` through an interface defined by application. At runtime, the actual object may be `PrismaInvoiceRepository` in the outer layer. The execution flow is:

```text
CreateInvoiceUseCase
    -> InvoiceRepository (port)
        -> PrismaInvoiceRepository (adapter)
            -> Prisma Client
                -> Database
```

Yet the import direction is:

```text
PrismaInvoiceRepository -> InvoiceRepository
CreateInvoiceUseCase -> InvoiceRepository
CompositionRoot -> both UseCase and Adapter
```

**There is no contradiction:** the use case calls an abstraction, and the adapter is injected at runtime; core source code never imports concrete adapters. This is the essence of DIP.

## 2. Signs That Inner Layers Depend on Outer Details

Importing an external package is not automatically wrong. Domain code can use a pure math library, a standard parser, or a stable abstraction without depending on a framework. Look at **which contract the package represents and who controls changes**.

| Sign | Example | Risk |
| --- | --- | --- |
| Domain imports ORM client | `import { PrismaClient } from "@prisma/client"` in an entity | Business logic tied to storage implementation |
| Use case accepts HTTP request | `execute(req: Express.Request)` | Framework dictates the application contract |
| Domain returns HTTP status | `return { status: 409 }` | Domain rules coupled to transport protocol |
| Entity extends generated model | `class Invoice extends PrismaInvoice` | Storage schema drives the domain model |
| Policy calls external SDK | `stripe.paymentIntents.create(...)` in domain | Business logic coupled to vendor API |
| Core reads environment | `process.env.TAX_RATE` in policy | Configuration/deployment becomes a hidden global |
| Domain publishes directly to broker | `kafka.send(...)` in aggregate | Infrastructure and transaction leaks into domain |
| Core imports adapter package | `from "../infrastructure/sql"` | Dependency direction is inverted |
| Internal interface extends SDK type | `interface PaymentPort extends StripeClient` | Abstraction only renames the provider |
| Domain uses ORM exception | `Prisma.PrismaClientKnownRequestError` | Storage errors leak across the business contract |

### 2.1. Signals in Function Signatures Matter Too

Even if the method body never calls a framework, the signature itself can create a dependency:

```ts
import type { Request, Response } from "express";

class CreateInvoiceUseCase {
  async execute(req: Request, res: Response): Promise<void> {
    // ...
  }
}
```

A use case needs **data and intent** to create an invoice; it does not need to know whether the request came from HTTP, CLI, a message queue, or a test. That signature forces every caller to construct framework objects.

### 2.2. Not Every External Library Is an Infrastructure Detail

It can be reasonable for domain/application code to use a standard library for UUID values, decimal arithmetic, or date/time abstractions, provided the dependency is controlled and does not leak vendor contracts. Still, ask:

- Does the library represent a **stable concept** or a specific vendor?
- Do its types leak into public APIs?
- Can implementations be swapped without modifying business rules?
- Does it perform hidden I/O, hold global state, or trigger side effects?
- Do the cost and risk of replacing the dependency match the benefit?

Do not turn "never import external packages" into a rigid rule. **The goal is to protect business decisions from details that change for unrelated reasons.**

## 3. Case Study: An Invoicing Use Case Directly Coupled to Prisma and Express

Suppose a sales system has a use case for creating an invoice. The initial version was written quickly in a single class:

- Receives an Express request.
- Reads data from `req.body`.
- Calculates subtotal and tax.
- Writes directly using Prisma.
- Returns an Express response.
- Pulls IDs and timestamps from global runtime APIs.

These responsibilities may occur together in one request, yet they do **not share the same reason to change**. Tax rules change with business policy; database schemas change with storage; HTTP responses change with the API; frameworks change with infrastructure.

### 3.1. Assumed Business Contract

To make the example's behavior verifiable:

- Each line contains a SKU, unit price in cents, and a positive integer quantity.
- Unit price is a non-negative safe integer.
- Subtotal is the sum of unit price times quantity; multiplications and additions must remain safe integers.
- Tax uses basis points; `1,000 bps = 10%`.
- Tax is rounded using `Math.round(subtotalCents * rateBps / 10_000)`.
- Total = subtotal + tax.
- The use case creates an invoice with status `DRAFT` and a timestamp provided via Clock.
- The database and HTTP layer must not alter the calculation.
- The example does not handle multiple tax tiers, refunds, vouchers, multiple currencies, or specific statutory tax laws.

These are **illustrative rules** for teaching module boundaries, not accounting or tax advice.

### 3.2. Core Data Types Should Not Depend on Frameworks

```ts
type InvoiceLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CreateInvoiceCommand = Readonly<{
  customerId: string;
  lines: ReadonlyArray<InvoiceLine>;
  taxRateBps: number;
}>;

type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  subtotalCents: number;
  taxCents: number;
  totalCents: number;
  createdAtEpochMs: number;
  status: "DRAFT";
}>;

type CreateInvoiceResult = Readonly<{
  invoiceId: string;
  totalCents: number;
}>;
```

These types express the data the use case needs. They contain no `Express.Request`, `Prisma.Invoice`, or `Stripe.PaymentIntent`. If an HTTP API uses different field names, the controller mapper translates the request into `CreateInvoiceCommand`. If Prisma uses different column names, the repository adapter maps `InvoiceSnapshot` to the storage record.

## 4. Before Refactoring: Core Imports Framework and ORM

The following example illustrates a design with the wrong dependency direction. The Prisma schema structure is simplified; the snippet only demonstrates coupling, not a standalone runnable program.

```ts
import { PrismaClient } from "@prisma/client";
import type { Request, Response } from "express";

const prisma = new PrismaClient();

class InvoiceDomainServiceBefore {
  async create(req: Request, res: Response): Promise<void> {
    const body = req.body as {
      customerId: string;
      lines: InvoiceLine[];
      taxRateBps: number;
    };

    const subtotalCents = body.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );

    const taxCents = Math.round(
      subtotalCents * body.taxRateBps / 10_000
    );

    const row = await prisma.invoice.create({
      data: {
        customerId: body.customerId,
        subtotalCents,
        taxCents,
        totalCents: subtotalCents + taxCents,
        createdAt: new Date(),
        status: "DRAFT"
      }
    });

    res.status(201).json({
      invoiceId: row.id,
      totalCents: row.totalCents
    });
  }
}
```

There are at least four problems:

1. **Domain/application knows Express:** the use case cannot be called directly from a worker or CLI without fabricating HTTP objects.
2. **Core knows Prisma:** model names, record creation APIs, and generated types dictate the logic's structure.
3. **Global state:** `prisma` is created at module scope, making lifecycle, testing, and connection management hard to control.
4. **Unclear validation:** casting `req.body` does not validate runtime data; amounts can overflow or quantities can be invalid.

A schema change can force edits to the business class; an API response change touches that same class. This is a sign of **weak module boundaries**, often accompanied by Divergent Change and tight coupling.

## 5. Dependency Inversion: Abstractions Belong to the Side That Needs Them

DIP does not say "every class must have an interface." It says **high-level modules should not depend on low-level modules; both should depend on abstractions**, and abstractions should not depend on details. Details should depend on abstractions.

In this case:

- `CreateInvoiceUseCase` needs to save an invoice. It defines `InvoiceRepository`.
- The use case needs testable IDs and timestamps. It defines `IdGenerator` and `Clock`.
- `PrismaInvoiceRepository` implements `InvoiceRepository`.
- `UuidGenerator` and `SystemClock` implement their respective ports.
- The HTTP controller invokes the use case with a plain command.
- The composition root instantiates adapters and injects them into the use case.

### 5.1. Ports Defined Around Consumer Needs

```ts
interface InvoiceRepository {
  save(invoice: InvoiceSnapshot): Promise<void>;
}

interface IdGenerator {
  next(): string;
}

interface Clock {
  nowEpochMs(): number;
}
```

`InvoiceRepository` does not mirror `prisma.invoice.create`. It states that **the use case needs to save a snapshot**. If an adapter needs transactions or database-generated IDs, the contract can be designed accordingly; do not force every repository into an identical CRUD API merely because an ORM provides CRUD.

### 5.2. Ports Belong to Core, Adapters Depend on Ports

```text
application/
  create-invoice.ts
  ports/
    invoice-repository.ts
    clock.ts
    id-generator.ts

domain/
  invoice-calculation.ts

adapters/
  persistence/
    prisma-invoice-repository.ts
  runtime/
    system-clock.ts
    uuid-generator.ts
  http/
    create-invoice-controller.ts

composition/
  create-invoice-module.ts
```

This is an illustrative layout. Ports can be placed in application or domain depending on **who needs the capability and which concept the contract belongs to**. You do not need a folder named `ports` just to satisfy a pattern; what matters is that the core does not import adapters.

## 6. After Refactoring: Domain/Application Use Only Internal Types and Ports

### 6.1. Pure Business Functions Calculating Subtotal and Tax

```ts
function calculateSubtotalCents(
  lines: ReadonlyArray<InvoiceLine>
): number {
  if (lines.length === 0) {
    throw new Error("Invoice requires at least one line");
  }

  let subtotal = 0;

  for (const line of lines) {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new Error("Invalid invoice line");
    }

    const lineTotal = line.unitPriceCents * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Invalid invoice amount");
    }

    subtotal += lineTotal;
    if (!Number.isSafeInteger(subtotal)) {
      throw new Error("Invalid invoice amount");
    }
  }

  return subtotal;
}

function calculateTaxCents(
  subtotalCents: number,
  taxRateBps: number
): number {
  if (!Number.isSafeInteger(subtotalCents)
      || subtotalCents < 0
      || !Number.isSafeInteger(taxRateBps)
      || taxRateBps < 0) {
    throw new Error("Invalid tax input");
  }

  const numerator = subtotalCents * taxRateBps;
  if (!Number.isSafeInteger(numerator)) {
    throw new Error("Invalid invoice amount");
  }

  return Math.round(numerator / 10_000);
}
```

These are pure functions: identical valid inputs produce identical outputs, without reading a database, clock, environment, or network. These functions **need no knowledge** of Express or Prisma. In real applications, if monetary calculations exceed safe integer bounds, use an appropriate representation (integer minor units with explicit bounds, Decimal, or a currency library) per the confirmed contract.

### 6.2. Use Case Orchestrates Only Through Ports

```ts
class CreateInvoiceUseCase {
  constructor(
    private readonly invoices: InvoiceRepository,
    private readonly ids: IdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(
    command: CreateInvoiceCommand
  ): Promise<CreateInvoiceResult> {
    if (!command.customerId.trim()) {
      throw new Error("Customer is required");
    }

    const subtotalCents = calculateSubtotalCents(command.lines);
    const taxCents = calculateTaxCents(
      subtotalCents,
      command.taxRateBps
    );

    const totalCents = subtotalCents + taxCents;
    if (!Number.isSafeInteger(totalCents)) {
      throw new Error("Invalid invoice amount");
    }

    const invoice: InvoiceSnapshot = Object.freeze({
      id: this.ids.next(),
      customerId: command.customerId,
      subtotalCents,
      taxCents,
      totalCents,
      createdAtEpochMs: this.clock.nowEpochMs(),
      status: "DRAFT"
    });

    await this.invoices.save(invoice);

    return {
      invoiceId: invoice.id,
      totalCents: invoice.totalCents
    };
  }
}
```

The use case accepts no request/response, knows no table names, and creates no database client. It still **orchestrates** a meaningful workflow: validating the command, computing amounts, creating the snapshot, saving, and returning the result. The order of requesting ID/clock and saving is part of the testable behavior; if requirements call for a post-save ID or a DB-generated timestamp, the port must reflect that contract.

`Object.freeze` here only shallow-freezes the object, though all fields are primitives so the example exposes no nested mutable state. This does not replace validation or authorization.

### 6.3. Prisma Adapter Implements the Port

```ts
import { PrismaClient } from "@prisma/client";

class PrismaInvoiceRepository implements InvoiceRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async save(invoice: InvoiceSnapshot): Promise<void> {
    await this.prisma.invoice.create({
      data: {
        id: invoice.id,
        customerId: invoice.customerId,
        subtotalCents: invoice.subtotalCents,
        taxCents: invoice.taxCents,
        totalCents: invoice.totalCents,
        createdAt: new Date(invoice.createdAtEpochMs),
        status: invoice.status
      }
    });
  }
}
```

This is an **outer layer**, so importing Prisma here is appropriate. The adapter translates the core contract to the concrete schema/client. If Prisma changes model or field names, the change stays within the adapter/migration; `CreateInvoiceUseCase` does not need to know those details.

In real TypeScript code, if `InvoiceRepository` lives in a separate file, the adapter imports its type from the core module. The example above omits import paths to focus on relationships. Do not create reverse imports from core to adapter.

### 6.4. Clock and ID Adapters

```ts
import { randomUUID } from "node:crypto";

class UuidGenerator implements IdGenerator {
  next(): string {
    return randomUUID();
  }
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
```

Node crypto and the system clock are runtime details, so they live in adapters. In tests, use a fake clock and deterministic IDs. If the system runs in a browser/edge environment or one lacking Node crypto, swap the adapter at the composition root without modifying the use case.

### 6.5. HTTP Controller as an Adapter Mapping Request to Command

```ts
type HttpRequest = Readonly<{ body: unknown }>;

interface HttpResponse {
  status(code: number): HttpResponse;
  json(value: unknown): void;
}

type ParseCreateInvoiceBody =
  (input: unknown) => CreateInvoiceCommand;

function makeCreateInvoiceController(
  useCase: CreateInvoiceUseCase,
  parseBody: ParseCreateInvoiceBody
) {
  return async (
    request: HttpRequest,
    response: HttpResponse
  ): Promise<void> => {
    try {
      const command = parseBody(request.body);
      const result = await useCase.execute(command);

      response.status(201).json({
        invoiceId: result.invoiceId,
        totalCents: result.totalCents
      });
    } catch (error) {
      if (error instanceof Error
          && (error.message === "Invalid invoice line"
            || error.message === "Invoice requires at least one line"
            || error.message === "Customer is required"
            || error.message === "Invalid tax input"
            || error.message === "Invalid invoice amount")) {
        response.status(400).json({ code: "INVALID_INVOICE" });
        return;
      }

      response.status(500).json({ code: "INTERNAL_ERROR" });
    }
  };
}
```

`parseBody` is a parser/validator at the boundary; it must check runtime values before constructing a command. In an Express app, a concrete adapter can take `Request`/`Response` and delegate to this function, keeping those types out of the use case. The example maps errors by message for readability; production code should use **typed application errors** or stable error codes rather than comparing free-form messages.

### 6.6. Composition Root Wires the Details

```ts
const prisma = new PrismaClient();

const invoiceRepository = new PrismaInvoiceRepository(prisma);
const idGenerator = new UuidGenerator();
const clock = new SystemClock();

const createInvoice = new CreateInvoiceUseCase(
  invoiceRepository,
  idGenerator,
  clock
);

const createInvoiceController = makeCreateInvoiceController(
  createInvoice,
  parseCreateInvoiceBody
);
```

The composition root is allowed to know both the Prisma adapter and the use case. It is the **wiring point**, not a place for business rules. Real applications should manage the Prisma client lifecycle (connect/disconnect, pooling, shutdown) in runtime bootstrap; the snippet does not depict full process lifecycle management.

## 7. Dependency Direction Diagram

```mermaid
flowchart TB
  subgraph OUT["Outer layer: frameworks and details"]
    HTTP["HTTP Controller"]
    PRISMA["Prisma Repository"]
    CLOCK["System Clock / UUID"]
    DB["Database"]
  end
  subgraph CORE["Inner layer: application and domain"]
    UC["CreateInvoiceUseCase"]
    PORTS["InvoiceRepository / Clock / IdGenerator"]
    RULES["Subtotal and Tax Rules"]
  end
  ROOT["Composition Root"] --> HTTP
  ROOT --> UC
  ROOT --> PRISMA
  ROOT --> CLOCK
  HTTP --> UC
  UC --> PORTS
  UC --> RULES
  PRISMA -. "implements" .-> PORTS
  CLOCK -. "implements" .-> PORTS
  PRISMA --> DB
```

The diagram shows **source dependencies**:

- HTTP adapter invokes the use case.
- The use case depends on ports and domain rules.
- The Prisma adapter implements the port.
- The composition root wires adapters and the use case.
- The core has no import arrows pointing toward Express/Prisma.

Runtime calls may travel from the use case through interfaces to adapters, yet **the core source code knows only abstractions**.

## 8. Testing: Core Independent of Framework and Database

A strong indicator of good boundaries is that **unit tests for a use case do not need to boot a framework, database, or network**. We can supply fake ports with deterministic behavior.

### 8.1. Fake Repository, Clock, and IDs

```ts
import { describe, expect, it } from "vitest";

function createInvoiceFixture() {
  const saved: InvoiceSnapshot[] = [];
  const trace: string[] = [];

  const repository: InvoiceRepository = {
    async save(invoice) {
      trace.push("save");
      saved.push(invoice);
    }
  };

  const ids: IdGenerator = {
    next() {
      trace.push("id");
      return "INV-TEST-001";
    }
  };

  const clock: Clock = {
    nowEpochMs() {
      trace.push("clock");
      return Date.UTC(2026, 0, 10, 12, 0, 0);
    }
  };

  const useCase = new CreateInvoiceUseCase(repository, ids, clock);

  return { useCase, saved, trace };
}
```

The fake records only what is needed for verification. It does not simulate SQL, connection pools, or HTTP; those are the responsibility of adapter integration tests.

### 8.2. Testing Business Outcomes Independently

```ts
describe("CreateInvoiceUseCase", () => {
  const command: CreateInvoiceCommand = {
    customerId: "CUS-001",
    lines: [
      { sku: "A", unitPriceCents: 1250, quantity: 2 },
      { sku: "B", unitPriceCents: 750, quantity: 1 }
    ],
    taxRateBps: 1000
  };

  it("calculates subtotal, tax, and total per contract", async () => {
    const f = createInvoiceFixture();

    await expect(f.useCase.execute(command)).resolves.toEqual({
      invoiceId: "INV-TEST-001",
      totalCents: 3575
    });

    expect(f.saved).toHaveLength(1);
    expect(f.saved[0]).toMatchObject({
      id: "INV-TEST-001",
      customerId: "CUS-001",
      subtotalCents: 3250,
      taxCents: 325,
      totalCents: 3575,
      status: "DRAFT"
    });
  });

  it("does not save when an invoice line is invalid", async () => {
    const f = createInvoiceFixture();
    const invalid: CreateInvoiceCommand = {
      ...command,
      lines: [
        { sku: "A", unitPriceCents: 100, quantity: 0 }
      ]
    };

    await expect(f.useCase.execute(invalid))
      .rejects.toThrow("Invalid invoice line");

    expect(f.saved).toEqual([]);
    expect(f.trace).toEqual([]);
  });

  it("does not save when tax rate is invalid", async () => {
    const f = createInvoiceFixture();

    await expect(f.useCase.execute({
      ...command,
      taxRateBps: -1
    })).rejects.toThrow("Invalid tax input");

    expect(f.saved).toEqual([]);
  });
});
```

In the invalid-line test, the implementation validates subtotal before calling ID and Clock, so the trace is empty. This is **intentional behavior in the example**. If the order of fetching ID/clock changes, tests can catch unintended side effects or wasted work.

### 8.3. Testing Ordering and Repository Errors

```ts
it("fetches ID and time before saving, and saves exactly once", async () => {
  const f = createInvoiceFixture();

  await f.useCase.execute({
    customerId: "CUS-001",
    lines: [{ sku: "A", unitPriceCents: 1000, quantity: 1 }],
    taxRateBps: 0
  });

  expect(f.trace).toEqual(["id", "clock", "save"]);
});

it("propagates storage errors to caller", async () => {
  const repository: InvoiceRepository = {
    async save() {
      throw new Error("Storage unavailable");
    }
  };
  const useCase = new CreateInvoiceUseCase(
    repository,
    { next: () => "INV-FAIL" },
    { nowEpochMs: () => 1 }
  );

  await expect(useCase.execute({
    customerId: "CUS-001",
    lines: [{ sku: "A", unitPriceCents: 100, quantity: 1 }],
    taxRateBps: 0
  })).rejects.toThrow("Storage unavailable");
});
```

This test verifies that the use case does not swallow persistence errors. Application error mapping or retries can be added at the appropriate layer, but errors should not be swallowed while returning a snapshot as if saving succeeded.

### 8.4. Adapters Need Separate Contract/Integration Tests

Use case unit tests **do not prove** that the Prisma adapter maps the schema properly or that real transactions work. Test the adapter against a test database or suitable contract:

- Internal field `createdAtEpochMs` maps to the datetime column with the right unit.
- Unique constraints and duplicate IDs translate into meaningful errors.
- Decimal/integer representations preserve monetary precision.
- Transactions/rollbacks behave properly if a use case performs multiple writes.
- Versions/optimistic locks are not lost on updates.
- Migrations and the current schema remain compatible.
- Client connections close cleanly within the test lifecycle.

Similarly, the HTTP controller needs tests for body parsing, status codes, and error mapping; there is no need to pull Express into domain tests.

## 9. When Is an Abstraction Valuable, and When Does It Just Add Layers?

DIP is often misunderstood as "create an interface for every class." Interfaces do not make an architecture clean by themselves. They are valuable when they **reduce unwanted dependencies and express real needs**.

| Situation | Is Abstraction Useful? | Reason |
| --- | --- | --- |
| Use case needs to save invoices, multiple DB/test adapters | `InvoiceRepository` may be needed | The port expresses the required persistence capability |
| Domain needs a testable current timestamp | `Clock` may be needed | Decouples system time and supports boundary tests |
| Domain only adds two integers | Usually no interface needed | A pure function suffices |
| Port has 40 methods copying Prisma Client verbatim | Not a good abstraction | Consumers still depend on vendor surface area |
| A class merely delegates without adding a contract | Possibly Middle Man | Extra layer adds no value |
| An API adapter converts errors/schemas | Useful | Protects external contracts |
| A repository currently has only one implementation | Still potentially useful if the boundary matters | Multiple implementations are not required to justify a port |
| Every method gets its own interface despite no independent change axis | Usually over-engineering | Increases indirection and comprehension cost |

### 9.1. Ports Belong to the Consumer, Not the Provider

Do not define:

```ts
// Abstraction mirrors Prisma; core remains tied to the ORM.
interface PrismaInvoicePort {
  invoice: {
    create(args: Prisma.InvoiceCreateArgs): Promise<Prisma.Invoice>;
    findUnique(args: Prisma.InvoiceFindUniqueArgs): Promise<Prisma.Invoice | null>;
  };
}
```

This is essentially a renamed Prisma Client. The core still imports generated types and must understand query arguments. Instead, define the contract by need:

```ts
interface InvoiceRepository {
  save(invoice: InvoiceSnapshot): Promise<void>;
  // Only add findById if a use case actually needs it.
}
```

Names and signatures express **the language of the invoicing module**, not how an ORM structures its API.

### 9.2. Keep Ports Focused

If a use case only needs `save`, do not put `deleteMany`, `rawQuery`, `transactionClient`, and every query into the port. Wide interfaces force callers to depend on unused capabilities and complicate test fakes.

If a use case needs both reading and saving, define a right-sized contract. If multiple use cases have different needs, split query/command ports when there is a real reason; do not split solely to minimize interface size without considering cohesion.

### 9.3. Dependency Injection Is Not Dependency Inversion

- **Dependency Injection (DI):** how dependencies are supplied to an object, typically via constructor, parameters, or a container.
- **Dependency Inversion (DIP):** how dependency relationships between high-level modules and details are structured so both rely on abstractions owned by the right side.

A class receiving `PrismaClient` through its constructor uses DI, yet still depends directly on the ORM. **Being injected does not mean dependencies are inverted.**

## 10. Boundaries Between Modules Within the Same Application

Frameworks and ORMs are not the only "outer" things. One business module can directly depend on **another module's internal implementation**, causing changes in that other module to ripple across the system.

Example:

```text
orders/
  internal/
    order-table.ts
    order-repository-impl.ts
  public/
    order-query.ts

billing/
  invoice-service.ts
```

If `billing` imports `orders/internal/order-table` to read columns directly, it depends on how Orders stores data. An Orders schema change can break Billing even though Orders' public contract never changed.

### 10.1. Use Public Module Contracts

```ts
// orders/public/order-query.ts
export interface OrderSummaryReader {
  findSummary(orderId: string): Promise<{
    orderId: string;
    customerId: string;
    totalCents: number;
    status: "OPEN" | "PAID" | "CANCELLED";
  } | null>;
}
```

Billing depends on **the concept it needs** and the contract published by Orders, not on internal tables or ORM entities. In a modular monolith, a module's public API may be a TypeScript interface/function; in a distributed system, it may be a versioned HTTP/event contract.

### 10.2. Avoid Turning a Shared Kernel into a Catch-All

A `common` or `shared` package can be helpful for genuinely shared primitives and contracts. But if every module imports domain entities, ORM models, helpers, and config from shared, that package becomes a **global coupling point**. Small changes force many modules to upgrade.

Ask:

- Do the modules genuinely share **the exact same semantics**?
- Who owns versioning and contract changes?
- Can separate DTOs be kept and mapped at the boundary?
- Does the shared package import specific modules back?
- Are there circular dependencies or re-exports of internal implementations?

### 10.3. Public Barrels Must Not Accidentally Expose Internal APIs

An `index.ts` file that exports everything in a directory can cause callers to depend on internal classes. Export only necessary contracts; keep mappers, ORM models, cache implementations, and internal helpers private. When implementations change, the public surface need not change with them.

## 11. Types of External Dependencies to Spot

### 11.1. ORMs and Persistence Models

Domain code should not extend generated ORM models or rely on ORM annotations to define all business invariants. Adapters map between domain/application models and storage records. With some integrated frameworks/domain models, annotations can be an acceptable trade-off; weigh ORM replacement cost, testability, and schema leakage.

### 11.2. HTTP Frameworks and Request Contexts

Use cases accept explicit commands/queries. HTTP controllers parse/validate bodies, extract identity from auth middleware, invoke use cases, and map results/errors to HTTP statuses/JSON. Do not pass raw requests into the domain, and do not return HTTP 404/409 from the domain.

### 11.3. Payment SDKs and Providers

Domain/application code defines capabilities like `authorizePayment` or `capturePayment` in business terms. Adapters translate to Stripe/Adyen/a specific provider, map statuses/errors, and handle credentials. Do not let the domain accept `Stripe.PaymentIntent` or SDK error codes as internal contracts.

### 11.4. Message Brokers and Event Schemas

The core can define domain events or an application port to publish integration events. Adapters map to Kafka/SQS/RabbitMQ. Distinguish **internal domain events**, **public integration events**, and **broker message envelopes**; they have different lifecycles and compatibility rules.

### 11.5. Environment and Global Configuration

Do not read `process.env` inside policies or entities. Parse configuration at bootstrap, validate it, and inject an immutable typed configuration object. For sensitive config, control logs, secret access, and rotation at the infrastructure level.

### 11.6. Logging, Metrics, and Tracing

Pure domain code does not necessarily need to know a logging vendor. Application/adapters can log at boundaries; if deep instrumentation is needed, use a narrow port or decorator with a clear contract. Avoid injecting a singleton logger into every entity merely for convenience.

### 11.7. Filesystem, Email, and Time

These capabilities need ports when core/use cases require them: `FileStorage`, `EmailSender`, `Clock`. However, if a function only transforms strings, no port is needed. Do not create interfaces for every Node API just to avoid imports.

## 12. Automated Import Graph and Module Boundary Checks

Manual code review can miss bad imports. Dependency analysis tools can catch:

- Domain importing `infrastructure`, `adapters`, or frameworks.
- Application importing specific database/HTTP packages.
- Module A importing `internal` of Module B.
- Circular dependencies between feature modules.
- Public barrels accidentally exporting internal implementations.

Common tools include dependency-cruiser, Madge, ESLint import/boundary rules, or module graphs provided by build systems. Configurations depend on stack and repository; the example below only illustrates the idea, not a copy-paste config for every project.

### 12.1. Desired Architecture Rules

```text
Allowed:
  domain      -> domain
  application -> domain, application ports
  adapters    -> application ports, domain contracts
  composition -> application, adapters
  presentation-> application public API

Forbidden:
  domain      -> adapters, infrastructure, HTTP framework, ORM
  application -> concrete database client, vendor SDK, HTTP request type
  feature A   -> feature B internal implementation
  adapter     -> composition root
  lower-level module -> importing its own caller
```

### 12.2. Pseudocode Rules for an Import Graph

```js
const forbiddenRules = [
  {
    from: "src/**/domain/**",
    to: [
      "src/**/adapters/**",
      "src/**/infrastructure/**",
      "@prisma/client",
      "express",
      "stripe"
    ]
  },
  {
    from: "src/**/application/**",
    to: [
      "src/**/adapters/**",
      "@prisma/client",
      "express",
      "stripe"
    ]
  }
];

// Translate these rules into the configuration for
// dependency-cruiser / ESLint suited to the actual repo.
```

Do not write overly broad globs and then silence batches of rules due to false positives. Start with **a few critical boundaries**, run them on the existing codebase, classify violations, and add rules incrementally. Generated code, test fixtures, or the composition root may need explicit exceptions.

### 12.3. Checking Circular Dependencies

A module cycle can make runtime initialization unpredictable, force tests into specific import orders, and cause changes in one module to affect another. Distinguish:

- **File/import cycle:** A imports B, B imports A.
- **Package/module cycle:** two modules depend on each other across multiple files.
- **Runtime service cycle:** A calls B, B calls back into A via callbacks/events.
- **Domain concept cycle:** two aggregates share ownership of data or have unclear policies.

Not every callback or event creates an import cycle. Examine both the **import graph** and the **runtime dependency graph**.

## 13. Common Mistakes When Applying DIP

### 13.1. Interfaces Owned by the Provider

Putting an interface right next to the Prisma adapter and having domain import it may fail to invert dependencies. Ports should live on the consumer side or in an intentionally governed independent contract.

### 13.2. Ports Mirroring an Entire SDK

A `PaymentPort` with 60 methods returning `Stripe.PaymentIntent` still makes the core aware of the provider. Narrow the contract to the use case: authorize, capture, refund; map types and errors in the adapter.

### 13.3. Creating Interfaces for Every Pure Function

A side-effect-free calculation can be a module-level function. Interfaces and DI do not automatically make code more testable; they add indirection when there is no real variation or boundary.

### 13.4. Bringing Frameworks In via Type-Only Imports

`import type { Request } from "express"` creates no runtime dependency, yet it still creates a **compile-time dependency** and forces the core to understand framework types. If you want an independent boundary, keep framework types out of core signatures.

### 13.5. Using a DI Container Inside the Domain

Domain code calling `container.resolve("InvoiceRepository")` is a reverse dependency on a service locator/container. Injecting through constructors at the composition root keeps dependencies explicit and tests simpler.

### 13.6. Using Global State Instead of Dependencies

`globalPrisma`, `currentTenant`, or `currentClock` create hidden dependencies, breaking test isolation and introducing concurrency risks. Pass explicit dependencies/contexts in the appropriate scope.

### 13.7. Pushing All Business Logic into Adapters

DIP does not mean adapters decide taxes, eligibility, or domain states. Adapters **translate protocols and technologies**; domain/application still own the rules. If an adapter holds business policy, switching providers can alter business behavior.

### 13.8. Stuffing Everything into a "CommonService" Interface

Wide interfaces make modules depend on many capabilities they do not need. Split contracts by real needs; avoid a global abstraction bundling DB, HTTP, clock, logging, cache, and events.

### 13.9. Letting Mappers Become Domain Policy

Mappers convert fields/schemas; they should not silently decide tax exemptions, cancellation eligibility, or pricing formulas. If a conversion carries business meaning, place an explicit policy and test it separately.

### 13.10. Forgetting Error Handling at the Boundary

Prisma unique violations, HTTP 409, Stripe declines, and domain conflicts are different error categories. Adapter/application mapping must preserve meaning and keep vendor exceptions out of domain contracts.

## 14. Step-by-Step Refactoring Workflow

```mermaid
flowchart TD
  A["Find imports or framework types in inner layers"] --> B["Identify business reason and callers"]
  B --> C["Record current contract: inputs, outputs, errors, side effects"]
  C --> D{"Is the dependency an outer detail?"}
  D -- "No" --> E["Keep or document trade-off"]
  D -- "Yes" --> F["Identify capability needed by core"]
  F --> G["Define port in consumer's language"]
  G --> H["Create adapter implementing port"]
  H --> I["Wire dependencies at composition root"]
  I --> J["Test core with fakes and adapter with contracts"]
  J --> K["Check import graph and API boundaries"]
  K --> L{"Is core free of details and contract preserved?"}
  L -- "No" --> M["Review port, mapper, or owner"]
  M --> F
  L -- "Yes" --> N["Migrate callers and remove old dependency paths"]
```

### Step 1 — Find Concrete Signals

Find imports, type references, inheritance, global access, and package dependencies from domain/application to ORMs, frameworks, or SDKs. Check barrel re-exports and type-only imports as well.

### Step 2 — Identify Consumers and Real Needs

Ask **what capability** the use case needs: saving a snapshot, reading time, generating an ID, authorizing payment, or publishing an event? Do not start by creating an interface that looks like the provider.

### Step 3 — Document the Current Contract

Record inputs/outputs, validation, errors, ordering of side effects, transactions, retries, idempotency, and sensitive data. A repository method may carry semantics more important than the name `save`.

### Step 4 — Define Small, Inward-Owned Ports

Choose types in business/application language. Avoid putting Prisma models, Express Requests, SDK errors, or broker messages into signatures.

### Step 5 — Build Adapters and Mappers in the Outer Layer

Adapters translate ports to technology, mapping fields and errors. Mappers separate domain models from storage/API DTOs. Keep untrusted input parsing at the boundary.

### Step 6 — Wire at the Composition Root

Instantiate concrete clients, adapters, and use cases in one place authorized to know both sides. Manage client lifecycle and scope per runtime; do not let the core instantiate providers itself.

### Step 7 — Migrate Callers in Small Slices

Build the new use case using ports, switch one controller/job, run tests, then switch the next caller. Keep a compatibility adapter if public APIs or rollouts need to support both versions.

### Step 8 — Test Across Each Boundary

- Core unit tests with fake ports.
- Adapter contract/integration tests with test database/SDK/broker.
- HTTP controller tests for parsing, status codes, and error mapping.
- Architecture tests for import direction and cycles.
- End-to-end tests for a critical business path.

### Step 9 — Remove Old Dependencies Once Unused

Check actual references, public package consumers, and generated imports. Do not delete old ports just because the main controller migrated; check workers, cron jobs, CLIs, and test helpers.

### Step 10 — Evaluate Future Reasons to Change

Swap the ORM, HTTP framework, or SDK: does the core have to change? Change tax policy: does the adapter have to change? If boundaries are right, each type of change primarily affects its owner, while contracts remain stable.

## 15. Special Cases Requiring Care

### 15.1. Transactions Spanning Multiple Repository Calls

If a use case needs to save an invoice, write a ledger entry, and insert an outbox record within **one transaction**, do not let each adapter open its own transaction and assume the whole operation is atomic. You can define an `InvoiceUnitOfWork` port or a transaction runner owned by application, depending on the architecture. The contract must clarify commit/rollback and retries; do not put `Prisma.TransactionClient` into the domain.

### 15.2. Event Publishing and Transactional Outbox

The domain can produce pure-data domain events; application/adapters decide to store events in an outbox and dispatch them to the broker after commit. If the domain calls the Kafka SDK directly, it becomes bound to the broker and risks emitting events before the DB transaction commits. Define **event ownership, serialization, delivery guarantees, and idempotency**.

### 15.3. Multi-Tenancy and Tenant Context

Do not store a mutable `currentTenantId` singleton in adapters or policies. Tenants should be authenticated at the boundary and passed as a typed context to the use cases/ports that require it. Repositories must scope queries by tenant; tests must verify one tenant cannot read another's data. Do not assume every method needs tenant context; pass it only where the contract requires it.

### 15.4. Clocks and Business-Meaningful Time

Reading time from the system clock is a runtime detail, whereas **time rules** belong to business logic. Use cases can inject `Clock` to test cutoffs; domain methods take explicit instants. If time requires timezones/business calendars, use appropriate abstractions and types rather than scattering `Date.now()` across classes.

### 15.5. External Service Errors and Timeouts

Ports should not expose SDK exceptions. Adapters map vendor errors into meaningful integration/application errors: timeout, unavailable, declined, conflict. Use cases decide retries/compensation per contract. Do not let the domain catch every exception and return `false`.

### 15.6. Read Models and the Query Side

Not every query needs to hydrate a full aggregate. A query handler can use a read repository/projection optimized for the screen, as long as the contract belongs to application and the adapter stays outside. Do not force every query through a generic CRUD repository or import ORM models into the UI.

### 15.7. Can Domain Models Use External Libraries?

Yes, but analyze stability, licensing, security, runtime behavior, and exposed types. A `Decimal` library can be an acceptable technical dependency if it does not drag in an ORM/framework. If vendor types spread into every public domain contract, consider internal wrappers/value types with clear benefits.

## 16. Evidence and Metrics for Evaluating Module Boundaries

| Signal | What It Can Indicate | Limitations |
| --- | --- | --- |
| Imports from domain to adapters/frameworks | Inverted static dependency direction | Some pure dependencies can be reasonable |
| Vendor packages in core signatures | Level of external type leakage | Does not measure contract quality alone |
| Import cycles between modules | Possibly blurred ownership boundaries | Some test/generated cycles may be exceptions |
| Modules importing internal paths of other modules | Public API bypassed | Check migration/tooling reasons |
| Use case tests needing a real database | Core and adapters may be coupled | Some DB tests are valid; not all are wrong |
| Adapters implementing a port | Actual substitutability | Multiple adapters are not required to prove DIP |
| Vendor errors leaking into core | Leaked contracts | Needs tracing and error-mapping tests |
| Effort to swap ORM/SDK in a spike | Technology coupling level | Must account for migrations and operations |
| Places reading environment/globals | Hidden dependencies | Some bootstrap config is valid |
| Adapter contract test count | Integration protection level | Tests may miss production edge cases |
| Connection client instantiation sites | Lifecycle and pooling management | Not every client must be a singleton |
| Lines in interface/port | Not a quality metric | A small interface with the wrong contract is still bad |

### 16.1. Before/After Evaluation Questions

- Can the domain be imported and tested without installing Express/Prisma?
- Can the use case run from HTTP, queue, and CLI without changing its signature?
- Does a Prisma schema change affect only adapters/migrations?
- Does a JSON response change affect only API mappers/controllers/client contracts?
- Are SDK errors mapped at the boundary?
- Are circular imports and imports into other modules' internals gone?
- Do ports reflect real needs rather than copying vendor APIs?
- Do adapters honor transaction/lifecycle contracts?

**Do not use interface counts or adapter counts as KPIs.** The goal is clear boundaries, proper dependency direction, and technology changes that do not force business changes.

## 17. Practice Exercises

### Exercise A — Use Case Accepting Express Request

`CreatePayment.execute(req: Request)` reads the body, user session, and calls the gateway. Identify which dependencies belong to the boundary and what command the use case actually needs.

*Hint:* The controller validates/parses HTTP and extracts the verified principal; the use case accepts a command with the required data and typed authorization context. Do not pass the raw `Request`.

### Exercise B — Domain Importing a Prisma Model

`Invoice extends Prisma.Invoice` for convenient getters. Why is this risky, and what structure can replace it?

*Hint:* The domain becomes tied to the generated schema and ORM lifecycle. Use a separate domain entity/value model, a mapper between persistence records and domain snapshots, and a repository port.

### Exercise C — Interface Mirroring a Vendor

A `PaymentPort` has 45 methods and returns `Stripe.PaymentIntent`. Has this interface inverted the dependency?

*Hint:* Not yet. The core still depends on vendor types/capabilities. Narrow it to authorize/capture/refund use cases and map results/errors inside the adapter.

### Exercise D — Tests Requiring a Database

Unit tests for tax policy must boot PostgreSQL because the class calls Prisma directly to fetch rates. How can this be improved?

*Hint:* Separate pure calculation; if tax rates need external data, define a port to fetch context or pass context into the use case. Test policy with deterministic data; integration-test the adapter separately.

### Exercise E — Prisma Renames a Column

After renaming column `totalCents` to `total_minor`, application use case tests fail to compile. Which boundary might be wrong?

*Hint:* Core code may be importing generated Prisma types or returning storage models. The mapper/repository adapter should absorb schema changes; application contracts should preserve internal language.

### Exercise F — Application Service Calling Repository and Clock

A reviewer claims a use case with two dependencies violates Single Responsibility. Is that true?

*Hint:* Not automatically. It may be orchestrating a single invoice-creation workflow. Check reasons to change and contracts; two dependencies serving the same use case do not mean two independent responsibilities.

### Exercise G — Transaction Ports

A use case needs to save an invoice and a ledger atomically. Two repository ports each open their own transactions. What goes wrong?

*Hint:* There is no atomicity guarantee across the two writes. Design a unit-of-work/transaction port or orchestration adapter with explicit commit/rollback contracts and integration tests. Do not leak Prisma transaction clients into the core.

### Exercise H — Event Broker

A domain entity calls `kafka.send` immediately when changing status. Why might events be emitted at the wrong time?

*Hint:* Events could be sent before DB commit or even if the transaction rolls back. Separate domain events/outbox from the broker adapter, and define delivery/idempotency contracts.

### Exercise I — Type-Only Import

Domain uses only `import type { Request } from "express"`, never calling Express at runtime. Is it framework-independent?

*Hint:* Not completely; type imports still create compile-time dependencies and force callers to understand framework types. Use internal commands/ports.

### Exercise J — One Interface per Function

A team creates an interface for `add(a, b)` and injects it into every class. What are the benefits and risks?

*Hint:* For stable pure calculations, a function usually suffices. Interfaces make sense only when there is a real boundary, variation, or test seam. Do not add indirection without a reason.

### Exercise K — Multi-Tenant Singleton

A repository adapter stores `currentTenantId` in a singleton field and overwrites it per request. What can two concurrent requests cause?

*Hint:* Tenant context gets overwritten and queries can leak cross-tenant data. Pass authenticated tenant context explicitly per request/method; test concurrency and isolation.

### Exercise L — Checking the Import Graph

A Billing module imports `orders/internal/order-table` because the public API lacks a needed query. What should be done?

*Hint:* Identify the contract Billing actually needs; add a public query port/API on Orders or an appropriate adapter. Do not open the entire internal model or create an arbitrary shared package.

### Dependency Boundary Review Sheet

```text
Module/use case:          CreateInvoiceUseCase
Suspicious dependencies:  PrismaClient, Express Request, SDK, process.env
Contract-owning layer:    Application/domain based on needed capability
Core capabilities needed: Save invoice, generate ID, read clock
Proposed ports:           InvoiceRepository, IdGenerator, Clock
Outer adapters:           PrismaInvoiceRepository, UUID, SystemClock
HTTP boundary:            Parse request -> command -> use case -> response
Domain rules:             Subtotal, tax rounding, total
Storage contract:         Mapping, precision, transaction, unique errors
API contract:             Request validation, status, JSON field mapping
Runtime concerns:         Client lifecycle, pooling, shutdown
Risks:                    Import cycles, vendor type leakage, global state
Core tests:               Fake ports, expected values, error ordering
Adapter tests:            DB/SDK contracts, mapping, rollback, retries
Architecture check:       Core imports no concrete adapters/frameworks
Success criteria:         Details change without changing core contracts
```

## Takeaways

**Detect inner layers depending directly on outer details by checking import direction, signature types, and reasons to change.** Domain/application code should express needs in business language and contracts owned by the side needing the capability; ORMs, HTTP frameworks, SDKs, system clocks, and brokers belong behind **adapters** in outer layers. Use **Dependency Inversion** and ports/adapters to protect the core, without creating interfaces merely to wrap every function or mirror entire vendor APIs. Keep mappers, error mapping, transactions, and lifecycles at the right boundary; test the core with fakes, adapters with contract/integration tests, and import graphs with architecture rules. The desirable outcome is that **business logic can be tested and changed independently of frameworks, storage, and providers while contracts and side effects remain correct**.
