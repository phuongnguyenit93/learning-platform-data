# Immutable Dependencies vs. Mutable-State Dependencies

In the **Concurrency and Asynchrony** chapter of the **Dependency Injection (DI)** module, a question often overlooked when designing constructor injection is: **how many threads or tasks will use the injected dependency, and does it hold mutable state itself?**

Two objects can share the same interface and both be injected into a service, yet differ vastly in sharing safety:

- A `TaxPolicy` with fixed, immutable configuration can be used by many threads without locking, provided its operations do not access external mutable state.
- A `Counter` with an `int count` field incremented concurrently by multiple threads can lose updates.
- A `CartSession` holding a mutable list of items can be completely valid if **each task owns a separate instance** and does not share it across threads.
- An `ExecutorService` is infrastructure with a lifecycle: it may be used by multiple consumers under a contract, but you must define who creates it, who stops accepting work, and who closes it.

**Dependency Injection (DI) and Inversion of Control (IoC)** separate *using* dependencies from *creating and wiring* them. However, merely passing an interface via a constructor **does not make a dependency immutable or thread-safe**. The **composition root** still has to choose the implementation, sharing range (*scope*), safe initialization, and resource owner. This lesson practices in plain Java before examining DI containers.

## 1. Distinguishing immutable, stateful, and thread-safe objects

| Dependency type | Example | Has mutable state? | Shareable across threads? |
| --- | --- | --- | --- |
| **Truly immutable** | Policy with `final` fields holding immutable values | Not after construction | Usually yes, if safely published and not using unprotected mutable collaborators |
| **Stateless** | Validator computing strictly from inputs | Holds no per-call state | Usually yes, if called dependencies are also suitable |
| **Mutable but thread-safe** | `AtomicInteger`, properly synchronized cache | Yes | Yes, within the bounds of its thread-safety contract |
| **Mutable, not thread-safe** | Standard `ArrayList`, `HashMap`, custom session | Yes | Should not be shared for concurrent access without synchronization measures |
| **Task/request-scoped stateful** | Shopping cart, transaction context, request accumulator | Yes | Should be created and used within the task/request scope per contract |
| **Holds closeable resources** | Connection pool, file writer, HTTP client | Possibly | Must check both thread safety **and** lifecycle; do not infer from the interface alone |

Three concepts must be separated:

1. **Immutability:** an object's observable state does not change after construction.
2. **Thread safety:** correct behavior per contract when accessed by multiple threads under supported conditions.
3. **Scope and ownership:** who uses the instance, for how long, and who is responsible for closing resources.

Immutability is a powerful way to achieve safe sharing, though **not the only way**. A counter using `AtomicInteger` is still mutable yet has atomic increment operations. Conversely, an object with only `final` fields can still **not be immutable** if a field points to a mutable list.

### 1.1. `final` does not mean the whole object is immutable

```java
final class UnsafeConfig {
    private final java.util.List<String> endpoints;

    UnsafeConfig(java.util.List<String> endpoints) {
        this.endpoints = endpoints; // Retains a list that can be modified externally.
    }

    java.util.List<String> endpoints() {
        return endpoints; // Returns the mutable list directly.
    }
}
```

Even though the field is `final`, the caller can still modify the list:

```java
var source = new java.util.ArrayList<String>();
source.add("server-a");

var config = new UnsafeConfig(source);
source.add("server-b"); // config now observes changed state.
```

To create a snapshot that cannot be added to or removed from via the list API, you can copy it:

```java
final class EndpointConfig {
    private final java.util.List<String> endpoints;

    EndpointConfig(java.util.List<String> source) {
        this.endpoints = java.util.List.copyOf(source);
    }

    java.util.List<String> endpoints() {
        return endpoints;
    }
}
```

`List.copyOf` is a **shallow copy**: elements inside the list must also be immutable, or have their own copying policy, if you want the entire data graph immutable. With `String`, elements are inherently immutable, so this example works safely.

### 1.2. Thread-safe does not mean all compound operations are atomic

`ConcurrentHashMap` supports concurrent access per its contract, yet a **check-then-update** sequence can still need a dedicated atomic operation:

```java
// Insufficient to guarantee "insert only if absent" atomically:
if (!map.containsKey(key)) {
    map.put(key, value);
}

// Clear way to express conditional atomic insert for a single key:
map.putIfAbsent(key, value);
```

Similarly, `AtomicInteger.incrementAndGet()` increments a counter atomically, yet **does not** turn a "check quota → write database → send notification" flow into a transaction. Invariants spanning multiple objects or systems still require appropriate synchronization, transactions, or idempotency design.

## 2. DI decides sharing scope, not state protection

A constructor like this only expresses **dependency needs**:

```java
final class CheckoutService {
    private final PricePolicy pricing;
    private final CartFactory carts;

    CheckoutService(PricePolicy pricing, CartFactory carts) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
        this.carts = java.util.Objects.requireNonNull(carts);
    }
}
```

It does not tell you whether `PricePolicy` is shared or newly created, or whether `CartFactory` is safe when two threads call `open()` concurrently. Those decisions live at the **composition root** or in DI container configuration.

A suitable design for multiple tasks looks like:

```mermaid
flowchart TD
    Root["Composition root"]
    Service["CheckoutService<br/>shared"]
    Policy["ImmutablePricePolicy<br/>shared"]
    Factory["CartFactory<br/>safe for parallel creation"]
    Metrics["CompletionMetrics<br/>AtomicInteger"]
    Executor["ExecutorService<br/>owned by root"]
    TaskA["Task A"]
    TaskB["Task B"]
    CartA["CartSession A<br/>mutable, isolated"]
    CartB["CartSession B<br/>mutable, isolated"]

    Root -->|"creates and injects"| Service
    Service -->|"final field"| Policy
    Service -->|"final field"| Factory
    Service -->|"final field"| Metrics
    Service -->|"final field"| Executor
    Executor -->|"runs"| TaskA
    Executor -->|"runs"| TaskB
    TaskA -->|"created from factory"| CartA
    TaskB -->|"created from factory"| CartB
    TaskA -->|"safely shared"| Policy
    TaskB -->|"safely shared"| Policy
```

Here:

- `CheckoutService` holds dependencies **designed for concurrent use**.
- `ImmutablePricePolicy` can be shared if its configuration is immutable and safely published.
- `CartFactory` is shared, yet **each `open()` creates a new `CartSession`**.
- Each mutable session is used within **a single task**; no locking is needed on every item addition.
- `CompletionMetrics` uses an atomic counter for state that genuinely needs sharing.
- `ExecutorService` is an injected infrastructure dependency; **the root owns it**, and the service never arbitrarily calls `shutdown()`.

**Important:** A service instance can be used concurrently without mutable fields of its own. Yet the service's safety still depends on **the dependencies it holds** and how it uses them.

## 3. Java Memory Model: shared objects must be safely published

*Safe publication* is passing a reference to an object to another thread through a mechanism that guarantees visibility of its initialized state.

The following example is not a reliable safe publication mechanism:

```java
// Illustrates the problem; do not use as a pattern in multithreaded programs.
static SomeService shared;

void create() {
    shared = new SomeService(...);
}

// Another thread reads shared without proper synchronization.
```

The Java Memory Model defines **happens-before** relationships to establish when writes by one thread are visible to another. Common publication approaches with proper guarantees include:

- Placing the object into a synchronized construct, lock, or `volatile` variable per Java Memory Model rules.
- Using thread-safe `java.util.concurrent` mechanisms such as executors and blocking queues according to their contracts.
- Completing initialization before supplying the object via a configuration/container that provides safe publication.
- Using `final` for properly initialized immutable state; **never let `this` escape before the constructor finishes**.

`final` fields provide important visibility guarantees for values assigned in the constructor, yet cannot fix unsynchronized mutation of a mutable collection's contents afterward. `volatile` supports visibility and ordering of appropriate operations; it **does not make `count++` atomic**.

In the main example, the composition root constructs `CheckoutService` and submits tasks using `ExecutorService`. Synchronization mechanisms in the executor and `CompletableFuture` establish safe handoff of work/results across threads per Java's concurrency contracts. Any shared mutable state still requires its own protection policy.

## 4. Plain Java example: immutable policy, isolated mutable sessions, atomic metrics

Create `ConcurrentDiDemo.java`. The example runs on **JDK 11 or later** with no DI container required. It processes two quotes using a two-worker executor and verifies:

1. The same immutable pricing configuration is shared.
2. Each task receives a different `CartSession`.
3. The success counter is updated via `AtomicInteger`.
4. Sessions are closed even when a task throws an error.
5. `CompletableFuture` propagates results or errors back to the caller.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentDiDemo {

    // Immutable dependency: holds only a validated value.
    static final class PricePolicy {
        private final long taxBasisPoints;

        PricePolicy(long taxBasisPoints) {
            if (taxBasisPoints < 0 || taxBasisPoints > 10_000) {
                throw new IllegalArgumentException("Invalid tax rate");
            }
            this.taxBasisPoints = taxBasisPoints;
        }

        long total(long subtotalCents) {
            if (subtotalCents < 0) {
                throw new IllegalArgumentException("Negative subtotal");
            }
            long tax = Math.multiplyExact(
                    subtotalCents, taxBasisPoints) / 10_000;
            return Math.addExact(subtotalCents, tax);
        }
    }

    // Mutable session, NOT thread-safe. Use within one task only.
    static final class CartSession implements AutoCloseable {
        private final List<Long> amounts = new ArrayList<>();
        private boolean closed;
        private int closeCalls;

        void add(long amountCents) {
            ensureOpen();
            if (amountCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            amounts.add(amountCents);
        }

        long subtotal() {
            ensureOpen();
            long result = 0;
            for (long amount : amounts) {
                result = Math.addExact(result, amount);
            }
            return result;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("Cart is closed");
            }
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                closeCalls++;
                amounts.clear();
            }
        }

        boolean isClosed() {
            return closed;
        }

        int closeCount() {
            return closeCalls;
        }
    }

    // Factory port so the service does not hardcode session construction.
    interface CartFactory {
        CartSession open();
    }

    // Shareable factory: queue and counter support concurrent access.
    static final class TrackingCartFactory implements CartFactory {
        private final Queue<CartSession> created =
                new ConcurrentLinkedQueue<>();
        private final AtomicInteger creationCount = new AtomicInteger();

        @Override
        public CartSession open() {
            CartSession session = new CartSession();
            created.add(session);
            creationCount.incrementAndGet();
            return session;
        }

        int createdCount() {
            return creationCount.get();
        }

        List<CartSession> snapshot() {
            return List.copyOf(created);
        }
    }

    // Mutable state with concurrency-safe increment operation.
    static final class CompletionMetrics {
        private final AtomicInteger successes = new AtomicInteger();

        void recordSuccess() {
            successes.incrementAndGet();
        }

        int successCount() {
            return successes.get();
        }
    }

    static final class CheckoutService {
        private final PricePolicy policy;
        private final CartFactory factory;
        private final CompletionMetrics metrics;
        private final Executor executor;

        CheckoutService(
                PricePolicy policy,
                CartFactory factory,
                CompletionMetrics metrics,
                Executor executor) {
            this.policy = Objects.requireNonNull(policy, "policy");
            this.factory = Objects.requireNonNull(factory, "factory");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
            this.executor = Objects.requireNonNull(executor, "executor");
        }

        CompletableFuture<Long> quoteAsync(long... amountsCents) {
            Objects.requireNonNull(amountsCents, "amountsCents");

            // Snapshot before submitting task: caller mutating the array later
            // does not change the data the task will process.
            long[] snapshot = amountsCents.clone();

            return CompletableFuture.supplyAsync(() -> {
                // Session exists only for one task; the task owns the
                // resource returned from the factory under this example's contract.
                try (CartSession cart = factory.open()) {
                    for (long amount : snapshot) {
                        cart.add(amount);
                    }

                    long total = policy.total(cart.subtotal());
                    metrics.recordSuccess();
                    return total;
                }
            }, executor);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: root owns the pool and wires dependencies.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            PricePolicy sharedPolicy = new PricePolicy(1_000); // 10%
            TrackingCartFactory factory = new TrackingCartFactory();
            CompletionMetrics metrics = new CompletionMetrics();

            CheckoutService service = new CheckoutService(
                    sharedPolicy, factory, metrics, pool);

            CompletableFuture<Long> first =
                    service.quoteAsync(10_000, 5_000);
            CompletableFuture<Long> second =
                    service.quoteAsync(2_000);

            check(first.join() == 16_500, "Wrong first quote");
            check(second.join() == 2_200, "Wrong second quote");

            List<CartSession> sessions = factory.snapshot();
            check(factory.createdCount() == 2 && sessions.size() == 2,
                    "Each task must create one cart");
            check(sessions.get(0) != sessions.get(1),
                    "Tasks must not share mutable cart");
            check(sessions.get(0).isClosed()
                            && sessions.get(1).isClosed(),
                    "Both carts must be closed");
            check(sessions.get(0).closeCount() == 1
                            && sessions.get(1).closeCount() == 1,
                    "Each cart must close exactly once");
            check(metrics.successCount() == 2,
                    "Two successful quotes expected");

            // Failure inside task must still close the session.
            boolean failedAsExpected = false;
            try {
                service.quoteAsync(-1).join();
            } catch (CompletionException error) {
                failedAsExpected =
                        error.getCause() instanceof IllegalArgumentException;
            }

            check(failedAsExpected, "Expected invalid input failure");
            check(factory.createdCount() == 3,
                    "Failure path must still create a cart");
            CartSession failedCart = factory.snapshot().get(2);
            check(failedCart.isClosed() && failedCart.closeCount() == 1,
                    "Failed task must close its cart");
            check(metrics.successCount() == 2,
                    "Failed quote must not count as success");

            System.out.println(
                    "PASS: two quotes, isolated carts, safe metrics, cleanup");
        } finally {
            // Root closes the executor after joining the required futures.
            pool.shutdown();
        }
    }
}
```

Compile and run:

```bash
javac ConcurrentDiDemo.java
java ConcurrentDiDemo
```

Expected output:

```text
PASS: two quotes, isolated carts, safe metrics, cleanup
```

**Limitation of this example:** This is simple in-memory arithmetic, not real asynchronous I/O. `CompletableFuture.supplyAsync` dispatches the computation to the injected `Executor`; the task may run on a worker thread, while the caller awaits the result via `join()` for verification. Using an executor does not automatically turn operations inside the task into non-blocking I/O.

### 4.1. Why can `PricePolicy` be shared?

`PricePolicy` has a primitive field `final long taxBasisPoints`, validated in the constructor with no mutating methods. `total` computes purely from its parameter and that immutable value; it writes to no shared state. Hence, the same instance can serve both tasks under this design.

A different policy could hold a mutable cache, call counter, or reference to an external data source. In that case, **naming a class `PricePolicy` does not guarantee thread safety**. All state used by its methods must be reviewed.

### 4.2. Why does `CartSession` not need every method synchronized?

`CartSession` contains a mutable `ArrayList` and a plain `closed` flag. It is **not a thread-safe class**. However, each task receives a new instance from `TrackingCartFactory.open()` and only that task uses it until `try-with-resources` closes it.

This is **thread confinement**: mutable state is confined to a single thread/task during its active lifetime. The factory storing references in a queue for test observation does not mean other tasks concurrently mutate that session. The test only inspects the sessions after the futures have completed.

If `CartSession` were turned into a shared dependency in a singleton `CheckoutService`, two tasks could add elements to the same list and mix data across two requests. In that situation, the scope or synchronization would have to be redesigned; keeping sessions per operation is better when it matches the domain.

### 4.3. Why must the factory be safe for concurrent calls?

Multiple tasks can call `factory.open()` concurrently. If the factory used a plain shared `ArrayList` without synchronization to record created instances, the tracking code itself could cause a data race.

The example uses:

- `ConcurrentLinkedQueue` to store newly created references from multiple workers.
- `AtomicInteger` to count created instances.
- No sharing of mutable internals inside each `CartSession` across tasks.

This design serves simulation and testing. In real production code, a factory might simply create objects without retaining a list of every instance; holding the entire list forever could cause unwanted memory growth.

### 4.4. Why copy input data before submitting the task?

Consider a call like:

```java
long[] input = {10_000};
CompletableFuture<Long> future = service.quoteAsync(input);
input[0] = 1; // Caller modifies the array after submitting the task.
```

If the task uses the `input` array itself, the result depends on **when the worker thread reads the data**. That is a form of sharing mutable data across an asynchronous boundary.

The `quoteAsync` method calls `amountsCents.clone()` before submitting the task. Because the elements are primitive `long`s, this copy completely isolates the values used. For arrays containing mutable objects, `clone()` only copies the array of references and does not automatically deep-copy the objects inside.

## 5. Testing asynchrony deterministically

Do not rely on `Thread.sleep(100)` and guess which task ran first. Such tests depend on CPU load and are flaky. Because `CheckoutService` receives `Executor` via constructor, we can use a **controllable executor in tests**.

Create `ConcurrentDiTest.java` in the same directory:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

public class ConcurrentDiTest {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void testInputSnapshotAndLifecycle() {
        List<Runnable> pending = new ArrayList<>();

        // This Executor HOLDS tasks instead of running them immediately.
        Executor paused = pending::add;
        var factory = new ConcurrentDiDemo.TrackingCartFactory();
        var metrics = new ConcurrentDiDemo.CompletionMetrics();

        var service = new ConcurrentDiDemo.CheckoutService(
                new ConcurrentDiDemo.PricePolicy(1_000),
                factory, metrics, paused);

        long[] input = {10_000};
        CompletableFuture<Long> future = service.quoteAsync(input);

        check(pending.size() == 1 && !future.isDone(),
                "Task must be queued but not yet executed");
        check(factory.createdCount() == 0,
                "Cart must not be created before task starts");

        input[0] = -99; // Mutate after submitting the task.
        pending.remove(0).run();

        check(future.join() == 11_000,
                "Task must use a copied input snapshot");
        check(factory.createdCount() == 1,
                "One task should create one cart");
        check(metrics.successCount() == 1,
                "Successful task should increment metrics");

        var cart = factory.snapshot().get(0);
        check(cart.isClosed() && cart.closeCount() == 1,
                "Cart should close after task completes");
    }

    static void testFailureStillClosesSession() {
        // Executor runs the task immediately on the calling thread for deterministic testing.
        Executor direct = Runnable::run;
        var factory = new ConcurrentDiDemo.TrackingCartFactory();
        var metrics = new ConcurrentDiDemo.CompletionMetrics();
        var service = new ConcurrentDiDemo.CheckoutService(
                new ConcurrentDiDemo.PricePolicy(1_000),
                factory, metrics, direct);

        boolean rejected = false;
        try {
            service.quoteAsync(-1).join();
        } catch (CompletionException error) {
            rejected = error.getCause() instanceof IllegalArgumentException;
        }

        check(rejected, "Expected input error from async task");
        check(factory.createdCount() == 1,
                "Failed task still opens a cart");
        check(metrics.successCount() == 0,
                "Failure must not count as success");

        var failedCart = factory.snapshot().get(0);
        check(failedCart.isClosed() && failedCart.closeCount() == 1,
                "Failed task must close resource once");
    }

    public static void main(String[] args) {
        testInputSnapshotAndLifecycle();
        testFailureStillClosesSession();
        System.out.println("PASS: snapshot and async cleanup");
    }
}
```

Run:

```bash
javac ConcurrentDiDemo.java ConcurrentDiTest.java
java ConcurrentDiTest
```

Expected output:

```text
PASS: snapshot and async cleanup
```

In the first test, the exact sequence is:

```text
quoteAsync(input) -> capture snapshot -> queue holds Runnable
caller modifies input
test invokes Runnable.run() -> uses snapshot -> returns completed future
test verifies result, creation count, and close
```

In the second test, `Runnable::run` executes the work directly on the test thread. This is a valid `Executor` for deterministic simulation; **it does not prove the service runs on a different thread**. Separate tests with a real pool verify inter-thread interaction, and those tests should use deterministic synchronization rather than arbitrary sleep durations.

## 6. Why can a plain mutable counter go wrong?

A method:

```java
void increment() {
    count++; // Read, add, and write: not a single atomic operation.
}
```

consists of multiple logical steps. Two workers can both read `0`, both compute `1`, and both write `1`. Two increments should bring the value to `2`, yet the result can end up as `1`.

To **reliably demonstrate an execution schedule leading to a lost update**, we can use two `CountDownLatch` instances forcing both tasks to read the old value before either is permitted to write. Create `LostUpdateDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class LostUpdateDemo {
    static final class PlainCounter {
        int count;
    }

    public static void main(String[] args) throws Exception {
        PlainCounter unsafe = new PlainCounter();
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrite = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Runnable incrementFromSnapshot = () -> {
                int snapshot = unsafe.count; // Both read 0.
                bothRead.countDown();

                try {
                    allowWrite.await();
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(error);
                }

                unsafe.count = snapshot + 1; // Both write 1.
            };

            Future<?> first = executor.submit(incrementFromSnapshot);
            Future<?> second = executor.submit(incrementFromSnapshot);

            bothRead.await();       // Ensure both have read.
            allowWrite.countDown(); // Allow both to write.

            first.get();
            second.get();

            if (unsafe.count != 1) {
                throw new AssertionError("Expected a lost update");
            }

            System.out.println("Lost update: expected 2, actual 1");
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Expected output:

```text
Lost update: expected 2, actual 1
```

This is an **experiment designed to force the bug**: both workers held the read value in a local variable before writing. The latches establish synchronization so the test does not depend on whether the scheduler happens to trigger a race. Never use this `PlainCounter` pattern as a shared counter in production.

The fix for atomic increments:

```java
java.util.concurrent.atomic.AtomicInteger count =
        new java.util.concurrent.atomic.AtomicInteger();

count.incrementAndGet();
```

For state more complex than a counter, you may need `synchronized`, `ReentrantLock`, specialized concurrent structures, or a design that **does not share mutable state**. Base the choice on the invariant to preserve, not merely on the presence of multiple threads.

### Does `volatile` solve `count++`?

No. Declaring `volatile int count` satisfies certain visibility and memory-ordering requirements, yet `count++` remains a read–modify–write sequence and does not become atomic. Use `AtomicInteger.incrementAndGet()` when the goal is atomically incrementing a counter, or locking when protecting a compound invariant.

## 7. Async scope: tasks can outlive the call that spawned them

A common DI bug when adding asynchrony:

1. A request starts, and the root/request scope creates a `RequestSession`.
2. The handler spawns a task to run later and passes a reference to `RequestSession`.
3. The handler finishes, and the scope closes the session.
4. The task runs late and uses **the closed session**.

Timeline diagram:

```mermaid
sequenceDiagram
    participant Request as Request handler
    participant Scope as Request scope
    participant Pool as Executor
    participant Task as Async task

    Request->>Scope: Create session
    Request->>Pool: Submit task holding session
    Request-->>Scope: End request
    Scope->>Scope: Close session
    Pool->>Task: Start task late
    Task->>Scope: Use closed session
    Note over Task,Scope: Lifecycle error, even though reference is non-null
```

**No DI container automatically makes a closed resource valid again.** You must choose an appropriate strategy:

- Wait for the task to complete **before closing the scope**, if synchronous lifecycle handling is required.
- Convert required data into an **immutable snapshot**, then create dependencies in a new scope inside the task itself.
- Inject a **factory/provider** so each task opens its own resource and closes it upon completion, like `CartSession` in the main example.
- Use the framework's lifecycle management if it has explicit, verified **scope propagation**.

Do not assume `ThreadLocal` or request context data automatically propagates into `CompletableFuture`. Executors commonly reuse threads; values in `ThreadLocal` may be missing on the worker thread or left over from a previous task. If using `ThreadLocal` deliberately, design proper context propagation and clean up with `remove()` at task boundaries.

## 8. Who owns the executor, the future, and resources created inside a task?

In the example:

| Object | Who creates? | Who uses? | Who manages lifecycle? |
| --- | --- | --- | --- |
| Immutable `PricePolicy` | Composition root | Multiple tasks via `CheckoutService` | Root/container at application scope |
| `TrackingCartFactory` | Composition root | Multiple tasks | Root/container; factory only creates sessions |
| `CompletionMetrics` | Composition root | Multiple tasks | Root/container |
| `ExecutorService` | Composition root | `CheckoutService` submits tasks | **Root** decides `shutdown` |
| New `CartSession` from `open()` | Factory creates per task request | One task | **Task** closes via `try-with-resources` per contract |
| `CompletableFuture<Long>` | Returned by `quoteAsync` | Caller observes result | Caller decides wait, error handling, cancellation per API; does not own the pool just by holding a future |

`CheckoutService` does not call `pool.shutdown()` after each task: doing so could prevent other callers from submitting work. Conversely, the root should not close the pool or shared resources **while valid tasks are still active**.

`CompletableFuture.join()` returns the result or throws `CompletionException` when the computation fails. Here, the negative-input error occurs **inside the task**, so the caller observes it via the future; `try-with-resources` still closes the session before the future completes exceptionally. With other APIs, verify how each API handles propagating cancellation, timeouts, and interrupts.

### 8.1. Canceling a future does not necessarily stop running work

`CompletableFuture.cancel(...)` is not a general guarantee that the task body has stopped or that the thread was interrupted. If task-owned resources are in use, design **cooperative cancellation**, timeouts on I/O operations, and proper waiting for task termination.

Do not use `future.isCancelled()` as proof that all resources have been closed. To confirm cleanup, observe the task's actual completion point or lifecycle events guaranteed by the system.

### 8.2. Async tasks must not arbitrarily hold request-scoped references

What not to do:

```java
// Illustrative example: session owned by the request.
CompletableFuture.runAsync(
        () -> session.saveLater(),
        executor);

// Request ends and closes the session before the task is guaranteed to finish.
```

Replace with a pattern where the task receives **immutable data** along with a **valid factory/provider**, opens a new resource within the task's scope, and closes it itself:

```java
// Pattern illustration: types represent application-specific contracts.
final String idSnapshot = request.bookingId();

CompletableFuture.runAsync(() -> {
    try (BookingSession session = sessionFactory.open()) {
        session.save(idSnapshot);
    }
}, executor);
```

*`BookingSession`, `sessionFactory`, and `request` in this snippet are illustrative types/variables, not part of `ConcurrentDiDemo.java`.*

If transactions or consistency must be preserved between the request and the task, consider transaction boundaries, outbox, queues, and idempotency; merely opening a new session is not enough to ensure the business operation completes exactly once.

## 9. DI container scopes and stateful dependencies

A container may call a binding `singleton`, `request`, `prototype`, `transient`, or equivalent names, though exact semantics depend on the framework. Do not infer that:

- **Singleton** means immutable or thread-safe.
- **Prototype/transient** is always closed automatically by the container after each use.
- **Request-scoped** is always safe to use in a task running after the request.
- **Provider** always returns a new instance.
- **Constructor-injected** means lifecycle has already been handled properly.

For example, a singleton `CheckoutService` holding an immutable `PricePolicy` and a `CompletionMetrics` using `AtomicInteger` can be appropriate. Yet if the singleton directly holds a mutable `CartSession`, every request risks writing into the same list: a **captive dependency** or wrong scope design.

When a container injects a proxy for a short-lived dependency, `==` on the proxy may return true for the shared proxy while **not reflecting the identity of the actual target** per request. To verify scope, observe the target instances/behavior across distinct requests using mechanisms supported by the container.

Therefore, before deciding scope, ask:

1. Does the object hold mutable state?
2. Which threads/tasks can access it simultaneously?
3. Does each operation need state isolation?
4. Does the object hold resources that need closing?
5. Can any task still run after the originating scope ends?
6. If shared, are operations thread-safe and compound invariants preserved?

## 10. Concurrency testing for DI-based systems

Do not just write a stress test and claim "10,000 runs without error means it's thread-safe." Concurrency tests should expose **invariants** and control execution schedules where possible.

| Goal | Method | Limitation |
| --- | --- | --- |
| Immutability of async input data | Executor holds task, mutate data after submit, then run | Verifies snapshot, does not prove arbitrary races absent |
| Each task has its own session | Factory records identity, assert `!=` after futures complete | Does not test real infrastructure |
| Shared metrics do not lose updates | Multiple tasks + `AtomicInteger`, verify sum upon completion | Does not prove compound business logic is atomic |
| Read–modify–write race | Use `CountDownLatch` to force two tasks to read before writing | Demonstrates a racy schedule, not an exhaustive proof of all schedules |
| Cleanup when task fails | Make fake session throw, verify `closeCount` and trace | Does not cover real resource failures |
| Close after all tasks finish | Fake records `start/use/close` and synchronization barriers | Still requires shutdown checks with real I/O |
| Per-request scope | Create two scopes, compare identity and state | When container uses proxies, inspect the actual target |

A strong test suite should clearly separate:

- **Structure:** which dependencies the service receives and which objects each task receives.
- **Behavior:** tasks process isolated data without mixing state.
- **Concurrency safety:** shared operations use proper synchronization.
- **Lifecycle:** no resource is closed prematurely or leaked.
- **Errors:** exceptions propagate to callers and cleanup state remains valid.

In unit tests, use fakes or controllable executors; in integration tests, additionally verify real executor configuration, connection pools, timeouts, and external adapter contracts.

## 11. Common design mistakes

| Symptom | Common cause | Adjustment |
| --- | --- | --- |
| Singleton service holds an `ArrayList` of transactions for all requests | Mutable state unintentionally shared | Separate state into per-request/per-task sessions |
| Dependency has a `final List` field and is treated as immutable | `final` only fixes the reference | Defensive copy, use immutable elements |
| Changing `int count` to `volatile int count` to fix `count++` | Confusing visibility with atomicity | `AtomicInteger` or lock covering the invariant |
| Task retains `requestContext` after the request ends | Dependency outlives its valid scope | Snapshot data and create resources inside the task |
| Sharing a `HashMap` and calling it concurrently | No protection for mutable state | `ConcurrentHashMap` or proper confinement/synchronization |
| Closing the executor inside the service after each call | Service is not the owner of the pool | Root/container coordinates shutdown |
| Assuming `cancel` closed all resources | Confusing future state with task state | Cooperative cancellation and verified cleanup |
| Using `ThreadLocal` in a pool without clearing | Threads are reused across requests | Pass context explicitly, `remove()` on completion |
| Tests relying on `Thread.sleep` | Dependent on scheduler timing and machine load | Latches/barriers or controllable executors |
| Swallowing every exception with `Optional.empty()` in async | Turns errors into "absent" results | Preserve error semantics and causes |
| Sharing an HTTP client without checking its contract | "Singleton" does not guarantee thread safety | Read API docs, test, and check specific lifecycle |
| Factory returns a new session but caller never closes it | Unclear ownership | Clear contract, `try-with-resources` in usage scope |

Good design does not necessarily eliminate all mutable state. The essence is **placing mutable state in the right scope and using the right synchronization mechanism when it must be shared**.

## 12. Practice exercises

**Exercise 1 — Classify dependencies.** Given a service receiving an immutable `Clock`, an `AtomicInteger` counting successes, an `ArrayList<String>` collecting per-request logs, and an `ExecutorService`, classify the state, shareability, and owner of each dependency. **Hint:** `AtomicInteger` is mutable but has atomic operations; `ArrayList` should be confined to request scope if unsynchronized.

**Exercise 2 — Break sharing safety.** Modify `CheckoutService` to store a single `CartSession` in a field and use it across both tasks. Why is `CartSession` no longer thread-confined? Propose a test verifying two requests do not mix amounts and two sessions have distinct identities.

**Exercise 3 — Test the snapshot.** Remove `clone()` from `quoteAsync`. Run `ConcurrentDiTest` with the pausing executor. Which check fails, and why is mutating the array before the task runs stronger evidence than `Thread.sleep`?

**Exercise 4 — Replace faulty synchronization.** Write `volatile int successes` and increment via `successes++` across multiple tasks. Explain why `volatile` does not preserve the increment count; replace it with `AtomicInteger.incrementAndGet()`.

**Exercise 5 — Async scope.** A handler injects `RequestSession`, then submits a task running after the handler returns. Draw a timeline of the request, when the session closes, and when the task uses it. Redesign using a factory that opens a separate session inside the task.

**Exercise 6 — Test cleanup.** Modify `CartSession.add` to throw on a specific input value. Verify `close()` count still equals one. Then make `CartFactory.open` throw **before returning a session**: does the task have any resource to close, and who is responsible for cleaning up partially opened state inside the factory?

**Exercise 7 — Identity and scope.** Wire two `CheckoutService` instances sharing one immutable `PricePolicy` while each service has a different factory. Distinguish which dependencies should be `==`, which sessions should be `!=`, and when sharing is part of the contract rather than an implementation detail.

## 13. Key takeaways

**Immutable dependencies** can be shared easily across threads if safely constructed and published. **Mutable dependencies** are not inherently wrong: they can be shared with proper synchronization, or better yet confined to a single task/request when state belongs exclusively to that task.

In **DI and IoC**, services explicitly declare required collaborators via constructors; the **composition root** decides implementations, scopes, sharing, and resource ownership. Plain Java with `AtomicInteger`, `CompletableFuture`, injected executors, `CountDownLatch`, and `try-with-resources` suffices to practice key concurrency and asynchrony invariants. DI containers later automate wiring, **without replacing the responsibility for designing thread safety, context propagation, or lifecycle management**.
