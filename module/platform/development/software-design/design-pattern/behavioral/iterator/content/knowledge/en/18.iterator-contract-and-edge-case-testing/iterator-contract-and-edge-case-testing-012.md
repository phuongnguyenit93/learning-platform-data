# Testing Snapshot and Weakly Consistent Iterators by Guarantees Rather Than Arbitrary Scheduling

When a collection changes while an iterator is active, traversal results depend on the contract of the specific collection. Some iterators hold a snapshot at the moment of creation, some allow concurrent updates and reflect part of the changes, and fail-fast iterators may detect structural changes outside the iterator. Therefore, a good test must start from the documented guarantees of the collection type, and test those exact guarantees.

You should not write concurrency tests by creating a race between two threads and expecting a fixed element order or a fixed result count. OS and VM scheduling can vary between runs. Control necessary milestones with latches or futures, while asserting only what the contract genuinely guarantees.

## 1. Three Behavioral Categories to Distinguish

### Fail-Fast Iterators

Standard collections like `ArrayList` and `LinkedList` have fail-fast iterators. If the collection's structure changes outside the iterator during traversal, the iterator may throw `ConcurrentModificationException`. This mechanism helps catch some collection-usage bugs, but is best-effort only. Programs must not rely on every concurrent modification reliably triggering an exception.

Hence, do not write tests such as "if another thread modifies the collection, `ConcurrentModificationException` must definitely be thrown." Results can depend on when the iterator checks modification state. To test modifying elements on the same thread, use `Iterator.remove()` or `ListIterator` per their contracts.

### Snapshot Iterators

`CopyOnWriteArrayList` provides an iterator traversing a snapshot of the internal array at the moment the iterator was created. Subsequent changes to the list do not alter the elements seen by that iterator. A new iterator created after the changes will see the new state. Snapshot iterators do not throw `ConcurrentModificationException` due to those changes; `remove()` on the iterator is unsupported and throws `UnsupportedOperationException`.

This is a strong guarantee and can be tested with deterministic operation ordering: create the iterator, modify the list, then read the old iterator. There is no need to spawn racing threads or use `Thread.sleep()`.

### Weakly Consistent Iterators

Some concurrent collections, such as `ConcurrentHashMap`, provide weakly consistent iterators. The iterator can be used while the collection is updated; it does not throw `ConcurrentModificationException` merely because of those updates. It may reflect some changes occurring after the iterator was created, yet does not promise a fixed snapshot like `CopyOnWriteArrayList`.

Consequently, while traversing a `ConcurrentHashMap`, you should not assert that the iterator must see every new key, must omit every deleted key, must return an exact set of keys, or must follow a specific order. Check the guarantees that truly matter—for example, that the iterator continues working without `ConcurrentModificationException`, returned mappings belong to the valid data domain, and the final map state reflects completed update operations.

"Weakly consistent" does not mean arbitrary results or corrupted data. It means the iterator does not provide an atomic snapshot of the entire collection; the degree of visibility into changes is determined by each collection's contract. Also read the documentation of the specific type rather than generalizing `ConcurrentHashMap`'s behavior to all concurrent collections.

| Iterator type | What can be asserted in tests | What should not be asserted |
| --- | --- | --- |
| Fail-fast (`ArrayList`, `LinkedList`) | Use iterator mutation APIs to keep iterator valid; `ConcurrentModificationException` is a bug-detection signal | Every external modification must always throw an exception |
| Snapshot (`CopyOnWriteArrayList`) | Old iterator traverses exact state at creation time; new iterator sees new state | Old iterator must see elements added after it was created |
| Weakly consistent (`ConcurrentHashMap`) | Can continue traversing during updates; does not throw `ConcurrentModificationException` from concurrent updates | Element set, count, and order must match a specific snapshot |

## 2. Testing the Snapshot Iterator of `CopyOnWriteArrayList`

Create the iterator first, modify the list, then compare the contents provided by the old iterator and the current list:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIteratorTest {
    @Test
    void iteratorKeepsTheSnapshotTakenAtCreation() {
        CopyOnWriteArrayList<String> items =
            new CopyOnWriteArrayList<>(Arrays.asList("An", "Bình"));

        Iterator<String> oldIterator = items.iterator();

        items.add("Chi");
        items.remove("An");

        List<String> oldView = new ArrayList<>();
        oldIterator.forEachRemaining(oldView::add);

        assertEquals(Arrays.asList("An", "Bình"), oldView);
        assertEquals(Arrays.asList("Bình", "Chi"), items);
    }
}
```

This test has a deterministic result because the iterator was created before both modifications. `oldView` must contain the exact two elements of the initial snapshot, while `items` contains the new state. If an iterator is created after adding and removing, the new iterator traverses the new state.

You can separately test that the snapshot iterator does not support removal:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIteratorRemoveTest {
    @Test
    void removeIsNotSupportedByCopyOnWriteArrayListIterator() {
        CopyOnWriteArrayList<String> items =
            new CopyOnWriteArrayList<>(Arrays.asList("An"));
        Iterator<String> iterator = items.iterator();

        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

Do not use `iterator.remove()` in this example to modify the list. To update `CopyOnWriteArrayList`, call mutating methods on the list itself; existing iterators retain the old snapshot.

## 3. Testing the Weakly Consistent Iterator of `ConcurrentHashMap`

For `ConcurrentHashMap`'s iterator, a test can create the iterator, retrieve one element, update the map from another thread before the iterator finishes traversing, and then continue traversing. Milestones are explicitly controlled: the update must complete before the test thread resumes reading the iterator. That way, the test does not rely on `sleep()` or assume one thread runs faster than another.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class WeaklyConsistentIteratorTest {
    @Test
    void iteratorCanContinueAfterMapChangesBetweenNextCalls() throws Exception {
        ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
        map.put(1, "mot");
        map.put(2, "hai");

        Iterator<Map.Entry<Integer, String>> iterator =
            map.entrySet().iterator();

        List<Map.Entry<Integer, String>> observed = new ArrayList<>();
        observed.add(iterator.next());

        ExecutorService writer = Executors.newSingleThreadExecutor();
        try {
            Future<?> update = writer.submit(() -> {
                map.remove(2);
                map.put(3, "ba");
            });

            update.get(5, TimeUnit.SECONDS);

            while (iterator.hasNext()) {
                observed.add(iterator.next());
            }

            assertTrue(observed.stream().allMatch(entry ->
                (Integer.valueOf(1).equals(entry.getKey())
                    && "mot".equals(entry.getValue()))
                || (Integer.valueOf(2).equals(entry.getKey())
                    && "hai".equals(entry.getValue()))
                || (Integer.valueOf(3).equals(entry.getKey())
                    && "ba".equals(entry.getValue()))
            ));

            assertFalse(map.containsKey(2));
            assertTrue("ba".equals(map.get(3)));
        } finally {
            writer.shutdownNow();
        }
    }
}
```

In the example, the iterator was created and returned one element before the `writer` thread removed key `2` and added key `3`. After `Future.get()` completes, traversal resumes on the still-active iterator. If the iterator threw `ConcurrentModificationException`, the test would fail immediately at the loop.

The `observed` check only confirms each returned entry belongs to one of the known valid mappings. Key `2` may have been seen by the iterator before deletion; key `3` may or may not be seen, depending on how the iterator walks internal structures. Therefore, the test does not compare `observed` against a fixed expected list, does not require a specific element count, and does not check order. The final checks on `map` verify separately that the update operations completed.

This is a contract test, not a probabilistic check. If the application requires a consistent snapshot or must observe every single change, a weakly consistent iterator does not provide that guarantee; choose a synchronization mechanism or data structure with an appropriate contract.

## 4. Controlling Order with Synchronization Utilities

When testing behavior across multiple threads, identify key milestones before writing assertions:

1. Create the collection and iterator in a known initial state.
2. Use `CountDownLatch`, `CyclicBarrier`, or `Future` to confirm an operation occurred before the test thread proceeds.
3. Let the iterator resume traversal after the update milestone.
4. Assert only outcomes guaranteed by the contract; verify the final collection state using separate read operations.

`Future.get()` both waits for work completion and propagates errors from the background task back to the test. `CountDownLatch` is useful when waiting for one thread to reach a specific point before letting another thread proceed. Use finite timeouts so the test fails if a task hangs.

Avoid using `Thread.sleep()` to "give the other thread enough time to run." Sleep durations do not establish reliable ordering relationships; on a slow machine, the other thread may not have run yet, whereas on a fast machine, state may have changed more than intended. Also avoid busy-waiting loops on a shared variable without proper synchronization.

## 5. Choosing Assertions According to the Exact Guarantee

Before writing assertions, answer three questions:

- **When is the observation point?** For a snapshot iterator, the point is iterator creation time. For a weakly consistent iterator, there is no single fixed snapshot for the entire traversal.
- **What is guaranteed?** For instance, a snapshot must keep old contents; `ConcurrentHashMap`'s iterator can continue during updates without throwing `ConcurrentModificationException`.
- **What is not guaranteed?** For instance, a weakly consistent iterator does not guarantee order, count, or visibility of every change made after iterator creation.

| Test goal | Appropriate assertion | Fragile / error-prone assertion |
| --- | --- | --- |
| Snapshot iterator | Compare full output with state at iterator creation time | Requiring the old iterator to see newly added elements |
| Weakly consistent iterator | Verify traversal completes without `ConcurrentModificationException` and returned elements are valid | Comparing exact key set or order against a single fixed result |
| Post-update state | Read collection after `Future` completes and verify final state | Using weak iterator output as proof that every update was observed |
| Fail-fast iterator | Check client code does not mutate structure outside the iterator; check exception in deterministic scenario per specific API | Relying on the exception to synchronize two threads or prove every race is caught |

If you need to test stronger properties, change the design so that property can be guaranteed and tested. For example, if business logic needs to read a consistent dataset at one point in time, copy the data under a synchronization lock and traverse the copy, or use a structure providing a snapshot iterator. Do not force a test of a weakly consistent iterator to prove snapshot semantics that the collection does not promise.

## 6. Common Testing Mistakes

- **Asserting order on `ConcurrentHashMap`:** traversal order is not guaranteed; checking order makes tests brittle.
- **Asserting every change appears in a weak iterator:** the iterator may not reflect some changes made after creation.
- **Asserting a deleted key definitely does not appear:** the iterator may already have observed the mapping before deletion occurred.
- **Using `sleep()` for scheduling:** a sleep interval does not prove another thread finished its operation.
- **Using `ConcurrentModificationException` as a coordination mechanism:** fail-fast is a best-effort bug-detection measure, not a lock or synchronization protocol.
- **Using the same iterator from multiple threads:** standard iterators are designed for one thread at a time; collection thread safety does not automatically make an iterator arbitrarily shareable.
- **Combining final state and iterator contents into one assertion:** the two answer different questions; check traversal output per the iterator contract and check collection state after the synchronization milestone separately.

## Key Takeaways

- Snapshot iterators preserve state at creation time; `CopyOnWriteArrayList` is the canonical example.
- Weakly consistent iterators permit traversal during updates; `ConcurrentHashMap` does not promise a fixed snapshot or a specific order.
- Fail-fast is a best-effort detection mechanism; do not rely on every concurrent modification throwing `ConcurrentModificationException`.
- Control ordering with latches or futures, not `Thread.sleep()` to guess scheduling.
- Assertions must reflect documented guarantees, and final collection state should be verified separately after updates complete.
