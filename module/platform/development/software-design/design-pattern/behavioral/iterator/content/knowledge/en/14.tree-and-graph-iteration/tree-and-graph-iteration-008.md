# Specifying Traversal Order, Memory Costs, and Behavior on Structural Changes

In the **Tree, Graph, and Hierarchical Structure Traversal** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, a tree or graph iterator needs to declare three things before clients use it: the order in which elements are returned, how much state the iterator must retain, and what happens if the data structure changes during traversal. These three decisions directly affect output, performance, and program safety.

Unlike a linear list, trees and graphs have multiple paths. A tree can be traversed depth-first or breadth-first; a graph can also have cycles, multiple paths to the same vertex, and disconnected components. Therefore, an iterator must specify ordering rules and how repeated visits are prevented before returning elements.

## 1. Traversal order is part of the iterator contract

For a hierarchical structure, the same set of nodes can produce different output sequences depending on the traversal strategy. An iterator should not leave the client guessing the order; the method name or API documentation should state the strategy being used.

Common strategies:

| Strategy | Traversal pattern | Suitable use cases |
|---|---|---|
| Preorder DFS | Visit current node first, then traverse subtrees sequentially | Traversing hierarchies, printing trees, processing parent before children. |
| Postorder DFS | Traverse subtrees first, then visit current node | Computing directory sizes, freeing structures bottom-up, computing results dependent on children. |
| Inorder DFS | For binary trees: traverse left, current node, then right | Traversing binary search trees in key order. |
| BFS (level order) | Traverse tier by tier, from near the root outward | Finding fewest-edge paths in unweighted graphs, level-by-level processing. |

`Inorder` has a standard meaning for binary trees because each node has a left branch and a right branch. For general trees with an arbitrary number of children, define a dedicated order rather than assuming `inorder`.

Consider this tree:

```text
             A
           / | \
          B  C  D
         / \    |
        E   F   G
```

If each node's children are ordered from left to right:

- Preorder DFS: `A, B, E, F, C, D, G`.
- Postorder DFS: `E, F, B, C, G, D, A`.
- BFS: `A, B, C, D, E, F, G`.

All three orders are valid and serve different purposes. If the client needs parent before children, preorder is usually suitable. If the parent node's result depends on child results, postorder is more natural. If tier-by-tier processing or fewest-edge paths are needed, BFS is the right choice.

## 2. Child and neighbor ordering must be deterministic

DFS and BFS determine only how deep or wide to search; the exact order among branches also depends on the order in which the structure provides child nodes or neighbors.

For example, if `A` has children in order `[B, C, D]`, preorder visits `B` before `C`, then `D`. If the same children are stored in a `HashSet`, iteration order is not guaranteed. Results can vary across runs or implementations.

For deterministic output:

- Use a `List` or an explicitly ordered structure to store child nodes.
- For graphs, store neighbor lists in a specified order, or sort neighbors before adding them to the frontier.
- If ordering by key or name is a business requirement, specify the comparison rule and tie-breaking for equal elements.
- Do not rely on the accidental ordering of an unordered collection.

Sorting neighbors has an additional cost. If a vertex has `d` neighbors, sorting that list costs `O(d log d)`. Across the entire graph, this adds `O(Σ d(v) log d(v))` on top of the baseline `O(V + E)` traversal cost.

## 3. DFS uses a stack, BFS uses a queue

The two common strategies differ primarily in the frontier data structure—where discovered-but-unprocessed nodes are kept.

**DFS (Depth-First Search)** uses a stack. When popping a node, the iterator pushes its children onto the stack. With a LIFO stack, if children must be visited left-to-right, push them in reverse order.

**BFS (Breadth-First Search)** uses a queue. When dequeueing a node, the iterator appends unvisited neighbors to the back of the queue. FIFO guarantees all nodes at a closer tier are processed before deeper tiers.

| Property | DFS | BFS |
|---|---|---|
| Frontier | Stack | Queue |
| Order | Go deep down one branch then backtrack | Process tier by tier |
| Frontier memory on trees | Typically tied to height and pending branches; can reach `O(n)` in wide cases | `O(w)`, where `w` is maximum level width; worst case `O(n)` |
| Graphs | Stack and `visited` set may require `O(V)` | Queue and `visited` set may require `O(V)` |
| Typical uses | Deep structural inspection, cycle checks, postfix processing | Layer-based lookup, fewest-edge paths in unweighted graphs |

For trees, recursive DFS typically uses a call stack of depth `O(h)`, where `h` is tree height. Iterative DFS on general trees must retain pending child nodes; frontier state can grow with branching factor up to `O(n)`. Do not claim that every DFS implementation uses only `O(h)` space.

## 4. Implementing iterative preorder DFS for a tree

The example below uses a general tree. Each node stores an ordered list of children. The iterator uses an `ArrayDeque` as a stack, returning parent nodes before their children.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class TreeNode<T> {
    private final T value;
    private final List<TreeNode<T>> children = new ArrayList<>();

    TreeNode(T value) {
        this.value = value;
    }

    T value() {
        return value;
    }

    List<TreeNode<T>> children() {
        return List.copyOf(children);
    }

    void addChild(TreeNode<T> child) {
        children.add(Objects.requireNonNull(child, "child"));
    }
}

final class PreorderIterator<T> implements Iterator<T> {
    private final Deque<TreeNode<T>> pending = new ArrayDeque<>();

    PreorderIterator(TreeNode<T> root) {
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
            throw new NoSuchElementException("Tree traversal is exhausted");
        }

        TreeNode<T> current = pending.pop();
        List<TreeNode<T>> children = current.children();

        // Stack is LIFO: push in reverse order so the left child is popped first.
        for (int i = children.size() - 1; i >= 0; i--) {
            pending.push(children.get(i));
        }

        return current.value();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "PreorderIterator does not support removing nodes"
        );
    }
}
```

`children()` returns an unmodifiable copy of the child list at the time it is called. In `next()`, the iterator snapshots the current node's child list and pushes the nodes onto the stack in reverse order. This preserves left-to-right preorder. The illustrative class has no lock or version counter; the example's usage contract requires not adding or removing nodes while an iterator is active. Copying one node's child list is not a snapshot of the entire tree.

The snippet demonstrates traversing an acyclic tree that does not share a child node under multiple parents. It does not yet implement tree-wide modification detection; later sections define appropriate mutation policies. If a general graph with cycles or multiple paths to the same vertex is allowed, add a `visited` set as in graph traversal.

The example uses `List.copyOf()`, available since Java 10. Copying the child list at each node prevents the iterator from depending on a list view that could be mutated while pushing children. The total number of elements copied across a traversal is proportional to the number of edges in the tree, while the largest temporary copy is proportional to the child count of a single node.

## 5. Implementing BFS for graphs and avoiding revisits

Graphs can contain cycles. If an iterator pushes every neighbor into the queue without recording discovered vertices, it can add a vertex multiple times or loop infinitely.

For unweighted graphs, BFS typically retains:

- `queue`: discovered vertices not yet processed.
- `visited`: discovered vertices, so the same vertex is not queued multiple times.
- `graph`: source providing neighbor lists in a specified order.

The code below shows the core of a BFS iterator. `Graph<V>` is an abstraction with a `neighbors(vertex)` method returning neighbors in the declared order.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

interface Graph<V> {
    Iterable<V> neighbors(V vertex);
}

final class BreadthFirstIterator<V> implements Iterator<V> {
    private final Graph<V> graph;
    private final Deque<V> queue = new ArrayDeque<>();
    private final Set<V> visited = new HashSet<>();

    BreadthFirstIterator(Graph<V> graph, V start) {
        this.graph = Objects.requireNonNull(graph, "graph");
        V initial = Objects.requireNonNull(start, "start");
        visited.add(initial);
        queue.addLast(initial);
    }

    @Override
    public boolean hasNext() {
        return !queue.isEmpty();
    }

    @Override
    public V next() {
        if (!hasNext()) {
            throw new NoSuchElementException("Reachable portion is exhausted");
        }

        V current = queue.removeFirst();
        Iterable<V> neighbors = Objects.requireNonNull(
            graph.neighbors(current), "neighbors"
        );
        for (V neighbor : neighbors) {
            V nextVertex = Objects.requireNonNull(neighbor, "neighbor");
            if (visited.add(nextVertex)) {
                queue.addLast(nextVertex);
            }
        }

        return current;
    }
}
```

In this example, `visited.add(neighbor)` both checks and marks a new vertex. `Set.add()` returns `false` if the vertex is already in the set, so that vertex is not queued again. Marking immediately upon adding to the queue prevents two parent vertices from both placing the same neighbor into the queue before it is dequeued.

`HashSet` requires vertices to have consistent `equals()` and `hashCode()`. If the vertex type has a dedicated identifier, base both methods on that identifier. Otherwise, two objects representing the same vertex may be treated as distinct vertices. This example requires `graph`, `start`, neighbor lists, and every vertex to be non-null.

The iterator above traverses only vertices reachable from `start`. For disconnected graphs, traversing every connected component requires an outer loop picking an unvisited vertex as each new starting point while sharing the same `visited` set across the whole traversal.

## 6. Time and space complexity

Notation:

- `V`: number of vertices in the graph.
- `E`: number of edges in the graph.
- `n`: number of nodes in the tree.
- `h`: height of the tree.
- `w`: maximum width of a tree level.

With an adjacency-list representation, DFS and BFS visit each vertex at most once and inspect each edge at most a constant number of times (depending on whether the graph is directed or undirected). Thus, full-graph traversal takes `O(V + E)` time. An iterator starting from one vertex covers only the reachable portion; if that portion has `V_r` vertices and `E_r` edges, the traversal cost is `O(V_r + E_r)`. Traversing a disconnected graph completely requires an outer loop starting from each unvisited vertex.

| Strategy | Time | Typical auxiliary space | Notes |
|---|---:|---:|---|
| Preorder DFS on a tree | `O(n)` | Frontier stack up to `O(n)` in general cases; recursive DFS uses `O(h)` call stack | Each node is visited once. |
| Postorder DFS on a tree | `O(n)` | `O(h)` for recursive implementation; iterative needs stack and backtracking state | Needs to know when all children have been processed. |
| BFS on a tree | `O(n)` | `O(w)`, up to `O(n)` | Queue may hold most of a single level. |
| DFS on a graph | `O(V + E)` | `O(V)` for `visited` and frontier in worst case | Must handle cycles and revisits. |
| BFS on a graph | `O(V + E)` | `O(V)` for `visited` and queue in worst case | Finds fewest-edge path in unweighted graphs if predecessors are tracked. |
| Eager result list creation | `O(V_r)` to traverse and store reachable part | `O(V_r)` for the full result | If traversing all components, replace `V_r` with `V`. |

The space figures above exclude the underlying tree or graph itself. If the iterator copies all adjacency lists or the whole tree at creation time, the snapshot cost is also `O(V + E)` for a graph or `O(n)` for a tree.

For directed graphs, each edge is usually examined from its source vertex. For undirected graphs stored bidirectionally in adjacency lists, each edge usually appears in both endpoints' lists; that only increases edge inspections by a constant factor, so asymptotic complexity remains `O(V + E)`.

## 7. Lazy iterators and eager result list creation

A lazy iterator computes the next element when the client calls `next()`. It only needs to hold the frontier, the `visited` set, and current state. This approach is appropriate when:

- The client may stop early after a few elements.
- The structure is large and holding the entire output is undesirable.
- Each element needs to be processed as soon as it is discovered.

An alternative is traversing the entire tree/graph upfront and storing results in a `List<V>`. An eager approach makes re-reading results easy for multiple clients, but requires `O(V_r)` extra memory for the reachable portion and must define snapshot timing. If traversing the entire graph, storing the results costs `O(V)`.

```java
List<String> traversalOrder = new ArrayList<>();
Iterator<String> iterator = new BreadthFirstIterator<>(graph, start);

iterator.forEachRemaining(traversalOrder::add);

// Can re-iterate the materialized result.
for (String vertex : traversalOrder) {
    System.out.println(vertex);
}
```

Do not materialize a full result list if the client only needs to find the first matching element. In that case, a lazy iterator lets the caller stop as soon as a match is found, reducing actual work and memory.

## 8. Structural modifications while an iterator is active

A tree or graph can change while an iterator is traversing: adding/removing nodes, adding/removing edges, reparenting a node, or modifying a neighbor list. These changes affect the frontier, the `visited` set, and output order.

For example, BFS has already queued `A`'s neighbors `B` and `C`. If another thread adds edge `A -> D` after `A` was processed, the iterator may never discover `D` if it does not revisit `A`. If an edge leading to a pending vertex is removed, the iterator may still return that vertex because it was already queued earlier.

No single behavior applies automatically to every tree/graph iterator. The API must choose and declare a mutation policy:

1. Fail-fast: detect structural modification and throw an error.
2. Snapshot: traverse a copy captured at a point in time.
3. Weakly consistent: allow concurrent modification and define that the iterator may reflect partial updates.
4. External locking: require clients to lock the structure for the entire traversal.

Do not let an iterator silently mix these policies. Clients need to know whether they are reading a stable version or a structure that can mutate during traversal.

## 9. Fail-fast policy

A fail-fast iterator typically stores a structural version counter at creation time, such as `expectedModCount`. On each structural change, the collection increments `modCount`. Before the next traversal step, the iterator compares the two values; if they differ, it throws `ConcurrentModificationException`.

```java
final class MutableTree<T> {
    private int modCount;

    void addChild(TreeNode<T> parent, TreeNode<T> child) {
        parent.addChild(child);
        modCount++;
    }

    int modificationCount() {
        return modCount;
    }
}

// Inside the iterator:
private final int expectedModCount = tree.modificationCount();

private void checkForComodification() {
    if (expectedModCount != tree.modificationCount()) {
        throw new ConcurrentModificationException();
    }
}
```

This is a sketch of the mechanism, not a complete class: every structural mutation path must update the same counter, and the iterator must check at the appropriate points. If clients have a supported removal operation on the iterator, the iterator must update `expectedModCount` after performing its own modification.

Fail-fast helps catch certain usage bugs during development, but it is only best-effort. It is not a lock, does not make data thread-safe across threads, and does not guarantee detecting every concurrent modification. Do not write business logic that depends on reliably receiving `ConcurrentModificationException`.

## 10. Snapshot policy

A snapshot iterator traverses a copy of the structure taken at a specific point in time. Subsequent structural modifications do not alter the elements or edges seen by the snapshot traversal. If the underlying structure can be mutated concurrently, the copy must be taken under the same lock used by writers, or from an inherently immutable structure; unsynchronized copying while a writer mutates can produce an inconsistent snapshot or fail.

For example, adjacency lists can be copied before creating the iterator:

```java
Map<String, List<String>> snapshot = new HashMap<>();

for (Map.Entry<String, List<String>> entry : graph.entrySet()) {
    snapshot.put(entry.getKey(), List.copyOf(entry.getValue()));
}
```

Once the snapshot is created, BFS can use `snapshot` to traverse without being affected by edges added or removed in the original map. Creating the snapshot requires time and memory proportional to structure size, typically `O(V + E)`.

This is a shallow snapshot if vertex objects are mutable. Adjacency lists are copied, but vertex objects can still be the same references. If vertex properties change and affect results, clarify whether the snapshot covers object state or only link structure.

Snapshots fit cases needing stable results, long processing outside lock scope, or multiple clients reading the same structure version. Snapshot creation cost can be significant for large graphs or frequent updates.

## 11. Weakly consistent policy and external locking

A weakly consistent iterator allows the collection to change during traversal without requiring a full snapshot and without throwing `ConcurrentModificationException` solely due to that modification. The iterator may reflect some updates per the specific collection's contract; it does not guarantee seeing all changes made after iterator creation.

For instance, in Java, iterators of certain concurrent collections such as `ConcurrentHashMap` are weakly consistent. This policy is engineered for that collection type; it cannot be automatically assumed for a custom tree or graph iterator.

If a traversal must proceed without interleaved structural modifications, external locking can be used:

```java
synchronized (graphLock) {
    Iterator<String> iterator = new BreadthFirstIterator<>(graph, start);
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
```

Every operation modifying the graph must acquire the same `graphLock`. If only the traversing thread acquires the lock while writers ignore it, the lock block does not protect the structure. Holding a lock for a long time also stalls writers; if element processing takes long, consider a snapshot.

| Policy | Changes during traversal | Pros | Trade-offs |
|---|---|---|---|
| Fail-fast | Best-effort detection and exception thrown | Easy to catch programming mistakes | Not synchronization; no guarantee to catch all changes. |
| Snapshot | Does not reflect structural changes after capture time | Stable, repeatable output | Costs time and memory to copy. |
| Weakly consistent | May reflect partial updates per contract | Allows reads concurrent with updates | Output is not a single point-in-time snapshot. |
| External locking | Prevents threads obeying the same lock from mutating during traversal | Protects traversal over stable state | Can reduce concurrency and increase wait times. |

## 12. Testing ordering and state cost

Testing tree/graph iterators must verify both ordering and edge cases. For trees, check empty trees, single-node trees, multi-branch trees, and child order. For graphs, check cycles, duplicate edges, disconnected vertices, and starting vertices with no neighbors.

Tests for preorder and BFS order can be written as follows (assuming the tree/graph classes are in the same package as the tests):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class TreeAndGraphIteratorTest {
    @Test
    void preorderVisitsParentBeforeChildrenInDeclaredOrder() {
        TreeNode<String> root = new TreeNode<>("A");
        TreeNode<String> b = new TreeNode<>("B");
        TreeNode<String> c = new TreeNode<>("C");
        TreeNode<String> d = new TreeNode<>("D");
        root.addChild(b);
        root.addChild(c);
        root.addChild(d);
        b.addChild(new TreeNode<>("E"));
        b.addChild(new TreeNode<>("F"));
        d.addChild(new TreeNode<>("G"));

        List<String> result = new ArrayList<>();
        new PreorderIterator<>(root).forEachRemaining(result::add);

        assertEquals(List.of("A", "B", "E", "F", "C", "D", "G"), result);
    }

    @Test
    void emptyTreeIteratorHasNoNextElement() {
        Iterator<String> iterator = new PreorderIterator<>(null);

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void breadthFirstTraversalVisitsEachReachableVertexOnce() {
        Graph<String> graph = vertex -> switch (vertex) {
            case "A" -> List.of("B", "C");
            case "B" -> List.of("A", "D");
            case "C" -> List.of("A", "D");
            case "D" -> List.of("B", "C");
            default -> List.of();
        };

        List<String> result = new ArrayList<>();
        new BreadthFirstIterator<>(graph, "A").forEachRemaining(result::add);

        assertEquals(List.of("A", "B", "C", "D"), result);
    }

    @Test
    void breadthFirstTraversalDoesNotVisitDisconnectedVertices() {
        Graph<String> graph = vertex -> switch (vertex) {
            case "A" -> List.of("B");
            case "B" -> List.of("A");
            case "X" -> List.of("Y");
            case "Y" -> List.of("X");
            default -> List.of();
        };

        List<String> result = new ArrayList<>();
        new BreadthFirstIterator<>(graph, "A").forEachRemaining(result::add);

        assertEquals(List.of("A", "B"), result);
    }
}
```

The test uses Java 14+ switch expressions. If the project targets an older Java version, replace it with a `switch` statement or a `Map<String, List<String>>` adjacency list. Testing BFS with cycles confirms `visited` prevents repeated visits; testing disconnected graphs confirms an iterator from a start vertex returns only reachable vertices.

To test mutation policies, dedicated tests can be added:

- Fail-fast: create an iterator, mutate the structure, verify the next operation throws per the implementation's contract.
- Snapshot: create a snapshot, mutate the original graph, verify the snapshot iterator still returns the captured structure.
- Weakly consistent: test only the guarantees declared by the specific collection's documentation; do not assert a single exact output across all schedules.
- External locking: use `CountDownLatch` or `CyclicBarrier` to verify writers block while a reader holds the shared lock.

## 13. Checklist for designing tree and graph iterators

- Declare the traversal strategy: preorder, postorder, inorder, DFS, or BFS.
- Specify child or neighbor ordering; do not rely on unordered collections when deterministic output is required.
- For graphs, use `visited` to avoid cycles and repeated visits.
- Specify whether the iterator traverses one reachable component or the entire graph, including disconnected components.
- Estimate frontier, `visited`, and snapshot costs relative to structure size.
- Choose a lazy iterator when processing one element at a time; choose an eager snapshot when results must be stored and re-iterated.
- Declare the policy for structural modification: fail-fast, snapshot, weakly consistent, or external locking.
- If using external locking, ensure all writers obey the same lock.
- Test empty trees, single-node trees, multi-branch trees, cyclic graphs, disconnected graphs, and mutation behavior.

## Key takeaways

Tree and graph iterators must clearly specify traversal order, retained state, and the contract when structure changes. DFS uses a stack to go deep; BFS uses a queue to traverse level by level. For graphs, `visited` prevents cycles and ensures each reachable vertex is discovered once. Traversal cost using an adjacency list is `O(V + E)`; auxiliary memory depends on the frontier, the `visited` set, and whether a snapshot is created. When the structure can change, explicitly choose fail-fast, snapshot, weakly consistent, or external locking so clients know precisely what data the iterator can return.
