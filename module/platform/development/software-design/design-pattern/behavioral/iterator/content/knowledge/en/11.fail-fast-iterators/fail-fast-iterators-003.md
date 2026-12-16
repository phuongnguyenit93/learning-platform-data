# Why Not to Use ConcurrentModificationException for Synchronization

`ConcurrentModificationException` (CME) is a signal indicating that a fail-fast iterator detected a collection modification it considers invalid during traversal. This exception helps catch certain programming bugs early, but it **does not lock the collection, does not coordinate threads, and does not guarantee every concurrent modification is detected**. Therefore, waiting for CME, catching CME, or relying on it cannot serve as a synchronization mechanism.

The exception name can be misleading: "concurrent modification" does not necessarily mean multiple threads are involved. A single thread can cause CME if it directly modifies the collection's structure while an iterator is active. Conversely, two threads accessing an unsynchronized collection can create a race condition without the iterator throwing CME. To ensure safety under concurrent access, an application must use locks or concurrent data structures with appropriate contracts.

## Objectives

After this lesson, you will be able to:

- Explain the purpose and limits of fail-fast iterators.
- Distinguish single-threaded collection modification bugs from multi-threaded concurrent access.
- Explain why CME does not provide mutual exclusion, atomicity, or memory visibility.
- Choose a synchronization strategy when traversing a collection that another thread may modify.
- Compare synchronized collections, snapshot iterators, and weakly consistent iterators.
- Write tests verifying fail-fast behavior without treating CME as a thread-safety guarantee.

## What Does a Fail-Fast Iterator Detect?

Many Java collections, such as `ArrayList` and `HashMap`, provide fail-fast iterators. An iterator records the collection's structural state at creation time. When a subsequent traversal operation detects that the state changed outside operations performed through the iterator itself, it may throw `ConcurrentModificationException`.

In implementations like `ArrayList`, the mechanism is typically based on a structural modification counter:

- The collection increments `modCount` on structural changes, such as adding or removing elements.
- The iterator stores the value at creation time in `expectedModCount`.
- When `next()` or a related operation is called, the iterator compares the two values.
- If they differ, the iterator throws CME.

This is a common implementation pattern, not a locking protocol prescribed for all collections. The notion of "structural modification" also depends on the collection. For `ArrayList`, replacing an element at an existing position via `set()` normally does not alter the structure; adding or removing elements does. Other collections may have their own rules.

Example of a bug that can occur even in a single thread:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Bình")) {
        names.remove(name); // Modifying collection outside the iterator.
    }
}
```

After `names.remove(name)` modifies the list's structure, the iterator's next operation may detect that `modCount` differs from `expectedModCount` and throw CME. This is not a two-thread scenario; a single thread invalidated its own iterator.

If the goal is to remove elements during traversal, use `Iterator.remove()` when the iterator supports it:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Bình")) {
        iterator.remove();
    }
}
```

Or use `removeIf()` when the removal condition can be expressed as a predicate:

```java
names.removeIf(name -> name.startsWith("B"));
```

These approaches clearly express the data modification and allow the collection to manage traversal state according to its contract.

## Why Is CME Not a Synchronization Mechanism?

Synchronization must ensure operations coordinate according to predictable rules. CME provides none of those guarantees.

| Required guarantee | What real synchronization needs | Does CME provide it? |
|---|---|---|
| Mutual exclusion | Only one thread at a time enters a critical section under the same lock | No. The exception does not lock the collection |
| Memory visibility | Happens-before relationship so reading threads see relevant writes from other threads | No. Throwing/catching CME creates no visibility protocol for collection data |
| Atomicity | A sequence of operations executes as an uninterrupted unit | No. An iterator may read partially before detecting a change |
| Detecting every race | Access control or synchronization tools with deterministic rules | No. Fail-fast is only best-effort |
| State recovery | Rollback, retry, or data reconstruction rules | No. CME does not undo changes that already occurred |

One thread can modify the collection after the iterator checks `modCount` but before it reads the next link or element. Without proper locking or synchronization, those operations can interleave. A single check detecting a change at one instant does not make the reads before and after it atomic.

Across multiple threads, internal state variables like the modification counter of an ordinary collection are not necessarily read/written via `volatile`, locks, or atomic operations. You must not assume a thread reading an iterator will always see every write from another thread. Under the Java Memory Model, the application must establish an appropriate happens-before relationship, such as using the same monitor, lock, volatile protocol, or a concurrent structure designed for that purpose.

Java documentation describes fail-fast behavior as best-effort and warns that it cannot be relied upon in the presence of unsynchronized concurrent modifications. Therefore, CME should only be viewed as an error-detection signal, not as a condition to decide whether data is safe.

## A Race Condition Does Not Necessarily Produce CME

Suppose thread A is traversing an `ArrayList` while thread B adds elements. Several outcomes are possible:

1. Thread A observes the changed counter and throws CME.
2. Thread A does not observe the change at the moment of the check and continues part of the operation.
3. Read and write operations interleave in various orders, producing results inconsistent with application expectations.

There is no guarantee that every run will follow the same branch. Observing CME repeatedly in testing does not turn best-effort behavior into an API guarantee.

Furthermore, catching CME and continuing to use the old iterator is unsafe:

```java
try {
    while (iterator.hasNext()) {
        process(iterator.next());
    }
} catch (ConcurrentModificationException ex) {
    // Do not assume the iterator still has valid state to continue.
}
```

After CME, the iterator may no longer satisfy the traversal's goal. If business logic requires retrying, create a new traversal on data protected by an appropriate synchronization or snapshot policy. Catching the exception does not replace that step.

## Approach 1: Synchronizing the Entire Traversal

If an ordinary collection must be used across multiple threads, a straightforward approach is protecting reads, writes, and the entire traversal with the same lock. With `Collections.synchronizedList`, the documentation requires clients to manually synchronize on the list object itself when iterating over it.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> shared = Collections.synchronizedList(new ArrayList<>());
shared.add("An");
shared.add("Bình");

// Reader holds the monitor throughout the entire traversal.
synchronized (shared) {
    Iterator<String> iterator = shared.iterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

Methods on the synchronized wrapper automatically synchronize on the same monitor. Thus, a writer thread calling `shared.add(...)` must also acquire that monitor; the add operation waits until the reader exits the `synchronized` block. If another thread modifies a separate backing list or accesses the collection through a path not obeying the same lock, this protection is insufficient.

The essential point is that the lock is held **for the entire duration of the traversal**, not merely when obtaining the iterator or calling each `next()`. Releasing the lock between calls still allows another thread to modify the collection between steps. Consider lock hold duration, as a long traversal can block writer threads for a long time.

For custom collections, you can use `synchronized` methods or a `ReentrantLock`, provided all relevant reads/writes and traversals follow the same locking discipline. Never lock on one object while a writer locks on another.

## Approach 2: Using a Snapshot When Stable Reads Are Needed

If a reader needs to traverse data at a point in time and does not need to see new updates during that pass, a snapshot is an option. The snapshot is created under proper synchronization, and the reader then traverses the copy without holding the lock during the entire processing.

Example with a synchronized list:

```java
List<String> snapshot;
synchronized (shared) {
    snapshot = new ArrayList<>(shared);
}

for (String item : snapshot) {
    process(item);
}
```

Copying occurs while holding the same monitor used by writers, so the list is captured consistently under that locking policy. Once the copy is created, writers can continue modifying `shared` while the reader processes the snapshot.

Points to consider:

- Creating a snapshot usually costs O(n) time and O(n) memory.
- A list copy is typically a **shallow copy**: element references are copied, while mutable element objects remain shared.
- If a deep snapshot is needed, object copying rules must be defined per domain logic.
- If copying a collection while a writer modifies it without a lock or safe snapshot mechanism, the copy can still be inconsistent.

`CopyOnWriteArrayList` is another option for read-heavy, write-rare workloads. Its iterator traverses an array snapshot from the time the iterator was created, does not throw CME due to later writes, and does not support `Iterator.remove()`. In exchange, each write allocates a new array copy, so write and memory overhead can be high.

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>();
names.add("An");
names.add("Bình");

Iterator<String> snapshotIterator = names.iterator();
names.add("Chi");

while (snapshotIterator.hasNext()) {
    System.out.println(snapshotIterator.next()); // Sees only An, Bình.
}
```

The iterator was created before Chi was added, so it still traverses the snapshot containing An and Bình. A new iterator created afterward will see all three elements. This is the collection's snapshot policy, not proof that CME can synchronize an `ArrayList`.

## Approach 3: Choosing a Concurrent Collection by Required Contract

Several collections in `java.util.concurrent` are designed for concurrent access and provide weakly consistent or snapshot iterators. These iterators do not use CME as a coordination mechanism. Clients must understand the exact consistency level each collection offers.

| Collection | Typical iterator behavior | When appropriate |
|---|---|---|
| `ConcurrentHashMap` | Weakly consistent; does not throw CME on concurrent updates; may reflect some changes during traversal | Traversing a map while other threads update it, without needing a strict snapshot |
| `ConcurrentLinkedQueue` | Weakly consistent; may observe elements per queue contract during concurrent updates | Concurrent queue needing traversal without locking the whole queue |
| `CopyOnWriteArrayList` | Snapshot at iterator creation time; does not see subsequent writes | Many readers, few writers, and stable traversal needed |
| `Collections.synchronizedList` | Individual operations synchronized; client must hold monitor for entire traversal | Wanting an ordinary list with a single shared lock |

Weakly consistent does not mean snapshot. The iterator may see some updates made after creation, but does not necessarily see all changes occurring during traversal. If an algorithm needs an exact point-in-time state, choose a snapshot or lock to protect capturing the data.

Do not switch to a concurrent collection merely to avoid CME. Choose based on ordering, consistency, read/write frequency, tolerance for stale data, and memory cost.

## Comparing the Options

| Need | Solution to consider | Trade-offs |
|---|---|---|
| Single thread removing elements during traversal | `Iterator.remove()` or `removeIf()` | Applies only if the collection supports removal |
| Multiple threads sharing a list needing protected state | Synchronized wrapper or shared lock | Must hold lock across entire traversal; may reduce concurrency |
| Reader needs stable snapshot before lengthy processing | Create snapshot under lock or use copy-on-write collection | Memory overhead; copies are typically shallow |
| Reading during updates, accepting weakly consistent observation | Appropriate concurrent collection | No strictly consistent snapshot |
| Detecting collection-modification bugs in single-threaded traversal | Fail-fast iterator | Best-effort only, not a protection mechanism |

## Testing with JUnit 5

Fail-fast tests should verify the specific behavior of an implementation, not assert that CME always occurs with multiple threads. A deterministic structural modification on the same thread can test `ArrayList`'s iterator:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class FailFastIteratorTest {
    @Test
    void arrayListIteratorDetectsExternalStructuralChange() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        values.add("C"); // Structural change outside the iterator.

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void iteratorRemoveIsAnAllowedMutationPath() {
        List<String> values = new ArrayList<>(List.of("A", "B", "C"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals(List.of("B", "C"), values);
    }
}
```

You can test the snapshot policy of `CopyOnWriteArrayList`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIteratorTest {
    @Test
    void copyOnWriteIteratorSeesSnapshotAtCreation() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        values.add("C");

        List<String> seen = new ArrayList<>();
        iterator.forEachRemaining(seen::add);

        assertEquals(List.of("A", "B"), seen);
        assertEquals(List.of("A", "B", "C"), values);
    }
}
```

These two tests demonstrate two different contracts: `ArrayList`'s fail-fast iterator detects an external structural modification in a deterministic single-threaded scenario; `CopyOnWriteArrayList`'s iterator continues traversing the old snapshot. They do not prove that CME is a way to synchronize threads.

To test multi-threaded synchronization logic, verify the chosen locking policy or concurrent API using tests with explicit thread coordination. Avoid writing tests that simply launch two threads and expect CME to appear: that outcome depends on execution scheduling and is not guaranteed by Java.

## Common Design Mistakes

- **Catching CME and continuing the old iterator:** the iterator may have lost valid state; redesign the traversal or create a new snapshot.
- **Using CME as a locking signal:** the exception does not prevent other threads from accessing the collection.
- **Locking only when calling `iterator()`:** a writer can still modify the collection between `hasNext()` and `next()` calls.
- **Locking only each individual read:** steps across the entire traversal are no longer protected as a unit.
- **Assuming no CME means no race condition:** fail-fast is best-effort, so not throwing an exception does not prove data is safe.
- **Treating every concurrent iterator as a snapshot:** weakly consistent iterators have a different contract from snapshot iterators.
- **Forgetting to synchronize writers on the same monitor:** a synchronized wrapper only helps when all operations coordinate properly on the same lock object.
- **Using copy-on-write for write-heavy workloads:** each write can copy the array and significantly increase overhead.

## Key Takeaways

`ConcurrentModificationException` is a signal that detects certain collection modifications incompatible with a fail-fast iterator. It can occur on a single thread and may fail to appear during unsynchronized multi-threaded access. CME provides neither locking, memory visibility, atomicity, nor rollback capability. Use `Iterator.remove()` for iterator-supported removals, synchronize the entire traversal with the same lock, create consistent snapshots, or select a concurrent collection matching the consistency level your application requires.
