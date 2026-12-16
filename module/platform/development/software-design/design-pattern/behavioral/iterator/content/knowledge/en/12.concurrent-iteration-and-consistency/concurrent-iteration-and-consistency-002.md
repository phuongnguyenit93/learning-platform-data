# Shared Cursor State and the Risk of Data Races

An iterator typically maintains state specific to a single traversal, such as a `cursor` index, the next node, or the current read position. This state is designed for a single thread to drive the iterator sequentially. If multiple threads call `hasNext()` and `next()` concurrently on **the same iterator instance**, the operations can interleave and contend on the cursor. The result can be duplicate elements returned, skipped elements, or a `next()` call failing even though a thread just checked that elements remained.

It is important to distinguish between multiple threads reading a collection and multiple threads using the same iterator. Giving each thread its own iterator provides separate cursors, though each may repeat the entire dataset. Sharing a single iterator can distribute elements across threads, but access to the cursor must be coordinated atomically. Additionally, the source collection's concurrency policy determines whether adding, removing, or updating data during traversal is safe.

## 1. What State Does an Iterator Hold?

For an array-backed iterator, the minimal state can look like this:

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class SimpleIterator<E> implements Iterator<E> {
    private final List<E> items;
    private int cursor;

    SimpleIterator(List<E> items) {
        this.items = items;
    }

    @Override
    public boolean hasNext() {
        return cursor < items.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return items.get(cursor++);
    }
}
```

`cursor` is mutable state updated on each call to `next()`. A linked-list iterator may hold a reference to the next node; a tree iterator may hold a stack of pending nodes. Regardless of representation, this state belongs to one specific traversal.

Normally, `Iterable.iterator()` creates a new iterator. Two threads calling `iterator()` separately receive two independent cursors. Conversely, if an iterator is stored in a shared field and passed to multiple threads, those threads are operating concurrently on a single traversal state.

## 2. Why Does a Shared Cursor Cause a Data Race?

Suppose an iterator has `int cursor = 0`. Two threads call `next()` almost simultaneously. The expression `cursor++` is not an atomic operation; fundamentally it consists of reading the value, computing the new value, and writing it back. Two threads can both read `0`, both fetch the element at index `0`, and both write `1`.

```text
Initial state: cursor = 0

Thread A                         Thread B
--------                         --------
read cursor -> 0                 read cursor -> 0
read element[0]                  read element[0]
write cursor = 1                 write cursor = 1

Result: element[0] may be returned twice.
```

Another interleaving can cause one thread to overwrite the other thread's update. Then `cursor` increments only once even though two `next()` calls returned elements. In more complex data structures, contention can corrupt more state fields than a single index.

This is a data race: multiple threads access the same mutable variable, at least one thread writes, and there is no proper synchronization mechanism. Behavior is not guaranteed merely because the variable is an `int` or because each individual method call appears short.

### `volatile` Does Not Make Increment Atomic

Declaring `cursor` as `volatile` ensures threads see written values according to Java's memory rules, but it does not turn `cursor++` into an atomic read-modify-write operation. Two threads can still read the same value and then write the same next value.

Similarly, synchronizing `hasNext()` and `next()` individually is not enough to coordinate the pair of operations. One thread can call `hasNext()` and receive `true`; before it calls `next()`, another thread takes the last element. At that point, the first thread's `next()` call can throw `NoSuchElementException`. Checking whether an element remains and retrieving the next element must be protected within the same critical section if multiple threads share a cursor.

## 3. Two Ways of Using Iterators Across Multiple Threads

There are two common scenarios, and their goals differ:

| Usage Pattern | Cursor State | Expected Outcome |
| --- | --- | --- |
| Each thread calls `source.iterator()` separately | Each thread has its own iterator | Each thread traverses the source in its own pass; the same elements may be processed redundantly across threads |
| Multiple threads share a single iterator | One shared cursor | Can distribute elements across multiple threads, but claiming elements must be coordinated |

If each worker needs to process all data independently, separate iterators are the natural choice. If work must be split so each element is assigned to only one worker, a shared iterator can work, provided the check and claim steps are synchronized.

Do not give each worker a separate iterator and assume the data will automatically be split evenly. For example, three threads traversing an `ArrayList` from the start will all encounter the first element, the second element, and subsequent elements. That produces three full passes, not one partitioned pass.

## 4. Coordinating Element Retrieval from a Shared Iterator

With a stable source that is not modified during traversal, a shared lock can be used to protect both `hasNext()` and `next()`. After retrieving an element, the worker processes it outside the locked region so other threads can continue claiming elements.

```java
Iterator<String> sharedIterator = source.iterator();
Object cursorLock = new Object();

Runnable worker = () -> {
    while (true) {
        String item;

        synchronized (cursorLock) {
            if (!sharedIterator.hasNext()) {
                return;
            }
            item = sharedIterator.next();
        }

        process(item); // Process outside the lock
    }
};
```

All workers must use **the same `cursorLock`** when accessing the iterator. The lock turns the `hasNext()`/`next()` pair into one coordinated operation: at any point in time, only one thread checks and advances the cursor. Processing the element outside the lock reduces lock hold time.

This pattern guarantees each element is taken from the iterator once provided the source is not modified and all cursor accesses obey the lock. It does not automatically guarantee `process(item)` completes exactly once if a worker fails after claiming an element. If reliable processing is needed when workers can fail, add a queue, acknowledgment, retry, or work-state persistence mechanism.

### Why Is Per-Method Locking Insufficient?

A wrapper that synchronizes `hasNext()` and `next()` individually can still allow two threads to interleave between the two calls. The sequence might be:

1. Thread A calls `hasNext()` and receives `true`.
2. Thread B calls `hasNext()` and receives `true`.
3. Thread A calls `next()` and takes the last element.
4. Thread B calls `next()`, but no element remains.

If the goal is to distribute each element, the lock must wrap **the entire check-and-take pair**, not merely each method in isolation.

## 5. Protect the Source Collection Too When Updates Occur

A lock protecting the cursor only resolves contention on the iterator. If another thread directly adds or removes elements in an `ArrayList` while the iterator is traversing, the iterator can still become invalid or read inconsistent state.

When a consistent traversal is needed over a collection that does not support concurrent updates, all related reads and writes must use the same lock for the entire duration requiring protection. For example, with `Collections.synchronizedList`, you must synchronize on the list wrapper itself during traversal:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Binh");

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
```

Writer threads must also operate through the same wrapper and obey the same monitor. If a writer bypasses that lock, synchronizing the loop cannot protect the data source. Holding the lock for the entire traversal can make writers wait; if processing each element takes a long time, consider taking a snapshot under the lock and processing the copy outside the lock.

Do not hold an `ArrayList` iterator and lock only around individual `next()` calls if other threads can modify the list between calls. That still exposes the iterator to structural modifications outside its control.

## 6. Distinguishing Fail-Fast, Snapshot, and Weakly Consistent

Java collections have different policies when data changes during traversal. Distinguish the source's policy from the thread safety of an iterator's cursor.

| Policy | Behavior When Collection Changes | Examples | Implication for Shared Iterators |
| --- | --- | --- | --- |
| Fail-fast | May throw `ConcurrentModificationException` when external structural modification is detected | `ArrayList`, `HashMap` | Does not make the cursor safe; lock or avoid concurrent modification |
| Snapshot | Iterator traverses state captured at creation time | `CopyOnWriteArrayList` | Snapshot is stable, yet one iterator should still have one thread driving its cursor |
| Weakly consistent | May reflect some updates during traversal; not a consistent point-in-time snapshot | `ConcurrentHashMap` | Collection supports concurrent updates; do not infer that one iterator can be advanced by multiple threads simultaneously |

### Fail-Fast Is Not a Synchronization Mechanism

A fail-fast iterator can detect structural modifications made outside the iterator using a version counter, but this is only a best-effort mechanism to catch usage bugs. `ConcurrentModificationException` does not lock the collection, prevent data races, or guarantee every concurrent update is detected.

Do not catch this exception and continue using the same iterator as though the cursor state were recovered. If concurrency is needed, choose locking, a snapshot, or a collection with an appropriate concurrency contract.

### Snapshot Iterators

`CopyOnWriteArrayList` creates an iterator based on a snapshot of the array at the time the iterator is created. Subsequent changes to the list do not alter the set of elements seen by that iterator. Snapshot iterators do not support `remove()`.

```java
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.Iterator;

CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>();
names.add("An");
names.add("Binh");

Iterator<String> snapshot = names.iterator();
names.add("Chi");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
// The snapshot traversal sees only An and Binh.
```

Snapshots are useful when reads outnumber writes and readers need stable traversal without blocking writers. The cost is that every update may need to copy the array, making it unsuitable for write-heavy workloads or very large collections that update continuously.

### Weakly Consistent Iterators

`ConcurrentHashMap`'s iterator is weakly consistent. It does not throw `ConcurrentModificationException` simply because the map changes during traversal, and it may reflect some updates occurring after the iterator was created. It guarantees neither a snapshot of the map at a single point in time nor visibility of all updates made during traversal.

```java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> scores = new ConcurrentHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);

Iterator<Map.Entry<String, Integer>> iterator = scores.entrySet().iterator();
scores.put("Chi", 10);

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

Do not write tests requiring `"Chi"` to definitely appear in an iterator created before the update. If the domain requires exact state at a point in time, a snapshot or a synchronization mechanism that establishes that state is required.

## 7. A Thread-Safe Collection Does Not Mean a Shared Iterator Is Thread-Safe

A collection may support multiple threads calling add, remove, or lookup methods, yet the iterator it returns still has its own cursor state. The collection's thread-safety contract does not automatically turn an iterator into an object on which multiple threads can concurrently call `next()`.

Therefore, separate two questions:

1. **Does the data source support concurrent access/updates?** For example, `ConcurrentHashMap` supports concurrent map operations and provides weakly consistent iterators.
2. **Can a specific iterator instance be advanced concurrently by multiple threads?** Only do so if the API explicitly states it; normally, keep a cursor confined to one thread or protect element retrieval with a lock.

For instance, two threads can concurrently call `map.get(key)` on a `ConcurrentHashMap`. That does not mean two threads should concurrently call `next()` on one `map.entrySet()` iterator. You can create a separate iterator per thread if each thread needs an independent traversal; if you want to distribute work, use a well-designed work coordination mechanism.

## 8. Separate Iterators, Snapshots, or Work Queues?

Not every parallel problem requires sharing a single iterator. Choose a mechanism based on the goal:

| Goal | Suitable Approach | Notes |
| --- | --- | --- |
| Each worker needs to analyze the entire dataset | Each worker has its own iterator on a stable source or snapshot | Workers may process the same elements redundantly |
| Split elements so each element is assigned once | One shared iterator locked around `hasNext()` + `next()`, or a work queue | Must define error handling after claiming an element |
| Readers need stable state while writers keep updating | Snapshot | Incurs memory or copying cost depending on the collection |
| Source must keep accepting updates during traversal | Concurrent collection with weakly consistent iterators | Result is not an exact point-in-time snapshot |
| Parallel processing over data chunks is needed | `Spliterator`/parallel stream or data partitioning | Must understand the source's splitting characteristics and ordering |

For data processing pipelines, `Spliterator` can partition a source into multiple segments via `trySplit()`. Parallel streams use this mechanism to distribute work segments. This is often a better choice than manually sharing a single iterator, provided the source splits efficiently and the processing steps are suitable for parallel execution.

## 9. Design Patterns to Avoid Unintended Shared State

An iterator should generally be created where traversal begins and kept local to that thread or task:

```java
void printAll(Iterable<String> source) {
    for (String value : source) {
        System.out.println(value);
    }
}
```

Do not store an iterator in a singleton field and let multiple requests or workers call it. Instead, store the collection or data source in the shared object and create a separate iterator for each traversal.

```java
import java.util.List;

final class ReportService {
    private final List<String> records;

    ReportService(List<String> records) {
        this.records = List.copyOf(records);
    }

    void printReport() {
        for (String record : records) {
            System.out.println(record);
        }
    }
}
```

In this example, `records` is an unmodifiable copy and each call to `printReport()` creates a new iterator via `for-each`. This avoids sharing a cursor across calls. `List.copyOf` was introduced in Java 10 and rejects `null` elements; if a project targets an older version or needs to allow `null`, choose an appropriate copying approach.

If sharing an iterator is necessary to distribute work, wrap element retrieval in a method with explicit synchronization rather than letting clients freely call `hasNext()` and `next()` separately:

```java
import java.util.Iterator;
import java.util.Objects;
import java.util.Optional;

final class SharedIterator<E> {
    private final Iterator<E> iterator;

    SharedIterator(Iterator<E> iterator) {
        this.iterator = Objects.requireNonNull(iterator);
    }

    synchronized Optional<E> takeNext() {
        if (!iterator.hasNext()) {
            return Optional.empty();
        }
        return Optional.of(iterator.next());
    }
}
```

This wrapper example is suitable only when elements are non-`null`, because `Optional.of(null)` is invalid and `Optional.empty()` is used to signal end of data. If the collection permits `null`, use a dedicated result type with a `hasValue` flag, or a callback/record method that clearly represents both presence and a potentially null value. Synchronizing `takeNext()` protects the cursor, but does not automatically protect the source collection from external structural modifications.

## 10. Testing Synchronized Iterator Sharing

The following test uses two workers claiming elements from a single iterator. A shared lock wraps both `hasNext()` and `next()`, while results are recorded into a `ConcurrentLinkedQueue` so multiple workers can append safely.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Queue;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class SharedIteratorTest {
    @Test
    void workersConsumeEachElementOnceWhenCursorAccessIsLocked() throws Exception {
        List<Integer> source = Arrays.asList(1, 2, 3, 4, 5, 6);
        Iterator<Integer> shared = source.iterator();
        Object cursorLock = new Object();
        CountDownLatch start = new CountDownLatch(1);
        Queue<Integer> seen = new ConcurrentLinkedQueue<>();
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Void> consume = () -> {
            start.await();
            while (true) {
                Integer value;
                synchronized (cursorLock) {
                    if (!shared.hasNext()) {
                        return null;
                    }
                    value = shared.next();
                }
                seen.add(value);
            }
        };

        try {
            Future<Void> first = pool.submit(consume);
            Future<Void> second = pool.submit(consume);
            start.countDown();
            first.get();
            second.get();
        } finally {
            pool.shutdownNow();
        }

        assertEquals(source.size(), seen.size());
        assertEquals(new HashSet<>(source), new HashSet<>(seen));
    }
}
```

The test verifies that in a stable-source scenario, every element is claimed from the iterator exactly once when cursor operations are protected. It does not prove that every iterator or every collection is safe when shared. If the `synchronized` block is removed, the test might still pass on some runs; a data race is an execution-schedule-dependent bug and a single passing run must not be relied upon to prove it does not exist.

## 11. Additional Things to Test

When building concurrent traversal APIs, test according to the chosen policy:

- Do two separate iterators have independent cursors and repeat the same element set per the contract?
- Is a shared iterator protected across both the check and retrieval operations?
- If multiple threads add elements to the collection concurrently, is the iterator snapshot, weakly consistent, or fail-fast?
- If a worker fails after claiming an element, is the element lost from the work queue?
- If processing an element takes a long time, is the cursor lock released before processing?
- Are results written by multiple workers stored in a thread-safe collection?
- Is processing order required, or is it only required that each element be assigned once?
- Can `null` elements occur, and does the termination protocol distinguish `null` from end-of-data?

In particular, do not write tests expecting fail-fast to always throw `ConcurrentModificationException` in a multithreaded race. Fail-fast is best-effort. Test synchronization logic using latches/barriers or a deterministic locking protocol; tests for weakly consistent policies should assert only the guarantees published by the collection.

## 12. Common Mistakes

- Storing an iterator in a shared field and letting multiple requests call `next()`.
- Thinking `cursor++` is atomic because it is just an integer increment.
- Assuming `volatile int cursor` fixes the increment race condition.
- Synchronizing `hasNext()` and `next()` separately without locking the whole pair.
- Using a separate iterator per worker while expecting data to be partitioned instead of repeated.
- Assuming `ConcurrentHashMap` is thread-safe so a single iterator of it can also be advanced concurrently by multiple threads.
- Using `ConcurrentModificationException` as a locking mechanism or consistency guarantee.
- Locking only the iterator while letting a writer modify an `ArrayList` without using the same lock.
- Doing slow element processing inside the locked region, preventing other workers from claiming elements.
- Using `null` as an end-of-data sentinel when the source permits null elements.

## Conclusion

The cursor is the mutable state of a single traversal. When multiple threads share one iterator, operations on the cursor can contend and cause duplicate returns or skipped elements. If sharing an iterator is necessary to distribute work, lock the `hasNext()`/`next()` pair and separately define how the source collection is protected. If each worker needs an independent traversal, create separate iterators. Snapshot and weakly consistent iterators address different consistency needs, but do not automatically make a single iterator instance safe for multiple threads to advance concurrently. A sound design clearly specifies who owns the cursor, how the collection may change, and the policy by which each element is assigned and processed.
