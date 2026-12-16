# Implementing `hasNext()` Based on Logical Size

In the **Implementing an Iterator for Array-Backed Collections** chapter of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we build an iterator for a collection that stores elements in an array. A common source of bugs is determining when the traversal ends: the array length indicates the available capacity, whereas the logical size indicates the number of elements that actually belong to the collection. The `hasNext()` method must rely on that valid element boundary.

## 1. Distinguishing Capacity and Logical Size

A Java array has a fixed length once created. When using an array as storage for a growable collection, we typically allocate more slots in advance than the current number of elements to avoid reallocating after every insertion.

Two quantities must be distinguished:

- **Capacity:** the number of slots the current array can store, which is `array.length`.
- **Logical size:** the number of elements currently belonging to the collection.

For example, a collection may use an array of length 8 while currently holding only 3 elements. The first three slots are valid data; the remaining five slots are merely a spare region. For an `int` array, unassigned slots have the default value `0`; for a reference array, they have the default value `null`. Those default values do not automatically become elements of the collection.

```text
Backing array (capacity = 8)
Index:        0    1    2    3    4    5    6    7
             +----+----+----+----+----+----+----+----+
Data:        | 12 | 25 | 40 |  0 |  0 |  0 |  0 |  0 |
             +----+----+----+----+----+----+----+----+
              <--- size = 3 --->
```

In the diagram, the `0` values in the spare slots are merely the default state of the array. If the iterator uses `array.length` as its bound, it will also return slots that do not yet belong to the collection. Therefore, for an array-backed collection, the usual traversal bound is `size`.

## 2. Cursor and the `hasNext()` Condition

Suppose the iterator uses a `cursor` variable to store the index of the next element to be read. At the start, `cursor` equals `0`. After each successful `next()`, the cursor increments by one. If the collection has `size` elements, valid indices run from `0` to `size - 1`; the ending position is `size`.

Thus, the core condition is:

```java
public boolean hasNext() {
    return cursor < size;
}
```

The comparison uses `<` because `cursor` points to the next position, while `size` is the index immediately after the last element. When `cursor == size`, there are no more elements to read.

Example with `size = 3`:

| `cursor` | Condition `cursor < size` | Meaning |
|---:|---|---|
| 0 | `true` | Can read the element at index 0. |
| 1 | `true` | Can read the element at index 1. |
| 2 | `true` | Can read the element at index 2. |
| 3 | `false` | Has passed the last element. |

`hasNext()` only answers whether any elements remain. It does not increment `cursor`, does not retrieve an element, and does not change `size`. Therefore, calling `hasNext()` multiple times in a row while state has not changed must produce the same result.

## 3. Why Not Use `array.length`?

Consider a collection with capacity 8 that holds only 3 elements. If you write:

```java
public boolean hasNext() {
    return cursor < elements.length;
}
```

the iterator will claim elements remain until `cursor` reaches 8. It may return default values in slots that were never added to the collection. This is a boundary error between allocated storage and valid data.

Some common incorrect conditions:

| Condition | Problem |
|---|---|
| `cursor < elements.length` | Traverses spare slots that do not belong to the collection. |
| `cursor <= size` | When `cursor == size`, it is already past the last element; the condition still allows reading and may access outside the valid data region. |
| `cursor < size - 1` | Stops before the last element. |
| `cursor <= elements.length` | Both uses the wrong boundary and allows an index equal to the array length, which is always out of bounds. |

Remember: `size` is the count of elements, not the last index. With `size` elements, the last valid read position is `size - 1`, and the continuation condition is `cursor < size`.

## 4. Implementing an Array Collection and Iterator

The following example implements an integer collection backed by an internal array. The array starts with capacity 4; when full, the class increases capacity. The `size` variable only increments when an element is successfully added.

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntArrayCollection implements Iterable<Integer> {
    private int[] elements = new int[4];
    private int size;

    public void add(int value) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }

        elements[size] = value;
        size++;
    }

    public int size() {
        return size;
    }

    public int capacity() {
        return elements.length;
    }

    @Override
    public Iterator<Integer> iterator() {
        // Traversal bound is the element count at iterator creation time.
        final int[] data = elements;
        final int endExclusive = size;

        return new Iterator<Integer>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < endExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("No more elements in collection");
                }

                return data[cursor++];
            }
        };
    }
}
```

In this example, `elements.length` is used to decide when to grow capacity; `size` is used to determine the number of valid elements. When creating the iterator, `endExclusive` records the logical size at that moment. The iterator uses the condition `cursor < endExclusive`, so it traverses only the elements that existed when the iterator was created.

We also keep a `data` reference to the array at the time the iterator was created. Since the class only supports adding elements and does not modify existing positions, elements in the range `0` to `endExclusive - 1` remain unchanged. If a subsequent insertion causes the array to grow, the old array is kept alive by the iterator's reference until the iterator is no longer used.

## 5. Observing Output with a Partially Filled Array

```java
IntArrayCollection numbers = new IntArrayCollection();
numbers.add(12);
numbers.add(25);

System.out.println(numbers.size());     // 2
System.out.println(numbers.capacity()); // 4

Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Output:

```text
2
4
12
25
```

Even though the array has four slots, the iterator returns only the two added elements. When `cursor` moves from 1 to 2, the condition `2 < 2` becomes `false`; the spare slots are not read.

It can be used directly in a `for-each` loop because `IntArrayCollection` implements `Iterable<Integer>`:

```java
for (Integer number : numbers) {
    System.out.println(number);
}
```

The `for-each` loop uses the iterator provided by `iterator()`. Thus, the `hasNext()` condition still determines the exact moment the traversal pass ends.

## 6. Choosing the Traversal Boundary When Size Changes

An important design question is whether an iterator sees elements added after the iterator was created. There are two ways to define the boundary, and each must be used consistently with the collection's contract.

**Fixed bound at iterator creation time**

```java
final int endExclusive = size;

public boolean hasNext() {
    return cursor < endExclusive;
}
```

The iterator traverses only the elements that existed when it was created. This is the policy used in `IntArrayCollection` above. If elements are added to the collection afterward, the current pass does not include the new elements; an iterator created later will see the new size.

**Reading the collection's current size**

```java
public boolean hasNext() {
    return cursor < size;
}
```

With this policy, the iterator can see elements added before its next `hasNext()` check. If additions continue, the traversal pass can keep extending. This policy requires clearly specifying how data changes are handled and does not by itself make the collection safe for concurrent multi-threaded access.

No single policy fits every data structure. Standard collection iterators such as `ArrayList` have their own contracts, where structural modification outside the iterator can result in `ConcurrentModificationException` under a best-effort fail-fast mechanism. When implementing your own iterator, document the traversal boundary and mutation rules clearly so clients do not have to guess.

## 7. Edge Cases of `hasNext()`

When checking the traversal condition, examine the following states:

| Case | `size` | Initial `cursor` | `hasNext()` Result |
|---|---:|---:|---|
| Empty collection | 0 | 0 | `false` |
| One element | 1 | 0 | `true` |
| One element already read | 1 | 1 | `false` |
| Three elements, unread | 3 | 0 | `true` |
| Three elements, two read | 3 | 2 | `true` |
| Three elements, all read | 3 | 3 | `false` |

In particular, when the collection is empty, `size` equals 0 even though the array may still have four allocated slots. The condition `cursor < size` returns `false` right from the start. This is an important check to catch confusion between capacity and logical size.

`next()` must check the same boundary before accessing the array. If no elements remain, the `Iterator` contract requires throwing `NoSuchElementException`; do not return `0`, `null`, or a default value to signal the end.

## 8. Testing with JUnit 5

The following tests verify that the iterator uses logical size, handles empty collections, and preserves the bound captured at iterator creation time.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntArrayCollectionTest {
    @Test
    void emptyCollectionHasNoNextElement() {
        IntArrayCollection numbers = new IntArrayCollection();
        Iterator<Integer> iterator = numbers.iterator();

        assertEquals(0, numbers.size());
        assertEquals(4, numbers.capacity());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void partiallyFilledArrayStopsAtLogicalSize() {
        IntArrayCollection numbers = new IntArrayCollection();
        numbers.add(12);
        numbers.add(25);

        assertEquals(2, numbers.size());
        assertEquals(4, numbers.capacity());

        Iterator<Integer> iterator = numbers.iterator();
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext()); // Verify cursor does not advance.
        assertEquals(Integer.valueOf(12), iterator.next());
        assertEquals(Integer.valueOf(25), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorKeepsTheLogicalSizeCapturedAtCreation() {
        IntArrayCollection numbers = new IntArrayCollection();
        numbers.add(7);

        Iterator<Integer> earlier = numbers.iterator();
        numbers.add(9);

        assertEquals(Integer.valueOf(7), earlier.next());
        assertFalse(earlier.hasNext());

        Iterator<Integer> later = numbers.iterator();
        assertEquals(Integer.valueOf(7), later.next());
        assertEquals(Integer.valueOf(9), later.next());
        assertFalse(later.hasNext());
    }
}
```

The `partiallyFilledArrayStopsAtLogicalSize` test is the core of this lesson: the array has capacity 4 but only 2 elements. The iterator must stop after exactly two calls to `next()`. The last test verifies the example's fixed-bound contract: the older iterator keeps the logical size at creation time, while the newer iterator receives the size after adding the element.

## 9. Implementation Checklist

- Initialize `size` to 0 and increment it only when an element is successfully added.
- Use `array.length` to check capacity and decide when to grow the array.
- Use `size` or a captured logical bound to determine traversable elements.
- Initialize `cursor` at 0; use the condition `cursor < endExclusive` for a fixed-bound pass.
- Do not modify `cursor` inside `hasNext()`.
- In `next()`, check whether elements remain before accessing `data[cursor]`, and only then increment the cursor.
- Throw `NoSuchElementException` when `next()` is called after elements are exhausted.
- Clearly specify whether the iterator sees elements added after creation.

## Key Takeaways

`array.length` is the capacity of the memory region; `size` is the number of elements that actually belong to the collection. For an iterator with a fixed boundary, capture `size` into `endExclusive` when creating the iterator and implement `hasNext()` as `cursor < endExclusive`. This condition stops right after the last element, even when the array still has many spare slots. `hasNext()` only inspects state; `next()` retrieves the element and advances the cursor.
