# Testing Empty, Single-Element, and Multi-Element Collections

*Chapter: Contract and Edge-Case Testing*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern lets client code traverse elements sequentially without knowing the underlying storage structure. An iterator may work properly for ordinary lists yet still contain bugs in edge cases: an empty collection, a single-element collection, or multiple consecutive elements.

Testing these three scenarios verifies the core contract of `Iterator<E>`: `hasNext()` accurately reflects whether reading can continue, `next()` returns the right element and advances traversal state, and when exhausted, `next()` throws `NoSuchElementException`. This lesson also presents how to test ordering, multiple traversals, the optional removal operation, and how to avoid assertions that depend on implementation details.

The test snippets use JUnit 5. Some examples use `List.of(...)`, supported since Java 9; if the project uses Java 8, you can substitute `Arrays.asList(...)` or `Collections.singletonList(...)` as appropriate.

## 1. Identifying the Contract to Test

Before writing tests, define the observable behavior from the client's perspective. For `Iterator<E>`, the core rules include:

- `hasNext()` returns `true` when elements remain to be read and `false` when exhausted.
- Calling `hasNext()` multiple times must not cause the iterator to consume elements or advance the cursor.
- `next()` returns the next element and transitions traversal state to the following element.
- When no elements remain, calling `next()` must throw `NoSuchElementException`.
- An iterator returns elements in the order promised by the data source. The `Iterator` interface does not sort data on its own.
- `remove()` is an optional operation; removal capability and state rules must be tested according to the implementation's contract.

With an ordered source such as `ArrayList`, we can compare the entire actual sequence of elements against the expected sequence. With a source that does not guarantee order such as `HashSet`, tests must not require a specific order.

## 2. Testing an Empty Collection

An empty collection is the first edge case. The iterator must still be created successfully, but no element can be read from it.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class EmptyIteratorTest {
    @Test
    void emptySourceHasNoNextElement() {
        Iterator<String> cursor = Collections.<String>emptyList().iterator();

        assertNotNull(cursor);
        assertFalse(cursor.hasNext());
        assertFalse(cursor.hasNext()); // verify it does not mutate state
        assertThrows(NoSuchElementException.class, cursor::next);
        assertFalse(cursor.hasNext());
    }
}
```

The test verifies four things: `iterator()` returns a valid iterator, `hasNext()` is always `false`, repeated `hasNext()` calls do not produce an element, and `next()` signals exhaustion with the right exception type.

You should not assert on the message of `NoSuchElementException` if the API does not commit to the message content. The exception type and exhaustion behavior are the parts of the contract to verify.

## 3. Testing a Collection with Exactly One Element

With one element, the iterator must transition from having an element to the exhausted state after exactly one `next()` call.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class SingleElementIteratorTest {
    @Test
    void returnsTheOnlyElementExactlyOnce() {
        Iterator<String> cursor = Collections.singletonList("only").iterator();

        assertTrue(cursor.hasNext());
        assertTrue(cursor.hasNext()); // repeated call does not consume element

        assertEquals("only", cursor.next());

        assertFalse(cursor.hasNext());
        assertFalse(cursor.hasNext());
        assertThrows(NoSuchElementException.class, cursor::next);
    }
}
```

This case often catches bugs in custom iterators, such as `hasNext()` using `index < size - 1` which skips the last element. Another bug is `next()` failing to update state, resulting in returning the same element multiple times.

Check both before and after reading. Checking only that `next()` returns the right value is not enough to prove the iterator handles the exhausted state properly.

## 4. Testing a Collection with Multiple Elements

With multiple elements, tests need to verify no elements are skipped, none are unintentionally repeated, and the committed order is preserved. You can collect all results into a list and compare it against the expected list.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class MultipleElementIteratorTest {
    @Test
    void visitsEveryElementInListOrder() {
        List<Integer> source = Arrays.asList(10, 20, 30, 40);
        Iterator<Integer> cursor = source.iterator();
        List<Integer> actual = new ArrayList<>();

        while (cursor.hasNext()) {
            assertTrue(cursor.hasNext());
            actual.add(cursor.next());
        }

        assertEquals(Arrays.asList(10, 20, 30, 40), actual);
        assertFalse(cursor.hasNext());
    }
}
```

Comparing the full result list detects several bugs at once:

- The first or last element is not returned.
- An element is returned twice.
- The iterator advances by more than one position after each `next()`.
- Traversal order does not match the `List` contract.

If you only count the number of `next()` calls, a test can miss a case where one element is repeated while another is skipped. Comparing the actual sequence of values is stricter.

## 5. Separating Reading from Checking `hasNext`

`hasNext()` is responsible for checking whether reading can continue, not consuming elements. A custom iterator can have a bug if each `hasNext()` call increments an index or polls an element from a queue.

Example of a dedicated test for `hasNext()` stability:

```java
@Test
void repeatedHasNextDoesNotSkipElements() {
    Iterator<String> cursor = Arrays.asList("A", "B").iterator();

    assertTrue(cursor.hasNext());
    assertTrue(cursor.hasNext());
    assertTrue(cursor.hasNext());
    assertEquals("A", cursor.next());

    assertTrue(cursor.hasNext());
    assertTrue(cursor.hasNext());
    assertEquals("B", cursor.next());

    assertFalse(cursor.hasNext());
}
```

This test intentionally calls `hasNext()` multiple times before each `next()`. If the iterator consumes data inside `hasNext()`, the first or subsequent element will be skipped and the assertion will fail.

## 6. Testing Behavior After Exhaustion

The `Iterator` contract requires `next()` to throw `NoSuchElementException` when no elements remain. You should not check only once and conclude the iterator state is always valid. You can test repeatedly after exhaustion:

```java
@Test
void nextKeepsReportingExhaustion() {
    Iterator<Integer> cursor = Collections.singletonList(7).iterator();

    assertEquals(Integer.valueOf(7), cursor.next());
    assertFalse(cursor.hasNext());
    assertThrows(NoSuchElementException.class, cursor::next);
    assertFalse(cursor.hasNext());
    assertThrows(NoSuchElementException.class, cursor::next);
}
```

An exhausted iterator does not rewind to the beginning on its own. If a new traversal is needed, the client requests a new iterator from the `Iterable` or collection according to the data source's contract.

## 7. Testing That `Iterable` Creates Fresh Traversals

For a collection or `Iterable` designed to support multiple independent traversals, each call to `iterator()` needs to create a fresh traversal state. You can check this with two iterators created from the same source:

```java
@Test
void separateIteratorsStartTheirOwnTraversal() {
    Iterable<String> source = () -> Arrays.asList("first", "second").iterator();

    Iterator<String> first = source.iterator();
    Iterator<String> second = source.iterator();

    assertEquals("first", first.next());
    assertEquals("first", second.next());
    assertEquals("second", first.next());
    assertEquals("second", second.next());
}
```

In this example, the lambda returns a new iterator each time it is called. Advancing `first` does not advance `second`. When testing a custom `Iterable`, only require independence if that class's contract promises support for multiple independent traversals; some one-shot data sources may have a different policy and must document it clearly.

## 8. Testing Order According to the Source's Contract

An iterator returns elements in the order declared by the collection. Therefore, the same `Iterator<E>` interface type can have different ordering guarantees:

| Source | Appropriate testing approach |
|---|---|
| `ArrayList` | Compare exact list of elements in index order |
| `LinkedHashSet` | Compare encounter order per the insertion/linked contract |
| `TreeSet` | Compare according to natural order or `Comparator` |
| `EnumSet` | Compare according to enum declaration order |
| `HashSet` | Check the set of elements without requiring a specific order |

For example, an ordering test for `LinkedHashSet`:

```java
@Test
void linkedHashSetPreservesEncounterOrder() {
    Set<String> source = new LinkedHashSet<>();
    source.add("red");
    source.add("blue");
    source.add("green");

    List<String> actual = new ArrayList<>();
    source.iterator().forEachRemaining(actual::add);

    assertEquals(Arrays.asList("red", "blue", "green"), actual);
}
```

With `HashSet`, compare by content independently of order:

```java
@Test
void hashSetContainsExpectedElementsWithoutOrderAssumption() {
    Set<String> source = new HashSet<>(
        Arrays.asList("red", "blue", "green")
    );

    assertEquals(
        new HashSet<>(Arrays.asList("red", "blue", "green")),
        source
    );
}
```

Do not convert `HashSet` results into a `List` and compare against a fixed order. Doing so makes the test depend on an order the API does not guarantee and can fail when the environment or data changes.

## 9. Testing Duplicate Elements and `null`

An iterator does not deduplicate elements on its own. If the source is a `List`, repeated values must be returned according to their exact occurrence count and order in the list:

```java
@Test
void listIteratorPreservesDuplicateValues() {
    List<String> source = Arrays.asList("A", "B", "A");
    List<String> actual = new ArrayList<>();
    source.iterator().forEachRemaining(actual::add);

    assertEquals(Arrays.asList("A", "B", "A"), actual);
}
```

Whether `null` is allowed depends on the collection. `ArrayList` allows `null`, whereas `List.of(...)` does not. If the source's API allows `null`, verify that the iterator returns `null` as a normal element and still advances state properly:

```java
@Test
void iteratorCanReturnNullWhenSourceAllowsIt() {
    List<String> source = new ArrayList<>();
    source.add(null);

    Iterator<String> cursor = source.iterator();
    assertTrue(cursor.hasNext());
    assertNull(cursor.next());
    assertFalse(cursor.hasNext());
}
```

Do not use `null` to signify "end of elements" in an iterator if the source can contain `null`. Exhaustion is represented by `hasNext()` and `NoSuchElementException` from `next()`.

## 10. Testing `remove` by State and Capability

`Iterator.remove()` is an optional operation. When supported, it removes the element most recently returned by `next()`. Several states need checking:

- Calling `remove()` before the first `next()` must throw `IllegalStateException`.
- After a `next()` call, calling `remove()` removes the element just returned.
- Calling `remove()` twice in a row without a new `next()` must throw `IllegalStateException`.
- If the source does not support modification, `remove()` throws `UnsupportedOperationException`.

Example with `ArrayList` supporting removal:

```java
@Test
void removeDeletesTheLastReturnedElement() {
    List<String> source = new ArrayList<>(Arrays.asList("remove", "keep"));
    Iterator<String> cursor = source.iterator();

    assertThrows(IllegalStateException.class, cursor::remove);
    assertEquals("remove", cursor.next());
    cursor.remove();
    assertEquals(Arrays.asList("keep"), source);
    assertThrows(IllegalStateException.class, cursor::remove);
    assertEquals("keep", cursor.next());
}
```

Example with an unmodifiable list:

```java
@Test
void removeIsUnsupportedForUnmodifiableList() {
    List<String> source = Collections.unmodifiableList(
        new ArrayList<>(Collections.singletonList("fixed"))
    );
    Iterator<String> cursor = source.iterator();

    assertEquals("fixed", cursor.next());
    assertThrows(UnsupportedOperationException.class, cursor::remove);
}
```

You should not write a generic test for every `Iterator` that assumes `remove()` always works. First, determine whether the API commits to supporting removal.

## 11. A Reusable Contract Test Suite

If there are multiple collections that need testing for the same traversal behavior, you can write a helper taking an `Iterable<T>` and the expected element sequence. The following helper tests full source traversal, `hasNext()` stability, and post-exhaustion behavior:

```java
static <T> void assertIteratorSequence(
        Iterable<T> source,
        List<T> expected) {
    Iterator<T> cursor = source.iterator();
    List<T> actual = new ArrayList<>();

    while (cursor.hasNext()) {
        assertTrue(cursor.hasNext());
        actual.add(cursor.next());
    }

    assertEquals(expected, actual);
    assertFalse(cursor.hasNext());
    assertThrows(NoSuchElementException.class, cursor::next);
}
```

Using the helper for the three cases:

```java
@Test
void contractForEmptySingleAndMultipleSources() {
    assertIteratorSequence(Collections.<String>emptyList(), Collections.emptyList());
    assertIteratorSequence(Collections.singletonList("one"), Collections.singletonList("one"));
    assertIteratorSequence(
        Arrays.asList("one", "two", "three"),
        Arrays.asList("one", "two", "three")
    );
}
```

This helper suits sources with deterministic order. For `HashSet`, use a set-checking helper or pass an expected sequence determined according to the source's exact contract, rather than assuming an order.

## 12. Avoiding Assertions That Make Tests Fragile

A good iterator test focuses on public behavior. Avoid the following checks if the API does not guarantee them:

- Do not assert that a `HashSet` iterator returns elements in a specific order.
- Do not inspect internal iterator class names or the `modCount` field.
- Do not require every iterator to support `remove()`.
- Do not require `ConcurrentModificationException` to appear in every collection-modification scenario; fail-fast is best-effort only.
- Do not assert exception messages if the API documentation does not specify that message.
- Do not reuse an already exhausted iterator for another test; create a new iterator so each test has a clear initial state.

For concurrent collections, test according to their own policy: weakly consistent does not promise an atomic snapshot, and snapshot does not reflect updates made after iterator creation. Those tests should be separated from the basic test suite for standard collections.

## 13. Edge-Case Matrix

| Scenario | `hasNext()` | `next()` | Key assertion |
|---|---|---|---|
| Empty | `false` from the start | Throws `NoSuchElementException` | Repeated `hasNext()` remains `false` |
| Single element, before reading | `true` | Returns the exact single element | Repeated `hasNext()` does not consume the element |
| Single element, after reading | `false` | Throws `NoSuchElementException` | Element is returned only once |
| Multiple elements | `true` up to the last element | Returns each element in source order | No skipping, no duplication, matches committed order |
| Exhausted | `false` | Throws `NoSuchElementException` | Exhausted state continues to hold |
| Source with duplicate values | Per remaining element count | Returns each occurrence | No unintended deduplication outside source contract |
| Source allowing `null` | `true` if `null` lies ahead | May return `null` | Do not confuse `null` with exhaustion |
| `remove()` called in invalid state | Does not govern this behavior | Depends on prior state | `IllegalStateException` or `UnsupportedOperationException` per contract |

## Conclusion

Testing empty, single-element, and multi-element collections verifies the core of the Iterator contract: accurate `hasNext()` state, `next()` returning each element properly, and throwing `NoSuchElementException` when exhausted. Compare the full result sequence when the source has deterministic order, check membership when order is not guaranteed, and separate optional behaviors such as `remove()`. A test suite anchored to the public contract catches edge-case bugs without depending on collection implementation details.
