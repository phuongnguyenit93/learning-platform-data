# Traversing Cyclic Graphs with a Visited Set

A graph can contain cycles: starting from one vertex, we can follow edges and return to a vertex encountered earlier. Therefore, a traversal algorithm cannot simply take the next vertex and continue indefinitely. Each traversal must record the vertices already discovered using a `visited` set. Before placing a vertex into a queue or stack, the algorithm checks whether that vertex has already been visited.

The `visited` set ensures each vertex enters processing only once. Consequently, BFS and DFS terminate even when the graph has cycles, self-loops, or multiple paths leading to the same vertex. When implementing a graph iterator, `visited` state belongs to each individual iterator, while the vertex and edge structure is shared from the graph.

After this lesson, you can:

- Explain why graph traversal requires a visited-vertex set.
- Implement BFS and DFS to handle cyclic graphs.
- Distinguish the timing of marking visited when placing a vertex into a queue/stack.
- Build an `Iterator` or `Iterable` for graph traversal.
- Handle directed graphs, undirected graphs, self-loops, and multiple connected components.
- Distinguish graph traversal from the cycle-detection problem.
- Test traversal order, duplicate-vertex avoidance, and edge cases with JUnit 5.

## 1. Why does a cyclic graph need `visited`?

In a tree, if the structure is truly a tree and each node has only one parent path, descending to child nodes cannot loop back to an ancestor. General graphs do not have that guarantee. A cycle can cause an algorithm to revisit an already processed vertex:

```text
      A ----> B
      ^       |
      |       v
      D <---- C
```

If an algorithm simply follows every outgoing edge without recording state, the path `A -> B -> C -> D -> A` can repeat forever. An acyclic graph can still have multiple distinct paths leading to the same vertex:

```text
        A
       / \
      B   C
       \ /
        D
```

Vertex `D` is discovered from both `B` and `C`. Without `visited`, the algorithm could process `D` multiple times and keep expanding its edges repeatedly.

The general rule is:

1. Upon discovering a vertex for the first time, mark it as visited.
2. Enqueue or push only unvisited vertices into the queue or stack.
3. Process pending vertices until the waiting structure is empty.

With `Set<V> visited`, the operation `visited.add(vertex)` both checks and marks. If the result is `true`, this is the first time encountering the vertex and it can be added to the waiting structure. If the result is `false`, the vertex has already been recorded and does not need to be added again.

## 2. Distinguishing discovery, queueing, and processing

In BFS and DFS, a vertex can be discovered before it is processed. Three moments must be distinguished:

- **Discovery:** the algorithm encounters the vertex across an edge.
- **Marking visited:** recording the vertex in `visited` so other paths do not add it again.
- **Processing:** removing the vertex from the queue/stack and performing the algorithm's work.

With BFS, mark immediately when adding the vertex to the queue. If you mark only when dequeueing, multiple parent vertices can simultaneously add the same vertex to the queue before it gets processed. This increases duplicate entries in the queue and forces extra duplicate checks.

```text
BFS starting at A:

1. visited = {A}, queue = [A]
2. Remove A; encounter B and C -> mark immediately, queue = [B, C]
3. Remove B; encounter D -> mark, queue = [C, D]
4. Remove C; encounter D, but D is already visited -> skip
5. Remove D; if A is encountered, A is already visited -> skip
6. Queue empty -> terminate
```

With stack-based DFS, also mark upon pushing a vertex onto the stack. This prevents a vertex from being pushed by multiple branches before it is popped.

## 3. BFS traversal using a queue

Breadth-First Search (BFS) traverses by distance layers measured from the start vertex. It uses a FIFO queue: a vertex discovered earlier is processed earlier.

```java
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

static <V> List<V> breadthFirstOrder(
        Map<V, ? extends Collection<V>> graph,
        V start) {

    Objects.requireNonNull(start, "start");
    if (!graph.containsKey(start)) {
        throw new IllegalArgumentException("Unknown start vertex: " + start);
    }

    Set<V> visited = new HashSet<>();
    Queue<V> queue = new ArrayDeque<>();
    List<V> order = new ArrayList<>();

    visited.add(start);
    queue.add(start);

    while (!queue.isEmpty()) {
        V current = queue.remove();
        order.add(current);

        Collection<? extends V> neighbors = graph.get(current);
        if (neighbors != null) {
            for (V neighbor : neighbors) {
                if (visited.add(neighbor)) {
                    queue.add(neighbor);
                }
            }
        }
    }

    return order;
}
```

`visited.add(neighbor)` is the decision point: `neighbor` is enqueued only when insertion succeeds. Therefore, each vertex is queued once, even with self-loops or multiple edges pointing to it.

Directed graph example:

```text
A -> B
|    |
v    v
C -> D -> A
```

From `A`, BFS visits `A`, then adjacent vertices `B` and `C`, then `D`. When processing `D`, the edge back to `A` is skipped because `A` is already in `visited`. The exact order among vertices in the same layer depends on the iteration order of neighbors in the data structure.

## 4. DFS traversal using a stack

Depth-First Search (DFS) descends along one branch before backtracking. It can be implemented recursively or with an explicit stack. The iterative version avoids call stack overflow on very deep graphs:

```java
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

static <V> List<V> depthFirstOrder(
        Map<V, ? extends Collection<V>> graph,
        V start) {

    Objects.requireNonNull(start, "start");
    if (!graph.containsKey(start)) {
        throw new IllegalArgumentException("Unknown start vertex: " + start);
    }

    Set<V> visited = new HashSet<>();
    List<V> order = new ArrayList<>();
    visited.add(start);
    order.add(start);

    Deque<Iterator<? extends V>> stack = new ArrayDeque<>();
    Collection<? extends V> firstNeighbors = graph.get(start);
    if (firstNeighbors != null) {
        stack.push(firstNeighbors.iterator());
    }

    while (!stack.isEmpty()) {
        Iterator<? extends V> neighbors = stack.peek();
        if (!neighbors.hasNext()) {
            stack.pop();
            continue;
        }

        V neighbor = neighbors.next();
        if (visited.add(neighbor)) {
            order.add(neighbor);
            Collection<? extends V> nextNeighbors = graph.get(neighbor);
            if (nextNeighbors != null) {
                stack.push(nextNeighbors.iterator());
            }
        }
    }

    return order;
}
```

The code uses a stack of neighbor iterators to replicate recursive DFS calls faithfully: each frame remembers the current vertex's iterator; the algorithm descends into an unvisited neighbor before continuing to the next neighbor. This preserves traversal order matching the neighbor collection's order and avoids pushing the same vertex onto the stack from multiple branches.

DFS must also mark a vertex upon discovery and before descending into it. If marked only after processing finishes, a vertex could be discovered from multiple open branches and processed repeatedly.

## 5. Implementing a BFS `Iterator` for a graph

BFS traversal state can be encapsulated into an iterator. The iterator maintains its own queue of pending vertices and its own `visited` set. The example below uses `LinkedHashMap` and `LinkedHashSet` to preserve edge insertion order, making output predictable for learning and testing.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collection;
import java.util.ConcurrentModificationException;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class Graph<V> {
    private final Map<V, Set<V>> outgoing = new LinkedHashMap<>();
    private int modCount;

    public void addVertex(V vertex) {
        Objects.requireNonNull(vertex, "vertex");
        if (!outgoing.containsKey(vertex)) {
            outgoing.put(vertex, new LinkedHashSet<>());
            modCount++;
        }
    }

    public void addDirectedEdge(V from, V to) {
        addVertex(from);
        addVertex(to);
        if (outgoing.get(from).add(to)) {
            modCount++;
        }
    }

    public void addUndirectedEdge(V first, V second) {
        addDirectedEdge(first, second);
        addDirectedEdge(second, first);
    }

    public Iterator<V> breadthFirstIterator(V start) {
        Objects.requireNonNull(start, "start");
        if (!outgoing.containsKey(start)) {
            throw new IllegalArgumentException("Unknown start vertex: " + start);
        }

        return new Iterator<V>() {
            private final Queue<V> pending = new ArrayDeque<>();
            private final Set<V> visited = new HashSet<>();
            private final int expectedModCount = modCount;

            {
                visited.add(start);
                pending.add(start);
            }

            private void checkForComodification() {
                if (modCount != expectedModCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return !pending.isEmpty();
            }

            @Override
            public V next() {
                checkForComodification();
                if (pending.isEmpty()) {
                    throw new NoSuchElementException();
                }

                V current = pending.remove();
                for (V neighbor : outgoing.get(current)) {
                    if (visited.add(neighbor)) {
                        pending.add(neighbor);
                    }
                }
                return current;
            }
        };
    }

    public Iterable<V> breadthFirst(V start) {
        return () -> breadthFirstIterator(start);
    }

    public List<V> depthFirstOrder(V start) {
        Objects.requireNonNull(start, "start");
        if (!outgoing.containsKey(start)) {
            throw new IllegalArgumentException("Unknown start vertex: " + start);
        }

        Set<V> visited = new HashSet<>();
        List<V> order = new ArrayList<>();
        visited.add(start);
        order.add(start);
        Deque<Iterator<V>> frames = new ArrayDeque<>();
        frames.push(outgoing.get(start).iterator());

        while (!frames.isEmpty()) {
            Iterator<V> neighbors = frames.peek();
            if (!neighbors.hasNext()) {
                frames.pop();
                continue;
            }

            V neighbor = neighbors.next();
            if (visited.add(neighbor)) {
                order.add(neighbor);
                frames.push(outgoing.get(neighbor).iterator());
            }
        }
        return order;
    }
}
```

The iterator traverses only vertices reachable from `start`. If the graph has multiple connected components, vertices unreachable from `start` will not appear in this traversal. To traverse the entire graph, an outer loop is needed to pick each unvisited vertex as a new root while sharing the same `visited` set across the traversal forest.

`breadthFirst()` returns an `Iterable`, so each call to `iterator()` creates a fresh BFS run with its own queue and `visited` set. Two iterators can start at the same vertex without sharing traversal state. However, both still reference the same `Graph`; if the graph changes structurally while an iterator is running, this example uses `modCount` to detect it and throw `ConcurrentModificationException` in a best-effort fail-fast manner. `modCount` is not a synchronization lock and does not make `Graph` thread-safe under concurrent access; if concurrency is needed, synchronize or use a data structure with an appropriate concurrency policy.

## 6. Directed, undirected graphs, and special cases

The `visited` set works for both directed and undirected graphs. The difference lies in how edges are stored:

- Directed graphs store edge `u -> v` without automatically adding edge `v -> u`.
- Undirected graphs typically store both directions `u -> v` and `v -> u`.

In an undirected graph, when traversing from `A` to `B`, `B`'s neighbor list contains `A`. Because `A` has already been marked, the algorithm skips that backward edge. This is normal behavior, not an error.

Cases to keep in mind:

| Case | Behavior of `visited` |
| --- | --- |
| Long multi-vertex cycle | Start vertex is already visited so the returning edge is skipped |
| Self-loop `A -> A` | `A` is already visited before inspecting neighbors, so it is not queued again |
| Two edges pointing to the same vertex | First insertion succeeds; subsequent `visited.add()` returns `false` |
| Multiple branches converging at one vertex | Only the first discovering branch places the vertex in the queue/stack |
| Isolated vertex | Visited if selected as the starting point |
| Component disconnected from start vertex | Not visited in a single BFS/DFS run from that start vertex |

In the `Graph<V>` example, neighbors are stored in a `LinkedHashSet`, so duplicate edges are not stored twice. Even when the structure deduplicates parallel edges, `visited` is still necessary because cycles and multiple paths can lead to the same vertex.

## 7. Traversing an entire multi-component graph

BFS or DFS starting at one vertex visits only the component reachable from that vertex along edge directions. To process every vertex, including disconnected components, an outer loop is required:

```java
import java.util.ArrayList;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Set;

static <V> List<V> breadthFirstForest(
        Map<V, ? extends Collection<V>> graph) {

    Set<V> visited = new HashSet<>();
    List<V> order = new ArrayList<>();

    for (V root : graph.keySet()) {
        if (!visited.add(root)) {
            continue;
        }

        Queue<V> queue = new ArrayDeque<>();
        queue.add(root);

        while (!queue.isEmpty()) {
            V current = queue.remove();
            order.add(current);

            Collection<? extends V> neighbors = graph.get(current);
            if (neighbors != null) {
                for (V neighbor : neighbors) {
                    if (visited.add(neighbor)) {
                        queue.add(neighbor);
                    }
                }
            }
        }
    }

    return order;
}
```

The critical point is that `visited` is created once outside the root loop and shared across all components. If `visited` were recreated for each root, vertices visited in an earlier component could be reprocessed when encountered via a cross-edge or inconsistent data.

For directed graphs, “component” here means the region reachable following edge directions from each unvisited root; it is not necessarily a strongly connected component. If the problem requires strongly connected components, a specialized algorithm such as Kosaraju's or Tarjan's is needed.

## 8. Graph traversal is not the same as cycle detection

A `visited` set suffices to avoid repeated processing in BFS/DFS. However, a single boolean visited set alone is not sufficient to determine accurately whether an edge forms a cycle in all types of graphs.

For directed graphs, DFS cycle detection typically uses three states:

- `WHITE`: not yet discovered.
- `GRAY`: currently on the active DFS path.
- `BLACK`: finished exploring all outgoing edges.

Encountering an edge from the current vertex to a `GRAY` vertex indicates a back edge and a directed cycle. Encountering a `BLACK` vertex only means that vertex has completed; that edge alone does not prove a cycle.

For undirected graphs, when traversing an edge to an already visited vertex, you must distinguish the edge returning to the immediate parent from an edge connecting to another visited vertex. You can track `parent` to ignore the backward edge to the parent; an edge to a visited vertex other than `parent` proves a cycle.

Be clear about the goal:

| Goal | Required state |
| --- | --- |
| Visit each vertex at most once | `visited` set |
| Find shortest path by edge count in an unweighted graph | BFS with `visited` and `parent` |
| Detect cycles in a directed graph | Three-color DFS state or recursion stack set |
| Detect cycles in an undirected graph | `visited` combined with `parent` |

## 9. Complexity and data structure choices

With an adjacency-list representation and a hash-based `visited` set, BFS and DFS process each reachable vertex once and examine each edge a constant number of times:

- Time: O(V + E), where `V` is the number of vertices and `E` is the number of edges in the traversed part of the graph.
- Auxiliary space: O(V) for `visited` and the queue/stack in the worst case.

`HashSet` provides O(1) average lookup and insertion, assuming reasonable `hashCode()` distribution. `TreeSet` can be used if sorted order is needed, though lookup/insertion is typically O(log V). Do not use `List.contains()` for `visited` on large graphs because each check can take O(V), significantly increasing total runtime.

Objects used as vertices in `HashSet` and keys in `Map` must have consistent and stable `equals()`/`hashCode()` for as long as they remain in the set/map. If fields participating in `hashCode()` change after adding a vertex, `visited.contains()` may fail to find the already added vertex. An immutable ID can represent the vertex if the domain object is mutable.

The `Graph<V>` example uses `LinkedHashMap` and `LinkedHashSet` so traversal order is reproducible. If using `HashMap`/`HashSet`, neighbor ordering is not guaranteed; tests should assert the set of visited vertices or required properties rather than relying on an unguaranteed order.

## 10. Testing cyclic graphs with JUnit 5

Important tests include cycles, self-loops, converging branches, multiple independent iterators, unreachable vertices, and structural mutation during traversal.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class GraphIteratorTest {
    @Test
    void breadthFirstTerminatesOnDirectedCycle() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("B", "C");
        graph.addDirectedEdge("C", "A");
        graph.addDirectedEdge("C", "D");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
        assertEquals(4, actual.size());
    }

    @Test
    void breadthFirstVisitsConvergingVertexOnlyOnce() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");
        graph.addDirectedEdge("C", "D");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(Arrays.asList("A", "B", "C", "D"), actual);
        assertEquals(1L, actual.stream().filter("D"::equals).count());
    }

    @Test
    void selfLoopDoesNotRequeueTheSameVertex() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "A");

        Iterator<String> iterator = graph.breadthFirstIterator("A");

        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void undirectedCycleVisitsEachVertexOnce() {
        Graph<Integer> graph = new Graph<>();
        graph.addUndirectedEdge(1, 2);
        graph.addUndirectedEdge(2, 3);
        graph.addUndirectedEdge(3, 1);

        List<Integer> actual = new ArrayList<>();
        graph.breadthFirst(1).forEach(actual::add);

        assertEquals(Arrays.asList(1, 2, 3), actual);
    }

    @Test
    void eachIterableIteratorHasIndependentVisitedState() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("B", "C");

        Iterable<String> traversal = graph.breadthFirst("A");
        Iterator<String> first = traversal.iterator();
        Iterator<String> second = traversal.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void iteratorDetectsStructuralGraphMutation() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        Iterator<String> iterator = graph.breadthFirstIterator("A");

        graph.addDirectedEdge("B", "C");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void unknownStartVertexIsRejected() {
        Graph<String> graph = new Graph<>();
        graph.addVertex("A");

        assertThrows(IllegalArgumentException.class,
            () -> graph.breadthFirstIterator("missing"));
    }

    @Test
    void depthFirstUsesVisitedToTerminateOnCycle() {
        Graph<String> graph = new Graph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");
        graph.addDirectedEdge("D", "A");
        graph.addDirectedEdge("C", "D");

        assertEquals(Arrays.asList("A", "B", "D", "C"),
            graph.depthFirstOrder("A"));
    }
}
```

In the tests above, output order is deterministic because `Graph` stores vertices and neighbors in insertion-ordered collections. If switching the implementation to collections that do not guarantee order, adjust the tests to verify the set of visited vertices and that each vertex appears exactly once.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not using `visited` | Cycles can cause infinite traversal | Mark vertex upon first discovery |
| Marking only when popping from queue/stack | A vertex can be added multiple times | Mark immediately upon enqueue/push |
| Sharing one `visited` set across all iterators | Second traversal skips vertices from the first run | Each iterator creates its own `visited` state |
| Recreating `visited` per component | Vertices already visited in another component may be reprocessed | Share one set when traversing the whole graph |
| Using `List.contains()` for the visited set | Linear lookup increases complexity | Use `HashSet` or an appropriate set structure |
| Assuming `visited` alone suffices to detect all cycles | Cycle edge classification in directed graphs will be wrong | Use three-color DFS state or a recursion stack |
| Using mutable vertices as hash keys | May fail to find the vertex in `visited` later | Use immutable keys or keep `equals/hashCode` stable |
| Assuming `HashSet` iteration order | Tests easily depend on unguaranteed order | Use ordered collections or order-independent assertions |

When traversing a cyclic graph, keep `visited` as per-traversal state and mark each vertex upon discovery before placing it in the queue or stack. This guarantees each vertex is processed once, allows BFS/DFS to terminate, and achieves O(V + E) complexity with an adjacency list. If the goal is cycle detection rather than safe traversal alone, add state or parent tracking appropriate for directed or undirected graphs.
