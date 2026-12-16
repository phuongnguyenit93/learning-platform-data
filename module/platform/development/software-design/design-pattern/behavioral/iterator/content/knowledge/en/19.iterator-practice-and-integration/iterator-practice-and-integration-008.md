# Comparing Locked, Snapshot, and Weakly Consistent Iteration

When multiple threads concurrently read and update a collection, what an iterator sees depends on the synchronization mechanism and the collection's contract. Three common approaches are holding a lock throughout traversal, iterating over a point-in-time snapshot, and using a concurrent collection's weakly consistent iterator. Each approach provides different guarantees regarding observed data, lock hold duration, and update cost.

The goal of an Iterator pattern consumer is to process elements sequentially without depending on the storage structure. However, when integrating into a multi-threaded program, merely knowing how to call `hasNext()` and `next()` is not enough: you must understand which modifications an iterator can observe and choose an iteration strategy that fits the business requirements.

## 1. Locked Iteration: Keeping the Collection Stable During Traversal

With `Collections.synchronizedList`, the wrapper's methods are synchronized. However, the returned iterator still needs protection throughout the entire traversal process. The Java documentation requires callers to synchronize manually on the wrapper list itself when using its iterator, `Spliterator`, or `Stream`.

```java
List<String> items = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Bình", "Chi"))
);

List<String> result = new ArrayList<>();
synchronized (items) {
    Iterator<String> iterator = items.iterator();
    while (iterator.hasNext()) {
        result.add(iterator.next());
    }
}
```

The lock is held from before creating the iterator until traversal finishes. Another thread calling `items.add(...)` or `items.remove(...)` through the wrapper will have to wait to acquire the same lock. Thus, inside the synchronized block, the list structure is not altered by operations following the same locking protocol.

An important condition is that all threads must use the same wrapper and the same locking rule. Do not keep a reference to the backing list to mutate it directly, and do not synchronize on an object other than `items`. If a thread modifies the list structure without acquiring this lock, the traversal guarantee no longer holds.

Locking lets the traversal observe a stable state inside the critical section, but it can force writer threads to wait a long time. Keep the work inside the locked block brief. Avoid calling external code, callbacks, I/O operations, or expensive processing while holding the lock; such operations can prolong wait times or create deadlock risks.

## 2. Snapshot Iteration: Separating Read Time from Processing Time

There are two common ways to perform snapshot iteration.

**Creating a copy under a lock.** For a list guarded by a monitor, copy the contents inside the synchronized block and then traverse the copy after releasing the lock:

```java
List<String> snapshot;
synchronized (items) {
    snapshot = new ArrayList<>(items);
}

for (String item : snapshot) {
    process(item);
}
```

The copy captures the structural state at the time of copying. Other threads can continue updating the original list while the program processes the copy. This approach reduces lock hold time, at the cost of allocating and copying `O(n)` elements. This is a shallow copy: element references are copied, but the objects they point to are not cloned. If elements are mutable objects, internal state changes to those objects may still be visible across threads; a deep snapshot requires an appropriate object-copying design.

**Using a built-in snapshot iterator.** `CopyOnWriteArrayList` creates an iterator bound to the internal array at the moment the iterator is created:

```java
CopyOnWriteArrayList<String> items =
    new CopyOnWriteArrayList<>(Arrays.asList("An", "Bình"));

Iterator<String> iterator = items.iterator();
items.add("Chi");
items.remove("An");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

The old iterator still traverses `"An"` and `"Bình"`; a new iterator will see `"Bình"` and `"Chi"`. `CopyOnWriteArrayList`'s iterator does not support `remove()`, `set()`, or `add()` through the iterator. Write operations on the list create a new array, so this approach fits workloads with frequent reads/traversals and relatively infrequent updates. If writes are frequent on a large list, the cost of copying the array on every mutation can be high.

## 3. Weakly Consistent Iteration: Continuing While the Collection Changes

Concurrent collections such as `ConcurrentHashMap` provide weakly consistent iterators. The iterator can continue traversing while other threads update the collection and does not throw `ConcurrentModificationException` solely due to those updates. The iterator may reflect some changes occurring after it was created, but it does not provide a fixed snapshot of the entire collection.

Example with a map:

```java
ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
map.put(1, "mot");
map.put(2, "hai");

Iterator<Map.Entry<Integer, String>> iterator =
    map.entrySet().iterator();

map.remove(2);
map.put(3, "ba");

while (iterator.hasNext()) {
    Map.Entry<Integer, String> entry = iterator.next();
    process(entry.getKey(), entry.getValue());
}
```

The traversal may or may not see the new mapping for key `3`; it may also have already observed the mapping for key `2` before the removal occurred. Do not assume a fixed order, exact element count, or exact set of keys that the iterator will return. Use this approach when the application accepts approximate observation per the collection's contract and needs to avoid locking the entire traversal.

Weak consistency does not mean an iterator can be safely shared across multiple threads. Typically, a single thread should own and call `hasNext()`/`next()` on the iterator; other threads can update the collection via its concurrent API. The thread safety of `ConcurrentHashMap` does not automatically make every iterator an object that can be called concurrently from multiple threads.

## 4. Comparing the Three Strategies

| Criterion | Locked Iteration | Snapshot Iteration | Weakly Consistent Iteration |
| --- | --- | --- | --- |
| Observed data | Stable state inside the locked region if all threads follow the same lock | State at the time of creating the copy or iterator | May reflect part of the changes occurring during traversal |
| Updates during traversal | Writer threads must wait for the lock | Writer threads proceed on the original collection | Writer threads proceed via the concurrent API |
| Exceptions from modification | Avoid structural edits outside the lock; iterators can often fail-fast if violated | Snapshot iterator does not lose its snapshot due to original structural edits | Iterator is designed to continue during concurrent updates |
| Primary cost | Lock contention and lock hold duration | Allocating/copying data; CopyOnWrite copies array on write | Concurrent structure has its own coordination cost; does not lock whole traversal |
| Suitable when | Need to operate on a stable state and updates can wait | Need stable processing outside the lock, read-heavy and write-light | Need to continue traversing during updates and accept no snapshot |

No single strategy is always best. The decision depends on whether business logic requires seeing a consistent point-in-time state or merely processing elements observed by the iterator under the collection's contract.

## 5. Testing Locked Iteration with Deterministic Operation Ordering

The following test holds the lock on the wrapper during traversal. The writer thread signals that it has started before calling `add`; because `synchronizedList`'s `add` uses the same monitor, the write can only complete after the traversal releases the lock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class LockedIterationTest {
    @Test
    void writerUpdatesAfterLockedTraversalCompletes() throws Exception {
        List<String> items = Collections.synchronizedList(
            new ArrayList<>(Arrays.asList("An", "Bình"))
        );
        CountDownLatch writerStarted = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        List<String> observed = new ArrayList<>();

        try {
            Future<?> update;
            synchronized (items) {
                update = executor.submit(() -> {
                    writerStarted.countDown();
                    items.add("Chi");
                });

                assertTrue(writerStarted.await(5, TimeUnit.SECONDS));
                for (String item : items) {
                    observed.add(item);
                }
            }

            update.get(5, TimeUnit.SECONDS);
            assertEquals(Arrays.asList("An", "Bình"), observed);
            assertEquals(Arrays.asList("An", "Bình", "Chi"), items);
        } finally {
            executor.shutdownNow();
        }
    }
}
```

The assertions above verify that the traversal read the state before the write could complete, while the original list holds the new element after the `Future` finishes. Do not use `Thread.sleep()` to guess when the writer runs. In production code, all read or write operations coordinating on the list must follow the same locking protocol.

## 6. Testing Snapshot Iterators

With `CopyOnWriteArrayList`, the full result can be asserted because the snapshot contract precisely determines the old iterator's contents:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIterationTest {
    @Test
    void oldIteratorSeesTheArrayFromItsCreationTime() {
        CopyOnWriteArrayList<String> items =
            new CopyOnWriteArrayList<>(Arrays.asList("An", "Bình"));
        Iterator<String> oldIterator = items.iterator();

        items.add("Chi");
        items.remove("An");

        List<String> observed = new ArrayList<>();
        oldIterator.forEachRemaining(observed::add);

        assertEquals(Arrays.asList("An", "Bình"), observed);
        assertEquals(Arrays.asList("Bình", "Chi"), items);
    }
}
```

If this test sees `"Chi"` in `observed` or no longer sees `"An"`, the iterator may have been created at the wrong time or the code is not using the right collection type. When copying a snapshot manually from a regular list, protect the copy operation with the same lock used by writer threads; otherwise, the copy operation itself may encounter mid-flight updates.

## 7. Testing Weakly Consistent Iterators Without Assuming Exact Results

With `ConcurrentHashMap`, verify that the iterator continues traversing after the map is updated, while asserting only that observed mappings belong to valid values. Do not compare the entire observed list against a fixed order:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;

class WeaklyConsistentIterationTest {
    @Test
    void iteratorContinuesAcrossMapUpdates() {
        ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
        map.put(1, "mot");
        map.put(2, "hai");

        Iterator<Map.Entry<Integer, String>> iterator =
            map.entrySet().iterator();
        List<Map.Entry<Integer, String>> observed = new ArrayList<>();

        observed.add(iterator.next());
        map.remove(2);
        map.put(3, "ba");

        while (iterator.hasNext()) {
            observed.add(iterator.next());
        }

        assertTrue(observed.stream().allMatch(entry ->
            (Integer.valueOf(1).equals(entry.getKey()) && "mot".equals(entry.getValue()))
                || (Integer.valueOf(2).equals(entry.getKey()) && "hai".equals(entry.getValue()))
                || (Integer.valueOf(3).equals(entry.getKey()) && "ba".equals(entry.getValue()))
        ));
        assertFalse(map.containsKey(2));
        assertTrue("ba".equals(map.get(3)));
    }
}
```

This test updates the map after the iterator is created and has returned one element. The iterator may or may not see the change, so assertions only verify that observed mappings are valid and the map's final state is correct. To test true coordination between two threads, move the `remove`/`put` operations to an `ExecutorService` and wait for `Future.get()` before continuing traversal; keep the same principle of not asserting which keys the iterator must see or how many elements it must return.

## 8. Choosing a Strategy in an Integration Scenario

Suppose a service processes a list of pending tasks. A user requests exporting a report of all tasks at a given point in time, while other threads continue adding and removing tasks.

- If the report must reflect the exact state at the start time, take a lock-protected snapshot or use an appropriate snapshot collection. Then process the report outside the lock.
- If the report needs to traverse a shared list directly and writes can wait briefly, you can lock for the duration of the traversal. Limit the work performed inside the locked region.
- If this is a monitoring screen that only needs to display items observed during updates, a collection with a weakly consistent iterator may be suitable. The UI must tolerate data changing between refreshes.

Before implementing, define clearly what "consistent" means to the user: an identical snapshot, a stable state inside a locked region, or a traversal that may reflect updates. Then choose the collection and iterator with the corresponding contract. Do not infer API guarantees from coincidental output observed in a single run.

## Key Takeaways

- Locked iteration protects the collection structure during traversal when all threads adhere to the same lock; in return, writer threads may have to wait.
- A snapshot iterator or a copy created under a lock allows processing data after releasing the lock; ordinary copies are shallow copies.
- `CopyOnWriteArrayList` suits read-heavy, write-light workloads; older iterators retain a snapshot from creation time.
- Weakly consistent iterators such as `ConcurrentHashMap`'s can continue across updates, but do not guarantee a fixed set of elements or order.
- Tests must assert the exact contract of the chosen strategy; never use `sleep()` or accidental scheduling as test conditions.
