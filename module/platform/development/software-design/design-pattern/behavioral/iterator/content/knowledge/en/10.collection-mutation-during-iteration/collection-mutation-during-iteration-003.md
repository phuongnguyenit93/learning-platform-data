# Risks of Calling collection.remove() While an Iterator Is Active

When traversing a collection with an iterator, calling `collection.remove(...)` directly can alter the underlying data structure while the iterator still holds the state of the old traversal. With fail-fast iterators such as those of `ArrayList`, `HashSet`, or many other standard collections, the next operation may throw `ConcurrentModificationException`.

This risk also appears in a for-each loop because Java uses an iterator under the hood in that loop. When you need to remove elements during traversal, let the iterator perform the removal via `Iterator.remove()`, or use a collection-level operation such as `removeIf()` when appropriate. When multiple threads are involved or a stable snapshot is needed, an explicit synchronization or snapshot policy must be chosen.

## 1. Why does collection.remove() pose a risk?

An iterator typically maintains state such as the next element's position, the next node, or the collection's structural version at the time traversal began. When the client calls `next()`, the iterator advances its state to prepare for the next read.

If elements are added to or removed from the collection directly while the iterator is active, the data structure can change while the iterator's state has not been updated. The iterator may continue from an invalid position, skip elements, or detect the modification and report an error.

Example with `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class DirectRemovalExample {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Bình", "Chi", "Dũng")
        );

        for (String name : names) {
            if (name.startsWith("B")) {
                names.remove(name);
            }
        }
    }
}
~~~

The for-each loop uses a hidden iterator. When the loop body calls `names.remove(name)`, the list undergoes a structural modification, but the hidden iterator is not notified to adjust its state. With `ArrayList`, the next `next()` call typically detects the modification-counter mismatch and throws `ConcurrentModificationException`.

The exception may only appear on the next iterator operation. If the modification happens at the end of the traversal and there are no further operations, the error might not be detected during that run. Therefore, do not conclude that a collection mutation approach is valid merely because a snippet "worked" once.

## 2. The for-each loop also uses an iterator

For an `Iterable<E>` object, the for-each loop:

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

is transformed by the compiler into an iterator-based traversal that is essentially equivalent to:

~~~java
for (Iterator<String> iterator = names.iterator();
     iterator.hasNext();) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Thus, calling `names.remove(name)` inside a for-each loop carries the same risk as calling the collection directly inside an explicit iterator loop.

Distinguish between these two operations:

- `iterator.remove()` asks the iterator itself to remove the element just returned and update its traversal state.
- `names.remove(name)` asks the collection to search for and remove the element on its own without updating the state of any active iterator.

When the iterator supports removal, the first operation is the appropriate way to remove the current element during traversal.

## 3. Fail-fast and ConcurrentModificationException

Many collections in the Java Collections Framework use a fail-fast mechanism. A collection may store a structural modification counter, commonly called `modCount`. The iterator records that value when created. Before certain operations, the iterator compares the current version with the expected value.

~~~text
Create iterator
    |
    v
expectedModCount = modCount
    |
    v
next() reads element
    |
    v
Collection modified directly
    |
    v
modCount changes
    |
    v
Iterator continues operation
    |
    v
Version mismatch
    |
    v
ConcurrentModificationException
~~~

For example, an iterator is created when `modCount = 4`. The client calls `list.remove(1)`, causing the collection to increment the counter to `5`. The iterator still holds `expectedModCount = 4`. On the next check, it detects that the two values differ.

`ConcurrentModificationException` does not necessarily mean multiple threads are involved. The exception can occur when a single thread modifies a collection while itself iterating over it. Here, "concurrent" refers to modification operations overlapping with traversal under the fail-fast contract.

Also keep in mind:

- Fail-fast is only a best-effort error-detection mechanism.
- Not all collections are fail-fast.
- The exception may occur on a subsequent iterator operation after the collection was modified, not necessarily on the `remove()` line itself.
- Do not use `ConcurrentModificationException` to coordinate control flow or guarantee correctness in a multithreaded program.

Hence, the purpose of fail-fast is to help detect certain misuses of iterators early, not to provide synchronization.

## 4. The right approach: using Iterator.remove()

`Iterator.remove()` removes the element most recently returned by a successful call to `next()`. After removal, the iterator updates its own state so traversal can continue.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

public class IteratorRemovalExample {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            Arrays.asList("An", "Bình", "Chi", "Dũng")
        );

        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            String name = iterator.next();

            if (name.startsWith("B")) {
                iterator.remove();
            }
        }

        System.out.println(names);
        // [An, Chi, Dũng]
    }
}
~~~

Here, the iterator is responsible for removing the current element and adjusting the cursor. The client does not have to recalculate positions after the element is removed.

The `remove()` contract has the following conditions:

1. There must be a prior successful call to `next()`.
2. Each successful `next()` allows only one `remove()`.
3. Calling `remove()` before `next()` or calling it twice in a row without a new `next()` throws `IllegalStateException`.
4. If the iterator does not support removal, the method throws `UnsupportedOperationException`.

Example of invalid state:

~~~java
Iterator<String> iterator = names.iterator();

iterator.remove(); // IllegalStateException: next() has not been called yet
~~~

Example of removing twice in a row:

~~~java
Iterator<String> iterator = names.iterator();

String first = iterator.next();
iterator.remove();

iterator.remove(); // IllegalStateException: no new next() call
~~~

If a collection is unmodifiable, its iterator may not support `remove()`. In that case, choose a read-only API or create a modifiable collection according to the application's needs; do not assume every iterator supports deletion.

## 5. Using removeIf() when the removal condition is a predicate

If the goal is simply to remove all elements satisfying a condition, `Collection.removeIf()` often expresses the intent more clearly than a manual loop. This method has been available since Java 8:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class RemoveIfExample {
    public static void main(String[] args) {
        List<Integer> numbers = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );

        numbers.removeIf(number -> number % 2 == 0);

        System.out.println(numbers); // [1, 3, 5]
    }
}
~~~

`removeIf()` accepts a `Predicate` and removes elements for which the predicate returns `true`. The collection is responsible for implementing the traversal and updating its structure appropriately.

This option is useful when:

- The removal condition is independent of traversal position.
- No additional multi-step processing is needed for each element.
- The collection API supports modification via `removeIf()`.

An unmodifiable collection may throw `UnsupportedOperationException`. If the predicate itself modifies the same collection while `removeIf()` is executing, it can still produce invalid behavior or errors; the predicate should only inspect the element and return a result.

## 6. Other approaches when working with a List

With a list, you can choose a traversal approach that fits the required operation.

### Using ListIterator

`ListIterator<E>` supports bidirectional traversal and can remove the just-received element:

~~~java
List<String> tasks = new ArrayList<>(
    Arrays.asList("Mới", "Đã xong", "Đang làm", "Đã xong")
);

ListIterator<String> iterator = tasks.listIterator();

while (iterator.hasNext()) {
    String task = iterator.next();

    if (task.equals("Đã xong")) {
        iterator.remove();
    }
}
~~~

Use `ListIterator` when the algorithm needs `next()`, `previous()`, `add()`, `set()`, or `remove()` relative to the cursor position. Modification operations must adhere to `ListIterator`'s state contract.

### Iterating by index from end to beginning

If you need to remove using the List's own method, you can iterate in descending index order. Removing elements at the end does not alter the indices of unprocessed elements ahead of them:

~~~java
List<Integer> values = new ArrayList<>(
    Arrays.asList(10, 11, 12, 13, 14, 15)
);

for (int index = values.size() - 1; index >= 0; index--) {
    if (values.get(index) % 2 == 0) {
        values.remove(index);
    }
}

System.out.println(values); // [11, 13, 15]
~~~

This approach applies only to lists with indexed access. With `LinkedList`, repeatedly calling `get(index)` and `remove(index)` can take significant time because nodes must be traversed. In such cases, an iterator is usually more suitable.

### Creating a copy and removing from the original

If you need to inspect a list of selected elements before removing them from the original collection, you can create a separate list:

~~~java
List<String> original = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

List<String> toRemove = new ArrayList<>();

for (String name : original) {
    if (name.startsWith("B")) {
        toRemove.add(name);
    }
}

original.removeAll(toRemove);
~~~

This approach separates the identification phase from the collection-update phase. In return, it requires extra memory for the temporary list. If elements can repeat or be equal according to `equals()`, determine whether value-based removal is appropriate or whether elements must be identified another way.

## 7. Unmodifiable collections and read-only iterators

An iterator may traverse data without necessarily supporting removal. For example:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> fixedView = Collections.unmodifiableList(
    Arrays.asList("An", "Bình", "Chi")
);

Iterator<String> iterator = fixedView.iterator();

System.out.println(iterator.next()); // An
iterator.remove(); // UnsupportedOperationException
~~~

`Collections.unmodifiableList()` creates a view that blocks modification operations through the view. Calling `remove()` on the view's iterator is also rejected. This differs from `IllegalStateException`: the former indicates that the iterator does not support the operation, whereas the latter indicates calling it at an invalid time.

If an API requires read-only access, document clearly that the iterator is read-only. If removal is needed, provide a modifiable collection or a dedicated business method to perform the update.

## 8. Multiple threads, snapshots, and concurrent collections

Fail-fast does not replace synchronization. When multiple threads access a collection, clearly define what data each traversal is allowed to see and how reads and writes are coordinated.

Some options:

| Strategy | Behavior when collection changes | Notes |
|---|---|---|
| Synchronize on the same lock | Traversal and modification are serialized if all parties use the lock | The lock must be held throughout the entire traversal and related operations. |
| Snapshot | The iterator reads a copy taken at a point in time | Costs extra memory and copy time. |
| Concurrent collection | Iterator behavior follows the collection's own contract | May be weakly consistent or snapshot-based; do not assume fail-fast. |
| Copy-on-write | The iterator reads a snapshot array captured at creation time | Suitable for read-heavy, write-rare workloads; the iterator usually does not support remove. |

For example, with `Collections.synchronizedList()`, you must synchronize on the wrapper itself throughout the traversal:

~~~java
List<String> names = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Bình", "Chi"))
);

synchronized (names) {
    Iterator<String> iterator = names.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

Any other code that modifies the list must also use the same `names` lock. If a thread modifies it without synchronizing on the same object, traversal can still encounter issues.

With `CopyOnWriteArrayList`, the iterator traverses a snapshot of the array as it existed when the iterator was created. Subsequent changes do not appear in the ongoing traversal; the iterator does not support `remove()`. This is useful when reads are very frequent and updates are rare, though the cost of copying the array on writes can be high.

Do not choose a concurrent collection merely to avoid `ConcurrentModificationException`. Read the specific collection type's iterator contract: weakly consistent, snapshot, or another policy.

## 9. Value changes vs. structural modifications

Not every update is a structural modification. Adding or removing elements usually changes the collection's structure. Replacing a value at a position without changing the element count or links may not be considered a structural modification.

Example with a List:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Bình")) {
        iterator.set("Bảo");
    }
}
~~~

`ListIterator.set()` replaces the just-returned element according to the iterator's contract. Use it when you want to update the current element during traversal.

Avoid directly mutating fields involved in `equals()`, `hashCode()`, or comparison ordering of elements currently in a Set or Map. Changing those fields can leave the element in the wrong bucket or sort position, making lookups and removals unreliable.

## 10. Testing the risks of mutating a collection during traversal

Tests should verify proper removal approaches and related contracts. Do not rely on a fail-fast iterator always throwing an exception at a specific point, as this mechanism is only best-effort. Instead, test supported behaviors such as removal via iterator or `removeIf()`.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

import org.junit.jupiter.api.Test;

class CollectionMutationTest {
    @Test
    void iteratorRemoveDeletesCurrentElementAndContinues() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4)
        );
        Iterator<Integer> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList(1, 3), values);
    }

    @Test
    void removeIfDeletesEveryMatchingElement() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );

        values.removeIf(value -> value > 3);

        assertEquals(Arrays.asList(1, 2, 3), values);
    }

    @Test
    void listIteratorCanRemoveAfterPrevious() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "B", "C")
        );
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }

    @Test
    void iteratorRemoveRequiresSuccessfulNext() {
        List<Integer> values = new ArrayList<>(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void unmodifiableCollectionRejectsIteratorRemove() {
        List<Integer> values = java.util.Collections.unmodifiableList(
            Arrays.asList(1, 2)
        );
        Iterator<Integer> iterator = values.iterator();

        iterator.next();

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

These tests verify that:

- Removing the current element via the iterator does not skip the next element.
- `removeIf()` properly removes all elements matching the predicate.
- `ListIterator.remove()` works after backward traversal.
- Calling `remove()` before `next()` throws `IllegalStateException`.
- An unmodifiable collection's iterator rejects removal with `UnsupportedOperationException`.

If testing the fail-fast behavior of a specific implementation, test against that implementation's contract and avoid using exceptions as control flow. For application code, prefer testing data outcomes and supported mutation mechanisms.

## 11. Quick selection rules

Before modifying a collection during traversal, ask yourself:

1. Does the current loop use an iterator, including the hidden iterator in a for-each loop?
2. Can `Iterator.remove()` be used to remove the just-received element?
3. If the condition is purely a predicate, would `removeIf()` express the intent more clearly?
4. If backward traversal or positional updates are needed, should `ListIterator` be used?
5. Is the collection modifiable, or does the iterator only provide read access?
6. If multiple threads access concurrently, is a snapshot or synchronization suitable for the consistency requirement?
7. Do tests verify the post-removal state and contract exceptions?

Calling `collection.remove()` directly while an iterator is active causes two components to mutate a single structure when only one knows the new state. Using iterator-based mutation or an API designed for filtering keeps traversal within its contract. When concurrent access is required, choose an appropriate synchronization or snapshot policy rather than relying on fail-fast.
