# Comparing Removal Cost on Arrays vs. Linked Structures

In the **Complexity, Performance, and API Quality** chapter, we need to understand that an `Iterator` lets code traverse elements without knowing how the collection stores its data. However, the exact same call to `Iterator.remove()` can have very different costs depending on the underlying structure. This lesson compares arrays with linked lists in Java, while showing how to use an iterator for safe removal and how to choose an appropriate API.

After this lesson, you will be able to:

- Explain why removing an element from the middle of an array usually requires shifting the remaining elements.
- Distinguish the cost of locating an element from the cost of unlinking an element in a linked list.
- Predict complexity when removing a single element or multiple elements during traversal.
- Use `Iterator.remove()` according to its contract and select APIs that express removal intent clearly.

## 1. Two Ways of Organizing Data

### Arrays and Array-Backed Lists

Array elements sit contiguously in a region of memory. Indexed element access is very fast because the program can compute the address to read directly. In return, Java arrays have a fixed size: to remove an element, you normally have to allocate a new array and copy the remaining elements.

`ArrayList` uses an internal array but manages capacity automatically. When removing the element at index `i`, trailing elements must shift left to close the gap. Removing the last element requires shifting no elements; removing near the front requires moving most of the remaining elements.

### Linked Lists

`LinkedList` in Java is a doubly linked list. Each node stores an element along with links to the previous and next nodes. Once positioned at the node to remove, rewiring the two surrounding links takes only a fixed number of operations. Therefore, **unlinking an already-located node** costs `O(1)`.

The catch is that a linked list cannot jump directly to an arbitrary index. To find the node at index `i`, the program must follow links from the head or tail of the list. Hence, the cost of locating the position can be `O(n)` even though the subsequent unlink step is only `O(1)`.

## 2. Comparing Removal Complexity

Let `n` be the number of elements before removal, `i` be the index to remove (0-based), and `k` be the number of elements matching the removal condition.

| Scenario | Array / `ArrayList` | `LinkedList` |
|---|---|---|
| Removing at the end of an `ArrayList` | `O(1)` to remove the last element | `O(1)` when the head/tail to remove is already known |
| Removing at a known index `i` | `ArrayList` shifts `n - i - 1` elements, so `O(n - i)` and at most `O(n)` | Locating the node from head or tail costs `O(min(i, n - 1 - i))`; unlinking costs `O(1)` |
| Removing by value | Find element `O(n)`, then shift tail `O(n)`; overall `O(n)` | Find node `O(n)`, then unlink `O(1)`; overall `O(n)` |
| Removing current element during an iterator pass | Each removal may have to shift the tail, up to `O(n)` | Iterator is already at the current node, so unlinking costs `O(1)` |
| Single pass removing `k` matching elements | Repeated removals can cost `O(nk)`, worst case `O(n²)` | Traversal `O(n)` and each unlink `O(1)`, overall `O(n)` |

The complexities above describe operation counts relative to data size, not absolute runtime. For instance, removing the last element of an `ArrayList` shifts no elements. With a raw Java array, size cannot change, so removal usually requires allocating a new array and copying `n - 1` elements, i.e., `O(n)`.

Two scenarios often confused are **knowing an index** and **already having an iterator pointing to the element**. With `LinkedList`, `remove(i)` still has to locate the node by index. Conversely, once an iterator has called `next()` and returned the element to remove, the internal iterator already holds that node's reference; `remove()` can unlink it in `O(1)`. `LinkedList`'s public API does not expose internal node objects directly to client code.

## 3. Removing via Iterator in Java

The following example removes even numbers from two lists. The exact same algorithm works for both `ArrayList` and `LinkedList` because both provide an `Iterator`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;

public class IteratorRemovalExample {
    static void removeEvenNumbers(List<Integer> numbers) {
        Iterator<Integer> iterator = numbers.iterator();

        while (iterator.hasNext()) {
            Integer number = iterator.next();
            if (number % 2 == 0) {
                iterator.remove();
            }
        }
    }

    public static void main(String[] args) {
        List<Integer> arrayList = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );
        List<Integer> linkedList = new LinkedList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );

        removeEvenNumbers(arrayList);
        removeEvenNumbers(linkedList);

        System.out.println(arrayList);  // [1, 3, 5]
        System.out.println(linkedList); // [1, 3, 5]
    }
}
```

The results are identical because `Iterator` standardizes traversal and requesting removal of the most recently returned element. The underlying cost still differs:

- With `ArrayList`, after removing an even number, elements behind it shift left. If many scattered elements are removed, shifts repeat and total cost can reach `O(n²)`.
- With `LinkedList`, the iterator walks the list once. Each time it encounters an even number, it unlinks the current node by updating neighboring links. Total cost for the traversal and removals is `O(n)`.

This shows that `Iterator` hides storage structure at the usage-interface level, yet does not give every implementation the same performance.

## 4. Rules for Using `Iterator.remove()`

`Iterator.remove()` removes the element most recently returned by `next()`. Follow these rules:

1. `next()` must be called before `remove()`.
2. For each call to `next()`, `remove()` may be called at most once. Calling `remove()` when no valid element has been returned or calling it twice in a row throws `IllegalStateException`.
3. Do not directly modify the collection's structure via `list.remove(...)` or `list.add(...)` while an iterator is traversing. On fail-fast collections like `ArrayList` and `LinkedList`, structural changes outside the iterator may cause the next traversal step to throw `ConcurrentModificationException`.
4. `ConcurrentModificationException` is a best-effort bug-detection mechanism, not a synchronization mechanism and does not make the collection safe when multiple threads modify data concurrently.

Example to avoid:

```java
for (Integer number : numbers) {
    if (number % 2 == 0) {
        numbers.remove(number); // May cause ConcurrentModificationException
    }
}
```

The `for-each` loop uses an iterator under the hood, yet `numbers` is mutated directly. Use an explicit iterator as shown earlier, or use a conditional-removal API if that expresses intent better.

## 5. Choosing an API That Fits the Intent

If the goal is to remove all elements matching a condition, `removeIf` is usually clearer and more concise than writing a manual loop:

```java
numbers.removeIf(number -> number % 2 == 0);
```

This is a method on `Collection`. Implementations can optimize how removal works. For example, `ArrayList` in modern JDKs can compact kept elements in a batch pass, avoiding shifting the tail of the list on every individual removal. With `LinkedList`, walking and unlinking each node can still complete in `O(n)`. Do not assume every `Collection` implementation uses the same strategy or has the same internal complexity.

`ListIterator` is useful when bidirectional traversal or adding, replacing, and removing elements at the iterator position is needed. It expands capabilities compared to `Iterator`, but does not alter the inherent cost of the underlying storage structure. For example, removing via `ListIterator` on `ArrayList` can still shift elements; on `LinkedList`, unlinking the current node remains a constant-time operation.

When selecting a data structure, also consider the frequent access patterns:

- Prefer `ArrayList` when indexed access, frequent traversal, or mostly reading and appending at the end is needed. Contiguous memory generally offers better cache utilization and lower memory overhead.
- Consider `LinkedList` when the algorithm frequently traverses via iterator and removes/inserts right at the iterator's current position. The `O(1)` unlink benefit appears only after already reaching the node.
- If the code frequently searches for a value and then removes it, both lists must perform a linear `O(n)` search. Looking only at the unlink cost will lead to the wrong choice.
- Do not decide from Big-O alone. `LinkedList` requires extra memory for node links and traverses scattered nodes; therefore, in many real-world applications, `ArrayList` still runs faster despite element shifting.

## 6. How to Test and Measure Performance

When evaluating an option, identify the exact operation the program performs:

1. Is the element to remove identified by known index, known value, or has an iterator already reached that position?
2. Does the program remove one element or many elements in the same pass?
3. Is the data frequently traversed, randomly accessed, appended to the end, or modified in the middle?
4. Can `removeIf` or building a new result collection replace multiple scattered removals?

If benchmarking is needed, generate sufficiently large data and use the same inputs and run conditions for each structure. Separate search time from removal time if you want to inspect the two costs independently. Avoid measuring a single run or using lists that are too small: JVM startup, JIT compilation, memory allocation, and system noise can drown out algorithmic differences. For serious Java benchmarks, use JMH instead of ad-hoc timing with a single `System.nanoTime()` call.

## 7. Edge Cases to Test

When implementing a custom iterator or writing removal logic through an iterator, test at least the following cases:

- Empty list: `hasNext()` returns `false`; do not call `next()` or `remove()` when no element has been returned.
- Single-element list: removing that element must leave the list empty.
- Removing the first element, last element, and a middle element.
- No elements match the condition, and all elements match the condition.
- Two consecutive elements need removal; the iterator must still advance cleanly to the element after them.
- Calling `remove()` before `next()` or calling it twice after the same `next()` must follow the API contract, typically throwing `IllegalStateException`.
- Collections that do not support removal may throw `UnsupportedOperationException` when `remove()` is called.
- External structural modification during traversal: verify fail-fast behavior per the implementation's contract, without relying on this exception for thread synchronization.

## 8. Conclusion

Removing from an array or `ArrayList` typically incurs the cost of shifting elements after the removed position. Removing from a linked list can require only an `O(1)` unlink, but only after locating that node. `Iterator` allows writing traversal and removal algorithms independently of storage representation; to evaluate performance, you must still consider the implementation, removal position, removal count, and the application's access patterns. Choosing an API matching your intent, adhering to the `Iterator.remove()` contract, and testing edge cases keeps code both clear and appropriately performant.
