# Analyzing Thread Safety When Multiple Abstractions Share a Stateful Implementation

In Bridge, each abstraction holds an implementor via composition. This relationship does not require every abstraction to have its own dedicated implementor: multiple abstractions can reference the same instance. If the implementor has mutable state, concurrent calls from multiple abstractions can contend over data, overwrite configurations, or observe inconsistent state.

Therefore, when sharing an implementor, you must clearly determine who owns the state, which operations must be atomic, where synchronization lives, and who manages resource lifecycles. Per-abstraction locks usually fail to protect shared state because different abstractions do not use the same lock. This lesson analyzes those risks using a report store shared by multiple abstractions, then builds a safe implementation and shows how to test it under concurrent load.

## 1. Sharing an Implementor Means Sharing State

Suppose an application has `SalesReportExporter` and `IncidentReportExporter`. Both are refined abstractions of `ReportExporter`, and both write results into a `SharedMemoryDestination`.

```mermaid
classDiagram
    class ReportExporter {
        <<Abstraction>>
        -ReportDestination destination
        +export(data)
    }
    class SalesReportExporter {
        <<Refined Abstraction>>
    }
    class IncidentReportExporter {
        <<Refined Abstraction>>
    }
    class ReportDestination {
        <<Implementor>>
        +write(key, data)
    }
    class SharedMemoryDestination {
        <<Stateful Concrete Implementor>>
        -Map storage
        -long nextSequence
    }
    ReportExporter <|-- SalesReportExporter
    ReportExporter <|-- IncidentReportExporter
    ReportDestination <|.. SharedMemoryDestination
    ReportExporter o--> ReportDestination : composition
```

The composition root creates one destination and passes that same instance into both exporters:

```java
SharedMemoryDestination shared = new SharedMemoryDestination();
ReportExporter sales = new SalesReportExporter(shared);
ReportExporter incidents = new IncidentReportExporter(shared);
```

Both abstractions may run on different threads while calling `write(...)` on the same object. Consequently, state such as the report storage map, sequence counter, buffers, caches, or configuration inside the destination is shared state.

Distinguish three cases:

| Wiring Approach | Is State Shared? | Consequence |
|---|---|---|
| Each abstraction receives its own implementor instance | Usually no in-memory state shared between instances | Can reduce contention, but increases resource count and requires separate lifecycle management. |
| Multiple abstractions receive the same instance | Yes | The implementor must support the concurrent access patterns allowed by the application. |
| Multiple abstractions receive different wrappers, but the wrappers call a shared backend | Yes, at the backend | Separate locks in each wrapper do not protect shared state at the backend. |

Sharing an implementor is a valid and often necessary choice when it represents a shared data store, connection pool, device, or service. What matters is that the contract and implementation clearly specify concurrent access capabilities.

## 2. Bugs That Can Happen When an Implementor Is Stateful

### Lost Updates in a Counter

Suppose the implementor assigns a sequence number to each report:

```java
long nextSequence;

long next() {
    return ++nextSequence;
}
```

The `++` operator is not an atomic operation. Two threads can read the same old value, compute the same new value, and write it back. The result can be duplicate sequence numbers or a lost increment.

### Non-Thread-Safe Data Structures

If the implementor uses a plain `HashMap` and multiple threads call `put`, `get`, or iterate over the map without synchronization, data can be lost or observed inconsistently. Having each exporter hold its own lock does not solve the issue because both still access the same map.

### Inconsistent Multi-Field Updates

An implementor may hold `compression`, `charset`, and `formatVersion`. If these fields are updated independently while another thread is writing data, an operation can observe a mixed configuration: the new codec with the old version. `volatile` on individual fields only guarantees visibility of the latest value; it does not make a group of updates an atomic transaction.

### Interleaved Multi-Step Operations

Suppose `write` performs three steps: allocating a sequence, writing metadata, and writing payload. If threads interleave between steps, metadata from one report can be paired with payload from another. Individual method calls may be safe, yet the overall business operation remains non-atomic.

### Premature Resource Closing

If two abstractions share an implementor holding a connection or file handle, one abstraction calling `close()` when finished can break the other abstraction. Sharing an instance also means clearly defining who owns and closes that resource.

## 3. Why Locking at the Abstraction Is Often Not Enough

A common mistake is synchronizing methods on each subclass:

```java
 synchronized void export(ReportData data) {
     destination.write(data);
 }
```

If `sales` and `incidents` are two different objects, each object has its own `this` monitor. Two threads calling the two exporters can still run concurrently and access the destination together. The lock is not shared, so it does not protect the implementor's state.

The lock must sit at the boundary that owns the state being protected. If the map and sequence belong to `SharedMemoryDestination`, the implementor itself must coordinate operations accessing them. Another option is using appropriate concurrent data structures, though invariants spanning multiple operations must still be examined.

```mermaid
flowchart TD
    A[SalesReportExporter] -->|lock A| D[SharedMemoryDestination]
    B[IncidentReportExporter] -->|lock B| D
    D --> S[Shared map and sequence]
    NOTE[Two different locks do not serialize access to the same state]
    A -.-> NOTE
    B -.-> NOTE
```

Do not lock broadly across the entire abstraction just to protect a map inside the implementor. That reduces parallelism per exporter while still failing to address other access paths to the same implementor.

## 4. Choosing a Safety Strategy by State Category

Not every implementor needs `synchronized`. First determine whether the state is actually mutable and shared.

| Implementor Type | Usually Appropriate Design | What to Check |
|---|---|---|
| Stateless, computes solely from parameters | Instance can be shared if its dependencies are also thread-safe | Do not hold shared buffers or mutable fields across calls. |
| Immutable configuration after constructor | Constructor injection and `final` fields | Configuration objects passed in must also be immutable or thread-safe. |
| Small mutable state with multi-step invariants | Private lock inside the implementor | Every related access must use the same lock and atomic scope. |
| Independent per-key operations | `ConcurrentHashMap`, atomic operations, or per-key partitioning | Whether cross-key invariants require a transaction. |
| Per-request buffers or working sessions | Create per-call local state or separate instances | Do not reuse mutable buffers across threads without synchronization. |
| Expensive shared resource like a connection pool | Use a pool/client with a thread-safe contract and one lifecycle owner | Do not let individual abstractions close the shared resource. |

### Prefer Eliminating Unnecessary Mutable State

A renderer that only accepts data, builds a local result, and returns it is usually easier to share than a renderer holding a `StringBuilder` or buffer as an instance field. Local variables belong to each invocation so another thread cannot overwrite them.

### Use Concurrent Structures When Operations Are Independent

`ConcurrentHashMap` fits when each key is updated independently and no transaction spans both the map and a counter. Methods such as `computeIfAbsent` or `merge` provide atomicity for that operation on a single key. They do not automatically make a sequence of multiple method calls across multiple data structures atomic.

### Use a Lock When Protecting a Shared Invariant

If the sequence and map must be updated as a unit, a private lock inside the implementor can be a clear choice. Keep the locked region short, enclose only the state that needs protection, and avoid invoking callbacks or slow I/O while holding the lock.

## 5. Java Example: Shared Implementor with Internal Lock

The following example uses Java 17. Two refined abstractions share one `SharedMemoryDestination`. The destination holds a map and a sequence counter. A private lock protects allocating the sequence together with storing the record, and also protects creating a consistent snapshot.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class SharedImplementorSafetyDemo {
    record ReportData(String title, List<String> lines) {
        ReportData {
            Objects.requireNonNull(title, "title");
            lines = List.copyOf(lines);
        }
    }

    record StoredReport(long sequence, String key, String title, List<String> lines) {
        StoredReport {
            lines = List.copyOf(lines);
        }
    }

    interface ReportDestination {
        void write(String key, ReportData data);
    }

    static final class SharedMemoryDestination implements ReportDestination {
        private final Object lock = new Object();
        private final Map<String, StoredReport> reports = new LinkedHashMap<>();
        private long nextSequence;

        @Override
        public void write(String key, ReportData data) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(data, "data");

            // Allocating the sequence and storing the record are atomic inside the implementor.
            synchronized (lock) {
                long sequence = ++nextSequence;
                StoredReport stored = new StoredReport(
                    sequence, key, data.title(), data.lines()
                );
                reports.put(key, stored);
            }
        }

        public List<StoredReport> snapshot() {
            synchronized (lock) {
                return List.copyOf(reports.values());
            }
        }
    }

    // Abstraction: does not manage the map or sequence itself.
    abstract static class ReportExporter {
        private final ReportDestination destination;
        private final String keyPrefix;

        protected ReportExporter(ReportDestination destination, String keyPrefix) {
            this.destination = Objects.requireNonNull(destination, "destination");
            this.keyPrefix = Objects.requireNonNull(keyPrefix, "keyPrefix");
        }

        public final void export(String id, ReportData data) {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(data, "data");
            destination.write(keyPrefix + ":" + id, data);
        }
    }

    static final class SalesReportExporter extends ReportExporter {
        SalesReportExporter(ReportDestination destination) {
            super(destination, "sales");
        }
    }

    static final class IncidentReportExporter extends ReportExporter {
        IncidentReportExporter(ReportDestination destination) {
            super(destination, "incident");
        }
    }

    public static void main(String[] args) throws Exception {
        // One implementor shared by two abstractions.
        SharedMemoryDestination shared = new SharedMemoryDestination();
        ReportExporter sales = new SalesReportExporter(shared);
        ReportExporter incidents = new IncidentReportExporter(shared);

        int taskCount = 100;
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> jobs = new ArrayList<>();

        for (int i = 0; i < taskCount; i++) {
            final int taskId = i;
            jobs.add(pool.submit(() -> {
                start.await();
                ReportData data = new ReportData(
                    "Report " + taskId,
                    List.of("Entry " + taskId)
                );

                if ((taskId & 1) == 0) {
                    sales.export("job-" + taskId, data);
                } else {
                    incidents.export("job-" + taskId, data);
                }
                return null;
            }));
        }

        start.countDown();
        try {
            for (Future<?> job : jobs) {
                job.get();
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }

        List<StoredReport> snapshot = shared.snapshot();
        long distinctSequences = snapshot.stream()
            .map(StoredReport::sequence)
            .distinct()
            .count();

        if (snapshot.size() != taskCount || distinctSequences != taskCount) {
            throw new AssertionError("Lost records or duplicate sequence numbers");
        }

        System.out.println("Stored reports: " + snapshot.size());
        System.out.println("Unique sequences: " + distinctSequences);
    }
}
```

Save the code to `SharedImplementorSafetyDemo.java`, then compile and run with JDK 17 or later:

```bash
javac SharedImplementorSafetyDemo.java
java SharedImplementorSafetyDemo
```

Expected output:

```text
Stored reports: 100
Unique sequences: 100
```

The tasks start nearly simultaneously thanks to `CountDownLatch`. Half call the sales exporter, and the other half call the incident exporter. Both write into the same map and counter. The lock resides inside `SharedMemoryDestination`, because that is where the shared state is owned. The `snapshot()` method also uses the same lock to create a consistent copy.

## 6. What Is Protected and What Is Not?

In the example, the `synchronized (lock)` region protects two related operations:

1. Incrementing `nextSequence`.
2. Storing the corresponding `StoredReport` in the map.

Both operations sit under the same lock so no other thread can interleave and break the relationship between sequence and record. `snapshot()` also uses that lock so it never iterates over `LinkedHashMap` concurrently with a write.

This lock does not automatically make everything in the application thread-safe. It only protects the state accessed under that same lock. `ReportData` and `StoredReport` use `List.copyOf` to prevent callers from mutating lists after sending or after storing. The exporters in the example hold immutable dependencies and have no mutable state of their own.

If another class accessed `reports` or `nextSequence` directly without using the lock, the guarantee would break. Therefore, keep mutable fields `private` and expose only properly synchronized methods.

## 7. Why `volatile` or `ConcurrentHashMap` Alone May Not Be Enough

### `volatile` Guarantees Visibility, Not Atomic Sequences of Operations

If you write:

```java
private volatile long nextSequence;

long next() {
    return ++nextSequence;
}
```

`volatile` ensures threads follow proper read/write rules for that variable, but `++` is still read, add, and write. Multiple threads can still read the same old value. Use `AtomicLong.incrementAndGet()` if you only need an independent counter, or a lock if the counter must stay consistent with another data structure.

### `ConcurrentHashMap` Protects Map Operations, Not Entire Business Invariants

Replacing `LinkedHashMap` with `ConcurrentHashMap` can make individual map operations safer. However, if a request must allocate a sequence, write metadata, write payload, and update an index as a single transaction, a concurrent map does not automatically turn that entire sequence into an atomic operation.

Choose tools according to the invariant being protected:

| Invariant | Suitable Tool |
|---|---|
| Only a unique incrementing number is needed, uncoupled from other updates | `AtomicLong`. |
| Each key is updated independently | `ConcurrentHashMap` with `compute`, `merge`, or per-key atomic operations. |
| Sequence and record must be updated together | A shared lock enclosing both steps or an appropriate transaction. |
| Snapshots must reflect a consistent point in time | Shared lock during copying, immutable snapshots, or a structure supporting point-in-time snapshots. |

## 8. Runtime Configuration and Consistent Snapshots

A stateful implementor may allow changing configuration at runtime, such as switching the compression algorithm or endpoint. If the configuration consists of multiple fields, do not read individual fields piecemeal across a long operation. Another thread may update the configuration between reads.

A clean approach is grouping configuration into an immutable object and swapping the whole reference with `AtomicReference`:

```java
record DestinationConfig(String endpoint, String format, int timeoutMillis) { }

final class ConfiguredDestination {
    private final java.util.concurrent.atomic.AtomicReference<DestinationConfig> config;

    ConfiguredDestination(DestinationConfig initial) {
        config = new java.util.concurrent.atomic.AtomicReference<>(initial);
    }

    void reconfigure(DestinationConfig next) {
        config.set(next);
    }

    void write(String content) {
        DestinationConfig selected = config.get();
        // The entire write uses the same endpoint, format, and timeout snapshot.
        send(selected.endpoint(), selected.format(), content,
            selected.timeoutMillis());
    }

    private void send(String endpoint, String format, String content, int timeout) {
        // Transport logic omitted for the example.
    }
}
```

`AtomicReference.get()` captures one configuration reference. Because `DestinationConfig` is an immutable record, the write uses a consistent set of values. If three fields were read from three separate `volatile` variables, an operation could combine a new endpoint with an old format.

Similarly, if the abstraction allows swapping a Strategy or implementor, capture a reference into a local variable at the start of the operation. Each call should use one consistent configuration from start to finish. `volatile` or `AtomicReference` safely publishes the new reference; they do not automatically make mutable objects inside that reference thread-safe.

## 9. Lifecycle Management When Multiple Abstractions Share Resources

An implementor may represent a file, socket, connection pool, HTTP client, or device session. When multiple abstractions share that instance, a clear lifecycle owner is required.

For example, if `SalesReportExporter.close()` closes `SharedFileDestination`, `IncidentReportExporter` may lose its ability to write even though it is still active. Typically, the composition root or application layer creates and closes the shared implementor; the abstractions simply use the injected dependency.

Principles to establish:

- Who creates the implementor and who is responsible for calling `close()`?
- Can the implementor be shared concurrently or only sequentially?
- When the application stops, must it wait for in-flight operations to finish?
- If the implementor is replaced at runtime, when is the old instance closed and how do we know no calls are still using it?
- Are abstractions allowed to close dependencies themselves, or only resources they personally own?

Do not let individual abstractions close a shared dependency unless an explicit ownership or reference-counting mechanism is designed. For connection pools or shared clients, the application layer usually manages the lifecycle and closes them only after stopping new work, waiting for active tasks to finish, and then releasing resources.

## 10. State Inside a Strategy Must Also Be Examined

If an implementor holds a Strategy and that Strategy has a mutable buffer or counter, the Strategy can also be shared across multiple calls. Do not inspect only `SharedMemoryDestination` and assume its collaborators are safe.

Review the entire shared object graph:

- Does the Abstraction have shared mutable state?
- Does the Implementor have a shared map, cache, counter, or buffer?
- Does the Strategy retain temporary data across calls?
- Do serializers, loggers, or network clients injected into the implementor have a thread-safe contract?
- Can collections passed from clients be mutated after the call starts?

If a Strategy only needs scratch space, prefer creating local variables inside each `execute` call. If a Strategy holds session state, consider per-session instances or deliberate synchronization. `ThreadLocal` should be used only when data lifecycles truly bind to threads and have clear cleanup; it is not the default fix for every race condition.

## 11. Testing When Multiple Abstractions Share an Implementor

Unit tests for each individual exporter may all pass while missing bugs that occur when they write concurrently to the same instance. Testing at the sharing level is needed:

1. Create exactly one stateful implementor.
2. Create at least two different abstractions and pass the same implementor instance into both.
3. Launch multiple concurrent tasks using an executor and synchronize their start time with a latch or barrier.
4. Send distinct keys to avoid intentional overwrites.
5. Wait for all Futures to complete; do not use `Thread.sleep` to guess execution timing.
6. Verify record counts, sequence uniqueness, and data integrity.
7. Repeat the test enough times and under load matching the application's target.

Beyond stress tests, you can test specific scenarios:

| Test | What to Verify |
|---|---|
| Two abstractions using the same destination | No lost records and no duplicate sequences. |
| Multiple threads calling `snapshot()` while writing | Snapshot does not throw concurrent-modification errors and follows the chosen consistency contract. |
| Updating configuration while calls are in flight | Each write uses one configuration snapshot without mixing fields. |
| Closing the application while tasks remain | In-flight tasks complete or cancel per policy before resources are closed. |
| Strategy with shared state | No data leaks across requests and no race conditions. |

Concurrency tests do not prove the total absence of race conditions, but they uncover many real bugs and protect critical invariants. Combine them with reviews of mutable access points, static analysis tools, or platform-appropriate stress tests.

## 12. Thread-Safety Design Checklist for Bridge

Before sharing a stateful implementor across multiple abstractions, answer:

1. What mutable state does the implementor hold? Who owns that state?
2. Which abstractions can call the same instance, and can they call concurrently?
3. Which invariants must hold across multiple fields or steps?
4. Are locks or concurrent data structures placed right where the state is owned?
5. Is there any access path bypassing the synchronization mechanism?
6. Can mutable state be eliminated using immutable data or local variables?
7. If configuration changes at runtime, does each operation use a consistent snapshot?
8. Are nested Strategies and dependencies safe when shared?
9. Who owns and closes shared resources?
10. Are there tests with multiple abstractions calling the same implementor under concurrent load?

## 13. Key Takeaways

- Multiple abstractions can share the same implementor; when they do, the implementor's internal state is also shared.
- Synchronizing each abstraction individually usually fails to protect a shared implementor if the abstractions hold different locks.
- Protect state where it is owned: use immutable data, local variables, atomic operations, concurrent collections, or a shared lock depending on the invariant.
- `volatile` guarantees visibility of a reference or value, but does not make multi-step sequences atomic.
- Capture an immutable configuration snapshot per operation to avoid mixed configurations during runtime reconfiguration.
- Manage shared implementor lifecycles in one clear owner; do not let one abstraction close a resource another abstraction is still using.
- Test multiple abstractions calling the same implementor instance, verifying data, sequences, snapshots, and lifecycles under concurrent load.
