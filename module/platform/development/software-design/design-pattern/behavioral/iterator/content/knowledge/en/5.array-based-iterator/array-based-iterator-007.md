# Handling Resizable Arrays According to the Chosen Resize Policy

## Learning Objectives

After this lesson, you will be able to:

- Distinguish logical size (`size`) from allocated capacity (`capacity`) of a dynamic array.
- Choose a growth policy suited to element insertion frequency and memory requirements.
- Implement array reallocation while preserving element order.
- Design a shrinking policy to avoid repeated copying when size fluctuates.
- Identify which operations cause structural modifications and affect iterators.
- Test capacity boundaries, reallocation, and iterator behavior when the collection changes.

## The Problem of an Array-Backed Collection

A Java array has a fixed length after creation. If a collection manages its data in an array, it must track two different quantities:

- **Logical size (`size`)**: the actual number of elements currently in the collection.
- **Capacity (`capacity`)**: the number of slots the backing array has allocated and can hold without creating a new array.

For instance, a `DynamicArray<String>` might have `size = 3` and `capacity = 8`. The first three slots contain elements; the remaining five slots are unused. When adding the fourth element, the collection can immediately use the next empty slot. When adding the ninth element, the collection must allocate a larger array and move the data to the new array.

If you always created an array whose length exactly equals `size`, every insertion could require allocating and copying all the data. Adding n elements one by one would then have a total copying cost of approximately:

\[
1 + 2 + \cdots + (n-1) = \frac{n(n-1)}{2} = O(n^2)
\]

A dynamic array solves this by reserving spare capacity in advance. When full, it grows capacity according to a chosen policy. This policy affects the number of copies, excess memory usage, and the latency of individual insertions.

## Invariants to Preserve When Resizing

Before choosing a growth algorithm, establish the collection's invariants:

1. `0 <= size <= elements.length` always holds.
2. Valid elements occupy the contiguous index range from `0` to `size - 1`.
3. The logical order of elements does not change when only growing or shrinking capacity.
4. Slots from `size` to `capacity - 1` must not be treated as elements; references in unused slots should be cleared to avoid retaining unnecessary objects.
5. All access operations must validate indices against `size`, not against `capacity`.

`capacity` is a memory-management detail. Clients should only observe `size` and the operations the collection publishes. Array default values such as `null` or `0` must never be mistaken for logical elements.

```mermaid
flowchart TD
    A[Add element] --> B{size < capacity?}
    B -->|Yes| C[Write to elements[size]]
    B -->|No| D[Choose new capacity]
    D --> E[Allocate new array]
    E --> F[Copy size elements]
    F --> G[Replace backing array reference]
    G --> C
    C --> H[Increment size and update structural state]
```

## Choosing a Growth Policy

No single growth factor fits every application. Common choices include:

| Policy | New Capacity Calculation | Advantages | Drawbacks |
|---|---|---|---|
| Grow by exact demand | `newCapacity = requiredCapacity` | Minimal spare memory after each allocation. | When adding one element at a time, requires frequent copying; total cost can become O(n²). |
| Grow by a fixed increment | `newCapacity = oldCapacity + k` | Predictable memory increase each time. | Number of copies grows linearly with n; total copying cost can be O(n²). |
| Exponential (geometric) growth | `newCapacity = oldCapacity * factor`, with factor greater than 1 | Fewer reallocations; appending at the end achieves amortized O(1) cost. | May retain substantial unused capacity after a large growth step. |

Two common factors are 2 and 1.5:

- **Doubling (2x):** reduces the number of copies, typically leaving more spare memory right after growth.
- **1.5x growth:** reduces spare memory, at the trade-off of potentially more frequent reallocations than doubling.

With growth by a constant factor greater than 1, the total number of elements copied across multiple growths forms a geometric series bounded by a constant multiple of n. Therefore, even though a single insertion can take O(n) when reallocation occurs, the amortized average cost of appending at the end remains O(1). This is an amortized guarantee over a sequence of operations, not a guarantee that every `add` runs in constant time.

### Example Comparing Allocation Counts

Suppose we start with capacity 4 and add 20 elements:

| Policy | Illustrative Capacity Sequence | Growths After Initial Capacity |
|---|---|---:|
| Grow by exact demand | 4, 5, 6, 7, ..., 20 | 16 |
| Fixed increment of 4 | 4, 8, 12, 16, 20 | 4 |
| Doubling | 4, 8, 16, 32 | 3 |

The example only compares allocation counts, ignoring initialization overhead, temporary memory during copying, or allocator behavior. During resizing, both the old array and the new array may briefly coexist, so actual peak memory exceeds the final capacity.

## Reallocating Without Changing Element Order

When the array is full, the collection must:

1. Compute a new capacity large enough to hold the element being added.
2. Create a new array.
3. Copy exactly `size` logical elements from the old array to the new array.
4. Replace the backing array reference with the new array.
5. Write the new element at index `size` and increment `size`.

Do not mechanically copy the entire `capacity` if slots beyond `size` hold no logical data. Copying only `size` elements makes the boundary between data and spare space explicit.

Core example:

```java
private void grow(int minCapacity) {
    int oldCapacity = elements.length;
    int newCapacity = Math.max(minCapacity, oldCapacity * 2);
    elements = Arrays.copyOf(elements, newCapacity);
}
```

The snippet above illustrates the idea but does not handle integer overflow, empty arrays, or JVM array size limits. A practical implementation needs to check those boundaries. You should also avoid calling `grow` when `minCapacity` already fits within the current capacity.

### Handling Initially Empty Arrays and Integer Limits

If the initial array has capacity 0, `oldCapacity * 2` still yields 0 and fails to satisfy the insertion. A minimum capacity can be used when growing from an empty array. Also, multiplying capacity can overflow a signed integer; perform intermediate calculations in `long` and check bounds before casting to `int`.

A general strategy:

```java
private static final int MAX_ARRAY_SIZE = Integer.MAX_VALUE - 8;
private static final int MIN_GROWTH_CAPACITY = 8;

private void ensureCapacityInternal(int minCapacity) {
    if (minCapacity < 0 || minCapacity > MAX_ARRAY_SIZE) {
        throw new OutOfMemoryError("Required array size is too large");
    }
    if (minCapacity <= elements.length) {
        return;
    }

    long oldCapacity = elements.length;
    long geometricCapacity = oldCapacity == 0
            ? MIN_GROWTH_CAPACITY
            : oldCapacity + Math.max(1L, oldCapacity / 2L);
    long candidate = Math.max((long) minCapacity, geometricCapacity);
    int newCapacity = (int) Math.min(candidate, MAX_ARRAY_SIZE);

    if (newCapacity < minCapacity) {
        throw new OutOfMemoryError("Required array size is too large");
    }

    elements = Arrays.copyOf(elements, newCapacity);
}
```

The example uses a 1.5x factor. `MAX_ARRAY_SIZE` is a pragmatic limit in the example, not a guarantee that every JVM shares the exact same maximum array size; allocation can still fail due to insufficient memory. `OutOfMemoryError` should not be caught and suppressed as if the insertion succeeded.

## When Should Capacity Be Increased in Advance?

If the client knows the expected element count upfront, the API can provide `ensureCapacity(minCapacity)`. This avoids multiple reallocations during a large batch insertion.

```java
DynamicArray<String> names = new DynamicArray<>();
names.ensureCapacity(500);

for (String name : importedNames) {
    names.add(name);
}
```

`ensureCapacity` only changes capacity; it adds no elements and does not change logical order. The contract may allow existing iterators to keep working if the iterator always accesses the current array through the collection and replacing the backing array does not alter the element sequence. If the iterator holds a direct reference to the old array, this policy differs and must be designed explicitly.

Another option is a constructor accepting an initial capacity. Use it when the expected size is known upon creating the collection. Avoid setting an arbitrarily huge initial capacity because memory is allocated even when the collection contains few elements.

## Shrinking Policy After Removals

Growth is not the only concern. If a collection only grows and never shrinks, a large data import followed by removing most elements can leave behind substantial unused memory.

There are three common options:

- **No automatic shrinking:** simple and avoids copying when size fluctuates; may hold onto excess capacity long-term.
- **Shrink immediately to size:** frees most excess memory, but easily triggers repeated copying when insertions and deletions alternate around a boundary.
- **Threshold-based shrinking:** shrinks only when `size` drops below a fraction of `capacity`, such as one quarter; typically halves capacity while keeping a minimum floor.

Different thresholds for growing and shrinking create hysteresis. For example, grow when the array is full, but shrink only when the element count is at most one-quarter of capacity. After halving capacity, the collection does not immediately grow again on the next insertion. This avoids "thrashing"—continuously allocating and copying when size oscillates around a threshold.

`trimToSize()` can be provided as an explicit operation for clients to request reducing capacity close to `size`. This is a memory optimization that can cost O(n); it should not be called automatically after every removal.

## Integrating Resize Policy with the Iterator

The backing array reference can change when capacity grows or shrinks. The iterator must be designed around the published modification policy. There are two distinct questions:

1. **Does the logical element sequence change?** Adding or removing elements changes the sequence; merely copying the array to change capacity does not.
2. **Where does the iterator read data from?** An iterator that reads through the collection on each step can use the new backing array; an iterator that retains the old array continues reading the old copy.

A common design is for the iterator to hold a `cursor` index and a reference to the enclosing collection. When `next()` is called, it reads `elements[cursor]` from the collection's current array. If `add` or `remove` changes the logical sequence, `modCount` increments and the iterator fails fast. If only `ensureCapacity` or `trimToSize` swaps the backing array without changing the logical sequence, `modCount` does not increment and the iterator can continue because it reads via the collection reference.

This is one specific design policy. Another collection may choose a snapshot iterator, or treat every backing-array replacement as a reason to invalidate iterators. What matters is that behavior is consistent and documented.

### Operation Classification

| Operation | Changes Element Sequence? | Iterator Impact in the Example Below |
|---|---|---|
| `add(value)` | Yes, increments `size`. | Increments `modCount`; active iterators detect the change. |
| `removeAt(index)` | Yes, decrements `size` and shifts elements. | Increments `modCount`; active iterators detect the change. |
| `set(index, value)` | Does not change count or positions. | Does not increment `modCount`; iterator may observe the new value if it has not read that position yet. |
| `ensureCapacity(n)` | No. | Does not increment `modCount`; iterator reads via the collection and continues on the new array. |
| `trimToSize()` | No. | Does not increment `modCount`; iterator reads via the collection and continues on the new array. |

Do not generalize this table to every Java collection. This is the contract of the illustrative class; another API may define `set` or capacity-changing operations differently.

## Complete Example: DynamicArray with a Fail-Fast Iterator

The following example uses 1.5x growth, automatic shrinking when elements do not exceed one-quarter of capacity, and also provides `ensureCapacity` and `trimToSize`. The iterator holds `cursor` and `expectedModCount`; it accesses the current array through the `DynamicArray` instance.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DynamicArray<E> implements Iterable<E> {
    private static final int MIN_CAPACITY = 8;
    private static final int MAX_ARRAY_SIZE = Integer.MAX_VALUE - 8;

    private Object[] elements;
    private int size;
    private int modCount;

    public DynamicArray() {
        this.elements = new Object[MIN_CAPACITY];
    }

    public int size() {
        return size;
    }

    public int capacity() {
        return elements.length;
    }

    public E get(int index) {
        checkElementIndex(index);
        return elementAt(index);
    }

    public E set(int index, E value) {
        checkElementIndex(index);
        E previous = elementAt(index);
        elements[index] = value;
        return previous;
    }

    public void add(E value) {
        if (size == MAX_ARRAY_SIZE) {
            throw new OutOfMemoryError("Required array size is too large");
        }
        ensureCapacityInternal(size + 1);
        elements[size++] = value;
        modCount++;
    }

    public E removeAt(int index) {
        checkElementIndex(index);
        E removed = elementAt(index);
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null;
        modCount++;
        shrinkIfSparse();
        return removed;
    }

    public void ensureCapacity(int minCapacity) {
        if (minCapacity < 0) {
            throw new IllegalArgumentException("minCapacity must be non-negative");
        }
        ensureCapacityInternal(minCapacity);
    }

    public void trimToSize() {
        if (elements.length != size) {
            elements = Arrays.copyOf(elements, size);
        }
    }

    private void ensureCapacityInternal(int minCapacity) {
        if (minCapacity < 0 || minCapacity > MAX_ARRAY_SIZE) {
            throw new OutOfMemoryError("Required array size is too large");
        }
        if (minCapacity <= elements.length) {
            return;
        }

        long oldCapacity = elements.length;
        long grown = oldCapacity == 0
                ? MIN_CAPACITY
                : oldCapacity + Math.max(1L, oldCapacity / 2L);
        long candidate = Math.max((long) minCapacity, grown);
        int newCapacity = (int) Math.min(candidate, MAX_ARRAY_SIZE);
        if (newCapacity < minCapacity) {
            throw new OutOfMemoryError("Required array size is too large");
        }

        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void shrinkIfSparse() {
        int oldCapacity = elements.length;
        if (oldCapacity <= MIN_CAPACITY || size > oldCapacity / 4) {
            return;
        }

        int newCapacity = Math.max(MIN_CAPACITY, oldCapacity / 2);
        if (newCapacity < size) {
            newCapacity = size;
        }
        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index + ", size: " + size);
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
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
                DynamicArray.this.removeAt(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;
                expectedModCount = modCount;
            }
        };
    }
}
```

In the class above, `ensureCapacityInternal` replaces the backing array without incrementing `modCount` because the logical element sequence has not changed. `add` and `removeAt` increment `modCount` because they alter the sequence. `set` does not increment `modCount` under the chosen contract. The iterator reads via `elementAt` on the enclosing instance, so after `trimToSize()` or `ensureCapacity()` it still accesses the new array.

The iterator's `remove()` delegates to `removeAt` to share element-shifting and shrinking logic. Then the iterator sets `cursor` back to the removed position because subsequent elements shifted left, and updates `expectedModCount` to stay valid. If the client calls `remove()` before `next()` or calls it twice in a row, the iterator throws `IllegalStateException`.

`modCount` is only a best-effort fail-fast mechanism. It does not make this class thread-safe, does not replace locks, and does not guarantee detecting every modification in a multithreaded program. The example also does not provide middle insertion; if added, it would need to shift elements, update `size` and `modCount`, and clearly specify its effect on iterators.

## Tracing State Through a Sequence of Operations

Suppose the array has capacity 4 and contains `[A, B, C, D]`:

| Operation | `size` | `capacity` | Logical Contents |
|---|---:|---:|---|
| Initial state | 4 | 4 | A, B, C, D |
| `add(E)` | 5 | 6 under 1.5x factor | A, B, C, D, E |
| `removeAt(1)` | 4 | 6 | A, C, D, E |
| `trimToSize()` | 4 | 4 | A, C, D, E |
| `ensureCapacity(12)` | 4 | at least 12 | A, C, D, E |

Increasing or decreasing `capacity` does not alter logical order. Removing a middle element does: trailing elements shift left by one position. Therefore, the iterator must accurately reflect the difference between structural modifications and capacity-only changes.

## Testing Capacity Boundaries and the Iterator

Both logical outcomes and allocation policies should be tested:

| Case | What to Verify |
|---|---|
| Initially empty array | Adding the first element establishes a positive capacity. |
| Adding up to capacity | No reallocation occurs before adding an element beyond capacity. |
| Adding one element past capacity | New capacity suffices; all existing elements retain their order. |
| `ensureCapacity` greater than capacity | Capacity increases to at least the requested level; `size` and contents remain unchanged. |
| `ensureCapacity` less than or equal to capacity | Does not shrink capacity. |
| Removing the last element | Vacated slot is set to `null`; `size` decreases by one. |
| Removal dropping size below threshold | Capacity shrinks per policy, without dropping below the automatic minimum floor. |
| `trimToSize` | Capacity equals size; contents and order are preserved. |
| Capacity-only change while an iterator exists | Iterator continues per the chosen contract. |
| External add/remove while an iterator exists | Iterator fails fast best-effort based on `modCount`. |
| Removal via `Iterator.remove()` | Does not skip the next element and does not falsely report concurrent modification. |
| `set` while an iterator exists | Follows the contract: in the example, the iterator may read the new value if it has not passed that position yet. |
| Negative index or index equal to size | `get`, `set`, `removeAt` throw `IndexOutOfBoundsException`. |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DynamicArrayTest {
    @Test
    void growsAndPreservesInsertionOrder() {
        DynamicArray<String> values = new DynamicArray<>();
        for (int i = 0; i < 20; i++) {
            values.add("v" + i);
        }

        assertEquals(20, values.size());
        for (int i = 0; i < 20; i++) {
            assertEquals("v" + i, values.get(i));
        }
    }

    @Test
    void capacityOnlyChangesDoNotInvalidateIterator() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");
        values.add("B");
        Iterator<String> iterator = values.iterator();

        values.ensureCapacity(40);
        assertEquals("A", iterator.next());
        values.trimToSize();
        assertEquals("B", iterator.next());
        assertEquals(false, iterator.hasNext());
    }

    @Test
    void structuralChangeOutsideIteratorIsDetected() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();
        values.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void iteratorRemoveKeepsTheNextElement() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");
        values.add("B");
        values.add("C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertEquals(false, iterator.hasNext());
    }

    @Test
    void nextAfterEndThrows() {
        DynamicArray<String> values = new DynamicArray<>();
        Iterator<String> iterator = values.iterator();

        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void invalidIndexIsRejected() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");

        assertThrows(IndexOutOfBoundsException.class, () -> values.get(-1));
        assertThrows(IndexOutOfBoundsException.class, () -> values.get(1));
        assertThrows(IndexOutOfBoundsException.class, () -> values.removeAt(1));
    }
}
```

Testing `ConcurrentModificationException` here verifies the class's single-threaded behavior. Do not use it as proof that the class can be safely accessed concurrently. Also avoid testing allocation counts in ways that depend on unpublished implementation details; if allocation performance is a requirement, measure it with an appropriate benchmark and define the capacity policy explicitly.

## Choosing a Policy in Real-World Applications

Consider the following questions before finalizing the design:

- Is the data size typically small and stable, or does it grow steadily over time?
- Does the application prioritize saving memory or reducing copy counts?
- Are batches of elements with a known size frequently added?
- Does data frequently shrink sharply after deletions, or is the collection reused at high capacity?
- Should iterators continue across capacity-only changes, or must every reallocation invalidate iterators?
- Do multiple threads read and write concurrently? If so, where does synchronization live?

For append-heavy and frequent-traversal workloads, geometric growth is a common choice. If batch additions are common, `ensureCapacity` helps cut down allocations. If excess memory needs to be released intentionally, provide `trimToSize` instead of shrinking after every deletion. If size fluctuates up and down continuously, use a shrinking threshold with hysteresis to avoid repeated copying.

## Conclusion

A dynamic array must separate `size` from `capacity` and publish its growth and shrinking policy. Geometric growth gives end-append operations amortized O(1) cost; threshold-based shrinking avoids repeated reallocations when size fluctuates. When integrating an Iterator, identify which operations alter the element sequence and which only alter storage. The iterator must read from the proper backing array per the contract, track structural modifications, and be tested at both capacity boundaries and traversal-state boundaries.
