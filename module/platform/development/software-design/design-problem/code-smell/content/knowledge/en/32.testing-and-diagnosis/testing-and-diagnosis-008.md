# Creating Dependency Control Points to Test Time, I/O, and Data Sources

A function may look right when read by eye yet be very hard to test if it directly calls `Date.now()`, opens database connections, reads files, and sends HTTP requests inside the same method. Tests must then wait on real time, depend on the environment, touch external services, or boot a huge system just to verify one small rule. The result is usually slow, flaky tests where failures are hard to pinpoint.

The solution is creating a **dependency control point** (dependency seam): an explicit boundary where code receives time, I/O, or data from the outside. In production, that point connects to the system clock, real database, or real provider. In tests, we substitute a fake clock, in-memory repository, or deterministic test adapter. Business logic can thus be verified quickly and repeatably.

This lesson belongs to the **Testing and Diagnosis** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verify them with context, tests, and metrics, and then select appropriate refactorings. This lesson focuses on designing control points for **time, I/O, and data sources** so tests verify behavior without getting locked to external infrastructure.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain dependency seams/control points and why a code path needs a dependency-control boundary.
- Identify hidden dependencies on clocks, randomness, filesystems, networks, databases, environment variables, and global state.
- Pass time via a `Clock` or parameters instead of calling `Date.now()` directly inside business logic.
- Distinguish a wall clock from a monotonic timer.
- Place I/O behind ports/interfaces and provide production adapters alongside fake/test implementations.
- Use repository/query ports to control data sources and create deterministic fixtures.
- Choose among pure functions, function parameters, constructor injection, fakes, stubs, mocks, contract tests, and integration tests.
- Test timeouts, retries, dates/times, provider errors, side-effect ordering, and concurrency without relying on environmental luck.
- Refactor legacy code step by step by wrapping external dependencies and migrating callers.
- Evaluate testability via stability, runtime, failure isolation, and assertion quality rather than coverage alone.

## 2. What Is a Dependency Seam?

A **seam** is a point in software structure where behavior or dependencies can be substituted without rewriting the logic under test. In this lesson, seams typically sit at boundaries with things code does not directly control:

- System time.
- Random number/ID generators.
- Databases, caches, or message brokers.
- HTTP clients and third-party services.
- Filesystems, object storage, or process environments.
- Email/SMS/push notification systems.
- External data sources such as APIs, queues, or streams.

For example, instead of one function reading the clock and writing the database itself:

~~~typescript
async function expireOrders(): Promise<void> {
  const now = Date.now();
  const orders = await database.query(
    "SELECT * FROM orders WHERE expires_at <= ?",
    [now]
  );

  for (const order of orders) {
    await database.execute(
      "UPDATE orders SET status = 'EXPIRED' WHERE id = ?",
      [order.id]
    );
  }
}
~~~

we can separate:

- The rule determining whether an order is due into a pure function.
- The time source into a `Clock`.
- Querying/updating data into an `OrderRepository`.
- Outbound notifications into an `ExpiryNotifier`.

Seams allow tests to substitute individual dependencies without altering business rules.

### 2.1. A Seam Does Not Mean a New Interface

A seam can be created in several ways:

| Way to create a seam | Example | When appropriate |
| --- | --- | --- |
| Function parameter | `isExpired(order, now)` | A simple dependency needed for one calculation |
| Constructor injection | Accepting `Clock`, `Repository` in constructor | Collaborator is long-lived for the object |
| Function injection | Accepting `readFile`, `sendRequest` callbacks | One specific operation needs substitution |
| Port/interface | `OrderRepository`, `PaymentGateway` | Need a stable contract between logic and adapters |
| Module boundary | Importing a public API instead of internal modules | Controlling dependencies across packages |
| Adapter/wrapper | `SystemClock`, `FetchPaymentGateway` | Isolating external APIs or SDKs |

Do not create an interface for every function. If you only need to pass a timestamp into a calculation, a clearly named numeric parameter can be a better seam than a complex `Clock` abstraction.

### 2.2. What Does a Good Seam Clarify?

- Which dependencies are being used?
- Who owns the contract?
- How can tests substitute the dependency?
- How do real adapters handle errors and lifecycles?
- Which details must callers know?
- Can implementations swap without changing business logic?

A seam should not be a contractless pass-through layer. It must establish a **meaningful, verifiable boundary**.

## 3. Identifying Hidden Dependencies

Calls like the following typically create environment dependencies:

~~~typescript
Date.now()
new Date()
Math.random()
crypto.randomUUID()
fetch(url)
fs.readFile(path)
process.env.API_KEY
globalDatabase.query(...)
setTimeout(callback, delay)
~~~

They are not wrong by themselves. The issue arises when they sit inside business logic that tests must verify, with no way to control outcomes or observe impacts.

### 3.1. Diagnostic Table

| Hidden dependency | Test difficulty symptom | Potential seam |
| --- | --- | --- |
| `Date.now()` | Tests depend on execution time | `Clock` or `now` parameter |
| `new Date()` | Results vary by timezone/locale | `Clock` + timezone policy |
| `Math.random()` | Tests hard to reproduce | `RandomSource` or seed |
| UUID generator | Hard to assert IDs and traces | `IdGenerator` |
| `fetch()` | Tests call network or mock globals | HTTP port/adapter |
| SQL/global ORM | Tests require full database | Repository port |
| `fs.readFile()` | Tests depend on local files | File reader port/fixture |
| `process.env` | Tests depend on host config | Injected config object |
| `setTimeout()` | Tests wait in real time, may be flaky | Scheduler/timer abstraction |
| Global singleton | Tests leak state between cases | Instance scope and dependency injection |

### 3.2. Hidden Dependencies Make Root Causes Hard to Pinpoint

Suppose a test fails at 23:59 yet passes at 00:01 because code compares the current date. The bug may sit in timezone logic rather than test data. If a test must call a real provider, network failures can be mistaken for domain bugs.

Control points **fix input conditions and isolate failure sources**.

## 4. End-to-End Scenario: Auto-Expiring Orders

Suppose a system must mark orders expired when `expiresAt` arrives. Illustrative rules:

- Only `PENDING` orders can expire.
- An order expires when `expiresAt <= now`.
- Future orders must not expire yet.
- Notifications are sent only when the status transition succeeds.
- A worker may run repeatedly.

These are illustrative rules; real systems must confirm exact expiry points, timezones, grace periods, payment states, and handling of concurrent order actions.

### 4.1. Hard-to-Test Initial Code

~~~typescript
async function expirePendingOrders(): Promise<number> {
  const now = Date.now();

  const rows = await globalDb.query(
    "SELECT id, expires_at FROM orders WHERE status = 'PENDING'"
  );

  let expired = 0;

  for (const row of rows) {
    if (row.expires_at <= now) {
      await globalDb.execute(
        "UPDATE orders SET status = 'EXPIRED' WHERE id = ?",
        [row.id]
      );

      await fetch("https://notify.example.test/order-expired", {
        method: "POST",
        body: JSON.stringify({ orderId: row.id })
      });

      expired += 1;
    }
  }

  return expired;
}
~~~

This method does many things:

1. Reads the system clock.
2. Queries the database.
3. Decides the expiry condition itself.
4. Writes status updates.
5. Calls HTTP notification.
6. Counts results.

Testing a simple `expiresAt <= now` rule requires mocking the database, global state, and `fetch`. Without controlling those dependencies, tests risk touching real environments.

### 4.2. Potential Smells Appearing Here

- **Long Method:** one method reads data, checks conditions, updates DB, and makes HTTP calls.
- **Large Class/Divergent Change:** if this logic sits inside a manager also handling billing, reporting, and notifications.
- **Feature Envy:** the method may dig deeply into row/entity data without owning order invariants.
- **Shotgun Surgery:** the expiry condition is copied across cron jobs, admin APIs, and workers.
- **Duplicate Code:** multiple places repeat time comparisons and status updates.
- **Hidden Dependency:** global DB, clock, and `fetch` make tests hard to control.

These are signals to investigate, not automatic verdicts. A short function can still have hidden dependencies; a long workflow can be valid if contracts and tests are clearly separated.

## 5. Separating Pure Rules from System Time

If a computation only needs the current point in time, pass that point in as an argument:

~~~typescript
type ExpirableOrder = Readonly<{
  id: string;
  status: "PENDING" | "EXPIRED" | "COMPLETED";
  expiresAtEpochMs: number;
}>;

function isExpired(
  order: ExpirableOrder,
  nowEpochMs: number
): boolean {
  return (
    order.status === "PENDING" &&
    order.expiresAtEpochMs <= nowEpochMs
  );
}
~~~

This is a **pure function**: identical inputs always yield identical outputs, without reading the clock or mutating external data.

Tests do not wait on the clock:

~~~typescript
describe("isExpired", () => {
  const now = 1_800_000_000_000;

  it("expires an order at the exact boundary", () => {
    expect(isExpired({
      id: "order-1",
      status: "PENDING",
      expiresAtEpochMs: now
    }, now)).toBe(true);
  });

  it("does not expire an order in the future", () => {
    expect(isExpired({
      id: "order-2",
      status: "PENDING",
      expiresAtEpochMs: now + 1
    }, now)).toBe(false);
  });

  it("does not expire an already completed order", () => {
    expect(isExpired({
      id: "order-3",
      status: "COMPLETED",
      expiresAtEpochMs: now - 1
    }, now)).toBe(false);
  });
});
~~~

Testing at `expiresAt === now` is especially useful because it clarifies `<=` vs `<`. Avoid creating timestamps with `Date.now()` in tests when verifying this logic.

### 5.1. When to Pass Parameters vs. Inject a Clock

If only one function needs the current timestamp, `nowEpochMs` is enough. It shows the dependency right in the signature and avoids unnecessary abstraction.

If multiple methods in a use case share the same time source, or tests need to advance time step by step, a `Clock` object can fit better.

## 6. Clock Abstraction: Controlling the Wall Clock

A simple contract:

~~~typescript
interface Clock {
  nowEpochMs(): number;
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
~~~

Business logic accepts `Clock`:

~~~typescript
class OrderExpiryPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(order: ExpirableOrder): boolean {
    return isExpired(order, this.clock.nowEpochMs());
  }
}
~~~

Tests use a fixed clock:

~~~typescript
class FixedClock implements Clock {
  constructor(private readonly instant: number) {}

  nowEpochMs(): number {
    return this.instant;
  }
}
~~~

~~~typescript
it("uses the injected clock", () => {
  const now = 1_800_000_000_000;
  const policy = new OrderExpiryPolicy(new FixedClock(now));

  expect(policy.isExpired({
    id: "order-4",
    status: "PENDING",
    expiresAtEpochMs: now - 1
  })).toBe(true);
});
~~~

### 6.1. Fixed Clock vs. Advancing Clock

`FixedClock` always returns the same timestamp. It fits logic needing only one instant. When tests must simulate elapsed time, use an adjustable clock:

~~~typescript
class AdjustableClock implements Clock {
  constructor(private current: number) {}

  nowEpochMs(): number {
    return this.current;
  }

  advanceBy(milliseconds: number): void {
    if (milliseconds < 0) {
      throw new Error("Cannot move clock backwards");
    }
    this.current += milliseconds;
  }
}
~~~

Tests can advance time explicitly:

~~~typescript
it("becomes expired after the clock advances", () => {
  const clock = new AdjustableClock(1_800_000_000_000);
  const policy = new OrderExpiryPolicy(clock);

  const order: ExpirableOrder = {
    id: "order-5",
    status: "PENDING",
    expiresAtEpochMs: clock.nowEpochMs() + 60_000
  };

  expect(policy.isExpired(order)).toBe(false);

  clock.advanceBy(60_000);

  expect(policy.isExpired(order)).toBe(true);
});
~~~

There is no need for `sleep(60_000)` or waiting a real minute in tests. Clock-controlled tests run instantaneously.

### 6.2. Avoid Mutable Global Clocks

Some test frameworks allow fake timers or overriding system time. These are useful tools, yet changing a global clock during parallel tests can affect other tests. Prefer instance-scoped dependencies when possible; when using global fake timers, always restore them in `afterEach` and avoid sharing state across tests.

## 7. Wall Clock vs. Monotonic Clock

The two kinds of time serve different purposes:

- **Wall clock:** represents calendar time, such as a UTC timestamp. Used for recording `createdAt`, `expiresAt`, `paidAt`, or comparing against business deadlines.
- **Monotonic clock:** only moves forward as measured duration increases, unaffected by system clock synchronization jumps backward or forward. Used for measuring durations, timeouts, and latency.

Never use a wall clock to measure elapsed runtime if the system clock can be adjusted. If the clock steps backward, subtracting two timestamps can become negative or wrong.

~~~typescript
interface MonotonicTimer {
  elapsedMillisecondsSince(startedAt: number): number;
  start(): number;
}
~~~

A production implementation can use `performance.now()` in runtimes supporting it:

~~~typescript
class SystemMonotonicTimer implements MonotonicTimer {
  start(): number {
    return performance.now();
  }

  elapsedMillisecondsSince(startedAt: number): number {
    return performance.now() - startedAt;
  }
}
~~~

### 7.1. Do Not Store Monotonic Timestamps as Calendar Dates

`performance.now()` is typically relative to a process origin, not a UTC calendar instant. Never store it as `createdAt` or send it to another service as a business timestamp.

### 7.2. Testing Timeouts and Durations

You can inject `MonotonicTimer` or a fake scheduler to verify timeout logic without real waiting. For tests integrating framework timers, fake timers can help control callbacks; still verify microtask/promise scheduling and always restore timers after tests.

## 8. Timezones, Calendars, and Daylight Saving

Epoch timestamps can be compared directly, yet business rules sometimes depend on local calendar days:

- Payment due at end of day in the customer's timezone.
- Working schedules around local holidays.
- Reports grouped by accounting day.
- Delivery windows in the warehouse's timezone.

Avoid scattering `new Date()` calls that rely on runtime default timezones. Move timezone/policy to the boundary or store unambiguous data:

~~~typescript
type LocalDeadline = Readonly<{
  localDate: string;
  localTime: string;
  timeZone: string;
}>;
~~~

Specify how nonexistent or repeated times during daylight saving transitions are handled. For example, 02:30 may not exist on a spring-forward day, or occur twice on a fall-back day. Choose an explicit policy: reject, shift forward, or pick a concrete offset.

### 8.1. Testing Timezone Boundaries

Tests should include fixtures for:

- Immediately before and after deadlines.
- Local midnight.
- Month-end / year-end.
- Leap days.
- DST transitions where applicable.
- Different timezones for the same instant.

Do not assume the CI runner uses the developer's timezone. Pin timezone in tests or pass timezone explicitly.

### 8.2. A Clock Does Not Solve Business Calendars by Itself

A clock only supplies points in time. It does not know working days, holidays, cut-offs, or customer timezones. Those rules belong to a separate calendar/business policy.

## 9. Creating Control Points for I/O with Ports and Adapters

A use case should not need to know concrete HTTP clients or SQL drivers. Define contracts by needed capability:

~~~typescript
interface OrderRepository {
  findPendingExpired(
    nowEpochMs: number
  ): Promise<readonly ExpirableOrder[]>;

  markExpiredIfPending(
    orderId: string,
    nowEpochMs: number
  ): Promise<boolean>;
}

interface ExpiryNotifier {
  notifyExpired(orderId: string): Promise<void>;
}
~~~

Orchestrating use case:

~~~typescript
class ExpireOrdersUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly clock: Clock,
    private readonly notifier: ExpiryNotifier
  ) {}

  async execute(): Promise<number> {
    const now = this.clock.nowEpochMs();
    const dueOrders = await this.orders.findPendingExpired(now);
    let changed = 0;

    for (const order of dueOrders) {
      const didExpire =
        await this.orders.markExpiredIfPending(order.id, now);

      if (!didExpire) continue;

      changed += 1;
      await this.notifier.notifyExpired(order.id);
    }

    return changed;
  }
}
~~~

The use case receives the time source, repository, and notifier via its constructor. It does not need to know whether the database uses SQL or NoSQL, or whether the notifier uses HTTP or a message broker.

### 9.1. Why Does the Repository Receive the Timestamp?

`findPendingExpired(now)` makes clear that the query uses the exact instant captured at the start of the use case. If the repository called `Date.now()` itself, a long batch might observe different timestamps and tests could not control boundaries cleanly.

In production, `markExpiredIfPending` must be atomic: only transition status while the record is still `PENDING` and `expires_at <= nowEpochMs`. Pass the same `now` captured at the start of the use case into the write statement so query and update share a consistent point in time.

### 9.2. Keep SQL Out of Contracts

Contracts should say "find due pending orders", not accept arbitrary SQL strings. If a use case passes SQL or table names, the abstraction remains coupled to persistence implementation.

### 9.3. Control Point Diagram

~~~mermaid
flowchart LR
    U[ExpireOrdersUseCase] --> C[Clock port]
    U --> R[OrderRepository port]
    U --> N[ExpiryNotifier port]
    C --> SC[SystemClock / FixedClock]
    R --> DB[SQL adapter / In-memory fake]
    N --> HTTP[HTTP adapter / Recording fake]
~~~

The use case depends on contracts; the composition root chooses implementations. Unit tests can assemble fakes in the same process, while integration tests swap in test databases or test endpoints.

## 10. Production Adapters and Fake Repositories

Real adapter implementing the port:

~~~typescript
class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: SqlClient) {}

  async findPendingExpired(
    nowEpochMs: number
  ): Promise<readonly ExpirableOrder[]> {
    const rows = await this.db.query(
      "SELECT id, status, expires_at FROM orders " +
      "WHERE status = ? AND expires_at <= ?",
      ["PENDING", nowEpochMs]
    );

    return rows.map(row => ({
      id: row.id,
      status: row.status,
      expiresAtEpochMs: row.expires_at
    }));
  }

  async markExpiredIfPending(
    orderId: string,
    nowEpochMs: number
  ): Promise<boolean> {
    const result = await this.db.execute(
      "UPDATE orders SET status = ? " +
      "WHERE id = ? AND status = ? AND expires_at <= ?",
      ["EXPIRED", orderId, "PENDING", nowEpochMs]
    );

    return result.affectedRows === 1;
  }
}
~~~

This is a simplified SQL example. Schema mapping, transactions, row counts, and timestamp types depend on the actual database driver.

Fake repository for unit tests:

~~~typescript
class InMemoryOrderRepository implements OrderRepository {
  private readonly rows = new Map<string, ExpirableOrder>();

  constructor(initial: readonly ExpirableOrder[]) {
    for (const order of initial) {
      this.rows.set(order.id, { ...order });
    }
  }

  async findPendingExpired(
    nowEpochMs: number
  ): Promise<readonly ExpirableOrder[]> {
    return [...this.rows.values()]
      .filter(order =>
        order.status === "PENDING" &&
        order.expiresAtEpochMs <= nowEpochMs
      )
      .map(order => ({ ...order }));
  }

  async markExpiredIfPending(
    orderId: string,
    nowEpochMs: number
  ): Promise<boolean> {
    const order = this.rows.get(orderId);
    if (
      !order ||
      order.status !== "PENDING" ||
      order.expiresAtEpochMs > nowEpochMs
    ) return false;

    this.rows.set(orderId, {
      ...order,
      status: "EXPIRED"
    });

    return true;
  }

  get(orderId: string): ExpirableOrder | undefined {
    const order = this.rows.get(orderId);
    return order ? { ...order } : undefined;
  }
}
~~~

This fake simulates the contract at a basic level. It does not prove SQL transactions, isolation, or atomicity under concurrent load; those require integration tests with a real database or dedicated tests.

## 11. Unit Testing the Use Case with Fake Dependencies

Fake notifier recording calls:

~~~typescript
class RecordingExpiryNotifier implements ExpiryNotifier {
  readonly notifiedOrderIds: string[] = [];

  async notifyExpired(orderId: string): Promise<void> {
    this.notifiedOrderIds.push(orderId);
  }
}
~~~

Test controlling both time and data:

~~~typescript
describe("ExpireOrdersUseCase", () => {
  it("expires due orders and notifies only successful transitions", async () => {
    const now = 1_800_000_000_000;

    const repository = new InMemoryOrderRepository([
      {
        id: "due",
        status: "PENDING",
        expiresAtEpochMs: now
      },
      {
        id: "future",
        status: "PENDING",
        expiresAtEpochMs: now + 1
      },
      {
        id: "done",
        status: "COMPLETED",
        expiresAtEpochMs: now - 1
      }
    ]);

    const notifier = new RecordingExpiryNotifier();

    const useCase = new ExpireOrdersUseCase(
      repository,
      new FixedClock(now),
      notifier
    );

    const changed = await useCase.execute();

    expect(changed).toBe(1);
    expect(repository.get("due")?.status).toBe("EXPIRED");
    expect(repository.get("future")?.status).toBe("PENDING");
    expect(repository.get("done")?.status).toBe("COMPLETED");
    expect(notifier.notifiedOrderIds).toEqual(["due"]);
  });
});
~~~

The test runs fast without needing a database, system clock, or network. It verifies use case coordination against fake contracts.

### 11.1. Testing Concurrency Conflict Cases

You can simulate a repository returning a due order where `markExpiredIfPending` returns `false` because another worker already processed it:

~~~typescript
const repository: OrderRepository = {
  findPendingExpired: async () => [{
    id: "race",
    status: "PENDING",
    expiresAtEpochMs: 100
  }],
  markExpiredIfPending: async () => false
};
~~~

Expectation: the use case sends no notification and returns 0 changed orders. This test checks the use case's reaction to a conflict outcome; database integration tests are still needed to verify real atomic updates.

## 12. Choosing Fake, Stub, Mock, or Spy?

These terms are sometimes used interchangeably. Distinguish them by role:

| Test double | Role | Example |
| --- | --- | --- |
| **Dummy** | Passed in yet never used | `UnusedLogger` |
| **Stub** | Returns predefined data | Repository returning a fixed order list |
| **Fake** | Simple implementation with real behavior | In-memory repository |
| **Mock** | Checks expected interactions/calls | Mock notifier must receive exact ID |
| **Spy** | Observes calls on a real object/function | Spy on a logger or adapter wrapper |

There is no need to mock every dependency. A fake repository can be easier to read than mocking individual SQL queries. Mocks are useful when interaction is a key contract, such as sending notifications only after a state transition succeeds.

### 12.1. Avoid Tests Overly Coupled to Implementation

Tests like "method A calls B once and B calls C twice" can fail during internal refactorings even when behavior is unchanged. Prefer checking outputs, state, and side effects meaningful to consumers.

### 12.2. When Should Interactions Be Verified?

- A payment command must carry a stable idempotency key.
- Notifications must be sent only after the transition succeeds.
- An adapter must forward the right currency or tenant.
- A rejected command must not call the provider.

Do not verify every getter or internal helper call if they are not part of the contract.

### 12.3. When Fakes Beat Mocks

Fakes work better when multiple operations share the same data source, when stateful queries/filters/updates are needed, or when testing a workflow with meaningful data. Fakes are usually easier to read than long lists of mock setups.

### 12.4. Do Not Mock Internal Classes

Mocking private helpers or internal methods locks tests to implementation structure. Prefer seams at meaningful boundaries; if something cannot be tested without mocking internals, the class/method may lack clear responsibilities.

## 13. I/O Needs Dedicated Seams per Side-Effect Type

Not all I/O behaves the same:

| I/O | Suggested contract | What tests must protect |
| --- | --- | --- |
| HTTP provider | `PaymentGateway` | Request mapping, timeouts, status/errors, idempotency |
| Database | `OrderRepository` | Query semantics, transactions, concurrency |
| File/object storage | `DocumentStore` | Path/key, bytes, permissions, not found |
| Email | `ExpiryNotifier` | Recipient, template, retries/deduplication |
| Message broker | `EventPublisher` | Schema, ordering assumptions, delivery behavior |
| Cache | `OrderCache` | Expiry, invalidation, stale data |
| Clock | `Clock` | Boundary times, timezone assumptions |
| Random/ID | `IdGenerator` | Format/uniqueness contract, deterministic tests |

Do not invent one `ExternalService` interface with a `call(anything)` method for everything. Contracts should explicitly express the capabilities and failure semantics of each boundary.

### 13.1. HTTP Adapter

The use case calls `PaymentGateway.capture()` rather than `fetch()` directly. The adapter handles URLs, headers, authentication, serialization, timeouts, and translating provider errors into meaningful outcomes.

### 13.2. File Adapter

The use case calls `DocumentStore.saveInvoice(orderId, bytes)`. The adapter handles paths, buckets, permissions, retries, and checksums. Unit tests need not write real files; integration tests verify the adapter against an appropriate filesystem/storage.

### 13.3. Cache Adapter

Fake caches can help test fallbacks, yet cache invalidation and consistency usually require integration tests. Do not assume a fake `Map` shares Redis TTL or eviction semantics.

## 14. Data Sources: Repositories, Query Services, and Fixtures

Data sources are critical dependencies because they determine whether a test verifies logic or the database.

A query port:

~~~typescript
type CustomerRisk = Readonly<{
  customerId: string;
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
}>;

interface CustomerRiskSource {
  getRisk(customerId: string): Promise<CustomerRisk | null>;
}
~~~

The use case only needs meaningful data, without knowing whether it comes from SQL, HTTP, or a file.

### 14.1. Meaningful Fixtures

Good fixtures are named by condition:

~~~typescript
const lowRiskCustomer: CustomerRisk = {
  customerId: "customer-low",
  riskLevel: "LOW"
};

const highRiskCustomer: CustomerRisk = {
  customerId: "customer-high",
  riskLevel: "HIGH"
};
~~~

Avoid bloated fixtures containing hundreds of unrelated fields. Test data should highlight the condition under test.

### 14.2. Test Builders

When objects are complex, use builders with valid defaults:

~~~typescript
function makePendingOrder(
  overrides: Partial<ExpirableOrder> = {}
): ExpirableOrder {
  return {
    id: "order-default",
    status: "PENDING",
    expiresAtEpochMs: 1_800_000_000_000,
    ...overrides
  };
}
~~~

Builders must avoid defaults that hide important fields. If a test checks a specific status, make that status/field explicit right in the test case.

### 14.3. Do Not Share Mutable Fixtures Between Tests

If one test mutates a shared fixture, parallel tests may become order-dependent. Create a new object per test or use a factory returning fresh instances; freeze immutable data where appropriate.

## 15. Fake Data Sources Can Diverge from Real Contracts

An in-memory fake may return results in insertion order, whereas a database makes no ordering guarantee without `ORDER BY`. A fake may permit updating twice, whereas a database enforces unique constraints. A fake may simplify transactions compared to reality.

Therefore:

- Unit tests with fakes verify consumer logic.
- Contract tests verify adapters adhere to ports.
- Integration tests verify real database/provider semantics.
- End-to-end tests verify critical cross-boundary workflows.

Do not treat green fake tests as proof that the real database behaves identically.

### 15.1. Contract Test for a Repository

A shared test suite can be written for every repository implementation:

~~~typescript
async function orderRepositoryContract(
  createRepository: () => Promise<OrderRepository>
): Promise<void> {
  const repository = await createRepository();

  // Set up fixtures via test API appropriate for implementation.
  // Assert findPendingExpired returns only PENDING and expiresAt <= now.
  // Assert markExpiredIfPending succeeds only once.
  // Assert missing order returns false.
}
~~~

This is an illustrative skeleton; setup/cleanup depends on the implementation. Run the contract suite against both the fake and the SQL adapter, while keeping separate integration tests for transactions/locking that fakes cannot simulate.

## 16. Controlling Randomness and ID Generators

A code path generating IDs via `crypto.randomUUID()` can be hard to assert deterministically. Extract:

~~~typescript
interface IdGenerator {
  nextId(): string;
}

class UuidGenerator implements IdGenerator {
  nextId(): string {
    return crypto.randomUUID();
  }
}

class SequenceIdGenerator implements IdGenerator {
  private next = 1;

  nextId(): string {
    return "test-id-" + this.next++;
  }
}
~~~

Tests use `SequenceIdGenerator` to verify IDs are attached properly to orders/events. Production uses the UUID generator.

### 16.1. Do Not Verify Uniqueness with a Single Test

A test checking that a generator returns two distinct IDs does not prove collision probability in production. That is a property of the algorithm/library and belongs at another verification layer. Unit tests here primarily protect **the logic using the ID**.

### 16.2. Business Randomness Differs from Security Randomness

A `RandomSource` used for shuffling/experiments does not replace cryptographically secure randomness for security tokens. Never inject a weak PRNG where password reset tokens or security nonces are generated. Contracts must express security requirements.

## 17. Controlling Schedulers, Timeouts, and Retries

A function calling `setTimeout()` directly can force tests to wait:

~~~typescript
async function retryAfterDelay(): Promise<void> {
  await new Promise(resolve => setTimeout(resolve, 5_000));
}
~~~

Extract the scheduler:

~~~typescript
interface Delay {
  wait(milliseconds: number): Promise<void>;
}

class RealDelay implements Delay {
  wait(milliseconds: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, milliseconds));
  }
}
~~~

Tests can fake the delay to complete immediately or use framework fake timers. Still, when verifying real scheduler/runtime behavior, separate integration tests are needed.

### 17.1. Retry Policies Should Be Purely Testable Logic

~~~typescript
function nextDelayMs(
  attempt: number,
  baseDelayMs: number,
  maxDelayMs: number
): number {
  if (attempt < 1) {
    throw new Error("Attempt must be positive");
  }

  return Math.min(
    maxDelayMs,
    baseDelayMs * 2 ** (attempt - 1)
  );
}
~~~

Test attempts, caps, and invalid inputs without waiting on timers. If random jitter is present, inject a random source or assert valid bounds instead of expecting one exact number.

### 17.2. Fake Timers Have Limits

Fake timers help verify callbacks are scheduled and run when the clock advances. They do not simulate network latency, OS scheduling, or database races. Choose tools matching the behavior under verification.

## 18. Testing I/O Errors and Failure Semantics

A port should express possible failure modes. For example, an HTTP provider can time out, return transient errors, validation errors, or unknown outcomes.

~~~typescript
type CaptureResult =
  | Readonly<{ kind: "CAPTURED"; transactionId: string }>
  | Readonly<{ kind: "DECLINED"; reason: string }>
  | Readonly<{ kind: "OUTCOME_UNKNOWN"; reference: string }>;

interface PaymentGateway {
  capture(input: {
    orderId: string;
    amountMinor: number;
    idempotencyKey: string;
  }): Promise<CaptureResult>;
}
~~~

If an adapter only throws generic `Error("failed")`, the application struggles to decide whether to retry or notify the customer. Contracts must distinguish retryable errors, business declines, and unknown outcomes.

### 18.1. Timeouts Do Not Prove a Side Effect Did Not Occur

The request may have been processed by the provider while the response was lost. Never retry with a new key or mark failed immediately. Use an idempotency reference, query/reconciliation, and an `OUTCOME_UNKNOWN` state where appropriate.

### 18.2. Testing Failures per Contract

Unit tests can stub:

- Provider returning `DECLINED`.
- Provider returning `OUTCOME_UNKNOWN`.
- Port throwing a transient error.
- Repository save failing.
- Notifier failing after state has committed.

Verify the use case keeps valid state and returns the right result. Integration tests verify that the adapter maps statuses/errors from the real provider according to contract.

## 19. Avoiding Over-Mocking and Brittle Tests

A test can mock everything and assert only calls:

~~~typescript
expect(repository.findPendingExpired).toHaveBeenCalled();
expect(repository.markExpiredIfPending).toHaveBeenCalledTimes(3);
expect(notifier.notifyExpired).toHaveBeenCalledTimes(3);
~~~

This test does not prove which orders expired, that future orders were not notified, or that completed orders were left untouched. It can stay green even when logic is wrong.

A better test verifies observable results:

- Due orders transition to `EXPIRED`.
- Not-yet-due orders remain `PENDING`.
- `COMPLETED` orders remain unchanged.
- Notifications are sent only for successful transitions.
- Conflicts do not inflate the processed order count.

### 19.1. When Mocks Are Appropriate

Mocks fit when interaction is a requirement needing verification, such as:

- Not calling the payment provider when validation fails.
- Sending the right idempotency key.
- Emitting events only after commit/outbox write succeeds.
- Calling the right endpoint/headers in adapter contract tests.

### 19.2. When Fakes Are Better Than Mocks

Fakes are better when multiple operations target the same data source, stateful queries/filters/updates are needed, or workflows are tested with meaningful data. Fakes are usually easier to read than long lists of mock expectations.

### 19.3. Do Not Mock Internal Classes

Mocking private helpers or internal methods couples tests to implementation structure. Prefer seams at meaningful boundaries; if something cannot be tested without mocking internals, the class/method may lack clear responsibilities.

## 20. Composition Root: Wiring Real Dependencies in One Place

Production needs one place to construct and wire implementations:

~~~typescript
function buildExpireOrdersUseCase(
  db: SqlClient,
  http: HttpClient
): ExpireOrdersUseCase {
  const repository = new SqlOrderRepository(db);
  const clock = new SystemClock();
  const notifier = new HttpExpiryNotifier(http);

  return new ExpireOrdersUseCase(
    repository,
    clock,
    notifier
  );
}
~~~

Tests construct objects with fakes:

~~~typescript
function buildTestExpireOrdersUseCase(
  orders: readonly ExpirableOrder[],
  now: number
): {
  useCase: ExpireOrdersUseCase;
  repository: InMemoryOrderRepository;
  notifier: RecordingExpiryNotifier;
} {
  const repository = new InMemoryOrderRepository(orders);
  const notifier = new RecordingExpiryNotifier();

  return {
    useCase: new ExpireOrdersUseCase(
      repository,
      new FixedClock(now),
      notifier
    ),
    repository,
    notifier
  };
}
~~~

A composition root keeps wiring centralized. Do not let domain code look up dependencies from a global service locator, as that hides dependencies again.

### 20.1. Dependency Injection Is Not an End in Itself

A constructor taking 15 interfaces may be a sign a class is doing too much. Do not add injection merely to make everything mockable; first check whether responsibilities can be separated or calculations turned into pure functions.

### 20.2. Do Not Put Test-Only Branches in Production Code

Avoid code like:

~~~typescript
if (process.env.NODE_ENV === "test") {
  return fakeResult;
}
~~~

It makes production behavior depend on environment variables and can mask bugs. Inject appropriate dependencies from the composition root instead of letting business code check whether it is running under tests.

## 21. Incrementally Refactoring Legacy Code to Create Seams

You cannot always replace an entire architecture at once. Seams can be created safely in sequence.

### Step 1 — Identify the Behavior to Test

Pick a concrete bug or ticket: orders expiring wrongly at a time boundary, retries sending duplicate notifications, or tests depending on a database.

### Step 2 — Write Characterization Tests

Record current inputs, outputs, state changes, exceptions, and side effects. If current behavior is buggy, mark desired behavior separately to avoid confusing refactoring with bugfixing.

### Step 3 — Extract Pure Functions

Move I/O-free calculations into functions with explicit inputs, such as `isExpired(order, now)`.

### Step 4 — Wrap Global Dependencies

Create `SystemClock` wrapping `Date.now()`, a repository wrapping SQL, or a gateway wrapping `fetch()`. Initially a thin wrapper is enough.

### Step 5 — Inject Dependencies into Callers

Pass wrappers via constructor or parameters. Keep a default composition at entry points if needed so old callers do not all have to change at once.

### Step 6 — Replace Global Access Site by Site

Migrate one method/caller at a time. Run relevant tests after each change; never let code both read an injected clock and call `Date.now()` directly.

### Step 7 — Add Fakes and Contract Tests

Fakes verify use case logic; contract tests verify adapters. Integration tests protect transactions, SQL semantics, or provider behavior.

### Step 8 — Remove Old Paths Once No Consumers Remain

Once all callers use the seam, remove the legacy global access if safe. Never leave two clocks or two unsynchronized ways of writing state.

## 22. Diagnosing via Test Quality and Metrics

| Signal | What it may indicate | What to inspect further |
| --- | --- | --- |
| Tests fail intermittently by time | Clock/timezone dependence | Timestamps, DST, test order |
| Tests slow due to network/DB | Unisolated I/O or oversized integration scope | Test layers, adapter boundaries |
| Tests must mock many globals | Hidden dependencies | Composition root, seams |
| Tests require real sleeps | Uncontrolled scheduler/time | Clock, timers, fake schedulers |
| Huge fixtures | Overly wide contracts or aggregates | Data ownership, test builders |
| Mock setup longer than assertions | Implementation-coupled tests | Fakes/pure functions |
| Tests pass alone, fail in suite | Shared mutable state or test order | Global clocks, singletons, DB cleanup |
| High coverage yet bugs slip through | Weak assertions or missing boundary cases | Mutation tests, contract tests |
| Adapter change breaks many unit tests | Consumer coupled to implementation | Port ownership, public contracts |
| Retry tests non-reproducible | Uncontrolled randomness/time/network | Inject random/clock, fake gateway |

### 22.1. Coverage Is Insufficient Proof

Line coverage shows code ran, not that assertions verified the right invariants. A test can run both `if` branches without checking final state. Mutation testing helps assess whether tests catch certain logic errors.

### 22.2. Track Flaky Tests

Record which tests fail intermittently, runtimes, external dependencies, and execution order. A flaky test is not always caused by a missing seam; it may stem from races, shared resources, clocks, eventual consistency, or cleanup.

### 22.3. Measure at the Right Layer

- Unit tests should be fast, deterministic, and avoid real I/O.
- Contract tests verify port/adapter semantics.
- Integration tests verify real databases/providers/brokers in controlled environments.
- End-to-end tests verify critical workflows, kept small in number with good observability.

Do not force every test into a unit test. The goal is picking the right layer for the needed evidence.

## 23. Seams That Can Affect Security

Dependency injection must never become a way to bypass security:

- Fake authorization is for tests only; production must inject real authentication/authorization implementations.
- Never accept API keys/tenant identity from untrusted caller payloads.
- Never let clients supply raw file paths or SQL through overly broad ports.
- Fake repositories must enforce tenant scope in contract tests if that is an invariant.
- Never log secrets or sensitive data inside fakes/spies.
- Never use non-cryptographic random generators for tokens or nonces.

Tests must verify permissions at real boundaries or appropriate integration tests; unit tests with fake authorization prove only that the use case reacts properly to the returned result.

## 24. Practice Exercises

### Exercise A — Function Depending on System Time

A function calculating remaining time calls `Date.now()` three times inside one method.

**Hint:** Capture a single instant or pass `now` into a pure function. If multiple methods need the clock, inject `Clock`. Test exact time boundaries without sleeping.

### Exercise B — Test Must Wait Five Seconds

A retry method uses `setTimeout(5000)` and tests have to wait in real time.

**Hint:** Separate the pure retry policy from the scheduler/delay. Use fake timers or a fake `Delay`; keep integration tests for real runtime scheduling where needed.

### Exercise C — Global Database in Domain Service

A service calls `globalDb.query()` and `globalDb.execute()`.

**Hint:** Identify the data/behavior needed, define a meaningful repository port, inject the SQL adapter at the composition root, and use a fake repository in unit tests.

### Exercise D — Mocking Every Repository Method

Test setup has 20 `jest.fn()` mocks and assertions mostly count calls.

**Hint:** Consider a stateful in-memory fake, then assert domain/use case outcomes. Mock only interactions that are true contracts.

### Exercise E — Test Flaky at Midnight

A test passes during the day yet fails when CI runs near midnight.

**Hint:** Inspect `new Date()`, timezones, and `<` vs `<=` boundaries; pin fixture data, inject clocks, and make timezones explicit.

### Exercise F — Wall Clock Used to Measure Timeouts

Code reads two `Date.now()` timestamps to compute request latency.

**Hint:** Use a monotonic timer for durations; use wall clocks for business timestamps. Test timers using a fake monotonic source.

### Exercise G — Fake Repository Differs from SQL

The fake returns rows in insertion order; the production query has no `ORDER BY`.

**Hint:** The contract does not guarantee order. Either add ordering to the repository contract and SQL, or avoid assuming order in tests. Do not let fakes give guarantees production lacks.

### Exercise H — HTTP Timeout

A provider times out yet may have already processed the payment.

**Hint:** Ports must model unknown outcomes/references. Use idempotency and reconciliation; test that timeouts do not automatically transition to failed.

### Exercise I — Test Suite Leaks State

Test A modifies a fake global clock; Test B fails only when run after A.

**Hint:** Eliminate shared mutable globals, use instance-scoped dependencies, or restore fake timers in teardown. Test parallel execution.

### Exercise J — Direct File I/O

An invoice service calls the filesystem to write files to a developer machine directory.

**Hint:** Introduce a `DocumentStore` port or pass a writer function. Unit tests use a fake; adapter tests verify real filesystem behavior in a temp directory.

### Exercise K — Random IDs Hard to Assert

Order creation calls `crypto.randomUUID()` directly.

**Hint:** Inject an `IdGenerator` when IDs must be controlled. Test ID mapping logic; never use a weak PRNG for security tokens.

### Exercise L — Interfaces for Every Function

An `addTax(a, b)` function is wrapped in three interfaces just for mocking.

**Hint:** Pure functions are already deterministic and need no I/O seam. Test them directly; add abstractions only when genuine multiple implementations/contracts exist.

### Exercise M — Overly Simple Fake Cache

A fake `Map` does not simulate TTL and eviction like Redis.

**Hint:** Unit test consumer logic with a fake honoring the contract; test Redis semantics in separate contract/integration tests. Never use a fake to claim infrastructure behavior.

### Exercise N — Notification Before Commit

A use case sends an email and then the database save fails.

**Hint:** Define the side-effect contract and desired order. Consider transaction/outbox, idempotency, and retries; test failures between steps.

## 25. Checklist for Designing Dependency Control Points

- [ ] Have I identified hidden dependencies: clocks, randomness, globals, databases, HTTP, filesystems, environment, and timers?
- [ ] Has pure logic been separated from I/O where beneficial?
- [ ] Are business timestamps passed explicitly or obtained from a `Clock`?
- [ ] Have I distinguished wall clocks from monotonic timers?
- [ ] Are timezone/calendar policies explicit when business rules depend on local dates?
- [ ] Is I/O placed behind capability-focused ports/adapters?
- [ ] Do repository contracts describe semantics without leaking SQL?
- [ ] Are fakes/stubs/mocks chosen according to the test's goal?
- [ ] Do fakes avoid guaranteeing behavior that production contracts lack?
- [ ] Are fixtures small, named by condition, and free of shared mutable state?
- [ ] Do unit tests avoid hitting real networks/databases unintentionally?
- [ ] Do contract/integration tests verify adapters and infrastructure semantics?
- [ ] Are timeouts, retries, unknown outcomes, and idempotency appropriately tested?
- [ ] Do tests avoid sleeps or real execution time when unnecessary?
- [ ] Are global fake timers restored after tests?
- [ ] Does a composition root wire production and test implementations separately?
- [ ] Are there no `if (test)` branches altering production behavior?
- [ ] Have we avoided rampant mocking of private implementation details?
- [ ] Are security/tenant scopes preserved across boundaries?
- [ ] Is coverage interpreted alongside assertion quality, flaky rates, and mutation evidence?
- [ ] After refactoring, do clock/adapter changes require fewer edits to business logic?

## 26. Conclusion

**Dependency control points turn time, I/O, and data sources into controllable inputs or contracts.** A pure function accepting a timestamp, a `Clock` instance, a repository port, a fake data source, or an HTTP adapter enables fast, deterministic tests. Pick the smallest appropriate seam: do not wrap a pure calculation in interfaces, yet never let domain logic call global databases or external providers directly.

Verify at the right layer: unit tests with fake data/clocks for logic; contract tests for ports and adapters; integration tests for real SQL, networks, and schedulers; end-to-end tests for critical workflows. When tests are slow, flaky, or forced to mock excessive details, use them as signals to uncover hidden dependencies and unclear boundaries. The goal is **controlling input conditions, observing side effects, and proving behavior without depending on environmental luck**.
