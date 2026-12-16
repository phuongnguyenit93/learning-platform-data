# Testing Nulls, Duplicate Elements, and Both Ends of a Collection

A good iterator test does more than verify that ordinary elements are returned in the right order. It also needs to test values prone to mishandling such as **null**, elements with equal values, and boundary positions of the data source: before the first element, after the last element, an empty collection, or a collection with only one element.

These cases help catch common bugs in custom iterators: using `null` as an end-of-data sentinel, skipping duplicate elements, returning the wrong last element, or failing to throw an exception when exhausted. However, expected outcomes must be based on the specific collection's contract. **List** can hold multiple duplicate elements and multiple `null` values; **Set** removes duplicates according to its equality rules; some collections like **ArrayDeque** do not allow `null`.

This lesson builds a test suite aligned with the **Iterator<E>** contract, distinguishes `null` and duplicate policies across collections, and checks both ends of a list using **Iterator** and **ListIterator**.

## 1. Define the Contract Before Writing Tests

A unidirectional forward iterator provides two core operations:

- **hasNext()** indicates whether an element remains to be retrieved.
- **next()** returns the next element and advances traversal state.

If no element remains, **next()** must throw **NoSuchElementException**. A `null` return value must not be used to signal that the iterator is exhausted, because `null` can be a valid element of the collection.

For an ordered source with n elements, a correct traversal must return all n elements in the order defined by the source. This includes `null` elements and repeated occurrences. An iterator does not deduplicate elements on its own; that policy belongs to the collection.

A test suite should check at least:

1. `null` elements are returned as data if the source permits `null`.
2. Equal elements are still returned the full number of times if the source type permits duplicates.
3. The first and last elements are neither skipped nor erroneously repeated.
4. An empty collection has no next element; calling **next()** must throw an exception.
5. A single-element collection has exactly one successful retrieval.
6. After full traversal, **hasNext()** always returns `false` and **next()** throws **NoSuchElementException**.

## 2. Testing Nulls: Distinguishing a Null Element from Exhaustion

### 2.1. Null Can Be a Normal Element

**ArrayList** and **LinkedList** allow storing multiple `null` values. For these collections, the iterator must return `null` at the exact position of that element:

~~~java
List<String> values = Arrays.asList(null, "An", null, "Binh");
Iterator<String> iterator = values.iterator();

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

The output has four retrievals: `null`, `An`, `null`, `Binh`. After the fourth retrieval, **hasNext()** returns `false`. If an iterator used `null` as a sentinel for exhaustion, the two valid `null` elements would be mistaken for an early end.

The safe rule is to use **hasNext()** to determine whether elements remain. The return value of **next()** may be `null` if the collection allows it.

### 2.2. Null Policy Depends on Collection Type

| Collection | Allows `null`? | Duplicate element policy |
|---|---|---|
| **ArrayList** | Yes, multiple `null` elements | Preserves every occurrence |
| **LinkedList** | Yes, multiple `null` elements | Preserves every occurrence |
| **LinkedHashSet** | Yes, at most one `null` | Eliminates duplicates per `equals`/`hashCode` |
| **HashSet** | Yes, at most one `null` | Eliminates duplicates per `equals`/`hashCode` |
| **ArrayDeque** | No | Allows duplicate elements |
| **List.of(...)** (Java 9+) | No | Allows duplicate elements, unmodifiable list |

Do not write a generic test requiring every **Iterable** to accept `null`. For example, **ArrayDeque.add(null)** throws **NullPointerException**. **List.of((String) null)** also throws **NullPointerException**. This is collection policy, not an iterator contract violation.

### 2.3. Null Element vs. Null Source

Two cases must be distinguished:

- A valid collection containing a `null` element: the iterator can return `null`.
- The collection or **Iterable** reference itself is `null`: there is no iterator to obtain; calling **iterator()** on a `null` reference causes **NullPointerException**.

If an API accepts **Iterable<T>**, clearly specify whether it accepts a `null` source reference. Typically, an API can reject a `null` source right at the boundary with **Objects.requireNonNull(source)**, while still permitting `null` elements if the collection supports them.

## 3. Testing Duplicate Elements: List Keeps, Set Eliminates

### 3.1. A List Iterator Must Preserve All Occurrences

A **List** can hold multiple equal elements. The iterator needs to return each position, even when two elements have the same value:

~~~java
List<String> names = Arrays.asList("An", "Binh", "An");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// An
// Binh
// An
~~~

If the iterator used a temporary **Set** to deduplicate, it would alter the semantics of **List** and drop a valid occurrence. An iterator is only responsible for traversing data according to the source's contract.

### 3.2. Distinguishing Value Equality from Same Object Identity

Two elements can be **equals()** yet be two distinct objects. If a problem needs to verify that the iterator preserves the exact reference at each position, check both value and identity:

~~~java
String first = new String("An");
String second = new String("An");
List<String> values = Arrays.asList(first, second);

Iterator<String> iterator = values.iterator();
String actualFirst = iterator.next();
String actualSecond = iterator.next();

assertEquals(actualFirst, actualSecond);
assertNotSame(actualFirst, actualSecond);
assertSame(first, actualFirst);
assertSame(second, actualSecond);
~~~

**assertEquals()** checks value equality via **equals()**; **assertSame()** checks whether two references point to the same object. For an iterator returning the exact elements stored in the collection, two distinct yet equal elements must still be returned with the right reference at the right position.

### 3.3. Set Has a Different Contract from List

**Set** does not keep multiple duplicate elements by definition. When adding a value equal to an existing element, the add operation does not create a new occurrence. Therefore, iterator tests for **Set** should verify the element count against the actual contents of the set, without expecting duplicate additions to repeat.

When deterministic ordering is needed in tests, use **LinkedHashSet** instead of **HashSet**:

~~~java
Set<String> names = new LinkedHashSet<>();
names.add("An");
names.add("Binh");
names.add("An"); // Does not create a third element

System.out.println(names); // [An, Binh]
~~~

**HashSet** does not commit to a stable iteration order. A test comparing a specific order of **HashSet** may expect something the contract does not guarantee. If you only need to verify the set of values, compare with set semantics or use a collection with explicit ordering.

## 4. Testing Both Ends of a Collection

### 4.1. Empty Collection

With an empty collection, the iterator has no elements:

~~~java
Iterator<String> iterator = Collections.<String>emptyList().iterator();

assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

This test verifies the iterator does not return a fake `null` to indicate end of data. It must signal exhaustion via **hasNext()** and throw **NoSuchElementException** if the caller still invokes **next()**.

### 4.2. Single-Element Collection

A single-element collection is an important edge case because the first and last element are the exact same element:

~~~java
Iterator<String> iterator = Collections.singletonList("only").iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext()); // Calling again does not advance cursor
assertEquals("only", iterator.next());
assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

Calling **hasNext()** multiple times must not consume the element. Only **next()** advances traversal state.

### 4.3. First and Last Elements of a List

For **List**, element order is defined by index. Tests need to verify the first element at index `0` and the last element at index `size() - 1`:

~~~java
List<String> values = Arrays.asList("first", "middle", "last");

Iterator<String> forward = values.iterator();
assertEquals("first", forward.next());

ListIterator<String> fromEnd = values.listIterator(values.size());
assertEquals("last", fromEnd.previous());
~~~

With **ListIterator**, position **list.size()** is the gap after the last element. At this position, **hasNext()** is `false` and **hasPrevious()** is `true` if the list is non-empty. **previous()** retrieves the last element and moves the cursor before that element.

### 4.4. Moving Forward Then Reversing Direction

Another useful test checks reversing direction at the same position:

~~~java
List<String> values = Arrays.asList("first", "middle", "last");
ListIterator<String> iterator = values.listIterator(1);

assertEquals("middle", iterator.next());
assertEquals("middle", iterator.previous());
assertEquals("middle", iterator.next());
~~~

After **next()** returns the element to the right of the cursor, the cursor sits after that element. Calling **previous()** immediately returns the exact element just retrieved. Afterward, **next()** returns that element again. This test catches off-by-one cursor update bugs.

## 5. Complete JUnit 5 Test Suite

The following tests use **ArrayList**, **LinkedHashSet**, and **ListIterator** to check source policies alongside the traversal contract. The same structure can be applied to the module's custom iterators.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.ListIterator;
import java.util.NoSuchElementException;
import java.util.Set;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IteratorNullDuplicateBoundaryTest {
    private static <T> List<T> drain(Iterator<T> iterator) {
        List<T> result = new ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }

    @Test
    void listIteratorPreservesNullElements() {
        List<String> values = Arrays.asList(null, "An", null, "Binh");

        assertEquals(Arrays.asList(null, "An", null, "Binh"),
                drain(values.iterator()));
    }

    @Test
    void listIteratorPreservesEqualElementsAndTheirReferences() {
        String first = new String("An");
        String second = new String("An");
        List<String> values = Arrays.asList(first, second, first);

        List<String> actual = drain(values.iterator());

        assertEquals(Arrays.asList("An", "An", "An"), actual);
        assertSame(first, actual.get(0));
        assertSame(second, actual.get(1));
        assertSame(first, actual.get(2));
    }

    @Test
    void linkedHashSetCollapsesDuplicatesAndKeepsOneNull() {
        Set<String> values = new LinkedHashSet<>();

        assertTrue(values.add(null));
        assertFalse(values.add(null));
        assertTrue(values.add("An"));
        assertFalse(values.add(new String("An")));

        assertEquals(Arrays.asList(null, "An"), drain(values.iterator()));
    }

    @Test
    void collectionNullPoliciesAreNotTheSame() {
        Deque<String> deque = new ArrayDeque<>();
        deque.add("An");
        deque.add("An"); // Deque allows duplicates

        assertEquals(Arrays.asList("An", "An"), drain(deque.iterator()));
        assertThrows(NullPointerException.class, () -> deque.add(null));
        assertThrows(NullPointerException.class, () -> List.of((String) null));
    }

    @Test
    void emptyIteratorReportsNoElementAndNextThrows() {
        Iterator<String> iterator = Collections.<String>emptyList().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void singletonIteratorReturnsExactlyOneElement() {
        Iterator<String> iterator = Collections.singletonList("only").iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void forwardAndReverseIterationReachBothEnds() {
        List<String> values = Arrays.asList("first", "middle", "last");

        Iterator<String> forward = values.iterator();
        assertEquals("first", forward.next());

        ListIterator<String> fromEnd = values.listIterator(values.size());
        assertFalse(fromEnd.hasNext());
        assertTrue(fromEnd.hasPrevious());
        assertEquals("last", fromEnd.previous());
        assertEquals(2, fromEnd.nextIndex());
    }

    @Test
    void listIteratorCanMoveAcrossTheSameElementInBothDirections() {
        List<String> values = Arrays.asList("first", "middle", "last");
        ListIterator<String> iterator = values.listIterator(1);

        assertEquals("middle", iterator.next());
        assertEquals("middle", iterator.previous());
        assertEquals("middle", iterator.next());
    }
}
~~~

**List.of()** was introduced in Java 9. If the project uses Java 8, omit the assertion for **List.of()** or run that test check under a Java 9+ compatible profile.

## 6. Common Mistakes When Writing Tests

| Incorrect testing approach | Why it is wrong | Correct testing approach |
|---|---|---|
| Treating **next() == null** as end of data | `null` can be a valid element | Check **hasNext()** and require **NoSuchElementException** after the last element |
| Expecting **ArrayList** to remove duplicates | List preserves occurrences by position | Compare the full element count and exact order |
| Expecting **Set** to return duplicate additions | Set does not store duplicate elements per `equals`/`hashCode` | Verify the Set's deduplication policy |
| Asserting every collection permits `null` | Some collections reject `null` | Check the policy of the specific implementation |
| Checking a specific order on **HashSet** | `HashSet` does not commit to stable iteration order | Use `List` or `LinkedHashSet` when order is part of the test |
| Only testing multi-element collections | Misses bugs in empty or single-element states | Add empty, singleton, first, and last tests |
| Calling **hasNext()** only once | Does not catch `hasNext()` accidentally advancing the cursor | Call multiple times before `next()` and verify the element is unchanged |

## 7. Applying to Custom Iterators

When writing a custom iterator for a data structure, test cases by category:

1. **Data:** `null` elements, equal elements, same-reference elements, first and last elements.
2. **State:** newly created iterator, one element remaining, exhausted, calling **hasNext()** multiple times.
3. **Exceptions:** calling **next()** after exhaustion must throw **NoSuchElementException**; unsupported optional operations must throw **UnsupportedOperationException**.
4. **Order:** ordered sources must return elements in the exact order; sources that do not guarantee order must not be tested against an accidental order.
5. **Collection policy:** do not impose **List** `null` or duplicate rules onto **Set**, or vice versa.

For sources supporting bidirectional traversal, add tests for **previous()** at the start, **next()** at the end, and moving forward then backward across the same element. For sources supporting only unidirectional traversal, focus on **hasNext()**, **next()**, and the exhausted state.

## 8. Key Takeaways

- `null` can be data; iterator exhaustion is determined by **hasNext()**.
- **List** preserves duplicate elements and `null` occurrences if the implementation permits them.
- **Set** removes duplicate elements according to its contract; do not assume a `Set` is ordered.
- Empty collections and single-element collections are two mandatory boundary cases that should have tests.
- The first element has index `0`; the last element of a `List` has index **size() - 1**.
- With **ListIterator**, position **size()** sits after the last element; calling **previous()** from there retrieves the last element.
- Once the iterator has no more elements, **next()** must throw **NoSuchElementException**.

Testing `null` values, duplicate elements, and both ends of a collection confirms that the iterator preserves the data source's semantics even in easily overlooked cases. When tests adhere closely to the contracts of **Iterable**, **Iterator**, **List**, and **Set**, we can catch cursor bugs and data-handling bugs without forcing an incorrect one-size-fits-all policy across every collection.
