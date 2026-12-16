# Testing Removing the First, Middle, and Last Elements Without Skipping or Repeating Elements

When an iterator allows removing elements during traversal, removal must coordinate properly with the current traversal position. A common bug is removing an element from a list while still incrementing the index as before; the subsequent element shifts into the removed slot and gets skipped. Another bug is modifying the collection directly inside a loop using an iterator, causing the iterator to go out of sync with the source and potentially throw `ConcurrentModificationException`.

In the Iterator pattern, client code only needs to call `hasNext()`, `next()`, and the removal operation supported by the iterator. To test removal at the beginning, middle, and end, you must observe two outcomes simultaneously: every original element was returned by the iterator exactly once in the right order, and the final collection retains only the expected elements. Checking only the final size is insufficient because one element might be skipped while another is returned twice.

## Contract of `Iterator.remove()`

`Iterator.remove()` removes the last element that the iterator returned via `next()`. This is an optional operation: an implementation that does not support removal may throw `UnsupportedOperationException`. For iterators that support removal, the following state rules must be maintained:

- `next()` must be called before calling `remove()`.
- After a successful `remove()`, `next()` must be called again before `remove()` can be called again.
- A single `remove()` call removes only the most recently returned element, not the next element.
- If no elements remain, `next()` throws `NoSuchElementException`.

With `ArrayList`, `next()` returns the element at the current position and advances the cursor. When `remove()` deletes the just-returned element, the implementation adjusts the cursor so that the subsequent element remains the next one to read. Calling code does not have to decrement indices or shift the cursor manually.

## Safe Traversal-and-Removal Pattern

When the removal condition is determined from the element just read, use the iterator itself to perform removal:

```java
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

static <E> void removeMatching(
        List<E> values,
        Predicate<? super E> shouldRemove) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(shouldRemove, "shouldRemove");

    Iterator<E> iterator = values.iterator();
    while (iterator.hasNext()) {
        E value = iterator.next();
        if (shouldRemove.test(value)) {
            iterator.remove();
        }
    }
}
```

The loop advances only via `next()`. If the current element should be removed, `iterator.remove()` updates the traversal state according to the iterator contract. Example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> tasks = new ArrayList<>(List.of(
        "draft", "obsolete", "review", "obsolete", "publish"));

removeMatching(tasks, task -> task.equals("obsolete"));

System.out.println(tasks); // [draft, review, publish]
```

The two elements to remove sit adjacent to elements that remain. The loop still reads `draft`, `obsolete`, `review`, `obsolete`, `publish` in sequence; after traversal, both `obsolete` elements have been removed and the order of remaining elements is preserved.

If the collection can contain equal values, `Iterator.remove()` still removes the exact position just returned. This differs from calling `collection.remove(value)`, which usually removes the first element matching that value. When testing objects with duplicate content, attach unique IDs to identify precisely which element was read and removed.

## Why Direct Removal by Index Easily Skips Elements

The following code has a bug when removing an element from an `ArrayList`:

```java
for (int index = 0; index < values.size(); index++) {
    if (shouldRemove(values.get(index))) {
        values.remove(index);
    }
}
```

Suppose the initial list is `[A, B, C, D]` and `B` needs to be removed. After removing at index `1`, the list becomes `[A, C, D]`; `C` shifts from index `2` to `1`. The loop still increments `index` to `2`, so `C` is never inspected. This bug is especially prone to occur when removing two consecutive elements.

One fix for an index-based loop is to decrement the index after removal or traverse backward from the end. However, if the goal is to test the Iterator contract, the direct and more readable approach is using `Iterator.remove()`. For lists, `ListIterator` also supports removing the element just returned via `next()` or `previous()`.

Do not replace the above operation with calling `values.remove(value)` inside a `for-each` loop:

```java
for (String value : values) {
    if (shouldRemove(value)) {
        values.remove(value); // modifies collection outside iterator
    }
}
```

The `for-each` loop uses an iterator under the hood. Structurally modifying an `ArrayList` directly while that iterator is active can cause the iterator to detect the change and throw `ConcurrentModificationException`. Using the active iterator to call `remove()` keeps the removal tied to the exact element just read.

## Testing First, Middle, and Last Positions Separately

A good test must verify both traversal history and the final collection state. The example below uses JUnit 5 and elements with distinct values to easily detect omissions or repetitions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

class IteratorRemovalTest {
    private static final List<String> ORIGINAL =
            List.of("A", "B", "C", "D", "E");

    private static void assertRemovalAt(
            int removeIndex,
            List<String> expectedRemaining) {
        List<String> values = new ArrayList<>(ORIGINAL);
        List<String> visited = new ArrayList<>();
        Iterator<String> iterator = values.iterator();
        int index = 0;

        while (iterator.hasNext()) {
            String value = iterator.next();
            visited.add(value);

            if (index == removeIndex) {
                iterator.remove();
            }
            index++;
        }

        assertEquals(ORIGINAL, visited,
                "each original element must be read exactly once");
        assertEquals(expectedRemaining, values,
                "collection must retain exact non-removed elements");
    }

    @Test
    void removesFirstElementWithoutSkippingSecond() {
        assertRemovalAt(0, List.of("B", "C", "D", "E"));
    }

    @Test
    void removesMiddleElementWithoutSkippingFollowingElement() {
        assertRemovalAt(2, List.of("A", "B", "D", "E"));
    }

    @Test
    void removesLastElementAfterVisitingAllPreviousElements() {
        assertRemovalAt(4, List.of("A", "B", "C", "D"));
    }
}
```

The three cases use the same initial list while removing at three different positions:

| Case | Removed element | Remaining collection | What to catch |
|---|---|---|---|
| First | `A` | `[B, C, D, E]` | `B` is not skipped after removing the first element |
| Middle | `C` | `[A, B, D, E]` | `D` is still read right after removing the middle element |
| Last | `E` | `[A, B, C, D]` | All preceding elements are visited and traversal ends in the right state |

Asserting `visited` equals `ORIGINAL` checks the observable order and count of `next()` calls. Asserting the remaining collection checks the effect of removal. The two assertions complement each other: if you only compare the final collection, a loop that skipped `D` might still produce a final result that looks right in some scenarios.

## Testing Consecutive Element Removal

Removing adjacent elements is a scenario likely to expose post-removal index-increment bugs. Add a case where the removal condition matches a contiguous slice:

```java
@Test
void removesAdjacentElementsWithoutSkippingOrRepeating() {
    List<Integer> original = List.of(1, 2, 3, 4, 5, 6);
    List<Integer> values = new ArrayList<>(original);
    List<Integer> visited = new ArrayList<>();
    Iterator<Integer> iterator = values.iterator();

    while (iterator.hasNext()) {
        int value = iterator.next();
        visited.add(value);
        if (value >= 2 && value <= 5) {
            iterator.remove();
        }
    }

    assertEquals(original, visited);
    assertEquals(List.of(1, 6), values);
}
```

The expected result is that the iterator read all of `1, 2, 3, 4, 5, 6`, while the collection contains only `1, 6`. This case proves the iterator continues properly across multiple consecutive removals, even as subsequent elements repeatedly shift into the just-removed slot.

## Testing State Before and After `remove()`

Beyond removal position, check calling `remove()` at the right times. With an iterator that supports removal like `ArrayList`'s iterator, you can verify:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

@Test
void removeRequiresANewNextCallBetweenRemovals() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    Iterator<String> iterator = values.iterator();

    assertThrows(IllegalStateException.class, iterator::remove);

    assertEquals("A", iterator.next());
    iterator.remove();
    assertThrows(IllegalStateException.class, iterator::remove);

    assertEquals("B", iterator.next());
    iterator.remove();

    assertEquals(List.of(), values);
}
```

The first call fails because `next()` has not been called yet. After removing `A`, calling `remove()` again also fails because there is no new `next()` call. When `next()` returns `B`, the iterator allows removal again. These exceptions confirm that iterator state is managed properly, not errors to catch and ignore in production loops.

Not every iterator supports removal. If testing a custom implementation, first determine its contract: if supported, test the state rules above; if unsupported, test for `UnsupportedOperationException` per design. Do not write a generic test forcing every `Iterator` to support removal.

## Testing Empty Source, No Removal, and Duplicate Elements

Additional cases help guard behavior as data varies:

- **Empty source:** `hasNext()` returns `false`; `next()` throws `NoSuchElementException`. No elements are recorded in `visited`.
- **No elements match condition:** the iterator reads the entire source, the final collection equals the initial collection, and no `remove()` calls occur.
- **All elements match condition:** the iterator reads each element once and the collection becomes empty.
- **Equal elements:** use objects with distinct IDs to verify which occurrence was read and removed; do not rely solely on display strings or `equals()`.
- **Single element:** remove that element, verify it was read once and the collection becomes empty; the loop terminates normally.

With a source having duplicate elements, such as `Item(id=10, name="same")` and `Item(id=11, name="same")`, the `visited` list should store IDs. When the iterator returns the object with ID `11`, `remove()` must remove that exact occurrence, even if another object with the same `name` precedes it. This tests the position of the returned element rather than value equality alone.

## `ListIterator` and Removal During Bidirectional Traversal

`ListIterator<E>` extends list traversal with `next()` and `previous()`. `remove()` deletes the element most recently returned by either of those methods. After removal, the iterator adjusts position so the next call continues in the proper traversal direction. If the application supports both directions, test removal after `next()` and removal after `previous()` separately.

Example removing the last element while traversing backward:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> values = new ArrayList<>(List.of("A", "B", "C"));
ListIterator<String> iterator = values.listIterator(values.size());

String last = iterator.previous(); // C
iterator.remove();

// values is [A, B]; next element in reverse direction is B.
assertEquals("B", iterator.previous());
```

Tests must verify both the final collection and the next element returned after removal. Do not assume the cursor index stays unchanged after removal; cursor adjustment depends on the last traversal direction and is governed by the `ListIterator` contract.

## `ConcurrentModificationException` and Limits of Fail-Fast Testing

For fail-fast collections like `ArrayList`, the iterator may throw `ConcurrentModificationException` when collection structure is modified outside the iterator during traversal. This is a usage-bug detection mechanism, not a synchronization lock. Fail-fast behavior is best-effort only; programs must not rely on the exception reliably occurring in every scenario or every implementation.

Consequently, primary tests for removal during traversal should use `iterator.remove()` and verify both order and final content. You can have separate tests to document fail-fast behavior of a specific collection when external code modifies structure, but do not use those tests to prove a removal algorithm is correct. If multiple threads actually need to mutate the same source, choose a proper synchronization mechanism or a collection with an appropriate concurrency contract.

## Checklist When Writing Tests

Before considering removal during traversal fully tested, verify:

1. Separately test removing the first, middle, and last elements of traversal.
2. Record every element returned by `next()` and compare against the initial sequence to catch omissions, wrong order, or duplicates.
3. Compare the final collection against the expected list of elements.
4. Include consecutive-element removal and zero-element removal cases.
5. Check empty source, single element, and removing all elements.
6. Check rules for calling `remove()` before `next()` and twice in a row if the implementation supports removal.
7. Use unique IDs when data contains duplicate elements.
8. Do not modify the collection directly outside the iterator inside a loop testing `Iterator.remove()`.

A valuable test must demonstrate both the elements read and the elements remaining after removal. When both conditions hold at the start, middle, end, and across adjacent elements, we have clear evidence that removal does not cause the iterator to skip or repeat elements.
