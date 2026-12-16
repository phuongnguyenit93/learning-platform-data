# Iterator: Declaring the Protocol to Check and Retrieve the Next Element

## Objectives

After this lesson, you can:

- Explain why an iterator needs to separate checking whether elements remain from retrieving the next element.
- Describe the roles of the aggregate, concrete iterator, and client code in the Iterator pattern.
- Implement the `hasNext()` and `next()` protocol in Java, including behavior when traversal is exhausted.
- Choose an appropriate traversal approach when the collection changes, when multiple traversals are needed, or when reverse traversal is required.

## Problem: Client Code Should Not Depend on the Storage Structure

Suppose an application manages a list of documents. Initially, the documents are stored in an array. Later, the development team switches to an `ArrayList`, a linked list, or a paginated data source. If the code displaying documents has to know how to fetch an element at a given index, how to follow the next node, or how to load a page of data, every change to the storage structure can force changes in many places across the application.

The Iterator pattern solves this problem by providing a dedicated object responsible for sequential traversal. Client code only asks for the next element and checks whether more elements remain. The collection continues to manage the data and its storage; the iterator manages the traversal position.

In Java, two key abstractions are:

- `Iterable<T>`: an object that can provide an iterator via the `iterator()` method.
- `Iterator<T>`: the protocol for traversing elements, primarily through `hasNext()` and `next()`.

This separation allows client code to work with `Iterable<T>` or `Iterator<T>` instead of depending on a concrete array, list, or data structure.

## Core Protocol: hasNext() and next()

A typical traversal loop looks like this:

```java
Iterator<String> iterator = documents.iterator();

while (iterator.hasNext()) {
    String document = iterator.next();
    System.out.println(document);
}
```

The two methods have distinct responsibilities.

| Method | Responsibility | Usage Rules |
|---|---|---|
| `hasNext()` | Indicates whether the iterator has another element to return. | Does not advance the traversal position. Can be called multiple times consecutively without skipping an element. |
| `next()` | Returns the next element and advances the traversal position. | Each successful call retrieves exactly one element. If exhausted, it must throw `NoSuchElementException`. |

You can picture the state of an iterator as a cursor positioned before the element about to be returned:

```text
Data:          [ A ] [ B ] [ C ]
                  ^
            initial position

hasNext()  -> true       (position unchanged)
next()     -> A          (position moves before B)
hasNext()  -> true
next()     -> B
next()     -> C
hasNext()  -> false
next()     -> NoSuchElementException
```

The key point is that `hasNext()` does not consume an element. If you call `hasNext()` three times before `next()`, the element returned is still the original next element. This lets client code check the condition before retrieving data without losing elements.

### Why Are Both Methods Needed?

If only `next()` existed, client code would have to call it speculatively and rely on a sentinel value to detect the end of data. That approach is unsafe if the sentinel value can also be a valid element. For example, `null` may be a stored element in a collection; therefore, you cannot assume `next() == null` means the end.

With two separate methods:

1. `hasNext()` answers the question about traversal state.
2. `next()` returns the actual data.
3. `NoSuchElementException` signals calling `next()` when no elements remain.

As a result, an iterator can traverse a collection containing `null` without ambiguity between data and the termination signal.

### Remaining Methods of Iterator

In Java, `Iterator<T>` also has:

- `remove()`: removes the last element returned by `next()`, if the iterator supports this operation. This is an optional operation; the default implementation throws `UnsupportedOperationException`. By contract, `remove()` cannot be called before the first `next()` call or called repeatedly without another `next()` call in between.
- `forEachRemaining(Consumer<? super T> action)`: performs an action on the remaining elements. This is a default method introduced in Java 8.

Not every iterator supports removal. Client code must know the contract of the collection in use and should not assume that every iterator permits `remove()`.

## Collaborating Roles in the Iterator Pattern

A typical implementation has four roles:

| Role | Responsibility | Java Example |
|---|---|---|
| Aggregate | Defines how to obtain an iterator. | `Iterable<T>` |
| Concrete Aggregate | Stores elements and creates an appropriate iterator. | A collection or custom class implementing `Iterable<T>` |
| Iterator | Declares the traversal protocol. | `Iterator<T>` |
| Concrete Iterator | Holds traversal state and implements how to get the next element. | A class or anonymous object implementing `Iterator<T>` |

The client is the code that uses the iterator. The client does not need to know whether the Concrete Aggregate uses an array, a list, or another structure. It only needs an object that satisfies the protocol.

In Java, the `iterator()` method serves as the creation point for iterators. A class implementing `Iterable<T>` can create a new iterator for each traversal pass. Each iterator keeps its own cursor, so two traversals can progress independently.

## Implementing Your Own Iterable and Iterator

The example below models a document shelf. The shelf stores documents in an `ArrayList`, but callers only receive the `Iterable<T>` and `Iterator<T>` protocols.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Shelf<T> implements Iterable<T> {
    private final List<T> items = new ArrayList<>();
    private int modCount;

    public void add(T item) {
        items.add(item);
        modCount++;
    }

    @Override
    public Iterator<T> iterator() {
        return new Iterator<T>() {
            private int cursor;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < items.size();
            }

            @Override
            public T next() {
                checkForComodification();

                if (cursor >= items.size()) {
                    throw new NoSuchElementException(
                        "No more documents to iterate"
                    );
                }

                T item = items.get(cursor);
                cursor++;
                return item;
            }
        };
    }
}
```

You can use this class as follows:

```java
Shelf<String> shelf = new Shelf<>();
shelf.add("Object-Oriented Design");
shelf.add("Iterator Pattern");
shelf.add("Software Testing");

// Traverse explicitly using the Iterator protocol.
Iterator<String> iterator = shelf.iterator();

while (iterator.hasNext()) {
    String title = iterator.next();
    System.out.println(title);
}

// Java's enhanced for loop also uses an iterator with an Iterable object.
for (String title : shelf) {
    System.out.println(title);
}
```

### Reading the Implementation

- `Shelf<T>` is the Concrete Aggregate. It owns the `items` list and decides how to create the iterator.
- `iterator()` returns a Concrete Iterator. This anonymous object holds `cursor`, which is the position of the next element.
- `hasNext()` compares `cursor` with the current number of elements. The method does not increment `cursor`.
- `next()` checks state, retrieves the element at `cursor`, and then increments the cursor. If no elements remain, it throws `NoSuchElementException`.
- Client code only calls `iterator()`, `hasNext()`, and `next()`. It never accesses `items` directly.

The example also demonstrates a collection modification policy: the iterator records `modCount` at creation time. If `add()` structurally modifies the shelf while an iterator exists, the next check throws `ConcurrentModificationException`. This is a simple fail-fast policy for detecting structural modification during traversal.

This is a learning example, not a thread-safe collection. `modCount` has no synchronization mechanism; fail-fast checks do not guarantee detection of every race across threads and do not replace locks or dedicated concurrent collections. In real-world applications, choose a policy consistent with your data access requirements.

## Traversing with for-each vs. Explicit Iterator

For an object implementing `Iterable<T>`, the enhanced for loop is usually the concise form:

```java
for (String title : shelf) {
    System.out.println(title);
}
```

Conceptually, the compiler translates this loop into obtaining an iterator, checking `hasNext()`, and calling `next()`:

```java
for (Iterator<String> it = shelf.iterator(); it.hasNext(); ) {
    String title = it.next();
    System.out.println(title);
}
```

Use enhanced for when you only need sequential traversal. Use an explicit iterator when you need control over the traversal, such as:

- Stopping early on a condition and continuing to use that same iterator later.
- Calling `remove()` if the iterator supports removal.
- Passing the iterator to another method so that method consumes the remaining elements.
- Combining multiple iterators or building a transforming iterator.

You should not call `next()` unconditionally after an iterator is exhausted. The standard safe pattern is to check `hasNext()` before each retrieval.

## Common Design Variants

The `hasNext()` and `next()` protocol preserves the core idea, but iterators can vary in where state is held, traversal direction, and how they react when data changes.

### External Iterator vs. Internal Iteration

An **external iterator** lets client code control the pace. Client code calls `hasNext()` and `next()`, so it can stop, skip, or process each element as needed. Java's `Iterator<T>` is a familiar example.

**Internal iteration** lets the collection or data provider control the loop and invoke an action supplied by client code—for example, `Iterable.forEach(action)` or the Stream API. This approach is often more concise when you want to apply an action to the entire dataset; client code has less direct control over cursor state.

### Unidirectional and Bidirectional Iterators

Standard `Iterator<T>` traverses in the forward direction. When you need to move forward and backward in a list, Java provides `ListIterator<T>`, an interface extending `Iterator<T>` with operations such as:

- `hasPrevious()` and `previous()` to check and retrieve the preceding element.
- `nextIndex()` and `previousIndex()` to inspect index positions.
- `add(E)` and `set(E)` to update the list according to the `ListIterator` contract.

`ListIterator` is only suited to lists. You should not push index-based operations into a general iterator protocol if not all data structures can support them.

### Live, Snapshot, and Fail-Fast Iterators

When a collection changes during traversal, the iterator needs a clear policy:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Live | Continues reading from the current collection; new changes may affect the elements traversed. | When traversal should reflect changing data and consistent rules can be defined. |
| Snapshot | Traverses a snapshot of the data taken at iterator creation time; subsequent changes do not alter the current traversal. | When a stable traversal is needed and the cost of copying or retaining a snapshot is acceptable. |
| Fail-fast | Detects certain structural changes outside the iterator and throws `ConcurrentModificationException`. | When you want early detection of programming bugs caused by modifying a collection during traversal. |
| Weakly consistent | Allows traversal while concurrent updates occur; results may reflect some changes without guaranteeing a point-in-time snapshot. | When using concurrent collections designed for multithreaded access. |

Examples in the Java standard library:

- `ArrayList`'s iterator is fail-fast on a best-effort basis. If the list structure is modified outside the iterator during traversal, the iterator may throw `ConcurrentModificationException`. Do not rely on this exception for thread synchronization or correctness guarantees.
- `CopyOnWriteArrayList`'s iterator traverses a snapshot of the array taken when the iterator was created. Subsequent updates do not appear in the current traversal; removal through the iterator is not supported.
- `ConcurrentHashMap`'s iterator is weakly consistent. It may observe some concurrent updates, does not represent a fixed snapshot, and does not throw `ConcurrentModificationException` merely because the map changes.

Policy names help designers and callers understand what data can appear during traversal. When choosing a collection, read the contract of the specific iterator rather than inferring behavior from the `Iterator` interface name.

### Lazy and Transforming Iterators

An iterator does not have to materialize all results upfront. A lazy iterator can compute or load elements when `next()` is called. This is useful for large sequences, paginated data, or on-demand data sources.

A filtering iterator can wrap another iterator and return only elements that match a predicate. When `hasNext()` searches for a matching element, it may need to read ahead from the inner iterator. To still comply with the protocol, the found element must be buffered: calling `hasNext()` multiple times must not lose that element; only `next()` consumes the buffered element. This illustrates how iterators can be composed by wrapping other iterators without exposing the underlying source structure to client code.

## Edge Cases to Test

When implementing an iterator, test at least the following scenarios:

1. **Empty collection:** `hasNext()` returns `false` from the start; calling `next()` throws `NoSuchElementException`.
2. **Single element:** the first `next()` call returns that element; the subsequent check returns `false`.
3. **Repeated `hasNext()` calls:** the result does not change which element the next `next()` call returns.
4. **Calling `next()` after exhaustion:** must signal `NoSuchElementException`, not return a dummy value like `null`.
5. **Null elements:** if the collection permits `null`, the iterator must still distinguish that element from the exhausted state.
6. **Two iterators on the same aggregate:** each new iterator should have independent traversal state if the collection's contract promises multiple traversals.
7. **Collection modified during traversal:** verify the chosen live, snapshot, fail-fast, or weakly consistent policy.
8. **`remove()`:** verify whether the iterator supports it and adheres to the rule of only removing the element just returned by `next()`.

A common bug is advancing the cursor inside `hasNext()`. When that happens, merely checking the condition can skip elements. Another bug is returning `null` when exhausted; that prevents client code from distinguishing termination from a valid `null` element.

## Process for Designing an Iterator

When building an iterator yourself, follow this sequence:

1. Identify the aggregate that owns the data and the element type to return.
2. Determine the traversal order: forward, backward, filtered, grouped, or lazy source.
3. Choose the minimum state the iterator must hold, typically a reference to the aggregate and the current position.
4. Clearly define what `hasNext()` checks and ensure it does not consume an element.
5. Define how `next()` retrieves the element, updates state, and handles exhaustion.
6. Decide whether to support `remove()`; if not, preserve the `UnsupportedOperationException` behavior.
7. Expose the iterator via `Iterable<T>` so client code does not depend on the storage structure.
8. Document the policy when the collection changes and test the edge cases.

A small, clear protocol makes an iterator easy to use, while the contract around state and data changes is what determines whether traversal is reliable.

## Self-Check

Answer the following questions after reading this lesson:

1. Why should `hasNext()` not advance the traversal cursor?
2. When an iterator has no remaining elements, what must `next()` do?
3. How do the responsibilities of `Iterable<T>` differ from those of `Iterator<T>`?
4. Why can two iterators created from the same collection traverse independently?
5. Does fail-fast guarantee that a collection is thread-safe? Why or why not?
6. When building a filtering iterator, what must you do so that repeated calls to `hasNext()` do not lose a matching element?

If you can answer and explain the edge cases above, you have mastered the core contract for implementing or using `Iterator` in Java.
