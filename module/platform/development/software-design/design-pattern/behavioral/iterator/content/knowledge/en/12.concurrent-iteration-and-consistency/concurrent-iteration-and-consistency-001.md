# Distinguishing Multiple Independent Iterators from Sharing a Single Iterator Across Threads

When multiple threads need to traverse a collection simultaneously, it is necessary to distinguish between two ways of organizing the traversal: each thread having its **own Iterator**, or multiple threads calling methods on **a single shared Iterator**. These two approaches are not equivalent. An Iterator typically holds mutable traversal state such as a cursor, so each separate Iterator can advance independently; a concurrently shared Iterator can have its state modified by multiple threads simultaneously without synchronization.

Creating multiple separate Iterators also does not automatically make the underlying collection safe under concurrent modification. Each Iterator has its own cursor, yet they can still read the same data structure. Therefore, the design must separately consider the Iterator's state, the safety of the collection, and the consistency policy required by the Client.

## Two Layers of State: The Iterator and the Underlying Collection

An Iterator typically holds the position of the next element to return. Given the list [A, B, C], two new Iterators can start at the beginning:

~~~text
Shared collection: [A] -> [B] -> [C]

First Iterator:  cursor = 0
Second Iterator: cursor = 0
~~~

When the first Iterator calls next(), its cursor advances to the next element. The second Iterator remains at the beginning:

~~~text
Shared collection: [A] -> [B] -> [C]

First Iterator:  cursor = 1  (already returned A)
Second Iterator: cursor = 0  (no elements read yet)
~~~

This is what independent traversals mean: each Iterator maintains its own cursor state. The underlying data can still be the same collection. If the collection is not modified and is safely published to reader threads, multiple separate Iterators can usually traverse concurrently without contending on each other's cursors.

With standard collections such as ArrayList, calling iterator() multiple times creates separate Iterator objects. However, the Iterable interface does not promise that every custom implementation must return a new Iterator on every call. If you build a custom Iterable, ensure and document the contract for creating independent traversals if the Client requires that capability.

## Creating One Iterator per Thread

The following example uses an unmodifiable List. Each task creates its own Iterator so the two cursors do not interfere with each other:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.Arrays;
import java.util.Collections;

public final class IndependentIterators {
    static void printAll(String worker, Iterable<String> source) {
        Iterator<String> iterator = source.iterator();
        while (iterator.hasNext()) {
            System.out.println(worker + ": " + iterator.next());
        }
    }

    public static void main(String[] args) {
        List<String> values = Collections.unmodifiableList(
            Arrays.asList("A", "B", "C"));

        Thread first = new Thread(
            () -> printAll("worker-1", values));
        Thread second = new Thread(
            () -> printAll("worker-2", values));

        first.start();
        second.start();
    }
}
~~~

Each worker traverses the entire list. The order in which lines are printed interleaves depending on how the two threads are scheduled, but each traversal has its own cursor and starts from A. This example illustrates concurrent reading over immutable data; it does not partition work so that each element is processed only once.

If the unmodifiable list in the example is replaced with an ArrayList that can be modified while both threads are traversing, the two separate Iterators can still detect structural modification via ArrayList's fail-fast mechanism. Two independent cursors do not protect the collection from concurrent additions or removals.

## Sharing One Iterator Across Multiple Threads

An error-prone pattern is creating an Iterator once and closing over it across multiple tasks:

~~~java
Iterator<String> shared = values.iterator();

Runnable worker = () -> {
    while (shared.hasNext()) {
        String value = shared.next();
        System.out.println(value);
    }
};

new Thread(worker).start();
new Thread(worker).start();
~~~

An ordinary Iterator does not guarantee safety when used concurrently by multiple threads. Both **hasNext()** and **next()** may read or update the cursor. In particular, the check-then-retrieve pair of operations is not atomic:

1. The first thread calls hasNext() and receives true.
2. Before the first thread calls next(), the second thread also calls hasNext() and receives true.
3. Both threads call next() on a shared cursor state.

Depending on the implementation and interleaving timing, the result may be two threads receiving the same element, an element being skipped, the cursor state being updated unexpectedly, or a next() call failing because no elements remain. You must not rely on any particular outcome of this race; this is unsynchronized access to shared mutable data.

Even if a test run exhibits no error, the code has no guarantees regarding the order or uniqueness of the elements received. Placing hasNext() and next() in two separate statements also does not create a critical section.

## Multiple Separate Iterators Do Not Mean Work Partitioning

If each worker creates a new Iterator from the same Iterable and traverses from start to finish, every worker will process all elements. That is suitable when workers need to perform independent computations over the same data, but it causes duplicate processing if the goal is to distribute each element to exactly one worker.

| Goal | Appropriate Organization |
| --- | --- |
| Two threads compute two different results from the full dataset | Each thread has its own Iterator over read-only data or a snapshot. |
| Each element is received for processing by only one worker | Split a snapshot into non-overlapping ranges or use a concurrent queue. |
| Multiple threads observe data that may change | Use a concurrent collection and understand that collection's Iterator policy. |
| One thread needs to resume a traversal started by another thread | Hand off the Iterator sequentially with clear ownership, or synchronize all operations on the Iterator. |

Do not create multiple Iterators and assume they automatically split elements among themselves. A new Iterator typically starts a new traversal; work partitioning must be designed explicitly.

## Approach 1: Traversing an Immutable Snapshot with Separate Iterators

If each worker needs to traverse the same stable dataset, you can create a snapshot and publish it to the threads. Each worker creates its own Iterator over the snapshot:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class SnapshotIteration {
    public static void main(String[] args) {
        List<String> mutableTasks =
            Collections.synchronizedList(new ArrayList<>());
        mutableTasks.add("Compile");
        mutableTasks.add("Test");
        mutableTasks.add("Package");

        List<String> snapshot;
        synchronized (mutableTasks) {
            snapshot = Collections.unmodifiableList(
                new ArrayList<>(mutableTasks));
        }

        Runnable worker = () -> {
            for (String task : snapshot) {
                processTask(task);
            }
        };

        new Thread(worker).start();
        new Thread(worker).start();
    }

    private static void processTask(String task) {
        System.out.println(Thread.currentThread().getName()
            + " processes " + task);
    }
}
~~~

With synchronizedList, the Java documentation requires synchronizing on the wrapper itself when traversing via Iterator or for-each. The snippet holds the lock while creating a copy, and then workers only read the snapshot. Each worker has its own Iterator and needs no lock while traversing the snapshot.

A snapshot is a shallow copy: the list and element order are captured, but the inner objects are not deep-copied. If the elements are mutable objects, workers still reference the same objects. You must ensure the objects are safe to read or create deep copies when business requirements demand independent state.

Collections.unmodifiableList() creates a view that prevents the Client from structurally modifying the copy. The copy is still shallow: element objects may be mutable and remain shared. If the collection permits null, this copying approach preserves null. With an unsynchronized collection, locking only works if all modifying threads follow the same locking protocol.

## Approach 2: Splitting a Snapshot into Non-Overlapping Ranges

If the goal is for each element to be processed only once, assign index ranges to each worker over a stable snapshot:

~~~java
static void processRange(
        List<String> snapshot, int fromInclusive, int toExclusive) {
    for (int index = fromInclusive; index < toExclusive; index++) {
        processTask(snapshot.get(index));
    }
}

static void processInTwoParts(List<String> snapshot) {
    int middle = snapshot.size() / 2;

    Thread first = new Thread(
        () -> processRange(snapshot, 0, middle));
    Thread second = new Thread(
        () -> processRange(snapshot, middle, snapshot.size()));

    first.start();
    second.start();
}
~~~

The two ranges [0, middle) and [middle, size) do not overlap, so each index belongs to exactly one worker. This example uses a snapshot List so indexed reads cannot be interrupted by structural changes. For uneven workloads, balance the ranges better or use an ExecutorService to manage tasks.

Another option is to use Spliterator.trySplit() or parallelStream() when the data source and operations are suitable for parallel processing. Spliterator is designed to describe and potentially partition a source of elements for sequential or parallel processing. However, whether splitting is effective and whether results are ordered depends on the characteristics of the source and pipeline.

## Approach 3: Synchronizing When You Must Share a Single Iterator

In some designs, a single Iterator represents a shared stream of work and workers need to take turns receiving elements from the same cursor. In that case, all operations accessing the Iterator must share a single lock. At minimum, hasNext() and next() must be inside the same critical section:

~~~java
import java.util.Iterator;

final class SharedIteratorWorker<E> implements Runnable {
    private final Iterator<E> iterator;
    private final Object iteratorLock;

    SharedIteratorWorker(Iterator<E> iterator, Object iteratorLock) {
        this.iterator = iterator;
        this.iteratorLock = iteratorLock;
    }

    @Override
    public void run() {
        while (true) {
            E item;
            synchronized (iteratorLock) {
                if (!iterator.hasNext()) {
                    return;
                }
                item = iterator.next();
            }

            // Process outside the lock so other workers can claim the next element.
            processItem(item);
        }
    }

    private void processItem(E item) {
        System.out.println(Thread.currentThread().getName()
            + " processes " + item);
    }
}
~~~

Every worker must receive the exact same Iterator instance and the exact same lock object. The synchronized block wrapping both hasNext() and next() makes checking and claiming an element act as a coordinated operation; each element is taken from the cursor by at most one worker. Processing is performed outside the lock to avoid holding the lock for a long duration.

The lock above protects only the Iterator's state. It does not automatically protect the underlying collection from another thread adding or removing elements. If the underlying collection does not support concurrent modification, you must prevent modifications during traversal or create a snapshot first. Even if all structural changes use the same lock and occur between element claims, a fail-fast Iterator can still detect the change and throw ConcurrentModificationException.

If processing needs to remove the element just obtained via iterator.remove(), you cannot allow another worker to call next() before the current worker calls remove(): remove() is bound to the most recently returned element on the shared Iterator. In that case, next() and remove() must be executed within the same synchronized region, or the design should be refactored so workers process items by identifier and remove them through a separate collection-safe API. Holding the lock throughout the entire processing step can also negate the benefits of parallelism.

## Using a Concurrent Collection Does Not Make a Shared Iterator Thread-Safe

Concurrent collections protect operations on the collection according to their contracts. That does not mean an Iterator returned by the collection can be called concurrently by multiple threads.

**ConcurrentHashMap** allows concurrent updates and reads through the Map's methods. Iterators over entrySet(), keySet(), or values() are weakly consistent: they do not throw ConcurrentModificationException solely because the Map changes concurrently and may reflect some updates during traversal. However, a ConcurrentHashMap Iterator is designed to be used by one thread at a time; create a separate Iterator per thread rather than sharing one cursor.

**CopyOnWriteArrayList** creates an Iterator backed by a snapshot at the time the Iterator is created. Subsequent changes do not appear in the current traversal, and the Iterator does not support remove(). Each Iterator has its own cursor; sharing the same Iterator still causes threads to contend on the cursor state, even though the underlying snapshot array does not change.

| Collection | Traversal Policy | Multiple Separate Iterators | Single Concurrently Shared Iterator |
| --- | --- | --- | --- |
| Unmodified ArrayList | Sequential read in List order | Can be used for multiple readers after the collection is safely published | Unsafe because the Iterator cursor is not synchronized |
| Structurally modified ArrayList | Best-effort fail-fast Iterator | Iterators may detect modification; concurrent access is not guaranteed | Unsafe; additionally introduces cursor contention |
| CopyOnWriteArrayList | Snapshot at Iterator creation time | Each Iterator traverses its own snapshot | Unsafe; the Iterator's cursor still holds mutable state |
| ConcurrentHashMap | Weakly consistent | Each thread has its own Iterator; may observe some updates per contract | Do not share concurrently; the Iterator is designed for single-thread-at-a-time use |

Weakly consistent describes how a traversal observes collection changes, not a guarantee that a single Iterator instance can be safely shared across threads. Likewise, fail-fast is a best-effort bug-detection mechanism, not a lock and not a synchronization mechanism.

## Safe Publication and Collection Lifecycle

Even when each thread has its own Iterator, the collection must be safely published before threads read it. For example, finishing data population before submitting tasks via an ExecutorService or storing the collection in a properly initialized final field establishes a visibility relationship according to Java memory rules.

Do not initialize a collection in one thread and write it to an unsynchronized shared field while another thread reads that field. If the collection continues to change, creating an Iterator and traversing it must follow the collection's synchronization or concurrency policy.

A clear design typically has three phases:

1. Create or update the collection within a clearly owned scope.
2. Publish the immutable collection or snapshot to workers.
3. Each worker creates its own Iterator and traverses the published data.

If the domain requires continuously changing data, choose a concurrent collection with an appropriate contract and create a separate Iterator for each worker. Do not use a shared Iterator as a mechanism for passing data between threads.

## Testing the Distinction Between the Two Approaches

Testing multiple independent Iterators should verify separate cursor states deterministically:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IndependentIteratorTest {
    @Test
    void iteratorsHaveIndependentCursors() {
        List<String> values = Arrays.asList("A", "B", "C");
        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());

        // The second Iterator still starts from the beginning.
        assertEquals("A", second.next());
        assertEquals("C", first.next());
        assertEquals("B", second.next());
    }
}
~~~

This test does not need to spawn real threads to verify that two Iterator objects have separate cursors. Testing independent state directly avoids depending on OS thread scheduling.

For a locked shared Iterator mechanism, verify that elements are distributed exactly once across multiple workers. You can create a dataset with unique identifiers, have workers claim items inside a synchronized region, and record them into a concurrent result collection such as ConcurrentHashMap.newKeySet(). After all workers finish, check the count and set of received identifiers. Do not test by expecting a fixed interleaving order between threads.

Do not write tests requiring a race on an unsynchronized Iterator to always produce a specific error. Race conditions depend on scheduling; a failure-free run does not prove that sharing is safe. Instead, test the locked design or verify that each worker creates its own Iterator.

## Edge Cases to Consider

| Case | Question to Check |
| --- | --- |
| Empty collection | Each Iterator returns false from hasNext(); workers exit without calling next(). |
| Single-element collection | Multiple separate Iterators can each read that element; locked sharing distributes the element only once. |
| Two Iterators both traverse the whole List | Is processing the entire dataset twice acceptable, or is range partitioning needed? |
| Collection modified during traversal | Is the collection fail-fast, snapshot, or weakly consistent? |
| Worker terminates early | Shared Iterator still has elements; can other workers continue claiming them? |
| Element processing fails | Element was already taken from the cursor but processing did not finish; are retries or separate state tracking needed? |
| Element is a mutable object | Do multiple workers modify that same object; who is responsible for synchronization? |
| Iterator passed across multiple components | Which component owns the right to call next(), remove(), and consume the remainder? |
| Snapshot collection | Do workers understand that changes after snapshot creation do not appear in the current traversal? |

In particular, a worker calling next() and then failing before finishing processing can leave an element unprocessed. An Iterator only manages traversal progress; it provides no completion acknowledgment, retry, or exactly-once processing guarantee. If the business logic requires those guarantees, use a work queue with acknowledgment/retry or store processing state separately.

## Choosing the Right Model

| Need | Recommendation |
| --- | --- |
| Each thread needs to traverse the same read-only dataset completely | Create a separate Iterator over a safely published collection or a snapshot. |
| Each thread needs independent traversal state | Do not pass the same Iterator; create separate traversals and define the underlying data lifecycle. |
| Partition elements for parallel processing | Split a snapshot into non-overlapping ranges, or use an appropriate Spliterator/parallelStream. |
| Multiple workers need to claim elements sequentially from a shared cursor | Synchronize the hasNext()/next() pair on the same lock or use a dedicated concurrent queue. |
| Collection changes concurrently | Choose a concurrent collection and understand its Iterator policy; each thread still uses its own Iterator. |
| Consistent snapshot required | Copy under an appropriate locking protocol or use a collection with snapshot Iterators. |

## Design Checklist

- Does each thread have its own Iterator, or are they sharing a single Iterator instance?
- If there are multiple Iterators, are they all traversing the entire dataset or have they been partitioned by range?
- Can the underlying collection be modified while Iterators are reading?
- Has the collection been safely published, and are the elements safe for concurrent reading?
- If sharing a single Iterator, are all hasNext()/next() operations within the same synchronized block?
- Does the lock protecting the cursor also protect the underlying collection, or is a separate data policy needed?
- Is the collection's Iterator fail-fast, snapshot, or weakly consistent?
- Are per-element once-only processing guarantees, error retries, or acknowledgments needed?

Multiple separate Iterators solve the problem of **independent traversal state**. They do not automatically solve **work partitioning**, **concurrent collection modification**, or **element object safety**. Sharing a single Iterator across threads requires explicit synchronization because the cursor is shared mutable state. Once the requirements are clear, snapshots, data partitioning, concurrent collections, or work queues usually yield a much more manageable model.
