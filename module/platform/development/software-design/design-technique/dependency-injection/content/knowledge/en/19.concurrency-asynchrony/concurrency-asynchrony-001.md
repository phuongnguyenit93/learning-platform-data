# DI Does Not Automatically Guarantee Thread Safety for Shared Objects

## 1. Is an object injected in multiple places automatically thread-safe?

**No.** Dependency Injection (DI) decides **who provides the reference to a dependency**, whereas *thread safety* depends on **the object's internal state, how threads access it, and the concurrency guarantees of its implementation**.

In a booking application, the composition root might create a single repository and pass the same instance to multiple services:

```java
ConfirmationStore store = new InMemoryConfirmationStore();
BookingService serviceA = new BookingService(store, notifier);
BookingService serviceB = new BookingService(store, notifier);
```

This snippet illustrates the wiring; the complete program in Section 6 defines the corresponding types.

Both services receive the same `store`, so when multiple requests execute concurrently, they can **access and mutate the same state**. Passing the repository into a constructor, annotating it `@Singleton`, or having a DI container manage it **does not automatically make its operations atomic or thread-safe**.

In the **Concurrency and Asynchrony** chapter of the **DEPENDENCY_INJECTION** module, we continue the learning goal of **Dependency Injection** and **Inversion of Control (IoC)** to separate *using a dependency* from *creating and wiring objects*, practicing **constructor injection**, **composition root**, **scope/lifecycle** management, and **testing with plain Java** before scaling up to a DI container.

> **Core principle:** DI manages object provisioning and can support scoping, but **concurrency guarantees are part of the contract and implementation**. When multiple threads can enter the same instance, prove or design the safety of that instance itself.

## 2. How do shared objects appear in an object graph?

Suppose an application has a single shared `BookingService`. The service receives two dependencies: `ConfirmationStore` and `ConfirmationNotifier`. Multiple requests invoke the same service instance:

```mermaid
flowchart TD
    R1["Request A / Thread A"]
    R2["Request B / Thread B"]
    R3["Request C / Thread C"]
    S["BookingService #1<br/>shared instance"]
    STORE["ConfirmationStore #1<br/>mutable state"]
    NOTIFIER["ConfirmationNotifier #1"]

    R1 -->|"confirm(B-101)"| S
    R2 -->|"confirm(B-101)"| S
    R3 -->|"confirm(B-202)"| S
    S -->|"field: store"| STORE
    S -->|"field: notifier"| NOTIFIER
```

This diagram should be read on two levels:

- **Object graph:** `BookingService #1` holds references to `ConfirmationStore #1` and `ConfirmationNotifier #1`. These instances are created and supplied by the composition root.
- **Execution flow:** Threads A, B, and C can concurrently pass through the methods of **the same service** and **the same store**, even if each request passes a different booking ID.

What DI helps clarify is **which objects are being shared**. What DI does not do for you is **prevent thread races** on the mutable fields or collections of those objects.

### "Same interface" does not mean "same instance"

```java
ConfirmationStore first = new InMemoryConfirmationStore();
ConfirmationStore second = new InMemoryConfirmationStore();

System.out.println(first == second); // false
```

Two variables of the same type `ConfirmationStore` point to two different objects. Some dependencies can **have separate instances yet still share a backend** (for example, two adapters using the same database), so you must not infer that `first != second` means the data is completely isolated.

Conversely, a **singleton instance** can be used by every thread concurrently. Singleton only speaks to **the number of instances within a scope/container**, not atomicity, consistency, or multithreaded capability.

## 3. Why are `final` and constructor injection not enough?

Consider a service holding a dependency via a `final` field:

```java
final class BookingService {
    private final ConfirmationStore store;

    BookingService(ConfirmationStore store) {
        this.store = java.util.Objects.requireNonNull(store, "store");
    }
}
```

`final` ensures the `store` reference cannot be reassigned to another object after the constructor. Java also provides guarantees for *final fields* when an object is properly constructed, but that does not make any **mutable state inside `store`** thread-safe.

If the store contains:

```java
private final java.util.Set<String> confirmed = new java.util.HashSet<>();
```

then the `confirmed` field is `final`, yet **`HashSet` remains mutable and is unsafe for unsynchronized concurrent updates**.

Let us distinguish:

| Property | What does it state? | Does it guarantee thread safety? |
| --- | --- | --- |
| `private final ConfirmationStore store` | The service's reference cannot be reassigned. | **No** regarding the store's state. |
| `private final HashSet<String> ids` | The collection reference does not change. | **No**; elements and internal structure of the set still change. |
| Truly *immutable* object | Observable state does not change after proper construction. | Usually very favorable for sharing, though internal dependencies and how the instance is published must still be examined. |
| `volatile int count` | Visibility and appropriate ordering guarantees for that variable. | **No**, it does not turn `count++` into an atomic increment. |
| `AtomicInteger.incrementAndGet()` | An atomic increment/read operation on the value. | **Yes** for that operation; does not automatically guarantee invariants spanning other variables. |
| `ConcurrentHashMap.newKeySet().add(id)` | Key addition implemented safely for concurrent use. | **Yes** for the add operation; does not solve business transactions outside the set. |

**Safe publication** of an object and **safety of operations after publication** are two different concerns. Constructor injection and `final` fields can help create objects with clear invariants, but subsequent operations on mutable state still require appropriate synchronization mechanisms.

## 4. Race condition: "check-then-act" is not an atomic operation

Suppose the repository must record a new confirmation and return `true` only the first time:

```java
// UNSAFE when multiple threads process the same ID concurrently.
boolean markConfirmed(String id) {
    if (confirmed.contains(id)) {
        return false;
    }
    confirmed.add(id);
    return true;
}
```

Even if each individual `contains` and `add` call were invoked on a concurrency-capable collection, **the "check-then-add" pair can still fail to be atomic as a single step**.

A possible execution schedule is:

| Time | Thread A | Thread B | State |
| --- | --- | --- | --- |
| T1 | `contains("B-101") -> false` | | ID not present yet |
| T2 | | `contains("B-101") -> false` | ID not present yet |
| T3 | `add("B-101")` | | ID added |
| T4 | | `add("B-101")` | Set still holds one element if it handles duplicates properly |
| T5 | `return true` | `return true` | **Both requests think they are the first** |

If the service sends a notification upon receiving `true`, two requests may **send two notifications**. The issue here is not only whether the collection itself gets corrupted, but also **the atomicity of the business decision**.

### Improving the store boundary

If the contract is "return `true` if and only if the ID is added to the set for the first time," we can directly return the atomic result of a concurrent structure:

```java
private final java.util.Set<String> confirmed =
        java.util.concurrent.ConcurrentHashMap.newKeySet();

boolean markConfirmed(String id) {
    return confirmed.add(id);
}
```

`add(id)` both performs the insertion and reports **whether that call added a new element**. With concurrent calls for the same ID, in this set model only one call wins the `true` result; the remaining calls return `false`.

**Important:** In a real system, a booking may have to **exist before confirmation**, require status checks, transactions, version constraints, and accompanying side effects. In that case, a set is not enough to model the business logic. You can use a conditional atomic database statement, an appropriate transaction, or a store operation with explicit semantics such as `confirmIfNew(id)`. The concurrency mechanism must protect **all required invariants**, not just a single `add` call.

## 5. Commonly considered concurrency solutions

No single concurrency tool fits every dependency. Choose based on **state characteristics** and the **contract**:

| Option | Fits when | Considerations |
| --- | --- | --- |
| **Immutable state** | Configuration, policies, rarely changing catalogs. | Publish safely; nested objects must also be immutable or explicitly managed. |
| **No per-request state** | The service only coordinates via method parameters and safe dependencies. | Dependencies can still be mutable and shared; a "stateless service" does not prove the whole graph is safe. |
| **`synchronized` / locks** | Protecting a group of state operations within a single process. | Lock scope, contention/deadlock risks; does not protect across multiple processes. |
| **Atomic variables** | Counters, flags, simple atomic read/write/update operations. | Insufficient for multi-variable invariants or multi-resource transactions. |
| **Concurrent collections** | Multiple threads updating a data structure using API-guaranteed operations. | Multi-step "read-then-write" sequences can still race; use suitable atomic APIs like `putIfAbsent`. |
| **Thread confinement / request scope** | State belongs solely to one request or one worker. | Do not pass request references into singletons or share them via uncontrolled callbacks. |
| **Queue / actor / single state-owning thread** | Serializing operations on specific state. | Throughput, backpressure, error handling, and worker shutdown. |
| **Database transactions/constraints** | Multiple processes/instances modifying shared data concurrently. | Isolation levels, conflicts/retries, unique constraints, and storage guarantees. |

**Do not default to wrapping the entire `BookingService.confirm(...)` in `synchronized` as a final solution.** It can serialize calls through **one service instance in one JVM**, but it does not protect when multiple service instances or application nodes write to the database concurrently. It can also hold the lock too long during network I/O.

Instead of arbitrarily synchronizing in the consumer, identify **who owns the invariant** and place the atomic operation at the layer capable of protecting that invariant—a repository, a transaction boundary, a domain aggregate, or a coordinating service with an explicit policy.

## 6. Plain Java example: shared service, shared store, and safe operations

This program intentionally wires **a single shared `BookingService` instance** for multiple tasks running in an `ExecutorService`. Each task confirms **the same booking ID**. The store uses `ConcurrentHashMap.newKeySet()` so that only one call counts as the first confirmation, while the notifier uses `ConcurrentLinkedQueue` to record results concurrently and safely.

Save the **entire** snippet below into `Main.java`. Requires **JDK 11 or later**, with no Spring, DI container, or external libraries needed.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class Main {
    interface ConfirmationStore {
        // true only when the ID is recorded for the first time; false if already recorded.
        boolean markConfirmed(String bookingId);
    }

    interface ConfirmationNotifier {
        void send(String bookingId);
    }

    // Safe adapter for the ID-set semantics in this lesson.
    static final class ConcurrentConfirmationStore
            implements ConfirmationStore {
        private final Set<String> confirmed =
                ConcurrentHashMap.newKeySet();

        @Override
        public boolean markConfirmed(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Invalid bookingId");
            }
            return confirmed.add(bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    // Each send is recorded into a thread-safe queue when called by multiple threads.
    static final class RecordingNotifier implements ConfirmationNotifier {
        private final Queue<String> sentIds = new ConcurrentLinkedQueue<>();

        @Override
        public void send(String bookingId) {
            sentIds.add(bookingId);
        }

        int count() {
            return sentIds.size();
        }

        boolean contains(String bookingId) {
            return sentIds.contains(bookingId);
        }
    }

    // Consumer does not create the store, notifier, or executor itself.
    static final class BookingService {
        private final ConfirmationStore store;
        private final ConfirmationNotifier notifier;

        BookingService(ConfirmationStore store, ConfirmationNotifier notifier) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        boolean confirm(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Invalid bookingId");
            }

            boolean firstConfirmation = store.markConfirmed(bookingId);
            if (firstConfirmation) {
                notifier.send(bookingId);
            }
            return firstConfirmation;
        }
    }

    // Test helper for running multiple threads concurrently through the SAME service.
    static int confirmConcurrently(BookingService service, int participants)
            throws Exception {
        if (participants <= 0) {
            throw new IllegalArgumentException("participants must be > 0");
        }

        ExecutorService executor = Executors.newFixedThreadPool(participants);
        CountDownLatch ready = new CountDownLatch(participants);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();

        try {
            for (int i = 0; i < participants; i++) {
                results.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return service.confirm("B-101");
                }));
            }

            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers not ready");
            }

            // Release workers simultaneously to create contention on the store.
            start.countDown();
            int firstConfirmations = 0;
            for (Future<Boolean> future : results) {
                if (future.get(10, TimeUnit.SECONDS)) {
                    firstConfirmations++;
                }
            }
            return firstConfirmations;
        } finally {
            // Even if readiness wait fails, do not leave workers blocked on the latch forever.
            start.countDown();
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        // COMPOSITION ROOT: creates and supplies shared dependencies.
        ConcurrentConfirmationStore store =
                new ConcurrentConfirmationStore();
        RecordingNotifier notifier = new RecordingNotifier();
        BookingService service = new BookingService(store, notifier);

        int firstConfirmations = confirmConcurrently(service, 8);

        if (firstConfirmations != 1
                || notifier.count() != 1
                || !store.isConfirmed("B-101")) {
            throw new AssertionError("Single-confirmation contract violated");
        }

        // Calling again with the same ID does not create a new confirmation.
        boolean repeated = service.confirm("B-101");

        System.out.println("Calls returning true: " + firstConfirmations);
        System.out.println("Repeated call returned true? " + repeated);
        System.out.println("Notification count: " + notifier.count());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Calls returning true: 1
Repeated call returned true? false
Notification count: 1
```

### Where is the key takeaway?

- **Composition root** creates `ConcurrentConfirmationStore`, `RecordingNotifier`, and `BookingService`, and supplies them via constructors. That is the **DI** part.
- **`ExecutorService`** lets multiple threads call the **same service**. That is the **concurrency** scenario.
- **`ConcurrentHashMap.newKeySet().add(...)`** has a concurrency-safe insertion operation. This protects the example's **confirm-once invariant**.
- **`ConcurrentLinkedQueue`** lets the recorder capture deliveries without an unsynchronized shared mutable `ArrayList`.
- **`CountDownLatch`** increases the chance that tasks enter the processing section around the same time, but it is **not proof of every possible interleaving**.
- **`Future.get(...)`** lets the main thread wait for results and observe exceptions from tasks; do not just submit tasks and draw conclusions from incomplete logs.

The test here uses a notifier that **does not fail**. Therefore, one call returning `true` leads to one entry in the queue. **If a real notifier throws an exception after the store has already confirmed**, another call may receive `false` and **never resend**. DI and a concurrent set **do not guarantee exactly-once notification delivery** in distributed systems. You need retries, idempotency, an outbox, or an appropriate recovery mechanism depending on requirements.

### Why not use `HashSet` in this multithreaded code?

`HashSet` provides no safety guarantees for multiple threads concurrently calling `add` or `contains` while updates occur. Even if a single run appears to work, that is only one lucky schedule; races or inconsistent state may still exist.

Switching to a concurrent set **satisfies the necessary condition for this example**; it does not mean every piece of logic using a set is automatically safe. If rewritten as `if (!set.contains(id)) { set.add(id); send(...); }`, the check + add pair can still cause duplicate sends because it is not synchronized into an atomic decision.

## 7. Controlled demonstration: `volatile` does not make increment atomic

To clearly see that **visibility differs from atomicity**, consider a counter:

```java
final class RacyCounter {
    volatile int value;

    void increment() {
        value++; // read -> add -> write: not a single atomic operation.
    }
}
```

`volatile` provides guarantees around reads/writes and cross-thread visibility, yet `value++` remains **read-modify-write**. Two threads can read the same value and write back the same result, causing a **lost update**.

You can add the class below **outside `Main`** at the bottom of the `Main.java` file from Section 6. The demo intentionally has both threads read the same value before either is allowed to write; thus a lost increment **can be observed deterministically** without relying on a race happening by chance.

```java
class VolatileCounterDemo {
    static final class Counter {
        volatile int value;
    }

    public static void main(String[] args) throws Exception {
        Counter counter = new Counter();
        java.util.concurrent.CountDownLatch bothRead =
                new java.util.concurrent.CountDownLatch(2);
        java.util.concurrent.CountDownLatch allowWrite =
                new java.util.concurrent.CountDownLatch(1);

        Runnable update = () -> {
            int observed = counter.value; // Both threads read 0.
            bothRead.countDown();
            try {
                allowWrite.await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return;
            }
            counter.value = observed + 1;
        };

        Thread first = new Thread(update);
        Thread second = new Thread(update);
        first.start();
        second.start();

        bothRead.await();      // Wait until both have finished reading.
        allowWrite.countDown();
        first.join();
        second.join();

        System.out.println("Two increments, result: " + counter.value);
    }
}
```

Run after recompiling:

```bash
javac -encoding UTF-8 Main.java
java VolatileCounterDemo
```

Output:

```text
Two increments, result: 1
```

**This is a demonstration that intentionally synchronizes the read/write schedule**, not a performance benchmark. If you use an `AtomicInteger` and each thread calls `incrementAndGet()` instead of two separate read/write steps, the result of two increments will be `2`. If using `synchronized`, you must protect the **entire** increment—do not lock only the read and unlock before writing.

## 8. Testing safety when swapping store implementations

When DI allows swapping repositories, the **concurrency contract** must also be treated as part of substitutability.

Consider two implementations:

```java
// Illustrative only, not part of the runnable code in Section 6.
final class UnsafeConfirmationStore implements ConfirmationStore {
    private final java.util.Set<String> ids = new java.util.HashSet<>();

    @Override
    public boolean markConfirmed(String id) {
        return ids.add(id);
    }
}
```

`HashSet.add` can satisfy "add once" semantics under **single-threaded** conditions, but does not guarantee correctness when multiple threads call it on the same instance. Substituting it into a singleton service can break the operational contract consumers rely on.

To add an independent behavioral check, place the following class outside `Main` in the same `Main.java` file from Section 6:

```java
class BookingConcurrencyTest {
    public static void main(String[] args) throws Exception {
        Main.ConcurrentConfirmationStore store =
                new Main.ConcurrentConfirmationStore();
        Main.RecordingNotifier notifier =
                new Main.RecordingNotifier();
        Main.BookingService service =
                new Main.BookingService(store, notifier);

        int first = Main.confirmConcurrently(service, 16);

        if (first != 1
                || notifier.count() != 1
                || !notifier.contains("B-101")) {
            throw new AssertionError(
                    "Concurrent confirmations must produce exactly one notification");
        }

        if (service.confirm("B-101")) {
            throw new AssertionError(
                    "Repeated confirmation must return false");
        }

        if (!service.confirm("B-202") || notifier.count() != 2) {
            throw new AssertionError(
                    "Independent ID must produce one more confirmation");
        }

        System.out.println("PASS: shared store has atomic confirmation");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java BookingConcurrencyTest
```

Expected output:

```text
PASS: shared store has atomic confirmation
```

This test verifies a **specific scenario** on the `ConcurrentConfirmationStore` implementation; it does not prove correctness across all CPU conditions, loads, thread counts, shutdown sequences, or multiple JVMs. A concurrency test suite can run with varying thread counts and multiple iterations to increase bug detection, but **passing tests does not replace reasoning about atomic guarantees from APIs/synchronization mechanisms**.

**Do not tweak a test to make `HashSet` "occasionally fail" and then assume that if it runs 1,000 times without error it must be thread-safe.** Safety must be designed and proven based on the implementation contract, alongside supplementary testing.

## 9. Stateless service and stateful dependencies: why inspect the entire graph?

A `BookingService` may contain no fields that change per request other than references to dependencies. We call it **stateless with respect to request data**, yet it may still depend on a **stateful** store or notifier.

| Component | Example state | Needs concurrency inspection? |
| --- | --- | --- |
| `BookingService` without storing `currentBookingId` | Only `final` dependencies. | Check contracts and concurrent calls into dependencies. |
| `ConfirmationStore` using `HashSet` | Confirmed IDs. | Yes, if shared across multiple requests. |
| `RecordingNotifier` using `ConcurrentLinkedQueue` | IDs of sent notifications. | Queue API provides appropriate guarantees, though multi-operation logic still needs review. |
| Real Email/HTTP client | Connection pool, buffers, retry state. | Depends on library thread-safety documentation and configuration. |
| Request context | User ID, correlation ID, transaction context. | Avoid mistakenly holding in a singleton; propagation must match scope. |

A very common mistake:

```java
final class UnsafeBookingService {
    // Wrong if the singleton is called by multiple requests at the same time.
    private String currentBookingId;

    void confirm(String bookingId) {
        currentBookingId = bookingId;
        // While continuing work, another thread can overwrite this field.
    }
}
```

The usual fix is to keep `bookingId` as a **call parameter/local variable**, or store it in a per-request object with a clear lifecycle. Do not use a mutable singleton simply because the container can instantiate it.

### Does a new request require a new service instance?

Not necessarily. If the service truly stores no request state and every shared dependency has an appropriate thread-safe contract, a shared service can work well. Creating a new service for each request also **does not solve** the case where those services still write concurrently to the same shared database or cache.

Similarly, a request-scoped repository does not automatically make the database single-request; the database is a resource that can be accessed concurrently by many sessions and even multiple applications.

## 10. Asynchrony: injected dependencies do not mean context follows the task

In synchronous flow, code may run on the thread handling the request. But when using `CompletableFuture`, `ExecutorService`, or queues, the work may run on a **different thread** at a **different time**. Injected dependencies remain references, but **per-request data and execution context** may not follow automatically.

Illustrative snippet:

```java
// Usable with the types from Section 6, within a scope that manages the executor.
CompletableFuture<Boolean> future = CompletableFuture.supplyAsync(
        () -> service.confirm("B-202"),
        executor);
Boolean completed = future.join();
```

Here `service` is a `Main.BookingService` or `BookingService` in scope, and `executor` is a supplied `Executor`. To integrate this into a real Java method, you need to import `java.util.concurrent.CompletableFuture` and supply the `service` and `executor` variables. Unlike `runConcurrent(...)`, this snippet only illustrates a single task and the responsibility for supplying an executor.

**DI does not automatically propagate the following into tasks**:

- Request data such as `bookingId`, tenant, customer, or caller permissions;
- `ThreadLocal` values from the thread initiating the task;
- Framework-managed request/transaction/security scopes;
- Ownership of resources that only live until the end of the request.

If a task executes after the request ends and holds a reference to a closed resource, it can fail. If an executor pool reuses threads, an improperly cleared `ThreadLocal` can leave the previous request's context behind. Therefore, do not rely on "the DI container will surely propagate context to async workers."

### Supplying per-request data explicitly

Instead of making the task read global mutable state or arbitrary `ThreadLocal`s, create an **immutable input value** and pass it in:

```java
// Classes below illustrate the API only; do not add to Main.java in Section 6.
final class ConfirmationCommand {
    final String bookingId;
    final String tenantId;

    ConfirmationCommand(String bookingId, String tenantId) {
        this.bookingId = java.util.Objects.requireNonNull(bookingId);
        this.tenantId = java.util.Objects.requireNonNull(tenantId);
    }
}

// When creating the task, pass the command specific to this request.
ConfirmationCommand command =
        new ConfirmationCommand("B-202", "tenant-A");

// The command reference is captured; no mutable global state is read.
CompletableFuture<Boolean> task = CompletableFuture.supplyAsync(
        () -> service.confirm(command.bookingId),
        executor);
```

The example only uses `bookingId` for the lesson's `confirm` method; in a multi-tenant application, the service/store itself must also **check tenant and access permissions** at the appropriate business boundary. Passing the tenant in the command does not automatically grant processing authorization, though it helps prevent mixing per-request data between tasks.

### Who owns the executor?

An `ExecutorService` has threads and a queue and should have its **own lifecycle**. The composition root or a lifecycle manager usually creates, configures, and closes it; a business service should not call `shutdown()` on a shared executor after every operation.

You must determine:

1. When the application shuts down, does it stop accepting new tasks?
2. Does it wait for running tasks or process tasks remaining in the queue?
3. Are timeouts/cancellations propagated to the task and its underlying dependencies?
4. How are failed tasks logged, reported to callers, or retried?
5. Does the task run within a valid scope and still hold authorization to use resources?

`CompletableFuture.join()` throws a `CompletionException` when a task fails. `Future.get()` can throw `ExecutionException`; wait time also needs bounds if the caller cannot wait indefinitely. DI does not automatically decide the policy for handling these exceptions and timeouts.

## 11. Scope and lifetime: wrong scope can become a concurrency bug

Common scopes in DI:

| Scope | Reuse characteristics | Risks under concurrency/asynchrony |
| --- | --- | --- |
| **Application/singleton** | One instance in the corresponding container scope. | Shared mutable state across requests/threads; requires thread safety. |
| **Request** | Instance exists for a specific request per framework. | Do not hold references in tasks outliving the request without proper data handoff/lifecycle management. |
| **Prototype/transient** | Creates a new instance per container/factory rules. | New instances can still share a backend; resources must have a managed owner. |
| **Thread-local scope** | State bound to a thread via a specific mechanism. | Thread pools reuse threads; async hops lose/leak context without proper cleanup/propagation. |
| **Lazy shared** | Target is not created until first use, then shared. | First initialization must be safe if multiple threads trigger it; target must also be thread-safe. |

A singleton may be injected with a **proxy** pointing to a per-request target. In that case, the reference held by the singleton is a stable proxy, while the actual target can change per request. This helps manage scopes in frameworks with corresponding mechanisms, but **does not automatically propagate request context across new threads** and does not guarantee correctness when calling the proxy outside an active scope.

**Do not infer from annotation names** (such as singleton, component, service) that a class is "safe to share." You must inspect the state, concurrency contract, and how the container actually uses the instance.

## 12. Dependency contracts must state concurrency expectations explicitly

If a port is used in a singleton that can be called concurrently, implementation substitutability is not just "same method signature." Observable expectations should be documented clearly:

- **Thread safety:** is the instance permitted to receive concurrent calls?
- **Atomicity:** does `markConfirmed(id)` return `true` at most once when multiple requests confirm the same ID simultaneously?
- **Visibility:** after an operation finishes, under what conditions do other calls observe the new state?
- **Ordering:** do operations on different IDs require ordering?
- **Idempotency:** do repeated calls produce new side effects?
- **Failure semantics:** if the store fails after mutating state, does it clearly report an indeterminate result or guarantee rollback?
- **Scope:** is the object suitable for sharing across requests/tenants/workers?
- **External concurrency:** if multiple JVMs confirm concurrently, where is the atomic boundary?

For `ConfirmationStore` in Section 6, the contract is **each ID has only one successful insertion into the same defined storage**. `ConcurrentConfirmationStore` satisfies that within **one JVM and one set instance**. If production uses a shared database across multiple nodes, guarantees must come from the database or an appropriate distributed mechanism.

An in-memory adapter may pass every sequential unit test yet **not** be a valid substitute implementation if the consumer requires safety across multiple threads. Add concurrency clauses to port documentation and write **contract/concurrency tests** at an appropriate level.

## 13. Common mistakes when mixing DI and concurrency

| Claim or practice | Why it is wrong or risky | How to handle it |
| --- | --- | --- |
| "Dependency injected via constructor, so it's thread-safe." | Constructor only passes a reference; mutable state still races. | Evaluate the concurrency contract of the dependency itself. |
| "`final HashSet` is immutable." | `final` does not freeze collection contents. | Use concurrent/immutable structures or synchronize at the right scope. |
| "Marking `volatile` makes `count++` atomic." | Increment comprises read, add, write. | `AtomicInteger` or a lock protecting the entire operation. |
| "Using `ConcurrentHashMap` makes any contains+put sequence atomic." | Combining multiple operations still leaves a race window. | Use appropriate atomic APIs like `putIfAbsent`/`compute` per contract. |
| "Singleton means calls are serialized." | Multiple threads can enter the same instance simultaneously. | Protect state or use thread confinement. |
| "Creating a new repository per request solves it." | Backend/database can still share state. | Design concurrency where the actual data is owned. |
| "Stateless service means the entire graph is stateless." | Dependencies can be stateful. | Analyze every shared instance in the object graph. |
| "`synchronized` on a service protects all cluster nodes." | A JVM lock only applies to the relevant object/process. | Distributed transactions/constraints in the data store when needed. |
| "Recording state first then sending notifications guarantees exactly-once." | If sending fails after recording, other requests may not retry. | Outbox, retry/idempotency, separate delivery state. |
| "DI automatically propagates `ThreadLocal` across `CompletableFuture`." | Task may run on a different thread or after scope ends. | Pass context explicitly or use framework-guaranteed propagation. |
| "Shut down the executor inside the service after processing." | Can break other consumers using the shared executor. | Lifecycle owner closes it at application scope. |
| "A multithreaded test passing once is complete proof." | One run covers only a few interleavings. | Rely on APIs/synchronization guarantees, add stress tests and contract reviews. |
| "A DI container will fix non-thread-safe collections." | Containers do not alter the nature of `HashMap`/`HashSet`. | Choose safe implementations by design. |

## 14. Checklist when reviewing a shared dependency

When you see a class injected into multiple services or a singleton service, check:

1. **Which references are actually shared?** Same instance, proxy, or separate instances sharing a backend?
2. **What state changes?** Fields, collections, caches, connections/sessions, counters, or tenant data?
3. **Which methods can run concurrently?** Controllers, schedulers, listeners, callbacks, async tasks?
4. **What invariants must be protected?** No duplicate confirmations, no mixed requests, no lost updates, or specific ordering?
5. **Where is the atomic boundary?** A collection method, an in-JVM lock, a database transaction, or a distributed protocol?
6. **Are `final`/`volatile` understood correctly?** Are there unprotected multi-step read-modify-write operations?
7. **The service holds no state, but do its dependencies?** Evaluate the whole graph, not just the consumer.
8. **How is request data passed to async workers?** Does it rely on `ThreadLocal` or resources whose scope has ended?
9. **Who owns the executor/resources?** Who creates, who shuts down, and when?
10. **What if one side effect fails after another side effect?** Is there a transaction, retry, idempotency, outbox, or compensation policy?
11. **Do substitute implementations share the same concurrency contract?** Sequential unit tests are insufficient to conclude this.
12. **What is the evidence?** Combine reasoning from APIs/Java Memory Model, code review, and controlled multithreaded tests.

## 15. Exercises and self-check hints

### Exercise 1 — Identify objects needing protection

A `BookingService` has two `private final` fields: `BookingRepository` and `NotificationClient`. The repository holds a mutable `HashMap`; the client stores an `ArrayList` of sent notifications. Both are shared in a singleton service. Which objects need thread-safety inspection? Why is `final` on the service insufficient?

### Exercise 2 — Find the race in check-then-act

Consider:

```java
if (!confirmed.contains(id)) {
    confirmed.add(id);
    notifier.send(id);
}
```

Write an interleaving of two threads with the same ID that leads to two sends. If you replace the collection with a concurrent set while keeping the two statements `contains` and `add`, does the bug go away? How should you fix it so that the first-time addition decision is an atomic operation?

### Exercise 3 — Distinguish visibility and atomicity

With `volatile int counter`, why can two threads calling `counter++` lose an increment? Replace it with `AtomicInteger.incrementAndGet()` or `synchronized` protecting the entire increment and explain the scope of the guarantee.

### Exercise 4 — Choose scope

A request has a `RequestContext` carrying `tenantId` and `correlationId`. `BookingService` is shared across all requests and occasionally spawns async tasks. Should the last request's context be stored in a singleton field? When a task may run after the request finishes, how should data/lifetime be passed?

### Exercise 5 — Multiple application instances

Two application processes connect to the same bookings table. Each process uses its own `ConcurrentHashMap` to avoid duplicate confirmations. Is this enough to guarantee only one confirmation across the entire system? Propose a database constraint/transaction or suitable distributed atomic mechanism.

### Exercise 6 — Notifier failure

An atomic `ConfirmationStore` has recorded `B-101`; the notifier fails while sending email before completing. A second request calls `confirm("B-101")`, gets `false`, and does not send. Explain why this is not a DI bug and propose a recovery policy that does not create infinite duplicate notifications.

### Exercise 7 — Interpreting test results

Running `BookingConcurrencyTest` in Section 8 yields PASS. Can you conclude the entire production system is safe under thousands of requests and multiple nodes? Which contracts or test layers are still missing?

### Self-check hints

- **Exercise 1:** Both the repository and client have mutable state requiring concurrent access design; `final` only keeps the references on the service stable.
- **Exercise 2:** Both A and B can observe `contains(id) == false` and both proceed; a concurrent collection does not turn two statements into one transaction. You can rely on the return value of the atomic `add(id)` operation to decide whether to send.
- **Exercise 3:** `volatile` helps visibility but does not combine read-modify-write; atomic increment or properly scoped locking resolves lost updates within the corresponding JVM/instance.
- **Exercise 4:** Use a per-request immutable command/value object passed explicitly to the task, or framework-guaranteed propagation; do not hold request context in an uncontrolled singleton.
- **Exercise 5:** Two maps in two processes do not share state; enforce uniqueness/atomic updates at the database or a reliable shared coordination system.
- **Exercise 6:** Confirmation state and notification delivery are two distinct side effects. You can use an outbox with bounded retries and idempotency keyed by message; indeterminate outcomes from external APIs must be considered.
- **Exercise 7:** The test only verifies one implementation under the tested schedules; production requires storage tests, multi-process concurrency, failure handling, scope/lifecycle verification, and operational observability.

**Key takeaway:** DI/IoC helps **wire and select dependencies**, but **does not automatically guarantee thread safety** for a shared object. Constructor injection with `final` does not make mutable collections thread-safe; singletons do not serialize requests; moving to async does not carry context automatically. Choose scopes, concurrency contracts, data structures, and atomic boundaries tailored to each dependency, test with plain Java first, and then verify wiring/scope/lifecycle further when using a DI container.
