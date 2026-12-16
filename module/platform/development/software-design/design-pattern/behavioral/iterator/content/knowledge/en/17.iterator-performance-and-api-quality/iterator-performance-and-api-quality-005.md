# Memory Cost of Cursors, Stacks, Snapshots, and Visited Sets

`Iterator` enables application code to traverse elements through a unified interface. However, an innocent-looking `for-each` loop can still retain substantial data in memory. The cost depends on the state the iterator must maintain: a cursor pointing to the current position, a stack to backtrack to prior branches, a snapshot of the collection, or a set tracking already-encountered elements.

In the Iterator pattern, two parts must be evaluated together: **auxiliary traversal memory** and **inherent memory of the data structure**. An iterator over an `ArrayList` typically keeps only a few state fields, whereas a graph traversal algorithm might hold millions of entries in a queue and a `visited` set. Both traversals use `Iterator`, yet their memory characteristics differ sharply.

## 1. Four Common Kinds of Traversal State

Let `n` denote the number of elements, `h` the tree height, `V` the number of vertices, and `E` the number of edges in a graph. The complexities below describe auxiliary memory, excluding the collection or data structure that already existed before traversal began.

| State | Data retained | Typical auxiliary memory | When needed |
|---|---|---:|---|
| Cursor | Current position, reference to next element, check flags | `O(1)` | Sequential traversal of a collection |
| Stack | Positions to return to or unprocessed branches | `O(h)` to `O(n)` | Depth-first tree traversal, parsing, backtracking |
| Snapshot | Copy of element references at a point in time | `O(n)` | Need to traverse a stable set of elements as of snapshot creation |
| Visited set | Elements already processed to avoid repetition | `O(V)` | Traversing graphs with cycles or multiple paths to the same vertex |

These structures can appear simultaneously. For example, breadth-first graph traversal typically uses both a queue and a `visited` set; total auxiliary memory remains `O(V)` because each vertex enters each structure a bounded number of times. When analyzing an algorithm, sum the memory regions that can coexist and reduce to the dominant growth order.

## 2. Cursor: The Economical Choice for Sequential Traversal

A sequential iterator usually needs only a reference to the collection, the next index or node, plus a couple of fields such as the last-returned position and a version counter used to detect modifications. This field count does not grow with the number of elements, so auxiliary memory is `O(1)`.

For `ArrayList`, a typical iterator stores the next index. For `LinkedList`, an iterator can hold a reference to the next node. Implementation details may vary by JDK, yet the `Iterator` contract does not require copying the entire collection.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (Iterator<String> it = names.iterator(); it.hasNext();) {
    String name = it.next();
    System.out.println(name);
}
```

The loop above needs only one active iterator. Traversing all `n` elements typically takes `O(n)` time and `O(1)` auxiliary memory. If `k` independent iterators are created concurrently, iterator state can be `O(k)`; each iterator still has constant-size state.

### Using `ListIterator` When Updating at the Traversal Position

`ListIterator` adds backward movement, index inspection, and modifying the list at the current position. `remove`, `set`, and `add` allow performing updates through the iterator itself, within the bounds of the API contract.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Anonymous"));
ListIterator<String> it = names.listIterator();

while (it.hasNext()) {
    String name = it.next();
    if (name.equals("Anonymous")) {
        it.set("Name not updated");
    }
}
```

The iterator still holds only a constant amount of state. There is no need to build a new list just to replace an element. With `LinkedList`, creating `listIterator(index)` may have to walk through nodes to the requested position; once the iterator is there, stepping forward or backward across adjacent nodes usually has constant cost. With `ArrayList`, indexed access usually has constant cost.

If the collection is structurally modified directly while an iterator is active, many standard implementations may detect it and throw `ConcurrentModificationException`. Use the iterator's update methods when supported by the API. The fail-fast mechanism is a development-time bug-detection aid; it is not a lock, does not guarantee detecting every modification, and does not make the collection safe for concurrent access by multiple threads.

## 3. Stack: Holding the Backtracking Path in Deep Traversal

Depth-first search (DFS) must remember which branch or position to resume after processing a subtree. When written recursively, this state lives on the call stack. When written iteratively, the program usually manages it explicitly with a `Deque`.

For binary trees, recursive DFS has stack depth proportional to height `h`: `O(h)`. A balanced tree has `h` approximately `log₂(n)`; a skewed tree can have `h = n`. For trees with arbitrary branching factor, implementation style affects state size: pushing all child nodes onto the stack can retain `O(n)` nodes at a node with very many children. An alternative is storing an iterator for the child list at each level, so the stack typically holds `O(h)` iterators.

The following example illustrates holding iterators of child lists. Assume `Node<T>` has two members `value` and `children`, where `children` is `List<Node<T>>`:

```java
final class DepthFirstIterable<T> implements Iterable<T> {
    private final Node<T> root;

    DepthFirstIterable(Node<T> root) {
        this.root = root;
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<>() {
            private final Deque<Iterator<Node<T>>> path = new ArrayDeque<>();
            private Node<T> nextNode;
            private boolean ready;

            {
                if (root != null) {
                    path.push(Collections.singleton(root).iterator());
                }
            }

            private boolean prepare() {
                if (ready) return true;

                while (!path.isEmpty()) {
                    Iterator<Node<T>> siblings = path.peek();
                    if (!siblings.hasNext()) {
                        path.pop();
                        continue;
                    }

                    Node<T> node = siblings.next();
                    if (!node.children.isEmpty()) {
                        path.push(node.children.iterator());
                    }
                    nextNode = node;
                    ready = true;
                    return true;
                }
                return false;
            }

            @Override
            public boolean hasNext() {
                return prepare();
            }

            @Override
            public T next() {
                if (!prepare()) throw new NoSuchElementException();
                ready = false;
                return nextNode.value;
            }
        };
    }
}
```

`path` holds one iterator for each child list currently being traversed. For a tree of height `h`, the path state is typically `O(h)`. This approach avoids pushing all children of a node onto the stack at once. Each call to `iterator()` creates separate traversal state, so two nested loops can advance independently.

This example assumes the tree is not structurally modified during traversal. Each child list's iterator may have its own mutation rules; with `ArrayList`, structural changes while a child iterator is active typically result in `ConcurrentModificationException`. If the tree contains cycles or a node can appear via multiple branches, the path stack does not automatically prevent revisiting; a `visited` set is then required as well.

## 4. Snapshot: Trading Memory for Stable Semantics

A snapshot is a copy of element references at a point in time. Creating a snapshot of `n` elements usually requires `O(n)` memory and `O(n)` copy time. Once created, a loop reading the snapshot list can continue even if the source list changes, because the iterator traverses a separate collection.

```java
List<String> snapshot = List.copyOf(source);

for (String item : snapshot) {
    process(item);
}
```

`List.copyOf` produces an unmodifiable list and rejects `null` elements. If a modifiable snapshot or `null` support is needed, `new ArrayList<>(source)` can be used. Both approaches copy the list structure and element references; they **do not deep-copy** the inner objects. If an element object is mutated, both the source list and the snapshot still reference that same object.

Snapshots are useful when a task must traverse the exact set of elements recorded at the start. In return, it holds additional references to `n` elements and can extend the lifetime of those objects. For very large collections, this cost can be substantial. Creating a snapshot from a non-thread-safe collection while another thread modifies it does not automatically become safe either; proper synchronization or an API with clearly defined concurrency semantics is required.

`CopyOnWriteArrayList` is another option for read-heavy, write-rare scenarios. Its iterator traverses the backing array as of when the iterator was created, so it does not reflect later updates and does not throw `ConcurrentModificationException` due to them. Each write may copy the array, costing time and memory proportional to list size. Thus, this collection fits when reads vastly outnumber writes and the list has an appropriate size.

## 5. Visited Set: Preventing Duplicate Processing in Graphs

In a graph, a vertex can be reached via multiple paths and cycles may exist. If an iterator only keeps a current position or stack, the algorithm might process a vertex multiple times or loop indefinitely. A `visited` set records vertices already discovered.

```java
static void breadthFirstSearch(Node start) {
    if (start == null) return;

    Set<Node> visited = new HashSet<>();
    Deque<Node> queue = new ArrayDeque<>();
    visited.add(start);
    queue.addLast(start);

    while (!queue.isEmpty()) {
        Node current = queue.removeFirst();
        process(current);

        for (Node neighbor : current.neighbors()) {
            if (visited.add(neighbor)) {
                queue.addLast(neighbor);
            }
        }
    }
}
```

`visited.add(neighbor)` both checks and records a new element, avoiding a separate lookup. Each vertex is added to the queue at most once. In the general case, the visited set uses `O(V)` memory; the queue can also hold up to `O(V)` vertices. Graph traversal time using adjacency lists is `O(V + E)` assuming hash set operations have constant average cost.

`HashSet` determines duplicates by `equals` and `hashCode`. If two nodes differ by identity yet are considered value-equal, they may be collapsed into one visited element. When an algorithm needs to distinguish individual objects, a set backed by `IdentityHashMap` can be created:

```java
Set<Node> visited = Collections.newSetFromMap(new IdentityHashMap<>());
```

This option uses reference comparison (`==`). It suits object graphs where node identity is the criterion. Keep `equals`/`hashCode` rules stable while a node resides in a `HashSet`; mutating fields used by those two methods can break set lookups.

## 6. Summing Costs When Structures Combine

An algorithm may use several structures simultaneously. Determine the maximum number of elements each structure holds, then sum them:

| Scenario | Concurrent structures | Auxiliary memory |
|---|---|---:|
| Sequential `ArrayList` traversal | One iterator | `O(1)` |
| Binary tree DFS | Call stack or explicit stack | `O(h)` |
| Multi-way tree DFS pushing all child nodes | Stack of pending nodes | Potentially `O(n)` |
| Graph BFS | Queue and `visited` | `O(V)` |
| Traversing a list copy | Snapshot and snapshot iterator | `O(n)` |
| Traversing a tree with possible repeated nodes | Path stack and `visited` | Typically `O(h + V)`, at most `O(V)` by graph size |

Big-O figures help compare trends as data grows. They do not state exact byte counts. A `HashSet` typically has higher overhead than an array of references with the same element count due to the hash table, internal nodes or buckets, and load factor. `ArrayDeque` also requires backing storage for pending elements. Boxing primitives into `Integer` or `Long` creates extra objects and references; when large-scale optimization is needed, primitive-specialized structures can reduce overhead.

An iterator can also keep a collection or current node alive via references. An iterator kept around long after a loop ends can prevent the garbage collector from reclaiming the collection and associated elements. Avoid holding an iterator longer than the lifetime of the task that needs it.

## 7. Selecting API Semantics Based on Memory Requirements

Before choosing a traversal strategy, answer three questions: what changes does the program need to observe, what must be remembered as already processed, and how many elements can be held simultaneously at most?

- **Sequential traversal only:** prefer cursor-based iterators. This is usually the `O(1)` auxiliary memory choice.
- **Need to remove or update the element being traversed:** consider `Iterator.remove()` or `ListIterator` operations, matching the collection's capabilities.
- **Need a stable set of elements at start time:** consider a snapshot and accept the `O(n)` cost. Clarify whether the snapshot is shallow or deep and whether `null` is allowed.
- **Need to traverse trees or hierarchical structures:** choose DFS or BFS according to desired output order. Estimate worst-case stack or frontier size.
- **Need to traverse graphs with cycles or converging paths:** use `visited` with an appropriate node-identity criterion. Budget `O(V)` memory.
- **Multiple threads reading and writing concurrently:** pick a concurrent collection based on the iterator semantics published by the API. Fail-fast does not replace synchronization; weakly consistent and snapshot iterators carry different guarantees as well.

Do not pick a snapshot merely to avoid `ConcurrentModificationException`: snapshots change the semantics of what data is observed and can sharply raise peak memory. Similarly, adding `visited` to a linear list with no duplicates can add unnecessary overhead. Auxiliary structures should reflect the actual requirements of the traversal.

## 8. Testing Memory and Edge-Case Behavior

Testing correct output is necessary, but not sufficient to evaluate iterator quality. Design data and scenarios that expose unexpected auxiliary state growth:

1. **Empty and single-element collections:** `hasNext()` must return the exact result; `next()` on an exhausted iterator must throw `NoSuchElementException`.
2. **Large collections:** full traversal and early-stop traversal. Check whether the implementation copies all data even when the caller only takes the first few elements.
3. **Multiple concurrent iterators:** create two iterators from the same `Iterable`, interleave `next()` calls, and verify their states remain independent.
4. **Mutation during traversal:** test `remove`/`add`/`set` through the iterator and behavior when the collection is modified directly. Specific outcomes depend on the collection contract; do not write tests expecting every implementation to throw `ConcurrentModificationException`.
5. **Skewed trees and very wide trees:** skewed trees expose deep stacks; wide trees expose the cost when an implementation pushes all child nodes onto the stack.
6. **Graphs with cycles and multiple paths to the same node:** verify each node is processed according to the algorithm's policy and traversal terminates.
7. **Nodes equal by `equals`:** verify whether `HashSet` or an identity-based set matches the domain definition of a node.
8. **Snapshots with mutable elements or `null`:** verify the shallow nature of the copy and the null rules of the chosen API.

To compare actual memory, run cases with increasing input sizes and observe heap usage after warm-up, using the same data and execution conditions. Profilers or object-layout tools can be used when exact overhead needs to be measured. Do not deduce exact byte counts from Big-O alone; JVM, JDK, architecture, and allocation behavior all affect the outcome.

## Conclusion

Cursors retain minimal state for sequential traversal; stacks retain paths to resume; snapshots retain references of a dataset at a point in time; `visited` sets retain processing history to handle cycles and duplicate elements. The quality of an iterator API depends on whether that state matches the semantics callers need, has clear bounds, and behaves predictably as data grows. Analyze auxiliary memory alongside runtime, collection mutation rules, and concurrency behavior before choosing an implementation.
