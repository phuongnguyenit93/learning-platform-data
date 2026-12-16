# Defining Behavior When a Collection Changes During Traversal

When designing a custom collection that supports Iterator, you must define what happens if data changes while an iterator is active. An added, removed, or replaced element can shift the cursor position, causing the iterator to skip elements, return an element twice, or read an inconsistent state.

The Java Collections Framework uses several different policies. Some iterators are **fail-fast** and may throw `ConcurrentModificationException` upon detecting structural changes outside the iterator. Some iterators traverse a **snapshot** captured at creation time. Concurrent collections such as `ConcurrentHashMap` provide **weakly consistent** iterators, allowing traversal while updates occur under a dedicated contract. No single policy fits every collection; a custom class must choose and publish the policy suited to its intended use.

## 1. Why Do Collection Changes Affect an Iterator?

An iterator typically maintains state to know which element to return next. For an array-backed list, that state may be a `cursor` index. For a linked list, it may be a reference to the next node. For a tree, it may be a stack of pending nodes.

Suppose a list initially contains three elements:

```text
Index:     0       1       2
Element:  "An"   "Binh"  "Chi"
                         ^
                      cursor = 2
```

If a client removes the element at index `0` without the iterator knowing, the element at index `2` shifts to index `1`. The iterator still holds `cursor = 2`, so it can skip the last element. If an element is inserted before the cursor position, the iterator can re-read an element already visited. For more complex structures, changes can also break links to the next node or make traversal order undefined.

Therefore, the iterator contract must state clearly:

- Does the iterator see elements added after it was created?
- Will an element removed before the iterator reaches it be skipped, cause an error, or still appear from a snapshot?
- If an element's value is replaced without changing collection size, does the iterator see the new value?
- Are modifications through the iterator itself supported?
- If multiple threads read and write concurrently, are locks, snapshots, or a weak-consistency policy required?

## 2. Structural Modifications vs. Content Modifications

When designing a list-based collection, distinguish two kinds of changes.

A **structural modification** changes the number of elements or alters the organization of the structure in a way that affects traversal. Common examples are adding or removing elements. Some collections also treat other operations as structural modifications depending on implementation.

A **non-structural content modification** only replaces a value at an existing position, such as `List.set(index, value)`. An index-based iterator can still proceed to the next position. It may observe the new value if that element has not yet been read, depending on the collection's contract.

In Java, `ArrayList` uses a fail-fast mechanism based on a structural modification counter. Replacing a value at an index with `set()` is not considered a structural modification, whereas `add()` and `remove()` change the size and increment this counter. This is a useful model when designing contracts for custom collections.

## 3. The Fail-Fast Policy

Under a fail-fast policy, the iterator records the collection's structural version at creation time. Before traversal operations, the iterator compares the recorded version with the current version. If they differ, the iterator throws `ConcurrentModificationException`.

```text
Collection                         Iterator
----------                         --------
modCount = 4  ------------------->  expectedModCount = 4

collection.add(element)
modCount = 5

iterator.next()
5 != 4  ------------------------->  ConcurrentModificationException
```

The benefit of fail-fast is catching a usage pattern likely to produce wrong results early. Instead of silently skipping or duplicating elements, the program reports that the collection was modified outside the mechanism permitted by the iterator.

However, `ConcurrentModificationException` is not a synchronization mechanism. Fail-fast is only best-effort bug detection, not a guarantee that every concurrent modification will be caught. A program must never rely on the exception being thrown for correctness or thread safety.

### Implementing a Fail-Fast Collection Yourself

The `Playlist<E>` example below stores elements in an `ArrayList`. The class increments `modCount` when adding or removing elements. The iterator records `expectedModCount` and checks the version before traversing.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Playlist<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();
    private int modCount;

    public int size() {
        return items.size();
    }

    public void add(E element) {
        items.add(element);
        modCount++;
    }

    public E set(int index, E element) {
        // Replace value in place; does not alter structure.
        return items.set(index, element);
    }

    public E removeAt(int index) {
        E removed = items.remove(index);
        modCount++;
        return removed;
    }

    @Override
    public Iterator<E> iterator() {
        return new PlaylistIterator();
    }

    private final class PlaylistIterator implements Iterator<E> {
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
            return cursor < items.size();
        }

        @Override
        public E next() {
            checkForComodification();
            if (cursor >= items.size()) {
                throw new NoSuchElementException();
            }
            lastReturned = cursor;
            return items.get(cursor++);
        }

        @Override
        public void remove() {
            checkForComodification();
            if (lastReturned < 0) {
                throw new IllegalStateException();
            }

            Playlist.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
```

The iterator can delete the element just returned via `remove()`. After deletion, it moves `cursor` back to the deleted position because the next element shifted into that slot. At the same time, it updates `expectedModCount` to continue normal traversal. If a client calls `Playlist.removeAt()` directly while the iterator is active, the version changes without updating the iterator; the next traversal operation detects the mismatch.

### Misuse: Mutating the Collection Directly Inside a Loop

```java
Playlist<String> playlist = new Playlist<>();
playlist.add("An");
playlist.add("Binh");
playlist.add("Chi");

for (String name : playlist) {
    if (name.equals("Binh")) {
        playlist.removeAt(1); // Modification outside the iterator
    }
}
```

The `for-each` loop uses an iterator under the hood. When `removeAt()` increments `modCount`, the active iterator still holds the old `expectedModCount`. On the next check, the iterator throws `ConcurrentModificationException`.

### Correct Approach: Removing Through the Iterator

```java
Iterator<String> iterator = playlist.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Binh")) {
        iterator.remove();
    }
}
```

The `remove()` call goes through the iterator so the iterator can update its cursor and expected version. This approach is valid only if the iterator advertises removal support. If the collection is read-only, `remove()` must reject the operation per contract, typically with `UnsupportedOperationException`.

## 4. The Snapshot Policy

A snapshot iterator traverses a copy of the data created when traversal starts. Subsequent changes to the original collection do not alter the elements observed by the snapshot iterator.

```java
public Iterator<E> snapshotIterator() {
    List<E> snapshot = new ArrayList<>(items);
    return java.util.Collections.unmodifiableList(snapshot).iterator();
}
```

When `snapshotIterator()` is called, the collection copies element references into a new list. The iterator reads that copy, so `add()` or `removeAt()` on the original collection does not affect an already-started traversal. The unmodifiable view's iterator also rejects `remove()`.

Snapshots are useful when:

- Clients need stable traversal while the underlying collection continues receiving updates.
- Traversals are long-running or invoke callbacks that might trigger data changes.
- The iterator must avoid observing a half-old, half-new state.

The cost is creating the copy, typically requiring `O(n)` time and memory for `n` elements. This is usually a shallow copy: the list structure is copied, while the objects inside remain the same references. If an object's properties are mutated after the snapshot is created, the iterator may see that object's updated state. A deep snapshot requires copying the objects themselves under a separate policy.

Snapshot creation must also read the source safely. If the source collection can be modified concurrently, create the copy under the same lock used by writers, or take the snapshot from a source with an appropriate concurrency contract. Copying a plain `ArrayList` while another thread is mutating it does not automatically produce a consistent snapshot.

`CopyOnWriteArrayList` in Java applies the copy-on-write idea. Its iterator traverses a snapshot as of iterator creation time and does not support modifying the collection via `Iterator.remove()`. This approach suits read-heavy workloads with infrequent writes, since each write may need to copy the backing array.

## 5. The Weakly Consistent Policy

Some concurrent collections provide weakly consistent iterators. The iterator does not necessarily represent a fixed snapshot, yet it permits the collection to keep changing during traversal without traditional fail-fast checks.

For example, `ConcurrentHashMap`'s iterator:

- Does not throw `ConcurrentModificationException` merely because the map is modified concurrently.
- May reflect some updates that occurred after the iterator was created.
- Does not guarantee seeing all updates arising during traversal.
- Does not necessarily represent the map's state at any single point in time.

```java
ConcurrentHashMap<String, Integer> scores = new ConcurrentHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);

Iterator<String> iterator = scores.keySet().iterator();
scores.put("Chi", 10);

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

This example should not assume `"Chi"` is guaranteed to appear in an already-started traversal. Which updates the iterator observes depends on the collection's weakly consistent contract. If the domain requires exact point-in-time results, use a snapshot or an appropriate synchronization mechanism.

## 6. Traversing Synchronized Collections

A synchronized wrapper such as `Collections.synchronizedList` synchronizes individual operations. However, its iterator still must be guarded for the entire duration of traversal. Synchronizing only each individual `next()` or `hasNext()` call does not guarantee that the whole traversal observes a consistent state.

```java
List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Binh");

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

All reading and writing code must acquire the same `names` lock while consistency is required. If one thread updates without acquiring that lock, synchronizing the loop cannot protect the collection from unexpected changes. Holding a lock throughout traversal can stall writer threads; consider snapshots if you want to avoid holding the lock while processing elements.

Do not confuse synchronized with snapshot. Synchronized protects operations via a shared lock when all parties obey that lock. A snapshot creates a separate data structure so traversal does not depend on source structural changes after capture time.

## 7. Which Policy Should You Choose for a Custom Collection?

| Policy | Behavior when collection changes | Pros | Cost or limitations | Suitable when |
| --- | --- | --- | --- | --- |
| Fail-fast | Detects some external structural changes and throws `ConcurrentModificationException` | Easy to catch misuse bugs; avoids copying the whole dataset | Best-effort, no thread-safety guarantee | General-purpose collections used primarily in one thread |
| Snapshot | Iterator continues reading captured data | Stable traversal independent of source structural changes | Memory and copying overhead | Read-heavy, write-light workloads or when stable results are needed |
| Weakly consistent | Allows traversal during updates; may see partial changes | Useful for concurrent collections without locking the whole traversal | No point-in-time consistent snapshot | Observing evolving data per contract is acceptable |
| Whole-traversal synchronization | Holds lock during traversal and updates | Can guarantee consistent state if all parties share the same lock | Blocks writers and risks lower throughput | Traversal needs consistent state and holding the lock is acceptable |

Choose based on domain semantics. For example, a playlist on a screen might accept a snapshot so the UI renders stably. A structure managing concurrent sessions might need a concurrent collection. An internal collection in a single-threaded algorithm usually only needs fail-fast to catch programming mistakes.

## 8. Testing Behavior When Modifying During Traversal

Tests must verify the chosen contract, not just elements under normal conditions. For `Playlist<E>` above, JUnit 5 can test structural modification, removal via iterator, and non-structural content modification:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class PlaylistIteratorTest {
    @Test
    void externalStructuralChangeIsDetected() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("An");
        playlist.add("Binh");
        Iterator<String> iterator = playlist.iterator();

        playlist.add("Chi");

        assertThrows(ConcurrentModificationException.class,
            iterator::hasNext);
    }

    @Test
    void iteratorCanRemoveItsLastReturnedElement() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("An");
        playlist.add("Binh");
        Iterator<String> iterator = playlist.iterator();

        assertEquals("An", iterator.next());
        iterator.remove();

        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void replacingAnElementDoesNotChangeStructuralVersion() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("An");
        playlist.add("Binh");
        Iterator<String> iterator = playlist.iterator();

        assertEquals("An", iterator.next());
        playlist.set(1, "Chi");

        assertEquals("Chi", iterator.next());
    }
}
```

For a snapshot iterator, create the iterator, mutate the original collection, and verify the traversal still returns the exact elements present at capture time. For a weakly consistent iterator, tests must not assert an order or element set beyond what the collection's documentation guarantees. For synchronized collections, verify that all update paths use the same lock and do not hold it longer than necessary.

Edge cases to include in the test suite:

- Empty collection and single-element collection.
- Adding elements before and after creating the iterator.
- Removing elements before and after creating the iterator.
- Replacing a value in place without changing size.
- Deleting elements via `Iterator.remove()` when supported.
- Calling `remove()` before `next()` or twice in a row.
- Creating two iterators and mutating the collection through one of them.
- Traversing a snapshot while the source collection changes.
- Traversing a concurrent collection according to its synchronization or weak-consistency policy.

## 9. Contract Points to Publish for Users

A custom collection should clearly document the following points in its API docs:

1. **Modification policy:** fail-fast, snapshot, weakly consistent, or external synchronization required.
2. **Observation timing:** whether the iterator reflects data at creation time, at `next()` call time, or under another consistency policy.
3. **Permitted operations:** whether `remove()` is supported; if so, under what states it may be called.
4. **Change classification:** which operations count as structural modifications; whether in-place value replacement invalidates the iterator.
5. **Thread safety:** whether the collection supports concurrent multi-threaded reads/writes or callers must synchronize.
6. **Traversal order:** whether order is stable and guaranteed.
7. **Resources:** whether the iterator holds external resources such as files or database cursors that must be closed.

Never vaguely state that an iterator is "safe when the collection changes." Describe precisely which changes are permitted, what the iterator can observe, and how callers must synchronize. The clearer the contract, the less clients have to guess about implementation behavior.

## Conclusion

When a collection changes during traversal, the iterator needs an explicit policy to protect cursor and result correctness. Fail-fast helps detect certain external structural changes; snapshot preserves the element set as of creation time; weakly consistent permits traversal during updates under bounded guarantees; whole-traversal synchronization uses a shared lock to keep state consistent. When designing a custom collection, distinguish structural modifications from content modifications, support in-iterator updates under proper state rules, and test the published policy.
