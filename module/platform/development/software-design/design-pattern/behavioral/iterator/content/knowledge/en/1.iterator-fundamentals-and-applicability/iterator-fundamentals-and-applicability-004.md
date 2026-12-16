# Sequential Access by Protocol and Iterator-Defined Ordering

When a program needs to process each element of a dataset, client code typically only needs to know **what the next element is** and **when traversal ends**. It does not necessarily need to know whether data is stored in an array, linked list, tree, or another structure. The Iterator pattern creates that boundary: the source object provides a traverser, and client code uses a unified protocol to retrieve elements one by one.

The protocol only describes how to request the next element. The order in which elements appear is determined by the specific iterator provided by the data source. Therefore, to correctly understand a loop, we must examine both aspects: how the traversal protocol operates and what ordering the data source guarantees.

After this lesson, you will be able to:

- Describe the state and contract of `Iterator` via `hasNext()` and `next()`.
- Distinguish `Iterable`, `Iterator`, and `ListIterator` in Java.
- Identify the traversal order guaranteed by a collection type, rather than guessing from its current implementation.
- Choose an appropriate strategy when a collection changes during traversal or is accessed by multiple threads.
- Test edge cases such as empty sources, exhausted iterators, and invalid removal operations.

## 1. Sequential Access Is a Protocol

Imagine an application that needs to print order IDs. If application code must know which index the data is at, how to follow the next node, or how to traverse tree branches, it becomes dependent on the storage structure. When the structure changes, the order-processing logic may also have to change.

Iterator replaces that dependency with a small protocol:

| Operation | Meaning | Rules to Remember |
| --- | --- | --- |
| `hasNext()` | Checks whether there is an element left to read | Does not consume or move past the next element |
| `next()` | Returns the next element in traversal order | Advances the iterator state by exactly one element |
| `remove()` | Removes the element just returned, if supported | Optional operation with its own state rules |

A typical traversal loop looks like:

```java
Iterator<Order> iterator = orders.iterator();

while (iterator.hasNext()) {
    Order order = iterator.next();
    process(order);
}
```

`hasNext()` indicates whether `next()` can be called. `next()` retrieves the current element of the traversal step and moves the iterator to the next position. When no elements remain, `hasNext()` returns `false`; if `next()` is still called, the iterator must throw `NoSuchElementException` per Java's contract.

The basic state model can be visualized as follows:

```text
Before first element
        |
        | hasNext() == true
        v
   Has next element -- next() --> Return element and advance one step
        |                                  |
        | hasNext() == false               | repeat
        v                                  |
     Exhausted <---------------------------+
        |
        | next()
        v
 NoSuchElementException
```

Calling `hasNext()` multiple times consecutively must return the same answer if the data source does not change in a way that affects the iterator. Those calls must not lose elements. This is important when client code checks the condition in multiple places before calling `next()`.

An iterator does not use a special value such as `null` to signal the end of data. `null` can be a valid element in some collections; the finished state is represented by `hasNext()` and the exception thrown when calling `next()` after exhaustion.

## 2. `Iterable` Provides the Iterator, `Iterator` Performs Traversal

In Java, these two interfaces have distinct responsibilities:

- `Iterable<T>` represents a source capable of providing an iterator via `iterator()`.
- `Iterator<T>` represents a specific traversal, maintaining current state and providing element retrieval operations.

A collection such as `List` or `Set` usually implements `Iterable`, so `iterator()` or a `for-each` loop can be used. `Iterator` itself is not a collection and not where all data is stored; it is the object controlling the traversal progress.

The following example creates an integer source over the half-open range `[batDau, ketThuc)`. The iterator returns numbers in ascending order and holds only the next value to return.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SoNguyenTrongKhoang implements Iterable<Integer> {
    private final int batDau;
    private final int ketThuc;

    public SoNguyenTrongKhoang(int batDau, int ketThuc) {
        if (ketThuc < batDau) {
            throw new IllegalArgumentException(
                "ketThuc phai lon hon hoac bang batDau"
            );
        }
        this.batDau = batDau;
        this.ketThuc = ketThuc;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int hienTai = batDau;

            @Override
            public boolean hasNext() {
                return hienTai < ketThuc;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return hienTai++;
            }
        };
    }
}
```

Using this source with `for-each`:

```java
for (int so : new SoNguyenTrongKhoang(3, 7)) {
    System.out.println(so);
}
```

The output is `3`, `4`, `5`, `6`. A range with equal endpoints is an empty source; for example, `new SoNguyenTrongKhoang(5, 5)` returns no elements. The endpoint `ketThuc` is not included in the output.

A `for-each` loop over an `Iterable` object essentially uses an iterator: obtaining the iterator once, checking `hasNext()`, and calling `next()` for each iteration. Thus, using `for-each` does not bypass the Iterator protocol; this syntax simply makes the code shorter and easier to read.

The implementation example also demonstrates three principles when writing a custom iterator:

1. **Keep the minimum state necessary.** The example only needs to know the next integer.
2. **Do not mutate state inside `hasNext()`.** Checking whether data remains must not consume data.
3. **Check conditions before returning an element.** When exhausted, `next()` throws `NoSuchElementException` instead of returning a dummy value.

Each call to `iterator()` in the example creates a new iterator object with its own state, so the source can be traversed from the beginning multiple times. This is the behavior designed by this class; for special data sources, such as a single-read stream, do not assume every call to `iterator()` creates an independent traversal. Check the contract of the specific data source.

## 3. Traversal Order Is Defined by the Data Source's Iterator

The `Iterator` interface specifies how to retrieve the next element, but does not dictate an ordering for all collections. Ordering is determined by the iterator returned by the collection and the contract of that collection type.

| Data Source in Java | Typically Guaranteed Traversal Order |
| --- | --- |
| `ArrayList` | By index order, starting from position 0 |
| `LinkedList` | By the order of elements in the list |
| `LinkedHashSet` | By the insertion order maintained by this structure |
| `TreeSet` | By natural ordering or configured comparator |
| `HashSet` | No guaranteed stable traversal order |
| `HashMap.entrySet()` | No guaranteed stable traversal order of `HashMap` |
| `TreeMap.entrySet()` | By key order from comparator or natural ordering |
| `LinkedHashMap.entrySet()` | By configured link order, typically insertion order or access order |

For example, if items need to be processed in the order users added them, `LinkedHashSet` expresses that requirement more clearly than `HashSet`. If sorting by key is required, `TreeSet` or `TreeMap` may be appropriate. If you only need to inspect each element and do not care about order, `HashSet` can suffice.

Do not rely on the observed output of `HashSet` or `HashMap` in one run to conclude that order is guaranteed. Order can change when data, capacity, hashing, or implementation version changes. If ordering is part of a business requirement, choose a collection with a matching ordering contract or sort the data explicitly before processing.

With `Map`, select the view you want to traverse: `keySet()` for keys, `values()` for values, or `entrySet()` for key-value pairs. The observed order still depends on the specific Map type.

A traversal typically reflects the iterator's order at the time and according to the implementation of that source. Not every iterator takes a copy of the data at creation time. Some iterators read the live structure directly, some capture a state snapshot, and some allow observing modifications under specific rules. Therefore, do not infer data consistency policies solely from the `Iterator` interface name.

## 4. Bidirectional List Traversal with `ListIterator`

`ListIterator<E>` extends `Iterator<E>` capabilities for lists. Beyond `hasNext()` and `next()`, it also supports `hasPrevious()`, `previous()`, querying relative positions, and certain list update operations.

For example, trimming names in a `List` right during traversal:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> ten = new ArrayList<>(Arrays.asList(" An ", "Binh ", " Chi"));
ListIterator<String> iterator = ten.listIterator();

while (iterator.hasNext()) {
    String giaTri = iterator.next();
    iterator.set(giaTri.trim());
}

System.out.println(ten); // [An, Binh, Chi]
```

`set()` replaces the element just returned. `ListIterator` can also move backward using `previous()` once positioned appropriately. `add()` inserts an element at the cursor position; after insertion, the cursor sits after the newly added element. `remove()` removes the most recent element returned by `next()` or `previous()`, if supported.

Use `Iterator` when only one-way traversal is needed. Choose `ListIterator` when the problem genuinely requires moving forward, moving backward, or updating at the current position of a list. `ListIterator` does not apply to all collections; it is a specialized protocol for `List`.

## 5. Modifying a Collection During Traversal

An iterator is typically tied to the state of the data source. If other code modifies the source structure while a traversal is in progress, the iterator may no longer behave as expected.

With many standard collections such as `ArrayList`, iterators have a **fail-fast** mechanism: if the collection is structurally modified outside the iterator during traversal, a subsequent operation may throw `ConcurrentModificationException`. Structural changes typically include adding or removing elements; replacing a value at an existing index, such as `ArrayList.set()`, is not a structural modification.

Fail-fast is a bug-detection mechanism during development, not a synchronization guarantee. Java describes this mechanism as best-effort: a program must not rely on the exception definitely appearing in every modification scenario. The exception can also occur when only a single thread modifies the collection, so the word "concurrent" in the exception name does not mean multiple threads are required.

If elements need to be removed during traversal, use `Iterator.remove()` when the iterator supports it:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> ten = new ArrayList<>(Arrays.asList("An", "", "Binh", ""));
Iterator<String> iterator = ten.iterator();

while (iterator.hasNext()) {
    String giaTri = iterator.next();
    if (giaTri.trim().isEmpty()) {
        iterator.remove();
    }
}

System.out.println(ten); // [An, Binh]
```

`remove()` removes the element returned by the most recent `next()` call. Each `next()` call allows only one corresponding `remove()` call; calling `remove()` before the first `next()` or calling it twice consecutively without an intervening `next()` violates state rules and results in `IllegalStateException`. Some iterators do not support removal and will throw `UnsupportedOperationException`.

When adding or replacing elements in a list during traversal is required, consider `ListIterator.add()` and `ListIterator.set()`. If modifications are complex, an easier-to-control approach may be collecting changes into an auxiliary list and applying them after traversal finishes. Another option is traversing over a copy if business requirements allow processing a data snapshot.

## 6. Traversing with Multiple Threads

Iterator does not automatically make a collection safe when multiple threads access it concurrently. Three questions must be distinguished:

1. Can the collection be read concurrently?
2. If one thread writes while another traverses, which changes does the iterator see?
3. Does the application require a consistent snapshot, the freshest data possible, or simply avoiding access errors?

Standard collections like `ArrayList` do not provide built-in protection for concurrent reading and writing. If using a collection wrapped with `Collections.synchronizedList`, traversal code must follow the wrapper's synchronization rules; typically, the lock on the list itself must be held throughout the entire loop.

Some concurrent collections provide specific iterator policies:

- `ConcurrentHashMap`'s iterator is **weakly consistent**: it may reflect some changes occurring during or after iterator creation, is not necessarily a point-in-time snapshot, and does not use fail-fast behavior in the manner of standard `HashMap`.
- `CopyOnWriteArrayList`'s iterator traverses a snapshot of the array taken when the iterator was created. Subsequent changes do not appear in that traversal. This approach is useful when reads are frequent and writes are rare, because write operations must copy the array.

There is no single iterator policy suitable for every scenario. Choose a collection based on read/write frequency, consistency requirements, and memory cost; then read the collection's documentation to understand exactly how its iterator observes data.

## 7. Testing Contracts and Edge Cases

A good iterator test should verify both the sequence of elements and state transition rules. For `SoNguyenTrongKhoang`, the following checks can be used (example in JUnit 5 style):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SoNguyenTrongKhoangTest {
    @Test
    void duyetDungThuTuVaHasNextKhongTieuThuPhanTu() {
        Iterator<Integer> iterator =
            new SoNguyenTrongKhoang(2, 5).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(2), iterator.next());
        assertEquals(Integer.valueOf(3), iterator.next());
        assertEquals(Integer.valueOf(4), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void khoangRongKhongCoPhanTu() {
        Iterator<Integer> iterator =
            new SoNguyenTrongKhoang(4, 4).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Beyond the two cases in the example, test:

- Single-element sources and multi-element sources.
- Both the first and last elements appear exactly once, without being skipped or repeated.
- Calling `hasNext()` multiple times before `next()` does not alter results.
- Calling `next()` after the iterator is exhausted produces `NoSuchElementException`.
- For iterators supporting removal: removing before `next()` and removing twice consecutively must be rejected; removing after `next()` must affect the right element.
- For collections with an ordering guarantee, traversal results match that order. For collections without an ordering guarantee, do not write tests depending on an accidental order.
- If the collection may be modified during traversal, test according to the policy guaranteed by the collection's documentation; do not treat `ConcurrentModificationException` as a locking mechanism or synchronization guarantee.

## 8. Choices and Common Pitfalls

Iterator is suitable when an algorithm needs sequential processing, when you want to separate traversal from storage structure, or when you want to provide a traversable data source without pre-generating all results. It is also useful when computing the next element can be done incrementally.

Some common mistakes and how to address them:

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Calling `next()` without checking if elements remain | May receive `NoSuchElementException` | Use `hasNext()` as the condition before retrieving an element |
| Mutating state inside `hasNext()` | May unexpectedly skip or consume elements | Only check state; advance the iterator inside `next()` |
| Assuming all collections share the same order | Results depend on collection type or implementation | Identify ordering requirements and choose a collection with a matching contract |
| Directly modifying the collection inside a loop | May trigger `ConcurrentModificationException` or unsupported behavior | Use iterator update operations, defer changes, or use an appropriate snapshot policy |
| Reusing an exhausted iterator for a new traversal | No elements will be returned | Call `iterator()` to obtain a new traversal if the source supports it |
| Assuming fail-fast means thread-safe | Race conditions and consistency bugs can still occur | Use proper synchronization or an appropriate concurrent collection |

When designing a custom iterator, explicitly document element order, when source data is read, whether the iterator supports `remove()`, and what happens if the source changes. These commitments enable iterator users to write correct loops without needing to know internal storage details.

## Practice Exercises

1. Write a class `ChuoiTheoThuTu` implementing `Iterable<String>` that returns strings in the exact order they were passed in. Ensure `hasNext()` can be called multiple times without losing strings.
2. Use `ListIterator` to traverse a list of integers from the end to the beginning and produce a reversed result list.
3. Create two iterator instances from the same custom `Iterable` object. Verify whether the two traversals have independent state and explain why your class behaves that way.
4. Try removing an element from an `ArrayList` using `list.remove(value)` inside an iterator loop, then compare with `iterator.remove()`. Explain the role of fail-fast and why tests should not depend on the exact timing of when the exception is thrown.

Upon completion, you should be able to answer two questions for any traversal loop: **what protocol does the iterator use to step through elements, and what order does the data source guarantee for those elements?** These two answers form the basis for evaluating the correctness of sequential access.
