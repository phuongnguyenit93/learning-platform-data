# CopyOnWriteArrayList: Iterators Traverse a Snapshot Taken at Creation Time

*Chapter: Concurrent Iteration and Consistency Policy Selection*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern enables client code to traverse elements sequentially without knowing the internal storage structure. When multiple threads read and update a collection concurrently, iterator design must clearly specify which data state a traversal sees. `CopyOnWriteArrayList<E>` chooses the **snapshot iterator** policy: each iterator traverses the element array as it existed at the moment the iterator was created, regardless of subsequent changes to the list.

This policy fits lists that are read frequently but updated rarely, such as lists of listeners, observers, or configurations requiring stable reads. In exchange, write operations create a copy of the array, incurring time and memory cost. Understanding exactly what the snapshot includes, when it is created, and its lifecycle helps you choose the right collection.

The Java snippets below illustrate each scenario independently; `import` declarations are omitted when they do not affect the content. `List.of(...)` requires Java 9 or later.

## 1. What Is Copy-on-Write?

`CopyOnWriteArrayList` is a thread-safe `List` implementation for concurrent access. The copy-on-write idea is to maintain an array holding element references. When a modifying operation occurs, the implementation creates a new array containing the updated state and publishes that array. Ongoing reads using the old array can continue reading without structural changes occurring underneath them.

Conceptually:

1. The current list references array `A`.
2. A thread creates an iterator; the iterator holds a reference to `A`.
3. Another thread adds, removes, or replaces an element. The list creates a new array `B` and switches current state to `B`.
4. The old iterator continues reading `A`; an iterator created after the update will read `B`.

```mermaid
flowchart TD
    List["CopyOnWriteArrayList"] -->|"at time t0"| A["Array A: [A, B]"]
    Old["Old iterator"] -->|"holds snapshot A"| A
    Write["Writer thread: add(C)"] --> Copy["Create new array B"]
    Copy --> B["Array B: [A, B, C]"]
    List -->|"after update"| B
    New["New iterator"] -->|"holds snapshot B"| B
```

The key point is that the iterator does not repeatedly query the current list for each element. It retains the snapshot chosen when `iterator()` was called.

## 2. The Iterator Captures State Immediately Upon Creation

The following example shows that an iterator still reads the old elements even if the list is modified before the iterator begins calling `next()`:

```java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("An", "Bình"));

Iterator<String> oldSnapshot = names.iterator(); // snapshot: [An, Bình]

names.add("Chi");
names.remove("An");

while (oldSnapshot.hasNext()) {
    System.out.println(oldSnapshot.next());
}
// An
// Bình

System.out.println(names); // [Bình, Chi]
```

The moment the iterator is created is the snapshot boundary. Updates after that point do not alter the set of elements the old iterator will traverse. Creating a new iterator after the updates will see the current state `[Bình, Chi]`.

This also holds when the entire list is cleared after the iterator has been created:

```java
CopyOnWriteArrayList<Integer> values =
    new CopyOnWriteArrayList<>(List.of(10, 20, 30));

Iterator<Integer> cursor = values.iterator();
values.clear();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
// 10, 20, 30

System.out.println(values.size()); // 0
```

The iterator continues reading the old snapshot while the current list is empty. This is intentional behavior, not stale data being restored into the collection.

## 3. Multiple Iterators Can Hold Different Snapshots

Each call to `iterator()` creates a traversal tied to the array state at the time of the call. Therefore, two iterators on the same list can observe two different versions:

```java
CopyOnWriteArrayList<String> states =
    new CopyOnWriteArrayList<>(List.of("draft", "review"));

Iterator<String> first = states.iterator(); // [draft, review]

states.add("approved");
Iterator<String> second = states.iterator(); // [draft, review, approved]

states.remove("draft");

System.out.println(toList(first));  // [draft, review]
System.out.println(toList(second)); // [draft, review, approved]
System.out.println(states);         // [review, approved]
```

In the example, `toList` is just a helper method converting an iterator into a list:

```java
static <E> List<E> toList(Iterator<E> iterator) {
    List<E> result = new ArrayList<>();
    iterator.forEachRemaining(result::add);
    return result;
}
```

`first` holds the initial snapshot; `second` holds the snapshot after adding `approved`. The subsequent removal of `draft` creates a new array state for the list, without modifying the two existing snapshots.

## 4. Snapshot Iterators Do Not Throw ConcurrentModificationException on List Updates

Iterators of ordinary collections such as `ArrayList` are typically fail-fast when they detect structural changes outside the iterator. `CopyOnWriteArrayList` uses the snapshot policy, so its iterators do not need to detect those changes to continue traversing.

```java
CopyOnWriteArrayList<String> tasks =
    new CopyOnWriteArrayList<>(List.of("one", "two", "three"));

for (String task : tasks) {
    if (task.equals("one")) {
        tasks.add("four");
        tasks.remove("two");
    }
    System.out.println(task);
}
// one
// two
// three

System.out.println(tasks); // [one, three, four]
```

The `for-each` loop uses an iterator created at the start of the loop. The iterator still traverses `[one, two, three]`; the element `four` added afterward appears only in new traversals. The element `two` was removed from the current list yet remains in the snapshot being traversed.

Do not interpret this as "no operation on `CopyOnWriteArrayList` can ever throw an exception". Snapshot iterators avoid `ConcurrentModificationException` caused by structural updates to the list; code inside the loop can still throw its own exceptions, and invalid operations can still be rejected.

## 5. CopyOnWriteArrayList Iterators Do Not Support Modification

The `Iterator` and `ListIterator` of `CopyOnWriteArrayList` are read-only iterators with respect to list structure. Mutating methods such as `remove()`, `set()`, and `add()` throw `UnsupportedOperationException`.

```java
CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>(List.of("Lan", "Minh"));

Iterator<String> cursor = names.iterator();
System.out.println(cursor.next()); // Lan

cursor.remove(); // UnsupportedOperationException
```

If you need to modify the list, call methods on the collection itself:

```java
names.add("Hoa");
names.remove("Minh");
names.set(0, "Lan Anh");
```

These calls create a new array state for the list. Previously created iterators still hold the old snapshot. New iterators will read the post-update state.

Do not try to use `Iterator.remove()` to eliminate elements during a snapshot pass. If the domain requirement is "traverse a snapshot and then remove matching elements from the current list", record the elements to remove during traversal and then invoke a removal operation on the collection or use an appropriate method. You must also define how to handle the case where the list changed further in the meantime.

## 6. A Snapshot Is a Shallow Structural Copy

A `CopyOnWriteArrayList` snapshot holds the array of element references at iterator creation time. It does not automatically deep-copy each object inside the list.

```java
final class Setting {
    private volatile String value;

    Setting(String value) {
        this.value = value;
    }

    String getValue() {
        return value;
    }

    void setValue(String value) {
        this.value = value;
    }
}

CopyOnWriteArrayList<Setting> settings = new CopyOnWriteArrayList<>();
Setting mode = new Setting("safe");
settings.add(mode);

Iterator<Setting> cursor = settings.iterator(); // holds reference to mode
mode.setValue("fast");

System.out.println(cursor.next().getValue()); // fast
```

The iterator still returns the same `Setting` object. Changes to the `value` field of that shared object can be observed through that reference. The `volatile` field in the example illustrates publishing and reading the object's new value; it is not an automatic feature of `CopyOnWriteArrayList`.

If the object at that position is replaced with a new object after the iterator is created, the old iterator still holds a reference to the old object:

```java
Setting replacement = new Setting("strict");
settings.set(0, replacement);

// The old cursor still returns mode; a new iterator returns replacement.
```

Therefore, distinguish:

- **Structural snapshot:** the iterator holds the set of element references as of creation time.
- **Object state:** referenced mutable objects can still change according to their own synchronization mechanisms.
- **Replacing references in the list:** old iterators keep holding the old reference, while new iterators see the new reference.

If the application requires a snapshot immutable in both structure and values, store immutable elements or create separate value copies before traversing. `CopyOnWriteArrayList` itself only protects the reference array structure.

## 7. Thread Safety and Element Publication Guarantees

`CopyOnWriteArrayList` supports multiple threads accessing the list without requiring clients to lock each individual read or write operation. Write operations are coordinated to create and publish a new array; read passes acquire the published array state.

The API also specifies an important memory consistency effect: actions in a thread prior to placing an object into a `CopyOnWriteArrayList` *happen-before* actions subsequent to the access or removal of that element from the list in another thread.

For example, one thread can initialize an object's fields before adding it to the list; another thread reading the element from the list has publication guarantees for the operations occurring prior to the addition. However, if the object continues to be modified after being added, subsequent updates require their own synchronization mechanism such as `volatile`, `Atomic*`, locks, or immutable types.

A thread-safe collection does not automatically make element objects thread-safe. Nor does it turn a sequence of multiple business operations into an atomic transaction. If you need check-then-update based on current state, use an appropriate atomic operation or business-level locking.

## 8. Read and Write Costs

The benefits of snapshots come with copy-on-write overhead. When a list has `n` elements, a modifying operation typically must allocate a new array and copy roughly `n` references.

| Operation | Typical Cost Characteristic |
|---|---|
| Creating an iterator | O(1) to obtain and hold the snapshot reference |
| Traversing `n` elements | O(n) |
| Indexed read | O(1) |
| Adding an element | O(n) due to creating a new array |
| Removing or replacing an element | O(n) due to creating a new array |
| Many individual write operations | Can create many array copies |

These are the typical performance characteristics of a copy-on-write structure; actual cost also depends on list size, memory allocator, and API usage. If adding multiple elements at once, `addAll` is typically more efficient than repeated `add` calls because it can perform the update in batch.

Beyond write copying overhead, old snapshots can keep old arrays alive in memory. If an iterator lives for a long time while the list continuously changes, old arrays referenced by that iterator cannot yet be reclaimed. Avoid keeping snapshot iterators alive longer than necessary.

## 9. When Should You Use CopyOnWriteArrayList?

This collection is suitable when:

- Reads and traversals greatly outnumber updates.
- The list is usually small or moderate in size, and array copying cost on writes is acceptable.
- Readers need stable traversal while other threads add or remove elements.
- Having new elements appear only in the next traversal matches domain semantics.
- You want to avoid client-side locking during traversal and avoid fail-fast iterators when the list is updated.

A classic example is the listener list of an event dispatcher:

```java
final class EventBus {
    private final CopyOnWriteArrayList<Consumer<String>> listeners =
        new CopyOnWriteArrayList<>();

    public void subscribe(Consumer<String> listener) {
        listeners.addIfAbsent(listener);
    }

    public void unsubscribe(Consumer<String> listener) {
        listeners.remove(listener);
    }

    public void publish(String event) {
        for (Consumer<String> listener : listeners) {
            listener.accept(event);
        }
    }
}
```

When `publish` begins, the loop creates a snapshot iterator. Listeners subscribed after that point will receive events on the next publish. A listener unsubscribed after the snapshot point may still be invoked during the current publish pass. This contract is usually much more predictable than modifying the listener list mid-notification.

## 10. When Should You Not Use It?

Avoid `CopyOnWriteArrayList` when:

- The list is large and updated frequently.
- There are many individual additions/removals at high frequency.
- The application needs iterators to see new updates immediately within the current traversal.
- Elements must be removed or replaced through the iterator.
- Memory is constrained and many snapshot iterators may remain alive for a long time.
- An atomic transaction across multiple elements is needed, or mutable state inside individual elements needs synchronization.

In those cases, consider `Collections.synchronizedList`, another concurrent structure like `ConcurrentLinkedQueue`, or application-level immutable/snapshot data designs. Each choice has its own ordering, consistency, and cost contract; no single collection fits every scenario.

## 11. Comparing Iterator Policies

| Iterator Kind | When Collection Changes Outside Iterator | Sees Updates After Creation? | Characteristics |
|---|---|---|---|
| Fail-fast, e.g., `ArrayList` | May throw `ConcurrentModificationException` when structural modification is detected | No snapshot; continuation may be rejected | Best-effort bug detection support |
| Weakly consistent, e.g., `ConcurrentHashMap` iterator | Continues traversing per concurrent collection contract | May see some updates | Does not represent an atomic snapshot |
| Snapshot, e.g., `CopyOnWriteArrayList` | Continues traversing captured array | No | Stable traversal; writes incur copying cost |

Choose a policy based on domain questions: what point in time does the traversal need to see, are updates frequent, and can readers accept ignoring new changes until the next pass?

## 12. Testing Snapshot Behavior

The most important test is creating an iterator, modifying the list, and then verifying that the old iterator still returns the initial state while a new iterator sees the new state.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

class CopyOnWriteArrayListSnapshotTest {
    @Test
    void iteratorKeepsSnapshotCapturedAtCreation() {
        CopyOnWriteArrayList<String> source =
            new CopyOnWriteArrayList<>(List.of("A", "B"));

        Iterator<String> oldIterator = source.iterator();
        source.add("C");
        source.remove("A");

        List<String> oldValues = new ArrayList<>();
        oldIterator.forEachRemaining(oldValues::add);

        assertEquals(List.of("A", "B"), oldValues);
        assertEquals(List.of("B", "C"), source);
    }

    @Test
    void iteratorCreatedAfterUpdateSeesNewState() {
        CopyOnWriteArrayList<Integer> source =
            new CopyOnWriteArrayList<>(List.of(1, 2));

        Iterator<Integer> before = source.iterator();
        source.add(3);
        Iterator<Integer> after = source.iterator();

        List<Integer> beforeValues = new ArrayList<>();
        List<Integer> afterValues = new ArrayList<>();
        before.forEachRemaining(beforeValues::add);
        after.forEachRemaining(afterValues::add);

        assertEquals(List.of(1, 2), beforeValues);
        assertEquals(List.of(1, 2, 3), afterValues);
    }

    @Test
    void snapshotIteratorDoesNotSupportRemove() {
        CopyOnWriteArrayList<String> source =
            new CopyOnWriteArrayList<>(List.of("A"));
        Iterator<String> cursor = source.iterator();

        assertEquals("A", cursor.next());
        assertThrows(UnsupportedOperationException.class, cursor::remove);
        assertEquals(List.of("A"), source);
    }
}
```

These tests do not need to spawn real threads to verify the snapshot rule. They directly test the iterator creation timestamp and the effect of subsequent updates. Multithreaded concurrency tests should be added separately if the application has requirements on ordering, latency, or business-operation atomicity.

## 13. Edge Cases to Verify

| Case | Behavior to Verify |
|---|---|
| Empty list when creating iterator | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Adding an element after creating iterator | Old iterator does not see the new element; new iterator does |
| Removing an element after creating iterator | Old iterator can still return the element in the snapshot; current list no longer has it |
| Calling `set()` after creating iterator | Old iterator retains the old element reference at that index; new iterator sees the replacement reference |
| Clearing the entire list | Old iterator still traverses the snapshot; new iterator sees an empty list |
| Creating two iterators at two points in time | Each iterator holds the snapshot corresponding to its creation time |
| Calling `remove()`, `set()`, or `add()` through iterator | Throws `UnsupportedOperationException` |
| Element is a mutable object | Snapshot does not deep-copy object state |
| Long-lived iterator | Old snapshot array may remain retained in memory |
| Multiple threads updating the list | Collection operations are thread-safe; business logic and element state still require separate consideration |

## Conclusion

A `CopyOnWriteArrayList` iterator retains a snapshot of the array as of the exact moment `iterator()` is called. Subsequent additions, removals, or replacements create a new state for the list without altering traversals already started; existing iterators do not support `remove`, `set`, or `add`. This mechanism suits collections that are read-heavy, write-rare, and need stable traversals, though each write must copy the array and the snapshot is shallow with respect to element objects. Choose `CopyOnWriteArrayList` when write overhead and update visibility delay are acceptable in exchange for simple, concurrency-safe snapshot traversal.
