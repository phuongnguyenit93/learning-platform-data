# Developing Tests for Shared State and Resource Contention

When multiple threads, tasks, or processes access the same state or resource, outcomes can depend on timing and how operations interleave. A test running in isolation may always pass, yet running concurrently can reveal corrupted data, lost updates, duplicate transactions, deadlocks, or resource-in-use errors. This class of problems is hard to catch with ordinary sequential tests.

In Test-Driven Development (TDD), concurrency tests need to verify **business invariants** and **resource ownership contracts** across many possible interleavings. For example: you cannot sell more items than remain in stock; redelivering the same message must not create duplicate business side effects; two tests must not overwrite the same file; a connection must not be used simultaneously by two tasks if the client does not support it; when one operation completes, another thread must observe the published state. To test these reliably, control synchronization points, isolate data, enforce finite timeouts, and verify final state across meaningful boundaries.

## Shared State and Resource Contention

**Shared state** is data that multiple threads or tasks can read or modify, such as inventory counts, counters, caches, order statuses, global configuration, or a database record.

**Shared resources** are items with lifecycles or usage limits, such as files, directories, network ports, database connections, queues, browser profiles, sandbox accounts, or an external service. Resource contention happens when multiple tasks try to use the same resource concurrently without adequate partitioning, locking, or isolation.

These two concepts are related but distinct. A `static` variable is shared state; a TCP port is a shared resource. A database connection can both hold transaction state and be a resource unsafe for concurrent sharing across threads. A test suite might have zero races in production code yet still fail because two tests write to the same file.

| Scenario | Risk | Invariant or contract to verify |
|---|---|---|
| Two requests order the last item | Both succeed, inventory goes negative, or overselling occurs. | Total successful reservations do not exceed available stock. |
| Two threads increment a counter | Lost update. | Every valid increment is reflected exactly once. |
| Workers process the same message | Duplicate side effects. | Message is processed according to the defined idempotency policy. |
| Two tests write to the same file | Content overwritten or test reads wrong data. | Each test owns isolated resources or synchronizes explicitly. |
| Two tests share a fixed port | One test fails to bind or connects to the wrong server. | Each test server has its own endpoint and clear lifecycle. |
| Thread reads cache while another updates | Stale reads or inconsistent state. | Visibility and consistency rules are guaranteed. |
| Two transactions edit one record | Overwrite each other's changes. | Optimistic/pessimistic locking or conditional updates protect data. |

## Concurrency Bug Categories to Recognize

### Race Condition

A race condition occurs when the result depends on the interleaving order of operations. For instance, two requests both read `available = 1`, both conclude stock is available, and both confirm an order for one item. Each individual operation looks valid, yet the combined outcome violates inventory rules.

### Data Race and Visibility

A data race occurs when multiple threads access the same memory location, at least one access is a write, and there is no proper synchronization relationship. Beyond lost updates, a thread may fail to see a new value in time due to memory-model visibility rules.

For example, one thread sets `ready = true` while another reads `ready` without `volatile`, locks, or synchronization. Do not assume an earlier write will always be visible to another thread merely because wall-clock time has elapsed.

### Lost Update

Two tasks read a value, compute independently, and write results back. The later write can overwrite the earlier write's result. `counter++` is not atomic: it consists of read, add, and write.

### Deadlock and Starvation

Deadlock occurs when threads wait on one another in a cycle that cannot make progress. Starvation occurs when a task is repeatedly denied resources or execution turns. Tests need timeouts to catch hung tasks, though a timeout alone does not prove the root cause is a deadlock.

### Lifecycle and Cleanup Bugs

A test or worker may close a resource while another task is still using it, or fail to release locks, file handles, executors, and connections when a test fails. These bugs often appear only when running the full suite or when tests abort mid-run.

## Starting from Business Invariants

Before writing a concurrency test, describe what must always hold regardless of execution schedule. Do not start with "run two threads at the same time"; start with an observable rule.

For example, for inventory:

- Inventory quantity must never be negative.
- A request exceeding remaining quantity must be rejected.
- If two requests compete for the last unit, at most one request may reserve it.
- A successful reservation decreases sellable quantity exactly once.
- A rejected request must not create a confirmed order or emit a sale event.

For file resources:

- Each test writes into a directory owned by that test itself.
- A test never reads output created by another test.
- Resources are closed even when assertions fail.

For asynchronous tasks:

- A message may be redelivered, yet business side effects must honor the idempotency policy.
- Workers do not mark completion before essential work has been persisted.
- Worker errors are propagated or recorded per contract, never swallowed.

Invariants should be stated in terms of inputs, outcomes, and final state. For example, if initial stock is `1` and two requests each ask for `1`, total `reserved=true` results must equal `1`, remaining stock must equal `0`, and no second order may be confirmed.

## Why Should You Not Use `sleep` to Drive Tests?

`Thread.sleep(100)` only asks the thread to pause for at least some interval. It does not prove another thread reached a specific point. A fast machine may have finished earlier; heavily loaded CI may not have started yet; longer sleeps only slow down the suite and can still fail.

Instead of guessing timing, synchronize on an event:

- `CountDownLatch`: wait for one or more tasks to signal reaching a required point.
- `CyclicBarrier`: require a group of threads to arrive at the same point before proceeding.
- `Semaphore`: control how many tasks may pass through a resource region.
- `Future.get(timeout, unit)`: await results and propagate exceptions from tasks back to the test.
- `Phaser`: coordinate multiple phases when task counts or rounds vary.
- `BlockingQueue`: synchronize submitting and receiving work.

All wait operations in tests need finite timeouts to avoid hanging CI indefinitely. When a timeout occurs, report the awaited step and task state so diagnosis is helpful.

## Using `CountDownLatch` to Start Tasks Simultaneously

A common technique to increase contention likelihood is preparing all workers first, then opening a shared start gate. The following example uses Java 17 and JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ConcurrentStartTest {
    @Test
    void startsAllWorkersAfterTheyAreReady() throws Exception {
        int workerCount = 4;
        ExecutorService executor = Executors.newFixedThreadPool(workerCount);
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<Integer>> results = new ArrayList<>();
            for (int i = 0; i < workerCount; i++) {
                int value = i;
                results.add(executor.submit(() -> {
                    ready.countDown();
                    if (!start.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Start signal timed out");
                    }
                    return value * 2;
                }));
            }

            assertTrue(ready.await(2, TimeUnit.SECONDS), "Workers did not become ready");
            start.countDown();

            List<Integer> actual = new ArrayList<>();
            for (Future<Integer> result : results) {
                actual.add(result.get(2, TimeUnit.SECONDS));
            }

            assertEquals(List.of(0, 2, 4, 6), actual);
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

`ready` confirms the workers have reached the waiting point; `start` releases them together. `Future.get` both waits for results and forwards worker exceptions back to the test. `finally` releases the latch and shuts down the executor so no threads remain alive after the test ends.

Synchronized startup does not guarantee every interleaving is exercised. It only reduces the chance that the test accidentally runs sequentially. If you need to test a specific interleaving, place a latch or barrier at the exact point in a meaningful system seam.

## Using `CyclicBarrier` to Control an Interleaving Point

`CyclicBarrier` fits when multiple tasks must complete a phase together before continuing. For instance, a test may require two workers to both read a data version before allowing both to attempt an update. This reproduces a lost update in a controlled manner.

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;

final class TestBarrier {
    private final CyclicBarrier barrier;

    TestBarrier(int parties) {
        this.barrier = new CyclicBarrier(parties);
    }

    void awaitBothReaders() {
        try {
            barrier.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted at test barrier", error);
        } catch (BrokenBarrierException | java.util.concurrent.TimeoutException error) {
            throw new IllegalStateException("Workers did not reach the same phase", error);
        }
    }
}
```

Placing a barrier after the read operation inside a fake or test seam ensures both tasks observe the same value before proceeding. Do not place a barrier inside a `synchronized` block that only one thread can enter: the first thread waits for the second, while the second cannot acquire the lock to reach the barrier, creating a test-induced deadlock.

Test barriers should control a business checkpoint or injected dependency rather than littering production code with test-only callbacks. If you need a hook to test a race, consider turning the read/write step into an explicit port or using a specialized concurrency testing tool.

## Example: Detecting a Reservation Bug with Separate Read and Write

Suppose a reservation service is written as two separate operations:

```java
interface InventoryStore {
    int available(String sku);
    void decrease(String sku, int quantity);
}

final class UnsafeReservationService {
    private final InventoryStore store;

    UnsafeReservationService(InventoryStore store) {
        this.store = store;
    }

    boolean reserve(String sku, int quantity) {
        if (store.available(sku) < quantity) {
            return false;
        }
        store.decrease(sku, quantity);
        return true;
    }
}
```

When stock equals `1`, two threads can both read `1`, and then both return `true`. The issue is that checking and updating is not a single atomic operation. Locking `available` and `decrease` individually is also insufficient if the lock does not span the entire read-check-write sequence.

A fake with a barrier after reading can force both workers to observe stock before continuing. The expected outcome of that diagnostic test is both requests reporting success, thereby proving the split read/write design can violate the invariant. Such a test helps explain a race, but should not be kept as a regression test for correct behavior.

### Moving the Atomic Operation to the Inventory Boundary

Instead of letting the service stitch two operations together, define a meaningful command: reserve stock if enough is available. The repository contract is that the operation checks and decrements quantity atomically.

```java
interface ReservableInventory {
    boolean reserveIfAvailable(String sku, int quantity);
    int available(String sku);
}

final class ReservationService {
    private final ReservableInventory inventory;

    ReservationService(ReservableInventory inventory) {
        this.inventory = inventory;
    }

    boolean reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
        return inventory.reserveIfAvailable(sku, quantity);
    }
}
```

A thread-safe fake for testing the use case can use `synchronized`:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryReservableInventory implements ReservableInventory {
    private final Map<String, Integer> stock = new HashMap<>();

    InMemoryReservableInventory(String sku, int initialQuantity) {
        stock.put(sku, initialQuantity);
    }

    @Override
    public synchronized boolean reserveIfAvailable(String sku, int quantity) {
        int current = stock.getOrDefault(sku, 0);
        if (quantity <= 0 || current < quantity) {
            return false;
        }
        stock.put(sku, current - quantity);
        return true;
    }

    @Override
    public synchronized int available(String sku) {
        return stock.getOrDefault(sku, 0);
    }
}
```

Concurrent test of two requests competing for one unit of stock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ReservationServiceConcurrencyTest {
    @Test
    void onlyOneOfTwoConcurrentRequestsCanReserveLastUnit() throws Exception {
        InMemoryReservableInventory inventory =
                new InMemoryReservableInventory("SKU-1", 1);
        ReservationService service = new ReservationService(inventory);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        try {
            Future<Boolean> first = executor.submit(() -> {
                ready.countDown();
                if (!start.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start timed out");
                }
                return service.reserve("SKU-1", 1);
            });
            Future<Boolean> second = executor.submit(() -> {
                ready.countDown();
                if (!start.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start timed out");
                }
                return service.reserve("SKU-1", 1);
            });

            assertTrue(ready.await(2, TimeUnit.SECONDS));
            start.countDown();

            int successfulReservations = 0;
            if (first.get(2, TimeUnit.SECONDS)) successfulReservations++;
            if (second.get(2, TimeUnit.SECONDS)) successfulReservations++;

            assertEquals(1, successfulReservations);
            assertEquals(0, inventory.available("SKU-1"));
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

The test verifies the invariant: only one request succeeds and final stock is `0`. The fake repository simulates an atomic operation via a lock. It is suitable for testing how the service uses the `reserveIfAvailable` contract, though it does not yet prove the production database provides the same guarantee. The database adapter needs integration tests verifying that conditional updates or locking mechanisms are truly atomic.

### Guaranteeing Atomicity in the Database

In SQL, a common approach is a conditional update combined with checking affected row counts:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

If the updated row count is `1`, the reservation succeeded. If `0`, either stock was insufficient or the SKU does not exist per system policy. The database executes the statement atomically; integration tests should run two competing transactions against the same SKU and confirm only one update succeeds.

Another option is optimistic locking with a version column:

```sql
UPDATE inventory
SET available = :newAvailable,
    version = version + 1
WHERE sku = :sku
  AND version = :expectedVersion;
```

If zero rows are updated, another transaction modified the record. The application can re-read and retry up to a limit, or return a conflict error. Tests should verify retry counts, retry limits, and the outcome under sustained conflict.

## Testing Visibility and State Publication

Sometimes the issue is not two threads writing simultaneously, but a reading thread failing to see a published update. The Java Memory Model defines *happens-before* relationships through mechanisms like locks, `volatile`, `Thread.start/join`, `CountDownLatch`, `Future.get`, and other synchronization primitives.

For example, if one thread initializes data and then counts down a latch, the thread awaiting that latch can observe changes made prior to `countDown`. This is one reason to use latches/futures instead of polling a plain variable in a loop.

Do not write visibility tests by spinning in `while (!ready) {}` on a non-volatile variable. The test can hang or depend on JVM optimizations. When publication needs protection, use the proper primitive in the design and test behavior through that synchronized API.

## Testing Deadlocks and Lock Ordering

Deadlocks can occur when two tasks acquire locks in opposite orders:

- Thread A holds lock X and waits for lock Y.
- Thread B holds lock Y and waits for lock X.

One way to reduce risk is defining a global ordering when acquiring multiple locks, or designing so multiple locks need not be held simultaneously. If multiple resources must be locked, ordering should be consistent by a clear criterion.

In tests, do not use sleep to guess deadlocks. Submit tasks to an executor, wait on `Future.get` with a finite timeout, and if it times out, collect thread dumps/logs to investigate. A timeout test only detects that an operation did not finish within the bound; it does not by itself prove deadlock rather than slow I/O or starvation.

Example bounded-wait structure:

```java
Future<?> task = executor.submit(() -> service.performOperation());

assertTimeoutPreemptively(
        java.time.Duration.ofSeconds(2),
        () -> task.get(2, TimeUnit.SECONDS)
);
```

`assertTimeoutPreemptively` executes the check on a separate thread and may not be compatible with certain transactions, thread-locals, or frameworks binding context to threads. In many cases, `Future.get(timeout, unit)` directly is a better fit because it waits on the submitted task itself and propagates exceptions back to the test. Either way, close the executor in `finally`.

## Resource Contention Between Tests

Flaky tests are not always caused by production code. Two tests may mutate the same external resource concurrently:

- Both calling `System.setProperty` or changing the default locale/timezone.
- Both writing `build/output/report.json`.
- Both starting servers on a fixed port.
- Both deleting data inside one database schema.
- Both sharing one sandbox account or one queue.
- Both mutating a singleton or static cache.

Prefer **isolation** over global locking:

| Resource | Isolation approach to consider |
|---|---|
| Files/directories | `@TempDir` or a unique directory per test. |
| Network ports | Bind dynamically (port 0), keeping the socket/server open throughout the test. |
| Database | Separate schema/database/container or unique data IDs; clean up by ownership. |
| Queue/topic | Test-specific names or separate consumer groups. |
| System property/locale | Save previous value, set temporarily, and restore in `finally`; lock if parallel tests cannot isolate. |
| Singleton/cache | Create isolated instances or provide controlled resets in test lifecycles. |
| Sandbox accounts | Isolated identifier data, or intentional sequential tests if the provider limits accounts. |

If a resource cannot be isolated, lock at the smallest possible scope and document why serialization is necessary. Locking the entire suite slows CI and masks design issues.

### Using `@TempDir` for Per-Test Files

JUnit 5 provides `@TempDir` to supply a temporary directory per test or test class:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @Test
    void writesReportIntoDirectoryOwnedByThisTest(@TempDir Path directory)
            throws Exception {
        Path report = directory.resolve("report.txt");

        new ReportWriter().write(report, "ready");

        assertEquals("ready", Files.readString(report));
    }
}
```

Do not write to a hardcoded path in the project directory if multiple tests can run in parallel. An isolated temporary directory lets each test own its data while JUnit manages cleanup.

### Using Dynamic Ports for Test Servers

Avoid hardcoding fixed ports like `8089` across tests. If two tests run concurrently, only one server can bind successfully. Ask the operating system for an available port by binding port `0` and reading the actual port from the open socket. Keep the socket or server alive for the duration of the test; do not probe for a free port and close the socket before the real server binds, because another process can claim the port in that gap.

### Using `@ResourceLock` When Isolation Is Not Possible

JUnit Jupiter provides `@ResourceLock` to declare that a test needs exclusive access to a shared resource, such as a system property or default locale:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class DefaultLocaleTest {
    @Test
    @ResourceLock(value = "JVM_DEFAULT_LOCALE", mode = ResourceAccessMode.READ_WRITE)
    void temporarilyChangesDefaultLocale() {
        // Save old locale, set test locale, assert behavior,
        // and restore old locale in finally.
    }
}
```

`@ResourceLock` only coordinates tests declaring the same resource name within the same JUnit runner execution. It does not lock other processes, tests outside JUnit, or running applications. Global state must still be restored even if the test fails.

## Test Doubles for Shared State and Resources

Choose test doubles based on your goal:

- **Stub:** returns controlled responses, e.g., repository reports one unit left in stock.
- **Fake:** simulates a realistic enough mechanism in memory, e.g., an inventory repository with an atomic reserve operation.
- **Recording spy:** captures invocations and arguments, e.g., worker ACKed a message exactly once.
- **Mock:** verifies a meaningful interaction at a boundary, e.g., does not send a capture command when the order is invalid.

Do not use mocks to simulate every internal synchronization detail. If a test must verify that helper A is called before helper B, the test may be coupled to implementation. Identify which interactions belong to the contract and introduce seams there.

For concurrency, a fake must have synchronization properties matching the contract it claims to simulate. An unsynchronized `HashMap` fake cannot be treated as a faithful stand-in for a repository with atomic operations. Conversely, if a fake uses `synchronized` while the production adapter lacks equivalent guarantees, green service tests do not prove production is safe. Test the adapter against the real database or resource at the integration level.

## Testing Idempotency When Workers May Execute Duplicates

In asynchronous systems, message brokers can frequently redeliver a message when a consumer finishes processing before ACKing, or when connections drop. Therefore, "each message is delivered only once" is rarely a safe assumption. What matters is that business side effects are idempotent or guarded by a processing key.

For example, a consumer receives `PaymentCaptured` and records the payment. If the same message is delivered twice, the collected amount must not be added twice. You can persist the processed `messageId` alongside the business change in the same transaction, or use a unique constraint to allow recording only once.

Tests should verify:

- Delivering the same message twice does not create two business transactions.
- Two workers processing the same message concurrently do not bypass the deduplication guard.
- If processing fails midway, retries can resume without leaving half-written state.
- ACKs happen only after required outcomes have been committed per contract.

A unit test with a fake idempotency store can verify consumer logic. An integration test with a real database must verify the unique constraint or transaction protecting concurrent execution.

## Testing Multiple Schedules and Limitations of Stress Tests

Running a concurrency test once does not cover all interleavings. Some bugs only show up with more workers, higher load, or rare contention timings. Strategies you can use include:

- Repeatedly running a concurrency test with varying seeds or worker counts.
- Varying launch orders and synchronization points.
- Running tests under parallel configurations matching CI.
- Generating substantial load in dedicated stress tests.
- Using specialized tools like OpenJDK jcstress to explore low-level memory-model behaviors.
- Using integration tests to verify transactions, unique constraints, and database locks.

Stress tests increase the chance of finding bugs, but do not replace a reproducible regression test. Once you find a failing schedule or input, turn it into a small test using latches/barriers, fixed seeds, or concrete data. Do not put huge iteration loops into every unit test, as that slows the feedback loop and still does not prove full schedule coverage.

## Managing Task and Executor Lifecycles in Tests

A test that creates threads or executors is responsible for terminating them. If a test finishes while workers keep running, those workers may mutate data as the next test starts, making failures hard to trace.

Principles:

- Create executors within the test scope or a fixture with a clear lifecycle.
- Use `try/finally` to call `shutdownNow()` or an appropriate shutdown method.
- Wait on `awaitTermination` with a finite timeout.
- Collect results via `Future.get` so no exceptions are silently lost.
- Do not swallow `InterruptedException`; restore the interrupt flag when translating to an error.
- Ensure latches are released in `finally` so workers do not remain stuck if an earlier assertion fails.
- Never share a shut-down executor across tests.

If tasks need to finish naturally before closing the executor, call `shutdown()` and wait; use `shutdownNow()` only when cancelling or on timeout. Task cancellation is best effort: inner code must respond to interrupts or provide its own stop mechanism.

## TDD Workflow for Shared State and Resource Contention

1. **State the invariant.** Write down what must hold when multiple tasks operate together, e.g., only one request may reserve the final unit of stock.
2. **Identify state/resource boundaries.** Does the data live in an object, cache, database, file, queue, or external service? Who owns it and who may mutate it?
3. **Select interleavings to test.** Identify read, check, write, or cleanup points where tasks may interleave.
4. **Design synchronization seams.** Use latches, barriers, fakes, or meaningful ports to steer the test; avoid arbitrary hooks and never use sleep.
5. **Write the test first.** Create two or more tasks, launch under control, collect outcomes via Futures, and assert the final invariant.
6. **Confirm a meaningful Red.** The test fails because the business outcome violates the invariant, not due to random timeouts, unclosed executors, or broken setup.
7. **Implement the protection mechanism.** Atomic operations, locks, concurrent collections, transactions, optimistic versioning, unique constraints, or resource isolation depending on the boundary.
8. **Run Green and refactor.** Preserve the invariant; separate synchronization concerns from business logic where appropriate.
9. **Check both test doubles and real adapters.** Fakes verify coordination logic; integration tests verify synchronization in the database, filesystem, or broker.
10. **Run under CI conditions.** Run standalone, in the full suite, and in parallel; verify timeouts, cleanup, and failure logs.
11. **Keep a regression test.** Preserve the failing interleaving or input so the bug does not return.

```mermaid
flowchart TD
    A[Choose business invariant] --> B[Identify shared state and resources]
    B --> C[Select interleaving points to control]
    C --> D[Write test with latch/barrier and timeout]
    D --> E[Red: detect invariant violation]
    E --> F[Add atomicity, lock, transaction, or isolation]
    F --> G[Green: invariant holds]
    G --> H[Refactor and verify cleanup]
    H --> I[Unit tests, integration tests, and parallel runs]
    I --> J[Keep reproducible regression test]
```

## Common Mistakes

- **Using `sleep` to wait for threads:** results depend on machine speed and CI load. Synchronize with latches, barriers, or Futures with timeouts.
- **Just spawning two threads and hoping a race occurs:** the schedule may never create contention. Control interleaving points and assert invariants.
- **Locking individual calls without locking the whole operation:** read-check-write can still interleave in between. Place atomic operations at the right boundary.
- **Using non-thread-safe fakes:** tests fail to reflect the repository contract. Fakes must model the exact properties under test.
- **Testing only fakes without real database tests:** misses transactions, isolation levels, or unique constraints. Add integration tests at storage boundaries.
- **Ignoring worker exceptions:** unread Futures or swallowed exceptions create false greens. Call `get` and assert results.
- **Failing to close executors or release latches:** surviving threads pollute later tests. Use `finally` and timeouts.
- **Using hardcoded resource names:** parallel tests overwrite or bind-collide. Allocate isolated resources or declare locks.
- **Locking the entire suite to dodge races:** hides isolation bugs and slows CI. Lock only un-isolatable resources at the smallest scope.
- **Assuming a timeout proves deadlock:** tasks might merely be slow or starved. Collect thread dumps and inspect wait cycles.
- **Substituting stress tests for regression tests:** running many iterations does not guarantee reproducing a bug. Capture failing inputs and schedules as stable tests.
- **Assuming messages are delivered once:** retries or redeliveries can duplicate side effects. Design idempotency and test concurrent execution.

## Concurrency Test Review Checklist

- [ ] Does the test state the business invariant that must hold across multiple tasks?
- [ ] Are shared state and shared resources identified with clear ownership and lifecycles?
- [ ] Does the test control synchronization points using latches/barriers/Futures instead of `sleep`?
- [ ] Do all wait operations have finite timeouts and helpful failure messages?
- [ ] Are exceptions from workers propagated and asserted?
- [ ] Are executors, latches, sockets, files, transactions, and other resources cleaned up even on test failure?
- [ ] Is the test independent of execution order and data left behind by other tests?
- [ ] Are data, files, schemas, queues, and ports isolated or explicitly locked?
- [ ] Are read-check-write sequences protected atomically at the proper boundary?
- [ ] Do test doubles accurately model the synchronization properties required by the contract?
- [ ] Are there integration tests for transactions, locking, or real resources when needed?
- [ ] Is idempotency tested if tasks can be redelivered or executed multiple times?
- [ ] Are tests run individually, in the full suite, and under parallel execution matching CI?
- [ ] Are failing schedules or inputs preserved as reproducible regression tests?

Testing shared state and resource contention starts from invariants, then controls how tasks meet at critical checkpoints. Latches, barriers, and Futures synchronize tests on events instead of guessed timing; atomic operations, locks, transactions, and resource isolation guard data at the right boundaries. When test doubles faithfully model the contract and integration tests validate real mechanisms, the Red–Green–Refactor loop can catch concurrency bugs with much more dependable feedback.
