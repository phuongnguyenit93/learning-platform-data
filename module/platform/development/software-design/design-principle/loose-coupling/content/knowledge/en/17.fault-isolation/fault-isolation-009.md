# Managing Resource Cleanup When a Step Fails

A business workflow may open a file, acquire a connection from a pool, start a transaction, hold a lock, or place a reservation before running subsequent steps. If an intermediate step fails, the system must know which resources are currently owned, which ones need releasing, and in what order to release them. Missing any of these can leave connections held indefinitely, locks unreleased, temporary files orphaned, or reservations holding stock even though the order was rejected.

**Resource cleanup** is properly terminating the lifecycle of resources that a component took ownership of or is managing. Cleanup typically includes closing, releasing, cancelling, rolling back uncommitted changes, or deleting temporary resources. It must execute when work succeeds, fails, or is cancelled, strictly following the lifecycle contract.

In loose coupling design, cleanup responsibility should belong where the resource is owned and be expressed in the collaboration contract. An orchestrator should not arbitrarily release a provider's internal resources when the provider is the owner. Conversely, a consumer granted ownership of a handle or lease must know how to terminate its lifecycle. Clearly separating ownership, cleanup, and error handling isolates failures without leaking state or resources into subsequent steps.

## 1. Why Think About Cleanup While Designing the Flow

Consider a report export workflow:

1. Open a temporary destination file.
2. Fetch data from the database.
3. Write data into the file.
4. Rename the temporary file to the final file.
5. Close the file and release the connection.

If fetching data or writing fails, the temporary file may remain behind. If the connection is not returned to the pool, later requests may run short of connections. If the file is renamed before writing completes, consumers may read an incomplete report.

Common risks:

- **Resource leaks:** connections, file handles, locks, subscriptions, or workers go unreleased.
- **Holding resources too long:** a step fails while a lock or reservation still occupies capacity.
- **Wrong release order:** closing a connection before rolling back a transaction, or closing a stream while writes are still running.
- **Double release:** multiple error branches call release, throwing errors or corrupting state.
- **Masking the original error:** a cleanup failure overwrites the error that caused the workflow to fail in the first place.
- **Inconsistent business state:** technical resources closed while business side effects already occurred and need compensation.
- **Cross-component impact:** resources leaked in one request slow down or break other requests.

Cleanup is not an afterthought tacked onto the end of a function. It is part of the lifecycle contract and must be designed alongside acquisition, usage, handoff, and error handling.

## 2. Distinguishing Technical Resources from Business Effects

Not everything that needs "undoing" is the same kind of resource.

**Technical resources** are items allocated or held during processing whose lifecycle must end: file handles, database connections, uncommitted transactions, locks, semaphore permits, streams, sockets, temporary directories, or subscriptions.

**Business effects** are meaningful changes in the business domain: reserving inventory, capturing payment, sending a notification, confirming an order, or recording a fee. When a later step fails, these effects may require compensation, yet they cannot always simply be erased as if they never happened.

| Case | Category | Typical handling |
|---|---|---|
| Opened file handle | Technical resource | Close on every exit path |
| Connection acquired from pool | Technical resource | Return to pool or dispose per contract |
| Uncommitted transaction | Technical resource and transaction state | Roll back if still active |
| Acquired lock | Synchronization resource | Release with matching owner and token |
| Inventory reservation | Time-bounded business effect | Call business release/cancel per contract |
| Captured payment | Business effect | May require refund or reconciliation workflow |
| Sent email | External side effect | Cannot be recalled; may send a follow-up correction if needed |

Rolling back a database transaction while uncommitted undoes changes not yet published inside that transaction. It does not automatically refund a payment or unsend an email. Effects that crossed system boundaries typically require compensation or separate reconciliation workflows.

Use precise names and contracts. Calling every post-error action "cleanup" can make teams overlook the difference between closing resources, rolling back transactions, and business compensation.

## 3. Determining Who Owns a Resource

Before deciding who must clean up, establish ownership.

A practical rule:

- The component that creates or acquires a resource is usually responsible for releasing it, unless the contract transfers ownership elsewhere.
- A component that merely borrows or uses a resource must never dispose a resource owned by its caller.
- When ownership transfers, the recipient must clearly know the transfer point and cleanup obligation.
- If a factory returns a handle, the contract must specify who closes the handle and when.
- When a pool or container manages lifecycles, consumers only return resources to the pool or use them within the granted scope; never dispose the shared pool itself.

For example, a repository acquires a connection from a pool:

~~~ts
interface DatabaseConnection {
  query(sql: string, params?: readonly unknown[]): Promise<unknown>;
  beginTransaction(): Promise<Transaction>;
  release(): Promise<void>;
}

interface Transaction {
  acquireLock(key: string): Promise<{ release(): Promise<void> }>;
  isActive(): boolean;
  commit(): Promise<void>;
  rollback(): Promise<void>;
}

interface ConnectionPool {
  acquire(): Promise<DatabaseConnection>;
}

class OrderRepository {
  constructor(private readonly pool: ConnectionPool) {}

  async findOrder(orderId: string): Promise<unknown> {
    const connection = await this.pool.acquire();

    try {
      return await connection.query(
        "select * from orders where id = ?",
        [orderId]
      );
    } finally {
      await connection.release();
    }
  }
}
~~~

In this example, the repository acquires a connection for the operation and returns it to the pool inside `finally`. It does not close the entire pool because the pool belongs to the application or composition root lifecycle.

If the repository is handed a connection already participating in a caller-managed transaction, the rule changes: the repository borrows the connection and must not release it. Contracts must distinguish self-acquired connections from borrowed ones.

## 4. Guaranteeing Cleanup with `try/finally`

For a single resource, `try/finally` is the direct way to guarantee release whether the body returns normally or throws.

~~~ts
async function readReport(
  pool: ConnectionPool,
  reportId: string
): Promise<Report> {
  const connection = await pool.acquire();

  try {
    return await loadReport(connection, reportId);
  } finally {
    await connection.release();
  }
}
~~~

Key points:

- Acquisition happens before `try`, because if acquisition fails there is no resource to release.
- All usage sits inside `try`.
- Cleanup sits inside `finally`, so it runs on both `return` and `throw`.
- Always `await` asynchronous cleanup; otherwise the function may return before the resource is released.
- `finally` should not contain business logic unrelated to ending the lifecycle.

Never write:

~~~ts
const connection = await pool.acquire();
const report = await loadReport(connection, reportId);
await connection.release();
return report;
~~~

If `loadReport` throws, `release` is skipped. That form is safe only if an outer scope definitively owns cleanup.

Note also that if `release()` throws inside `finally`, the cleanup exception can overwrite the original error propagating outward. When cleanup can fail, have a policy that preserves both the original error and the cleanup error.

## 5. Preserving the Original Error When Cleanup Also Fails

A workflow can fail during primary work and then fail again while releasing resources. For example, writing a file fails due to a full disk, and closing the stream also errors. Throwing only the final error hides why the main work failed.

Both errors can be combined via `AggregateError`:

~~~ts
async function withConnection<T>(
  pool: ConnectionPool,
  work: (connection: DatabaseConnection) => Promise<T>
): Promise<T> {
  const connection = await pool.acquire();

  let hasWorkError = false;
  let workError: unknown;

  try {
    return await work(connection);
  } catch (error) {
    hasWorkError = true;
    workError = error;
    throw error;
  } finally {
    try {
      await connection.release();
    } catch (cleanupError) {
      if (hasWorkError) {
        throw new AggregateError(
          [workError, cleanupError],
          "Work and connection cleanup both failed"
        );
      }

      throw cleanupError;
    }
  }
}
~~~

When primary work succeeds but `release` fails, the caller receives the cleanup error because the resource was not returned properly. When both fail, `AggregateError` preserves both causes for logging, classification, and handling.

Depending on runtime, framework, and error policies, you can use a dedicated error type carrying `primaryError` and `cleanupErrors` instead of `AggregateError`. What matters is neither silently ignoring cleanup failures nor losing the original error.

Never default to logging and swallowing every cleanup error. An undeleted temporary file, an unreleased lock, or an unreturned connection may warrant alerts, bounded retries, or marking the resource for recovery.

## 6. With Multiple Resources, Release in Reverse Order

When a workflow acquires multiple resources, cleanup order is usually the reverse of acquisition order. Resources acquired later may depend on resources acquired earlier.

For example:

1. Acquire connection.
2. Begin transaction on connection.
3. Acquire advisory lock inside transaction.
4. Perform updates.

On exit, release the lock or finish the transaction before releasing the connection. The general pattern is **LIFO (last in, first out)**:

~~~text
Acquire A
  Acquire B
    Acquire C
      Work
    Release C
  Release B
Release A
~~~

Example with nested `try/finally`:

~~~ts
const connection = await pool.acquire();

try {
  const transaction = await connection.beginTransaction();

  try {
    const lock = await transaction.acquireLock(orderId);

    try {
      await updateOrder(transaction, orderId);
      await transaction.commit();
    } finally {
      await lock.release();
    }
  } catch (error) {
    await rollbackIfActive(transaction);
    throw error;
  }
} finally {
  await connection.release();
}
~~~

Adapt this pattern to the specific database driver's contract: some locks release automatically when the transaction ends, while others have independent lifecycles. Never release manually if the provider specifies that the resource is already transaction-managed or auto-released.

If `commit` succeeds yet releasing an independent lock throws, never conclude the transaction rolled back or blindly rerun the entire workflow. Record the cleanup error separately, verify commit status per provider capabilities, and handle the lock with its proper ownership token. Lock contracts should state clearly whether locks are released by the transaction or by the caller.

With independent resources, clean up in reverse dependency order rather than purely creation order. Map ownership and dependencies to avoid closing one resource while another still uses it.

## 7. Handling Failures While Acquiring Multiple Resources

An easily overlooked bug occurs when acquiring a second resource fails after the first resource was already acquired.

Example:

~~~ts
const file = await openTemporaryFile();
const connection = await pool.acquire();

try {
  await writeReport(file, connection);
} finally {
  await connection.release();
  await file.close();
}
~~~

If `pool.acquire()` fails, execution never enters `try`, so `file` is never closed. The first resource leaks.

Nest a scope immediately after each successful acquisition:

~~~ts
const file = await openTemporaryFile();

try {
  const connection = await pool.acquire();

  try {
    await writeReport(file, connection);
  } finally {
    await connection.release();
  }
} finally {
  await file.close();
}
~~~

As soon as a resource is acquired, register its cleanup before performing the next step that might fail. With many resources, a resource scope or cleanup stack avoids deep nesting, provided it guarantees:
- Cleanup is registered immediately after successful acquisition.
- Cleanups run in reverse order.
- One failing cleanup does not skip remaining cleanups.
- Disposing the scope runs only once or has clear idempotent behavior.
- Primary errors and cleanup errors are preserved together.

## 8. Resource Scopes and Early Cleanup Registration

A resource scope can manage multiple cleanup callbacks and run them when the scope ends.

~~~ts
type Cleanup = () => void | Promise<void>;

class AsyncResourceScope {
  private cleanups: Cleanup[] = [];
  private disposed = false;

  defer(cleanup: Cleanup): void {
    if (this.disposed) {
      throw new Error("Resource scope is already disposed");
    }

    this.cleanups.push(cleanup);
  }

  async dispose(): Promise<void> {
    if (this.disposed) {
      return;
    }

    this.disposed = true;
    const errors: unknown[] = [];

    for (const cleanup of this.cleanups.reverse()) {
      try {
        await cleanup();
      } catch (error) {
        errors.push(error);
      }
    }

    if (errors.length > 0) {
      throw new AggregateError(errors, "One or more cleanups failed");
    }
  }
}
~~~

Usage:

~~~ts
const scope = new AsyncResourceScope();

try {
  const file = await openTemporaryFile();
  scope.defer(() => file.close());

  const connection = await pool.acquire();
  scope.defer(() => connection.release());

  await writeReport(file, connection);
} finally {
  await scope.dispose();
}
~~~

The scope releases `connection` before `file` because `connection` was registered later. If acquiring the connection fails, `file` was already registered and still gets closed.

This is a minimal single-dispose scope illustration. If the work body fails and `dispose()` also fails, the error thrown from `finally` can replace the original error. Production implementations should combine the body error with cleanup errors, similar to the earlier `AggregateError` pattern. Also define behavior when cleanups are called repeatedly, when concurrent callers dispose simultaneously, and how failed cleanups are logged or recovered.

## 9. Transactions: Commit, Rollback, and Closing Connections Are Three Distinct Actions

Database transactions have their own lifecycle. Distinguish:

- **Commit:** confirms transaction changes as durable results per database guarantees.
- **Rollback:** discards uncommitted changes in an active transaction.
- **Release/close connection:** returns the connection to the pool or ends the connection per ownership.

An error during an update step normally requires rolling back before releasing the connection. However, once commit succeeds, you cannot roll back committed results merely by calling `rollback` again.

Example:

~~~ts
async function transfer(
  pool: ConnectionPool,
  fromId: string,
  toId: string,
  amountMinor: number
): Promise<void> {
  const connection = await pool.acquire();
  let transaction: Transaction | undefined;

  try {
    transaction = await connection.beginTransaction();

    await debit(transaction, fromId, amountMinor);
    await credit(transaction, toId, amountMinor);

    await transaction.commit();
  } catch (error) {
    if (transaction?.isActive()) {
      await transaction.rollback();
    }

    throw error;
  } finally {
    await connection.release();
  }
}
~~~

This illustration assumes the driver exposes `isActive()` and safe `rollback()` while active. Real APIs may use different states or rules. If rollback fails, retain both the operation error and rollback error; never let rollback failure erase the initial cause.

If commit outcome is unknown due to a dropped connection right after sending commit, never assume the transaction definitely rolled back. The database may have committed while the response failed to reach the application. Status lookup, idempotency, or reconciliation mechanisms are required per system capabilities.

## 10. Cleanup Is Not Distributed Compensation

In a multi-service workflow, earlier steps may already have completed business effects before a later step fails.

Example:
1. Inventory reserves stock.
2. Payment captures funds.
3. Order records confirmation, yet Order's database fails.

Closing HTTP clients or database connections only releases technical resources. It does not refund money or cancel reservations. Completed business effects require workflow-level compensating actions.

| Situation | Technical cleanup | Business compensation |
|---|---|---|
| Request fails calling Inventory | Close response stream, return connection | If unsure whether Inventory reserved stock, look up status before acting |
| Payment captured, Order step fails | Close client/connection | Issue refund request or route to reconciliation workflow |
| Reservation created, payment declined | Release connections used for service calls | Call Inventory cancel/release reservation |
| Temporary file write fails | Close file handle | Delete temporary file if owner permits |
| Uncommitted transaction fails | Roll back transaction, release connection | Usually no external compensation needed for uncommitted work |

In distributed workflows, compensation itself can fail or be approximate rather than restoring the world exactly to its prior state. Use workflows or Sagas to persist progress state, retry compensating actions, and route unrecoverable cases to a handling queue.

Never stuff refund or reservation-release logic into a generic `finally` block as if it were closing a file. Cleanup must be fast, tightly scoped to resources, and tied to lifecycle semantics; compensation is a business action requiring state, authorization, idempotency, and separate tracking.

## 11. Cleanup Must Be Safe on Repeated Calls

Several conditions can cause cleanup to be invoked more than once:
- `finally` runs after a branch already explicitly released.
- Timeout and cancellation fire together.
- A worker recovers after a lease has already expired.
- A consumer retries a release command because the response was lost.
- A handler reacts to both an error and a shutdown signal.

If `release` is not idempotent, the second call can throw errors or accidentally release a fresh resource later assigned to another owner.

A handle can guard its released state:

~~~ts
class FileHandleOwner {
  private closed = false;

  constructor(private readonly file: FileHandle) {}

  async close(): Promise<void> {
    if (this.closed) {
      return;
    }

    this.closed = true;
    await this.file.close();
  }
}
~~~

This snippet illustrates a close-once policy within one process: once `close` begins, the wrapper does not retry closing if the first attempt errors. That prevents unintended duplicate calls, though it does not recover from a failed close; the system needs state recording and a dedicated policy if the provider allows safe retries. In distributed systems, in-memory flags are insufficient for idempotency. Providers must receive an operation identifier or ownership token and durably record release state.

For locks or leases, a resource ID alone may not be enough. If a lock expires and is granted to a new owner, a late release from the old owner must not unlock the new owner's lock. Fencing tokens, lease versions, or ownership tokens may be needed so providers verify the caller still holds release rights.

## 12. Cancellation and Timeouts: Do Not Release While Work Still Uses the Resource

When a caller times out or sends cancellation, underlying operations may not have stopped yet. If cleanup releases connections or files immediately while a background task still accesses them, data corruption or race conditions can happen.

For instance, `Promise.all` rejects as soon as the first promise fails while remaining promises continue running. If the caller immediately releases shared resources, remaining tasks may access closed resources.

One way to wait for all tasks to finish before cleanup is `Promise.allSettled`:

~~~ts
const tasks = [
  writeSectionA(file),
  writeSectionB(file),
  writeSectionC(file)
];

const results = await Promise.allSettled(tasks);

const failures = results
  .filter((result): result is PromiseRejectedResult =>
    result.status === "rejected"
  );

if (failures.length > 0) {
  throw new AggregateError(
    failures.map(item => item.reason),
    "One or more report sections failed"
  );
}
~~~

If tasks are cancellable, send the cancellation signal and then wait for them to stop or reach a safe state before releasing shared resources. Not all libraries honor `AbortSignal`; contracts must state this explicitly.

Regarding timeouts:
- Caller timeout does not mean the provider stopped.
- Distinguish stopping waiting from cancelling work.
- Never release shared resources until all consumers of that resource have finished.
- If you cannot confirm a task stopped, you may need to quarantine the resource or close the scope under a separate recovery policy.

## 13. Releasing Locks, Semaphores, and Leases

Locks and semaphores are synchronization resources that directly affect other workers. If a step fails without releasing, other workers can block until timeout or lease expiry.

Basic pattern:

~~~ts
const lock = await lockManager.acquire(orderId);

try {
  await updateOrderState(orderId);
} finally {
  await lock.release();
}
~~~

Lock contracts should clarify:
- Does the lock have a unique owner or token?
- Is `release` idempotent?
- Does the lock auto-expire?
- If the owner dies, what is the recovery mechanism?
- Is there a fencing token preventing stale owners from writing?
- Can `release` time out or fail?

If a lock is a time-bounded lease, releasing after expiry must be validated with a token. An old worker must never release a new worker's lease.

For semaphore permits, guarantee every successful acquire pairs with exactly one release. Across multiple return or throw branches, `try/finally` keeps acquire/release balanced.

## 14. Temporary Resources and Incomplete Data

Temporary files, working directories, temporary storage objects, and staging messages can be left behind after failures. Immediate deletion inside `finally` may fail due to permissions, filesystem errors, or abrupt process kills.

A more durable design can combine:
- Unique temporary names scoped by request or job ID.
- Writing complete content to the temporary location.
- Flushing or confirming durability as required.
- Publishing/renaming only after completion.
- Deleting temporary files during normal cleanup.
- Running a scavenger job for expired temporary resources when a process dies before `finally`.

Never delete data actively used by another owner. Ownership and expiration of temporary resources must be explicit. For object storage, prefixes or metadata containing owner, `createdAt`, and `expiry` let cleanup jobs accurately identify safe-to-delete objects.

## 15. Dependency Injection Helps Control and Test Cleanup

If a class instantiates connections, lock managers, or filesystem clients internally, substituting implementations to test failure branches becomes difficult. Injecting factories or ports lets tests control acquisition timing and release behavior.

Example:

~~~ts
interface LockHandle {
  release(): Promise<void>;
}

interface LockProvider {
  acquire(key: string): Promise<LockHandle>;
}

class OrderUpdater {
  constructor(
    private readonly locks: LockProvider,
    private readonly repository: OrderRepository
  ) {}

  async update(orderId: string): Promise<void> {
    const lock = await this.locks.acquire(orderId);

    try {
      await this.repository.update(orderId);
    } finally {
      await lock.release();
    }
  }
}
~~~

In tests, pass a fake `LockProvider` to verify:
- Acquire succeeds and then repository throws.
- Release also throws.
- Acquire fails before yielding a handle.
- Release is called exactly once.
- Two requests contend for the same key.
- A lock handle belonging to a different owner is rejected on release.

Dependency injection clarifies who creates versus who uses dependencies. The `LockProvider` port expresses required capability; concrete implementations can use database locks, distributed locks, or another mechanism. Consumers need not depend on lock libraries.

Contracts must specify that `LockHandle` is owned by the caller after successful `acquire` and must be released by the caller. If a provider manages lifecycles internally, consumers must not be asked to release separately.

## 16. Testing Failure Paths, Not Just Success Paths

A test checking only happy-path execution does not prove cleanup works. Test every potential failure point after resources have been acquired.

A test matrix can cover:

| Failure point | What to verify |
|---|---|
| First resource acquire fails | No cleanup called for unacquired resource |
| Second resource acquire fails | Already-acquired first resource is released |
| First usage step fails | All acquired resources are cleaned up |
| Final step fails | Cleanup still runs in proper order |
| First cleanup fails | Remaining cleanups are still attempted |
| Work and cleanup both fail | Both original error and cleanup error are preserved |
| Cancellation occurs | Tasks using resource stop or finish before cleanup |
| Release called repeatedly | No accidental double-release or extra side effects |
| Process terminates abruptly | Lease expiry or scavenger job handles recovery |

Example testing release order:

~~~ts
it("releases resources in reverse acquisition order", async () => {
  const calls: string[] = [];

  const first = {
    async close() {
      calls.push("close-first");
    }
  };

  const second = {
    async release() {
      calls.push("release-second");
    }
  };

  const run = async () => {
    try {
      calls.push("acquire-first");
      calls.push("acquire-second");
      throw new Error("work failed");
    } finally {
      await second.release();
      await first.close();
    }
  };

  await expect(run()).rejects.toThrow("work failed");
  expect(calls).toEqual([
    "acquire-first",
    "acquire-second",
    "release-second",
    "close-first"
  ]);
});
~~~

In real tests, assert both thrown exceptions and the state of fake resources, not just call logs. When cleanups fail, confirm the original error remains inspectable.

## 17. Observing and Operating Cleanup Failures

Some cleanup errors cannot be resolved immediately within the request. You need detection and recovery mechanisms.

Useful information to log or emit as metrics:
- Resource type and non-sensitive identifier.
- Owner or request/job correlation ID.
- Acquisition timestamp and hold duration.
- Cleanup outcome and attempt count.
- Primary work error and cleanup error separately.
- Transaction, lease, or reservation status.
- Age of uncleaned temporary resources.

Avoid logging credentials, connection strings, tokens, or sensitive content. Identifiers in logs must suffice for tracing without exposing secrets.

Operational measures can include:
- Metrics for borrowed connections and hold times.
- Alerts on long-held locks/leases.
- Tracking expired temporary files.
- Pool health checks and evicting unsafe connections.
- Bounded cleanup retries when operations are idempotent.
- Reconciliation jobs for reservations or ambiguous distributed states.
- Runbooks for resources that cannot self-release.

Do not infinitely retry non-idempotent cleanup operations. Bound attempts, add backoff, and define a terminal state for human or recovery-job intervention.

## 18. Process for Designing Cleanup Around Failable Steps

When designing a multi-step workflow, follow these steps:

1. **List resources:** connections, transactions, locks, files, streams, subscriptions, reservations, and acquired handles.
2. **Identify owners:** who creates, who borrows, who has disposal rights, and whether ownership transfers.
3. **Mark acquisition points:** immediately after each successful acquire, register its matching cleanup.
4. **Determine order:** release in reverse dependency or LIFO order where appropriate.
5. **Classify errors:** business errors, infrastructure faults, timeouts, cancellation, and unknown outcomes.
6. **Preserve errors:** retain both work errors and cleanup errors; never swallow critical causes.
7. **Separate compensation:** identify completed business effects requiring compensating actions or reconciliation.
8. **Design repeatability:** define release idempotency, owner tokens, and behavior on repeated cleanup calls.
9. **Handle concurrent work:** cancel or await tasks still using resources before disposing.
10. **Test failure paths:** fail every step post-acquisition and confirm all resources are handled.
11. **Design recovery:** add lease expiry, scavengers, or reconciliation for crashes before cleanup.
12. **Monitor production:** logs, metrics, and alerts for long-lived resources or cleanup failures.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Releasing only on success path | Resources leak on exceptions | Use `try/finally` or resource scopes |
| Acquiring multiple resources before entering `try` | Later acquisition failure leaks earlier resources | Register cleanup immediately after each acquire |
| Releasing in acquisition order | Dependent resources may close too early | Clean up in reverse order |
| Cleanup error overwrites original error | Loses root cause of initial failure | Keep both via `AggregateError` or custom error type |
| Swallowing all cleanup errors | Leaks or dangerous states go undetected | Classify, log, meter, and recover within bounds |
| Releasing resources borrowed from caller | Caller loses resources it still needs | Clarify borrowed vs. owned in contracts |
| Uncontrolled repeated release calls | Accidental release or secondary errors | Idempotent handles and ownership tokens |
| Treating rollback as undoing all services | External effects still persist | Use compensation/Sagas for business effects |
| Cleaning up while other tasks use resource | Race conditions and I/O errors | Cancel and await tasks or safe state first |
| Testing only happy paths | Acquire, release, or cleanup bugs go unseen | Failure injection at every step |
| Relying solely on `finally` on process kill | Cleanup does not run on abrupt kills | Leases, expirations, and out-of-process recovery |

## 20. Review Checklist

Before approving a multi-resource workflow, ask:

- [ ] Does every resource have a clear owner and lifecycle rule?
- [ ] Do consumers know whether they own or merely borrow handles?
- [ ] Is cleanup registered immediately after each successful acquisition?
- [ ] Does cleanup run on returns, throws, timeouts, and cancellation?
- [ ] Are multiple resources released in a safe order?
- [ ] Does one failing cleanup avoid blocking remaining cleanups?
- [ ] Do cleanup errors avoid hiding original work errors?
- [ ] Is release safe when invoked repeatedly?
- [ ] Are uncommitted transactions, committed transactions, and unknown commit outcomes distinguished?
- [ ] Do completed business effects have compensation or reconciliation where needed?
- [ ] Have concurrent tasks stopped before shared resources are disposed?
- [ ] Are lease expirations or recovery jobs present for abrupt process crashes?
- [ ] Are every failure point and production cleanup telemetry tested and monitored?

## Conclusion

Managing cleanup when a step fails starts with defining ownership, lifecycles, and release contracts for every resource. Registering cleanup immediately after acquisition, using `try/finally` or resource scopes, and releasing in reverse order handle return and exception paths safely. When cleanup also fails, preserve both the original error and the cleanup error; when business effects have already completed, use compensation or reconciliation rather than treating them like closing technical resources. Cancellation, concurrent tasks, repeated releases, and abrupt process crashes must all be accounted for. Injecting providers through small contracts makes every failure path testable, clarifies ownership, and isolates faults without forcing consumers to know resource implementation details.
