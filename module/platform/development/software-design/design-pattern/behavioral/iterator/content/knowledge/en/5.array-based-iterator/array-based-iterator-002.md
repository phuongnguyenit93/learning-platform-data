# Initializing Cursor and Traversal Bounds

When implementing an Iterator for an array-backed collection yourself, two values govern the traversal pass: the **cursor** and the **bound of traversable elements**. The cursor indicates the position of the next element to return. The bound indicates the end point of the traversal pass. If the cursor is initialized incorrectly or the array's capacity is used as the bound, the Iterator may skip the first element, read unused regions, or access out of bounds.

For an array-backed collection, you need to distinguish:

- **Capacity** (**elements.length**): the number of slots the array can hold.
- **Size** (**size**): the number of valid elements currently in the collection.
- **Cursor** (**cursor**): the index of the next element the Iterator will return.
- **Fence** (**fence**): the exclusive upper bound of a traversal pass. Traversed indices fall in the range from 0 to **fence - 1**.

An Iterator traversing the entire collection typically starts with **cursor = 0** and **fence = size**. The condition for remaining elements is **cursor < fence**. When cursor equals fence, the traversal pass has ended.

## Why Are Both cursor and fence Needed?

Suppose a collection has an internal array with a capacity of 6 slots but only 3 elements have been added:

~~~text
Index:        0       1       2       3        4        5
Array:      [ "A" ] [ "B" ] [ "C" ] [ empty ] [ empty ] [ empty ]
              ^                       unused region
size = 3
capacity = 6
~~~

The Iterator may only return "A", "B", and "C". The remaining slots are only spare memory so the collection can add elements without reallocating the array right away. If **elements.length** is used as the bound, the Iterator will traverse into the unused region. For a reference array, those slots usually contain **null**; for another structure, they may hold stale values or data that does not belong to the collection.

Therefore, **the traversal bound must reflect the number of valid elements, not the number of allocated slots**. In a full-collection traversal pass, that bound is typically **size** at the moment the Iterator is created.

## Defining the Traversal Invariant

A simple invariant helps verify the design:

~~~text
0 <= cursor <= fence <= size <= elements.length
~~~

Here, **fence** is captured from **size** when creating the Iterator. When the collection undergoes no structural modification during the traversal pass, these values preserve the relationship above:

- At the start, **cursor = 0**.
- On each successful **next()**, the Iterator reads the element at cursor and then increments cursor by 1.
- Cursor never exceeds fence during a valid **next()**.
- When **cursor == fence**, there are no remaining elements within the scope of the traversal pass.

The termination condition uses the **less-than** comparison (**<**), because fence is an exclusive bound. If **cursor <= fence** were used, at the point where cursor equals fence the Iterator would still believe elements remain and could access an out-of-range index. If **cursor < elements.length** were used, the Iterator would step into the unused capacity region.

## Initializing cursor at the First Position

In Java, array indices start at 0. Therefore, if the Iterator traverses from the first element, cursor must start at 0:

~~~java
private int cursor = 0;
~~~

The **next()** method must read the element at the current position first, and only then increment cursor:

~~~java
E value = (E) elements[cursor];
cursor++;
return value;
~~~

This can be written concisely with the post-increment operator:

~~~java
return (E) elements[cursor++];
~~~

The expression **cursor++** yields the old cursor value to access the array, and then increments the variable. If pre-increment **++cursor** were used, the Iterator would increment before reading and skip the element at index 0. Cursor must not be incremented inside **hasNext()**, because checking whether elements remain must not consume elements or alter the read position.

## Exclusive Upper Bound

When creating the Iterator, the current **size** can be stored in a **fence** variable:

~~~java
final int fence = size;
~~~

This variable determines how many elements belong to the traversal pass. For a collection with 3 elements, fence equals 3 and the valid indices are 0, 1, 2. After reading the third element, cursor becomes 3; the condition **cursor < fence** is no longer true.

| Cursor | Fence | **cursor < fence** | Meaning |
| ---: | ---: | --- | --- |
| 0 | 3 | true | Can read the element at index 0. |
| 1 | 3 | true | Can read the element at index 1. |
| 2 | 3 | true | Can read the element at index 2. |
| 3 | 3 | false | Finished traversing the range. |

A fixed fence establishes a clear boundary for each Iterator. If the collection undergoes structural changes after the Iterator is created, the design must specify the behavior. The example below chooses a fail-fast policy: store **modCount** when creating the Iterator and throw **ConcurrentModificationException** when detecting that the collection was modified. That way, the Iterator does not silently traverse a stale bound over changed data.

Another design might read **size** dynamically in **hasNext()** to observe elements added after the Iterator was created. That approach has different semantics and must be clearly documented; if multiple modifications occur during traversal, the bounds and observed order can become harder to predict. No single policy fits every collection, but the policy must remain consistent with the Iterator's contract.

## Implementing ArraySequence and Its Iterator

The example below implements a generic collection using **Object[]** to store elements. The collection provides **add()** and implements **Iterable<E>**. Each call to **iterator()** creates a new Iterator with its own cursor and a fence captured from the current size.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    ArraySequence(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException(
                "Capacity cannot be negative");
        }
        // Keep at least one slot to simplify capacity growth.
        elements = new Object[Math.max(1, initialCapacity)];
    }

    public void add(E element) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }
        elements[size++] = element;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        final int fence = size;
        final int expectedModCount = modCount;

        return new Iterator<E>() {
            private int cursor = 0;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException(
                        "Collection changed during iteration");
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < fence;
            }

            @Override
            @SuppressWarnings("unchecked")
            public E next() {
                checkForComodification();
                if (cursor >= fence) {
                    throw new NoSuchElementException();
                }

                E value = (E) elements[cursor];
                cursor++;
                return value;
            }
        };
    }
}

public final class ArrayIteratorDemo {
    public static void main(String[] args) {
        ArraySequence<String> words = new ArraySequence<>(5);
        words.add("mango");
        words.add("plum");

        Iterator<String> iterator = words.iterator();
        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }

        Iterator<String> empty =
            new ArraySequence<String>(0).iterator();
        System.out.println(empty.hasNext()); // false
    }
}
~~~

In the example, the array may have a capacity of 5 while size is only 2. When **iterator()** is called, fence receives the value 2 and cursor starts at 0. The Iterator only reads **elements[0]** and **elements[1]**, without accessing the three spare slots. When cursor increments to 2, **hasNext()** returns false.

The collection uses **Object[]** because Java does not allow directly creating an array of an unknown parameterized type such as **new E[capacity]**. When retrieving an element, the Iterator casts from **Object** to **E**. The array is a private field and only accepts values via **add(E)**, so element types are controlled at the collection boundary.

The example does not override **Iterator.remove()**, so the Iterator uses the default behavior that does not support removal. To support removal, you would need to add state for the last returned element, check removal eligibility, and adjust cursor after shifting elements in the array. That is a separate extension of the contract and does not affect the principles of initializing cursor and fence.

## Why Does an Iterator Need Its Own cursor?

Cursor belongs to each traversal pass and must not be a shared field on the collection. If the collection kept a single cursor variable, two Clients traversing at the same time would alter each other's position:

~~~text
First Iterator:  cursor = 0 -> reads "mango" -> cursor = 1
Second Iterator: cursor = 0 -> reads "mango" -> cursor = 1
~~~

Each call to **iterator()** in the example creates a new anonymous object, so each object has an independent cursor. One Iterator can be at the second element while another Iterator is still at the first element.

Example:

~~~java
Iterator<String> first = words.iterator();
Iterator<String> second = words.iterator();

System.out.println(first.next());  // mango
System.out.println(second.next()); // mango
System.out.println(first.next());  // plum
~~~

Both Iterators start from the beginning because each traversal pass has its own state. This organization allows the collection to provide multiple independent traversal passes without letting Clients access the internal array.

## When the Collection Changes During Traversal

In **ArraySequence**, the **add()** method increments **modCount**. The Iterator saves **expectedModCount** at creation time and checks it in both **hasNext()** and **next()**. If an element is added after the Iterator is created, the next traversal operation will detect the change:

~~~java
Iterator<String> iterator = words.iterator();
words.add("peach");

iterator.hasNext(); // ConcurrentModificationException
~~~

This is the example's fail-fast policy. Fence remains the size at the moment the Iterator was created, but the Iterator refuses to continue when the structure has changed. This approach helps catch usage errors in single-threaded programs; it is not a synchronization mechanism and does not guarantee thread safety under concurrent multi-threaded access. The example's modification counter is also not guarded by a lock.

If you want the Iterator to traverse a true snapshot, the collection can copy valid elements into a separate array when creating the Iterator and traverse that copy. This approach uses more memory and time, but is unaffected by subsequent changes to the original array. If you want the Iterator to see new data, you must clearly define how fence is updated and how data is protected; do not accidentally mix the two policies.

## Common Boundary Mistakes

| Scenario | Common Mistake | Correct Handling |
| --- | --- | --- |
| Empty collection | Initializing fence from capacity so the Iterator thinks elements exist. | Fence equals size, which is 0; **hasNext()** returns false. |
| Capacity greater than size | Traversing into unused slots. | Use **cursor < fence**, with fence taken from size. |
| Single-element collection | Using **cursor <= fence** allows reading one extra position. | Use an exclusive upper bound: **cursor < fence**. |
| First read | Incrementing cursor before accessing the array and skipping index 0. | Read **elements[cursor]** and then increment cursor. |
| Calling **next()** after the last element | Accessing the array out of bounds or returning an invalid value. | Check **cursor >= fence** and throw **NoSuchElementException**. |
| Calling **hasNext()** multiple times | Incrementing cursor during the check. | **hasNext()** only compares and does not mutate state. |
| Creating two Iterators | Two traversal passes share one cursor and interfere with each other. | Each Iterator owns its own cursor. |
| Adding elements during traversal | Iterator accidentally reads new data or uses an inconsistent stale fence. | Choose and publish a policy such as fail-fast, snapshot, or live traversal. |

## Quick Verification with a Trace

With capacity 4 and a collection containing two elements "A" and "B", a traversal pass proceeds as follows:

| Step | Cursor Before Operation | Operation | Result | Cursor After Operation |
| --- | ---: | --- | --- | ---: |
| Create Iterator | — | **iterator()** | **fence = 2** | 0 |
| 1 | 0 | **hasNext()** | true | 0 |
| 2 | 0 | **next()** | "A" | 1 |
| 3 | 1 | **hasNext()** | true | 1 |
| 4 | 1 | **next()** | "B" | 2 |
| 5 | 2 | **hasNext()** | false | 2 |
| 6 | 2 | **next()** | **NoSuchElementException** | 2 |

This trace shows that **hasNext()** does not consume elements, each **next()** increments cursor only once, and fence excludes position 2. The remaining two slots in the array may still be allocated, but they do not belong to the traversal pass.

## Checklist for Implementing an Array Iterator

- Initialize cursor at 0 if traversal starts from the first element.
- Obtain fence from the number of valid elements (**size**), not from capacity (**elements.length**).
- Use the condition **cursor < fence** to check for remaining elements.
- In **next()**, check for exhaustion before reading the array; if exhausted, throw **NoSuchElementException**.
- Read the element at the current cursor before incrementing cursor.
- Keep cursor and fence inside each Iterator so traversal passes remain independent.
- Define the policy when the collection is modified during traversal and test that policy.

When these conditions are upheld consistently, the Iterator can sequentially traverse an array-backed collection while the Client only needs to use **Iterable<E>** or **Iterator<E>**. The Client does not need to know capacity, how the array is reallocated, or internal indices; it only observes valid elements in the order published by the collection.
