# Handling Array Expansion, clear(), and Other Update Paths

A fail-fast iterator typically records a collection's version when created. When the collection changes in a way that can make traversal inconsistent, the iterator compares the current version with its recorded version and may throw `ConcurrentModificationException`.

For array-backed collections, version management must distinguish logical structural changes from internal memory changes. Adding or removing elements, calling `clear()`, updating through a view, or performing bulk operations can all affect an iterator. Expanding capacity also replaces the backing array, yet does not necessarily alter the sequence of elements. This lesson explains how to identify and manage those update paths.

## 1. Fail-Fast Iterators Rely on the Collection Version

A custom collection typically has a structural modification counter, such as `modCount`. When creating an iterator, the iterator saves the current value into `expectedModCount`.

~~~text
Collection:
  elements = [A, B, C]
  size = 3
  modCount = 5

Create iterator:
  expectedModCount = 5
  cursor = 0

An update path modifies the collection:
  modCount = 6

Iterator proceeds:
  expectedModCount (5) != modCount (6)
  -> ConcurrentModificationException
~~~

`modCount` is an implementation detail, not a client-accessible field in the Java Collections Framework. It helps a collection detect certain cases where an iterator is traversing stale state.

You must clearly define which operations increment the counter. If an update path is missed, an iterator may continue traversing a modified structure undetected. If the counter is incremented for every operation even when traversal is unaffected, iterators may be invalidated unnecessarily.

## 2. Distinguishing Logical Size from Array Capacity

An array-backed collection typically manages:

- `elements`: backing array holding data.
- `size`: current number of logical elements.
- `capacity`: number of available slots, equal to `elements.length`.
- `modCount`: version used to track changes affecting traversal.

For example, an array with capacity 8 holding only 3 elements:

~~~text
index:       0    1    2    3    4    5    6    7
elements:   [A]  [B]  [C]  [ ]  [ ]  [ ]  [ ]  [ ]
size = 3
capacity = 8
~~~

An iterator must only traverse elements from index 0 to `size - 1`. Remaining slots are spare capacity. Therefore, changing capacity and changing logical content are two separate things.

### Expanding the Array When Adding Elements

When no space remains, the collection allocates a larger array and copies elements over:

~~~java
private void ensureCapacity(int minCapacity) {
    if (minCapacity <= elements.length) {
        return;
    }

    int newCapacity = Math.max(elements.length * 2, minCapacity);
    elements = Arrays.copyOf(elements, newCapacity);
}
~~~

Allocating a new array changes the `elements` reference and capacity. If the element sequence and order remain unchanged, an iterator that reads the collection's `elements` field on each operation can still continue logically intact. If an iterator holds a fixed reference to the old array, it might keep reading old memory and miss new data.

For a custom collection, choose and document one of two policies:

- **Capacity-only does not invalidate iterators:** the iterator always accesses the current array through the collection; allocating a new array does not alter `size` or element order, so it does not increment `modCount`.
- **Replacing the backing array invalidates iterators:** if an iterator holds a direct reference to the array or wants a conservative policy, replacing the array increments the version and makes old iterators fail fast.

Whichever policy is chosen, adding an element remains a structural modification and must invalidate old iterators. If `ensureCapacity()` is only an internal step of `add()`, avoid incrementing `modCount` twice for a single addition. Let `ensureCapacity()` handle allocation only, while the public content-modifying method handles updating the version.

## 3. clear() Must Update Both Data and Version

`clear()` removes all logical elements. For an array holding objects, the collection should null out old references so the garbage collector can reclaim objects if nothing else references them.

~~~java
public void clear() {
    for (int i = 0; i < size; i++) {
        elements[i] = null;
    }

    size = 0;
    modCount++;
}
~~~

After calling `clear()`:

- `size` is 0.
- Slots that previously held elements are reset to `null`.
- Capacity is typically preserved so the collection can reuse the memory.
- Previously created iterators hold an old version and will fail fast on the next version-checked operation.

Some implementations increment `modCount` on every `clear()` call, even if the collection was already empty; OpenJDK's `ArrayList` does this. A custom collection might only increment the counter when logical state actually changes, but it must keep the policy consistent and tested. Incrementing the version even when empty is a conservative choice: a `clear` call still terminates any prior traversal under the collection's contract.

Example of an iterator invalidated after clear:

~~~java
ArraySequence<String> values = new ArraySequence<>();
values.add("An");
values.add("Bình");

Iterator<String> iterator = values.iterator();

values.clear();

// Iterator created before clear is no longer valid.
iterator.next(); // ConcurrentModificationException
~~~

Do not reset `cursor` to 0 or silently refresh `expectedModCount` on existing iterators. A collection does not manage external iterator instances; each iterator must detect the changed version itself.

## 4. Other Update Paths Must Also Be Accounted For

Not only `add()` and `remove()` can affect an iterator. List every method that can mutate the collection:

| Update path | Typical effect | Suggested version policy |
|---|---|---|
| `add(E)` | Increases size, may expand array | Increment once after adding succeeds |
| `addAll(...)` | Adds multiple elements | Increment once if at least one element is actually added |
| `remove(index)` / `remove(Object)` | Decreases size, shifts elements | Increment once if removal succeeds |
| `clear()` | Removes all contents | Increment version per published `clear` policy |
| `removeAll(...)` / `retainAll(...)` | May remove multiple elements | Increment if contents change |
| `removeIf(predicate)` | Filters and removes elements | Increment if at least one element is removed |
| `set(index, value)` | Replaces value at one position, size unchanged | Usually do not increment if iterator can safely observe the new value |
| `replaceAll(...)` | Replaces multiple values | May increment since contents the iterator observes changed |
| `sort(comparator)` | Changes element order | Increment because ongoing traversal order changed |
| Updates via `subList` or view | Modifies backing collection | Must coordinate version between view and backing collection |

The definition of "structural modification" in a collection's contract focuses on size changes or other changes that make traversal unreliable. Replacing a value via `set()` is generally not considered a structural modification. However, operations like sorting or bulk replacement can alter the contents an iterator will observe; an implementation may track them with the counter to invalidate old iterators.

Do not increment `modCount` in one method while forgetting other update paths. A bulk method or a view may mutate the same backing array without going through the `add()` or `remove()` methods an iterator usually expects.

## 5. Bulk Updates: addAll(), removeIf(), removeAll()

Multi-element update methods should have a clear version-increment rule. Typically, a bulk operation that modifies the collection increments `modCount` once after the modification completes, rather than once per element.

For example, `addAll()`:

~~~java
public boolean addAll(Collection<? extends E> source) {
    Object[] incoming = source.toArray();

    if (incoming.length == 0) {
        return false;
    }

    ensureCapacity(size + incoming.length);
    System.arraycopy(incoming, 0, elements, size, incoming.length);
    size += incoming.length;
    modCount++;

    return true;
}
~~~

This code snapshots the input into an array before modifying the collection. This also avoids certain issues when the source is the target collection itself. A complete implementation needs to define behavior if allocation or copying fails, incrementing the version only after the update succeeds.

With `removeIf()`, you can read and compact the retained elements:

~~~java
import java.util.BitSet;
import java.util.function.Predicate;

public boolean removeIf(Predicate<? super E> predicate) {
    int oldSize = size;
    BitSet removed = new BitSet(oldSize);
    int removeCount = 0;

    for (int read = 0; read < oldSize; read++) {
        if (predicate.test(elementAt(read))) {
            removed.set(read);
            removeCount++;
        }
    }

    if (removeCount == 0) {
        return false;
    }

    int write = 0;
    for (int read = 0; read < oldSize; read++) {
        if (!removed.get(read)) {
            elements[write++] = elements[read];
        }
    }

    for (int i = write; i < oldSize; i++) {
        elements[i] = null;
    }

    size = write;
    modCount++;
    return true;
}
~~~

The method marks positions to remove first, and only then compacts the array. Thus, if the predicate throws an exception during testing, the collection has not been partially overwritten. If no elements are removed, it returns `false` without changing the version. If elements are removed, it compacts the data region, clears leftover references, and increments the version once. The predicate should not structurally modify the collection being filtered.

For `removeAll()` and `retainAll()`, apply the same principle: determine the new contents, updating `size` and `modCount` only if the element set actually changes. Watch out for cases where the input collection is the target collection itself, empty collections, and duplicate elements per `equals()`.

## 6. Value Replacement with set() vs. Structural Modification

A `set(index, value)` operation replaces a value at an existing position without altering element count or positions:

~~~java
public E set(int index, E value) {
    checkElementIndex(index);

    E oldValue = elementAt(index);
    elements[index] = value;
    return oldValue;
}
~~~

With an index-based iterator that always reads fresh data from the collection, `set()` may not corrupt the cursor position. The iterator will see the new value if it has not read that position yet; if it already read it, it will not go back to return the new value again.

This differs from `sort()`: sorting can move many elements across positions, altering traversal order. An iterator mid-traversal could skip or repeat elements unexpectedly if it continued without detecting the change.

Therefore, decide based on the impact on the traversal contract:

- Replacing a single value at a fixed position: may avoid incrementing the structural version.
- Changing the number of elements: increment the version.
- Changing element order: should cause old iterators to fail fast.
- Replacing the entire sequence of values: explicitly define whether old iterators may continue; if not guaranteed, increment the version.

## 7. Views and subList Are Also Update Paths

A view like `subList(from, to)` does not necessarily hold a copy of the data. It may reference the backing collection and forward updates to it.

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi", "Dũng")
);

List<String> middle = names.subList(1, 3);
Iterator<String> iterator = names.iterator();

middle.clear(); // Removes elements from the backing list
iterator.next(); // Old iterator may fail fast
~~~

`middle.clear()` modifies the original list even though the client did not call `names.remove()` directly. Thus, operations through a view must update the same version mechanism used by the backing list's iterators.

Similarly, if a collection provides a filtered view, read-only view, or mutable adapter, define which operations forward to the backing collection. Never allow an update path to silently bypass `modCount`.

With nested views, maintain the version relationship between parent and child views. If an update from the backing collection invalidates a view, the next operation on the view must detect that state per the implementation's contract.

## 8. Fail-Fast Iterator in an Array-Backed Collection

A simple iterator can check the version before reading and removing:

~~~java
private final class ArrayIterator implements Iterator<E> {
    private int cursor;
    private int lastReturned = -1;
    private int expectedModCount = modCount;

    private void checkForComodification() {
        if (expectedModCount != modCount) {
            throw new ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        checkForComodification();
        return cursor < size;
    }

    @Override
    public E next() {
        checkForComodification();

        if (cursor >= size) {
            throw new NoSuchElementException();
        }

        lastReturned = cursor;
        return elementAt(cursor++);
    }

    @Override
    public void remove() {
        checkForComodification();

        if (lastReturned < 0) {
            throw new IllegalStateException();
        }

        ArraySequence.this.removeAt(lastReturned);
        cursor = lastReturned;
        lastReturned = -1;
        expectedModCount = modCount;
    }
}
~~~

When the iterator removes via `remove()` itself, the collection increments `modCount`. The iterator updates its own `expectedModCount` afterward so it can continue. Other iterators on the same collection retain the old version and may fail fast on their next operation.

In this example, `hasNext()` also checks the version. Some JDK iterators check only in `next()` or specific other operations; check timing is an implementation detail. Do not rely on a single operation always throwing immediately when a modification occurs.

## 9. Testing Each Update Path

Tests must cover not only `add()` and `remove()` but also `clear()`, bulk operations, views, and value updates.

| Scenario | What to verify |
|---|---|
| Iterator created then `add()` called | Old iterator detects change per fail-fast policy |
| Iterator created then `clear()` called | Old iterator invalidated per chosen contract |
| `clear()` on empty collection | Version handled consistently with published policy |
| `ensureCapacity()` only expands capacity | Iterator behavior matches capacity-only policy |
| `addAll()` adds multiple elements | Old iterator invalidated; version does not increment wrong number of times |
| `removeIf()` removes no elements | Does not report change if policy is based on actual changes |
| `removeIf()` removes one or more elements | Old iterator invalidated |
| `set()` replaces value | New-value observation behavior matches policy |
| `sort()` changes order | Old iterator does not continue on stale order |
| Update via `subList` | Iterator on backing list detects change |
| Iterator calls `remove()` itself | That same iterator continues traversal |

JUnit 5 examples for several key cases:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class ArraySequenceMutationTest {
    @Test
    void clearInvalidatesAnExistingIterator() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3)
        );
        Iterator<Integer> iterator = values.iterator();

        values.clear();

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void addAllInvalidatesAnExistingIterator() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        values.addAll(Arrays.asList(3, 4));

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void setDoesNotChangeListSizeOrOrder() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        Iterator<String> iterator = values.iterator();

        values.set(1, "B2");

        assertEquals("A", iterator.next());
        assertEquals("B2", iterator.next());
        assertEquals(3, values.size());
    }

    @Test
    void subListClearChangesTheBackingList() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C", "D")
        );
        Iterator<String> iterator = values.iterator();

        values.subList(1, 3).clear();

        assertEquals(Arrays.asList("A", "D"), values);
        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

The fail-fast tests here illustrate the behavior of specific JDK collections like `ArrayList`. For a custom collection, write tests matching your published version policy. For example, if `ensureCapacity()` only swaps the backing array without altering the logical sequence, test that an iterator can continue when it does not hold a reference to the old array.

## 10. Fail-Fast Is Not a Synchronization Mechanism

`modCount` is typically an ordinary internal counter. Checking the version does not automatically establish a happens-before relationship, does not guarantee visibility of changes across threads, and does not protect the array from concurrent access.

Fail-fast is only a best-effort error-detection mechanism. In a multi-threaded environment:

- Use the same lock to protect both traversal and updates if a consistent traversal is needed.
- Use a snapshot if traversal must see data at a fixed point in time.
- Choose a concurrent collection if the application accepts its weakly consistent or snapshot contract.
- Do not catch `ConcurrentModificationException` and continue as if the data were still consistent.

Do not rely on whether an iterator throws an exception to decide which thread has update rights. Access rights and consistency must be designed using proper synchronization or appropriate data structures.

## 11. Version Counter Management Checklist

Before finalizing an array-backed collection, check:

1. `size` and capacity are clearly distinguished.
2. `ensureCapacity()` has an explicit policy regarding active iterators.
3. `add()` and `addAll()` increment the version after successful addition.
4. `remove()`, `removeAll()`, `retainAll()`, and `removeIf()` update the version when contents change.
5. `clear()` nulls old references and invalidates old iterators per contract.
6. `set()`, `replaceAll()`, and `sort()` are classified by their impact on contents and traversal order.
7. Views like `subList` do not bypass the backing collection's version-update mechanism.
8. An iterator modifying the collection itself updates its own `expectedModCount`.
9. Tests cover public update paths and cases that do not actually change data.

Fail-fast is only reliable within the update paths that the collection manages consistently. When expanding arrays, clearing all data, or updating via views and bulk methods, consider the impact on the element sequence the iterator traverses. An explicit version policy helps iterators detect invalid state without arbitrarily invalidating traversals.
