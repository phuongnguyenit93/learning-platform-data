# Choosing Preorder, Inorder, or Postorder Based on Tree Structure

*Chapter: Tree, Graph, and Hierarchical Structure Traversal*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern allows client code to traverse elements sequentially without needing to know whether the data is stored in an array, a linked list, or another structure. For a binary tree, the same set of nodes can be traversed in multiple orders. Choosing preorder, inorder, or postorder determines where the parent node and child nodes appear in the resulting sequence.

There is no single best order for every problem. Preorder is useful when the parent node must be processed before its child nodes; inorder is commonly used to read data in sorted order in a binary search tree; postorder is suitable when child nodes must be processed before the parent node, such as computing tree size or freeing a structure bottom-up. An iterator can encapsulate the traversal algorithm so that the client only receives one value at a time.

## 1. Tree structure and traversal orders

In a binary tree, each node has at most two child branches: left and right. Tree traversal visits nodes according to a defined rule. The three fundamental orders differ in when the root node is processed relative to its two subtrees:

- **Preorder:** root, left subtree, right subtree.
- **Inorder:** left subtree, root, right subtree.
- **Postorder:** left subtree, right subtree, root.

Consider the following tree:

```text
          A
         / \
        B   C
       / \   \
      D   E   F
```

Corresponding traversal results:

| Order | Rule | Result sequence |
|---|---|---|
| Preorder | Root → Left → Right | `A, B, D, E, C, F` |
| Inorder | Left → Root → Right | `D, B, E, A, C, F` |
| Postorder | Left → Right → Root | `D, E, B, F, C, A` |

The terms “left” and “right” are only meaningful when the structure is a binary tree or a tree with an equivalent left/right branch convention. For an n-ary tree, preorder and postorder can be generalized by traversing children in a defined order; inorder has no universal definition for n-ary trees.

## 2. Preorder: processing the parent node first

Preorder visits the current node first, then traverses the left subtree and then the right subtree. This rule fits when the parent node's information needs to be processed before descending into child nodes.

Common applications:

- Printing or serializing a tree structure in a way that allows reconstructing the tree when combined with null markers or branch delimiters.
- Copying a tree from the root down through its branches.
- Displaying a hierarchical structure in parent-before-children order, such as a directory tree or a UI component tree.
- Generating paths or inherited context from a parent node down to child nodes.

Recursive algorithm:

The recursive functions below are placed inside the class that owns `Node`, so they can access the `private` fields `value`, `left`, and `right`.

```java
static <E> void preorder(Node<E> node, Consumer<E> visitor) {
    if (node == null) {
        return;
    }

    visitor.accept(node.value);       // 1. Root
    preorder(node.left, visitor);     // 2. Left subtree
    preorder(node.right, visitor);    // 3. Right subtree
}
```

When `preorder(root, visitor)` is called, the callback receives the root's value first. Then the entire left subtree is processed before the algorithm moves to the right subtree.

## 3. Inorder: processing the node between two subtrees

Inorder traverses the left subtree first, processes the current node, and then traverses the right subtree. This order is especially useful for a Binary Search Tree (BST).

In a BST, all keys in the left subtree follow the rule of being smaller than the current node's key, while keys in the right subtree follow the rule of being larger (or according to the comparator and duplicate-handling policy defined by the implementation). Therefore, inorder returns keys in the BST's sorted order.

```java
static <E> void inorder(Node<E> node, Consumer<E> visitor) {
    if (node == null) {
        return;
    }

    inorder(node.left, visitor);      // 1. Left subtree
    visitor.accept(node.value);       // 2. Root
    inorder(node.right, visitor);     // 3. Right subtree
}
```

Note: inorder traversal of an arbitrary binary tree does not automatically produce a sorted sequence. An ascending result holds only when the tree satisfies the BST invariant and the comparison order is maintained.

Common applications:

- Listing BST keys in ascending order.
- Verifying key ordering in a search tree.
- Traversing an expression tree according to the rule that places operands before and after an operator; how parentheses are added depends on the structure and representation goal.

## 4. Postorder: processing the parent node after child nodes

Postorder traverses the left subtree, then the right subtree, and finally processes the current node. When the callback is invoked for a node, its child nodes have already been processed.

```java
static <E> void postorder(Node<E> node, Consumer<E> visitor) {
    if (node == null) {
        return;
    }

    postorder(node.left, visitor);    // 1. Left subtree
    postorder(node.right, visitor);   // 2. Right subtree
    visitor.accept(node.value);       // 3. Root
}
```

Postorder fits tasks that need the child parts completed before the parent part:

- Computing the size, height, or aggregated value of a tree from child results.
- Evaluating expressions where each parent node depends on the results of its two operands.
- Deleting or freeing a structure from leaves up to the root.
- Producing the postfix representation of an expression tree.

For example, to count the number of nodes in a tree, each call can obtain results from the two subtrees and add the current node:

```java
static int size(Node<?> node) {
    if (node == null) {
        return 0;
    }
    return 1 + size(node.left) + size(node.right);
}
```

This is a postorder-style computation: the results of the two subtrees are determined before combining them into the parent node's result.

## 5. Choosing an order by processing goal

Start from the dependency relationship between parent and child nodes:

| Problem question | Suitable order | Reason |
|---|---|---|
| Need to process or record the parent before children? | Preorder | Current node is visited before both subtrees |
| Need to read BST keys in sorted order? | Inorder | Left → Root → Right under the BST invariant |
| Need child results before computing the parent node? | Postorder | Both subtrees are processed before the current node |
| Need to delete a tree from leaves up to the root? | Postorder | Parent is not processed before its children |
| Need to output a hierarchy in parent-before-children order? | Preorder | Each node appears before its child branches |

Example with the expression tree `((a + b) * c)`:

```text
        *
       / \
      +   c
     / \
    a   b
```

- Preorder: `* + a b c` — prefix form.
- Inorder: `a + b * c` — parentheses are needed to preserve operation grouping: `(a + b) * c`.
- Postorder: `a b + c *` — postfix form.

Traversal order affects the representation, not the tree structure itself. If an unambiguously parseable format is required, also specify parentheses, delimiters, or null-node markers.

## 6. Recursive traversal and depth limits

Recursive algorithms are concise because a tree structure is self-defined through subtrees. Each call processes one node and recursively calls the same algorithm on the branches.

For a tree with `n` nodes and height `h`:

- Time complexity of preorder, inorder, and postorder is O(n), because each node is visited exactly once.
- Call stack memory is typically O(h).
- A balanced tree has height around O(log n), whereas a skewed tree can have height O(n).
- A very deep tree can overflow the call stack (`StackOverflowError`) in Java.

If a tree can be very deep or constructed from external data, an iterator using an explicit `Deque`/stack typically controls traversal state better than recursion. Using a stack does not eliminate memory cost; it moves state from the call stack into a program-managed data structure.

## 7. Implementing an iterator for all three orders

One design approach is to provide an `Iterable<E>` for a chosen order. Each call to `iterator()` creates fresh traversal state, while the node structure remains encapsulated inside `BinaryTree`.

The example below uses an explicit stack and creates a lazy iterator: only when the client calls `next()` or `hasNext()` does the iterator prepare the next node. `Node` is not exposed outside; the iterator returns only `E` values.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class BinaryTree<E> implements Iterable<E> {
    public enum Order {
        PREORDER,
        INORDER,
        POSTORDER
    }

    public static final class Node<E> {
        private final E value;
        private final Node<E> left;
        private final Node<E> right;

        public Node(E value, Node<E> left, Node<E> right) {
            this.value = value;
            this.left = left;
            this.right = right;
        }
    }

    private final Node<E> root;

    public BinaryTree(Node<E> root) {
        this.root = root;
    }

    @Override
    public Iterator<E> iterator() {
        return new TreeIterator<>(root, Order.PREORDER);
    }

    public Iterable<E> traverse(Order order) {
        Objects.requireNonNull(order, "order");
        return () -> new TreeIterator<>(root, order);
    }

    private static final class Frame<E> {
        private final Node<E> node;
        private int state;

        private Frame(Node<E> node) {
            this.node = node;
        }
    }

    private static final class TreeIterator<E> implements Iterator<E> {
        private final Order order;
        private final Deque<Node<E>> stack = new ArrayDeque<>();
        private final Deque<Frame<E>> postorderStack = new ArrayDeque<>();
        private Node<E> current;
        private E nextValue;
        private boolean ready;

        private TreeIterator(Node<E> root, Order order) {
            this.order = order;
            switch (order) {
                case PREORDER:
                    if (root != null) stack.push(root);
                    break;
                case INORDER:
                    current = root;
                    break;
                case POSTORDER:
                    if (root != null) postorderStack.push(new Frame<>(root));
                    break;
                default:
                    throw new IllegalArgumentException("Unsupported traversal order");
            }
        }

        @Override
        public boolean hasNext() {
            prepareNext();
            return ready;
        }

        @Override
        public E next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            E result = nextValue;
            nextValue = null;
            ready = false;
            return result;
        }

        private void prepareNext() {
            if (ready) return;

            switch (order) {
                case PREORDER:
                    preparePreorder();
                    break;
                case INORDER:
                    prepareInorder();
                    break;
                case POSTORDER:
                    preparePostorder();
                    break;
                default:
                    throw new IllegalStateException("Unsupported traversal order");
            }
        }

        private void preparePreorder() {
            if (stack.isEmpty()) return;

            Node<E> node = stack.pop();
            if (node.right != null) stack.push(node.right);
            if (node.left != null) stack.push(node.left);

            nextValue = node.value;
            ready = true;
        }

        private void prepareInorder() {
            while (current != null) {
                stack.push(current);
                current = current.left;
            }

            if (stack.isEmpty()) return;

            Node<E> node = stack.pop();
            current = node.right;
            nextValue = node.value;
            ready = true;
        }

        private void preparePostorder() {
            while (!postorderStack.isEmpty()) {
                Frame<E> frame = postorderStack.peek();

                if (frame.state == 0) {
                    frame.state = 1;
                    if (frame.node.left != null) {
                        postorderStack.push(new Frame<>(frame.node.left));
                    }
                } else if (frame.state == 1) {
                    frame.state = 2;
                    if (frame.node.right != null) {
                        postorderStack.push(new Frame<>(frame.node.right));
                    }
                } else {
                    postorderStack.pop();
                    nextValue = frame.node.value;
                    ready = true;
                    return;
                }
            }
        }
    }
}
```

In `PREORDER`, the iterator pushes the right branch before the left branch because a stack operates in last-in, first-out (LIFO) order; this ensures the left branch is popped first. In `INORDER`, the iterator descends all the way down the left branch, pops the top node from the stack, and then moves to the right branch. In `POSTORDER`, each `Frame` records whether the left branch and right branch have been processed; only after both are complete is the node returned.

The `iterator()` method defaults to preorder so that `BinaryTree` can implement `Iterable<E>`. The `traverse(order)` method provides a dedicated `Iterable` for another order. Every time an iterator is obtained from the `traverse` result, a new `TreeIterator` is created, so two traversals do not share a stack or cursor.

Example of building a tree and choosing an order:

```java
BinaryTree.Node<String> d = new BinaryTree.Node<>("D", null, null);
BinaryTree.Node<String> e = new BinaryTree.Node<>("E", null, null);
BinaryTree.Node<String> f = new BinaryTree.Node<>("F", null, null);

BinaryTree.Node<String> b = new BinaryTree.Node<>("B", d, e);
BinaryTree.Node<String> c = new BinaryTree.Node<>("C", null, f);
BinaryTree<String> tree = new BinaryTree<>(
    new BinaryTree.Node<>("A", b, c)
);

for (String value : tree.traverse(BinaryTree.Order.PREORDER)) {
    System.out.print(value + " ");
}
// A B D E C F

for (String value : tree.traverse(BinaryTree.Order.INORDER)) {
    System.out.print(value + " ");
}
// D B E A C F

for (String value : tree.traverse(BinaryTree.Order.POSTORDER)) {
    System.out.print(value + " ");
}
// D E B F C A
```

## 8. Complexity of stack-based iterators

For a tree with `n` nodes and height `h`, all three iterators above visit each node exactly once:

| Order | Full-traversal time | Auxiliary space | Primary state |
|---|---:|---:|---|
| Preorder | O(n) | O(h), up to O(n) | Stack of pending nodes |
| Inorder | O(n) | O(h), up to O(n) | Stack of incomplete path and current pointer |
| Postorder | O(n) | O(h), up to O(n) | Stack of frames with processing state for both branches |

This is the overall complexity. A single call to `next()` may need to walk through multiple unemitted nodes, especially in inorder or postorder; therefore, you should not assume each `next()` call runs in O(1) worst-case time. However, the total cost of the entire traversal remains O(n).

## 9. Testing traversal orders and edge cases

Tests should verify the exact output sequence for each order, while also covering an empty tree, a single-node tree, skewed trees, and multiple independent iterators.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BinaryTreeTraversalTest {
    private BinaryTree<String> sampleTree() {
        BinaryTree.Node<String> d = new BinaryTree.Node<>("D", null, null);
        BinaryTree.Node<String> e = new BinaryTree.Node<>("E", null, null);
        BinaryTree.Node<String> f = new BinaryTree.Node<>("F", null, null);
        BinaryTree.Node<String> b = new BinaryTree.Node<>("B", d, e);
        BinaryTree.Node<String> c = new BinaryTree.Node<>("C", null, f);
        return new BinaryTree<>(new BinaryTree.Node<>("A", b, c));
    }

    @Test
    void returnsEachTraversalOrder() {
        BinaryTree<String> tree = sampleTree();

        assertIterableEquals(
            List.of("A", "B", "D", "E", "C", "F"),
            tree.traverse(BinaryTree.Order.PREORDER)
        );
        assertIterableEquals(
            List.of("D", "B", "E", "A", "C", "F"),
            tree.traverse(BinaryTree.Order.INORDER)
        );
        assertIterableEquals(
            List.of("D", "E", "B", "F", "C", "A"),
            tree.traverse(BinaryTree.Order.POSTORDER)
        );
    }

    @Test
    void emptyTreeHasNoElementsInAnyOrder() {
        BinaryTree<String> tree = new BinaryTree<>(null);

        for (BinaryTree.Order order : BinaryTree.Order.values()) {
            Iterator<String> cursor = tree.traverse(order).iterator();
            assertFalse(cursor.hasNext());
            assertThrows(NoSuchElementException.class, cursor::next);
        }
    }

    @Test
    void singleNodeAppearsOnceInEveryOrder() {
        BinaryTree<String> tree = new BinaryTree<>(
            new BinaryTree.Node<>("only", null, null)
        );

        for (BinaryTree.Order order : BinaryTree.Order.values()) {
            assertIterableEquals(List.of("only"), tree.traverse(order));
        }
    }

    @Test
    void iteratorsHaveIndependentState() {
        BinaryTree<String> tree = sampleTree();
        Iterator<String> first = tree.traverse(BinaryTree.Order.PREORDER).iterator();
        Iterator<String> second = tree.traverse(BinaryTree.Order.PREORDER).iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }
}
```

In the test above, `assertIterableEquals` compares both element count and element order. The examples use `List.of(...)`, which requires Java 9 or higher; JUnit 5 is used for annotations and assertions. `import` declarations in the other illustrative snippets are omitted to focus on the algorithms.

Additional edge cases to watch for:

- **Left-only tree:** verify the stack does not miss nodes when there are no right branches.
- **Right-only tree:** verify the iterator advances properly when left branches are always empty.
- **Deeply skewed tree:** verify the stack-based version does not depend on JVM recursion depth.
- **`null` node values:** `ArrayDeque` stores nodes rather than values, so the iterator can still return `null` if the API permits it; `hasNext()` must rely on node state, not `nextValue != null`.
- **Repeated calls to `hasNext()`:** must not consume or skip the next node.
- **Calling `next()` after exhaustion:** must throw `NoSuchElementException`.
- **Creating multiple iterators:** each iterator has its own stack and state.

## 10. Binary search trees and the significance of inorder

Inorder has a property frequently leveraged in a BST: if the search tree invariant is maintained, left → root → right traversal yields keys in the comparator's order. This makes it possible to list sorted data without building a list and calling sort.

Example:

```text
          8
        /   \
       3     10
      / \      \
     1   6      14
        / \     /
       4   7   13
```

Inorder returns `1, 3, 4, 6, 7, 8, 10, 13, 14`. If the tree no longer satisfies the BST rule because a key was mutated or a link was altered, inorder cannot re-sort the data on its own; it only reflects the existing tree structure.

For duplicate keys, the implementation needs a clear policy: place duplicates on one side, store a list of values at a node, or use a composite key to create a distinct order. The comparator must also be consistent with how the tree defines ordering and uniqueness.

## 11. Distinguishing DFS from BFS

Preorder, inorder, and postorder are forms of Depth-First Search (DFS) for binary trees. They go deep down a branch before moving to another branch. Breadth-First Search (BFS), also called level-order, processes nodes level by level from top to bottom.

For the initial tree example:

- DFS preorder: `A, B, D, E, C, F`.
- BFS level-order: `A, B, C, D, E, F`.

BFS typically uses a FIFO queue instead of a stack. It is suitable when finding the nodes closest to the root by edge count, displaying level by level, or processing data by tier. Do not refer to level-order as a variant of inorder; it is a different traversal strategy.

## 12. Extending to graphs requires a visited set

A tree is a special case of a graph: it has a root, every node (except the root) has a unique parent path, and there are no cycles. A general graph can contain cycles or multiple paths to the same vertex. If you use a tree traversal algorithm without tracking visited vertices, the program can loop infinitely or process a vertex multiple times.

For graphs, DFS typically requires a `visited` set:

```java
static <V> void dfs(
        V vertex,
        Map<V, List<V>> graph,
        Set<V> visited,
        Consumer<V> visitor) {
    if (!visited.add(vertex)) {
        return;
    }

    visitor.accept(vertex);
    for (V neighbor : graph.getOrDefault(vertex, List.of())) {
        dfs(neighbor, graph, visited, visitor);
    }
}
```

`visited.add(vertex)` both checks and marks the vertex in one operation on a single-threaded set. If the graph is shared and updated concurrently, an additional consistency policy is needed for both the adjacency list and the `visited` set; a standalone `Set` does not make the entire DFS algorithm atomic.

For binary tree problems, no visited set is needed if the structure is truly a tree with no cyclic links. If the structure can contain cross-references or cycles, treat it as a graph rather than assuming it is a tree.

## 13. Choosing traversal order and iterator contract

A clean API can expose an order enum rather than forcing clients to call disparate methods or know the node structure. The contract should specify:

- What the default order of `iterator()` is.
- Which method requests other orders.
- Whether each iterator request creates independent traversal state.
- Whether tree modification is allowed while an iterator is active.
- Whether the iterator is fail-fast, snapshot-based, or requires client synchronization.
- Whether `null` element values are allowed.
- Whether `remove()` is supported; if not, throw `UnsupportedOperationException`.

In the `BinaryTree` example, `iterator()` defaults to preorder, `traverse(order)` selects another order, and each iterator holds its own stack. The example does not yet support modifying the tree during traversal. A production implementation should keep nodes immutable, take a structural snapshot, or declare an explicit modification-detection policy. Clients should not be allowed to directly mutate left/right pointers while an iterator is using them.

## Conclusion

Choose preorder when the root must be processed before its subtrees, inorder when left–root–right order is needed (especially to list BSTs in sorted order), and postorder when subtree results must be ready before processing the parent node. All three orders visit each node once, running in O(n) time with O(h) auxiliary space via stack or recursion. An Iterator can encapsulate stack state and return only node values, allowing clients to choose a traversal strategy without depending on the tree's internal representation.
