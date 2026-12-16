# Verifying Object Lifecycles and Resource Allocation Timing

A design can be functionally correct in business outcomes yet still introduce risk if **objects are created too early, outlive the data they hold, or fail to release resources on time**. A database connection opened at application startup may sit idle even when unused; a singleton holding request-specific data can leak state across users; a cache without an expiration policy can grow memory continuously.

When refactoring, it is essential to clarify **who creates an object, who owns it, what scope it lives in, when resources are allocated, and who is responsible for releasing them**. These questions expose hidden issues behind Temporary Field, Large Class, Long Method, Global State, or unclear resource-management abstractions.

In the **Risks and Trade-offs** chapter of the Code Smell course, this lesson guides you through verifying object lifecycles and resource allocation timing using usage context, tests, traces, and metrics. The goal is to choose creation timing appropriate to actual demand, manage ownership transparently, and balance initialization cost against latency, memory, concurrency, and operational complexity.

After this lesson, you can:

- Distinguish an object's lifecycle from the lifecycle of the resources it holds.
- Identify ownership, lifetime scope, and dispose/close responsibilities.
- Analyze trade-offs between eager allocation and lazy allocation.
- Detect lifetime mismatches among singleton, request-scoped, and transient dependencies.
- Design bounded, observable caches, pools, and lazy initialization.
- Verify success, error, timeout, cancellation, and concurrency paths.
- Use allocation counts, heap, GC, latency, and active-resource metrics to verify decisions.
- Refactor incrementally while preserving behavior and avoiding resource leaks.

## 1. Object Lifecycle vs. Resource Lifecycle

**Object lifecycle** describes the stages of an object: creation, initialization, usage, state transitions, disuse, and eventual reclamation or release. In garbage-collected languages, an object's memory may be reclaimed automatically once unreachable; however, that does not automatically close files, sockets, transactions, or database connections.

**Resource lifecycle** describes the lifecycle of an external or finite resource: open, use, commit/rollback if needed, and then close or return to a pool. Examples:

- File handles must be closed.
- Database connections must be returned to the pool.
- Transactions must be committed or rolled back.
- Locks/semaphores must be released.
- Timers/subscriptions/event listeners must be cancelled.
- Temporary files must be deleted when no longer needed.
- Streams/sockets must be terminated according to protocol.

An object can still exist after its resource has been closed; conversely, an object can become unreferenced while the external resource remains open due to missing cleanup.

### 1.1. Three Points in Time to Distinguish

1. **Allocation time:** when memory/object or resource is created/allocated.
2. **Use time:** when the object/resource is actually used.
3. **Release time:** when the resource is closed, returned to a pool, or no longer owned.

For example, a `ReportExporter` created at application startup only runs nightly. If its constructor opens a connection immediately, allocation time precedes use time by many hours. Without a shutdown hook or dispose call, release time may never happen.

### 1.2. Lifetime Does Not Always Equal Variable Scope

A local variable may exist only within a function, yet hold an open connection from a pool. A singleton object may hold a reference to a request-scoped object. A closure may retain large data long after a screen closes. Therefore, examine **actual reachability paths and ownership**, not merely `const`, `let`, `private`, or file placement.

## 2. Ownership: Who Creates and Who Releases?

A practical rule is that **each resource has one clear owner at any point in time**. The owner is responsible for ensuring the resource is released along every exit path.

Ownership can be transferred intentionally. For instance, a factory creates a stream and returns it to the caller; after transfer, the caller becomes the owner and must close the stream. If both factory and caller assume the other will close it, the resource leaks. If both close it on a non-idempotent API, a double-close error may occur.

### 2.1. Ownership Table

| Question | Example Clear Answer |
| --- | --- |
| Who creates? | `ReportJob` calls `connectionFactory.open()` |
| Who owns? | `ReportJob` owns the connection for that run |
| Who borrows? | `ReportRepository` borrows the connection and does not retain it after the job |
| When does it end? | After querying and writing the report complete |
| Who closes? | `ReportJob` closes it in `finally` |
| On error? | Roll back if transaction is still open, then close |
| On cancellation? | Abort query, wait for operation to stop, then close |

### 2.2. Borrowing a Resource Differs from Owning It

A repository receiving a connection via its constructor may only be **borrowing** the connection. When the repository finishes, it does not necessarily have the right to close the connection because the caller or transaction manager may still need it.

Express this through API naming, documentation, or types:

```ts
interface QueryConnection {
  query(sql: string): Promise<unknown>;
}

interface OwnedConnection extends QueryConnection {
  close(): Promise<void>;
}

class ReportRepository {
  constructor(private readonly connection: QueryConnection) {}

  // Repository uses the connection but does not close it.
}
```

`ReportRepository` receives an interface exposing only query capability; the owner keeps the reference that can close. This reduces accidental resource closing. Because TypeScript lacks a borrow checker like some languages, ownership conventions and tests are still required.

## 3. Eager Allocation vs. Lazy Allocation

**Eager allocation** creates objects/resources early, typically at component or application initialization. **Lazy allocation** creates them only on actual demand, typically on first use.

| Aspect | Eager | Lazy |
| --- | --- | --- |
| Startup cost | May be higher | Often lower if dependency is unused |
| First-use latency | Often lower because pre-initialized | May be higher due to initialization on first request |
| Unused resources | May be wasted | Can avoid allocation |
| Failure timing | Errors typically surface at startup | Errors may surface mid-request |
| Concurrency | Easy to prepare sequentially during init | Needs protection against duplicate initialization |
| Debugging | Surfacing errors earlier | Requires tracking first-use lifecycle |

Neither choice is universally better. Measure against workload, startup objectives, latency budgets, resource quotas, and probability that the dependency is used.

### 3.1. When Is Eager Suitable?

- Dependency is required for the application to be ready to serve.
- Initialization failure should fail startup early to avoid accepting unserviceable requests.
- Initialization cost is small, stable, and fits the resource budget.
- Resource lifetime matches the process and is closed on shutdown.

### 3.2. When Is Lazy Suitable?

- Feature is rarely used.
- Initialization is expensive and avoidable.
- A plugin or provider is only needed in certain workflows.
- First-use latency is acceptable or controllable.

Lazy does not mean "unmanaged". Specify whether initialization runs once, whether init failures can be retried, and when the object is released.

## 4. Example: Exporter Initialization Opening a Connection Too Early

Suppose the application has a scheduled exporter whose constructor opens a database connection immediately:

```ts
interface DbConnection {
  query(sql: string): Promise<unknown[]>;
  close(): Promise<void>;
}

interface DbConnectionFactory {
  open(): Promise<DbConnection>;
}

class NightlyReportExporter {
  private connection: DbConnection;

  private constructor(connection: DbConnection) {
    this.connection = connection;
  }

  static async create(
    factory: DbConnectionFactory
  ): Promise<NightlyReportExporter> {
    const connection = await factory.open();
    return new NightlyReportExporter(connection);
  }

  async run(): Promise<void> {
    await this.connection.query("SELECT ...");
  }

  async close(): Promise<void> {
    await this.connection.close();
  }
}
```

If the exporter is created at startup and runs nightly, the connection may sit idle for hours. If the job never runs because the scheduler is disabled, the connection still occupies a slot. If the application fails to call `close()` on shutdown, the resource may remain held until process termination.

### 4.1. Per-Run Allocation Approach

```ts
class NightlyReportJob {
  constructor(private readonly factory: DbConnectionFactory) {}

  async run(): Promise<void> {
    const connection = await this.factory.open();
    try {
      await connection.query("SELECT ...");
      // Generate report and write output within job scope.
    } finally {
      await connection.close();
    }
  }
}
```

Here the connection lives only for the duration of the job run. However, if `run()` executes multiple queries needing the same transaction, transaction management must live within that same scope. If `close()` can throw, define how cleanup errors are handled so they do not mask the primary error.

### 4.2. Lazy Option That Still Shares a Connection

You could defer creating the exporter until its first run, yet if the connection is kept open indefinitely afterward, the lifetime problem persists. **Lazy solves allocation timing, not release timing.**

## 5. Lifetime Scope: Transient, Request-Scoped, and Singleton

In systems with dependency injection, scope describes how long an instance is retained:

| Scope | Typical Lifecycle | Suitable Examples |
| --- | --- | --- |
| Transient | Created anew on every resolve | Lightweight stateless mappers/formatters |
| Request-scoped | One instance per request/job | Request context, per-request unit of work |
| Singleton | One instance per process/container | Immutable config, connection pool, metrics registry |

These are general concepts; exact names and semantics depend on the DI container.

### 5.1. Captive Dependency: Singleton Holding Request State

A singleton `OrderCoordinator` holds a `RequestContext` containing a user ID. Because context should vary per request, the singleton may retain the first request's context or share mutable state across requests.

```ts
interface RequestContext {
  userId: string;
}

// Anti-pattern: singleton holds a context from one specific request.
class OrderCoordinator {
  constructor(private readonly context: RequestContext) {}

  async placeOrder(): Promise<void> {
    await saveAuditRecord({ actorId: this.context.userId });
  }
}
```

A better approach is passing request context into the method or injecting a properly scoped provider:

```ts
class OrderCoordinator {
  async placeOrder(context: RequestContext): Promise<void> {
    await saveAuditRecord({ actorId: context.userId });
  }
}
```

The singleton then holds only stateless logic; per-request data flows with each call. In async/concurrent environments, avoid storing the current user in a mutable global variable.

### 5.2. Scope Mismatches Are Signals to Investigate

- Singleton holding a request-scoped object: risk of state leaks and race conditions.
- Request-scoped object holding a connection long after the response finishes: resource leak.
- Transient creating a heavy client on every call: increased allocation and connection churn.
- Singleton holding a mutable collection across all requests: memory growth and cross-request data leaks.

Do not pick a scope solely because it is the framework default. Determine what state the object holds, who owns that state, and what lifetime that state requires.

## 6. Releasing Resources by Scope

Resources can be allocated within a short scope and released when the scope ends. This pattern is often called **resource acquisition is initialization (RAII)** in some languages, or **try/finally / structured resource management** in others.

In TypeScript/JavaScript, a helper can close a connection regardless of whether the callback succeeds or fails:

```ts
async function withConnection<T>(
  factory: DbConnectionFactory,
  work: (connection: DbConnection) => Promise<T>
): Promise<T> {
  const connection = await factory.open();
  try {
    return await work(connection);
  } finally {
    await connection.close();
  }
}

const rows = await withConnection(factory, async (connection) => {
  return connection.query("SELECT ...");
});
```

`withConnection` owns the connection and closes it after the callback. The callback only borrows the connection. This reduces the chance of callers forgetting cleanup on a return or throw branch.

### 6.1. Transactions Have Their Own Lifecycle

A connection and a transaction are not the same resource. A connection may live in a pool; a transaction typically lives only for a unit of work. Define clearly:

1. Begin the transaction after the connection is borrowed.
2. Commit when all required operations succeed.
3. Roll back if an operation fails and the transaction is still active.
4. Return the connection to the pool once the transaction ends.

```ts
interface DbTransaction {
  query(sql: string): Promise<unknown>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
}

interface TransactionalConnection extends DbConnection {
  begin(): Promise<DbTransaction>;
}

async function withTransaction<T>(
  connection: TransactionalConnection,
  work: (tx: DbTransaction) => Promise<T>
): Promise<T> {
  const tx = await connection.begin();
  try {
    const result = await work(tx);
    await tx.commit();
    return result;
  } catch (error) {
    await tx.rollback();
    throw error;
  }
}
```

This is a simplified example. Real implementations must roll back only while the transaction is active, avoid rolling back after commit, and decide how to preserve the original error if rollback also fails. You can log both errors or combine them with `AggregateError`; never let cleanup errors silently swallow business failures.

### 6.2. Cleanup Must Cover Every Exit Path

Check all paths:

- Early returns after opening a resource.
- Exceptions mid-step.
- Timeouts or cancellations.
- Failure during a cleanup step.
- Retries re-running after an initial failure.
- Shutdown while a job is running.

A properly scoped `finally` is usually more reliable than scattered `close()` calls across branches. Still, cleanup must match resource semantics; some resources require flushing, committing, rolling back, or unsubscribing in a specific order.

## 7. Connection Pools and Object Pools

A **connection pool** maintains a set of connections for multiple requests to borrow and return. Physical connections typically have a lifetime close to the process/pool; each borrow has the short lifetime of an operation or transaction.

Distinguish:

- **Pool owner:** creates the pool at startup and closes it on shutdown.
- **Pool borrower:** borrows a connection, uses it within scope, returns it to the pool.
- **Connection:** a resource managed by the pool; borrowers must never close the entire pool.

### 7.1. Example of Proper Ownership

```ts
interface ConnectionLease {
  connection: DbConnection;
  release(): Promise<void>;
}

interface DbPool {
  acquire(): Promise<ConnectionLease>;
  end(): Promise<void>;
}

async function withPooledConnection<T>(
  pool: DbPool,
  work: (connection: DbConnection) => Promise<T>
): Promise<T> {
  const lease = await pool.acquire();
  try {
    return await work(lease.connection);
  } finally {
    await lease.release();
  }
}

// Application lifecycle:
// create pool once -> serve jobs/requests -> pool.end() on shutdown.
```

`release()` returns the lease to the pool; it does not necessarily close the underlying socket. If a borrower calls `pool.end()` after each request, other requests can lose connections. If a borrower forgets to release, the pool drains even though physical connection count does not rise.

### 7.2. When Is an Object Pool Not Worth It?

Object pooling helps when objects are expensive to construct/destroy, concurrency must be capped, and reuse is safe. For small, stateless, cheap objects, pooling can add locks, reset logic, stale state, and complexity without benefit.

Never pool an object holding request state without a thorough reset procedure. A reused object can carry old data into the next execution.

### 7.3. Measure Pools by Queueing and Saturation

Monitor:

- Active connections and idle connections.
- Wait time to acquire a lease.
- Timeouts or acquisition failures.
- Pool saturation and number of waiting borrowers.
- Lease duration and overly long-lived leases.
- Frequency of connection invalidation/recreation.

A larger pool size does not automatically fix issues. It may simply shift load onto the database and over-increase concurrency.

## 8. Lazy Initialization with Concurrency Control

A common bug with lazy initialization is multiple concurrent requests seeing an uninitialized dependency and each opening a resource. This can result in duplicate clients, duplicate connections, or concurrent migrations.

### 8.1. Cache the Promise to Initialize Only Once

```ts
class LazyClientProvider {
  private clientPromise: Promise<DbConnection> | undefined;

  constructor(private readonly factory: DbConnectionFactory) {}

  get(): Promise<DbConnection> {
    if (!this.clientPromise) {
      this.clientPromise = this.factory.open().catch((error) => {
        // Allow subsequent calls to retry if initialization fails.
        this.clientPromise = undefined;
        throw error;
      });
    }
    return this.clientPromise;
  }
}
```

Storing the Promise ensures concurrent callers await the same initialization attempt. On failure, this example clears the Promise so future calls can retry. This is an illustrative policy: for permanent misconfigurations, continuous retries can cause load and log noise; backoff or an explicit failed state may be needed.

### 8.2. Lazy Singletons Still Need Shutdown

If a client is created once and lives until process exit, the provider needs a shutdown API to close it. Otherwise, lazy init merely delays a leak.

### 8.3. Do Not Make Everything Lazy

Lazy initialization shifts failures to a different point in time. If a dependency is mandatory to serve traffic, eager initialization and failing startup may be easier to operate. Choose according to readiness contracts and failure policies.

## 9. Caches and the Lifecycle of Retained Data

A cache is a long-lived object holding data on behalf of another source. Therefore, a cache requires a lifecycle policy:

- **Capacity:** maximum entries or bytes?
- **Expiry:** when do entries expire?
- **Invalidation:** how is the cache updated/cleared when the source changes?
- **Ownership:** which module defines keys and semantics?
- **Isolation:** is data partitioned by tenant/user/security context?
- **Shutdown:** does the cache need flushing or persistence?

### 9.1. Unbounded Caches Can Become Memory Leaks

A global Map storing every user ID and profile can grow without bound. The garbage collector cannot reclaim entries while the Map holds references. Apply TTLs, bounded sizes, eviction policies, or avoid caching that data.

### 9.2. Cache Keys Must Include Necessary Context

If results depend on tenant, locale, permissions, or policy version, keys must encode those dimensions. Omitting a key dimension can serve another tenant's data or an outdated policy.

### 9.3. Cache Invalidation and Stale Data

Short TTLs reduce staleness windows but increase origin load; long TTLs reduce load but risk stale reads. For critical data, use versioning, event-based invalidation, or read from the authoritative source rather than picking an arbitrary TTL.

### 9.4. Caches Do Not Replace Ownership

One module may cache another module's read model, but should not mutate the cache as if it owned domain state. Define the source of truth, consistency window, and behavior when invalidations are missed.

## 10. Linking Lifecycles to Code Smells

Several smells often conceal ownership/lifetime issues:

| Smell/Signal | Lifecycle Symptom | Verifiable Risk |
| --- | --- | --- |
| Temporary Field | Field assigned only during one workflow, yet object outlives workflow | Stale state or null in unrelated methods |
| Large Class | One class manages business logic and opens/closes resources | Unclear ownership, scattered cleanup |
| Long Method | One method opens a resource with multiple return/throw branches | A branch forgets to release |
| Global State | Singleton retains request/user-specific state | Cross-request data leaks, race conditions |
| Lazy Initialization | First-call initialization without synchronization | Multiple instances or latency bursts |
| Message Chains | Caller traverses multiple objects to get a resource/connection | Unclear who is allowed to close |
| Dead Code | Resource or subscription without consumers still created | Wastes quota and hard to notice |

Smells are starting points. Trace allocations, references, ownership, and release paths to confirm actual consequences.

### 10.1. Temporary Field and Workflow-Scoped State

A singleton class has a `currentReport` field set in `start()` and used in `write()`. If two jobs run concurrently, one job may overwrite the other's report. If a field is meaningful only for a single run, moving state into a job/request-scoped object or passing it via parameters is usually clearer.

### 10.2. Large Class Doubling as Resource Manager

If `OrderService` calculates pricing, opens transactions, holds connections, manages retries, and sends notifications, it has multiple reasons to change. You can separate policy from orchestration and delegate resource lifecycle to a unit-of-work/adapter. Avoid adding forwarding classes merely to split files; ensure real ownership and boundaries.

## 11. Measuring Allocation Cost and Lifetimes with Metrics

A decision to switch from eager to lazy or introduce a pool should be verified with data. Reading code alone does not reveal whether an object is actually used, how long connections are held, or whether GC causes noticeable pauses.

### 11.1. Allocation and Memory Metrics

- Allocation rate: objects/bytes created per unit time.
- Heap used/committed: heap memory actively in use vs. allocated to the runtime.
- Retained size: memory still reachable through an object/reference tree.
- Garbage collection frequency and pause time.
- Memory growth over time or per request.
- Number of co-existing instances of the same type.

If heap grows steadily, identify which objects remain referenced and who holds those references. Do not conclude every heap increase is a leak; runtimes may retain allocated memory for reuse. Examine post-GC trends, heap snapshots, and equivalent workloads.

### 11.2. Resource Metrics

| Resource | Metrics to Observe |
| --- | --- |
| Database pool | Active/idle, wait time, acquisition timeout, lease duration |
| File/stream | Open handles, close errors, abandoned streams |
| Socket/client | Active sockets, reconnects, pending requests, timeouts |
| Lock/semaphore | Wait duration, contention, hold duration |
| Subscription/timer | Active listeners/timers after workflow finishes |
| Cache | Entry count, bytes, hit/miss, evictions, stale-read rate |

### 11.3. Latency Metrics

Measure separately:

- Startup time and readiness time.
- First-call latency (cold path).
- Subsequent-call latency (warm path).
- p50, p95, and p99, not just averages.
- Time spent waiting for resources, initializing clients, and executing business work.

Lazy initialization may improve startup time while degrading first-request p99. If the first request carries critical traffic, overall experience may worsen even if the startup dashboard looks better.

### 11.4. Controlled Before/After Comparison

To compare fairly:

1. Use the same workload and data shape.
2. Keep runtime, config, pool size, and concurrency equivalent.
3. Measure both cold start and warm steady state.
4. Run multiple iterations to understand variance.
5. Record both resource usage and latency.
6. Check error rates and timeouts, not only throughput.

Do not simultaneously change allocation strategy, pool size, and query behavior and then attribute the result to a single change.

## 12. Testing Lifecycles and Allocation Timing

Tests should verify not only outcomes, but also that **resources are created when needed and released by the rightful owner**.

### 12.1. Testing No Allocation Before Use

When choosing lazy allocation, a test can verify the factory is not invoked upon provider construction:

```ts
import { describe, expect, it, vi } from "vitest";

it("opens a connection only when get is called", async () => {
  const connection: DbConnection = {
    query: vi.fn(async () => []),
    close: vi.fn(async () => undefined),
  };
  const open = vi.fn(async () => connection);
  const provider = new LazyClientProvider({ open });

  expect(open).not.toHaveBeenCalled();

  await provider.get();

  expect(open).toHaveBeenCalledTimes(1);
});
```

### 12.2. Testing Single Initialization Under Concurrent Callers

```ts
it("shares a single initialization across concurrent callers", async () => {
  let resolveOpen!: (value: DbConnection) => void;
  const open = vi.fn(() => new Promise<DbConnection>((resolve) => {
    resolveOpen = resolve;
  }));
  const provider = new LazyClientProvider({ open });
  const first = provider.get();
  const second = provider.get();

  expect(open).toHaveBeenCalledTimes(1);
  resolveOpen({
    query: async () => [],
    close: async () => undefined,
  });

  const [a, b] = await Promise.all([first, second]);
  expect(a).toBe(b);
});
```

### 12.3. Testing Release When Callback Throws

```ts
it("closes the connection even when work fails", async () => {
  const close = vi.fn(async () => undefined);
  const connection: DbConnection = {
    query: async () => [],
    close,
  };
  const factory = { open: async () => connection };

  await expect(withConnection(factory, async () => {
    throw new Error("QUERY_FAILED");
  })).rejects.toThrow("QUERY_FAILED");

  expect(close).toHaveBeenCalledTimes(1);
});
```

Illustrative tests must be placed in a test suite with proper setup. They do not replace integration tests with real drivers, yet they verify the ownership contract at the unit level.

### 12.4. Testing Exact-Once Close/Release

A resource can be closed in both catch and finally if cleanup is duplicated. Spies/fakes can confirm close is called once across success, error, and cancellation paths. Even if close is designed to be idempotent, document and test its semantics.

### 12.5. Testing Cancellation and Timeouts

If work accepts an `AbortSignal`, verify:

- Does aborting before starting prevent allocation?
- Does aborting during acquire cancel the operation or handle a late-arriving lease?
- Does aborting during a query stop work and release resources?
- Does a timeout leave behind any transaction/lock/subscription?

A cancellation signal does not close resources automatically. Code must propagate the signal to supporting APIs and still run cleanup.

## 13. Lifecycle Refactoring: Incremental and Evidence-Based

Do not start by replacing the entire DI container or making every dependency lazy. A safer path:

1. **Locate allocation points:** constructors, factories, module initialization, request handlers, global caches, or background jobs.
2. **Locate usage points:** identify all consumers and actual frequency.
3. **Identify owners:** who creates, who borrows, who releases; trace all return/throw/cancel paths.
4. **Capture baseline:** allocations, active resources, startup/first-use latency, heap, and error rates if available.
5. **Write characterization/lifecycle tests:** protect current behavior and resource ownership.
6. **Introduce small seams:** inject controllable factories/clocks/configs.
7. **Choose scope:** transient, request/job-scoped, singleton, or pool based on semantics.
8. **Migrate one resource path:** allocate and clean up within a readable scope.
9. **Test failures/concurrency:** test init errors, callback errors, timeouts, duplicate init, and shutdown.
10. **Re-measure:** compare cold/warm latency, allocations, active resources, and leak indicators.
11. **Add guardrails:** lint/architecture rules or tests preventing callers from closing unowned resources.
12. **Update debt record:** record evidence, remaining trade-offs, and review triggers.

### 13.1. Preserve Behavior When Changing Lifetimes

Switching a connection from singleton to per-job can alter transaction boundaries, isolation, session settings, or prepared statements. Switching an object from transient to singleton can extend mutable state lifetimes. Test both **business behavior and lifecycle semantics**.

If a resource requires session state, do not change scope merely because metrics show high connection counts. Consider a pool with proper reset/checkout hooks, or decouple session state from the connection.

### 13.2. Pay as You Touch

When fixing a Long Method with a confirmed resource leak, fix the cleanup path directly and add tests for the error branch. You do not need to restructure the entire service in the same PR. Narrow scope helps reviewers see clearly which risk was addressed.

## 14. Risks and Trade-offs of Allocation Timing Choices

No allocation strategy is free. Decisions must weigh both direct costs and new failure modes.

| Choice | Benefits | Risks/Costs | Verification Question |
| --- | --- | --- | --- |
| Eager init | Dependencies ready, failures surface early | Slower startup, resources held while unused | Is the dependency truly required for readiness? |
| Lazy init | Avoids creating unused items, lighter startup | Cold-path latency, errors appear mid-request | Does first use have a latency budget and retry policy? |
| Transient object | Isolated state, short ownership | Allocation churn, repeated init | Is the object cheap and stateless? |
| Singleton | Reused, minimal init | Shared mutable state, long lifetime, complex cleanup | Is the object immutable/thread-safe? |
| Request scope | State bound to request | Holds resources until request ends; scope may stretch | Does the request have clear timeouts and cleanup? |
| Connection pool | Reuses connections, caps concurrency | Pool saturation, queueing, stale connections | Are acquire/release and pool shutdown measured? |
| Object pool | Avoids expensive object creation | Reset bugs, locks, stale state, complexity | Do benchmarks prove allocation is the bottleneck? |
| Cache | Reduces latency and origin load | Stale data, memory growth, invalidation | What are capacity, TTL, and source of truth? |

### 14.1. Eager vs. Lazy: Choose by Readiness Contract

If an application cannot serve any request without the database, opening the pool at startup and failing readiness makes sense. If an export plugin is rarely used, lazy loading it avoids cost for most processes.

Avoid deferring a mandatory failure to the first request just to make startup metrics look prettier. Readiness must reflect genuine ability to serve.

### 14.2. Singleton vs. Transient: Choose by State and Cost

Singletons suit immutable config, registries, or managed pools. Transient suits lightweight, stateless objects or single-use stateful objects. If an object holds mutable state, prove synchronization/reset and isolation before sharing.

### 14.3. Cache vs. Source Read: Choose by Consistency

Caching helps when stale windows are acceptable and invalidation is controllable. For permissions, balances, payment statuses, or strongly consistent data, a mis-scoped cache can cause severe bugs. Never optimize latency by ignoring semantics.

### 14.4. Pool vs. Fresh Allocation: Choose by Benchmark

Pools can reduce handshakes and limit concurrent resources. Yet pools also introduce queues, timeouts, resets, and shutdown logic. For small pure objects, creating new instances can be simpler and faster than pooling. Benchmark on representative workloads before adding reuse mechanisms.

### 14.5. Anti-Patterns to Avoid

- **Open in constructor, never close:** constructor has resource-allocation side effects without an ownership API.
- **Lazy forever:** deferring initialization without defining shutdown/dispose.
- **Singleton request state:** keeping one request's data inside a process-wide object.
- **Double owner:** both factory and caller assume they must close the resource.
- **No owner:** every component uses it, yet nobody takes responsibility for release.
- **Pool per request:** repeatedly creating and destroying pools, negating pooling benefits.
- **Pool without release:** leases are never returned, steadily exhausting the pool.
- **Unbounded cache:** retaining references without limit and growing the heap.
- **Cache key missing tenant/context:** can return wrong data or permissions.
- **Incomplete reset:** object pool reuses stale state.
- **Cleanup masking root error:** close/rollback throws and loses the original cause.
- **Optimize without evidence:** adding lazy/pool/cache without bottleneck metrics.

## 15. Case Exercises: Determining Lifetimes and Allocation Timing

### Scenario A — Exporter Holds Connection All Day

A `NightlyReportExporter` is initialized at app startup, opens a connection, and only runs at 2 a.m. The connection sits idle most of the time.

**Question:** What should be checked before switching to lazy?

**Hint:** clarify whether it is a pool or physical connection, who owns and closes it on shutdown, and whether the job needs a single transaction throughout. Consider borrowing a connection from a pool per run and releasing afterward. Measure active connections and job latency.

### Scenario B — Singleton Holds Current User

A singleton `AuditService` has a `currentUserId` field. Two concurrent requests may write audit records using the same field.

**Question:** What is the risk and which scope should be fixed?

**Hint:** shared mutable state creates races and can attribute the wrong actor. Pass context to the method or use a properly managed request-scoped dependency; test two concurrent requests with different users.

### Scenario C — Lazy Init Creates Multiple Clients

The first ten requests call `getClient()` simultaneously. Each sees the field unset and opens its own client.

**Question:** How should this be controlled?

**Hint:** store the in-flight initialization Promise so callers await a single init; define retry/backoff on init failure and a shutdown API. Test with a deferred Promise to prove the factory is called only once.

### Scenario D — Connection Pool Gradually Exhausts

Active connections do not increase, yet requests waiting to acquire grow. Several code paths return early before releasing leases.

**Question:** Which metrics and tests are useful?

**Hint:** inspect lease duration, acquisition wait, timeouts, and non-releasing call paths. Wrap acquire/use/release in a try/finally helper; test that success, exception, and cancellation all release exactly once.

### Scenario E — Profile Cache Grows Continuously

A singleton Map stores profiles for every user who ever logged in. Heap grows daily and never drops after GC.

**Question:** Is GC broken?

**Hint:** the Map still holds references, so objects remain reachable. Decide if the cache should exist; add capacity/TTL/eviction or remove the cache. Monitor entry count, retained heap, and hit rate.

### Scenario F — Object Pool Returns Stale Data

A pooled formatter is reused. The first run sets `locale = vi-VN`; the next run omits locale, yet the object retains the old value.

**Question:** Where is the issue?

**Hint:** incomplete lifecycle reset or state unsuitable for pooling. Create fresh formatters if cheap, or reset all state before returning to the pool and test isolation.

### Scenario G — Eager Init Causes Startup Failure

A rarely used integration is initialized eagerly. When the provider is temporarily unavailable, the entire app fails readiness even though other features do not depend on it.

**Question:** Should this integration be lazy?

**Hint:** determine the readiness contract and criticality. If the provider serves only an independent feature, lazy may fit; ensure feature-unavailable states, timeouts, and retries. If the dependency is mandatory for all requests, failing startup may be right.

### Scenario H — Lazy Init Degrades p99

Startup is 2 seconds faster, yet each process's first request is 1.5 seconds slower. Traffic arrives immediately after deploy.

**Question:** Is evaluating success by startup time sufficient?

**Hint:** no. Measure cold-path p95/p99, readiness, warm latency, and post-deploy traffic. Consider warming up before taking traffic or eagerly initializing critical dependencies.

### Scenario I — Repository Closes Caller's Connection

`ReportRepository` receives a connection from a unit-of-work and calls `close()` after each query. The next query in the transaction fails.

**Question:** How was ownership misunderstood?

**Hint:** the repository borrows the connection yet acts like the owner. Return close responsibility to the unit-of-work/caller; the repository's type/API should expose only query capability.

### Scenario J — Close Masks Query Error

A query throws `QUERY_FAILED`, and then `close()` throws `CLOSE_FAILED`. The caller receives only `CLOSE_FAILED`.

**Question:** What needs to be defined?

**Hint:** define error precedence and record both the original and cleanup errors. Log the cleanup error or use AggregateError; never lose the query failure cause.

### Scenario K — Larger Connection Pool Worsens Latency

A team doubles the pool size. Acquisition wait drops, yet database CPU and query latency spike sharply.

**Question:** Is the new pool wrong?

**Hint:** concurrency exceeded database capacity or the workload causes contention. Measure database saturation, active queries, p95/p99, and throughput; regulate concurrency/queueing rather than merely increasing the pool.

### Scenario L — Resource Leak Inside a Long Method

A method opens a file, parses it, writes to the database, and emits an event. It has three early-return branches, and one fails to close the file on parse error.

**Question:** How should it be refactored to reduce risk?

**Hint:** write characterization tests for outputs and side effects; move the file handle into a try/finally scope or resource-management helper; separate pure parsing from I/O if a clear boundary exists. Test all return/error paths and confirm close runs once.

## 16. Review Checklist: Have Lifetimes and Allocation Been Verified?

### A. Ownership and Scope

- Who creates, owns, borrows, and releases each resource?
- Does the object/resource live for the process, request, job, transaction, or a single call?
- Are there lifetime mismatches among singleton, request-scoped, and transient?
- Is ownership transferred explicitly via factories/APIs?
- Is any request/tenant/user state retained in a long-lived object?

### B. Allocation Timing

- Is the dependency required for readiness or used only in a rare feature?
- Is the eager/lazy choice grounded in workload and latency budgets?
- Have cold-path failures and first-use latency been tested?
- Does lazy initialization prevent duplicate init and define a retry/backoff policy?
- Do pools/caches have capacity, timeout, expiry, and shutdown policies?

### C. Cleanup and Failure Paths

- Are resources released on success, exceptions, early returns, timeouts, and cancellations?
- Are connection leases returned to the pool instead of accidentally closing the pool?
- Do transactions commit/roll back in the right state and order?
- Can cleanup errors mask the root error?
- Does shutdown wait for jobs/subscriptions to finish and release resources?

### D. Evidence and Tests

- Are there tests for creation timing, init counts, and release counts?
- Are there tests for concurrency, cancellation, retries, and cleanup failures?
- Do allocations, heap, GC, active resources, lease duration, and latency have baselines?

### E. Trade-offs and Refactoring

- Do benefits of eager/lazy/pool/cache outweigh new complexity?
- Does changing lifetime accidentally alter transaction/session semantics?
- Are smells verified by concrete ownership/lifetime consequences?
- Does refactoring preserve behavior in small incremental steps?
- Are guardrails or debt records in place for remaining risks?

**Key Takeaway:** Object lifecycles and resource allocation timing are architectural decisions that directly impact memory, latency, concurrency, and reliability. Identify owners, scopes, and release paths before choosing eager, lazy, pooling, or caching. Then verify with tests covering success/error/cancellation/concurrency and metrics for cold/warm latency, allocations, heap, and active resources. A good refactor makes ownership easier to understand and reduces evidenced risks; it does not merely shift when objects are created or add reuse mechanisms.
