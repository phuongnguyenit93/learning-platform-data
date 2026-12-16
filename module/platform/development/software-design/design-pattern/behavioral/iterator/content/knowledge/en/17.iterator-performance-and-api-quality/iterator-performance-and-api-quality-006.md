# Read and Write Performance Trade-Offs When Using CopyOnWriteArrayList

## Learning Objectives

After this lesson, you will be able to:

- Explain how `CopyOnWriteArrayList` stores data and creates snapshots for iterators.
- Analyze why read and traversal operations are usually cheap while write operations incur copying overhead.
- Predict which changes an iterator sees when the list is updated during traversal.
- Recognize the limits of thread safety, especially with compound operations and mutable elements.
- Choose `CopyOnWriteArrayList` for read-heavy, write-rare workloads and recognize when to use another structure.
- Evaluate trade-offs using metrics on latency, memory allocation, and update frequency.

## Problem: Many Reader Threads, Few Writer Threads

Consider an application with a list of event listeners. Each time an event occurs, the application traverses the list to invoke every listener. Listeners can be registered or unregistered while the application is running, though those operations are far rarer than publishing events.

With an `ArrayList`, traversal is very efficient when there are no concurrent updates. However, if one thread structurally modifies the list while another thread is using an iterator, the fail-fast iterator may throw `ConcurrentModificationException`. We could lock the list for the entire traversal, yet while the lock is held, threads registering or unregistering listeners must wait.

`CopyOnWriteArrayList<E>` solves the read-heavy, write-rare scenario by creating a new array whenever a mutating operation occurs. Reader threads continue using the current array; an already-created iterator holds a reference to the array at the time the iterator was created. Consequently, traversal needs no lock to protect the array structure and is unaffected by subsequent writes.

In return, every write operation that actually changes the list must copy the array. This is a deliberate trade-off: shifting cost from very frequent reads to much rarer updates.

## The Copy-on-Write Mechanism

`CopyOnWriteArrayList` stores elements in an internal array. When adding, removing, or replacing elements, the implementation allocates a new array containing the updated result and publishes the new array. Readers already using the old array can continue reading it; they do not see the new state until starting a new read operation or a new traversal pass.

```mermaid
flowchart TD
    A[Current array: A B C] --> B[Iterator I is created]
    B --> C[I holds snapshot A B C]
    A --> D[Writer thread adds D]
    D --> E[Allocate new array: A B C D]
    E --> F[Publish new array]
    C --> G[I continues reading A B C]
    F --> H[New iterator sees A B C D]
```

The old iterator holds snapshot `A, B, C`; a new iterator created after the update sees `A, B, C, D`. The old array is reclaimed once no references retain it—for example, when the old iterator and other variables are no longer in use.

Crucially, copy-on-write copies the **array of references**, not a deep copy of the objects. If an element is a mutable object, the snapshot still references that exact object. Mutations to internal object state are not isolated just because the list uses copy-on-write.

## Snapshot Iterators and Traversal Semantics

The iterator provided by `CopyOnWriteArrayList` is a snapshot iterator. It captures the array at the time the iterator is created and continues traversing that array even if the list is updated afterward.

Consequences:

- The iterator does not throw `ConcurrentModificationException` simply because another thread adds or removes elements from the list.
- Elements added after the iterator was created do not appear in the current traversal.
- Elements removed after the iterator was created may still appear in the current traversal because the old snapshot still contains those references.
- A new iterator uses the latest array state as of when that iterator was created.
- Mutating operations through the iterator such as `remove()`, `set()`, and `add()` are unsupported and throw `UnsupportedOperationException`.

Example:

```java
CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>(
        Arrays.asList("An", "Bình", "Chi")
);

Iterator<String> oldIterator = names.iterator();
names.add("Dung");
names.remove("Bình");

while (oldIterator.hasNext()) {
    System.out.println(oldIterator.next());
}
// An, Bình, Chi

for (String name : names) {
    System.out.println(name);
}
// An, Chi, Dung
```

The first loop still sees `Bình` and does not yet see `Dung` because the iterator was created before both writes. The second loop creates a new iterator and thus sees the current state.

### Snapshots Are Structurally Stable, Not Deep Copies

The example above uses `String`, an immutable type. With mutable objects, the iterator still holds references to the objects, so it can observe internal state mutations:

```java
final class UserState {
    private volatile String status;

    UserState(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }

    void setStatus(String status) {
        this.status = status;
    }
}

CopyOnWriteArrayList<UserState> users = new CopyOnWriteArrayList<>();
UserState user = new UserState("ACTIVE");
users.add(user);

Iterator<UserState> snapshot = users.iterator();
user.setStatus("DISABLED");

System.out.println(snapshot.next().status()); // DISABLED
```

The snapshot protects the list structure and the references in the array; it does not freeze the state of each object. The `volatile` field in the example clarifies cross-thread publication of mutable state. In real applications, use immutable objects or appropriate synchronization for per-element internal state.

## Read and Write Costs

The main trade-off of `CopyOnWriteArrayList` appears in complexity and memory allocation.

| Operation | Typical cost | Explanation |
|---|---:|---|
| `get(index)` | O(1) | Reads one slot from the current array. |
| `size()` | O(1) | Reads the current element count. |
| Creating an iterator | O(1) | Captures a reference to the current array as a snapshot; does not copy the entire array. |
| Traversing `n` elements | O(n) | Reads the snapshot array sequentially without holding a lock during traversal. |
| `contains(value)` / search | O(n) | Compares elements sequentially. |
| `add(value)` | O(n) | Allocates a larger new array and copies existing elements. |
| `remove(value)` | O(n) | Finds the element and, if removed, allocates a new array containing the remaining elements. |
| `set(index, value)` | O(n) | Allocates a new array to replace the reference at one index. |
| `addIfAbsent(value)` | O(n) | Checks existing elements and copies the array if adding is needed. |

These costs describe typical growth rates, not absolute timing guarantees. For example, `remove(value)` does not need to allocate a new array if the element is not found; array size, `equals` cost, writer contention, and the allocator all influence actual runtime.

### Example of Data Volume Copied

Suppose a list has 10,000 elements and the application adds one new listener. A single add must allocate a new array, copy roughly 10,000 references, and write the new reference at the end. If the application adds 1,000 elements one by one, the total number of copied references can be on the order of millions.

Conversely, if the application traverses the list 100,000 times while updating it only a few times, the cost of creating iterators and reading the snapshot array is far lower than locking and copying the list for every read. This is why the structure suits small or medium lists where read frequency vastly exceeds write frequency.

### Temporary Memory and Garbage Collection

Each write allocates a new array. During an update, the old array and the new array coexist. If many old iterators are kept alive, they continue retaining references to old snapshot arrays; the garbage collector only reclaims those arrays once no references remain.

Therefore, the cost of copy-on-write is not just CPU copy instructions. It also includes:

- Memory allocated for a new array on every update.
- Garbage collection pressure when updates happen frequently.
- Memory retained by long-lived iterators or snapshots.
- Peak memory when multiple array generations remain referenced simultaneously.

If the list is large, many iterators live long, and updates happen continuously, memory pressure can become a problem even though read operations remain fast.

## When Is CopyOnWriteArrayList Suitable?

Consider `CopyOnWriteArrayList` when all of the following traits hold:

- Reads or traversals happen far more frequently than updates.
- The list is small or medium-sized, manageable enough to copy the array on writes.
- Readers need to traverse a stable snapshot without holding locks.
- Not seeing newly added elements during an in-progress traversal is acceptable.
- Removed elements still appearing in an existing snapshot is acceptable.
- Mutating operations through the iterator are not an API requirement.

Real-world examples:

1. Listener or subscriber lists: events are published frequently, while registration/unregistration is rare.
2. Lists of initialized handlers or plugins: queried often, reconfigured rarely.
3. Callback lists in desktop applications: many events read handler lists, handler sets rarely change.
4. Rule or route lists updated in batches: many threads read the current version while one thread publishes a new version.

Do not choose this structure merely because the application is multithreaded. If writes are frequent, the list is large, or in-place iterator modification is needed, copying cost can outweigh read benefits.

## Example: Listener List in an Event System

An event dispatcher usually traverses every listener on each event dispatch. Registration and unregistration occur far less often than dispatches. This workload is well suited to illustrating `CopyOnWriteArrayList`.

```java
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Consumer;

public final class EventBus<E> {
    private final CopyOnWriteArrayList<Consumer<E>> listeners =
            new CopyOnWriteArrayList<>();

    public void subscribe(Consumer<E> listener) {
        listeners.addIfAbsent(listener);
    }

    public void unsubscribe(Consumer<E> listener) {
        listeners.remove(listener);
    }

    public void publish(E event) {
        for (Consumer<E> listener : listeners) {
            listener.accept(event);
        }
    }

    public int listenerCount() {
        return listeners.size();
    }
}
```

`publish()` obtains a snapshot iterator when the `for-each` loop starts. If a listener unsubscribes itself while receiving an event, it may still appear in the current snapshot, yet it will not be present in the snapshot of the next event dispatch. Listeners registered mid-dispatch also appear only in new traversals.

`addIfAbsent()` avoids adding a listener that is already present according to object `equals()`. It is a single operation designed for check-and-add. Do not replace it with `contains()` followed by `add()`, because the two separate calls can interleave with another thread:

```java
// Not atomic: two threads may both observe the listener is absent.
if (!listeners.contains(listener)) {
    listeners.add(listener);
}

// Use the operation designed for check-and-add.
listeners.addIfAbsent(listener);
```

If you need to ensure a listener registers only once by object identity, define `equals()`/`hashCode()` accordingly or wrap it with an explicit identity wrapper. `addIfAbsent` uses equality, not `==` by default.

## Thread Safety Does Not Mean Every Sequence of Operations Is Atomic

`CopyOnWriteArrayList` supports concurrent reads and updates without corrupting its internal structure. However, individual method safety does not automatically turn a sequence of multiple method calls into an atomic transaction.

For example, the following snippet has a race condition:

```java
if (!listeners.contains(listener)) {
    listeners.add(listener);
}
```

Two threads can both check before either adds the element, and then both add it. Use `addIfAbsent` if the intent is adding only when absent.

Another example is reading `size()` and then calling `get(index)`:

```java
int last = listeners.size() - 1;
if (last >= 0) {
    Consumer<Event> listener = listeners.get(last);
}
```

If another thread removes an element between the two calls, `get(last)` may no longer be valid. If a consistent state across multiple steps is required, obtain a snapshot iterator or call `toArray()` to work over an explicit snapshot.

Individual operations such as `add`, `remove`, `set`, and `addIfAbsent` are synchronized internally by the implementation. That does not guarantee an arbitrary group of operations across the list and other objects executes as an un-interleaved unit.

### Safe Publication of Elements and Internal Element State

Java concurrent collections define memory effects for placing an object into a collection: actions occurring prior to placing an element into `CopyOnWriteArrayList` have a happens-before relationship with actions accessing or removing that element in another thread after the element is observed.

This ensures safe publication of fields initialized before adding the element. Yet if the object continues mutating after insertion, the list does not automatically synchronize every field inside the object. Use immutable objects, `volatile` fields, locks, or suitable concurrency mechanisms for mutable state.

## Iterator Operations Do Not Support Modification

Iterators and `ListIterator`s of `CopyOnWriteArrayList` read from a snapshot. Because the snapshot is not a region meant for direct mutation, iterator operations `remove`, `set`, and `add` throw `UnsupportedOperationException`.

```java
CopyOnWriteArrayList<String> values = new CopyOnWriteArrayList<>();
values.add("A");
values.add("B");

Iterator<String> iterator = values.iterator();
iterator.next();
iterator.remove(); // UnsupportedOperationException
```

If removing an element is needed, call the operation on the list:

```java
values.remove("A");
```

Note that an iterator created before the removal still traverses the old snapshot. A new iterator sees the list after removal. If logic needs to remove multiple elements, `removeIf` can be called on the list; it builds a new array state matching the filtered result.

```java
values.removeIf(value -> value.startsWith("temp-"));
```

Do not use `CopyOnWriteArrayList`'s iterator expecting `iterator.remove()` to modify the collection. The snapshot iterator contract deliberately omits mutation through traversal.

## Comparison with Other Options

| Option | Traversal behavior during updates | Update cost | Suitable when |
|---|---|---|---|
| Unsynchronized `ArrayList` | Structural edits outside the iterator may fail-fast; not safe for concurrent access. | Append O(1) amortized; insert/remove can be O(n). | Single-threaded or with explicit external synchronization. |
| `Collections.synchronizedList(new ArrayList<>())` | Must hold the lock on the list for the entire traversal. | Updates in place; usually does not copy the whole array per operation. | Reads/writes share one lock and lock contention is acceptable. |
| `CopyOnWriteArrayList` | Snapshot iterator; does not see new updates in an already-created traversal. | Each mutating write is typically O(n) due to array copying. | Read-heavy, write-rare, and snapshot traversal is beneficial. |
| `ConcurrentLinkedQueue` | Weakly consistent iterator, not a fixed snapshot. | Queue-based add/remove without copying the whole array. | Concurrent queue needed, no indexed access needed. |
| `ConcurrentHashMap` | Weakly consistent iterators on views. | Per-key updates without copying the entire list. | Key-value data or unique key sets. |

With `Collections.synchronizedList`, you must synchronize on the list itself across the entire loop:

```java
List<String> synchronizedNames =
        Collections.synchronizedList(new ArrayList<>());

synchronized (synchronizedNames) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

The lock protects the traversal, yet can force writer threads to wait. With `CopyOnWriteArrayList`, writers can publish a new array while older iterators continue traversing their snapshots. The choice depends on whether the application prioritizes lock-free snapshots or in-place writes under a lock.

## Measure the Workload Before Choosing

Do not decide based solely on a "read-heavy" label. Measure list size, write frequency, iterator lifetime, and thread contention rates.

Metrics to observe:

- Average and maximum number of elements in the list.
- Calls per second to `get`, `contains`, traversal, and iterator creation.
- Calls per second to `add`, `remove`, `set`, and `addIfAbsent`.
- p50/p95/p99 latency for read and write operations.
- Allocation rate per second, GC pause time, and heap peak.
- Number of long-lived iterators and how long they retain old snapshots.
- Number of writer threads updating the list concurrently and write wait time.

When benchmarking, use a tool like JMH to avoid skew from warm-up, JIT compilation, dead-code elimination, and manual timing. Compare identical workloads, identical data sizes, and identical thread counts. Measure both throughput and tail latency; a structure with high read throughput can still cause high write latency when the list is long.

## Testing Snapshot Semantics and Mutation Limits

Tests should verify the snapshot policy, concurrent readability, and that the iterator does not support modification.

| Case | Expected outcome |
|---|---|
| Create iterator then add element | Old iterator does not see the new element. |
| Create iterator then remove element | Old iterator may still return the element removed from the current list. |
| Create new iterator after update | New iterator sees the list state at creation time. |
| Write while iterator is traversing | Snapshot iterator proceeds without throwing `ConcurrentModificationException` due to that change. |
| Call `iterator.remove()` | Throws `UnsupportedOperationException`. |
| Call `ListIterator.set()` or `add()` | Throws `UnsupportedOperationException`. |
| Add same element via `addIfAbsent` | Adds only if no equal element by `equals()` already exists. |
| Mutable element changes internal state | Snapshot still references that object; internal state needs separate synchronization. |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.Iterator;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class CopyOnWriteArrayListTest {
    @Test
    void iteratorKeepsSnapshotAfterAddAndRemove() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> oldIterator = values.iterator();

        values.add("D");
        values.remove("B");

        assertEquals(Arrays.asList("A", "B", "C"), drain(oldIterator));
        assertEquals(Arrays.asList("A", "C", "D"), values);
    }

    @Test
    void iteratorMutationIsUnsupported() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void listIteratorMutationIsUnsupported() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertThrows(UnsupportedOperationException.class, () -> iterator.add("C"));
        assertEquals("A", iterator.next());
        assertThrows(UnsupportedOperationException.class, () -> iterator.set("A2"));
    }

    @Test
    void addIfAbsentUsesEquality() {
        CopyOnWriteArrayList<String> values = new CopyOnWriteArrayList<>();

        assertEquals(true, values.addIfAbsent(new String("listener")));
        assertEquals(false, values.addIfAbsent(new String("listener")));
        assertEquals(1, values.size());
    }

    private static <T> java.util.List<T> drain(Iterator<T> iterator) {
        java.util.List<T> result = new java.util.ArrayList<>();
        while (iterator.hasNext()) {
            result.add(iterator.next());
        }
        return result;
    }
}
```

The tests above run in a single thread to verify the snapshot contract. Multithreaded tests should use explicit synchronization like latches/barriers to control event ordering; avoid `Thread.sleep()` to assume a thread has reached a particular point.

## Decision Checklist

You can ask the following questions before choosing `CopyOnWriteArrayList`:

1. Are reads and traversals many times more frequent than writes?
2. Is the list small enough to copy the entire array on writes?
3. Can the application accept iterators continuing to see an old snapshot?
4. Is it acceptable that iterators do not support `remove`, `set`, and `add`?
5. Are elements immutable or equipped with their own synchronization?
6. Do benchmark numbers confirm write and allocation costs fit within budget?

If the answers align, `CopyOnWriteArrayList` can simplify concurrent traversal. If updates are frequent, the list is large, iterators must observe fresh data, or mutation through the iterator is required, consider a locked `ArrayList`, a synchronized list, or another concurrent structure suited to the data semantics.

## Conclusion

`CopyOnWriteArrayList` shifts cost from reads to writes. Indexed reads and creating snapshot iterators are usually cheap; every list-modifying write must allocate a new array, copy references, and generate allocation/GC pressure. The iterator preserves a snapshot as of creation time, does not throw `ConcurrentModificationException` merely because the list changed, yet does not see newer updates and does not support modification through the iterator. This structure fits small or medium lists with very frequent reads/traversals and rare updates; the final choice should rest on snapshot semantics and benchmark metrics from a realistic workload.
