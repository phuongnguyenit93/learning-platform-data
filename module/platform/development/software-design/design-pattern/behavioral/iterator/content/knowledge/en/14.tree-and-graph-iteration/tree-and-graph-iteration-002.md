# Implementing a Depth-First Iterator with an Explicit Stack

When traversing a tree depth-first (Depth-First Search, DFS), recursive calls typically use Java's call stack to remember the current branch and the nodes to return to later. The same behavior can be implemented using an **explicit stack** managed by the iterator. This approach gives control over traversal state, avoids call stack overflow on very deep trees, and allows returning one element at a time on demand by the caller.

In this lesson, the iterator traverses the tree in **preorder**: visiting the current node first, then traversing its subtrees from left to right. The stack holds iterators over currently open child lists. When a child list runs out of elements, the iterator pops the frame from the stack and returns to the previous branch.

For graphs, DFS also needs a **visited** set to avoid looping infinitely through cycles and to avoid revisiting a vertex already discovered through another path. The final part of the lesson extends the stack idea to graphs and tests edge cases.

## 1. Preorder DFS and the state to store

Consider the tree:

~~~text
             A
           /   \
          B     C
         / \     \
        D   E     F
~~~

The preorder sequence is:

~~~text
A, B, D, E, C, F
~~~

The algorithm performs three tasks:

1. Take the node at the current position and return it to the caller.
2. Remember child nodes to continue traversing after the current node.
3. When a branch is exhausted, return to the nearest branch that still has unvisited elements.

If using a stack of nodes, we push children in reverse order so that the leftmost child is popped first. For a tree with many children, this operation can push all siblings of a node onto the stack at once.

Another option is a stack of **child iterators**. Each frame holds the current traversal position in a node's child list. When the top frame has no more elements, we pop that frame; the parent frame retains its position so it can continue with the next sibling.

~~~mermaid
flowchart TD
    A["Initialize: push iterator containing root"] --> B{"Stack has frames?"}
    B -->|No| Z["Traversal complete"]
    B -->|Yes| C{"Top frame has elements?"}
    C -->|No| D["Pop frame"]
    D --> B
    C -->|Yes| E["Get next node"]
    E --> F["Push iterator of node's children"]
    F --> G["Buffer node to return from next()"]
    G --> H["hasNext() = true"]
    H --> B
~~~

A stack of child iterators typically keeps a number of frames proportional to the current depth of the tree. It does not need to push all siblings of a node onto the stack at once.

## 2. Immutable tree node model

To define clear semantics during traversal, the example uses a tree whose child list cannot be modified after creation. Each node has a value and an ordered list of child nodes:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class TreeNode<E> {
    private final E value;
    private final List<TreeNode<E>> children;

    TreeNode(E value, List<TreeNode<E>> children) {
        this.value = value;
        Objects.requireNonNull(children, "children");

        List<TreeNode<E>> copy = new ArrayList<>();
        for (TreeNode<E> child : children) {
            copy.add(Objects.requireNonNull(child, "child"));
        }
        this.children = Collections.unmodifiableList(copy);
    }

    E value() {
        return value;
    }

    List<TreeNode<E>> children() {
        return children;
    }
}
~~~

The child list is copied and wrapped as unmodifiable, so the tree structure cannot be mutated through the original list reference. The example assumes each node has only one parent and there are no cycles; if the same child node is attached under multiple parents, that structure is a DAG rather than a pure tree. The `value` can still be null; the iterator does not use null to signal exhaustion. Node objects and child nodes must be non-null.

Example of building the tree:

~~~java
import java.util.Arrays;

TreeNode<String> d = new TreeNode<>("D", Collections.emptyList());
TreeNode<String> e = new TreeNode<>("E", Collections.emptyList());
TreeNode<String> f = new TreeNode<>("F", Collections.emptyList());

TreeNode<String> b = new TreeNode<>("B", Arrays.asList(d, e));
TreeNode<String> c = new TreeNode<>("C", Collections.singletonList(f));
TreeNode<String> root = new TreeNode<>("A", Arrays.asList(b, c));
~~~

In the example, `root` is the root of the tree. An empty tree is represented by a null `root` in the `Iterable` class below; a null value inside a node remains valid data.

## 3. Implementing DepthFirstTreeIterator with a child-iterator stack

The implementation maintains a stack of iterators traversing child lists. It also has a `nextNode` buffer slot along with a `ready` flag, so **hasNext()** can prepare the next element without causing the caller to lose that element.

~~~java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class DepthFirstTreeIterator<E> implements Iterator<E> {
    private final Deque<Iterator<TreeNode<E>>> path = new ArrayDeque<>();
    private TreeNode<E> nextNode;
    private boolean ready;

    DepthFirstTreeIterator(TreeNode<E> root) {
        if (root != null) {
            path.push(Collections.singleton(root).iterator());
        }
    }

    @Override
    public boolean hasNext() {
        if (ready) {
            return true;
        }

        while (!path.isEmpty()) {
            Iterator<TreeNode<E>> siblings = path.peek();

            if (!siblings.hasNext()) {
                path.pop();
                continue;
            }

            TreeNode<E> node = siblings.next();
            if (!node.children().isEmpty()) {
                path.push(node.children().iterator());
            }

            nextNode = node;
            ready = true;
            return true;
        }

        return false;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Tree traversal is exhausted");
        }

        TreeNode<E> result = nextNode;
        nextNode = null;
        ready = false;
        return result.value();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException("Tree iterator is read-only");
    }
}
~~~

### 3.1. Role of each component

| Component | Role |
|---|---|
| path | Stack holding the iterator of the sibling list at each level |
| siblings | Top iterator, representing the branch currently being traversed |
| nextNode | Node found to be returned on the next call to `next()` |
| ready | Distinguishes a populated buffer slot from an empty one; avoids using node or value as a sentinel |

When **hasNext()** finds a node, it pushes that node's child-list iterator onto the stack and stores the node in the buffer. A subsequent call to **hasNext()** returns true immediately because `ready` is set. Only **next()** removes the node from the buffer and returns its value to the caller.

Pushing the child iterator before returning the node guarantees that the next call enters the subtree before returning to the next sibling. This is preorder.

### 3.2. Why use a `ready` flag instead of `nextNode == null`?

A node's value can be null. If code used `nextNode == null` to indicate that no element has been found yet, a node with a null value would be skipped or treated as exhaustion.

In the implementation above, `nextNode` is a reference to a `TreeNode` object, which is always non-null once a node has been found. The `ready` flag represents the buffer state. The value `result.value()` is returned intact, even when it is null.

### 3.3. Iterable's iterator creates independent state

Place the iterator inside an `Iterable` so callers can use a **for-each** loop:

~~~java
import java.util.Iterator;

final class DepthFirstTree<E> implements Iterable<E> {
    private final TreeNode<E> root;

    DepthFirstTree(TreeNode<E> root) {
        this.root = root;
    }

    @Override
    public Iterator<E> iterator() {
        return new DepthFirstTreeIterator<>(root);
    }
}
~~~

Each call to **iterator()** creates a new stack and buffer. Therefore, two traversals have independent state:

~~~java
DepthFirstTree<String> tree = new DepthFirstTree<>(root);

for (String value : tree) {
    System.out.println(value);
}

Iterator<String> first = tree.iterator();
Iterator<String> second = tree.iterator();
~~~

If `root` is null, the stack is initially empty, **hasNext()** returns false, and **next()** throws **NoSuchElementException**. There is no need to create a dummy node to represent an empty tree.

## 4. Illustrating stack state during traversal

For tree A with two children B and C, B with D and E, and C with F, the frames change as follows. The leftmost frame is the bottom of the stack, and the rightmost frame is the top of the stack:

| Step | Stack frames | Node prepared or returned |
|---|---|---|
| Start | [root] | None |
| Pop A | [children(A)] | A |
| Pop B | [children(A), children(B)] | B |
| Pop D | [children(A), children(B)] | D |
| B out of children | [children(A)] | Pop B's frame |
| Pop E | [children(A)] | E |
| B exhausted | [children(A)] | Pop B's frame |
| Pop C | [children(C)] | C |
| Pop F | [children(C)] | F |
| C out of children, root out of children | [] | Exhausted |

The stack preserves the position of each child iterator. When branch D finishes, B's frame still knows the next element is E. When branch B finishes, A's frame continues with C.

## 5. Extending to graphs: needing `visited` to avoid cycles

A tree has a unique path from the root to every node and has no cycles. A graph may have:

- Cycles, such as A → B → C → A.
- Multiple different paths leading to the same vertex.
- Vertices disconnected from the starting vertex.

If DFS is used on a graph without tracking discovered vertices, the iterator can loop infinitely or return a vertex multiple times. Therefore, a graph iterator needs a `visited` (or `discovered`) set and must mark a vertex as soon as it is placed on the stack.

~~~mermaid
flowchart TD
    A["Start vertex"] --> B["Push onto stack and add to visited"]
    B --> C{"Vertices left in stack?"}
    C -->|No| Z["Done"]
    C -->|Yes| D["Pop vertex u"]
    D --> E["Inspect each neighbor v"]
    E --> F{"v already visited?"}
    F -->|Yes| G["Skip"]
    F -->|No| H["Mark visited and push v"]
    G --> I{"More neighbors?"}
    H --> I
    I -->|Yes| E
    I -->|No| J["Return u"]
    J --> C
~~~

Marking upon discovery is important: if vertices were only marked when popped from the stack, two different parent vertices could both push the same unprocessed vertex onto the stack. This increases pending duplicates and can produce duplicate results.

Pseudocode example:

~~~text
visited.add(start)
return start
push iterator of neighbors(start)

while iterator stack is not empty:
    if top iterator is exhausted:
        pop frame
    else:
        v = next from top iterator
        if visited.add(v):
            push iterator of neighbors(v)
            return v
~~~

For graphs, neighbor ordering must be well-defined if the application requires a deterministic traversal order. If the adjacency list is unordered, DFS is still correct for reachability, but should not be tested against a specific sequence.

### 5.1. GraphDepthFirstIterator example

The code below assumes the adjacency list has a stable order and is not modified during traversal. The `visited` set uses the vertices' `equals()` and `hashCode()`:

~~~java
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

final class GraphDepthFirstIterator<V> implements Iterator<V> {
    private final Map<V, List<V>> adjacency;
    private final java.util.Deque<Iterator<V>> path = new java.util.ArrayDeque<>();
    private final Set<V> discovered = new HashSet<>();
    private V nextVertex;
    private boolean ready;

    GraphDepthFirstIterator(V start, Map<V, List<V>> adjacency) {
        this.adjacency = Objects.requireNonNull(adjacency, "adjacency");
        if (start != null) {
            discovered.add(start);
            nextVertex = start;
            ready = true;
            List<V> neighbors = adjacency.get(start);
            if (neighbors != null && !neighbors.isEmpty()) {
                path.push(neighbors.iterator());
            }
        }
    }

    @Override
    public boolean hasNext() {
        if (ready) {
            return true;
        }

        while (!path.isEmpty()) {
            Iterator<V> neighbors = path.peek();
            if (!neighbors.hasNext()) {
                path.pop();
                continue;
            }

            V candidate = Objects.requireNonNull(neighbors.next(), "neighbor");
            if (discovered.add(candidate)) {
                List<V> children = adjacency.get(candidate);
                if (children != null && !children.isEmpty()) {
                    path.push(children.iterator());
                }
                nextVertex = candidate;
                ready = true;
                return true;
            }
        }

        return false;
    }

    @Override
    public V next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        V result = nextVertex;
        nextVertex = null;
        ready = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException("Graph iterator is read-only");
    }
}
~~~

This implementation marks a vertex upon discovery and pushes its neighbor iterator, so each vertex is discovered at most once. The stack holds neighbor frames so the traversal order closely follows recursive DFS: going deep into the first neighbor before examining the parent's next neighbor. `start == null` represents no starting vertex; vertices and neighbors in the graph must not be null.

If vertex identity is based on reference identity rather than `equals()`, replace `HashSet` with a set backed by `IdentityHashMap`. The key is that the `visited` rule must match the definition of “same vertex” in the application's graph model.

## 6. Complexity and limitations

For a tree with `n` nodes and height `h`:

- Each node is retrieved and returned exactly once, so total traversal time is **O(n)**.
- Each child-iterator frame is pushed and popped once. The stack holds at most one frame per currently open level, so auxiliary stack space is **O(h)**.
- A single call to **hasNext()** may pop multiple exhausted frames; the total number of pops across the entire traversal remains linear.
- **next()** calls **hasNext()**, so an individual call may take O(h) when backtracking across multiple exhausted branches, but total cost for the whole traversal is O(n).

For a graph with `V` vertices and `E` edges, using an adjacency list and discovering each vertex once:

- Total time is **O(V + E)** across the portion of the graph traversed from the start vertex.
- Auxiliary space is **O(V)** for `visited` and the stack; the actual number of visited vertices can be smaller than the total vertex count if the graph is disconnected.

DFS from a single start vertex does not automatically traverse disconnected components. If the entire graph must be traversed, the caller must loop over vertices and start a new DFS for each unvisited vertex, while sharing the same `visited` set across runs.

## 7. Structural modification policies during traversal

The tree iterator in the example uses unmodifiable child lists, so structural ordering does not change during a traversal. If using a mutable tree or graph, a clear policy must be documented:

| Policy | Implementation | Consequence |
|---|---|---|
| Snapshot | Copy adjacency/children structures before creating the iterator | Traversal observes state at snapshot time |
| Fail-fast | Record version at iterator creation, check version in `hasNext()`/`next()` | May throw **ConcurrentModificationException** when structural change is detected |
| Live traversal | Read the current structure directly | New elements may appear or be skipped depending on timing; requires strict specification |
| Synchronization | Use a shared lock across traversal and updates | Prevents interleaved modification if all parties obey the same lock |

Do not assume a DFS iterator is automatically safe against arbitrary structural modifications. With a stack of child iterators, if a child list is modified outside the iterator, each child iterator may have its own fail-fast policy. With mutable graph adjacency, modifying the map or neighbor lists during traversal must also be synchronized or snapshotted.

## 8. JUnit 5 testing

Tests should verify preorder sequence, an empty tree, a single-node tree, null values, multiple independent traversals, and exhaustion behavior. The example below assumes `TreeNode`, `DepthFirstTree`, and `DepthFirstTreeIterator` from previous sections reside in the same package as the test.

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DepthFirstTreeIteratorTest {
    private TreeNode<String> sampleTree() {
        TreeNode<String> d = new TreeNode<>("D", Collections.emptyList());
        TreeNode<String> e = new TreeNode<>("E", Collections.emptyList());
        TreeNode<String> f = new TreeNode<>("F", Collections.emptyList());
        TreeNode<String> b = new TreeNode<>("B", Arrays.asList(d, e));
        TreeNode<String> c = new TreeNode<>("C", Collections.singletonList(f));
        return new TreeNode<>("A", Arrays.asList(b, c));
    }

    @Test
    void visitsNodesInPreorder() {
        DepthFirstTree<String> tree = new DepthFirstTree<>(sampleTree());

        assertEquals(Arrays.asList("A", "B", "D", "E", "C", "F"),
                drain(tree.iterator()));
    }

    @Test
    void emptyTreeHasNoNextElement() {
        Iterator<String> iterator = new DepthFirstTree<String>(null).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void singleNodeTreeReturnsExactlyOneValue() {
        TreeNode<String> root =
                new TreeNode<>("only", Collections.emptyList());
        Iterator<String> iterator = new DepthFirstTree<>(root).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullValueIsStillAValidTreeElement() {
        TreeNode<String> root =
                new TreeNode<>(null, Collections.emptyList());
        Iterator<String> iterator = new DepthFirstTree<>(root).iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void eachIterableIteratorHasIndependentState() {
        DepthFirstTree<String> tree = new DepthFirstTree<>(sampleTree());
        Iterator<String> first = tree.iterator();
        Iterator<String> second = tree.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void removeIsNotSupported() {
        DepthFirstTree<String> tree = new DepthFirstTree<>(sampleTree());
        Iterator<String> iterator = tree.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    private static <T> java.util.List<T> drain(Iterator<T> iterator) {
        java.util.List<T> result = new java.util.ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
~~~

For graphs, add a test with cycle A → B → C → A and edge A → C. Starting from A must return each vertex only once:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class GraphDepthFirstIteratorTest {
    @Test
    void graphIteratorVisitsEachVertexOnceDespiteCycle() {
        Map<String, List<String>> adjacency = new HashMap<>();
        adjacency.put("A", Arrays.asList("B", "C"));
        adjacency.put("B", Collections.singletonList("C"));
        adjacency.put("C", Collections.singletonList("A"));

        GraphDepthFirstIterator<String> iterator =
                new GraphDepthFirstIterator<>("A", adjacency);
        List<String> actual = new ArrayList<>();
        iterator.forEachRemaining(actual::add);

        assertEquals(Arrays.asList("A", "B", "C"), actual);
    }
}
~~~

With neighbor order A as [B, C], B as [C], and C as [A], the iterator descends into B, then C; edges B → C and C → A are skipped because the vertices are already in `visited`.

## 9. Checklist when reviewing a DFS iterator

- Has the traversal order been clearly defined (preorder, postorder, or another order)?
- Does the stack store nodes or child iterators? Does the push order preserve the desired sibling order?
- Can **hasNext()** be called multiple times without losing an element?
- Does **next()** after exhaustion throw **NoSuchElementException**?
- Are null element values distinguished from the exhausted state?
- Have empty trees and single-node trees been tested?
- Does the graph version have a `visited` set and mark vertices upon push?
- Does vertex equality in `visited` match the domain model?
- Has the policy for structural modification during traversal been documented?

An explicit stack turns DFS state into data that the iterator can preserve across calls to **next()**. For trees, a stack of child iterators supports level-by-level backtracking and preserves preorder. For graphs, adding `visited` handles cycles and multiple paths to the same vertex. When contracts for ordering, exhaustion, and structural mutation are clearly specified, the iterator can traverse element by element without the caller managing the DFS algorithm directly.
