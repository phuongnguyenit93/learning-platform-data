# Flattening Nested Iterators with Empty Subcollections

When a data source contains multiple subcollections, clients often need to traverse every element as if they belonged to a single sequence. For example, a work schedule spans multiple days, and each day contains a task list; some days may have no tasks at all. If each subcollection provides its own iterator, you can pair an outer iterator that selects the current subcollection with an inner iterator that traverses that subcollection's elements.

This strategy is called **flattening**: iterating through each subcollection in turn, skipping empty subcollections, and returning each element in its original order. A well-behaved flattening iterator must properly handle an empty outer source, empty subcollections at the start/middle/end, consecutive empty subcollections, and the case where all subcollections are empty.

## The Problem and Expected Output

Suppose the input source contains the following groups:

~~~text
Group 1: []
Group 2: [A, B]
Group 3: []
Group 4: [C]
Group 5: []

Flattened traversal output: A, B, C
~~~

The client wants to use a single traversal protocol:

~~~java
for (String item : flattened) {
    System.out.println(item);
}
~~~

The client does not need to write nested loops, check which groups are empty, or know which group an element comes from. The flattening iterator handles switching between groups and returns only elements that actually exist.

Flattening in this manner **preserves group order** and **preserves element order within each group**. It does not sort, deduplicate elements, or modify the source data.

## Two Iterators Working Together

The design requires two traversal states:

- **Outer Iterator** traverses the subcollections in order.
- **Inner Iterator** traverses elements within the current subcollection.

The flattening iterator holds references to both. While the current inner iterator has elements, `next()` returns those elements. When the inner iterator runs out, `hasNext()` advances to the next group and obtains a new inner iterator. If the new group is empty, it keeps advancing across groups until it finds an element or the outer iterator is also exhausted.

~~~text
Outer Iterator
     |
     v
 [group 1] ---> [group 2] ---> [group 3] ---> [group 4]
     |              |              |              |
     v              v              v              v
    []           [A, B]           []             [C]
                    |                             |
             Inner Iterator                Inner Iterator
                    |                             |
                    +----------- A, B ------------+---- C
~~~

A minimal state consists of:

| State | Role |
| --- | --- |
| Outer Iterator | Selects the next subcollection. |
| Current Inner Iterator | Returns elements within the active subcollection. |
| Initially Empty Inner Iterator | Indicates no group has been selected yet or the previous group finished. |

There is no need to collect all flattened elements into a new `List`. The iterator can work lazily: fetching the next group only when the client calls `hasNext()` or `next()` and the current group has no elements left. As a result, auxiliary memory is nearly constant, excluding memory used by the source iterators themselves.

## Rule for Skipping Over Empty Subcollections

`hasNext()` must locate the next available element before returning `true`. The algorithm can be described as follows:

1. If the current inner iterator still has elements, return `true`.
2. If the inner iterator is exhausted, check the outer iterator.
3. If the outer iterator has another group, fetch the next group and obtain an inner iterator for it.
4. If the new inner iterator is also empty, return to step 2.
5. If both the outer iterator and current inner iterator are exhausted, return `false`.

Flowchart:

~~~mermaid
flowchart TD
    A[hasNext is called] --> B{Inner has elements?}
    B -->|Yes| C[Return true]
    B -->|No| D{Outer has groups?}
    D -->|Yes| E[Get next group and create Inner]
    E --> B
    D -->|No| F[Return false]
~~~

Crucially, the algorithm must use a loop to skip multiple consecutive empty groups. If it advanced by only one group per `hasNext()` call, the client would have to call `hasNext()` repeatedly to pass empty groups, making the contract awkward and error-prone.

## Implementing FlatteningIterable

The following example creates a flattening `Iterable` from an outer `Iterable` containing nested `Iterable` groups. The class stores no intermediate results and does not need to know whether groups are backed by `ArrayList`, `LinkedList`, or a custom structure.

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class FlatteningIterable<E> implements Iterable<E> {
    private final Iterable<? extends Iterable<? extends E>> groups;

    public FlatteningIterable(
            Iterable<? extends Iterable<? extends E>> groups) {
        this.groups = Objects.requireNonNull(groups, "groups");
    }

    @Override
    public Iterator<E> iterator() {
        Iterator<? extends Iterable<? extends E>> outer =
            Objects.requireNonNull(groups.iterator(), "groups.iterator()");

        return new Iterator<E>() {
            private Iterator<? extends E> current =
                Collections.<E>emptyList().iterator();

            @Override
            public boolean hasNext() {
                while (!current.hasNext() && outer.hasNext()) {
                    Iterable<? extends E> group =
                        Objects.requireNonNull(outer.next(), "group");
                    current = Objects.requireNonNull(
                        group.iterator(), "group.iterator()");
                }
                return current.hasNext();
            }

            @Override
            public E next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current.next();
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                    "Removal is not supported by the flattened iterator");
            }
        };
    }
}
~~~

Key design decisions in the implementation:

1. **Initialize with an empty inner iterator:** before selecting the first group, no elements are ready. Using an empty list's iterator avoids a `null` inner state.
2. **Advance groups with `while`:** the loop keeps fetching groups until the inner iterator has an element or the outer iterator runs out. Empty groups require no special handling by the client.
3. **Explicit null checks:** the `groups` source, outer iterator, each subgroup, and each subgroup's iterator must be non-null. An empty group is valid; a `null` group reference is invalid input and fails fast with `NullPointerException`.
4. **`next()` calls `hasNext()`:** if no elements remain in any group, `next()` throws `NoSuchElementException` per the `Iterator` contract.
5. **No `remove()` support:** the example explicitly rejects removal to avoid an ambiguous cross-group removal contract. If removal must be supported, separately design and test tracking the child iterator that returned the most recent element.

## Using It with Empty Groups at Various Positions

Example with empty groups at the beginning, middle, and end:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class FlatteningDemo {
    public static void main(String[] args) {
        List<List<String>> groups = Arrays.asList(
            Collections.<String>emptyList(),
            Arrays.asList("A", "B"),
            Collections.<String>emptyList(),
            Arrays.asList("C"),
            Collections.<String>emptyList()
        );

        Iterable<String> flattened =
            new FlatteningIterable<>(groups);

        for (String item : flattened) {
            System.out.println(item);
        }
    }
}
~~~

Output:

~~~text
A
B
C
~~~

Empty groups are skipped automatically. Both element order within each group and group order are preserved.

## Why Must hasNext() Skip All Empty Groups?

The `Iterator` contract lets clients call `hasNext()` to learn whether `next()` can return an element. A single `hasNext()` call should suffice to prepare the state needed for the next `next()` call. Example:

~~~java
Iterator<String> iterator =
    new FlatteningIterable<>(groups).iterator();

boolean firstCheck = iterator.hasNext();
boolean secondCheck = iterator.hasNext();

System.out.println(firstCheck);  // true
System.out.println(secondCheck); // true
System.out.println(iterator.next()); // A
~~~

Both consecutive `hasNext()` calls return `true` without consuming element `A`. The iterator may have advanced the outer iterator past one or more empty groups to locate `A`, yet the inner iterator has not yielded `A`. This is state preparation, not element consumption.

A common buggy implementation either advances the inner cursor inside `hasNext()` or checks only the current group without skipping multiple empty groups:

~~~java
// Buggy idea: advances at most one group and returns immediately.
if (!current.hasNext() && outer.hasNext()) {
    current = outer.next().iterator();
}
return current.hasNext();
~~~

If `outer` contains three consecutive empty groups, the first `hasNext()` call can return `false` even though groups with elements follow. The client will mistakenly think the entire traversal is over. Replacing `if` with `while` fixes this bug.

## Handling an Empty Outer Source and All-Empty Groups

Two cases should be distinguished:

- **Empty outer source:** there are no subgroups at all. The inner iterator starts empty, the outer iterator is already exhausted, so `hasNext()` returns `false` immediately.
- **Outer source with only empty groups:** `hasNext()` obtains iterators for each group in turn, skips past all of them, and finally returns `false`.

Example:

~~~java
List<List<String>> noGroups = Collections.emptyList();
List<List<String>> onlyEmptyGroups = Arrays.asList(
    Collections.<String>emptyList(),
    Collections.<String>emptyList(),
    Collections.<String>emptyList()
);

Iterator<String> first =
    new FlatteningIterable<>(noGroups).iterator();
Iterator<String> second =
    new FlatteningIterable<>(onlyEmptyGroups).iterator();

System.out.println(first.hasNext());  // false
System.out.println(second.hasNext()); // false
~~~

In both cases, calling `next()` must throw `NoSuchElementException`. The client does not need to know why no elements remain—whether there were no groups or every group was empty.

If the outer source contains infinitely many empty groups before a non-empty group, `hasNext()` has to traverse infinitely many groups and cannot return. That is a property of infinite sources, not a bug solvable by an arbitrary cap without altering semantics. When working with lazy or infinite sources, define traversal bounds or stopping conditions at the client layer.

## Ordering and Complexity

Suppose there are `k` groups and `n` total elements. The algorithm advances the outer iterator past each group once and each inner iterator yields each element once:

- Total group fetches: `O(k)`.
- Total elements yielded: `O(n)`.
- Total traversal time: `O(k + n)`, assuming `hasNext()` and `next()` on child iterators take `O(1)`.
- Auxiliary memory of the flattening iterator: `O(1)`, aside from state held by source iterators.

If many empty groups appear consecutively, a single `hasNext()` call may scan through many groups before returning. That work is still amortized within the `O(k + n)` total, though individual call latency can spike if there are vast stretches of empty groups.

The algorithm preserves order:

~~~text
Group 1: [A, B]
Group 2: []
Group 3: [C, D]

Result: A, B, C, D
~~~

No sorting or value-based merging takes place. If groups need to be interleaved by priority—for example, merging sorted streams—that requires a different algorithm (such as using a `PriorityQueue`), not simple flattening.

## Null Policy for Subcollections and Elements

An empty group is valid input. A `null` group is not an empty group: it has no iterator to traverse. The implementation above rejects `null` groups with `NullPointerException` so data bugs are caught immediately when the iterator reaches that group.

`null` elements inside a group are permitted if the child iterator allows them. `hasNext()` relies on the child iterator's state rather than element values, so `next()` can still validly return `null`. Clients must not infer exhaustion from `null`; always rely on `hasNext()`.

If business rules dictate skipping `null` groups instead of rejecting them, change the policy explicitly:

~~~java
Iterable<? extends E> group = outer.next();
if (group == null) {
    continue; // Only when the contract defines null as an absent group.
}
current = group.iterator();
~~~

Do not silently skip `null` if `null` represents corrupt data. Choose one policy and document it in the flattening `Iterable`'s contract.

## Should Iterator.remove() Be Supported?

The example flattening iterator does not support `remove()`. This is a safe choice for a strategy that merely combines traversals. If you want to delete the most recently returned element, you can save the child iterator that returned it and delegate `remove()` to that iterator.

An implementation supporting removal must track at least:

- **lastReturnedIterator:** the child iterator that returned the most recent element.
- **canRemove:** state indicating that the element has not yet been removed and no new `next()` has changed the removal target.

After a successful `next()`, store the active child iterator in `lastReturnedIterator` and allow `remove()`. On `remove()`, call `remove()` on that child iterator and set `canRemove` to `false`. Calling `remove()` before `next()` or calling it twice in a row must throw `IllegalStateException`. If the child iterator does not support `remove()`, let its `UnsupportedOperationException` propagate.

Avoid always calling `remove()` on the *current* inner iterator. Between returning an element and the client calling `remove()`, the client might have called `hasNext()`, causing the flattening iterator to advance to a new group. The current child iterator would no longer be the one that yielded the element to remove. Saving `lastReturnedIterator` keeps the removal target accurate.

If subgroups can be shared views or have independent mutation rules, removal can also affect backing collections. Therefore, support `remove()` only when the contracts of the outer source and child iterators are well defined.

## Source Modifications While Flattening

A flattening iterator does not invent a new consistency guarantee for its child sources. It inherits the behavior of the outer iterator and each inner iterator:

- If the outer source is an `ArrayList` structurally modified outside the iterator, the outer iterator may fail-fast on a best-effort basis.
- If the current subgroup is an `ArrayList` structurally modified outside the inner iterator, the inner iterator may detect it and throw `ConcurrentModificationException`.
- If a subgroup uses `CopyOnWriteArrayList`, its inner iterator traverses a snapshot taken when that iterator was created.
- If the outer source or a subgroup is a concurrent collection, update visibility follows that collection's contract.

Because each inner iterator is typically created lazily when moving to that group, snapshots of different groups may be taken at different times. If business logic requires a point-in-time consistent snapshot of the entire nested structure, snapshot both the outer source and all subgroups under an appropriate synchronization protocol before constructing `FlatteningIterable`.

Do not share a single flattening iterator across multiple threads without synchronizing outer state, inner state, and group transitions. A simpler approach is usually giving each thread its own flattening iterator over safely published data or a snapshot.

## Testing Boundary Cases

Tests should focus on element ordering, skipping empty groups, and the `Iterator` contract:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class FlatteningIterableTest {
    @Test
    void skipsEmptyGroupsAndPreservesOrder() {
        List<List<String>> groups = Arrays.asList(
            Collections.<String>emptyList(),
            Arrays.asList("A", "B"),
            Collections.<String>emptyList(),
            Collections.singletonList("C"),
            Collections.<String>emptyList()
        );

        List<String> actual = new ArrayList<>();
        for (String value : new FlatteningIterable<>(groups)) {
            actual.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C"), actual);
    }

    @Test
    void emptyOuterAndAllEmptyGroupsHaveNoElements() {
        List<List<String>> emptyOuter = Collections.emptyList();
        List<List<String>> allEmpty = Arrays.asList(
            Collections.<String>emptyList(),
            Collections.<String>emptyList()
        );

        assertFalse(new FlatteningIterable<>(emptyOuter)
            .iterator().hasNext());
        assertFalse(new FlatteningIterable<>(allEmpty)
            .iterator().hasNext());
    }

    @Test
    void repeatedHasNextDoesNotConsumeNextElement() {
        List<List<String>> groups = Arrays.asList(
            Collections.<String>emptyList(),
            Collections.singletonList("A")
        );
        Iterator<String> iterator =
            new FlatteningIterable<>(groups).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void nextAfterEndThrowsNoSuchElementException() {
        List<List<String>> groups = Collections.singletonList(
            Collections.<String>emptyList());
        Iterator<String> iterator =
            new FlatteningIterable<>(groups).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        List<List<String>> groups = Collections.singletonList(
            Collections.singletonList("A"));
        Iterator<String> iterator =
            new FlatteningIterable<>(groups).iterator();

        iterator.next();
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove);
    }
}
~~~

The test suite should cover:

| Case | Expected Result |
| --- | --- |
| Empty outer source | `hasNext()` returns `false`. |
| Single empty group | Does not return a placeholder or `null` for the empty group. |
| Empty group at start | Iterator locates elements in the next group. |
| Empty group in middle | Iterator continues in proper order after the previous group. |
| Empty group at end | After the final element, `hasNext()` returns `false`. |
| Multiple consecutive empty groups | A single `hasNext()` call keeps scanning until finding an element or exhausting the source. |
| All groups empty | `hasNext()` returns `false` and `next()` throws `NoSuchElementException`. |
| Repeated `hasNext()` calls | Does not consume elements. |
| `next()` after exhaustion | Throws `NoSuchElementException`. |
| `null` group | Throws `NullPointerException` per chosen policy. |
| `null` element | Returned if the child iterator permits it; `null` is not treated as an end marker. |
| Two traversals | Each `iterator()` call maintains independent state if the outer source and groups support independent passes. |

## Extending to Arbitrary Nesting Depth

The example above flattens two levels: an outer source of groups, each containing elements. When data has arbitrary nesting depth, such as directories containing subdirectories, use a stack of iterators:

1. Push the root iterator onto the stack.
2. Peek at the iterator on top of the stack.
3. If that iterator is exhausted, pop it from the stack.
4. If the next item is an iterable branch, obtain its iterator and push it onto the stack.
5. If the next item is a leaf value, keep it ready for `next()`.

This is commonly called depth-first traversal. You need a rule to distinguish leaf nodes from branch containers, and cycle detection if the structure can contain circular references. That is a more general problem than single-level group flattening; do not use the same two-iterator algorithm when nesting depth is arbitrary.

## Flattening Iterator Design Checklist

- Clearly specify the outer source and the type of each subcollection.
- Use an outer iterator and a current inner iterator.
- Use a loop to skip all consecutive empty groups.
- Let `hasNext()` prepare the next group without consuming elements from the inner iterator.
- Let `next()` call `hasNext()` and throw `NoSuchElementException` when all sources are exhausted.
- Preserve group order and element order within each group.
- Define the policy for `null` groups and `null` elements.
- Explicitly decide whether `remove()` is supported or throws `UnsupportedOperationException`.
- Do not assume a flattening iterator is thread-safe or produces a consistent snapshot.
- Test empty outer sources, all-empty groups, empty groups at every position, and repeated `hasNext()` calls.

Flattening nested iterators presents clients with a single sequential stream of elements even when data is partitioned across multiple subcollections. When outer and inner iterators coordinate properly, empty groups are skipped automatically, element order is preserved, and clients only interact with the familiar `Iterable`/`Iterator` protocol.
