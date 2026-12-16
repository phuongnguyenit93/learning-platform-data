# Distinguishing Vertex Iteration, Edge Iteration, and Duplicate Elements in Results

When traversing a tree or graph, an iterator can return **vertices**, **edges**, or a derived result such as a path. These three choices describe three different data units. Vertex iteration returns visited nodes; edge iteration returns inspected links; and duplicate elements in results can be a repeat encounter with the same object or two distinct objects sharing the same display value.

To design the iterator correctly, clearly define the unit of identity and the repetition rules. In a cyclic graph, a vertex can be reached from multiple edges. In a multigraph, two distinct edges can connect the same pair of vertices. Two distinct vertices can also share the same label such as `"Warehouse"`. If only labels are compared or a single shared `visited` set is used for both vertices and edges, the iterator can drop valid data or return unintended duplicates.

## Objectives

After this lesson, you can:

- Distinguish iterators returning vertices, edges, and paths.
- Choose stable identity keys for vertices and edges.
- Use a `visited` set to avoid revisiting vertices in BFS/DFS on cyclic graphs.
- Explain why two vertices with the same label are still two distinct elements.
- Distinguish iterating once per edge from iterating once per adjacency relation or edge encounter.
- Handle parallel edges, self-loops, and undirected graphs.
- Test ordering, uniqueness, and valid duplicate values in results.

## The unit returned by an iterator

A hierarchical structure can provide multiple traversal views. Before writing an iterator, answer the question: **what does a single `next()` call represent?**

| Strategy | Unit returned | Question answered | Example |
|---|---|---|---|
| Vertex traversal | One vertex/node | Which vertices are visited and in what order? | BFS from a starting vertex |
| Edge traversal | One edge/relation | Which edges are inspected and in what order? | Iterating all edges of a graph |
| Path traversal | A sequence of vertices or edges | Which paths satisfy the condition? | Paths from A to D |
| Ordered tree traversal | One node at each step | Do nodes appear in preorder, inorder, or postorder? | Traversing an expression tree |

Example graph:

```text
       e1        e3
   A ------> B ------> D
    \                  ^
     \ e2              | e4
      ------> C --------
```

If an iterator returns vertices via BFS from A, the result can be `A, B, C, D`. If an iterator returns edges in insertion order, the result can be `e1, e2, e3, e4`. Both traversals have different element counts and meanings. Do not use a generic name like `iterator()` for every strategy if clients cannot tell the result unit.

A clearer API could be:

```java
Iterable<Vertex> breadthFirstFrom(String startVertexId);
Iterable<Vertex> depthFirstFrom(String startVertexId);
Iterable<Edge> edges();
Iterable<Edge> outgoingEdgesFrom(String vertexId);
Iterable<Path> pathsFromTo(String startId, String destinationId);
```

A class can implement `Iterable<Vertex>` if its default order is vertex traversal. Other strategies should have dedicated named methods so callers know what kind of element `next()` returns.

## Vertex identity: do not conflate label with identity

Vertices typically have a unique identifier and a user-facing label. For example, two warehouses may share the display name `"Central Warehouse"` yet still be two different locations:

```text
Vertex(id = "WH-01", label = "Central Warehouse")
Vertex(id = "WH-02", label = "Central Warehouse")
```

If `visited` stores labels, upon visiting `WH-01` the iterator marks `"Central Warehouse"`; when reaching `WH-02`, the iterator thinks it has already visited this vertex and skips it. That is a bug because the label is not an identity key.

Choose a stable identity key, such as `vertexId`, object identity, or a unique domain key. In this lesson's example, each vertex has a unique `id` and `visited` stores IDs:

```java
Set<String> visitedVertexIds = new HashSet<>();
```

If using objects as elements of a `HashSet`, define `equals()` and `hashCode()` based on vertex identity. Do not base equality solely on `label` when labels can collide. Also do not mutate fields participating in `equals()`/`hashCode()` while the object is inside a hash-based set.

## Vertex traversal on cyclic graphs

In a typical tree, each node has a unique path from the root and there are no cycles. Moving to graphs introduces cycles, back edges, or multiple paths leading to the same vertex. Without tracking visited vertices, BFS or DFS can loop infinitely or return the same vertex multiple times.

BFS uses a queue; DFS typically uses a stack or recursive calls. Both usually maintain `visited` by vertex ID:

```mermaid
flowchart TD
    A[Add start vertex to frontier] --> B[Take next vertex]
    B --> C{Vertex already visited?}
    C -->|Yes| B
    C -->|No| D[Mark ID as visited]
    D --> E[Return vertex to client]
    E --> F[Inspect adjacent vertices]
    F --> G{Adjacent vertex unvisited?}
    G -->|Yes| H[Add to frontier]
    G -->|No| I[Skip this encounter]
    H --> J{Frontier has elements?}
    I --> J
    J -->|Yes| B
    J -->|No| K[Done]
```

Marking `visited` when placing a vertex into the frontier typically avoids enqueueing the same vertex multiple times from different edges. If marking only when dequeuing, multiple parent vertices can enqueue the same vertex before it is processed. The final output might still filter duplicates, but the frontier bloats and requires extra checks.

With a BFS iterator, state such as the queue and `visited` belongs to **a specific iterator instance**. Two calls to `breadthFirstFrom("A").iterator()` must have two independent state sets if the API promises multiple concurrent traversals. Do not store `visited` as a shared field on the graph if each client needs its own traversal.

## Edge traversal: once per edge or once per endpoint?

In a directed graph, edge `A -> B` is a directed relation object from A to B. In an undirected graph, an edge connecting A and B is often stored in the adjacency lists of both endpoints. Therefore, when iterating over the adjacency lists of all vertices, the same physical edge can be encountered twice: once from A and once from B.

The edge contract must be stated explicitly:

- **Once per edge:** the output has exactly one element per edge object in the graph. Use `edgeId` for identification.
- **Once per edge encounter from adjacency lists:** the output represents each observed adjacency relation. In an undirected graph, one edge can appear from both endpoints.
- **Each outgoing edge from a vertex:** the output includes only edges whose source is the vertex under inspection; this is an adjacency view, not all edges of the graph.

### Parallel edges

A multigraph can have two distinct edges connecting the same A and B:

```text
        e1
    A ======> B
        e2
```

These two edges share `from` and `to`, yet are two separate relationships, possibly with different weights or types. If `visitedEdges` stores only the `(fromId, toId)` pair, the iterator will collapse e1 and e2 into one. If the contract is per-edge traversal, store the unique `edgeId`.

### Self-loops

A self-loop is an edge connecting a vertex to itself, such as `A -> A`. In a directed graph, it is a valid edge. In an undirected graph represented by adjacency lists, decide whether a self-loop appears once or according to the number of stored links. Using edge IDs and consistent storage rules avoids accidental double-counting.

### Undirected graphs

If an undirected edge is stored as a single `Edge` object whose reference is placed into both endpoints' adjacency lists, a global iterator over the primary edge list can return each edge exactly once. If the algorithm iterates across each vertex's adjacency list, use `seenEdgeIds` when each edge should appear once:

```java
List<Edge> uniqueEdges = new ArrayList<>();
for (Edge edge : adjacencyEdges) {
    if (seenEdgeIds.add(edge.id())) {
        uniqueEdges.add(edge);
    }
}
```

If the goal is to return each incidence (the relationship between a vertex and an edge), do not filter out the second encounter. In that case, the result type should represent both the current vertex and the edge so the two encounters have clear meaning.

## Duplicate elements in results can be valid

The word “duplicate” has at least three different meanings:

1. **Repeating the same identity:** encountering the same vertex again due to cycles or multiple paths. For single-visit BFS/DFS vertex traversal, this repeat encounter should usually be eliminated via `visitedVertexIds`.
2. **Different identity, same display value:** two distinct vertices sharing the same label, or two distinct edges sharing the same endpoint pair. These are different elements and should normally be preserved.
3. **Repeating a position within a path:** a walk can visit the same vertex multiple times. If an API enumerates walks, repeating vertices is part of the result; do not use a global `visited` set to remove it if that changes the definition of a walk.

Example of two vertices with the same label:

```java
List<String> labels = List.of("Warehouse", "Warehouse", "Store");
```

Two `"Warehouse"` values in the result are not necessarily a bug. They may come from two different vertex IDs. If clients need to display names, return `Vertex` or a projection containing both ID and label instead of returning only labels and deduplicating with `Set<String>`.

State the policy explicitly in API names and documentation:

| API | Appropriate duplication policy |
|---|---|
| `breadthFirstFrom(start)` | At most once per vertex ID within one traversal |
| `edges()` | Once per edge ID; parallel edges remain distinct elements |
| `outgoingEdgesFrom(v)` | Once per outgoing edge stored at `v` per the adjacency structure |
| `allWalksFromTo(a, b)` | Vertices may repeat if walks allow; requires length bounds or termination conditions |
| `simplePathsFromTo(a, b)` | No repeated vertex within each path, though different paths may share a vertex |

## Java example: directed graph and BFS iterator

The following example uses Java 17. Each vertex has a unique ID and a label; each edge has a unique ID. The graph keeps a list of edges in insertion order and a list of outgoing edges per vertex. `breadthFirstFrom()` returns `Iterable<Vertex>`; each call to `iterator()` creates a fresh queue and visited set.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class DirectedGraph {
    public record Vertex(String id, String label) { }
    public record Edge(String id, Vertex from, Vertex to) { }

    private final Map<String, Vertex> vertices = new LinkedHashMap<>();
    private final Map<String, List<Edge>> outgoing = new LinkedHashMap<>();
    private final List<Edge> allEdges = new ArrayList<>();
    private final Set<String> edgeIds = new HashSet<>();

    public Vertex addVertex(String id, String label) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(label, "label");
        if (vertices.containsKey(id)) {
            throw new IllegalArgumentException("Vertex ID already exists: " + id);
        }

        Vertex vertex = new Vertex(id, label);
        vertices.put(id, vertex);
        outgoing.put(id, new ArrayList<>());
        return vertex;
    }

    public Edge addEdge(String id, String fromId, String toId) {
        Objects.requireNonNull(id, "id");
        if (edgeIds.contains(id)) {
            throw new IllegalArgumentException("Edge ID already exists: " + id);
        }

        Vertex from = requireVertex(fromId);
        Vertex to = requireVertex(toId);
        Edge edge = new Edge(id, from, to);
        edgeIds.add(id);
        allEdges.add(edge);
        outgoing.get(fromId).add(edge);
        return edge;
    }

    public Iterable<Vertex> breadthFirstFrom(String startId) {
        Vertex start = requireVertex(startId);
        return () -> new Iterator<>() {
            private final Queue<Vertex> pending = new ArrayDeque<>();
            private final Set<String> visitedVertexIds = new HashSet<>();

            {
                pending.add(start);
                visitedVertexIds.add(start.id());
            }

            @Override
            public boolean hasNext() {
                return !pending.isEmpty();
            }

            @Override
            public Vertex next() {
                if (pending.isEmpty()) {
                    throw new NoSuchElementException();
                }

                Vertex current = pending.remove();
                for (Edge edge : outgoing.get(current.id())) {
                    Vertex neighbor = edge.to();
                    if (visitedVertexIds.add(neighbor.id())) {
                        pending.add(neighbor);
                    }
                }
                return current;
            }
        };
    }

    public Iterable<Edge> edges() {
        return () -> Collections.unmodifiableList(allEdges).iterator();
    }

    public Iterable<Edge> outgoingEdgesFrom(String vertexId) {
        List<Edge> edges = outgoing.get(requireVertex(vertexId).id());
        return () -> Collections.unmodifiableList(edges).iterator();
    }

    private Vertex requireVertex(String id) {
        Vertex vertex = vertices.get(id);
        if (vertex == null) {
            throw new IllegalArgumentException("Unknown vertex: " + id);
        }
        return vertex;
    }
}
```

### Why does BFS use vertex IDs?

In `breadthFirstFrom()`, `visitedVertexIds` stores IDs rather than labels. When encountering two distinct vertices with the same label, both IDs are added to the set and both vertices are returned. When a cycle returns to an already visited vertex, `visitedVertexIds.add()` returns `false`, so that vertex is not added to the queue a second time.

### Why doesn't the edge iterator use visited vertices?

`edges()` returns edges from the global `allEdges` list. Two parallel edges with different IDs are still returned separately. Using `visitedVertexIds` to filter edges would be wrong because two edges can connect two already visited vertices while still being two distinct relationships.

`outgoingEdgesFrom(vertexId)` returns edges leaving a vertex in insertion order. If an undirected graph is implemented by attaching the same edge object to both endpoints' adjacency lists, a global adjacency traversal needs an explicit policy specifying whether to deduplicate by edge ID or preserve each incidence.

The example above assumes the graph structure does not change while an iterator is running. If the application needs to modify the graph during traversal, add a fail-fast, snapshot, or synchronization contract; iterators over the backing lists above do not provide thread-safety guarantees on their own.

## Testing with JUnit 5

Tests should verify vertex ordering, uniqueness by ID, preservation of valid duplicate labels, and non-merging of parallel edges separately:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DirectedGraphTest {
    private DirectedGraph sampleGraph() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("A", "Hub");
        graph.addVertex("B", "Warehouse");
        graph.addVertex("C", "Warehouse"); // Duplicate label, different ID.
        graph.addVertex("D", "Store");
        graph.addEdge("e1", "A", "B");
        graph.addEdge("e2", "A", "C");
        graph.addEdge("e3", "B", "D");
        graph.addEdge("e4", "C", "D");
        graph.addEdge("e5", "D", "A"); // Cycle back to A.
        return graph;
    }

    @Test
    void breadthFirstVisitsEachVertexIdOnce() {
        DirectedGraph graph = sampleGraph();
        List<String> ids = new ArrayList<>();

        for (DirectedGraph.Vertex vertex : graph.breadthFirstFrom("A")) {
            ids.add(vertex.id());
        }

        assertEquals(List.of("A", "B", "C", "D"), ids);
    }

    @Test
    void differentVerticesWithSameLabelAreBothReturned() {
        DirectedGraph graph = sampleGraph();
        List<String> labels = new ArrayList<>();

        graph.breadthFirstFrom("A").forEach(v -> labels.add(v.label()));

        assertEquals(List.of("Hub", "Warehouse", "Warehouse", "Store"), labels);
    }

    @Test
    void edgeIterationKeepsParallelEdgesDistinct() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("A", "A");
        graph.addVertex("B", "B");
        graph.addEdge("road-1", "A", "B");
        graph.addEdge("road-2", "A", "B");

        List<String> edgeIds = new ArrayList<>();
        graph.edges().forEach(edge -> edgeIds.add(edge.id()));

        assertEquals(List.of("road-1", "road-2"), edgeIds);
    }

    @Test
    void eachBreadthFirstIteratorHasIndependentState() {
        DirectedGraph graph = sampleGraph();
        Iterator<DirectedGraph.Vertex> first = graph.breadthFirstFrom("A").iterator();
        Iterator<DirectedGraph.Vertex> second = graph.breadthFirstFrom("A").iterator();

        assertEquals("A", first.next().id());
        assertEquals("A", second.next().id());
        assertEquals("B", first.next().id());
        assertEquals("B", second.next().id());
    }

    @Test
    void isolatedStartVertexIsStillVisited() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("solo", "Isolated vertex");

        List<String> ids = new ArrayList<>();
        graph.breadthFirstFrom("solo").forEach(v -> ids.add(v.id()));

        assertEquals(List.of("solo"), ids);
    }

    @Test
    void nextAfterTraversalEndsThrowsNoSuchElementException() {
        DirectedGraph graph = new DirectedGraph();
        graph.addVertex("solo", "Isolated vertex");
        Iterator<DirectedGraph.Vertex> iterator = graph.breadthFirstFrom("solo").iterator();

        assertEquals("solo", iterator.next().id());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

The tests above distinguish two commonly confused scenarios: revisiting the same vertex due to a cycle must be filtered by ID in BFS; two vertices with different IDs but the same label must still appear as two elements. Similarly, two parallel edges with different IDs must be preserved when the contract is per-edge traversal.

## Common design mistakes

- **Using label as the `visited` key:** two distinct vertices with the same label get collapsed into one.
- **Using visited vertices to filter edges:** valid edges between already visited vertices may be skipped.
- **Using only the endpoint pair as an edge ID:** parallel edges get merged, even though they have distinct meanings.
- **Not having `visited` when traversing cyclic graphs:** BFS/DFS can loop infinitely or return a vertex multiple times.
- **Using a global `visited` set for path traversal:** can eliminate valid paths because each path has its own state and repetition rules.
- **Not defining how many times undirected edges appear:** a single edge object can be seen from both adjacency lists.
- **Sharing a queue or `visited` set between iterators:** two clients mutate each other's traversal state.
- **Not documenting traversal order:** BFS, DFS, and edge insertion order yield different outputs; the API must declare the strategy.
- **Modifying the graph while an iterator is active without a contract:** the iterator may observe inconsistent structure or fail from the backing collection.

## Key takeaways

Determine whether an iterator returns vertices, edges, or paths before selecting state structures. Vertex traversal on cyclic graphs typically uses `visitedVertexIds` to return each vertex once; edge traversal uses `edgeId` to keep parallel edges distinct and control re-encountering the same edge across multiple adjacency lists. Two vertices with the same label remain two distinct elements if their IDs differ. Deduplication policy must be based on the identity of the traversal unit and the API's goal, not on display strings.
