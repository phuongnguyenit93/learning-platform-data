# `Collections.synchronizedList()`: Proper Locking Across the Entire Traversal

In the **Concurrent Iteration and Consistency Policy Selection** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, we look at how to traverse a list wrapped with `Collections.synchronizedList()`. This wrapper synchronizes individual operations on the list, but a traversal consists of multiple `hasNext()` and `next()` calls. If another thread modifies the list between those calls, the traversal can observe inconsistent state or encounter `ConcurrentModificationException`.

To protect the traversal, you must lock on the wrapper object itself throughout the loop. The `synchronized` block must enclose the entire process of obtaining the iterator and reading the elements, and all threads modifying the list must go through the same wrapper so they obey the same lock.

## 1. Creating a Synchronized List with `Collections.synchronizedList()`

`Collections.synchronizedList(list)` returns a wrapper implementing `List<E>`. Individual operations such as `get`, `set`, `add`, `remove`, and `size` are synchronized on the wrapper's internal lock.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Bình");
names.add("Chi");
```

When a thread calls `names.add("Dũng")`, that addition executes under the wrapper's lock. Another thread calling `names.size()` or `names.get(0)` via the same wrapper uses the corresponding synchronization mechanism.

However, synchronizing individual calls does not make a sequence of multiple calls atomic. A traversal loop uses an iterator, and the iterator does not hold the wrapper's monitor across calls to `hasNext()` and `next()`. Without an external lock wrapping the entire traversal, another thread can still interleave between those steps.

## 2. Why Must the Entire Traversal Be Locked?

An iterator typically holds its own traversal state, but it reads the list's shared data structure. With `ArrayList`, the iterator depends on the array structure and element count at traversal time. If one thread adds or removes elements while another thread is using an iterator, the structure can change between iterator calls.

Unsafe example:

```java
List<String> names = Collections.synchronizedList(
    new ArrayList<>(List.of("An", "Bình", "Chi"))
);

// Thread A
for (String name : names) {
    System.out.println(name);
}

// Thread B may run concurrently
names.add("Dũng");
```

The `for-each` loop uses an iterator. The wrapper does not hold the lock across the traversal; the returned iterator must be protected by the client with an external lock. Thread B can add an element after the iterator is created but before the traversal finishes. With a fail-fast iterator such as `ArrayList`'s, this can lead to `ConcurrentModificationException`.

To prevent traversal and mutation operations from interleaving, the same monitor must be used across the entire relevant section of code:

```java
synchronized (names) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

While Thread A holds the `names` lock, synchronized operations on the same wrapper from Thread B must wait until the `synchronized` block finishes. As a result, the list structure cannot be altered by threads obeying the same lock while the iterator is traversing.

## 3. Locking the Right Wrapper Object

The object to lock on is the list returned by `Collections.synchronizedList()`, i.e., the wrapper variable shared across threads:

```java
List<String> backing = new ArrayList<>();
List<String> synchronizedNames = Collections.synchronizedList(backing);

synchronized (synchronizedNames) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

Do not lock on `backing` while other threads operate through `synchronizedNames`. The wrapper uses its own monitor as its synchronization lock; locking on the backing object is not the lock that the wrapper's methods automatically use.

```java
// Fails to coordinate with synchronized operations on the wrapper.
synchronized (backing) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

The snippet above locks a different object from the monitor used by the wrapper. Another thread calling `synchronizedNames.add(...)` does not need to acquire the `backing` lock, so it can still modify the list during traversal.

Another important rule: after wrapping the list, do not let other threads continue modifying it directly via the `backing` reference. If a thread bypasses the wrapper and calls `backing.add(...)`, that operation does not acquire the wrapper's lock and can break protection. In real-world design, keep the reference to the underlying list internal and share only the wrapper.

## 4. Complete Example: Reads and Writes Sharing One Lock

The following example creates a class managing a list of names. The read method traverses the entire list under the wrapper's lock; the add method uses the wrapper to synchronize writes.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class NameRegistry {
    private final List<String> names =
        Collections.synchronizedList(new ArrayList<>());

    public void add(String name) {
        names.add(name);
    }

    public void printAll() {
        synchronized (names) {
            for (String name : names) {
                System.out.println(name);
            }
        }
    }

    public int size() {
        return names.size();
    }
}
```

`add()` calls the wrapper's synchronized method. `printAll()` acquires the same monitor before starting the loop and releases the lock only after finishing traversal. If one thread is executing `printAll()`, another thread calling `add()` must wait. If `add()` is running, `printAll()` must wait before obtaining the iterator.

Calling `size()` alone is safe per the wrapper's mechanism, but if checking the size must be combined with another action as a single atomic operation, wrap the entire sequence of operations in `synchronized (names)`.

## 5. Why Is Per-Call Synchronization Not Enough for a Compound Operation?

Suppose the application checks whether a name already exists before adding it:

```java
if (!names.contains("An")) {
    names.add("An");
}
```

Each call to `contains()` and `add()` is individually synchronized by the wrapper. However, the lock is released after `contains()` and before `add()`. Two threads can both observe that the name does not exist and then each add it in turn. If the requirement is that check-then-add must be atomic, lock the entire compound operation:

```java
synchronized (names) {
    if (!names.contains("An")) {
        names.add("An");
    }
}
```

Java monitors are reentrant, so once the `synchronized` block holds the wrapper lock, the `contains()` and `add()` calls on the wrapper can re-acquire the same monitor on that same thread.

Similarly, with an iterator, `hasNext()` and `next()` are individual steps. Locking the entire traversal turns this sequence of steps into a region of operations that cannot be interleaved by other threads modifying the list through the wrapper.

## 6. Traversing with an Explicit `Iterator`

A `for-each` loop is concise and readable, but sometimes you need to call `remove()` or control iterator state directly. In that case, still place the entire traversal inside the same lock block:

```java
import java.util.Iterator;

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        System.out.println(name);
    }
}
```

If you need to remove the current element during traversal, call `iterator.remove()` when the iterator supports that operation while still holding the lock throughout the loop:

```java
synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        if (name.isBlank()) {
            iterator.remove();
        }
    }
}
```

Do not call `names.remove(name)` directly inside the loop. That is a modification via the collection while an iterator is active. With a backing list like `ArrayList`, structural modification outside the iterator can cause the fail-fast iterator to throw `ConcurrentModificationException`.

## 7. Traversing with `Spliterator` or `Stream`

The documentation for `Collections.synchronizedList()` also requires manual synchronization when traversing via `Iterator`, `Spliterator`, or `Stream`. Therefore, if using a stream from the wrapper, hold the lock throughout the terminal operation:

```java
synchronized (names) {
    names.stream().forEach(System.out::println);
}
```

Do not create the stream under the lock and then release the lock before executing the terminal operation:

```java
import java.util.stream.Stream;

Stream<String> stream;
synchronized (names) {
    stream = names.stream();
}

// No longer protected by the lock when the pipeline actually traverses the data.
stream.forEach(System.out::println);
```

A stream is a pipeline that executes lazily with respect to many intermediate operations. Merely creating a stream does not mean the data has been traversed. The lock must span the period when the pipeline actually reads the collection.

With `parallelStream()`, do not assume an outer lock will make parallel tasks safe or efficient. If you need to traverse under a single lock, use a sequential stream inside the lock block, or create a snapshot and process the snapshot in parallel outside.

## 8. Using a Snapshot When You Do Not Want to Hold the Lock Long

Holding the lock throughout the entire traversal ensures that threads obeying the same monitor do not modify the list mid-way. However, if the loop performs slow work such as network calls, file writes, or heavy computation, holding the lock for a long time will force writer threads to wait for a long time.

Another option is to copy the list while holding the lock, then traverse the copy outside:

```java
List<String> snapshot;
synchronized (names) {
    snapshot = new ArrayList<>(names);
}

for (String name : snapshot) {
    sendToRemoteService(name);
}
```

Creating the snapshot reads the entire list structure while the lock is held. Once copying finishes, the lock is released and other threads can resume modifying the original list. Traversing the snapshot is unaffected by subsequent structural changes to the original list.

Here, the snapshot is a shallow copy: if elements are mutable objects, the snapshot and the original list still hold references to the same objects. If consistency of internal element state is also needed, the application must use immutable elements, deep copying, or per-object synchronization.

| Traversal Approach | Lock Hold Duration | Observed Data |
|---|---|---|
| Lock the entire loop | Throughout the traversal | List state does not change via threads using the same lock during traversal. |
| Copy under lock then traverse copy | Only while creating the copy | Structural snapshot at copy time; subsequent additions/removals are not seen. |

Choose the appropriate approach based on consistency requirements and processing time. If you need to see the exact current state throughout the read pass, lock the entire loop. If a point-in-time snapshot is acceptable and you want to reduce lock duration, copy and process outside.

## 9. Limitations to Understand

`Collections.synchronizedList()` is a synchronized wrapper, not a specialized concurrent collection like `CopyOnWriteArrayList`. Operations through the wrapper use a single shared lock, so they can block one another.

Some important limitations:

- Every reading or writing thread must go through the same wrapper and follow the same locking rule.
- Hold the wrapper lock throughout the traversal; synchronizing individual `hasNext()` or `next()` calls is insufficient.
- Do not lock the backing list instead of the wrapper.
- Do not access the backing list directly from another reference to modify data.
- Do not hold the lock longer than necessary; avoid I/O, waiting on other threads, or calling uncontrolled external code inside the locked region.
- The wrapper does not automatically protect mutable state inside elements.
- If snapshots or concurrent reads with less contention are needed, consider another data structure suited to the workload.

If a thread holds the `names` lock and waits for another thread to perform work that needs the `names` lock itself, the application can create a deadlock. Keep locked regions short and clear, and avoid waiting on external work while holding a monitor.

## 10. Testing the Locking Rule with JUnit 5

The following test demonstrates that a writer thread through the wrapper must wait while a reader thread holds the wrapper's monitor for the entire traversal:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class SynchronizedListIterationTest {
    @Test
    void writerWaitsUntilTheWholeIterationReleasesTheWrapperLock()
            throws Exception {
        List<Integer> values = Collections.synchronizedList(
            new ArrayList<>(List.of(1, 2, 3))
        );

        CountDownLatch readerHasLock = new CountDownLatch(1);
        CountDownLatch releaseReader = new CountDownLatch(1);
        CountDownLatch writerStarted = new CountDownLatch(1);
        CountDownLatch writerFinished = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<?> reader = executor.submit(() -> {
                synchronized (values) {
                    Iterator<Integer> iterator = values.iterator();
                    assertEquals(Integer.valueOf(1), iterator.next());
                    readerHasLock.countDown();

                    if (!releaseReader.await(2, TimeUnit.SECONDS)) {
                        throw new AssertionError("Did not receive lock release signal");
                    }

                    while (iterator.hasNext()) {
                        iterator.next();
                    }
                }
            });

            assertTrue(readerHasLock.await(2, TimeUnit.SECONDS));

            Future<?> writer = executor.submit(() -> {
                writerStarted.countDown();
                values.add(4);
                writerFinished.countDown();
            });

            assertTrue(writerStarted.await(2, TimeUnit.SECONDS));
            assertFalse(writerFinished.await(100, TimeUnit.MILLISECONDS));

            releaseReader.countDown();
            reader.get(2, TimeUnit.SECONDS);
            writer.get(2, TimeUnit.SECONDS);

            assertTrue(writerFinished.await(2, TimeUnit.SECONDS));
            assertEquals(List.of(1, 2, 3, 4), values);
        } finally {
            releaseReader.countDown();
            executor.shutdownNow();
        }
    }
}
```

The reader thread acquires the `values` monitor, reads the first element, and waits for a signal while still holding the lock. The writer thread signals that it has started, then calls `values.add(4)`. Because `add()` must acquire the same wrapper monitor, it cannot complete while the reader thread still holds the lock. Once the test releases `releaseReader`, the traversal completes and only then can the writer thread add the element.

This is a thread-coordination test with timeouts to avoid hanging indefinitely. When writing concurrency tests in real applications, use latches, barriers, or explicit synchronization mechanisms rather than relying on `Thread.sleep()` to guess execution order.

## 11. Checklist When Traversing `synchronizedList`

- Create the wrapper with `Collections.synchronizedList(...)` and share the wrapper across threads.
- Read the exact wrapper object before starting traversal.
- Enclose the entire `for-each` loop, `while` loop with iterator, or terminal stream operation in `synchronized (wrapper)`.
- Ensure writer threads use the same wrapper and do not modify the backing list via another reference.
- Use `Iterator.remove()` if removing the current element is needed and the iterator supports it.
- Consider a snapshot when you do not want to hold the lock throughout long processing work.
- Keep locked regions short and avoid waiting on I/O or other threads while holding a monitor.

## Takeaways

`Collections.synchronizedList()` synchronizes individual operations on the wrapper. A traversal consists of multiple iterator operations and therefore must be protected as a single unit: acquire the wrapper's monitor with `synchronized (list)` and hold the lock until the loop completes. All threads modifying the list must go through the same wrapper to obey that lock. If you do not want to hold the lock for long, you can copy a snapshot under the lock and traverse the copy outside, while remembering that the snapshot only shallow-copies the list structure.
