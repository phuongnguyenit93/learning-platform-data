# Choosing Locking, Copying, or Concurrent Collections Based on Read and Write Requirements

*Chapter: Concurrent Iteration and Consistency Policy Selection*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern allows client code to traverse elements sequentially without knowing the internal storage structure. When multiple threads read and update a collection concurrently, choosing an iterator also involves how access is coordinated: locking to protect shared state, copying to create a stable snapshot, or using a concurrent collection with its own traversal contract.

No single solution fits every workload. Locking can protect invariants across multiple operations but makes threads wait for one another. Copying gives readers a stable state to traverse but consumes memory and may not deep-copy elements. Concurrent collections support multithreaded access under specific guarantees, yet iterators generally do not represent an atomic snapshot of the entire dataset. Choose based on read/write frequency, consistency scope, and the kind of business operations required.

The code snippets are self-contained and omit `import` statements when they do not affect the content. `List.of` requires Java 9 or later; `List.copyOf` requires Java 10 or later.

## 1. Start from Consistency Requirements

Before choosing a collection or iterator, determine precisely what state readers need to see.

- **Consistent traversal throughout the entire pass:** the reader needs an unchanging state from the first element to the last, even if other threads update data.
- **Traversable while updates occur:** the reader can accept seeing a subset of new changes, provided the iterator obeys the collection's contract and does not corrupt the structure.
- **Reading the latest state on each operation:** each query must reflect the current state at query time, without the whole traversal necessarily forming a snapshot.
- **Atomically updating a business rule:** multiple operations must execute as one unit, such as checking available seats and reserving one.

These requirements differ. Snapshot iterators fit stable reads; weakly consistent iterators fit traversing while the collection changes; locks or atomic operations are necessary when invariants must be protected across multiple steps.

## 2. Use Locking When Protecting Shared State

A lock ensures that at any time only the thread holding the lock can execute code protected by that same lock. In Java, `synchronized` is a direct way to protect operations on ordinary collections.

### 2.1. Traversing a Synchronized Collection Properly

`Collections.synchronizedList` creates a wrapper that synchronizes individual operations on the list. However, iterating through an iterator must be manually synchronized on the wrapper object itself throughout the traversal:

```java
List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Bình");
names.add("Chi");

synchronized (names) {
    Iterator<String> cursor = names.iterator();
    while (cursor.hasNext()) {
        System.out.println(cursor.next());
    }
}
```

The `synchronized (names)` block prevents other threads from performing operations through the same wrapper while traversal is in progress. Synchronizing only individual `hasNext()` and `next()` calls separately lets a writer thread interleave between the two calls and leaves the traversal unprotected.

You must lock on the wrapper returned by `Collections.synchronizedList`, not on the backing list wrapped inside it. If the application retains both references and threads synchronize on different objects, they do not obey a single lock.

### 2.2. Using a Private Lock Inside the Collection-Owning Class

It is generally best to keep the collection and lock `private`, then expose business methods. This ensures every thread uses the same protection mechanism:

```java
final class TaskRegistry {
    private final Object lock = new Object();
    private final List<String> tasks = new ArrayList<>();

    public void add(String task) {
        synchronized (lock) {
            tasks.add(task);
        }
    }

    public boolean remove(String task) {
        synchronized (lock) {
            return tasks.remove(task);
        }
    }

    public void printAll() {
        synchronized (lock) {
            for (String task : tasks) {
                System.out.println(task);
            }
        }
    }
}
```

A private lock prevents clients from accidentally locking the wrong object or holding the lock too long. Every read and write operation on `tasks` must follow the same rule; locking only in some methods will not protect data against unlocked accesses.

### 2.3. Advantages and Limitations of Holding a Lock During Traversal

Holding the lock throughout traversal allows the reader to observe state that cannot be changed by other threads via the same lock. This is straightforward and can be necessary when an algorithm must read multiple elements as a consistent unit.

However, if the loop performs I/O, invokes callbacks, waits on a network, or performs long computations, writer threads must wait for that entire duration. Callbacks can also call back into other code and risk deadlocks if lock acquisition order is not carefully designed. Keep locked regions short and avoid calling external code while holding a lock unless necessary.

## 3. Copy to Create a Snapshot, Then Traverse Outside the Lock

If stable traversal is needed without holding the lock throughout processing, you can copy the collection structure inside a brief locked region. After creating the snapshot, release the lock and traverse the copy:

```java
final class TaskRegistry {
    private final Object lock = new Object();
    private final List<String> tasks = new ArrayList<>();

    public void add(String task) {
        synchronized (lock) {
            tasks.add(task);
        }
    }

    public List<String> snapshot() {
        synchronized (lock) {
            return new ArrayList<>(tasks);
        }
    }
}

TaskRegistry registry = new TaskRegistry();
registry.add("compile");
registry.add("test");

List<String> view = registry.snapshot();
for (String task : view) {
    process(task); // does not hold registry's lock during processing
}
```

Creating the copy must happen inside a synchronized region if the source collection is not itself thread-safe. Copying an `ArrayList` while another thread is modifying it without coordination can still read inconsistent state or throw errors.

In the example above, all threads writing to `tasks` must also use the same `lock` in `TaskRegistry`. With a standalone `synchronized (accounts)` example, all structural operations on `accounts` must follow that same lock; locking only on the read side cannot protect against an unsynchronized writer.

Once the snapshot is created, structural changes to `tasks` do not affect the `view` list. However, `new ArrayList<>(tasks)` is a shallow copy: if elements are mutable objects, the snapshot and the source collection still hold references to the same objects.

### 3.1. Returning an Unmodifiable Snapshot

If clients only need to read the snapshot, you can return an unmodifiable list:

```java
public List<String> snapshot() {
    synchronized (lock) {
        return List.copyOf(tasks);
    }
}
```

`List.copyOf` was introduced in Java 10, creates an unmodifiable list, and does not reflect subsequent structural changes in the source. It rejects `null` elements. If the project targets Java 8 or the source may contain `null`, use a separate copy wrapped by `Collections.unmodifiableList`:

```java
public List<String> snapshot() {
    synchronized (lock) {
        return Collections.unmodifiableList(new ArrayList<>(tasks));
    }
}
```

You must create `new ArrayList<>(tasks)` before wrapping. Calling `Collections.unmodifiableList(tasks)` alone creates a view over the changing collection, not a snapshot.

### 3.2. A Structural Snapshot Is Not a Deep Snapshot

Copying a collection copies only element references. If mutable elements continue to be modified, clients traversing the snapshot can still observe the new state of the same object.

```java
final class Account {
    private volatile String displayName;

    Account(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }

    void rename(String name) {
        displayName = name;
    }
}

List<Account> accounts = new ArrayList<>();
accounts.add(new Account("Lan"));

List<Account> snapshot;
synchronized (accounts) {
    snapshot = new ArrayList<>(accounts);
}

accounts.get(0).rename("Lan Anh");
System.out.println(snapshot.get(0).displayName()); // Lan Anh
```

The example uses `volatile` separately to demonstrate publishing and reading the `displayName` field; copying the list does not automatically provide synchronization for mutable state inside `Account`. If a value snapshot is also needed, convert each element into an immutable DTO/record or copy the data according to business rules inside an appropriate synchronized region.

## 4. Use CopyOnWriteArrayList for Read-Heavy, Write-Rare Workloads

`CopyOnWriteArrayList<E>` manages array copying automatically on writes. Its iterator retains a snapshot as of creation time, so other threads can add or remove elements while the current traversal continues over the old state.

```java
CopyOnWriteArrayList<Runnable> listeners = new CopyOnWriteArrayList<>();

void publish() {
    for (Runnable listener : listeners) {
        listener.run();
    }
}
```

Listeners can subscribe or unsubscribe while `publish()` is traversing. Listeners added after the iterator is created appear only in the next publish pass; removed listeners may still be invoked in the current pass if already present in the snapshot.

This choice fits when reads greatly outnumber writes and the list is not too large. Every addition, removal, or replacement usually creates a new array, so writes typically cost O(n) in the number of elements. The iterator does not support `remove()`, `set()`, or `add()`; mutate via collection methods.

Do not use `CopyOnWriteArrayList` for large lists updated continuously or when iterators must immediately see new updates during traversal. The snapshot is also shallow with respect to element objects.

## 5. Use Concurrent Collections When Frequent Updates Are Needed

Java provides several concurrent collections with specialized read/write coordination and iterator contracts. They often fit better than locking the entire collection when multiple threads update frequently.

| Collection | Usage Model | Typical Iterator Behavior |
|---|---|---|
| `ConcurrentHashMap` | Concurrent map, key-based access | Weakly consistent; may observe some updates during traversal |
| `ConcurrentSkipListMap` / `ConcurrentSkipListSet` | Ordered concurrent map/set | Weakly consistent and traverses in sorted order |
| `ConcurrentLinkedQueue` | Lock-free FIFO queue for multiple producers/consumers | Weakly consistent; not an atomic snapshot |
| `BlockingQueue` such as `ArrayBlockingQueue` or `LinkedBlockingQueue` | Work exchange between producers and consumers, with blocking operations | Traversal does not replace take/put protocols; iterator has implementation-specific contract |
| `CopyOnWriteArrayList` / `CopyOnWriteArraySet` | Read-heavy, write-rare | Snapshot at iterator creation time |

Weakly consistent means the iterator can proceed when the collection changes and does not throw `ConcurrentModificationException` solely due to supported updates. It neither guarantees that the iterator sees all new updates nor represents an atomic snapshot at a single point in time.

### 5.1. ConcurrentHashMap and Per-Key Updates

`ConcurrentHashMap` supports efficient concurrent access by key. Operations such as `putIfAbsent`, `remove(key, value)`, `replace`, and `compute` perform certain atomic updates on a single mapping:

```java
ConcurrentHashMap<String, Integer> counts = new ConcurrentHashMap<>();

counts.merge("login", 1, Integer::sum);
counts.merge("login", 1, Integer::sum);

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

`merge` updates the value for the key as an atomic map operation. The iterator over `entrySet()` is weakly consistent: during traversal, other threads can add, change, or remove mappings; the iterator proceeds according to `ConcurrentHashMap`'s contract and may reflect partial changes.

Do not use a weakly consistent traversal to compute a sum requiring absolute exactness while threads are still writing. Results can reflect different points in time. If a consistent report is required, capture a snapshot under a locking/versioning mechanism or pause updates per business protocol.

`ConcurrentHashMap` does not allow `null` keys or values. Design APIs and validation logic with this constraint in mind.

### 5.2. ConcurrentSkipListMap and Traversal Order

If you need both concurrent updates and sorted key ordering, `ConcurrentSkipListMap` or `ConcurrentSkipListSet` can be suitable. The iterator is weakly consistent yet still traverses in natural order or according to a configured comparator.

```java
ConcurrentSkipListMap<Integer, String> jobs = new ConcurrentSkipListMap<>();
jobs.put(30, "deploy");
jobs.put(10, "compile");
jobs.put(20, "test");

for (Map.Entry<Integer, String> entry : jobs.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
// 10: compile, 20: test, 30: deploy
```

Sorted order is maintained in the collection, yet traversal is still not an atomic snapshot if other threads update the map concurrently.

### 5.3. BlockingQueue for Work Exchange

If the problem is transferring work from producers to consumers, `BlockingQueue` usually expresses the model better than sharing a list and managing locks manually:

```java
BlockingQueue<String> work = new LinkedBlockingQueue<>();

// Producer
work.put("resize-image");

// Consumer
String task = work.take();
process(task);
```

`put()` can wait when a bounded queue is full; `take()` waits when no element is available. Consumers should use retrieval operations like `take()` or `poll()` to process work. A queue's iterator is mainly for observation and is not a work distribution mechanism; traversing a queue does not remove elements like `take()`.

## 6. Protecting Individual Operations vs. Protecting Multi-Step Rules

A thread-safe collection protects the operations promised by its API, but does not automatically make a sequence of application operations atomic.

Incorrect example when two threads reserve seats concurrently:

```java
if (seats.size() > 0) {
    seats.remove(0);
    confirmBooking();
}
```

Even if `seats` is a concurrent collection, two threads can both observe `size() > 0` before either removes an element. The rule "check availability and take a seat" must execute as an atomic operation or under a single lock:

```java
final class SeatPool {
    private final Object lock = new Object();
    private final Deque<String> available = new ArrayDeque<>();

    public String reserve() {
        synchronized (lock) {
            return available.pollFirst();
        }
    }
}
```

Here, taking the first element is protected by a shared lock. If the business logic also needs to update a payment system, write to a database, or call external services, do not hold the internal lock during those slow operations. Instead, design an appropriate reservation state or transaction at the business layer.

With `ConcurrentHashMap`, prefer atomic operations such as `compute`, `merge`, `putIfAbsent`, or `replace` for rules on a single key. If an invariant spans multiple keys or multiple collections, a broader coordination mechanism is required; thread safety of individual structures does not guarantee atomicity across multiple structures.

## 7. Comparing the Three Design Approaches

| Criterion | Lock on Reads/Writes and Traversal | Copy Snapshot | Concurrent Collection |
|---|---|---|---|
| State seen during traversal | Can stay stable if lock covers the entire pass | Fixed to the copy at capture time | Per iterator contract, typically weakly consistent or snapshot |
| Writers during traversal | Must wait if using the same lock | Can update source after snapshot finishes | Supported per implementation |
| Memory cost | Usually no copy needed | Extra memory for the copy | Depends on structure; not necessarily a full copy |
| Write cost | May wait on lock | Creates copy, typically O(n) | Depends on collection and operation |
| Multi-step invariant protection | Possible if the same lock covers the whole rule | Does not solve business updates automatically | Requires atomic operations or separate coordination |
| Design complexity | Easy to start, requires managing lock scope | Easy snapshot reads, requires copying policy | Requires understanding contracts and consistency levels |

Do not choose solely based on the label "thread-safe". Ask whether clients need a snapshot, can tolerate missing updates in the current pass, need a specific traversal order, and whether business operations must be atomic across multiple elements.

## 8. Choosing by Read and Write Frequency

| Workload Characteristics | Initial Selection Direction | Reason |
|---|---|---|
| Few threads, small data, simple operations | Ordinary collection with explicit locking if shared | Easy to understand implementation, protects invariants |
| Read-heavy, write-rare, stable traversal needed | `CopyOnWriteArrayList` or snapshot created under lock | Readers do not hold locks throughout traversal |
| Frequent per-key reads and writes | `ConcurrentHashMap` | Supports concurrent per-key updates and access |
| Need sorted order and concurrent updates | `ConcurrentSkipListMap` / `ConcurrentSkipListSet` | Combines ordering with weakly consistent iterators |
| Multiple producers/consumers exchanging work | `BlockingQueue` or appropriate concurrent queue | Provides put/take operations following queue semantics |
| Consistent report across multiple elements needed | Snapshot under lock, immutable version, or business-layer transaction | Avoids aggregating data from incompatible timestamps |

These are starting points, not absolute rules. Measure the actual workload and check traversal length, write count, collection size, acceptable latency, and memory pressure.

## 9. Common Design Mistakes

### 9.1. Locking Individual Iterator Calls

Synchronizing `hasNext()` and `next()` separately does not protect the entire traversal. A writer thread can interleave between the two operations. If locking is needed, hold the same lock across the entire section requiring consistency.

### 9.2. Creating a Snapshot from an Unprotected Collection

Copying an `ArrayList` being updated concurrently without a lock or coordination protocol does not automatically produce a safe snapshot. Ensure copying reads a valid state.

### 9.3. Confusing Unmodifiable View with Snapshot

`Collections.unmodifiableList(source)` blocks modifications through the view but still reflects changes from the source. For a snapshot, copy the source first and then wrap the copy.

### 9.4. Thinking Concurrent Iterators Are Snapshots

Iterators of `ConcurrentHashMap` and many concurrent collections are weakly consistent. Do not use them to assert that the entire collection is in one atomic state.

### 9.5. Believing a Thread-Safe Collection Makes Elements Thread-Safe

The collection protects its structure and operations according to its contract. Mutable state of element objects still needs immutability, locking, or separate synchronization.

### 9.6. Holding a Lock While Calling Uncontrolled Code

Calling callbacks or performing I/O inside a locked region can reduce throughput and create deadlocks. If possible, take a snapshot under the lock and process outside.

## 10. Testing Read/Write Policies

Tests should verify the chosen contract rather than relying on accidental timing. Avoid using `Thread.sleep()` hoping another thread updated in time; use `CountDownLatch`, `CyclicBarrier`, or coordination tools to make event order deterministic.

Example testing a manual snapshot:

```java
@Test
void snapshotDoesNotChangeWhenSourceChanges() {
    List<String> source = new ArrayList<>(List.of("A", "B"));
    List<String> snapshot;

    synchronized (source) {
        snapshot = List.copyOf(source);
    }

    source.add("C");

    assertEquals(List.of("A", "B"), snapshot);
    assertEquals(List.of("A", "B", "C"), source);
}
```

Example testing `CopyOnWriteArrayList`'s snapshot iterator:

```java
@Test
void copyOnWriteIteratorKeepsItsCreationSnapshot() {
    CopyOnWriteArrayList<Integer> source =
        new CopyOnWriteArrayList<>(List.of(1, 2));
    Iterator<Integer> cursor = source.iterator();

    source.add(3);

    List<Integer> actual = new ArrayList<>();
    cursor.forEachRemaining(actual::add);

    assertEquals(List.of(1, 2), actual);
    assertEquals(List.of(1, 2, 3), source);
}
```

With weakly consistent collections, do not assert an exact traversal outcome when concurrent updates can occur at any moment. Instead, verify guarantees stated in the API documentation, such as the iterator remaining valid and not returning mistyped elements or corrupting the structure.

## 11. Pre-Production Design Checklist

- Is the collection shared across multiple threads? If so, do all accesses follow a unified coordination mechanism?
- Do readers need stable state throughout the entire traversal, or can they accept seeing partial updates?
- If using locks, does the lock span the operations needing atomicity? Are callbacks or slow I/O called inside the locked region?
- If using snapshots, is creating the copy protected? Is the copy shallow or deep? Is memory cost acceptable?
- If using a concurrent collection, is the iterator weakly consistent or snapshot? Is traversal order guaranteed?
- Are multi-step business operations executed atomically, or are only individual collection calls protected?
- Are inner elements mutable? How is element state synchronized?
- Do tests use deterministic thread coordination mechanisms instead of `sleep` or accidental scheduling?

## Conclusion

Choose locking when you need to protect shared state or a multi-step business rule; choose snapshots when you need stable traversal without holding locks throughout processing; choose concurrent collections when the workload needs concurrent reads and writes under specialized contracts. `CopyOnWriteArrayList` suits read-heavy, write-rare workloads; `ConcurrentHashMap` and other concurrent structures support different access patterns, though their iterators are generally not atomic snapshots. Define consistency requirements first, protect both structure and element state as needed, and test the exact contract promised by the API.
