# Iterating Over an Index Range and Defining Inclusive or Exclusive Bounds

When an iterator only needs to traverse a portion of a list, it is crucial to clearly define whether the start index and end index are included in the range. A single off-by-one error can skip the first or last element or access out of bounds.

Java commonly represents index ranges as **start-inclusive, end-exclusive**: `[fromInclusive, toExclusive)`. This convention works seamlessly with `List.subList(from, to)`, `String.substring(begin, end)`, and `IntStream.range(start, end)`. When designing custom iteration strategies, standardize the boundary convention, validate the range before creating an iterator, and test empty ranges as well as elements at both ends.

After this lesson, you will be able to:

- Distinguish a fully inclusive range from an end-exclusive range.
- Use the `[fromInclusive, toExclusive)` convention to safely iterate over a list slice.
- Convert an end-inclusive range to an end-exclusive range without boundary bugs.
- Use `ListIterator`, `subList()`, and `IntStream.range()` with their exact semantics.
- Handle empty ranges, single-element ranges, empty lists, and out-of-bounds indices.
- Write JUnit 5 tests for iteration strategy boundaries.

## 1. Two Common Boundary Conventions

An index range can follow one of two conventions:

- **Both ends inclusive**: `[start, endInclusive]`. Both the element at `start` and the element at `endInclusive` belong to the range.
- **Start inclusive, end exclusive**: `[start, endExclusive)`. The element at `start` belongs to the range, while the element at `endExclusive` does not.

Suppose a list has indices `0` through `4`:

```text
Index:       0       1       2       3       4
Element:    [A]     [B]     [C]     [D]     [E]

[1, 3]      -> B, C, D       (both 1 and 3 are included)
[1, 4)      -> B, C, D       (1, 2, 3 included; 4 excluded)
```

Both notations describe the same set of elements, but the meaning of the upper bound differs. Avoid generic variable names like `end` when readers cannot tell whether it is the last included index or the stopping position.

## 2. Why Half-Open Ranges `[start, end)` Are Convenient

The start-inclusive, end-exclusive convention offers several useful properties:

1. Range length is simple subtraction: `endExclusive - start`.
2. An empty range is naturally represented when `start == endExclusive`.
3. Two adjacent ranges do not overlap: `[0, 3)` and `[3, 6)`.
4. The upper bound can equal `size()`, allowing a range to end right after the last element.
5. This notation matches many standard Java APIs.

For example, in a five-element list, `[1, 4)` contains three elements at indices `1`, `2`, `3`. The length is `4 - 1 = 3`.

```text
List:             [ A ] [ B ] [ C ] [ D ] [ E ]
Index:              0     1     2     3     4
Range [1, 4):             <-----------)
Visited elements:         B     C     D
Stop position:                          ^  (4)
```

The stop position is a valid boundary, not necessarily the index of an element. For a list with `size() == 5`, an upper bound of `5` means stopping right after the element at index `4`.

## 3. Iterating a Range with an Index Loop

For an `ArrayList`, index access takes O(1) time, so an index loop is a direct way to traverse a slice:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung", "Ha");
int fromInclusive = 1;
int toExclusive = 4;

for (int index = fromInclusive; index < toExclusive; index++) {
    System.out.println(names.get(index));
}
// Binh
// Chi
// Dung
```

The condition must be `index < toExclusive`. Writing `index <= toExclusive` causes the loop to access an extra element at the upper bound and can exceed the list size when `toExclusive == size()`.

Before iterating, validate the range using this rule:

\[
0 \leq fromInclusive \leq toExclusive \leq size
\]

If this condition holds, every accessed index lies within `[0, size - 1]`. When `fromInclusive == toExclusive`, the loop does not execute and represents a valid empty range.

Do not use a `get(index)` loop for every `List` implementation without considering performance. For a `LinkedList`, each `get(index)` call may traverse from one end of the list through many nodes. Iterating over a slice with repeated `get()` calls can take O(n²) time in the worst case.

## 4. Iterating a Range with `ListIterator`

`ListIterator` allows starting at a given index and moving forward without calling `get(index)` for each element. For the range `[fromInclusive, toExclusive)`, create an iterator at `fromInclusive`, then fetch elements until `nextIndex()` reaches `toExclusive`:

```java
import java.util.List;
import java.util.ListIterator;
import java.util.Objects;
import java.util.function.Consumer;

static <E> void forEachRange(
        List<E> list,
        int fromInclusive,
        int toExclusive,
        Consumer<? super E> action) {

    Objects.requireNonNull(list, "list");
    Objects.requireNonNull(action, "action");

    if (fromInclusive < 0
            || fromInclusive > toExclusive
            || toExclusive > list.size()) {
        throw new IndexOutOfBoundsException(
            "Invalid range: [" + fromInclusive + ", " + toExclusive + ")"
        );
    }

    ListIterator<E> iterator = list.listIterator(fromInclusive);
    while (iterator.nextIndex() < toExclusive) {
        action.accept(iterator.next());
    }
}
```

Usage example:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi", "Dung", "Ha");
forEachRange(names, 1, 4, System.out::println);
// Binh
// Chi
// Dung
```

On each iteration, `nextIndex()` is the index that the next `next()` call will return. When it equals `toExclusive`, the iterator has finished the range. This approach works well for both `ArrayList` and `LinkedList`; advancing an iterator element by element does not require repeated random access.

The example assumes the collection is not structurally modified outside the iterator during traversal. If another thread or callback modifies the list, choose an appropriate synchronization or snapshot policy. Do not let callbacks arbitrarily add or remove elements on the list being traversed unless the method's contract allows it.

## 5. Using `subList(from, to)` and Understanding It Is a View

`List.subList(fromIndex, toIndex)` uses the start-inclusive, end-exclusive convention. It returns a view of the list segment, not an independent copy:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi", "Dung", "Ha")
);

List<String> middle = names.subList(1, 4);
System.out.println(middle); // [Binh, Chi, Dung]

middle.set(0, "Binh Nguyen");
System.out.println(names.get(1)); // Binh Nguyen
```

Replacing an element through the view is reflected in the original list. Additions or removals through the view also affect the original list and update the view's size.

If you need a structurally independent sublist, make a copy:

```java
List<String> snapshot = new ArrayList<>(names.subList(1, 4));
```

This is a shallow copy: element references are copied, not deep clones of mutable objects. Furthermore, if the backing list is structurally modified outside the view (not through the view itself), the view's semantics become undefined under the `List.subList()` contract. Avoid holding a view while mutating the backing list elsewhere while the view is still in use.

## 6. Converting an End-Inclusive Range to End-Exclusive

Sometimes business requirements specify a segment from `start` to `endInclusive`, meaning the element at the upper bound is included. To use a half-open API, convert as follows:

\[
endExclusive = endInclusive + 1
\]

For example, the segment `[2, 4]` corresponds to `[2, 5)`. Perform the conversion after validating the indices:

```java
import java.util.List;
import java.util.Objects;

static <E> List<E> inclusiveRange(
        List<E> list,
        int startInclusive,
        int endInclusive) {

    Objects.requireNonNull(list, "list");
    if (startInclusive < 0
            || endInclusive < startInclusive
            || endInclusive >= list.size()) {
        throw new IndexOutOfBoundsException("Invalid inclusive range");
    }

    int endExclusive = Math.addExact(endInclusive, 1);
    return list.subList(startInclusive, endExclusive);
}
```

Because `endInclusive` has already been verified to be less than `list.size()`, adding one will not exceed `size()` and cannot overflow `Integer.MAX_VALUE` for a valid Java `List`. Still, using `Math.addExact()` makes the overflow-check intent explicit if the logic is reused in other contexts.

An inclusive range `[start, endInclusive]` cannot represent an empty range cleanly. If the domain allows "no elements selected," use the half-open convention `[start, start)` or represent the absence of a range separately, rather than creating an inclusive range with `endInclusive < start` and handling it ambiguously.

## 7. Other Java APIs That Also Use Exclusive Upper Bounds

Many Java APIs share the same convention to reduce boundary errors:

| API | Convention | Example |
| --- | --- | --- |
| `List.subList(from, to)` | `from` inclusive, `to` exclusive | `list.subList(1, 4)` takes indices 1, 2, 3 |
| `String.substring(begin, end)` | `begin` inclusive, `end` exclusive | `"Iterator".substring(0, 4)` returns `"Iter"` |
| `IntStream.range(start, end)` | `start` inclusive, `end` exclusive | `range(2, 5)` emits 2, 3, 4 |
| `IntStream.rangeClosed(start, end)` | Both ends inclusive | `rangeClosed(2, 4)` emits 2, 3, 4 |

Example using `IntStream` to process a sequence of indices:

```java
IntStream.range(1, 4)
    .forEach(index -> System.out.println(names.get(index)));
```

`IntStream.range()` does not access the list automatically; the lambda still uses the index to fetch elements. This is reasonable for `ArrayList`, but for `LinkedList` it repeats index-lookup costs. When you only need sequential traversal over an arbitrary `List`, `ListIterator` is generally the better general-purpose choice.

## 8. Reverse Iteration Over a Range

For a half-open range `[fromInclusive, toExclusive)`, a reverse iterator starts at `toExclusive` and calls `previous()` while the previous index is greater than or equal to `fromInclusive`:

```java
import java.util.List;
import java.util.ListIterator;
import java.util.Objects;
import java.util.function.Consumer;

static <E> void forEachRangeReversed(
        List<E> list,
        int fromInclusive,
        int toExclusive,
        Consumer<? super E> action) {

    Objects.requireNonNull(list, "list");
    Objects.requireNonNull(action, "action");
    if (fromInclusive < 0
            || fromInclusive > toExclusive
            || toExclusive > list.size()) {
        throw new IndexOutOfBoundsException("Invalid range");
    }

    ListIterator<E> iterator = list.listIterator(toExclusive);
    while (iterator.previousIndex() >= fromInclusive) {
        action.accept(iterator.previous());
    }
}
```

For `[1, 4)`, the returned order is elements at indices `3`, `2`, `1`. If the range is empty `[2, 2)`, the initial condition is false and no elements are processed.

## 9. Validating Bounds Before Creating an Iterator

A range iteration function should clearly define how it handles the following inputs:

| Case | Example with `size = 5` | Result under half-open convention |
| --- | --- | --- |
| Entire list | `[0, 5)` | Valid, traverses 5 elements |
| Single first element | `[0, 1)` | Valid, traverses index 0 |
| Single last element | `[4, 5)` | Valid, traverses index 4 |
| Empty range at start | `[0, 0)` | Valid, traverses 0 elements |
| Empty range at end | `[5, 5)` | Valid, traverses 0 elements |
| Negative start | `[-1, 2)` | Invalid |
| End beyond size | `[2, 6)` | Invalid |
| Start greater than end | `[4, 2)` | Invalid |

Do not "auto-fix" an invalid range by silently clamping bounds to `0` or `size()`, unless that is a clearly documented API policy. Normally, throwing `IndexOutOfBoundsException` ensures input errors are caught immediately at the call site.

## 10. Testing Ranges and Boundary Cases

Tests should verify the exact first and last elements included, that empty ranges visit nothing, and that out-of-bounds inputs are rejected. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.LinkedList;
import java.util.ListIterator;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;

class IndexRangeIterationTest {
    private static <E> void forEachRange(
            List<E> list,
            int fromInclusive,
            int toExclusive,
            Consumer<? super E> action) {
        if (fromInclusive < 0
                || fromInclusive > toExclusive
                || toExclusive > list.size()) {
            throw new IndexOutOfBoundsException("Invalid range");
        }

        ListIterator<E> iterator = list.listIterator(fromInclusive);
        while (iterator.nextIndex() < toExclusive) {
            action.accept(iterator.next());
        }
    }

    @Test
    void includesStartAndExcludesEnd() {
        List<String> values = Arrays.asList("A", "B", "C", "D", "E");
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, 4, visited::add);

        assertEquals(Arrays.asList("B", "C", "D"), visited);
    }

    @Test
    void emptyRangeVisitsNothing() {
        List<Integer> values = Arrays.asList(10, 20, 30);
        List<Integer> visited = new ArrayList<>();

        forEachRange(values, 2, 2, visited::add);

        assertTrue(visited.isEmpty());
    }

    @Test
    void acceptsAnEmptyRangeOnAnEmptyList() {
        List<String> values = new ArrayList<>();
        List<String> visited = new ArrayList<>();

        forEachRange(values, 0, 0, visited::add);

        assertTrue(visited.isEmpty());
    }

    @Test
    void visitsExactlyOneElementForAUnitLengthRange() {
        List<String> values = Arrays.asList("A", "B", "C");
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, 2, visited::add);

        assertEquals(Arrays.asList("B"), visited);
    }

    @Test
    void allowsRangeEndingAtListSize() {
        List<String> values = Arrays.asList("A", "B", "C");
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, values.size(), visited::add);

        assertEquals(Arrays.asList("B", "C"), visited);
    }

    @Test
    void rejectsNegativeStart() {
        List<String> values = Arrays.asList("A", "B");
        assertThrows(IndexOutOfBoundsException.class,
            () -> forEachRange(values, -1, 1, ignored -> {}));
    }

    @Test
    void rejectsEndBeyondSize() {
        List<String> values = Arrays.asList("A", "B");
        assertThrows(IndexOutOfBoundsException.class,
            () -> forEachRange(values, 0, 3, ignored -> {}));
    }

    @Test
    void rejectsStartGreaterThanEnd() {
        List<String> values = Arrays.asList("A", "B", "C");
        assertThrows(IndexOutOfBoundsException.class,
            () -> forEachRange(values, 2, 1, ignored -> {}));
    }

    @Test
    void supportsLinkedListWithoutRepeatedGetByIndex() {
        List<String> values = new LinkedList<>(Arrays.asList("A", "B", "C", "D"));
        List<String> visited = new ArrayList<>();

        forEachRange(values, 1, 3, visited::add);

        assertEquals(Arrays.asList("B", "C"), visited);
    }

    @Test
    void subListUsesExclusiveEnd() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));

        assertEquals(Arrays.asList("B", "C"), values.subList(1, 3));
    }
}
```

The test example imports `java.util.LinkedList` to verify linked lists. You can expand tests further with the full range `[0, size())` and `null` elements if the collection permits them.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `<= endExclusive` in loop | Visits one extra element at upper bound or goes out of bounds | Use `index < endExclusive` |
| Treating upper bound as the last included index | Confuses `[start, end]` with `[start, end)` | Name parameters `endInclusive` or `endExclusive` explicitly |
| Rejecting `endExclusive == size()` | Cannot represent a slice ending at the end of the list | Allow the upper bound to equal `size()` |
| Disallowing `start == endExclusive` | Cannot represent an empty range | Treat it as a valid zero-length range |
| Adding 1 to inclusive bound before validation | Risks integer overflow or creating invalid bounds | Validate indices first, then convert |
| Calling `get(i)` repeatedly on `LinkedList` | Can incur O(n²) cost | Use `ListIterator` for sequential traversal |
| Assuming `subList()` returns a copy | Mutations through the view alter the backing list | Create `new ArrayList<>(subList)` if an independent structural copy is needed |

When designing a range-iteration strategy, standardize the boundary convention directly in parameter names and function contracts. The half-open range `[fromInclusive, toExclusive)` is usually most convenient because length is the difference between bounds, empty ranges have a natural representation, and the upper bound can equal `size()`. Checking `0 <= fromInclusive <= toExclusive <= size()` before creating an iterator prevents most off-by-one bugs.
