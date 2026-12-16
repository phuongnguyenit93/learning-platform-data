# Handling Empty Trees, Leaf Nodes, and Deeply Skewed Trees

When building an iterator for a tree, three cases should be handled from the start: an empty tree, leaf nodes, and trees with very large height caused by nodes skewed to one side. These cases directly affect stopping conditions, how nodes are pushed into auxiliary structures, and call stack usage.

This lesson uses a binary tree to illustrate an inorder traversal iterator. The iterator is implemented with an explicit stack, without recursive calls. This approach handles a tree with no root, a single-node tree, and deeply skewed trees without depending on thread stack limits.

## 1. Empty trees and leaf nodes are two distinct states

A binary tree can be represented by a `root` reference. If `root` is `null`, the tree has no nodes. If `root` is non-null, the tree has at least one node.

~~~text
Empty tree:

root = null


Tree with one leaf node:

    root
      |
      v
     [A]
    /   \
  null  null


Tree with internal node and leaf nodes:

        [A]
       /   \
     [B]   [C]
           / \
         null null
~~~

A leaf node is a node that has no left child and no right child. A leaf node is still a valid element of the tree and must be returned by the iterator exactly once.

| Case | Condition | Iterator behavior |
|---|---|---|
| Empty tree | `root == null` | No elements; `hasNext()` returns `false`. |
| Leaf node | `left == null && right == null` | Returns the node's value once, then no more elements from that branch. |
| Node with left child only | `left != null && right == null` | Traverses the left branch then returns the node; does not attempt to access right child. |
| Node with right child only | `left == null && right != null` | Returns the node then continues to the right branch in inorder sequence. |

Do not use a `null` element value to represent an empty tree. `root` is a node reference, whereas the value inside a node is data. A tree may contain a node with a null value if the data contract allows it; the iterator must still distinguish that node from the absence of a node.

## 2. Deeply skewed trees and the limits of recursion

A balanced tree has a height of approximately `log2(n)`, but a tree is not necessarily balanced. If every node has only a right child, the tree has the form:

~~~text
[A]
  \
  [B]
    \
    [C]
      \
      [D]
        \
        [E]
~~~

Such a tree has `n` nodes but a height close to `n`. If traversed recursively, each call holds a frame on the call stack. When the tree is too deep, the program can throw `StackOverflowError`.

Recursive inorder example:

~~~java
void traverse(Node node) {
    if (node == null) {
        return;
    }

    traverse(node.left);
    visit(node.value);
    traverse(node.right);
}
~~~

This algorithm has the right order, but call depth equals tree height. For a skewed tree with tens or hundreds of thousands of nodes, the call stack may be insufficient.

Using an explicit stack moves the state that must be stored from the call stack to the heap. The iterator tracks pending nodes using a `Deque` object, avoiding deeply nested method calls.

## 3. Inorder traversal and iterator state

Inorder traversal of a binary tree proceeds in this order:

1. Traverse the left subtree.
2. Return the current node's value.
3. Traverse the right subtree.

For the tree:

~~~text
          [8]
         /   \
       [3]   [10]
       / \      \
     [1] [6]    [14]
         / \    /
        [4] [7][13]
~~~

The inorder sequence is:

~~~text
1, 3, 4, 6, 7, 8, 10, 13, 14
~~~

The iterator uses a stack to store nodes whose left branch has been walked past but which have not yet been returned. Upon initialization, it pushes `root` and the entire path down to the leftmost child. The node at the top of the stack is the next node to return.

After popping a node from the stack, the iterator enters that node's right subtree and pushes the entire left path of that right subtree onto the stack. Thus, the next node is always at the top of the stack.

| State | Stack (top on the right) | Next element |
|---|---|---|
| Initialization | 8, 3, 1 | 1 |
| Return 1 | 8, 3 | 3 |
| Return 3, push left path of 6 | 8, 6, 4 | 4 |
| Return 4 | 8, 6 | 6 |
| Return 6, push left path of 7 | 8, 7 | 7 |
| Return 7 | 8 | 8 |
| Return 8, push left path of 10 | 10, 14, 13 | 13 |
| Return 13 | 10, 14 | 14 |
| Return 14 | 10 | 10 |
| Return 10 | Empty | Exhausted |

The values on the stack are nodes, not element values. This allows the tree to contain null values if the node design permits, because `ArrayDeque` never needs to hold a null node.

## 4. Implementing the tree and non-recursive InOrderIterator

The example below defines an immutable binary tree. `Node` holds a value, a left child, and a right child. `root` can be null to represent an empty tree.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class BinaryTree<E> implements Iterable<E> {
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
        return new InOrderIterator<>(root);
    }

    private static final class InOrderIterator<E> implements Iterator<E> {
        private final Deque<Node<E>> stack = new ArrayDeque<>();

        private InOrderIterator(Node<E> root) {
            pushLeftPath(root);
        }

        private void pushLeftPath(Node<E> node) {
            Node<E> current = node;

            while (current != null) {
                stack.push(current);
                current = current.left;
            }
        }

        @Override
        public boolean hasNext() {
            return !stack.isEmpty();
        }

        @Override
        public E next() {
            if (stack.isEmpty()) {
                throw new NoSuchElementException();
            }

            Node<E> current = stack.pop();
            pushLeftPath(current.right);
            return current.value;
        }

        @Override
        public void remove() {
            throw new UnsupportedOperationException(
                "BinaryTree iterator is read-only."
            );
        }
    }
}
~~~

Key points of the implementation:

- When `root` is null, `pushLeftPath(null)` pushes no nodes. The stack is empty from the beginning.
- When encountering a leaf node, the iterator pops that node and calls `pushLeftPath(null)`; the stack retains only the waiting ancestors.
- When the tree is deeply skewed, the `while` loop pushes nodes onto the stack without making recursive calls.
- Each node is pushed onto the stack once and popped once.
- `hasNext()` only checks the stack and does not consume nodes.
- `next()` throws `NoSuchElementException` when the stack is empty.
- `remove()` is explicitly declared unsupported because the example tree is immutable.

The constructor does not need to reject a null `root`: an empty tree is a valid state. If an application requires a tree to always have a root, that constraint belongs in the Aggregate's contract and should be checked in the constructor; the iterator should still define clear behavior if given an empty structure.

## 5. Why does an explicit stack handle skewed trees?

Suppose a tree has 5 nodes chained down the left branch:

~~~text
       [E]
       /
     [D]
     /
   [C]
   /
 [B]
 /
[A]
~~~

When the iterator is created, `pushLeftPath(root)` pushes E, D, C, B, A in order. The top of the stack is A. After each pop, the iterator does not call itself recursively; it only pushes the left path of the right subtree if one exists.

For a right-skewed tree:

~~~text
[A]
  \
  [B]
    \
    [C]
      \
      [D]
~~~

Initialization pushes only A because there is no left child. After returning A, the iterator pushes the left path of B, and so on. The stack may hold only a single node at a time.

Stack size depends on tree height:

- Balanced tree: height approximately `O(log n)`.
- Skewed tree: height can be `O(n)`.
- Empty tree: stack has 0 nodes.

The iterative approach does not eliminate the need to store state. It moves state from the call stack to the heap and provides explicit control over the auxiliary data structure.

## 6. Handling single-node trees and trees with many leaves

A single-node tree is an important edge case because the root is simultaneously a leaf node:

~~~text
root
 |
[A]
/ \
null null
~~~

When the iterator is created, the stack holds A. The first `next()` returns A and the stack becomes empty. `hasNext()` then returns false.

For trees with multiple leaf nodes, the iterator does not need a special branch for leaves. The general rule `pushLeftPath(node)` naturally skips null. When a leaf node is popped, neither its right subtree nor a left path exists; the remaining stack holds only the waiting ancestors.

Example:

~~~text
       [8]
      /   \
    [4]   [12]
   /  \   /  \
 [2] [6] [10] [14]
~~~

The inorder sequence is `2, 4, 6, 8, 10, 12, 14`. All four nodes on the bottom level are leaves and are returned exactly once.

## 7. Distinguishing skewed trees from cyclic graphs

A tree is a hierarchical structure without cycles along parent-child relationships. A general graph can contain cycles or multiple paths to the same vertex. Therefore, graph traversal algorithms typically require a `visited` set to avoid infinite loops.

Example of a cyclic graph:

~~~text
A ---- B
|      |
|      |
D ---- C
~~~

If traversing a graph without marking visited vertices, the iterator could loop A → B → C → D → A → ... forever. For an acyclic tree, an iterator correctly traversing the parent-child structure does not need a `visited` set to avoid looping.

If a structure is called a “tree” yet can share the same child node across multiple parents or have backward links, it is no longer a pure tree under this algorithm's assumptions. In that case, determine whether it is a DAG or a general graph and add an appropriate `visited` mechanism.

This lesson focuses on binary trees where each node has at most one parent in the structure. Do not use an inorder iterator on general graphs without defining traversal order and cycle handling.

## 8. Time and space complexity

For a tree with `n` nodes and height `h`:

| Operation | Complexity |
|---|---|
| Iterator initialization | `O(h)` for pushing the initial left path |
| Single `hasNext()` call | `O(1)` |
| Single `next()` call | `O(1)` amortized; a single call may push multiple nodes |
| Full tree traversal | `O(n)` |
| Auxiliary stack space | `O(h)` |
| Balanced tree | `h = O(log n)` |
| Deeply skewed tree | `h = O(n)` |

Each node is pushed and popped exactly once during a traversal. The total work across all left-path pushes is linear in the number of nodes, even though an individual `next()` call may need to push multiple nodes.

Using an explicit stack does not turn a skewed tree into a balanced tree. It avoids call stack limits and allows the iterator to handle deep trees using manageable heap memory, though auxiliary space can still grow to O(n) in a left-skewed tree.

If a tree can become large and needs frequent lookups, consider self-balancing structures such as AVL or Red-Black Trees. However, balancing the structure is the collection's responsibility; the iterator can still use the same inorder traversal approach.

## 9. Testing empty trees, leaf nodes, and deeply skewed trees

The test suite should cover cases that affect stopping conditions and depth. JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class BinaryTreeIteratorTest {
    private static <E> List<E> collect(Iterable<E> tree) {
        List<E> result = new ArrayList<>();

        for (E value : tree) {
            result.add(value);
        }

        return result;
    }

    @Test
    void emptyTreeHasNoElements() {
        BinaryTree<Integer> tree = new BinaryTree<>(null);
        Iterator<Integer> iterator = tree.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertEquals(0, collect(tree).size());
    }

    @Test
    void singleLeafIsReturnedExactlyOnce() {
        BinaryTree.Node<Integer> leaf =
            new BinaryTree.Node<>(42, null, null);
        BinaryTree<Integer> tree = new BinaryTree<>(leaf);

        assertEquals(Arrays.asList(42), collect(tree));
        assertEquals(42, tree.iterator().next());
    }

    @Test
    void inorderVisitsLeftNodeAndRightInOrder() {
        BinaryTree.Node<Integer> root =
            new BinaryTree.Node<>(
                8,
                new BinaryTree.Node<>(
                    3,
                    new BinaryTree.Node<>(1, null, null),
                    new BinaryTree.Node<>(
                        6,
                        new BinaryTree.Node<>(4, null, null),
                        new BinaryTree.Node<>(7, null, null)
                    )
                ),
                new BinaryTree.Node<>(
                    10,
                    null,
                    new BinaryTree.Node<>(
                        14,
                        new BinaryTree.Node<>(13, null, null),
                        null
                    )
                )
            );

        assertEquals(
            Arrays.asList(1, 3, 4, 6, 7, 8, 10, 13, 14),
            collect(new BinaryTree<>(root))
        );
    }

    @Test
    void deeplyLeftSkewedTreeDoesNotRequireRecursion() {
        final int depth = 20_000;
        BinaryTree.Node<Integer> root = null;

        for (int value = 0; value < depth; value++) {
            root = new BinaryTree.Node<>(value, root, null);
        }

        List<Integer> values = collect(new BinaryTree<>(root));

        assertEquals(depth, values.size());
        assertEquals(Integer.valueOf(0), values.get(0));
        assertEquals(Integer.valueOf(depth - 1), values.get(depth - 1));
    }

    @Test
    void deeplyRightSkewedTreeIsFullyVisited() {
        final int depth = 20_000;
        BinaryTree.Node<Integer> root = null;

        for (int value = depth - 1; value >= 0; value--) {
            root = new BinaryTree.Node<>(value, null, root);
        }

        List<Integer> values = collect(new BinaryTree<>(root));

        assertEquals(depth, values.size());
        assertEquals(Integer.valueOf(0), values.get(0));
        assertEquals(Integer.valueOf(depth - 1), values.get(depth - 1));
    }

    @Test
    void iteratorRemoveIsExplicitlyUnsupported() {
        BinaryTree<Integer> tree = new BinaryTree<>(
            new BinaryTree.Node<>(1, null, null)
        );
        Iterator<Integer> iterator = tree.iterator();

        iterator.next();
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

Testing notes:

- Empty tree tests must verify both `hasNext()` and the exception thrown by `next()`.
- Leaf node tests must verify the element appears only once.
- Balanced tree tests verify the exact inorder sequence.
- Left-skewed tree tests force the stack to hold a deep path; right-skewed tree tests verify a chain of nodes with no left branches.
- Use a size large enough to expose an inappropriate recursive implementation, while keeping the limit reasonable for CI environments.
- Test `remove()` according to the exact policy declared by the iterator.

## 10. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `root` is always non-null | Empty tree causes `NullPointerException` | Allow null `root` and leave the stack empty |
| Not checking for null when pushing children | Stack structure may fail | Push only non-null nodes |
| Skipping leaf nodes | Elements at branch ends are lost | Pop every node that was pushed onto the stack |
| Using recursion on deeply skewed trees | Possible `StackOverflowError` | Use an explicit stack |
| `next()` returns null when exhausted | Masks protocol bugs | Throw `NoSuchElementException` |
| `hasNext()` mutates state uncontrollably | Elements may be skipped or duplicated | Check only the stack; never pop in `hasNext()` |
| Using a tree iterator on a cyclic graph | Traversal may loop infinitely | Use `visited` and define a dedicated traversal |

In particular, never use `null` as an end-of-data marker if a node can hold a null value. The iterator returns node values; whether elements remain is determined by the node stack.

## 11. Checklist for finalizing a tree iterator

Before finalizing an iterator for a tree structure, confirm:

1. Empty trees are clearly represented and produce an iterator with no elements.
2. Leaf nodes are still returned exactly once.
3. Nodes missing either branch are handled without accessing null as a real node.
4. Traversal order is clearly defined: inorder, preorder, postorder, or level-order.
5. Deeply skewed trees do not depend on recursion if height can be large.
6. `hasNext()` only inspects state and does not consume elements.
7. `next()` throws `NoSuchElementException` when exhausted.
8. Auxiliary memory is evaluated in terms of tree height, not just node count.
9. If the structure can have cycles or shared nodes, use a graph algorithm with `visited` instead of assuming a tree.
10. Tests cover empty trees, single-node trees, multi-leaf trees, left-skewed trees, and right-skewed trees.

A tree iterator must uphold the traversal contract across both simple structures and edge cases. For an empty tree, the stack contains no nodes; for a leaf node, the iterator returns that node and proceeds; for a deeply skewed tree, an explicit stack replaces the recursive call stack. Designing state this way gives the traversal a clear stopping condition, misses no nodes, and handles trees of large height.
