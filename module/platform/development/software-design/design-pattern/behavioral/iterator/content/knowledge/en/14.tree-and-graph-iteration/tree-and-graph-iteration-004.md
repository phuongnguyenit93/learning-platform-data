# Hiding Node Structure and Returning Only Needed Client Data

When traversing a tree or graph, the internal structure typically consists of nodes, parent-child links, edges, and visited-node sets. Client code usually only needs domain values such as department names, city codes, or product details. If an iterator returns `Node` objects directly, every consumer becomes coupled to how the collection organizes links and could accidentally mutate internal structure.

A sound design keeps `Node` or `Vertex` private and provides an iterator that returns the data type the consumer actually needs. For a tree, the iterator can return values in preorder or level-order. For a graph, the iterator can return vertices reachable from a starting point while using a `visited` set to avoid infinite loops when cycles exist.

This lesson focuses on the API boundary: **hiding node structure, declaring traversal order, and returning only needed data**. The iterator is responsible for navigating the structure; client code does not need to know which node stores an element or how many links exist.

## Why shouldn't Node be exposed externally?

Suppose an organization tree stores nodes as follows:

~~~text
Node
 ├─ value
 ├─ parent
 └─ children
      ├─ Node
      └─ Node
~~~

If the API returns `Iterator<Node<Employee>>`, consumers must know details such as `node.value`, `node.children`, or `node.parent`. When replacing the tree with another structure, such as an indexed link array or a lookup table, consumers must change as well.

Exposing `Node` also introduces risks:

- Consumers can mutate parent-child links and corrupt the tree.
- Consumers can retain `Node` references longer than the collection's lifecycle.
- Each consumer may choose different traversal logic and handle cycles inconsistently.
- The `Node` type becomes part of the public API, making changes to the storage structure difficult.

Instead, the API should return `Iterator<T>` or `Iterable<T>`:

~~~java
for (Employee employee : organization.employeesPreOrder()) {
    print(employee.name());
}
~~~

The consumer sees only `Employee`. It cannot access parent nodes, child lists, or the iterator's `visited` state. If the consumer needs extra traversal information such as depth or path, return a small, immutable result object such as `Visit<T>(T value, int depth)` rather than exposing the internal `Node`.

## Designing the contract before implementing

Before writing an iterator for a tree or graph, document the decisions observable by consumers:

| Question | Decision to specify |
|---|---|
| What does the iterator return? | Domain value `T`, traversal DTO, or key-value pair; avoid returning internal `Node` |
| In what order is it traversed? | Preorder, inorder, postorder, breadth-first, or depth-first |
| Where does it start? | Root of the tree or starting vertex of the graph |
| Can the same value appear multiple times? | A tree may contain two nodes with the same value; graphs need a `visited` rule |
| How are cycles handled? | Mark scheduled or visited vertices to avoid infinite loops |
| When elements are exhausted? | `hasNext()` returns false; `next()` throws `NoSuchElementException` |
| Who can modify the structure? | The collection manages mutations; the iterator is read-only or supports declared mutation operations |
| Changes during traversal? | Fail-fast, snapshot, or another policy must be clearly described |

The iterator does not decide the business order on its own. For example, preorder may fit when processing parent nodes before child nodes; breadth-first fits when processing level by level. Client code should choose the method that expresses intent instead of re-implementing algorithms over `Node`.

## Trees: returning values in preorder and breadth-first

For a tree, each node has a value and a list of child nodes. The example below provides a `Branch<T>` to describe initialization data, while the runtime `Node<T>` structure is kept private. Both iterators return only `T`.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Queue;

public final class ValueTree<T> implements Iterable<T> {
    public record Branch<T>(T value, List<Branch<T>> children) {
        public Branch {
            Objects.requireNonNull(value, "value");
            children = List.copyOf(children);
        }
    }

    private static final class Node<T> {
        private final T value;
        private final List<Node<T>> children;

        private Node(T value, List<Node<T>> children) {
            this.value = value;
            this.children = List.copyOf(children);
        }
    }

    private final Node<T> root;

    public ValueTree(Branch<T> root) {
        this.root = copyOf(Objects.requireNonNull(root, "root"));
    }

    private static <T> Node<T> copyOf(Branch<T> branch) {
        List<Node<T>> children = new ArrayList<>();
        for (Branch<T> child : branch.children()) {
            children.add(copyOf(child));
        }
        return new Node<>(branch.value(), children);
    }

    @Override
    public Iterator<T> iterator() {
        return new PreOrderIterator<>(root);
    }

    public Iterable<T> breadthFirstValues() {
        return () -> new BreadthFirstIterator<>(root);
    }

    private static final class PreOrderIterator<T> implements Iterator<T> {
        private final Deque<Node<T>> pending = new ArrayDeque<>();

        private PreOrderIterator(Node<T> root) {
            pending.push(root);
        }

        @Override
        public boolean hasNext() {
            return !pending.isEmpty();
        }

        @Override
        public T next() {
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<T> current = pending.pop();
            for (int i = current.children.size() - 1; i >= 0; i--) {
                pending.push(current.children.get(i));
            }
            return current.value;
        }
    }

    private static final class BreadthFirstIterator<T> implements Iterator<T> {
        private final Queue<Node<T>> pending = new ArrayDeque<>();

        private BreadthFirstIterator(Node<T> root) {
            pending.add(root);
        }

        @Override
        public boolean hasNext() {
            return !pending.isEmpty();
        }

        @Override
        public T next() {
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<T> current = pending.remove();
            pending.addAll(current.children);
            return current.value;
        }
    }
}
~~~

`Branch<T>` is input data used to construct the tree. After initialization, `ValueTree` copies the data into private `Node` instances and does not expose those `Node` instances externally. `Node` holds `value` and `children`; consumers receive only `T`.

`iterator()` chooses preorder: returning the current node first, then entering its subtrees from left to right. `breadthFirstValues()` returns another `Iterable`, using a queue to process all nodes at one level before moving to the next level.

Preorder is maintained using a stack: pushing children in reverse order so the first child node is popped first. Breadth-first uses a FIFO queue: removing the node at the front of the queue and appending its children to the back.

### Using ValueTree from application code

~~~java
ValueTree.Branch<String> company =
    new ValueTree.Branch<>("Company", List.of(
        new ValueTree.Branch<>("Engineering", List.of(
            new ValueTree.Branch<>("Platform", List.of()),
            new ValueTree.Branch<>("Mobile", List.of())
        )),
        new ValueTree.Branch<>("Sales", List.of(
            new ValueTree.Branch<>("Domestic", List.of()),
            new ValueTree.Branch<>("International", List.of())
        ))
    ));

ValueTree<String> tree = new ValueTree<>(company);

// Preorder: parent first, followed by child branches.
for (String department : tree) {
    System.out.println(department);
}

// Breadth-first: process level by level.
for (String department : tree.breadthFirstValues()) {
    System.out.println(department);
}
~~~

The consumer does not need to know `Node<String>` exists. It does not need to call `getChildren()` or manage a stack/queue itself. When internal storage changes, the loop over `Iterable<String>` can remain unchanged.

## Graphs: returning values and handling cycles

Graphs differ from trees in that a vertex can connect to multiple other vertices, and back edges and cycles can exist. If an iterator merely follows edges without recording visited vertices, it can loop infinitely.

Example graph:

~~~text
A ──> B ──> D
│     ^     │
v     │     v
C ────┘     E
      ^     │
      └─────┘
~~~

When traversing from A, B can be encountered from both A and C; E has an edge back to C. A `visited` set prevents adding the same vertex to the queue or stack multiple times. The iterator marks `visited` as soon as a vertex is scheduled, rather than waiting until it is removed for processing; this prevents placing a vertex in `pending` multiple times when multiple paths lead to it.

`ValueGraph.java` below uses an adjacency list. Vertices and edges are stored in an internal map; the iterator returns vertex values of type `T`. Traversal-creation methods capture a copy of the adjacency structure, so edges added after creating an `Iterable` do not alter an already created traversal.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public final class ValueGraph<T> {
    private final Map<T, Set<T>> adjacency = new LinkedHashMap<>();

    public void addVertex(T value) {
        Objects.requireNonNull(value, "value");
        adjacency.computeIfAbsent(value, ignored -> new LinkedHashSet<>());
    }

    public void addDirectedEdge(T from, T to) {
        addVertex(from);
        addVertex(to);
        adjacency.get(from).add(to);
    }

    public Iterable<T> breadthFirst(T start) {
        return traversal(start, true);
    }

    public Iterable<T> depthFirst(T start) {
        return traversal(start, false);
    }

    private Iterable<T> traversal(T start, boolean breadthFirst) {
        Objects.requireNonNull(start, "start");
        if (!adjacency.containsKey(start)) {
            throw new IllegalArgumentException("Unknown start vertex: " + start);
        }

        Map<T, List<T>> copy = new LinkedHashMap<>();
        adjacency.forEach((vertex, neighbors) ->
            copy.put(vertex, List.copyOf(neighbors))
        );
        Map<T, List<T>> snapshot = Collections.unmodifiableMap(copy);

        return () -> new GraphIterator<>(snapshot, start, breadthFirst);
    }

    private static final class GraphIterator<T> implements Iterator<T> {
        private final Map<T, List<T>> adjacency;
        private final Deque<T> pending = new ArrayDeque<>();
        private final Set<T> visited = new HashSet<>();
        private final boolean breadthFirst;

        private GraphIterator(
            Map<T, List<T>> adjacency,
            T start,
            boolean breadthFirst
        ) {
            this.adjacency = adjacency;
            this.breadthFirst = breadthFirst;
            pending.addLast(start);
            visited.add(start);
        }

        @Override
        public boolean hasNext() {
            return !pending.isEmpty();
        }

        @Override
        public T next() {
            if (pending.isEmpty()) {
                throw new NoSuchElementException();
            }

            T current = breadthFirst
                ? pending.removeFirst()
                : pending.removeLast();
            List<T> neighbors = adjacency.getOrDefault(current, List.of());

            if (breadthFirst) {
                for (T neighbor : neighbors) {
                    if (visited.add(neighbor)) {
                        pending.addLast(neighbor);
                    }
                }
            } else {
                for (int i = neighbors.size() - 1; i >= 0; i--) {
                    T neighbor = neighbors.get(i);
                    if (visited.add(neighbor)) {
                        pending.addLast(neighbor);
                    }
                }
            }

            return current;
        }
    }
}
~~~

The graph in the example is directed: `addDirectedEdge(from, to)` creates an edge only from `from` to `to`. To represent an undirected edge, call the method twice in both directions. `LinkedHashMap` and `LinkedHashSet` preserve insertion order so the example has deterministic traversal results; if using `HashMap`/`HashSet`, do not test against a specific order.

### Why is `visited` needed?

Suppose there are edges A → B, B → C, and C → A. If the iterator does not record `visited`, when processing C it adds A back into `pending`, and keeps cycling. With `visited.add(neighbor)`, only the first time a vertex is added does it return `true` and get placed in `pending`. Edges returning to already seen vertices are skipped.

The iterator marks `start` as visited right in the constructor. Each neighbor is marked immediately when added to `pending`. Thus, a vertex with multiple incoming edges is scheduled only once.

A traversal starting from a vertex returns only vertices reachable from that vertex. Other connected components are not automatically included in the result. If the business logic needs to traverse the entire graph, the API can provide another method that iterates over unvisited vertices and starts a new traversal for each component.

## Consumers receive only data or a traversal DTO

A consumer can accept an `Iterable<T>` to process values:

~~~java
public final class LabelPrinter {
    public void printAll(Iterable<String> labels) {
        for (String label : labels) {
            System.out.println(label);
        }
    }
}
~~~

If depth or path is needed, do not return `Node` just so the consumer can read one field. Define a minimal public result type:

~~~java
public record Visit<T>(T value, int depth) {}
~~~

Then the iterator can return `Iterator<Visit<T>>`. The consumer knows the value and depth, yet still cannot modify child lists or internal links. For a graph, a DTO can contain the vertex value and incoming edge info if the business logic needs it.

Include in the DTO only information meaningful to the consumer. If a stable ID is needed to reference a vertex, expose the ID as an immutable value rather than a reference to `Vertex`.

## Testing the traversal contract

Tests should focus on returned data, declared order, exhaustion state, and cycles. Do not inspect internal `Node` types or internal stack/queue structures because those are implementation details.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class TreeAndGraphIterationTest {
    private ValueTree<String> sampleTree() {
        return new ValueTree<>(
            new ValueTree.Branch<>("A", List.of(
                new ValueTree.Branch<>("B", List.of(
                    new ValueTree.Branch<>("D", List.of())
                )),
                new ValueTree.Branch<>("C", List.of())
            ))
        );
    }

    @Test
    void treeIteratorTraVeGiaTriTheoPreOrder() {
        ValueTree<String> tree = sampleTree();

        List<String> actual = new ArrayList<>();
        tree.forEach(actual::add);

        assertEquals(List.of("A", "B", "D", "C"), actual);
    }

    @Test
    void treeBreadthFirstTraVeTheoTungCap() {
        ValueTree<String> tree = sampleTree();

        List<String> actual = new ArrayList<>();
        tree.breadthFirstValues().forEach(actual::add);

        assertEquals(List.of("A", "B", "C", "D"), actual);
    }

    @Test
    void treeIteratorNemNoSuchElementSauKhiHet() {
        Iterator<String> iterator = sampleTree().iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("D", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void graphBreadthFirstKhongLapDinhKhiCoChuTrinh() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");
        graph.addDirectedEdge("C", "B");
        graph.addDirectedEdge("D", "A");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(List.of("A", "B", "C", "D"), actual);
    }

    @Test
    void graphDepthFirstTraVeTheoThuTuDfsDaCongBo() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");
        graph.addDirectedEdge("A", "C");
        graph.addDirectedEdge("B", "D");

        List<String> actual = new ArrayList<>();
        graph.depthFirst("A").forEach(actual::add);

        assertEquals(List.of("A", "B", "D", "C"), actual);
    }

    @Test
    void graphTraversalChiTraVeCacDinhTuStartCoTheDiToi() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");
        graph.addVertex("ISOLATED");

        List<String> actual = new ArrayList<>();
        graph.breadthFirst("A").forEach(actual::add);

        assertEquals(List.of("A", "B"), actual);
    }

    @Test
    void graphKhongChapNhanDinhBatDauKhongTonTai() {
        ValueGraph<String> graph = new ValueGraph<>();

        assertThrows(
            IllegalArgumentException.class,
            () -> graph.breadthFirst("missing")
        );
    }

    @Test
    void traversalDungSnapshotCanhTaiLucTaoIterable() {
        ValueGraph<String> graph = new ValueGraph<>();
        graph.addDirectedEdge("A", "B");

        Iterable<String> traversal = graph.breadthFirst("A");
        graph.addDirectedEdge("A", "C");

        List<String> actual = new ArrayList<>();
        traversal.forEach(actual::add);

        assertEquals(List.of("A", "B"), actual);
    }
}
~~~

The tests above verify:

- The tree iterator returns values in the declared preorder.
- Breadth-first returns values level by level.
- Graph traversal does not loop infinitely when there are cycles or multiple paths to the same vertex.
- DFS and BFS have different yet deterministic orders.
- Traversal from one vertex does not automatically include unreachable components.
- The API reports a clear error when the starting vertex does not exist.
- The tree iterator throws `NoSuchElementException` after the last element.
- Graph traversal retains a snapshot of edges at the time the `Iterable` is created.

If neighbor order is not guaranteed by the implementation, test the result set or coverage condition instead of asserting a fixed-order list. If the API declares insertion order, test that order as part of the contract.

## Changing storage structure without changing consumers

Consumers receive `Iterable<T>`, so they do not know whether data is stored as `Node`, an adjacency list, or another source. For example, a linked tree can be replaced with an array of records containing a parent index, as long as the iterator still returns the same declared order and data type.

| Internal change | Consumer API that can be preserved |
|---|---|
| `Node` with child list changed to an indexed link array | `Iterable<T>` |
| Stack-based DFS changed to another traversal algorithm | `Iterator<T>` with the same declared order |
| Adjacency list changed to a map or adjacency matrix | `Iterable<T>` for traversal |
| Adding internal caching or snapshot | Returned values/DTOs |

Regression tests should retain cases for order, cycles, unreachable vertices, empty state, and exceptions. Do not test internal `Node`, `Vertex`, `Deque`, or specific `Map` classes if they are not part of the API contract.

## Costs and limitations

For a tree with `n` nodes, preorder or breadth-first traversal visits each node once, typically costing O(n). The stack or queue holds pending nodes; auxiliary space depends on the tree's shape and can reach O(n) in the worst case.

For a graph with `V` vertices and `E` edges, BFS or DFS using an adjacency list costs O(V + E) for the portion of the graph reachable from `start`. The `visited` set uses O(V) memory; `pending` can also hold O(V) vertices.

The `ValueTree` example is constructed immutably after the constructor, so the iterator does not have to handle structural modification. `ValueGraph` creates an adjacency snapshot when `breadthFirst()` or `depthFirst()` is called; the cost of copying the structure is O(V + E), and each iterator then traverses over that snapshot. This snapshot copies only adjacency lists and references to `T` values, not deep copies of `T` objects.

`ValueGraph` in the example is not synchronized for multiple threads. If one thread mutates the graph concurrently with snapshot creation, copying the map and neighbor sets still requires a synchronization mechanism. You can protect all write and copy operations with the same lock, or publish the graph as immutable after construction. Having the iterator hide `Vertex` does not automatically make the collection thread-safe.

`T` values used as keys in `ValueGraph` must have stable `equals()` and `hashCode()` while stored in the map or set. If a field participating in `equals()`/`hashCode()` changes after adding a vertex, the map or `visited` set may fail to look up the vertex properly. When mutable objects must be stored, use an immutable ID as the key and keep mutable data in a separate layer.

## Common design mistakes

**Returning `Iterator<Node<T>>` instead of `Iterator<T>`**

Consumers become coupled to `Node` and can mutate the structure. Return values or immutable DTOs instead.

**Not declaring traversal order**

Consumers may end up depending on the accidental order of `HashMap` or `HashSet`. Choose a meaningful order and test it, or explicitly state that the output is unordered.

**Not using `visited` when traversing a graph**

Cycles or multiple incoming edges can cause vertices to be processed in an infinite loop. Mark `visited` when scheduling a vertex.

**Returning the `children` or `adjacency` collection directly**

Consumers can modify edges and nodes. Keep the structure private; if information must be exposed, return an unmodifiable view or DTOs.

**Using a single iterator as shared state**

Two consumers will share the cursor and interfere with each other's traversal. Each call to `iterator()` should create separate traversal state, unless the API explicitly declares a shared traversal stream.

## Guiding principles

- Keep `Node`/`Vertex` and internal links private.
- Return `Iterator<T>` or `Iterable<T>` when consumers only need values.
- Return immutable DTOs when consumers need extra metadata such as depth or ID.
- Explicitly declare preorder, inorder, postorder, BFS, or DFS.
- Use `visited` to avoid vertex repetition in cyclic graphs.
- Create a new iterator with separate `pending`/`visited` state for each traversal.
- Do not let consumers directly mutate child lists or adjacency lists.
- Test the observable contract, not internal `Node` structure details.

Hiding node structure lets the collection control traversal and protect tree or graph invariants. When the iterator returns only needed data, client code can focus on business logic and continue working even if the internal storage structure changes.
