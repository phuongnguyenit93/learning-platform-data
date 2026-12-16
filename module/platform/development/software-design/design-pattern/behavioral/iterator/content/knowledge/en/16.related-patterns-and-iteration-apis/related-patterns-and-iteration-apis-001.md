# Iterator and Composite When Traversing Hierarchical Structures

## Objectives

After this lesson, you can:

- Explain how the Composite pattern represents hierarchical structures using component and container objects.
- Distinguish the responsibilities of Composite from the responsibilities of Iterator.
- Design iterators that traverse an entire tree in depth-first or breadth-first order.
- Distinguish an iterator that traverses direct children from an iterator that traverses all descendants.
- Choose between recursive traversal, an explicit iterator, or APIs such as `Iterable` and `Spliterator` based on requirements.
- Define the contract when the tree structure changes during traversal and handle cycles if the actual structure is a graph.
- Write tests for ordering, empty trees, leaf nodes, independent iterators, and exhaustion state.

## The problem: a multi-level structure

Many models in software take a hierarchical form:

- Directories containing subdirectories and files.
- UI components containing other UI components.
- Categories containing subcategories and products.
- Syntax trees containing subexpressions.
- Organizations containing departments and employees.

For example, a directory tree:

~~~text
workspace/
├── docs/
│   ├── guide.md
│   └── api.md
└── images/
    └── logo.png
~~~

Client code wants to process each node in a defined order, without writing separate logic for directories, subdirectories, and files everywhere. Composite helps represent all levels with a common component type. Iterator helps traverse the elements according to a policy without making client code manage a stack or queue itself.

The two patterns solve related but distinct problems:

- **Composite** models containment relationships and hierarchical structure.
- **Iterator** models how to step through elements and maintain traversal position state.

A Composite object does not by itself dictate a single traversal order. The same tree can be traversed depth-first, breadth-first, leaf nodes only, or only nodes matching a condition.

## Composite provides the component structure

The Composite pattern typically has three roles:

| Role | Responsibility | Directory tree example |
|---|---|---|
| Component | Defines a common interface for leaf nodes and container nodes. | `TreeNode` |
| Leaf | Represents an object that contains no child components. | `FileNode` |
| Composite | Contains and manages a list of child components. | `DirectoryNode` |

A simple interface for a tree:

~~~java
import java.util.List;

interface TreeNode {
    String name();

    // Returns only the direct children of this node.
    List<TreeNode> children();
}
~~~

A leaf node has no children:

~~~java
import java.util.List;
import java.util.Objects;

final class FileNode implements TreeNode {
    private final String name;

    FileNode(String name) {
        this.name = Objects.requireNonNull(name);
    }

    @Override
    public String name() {
        return name;
    }

    @Override
    public List<TreeNode> children() {
        return List.of();
    }
}
~~~

A Composite node holds a list of children:

~~~java
import java.util.List;
import java.util.Objects;

final class DirectoryNode implements TreeNode {
    private final String name;
    private final List<TreeNode> children;

    DirectoryNode(String name, List<? extends TreeNode> children) {
        this.name = Objects.requireNonNull(name);
        this.children = List.copyOf(children);
    }

    @Override
    public String name() {
        return name;
    }

    @Override
    public List<TreeNode> children() {
        return children;
    }
}
~~~

Both `DirectoryNode` and `FileNode` are `TreeNode` instances. Client code can call `name()` and `children()` without casting to check whether a node is a directory or a file. For a leaf node, the child list is empty.

In this example, the structure is made immutable after creation: `List.copyOf` creates a child list that cannot be modified through the returned reference. This keeps the traversal contract simple and avoids a child iterator held by an active iterator being unexpectedly mutated.

The contract of `TreeNode.children()` should specify that the returned list is always non-null and contains no null elements. The iterators in this lesson use `null` to represent the exhausted state, so every actual node must be a valid object. `List.copyOf` in `DirectoryNode` rejects null elements at construction time.

## Composite does not imply a single traversal style

The `children()` method only returns direct children. It does not descend into lower levels on its own.

Given the tree:

~~~text
root
├── docs
│   └── guide.md
└── images
    └── logo.png
~~~

`root.children()` only returns `docs` and `images`. It does not return `guide.md` or `logo.png`. To traverse the entire tree, you must define a recursive policy or an iterator that combines the child lists.

This matters because many APIs are easy to misunderstand:

- An iterator over the child list traverses only one level.
- A tree iterator can traverse the root node and all descendants.
- A leaf iterator returns only nodes with no children.
- A conditional iterator may skip certain nodes while still traversing their children.

Name and document APIs so callers know clearly which set of elements the iterator returns and in what order.

## Iterator and Composite separate responsibilities

You can place the `iterator()` method directly on the tree object or provide an external iterator class.

~~~text
DirectoryNode / FileNode
        |
        | children()
        v
   Tree structure
        ^
        |
   PreOrderIterator
        |
        | next()
        v
    Next TreeNode
        |
        v
    Client code
~~~

Composite manages parent-child relationships. Iterator manages traversal state such as the stack of child iterators, the next node, and the visitation order.

By separating responsibilities:

- New traversal orders can be added without changing how Composite stores data.
- The internal structure of a container node can change without forcing client code to rewrite loops.
- Multiple iterators can traverse the same tree independently, each with its own state.
- Client code can stop early after a number of nodes without pre-building a list of the entire tree.

## Pre-order depth-first traversal

Pre-order traversal visits a node before traversing its children. For each node, we process the current node, then descend into each branch in child order.

For the example tree, the pre-order sequence is:

~~~text
root
docs
guide.md
images
logo.png
~~~

Rules:

1. Return the root node.
2. If the current node has children, traverse the first child first.
3. When a branch is exhausted, return to the nearest ancestor branch that still has unvisited children.
4. Finish when all child iterators on the stack are exhausted.

### Implementing PreOrderIterator

You can use a stack containing iterators of child lists. Each frame on the stack represents the child list currently being traversed at one level.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

final class PreOrderIterator implements Iterator<TreeNode> {
    private final Deque<Iterator<TreeNode>> parents =
        new ArrayDeque<>();

    private TreeNode next;

    PreOrderIterator(TreeNode root) {
        this.next = Objects.requireNonNull(root);
    }

    @Override
    public boolean hasNext() {
        return next != null;
    }

    @Override
    public TreeNode next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        TreeNode current = next;

        Iterator<TreeNode> childIterator =
            current.children().iterator();

        if (childIterator.hasNext()) {
            parents.push(childIterator);
        }

        advance();
        return current;
    }

    private void advance() {
        next = null;

        while (!parents.isEmpty()) {
            Iterator<TreeNode> children = parents.peek();

            if (children.hasNext()) {
                next = children.next();
                return;
            }

            parents.pop();
        }
    }
}
~~~

How `next()` works:

- Save the next node into `current` to return.
- Obtain the child list iterator of that node.
- If it has children, push the child iterator onto the top of the stack.
- Call `advance()` to find the next node.
- Return the current node to client code.

`advance()` always prioritizes the iterator at the top of the stack. When a child iterator runs out of elements, it is popped from the stack; the parent level's iterator resumes from where it stopped.

### Tracing stack state

Suppose the tree has the structure:

~~~text
root
├── docs
│   └── guide.md
└── images
    └── logo.png
~~~

| Node just returned | Action before finding next node | Next node |
|---|---|---|
| `root` | Push iterator `[docs, images]` | `docs` |
| `docs` | Push iterator `[guide.md]` above root's iterator | `guide.md` |
| `guide.md` | Child iterator exhausted, return to root's iterator | `images` |
| `images` | Push iterator `[logo.png]` | `logo.png` |
| `logo.png` | Child iterators exhausted; all frames popped from stack | Exhausted |

The stack only stores iterators for active levels, without needing to push every child node of every level into a result list. For a tree of height `h`, the navigation state of this implementation is typically `O(h)`, excluding the memory used by the tree structure itself.

### Recursive traversal vs. iterator

A recursive function can be written more concisely:

~~~java
void visit(TreeNode node) {
    process(node);

    for (TreeNode child : node.children()) {
        visit(child);
    }
}
~~~

Recursion is suitable when the tree is shallow, the operation is simple, and there is no need to pause between elements. An explicit iterator is useful when:

- The caller needs to control when the next element is retrieved.
- Traversal may stop early.
- You want to compose the iterator with filtering or mapping adapters.
- The tree may be very deep and you do not want to rely on the JVM call stack.
- You want multiple traversal policies behind the same interface.

### Post-order: processing children before parent

Another DFS strategy is post-order. For each node, the iterator traverses all subtrees before returning the parent node. The order on the example tree is:

~~~text
guide.md
api.md
docs
logo.png
images
root
~~~

Post-order fits when the operation on a parent node depends on the results of its children, such as computing total directory size, releasing resources bottom-up, or evaluating an expression tree. A post-order iterator typically has to track state for each frame (for example, whether children have already been expanded) to know when a node is ready to be returned.

| Order | Rule | Example tasks |
|---|---|---|
| Pre-order | Return parent first, then traverse children. | Displaying a tree, building paths, or numbering nodes on entry. |
| Post-order | Traverse children first, return parent afterward. | Summing from leaves upward, deleting a tree, or evaluating expressions. |
| Breadth-first | Finish one level before the next level. | Finding the node closest to the root or displaying level by level. |

## Breadth-first traversal

Breadth-first traversal visits nodes level by level: process the root, then all direct children, and only then the grandchildren.

For the same tree, the breadth-first order is:

~~~text
root
docs
images
guide.md
logo.png
~~~

Unlike pre-order which uses a stack, breadth-first uses a FIFO queue:

1. Enqueue the root node.
2. Dequeue the head node and return it.
3. Enqueue that node's direct children at the back of the queue.
4. Repeat until the queue is empty.

~~~java
import java.util.ArrayDeque;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Queue;

final class BreadthFirstIterator implements Iterator<TreeNode> {
    private final Queue<TreeNode> pending = new ArrayDeque<>();

    BreadthFirstIterator(TreeNode root) {
        pending.add(root);
    }

    @Override
    public boolean hasNext() {
        return !pending.isEmpty();
    }

    @Override
    public TreeNode next() {
        if (pending.isEmpty()) {
            throw new NoSuchElementException();
        }

        TreeNode current = pending.remove();

        for (TreeNode child : current.children()) {
            pending.add(child);
        }

        return current;
    }
}
~~~

Memory differences:

| Strategy | Control structure | Typical auxiliary memory |
|---|---|---|
| DFS pre-order | Stack of child iterators | `O(h)` when storing iterators per level |
| BFS | Queue of pending nodes | `O(w)`, where `w` is the maximum width of the frontier |

DFS usually saves memory on wide, shallow trees. BFS is useful when finding the node closest to the root by edge count or processing level by level, though the queue can grow large if a single level has many nodes.

No single order is always right. Choose based on business requirements: depth-based search, level-by-level processing, tree display, size calculation, or collecting nodes matching a predicate.

## Exposing a tree iterator via Iterable

If you want client code to use an enhanced for-loop, you can wrap the tree root in an object implementing `Iterable<TreeNode>`:

~~~java
import java.util.Iterator;
import java.util.Objects;

final class Tree implements Iterable<TreeNode> {
    private final TreeNode root;

    Tree(TreeNode root) {
        this.root = Objects.requireNonNull(root);
    }

    @Override
    public Iterator<TreeNode> iterator() {
        return new PreOrderIterator(root);
    }
}
~~~

Usage:

~~~java
Tree tree = new Tree(root);

for (TreeNode node : tree) {
    System.out.println(node.name());
}
~~~

Each call to `tree.iterator()` creates a new `PreOrderIterator`. Therefore, two loops have separate traversal state:

~~~java
Iterator<TreeNode> first = tree.iterator();
Iterator<TreeNode> second = tree.iterator();

System.out.println(first.next().name());  // root
System.out.println(first.next().name());  // docs

System.out.println(second.next().name()); // root
~~~

If the Tree object returned the same pre-stored iterator, loops would share a cursor and could cause each other to miss elements. `Iterable` should create a new iterator for each independent traversal, unless the API explicitly documents a shared cursor.

## Traversing leaves only or filtering by condition

A Composite usually contains both intermediate nodes and leaf nodes. Depending on the task, client code may only need files, only directories, or only nodes with matching names.

One option is to traverse the whole tree and filter in the loop:

~~~java
for (TreeNode node : tree) {
    if (node.children().isEmpty()) {
        processLeaf(node);
    }
}
~~~

This approach is simple, but client code still has to know how to identify a leaf node. You can encapsulate the condition into a filtering iterator. A filtering iterator must store the next matching element because it may have to read past several non-matching nodes.

A concise example:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<T> source;
    private final Predicate<? super T> predicate;

    private T next;
    private boolean ready;

    FilteringIterator(
            Iterator<T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source);
        this.predicate = Objects.requireNonNull(predicate);
    }

    @Override
    public boolean hasNext() {
        if (ready) {
            return true;
        }

        while (source.hasNext()) {
            T candidate = source.next();

            if (predicate.test(candidate)) {
                next = candidate;
                ready = true;
                return true;
            }
        }

        return false;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        T result = next;
        next = null;
        ready = false;
        return result;
    }
}
~~~

When used with a tree:

~~~java
Iterator<TreeNode> leaves = new FilteringIterator<>(
    tree.iterator(),
    node -> node.children().isEmpty()
);

while (leaves.hasNext()) {
    processLeaf(leaves.next());
}
~~~

In this adapter, `hasNext()` may consume several source elements to find a matching node, but caches only one result. Calling `hasNext()` multiple times in a row does not lose the cached element and does not re-evaluate the predicate on the same element.

This differs from a one-to-one mapping iterator: mapping typically transforms exactly one element per `next()` call, whereas filtering may skip multiple source elements before returning one element.

## Iterator and Visitor when operating on a tree

Iterator answers the question: "Which node comes next in this traversal order?"

Visitor answers the question: "What operation should be performed when encountering a node type?"

The two patterns can be combined:

~~~java
for (TreeNode node : tree) {
    visitor.visit(node);
}
~~~

When the node structure has multiple types and each requires different handling, Visitor can provide a separate method for each type. Iterator still determines the order of walking the tree.

| Criterion | Iterator | Visitor |
|---|---|---|
| Focus | Traversal state and order | Behavior executed on each element type |
| Extension | Add new traversal strategies | Add new operations over the element structure |
| Node type awareness | Not necessarily | Usually needs to distinguish element types |
| Composition | Can supply elements to a visitor | Can be invoked at each iterator step |

If you only need to print the names of all nodes, an iterator and a simple processing function are usually enough. If you need multiple operations such as computing sizes, checking permissions, exporting formats, or parsing across many node types, Visitor can help group each operation into a separate object.

## When to use Spliterator or Stream?

`Iterator` is suited for a single sequential traversal driven by client code. Java also has `Spliterator`, an interface that supports traversal and can split a portion of data into smaller parts via `trySplit()`.

For a tree, a custom `Spliterator` can split subbranches for parallel processing, but splitting needs to balance load and preserve declared characteristics such as ordering or size. Do not declare `SIZED` or `SUBSIZED` if they cannot be guaranteed accurately.

`Iterable` has a default `spliterator()` method backed by the iterator. If you only implement `Iterator`, applications can still use sequential APIs:

The default spliterator created from an iterator generally does not know the size in advance and does not necessarily split efficiently. If you need parallel streams or characteristics like `ORDERED` and `SIZED`, implement or provide a dedicated `Spliterator` and declare only the characteristics the tree truly guarantees.

~~~java
tree.spliterator();

for (TreeNode node : tree) {
    process(node);
}
~~~

You can create a stream from an iterable:

~~~java
import java.util.stream.StreamSupport;

Stream<TreeNode> nodes =
    StreamSupport.stream(tree.spliterator(), false);

nodes.forEach(node -> process(node));
~~~

The `false` argument requests a sequential stream. To process in parallel, evaluate branch splittability, thread safety of the processing operation, and the ordering characteristics of the tree. Do not simply switch to `parallel()` assuming every tree distributes load well.

## Structural changes while an iterator is traversing

A tree iterator needs a clear contract if the Composite can change during traversal.

In the `DirectoryNode` example above, the child list is copied with `List.copyOf` and cannot be modified after creation. Both the name and child list fields are `final`. With nodes constructed this way, the hierarchy remains stable throughout traversal.

If the Composite is mutable, choose a policy:

- **Disallow modification during traversal:** document that the structure must remain stable until the iterator finishes.
- **Fail-fast:** the tree maintains a structural version; the iterator records the version at creation and detects external modifications.
- **Snapshot:** the iterator traverses a point-in-time snapshot of the child lists.
- **Weakly consistent:** allows concurrent updates and clearly documents which elements may appear during traversal.

Do not assume a tree iterator is automatically safe just because it uses a stack. Child lists can still be modified by other code.

If the iterator directly holds iterators of individual child lists such as `ArrayList`, modifying one of those lists outside the iterator can cause the child iterator to fail fast. That exception will propagate through the tree iterator unless caught and translated.

### Whole-tree snapshots require a consistent boundary

A simple approach is to copy the child list when each node is visited. However, if nodes are copied at different times, the result may combine state from multiple points in time. That is not necessarily an atomic snapshot of the entire tree.

If a consistent point-in-time snapshot is required, you need a mechanism protecting the copy of the whole structure, such as:

- Holding the same lock throughout the tree copy process.
- Using immutable structures and swapping the entire root with a new version.
- Using versioning or transactions to ensure every node belongs to the same logical version.

Once the snapshot is created, the iterator can traverse the copy without holding the original tree's lock.

## Trees and graphs with cycles are two different models

Composite usually represents a tree: every node (except the root) has one parent, and there is no path back to an ancestor node. However, some real-world structures allow an object to be referenced from multiple places or contain circular links. In that case, the data is closer to a graph than a tree.

Cycle example:

~~~text
A -> B -> C
     ^    |
     |____|
~~~

A naive DFS iterator can loop infinitely if it keeps following edges without recording visited nodes.

If you need to traverse a graph, use a visited set based on object identity, not just display name:

~~~java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

Set<TreeNode> visited =
    Collections.newSetFromMap(new IdentityHashMap<>());
~~~

When encountering a node, expand its children only if `visited.add(node)` returns `true`. An identity set distinguishes two different objects even if they have the same name or `equals()` considers them equal.

Decide clearly what encountering a node again means:

- Skip already-visited nodes to avoid cycles.
- Yield the repeated node without expanding its children again.
- Traverse per path, accepting that a node may appear multiple times.

This is a graph traversal policy and should not be silently added to a tree-shaped Composite iterator because it can change how many times nodes appear.

## Testing Composite iterators

Tests should verify traversal order, leaf node handling, exhaustion state, and iterator independence.

JUnit 5 example using `TreeNode`, `FileNode`, `DirectoryNode`, `Tree`, and the two iterators defined earlier:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class CompositeIteratorTest {

    private TreeNode sampleTree() {
        return new DirectoryNode(
            "root",
            List.of(
                new DirectoryNode(
                    "docs",
                    List.of(
                        new FileNode("guide.md"),
                        new FileNode("api.md")
                    )
                ),
                new DirectoryNode(
                    "images",
                    List.of(new FileNode("logo.png"))
                )
            )
        );
    }

    private List<String> collect(Iterator<TreeNode> iterator) {
        List<String> names = new ArrayList<>();

        while (iterator.hasNext()) {
            names.add(iterator.next().name());
        }

        return names;
    }

    @Test
    void preOrderVisitsParentBeforeItsDescendants() {
        Tree tree = new Tree(sampleTree());

        assertEquals(
            List.of(
                "root", "docs", "guide.md", "api.md",
                "images", "logo.png"
            ),
            collect(tree.iterator())
        );
    }

    @Test
    void breadthFirstVisitsOneLevelAtATime() {
        Iterator<TreeNode> iterator =
            new BreadthFirstIterator(sampleTree());

        assertEquals(
            List.of(
                "root", "docs", "images", "guide.md",
                "api.md", "logo.png"
            ),
            collect(iterator)
        );
    }

    @Test
    void leafRootProducesOneElement() {
        Tree tree = new Tree(new FileNode("readme.txt"));

        assertEquals(
            List.of("readme.txt"),
            collect(tree.iterator())
        );
    }

    @Test
    void emptyCompositeProducesOnlyItsRoot() {
        Tree tree = new Tree(
            new DirectoryNode("empty", List.of())
        );

        assertEquals(List.of("empty"), collect(tree.iterator()));
    }

    @Test
    void nextAfterExhaustionThrowsNoSuchElementException() {
        Iterator<TreeNode> iterator =
            new PreOrderIterator(new FileNode("only.txt"));

        assertEquals("only.txt", iterator.next().name());
        assertFalse(iterator.hasNext());

        assertThrows(
            NoSuchElementException.class,
            iterator::next
        );
    }

    @Test
    void eachIterableRequestCreatesAnIndependentIterator() {
        Tree tree = new Tree(sampleTree());

        Iterator<TreeNode> first = tree.iterator();
        Iterator<TreeNode> second = tree.iterator();

        assertEquals("root", first.next().name());
        assertEquals("docs", first.next().name());

        assertEquals("root", second.next().name());
    }

    @Test
    void leafHasNoChildren() {
        TreeNode file = new FileNode("notes.txt");

        assertTrue(file.children().isEmpty());
    }
}
~~~

The tests verify:

1. Pre-order processes parents before descendants and preserves sibling order.
2. Breadth-first processes nodes at the same level before descending to the next level.
3. A leaf root is returned exactly once.
4. An empty Composite still yields its root node; an empty child list does not drop the root.
5. Calling `next()` after exhausting the iterator throws `NoSuchElementException`.
6. Each call to `Tree.iterator()` creates independent traversal state.
7. A leaf node returns an empty child list.

When writing tests for mutable trees, add tests matching the chosen policy: fail-fast, snapshot, or weakly consistent. Do not assert a single traversal outcome if the contract permits multiple outcomes.

## Design selection guide

Before publishing a traversal API for a Composite, determine:

1. What is the common Component, and how do leaf nodes represent having no children?
2. Does `children()` return direct children or all descendants?
3. Does the iterator include the root node?
4. Is the order pre-order, post-order, breadth-first, or another business-specific order?
5. Does the iterator need to be lazy and support early stopping?
6. Is the structure immutable, fail-fast, snapshot, or weakly consistent?
7. Is the structure strictly a tree, or can it contain shared references and cycles?
8. Do you need `Iterable` for enhanced for-loops or `Spliterator` to support splitting?
9. Do you need Visitor to separate processing operations by node type?
10. Do tests verify ordering, leaf nodes, empty trees, termination state, and independent iterators?

Composite provides a way to represent hierarchical structures through a common component interface. Iterator provides a way to traverse that structure in an intentional order while keeping separate state per traversal. By separating these two responsibilities, the same tree can support multiple traversal strategies while client code continues to work through a consistent API.
