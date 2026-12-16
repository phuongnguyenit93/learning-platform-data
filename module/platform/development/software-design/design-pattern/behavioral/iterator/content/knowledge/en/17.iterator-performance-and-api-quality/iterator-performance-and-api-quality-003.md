# Avoiding Repeated `get(index)` Traversal on a `LinkedList`

When working with a `List`, we often write an index-based loop because the style is familiar:

```java
for (int i = 0; i < items.size(); i++) {
    process(items.get(i));
}
```

This style fits `ArrayList`, but it can make a program significantly slower if `items` is a `LinkedList`. The reason lies in how the two structures store elements and how `get(index)` locates an element. For `LinkedList`, traverse sequentially using `Iterator`, a `for-each` loop, or `ListIterator`.

## 1. Why Repeated `get(index)` Slows Down `LinkedList`

`ArrayList` stores elements in a contiguous array. Given an index, the program calculates the element's position directly, so `get(index)` has `O(1)` complexity.

`LinkedList` is a doubly linked list. Each node holds an element along with links to the previous and next nodes. The list cannot compute the position of the `index`-th node by adding an offset in contiguous memory; it must walk through nodes from either the head or tail of the list to find the right position.

In Java, `LinkedList.get(index)` chooses whichever end is closer to the index to begin searching. Thus, a single call costs `O(1 + min(index, size - 1 - index))` for a non-empty list. Looking up an element near either end can be fast, whereas looking up an element in the middle still requires walking through many nodes.

The problem appears when calling `get(i)` inside a loop incrementing `i`:

```java
List<String> names = new LinkedList<>();
names.add("An");
names.add("Bình");
names.add("Chi");
names.add("Dũng");

for (int i = 0; i < names.size(); i++) {
    System.out.println(names.get(i));
}
```

Every `get` call has to search for the node from the head or tail again. With `n` elements in the list, the loop calls `get` `n` times; the total number of node steps grows quadratically with `n`. The overall loop complexity is `O(n²)`, even though the loop itself runs `n` iterations. Searching from the nearest end reduces the step count by a constant factor, but it does not turn repeated indexed access into `O(n)`.

| Operation | `ArrayList` | `LinkedList` |
| --- | ---: | ---: |
| `get(index)` | `O(1)` | `O(n)` in the general case |
| Traversing end-to-end via iterator | `O(n)` | `O(n)` |
| Inserting or removing at a node already pointed to by an iterator | Not applicable as a node-link operation; typically shifts elements | `O(1)` to relink or unlink nodes |

The complexities in the table describe general costs. For instance, inserting or removing in the middle of a `LinkedList` still takes `O(n)` to find the position if no iterator is already positioned there.

## 2. Using `Iterator` or `for-each` for Sequential Traversal

`LinkedList` provides an iterator that tracks the current node and the next node. Each call to `next()` moves to the following node without restarting the search from an end. Therefore, traversing the entire list with one iterator takes only `O(n)` time.

For sequential reading and processing, the `for-each` loop is usually the most concise form:

```java
for (String name : names) {
    System.out.println(name);
}
```

Because `LinkedList` implements `Iterable`, the `for-each` loop uses an iterator under the hood. If explicit control over traversal is needed, you can write it directly:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext();) {
    String name = iterator.next();
    process(name);
}
```

The key point is to create the iterator once and use it to step through the elements. Do not call `names.get(i)` inside an iterator loop; doing so still incurs indexed node-lookup cost.

## 3. Safely Removing Elements During Traversal

A common case is removing elements that are no longer needed. When iterating with `for-each`, do not call `names.remove(...)` directly on the list itself:

```java
// Avoid: may throw ConcurrentModificationException.
for (String name : names) {
    if (shouldRemove(name)) {
        names.remove(name);
    }
}
```

Structurally modifying the list outside the iterator while the iterator is active can throw `ConcurrentModificationException`. Use `Iterator.remove()` to remove the element most recently returned by `next()`:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext();) {
    String name = iterator.next();
    if (shouldRemove(name)) {
        iterator.remove();
    }
}
```

`remove()` is valid only after a `next()` call and before calling `remove()` again for the next element. This keeps the iterator synchronized with the removal. For simple filter conditions, `names.removeIf(this::shouldRemove)` is also an expressive option on Java versions supporting this API.

## 4. Using `ListIterator` for Bidirectional Traversal or Updates

`ListIterator` extends `Iterator` capabilities for lists. Beyond `next()` and `remove()`, it provides `hasPrevious()`, `previous()`, `set()`, and `add()`. This is useful when traversing backward or modifying elements at the cursor position.

Example traversing backward from the end of a list:

```java
ListIterator<String> iterator = names.listIterator(names.size());
while (iterator.hasPrevious()) {
    String name = iterator.previous();
    process(name);
}
```

You can also replace or insert elements at the iterator's position:

```java
ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("draft")) {
        iterator.set("approved");
    }

    if (name.equals("insert-marker")) {
        iterator.add("new item");
    }
}
```

`set()` replaces the element most recently returned by `next()` or `previous()`. `add()` inserts an element at the cursor position; in the example above, the new element is inserted after the `"insert-marker"` element just read and before the next element. On a `LinkedList`, once the iterator is positioned, linking or unlinking nodes does not require re-finding the node by index.

## 5. Choosing Data Structures and API Types by Usage Pattern

Do not assume every `List` has `O(1)` `get(index)`. The `List` interface specifies behavior, not that every implementation shares the same access cost. When you only need to process elements one by one, accept `Iterable<T>` if the API does not need list-specific operations; if list semantics are needed, accept `List<T>` and traverse via an iterator for sequential access.

If an algorithm truly needs frequent random access by index, `ArrayList` is usually a better fit than `LinkedList`. Java provides the `RandomAccess` marker interface to identify lists that support fast random access. A general-purpose algorithm can inspect the list type before choosing a traversal strategy:

```java
static <T> void processAll(List<T> items) {
    if (items instanceof RandomAccess) {
        for (int i = 0; i < items.size(); i++) {
            process(items.get(i));
        }
    } else {
        for (T item : items) {
            process(item);
        }
    }
}
```

This example only makes sense when the algorithm needs to preserve index-based processing for `RandomAccess` lists; if only sequential traversal is needed, `for-each` works for both types and is simpler. Avoid depending on the concrete `LinkedList` class when the method contract only requires `List` or `Iterable`.

## 6. Notes on List Mutation and Concurrent Traversal

Iterators of standard collections like `LinkedList` are fail-fast: if the list structure is modified outside the iterator during traversal, the iterator may detect it and throw `ConcurrentModificationException`. This is a bug-detection aid during development, not a synchronization guarantee. Java documentation describes fail-fast behavior as best-effort; programs must not rely on the exception being thrown reliably.

If multiple threads access the list and at least one modifies it, design an appropriate synchronization mechanism or pick a concurrent collection that fits the requirements. Merely switching a `get(index)` loop to an iterator does not make `LinkedList` thread-safe.

## 7. Verifying Behavior and Performance

When refactoring a loop, check both the results and the traversal mechanics:

- Empty list and single-element list.
- Element order when traversing forward and backward.
- Removing the first, middle, and last elements via `Iterator.remove()`.
- Replacing or inserting elements via `ListIterator` if the feature needs those operations.
- Not modifying the list structure directly while an iterator is active.
- For large lists, confirming the execution path does not call `get(index)` repeatedly.

Do not write performance tests using a single `System.nanoTime()` timing: results are easily skewed by JIT, garbage collection, machine load, and data size. If quantitative comparison is needed, use a benchmarking tool like JMH with warm-up and multiple runs; test multiple input sizes to observe growth trends. Functional tests still need to assert all elements and exact ordering, because a fast loop that drops or duplicates elements is still a bug.

## Key Takeaways

- `LinkedList.get(index)` must walk nodes to find a position; calling it repeatedly inside an index loop can push total time to `O(n²)`.
- An iterator traverses a `LinkedList` sequentially in `O(n)`; `for-each` already uses an iterator.
- Use `Iterator.remove()` or `ListIterator` to update structure during traversal.
- Choose `ArrayList` when frequent random access is needed; choose `Iterable` or `List` APIs according to the capabilities the algorithm actually requires.
- Fail-fast is not a mechanism for protecting a list under concurrent access by multiple threads.
