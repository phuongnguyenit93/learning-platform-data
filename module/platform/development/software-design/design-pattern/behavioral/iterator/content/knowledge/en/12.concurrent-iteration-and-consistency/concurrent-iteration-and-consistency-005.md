# Creating a Copy Under Proper Synchronization Before Traversing

When multiple threads read and update a collection concurrently, creating an iterator and traversing directly can lead to unpredictable results. Fail-fast collections may throw ConcurrentModificationException when the structure is modified; some concurrent collections provide weakly consistent iterators; and collections like CopyOnWriteArrayList create iterators over the state at the time the iterator was created.

If the domain requires a stable traversal over data observed at a single point in time, you can create a copy (snapshot) of the collection under the same synchronization mechanism used by all write operations. Once copying completes, release the lock and traverse the copy. This approach shortens lock hold times, prevents long loops from blocking writer threads, and makes clear which data the traversal is processing.

The most important condition is that the copy operation must be protected by **the exact lock obeyed by all threads modifying the collection**. Simply calling new ArrayList<>(sharedCollection) without proper synchronization does not automatically produce a safe snapshot.

## What Problem Does a Snapshot Solve?

Suppose an application stores events in a shared list. One thread adds new events while another thread generates a report:

~~~text
Writer thread                     Reader thread
-------------                     -------------
add event A
                                  create iterator
add event B
                                  traverse list
                                  report A, B or encounter error
~~~

If the collection does not support concurrent access, two threads can access the internal structure at the same time. With a fail-fast collection, the iterator may detect a structural modification and throw ConcurrentModificationException. Fail-fast helps catch certain usage bugs; it does not lock the collection and does not guarantee thread safety.

A snapshot creates a separate sequence of elements for reading:

~~~text
Writer thread                     Reader thread
-------------                     -------------
add A
                                  lock collection
                                  copy [A]
                                  release lock
add B
                                  traverse snapshot [A]
~~~

The traversal sees only the elements present in the snapshot. Event B, added after copying, does not appear in the current traversal, though it will be in the next snapshot. This provides point-in-time consistency, provided the copying and all write operations are protected by the same lock.

Snapshots are suitable when:

- Reporting or background processing needs stable traversal while the collection continues receiving updates.
- You do not want to hold the lock throughout a potentially long loop.
- You want to clearly define which data belongs to a processing pass.
- It is acceptable that changes after the copy time appear only in the next traversal.

Snapshots do not automatically solve every concurrency problem. You must determine whether a shallow copy is sufficient and whether write operations actually use the same lock.

## Core Rule: Copy Under the Same Lock as Writers

An unsynchronized collection such as ArrayList is unsafe when one thread traverses while another alters the structure. You can protect the collection with a dedicated monitor:

1. Every add, remove, or structural modification synchronizes on the same monitor.
2. Creating the snapshot also synchronizes on that monitor.
3. While holding the lock, copy all elements into a new collection.
4. Release the lock immediately after copying completes.
5. Traverse the snapshot outside the synchronized block.

~~~text
                    same lock
               ┌────────────────────┐
Writer     ───>│ add / remove       │
thread         │                    │
Snapshot       │ copy collection    │
thread         └─────────┬──────────┘
                         │
                    release lock
                         │
                         v
                traverse snapshot
                without holding lock
~~~

If writers use lock A while the copy operation uses lock B, both operations can still run concurrently. In that case, the copy is unprotected against collection changes happening mid-copy.

Do not use synchronized(collection) arbitrarily if the collection or wrapper already has a different locking rule. Clearly choose the lock object, encapsulate it, and ensure every access to the structure obeys the same rule.

## Example: EventStore Creating Safe Snapshots

The example below uses an internal ArrayList. EventStore holds a private monitor; both add() and snapshot() use this monitor. Event is an immutable object, so a shallow snapshot suffices for the example. The two types are placed in two separate Java files.

Event.java:

~~~java
import java.util.Objects;

public final class Event {
    private final String id;
    private final String message;

    public Event(String id, String message) {
        this.id = Objects.requireNonNull(id, "id");
        this.message = Objects.requireNonNull(message, "message");
    }

    public String id() {
        return id;
    }

    public String message() {
        return message;
    }
}
~~~

EventStore.java:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class EventStore {
    private final Object lock = new Object();
    private final List<Event> events = new ArrayList<>();

    public void add(Event event) {
        Objects.requireNonNull(event, "event");
        synchronized (lock) {
            events.add(event);
        }
    }

    public List<Event> snapshot() {
        synchronized (lock) {
            return Collections.unmodifiableList(new ArrayList<>(events));
        }
    }
}
~~~

The snapshot() method copies the list while holding lock, then wraps the copy with Collections.unmodifiableList(). The copy has an independent structure and callers cannot add or remove elements through the returned list. EventStore rejects null elements in add(). Once the method returns, the calling thread can traverse the snapshot list without holding lock:

~~~java
EventStore store = new EventStore();
store.add(new Event("E-1", "Application started"));
store.add(new Event("E-2", "User signed in"));

List<Event> reportSnapshot = store.snapshot();

for (Event event : reportSnapshot) {
    System.out.println(event.id() + ": " + event.message());
}
~~~

If another thread adds E-3 after the snapshot is created, reportSnapshot still contains only E-1 and E-2. The next snapshot pass will see E-3.

### Why Must the Lock Be Used in Both add() and snapshot()?

If only snapshot() synchronizes while add() modifies events without using the same lock, writers can still mutate the ArrayList mid-copy. Conversely, if add() uses the lock but snapshot() does not, reader threads have no guarantee that copying occurs outside structural modifications by writers.

Synchronization works only when all parties obey the same locking protocol. Because events is private and never leaked outside, EventStore can ensure every structural access goes through synchronized methods.

## Example with Collections.synchronizedList()

If using Collections.synchronizedList(), the wrapper synchronizes individual operations using the wrapper's own monitor. However, the Java documentation requires callers to synchronize manually on the wrapper when traversing via iterator, spliterator, or stream.

To create a snapshot, copy inside a synchronized block on the wrapper object itself:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> shared =
    Collections.synchronizedList(new ArrayList<>());

shared.add("A");
shared.add("B");

List<String> snapshot;
synchronized (shared) {
    snapshot = new ArrayList<>(shared);
}

// Traverse the copy after releasing the lock.
for (String value : snapshot) {
    System.out.println(value);
}
~~~

Write operations through shared.add() and shared.remove() also use the wrapper's monitor. Because the copy operation holds the same monitor, no write operation through the wrapper can interleave during copying.

Some notes:

- Synchronize on shared, i.e., the wrapper returned by Collections.synchronizedList(), not on another reference variable or an exposed backing list.
- Do not retain a reference to the backing list to modify it directly; doing so bypasses the wrapper's monitor.
- If you need to traverse shared directly rather than copying, you must hold synchronized(shared) throughout the entire traversal.
- Snapshots reduce lock hold time, but require memory to store the copy.

## Shallow Snapshots and Deep Snapshots

Copying a collection usually copies only element references, not all inner objects automatically. This is called a **shallow snapshot**.

~~~text
Original Collection            Shallow Snapshot
-------------------            ----------------
List ──> Event A ───────────────┐
     └─> Event B ────────────┐  │
                             │  │
Snapshot ──> Event A <───────┘  │
         └─> Event B <──────────┘
~~~

The two lists have separate structures, yet corresponding elements can still be the same objects. If Event is immutable like the class in the previous example, that is usually safe. If elements are mutable, another thread can modify an object's fields after the snapshot is created; the traverser will still see that change.

Example:

~~~java
final class MutableTask {
    private String status;

    MutableTask(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }

    void setStatus(String status) {
        this.status = status;
    }
}

List<MutableTask> original = new ArrayList<>();
MutableTask task = new MutableTask("PENDING");
original.add(task);

List<MutableTask> snapshot = new ArrayList<>(original);
task.setStatus("DONE");

System.out.println(snapshot.get(0).status()); // DONE
~~~

The snapshot list does not change its element count or order, but the object inside has changed. Thus, a shallow snapshot only stabilizes collection structure, not the deep state of the entire object graph.

If a deep snapshot is required, you must copy each element or convert them into immutable DTOs/records:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

final class TaskView {
    private final String status;

    TaskView(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }
}

// Assume tasks is a shared collection and lock is the monitor
// obeyed by all operations modifying tasks.
List<TaskView> snapshot;
synchronized (lock) {
    List<TaskView> copy = tasks.stream()
        .map(task -> new TaskView(task.status()))
        .collect(Collectors.toList());
    snapshot = Collections.unmodifiableList(copy);
}
~~~

Creating TaskView must also read mutable fields under the same synchronization mechanism or from an object with thread-safe mechanisms. If you lock only the collection while element fields are modified outside the lock, a deep copy can still combine values from different points in time.

## Distinguishing Snapshots from Other Iterator Policies

Not every iterator capable of traversing while a collection changes is a snapshot. Clearly distinguish three approaches:

| Policy | Behavior When Collection Changes | Examples |
|---|---|---|
| Fail-fast | May throw ConcurrentModificationException when external structural modification is detected | ArrayList, HashMap |
| Snapshot iterator | Traverses state captured at iterator creation time; does not reflect subsequent changes | CopyOnWriteArrayList |
| Weakly consistent | May reflect some changes during traversal; does not throw ConcurrentModificationException solely for concurrent updates | ConcurrentHashMap |

A self-built snapshot via synchronized copy has a clear capture point if all writers use the same lock. CopyOnWriteArrayList's snapshot iterator also traverses the array state at iterator creation time, but each write normally must copy the internal array and incurs higher write overhead.

ConcurrentHashMap's iterator is weakly consistent, not a snapshot. It does not guarantee that the traverser sees the entire map at a single point in time. If the domain requires an exact report of a consistent state, use an appropriate snapshot mechanism or business-level locking.

## Choosing the Appropriate Lock Scope

The goal is to hold the lock long enough to create a consistent copy, without holding it while processing the entire copy. A traversal may perform computation, call services, or write reports; holding the lock throughout all of that blocks writers longer than necessary.

~~~java
List<Event> snapshot;
synchronized (lock) {
    snapshot = Collections.unmodifiableList(new ArrayList<>(events));
}

// Lock is not held here.
for (Event event : snapshot) {
    generateReportLine(event);
}
~~~

Avoid the following pattern if the loop can be long:

~~~java
synchronized (lock) {
    for (Event event : events) {
        generateReportLine(event);
    }
}
~~~

The second pattern holds the lock for the entire processing duration. It may be suitable if business requirements need direct reads under the lock and the work is very brief, but it generally reduces concurrent write throughput and risks deadlocks if generateReportLine() calls other components that acquire other locks.

If a snapshot must be consistent across multiple collections simultaneously, a separate lock per collection may be insufficient. A shared lock or transaction covering all related state is required. For example, if a report combines orders and payments, snapshotting the two lists at two different moments can produce inconsistent pairs even though each individual snapshot is safe.

## Testing Snapshots and Synchronization

Tests should verify that a snapshot does not change when the original collection is later updated, that the snapshot is unmodifiable if the API promises read-only access, and that writers share the same lock.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class EventStoreTest {
    @Test
    void snapshotDoesNotReflectElementsAddedAfterCapture() {
        EventStore store = new EventStore();
        store.add(new Event("E-1", "Started"));

        List<Event> snapshot = store.snapshot();
        store.add(new Event("E-2", "Updated"));

        assertEquals(1, snapshot.size());
        assertEquals("E-1", snapshot.get(0).id());
        assertEquals(2, store.snapshot().size());
    }

    @Test
    void snapshotDisallowsStructuralModification() {
        EventStore store = new EventStore();
        store.add(new Event("E-1", "Started"));

        List<Event> snapshot = store.snapshot();

        assertThrows(
            UnsupportedOperationException.class,
            () -> snapshot.add(new Event("E-2", "Invalid"))
        );
        assertEquals(1, store.snapshot().size());
    }

    @Test
    void emptySnapshotIsAValidList() {
        EventStore store = new EventStore();

        List<Event> snapshot = store.snapshot();

        assertTrue(snapshot.isEmpty());
        assertFalse(snapshot.iterator().hasNext());
    }
}
~~~

You can add a multi-writer test using ExecutorService: each task adds a batch of events, wait for all tasks to complete, and then check that the snapshot has the expected total element count. Because add() uses the same lock, additions are serialized and no updates are lost. Do not test completion order across threads unless the API guarantees that order.

The tests above verify observable snapshot behavior. To ensure other components also obey the same lock, keep the collection and lock private, do not return internal mutable structures, and expose only synchronized APIs.

## Costs and Limitations

Creating a snapshot takes O(n) time and O(n) memory for n elements. During copying, writers must wait for the lock. After copying, readers traverse the snapshot without blocking writers. If snapshots are created continuously on large collections, allocation and copying overhead can be substantial.

A shallow snapshot fixes only the structure and element references. For deeply immutable state, use immutable elements, immutable DTOs, or deep copies created under the same appropriate synchronization mechanism.

Synchronizing with a single lock ensures consistency only if all readers and writers of the related structure obey that lock. Do not use snapshots to mask a write path that bypasses the lock. If consistency across multiple data sources is required, design a transaction or shared snapshot mechanism.

## Principles for Application

- Create the snapshot under the same lock that all writers use to modify the collection.
- Release the lock once copying is done; traverse the copy outside the synchronized block.
- Do not assume new ArrayList<>(shared) is safe when the collection is being modified.
- With Collections.synchronizedList(), synchronize on the wrapper itself when copying or traversing directly.
- Distinguish shallow snapshots from deep snapshots; mutable elements can still change.
- Do not confuse snapshots with weakly consistent iterators or fail-fast iterators.
- If consistency across multiple collections is needed, synchronize all related state with the same mechanism.
- Weigh the O(n) memory and copying cost against lock hold duration.

Creating a copy under proper synchronization allows a traversal to work on stable data without holding the lock throughout processing. For this approach to be correct, every structural modification must follow the same locking protocol and the required snapshot depth must be clearly defined.
