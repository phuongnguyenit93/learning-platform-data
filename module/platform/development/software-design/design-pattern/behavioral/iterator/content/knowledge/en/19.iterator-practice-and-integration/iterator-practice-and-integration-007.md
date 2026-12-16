# Building Depth-First and Breadth-First Iterators for a Mock Directory Tree

The Iterator pattern lets client code traverse elements without knowing the internal storage structure. In this practice exercise, we apply that pattern to model a mock directory tree and provide two traversal orders: Depth-First Search (DFS) and Breadth-First Search (BFS).

The goal is to build an `Iterable<FsNode>` for each traversal order. Each call to `iterator()` must create independent traversal state; `hasNext()` must be callable multiple times without losing elements; `next()` must throw `NoSuchElementException` when data is exhausted. We will also verify output order, behavior with `forEachRemaining()`, and the memory cost of each algorithm.

## 1. Problem Statement and Traversal Conventions

A mock directory tree consists of two node types:

- **Directory** has a name and a list of child nodes.
- **File** has a name and no child nodes.

We choose **pre-order** traversal for DFS: return the current node first, then traverse each child branch sequentially from left to right. For BFS, return nodes level by level: the root first, followed by all nodes at the next level in their declared child order.

Consider the following tree:

```text
project/
├── src/
│   ├── main/
│   │   └── App.java
│   └── README.md
├── test/
│   └── AppTest.java
└── pom.xml
```

The two traversal orders differ:

| Step | DFS pre-order | BFS level-by-level |
|---:|---|---|
| 1 | project | project |
| 2 | src | src |
| 3 | main | test |
| 4 | App.java | pom.xml |
| 5 | README.md | main |
| 6 | test | README.md |
| 7 | AppTest.java | AppTest.java |
| 8 | pom.xml | App.java |

The ordering among sibling nodes depends on their order in the `children` list. Defining this convention explicitly ensures tests have deterministic expected results.

## 2. Modeling Directory and File Nodes

We use an immutable `FsNode` class. The children list is copied upon node creation and only readable via a getter. This keeps the tree structure unchanged throughout traversal, keeping the example focused on Iterator rather than concurrency handling.

Java 8-compatible example:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class FsNode {
    private final String name;
    private final boolean directory;
    private final List<FsNode> children;

    private FsNode(String name, boolean directory, List<FsNode> children) {
        this.name = Objects.requireNonNull(name, "name");

        List<FsNode> copy =
                new ArrayList<FsNode>(Objects.requireNonNull(children, "children"));

        for (FsNode child : copy) {
            Objects.requireNonNull(child, "child");
        }

        if (!directory && !copy.isEmpty()) {
            throw new IllegalArgumentException("A file cannot have children");
        }

        this.directory = directory;
        this.children = Collections.unmodifiableList(copy);
    }

    static FsNode directory(String name, FsNode... children) {
        return new FsNode(name, true, Arrays.asList(children));
    }

    static FsNode file(String name) {
        return new FsNode(name, false, Collections.<FsNode>emptyList());
    }

    String name() {
        return name;
    }

    boolean isDirectory() {
        return directory;
    }

    List<FsNode> children() {
        return children;
    }
}
```

This class establishes several invariants:

1. A node name must not be `null`.
2. The children list must not be `null` and must not contain `null` nodes.
3. A file has no children.
4. The children list cannot be mutated through the returned object.

The model assumes the input is a directed tree: each node appears at one position and there are no cycles. In real filesystems, symbolic links or hard links can make the structure more like a graph than a tree. The final section of the lesson indicates how to handle avoiding repeated visits when needed.

## 3. Implementing DFS with a Stack of Child Iterators

DFS needs to backtrack to the parent node after finishing a branch. The straightforward approach is to use a stack. We could push all child nodes onto the stack, but that requires reversing child order to traverse left-to-right and may hold many pending nodes.

A cleaner approach is to hold **an iterator of the child list at each level**. The stack represents the current path. Each iterator remembers the next position among siblings; when a list is exhausted, we pop to return to the parent level.

```java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class DepthFirstIterable implements Iterable<FsNode> {
    private final FsNode root;

    DepthFirstIterable(FsNode root) {
        this.root = java.util.Objects.requireNonNull(root, "root");
    }

    @Override
    public Iterator<FsNode> iterator() {
        final Deque<Iterator<FsNode>> path =
                new ArrayDeque<Iterator<FsNode>>();

        // This iterator emits root first.
        path.push(Collections.singleton(root).iterator());

        return new Iterator<FsNode>() {
            private FsNode nextNode;
            private boolean ready;

            private boolean prepareNext() {
                if (ready) {
                    return true;
                }

                while (!path.isEmpty()) {
                    Iterator<FsNode> siblings = path.peek();

                    if (!siblings.hasNext()) {
                        path.pop();
                        continue;
                    }

                    FsNode node = siblings.next();

                    // Push child iterator onto stack so the next call goes deeper.
                    if (node.isDirectory() && !node.children().isEmpty()) {
                        path.push(node.children().iterator());
                    }

                    nextNode = node;
                    ready = true;
                    return true;
                }

                return false;
            }

            @Override
            public boolean hasNext() {
                return prepareNext();
            }

            @Override
            public FsNode next() {
                if (!prepareNext()) {
                    throw new NoSuchElementException();
                }

                FsNode result = nextNode;
                nextNode = null;
                ready = false;
                return result;
            }
        };
    }
}
```

The notable point lies in `prepareNext()`:

- If a node is already prepared, the method returns immediately. Thus calling `hasNext()` multiple times does not skip that node.
- If the iterator at the top of the stack is exhausted, we pop and continue checking the parent level's iterator.
- When a node is found, we record it as the next element. For a directory with children, its children list's iterator is pushed onto the stack.
- When the stack is empty, no more nodes remain to return.

We push the child iterator before returning the parent node, yet only read from the child iterator on the next preparation step. Consequently, the output order remains pre-order: parent first, followed by the first child branch.

Each call to `iterator()` creates a new stack and state variables. Two loops can traverse the same tree independently without sharing a cursor.

## 4. Implementing BFS with a Queue

BFS processes nodes level by level. The suitable structure is a FIFO queue: take the node at the front of the queue, then append its child nodes to the back of the queue.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class BreadthFirstIterable implements Iterable<FsNode> {
    private final FsNode root;

    BreadthFirstIterable(FsNode root) {
        this.root = java.util.Objects.requireNonNull(root, "root");
    }

    @Override
    public Iterator<FsNode> iterator() {
        final Deque<FsNode> queue = new ArrayDeque<FsNode>();
        queue.addLast(root);

        return new Iterator<FsNode>() {
            @Override
            public boolean hasNext() {
                return !queue.isEmpty();
            }

            @Override
            public FsNode next() {
                if (queue.isEmpty()) {
                    throw new NoSuchElementException();
                }

                FsNode current = queue.removeFirst();

                if (current.isDirectory()) {
                    for (FsNode child : current.children()) {
                        queue.addLast(child);
                    }
                }

                return current;
            }
        };
    }
}
```

On each `next()` call, the iterator removes the front node from the queue. If that node is a directory, its children are appended in list order. Child nodes will be processed after nodes already in the queue, so the algorithm finishes an entire level before moving to the next level.

Here `hasNext()` only inspects the queue without modifying state. `next()` throws `NoSuchElementException` when the queue is empty, matching the Iterator contract.

## 5. Building the Tree and Using Both Iterables

We build child nodes first and compose them into parent nodes:

```java
FsNode root = FsNode.directory("project",
    FsNode.directory("src",
        FsNode.directory("main",
            FsNode.file("App.java")
        ),
        FsNode.file("README.md")
    ),
    FsNode.directory("test",
        FsNode.file("AppTest.java")
    ),
    FsNode.file("pom.xml")
);

Iterable<FsNode> depthFirst = new DepthFirstIterable(root);
Iterable<FsNode> breadthFirst = new BreadthFirstIterable(root);

for (FsNode node : depthFirst) {
    System.out.println(node.name());
}

for (FsNode node : breadthFirst) {
    System.out.println(node.name());
}
```

Both objects implement `Iterable<FsNode>`, so calling code only needs a `for-each` loop. Consumers do not need to know that DFS uses a stack or BFS uses a queue. This is the exact benefit of Iterator: the traversal algorithm is encapsulated behind a standard interface.

If full paths need to be represented, nodes can be extended to store relative paths, or an iterator can return a result object containing `path` and `node`. Avoid constructing paths by walking upward to parents if the model does not store parent links; doing so increases iterator complexity and state.

## 6. Testing Traversal Order and the Iterator Contract

Tests should verify the entire sequence of results. Checking only the node count will miss wrong ordering or cases where one node is omitted while another is repeated.

With JUnit 5, we can collect node names into a list:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class DirectoryTraversalTest {
    private FsNode sampleTree() {
        return FsNode.directory("project",
            FsNode.directory("src",
                FsNode.directory("main", FsNode.file("App.java")),
                FsNode.file("README.md")
            ),
            FsNode.directory("test", FsNode.file("AppTest.java")),
            FsNode.file("pom.xml")
        );
    }

    private List<String> names(Iterable<FsNode> iterable) {
        List<String> result = new ArrayList<String>();
        for (FsNode node : iterable) {
            result.add(node.name());
        }
        return result;
    }

    @Test
    void depthFirstUsesPreOrderAndPreservesSiblingOrder() {
        Iterable<FsNode> traversal =
                new DepthFirstIterable(sampleTree());

        assertEquals(Arrays.asList(
                "project", "src", "main", "App.java",
                "README.md", "test", "AppTest.java", "pom.xml"),
                names(traversal));
    }

    @Test
    void breadthFirstVisitsOneLevelAtATime() {
        Iterable<FsNode> traversal =
                new BreadthFirstIterable(sampleTree());

        assertEquals(Arrays.asList(
                "project", "src", "test", "pom.xml",
                "main", "README.md", "AppTest.java", "App.java"),
                names(traversal));
    }

    @Test
    void nextThrowsAfterTraversalIsExhausted() {
        Iterator<FsNode> iterator =
                new DepthFirstIterable(sampleTree()).iterator();

        iterator.forEachRemaining(node -> {});

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

The tests above verify exact ordering and behavior after exhaustion. Add the following cases to increase coverage:

- **Root is a file only:** both DFS and BFS return a single node.
- **Empty directory:** returns that directory without producing extra nodes.
- **Multiple sibling directories:** confirms child ordering matches the input list.
- **Multiple `hasNext()` calls:** results remain stable until `next()` is called.
- **Multiple iterators from the same Iterable:** each iterator starts from the root and advances independently.
- **Calling `next()` after exhaustion:** always throws `NoSuchElementException`.

Example testing independent iterators:

```java
@Test
void eachIteratorHasIndependentTraversalState() {
    Iterable<FsNode> traversal = new DepthFirstIterable(sampleTree());
    Iterator<FsNode> first = traversal.iterator();
    Iterator<FsNode> second = traversal.iterator();

    assertEquals("project", first.next().name());
    assertEquals("project", second.next().name());

    assertEquals("src", first.next().name());
    assertEquals("src", second.next().name());
}
```

This is a key requirement when implementing `Iterable`: state must not be stored in a shared field of the `Iterable` object. If the stack or queue were created in the `Iterable` constructor and reused across all iterators, a second loop could start partway through or see an already exhausted iterator.

## 7. Combining forEachRemaining() and Partial Traversal

`forEachRemaining()` processes the remaining elements of the current iterator. It does not create a new iterator and does not return to the root. We can combine `next()` with `forEachRemaining()` to handle the root specially and then process everything else:

```java
Iterator<FsNode> iterator =
        new DepthFirstIterable(root).iterator();

FsNode first = iterator.next();
System.out.println("Root: " + first.name());

iterator.forEachRemaining(node ->
        System.out.println("Descendant: " + node.name()));
```

If the iterator has already been partially traversed, the consumer only receives the remaining suffix. If the iterator is exhausted, the consumer is never invoked. This allows the traversal API to be used flexibly in scenarios requiring early termination, partial processing, and handing off the remainder to a consumer.

Do not call `depthFirst.forEach(...)` when the goal is to continue a partially consumed iterator. `Iterable.forEach` starts a separate traversal via the `Iterable`, whereas `Iterator.forEachRemaining` consumes the state of the existing iterator.

## 8. Time and Space Analysis

Let `n` be the total number of nodes, `h` be the tree height, and `w` be the maximum number of nodes at any single level.

| Algorithm | Full Traversal Time | Auxiliary Memory | Retained State |
|---|---:|---:|---|
| DFS using child-iterator stack | `O(n)` | `O(h)` | One iterator per active level on the path |
| BFS using queue | `O(n)` | `O(w)` | Pending nodes in upcoming levels |

DFS has an advantage when the tree is very deep while each node has few children: the stack usually grows proportionally to height. BFS can require substantial memory if a level is very wide. In the worst case, both can use `O(n)` auxiliary memory: a skewed tree makes the stack deep, while a very wide tree makes the queue large.

Neither algorithm builds an intermediate result list. Nodes are emitted one by one, so callers can stop early without traversing the entire tree. The input tree itself occupies `O(n)` memory separately; the table above counts only the auxiliary state of the iterator.

If implementing DFS with a stack holding child nodes directly instead of an iterator stack, pay attention to push order. To visit the left child first, children must be pushed in reverse order. Moreover, a directory with many children can cause the stack to spike immediately upon expanding the directory. A stack of child iterators avoids pushing the entire child list onto the stack all at once.

## 9. Trees, Graphs, and Visited Sets

In a pure tree model, each node has one parent and there are no cycles, so DFS and BFS do not need a `visited` set. Each node has only one path from the root.

If the model is extended to support symbolic links, hard links, or child nodes shared across multiple directories, the structure can become a graph. In that case, semantics must be decided:

- To traverse **every occurrence along each path**, nodes may be processed multiple times, but a cycle-detection policy is required to avoid infinite loops.
- To traverse **each node object exactly once**, use a visited set. When object identity is the criterion, create a set by identity:

```java
Set<FsNode> visited =
        Collections.newSetFromMap(
                new IdentityHashMap<FsNode, Boolean>());
```

When adding a node to the stack or queue, add it only if `visited.add(node)` returns `true`. This set uses an additional `O(V)` memory where `V` is the number of distinct nodes. Choose the policy carefully because skipping duplicate nodes omits distinct paths leading to the same object.

For real filesystems, traversing symbolic links also depends on whether links are followed, access permissions, files disappearing mid-traversal, and link cycles. This practice exercise uses an in-memory tree to learn Iterator; no I/O or disk access is performed.

## 10. Common Mistakes When Self-Implementing

| Mistake | Consequence | Fix |
|---|---|---|
| Sharing a stack/queue across iterators | Two loops interfere with each other's state | Create state inside `iterator()` |
| `hasNext()` consumes a node on each call | Calling check twice drops elements | Cache the next node using a `ready` flag |
| `next()` returns `null` when exhausted | Violates the Iterator contract | Throw `NoSuchElementException` |
| DFS pushes children in forward order onto a node stack | Reverses sibling order in output | Push in reverse or use a stack of child iterators |
| BFS uses a stack instead of a queue | Traversal becomes depth-first | Use FIFO with `removeFirst()` and `addLast()` |
| Collecting all results before returning the iterator | Loses laziness and increases memory | Yield nodes when `next()` is called |
| Not defining a duplicate-node policy | Can loop infinitely or drop paths | Specify tree vs. graph and the `visited` policy |

In the example, `remove()` is not overridden, so `Iterator`'s default behavior is to throw `UnsupportedOperationException`. This is an appropriate choice for an immutable tree. To support node removal, the model must be redesigned and parent-child update semantics defined; you cannot safely remove a node simply by deleting an element from a child-list iterator if tree consistency must be preserved.

## 11. Extension Exercises

1. **Files-only traversal:** create an `Iterable` wrapping DFS or BFS that emits only nodes with `isDirectory() == false`. Ensure directories are still expanded to locate files underneath.
2. **Depth limit:** add a `maxDepth` parameter. Clearly define whether the root has depth 0 or 1 and test a limit of 0.
3. **Post-order traversal:** modify DFS to emit a directory after all its children have been traversed. A stack frame holding the child iterator and whether the node has been emitted can be used.
4. **Early-stop search:** write a function to find the first matching filename. Stop immediately when found without continuing to traverse remaining nodes.
5. **Count nodes by type:** use `forEachRemaining` to count files and directories, then compare with the result of a `for-each` loop.
6. **Graph with shared nodes:** allow two directories to reference the same node and test both policies: traversing every occurrence or traversing each object once using an identity set.

For each exercise, state the output order, auxiliary data structures used, time and space complexity, and edge cases.

## Conclusion

Two `Iterable` implementations traverse the same tree while providing different orders. DFS uses a stack of child iterators to track the current path and typically requires `O(h)` memory; BFS uses a queue to process level by level and requires up to `O(w)` memory for the frontier. Encapsulating each algorithm behind `Iterable<FsNode>` lets calling code use `for-each` loops, `Iterator`, and `forEachRemaining()` without depending on internal structures. When extending from a tree to a graph, define the duplicate-node policy clearly and consider a `visited` set.
