# Identifying Hard-to-Test Code Caused by Hidden Dependencies and Shared State

A test calls **InvoiceService.issue("ORD-1")** and sometimes receives a different invoice number even though the input data has not changed. The test passes when run in isolation, fails when run as part of the full suite, and produces different results when run in a different order. Upon investigation, the service is reading the current tenant directly from a global context, getting the time from the system clock, generating codes with a random generator, accessing a singleton repository, and writing to a shared map.

Those are **hidden dependencies**: they affect the result but do not appear explicitly in the component's parameters or contract. When data can be read and written concurrently by multiple calls, we also have **shared state**. These dependencies make tests hard to reproduce, hard to isolate, and hard to understand when one run differs from the previous one.

Refactoring is not only about making tests easier to write. The goal is to **make explicit the data and collaborators that the behavior needs**, limit where state is owned, and allow important rules to be verified with deterministic inputs. We can use dependency injection, explicit context parameters, adapters at the boundary, and **functional core / imperative shell**. However, we should not mock everything or turn every constant into an interface; only introduce boundaries for dependencies that genuinely affect behavior.

This lesson belongs to the **Testing and Diagnosis** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verify them using context, tests, and metrics, and then select an appropriate refactoring technique. The focus of this lesson is diagnosing hard-to-test code caused by hidden dependencies and shared state, and then making controlled changes while preserving the required contract.

## 1. What Is a Hidden Dependency?

A function has a dependency when it needs an external value or capability to perform its work. A dependency is not bad in itself; the problem is that **the reader cannot see it at the boundary of the function or object**, and there is no clear way to control it in tests.

Example:

~~~ts
function createInvoice(orderId: string) {
  const tenantId = TenantContext.currentTenantId();
  const order = GlobalOrderRepository.find(orderId);
  const issuedAt = new Date();
  const taxRate = GlobalTaxRates[tenantId];
  // ...
}
~~~

The signature only shows that the function accepts **orderId**, yet its behavior also depends on the tenant context, repository, clock, and tax configuration. Two calls with the same orderId can yield different results because the context or time has changed.

### Common Sources of Hidden Dependencies

| Source | Example | Why is it hard to test? |
| --- | --- | --- |
| **System clock** | Date.now(), new Date() | Cannot control the point in time and time zone |
| **Randomness** | Math.random(), default UUID | Hard to reproduce results without seeding or substituting |
| **Environment variables** | process.env, global config | Tests depend on the host machine and env mutation order |
| **Singleton/service locator** | Container.resolve(...), GlobalRepository | Dependencies do not appear on the constructor |
| **Static mutable field** | Cache.currentTenant, Sequence.next | State outlives a single test or request |
| **Module-level state** | let activeUser, const cache = new Map() | Multiple imports share the same instance |
| **Ambient context** | Thread-local, AsyncLocalStorage, request context | Behavior depends on who set up the context beforehand |
| **Direct I/O** | HTTP, filesystem, database inside business functions | Tests require external environments or deep mocks |
| **Default locale/timezone** | toLocaleString() without passing locale | Results vary across machines and configurations |
| **Process state** | Current working directory, global registry | One test can alter the environment of other tests |

An immutable constant or a shared pure function is not a problem simply because it lives at module scope. Focus on dependencies that are **mutable, produce side effects, or depend on the execution environment**.

## 2. What Is Shared State?

**Shared state** is data that can be accessed by multiple calls, objects, or tests. If at least one party can mutate that data, the remaining parties can be affected by the timing and order of operations.

~~~text
                 Shared mutable state
                 currentTenant / cache
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Request A   Request B    Test C
             |           |           |
          writes       reads       resets
~~~

Example:

~~~ts
const invoiceSequenceByTenant = new Map<string, number>();

function nextInvoiceSequence(tenantId: string): number {
  const next = (invoiceSequenceByTenant.get(tenantId) ?? 0) + 1;
  invoiceSequenceByTenant.set(tenantId, next);
  return next;
}
~~~

Two tests using the same tenant may receive different sequence numbers depending on which test runs first. Within a single process, two requests also share the map; when running multiple processes, each process has its own map so sequences can collide. Resetting the map in tests only masks part of the problem and does not turn it into a safe sequence allocator in production.

### 2.1. Shared State Does Not Mean Every Shared Object

- **Immutable shared data:** fixed lookup tables that are frozen and read-only are usually safe.
- **Per-call local state:** local variables created fresh on each call, not shared across executions.
- **Per-instance mutable state:** only one instance owns the state; we still need to check whether the instance is used concurrently.
- **Process-wide mutable state:** static fields, singletons, or module variables that can affect multiple requests.
- **Distributed shared state:** databases, caches, or message brokers accessed by multiple processes; requires concurrency/consistency contracts.

Do not eliminate caches or state just because they are shared. We need to identify the owner, synchronization rules, lifetime, read/write permissions, and how to test them.

## 3. Why Do These Dependencies Make Testing Difficult?

A good test needs to control the conditions that affect the outcome and be repeatable. Hidden dependencies force tests to know about external environment details.

| Issue | Symptom in tests | Consequence |
| --- | --- | --- |
| **Nondeterminism** | Clock or random produces a different result each run | Flaky tests, hard to reproduce bugs |
| **Order dependence** | Test A must run before Test B | Fails when run in isolation or in parallel |
| **Leakage** | One test leaves global state for the next test | Suite outcome depends on execution history |
| **Slow feedback** | Unit tests must call DB/network | Slow tests that are hard to run frequently |
| **Difficult setup** | Must configure env, tenant, singletons, and files | Tests require extensive knowledge outside behavior |
| **Hidden failure paths** | Deep mocks hide real timeouts or exceptions | Tests are green while integration still breaks |
| **Parallel interference** | Two tests write to the same cache or env concurrently | Race conditions and hard-to-reproduce failures |
| **Unclear ownership** | Unclear who is allowed to reset or modify state | Fixing a test can break another request |

**Hard-to-test code is often a signal of coupling or unclear responsibility**, but not every function that needs a database must be turned into a multi-interface architecture. An integration test can use a real database in an isolated environment; what matters is knowing which tests verify pure logic and which tests verify integration.

## 4. Before Refactoring: InvoiceService Relying on Global Environment

Suppose an invoicing application has the following rules:

1. Each invoice belongs to one **tenant** and one order within that tenant.
2. Input monetary amounts are non-negative integer VND; tax is expressed in basis points (1% = 100 bps).
3. Tax is rounded up (ceiling) to an integer VND.
4. The invoice stores the pre-tax amount, tax amount, total amount, invoice number, and issuance timestamp.
5. An **INVOICE_ISSUED** event must be written to the outbox in the same transaction as the invoice so consumers can process it later.
6. Existing callers invoke **issue(orderId)**; the tenant is obtained from the request context.

The following snippet illustrates the problem. The global services are **illustrative assumptions for this example**, not the API of a specific framework:

~~~ts
const sequenceByTenant = new Map<string, number>();

export class InvoiceService {
  async issue(orderId: string) {
    const tenantId = TenantContext.currentTenantId();
    const order = await GlobalOrderRepository.find(orderId);

    if (order === null) {
      throw new Error("ORDER_NOT_FOUND");
    }
    if (order.tenantId !== tenantId) {
      throw new Error("ORDER_NOT_ACCESSIBLE");
    }

    const issuedAt = new Date();
    const taxRateBps = GlobalTaxRates[tenantId];
    const sequence = (sequenceByTenant.get(tenantId) ?? 0) + 1;
    sequenceByTenant.set(tenantId, sequence);

    const randomPart = Math.floor(Math.random() * 1_000_000);
    const invoiceNumber =
      "INV-" + tenantId + "-" + Date.now() + "-" + randomPart;

    const taxVnd = Math.ceil(order.subtotalVnd * taxRateBps / 10_000);
    const invoice = {
      invoiceNumber,
      orderId,
      tenantId,
      issuedAt: issuedAt.toISOString(),
      subtotalVnd: order.subtotalVnd,
      taxVnd,
      totalVnd: order.subtotalVnd + taxVnd,
      sequence,
    };

    await GlobalInvoiceRepository.saveAndEnqueue(invoice, {
      type: "INVOICE_ISSUED",
      invoiceNumber,
      tenantId,
      occurredAt: invoice.issuedAt,
    });

    return invoice;
  }
}
~~~

### 4.1. Dependency Inventory

| Dependency | Where is it being accessed? | Can it be controlled from the signature? |
| --- | --- | --- |
| Tenant context | TenantContext.currentTenantId() | No |
| Order repository | GlobalOrderRepository.find() | No |
| Tax config | GlobalTaxRates[tenantId] | No |
| Clock | new Date(), Date.now() | No |
| Random source | Math.random() | No |
| Sequence map | sequenceByTenant | No |
| Invoice/outbox writer | GlobalInvoiceRepository.saveAndEnqueue() | No |

Readers of the method only see **orderId**, yet the behavior depends on at least seven sources. A test that wants to verify the tax formula has to mock or replace multiple singletons, or spin up an entire integration environment.

### 4.2. Shared State and Race Bugs

The sequence map is shared state within the process. If two requests for the same tenant run concurrently, the read-then-write is not an atomic sequence allocation protected across processes. In a multi-instance environment, each instance has its own map. A restart also resets the sequence back to its initial state.

Random plus timestamp does not guarantee uniqueness either. Two requests can collide; if invoice numbers must be unique per tenant, the data owner must allocate numbers using an appropriate atomic/unique mechanism, typically at the persistence boundary.

### 4.3. Why Can Tests Become Flaky?

- The `issuedAt` result changes depending on when the test runs.
- `invoiceNumber` changes according to the clock and randomness.
- The current tenant depends on a context configured externally.
- The sequence from a previous test affects the next test.
- Parallel tests can concurrently mutate the map or global config.
- The invoice/outbox writer can write real data if a test forgets to replace the singleton.

Adding `clearAllMocks` does not reset a module-level `Map` or state living inside a service locator if the test does not own them.

## 5. Diagnose Before Fixing: Distinguish Sources of Dependencies and State

Build a table according to **who creates, who owns, who reads, who writes, and how long it lives**:

| Value | Source | Lifetime | Is it mutable? | Risk |
| --- | --- | --- | --- | --- |
| Tenant ID | Ambient request context | Per request | Context can change | Wrong tenant or missing context in jobs |
| Order snapshot | Repository singleton | Per call/query | Persistent data changes | Tests depend on DB |
| Tax rate | Global config | Per process/version | Can be reloaded | Tests depend on env/config |
| Current time | System clock | Every read | Time always advances | Boundary tests are hard to reproduce |
| Invoice number | Clock + random + map | Process/request | Stateful | Collisions, races, test order |
| Invoice storage | Global repository | Long-lived | Yes | Hard to isolate integration |
| Event bus | Global publisher | Long-lived | Has side effects | Tests may emit real events |

### 5.1. Diagnostic Questions

1. If the same input is passed twice under the same conditions, is the output identical?
2. Is everything needed to run the method visible in the constructor or parameters?
3. Can the core rules be tested without opening the network, DB, or filesystem?
4. Can one test alter the outcome of another test?
5. Can two concurrent requests overwrite or read each other's state?
6. Is there a way to replace the clock, random source, and config with fixed values?
7. Does any module access a singleton directly instead of receiving a contract?
8. Who is responsible for uniqueness, transactions, and event delivery?

There is no need to eliminate every dependency. Determine which dependencies **need to be substituted in tests**, which need an **operational contract**, and which can be **immutable values**.

## 6. After Refactoring: Move Dependencies to Explicit Boundaries

We preserve the public method **issue(orderId)** for existing callers. An adapter at the boundary obtains the tenant from the request context and then invokes the internal use case with a complete command. The use case receives its collaborators via its constructor.

### 6.1. Define Dependency Contracts

~~~ts
export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  subtotalVnd: number;
}>;

export type IssueInvoiceCommand = Readonly<{
  orderId: string;
  tenantId: string;
}>;

export type Invoice = Readonly<{
  invoiceNumber: string;
  orderId: string;
  tenantId: string;
  issuedAt: string;
  subtotalVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;

export type InvoiceIssuedEvent = Readonly<{
  type: "INVOICE_ISSUED";
  invoiceNumber: string;
  tenantId: string;
  occurredAt: string;
}>;

export interface OrderReader {
  findForTenant(
    orderId: string,
    tenantId: string
  ): Promise<OrderSnapshot | null>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface TaxRateProvider {
  rateBpsFor(tenantId: string): number;
}

export interface InvoiceNumberGenerator {
  nextForTenant(tenantId: string): Promise<string>;
}

export interface InvoiceWriter {
  saveAndEnqueue(
    invoice: Invoice,
    event: InvoiceIssuedEvent
  ): Promise<void>;
}
~~~

The contracts state what the use case needs:

- An order belonging to the requested tenant.
- A deterministic point in time.
- A tax rate for the tenant.
- A unique invoice number allocated according to the owner's rules.
- An operation to persist the invoice and record the outbox event according to the contract.

They do not leak the ORM, SQL, table names, message broker, or how the clock is implemented.

### 6.2. Separate Pure Calculations from I/O

**Functional core** is the computation based on explicit input data, without reading the environment or mutating state on its own. **Imperative shell** is the part that fetches data, calls collaborators, and executes side effects. The example uses `BigInt` for monetary calculation, so the TypeScript target and runtime must support ES2020 or later.

~~~ts
type InvoiceCalculationInput = Readonly<{
  invoiceNumber: string;
  order: OrderSnapshot;
  issuedAtEpochMs: number;
  taxRateBps: number;
}>;

export function calculateInvoice(
  input: InvoiceCalculationInput
): Invoice {
  if (!Number.isSafeInteger(input.order.subtotalVnd) ||
      input.order.subtotalVnd < 0) {
    throw new RangeError("INVALID_SUBTOTAL");
  }
  if (!Number.isInteger(input.taxRateBps) ||
      input.taxRateBps < 0 ||
      input.taxRateBps > 10_000) {
    throw new RangeError("INVALID_TAX_RATE");
  }
  if (!Number.isFinite(input.issuedAtEpochMs)) {
    throw new RangeError("INVALID_ISSUED_AT");
  }

  const issuedAt = new Date(input.issuedAtEpochMs);
  if (Number.isNaN(issuedAt.getTime())) {
    throw new RangeError("INVALID_ISSUED_AT");
  }

  const subtotal = BigInt(input.order.subtotalVnd);
  const rate = BigInt(input.taxRateBps);
  const tax = (subtotal * rate + 9_999n) / 10_000n;
  const total = subtotal + tax;

  if (total > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new RangeError("INVOICE_TOTAL_OUT_OF_RANGE");
  }

  return {
    invoiceNumber: input.invoiceNumber,
    orderId: input.order.id,
    tenantId: input.order.tenantId,
    issuedAt: issuedAt.toISOString(),
    subtotalVnd: input.order.subtotalVnd,
    taxVnd: Number(tax),
    totalVnd: Number(total),
  };
}
~~~

This function does not read the clock, repository, or config. Given the same valid input, the result is always identical. Passing **epoch milliseconds** as a number avoids passing a mutable `Date` object from the caller into the core. The function still validates inputs to protect the invariants of the calculation itself.

### 6.3. Use Case Receives Dependencies via Constructor

~~~ts
export class IssueInvoiceUseCase {
  constructor(
    private readonly orders: OrderReader,
    private readonly clock: Clock,
    private readonly taxRates: TaxRateProvider,
    private readonly invoiceNumbers: InvoiceNumberGenerator,
    private readonly invoices: InvoiceWriter
  ) {}

  async execute(command: IssueInvoiceCommand): Promise<Invoice> {
    const order = await this.orders.findForTenant(
      command.orderId,
      command.tenantId
    );

    if (order === null) {
      throw new Error("ORDER_NOT_FOUND");
    }
    if (order.tenantId !== command.tenantId) {
      throw new Error("ORDER_NOT_ACCESSIBLE");
    }

    const issuedAtEpochMs = this.clock.nowEpochMs();
    const taxRateBps = this.taxRates.rateBpsFor(command.tenantId);
    const invoiceNumber =
      await this.invoiceNumbers.nextForTenant(command.tenantId);

    const invoice = calculateInvoice({
      invoiceNumber,
      order,
      issuedAtEpochMs,
      taxRateBps,
    });

    const event: InvoiceIssuedEvent = {
      type: "INVOICE_ISSUED",
      invoiceNumber,
      tenantId: command.tenantId,
      occurredAt: invoice.issuedAt,
    };

    await this.invoices.saveAndEnqueue(invoice, event);
    return invoice;
  }
}
~~~

**What became clearer:** every required dependency appears in the constructor; the tenant arrives via the command; time, rate, invoice number, and persistence all have contracts. The use case no longer knows about singletons.

**What was preserved:** the use case still checks that the order exists and belongs to the tenant; errors and invoice data are produced according to the contract. External APIs are not forced to change.

### 6.4. Keep the Old Public Facade at the Boundary

If existing callers already call **issue(orderId)**, an adapter can continue to preserve that signature:

~~~ts
export interface TenantContext {
  currentTenantId(): string;
}

export class InvoiceService {
  constructor(
    private readonly tenantContext: TenantContext,
    private readonly useCase: IssueInvoiceUseCase
  ) {}

  issue(orderId: string): Promise<Invoice> {
    const tenantId = this.tenantContext.currentTenantId();
    return this.useCase.execute({ orderId, tenantId });
  }
}
~~~

The context still exists at the boundary because the request framework needs to supply the current tenant. The difference is that **only the adapter knows how to read the ambient context**; business logic receives the tenant explicitly. Background jobs or command-line tools can call the use case directly with an authenticated tenant without faking a request context.

## 7. Creating Fake Dependencies for Deterministic Testing

Tests do not need to start a DB or use a real clock to verify calculations and orchestration. Each test creates its own dependencies, avoiding state shared between tests:

~~~ts
import { describe, expect, it } from "vitest";

function createInvoiceHarness(
  order: OrderSnapshot | null = {
    id: "ORD-1",
    tenantId: "TENANT-A",
    subtotalVnd: 10_001,
  }
) {
  const saved: Invoice[] = [];
  const queued: InvoiceIssuedEvent[] = [];
  const orderCalls: Array<{ orderId: string; tenantId: string }> = [];

  const orders: OrderReader = {
    async findForTenant(orderId, tenantId) {
      orderCalls.push({ orderId, tenantId });
      if (order === null || order.tenantId !== tenantId ||
          order.id !== orderId) {
        return null;
      }
      return order;
    },
  };

  const clock: Clock = {
    nowEpochMs: () => Date.UTC(2026, 0, 1, 0, 0, 0),
  };

  const taxRates: TaxRateProvider = {
    rateBpsFor: tenantId => tenantId === "TENANT-A" ? 1_000 : 0,
  };

  const invoiceNumbers: InvoiceNumberGenerator = {
    nextForTenant: async tenantId => "INV-" + tenantId + "-TEST-001",
  };

  const invoices: InvoiceWriter = {
    async saveAndEnqueue(invoice, event) {
      saved.push(invoice);
      queued.push(event);
    },
  };

  const useCase = new IssueInvoiceUseCase(
    orders,
    clock,
    taxRates,
    invoiceNumbers,
    invoices
  );

  return { useCase, saved, queued, orderCalls };
}
~~~

The fake above has useful properties:

- The clock always returns the same timestamp.
- The tax rate is determined from the tenant.
- The invoice number is predictable.
- The order reader records the arguments it received.
- The store records invoices and events in a local collection belonging to the test.
- Each call to the helper creates fresh state instead of using a global `Map`.

This is a **fake** because it has simple behavior and holds data in memory. A **mock** typically focuses on verifying interactions/expectations; a **stub** simply returns fixed results. The label matters less than whether the test verifies the right behavior and contract.

## 8. Testing the Functional Core and Use Case

### 8.1. Testing Pure Calculations

~~~ts
import { describe, expect, it } from "vitest";

describe("calculateInvoice", () => {
  it("calculates tax, total, and deterministic timestamp", () => {
    const invoice = calculateInvoice({
      invoiceNumber: "INV-TEST-001",
      order: {
        id: "ORD-1",
        tenantId: "TENANT-A",
        subtotalVnd: 10_001,
      },
      issuedAtEpochMs: Date.UTC(2026, 0, 1),
      taxRateBps: 1_000,
    });

    expect(invoice).toEqual({
      invoiceNumber: "INV-TEST-001",
      orderId: "ORD-1",
      tenantId: "TENANT-A",
      issuedAt: "2026-01-01T00:00:00.000Z",
      subtotalVnd: 10_001,
      taxVnd: 1_001,
      totalVnd: 11_002,
    });
  });

  it("does not mutate input and returns identical results for identical inputs", () => {
    const input: InvoiceCalculationInput = {
      invoiceNumber: "INV-TEST-002",
      order: {
        id: "ORD-2",
        tenantId: "TENANT-A",
        subtotalVnd: 100,
      },
      issuedAtEpochMs: Date.UTC(2026, 0, 1),
      taxRateBps: 500,
    };
    const before = structuredClone(input);

    expect(calculateInvoice(input)).toEqual(calculateInvoice(input));
    expect(input).toEqual(before);
  });

  it("rejects invalid subtotal or rate", () => {
    const base: InvoiceCalculationInput = {
      invoiceNumber: "INV-TEST-003",
      order: {
        id: "ORD-3",
        tenantId: "TENANT-A",
        subtotalVnd: 100,
      },
      issuedAtEpochMs: Date.UTC(2026, 0, 1),
      taxRateBps: 500,
    };

    expect(() => calculateInvoice({
      ...base,
      order: { ...base.order, subtotalVnd: -1 },
    })).toThrow(new RangeError("INVALID_SUBTOTAL"));

    expect(() => calculateInvoice({
      ...base,
      taxRateBps: 10_001,
    })).toThrow(new RangeError("INVALID_TAX_RATE"));
  });
});
~~~

This test verifies values, rounding, timestamp formatting, and input immutability. `structuredClone` requires a runtime that supports the API; in older environments, fixtures can be copied by constructing a new object. Do not add a dependency just to clone a small flat object.

### 8.2. Testing Use Case Orchestration

~~~ts
describe("IssueInvoiceUseCase", () => {
  it("passes tenant explicitly and saves invoice together with outbox event", async () => {
    const { useCase, saved, queued, orderCalls } =
      createInvoiceHarness();

    const invoice = await useCase.execute({
      orderId: "ORD-1",
      tenantId: "TENANT-A",
    });

    expect(orderCalls).toEqual([{
      orderId: "ORD-1",
      tenantId: "TENANT-A",
    }]);
    expect(invoice.totalVnd).toBe(11_002);
    expect(saved).toEqual([invoice]);
    expect(queued).toEqual([{
      type: "INVOICE_ISSUED",
      invoiceNumber: "INV-TENANT-A-TEST-001",
      tenantId: "TENANT-A",
      occurredAt: "2026-01-01T00:00:00.000Z",
    }]);
  });

  it("does not create invoice when order does not exist or belongs to wrong tenant", async () => {
    const { useCase, saved, queued } = createInvoiceHarness(null);

    await expect(useCase.execute({
      orderId: "MISSING",
      tenantId: "TENANT-A",
    })).rejects.toThrow(new Error("ORDER_NOT_FOUND"));

    expect(saved).toEqual([]);
    expect(queued).toEqual([]);
  });
});
~~~

Fakes allow testing the use case without a DB. However, fakes do not prove that the real persistence adapter implements transactions and the outbox properly; that requires an integration test with the real implementation or an equivalent test environment.

### 8.3. Testing the Context Adapter

The `InvoiceService.issue(orderId)` adapter needs its own test: when the context returns `TENANT-A`, the use case receives the right tenant; when the context has no tenant, the adapter throws or returns the exact error specified by the application contract. Do not let tenant context coverage disappear just because the use case now takes the tenant explicitly.

## 9. Choosing the Right Boundary: Constructor Injection, Parameters, or Context?

No single way of passing dependencies fits every case:

| Passing style | Appropriate when | Example |
| --- | --- | --- |
| **Function parameter** | Data is only needed for a single computation | calculateInvoice(input) |
| **Constructor injection** | Collaborator is used throughout the object's lifetime | IssueInvoiceUseCase(orders, clock, ...) |
| **Per-call context** | Information varies per request/job | tenantId, actorId, correlationId |
| **Adapter at boundary** | Must read ambient framework context | HTTP adapter reads tenant and passes it to use case |
| **Immutable configuration** | Values stable per instance/version | Validated and frozen TaxPolicyConfig |
| **Port/interface** | Need to swap implementations or test boundary | OrderReader, InvoiceWriter |

### 9.1. Do Not Turn Every Constant into a Dependency

There is no need to inject:

- An unchanging mathematical constant.
- A pure, deterministic function with no I/O.
- A data type or enum.
- A truly immutable table with the same semantics throughout its lifetime.

If a value needs to reload by tenant or version, model it as a provider with a contract. If it does not change, a clearly named constant may be simpler.

### 9.2. A Constructor Is Not a Dumping Ground for Everything

If a constructor has 20 parameters, the object may be accumulating too many responsibilities or the dependencies can be grouped by meaningful capability. However, do not create a giant `ApplicationContext` just to shorten the parameter list; that can hide dependencies all over again.

## 10. Controlling Shared State by Lifetime and Ownership

To evaluate a piece of state, explicitly document:

| Question | Example with invoice sequence |
| --- | --- |
| Who creates it? | Invoice number generator |
| Who can read/write it? | Only the generator or persistence owner |
| How long does it live? | Potentially across multiple processes/restarts |
| Does it need system-wide uniqueness? | Yes, per tenant if required by the contract |
| Is there concurrency? | Multiple requests/processes may allocate numbers concurrently |
| Protection mechanism? | Atomic sequence, unique constraint, or ID service |
| How to test it? | Uniqueness/concurrency contract tests and storage integration tests |

An in-memory map may suffice for tests or a local cache; it should not be the source of truth for sequence numbers that must be unique across instances. Replacing state with dependency injection only makes **ownership clearer**; it does not solve atomicity on its own.

### 10.1. Do Not Share Mutable Fixtures Between Tests

~~~ts
// Prone to leakage between tests:
const sharedSavedInvoices: Invoice[] = [];

it("test A", async () => {
  sharedSavedInvoices.push(/* ... */);
});

it("test B", async () => {
  // Outcome depends on whether test A has already run.
});
~~~

Create fixtures inside each test or `beforeEach` so each gets fresh state:

~~~ts
function createSavedInvoiceStore() {
  const saved: Invoice[] = [];
  return {
    saved,
    writer: {
      async saveAndEnqueue(
        invoice: Invoice,
        _event: InvoiceIssuedEvent
      ) {
        saved.push(invoice);
      },
    } satisfies InvoiceWriter,
  };
}
~~~

If using `beforeEach`, each test must receive a fresh instance. Using `afterEach` to reset global state may be necessary when testing legacy code, but it is a temporary isolation measure; it does not replace identifying the owner and reducing hidden state.

## 11. Clock, Randomness, and Environment: Making Results Reproducible

### 11.1. Clock

Do not let domain logic call `new Date()` multiple times if a single decision requires a consistent point in time. Pass the timestamp in the input or use a `Clock`:

~~~ts
interface Clock {
  nowEpochMs(): number;
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
~~~

In tests, a fake clock returns a fixed timestamp. This makes it possible to accurately test day boundaries, expiration times, and time zones without waiting for real time.

### 11.2. Random/ID

If randomness is part of the behavior, place a generator at the boundary:

~~~ts
interface IdGenerator {
  next(): string;
}

class UuidGenerator implements IdGenerator {
  next(): string {
    return crypto.randomUUID();
  }
}
~~~

In tests, use a generator returning `ID-TEST-001`. For IDs requiring system-wide uniqueness, the generator must have a probability/collision contract or atomic allocation; test fakes do not prove that property.

### 11.3. Environment and Configuration

Read `process.env` at the composition root, validate it, and convert it into an explicit configuration. Domain policies receive parsed values rather than reading the environment in every method. If config changes at runtime, the provider must describe versioning, caching, and consistency.

### 11.4. Locale and Timezone

Pass locale/timezone explicitly when formatting or use a deterministic adapter. Do not rely on the runner machine's defaults for values persisted to the DB or asserted in tests. For business timestamps, store an explicit instant and apply timezones according to domain rules.

## 12. Async Context and Tenant/Request Scope

Ambient context such as **AsyncLocalStorage**, thread-local, or framework request scope is convenient for logging/correlation, but if domain services read it directly, the dependency becomes hidden.

~~~text
HTTP Request
    |
    v
Request Adapter
    | reads authenticated tenant/actor
    v
IssueInvoiceCommand
    | tenantId, orderId
    v
Application Use Case
    |
    v
Domain Policy
~~~

Context can continue to be used for **correlation IDs, tracing, or logging** in infrastructure. For business decisions such as tenant, actor, currency, or data ownership, passing them explicitly into the use case is usually easier to test and audit.

**Do not trust `tenantId` from the request body if identity is already authenticated on the server.** The adapter must obtain the tenant from a trusted security context, verify permissions, and only then construct the command. Making dependencies explicit does not mean letting callers choose their own tenant.

### 12.1. Background Jobs Have No HTTP Request

Scheduled jobs typically have no request context. If a use case depends on `TenantContext.currentTenantId()`, the job must mock an ambient context or fail. A command with an explicit `tenantId` allows HTTP adapters, queue consumers, and CLIs to call the same use case according to contract. Each boundary remains responsible for authenticating its tenant source.

## 13. Functional Core / Imperative Shell

~~~text
       Imperative Shell
  (load data, clock, IDs, I/O)
              |
              v
        Explicit Input
              |
              v
       Functional Core
  (pure calculation, decisions)
              |
              v
        Explicit Result
              |
              v
       Imperative Shell
 (save, outbox, response, retry)
~~~

**Functional core**:

- Receives complete data via parameters.
- Does not read clock/random/env/globals.
- Does not mutate inputs or shared state.
- Does not call network/DB/filesystem.
- Returns deterministic results or errors based on inputs.

**Imperative shell**:

- Fetches data from repositories or APIs.
- Supplies IDs and timestamps.
- Selects config or policy based on context.
- Calls the core to compute.
- Persists data, outbox, events, or calls external systems.

Not all domain logic can be completely pure. A decision may require current state or locks. In such cases, make explicit the **read model/input snapshot**, transaction boundary, and side effects, rather than pretending a function is pure when it performs I/O.

## 14. Mock, Stub, Fake, and Integration Test: Which One to Use?

| Test double | Characteristics | When to use |
| --- | --- | --- |
| **Stub** | Returns fixed data | Testing logic branches with deterministic inputs |
| **Fake** | Simple implementation with real behavior in a small scope | In-memory repository or fake clock |
| **Mock/Spy** | Records interactions and verifies calls | Need to verify commands/events are sent properly |
| **Real dependency** | Uses real DB/adapter in a test environment | Verifying SQL, transactions, serialization, broker integration |

Do not mock every method of every collaborator. If a test only asserts that a function calls five methods in order without checking business outcomes, the test becomes brittle during refactoring. Prefer checking **observable behavior**, and only verify interactions when order or side effects are part of the contract.

### 14.1. Boundary-Based Test Pyramid

- **Unit tests:** pure logic, fast, deterministic; many edge cases.
- **Component/module tests:** use cases with fake ports, verifying orchestration.
- **Integration tests:** repositories, transactions, outbox, serialization, or real adapters.
- **End-to-end/contract tests:** consumers observe the right API and complete workflow.

There is no fixed test ratio for every project. Choose tests based on risk and where behavior is owned.

## 15. Diagnosing via Test History and Metrics

| Evidence | What it may indicate | Limitations |
| --- | --- | --- |
| Tests fail when run in parallel | Shared state or shared resources | Could be shared test port/file/DB |
| Tests pass only when run in order | Leakage or setup dependence | Must reproduce by running in reverse order |
| Global mocks in many places | Dependencies not expressed explicitly | Some frameworks require adapter mocks |
| Tests have to modify system clock | Time dependency without a seam | Some integration tests intentionally use real time |
| Unit tests require DB/network | Logic and I/O may be mixed | Some behavior can only be verified integrated |
| Flaky test count | Suite instability | Must classify root cause before fixing |
| Complex setup/teardown | Unclear state or dependency lifetime | Large fixtures sometimes reflect complex domains |
| Unit suite runtime | Feedback loop | Does not measure design quality by itself |
| Constructor dependency count | Exposed coupling | Many dependencies can signal many responsibilities, but not an automatic conclusion |
| Number of global/context reads | Scope of hidden dependencies | Search can miss dynamic access |
| Test order sensitivity | Shared mutable state | Could be due to test runner or infrastructure |
| Duplicate ID or tenant bleed bugs | Wrong ownership/concurrency | Needs traces and safe production data to verify |

**High code coverage does not prove good tests.** Tests can execute lines of code without checking outputs, errors, or invariants. Conversely, a small adapter may need few unit tests but one important integration test.

### 15.1. Finding Dependency Sources in the Repository

Illustrative commands for a TypeScript codebase:

~~~bash
rg -n "Date\.now|new Date\(|Math\.random|randomUUID" src
rg -n "process\.env|globalThis|Container\.resolve|\.getInstance\(" src
rg -n "static .*Map|static .*Set|new Map\(|new Set\(" src
rg -n "AsyncLocalStorage|currentTenant|currentUser|requestContext" src
~~~

Search results produce a list of candidates, not proof that every match is a smell. A local map inside a function is not shared state; `new Date()` inside an adapter may be the exact right place to read the clock. Trace ownership and the call graph.

## 16. Safe Refactoring Workflow

1. **Pick a hard-to-reproduce test or hard-to-control behavior.** Record the exact conditions causing it to fail.
2. **Inventory hidden dependencies.** Clock, random, config, tenant context, repository, cache, event bus, filesystem, network.
3. **Create a state/lifetime inventory.** Who creates, reads, writes, resets, and shares the state across which requests/tests?
4. **Write characterization tests.** Protect the outputs, errors, ordering, and side effects currently committed to.
5. **Separate business input from ambient context.** Move tenant/actor/currency needed for decisions into an explicit command/context.
6. **Put I/O behind ports.** Define interfaces around the behavior the consumer needs; do not copy an entire SDK into a giant interface.
7. **Extract the functional core.** Turn deterministic calculations into functions that accept complete inputs and return results.
8. **Inject nondeterministic sources.** Clock, ID generator, and config provider when they affect the outcome.
9. **Establish ownership of shared state.** Use atomic storage/unique constraints for uniqueness; dedicated scope for per-request state.
10. **Preserve legacy facades/adapters if the API is published.** Forward context and map into the new use case.
11. **Test each boundary.** Unit test core, fake-based module tests, integration tests for adapters/outbox/DB.
12. **Run the suite multiple ways.** Run in isolation, as a whole, in reverse order, and in parallel if the runner supports it.
13. **Re-measure and remove redundant abstractions.** Are tests more deterministic? Are fewer global mocks needed? Has the constructor become an unwieldy dependency list?

### 16.1. Migrate Incrementally, Do Not Rewrite Everything

With legacy code, you can start with a small seam:

- Replace `Date.now()` in one service with `Clock`.
- Replace one singleton repository with a narrow interface.
- Pass `tenantId` into an internal use case while keeping the old adapter.
- Extract one pure formula out of I/O.
- After each step, run the characterization tests.

There is no need to redesign the entire application just to fix one flaky test. When multiple smells appear together, prioritize the dependency that causes bugs or makes changes hardest to verify.

## 17. Common Pitfalls

**Mocking the entire system.** Tests may end up only verifying mocks calling mocks and fail to prove that real adapters/databases work.

**Using a fake clock while still calling `Date.now()` in another branch.** Tests do not fully control time; find every clock read within the relevant boundary.

**Resetting global state in `afterEach` and considering the design fixed.** Resetting may temporarily isolate legacy tests, yet production requests still share state.

**Injecting a service locator.** The constructor accepts `Container`, yet methods still resolve everything inside; dependencies remain hidden.

**Passing the entire request context into the domain.** A bloated context containing HTTP headers, user agent, traces, cookies, and unrelated metadata couples the domain to the framework.

**Using mutable singletons for convenience.** A singleton holding per-request state can be used by concurrent requests; singletons are only appropriate when behavior/state is genuinely safe and the contract is clear.

**Treating constructor injection as a concurrency fix.** Injecting a map or cache does not make read-modify-write operations atomic.

**Creating interfaces for every constant.** An immutable value or pure function does not need an abstraction just for mockability.

**Exporting private functions solely for testing.** You can test through module boundaries or test the core within the same package without unintentionally widening the public API.

**Testing only units while skipping persistence/outbox.** Fakes do not verify transactions, unique constraints, message delivery, or real schemas.

**Relying on coverage instead of assertions.** Executed lines of code do not mean invariants were checked.

**Changing errors and side-effect ordering during refactoring.** Separate bug fixes or contract changes into dedicated work items.

**Using mutable `Date` or mutable objects as core input and mutating them.** The core must not mutate inputs; pass instants or immutable value objects.

## 18. Practice Scenarios

### Scenario A — Test Dependent on Real Time

A test verifies that a subscription expires in 30 days. When run near midnight or when changing timezones, the result differs.

**Question:** What should be changed?

**Hint:** Clarify the timezone and semantics of "30 days", pass a `Clock` or instant as input, and test boundaries at fixed points in time. Do not simply increase timeouts or retry tests.

### Scenario B — Shared Tenant Context

A service stores `currentTenantId` in a static field. Two concurrent requests set different tenants; one request reads the other request's data.

**Question:** Is resetting the field after each request enough?

**Hint:** Not if requests overlap. Pass the tenant explicitly via the command or use a request-scoped context guaranteed by the framework, while verifying authorization at the boundary.

### Scenario C — In-Memory Sequence

An invoice number generator uses `Map<string, number>` and isolated tests all pass, yet multi-instance production produces duplicate numbers.

**Question:** Does dependency injection solve uniqueness?

**Hint:** No. An owner must allocate numbers via atomic persistence/sequence or an ID service with a uniqueness contract; test concurrent allocation and restarts.

### Scenario D — Randomness in Domain Logic

A function picks a random item to distribute a coupon. Tests occasionally receive a different coupon.

**Question:** Should randomness be removed?

**Hint:** Not if randomness is part of the behavior. Move a `RandomSource`/selector to the boundary or pass the chosen result; tests use a deterministic fake, while integration tests check the real random source.

### Scenario E — Global Event Bus

A unit test calls a service and accidentally sends an event to a shared broker.

**Question:** Where should the dependency be replaced?

**Hint:** Pass the publisher/outbox into the constructor or application boundary, use a fake for unit tests, and run integration tests against a broker/outbox in an isolated environment. Do not use a global bus inside the core.

### Scenario F — Test Passes Only When Run Alone

Test A adds an item to a module-level cache; Test B assumes an empty cache. Running B alone passes; running the suite makes B fail.

**Question:** What should you look for?

**Hint:** Shared mutable state and test order dependence. Create a separate cache per test or reset in a controlled way; if the production cache must be shared, test ownership, invalidation, and concurrency separately.

### Scenario G — Constructor Has Too Many Dependencies

A service ends up with 18 dependencies after refactoring. Previously it used a global container.

**Question:** Should the service locator be brought back?

**Hint:** Not automatically. Check whether the service has multiple responsibilities and whether use cases can be split or collaborators meaningfully grouped. Do not hide dependencies inside a giant context object.

### Scenario H — Fake Tests Pass, Real DB Fails

The fake `InvoiceWriter` always saves successfully; production has unique constraints and an outbox transaction. When writing the event fails, the invoice is saved without the event.

**Question:** Which test is missing?

**Hint:** An integration test verifying that saving the invoice and enqueueing the event happen in the same transaction/outbox contract; check rollback, retries, and duplicates. Fakes only test orchestration.

## 19. Diagnostic Checklist for Hard-to-Test Code

1. **Dependency inventory:** Which clocks, random sources, env vars, globals, singletons, service locators, or I/O does the method read?
2. **Visibility:** Do dependencies affecting results appear in parameters, constructors, or contracts?
3. **State ownership:** Who creates the state, who can write it, how long does it live, and which requests/tests share it?
4. **Determinism:** Do the same inputs and dependency snapshot yield the same result?
5. **Isolation:** Can tests run in isolation, with the full suite, in reverse order, and in parallel?
6. **Concurrency:** Is there shared mutable read-modify-write, caching, sequencing, or context?
7. **Core/shell:** Can pure calculations be separated from I/O and orchestration?
8. **Injection:** Which clocks, IDs, configs, repositories, and publishers genuinely need substitution?
9. **Contract:** Are public APIs, errors, side effects, tenant/auth, and serialization preserved?
10. **Test doubles:** Which stub/fake/mock is appropriate? Where are integration tests with a real DB, broker, or filesystem needed?
11. **Migration:** Can seams be added incrementally while keeping the old facade?
12. **Evidence:** Which flaky tests, shared writes, global access counts, setup times, and production bugs demonstrate the problem?
13. **Abstraction cost:** Are interfaces/service locators/contexts being created solely for mocking without improving ownership?

## Key Takeaways

- **Hidden dependencies are external data sources or behaviors not visible from the component's boundary**, such as clocks, randomness, global config, singletons, ambient contexts, and I/O.
- **Shared mutable state makes outcomes depend on ordering, timing, or other requests**, leading to flaky tests, races, and hard-to-reproduce issues.
- **Make dependencies explicit and establish state ownership** using parameters, constructor injection, ports, and adapters; do not mechanically inject every constant.
- **Separating the functional core from the imperative shell** allows deterministic rules to be tested with explicit inputs, while adapters handle I/O, context, and side effects.
- **Combine unit, module, contract, and integration tests** to protect both logic and persistence, outbox, concurrency, and external contracts; coverage alone is not enough.
