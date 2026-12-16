# Distinguishing Fail-Fast, Snapshot, and Weakly Consistent by Library Contract

## Objectives

After this lesson, you will be able to:

- Distinguish the three iterator policies: fail-fast, snapshot, and weakly consistent.
- Explain how each policy reacts when a collection changes during traversal.
- Identify representative Java implementations and accurately read their iterator contracts.
- Choose the appropriate collection when you need bug detection on modification, traversal of a stable snapshot, or observation of concurrently updated data.
- Write tests based on the public guarantees of each implementation.

## How Can a Traversal See Changing Data?

Suppose an application manages a list of tasks. One thread is traversing the tasks to display them; meanwhile, another thread adds a new task or removes an old task. An iterator can respond in three ways:

1. **Fail-fast:** detects certain structural changes outside the iterator and may throw `ConcurrentModificationException`.
2. **Snapshot:** continues traversing the collection state captured when the iterator was created; subsequent changes do not appear in the current traversal.
3. **Weakly consistent:** continues traversing the collection while it is being updated; the iterator does not fail-fast solely due to concurrent updates and may reflect some changes according to its specific contract.

You cannot determine the policy solely from the `Iterable<E>` or `Iterator<E>` types. You must consult the documentation of the specific collection and iterator.

## Comparing the Three Policies

| Policy | Behavior When Collection Changes | Data Observed by Iterator | Typical Examples |
|---|---|---|---|
| Fail-fast | May throw `ConcurrentModificationException` when external structural change is detected. | The live collection managing the data; traversal may halt when a discrepancy is detected. | `ArrayList`, `HashMap`, `HashSet`. |
| Snapshot | Unaffected by structural changes after the iterator is created. | Snapshot at iterator creation time. | `CopyOnWriteArrayList`, `CopyOnWriteArraySet`. |
| Weakly consistent | Allows traversal while the collection continues updating; does not throw `ConcurrentModificationException` solely due to concurrent updates. | May reflect some changes; not a fixed snapshot. | `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `ConcurrentSkipListMap`. |

The three policies serve different needs. Fail-fast helps catch programming bugs; snapshot prioritizes stable reads; weakly consistent enables observing a collection concurrently with updates.

## Fail-Fast: Detecting Structural Changes Outside the Iterator

Many standard Java collections, such as `ArrayList`, `HashMap`, and `HashSet`, provide fail-fast iterators. If the collection is structurally modified outside the iterator during traversal, the iterator may detect the discrepancy and throw `ConcurrentModificationException`.

A common implementation uses two counters:

- `modCount` on the collection, incremented when the collection performs a structural modification per the implementation's rules.
- `expectedModCount` on the iterator, recording the `modCount` value when the iterator was created or after the iterator itself performs a supported mutating operation.

When the iterator needs to check the version, it compares the two values. If they differ, the iterator can report an error.

~~~text
Create iterator:
    collection.modCount = 4
    iterator.expectedModCount = 4

External code adds element:
    collection.modCount = 5
    iterator.expectedModCount = 4

Iterator checks:
    4 != 5
    -> ConcurrentModificationException
~~~

This is a common explanatory model, not a public API. Not every collection has a field named `modCount` or uses the exact same algorithm.

### Example with ArrayList

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An

names.add("Dung"); // Structural modification outside the iterator

System.out.println(iterator.next()); // May throw ConcurrentModificationException
~~~

The iterator was created before Dung was added. With a fail-fast implementation like `ArrayList`, the next operation may detect the change and throw an exception.

Do not rely on a specific fixed line throwing the exception across all collections. Where the check happens depends on the implementation and the method called. An iterator may check the version in `next()` but not in `hasNext()`.

### Modifying the Collection Through the Iterator Itself

Fail-fast does not mean the iterator is never allowed to modify the collection. If the iterator supports `remove()`, it can delete the element just returned and update its own state.

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "Chi", "Dung")
);

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Binh")) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Chi, Dung]
~~~

The iterator knows the exact change it made, so the implementation can update its expected version and traversal position. Other iterators on the same collection are not automatically synchronized; they may detect that the version changed.

Calling `names.remove(name)` directly inside a loop using an iterator is a modification outside the iterator and can trigger fail-fast behavior.

### Fail-Fast Is Not a Synchronization Mechanism

Fail-fast helps detect certain collection usage bugs. It does not make a collection thread-safe, does not lock data, and does not guarantee all concurrent changes are detected.

Java describes fail-fast as best-effort. Therefore:

- Even a single thread can trigger `ConcurrentModificationException` if it modifies the collection directly while an iterator is active.
- Multiple threads can modify a collection without every modification being detected.
- Do not use `ConcurrentModificationException` for thread coordination or as a recovery mechanism.
- Do not rely on the exception definitely occurring after a specific change across all implementations.

If synchronization is needed, use locks or a concurrent collection with an appropriate contract.

## Snapshot: Traversing an Image Captured at Iterator Creation Time

A snapshot iterator traverses a version of the data captured when the iterator was created. Structural changes to the collection after that point do not affect the current traversal.

`CopyOnWriteArrayList` is a typical example. When a write occurs, the implementation creates a new array containing the updated state. Previously created iterators continue referencing the old array.

~~~text
When creating iterator:
    Array A: [An, Binh]
    iteratorOld -> Array A

Add Chi:
    Array B: [An, Binh, Chi]
    collection -> Array B
    iteratorOld -> still references Array A

Create new iterator:
    iteratorNew -> Array B
~~~

### Example with CopyOnWriteArrayList

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("An", "Binh"));

Iterator<String> oldIterator = names.iterator();

names.add("Chi");

List<String> oldView = new ArrayList<>();
oldIterator.forEachRemaining(oldView::add);

Iterator<String> newIterator = names.iterator();

List<String> newView = new ArrayList<>();
newIterator.forEachRemaining(newView::add);

System.out.println(oldView); // [An, Binh]
System.out.println(newView); // [An, Binh, Chi]
~~~

The old iterator continues reading the initial snapshot. The new iterator was created after the addition and thus sees the new list.

Snapshots have these characteristics:

- Traversal is unaffected by structural changes after the iterator is created.
- The iterator does not throw `ConcurrentModificationException` solely because the collection was later updated.
- `CopyOnWriteArrayList`'s iterator does not support `remove()`, `set()`, or `add()`.
- Creating copies on writes makes update operations incur memory and time overhead.

### Snapshots Are Shallow Copies

A `CopyOnWriteArrayList` snapshot is a snapshot of the array holding element references, not a deep copy of all objects.

~~~java
final class Task {
    private String state;

    Task(String state) {
        this.state = state;
    }

    String state() {
        return state;
    }

    void setState(String state) {
        this.state = state;
    }
}

Task task = new Task("OPEN");
CopyOnWriteArrayList<Task> tasks =
    new CopyOnWriteArrayList<>(List.of(task));

Iterator<Task> iterator = tasks.iterator();

task.setState("DONE");

System.out.println(iterator.next().state()); // DONE
~~~

The snapshot iterator still holds a reference to the same `Task` object. Because that object was mutated, the iterator can read the new state of `Task` even though the list structure was captured earlier.

Therefore, a collection snapshot does not imply a deep snapshot of all application state. If immutable data at a point in time is needed, use immutable elements or create appropriate value copies.

### When Should You Choose Snapshot?

Snapshot fits when:

- There are very many reads and few writes.
- Readers need stable traversal without holding a lock for the whole traversal.
- Copying overhead on updates is acceptable.
- Traversal does not need to remove or replace elements via the iterator.

Examples include a configuration list read frequently but rarely changed, a listener list, or a notification recipient list.

Do not choose copy-on-write for large collections updated continuously, because each write may need to copy the entire array.

## Weakly Consistent: Traversing While the Collection Keeps Changing

A weakly consistent iterator allows traversing a collection concurrently with updates. It does not throw `ConcurrentModificationException` solely because the collection changes. However, the traversal does not represent a fixed snapshot.

Depending on the implementation's contract, the iterator may reflect some updates that occur after it was created. Client code must not assume every new element will definitely appear in the current traversal, or that every removed element will immediately disappear.

Typical concurrent collections with weakly consistent iterators include:

- `ConcurrentHashMap` and its `keySet()`, `values()`, and `entrySet()` views.
- `ConcurrentLinkedQueue` and `ConcurrentLinkedDeque`.
- `ConcurrentSkipListMap` and `ConcurrentSkipListSet`.
- `LinkedBlockingQueue` and several other `BlockingQueue` implementations.

### Example with ConcurrentHashMap

~~~java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> scores =
    new ConcurrentHashMap<>();

scores.put("An", 8);
scores.put("Binh", 9);

Iterator<Map.Entry<String, Integer>> iterator =
    scores.entrySet().iterator();

scores.put("Chi", 10);

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

`ConcurrentHashMap`'s iterator is designed to work while the map may be updated. It does not throw `ConcurrentModificationException` solely because the map changes.

The traversal may reflect some updates, but is not an atomic snapshot of the whole map. If the application needs an exact aggregation of the entire map at one point in time, a weakly consistent iterator does not meet that requirement.

### Example with ConcurrentLinkedQueue

~~~java
import java.util.Iterator;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<String> events =
    new ConcurrentLinkedQueue<>();

events.offer("Created");
events.offer("Validated");

Iterator<String> iterator = events.iterator();

events.offer("Published");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

The iterator is allowed to continue while the queue receives more elements. Per the implementation's contract, the traversal may or may not reflect newly added elements. Client code must not rely on Published necessarily appearing in an already started traversal.

If the goal is to consume events for processing, consider using `poll()` or an appropriate retrieval operation. An iterator is for observing a pass over the collection, not replacing a queue's element-consumption protocol.

### Weakly Consistent Is Not an Eventual Snapshot

Do not interpret weakly consistent as "the iterator will automatically see every change before finishing". Nor does it promise the final traversal equals an exact snapshot at the start or end time.

The specific contract determines:

- Which elements are guaranteed to appear.
- Whether elements added after iterator creation can appear.
- Whether elements removed during traversal can still be returned.
- Whether traversal order is guaranteed.
- Whether the iterator supports element removal or modification operations.

Read the documentation of the specific collection rather than inferring all of these properties from the phrase weakly consistent alone.

## Choosing a Policy Based on Application Needs

| Need | Usually Suitable Policy | Reason |
|---|---|---|
| Catch bugs early when modifying collection during traversal | Fail-fast | Can warn when external structural changes are detected outside the iterator. |
| Read a stable list while writers keep updating | Snapshot | The iterator retains the version captured at creation time. |
| Traverse a map or queue being updated by multiple threads | Weakly consistent | Allows observation during updates without failing fast just for changes. |
| Process an exact dataset at a single point in time | Snapshot or copy created under a lock | Requires a clearly defined consistent state. |
| Take and process individual tasks from a concurrent queue | `poll()` or `take()` | An iterator is not responsible for dequeuing elements. |
| Many reads, very few writes | Copy-on-write snapshot | Write cost is acceptable for stable reads. |

No policy is always best. Choosing wrongly can cause an application to read inconsistent data, consume excessive memory, or make false assumptions about which elements will appear.

## Synchronizing the Whole Traversal When Stable State Is Needed

A fail-fast collection such as `ArrayList` does not become thread-safe simply because its iterator checks a version counter. If multiple threads access the list, a shared lock can protect both modifications and traversals.

With the `Collections.synchronizedList` wrapper, client code must synchronize on the wrapper list itself during traversal:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> names = Collections.synchronizedList(
    new ArrayList<>(List.of("An", "Binh", "Chi"))
);

synchronized (names) {
    Iterator<String> iterator = names.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

The `synchronized` block holds the lock across the entire traversal. All code modifying the list must also use the same wrapper lock. If another reference modifies the backing list directly without this lock, the protection is broken.

This provides mutual exclusion: other threads needing the same lock wait until the traversal completes. It works well when observing stable state is required, though long traversals increase writer wait times.

If you do not want to hold the lock long, create a copy inside the synchronized region and traverse the copy outside the lock:

~~~java
List<String> snapshot;

synchronized (names) {
    snapshot = new ArrayList<>(names);
}

for (String name : snapshot) {
    System.out.println(name);
}
~~~

Creating the copy is protected by the same lock. After the copy is created, writers can resume modifying the original list while client code traverses the copy. This is an application-initiated snapshot.

## A Safe Collection Does Not Make Mutable Elements Safe Automatically

A concurrent collection may protect operations on its structure, but that does not automatically make all objects stored inside it thread-safe.

For instance, `ConcurrentHashMap<String, Task>` supports concurrent map operations. However, if multiple threads retrieve the same `Task` object and modify its mutable fields, the application still needs appropriate synchronization or immutable objects.

Separate two questions:

1. Does the collection protect adding, removing, looking up, or traversing elements?
2. Can the objects referenced by the collection be safely modified by multiple threads?

A weakly consistent iterator describes how the collection is traversed. It is not a synchronization contract for every data field of every element.

## Testing According to Each Policy

Tests should verify what the public contract guarantees. Do not write a single generic test demanding that every collection throw an exception or see new updates.

### Fail-Fast with ArrayList

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class FailFastIteratorTest {

    @Test
    void arrayListIteratorDetectsExternalStructuralChange() {
        List<String> names = new ArrayList<>(List.of("An", "Binh"));
        Iterator<String> iterator = names.iterator();

        names.add("Chi");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorRemoveAllowsTheSameIteratorToContinue() {
        List<String> names =
            new ArrayList<>(List.of("An", "Binh", "Chi"));
        Iterator<String> iterator = names.iterator();

        assertEquals("An", iterator.next());
        iterator.remove();

        assertEquals("Binh", iterator.next());
        assertEquals(List.of("Binh", "Chi"), names);
    }
}
~~~

The first test verifies the fail-fast behavior of the `ArrayList` implementation in use. This tests a specific implementation; do not use it to conclude every iterator must throw an exception on the same operation.

### Snapshot with CopyOnWriteArrayList

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

class SnapshotIteratorTest {

    @Test
    void existingIteratorKeepsItsSnapshot() {
        CopyOnWriteArrayList<String> names =
            new CopyOnWriteArrayList<>(List.of("An", "Binh"));

        Iterator<String> oldIterator = names.iterator();

        names.add("Chi");

        List<String> oldView = new ArrayList<>();
        oldIterator.forEachRemaining(oldView::add);

        assertEquals(List.of("An", "Binh"), oldView);
        assertEquals(List.of("An", "Binh", "Chi"), names);
    }

    @Test
    void newIteratorSeesTheUpdatedArray() {
        CopyOnWriteArrayList<String> names =
            new CopyOnWriteArrayList<>(List.of("An", "Binh"));

        Iterator<String> oldIterator = names.iterator();
        names.add("Chi");

        List<String> newView = new ArrayList<>();
        names.iterator().forEachRemaining(newView::add);

        assertEquals(List.of("An", "Binh", "Chi"), newView);
        assertTrue(oldIterator.hasNext());
    }
}
~~~

The tests verify that the old iterator retains the initial snapshot and the new iterator sees the new array. Do not expect the old iterator to receive elements added after it was created.

### Weakly Consistent with ConcurrentLinkedQueue

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.junit.jupiter.api.Test;

class WeaklyConsistentIteratorTest {

    @Test
    void iteratorCanContinueAfterQueueUpdate() {
        ConcurrentLinkedQueue<String> events =
            new ConcurrentLinkedQueue<>();

        events.offer("Created");
        events.offer("Validated");

        Iterator<String> iterator = events.iterator();

        events.offer("Published");

        List<String> seen = new ArrayList<>();
        assertDoesNotThrow(() -> iterator.forEachRemaining(seen::add));

        assertTrue(seen.contains("Created"));
        assertTrue(seen.contains("Validated"));

        // Do not assert that Published must appear in the old iterator.
        assertTrue(events.contains("Published"));
    }
}
~~~

The test does not require the old iterator to see `Published`, because reflecting updates after iterator creation is not a snapshot guarantee. The goal is to confirm the iterator can continue when the queue is updated and does not fail-fast solely because of that addition.

In real multithreaded tests, use `CountDownLatch`, `CyclicBarrier`, or similar synchronization tools to coordinate timing between reader and writer. Avoid using `Thread.sleep()` to guess when another thread has modified data. Only assert properties guaranteed by the collection's contract; do not enforce a single unique traversal outcome when the policy permits multiple outcomes.

## Workflow for Choosing and Using an Iterator When Updates Occur

Before using an iterator in a processing flow that may have concurrent updates, answer:

1. What is the concrete collection? Do not stop at the declared `List`, `Set`, or `Map` type.
2. Is the iterator fail-fast, snapshot, or weakly consistent according to the implementation's documentation?
3. Does the application need bug detection, a stable snapshot, or continued observation during updates?
4. Do changes happen before the iterator is created or after traversal has started?
5. Can iterator modification operations be used, or are consumption operations like `poll()` or `take()` needed?
6. If a snapshot is needed, must the snapshot be created under the same lock as writers?
7. Are the inner elements mutable and shared across multiple threads?
8. Are tests verifying the public contract or relying on implementation details?

Fail-fast is suited to detecting certain external structural modifications in ordinary collections. Snapshot is suited when reads must stay stable against structural updates after iterator creation. Weakly consistent is suited when a concurrent collection needs to allow traversal during updates without promising a fixed snapshot.

When decisions are grounded in specific library contracts, client code knows exactly what to expect from a traversal and avoids confusing bug detection, data snapshots, and weakly consistent observation.
