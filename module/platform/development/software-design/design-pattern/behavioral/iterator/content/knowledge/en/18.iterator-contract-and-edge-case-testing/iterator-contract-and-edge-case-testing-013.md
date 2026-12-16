# Testing Filtering Iterators, Trees, Graphs with Cycles, and Early Termination

Iterators are often tested with a small list and a simple loop. That is insufficient when an iterator includes filtering logic, traverses hierarchical structures, walks graphs with cycles, or must stop as soon as a result is found. These scenarios readily expose internal state bugs: skipped elements, repeated elements, infinite traversal, or over-reading data after a result has already been obtained.

This lesson falls within the scope of `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`: designing iterators so client code traverses elements without depending on the storage structure. Examples use Java and focus on the `Iterator` contract, implementing `Iterable` when multiple traversals are needed, and testing edge cases.

After this lesson, learners can:

- Verify the `hasNext()`, `next()`, and `remove()` contract, including the exhausted state.
- Implement and test a filtering iterator with a prefetch mechanism for matching elements.
- Traverse trees in a deterministic order and distinguish trees from graphs with cycles.
- Use a `visited` set so each graph vertex is returned only once.
- Verify that an iterator stops early without over-reading elements from the source.

## 1. The `Iterator` Contract to Test

An `Iterator<T>` has two basic traversal operations:

- `hasNext()` returns `true` when an element remains to be retrieved.
- `next()` returns the next element and advances traversal state.

A correct implementation must maintain the following rules:

1. Calling `hasNext()` multiple times in a row must not change the next element that `next()` will return. For iterators with search logic, `hasNext()` may prepare an element ahead of time, yet must store that state so the subsequent call does not skip it.
2. When `hasNext()` returns `false`, calling `next()` must throw `NoSuchElementException`.
3. After returning the last element, `hasNext()` must return `false`; subsequent calls must maintain the exhausted state.
4. `remove()` is an optional operation. If the implementation does not support it, it should throw `UnsupportedOperationException`. If supported, it removes only the element returned by the most recent `next()` call and must not be called repeatedly for the same element.
5. Iterators generally do not guarantee thread safety when multiple threads use the same instance. Do not share the same iterator across threads if the implementation does not explicitly define synchronization.

Tests should interleave `hasNext()` and `next()` calls rather than using only a loop. A common bug is `hasNext()` consuming an element to check a condition without saving that element. The subsequent `next()` call then returns the following element and loses the inspected element.

Example checking the minimal contract:

```java
Iterator<Integer> iterator = Arrays.asList(10, 20).iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext()); // Must not lose 10.
assertEquals(10, iterator.next());
assertTrue(iterator.hasNext());
assertEquals(20, iterator.next());
assertFalse(iterator.hasNext());
assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
```

In test examples using JUnit 5, `assertTrue`, `assertFalse`, `assertEquals`, and `assertThrows` come from `org.junit.jupiter.api.Assertions`.

## 2. Filtering Iterator: Testing Prefetched State

A filtering iterator takes a source iterator and a predicate. It returns only elements satisfying the condition. Because `Iterator` has no peek method to inspect an element without advancing state, the implementation needs to hold one matching element found along with a flag indicating whether the buffer is valid.

If `null` were used to mark "no element ready," the iterator would mishandle valid sources that can contain `null`. Thus the example uses a separate boolean flag.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<T> source;
    private final Predicate<? super T> predicate;

    private T nextElement;
    private boolean ready;

    public FilteringIterator(
            Iterator<T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    private void prepareNext() {
        while (!ready && source.hasNext()) {
            T candidate = source.next();
            if (predicate.test(candidate)) {
                nextElement = candidate;
                ready = true;
            }
        }
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return ready;
    }

    @Override
    public T next() {
        prepareNext();
        if (!ready) {
            throw new NoSuchElementException();
        }

        T result = nextElement;
        nextElement = null;
        ready = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "FilteringIterator does not support remove");
    }
}
```

The `prepareNext()` method reads from the source until it finds a matching element or the source is exhausted. When found, it sets `ready = true` and holds the element in `nextElement`. Subsequent `hasNext()` calls only return the prepared state without reading further from the source. `next()` uses the same preparation method, so it still works properly even when the caller does not call `hasNext()` first.

This iterator intentionally does not support `remove()`. If it delegated `remove()` directly to the source iterator, a `hasNext()` call might have already prefetched the next matching element. In that case, the source iterator's "last returned element" could differ from the last element the filtering iterator returned to the user. Supporting removal requires designing separate state and removal-mapping rules.

### Cases to Include

| Case | Expected outcome |
|---|---|
| Empty source | `hasNext()` is `false`; `next()` throws `NoSuchElementException`. |
| No elements satisfy predicate | Traverses to end of source, then reports exhausted. |
| All elements match | Returns each element in source order. |
| First and last elements match | Does not skip the first or last element. |
| Repeated `hasNext()` calls | The next element remains preserved. |
| Calling `next()` without `hasNext()` | Still returns the exact next matching element. |
| Calling `next()` after exhaustion | Throws `NoSuchElementException`. |
| Calling `remove()` | Throws `UnsupportedOperationException`. |

Test example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class FilteringIteratorTest {
    @Test
    void filtersValuesAndKeepsPrefetchedValue() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                Arrays.asList(1, 2, 3, 4, 5, 6).iterator(),
                value -> value % 2 == 0);

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(2, iterator.next());
        assertTrue(iterator.hasNext());
        assertEquals(4, iterator.next());
        assertEquals(6, iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void handlesEmptySourceAndNoMatches() {
        Iterator<Integer> empty = new FilteringIterator<>(
                Collections.<Integer>emptyList().iterator(),
                value -> true);
        assertFalse(empty.hasNext());
        assertThrows(NoSuchElementException.class, empty::next);

        Iterator<Integer> noMatch = new FilteringIterator<>(
                Arrays.asList(1, 3, 5).iterator(),
                value -> value % 2 == 0);
        assertFalse(noMatch.hasNext());
        assertFalse(noMatch.hasNext());
    }

    @Test
    void nextWorksWithoutCallingHasNextFirst() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                Arrays.asList(1, 2, 3, 4).iterator(),
                value -> value > 2);

        assertEquals(3, iterator.next());
        assertEquals(4, iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> iterator = new FilteringIterator<>(
                Arrays.asList(2).iterator(),
                value -> true);

        assertEquals(2, iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

A useful additional test is wrapping the source iterator with an iterator counting `next()` calls. After the first `hasNext()` call, invoke `hasNext()` several more times and verify the source read count does not increase once a matching element has been prefetched. This test catches bugs that merely comparing result lists might miss.

## 3. Tree Traversal Iterator: Order and Depth

A tree has a parent-child hierarchy with no cycles. A common traversal order is preorder: visit the current node first, then traverse each subtree from left to right.

Recursion can be used to write preorder, yet an iterator must maintain state across multiple `next()` calls. Using an explicit stack avoids relying on the JVM call stack when the tree is very deep.

Example node and preorder iterator:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class TreeNode<T> {
    final T value;
    final List<TreeNode<T>> children;

    TreeNode(T value, List<TreeNode<T>> children) {
        this.value = value;
        this.children = new ArrayList<>();
        for (TreeNode<T> child : Objects.requireNonNull(children)) {
            this.children.add(Objects.requireNonNull(child));
        }
    }
}

final class PreOrderIterator<T> implements Iterator<T> {
    private final Deque<TreeNode<T>> pending = new ArrayDeque<>();

    PreOrderIterator(TreeNode<T> root) {
        if (root != null) {
            pending.push(root);
        }
    }

    @Override
    public boolean hasNext() {
        return !pending.isEmpty();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        TreeNode<T> current = pending.pop();

        // Push from right to left so the leftmost child is popped first.
        for (int i = current.children.size() - 1; i >= 0; i--) {
            pending.push(current.children.get(i));
        }

        return current.value;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "PreOrderIterator does not support remove");
    }
}
```

Given the tree:

```text
        A
      / | \
     B  C  D
    / \
   E   F
```

Preorder must return `A, B, E, F, C, D`. Upon popping a node, the iterator pushes children onto the stack in reverse order so the leftmost child sits on top and is retrieved first.

This iterator assumes the input is genuinely a tree: each child node belongs to a unique position and there are no back-edges to ancestors. If the same node is attached under two parents, that node will appear twice. If the structure has cycles, the iterator can traverse infinitely. That is why a separate graph iterator is needed in the next section.

Tree tests should cover:

- Empty tree: constructor receives `null`, `hasNext()` returns `false`, `next()` throws `NoSuchElementException`.
- Single node: returns only the root node once.
- Multi-branch tree: verifies exact preorder and exact child ordering.
- Deeply skewed tree: traverses a long chain without recursion.
- Post-exhaustion: calling `hasNext()` repeatedly still returns `false`; calling `next()` throws an exception.

Example ordering test:

```java
@Test
void traversesTreeInPreOrder() {
    TreeNode<String> root = new TreeNode<>("A", Arrays.asList(
            new TreeNode<>("B", Arrays.asList(
                    new TreeNode<>("E", Collections.emptyList()),
                    new TreeNode<>("F", Collections.emptyList()))),
            new TreeNode<>("C", Collections.emptyList()),
            new TreeNode<>("D", Collections.emptyList())));

    Iterator<String> iterator = new PreOrderIterator<>(root);
    List<String> actual = new ArrayList<>();
    iterator.forEachRemaining(actual::add);

    assertEquals(
            Arrays.asList("A", "B", "E", "F", "C", "D"),
            actual);
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

## 4. Graph Iterator with Cycles: Marking Visited Vertices

A graph differs from a tree in that a vertex can be reached from multiple other vertices and a path can loop back to an already-seen vertex. For example, a graph with edges `A → B`, `B → C`, `C → A` forms a cycle. If an iterator simply adds adjacent vertices to a queue without recording visited vertices, it can loop forever.

An easily testable traversal is BFS (Breadth-First Search) with a queue. Mark a vertex immediately upon enqueuing it, rather than waiting until dequeuing it. Doing so prevents the same vertex from being added multiple times across different paths.

The example below assumes each vertex has a unique and stable ID:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

final class GraphNode<T> {
    final String id;
    final T value;
    final List<GraphNode<T>> neighbors = new ArrayList<>();

    GraphNode(String id, T value) {
        this.id = Objects.requireNonNull(id);
        this.value = value;
    }

    void connectTo(GraphNode<T> neighbor) {
        neighbors.add(Objects.requireNonNull(neighbor));
    }
}

final class BreadthFirstIterator<T> implements Iterator<T> {
    private final Queue<GraphNode<T>> pending = new ArrayDeque<>();
    private final Set<String> discovered = new HashSet<>();

    private GraphNode<T> nextNode;
    private boolean ready;

    BreadthFirstIterator(GraphNode<T> root) {
        if (root != null) {
            pending.add(root);
            discovered.add(root.id);
        }
    }

    private void prepareNext() {
        if (ready || pending.isEmpty()) {
            return;
        }

        GraphNode<T> current = pending.remove();

        for (GraphNode<T> neighbor : current.neighbors) {
            if (discovered.add(neighbor.id)) {
                pending.add(neighbor);
            }
        }

        nextNode = current;
        ready = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return ready;
    }

    @Override
    public T next() {
        prepareNext();
        if (!ready) {
            throw new NoSuchElementException();
        }

        GraphNode<T> result = nextNode;
        nextNode = null;
        ready = false;
        return result.value;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "BreadthFirstIterator does not support remove");
    }
}
```

Here, `discovered.add(id)` both checks and marks the vertex. It returns `true` only when the ID has not appeared yet. The root vertex is marked right in the constructor, so a self-loop back to the root cannot enqueue the root again. A vertex discovered through two paths is also added only once.

If vertex identity is defined by object identity rather than ID, you can use an identity-based set such as `Collections.newSetFromMap(new IdentityHashMap<>())`. If using `equals()` and `hashCode()`, those methods must reflect the exact notion of "the same vertex" and must not mutate during traversal.

Consider the graph:

```text
      A ----> B
      |       |
      v       v
      C ----> D
      ^       |
      |_______|
```

There may also be a self-loop `D → D`. BFS starting from `A` must return `A, B, C, D`; it must not return `D` twice or loop back to `A`. A vertex unreachable from `A` is excluded from the result.

Tests should simultaneously construct cycles, duplicate edges, self-loops, and multiple paths to the same vertex:

```java
@Test
void visitsEachReachableVertexOnceInBreadthFirstOrder() {
    GraphNode<String> a = new GraphNode<>("A", "A");
    GraphNode<String> b = new GraphNode<>("B", "B");
    GraphNode<String> c = new GraphNode<>("C", "C");
    GraphNode<String> d = new GraphNode<>("D", "D");
    GraphNode<String> isolated = new GraphNode<>("X", "X");

    a.connectTo(b);
    a.connectTo(c);
    a.connectTo(b); // Duplicate edge.
    b.connectTo(d);
    c.connectTo(d); // Two paths reaching D.
    d.connectTo(a); // Cycle.
    d.connectTo(d); // Self-loop.

    Iterator<String> iterator = new BreadthFirstIterator<>(a);
    List<String> actual = new ArrayList<>();
    iterator.forEachRemaining(actual::add);

    assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
    assertFalse(actual.contains(isolated.value));
    assertEquals(4, new HashSet<>(actual).size());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

The graph in the example stays unmodified during traversal. If the application needs to allow concurrent edge additions or removals, a snapshot, synchronization, or weakly consistent policy must be defined separately. Do not assume a custom iterator is automatically safe against structural changes.

## 5. Testing Early Termination and No Over-Reading

Early termination occurs when the caller has already obtained the needed result and does not need to consume the rest. An example is finding the first element matching a predicate. A proper iterator must allow the loop to stop immediately when that element is found.

```java
import java.util.Iterator;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Predicate;

final class IteratorSearch {
    static <T> Optional<T> findFirst(
            Iterator<T> source,
            Predicate<? super T> predicate) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(predicate);

        while (source.hasNext()) {
            T value = source.next();
            if (predicate.test(value)) {
                return Optional.of(value);
            }
        }
        return Optional.empty();
    }
}
```

The example function uses `Optional`, so it adopts the convention that matching elements are non-null. For data domains permitting `null` values, use a result type with a separate `found` flag to distinguish "found null" from "not found."

To verify early termination, use an iterator counting `next()` calls:

```java
final class CountingIterator<T> implements Iterator<T> {
    private final Iterator<T> delegate;
    int nextCalls;

    CountingIterator(Iterator<T> delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean hasNext() {
        return delegate.hasNext();
    }

    @Override
    public T next() {
        nextCalls++;
        return delegate.next();
    }
}
```

Test:

```java
@Test
void findFirstStopsImmediatelyAfterTheMatch() {
    CountingIterator<Integer> source = new CountingIterator<>(
            Arrays.asList(1, 2, 3, 4, 5, 6).iterator());

    Optional<Integer> result = IteratorSearch.findFirst(
            source, value -> value > 3);

    assertEquals(Optional.of(4), result);
    assertEquals(4, source.nextCalls); // 5 and 6 were not read.
}
```

If the predicate never matches, the function must read the entire source and return `Optional.empty()`. If the source is empty, the function must call `next()` zero times. Those two cases must also be tested to ensure early termination does not break results on the remaining branches.

Several points to distinguish:

- `hasNext()` may prefetch data in a filtering iterator. Thus, when measuring source consumption count, observe `next()` of the source iterator as well and clearly determine which elements were read to evaluate the predicate.
- Do not call `forEachRemaining()` if the goal is to stop upon encountering a matching element; that method intentionally consumes the entire remainder.
- With the Stream API, short-circuiting operations such as `findFirst()`, `findAny()`, `anyMatch()`, and `limit()` express early termination needs. Parallel pipelines may have more complex coordination and element consumption behavior, so testing exact call counts usually fits sequential custom iterators best.
- Early termination does not mean the iterator can rewind to a previous state. Elements already pulled from the source remain consumed.

## 6. Comprehensive Test Suite by Data Structure

A good test suite must verify both the output value sequence and properties of the traversal process. Checking only the result list is not enough to detect over-reading, invoking the predicate too many times, or state mutating during `hasNext()`.

| Iterator category | Boundary data | What to verify |
|---|---|---|
| Basic contract | Empty, single element, exhausted | `hasNext()`, `next()`, and exceptions match contract |
| Filtering | No matches, all match, alternating matches | No drops, no duplicates, preserves source order |
| Filtering | Repeated `hasNext()` calls | Prefetched value remains the next value |
| Filtering | Predicate throws exception | Exception propagates; source read up to failing candidate |
| Tree | Empty, single node, multi-branch | Exact preorder and terminates at the right point |
| Tree | Deep branch | Does not rely on call-stack recursion |
| Graph | Cycle, self-loop, duplicate edge | Each reachable vertex appears only once |
| Graph | Two paths to same vertex | Vertex is marked and enqueued only once |
| Graph | Disconnected vertex | Does not appear in traversal starting from root |
| Early termination | Match at start, match in middle, no match | Number of source elements read matches stopping position |
| All types | Calling `next()` after exhaustion | Throws `NoSuchElementException` |

In addition to the cases in the table, test state stability: calling `hasNext()` multiple times before and after a `next()` call, interleaving `hasNext()` with `next()`, and calling methods after the iterator is exhausted. For iterators supporting `remove()`, test calling before `next()`, twice in a row, and after a subsequent `next()` has been performed.

## 7. Using `Iterable` to Create Independent Traversals

An `Iterator` is typically a stateful, forward-only object. If a data structure needs to support multiple traversals, provide `Iterable<T>` and create a new iterator on every `iterator()` call.

Example of a multi-traversal source:

```java
final class FilteredValues implements Iterable<Integer> {
    private final List<Integer> values;

    FilteredValues(List<Integer> values) {
        this.values = new ArrayList<>(values);
    }

    @Override
    public Iterator<Integer> iterator() {
        return new FilteringIterator<>(
                values.iterator(),
                value -> value % 2 == 0);
    }
}
```

Testing two independent iterators:

```java
@Test
void iterableCreatesIndependentIterators() {
    FilteredValues values =
            new FilteredValues(Arrays.asList(1, 2, 3, 4));

    Iterator<Integer> first = values.iterator();
    Iterator<Integer> second = values.iterator();

    assertEquals(2, first.next());
    assertEquals(2, second.next());
    assertEquals(4, first.next());
    assertEquals(4, second.next());
}
```

The two iterators have separate traversal states, yet they still read the same underlying data. If the underlying data is modified while an iterator is running, behavior depends on the source's policy. Copying the list in the constructor in this example keeps `FilteredValues` insulated from structural changes to the input list after initialization. It does not turn mutable element objects into immutable ones.

## 8. Principles for Interpreting Test Failures

When a test fails, determine whether the bug lies in the iterator contract or in a data-structure assumption:

- If an element is lost after multiple `hasNext()` calls, inspect the prefetching mechanism.
- If a graph iterator loops infinitely, inspect when `visited` is marked and the vertex-identity rules.
- If tree order is wrong, inspect the order in which children are pushed onto the stack.
- If too much is read after finding a result, check whether the loop continues calling `next()` or accidentally uses `forEachRemaining()`.
- If a test depends on `ConcurrentModificationException`, revisit the assumption: fail-fast is a best-effort detection mechanism, not a synchronization guarantee.

A well-designed iterator makes traversal rules explicit and verifiable. A filtering iterator must store the next matching candidate properly; a tree iterator must represent order via a stack or queue; a graph iterator must record visited vertices; early-termination logic must stop consuming the source as soon as the condition is met. When those states are tested independently alongside edge cases, client code can rely on a stable traversal contract without knowing internal implementation details.
