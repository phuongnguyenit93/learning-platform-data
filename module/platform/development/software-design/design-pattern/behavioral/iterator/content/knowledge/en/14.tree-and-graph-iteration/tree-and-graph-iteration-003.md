# Implementing a Breadth-First Iterator with a Queue

## Learning objectives

After this lesson, you can:

- Explain the level-by-level principle of Breadth-First Search (BFS).
- Use a FIFO queue to implement a BFS iterator for trees.
- Create independent iterators that maintain separate queue state for each traversal.
- Extend the algorithm to graphs using a `visited` set to handle cycles and duplicate edges.
- Analyze time and space complexity as well as policies for structural changes during traversal.
- Test BFS order, empty trees, skewed trees, cyclic graphs, and fail-fast iterators.

## What is breadth-first traversal?

Breadth-First Search (BFS) visits nodes according to their distance from the starting node. For a tree, the algorithm visits the root node first, then visits nodes at the next level from left to right (or in the child order defined by the collection). Only after visiting all nodes at the current level does the algorithm move down to a deeper level.

Example tree:

```text
             A
          /  |  \
         B   C   D
        / \      |
       E   F     G
```

The BFS order is `A, B, C, D, E, F, G`. This is level-by-level order, distinct from Depth-First Search (DFS), which goes deep down one branch before backtracking.

BFS is suitable when you need to:

- Find a path with the fewest edges in an unweighted graph.
- Process hierarchical structures tier by tier, such as directories, categories, or org charts.
- Find nodes closest to the starting node first.
- Broadcast or process information by level or neighborhood rings.

## Why does BFS use a FIFO queue?

A FIFO (First In, First Out) queue guarantees that a node discovered earlier will be processed earlier. When dequeuing a node, the algorithm enqueues its child nodes at the back of the queue. As a result, all nodes at the same level enter the queue before nodes at deeper levels.

General procedure:

1. Create an empty queue.
2. If there is a start node, add it to the queue.
3. While the queue is not empty, remove the node at the front of the queue.
4. Enqueue that node's children at the back of the queue in the chosen order.
5. Return the removed node to the client.
6. When the queue is empty, traversal is complete.

```mermaid
flowchart TD
    A[Start iterator] --> B{Has root node?}
    B -->|Yes| C[Enqueue root]
    B -->|No| H[Empty iterator]
    C --> D{Queue empty?}
    D -->|Yes| I[No more elements]
    D -->|No| E[Dequeue front node]
    E --> F[Enqueue child nodes at back]
    F --> G[Return dequeued node]
    G --> D
```

The queue holds nodes that have been discovered but not yet returned to the client. Because the queue is the state of a single traversal, each iterator must have its own queue.

## Simulating queue state

For the example tree above, the queue state changes as follows. The leftmost element is the next one to be removed.

| Step | Returned node | Nodes appended to back | Queue after step |
|---:|---|---|---|
| Init | — | A | `[A]` |
| 1 | A | B, C, D | `[B, C, D]` |
| 2 | B | E, F | `[C, D, E, F]` |
| 3 | C | — | `[D, E, F]` |
| 4 | D | G | `[E, F, G]` |
| 5 | E | — | `[F, G]` |
| 6 | F | — | `[G]` |
| 7 | G | — | `[]` |

After returning `A`, the queue holds all level-1 nodes. Nodes `E`, `F`, and `G` are added only after their respective level-1 parents are processed. Therefore, they cannot jump ahead of `C` or `D`.

## BFS iterator for trees

For a tree, each node has a list of child nodes. A tree has no cycles and every node (except the root) has exactly one parent, so the iterator does not need a `visited` set. It only needs a queue of pending nodes.

### State design

A `BreadthFirstIterator<E>` needs to keep:

- `queue`: nodes already discovered but not yet returned.
- `expectedModCount`: structural version at the time the iterator is created, if the tree chooses fail-fast behavior.
- Reference to the tree to read child lists and check the version.

`hasNext()` only checks whether the queue still contains nodes. It must not dequeue a node or add child nodes. `next()` removes the front node from the queue, appends its children to the back of the queue, and returns the node's value. If the queue is empty, `next()` throws `NoSuchElementException`.

### Complete Java example

The `BreadthFirstTree<E>` class below allows setting a root node and adding child nodes. `Node<E>` exposes only the value for reading; the child list is kept internal. The tree's default iterator is BFS.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Queue;

public final class BreadthFirstTree<E> implements Iterable<E> {
    public static final class Node<E> {
        private final E value;
        private final Object ownerToken;
        private final List<Node<E>> children = new ArrayList<>();

        private Node(E value, Object ownerToken) {
            this.value = value;
            this.ownerToken = ownerToken;
        }

        public E value() {
            return value;
        }
    }

    private final Object ownerToken = new Object();
    private Node<E> root;
    private int modCount;

    public Node<E> setRoot(E value) {
        if (root != null) {
            throw new IllegalStateException("Root already exists");
        }
        root = new Node<>(value, ownerToken);
        modCount++;
        return root;
    }

    public Node<E> addChild(Node<E> parent, E value) {
        if (parent == null || parent.ownerToken != ownerToken) {
            throw new IllegalArgumentException("Parent does not belong to this tree");
        }
        Node<E> child = new Node<>(value, ownerToken);
        parent.children.add(child);
        modCount++;
        return child;
    }

    public boolean isEmpty() {
        return root == null;
    }

    @Override
    public Iterator<E> iterator() {
        return new BreadthFirstIterator();
    }

    private final class BreadthFirstIterator implements Iterator<E> {
        private final Queue<Node<E>> pending = new ArrayDeque<>();
        private final int expectedModCount = modCount;

        private BreadthFirstIterator() {
            if (root != null) {
                pending.add(root);
            }
        }

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new ConcurrentModificationException();
            }
        }

        @Override
        public boolean hasNext() {
            checkForComodification();
            return !pending.isEmpty();
        }

        @Override
        public E next() {
            checkForComodification();
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<E> current = pending.remove();
            pending.addAll(current.children);
            return current.value;
        }
    }
}
```

Using the tree:

```java
BreadthFirstTree<String> tree = new BreadthFirstTree<>();
BreadthFirstTree.Node<String> root = tree.setRoot("A");

BreadthFirstTree.Node<String> b = tree.addChild(root, "B");
BreadthFirstTree.Node<String> c = tree.addChild(root, "C");
tree.addChild(root, "D");
tree.addChild(b, "E");
tree.addChild(b, "F");
tree.addChild(c, "G");

for (String value : tree) {
    System.out.println(value);
}
```

Output:

```text
A
B
C
D
E
F
G
```

### Why use Queue and ArrayDeque?

`Queue<Node<E>>` accurately expresses the algorithm's FIFO role. `ArrayDeque` is an efficient choice for a single-threaded queue: appending to the tail with `add` and removing from the head with `remove`. It does not allow `null` elements, but the queue stores `Node<E>` objects created with `new`, not `E` values; thus the tree can still hold `null` values if the contract allows.

Do not use `ArrayList.remove(0)` as a queue for BFS. Each removal from the front of the list may shift the remaining elements, adding unnecessary overhead. Also do not use `Stack` or LIFO structures because they produce DFS order instead of BFS.

## Why don't trees need `visited`?

In a valid tree, every node has only one path from the root and there are no cycles. When processing a node, its children cannot have been discovered from another branch. Thus, each child node only needs to be added to the queue once.

If the structure can share a node across multiple parents or has edges pointing back to already visited nodes, it is no longer a pure tree and exhibits graph characteristics. In that case, `visited` is needed to prevent a vertex from being added to the queue multiple times.

## Extending BFS to graphs

Graphs can contain cycles, self-loops, or multiple paths to the same vertex. Example:

```text
    A ----- B
    |     / |
    |    /  |
    C ----- D
```

If you only use a queue without marking visited vertices, the algorithm can enqueue `A` from `B`, then enqueue `B` from `A` forever. A `visited` set is needed to record already discovered vertices.

Important rule: mark a vertex as visited **immediately upon enqueueing**, do not wait until dequeueing it. This guarantees that a vertex is queued only once even if multiple edges point to it.

```mermaid
flowchart TD
    A[Initialize queue and visited] --> B[Mark start, enqueue start]
    B --> C{Queue empty?}
    C -->|Yes| H[Done]
    C -->|No| D[Dequeue vertex]
    D --> E[Inspect each neighbor]
    E --> F{Neighbor already visited?}
    F -->|Yes| E
    F -->|No| G[Mark visited and enqueue]
    G --> E
    E --> C
```

### Pseudocode for graph BFS

```text
queue = empty FIFO queue
visited = empty set

visited.add(start)
queue.add(start)

while queue is not empty:
    current = queue.removeFirst()
    visit(current)

    for each neighbor of current:
        if visited.add(neighbor):
            queue.addLast(neighbor)
```

`Set.add(value)` returns `true` when a new element is added. This result can be used to combine checking and marking in a single logical operation. For a graph with concurrent updates from multiple threads, `HashSet` and this queue themselves are not thread-safe; the example assumes the graph structure is stable during traversal.

### Graph BFS iterator example

The following example accepts an adjacency map, where each key is a vertex and the value is a collection of adjacent vertices. The iterator only traverses vertices reachable from `start`. It requires vertices to be non-null because `ArrayDeque` does not accept `null`.

```java
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class GraphTraversal {
    private GraphTraversal() {
    }

    public static <V> Iterator<V> breadthFirst(
            Map<V, ? extends Collection<V>> adjacency,
            V start) {
        Objects.requireNonNull(adjacency, "adjacency");
        Objects.requireNonNull(start, "start");

        return new Iterator<V>() {
            private final Queue<V> pending = new ArrayDeque<>();
            private final Set<V> visited = new HashSet<>();

            {
                visited.add(start);
                pending.add(start);
            }

            @Override
            public boolean hasNext() {
                return !pending.isEmpty();
            }

            @Override
            public V next() {
                if (pending.isEmpty()) {
                    throw new NoSuchElementException();
                }

                V current = pending.remove();
                Collection<V> neighbors = adjacency.get(current);
                if (neighbors != null) {
                    for (V neighbor : neighbors) {
                        Objects.requireNonNull(neighbor, "neighbor");
                        if (visited.add(neighbor)) {
                            pending.add(neighbor);
                        }
                    }
                }
                return current;
            }
        };
    }
}
```

Usage example:

```java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

Map<String, List<String>> graph = new LinkedHashMap<>();
graph.put("A", Arrays.asList("B", "C"));
graph.put("B", Arrays.asList("A", "D"));
graph.put("C", Arrays.asList("A", "D"));
graph.put("D", Arrays.asList("B", "C"));

Iterator<String> iterator = GraphTraversal.breadthFirst(graph, "A");
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

With the adjacency order above, the output is `A, B, C, D`. After processing `A`, both `B` and `C` are marked and queued. When processing `B`, the edge back to `A` is skipped because `A` is already in `visited`; `D` is added. When processing `C`, `D` has already been discovered so it is not added a second time.

The graph iterator in this example assumes the adjacency map and adjacency lists are not modified during traversal. If an adjacency list is modified while the `for` loop is reading it, the underlying collection's iterator may throw `ConcurrentModificationException`. If consistent fail-fast behavior across the whole graph is required, the graph class should manage a shared `modCount` and the iterator should capture `expectedModCount`. If concurrent updates are required, a snapshot or concurrent data structure must be chosen with clearly defined semantics.

## BFS order depends on child order

BFS guarantees level-by-level ordering, but the ordering among nodes at the same level depends on the order in which the collection returns children or neighbors.

In `BreadthFirstTree`, children are stored in an `ArrayList`, so the iterator traverses in child-insertion order. If replaced with a `HashSet`, the ordering among nodes at the same level is no longer guaranteed. For graphs, `LinkedHashMap` and ordered adjacency lists make results predictable; if using unordered maps or sets, BFS is still accurate with respect to distance, but the order among vertices at the same level can vary.

If the application requires deterministic results, document the neighbor-ordering rule, such as insertion order, ascending identifier, or a comparator. Neighbor lists can be sorted before adding to the queue, but sorting adds cost that must be accounted for in performance analysis.

## Time and space complexity

### Trees

For a tree with `n` nodes, each node is enqueued once and dequeued once. Each parent-child edge is also examined once. Since a non-empty tree has `n - 1` edges:

- Full tree traversal time: O(n).
- Auxiliary queue space: O(w), where `w` is the maximum number of nodes waiting at a level/frontier; in the worst case this can be O(n).
- The iterator returns elements one at a time, avoiding allocating an O(n) result list.

For very wide trees, the queue may hold nearly an entire level. For a tree skewed into a chain, the queue typically holds only one node at each step.

### Graphs

For a graph with `V` vertices and `E` edges, using an adjacency list and `visited`:

- Time: O(V + E) for the portion of the graph reachable from the start vertex.
- Auxiliary space: O(V) for `visited` and the queue in the worst case.
- Each vertex is enqueued at most once; each edge is examined at most once per stored direction.

If all connected components of a disconnected graph must be traversed, iterate over the entire vertex set. For each unvisited vertex, start a new BFS run while sharing `visited`. Total complexity remains O(V + E).

## Independent iterators and reusability

Every call to `iterator()` must create a new queue. If the collection stores the traversal queue in a shared field, two clients will interfere with each other's state.

```java
Iterator<String> first = tree.iterator();
Iterator<String> second = tree.iterator();

System.out.println(first.next());  // A
System.out.println(first.next());  // B
System.out.println(second.next()); // A
```

The second iterator starts over from the root because it has its own queue. Similarly, a second `for-each` loop over the tree creates a new iterator and traverses from the beginning if the tree has not changed.

Do not store a single `Iterator` inside the collection and return it for every `iterator()` call. That makes the collection single-pass and does not support nested traversals.

## Modifying the tree during traversal

In the `BreadthFirstTree` example, setting the root or adding a child modifies the structure. `modCount` increments after each successful operation. The iterator captures `expectedModCount` at creation and checks it before `hasNext()`/`next()`.

If a client adds a child node while an iterator is running, the old iterator throws `ConcurrentModificationException` on the next check. The client can create a new iterator to traverse the current structure.

Another policy is a snapshot iterator: when creating the iterator, capture a list of nodes in BFS order and iterate over the copy. Then tree modifications do not affect the ongoing traversal, though creating the iterator costs O(n) time and O(n) space. Choose one semantics and document it clearly.

Fail-fast is only best-effort. A plain `modCount` does not make the tree thread-safe, does not lock the structure during reads, and does not guarantee detecting all race conditions. If multiple threads update the tree concurrently, synchronize operations across the whole invariant or use an appropriate concurrent tree design.

## Common mistakes when implementing a BFS iterator

| Mistake | Consequence | Fix |
|---|---|---|
| Using a stack instead of a queue | The algorithm turns into DFS. | Use a FIFO queue. |
| Adding children to the front of the queue | Reverses processing order and breaks desired BFS order. | Append children to the back of the queue in the documented order. |
| `hasNext()` dequeues a node | Calling `hasNext()` multiple times loses elements. | Only check `!queue.isEmpty()`. |
| `next()` does not check for empty queue | Returns wrong value or throws an unexpected exception. | Throw `NoSuchElementException` when exhausted. |
| Storing the queue in the collection | Multiple iterators share cursor and pending state. | Create a new queue in each iterator. |
| Not using `visited` for graphs | Cycles can cause infinite loops; vertices with multiple incoming paths get queued repeatedly. | Mark upon enqueue. |
| Marking visited upon dequeue | A vertex can be enqueued multiple times before its first dequeue. | Mark immediately upon discovery and enqueue. |
| Using `null` as an exhaustion signal | Cannot distinguish null data from the end state. | Use `hasNext()` and throw `NoSuchElementException`. |
| Ignoring child/neighbor order | Ordering among nodes at the same level can be nondeterministic. | Document and test neighbor order. |
| Treating `modCount` as a synchronization lock | Data races and inconsistent tree state remain possible. | Use proper synchronization or concurrent structures. |

## Testing the BFS iterator

Tests should cover traversal order and boundary conditions:

| Case | Expected result |
|---|---|
| Empty tree | `hasNext()` returns `false`; `next()` throws `NoSuchElementException`. |
| Root only | Iterator returns the root exactly once. |
| Multi-level tree | Returns all nodes level by level. |
| Skewed chain tree | Returns from root to leaf along the chain. |
| Node with multiple children | Same-level order matches child-insertion order. |
| Two iterators on the same tree | Each iterator has an independent queue. |
| Adding a node after iterator creation | Old iterator fails fast per the class contract. |
| Cyclic graph | Each reachable vertex is returned only once. |
| Self-loop | Vertex is not re-added to the queue. |
| Two vertices pointing to the same vertex | Shared vertex appears only once. |
| Disconnected graph | Iterator from `start` returns only the reachable component; full graph requires an outer loop. |

JUnit 5 example for trees:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BreadthFirstTreeTest {
    @Test
    void visitsNodesLevelByLevel() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        BreadthFirstTree.Node<String> root = tree.setRoot("A");
        BreadthFirstTree.Node<String> b = tree.addChild(root, "B");
        BreadthFirstTree.Node<String> c = tree.addChild(root, "C");
        tree.addChild(root, "D");
        tree.addChild(b, "E");
        tree.addChild(b, "F");
        tree.addChild(c, "G");

        List<String> actual = new ArrayList<>();
        for (String value : tree) {
            actual.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C", "D", "E", "F", "G"), actual);
    }

    @Test
    void emptyTreeHasNoNext() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        Iterator<String> iterator = tree.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void eachIteratorHasItsOwnQueue() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        BreadthFirstTree.Node<String> root = tree.setRoot("A");
        tree.addChild(root, "B");
        tree.addChild(root, "C");

        Iterator<String> first = tree.iterator();
        Iterator<String> second = tree.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
    }

    @Test
    void structuralChangeInvalidatesExistingIterator() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        BreadthFirstTree.Node<String> root = tree.setRoot("A");
        Iterator<String> iterator = tree.iterator();

        tree.addChild(root, "B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void nullElementValueCanBeReturned() {
        BreadthFirstTree<String> tree = new BreadthFirstTree<>();
        tree.setRoot(null);

        Iterator<String> iterator = tree.iterator();
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
    }
}
```

Graph tests should confirm that cycles, self-loops, and multiple edges reaching the same vertex do not produce duplicate results:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class GraphTraversalTest {
    @Test
    void visitsReachableVerticesOnceDespiteCyclesAndSharedNeighbors() {
        Map<String, List<String>> graph = new LinkedHashMap<>();
        graph.put("A", Arrays.asList("A", "B", "C"));
        graph.put("B", Arrays.asList("A", "D"));
        graph.put("C", Arrays.asList("A", "D"));
        graph.put("D", Arrays.asList("B", "C"));
        graph.put("Unreachable", List.of("Unreachable"));

        Iterator<String> iterator = GraphTraversal.breadthFirst(graph, "A");
        List<String> actual = new ArrayList<>();
        while (iterator.hasNext()) {
            actual.add(iterator.next());
        }

        assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
    }
}
```

Using a `LinkedHashMap` with ordered adjacency lists makes assertions about specific order among same-level vertices deterministic. `List.of` in the test requires Java 9 or higher; if the project uses Java 8, replace it with `Collections.singletonList`.

## Conclusion

A BFS iterator uses a FIFO queue to return nodes level by level. For trees, the iterator only needs a queue of pending nodes; for graphs, it also needs a `visited` set and must mark vertices immediately upon enqueueing to avoid cycles and duplicate elements. Each iterator must own its own queue, `hasNext()` must not mutate state, and `next()` must throw `NoSuchElementException` when exhausted. Document child/neighbor ordering, structural modification policies, and memory costs; use fail-fast as a best-effort bug-detection mechanism rather than a substitute for thread synchronization.
