# Impact of One Iterator Mutating a Collection on Another Iterator

Two iterators created from the same collection have **separate traversal states**, yet they read and operate on a **shared data structure**. Therefore, advancing the first iterator does not change the cursor of the second iterator; conversely, if the first iterator adds or removes elements, the structure that the second iterator relies on has changed. With fail-fast collections like `ArrayList` and `LinkedList`, the second iterator may throw `ConcurrentModificationException` on its next operation.

This is a key distinction when a program opens multiple traversals over the same list: the cursor belongs to each iterator, while the data belongs to the collection. An iterator can update its own state after modifying the collection, but it cannot update the internal state of other iterators.

After this lesson, you can:

- Distinguish each iterator's private state from the shared collection structure.
- Explain why `Iterator A.remove()` can cause `Iterator B` to fail-fast.
- Distinguish structural modifications from size-preserving value replacements.
- Choose an approach when multiple traversals are needed alongside additions and removals.
- Compare fail-fast, snapshot iterators, and weakly consistent iterators.
- Test the impact of one iterator modifying a collection on another iterator.

## 1. Two independent iterators sharing the same data

Every call to `collection.iterator()` creates an iterator object with its own cursor. For the list `[A, B, C]`, two newly created iterators both start before the first element:

```text
Shared collection: [ A ] [ B ] [ C ]

Iterator A: cursor before A
Iterator B: cursor before A
```

If `A.next()` returns `A`, only iterator A's cursor advances. Iterator B remains at the start of the list, and the next `B.next()` call also returns `A`, provided the collection has not changed in a way that affects traversal.

```java
List<String> names = new ArrayList<>(Arrays.asList("A", "B", "C"));
Iterator<String> iteratorA = names.iterator();
Iterator<String> iteratorB = names.iterator();

System.out.println(iteratorA.next()); // A
System.out.println(iteratorA.next()); // B
System.out.println(iteratorB.next()); // A
```

The two iterators do not share a cursor. However, they do not have separate copies of the list either. Both reference the same `names` collection, so structural modifications to the collection can affect the validity of both traversals.

## 2. The mutating iterator can continue; the other may be invalidated

Standard collections such as `ArrayList` typically use a structural modification counter (`modCount`) to support fail-fast behavior. An iterator records the structural version when created. When the iterator itself removes an element via `remove()`, the collection increments the counter and the mutating iterator updates its own expected version. Thus, the iterator that performed the change can continue traversing.

The other iterator still holds the old version. It is not notified to adjust its cursor or update its version. When that iterator invokes an operation that checks for modification, the collection may throw `ConcurrentModificationException`.

```java
List<String> names = new ArrayList<>(Arrays.asList("A", "B", "C"));
Iterator<String> iteratorA = names.iterator();
Iterator<String> iteratorB = names.iterator();

System.out.println(iteratorA.next()); // A
System.out.println(iteratorB.next()); // A

iteratorA.remove();                  // Removes A via iteratorA
System.out.println(iteratorA.next()); // B: iteratorA can continue

System.out.println(iteratorB.next()); // ArrayList throws ConcurrentModificationException
```

After `iteratorA.remove()`, the list is `[B, C]`. Iterator A adjusted its cursor and expected version. Iterator B still has the cursor and version recorded before the deletion. It does not automatically switch to a new traversal over `[B, C]`.

This also occurs if iterator A uses `ListIterator.add()` to insert an element. Adding modifies the collection's structure; iterator A updates its own state, while iterator B remains based on the old structure.

## 3. Distinguishing structural modification from value replacement

Not every element change causes other iterators to fail-fast. Distinguish:

- **Structural modification:** adding or removing elements, changing the size or organization of elements. With `ArrayList`, `add()` and `remove()` are examples. Another iterator may detect the change and throw `ConcurrentModificationException`.
- **Replacing a value at an existing position:** updating the contents of an element without changing the number of elements. With `ArrayList`, `set(index, value)` is not a structural modification and does not increment `modCount`.

For example, suppose iterator B has not yet read the first element. Iterator A replaces that element with `set()`. Iterator B can receive the new value when reading that position:

```java
List<String> names = new ArrayList<>(Arrays.asList("A", "B"));
ListIterator<String> iteratorA = names.listIterator();
ListIterator<String> iteratorB = names.listIterator();

System.out.println(iteratorA.next()); // A
iteratorA.set("AA");                 // Value replacement, size unchanged

System.out.println(iteratorB.next()); // AA
```

Iterator B does not fail-fast in this example because `set()` does not alter the structure of `ArrayList`. It reads the element from the collection at the time `next()` is called, so it sees the replaced value. If B had already read element A earlier, the value already returned to client code does not change retroactively.

The specific policy still depends on the implementation. Do not conclude that all value updates in every collection are observed by other iterators in the same way. Rely on the contract of the collection in use.

## 4. Direct collection mutation also affects all open iterators

If client code calls `list.add()` or `list.remove()` directly while multiple iterators are active, none of the iterators have their expected version updated. With `ArrayList`, old iterators can fail-fast on their next version-checking operation.

```java
List<Integer> numbers = new ArrayList<>(Arrays.asList(10, 20, 30));
Iterator<Integer> a = numbers.iterator();
Iterator<Integer> b = numbers.iterator();

System.out.println(a.next()); // 10
System.out.println(b.next()); // 10

numbers.add(40);             // Direct collection modification

a.next();                    // ArrayList may throw ConcurrentModificationException
b.next();                    // Iterator b also holds an outdated version
```

Direct modification does not affect only one other iterator. All fail-fast iterators created prior to the structural modification can become invalid. Creating a new iterator after the modification begins a traversal based on the collection's current state.

Do not use `list.remove(index)` or `list.add(value)` to modify a list while an iterator is traversing if you intend to continue using that iterator. Use the update operations of the iterator controlling the traversal.

## 5. How to handle multiple traversals

The right approach depends on the program's goal:

| Need | Suitable approach | Reason |
| --- | --- | --- |
| One traversal needs to remove elements | Use `iterator.remove()` | The iterator adjusts its own state after deletion |
| One traversal needs to insert, replace, and remove | Use `ListIterator.add()`, `set()`, `remove()` | Operations are coordinated with that traversal's cursor |
| Need a second traversal after the collection changed | Create a new iterator after modifications finish | The new iterator records the current collection state |
| Two algorithms need stable data throughout traversal | Traverse over a copy or snapshot | Changes to the original collection do not alter the captured data |
| Multiple threads need reads and writes with specific consistency policies | Choose a suitable concurrent collection | Iterators may have weakly consistent or snapshot contracts |

### One iterator responsible for updates

If the algorithm only needs a single pass, let that iterator perform deletions or insertions. For example:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh", ""));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    if (iterator.next().isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh]
```

If a second pass is needed, create a new iterator after the update pass completes:

```java
for (String name : names) {
    System.out.println(name);
}
```

Do not keep an old iterator expecting it to automatically synchronize with changes made by another iterator.

### Using a copy when a stable view is needed

If two algorithms must traverse data without affecting each other, create a copy:

```java
List<String> original = new ArrayList<>(Arrays.asList("A", "B", "C"));
List<String> snapshot = new ArrayList<>(original);

Iterator<String> reader = snapshot.iterator();
Iterator<String> writer = original.iterator();

if (writer.hasNext()) {
    writer.next();
    writer.remove();
}

while (reader.hasNext()) {
    System.out.println(reader.next()); // A, B, C from the copy
}
```

Here `reader` traverses `snapshot`, while `writer` mutates `original`. The two iterators no longer share a collection. This copy is a shallow copy: element references are copied, not deep copies of inner objects. If elements are mutable objects whose contents change, both lists can still reference those same objects.

## 6. Fail-fast is neither a snapshot nor a synchronization lock

Fail-fast is a mechanism to detect certain structural modifications made outside the iterator. With `ArrayList` and `LinkedList`, iterators typically record a modification counter and throw `ConcurrentModificationException` when they detect a version mismatch.

Keep three things in mind:

1. Fail-fast is best-effort. Programs must not rely on the exception definitely occurring in every situation.
2. Fail-fast does not synchronize threads and does not prevent two threads from mutating the collection simultaneously.
3. Iterators of different collections can have different policies; not every iterator is fail-fast.

A snapshot iterator reads from a data snapshot created when the iterator was initialized. For example, `CopyOnWriteArrayList`'s iterator traverses a snapshot array. Changes to the collection after creating the iterator do not change the sequence of elements seen by that iterator. `CopyOnWriteArrayList`'s iterator does not support `remove()`, `set()`, or `add()`; these operations throw `UnsupportedOperationException`.

Some concurrent collections, such as `ConcurrentHashMap`, provide weakly consistent iterators. The iterator does not throw `ConcurrentModificationException` in the usual fail-fast manner and may reflect some changes that happen during traversal. It is not a consistent snapshot at a single point in time. If the application requires an exact snapshot, choose an explicit snapshotting approach.

With `Collections.synchronizedList`, you must synchronize on the list itself throughout the entire loop as instructed by the wrapper. Locking prevents threads following the same synchronization discipline from modifying the list concurrently during traversal. However, if the same thread creates two iterators and uses iterator A to change the structure, locking does not update iterator B's stale state; iterator B can still fail-fast.

## 7. Testing interaction between two iterators

Tests should clearly demonstrate two independent cursors, the shared collection, and the difference between structural modification and value replacement. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class MultipleIteratorMutationTest {
    @Test
    void twoIteratorsHaveIndependentCursorsWithoutMutation() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> a = values.iterator();
        Iterator<String> b = values.iterator();

        assertEquals("A", a.next());
        assertEquals("B", a.next());
        assertEquals("A", b.next());
    }

    @Test
    void removeThroughOneArrayListIteratorInvalidatesTheOther() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> a = values.iterator();
        Iterator<String> b = values.iterator();

        assertEquals("A", a.next());
        assertEquals("A", b.next());
        a.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", a.next());
        assertThrows(ConcurrentModificationException.class, b::next);
    }

    @Test
    void directStructuralChangeCanInvalidateBothIterators() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> a = values.iterator();
        Iterator<String> b = values.iterator();

        values.add("C");

        assertThrows(ConcurrentModificationException.class, a::next);
        assertThrows(ConcurrentModificationException.class, b::next);
    }

    @Test
    void nonStructuralSetCanBeObservedByAnotherIterator() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> a = values.listIterator();
        ListIterator<String> b = values.listIterator();

        assertEquals("A", a.next());
        a.set("AA");

        assertEquals("AA", b.next());
        assertEquals(Arrays.asList("AA", "B"), values);
    }

    @Test
    void snapshotIteratorKeepsItsOriginalView() {
        CopyOnWriteArrayList<String> values =
            new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> snapshot = values.iterator();

        values.add("C");

        assertEquals("A", snapshot.next());
        assertEquals("B", snapshot.next());
        assertFalse(snapshot.hasNext());
        assertThrows(UnsupportedOperationException.class, snapshot::remove);
    }
}
```

The fail-fast tests above rely on `ArrayList`'s behavior on a single thread. Do not use that result to assert that every implementation throws the exact same exception. For snapshot or weakly consistent collections, test according to the collection's published contract.

## 8. Common mistakes

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Thinking two iterators have separate cursors so they can mutate the collection independently | The other iterator may fail-fast because the shared structure changed | Treat cursors as separate, but the collection as shared data |
| Assuming `iteratorA.remove()` affects only iterator A | Iterator B may hold a stale structural version | Recreate iterator B after changes if a new traversal is needed |
| Mutating the collection directly while an iterator is running | May receive `ConcurrentModificationException` | Use the update operations of the iterator controlling the traversal |
| Treating `set()` the same as `add()` or `remove()` | Confuses value replacement with structural modification | Distinguish value updates from element-count changes |
| Treating fail-fast as a thread-safety mechanism | Race conditions and consistency bugs still occur | Synchronize or use an appropriate concurrent collection |
| Treating a snapshot iterator as always having the latest data | Will not see changes made after snapshot creation | Create a new iterator when a fresh view is needed |
| Treating a weakly consistent iterator as an exact point-in-time snapshot | Can misreason about state at a single instant | Read the collection's exact consistency policy |

Two iterators can traverse the same collection with two independent cursors. When one iterator alters the collection's structure, that iterator can continue because it updates its own state; the remaining iterator is not updated alongside it and may fail-fast. When designing multiple traversals, clarify whether the collection may change during traversal, whether an iterator needs to see fresh data or a snapshot, and choose either one iterator responsible for updates or an appropriate data policy.
