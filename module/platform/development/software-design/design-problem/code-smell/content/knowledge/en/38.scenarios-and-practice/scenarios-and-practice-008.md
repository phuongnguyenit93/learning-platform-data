# Reducing Global State and Verifying Test Isolation

An invoicing module uses a global variable for the current tenant, a shared cache, and a list of sent emails. Test A switches the tenant to A and checks tax; Test B switches the tenant to B and checks the invoice. When run individually, both pass. When the whole suite runs in a different order or in parallel, Test A sometimes receives Tenant B's tax rate. Another test fails because the sent-email list still contains entries from a prior run.

These are symptoms of **mutable global data** and **unisolated tests**. Tests depend on state left behind by other tests, execution order, or timing. In a real application, the same hidden state can also cause one request to read another request's context, stale cache reads due to missing invalidation, or one tenant's data leaking into another tenant's flow.

This lesson, **"Reducing Global State and Verifying Test Isolation"**, belongs to the **Scenarios and Practice** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to uncover risks in responsibilities and maintainability, then verify with context, tests, and metrics before choosing an appropriate refactoring.

**After this lesson**, learners can distinguish shared constants from mutable global state; locate hidden dependencies and shared fixtures; turn implicit context into explicit dependencies/inputs; create fresh data per test; isolate databases, files, clocks, randomness, environment variables, and mocks; verify that tests do not depend on ordering or concurrent execution; and choose appropriately between resetting state, using separate namespaces, or process isolation.

## 1. Why Does Global State Introduce Risk?

Global data is data accessible from many parts of a program without being passed through parameters or explicit dependencies. It can take the form of:
- Mutable module-scoped variables.
- Singletons holding mutable state.
- Static fields or global registries.
- Shared caches.
- Process environment or system clock mutated in tests.
- Shared test databases, temporary directories, or queues.
- Module-level mocks or spies that are not restored.

A global variable can make code shorter because callers do not pass context. Yet it creates **hidden dependencies**: reading a function signature does not tell you which state the function reads or mutates.

For example, a function takes only an invoice, yet its result also depends on the active tenant, tax rates, and a global cache. Readers must inspect variables elsewhere to fully understand its behavior.

### Consequences in Applications

- Concurrent requests can overwrite one another's context.
- Data across tenants or users can bleed together.
- Caches can return stale or mis-scoped entries.
- One test mutating state causes another test to fail.
- Test ordering becomes a hidden precondition.
- Debugging is difficult because state changes outside the call stack.
- A small change can affect many modules invisible in the dependency graph.

Not all global data is bad. Immutable constants, registries with clear lifecycles, or properly scoped caches can be reasonable. The problem is **mutable state without clear ownership, boundaries, and lifecycle rules**.

## 2. Distinguishing Shared Constants from Mutable Global State

| Data Form | Example | Assessment |
| --- | --- | --- |
| Constant primitive | Default currency code, fixed limits | Usually safe if genuinely immutable. |
| Immutable constant object | Read-only country code table | Safe to share if no mutation path exists. |
| Mutable module variable | `currentTenantId`, `currentUser`, `currentLocale` | High risk because multiple callers can write to it. |
| Stateful singleton | Global cart, current transaction, mutable service registry | Needs clear owner and lifecycle; easily causes coupling. |
| Shared cache | Map of results by key | Can work if keys, invalidation, concurrency, and scope are designed carefully. |
| Shared test fixture | One in-memory repository mutated by all tests | Easily causes order dependence and cross-test leakage. |
| Runtime ambient state | `process.env`, system clock, default timezone | Tests must restore or isolate changes. |

TypeScript can mark properties `readonly`, yet compile-time `readonly` does not guarantee deep runtime immutability. A shared object can still be mutated through another alias if its structure is unprotected.

### Pragmatic Rules

- Share immutable values when they have shared meaning.
- Pass per-request changing data via explicit inputs/contexts.
- Scope mutable dependencies to the level actually needed.
- If a singleton is necessary, explicitly document lifecycle, concurrency, and invalidation ownership.
- Do not use global resets to mask a design built on hidden dependencies.

## 3. Failure Example: Tenant Context Stored in a Global Variable

Suppose each tenant has a different tax rate:

~~~ts
type Invoice = Readonly<{
  subtotalVnd: number;
}>;

const taxRatesBps: ReadonlyMap<string, number> = new Map<string, number>([
  ["tenant-a", 1_000],
  ["tenant-b", 2_000],
]);

let activeTenantId = "tenant-a";

function invoiceTotal(invoice: Invoice): number {
  const rateBps = taxRatesBps.get(activeTenantId);

  if (rateBps === undefined) {
    throw new Error("Unknown tenant");
  }

  const tax = Math.round(invoice.subtotalVnd * rateBps / 10_000);
  return invoice.subtotalVnd + tax;
}
~~~

The function `invoiceTotal` does not expose tenant in its inputs. The result for the exact same invoice can change simply because another piece of code changed `activeTenantId`.

### Order-Dependent Tests

~~~ts
import { expect, it } from "vitest";

it("calculates total for tenant A", () => {
  expect(invoiceTotal({ subtotalVnd: 1_000 })).toBe(1_100);
});

it("calculates total for tenant B", () => {
  activeTenantId = "tenant-b";
  expect(invoiceTotal({ subtotalVnd: 1_000 })).toBe(1_200);
});
~~~

If the Tenant B test runs first, `activeTenantId` remains `"tenant-b"` when the Tenant A test runs, causing Tenant A's test to fail. If tests run in parallel, the two tests read and write the variable at interleaved times. Running each test individually always passes, masking the bug.

**Key point:** the test is not wrong because the runner shuffles execution. The test depends on shared state not declared in its own setup.

## 4. Refactoring: Passing Context Explicitly

Instead of reading a global tenant, pass the pricing context into the function:

~~~ts
type TenantPricingContext = Readonly<{
  tenantId: string;
  taxRateBps: number;
}>;

function calculateInvoiceTotal(
  invoice: Invoice,
  pricing: TenantPricingContext
): number {
  const tax = Math.round(
    invoice.subtotalVnd * pricing.taxRateBps / 10_000
  );

  return invoice.subtotalVnd + tax;
}
~~~

Now each test supplies all of its own inputs:

~~~ts
it("calculates total for tenant A without external state", () => {
  const tenantA: TenantPricingContext = {
    tenantId: "tenant-a",
    taxRateBps: 1_000,
  };

  expect(calculateInvoiceTotal(
    { subtotalVnd: 1_000 },
    tenantA
  )).toBe(1_100);
});

it("calculates total for tenant B without external state", () => {
  const tenantB: TenantPricingContext = {
    tenantId: "tenant-b",
    taxRateBps: 2_000,
  };

  expect(calculateInvoiceTotal(
    { subtotalVnd: 1_000 },
    tenantB
  )).toBe(1_200);
});
~~~

Each test builds its own input; no test has to clean up the active tenant for the next test. Pure functions are straightforward to verify and safe to run concurrently as long as inputs are not mutated.

### When Context Grows Larger

If multiple use cases share a request context, create an object with clear ownership and pass it across the application boundary:

~~~ts
type RequestContext = Readonly<{
  requestId: string;
  tenantId: string;
  actorId: string;
  locale: string;
}>;

interface InvoiceUseCase {
  execute(
    command: CreateInvoiceCommand,
    context: RequestContext
  ): Promise<InvoiceResult>;
}
~~~

`CreateInvoiceCommand` and `InvoiceResult` are application contracts defined in their corresponding module. `RequestContext` should be constructed from authenticated request data at the boundary; never accept arbitrary `tenantId` or `actorId` values from a payload as trusted identity.

Do not dump everything in the application into a giant `GlobalContext`. Pass only the data required by the use case; dependencies can be grouped by capability so signatures do not turn into grab bags.

## 5. Turning Global Services into Explicit Lifecycle Dependencies

Pure functions are not always possible. A service needing a repository, clock, and email sender can receive dependencies through its constructor:

~~~ts
type InvoiceRecord = Readonly<{
  id: string;
  issuedAt: Date;
  subtotalVnd: number;
}>;

type IssueInvoiceInput = Readonly<{
  invoiceId: string;
  subtotalVnd: number;
}>;

type InvoiceEmail = Readonly<{
  invoiceId: string;
}>;

interface Clock {
  now(): Date;
}

interface InvoiceRepository {
  save(invoice: InvoiceRecord): Promise<void>;
}

interface MailSender {
  send(message: InvoiceEmail): Promise<void>;
}

type InvoiceServiceDependencies = Readonly<{
  repository: InvoiceRepository;
  mailSender: MailSender;
  clock: Clock;
}>;

class InvoiceService {
  constructor(
    private readonly dependencies: InvoiceServiceDependencies
  ) {}

  async issue(input: IssueInvoiceInput): Promise<void> {
    const record: InvoiceRecord = {
      id: input.invoiceId,
      issuedAt: this.dependencies.clock.now(),
      subtotalVnd: input.subtotalVnd,
    };

    await this.dependencies.repository.save(record);
    await this.dependencies.mailSender.send({
      invoiceId: record.id,
    });
  }
}
~~~

Dependency injection does not require a framework container. You can construct services at the composition root and pass concrete dependencies. Benefits include:
- Inspecting the constructor immediately reveals what the service needs.
- Tests can provide fake repositories, fake clocks, and fake senders.
- Dependency lifecycles are controlled at the composition root.
- No need to import global singletons from every module.

## 6. Creating Fresh Fixtures for Each Test

Each test should own the mutable state it modifies. Instead of sharing one repository across an entire test file, write a factory:

~~~ts
type TestContext = {
  invoices: Map<string, InvoiceRecord>;
  sentEmails: InvoiceEmail[];
  now: Date;
};

function createTestContext(): TestContext {
  return {
    invoices: new Map(),
    sentEmails: [],
    now: new Date("2026-01-15T10:00:00.000Z"),
  };
}
~~~

Fake dependencies are constructed from that private context:

~~~ts
function createInvoiceServiceForTest(context: TestContext): InvoiceService {
  return new InvoiceService({
    repository: {
      async save(invoice) {
        context.invoices.set(invoice.id, invoice);
      },
    },
    mailSender: {
      async send(message) {
        context.sentEmails.push(message);
      },
    },
    clock: {
      now() {
        return new Date(context.now);
      },
    },
  });
}
~~~

Each test creates a fresh context:

~~~ts
it("saves invoice and sends exact notification", async () => {
  const context = createTestContext();
  const service = createInvoiceServiceForTest(context);

  await service.issue({
    invoiceId: "INV-001",
    subtotalVnd: 100_000,
  });

  expect(context.invoices.has("INV-001")).toBe(true);
  expect(context.sentEmails).toEqual([
    { invoiceId: "INV-001" },
  ]);
});
~~~

This factory makes it explicit which data belongs to the test. No global reset is needed before each test because nothing is shared across runs.

## 7. What Does Test Isolation Mean?

A test is isolated when its outcome does not depend on:
- Which test ran before or after it.
- Whether another test mutated a variable or mock.
- How many times the suite has already run.
- The machine's wall-clock time.
- Uncontrolled random seeds.
- Residual data in databases, files, queues, or caches.
- Other tests running concurrently in the same process.
- Environment state modified by another test.

Isolation does not mean every test must run in its own OS process or cannot share immutable fixtures. The goal is for each test to have **deterministic preconditions, data, side effects, and cleanup**.

### Two Properties to Verify

- **Order independence:** results do not change when test order changes.
- **Repeatability:** running a test repeatedly with the same input and environment yields consistent results.

For concurrent tests, also require:
- **Concurrency safety:** tests do not contend over mutable resources or namespaces.
- **Isolation of effects:** one test's data and side effects never appear in another test.

## 8. Using `beforeEach`/`afterEach` Properly

Setup/teardown helps when a test framework provides shared lifecycle hooks, provided each test receives fresh state or modified state is restored.

~~~ts
import { afterEach, beforeEach, vi } from "vitest";

let context: TestContext;
let service: InvoiceService;

beforeEach(() => {
  context = createTestContext();
  service = createInvoiceServiceForTest(context);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});
~~~

This example creates a fresh fixture before each test and restores timers/mocks afterward. If a test uses fake timers or alters system time, always restore real timers and never share a fake clock across `test.concurrent`.

### Avoid Overly Broad Hidden Setup

A file-level `beforeEach` can construct state that individual tests do not need. A `describe`-level `beforeEach` can obscure important dependencies. When a test should stand clearly on its own, build small fixtures right inside the test or call descriptively named helpers.

Do not use `afterEach` to silently wipe global application state if the real fix is eliminating the hidden dependency. Resetting is a temporary safeguard for legacy code, not a default architecture.

## 9. Isolating Clock, Timezone, and Randomness

Code calling `Date.now()`, `new Date()`, or `Math.random()` directly produces time-dependent tests.

### Passing a Clock

~~~ts
interface Clock {
  now(): Date;
}

function isInvoiceOverdue(
  dueAt: Date,
  clock: Clock
): boolean {
  return clock.now().getTime() > dueAt.getTime();
}
~~~

Tests use a fixed clock:

~~~ts
const fixedClock: Clock = {
  now: () => new Date("2026-01-15T10:00:00.000Z"),
};

expect(isInvoiceOverdue(
  new Date("2026-01-15T09:00:00.000Z"),
  fixedClock
)).toBe(true);
~~~

When testing legacy code, the framework's fake timers can control system time. Always restore real timers and never share a fake clock across `test.concurrent`.

### Randomness

For logic requiring randomness:
- Inject a random source or seedable generator.
- Log the seed when a property test fails.
- Do not rely on global randomness in tests expecting deterministic values.
- Test statistical distributions separately when behavior is genuinely probabilistic.

A test checking random IDs only needs to assert format/uniqueness per contract, rather than expecting a fixed value unless a deterministic generator is injected.

### Timezone

- Use explicit timezone-aware timestamps in fixtures.
- Do not assume CI machines share the developer's local timezone.
- Test DST transitions if the system supports timezones with daylight saving time.
- Decouple business calendar logic from the process's default timezone.

## 10. Isolating Environment Variables and Module Caches

Environment variables are process-wide mutable state. Tests mutating `process.env` can affect other tests running concurrently.

~~~ts
const originalRegion = process.env.APP_REGION;

afterEach(() => {
  if (originalRegion === undefined) {
    delete process.env.APP_REGION;
  } else {
    process.env.APP_REGION = originalRegion;
  }
});
~~~

This illustrates restoring one variable in a simple setup. If multiple tests mutate `APP_REGION`, individual save/restore can still race. Prefer reading environment variables at the composition root and passing config into services:

~~~ts
type AppConfig = Readonly<{
  region: string;
}>;

function createInvoiceService(config: AppConfig): InvoiceService {
  return buildInvoiceService(config);
}
~~~

`buildInvoiceService` represents a wiring function at the composition root; it is defined in the application bootstrap and receives explicit config rather than reading a hidden service singleton.

Module caches can also hold singletons across tests. If a framework supports resetting the module registry, reserve it for testing module initialization; do not use module resets as a routine substitute for dependency injection. Re-importing modules can create two distinct singleton instances and make tests harder to reason about.

## 11. Isolating Databases and Persistent Data

Test databases are a common source of shared state. If multiple tests write to the same table or same IDs, they can overwrite or read each other's rows.

| Strategy | How It Works | Caveat |
| --- | --- | --- |
| Transaction rollback | Each test runs inside a transaction and rolls back at the end. | Only works if the tested code uses the same transaction/connection. |
| Separate schema/database | Each worker or suite gets its own schema/database. | Requires provisioning and cleanup; higher overhead. |
| Namespace / test tenant | Tag records with a test run ID or tenant ID. | Every query and cleanup must strictly filter by that namespace. |
| Unique test IDs | Each test generates unique IDs. | Does not replace cleanup if data accumulates. |
| Truncate / reset fixture | Wipe tables or re-seed before tests. | Only safe when tests do not run concurrently on the same DB/schema. |

### Limitations of Transaction Rollback

If the application opens its own connection, a transaction started by the test harness may not wrap that operation. The test can commit real rows even though the outer transaction rolls back. Verify transaction propagation across your test infrastructure.

### Data Namespacing

Example:
- `testRunId = ci-build-4821`.
- `tenantId = testRunId + "-tenant-a"`.
- `invoiceId = testRunId + "-invoice-001"`.

Every query in the test must use that exact namespace. Cleanup removes only records belonging to the test run, never broad wildcard deletes that could touch another run's data.

## 12. Isolating Files, Queues, Caches, and External Services

### File System

- Create a dedicated temporary directory per test.
- Do not write to a single fixed file path.
- Clean up directories in `finally`/`afterEach`.
- Avoid using repository directories for temporary test outputs whenever possible.

### Queues and Event Buses

- Use separate queues/topics per test run or suite.
- Check message correlation IDs to verify which test owns a message.
- Clean up subscriptions and consumers.
- Never let one test publish an event that another test accidentally consumes.

### Caches

- Create per-test cache instances or prefix keys by test.
- Test invalidation and expiration using a controlled clock.
- Never rely on a globally warmed cache from a prior test as a hidden precondition.

### External Services

- Unit/integration tests typically use fakes or contract-compliant sandboxes.
- Never hit production providers from tests.
- Use dedicated idempotency keys and valid test data.
- Clean up resources created in sandboxes when supported.
- Explicitly mark tests requiring real network access so the entire suite does not become internet-dependent.

## 13. Mocks and Spies Are Shared State Too

Mocks retain call histories, stubbed implementations, or fake timers. Without resetting, subsequent tests can observe calls from earlier tests.

Distinguish:
- `clearAllMocks`: clears call history while keeping mock implementations.
- `resetAllMocks`: clears call history and resets implementations to framework defaults.
- `restoreAllMocks`: restores original implementations of spies/mocked methods where supported.

Exact names and semantics vary by test framework; check documentation for your project's version. Do not invoke all three blindly without knowing which mock implementations a test needs preserved.

### Create Fresh Mocks per Test

~~~ts
function createMailSenderFake() {
  const sent: InvoiceEmail[] = [];

  return {
    sent,
    sender: {
      async send(message: InvoiceEmail) {
        sent.push(message);
      },
    } satisfies MailSender,
  };
}
~~~

Each test calling `createMailSenderFake` receives a fresh `sent` array. There is no need to share one global spy across every test in a file.

## 14. Parallel Tests and Race Conditions

A test can pass sequentially yet fail in parallel if two tests:
- Mutate the same global variable.
- Use the same database row or file path.
- Bind the same network port.
- Share a fake clock.
- Mutate `process.env` simultaneously.
- Read/write the same queue or cache key.
- Run cleanup while another test is still using the resource.

### Race Condition Example with a Global Variable

~~~ts
let activeTenant = "tenant-a";

async function createInvoiceForActiveTenant(
  invoiceId: string
): Promise<string> {
  await Promise.resolve();
  return activeTenant + ":" + invoiceId;
}
~~~

Two requests can interleave:
1. Request A sets tenant A.
2. Request B sets tenant B.
3. Request A resumes and creates an invoice under tenant B.

An illustration of interleaving via `Promise`:

~~~ts
async function handleRequest(
  tenantId: string,
  invoiceId: string
): Promise<string> {
  activeTenant = tenantId;
  return createInvoiceForActiveTenant(invoiceId);
}

const results = await Promise.all([
  handleRequest("tenant-a", "INV-A"),
  handleRequest("tenant-b", "INV-B"),
]);
~~~

Because both calls yield at `await` inside `createInvoiceForActiveTenant`, both can read `"tenant-b"` when resuming. This is a race on shared mutable state, not merely a test ordering issue.

This is not just a testing problem; it is a correctness bug in concurrent applications.

Fix by passing the tenant on each call:

~~~ts
async function createInvoice(
  tenantId: string,
  invoiceId: string
): Promise<string> {
  await Promise.resolve();
  return tenantId + ":" + invoiceId;
}
~~~

Each request carries its own context so they never overwrite one another.

### Async Context Can Be a Controlled Exception

Some platforms provide `AsyncLocalStorage` or request-scoped contexts to propagate correlation IDs without threading parameters through every function. This remains ambient state scoped to an async execution flow. Use it only when the framework and runtime guarantee propagation, and never as a replacement for explicit contracts in domain logic. Tests must verify that two concurrent async flows never cross-read context.

## 15. Verifying Test Independence in Multiple Ways

Do not run the suite just once in its default order. Use multiple techniques to uncover shared state:

1. Run each test individually to see which tests fail on their own.
2. Run the full suite in default order.
3. Run tests in randomized order if supported by the runner.
4. Repeat the suite multiple times to catch accumulating state.
5. Run tests marked concurrent.
6. Run tests in a clean CI environment.
7. Run across multiple parallel workers if the suite is designed for it.
8. Compare results when running a single test file versus the full suite.

Example with Vitest (exact flags depend on version):

~~~bash
# Run the entire suite.
npx vitest run

# Shuffle order and repeat tests to catch state dependencies.
npx vitest run --sequence.shuffle --repeat-each=5

# Run a single file to investigate a failure.
npx vitest run path/to/invoice.test.ts
~~~

If your runner version lacks these exact flags, use equivalent mechanisms. Never add non-existent flags to CI scripts based solely on illustrative examples.

### Reading Failures Properly

If a test fails only when run as part of a suite:
- Identify which earlier test mutated state.
- Check setup/teardown and module-level variables.
- Check caches, mocks, timers, environment variables, and test databases.
- Check whether cleanup finishes before the next test starts.
- Check for race conditions under parallel execution.

Never merely add retries to a flaky test. Retries hide shared state and make bugs harder to reproduce.

## 16. An Isolated Test Suite Using a Fixture Factory

This condensed example gives every test its own repository, sender, and clock:

~~~ts
import { describe, expect, it } from "vitest";

describe("InvoiceService", () => {
  it("saves and sends invoice A", async () => {
    const context = createTestContext();
    const service = createInvoiceServiceForTest(context);

    await service.issue({
      invoiceId: "INV-A",
      subtotalVnd: 100_000,
    });

    expect(context.invoices.has("INV-A")).toBe(true);
    expect(context.sentEmails).toEqual([
      { invoiceId: "INV-A" },
    ]);
  });

  it("saves and sends invoice B without seeing test A's state", async () => {
    const context = createTestContext();
    const service = createInvoiceServiceForTest(context);

    expect(context.invoices.size).toBe(0);
    expect(context.sentEmails).toHaveLength(0);

    await service.issue({
      invoiceId: "INV-B",
      subtotalVnd: 200_000,
    });

    expect([...context.invoices.keys()]).toEqual(["INV-B"]);
    expect(context.sentEmails).toEqual([
      { invoiceId: "INV-B" },
    ]);
  });
});
~~~

The second test verifies its fixture starts empty. It neither knows nor cares whether Test A has run. If the framework executes both tests concurrently, their contexts remain independent because no mutable objects are shared.

## 17. When Is Resetting Global State Still Needed?

Legacy code can be hard to change immediately. During transition, resetting can act as a temporary safeguard if:
- The global state exposes a clear reset API.
- Tests do not run concurrently against that shared state.
- Setup restores the exact original value even when a test fails.
- A ticket or refactoring step exists to eliminate the hidden dependency when it poses real risk.

Example:

~~~ts
const originalTenant = getActiveTenant();

afterEach(() => {
  setActiveTenant(originalTenant);
});
~~~

This still races if tests mutate the active tenant concurrently, and relies on teardown running properly. Whenever possible, instantiate separate services or pass the tenant as an input.

### Do Not Reset Everything Blindly

- Do not wipe a shared database.
- Do not flush another process's cache.
- Do not restore environment variables from a stale snapshot while another test is modifying them.
- Do not restore fake timers while another concurrent test still relies on them.
- Do not reset singletons to which the application still holds stale object references.

Resetting is safe only when ownership scope and execution timing are well defined.

## 18. Step-by-Step Process to Reduce Global State

1. **Locate state sources:** module variables, static fields, singletons, global caches, environment variables, and shared fixtures.
2. **Identify ownership:** who creates, mutates, and reads it, and where does its lifecycle start and end?
3. **Find hidden dependencies:** which functions read state absent from their signatures?
4. **Determine the right scope:** process, application, tenant, request, job, or test?
5. **Classify immutable vs. mutable:** which data genuinely needs to change?
6. **Move context into inputs:** required tenant, actor, locale, clock, or configuration.
7. **Inject side-effecting dependencies:** repositories, senders, caches, clocks, random sources.
8. **Create fixture factories:** give each test fresh state or its own namespace.
9. **Isolate persistent resources:** DBs, files, queues, caches, and sandboxes.
10. **Guarantee cleanup:** use `finally`/`afterEach` and clean only within the owned namespace.
11. **Run tests in shuffled order and repeat:** uncover hidden state dependencies.
12. **Test concurrency:** enable concurrent execution only once resources are isolated.
13. **Measure stability:** track flaky rate, debug time, suite runtime, and cross-test failures.
14. **Remove temporary resets:** once dependencies have been moved out of global state.

You do not need to refactor the entire repository at once. Start with one high-risk piece of global state, such as `currentTenant` or `currentUser`, and migrate along the call graph incrementally.

## 19. Common Mistakes

**Adding `beforeEach` just to reset globals.** Tests may turn green while production still suffers race conditions. Decide whether global state should exist at all.

**Sharing one fixture object across an entire file.** One test mutating the object makes other tests order-dependent. Create fresh fixtures via a factory.

**Using random IDs without cleanup.** Test data still accumulates and can cause slowness or collisions. Namespacing and cleanup belong together.

**Running tests sequentially to hide races.** That can only be a temporary workaround; it does not prove code or tests are concurrency-safe.

**Using process isolation for every test.** Separate processes consume heavy resources and still fail to isolate shared external databases or queues if namespaces collide.

**Substituting in-memory DBs for production DBs without checking semantics.** Tests can miss differences in transactions, constraints, or locking.

**Over-mocking dependencies.** Tests end up verifying mock wiring rather than real contracts. Use unit tests for pure logic and integration tests for boundaries.

**Creating one massive `GlobalContext`.** Hidden dependencies merely move from global variables into an oversized object threaded everywhere. Split contexts by use case/capability and pass only what is needed.

**Forgetting to restore clocks, environment, and spies.** A test altering process-wide state can break other tests even when business fixtures are separate.

**Retrying flaky tests until green.** Retries mask leaked state or races; find the root cause.

## 20. Exercise: Investigating Order-Dependent Tests

A notification module has the following code:

~~~ts
const sentMessages: string[] = [];
let currentLocale = "vi";

function sendWelcomeMessage(userId: string): string {
  const message = currentLocale === "vi"
    ? "Chào mừng " + userId
    : "Welcome " + userId;

  sentMessages.push(message);
  return message;
}
~~~

Current tests:

~~~ts
it("sends Vietnamese greeting", () => {
  currentLocale = "vi";
  expect(sendWelcomeMessage("USER-A")).toBe("Chào mừng USER-A");
});

it("sends English greeting", () => {
  currentLocale = "en";
  expect(sendWelcomeMessage("USER-B")).toBe("Welcome USER-B");
});

it("has sent two messages", () => {
  expect(sentMessages).toHaveLength(2);
});
~~~

### Questions

1. Which test depends on execution order?
2. If tests run twice in a row, does the message-count assertion still pass?
3. If the two locale tests run concurrently, what can happen?
4. Why is `sentMessages` shared mutable state?
5. Should `locale` be passed as a parameter or injected as a dependency?
6. Should the message list belong to the service, a test context, or a fake sender?
7. If this were a production message-sending service, who owns retries and delivery status?

### Refactoring Hint

~~~ts
type Locale = "vi" | "en";

function buildWelcomeMessage(
  userId: string,
  locale: Locale
): string {
  return locale === "vi"
    ? "Chào mừng " + userId
    : "Welcome " + userId;
}

function createMessageRecorder() {
  const sent: string[] = [];

  return {
    sent,
    async send(message: string) {
      sent.push(message);
    },
  };
}
~~~

Test each case with a fresh recorder:

~~~ts
it("creates Vietnamese message without sharing state", async () => {
  const recorder = createMessageRecorder();
  const message = buildWelcomeMessage("USER-A", "vi");

  await recorder.send(message);

  expect(recorder.sent).toEqual(["Chào mừng USER-A"]);
});

it("creates English message with its own recorder", async () => {
  const recorder = createMessageRecorder();
  const message = buildWelcomeMessage("USER-B", "en");

  await recorder.send(message);

  expect(recorder.sent).toEqual(["Welcome USER-B"]);
});
~~~

In a real application, a sender adapter performs network I/O and the service obtains `locale` from the authenticated request/user preference. The recorder is solely a test fake.

## 21. Checklist: Are Tests Truly Independent?

1. **Do tests declare all required inputs/contexts?** Do they read current user/tenant/locale from globals?
2. **Are mutable fixtures created fresh per test?** Are Maps, arrays, repositories, or caches shared?
3. **Can each test run in isolation?** A test failing in the suite yet passing alone is an investigation signal.
4. **Does test order affect outcomes?** Have you tried shuffling or reversing execution order?
5. **Does repeated execution accumulate state?** Are there duplicate messages, rows, or cache entries?
6. **Do concurrent tests share resources?** Same files, ports, DB rows, queues, or environment variables?
7. **Are clocks and randomness controlled?** Any implicit default timezones or unseeded randomness?
8. **Are mocks, spies, and timers restored?** Do implementations or call histories leak unexpectedly?
9. **Are databases properly namespaced or transaction-scoped?** If using rollback, does tested code share the exact connection?
10. **Are files, queues, and caches cleaned up in the right scope?** Could cleanup delete another test's resource?
11. **Does global state have clear ownership and lifecycle?** Can it be replaced with dependency injection or immutable config?
12. **Can request context leak across async flows?** Is there a race when two tenants/requests run concurrently?
13. **Do tests verify behavior rather than implementation details?** Are mocks merely asserting an internal call graph?
14. **Is process isolation actually needed?** Are external resources still properly namespaced?
15. **Do tests guard against cross-tenant/cross-request regressions?** Could one scope's data appear in another scope?
16. **Does cleanup run even when assertions or operations fail?** Are `finally`/`afterEach` used properly?
17. **Was stability measured after refactoring?** Did flaky rate, order-dependent failures, and debug time decrease?
18. **Were temporary reset workarounds removed?** Were hidden dependencies genuinely eliminated?

**Conclusion:** Mutable global state hides dependencies, causing requests and tests to interfere with one another. Keep genuinely immutable constants, move tenant/request context and side-effecting dependencies to explicit boundaries, create fresh fixtures or isolated namespaces per test, and clean up under clear ownership. Verify by running tests alone, shuffled, repeated, and in parallel, while isolating databases, files, queues, caches, clocks, randomness, and environment state. **A reliable test sets up its own preconditions and produces the exact same result regardless of which test ran before it.**
