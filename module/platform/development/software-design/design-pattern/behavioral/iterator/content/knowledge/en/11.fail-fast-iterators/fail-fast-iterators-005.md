# Initializing expectedModCount on Iterator Creation

## Objectives

After this lesson, you will be able to:

- Explain why an iterator records the collection's structural version at the time it is created.
- Distinguish the collection's `modCount` from each iterator's `expectedModCount`.
- Trace what happens when the collection is structurally modified after an iterator has been created.
- Explain why removing via the iterator itself can continue traversing without throwing `ConcurrentModificationException` on itself.
- Recognize structural modifications versus element value modifications.
- Understand the best-effort limitation of fail-fast and choose appropriate strategies when concurrent updates are required.

## Idea: The Iterator Remembers the Version It Started Observing

An iterator needs to know the position of the next element, and in many collections it also needs to detect whether the data structure has been modified outside the current traversal.

A common technique is maintaining two counters:

- `modCount` belongs to the collection. It increments when the collection performs a structural modification according to the implementation's rules.
- `expectedModCount` belongs to the iterator. It records the `modCount` value the iterator observed at creation time or after the iterator itself performed an allowed modification.

When the iterator prepares to execute a checked operation, it compares the two values. If they differ, the collection has undergone a structural modification that the iterator has not synchronized with. The iterator can throw `ConcurrentModificationException`.

Conceptual model:

~~~text
Collection:
    modCount = 5

Create iterator:
    expectedModCount = modCount
    expectedModCount = 5

Iterator begins traversal:
    expectedModCount == modCount
    5 == 5  -> continue

Other code adds an element:
    modCount = 6
    expectedModCount is still 5

Iterator checks:
    expectedModCount != modCount
    5 != 6  -> ConcurrentModificationException
~~~

The key point of this lesson is initialization timing: the iterator records the current version when `iterator()` creates it. If the collection was modified before that moment, the new iterator records the new version and can begin a normal traversal.

## Why Does Each Iterator Need Its Own expectedModCount?

A collection can have multiple iterators existing simultaneously. Each iterator holds its own traversal position and needs to know the structural version that it is observing.

For example, two iterators created when `modCount` equals 3:

~~~text
Collection:
    modCount = 3

iteratorA:
    expectedModCount = 3
    cursor = 0

iteratorB:
    expectedModCount = 3
    cursor = 0
~~~

If `iteratorA` calls `next()`, it only changes A's cursor. Both version values remain equal and B remains valid.

If `iteratorA` calls `remove()` and that operation structurally modifies the collection, `modCount` increments to 4. `iteratorA` can update its own `expectedModCount` to 4 after successful removal. `iteratorB` still holds 3, so B's next check can detect the change:

~~~text
After iteratorA.remove():

Collection:
    modCount = 4

iteratorA:
    expectedModCount = 4   -> synchronized

iteratorB:
    expectedModCount = 3   -> stale version
~~~

Thus, one iterator can continue after removing an element itself, while another iterator on the same collection can fail fast.

## What Counts as a Structural Modification?

`modCount` usually represents structural modifications, not a counter of every data write.

For an `ArrayList`-style list, operations such as adding or removing elements change the element count or list structure. Conversely, replacing a value at an existing position via `set(index, value)` does not change the list size.

| Example operation on ArrayList | Structural modification? | Typical effect on modCount |
|---|---|---|
| `add(value)` | Yes | Increments |
| `add(index, value)` | Yes | Increments |
| `remove(index)` | Yes | Increments |
| `clear()` when list has elements | Yes | Increments |
| `set(index, value)` | No | Does not increment |
| Reading `get(index)` | No | Does not increment |

This classification follows `ArrayList` behavior; each collection defines which operations count as structural modifications according to its contract and implementation. Do not assume `modCount` is a public API or that every collection uses the exact same internal mechanism.

Example with `ArrayList`:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
Iterator<String> iterator = names.iterator();

names.set(1, "Chi"); // Replace value, size unchanged

System.out.println(iterator.next()); // An
System.out.println(iterator.next()); // Chi
~~~

The iterator does not necessarily throw `ConcurrentModificationException` when an existing element is replaced via `set()`. In the `ArrayList` example, the iterator reads elements from the list and can see the new value at an unvisited position.

Conversely:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh"));
Iterator<String> iterator = names.iterator();

names.add("Chi"); // Structural change after iterator creation

iterator.next();  // May throw ConcurrentModificationException
~~~

The `add()` call modifies the structure. The old iterator still holds the version captured upon creation.

## Initializing expectedModCount in a Custom Collection's Iterator

We can illustrate the mechanism using a small collection named `VersionedList<E>`. The collection manages an internal list and a `modCount` counter. Each new iterator captures the counter value in `expectedModCount`.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class VersionedList<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public int size() {
        return elements.size();
    }

    public void add(E value) {
        elements.add(value);
        modCount++;
    }

    public E get(int index) {
        return elements.get(index);
    }

    // Replace an existing value without changing structure.
    public E set(int index, E value) {
        return elements.set(index, value);
    }

    public E removeAt(int index) {
        E removed = elements.remove(index);
        modCount++;
        return removed;
    }

    @Override
    public Iterator<E> iterator() {
        return new VersionedIterator();
    }

    private final class VersionedIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;

        // Capture the version immediately when the iterator object is created.
        private int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return cursor < elements.size();
        }

        @Override
        public E next() {
            checkForComodification();

            if (cursor >= elements.size()) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;
            return elements.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "Must call next() before remove()"
                );
            }

            VersionedList.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;

            // The iterator modified the collection itself, so synchronize the version.
            expectedModCount = modCount;
        }
    }
}
~~~

The most important line is in the iterator's field initialization:

~~~java
private int expectedModCount = modCount;
~~~

Each time `iterator()` is called, `new VersionedIterator()` creates a new object. When that object is created, the initializer reads the collection's current `modCount` value and stores it in the iterator's own field.

Example:

~~~java
VersionedList<String> names = new VersionedList<>();
names.add("An");   // modCount = 1
names.add("Binh"); // modCount = 2

Iterator<String> first = names.iterator();
// first.expectedModCount = 2

names.add("Chi");  // modCount = 3

Iterator<String> second = names.iterator();
// second.expectedModCount = 3
~~~

`first` was created before adding Chi, so it holds version 2. `second` was created after adding Chi, so it holds version 3. When checked, `first` detects the mismatch while `second` starts on the current structure.

## Tracing the Timeline of expectedModCount

Suppose the collection has three elements A, B, C and `modCount = 3`.

| Time | Event | modCount | Old iterator's expectedModCount |
|---|---|---:|---:|
| T0 | Collection has A, B, C | 3 | No iterator yet |
| T1 | Create iterator | 3 | 3 |
| T2 | Call `next()` returning A | 3 | 3 |
| T3 | External code adds D | 4 | 3 |
| T4 | Iterator checks version | 4 | 3 |
| T5 | Detects mismatch | 4 | Throws `ConcurrentModificationException` |

If a new iterator is created at T3 after D was added, the new iterator captures 4:

~~~java
VersionedList<String> names = new VersionedList<>();
names.add("A");
names.add("B");

Iterator<String> oldIterator = names.iterator();

names.add("C");

Iterator<String> newIterator = names.iterator();

System.out.println(newIterator.next()); // A
System.out.println(newIterator.next()); // B
System.out.println(newIterator.next()); // C
~~~

`newIterator` does not fail just because the collection was modified earlier. It was created after the modification, so its `expectedModCount` matches the current `modCount`.

Do not confuse this with the old iterator updating its version automatically. The old iterator does not automatically learn that a change occurred; it retains the value captured when it was created.

## Why Does iterator.remove() Update expectedModCount?

A fail-fast iterator does not mean every modification operation invalidates that same iterator. The `Iterator` contract allows an iterator supporting `remove()` to remove the element it just returned.

When the iterator removes an element itself, it knows precisely the change it just made. Therefore, the implementation can update `expectedModCount` after a successful removal:

~~~java
public void remove() {
    checkForComodification();

    if (lastReturned < 0) {
        throw new IllegalStateException();
    }

    collection.removeAt(lastReturned);
    cursor = lastReturned;
    lastReturned = -1;

    expectedModCount = modCount;
}
~~~

If the last line were omitted, the next check would see the old `expectedModCount` differing from the new `modCount` and throw `ConcurrentModificationException`, even though the modification was validly performed by the iterator itself.

Example with `VersionedList`:

~~~java
VersionedList<String> names = new VersionedList<>();
names.add("An");
names.add("Binh");
names.add("Chi");

Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An
iterator.remove();                   // Iterator removes An itself

System.out.println(iterator.next()); // Binh
System.out.println(iterator.next()); // Chi
~~~

After `remove()`, the iterator adjusts the cursor so the next element is not skipped, invalidates `lastReturned` to prevent double removal, and synchronizes `expectedModCount` with the new version.

Other iterators on the same collection are not updated this way. They still hold the old version and may fail fast on their next check.

## Fail-Fast When Using Enhanced For

An enhanced for loop over an `Iterable` uses an iterator. Therefore, if client code modifies the collection's structure directly inside the loop body, the iterator can detect a version mismatch.

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // Modifying collection outside the iterator
    }
}
~~~

With `ArrayList`, this style can throw `ConcurrentModificationException` on the iterator's next check operation. The exception might occur on the next `next()` or another operation depending on the implementation; do not rely on a fixed exception site across all collections.

The fix is letting the iterator perform the removal:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Binh")) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Chi]
~~~

Or use `removeIf` when the removal condition can be expressed as a predicate:

~~~java
names.removeIf(name -> name.equals("Binh"));
~~~

With `ListIterator`, you can use the iterator's own `add()` or `remove()` to update the list during traversal per its contract.

## What Fail-Fast Does Not Guarantee

Fail-fast is useful for catching certain programming errors, but it is not a synchronization mechanism or data protection against concurrent access.

Remember the following limitations:

1. **Best-effort:** the Java Collections Framework describes fail-fast as an error-detection effort. There is no guarantee that all structural modifications will be detected.
2. **Not only for multiple threads:** a single thread can also trigger `ConcurrentModificationException` if it modifies the collection outside an active iterator.
3. **Not a replacement for locks:** `modCount` is not a lock and does not make collection operations atomic.
4. **Do not use exceptions for control flow:** programs should not rely on `ConcurrentModificationException` to decide synchronization or data recovery.
5. **Not all collections are fail-fast:** some concurrent collections use weakly consistent or snapshot iterators.
6. **Not all methods check at the same time:** check locations depend on implementation. For example, do not infer that `hasNext()` of every iterator always checks `modCount`.

`modCount` in the example is an ordinary `int` variable. If multiple threads access the collection without synchronization, reading and writing this variable provides no memory safety guarantees. Comparing two integers does not replace locking, concurrent structures, or data-sharing rules.

## Comparing Iterator Policies When the Collection Changes

Not every collection uses `expectedModCount`. Iterator policies vary depending on intended use.

| Policy | Behavior when collection changes | Examples |
|---|---|---|
| Fail-fast | May throw `ConcurrentModificationException` when an external structural modification is detected. | `ArrayList`, `HashMap`, `HashSet`. |
| Snapshot | Traverses a data snapshot taken at iterator creation time. | `CopyOnWriteArrayList`. |
| Weakly consistent | May observe some concurrent updates; not a fixed snapshot and does not fail-fast merely because the collection changes. | `ConcurrentHashMap`, `ConcurrentLinkedQueue`. |

### Snapshot Iterator

`CopyOnWriteArrayList` creates an iterator over a snapshot array. If the underlying list changes after the iterator is created, the current iterator still traverses the captured array. A new iterator can observe the new version.

~~~java
CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("An", "Binh"));

Iterator<String> oldIterator = names.iterator();

names.add("Chi");

while (oldIterator.hasNext()) {
    System.out.println(oldIterator.next());
}
// Old iterator sees only An, Binh.

Iterator<String> newIterator = names.iterator();
// New iterator sees An, Binh, Chi.
~~~

Snapshots provide stable traversal, but creating copies incurs memory and time costs on updates. `CopyOnWriteArrayList`'s iterator does not support `remove()`, `set()`, or `add()`.

### Weakly Consistent Iterator

`ConcurrentHashMap` and other concurrent collections may provide weakly consistent iterators. The iterator does not throw `ConcurrentModificationException` solely because the collection changes concurrently. It may reflect some updates but does not guarantee seeing all changes occurring after iterator creation.

~~~java
ConcurrentHashMap<String, Integer> scores =
    new ConcurrentHashMap<>();

scores.put("An", 8);
scores.put("Binh", 9);

Iterator<String> iterator = scores.keySet().iterator();

scores.put("Chi", 10);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Do not write tests requiring a weakly consistent iterator to always see or always miss Chi. The contract allows observing updates in a weakly consistent manner without creating an exact point-in-time snapshot.

## Testing Initialization Timing and Version Synchronization

Tests must distinguish old iterators, new iterators, and iterators modifying the collection themselves.

JUnit 5 example for `VersionedList` above:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;

import org.junit.jupiter.api.Test;

class VersionedListTest {

    @Test
    void iteratorCreatedBeforeStructuralChangeDetectsMismatch() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();
        values.add("C");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorCreatedAfterStructuralChangeCapturesCurrentVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        values.add("C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
    }

    @Test
    void iteratorRemoveUpdatesExpectedVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals("B", iterator.next());
        assertEquals(1, values.size());
    }

    @Test
    void externalSetDoesNotChangeStructureInThisImplementation() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> iterator = values.iterator();
        values.set(1, "X");

        assertEquals("A", iterator.next());
        assertEquals("X", iterator.next());
    }

    @Test
    void twoIteratorsDoNotShareExpectedVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");

        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("A", first.next());
        first.remove();

        assertThrows(
            ConcurrentModificationException.class,
            second::next
        );

        assertEquals("B", first.next());
    }

    @Test
    void failedNextAtEndDoesNotChangeCollectionVersion() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");

        Iterator<String> iterator = values.iterator();
        assertEquals("A", iterator.next());

        assertThrows(
            java.util.NoSuchElementException.class,
            iterator::next
        );

        assertEquals(1, values.size());
    }
}
~~~

The tests verify:

- An iterator created before a structural modification detects the version mismatch.
- An iterator created after a modification captures the current version and traverses normally.
- `remove()` via the iterator updates `expectedModCount`, so traversal can continue.
- `set()` in the example implementation does not alter the structural counter.
- Two iterators have separate expected versions; the first iterator's removal can cause the second iterator to fail fast.
- Calling `next()` after elements are exhausted throws `NoSuchElementException` without changing the collection.

In real tests, avoid depending on internal details like specific numerical values of `modCount`. Test the public behavior of the iterator and only inspect the counter directly in collection implementation exercises you own.

## Fail-Fast Iterator Design Process

When building a custom collection with a fail-fast iterator, define:

1. Which operations are structural modifications and when `modCount` increments.
2. When iterators are created and where `expectedModCount` is captured.
3. Which iterator operations check the version before accessing data.
4. If the iterator supports `remove()`, how it updates `expectedModCount` after a successful modification.
5. How other iterators on the same collection will react when one iterator modifies data.
6. Whether value-replacing operations like `set()` count as structural modifications in the implementation.
7. Whether the collection needs fail-fast, snapshot, weakly consistent, or synchronization for concurrent access.

`expectedModCount` is the version an iterator records when starting a traversal. Comparing it against `modCount` helps detect certain structural modifications outside the iterator. When the iterator performs a supported removal itself, it resynchronizes its own version to continue traversing. Understanding the version-capture timing and best-effort limitations helps you use fail-fast for its intended purpose without mistaking it for a multi-threaded safety mechanism.
