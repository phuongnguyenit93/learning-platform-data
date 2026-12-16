# Iterator and Strategy When Varying Traversal Algorithms or Orders

Iterator and Strategy solve two different parts of a traversal problem. Iterator manages the progress of a single traversal: what the next element is, whether any elements remain, and the current cursor state. Strategy encapsulates an interchangeable algorithm or selection rule: whether to traverse breadth-first or depth-first, which branch to prioritize first, or by what criterion to order adjacent elements.

When combining the two patterns, the collection holds the data and provides a starting point; Strategy decides how to explore the data; Iterator holds the state of a specific traversal run. As a result, an application can change the traversal algorithm or order without creating a separate collection class for each variant and without forcing the client to manage a queue, stack, or cursor.

## Objectives

After this lesson, you can:

- Distinguish the responsibilities of Iterator and Strategy in a traversal API.
- Recognize when a traversal algorithm or element order should be encapsulated as a Strategy.
- Design a Strategy interface that creates a new Iterator for each traversal.
- Implement BFS and DFS on the same graph without changing the data model.
- Separate the exploration algorithm from the neighbor-ordering policy.
- Explain state independence across iterators and the risks when a Strategy holds shared state.
- Test ordering, reusability, and edge cases with JUnit 5.

## Two patterns solve two different responsibilities

**Iterator** provides sequential access to elements without exposing the underlying storage structure. A concrete iterator holds its own state such as a queue, stack, cursor, visited set, or prepared next element. Clients typically only need `hasNext()` and `next()`.

**Strategy** encapsulates an interchangeable algorithm or rule within the same context. The client or application configuration selects the Strategy; the object using the Strategy invokes it through a stable interface. In graph traversal, a Strategy can choose BFS, DFS, or a way of prioritizing adjacent vertices.

| Component | Responsibility | Graph traversal example |
|---|---|---|
| Graph / collection | Stores data and relationships | Vertex list, outgoing edge list |
| Strategy | Selects traversal algorithm or rule | BFS, DFS, prioritizing neighbors by name |
| Iterator | Executes one specific traversal | Queue, stack, visited set of the current run |
| Client | Consumes results | Printing vertices, computing, building reports |

The relationship can be visualized as follows:

```mermaid
flowchart LR
    C[Client] -->|requests traversal| G[Graph]
    G -->|accepts Strategy| S[Traversal Strategy]
    S -->|creates new iterator| I[Iterator]
    I -->|hasNext / next| C
    I -->|reads relationships| G
```

Iterator does not need to know whether the client wants BFS or DFS. It only provides an element consumption interface. Strategy does not need to hold a shared cursor; it creates an iterator carrying dedicated state for that run. This is the boundary that allows changing the algorithm while keeping how the client reads results unchanged.

## When should Strategy be used for traversal algorithms?

Not every collection needs Strategy. If a collection always has a single natural traversal order and there is no requirement to change algorithms, implementing `Iterable<T>` with a default iterator is usually simpler and easier to understand.

Strategy is useful when at least one of the following holds:

- The application needs to choose BFS or DFS depending on purpose, while still sharing the same graph.
- The traversal algorithm may vary by configuration, data type, or performance requirement.
- Multiple clients need the same interface but select different traversal orders.
- You want to test the algorithm separately without modifying the collection or result-processing code.
- You need to combine an exploration algorithm with an interchangeable neighbor-ordering policy.

For example, finding nodes near a starting point usually fits BFS; deep branch analysis or depth-first structural traversal can use DFS. Both operate on the same graph but produce different result orders.

Do not create a Strategy just to wrap one fixed line of code with no real variation. An interface adds no value if there is no meaningful substitutability, configurability, or independent testability.

## Designing the TraversalStrategy interface

A Strategy should create an iterator for a specific starting point:

```java
public interface TraversalStrategy<V> {
    Iterator<V> createIterator(DirectedGraph<V> graph, V start);
}
```

The critical semantics of this method is that **each call must create a new iterator**. The queue, stack, visited set, and progress state belong to the created iterator, not to a Strategy shared across multiple clients.

The collection can provide a method returning `Iterable<V>`:

```java
public Iterable<V> traverseFrom(V start, TraversalStrategy<V> strategy) {
    requireVertex(start);
    Objects.requireNonNull(strategy, "strategy");
    return () -> strategy.createIterator(this, start);
}
```

This snippet creates an `Iterable` that can request a new iterator each time the client calls `iterator()`. The Strategy is chosen when `traverseFrom` is called, while the actual traversal starts when `iterator()` is called. This allows the same `Iterable` to be traversed repeatedly as long as the Strategy honors the contract of creating fresh state.

A Strategy can be chosen right at the call site:

```java
Iterable<String> traversal = graph.traverseFrom(
        "A", new BreadthFirstStrategy<>());

for (String vertexId : traversal) {
    System.out.println(vertexId);
}
```

The client does not need to know that BFS uses a queue or DFS uses a stack. To change the algorithm, only swap the Strategy:

```java
Iterable<String> traversal = graph.traverseFrom(
        "A", new DepthFirstStrategy<>());
```

## Separating the algorithm from neighbor traversal order

BFS determines level-by-level processing by distance; DFS prioritizes going deep before backtracking. However, both still need a rule to decide in what order to inspect adjacent vertices.

For example, vertex A has neighbors B, C, and D. If the adjacency list preserves insertion order, the iterator can yield results in that order. If the application wants ascending name order or weight-based priority, a `Comparator<V>` can be passed to sort a copy of the adjacency list before pushing elements onto the frontier.

`Comparator` is itself a small form of Strategy: it replaces the comparison rule without altering BFS or DFS. The two choices can be combined independently:

| Algorithm | Neighbor policy | Meaning |
|---|---|---|
| BFS | Insertion order | Level-by-level traversal preserving structural order |
| BFS | Ascending name | Level-by-level traversal, preferring smaller names within each level |
| DFS | Insertion order | Goes deep following storage order |
| DFS | Ascending name | Goes deep into branches with smaller names first |

When using a comparator in stack-based DFS, neighbors must be pushed in reverse order so the highest-priority element sits at the top of the stack and is popped first.

## Java example: shared graph with BFS and DFS Strategies

The following example uses Java 17. `DirectedGraph<V>` keeps adjacency lists in insertion order. `TraversalStrategy<V>` creates an iterator for a single traversal. The BFS and DFS Strategies can accept an optional comparator to sort neighbors. Each iterator creates its own queue or stack and visited set.

For readability, types are placed inside an enclosing class. In a real project, `public` types can be separated into their own files.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;
import java.util.Set;

public final class TraversalExample {
    public interface TraversalStrategy<V> {
        Iterator<V> createIterator(DirectedGraph<V> graph, V start);
    }

    public static final class DirectedGraph<V> {
        private final Map<V, List<V>> adjacency = new LinkedHashMap<>();

        public void addVertex(V vertex) {
            Objects.requireNonNull(vertex, "vertex");
            adjacency.computeIfAbsent(vertex, ignored -> new ArrayList<>());
        }

        public void addEdge(V from, V to) {
            addVertex(from);
            addVertex(to);
            adjacency.get(from).add(to);
        }

        public Iterable<V> traverseFrom(V start, TraversalStrategy<V> strategy) {
            requireVertex(start);
            Objects.requireNonNull(strategy, "strategy");
            return () -> strategy.createIterator(this, start);
        }

        private void requireVertex(V vertex) {
            if (!adjacency.containsKey(vertex)) {
                throw new IllegalArgumentException("Unknown start vertex: " + vertex);
            }
        }

        private List<V> orderedNeighbors(
                V vertex, Comparator<? super V> comparator) {
            List<V> result = new ArrayList<>(adjacency.get(vertex));
            if (comparator != null) {
                result.sort(comparator);
            }
            return result;
        }
    }

    public static final class BreadthFirstStrategy<V>
            implements TraversalStrategy<V> {
        private final Comparator<? super V> neighborOrder;

        public BreadthFirstStrategy() {
            this(null);
        }

        public BreadthFirstStrategy(Comparator<? super V> neighborOrder) {
            this.neighborOrder = neighborOrder;
        }

        @Override
        public Iterator<V> createIterator(DirectedGraph<V> graph, V start) {
            return new Iterator<>() {
                private final Queue<V> pending = new ArrayDeque<>();
                private final Set<V> visited = new HashSet<>();

                {
                    pending.add(start);
                    visited.add(start);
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
                    for (V neighbor : graph.orderedNeighbors(current, neighborOrder)) {
                        if (visited.add(neighbor)) {
                            pending.add(neighbor);
                        }
                    }
                    return current;
                }
            };
        }
    }

    public static final class DepthFirstStrategy<V>
            implements TraversalStrategy<V> {
        private final Comparator<? super V> neighborOrder;

        public DepthFirstStrategy() {
            this(null);
        }

        public DepthFirstStrategy(Comparator<? super V> neighborOrder) {
            this.neighborOrder = neighborOrder;
        }

        @Override
        public Iterator<V> createIterator(DirectedGraph<V> graph, V start) {
            return new Iterator<>() {
                private final Deque<V> pending = new ArrayDeque<>();
                private final Set<V> discovered = new HashSet<>();

                {
                    pending.push(start);
                    discovered.add(start);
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

                    V current = pending.pop();
                    List<V> neighbors = graph.orderedNeighbors(current, neighborOrder);
                    for (int i = neighbors.size() - 1; i >= 0; i--) {
                        V neighbor = neighbors.get(i);
                        if (discovered.add(neighbor)) {
                            pending.push(neighbor);
                        }
                    }
                    return current;
                }
            };
        }
    }
}
```

### How BreadthFirstStrategy works

BFS uses a queue following FIFO order. When creating the iterator, the start vertex is added to the queue and marked visited. Each `next()` call dequeues the front vertex, inspects neighbors ordered by the comparator (if provided), and appends unvisited vertices to the back of the queue. Marking visited upon enqueue ensures the same vertex is not enqueued multiple times via different edges.

### How DepthFirstStrategy works

DFS uses a stack following LIFO order. When returning a vertex, the iterator pushes neighbors in reverse order so the highest-priority neighbor is popped first. The `discovered` set marks vertices as soon as they are pushed onto the stack, so each vertex is scheduled only once even if multiple edges lead to it. This prevents duplicate stack entries and still handles cycles.

### Why does Strategy not hold the queue or stack?

The `pending` and `visited` fields reside in the anonymous iterator created by `createIterator()`. The Strategy only holds immutable configuration such as the comparator. If two clients share one `BreadthFirstStrategy` instance, each call to `createIterator()` still creates a fresh queue and visited set. Therefore, one client calling `next()` does not affect the position of the other client.

## Traversal order and stability

Result order is stable only when all contributing factors are also stable:

- The adjacency list order or comparator determines neighbor order.
- The comparator must apply a consistent rule; comparison results should not change mid-traversal.
- If two elements compare equal, their relative order depends on input order and sorting behavior. With `List.sort`, a stable sort preserves the relative order of equal elements.
- The graph should not be modified while an iterator is running unless the API explicitly defines live, snapshot, or fail-fast behavior.
- If ordering is part of the public contract, test the order rather than only checking the element set.

BFS guarantees traversal by distance from the start vertex: vertices one edge away are processed before vertices two edges away. DFS prioritizes descending down a branch before backtracking to another branch. The comparator only determines the order in which neighbors are considered at each step; it does not turn BFS into DFS or vice versa.

## Algorithmic cost

With adjacency lists, BFS and DFS typically have O(V + E) time complexity, where V is the number of vertices and E is the number of edges inspected within the reachable region. The queue/stack and visited set require O(V) memory in the typical case.

When sorting neighbors at each vertex, the extra cost depends on each vertex's degree. If d(v) is the number of neighbors of v, total sorting cost is roughly the sum of O(d(v) log d(v)) over visited vertices. This cost can be acceptable when stable ordering or business priority matters; otherwise, preserving storage order can be cheaper.

Do not pick a Strategy based solely on Big-O. BFS often holds a wider frontier; DFS may use less frontier memory on some graphs but may descend deep into an irrelevant branch first. Choose according to the business question, data size, and desired result order.

## Testing with JUnit 5

Tests should verify that the same graph can use multiple Strategies, that a comparator alters neighbor order, and that created iterators have independent state:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class TraversalStrategyTest {
    private TraversalExample.DirectedGraph<String> sampleGraph() {
        var graph = new TraversalExample.DirectedGraph<String>();
        graph.addEdge("A", "B");
        graph.addEdge("A", "C");
        graph.addEdge("B", "D");
        graph.addEdge("C", "D");
        graph.addEdge("D", "A");
        return graph;
    }

    private List<String> collect(Iterable<String> values) {
        List<String> result = new ArrayList<>();
        values.forEach(result::add);
        return result;
    }

    @Test
    void bfsAndDfsUseDifferentAlgorithmsOnTheSameGraph() {
        var graph = sampleGraph();

        Iterable<String> bfs = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>());
        Iterable<String> dfs = graph.traverseFrom(
                "A", new TraversalExample.DepthFirstStrategy<>());

        assertEquals(List.of("A", "B", "C", "D"), collect(bfs));
        assertEquals(List.of("A", "B", "D", "C"), collect(dfs));
    }

    @Test
    void comparatorChangesNeighborOrderWithoutChangingBfs() {
        var graph = new TraversalExample.DirectedGraph<String>();
        graph.addEdge("A", "C");
        graph.addEdge("A", "B");

        Iterable<String> insertionOrder = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>());
        Iterable<String> alphabetical = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>(String::compareTo));

        assertEquals(List.of("A", "C", "B"), collect(insertionOrder));
        assertEquals(List.of("A", "B", "C"), collect(alphabetical));
    }

    @Test
    void eachIteratorGetsIndependentTraversalState() {
        var graph = sampleGraph();
        Iterable<String> traversal = graph.traverseFrom(
                "A", new TraversalExample.BreadthFirstStrategy<>());
        Iterator<String> first = traversal.iterator();
        Iterator<String> second = traversal.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void emptyGraphRejectsUnknownStart() {
        var graph = new TraversalExample.DirectedGraph<String>();

        assertThrows(IllegalArgumentException.class,
                () -> graph.traverseFrom(
                        "missing", new TraversalExample.BreadthFirstStrategy<>()));
    }

    @Test
    void isolatedVertexIsReturnedAndThenIteratorEnds() {
        var graph = new TraversalExample.DirectedGraph<String>();
        graph.addVertex("solo");
        Iterator<String> iterator = graph.traverseFrom(
                "solo", new TraversalExample.DepthFirstStrategy<>()).iterator();

        assertTrue(iterator.hasNext());
        assertEquals("solo", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(java.util.NoSuchElementException.class, iterator::next);
    }
}
```

These tests verify ordered results rather than just comparing element sets. The comparator test uses insertion order C then B, then alphabetical order, to confirm Strategy changes the order while BFS keeps its level-by-level rule. The independent iterator test uses the same `Iterable` and calls `iterator()` twice.

## Common design mistakes

- **Putting the queue or stack in a shared Strategy:** two traversals contend over state and are no longer independent.
- **Strategy returning the same Iterator:** the second traversal may start mid-way or already be exhausted.
- **Letting clients manage the frontier themselves:** internal structure leaks and every client must know algorithm details.
- **Hardcoding the comparator into BFS/DFS code:** changing the ordering rule forces editing the algorithm instead of swapping a separate policy.
- **Confusing the comparator with the traversal algorithm:** a comparator only sorts neighbors; BFS/DFS still decides how the frontier expands.
- **Marking visited too late or inconsistently:** graphs with cycles can yield duplicates or cause the frontier to bloat.
- **Using a shared mutable Strategy:** configuration changes mid-traversal can make ordering unstable.
- **Failing to document ordering:** clients rely on a specific result when the API makes no ordering guarantee.
- **Modifying the graph while an iterator is running:** can cause the iterator to observe inconsistent state; a clear modification policy must be specified.

## Key takeaways

Iterator manages the state of a single traversal; Strategy selects an interchangeable algorithm or ordering rule. With a graph, you can use the same collection and the same `Iterable<V>` interface to provide BFS or DFS. Strategy should create a new iterator, and the queue, stack, and visited set must belong to that iterator. A comparator can change the order in which neighbors are visited without changing the algorithm. Choose Strategy when the application truly needs traversal variants, explicitly document result ordering, and test independence across individual traversals.
