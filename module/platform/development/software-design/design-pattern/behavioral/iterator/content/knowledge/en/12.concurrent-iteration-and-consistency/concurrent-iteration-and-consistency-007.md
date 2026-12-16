# Modification Restrictions on CopyOnWriteArrayList Iterators

**CopyOnWriteArrayList<E>** is designed for scenarios with many reads and few writes. Each structural modification creates a new backing array and then publishes the new array to read operations. A created iterator holds a reference to the array at the start of traversal, so it continues reading that snapshot even if elements are added, removed, or replaced in the current list.

An important consequence is that the iterator of **CopyOnWriteArrayList** is read-only. **Iterator.remove()** and **ListIterator.add()**, **ListIterator.set()**, **ListIterator.remove()** are all unsupported and throw **UnsupportedOperationException**. If you need to modify data, invoke update methods directly on the list; existing iterators still see the old snapshot, while iterators created afterward will see the new state.

This lesson explains why that restriction is part of the snapshot policy, how to update data safely via the list's API, and the costs to consider when choosing copy-on-write.

## 1. How CopyOnWriteArrayList Organizes Data

The list maintains an array of references as its current state. When a write occurs, the implementation creates a copy of the array with the new contents and publishes that array. An iterator grabs the current array at creation time and uses that array for the entire traversal.

~~~mermaid
flowchart TD
    A["Current list: array A"] --> B["Create iterator I"]
    B --> C["I holds snapshot A"]
    A --> D["Add / remove / replace via list"]
    D --> E["Create and publish array B"]
    C --> F["I continues reading A"]
    E --> G["New iterator J reads B"]
~~~

Two states can coexist:

- Snapshot A continues to be held by the old iterator to finish traversal.
- Array B is the current state of the list and is used by new iterators.

As a result, the iterator does not need to coordinate its cursor with concurrent writes happening on the array it is reading. It does not throw **ConcurrentModificationException** simply because the list was modified after the iterator was created.

## 2. The Iterator Is a Snapshot and Does Not Support Editing

The iterator of **CopyOnWriteArrayList** provides forward traversal, but does not support removing elements through the iterator:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

Iterator<String> iterator = names.iterator();
System.out.println(iterator.next()); // An

iterator.remove(); // UnsupportedOperationException
~~~

Similarly, **ListIterator** supports forward/backward traversal and index queries, but mutating operations are rejected:

Each operation below is tested on a separate iterator:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> setIterator = names.listIterator();
setIterator.next();
setIterator.set("Anh"); // UnsupportedOperationException
~~~

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> addIterator = names.listIterator();
addIterator.add("Chi"); // UnsupportedOperationException
~~~

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> removeIterator = names.listIterator();
removeIterator.next();
removeIterator.remove(); // UnsupportedOperationException
~~~

These operations are unsupported because modifying the snapshot directly while the iterator is reading it would break traversal stability. There is no way to use **remove()** or **set()** through the iterator to update the current list.

### 2.1. Distinguishing Iterator Operations from List Operations

| Target Object | Method | Supported? | Result |
|---|---|---|---|
| **Iterator** | **hasNext()**, **next()** | Yes | Traverses snapshot |
| **Iterator** | **remove()** | No | Throws **UnsupportedOperationException** |
| **ListIterator** | **hasPrevious()**, **previous()**, **nextIndex()**, **previousIndex()** | Yes | Traverses snapshot bidirectionally |
| **ListIterator** | **add()**, **set()**, **remove()** | No | Throws **UnsupportedOperationException** |
| **CopyOnWriteArrayList** | **add()**, **remove()**, **set()** | Yes | Updates current state with a new array |
| **CopyOnWriteArrayList** | **removeIf()**, **replaceAll()**, **sort()** | Yes | Performs updates directly on the list |

Traversal capability and modification capability are two separate contracts. The fact that a **ListIterator** allows calling **previous()** does not mean it supports **add()**, **set()**, or **remove()**.

## 3. Updating Directly via CopyOnWriteArrayList

If you want to add, remove, or replace elements, call methods on the list itself:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

names.add("Chi");
names.set(0, "Anh");
names.remove("Binh");

System.out.println(names); // [Anh, Chi]
~~~

Each update operation creates a new array state. Iterators created before these operations continue reading the old snapshot; iterators created afterward will read the new state.

### 3.1. Old and New Iterators See Different Data

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

Iterator<String> oldIterator = names.iterator();

names.add("Chi");
names.set(0, "Anh");
names.remove("Binh");

List<String> oldView = new ArrayList<>();
oldIterator.forEachRemaining(oldView::add);

List<String> currentView = new ArrayList<>();
names.iterator().forEachRemaining(currentView::add);

System.out.println(oldView);     // [An, Binh]
System.out.println(currentView); // [Anh, Chi]
~~~

The old iterator does not see the new element, nor does it see the replacement of "An" with "Anh" or the removal of "Binh". A new iterator created after the updates sees the current state.

This is useful when a read pass needs stability even as other threads continue updating the list. However, if the business logic requires a read pass to always reflect the latest data, an old snapshot may not be appropriate.

### 3.2. Using removeIf() Instead of Iterator.remove()

**CopyOnWriteArrayList** supports **removeIf(predicate)** as a list operation:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(
                Arrays.asList("An", "", "Binh", ""));

names.removeIf(String::isEmpty);

System.out.println(names); // [An, Binh]
~~~

There is no need to obtain an iterator and remove elements one by one. **removeIf()** updates the current state of the list; previously created iterators retain the initial snapshot.

If the predicate has side effects or depends on external mutable state, design carefully. The predicate should focus on deciding whether an element satisfies the removal condition.

### 3.3. Using replaceAll() or set() to Replace Elements

Elements can be replaced via list methods:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("an", "binh"));

names.replaceAll(String::toUpperCase);
names.set(0, "ANH");

System.out.println(names); // [ANH, BINH]
~~~

Iterators created before calling **replaceAll()** or **set()** still return the values from the old snapshot. A new iterator will observe the updated values.

## 4. A Snapshot Is a Structural Copy, Not a Deep Copy of Elements

The backing array is copied, but the objects stored in the array are not deep-cloned. The snapshot holds the element references as of iterator creation time.

~~~java
final class Task {
    private String label;

    Task(String label) {
        this.label = label;
    }

    String getLabel() {
        return label;
    }

    void setLabel(String label) {
        this.label = label;
    }
}

CopyOnWriteArrayList<Task> tasks =
        new CopyOnWriteArrayList<>(Arrays.asList(new Task("Draft")));

Iterator<Task> iterator = tasks.iterator();
Task task = tasks.get(0);
task.setLabel("Reviewed");

System.out.println(iterator.next().getLabel()); // Reviewed
~~~

The iterator still holds a reference to the same **Task** object. Changing the **label** field does not alter the list structure, so the old iterator also observes the new field value when reading that object.

Thus, a **CopyOnWriteArrayList** snapshot is stable with respect to the reference structure in the array, but does not guarantee deep immutability of element state. If one thread changes an object's field while another thread reads it, the application still needs synchronization or immutable objects to guarantee visibility and consistency of that field. If deeply immutable data is needed, use immutable elements or design an appropriate copying mechanism.

## 5. Behavior Under Multiple Threads

**CopyOnWriteArrayList** fits scenarios with many reader threads and a few writer threads. Write operations are coordinated internally and publish a new array; iterators read the snapshot without needing an external lock throughout the traversal.

For example, one thread can traverse while another thread adds an element:

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

Iterator<String> snapshot = names.iterator();

// Another thread may execute:
names.add("Chi");

// The traversing thread still reads the captured snapshot:
snapshot.forEachRemaining(System.out::println);
// An
// Binh
~~~

The iterator does not see "Chi" because it was added after the snapshot was created. A new iterator will see "Chi".

### 5.1. No ConcurrentModificationException Simply Because the List Changes

With a snapshot iterator, modifying the current list does not invalidate an old iterator's cursor. Therefore, do not write code expecting **ConcurrentModificationException** to detect updates:

~~~java
CopyOnWriteArrayList<Integer> values =
        new CopyOnWriteArrayList<>(Arrays.asList(1, 2, 3));
Iterator<Integer> iterator = values.iterator();

values.add(4);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Does not throw ConcurrentModificationException because the iterator reads a snapshot.
~~~

This differs from fail-fast iterators of collections such as **ArrayList**, where structural modification outside the iterator can cause the next traversal step to throw **ConcurrentModificationException**. The two iterator types provide two different change-observation policies.

### 5.2. Snapshots Do Not Guarantee an Atomic Business Sequence

A snapshot iterator only stabilizes the set of references it traverses. It does not turn multiple operations on the list into an atomic transaction and does not automatically protect mutable state inside elements.

For example, if the application needs to check the list and add only when the count is below a limit, two threads can still read the same state and both decide to add. If a business rule must be strictly enforced, application-level locking or an atomic mechanism is needed.

## 6. Costs and Limitations of Copy-on-Write

The advantage of **CopyOnWriteArrayList** comes from snapshot reads without lock coordination during traversal. In return, write operations carry significant cost:

| Operation | Cost Characteristic |
|---|---|
| Creating an iterator | Typically O(1), holds a reference to the snapshot array |
| Traversing n elements | O(n), no external lock needed for the iterator |
| Adding or removing an element | Typically O(n) due to allocating a new array and copying references |
| Replacing an element | May allocate a new array, O(n) cost |
| Retaining many old iterators | Old snapshots remain in memory until no references remain |

This collection type is appropriate when:

- Reads greatly outnumber writes.
- Each read pass needs a stable structural snapshot.
- The list is usually moderate in size.
- Updates can tolerate the copying cost.

It is unsuitable when:

- The collection changes continuously or has a high write rate.
- The list is very large and frequent array copying causes memory pressure.
- Callers need to modify elements through the iterator.
- Business logic requires a running iterator to immediately see newly added or removed elements.

If you need to update multiple elements at once, consider a batch operation like **addAll()** or **removeIf()** instead of looping over many individual write calls. This gives the implementation an opportunity to perform fewer copies.

## 7. Testing Modification Restrictions and Snapshots with JUnit 5

The following tests verify that the old iterator preserves its snapshot, a new iterator sees the new state, and modifications via the iterator are rejected.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CopyOnWriteArrayListIteratorTest {
    @Test
    void iteratorKeepsSnapshotAfterListChanges() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        Iterator<String> oldIterator = names.iterator();

        names.add("Chi");
        names.set(0, "Anh");
        names.remove("Binh");

        List<String> oldValues = new ArrayList<>();
        oldIterator.forEachRemaining(oldValues::add);

        assertEquals(Arrays.asList("An", "Binh"), oldValues);
        assertEquals(Arrays.asList("Anh", "Chi"), new ArrayList<>(names));
    }

    @Test
    void iteratorRemoveIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        Iterator<String> iterator = names.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void listIteratorSetIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.set("Anh"));
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void listIteratorAddIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = names.listIterator();

        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("Chi"));
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void listIteratorRemoveIsUnsupported() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }

    @Test
    void removeIfChangesTheListButNotAnExistingSnapshot() {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "", "Binh"));
        Iterator<String> oldIterator = names.iterator();

        names.removeIf(String::isEmpty);

        List<String> oldValues = new ArrayList<>();
        oldIterator.forEachRemaining(oldValues::add);

        assertEquals(Arrays.asList("An", "", "Binh"), oldValues);
        assertEquals(Arrays.asList("An", "Binh"), new ArrayList<>(names));
    }
}
~~~

## 8. Selection Rules

| Requirement | Appropriate Approach |
|---|---|
| Stable traversal while other threads update the list | Create a snapshot iterator of **CopyOnWriteArrayList** |
| Add elements | Call **list.add()** or **list.addAll()** |
| Remove conditionally | Call **list.removeIf(predicate)** |
| Replace an element | Call **list.set(index, value)** or **list.replaceAll()** |
| Need an iterator that directly edits elements being traversed | Choose a collection whose iterator supports modification, such as **ArrayList** or **LinkedList** |
| Frequent writes on a large list | Consider another collection suited to the update frequency |

**CopyOnWriteArrayList** intentionally separates snapshot reading rights from list modification rights. `Iterator` and `ListIterator` only traverse captured data; all changes must go through the list API. This design keeps read passes stable under concurrent structural changes, in exchange for potentially copying the entire backing array on every write. Choose the collection type according to read/write ratio and application consistency requirements, not simply because it implements **List<E>**.
